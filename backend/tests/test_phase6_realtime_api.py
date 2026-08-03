from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app, repo


client = TestClient(app)


def setup_function() -> None:
    repo.reset()


def mock_payload(aircraft_id: str = "DR-T-01", zone_id: str = "ZONE-A", observed_at: datetime | None = None, sequence: int = 10) -> dict:
    observed = observed_at or datetime.now(timezone.utc)
    return {
        "message_id": f"msg-{aircraft_id}-{sequence}-{int(observed.timestamp())}",
        "observed_at": observed.isoformat(),
        "sequence": sequence,
        "aircraft_id": aircraft_id,
        "operation_id": f"OP-{aircraft_id}",
        "mission_id": f"M-{aircraft_id}",
        "zone_id": zone_id,
        "lat": 35.179,
        "lon": 128.938,
        "altitude_m": 80,
        "ground_speed_mps": 8,
        "connection_state": "ONLINE",
    }


def test_snapshot_schema_contains_required_browser_state() -> None:
    response = client.get("/zones/ZONE-A/snapshot")
    assert response.status_code == 200
    body = response.json()
    for key in ["snapshot_version", "cursor", "zone", "operators", "aircraft", "missions", "plan_paths", "latest_state", "quality", "freshness", "last_normal_observed_at"]:
        assert key in body
    assert body["zone"]["boundary"]
    assert body["zone"]["map_settings"]["coordinate_order"] == "lat_lon"
    assert len(body["aircraft"]) >= 3


def test_zone_change_isolated_between_snapshots() -> None:
    payload = mock_payload(aircraft_id="DR-ZB-99", zone_id="ZONE-B")
    response = client.post("/ingest/op-a", json=payload, headers={"x-mcl-role": "developer"})
    assert response.status_code == 202
    assert "DR-ZB-99" not in client.get("/zones/ZONE-A/snapshot").json()["latest_state"]
    assert "DR-ZB-99" in client.get("/zones/ZONE-B/snapshot").json()["latest_state"]


def test_recent_track_time_range_query() -> None:
    first = datetime.now(timezone.utc) + timedelta(seconds=1)
    second = first + timedelta(seconds=2)
    client.post("/ingest/op-a", json=mock_payload("DR-RANGE-01", observed_at=first, sequence=1), headers={"x-mcl-role": "developer"})
    client.post("/ingest/op-a", json=mock_payload("DR-RANGE-01", observed_at=second, sequence=2), headers={"x-mcl-role": "developer"})
    response = client.get(f"/aircraft/DR-RANGE-01/track?since={(second - timedelta(milliseconds=1)).isoformat()}")
    assert response.status_code == 200
    track = response.json()["track"]
    assert len(track) == 1
    assert track[0]["envelope"]["sequence"] == 2


def test_websocket_delta_has_server_timestamps_without_rendered_at() -> None:
    with client.websocket_connect("/zones/ZONE-A/stream") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "stream.hello"
        assert hello["requires_snapshot"] is True
        payload = mock_payload("DR-WS-01", observed_at=datetime.now(timezone.utc) + timedelta(seconds=1), sequence=1)
        assert client.post("/ingest/op-a", json=payload, headers={"x-mcl-role": "developer"}).status_code == 202
        delta = ws.receive_json()
        assert delta["event_type"] == "telemetry.delta"
        for key in ["observed_at", "received_at", "processed_at", "published_at", "cursor", "snapshot_version"]:
            assert key in delta
        assert "rendered_at" not in delta


def test_reconnect_requires_snapshot_resync_with_client_cursor() -> None:
    old_cursor = client.get("/zones/ZONE-A/snapshot").json()["cursor"]
    client.post("/ingest/op-a", json=mock_payload("DR-RECON-01", observed_at=datetime.now(timezone.utc) + timedelta(seconds=1), sequence=1), headers={"x-mcl-role": "developer"})
    latest = client.get("/zones/ZONE-A/snapshot").json()
    assert latest["cursor"] > old_cursor
    with client.websocket_connect(f"/zones/ZONE-A/stream?cursor={old_cursor}") as ws:
        hello = ws.receive_json()
        assert hello["requires_snapshot"] is True
        assert hello["client_cursor"] == old_cursor
        assert hello["cursor"] == latest["cursor"]


def test_stale_and_offline_freshness_are_exposed() -> None:
    stale = repo.latest_state["DR-A-01"]
    stale.envelope.observed_at_utc = datetime.now(timezone.utc) - timedelta(seconds=60)
    offline = repo.latest_state["DR-B-01"]
    offline.status.connection_state = "OFFLINE"
    snapshot = client.get("/zones/ZONE-A/snapshot").json()
    assert snapshot["latest_state"]["DR-A-01"]["freshness"] == "STALE"
    assert snapshot["latest_state"]["DR-B-01"]["freshness"] == "OFFLINE"


def test_invalid_and_quarantined_are_not_rendered_as_latest() -> None:
    first = datetime.now(timezone.utc) + timedelta(seconds=5)
    old = first - timedelta(seconds=1)
    client.post("/ingest/op-a", json=mock_payload("DR-Q-01", observed_at=first, sequence=2), headers={"x-mcl-role": "developer"})
    old_payload = mock_payload("DR-Q-01", observed_at=old, sequence=1)
    old_payload["message_id"] = "old-quarantine"
    old_response = client.post("/ingest/op-a", json=old_payload, headers={"x-mcl-role": "developer"})
    assert old_response.json()["reason"] == "quarantined"
    invalid = mock_payload("DR-BAD-01", observed_at=datetime.now(timezone.utc) + timedelta(seconds=1), sequence=1)
    invalid["lat"] = None
    invalid_response = client.post("/ingest/op-a", json=invalid, headers={"x-mcl-role": "developer"})
    assert invalid_response.json()["reason"] == "invalid"
    snapshot = client.get("/zones/ZONE-A/snapshot").json()
    assert snapshot["latest_state"]["DR-Q-01"]["envelope"]["sequence"] == 2
    assert "DR-BAD-01" not in snapshot["latest_state"]


def test_15_aircraft_baseline_and_one_second_scenario_tick() -> None:
    snapshots = [client.get(f"/zones/{zone['zone_id']}/snapshot").json() for zone in client.get("/zones").json()]
    aircraft_ids = [aircraft["aircraft_id"] for snapshot in snapshots for aircraft in snapshot["aircraft"]]
    assert len(set(aircraft_ids)) >= 15
    assert len(aircraft_ids) == len(set(aircraft_ids))
    response = client.post("/scenarios/abc-revalidation/start", headers={"x-mcl-role": "admin"})
    assert response.status_code == 200
    assert response.json()["tick_seconds"] == 1
    assert response.json()["status"] == "RUNNING"


def test_openapi_and_implemented_paths_match_contract_decisions() -> None:
    generated_paths = set(app.openapi()["paths"])
    required = {"/health", "/zones", "/zones/{zone_id}/snapshot", "/ingest/{source}", "/aircraft/{aircraft_id}/track", "/sources/health", "/events", "/overlap-candidates", "/scenarios", "/scenarios/{scenario_id}/start", "/scenarios/{scenario_id}/stop", "/scenarios/{scenario_id}/reset"}
    assert required <= generated_paths
    assert "/ws/zones/{zone_id}" not in generated_paths
    assert "/ingest/telemetry" not in generated_paths
