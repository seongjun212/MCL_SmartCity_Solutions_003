from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.adapters.profiles import adapt
from app.config import settings
from app.events.bus import RealtimeBus
from app.storage.repository import Repository

repo = Repository()
bus = RealtimeBus()
app = FastAPI(title="MCL Drone Collaboration PoC", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


def require_dev_role(x_mcl_role: str = Header(default="developer")) -> dict[str, Any]:
    if x_mcl_role not in {"admin", "developer"}:
        raise HTTPException(status_code=403, detail="admin or developer role required")
    return {"role": x_mcl_role, "operator_scope": None, "zone_scope": None}


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    # Unescaped '+' signs in an ISO-8601 UTC offset are decoded as spaces by
    # query-string parsers. Accept that common form while retaining UTC input.
    return datetime.fromisoformat(value.replace("Z", "+00:00").replace(" ", "+")).astimezone(timezone.utc)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "mqtt": {"configured": True, "host": settings.mqtt_host, "port": settings.mqtt_port},
    }


@app.get("/zones")
def zones() -> list[dict[str, Any]]:
    return repo.zones


@app.get("/zones/{zone_id}/snapshot")
def snapshot(zone_id: str) -> dict[str, Any]:
    try:
        return repo.snapshot(zone_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="zone not found") from exc


@app.websocket("/zones/{zone_id}/stream")
async def stream(websocket: WebSocket, zone_id: str, cursor: int | None = None, snapshot_version: int | None = None) -> None:
    try:
        repo.zone(zone_id)
    except KeyError:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    queue = bus.subscribe(zone_id)
    current_version = repo.zone_versions.get(zone_id, 1)
    try:
        await websocket.send_json(
            {
                "event_type": "stream.hello",
                "zone_id": zone_id,
                "requires_snapshot": True,
                "reason": "snapshot_first_on_connect_and_reconnect",
                "cursor": current_version,
                "snapshot_version": current_version,
                "client_cursor": cursor,
                "client_snapshot_version": snapshot_version,
            }
        )
        while True:
            event = await queue.get()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        bus.unsubscribe(zone_id, queue)


@app.post("/ingest/{source}", status_code=202)
async def ingest(source: str, payload: dict[str, Any], _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    try:
        telemetry = adapt(source, payload)
    except (KeyError, ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    accepted, reason, event = repo.ingest(source, payload, telemetry)
    if event:
        await bus.publish(telemetry.identity.zone_id, event)
    return {"accepted": accepted, "reason": reason, "aircraft_id": telemetry.identity.aircraft_id, "zone_id": telemetry.identity.zone_id, "cursor": event.get("cursor") if event else repo.zone_versions.get(telemetry.identity.zone_id)}


@app.get("/aircraft/{aircraft_id}/track")
def track(
    aircraft_id: str,
    since: str | None = Query(default=None, description="Inclusive observed_at lower bound, ISO-8601"),
    until: str | None = Query(default=None, description="Inclusive observed_at upper bound, ISO-8601"),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        return repo.track(aircraft_id, _parse_dt(since), _parse_dt(until), limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="invalid datetime query") from exc


@app.get("/sources/health")
def sources_health() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    sources: dict[str, dict[str, Any]] = {}
    for item in repo.latest_state.values():
        source = item.source.profile.lower()
        current = sources.setdefault(source, {"source": source, "status": "ONLINE", "last_observed_at": None, "aircraft_count": 0})
        freshness = repo.freshness(item)
        current["aircraft_count"] += 1
        current["last_observed_at"] = max(filter(None, [current["last_observed_at"], item.envelope.observed_at_utc.isoformat()]))
        if freshness.value == "OFFLINE":
            current["status"] = "OFFLINE"
        elif freshness.value == "STALE" and current["status"] != "OFFLINE":
            current["status"] = "STALE"
    return {
        "generated_at": now.isoformat(),
        "profiles": ["dji", "mavlink", "parrot", "tracker"],
        "sources": list(sources.values()),
        "mqtt": {"keep_alive_s": 10, "heartbeat_s": 5, "reconnect_backoff_s": [1, 2, 4, 8], "lwt_offline": True},
    }


@app.get("/overlap-candidates")
def overlap_candidates(zone_id: str | None = None) -> dict[str, Any]:
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "zone_id": zone_id, "candidates": repo.overlaps(zone_id)}


@app.get("/events")
def events(zone_id: str | None = None, limit: int = Query(default=200, ge=1, le=1000)) -> dict[str, Any]:
    items = repo.quality_events + list(repo.coordination_requests.values())
    if zone_id:
        items = [item for item in items if item.get("zone_id") in {None, zone_id}]
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "events": items[-limit:]}


@app.get("/coordination-requests")
def coordination_requests() -> list[dict[str, Any]]:
    return list(repo.coordination_requests.values())


@app.get("/coordination-requests/{request_id}/audit")
def coordination_audit(request_id: str) -> list[dict[str, Any]]:
    if request_id not in repo.coordination_requests:
        raise HTTPException(status_code=404, detail="request not found")
    return repo.coordination_requests[request_id].get("audit", [])


@app.get("/admin/outbox")
def outbox(_actor: dict[str, Any] = Depends(require_dev_role)) -> list[dict[str, Any]]:
    return repo.outbound_outbox


@app.post("/admin/outbox/{outbox_id}/dispatch")
def dispatch_outbox(outbox_id: str, body: dict[str, Any], _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    try:
        return repo.dispatch_outbox(outbox_id, body.get("outcome", "ACK"))
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail="outbox record not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/coordination-requests/{request_id}/revalidation")
def revalidation(request_id: str) -> list[dict[str, Any]]:
    if request_id not in repo.revalidation_results:
        raise HTTPException(status_code=404, detail="request not found")
    return repo.revalidation_results[request_id]


@app.post("/coordination-requests/{request_id}/responses")
def coordination_response(request_id: str, response: dict[str, Any], _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    if request_id not in repo.coordination_requests:
        raise HTTPException(status_code=404, detail="request not found")
    try:
        return repo.operator_response(request_id, response)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/mock/operator/webhook")
def mock_webhook_receiver(envelope: dict[str, Any]) -> dict[str, Any]:
    """Mock receiver for bidirectional contract tests; no real operator call occurs."""
    request_id = envelope.get("request_id")
    if request_id not in repo.coordination_requests:
        raise HTTPException(status_code=404, detail="request_id not found")
    message_type = envelope.get("message_type", "coordination_response")
    try:
        if message_type == "coordination_response":
            result = repo.operator_response(request_id, envelope)
        elif message_type == "flight_intent_revision":
            result = repo.add_revision(envelope.get("operation_id", ""), envelope)
        else:
            raise ValueError("unsupported message_type")
    except (ValueError, StopIteration) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ack": True, "request_id": request_id, "message_id": envelope.get("message_id"), "result": result}


@app.post("/mock/mqtt/{operator_id}/coordination")
def mock_mqtt_receiver(operator_id: str, envelope: dict[str, Any]) -> dict[str, Any]:
    """MQTT outbound loopback.  The topic owner must match the request target."""
    request_id = envelope.get("request_id")
    request = repo.coordination_requests.get(request_id)
    if not request or request["target_operator_id"] != operator_id:
        raise HTTPException(status_code=404, detail="operator/request not found")
    return mock_webhook_receiver(envelope)


@app.get("/mock/operators/{operator_id}/flight-intents")
def mock_incremental_revisions(operator_id: str, cursor: int = 0) -> dict[str, Any]:
    records = [item for item in repo.mock_revision_feed if item["operator_id"] == operator_id]
    return {"operator_id": operator_id, "cursor": len(records), "next_cursor": len(records), "items": records[cursor:]}


@app.post("/flight-intents/{operation_id}/revisions")
def flight_revision(operation_id: str, body: dict[str, Any], _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    try:
        return repo.add_revision(operation_id, body)
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail="operation not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/flight-intents/{operation_id}/revalidate")
def flight_revalidate(operation_id: str, body: dict[str, Any], _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    delay = int(body.get("delay_minutes", 0))
    target = next((i for i in repo.intents if i.operation_id == operation_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="operation not found")
    from app.coordination.engine import revalidate_delay

    return revalidate_delay(target, delay, repo.intents, {"horizontal_m": settings.overlap_horizontal_m, "vertical_m": settings.overlap_vertical_m, "time_window_s": settings.overlap_time_window_seconds}, settings.rule_version)


@app.get("/scenarios")
def scenarios() -> list[dict[str, Any]]:
    return repo.scenario_list()


@app.post("/scenarios/{scenario_id}/reset")
def reset_scenario(scenario_id: str, _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    repo.reset()
    try:
        return repo.scenario_set(scenario_id, "RESET")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="scenario not found") from exc


@app.post("/scenarios/{scenario_id}/start")
async def start_scenario(scenario_id: str, _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    try:
        scenario = repo.scenario_set(scenario_id, "RUNNING")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="scenario not found") from exc
    # A scenario is a continuous virtual feed.  Repeated start requests must
    # not create multiple one-second publishers for the same scenario.
    task = getattr(app.state, "scenario_tasks", {}).get(scenario_id)
    if task is None or task.done():
        if not hasattr(app.state, "scenario_tasks"):
            app.state.scenario_tasks = {}
        app.state.scenario_tasks[scenario_id] = asyncio.create_task(_tick(scenario_id, scenario["zone_id"]))
    return scenario


@app.post("/scenarios/{scenario_id}/stop")
def stop_scenario(scenario_id: str, _actor: dict[str, Any] = Depends(require_dev_role)) -> dict[str, Any]:
    try:
        return repo.scenario_set(scenario_id, "STOPPED")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="scenario not found") from exc


async def _tick(scenario_id: str, zone_id: str) -> None:
    """Publish the virtual zone feed at the configured one-second cadence."""
    while repo.scenarios.get(scenario_id, {}).get("status") == "RUNNING":
        now = datetime.now(timezone.utc)
        for item in list(repo.latest_state.values()):
            if item.identity.zone_id == zone_id:
                item.envelope.observed_at_utc = now
                item.envelope.received_at_utc = now
                event = repo.delta_event(item)
                await bus.publish(zone_id, event)
        await asyncio.sleep(1)
