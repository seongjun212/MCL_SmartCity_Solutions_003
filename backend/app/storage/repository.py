from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from app.canonical.schemas import CanonicalTelemetry, Freshness, Validity
from app.config import settings
from app.coordination.engine import FlightIntent, detect_overlaps, revalidate_delay


# These records deliberately remain transport-neutral.  The Phase 1 mock stores
# only coordination metadata, never a command, waypoint, or another operator's
# detailed route.
COORDINATION_STATES = {
    "PROPOSED", "OPERATOR_REVIEW", "REFLECT_PLANNED", "REFLECT_UNAVAILABLE",
    "SELF_REVISION_SUBMITTED", "REVISION_RECEIVED", "REVALIDATING", "RESOLVED",
    "RECOORDINATION_REQUIRED",
}


class Repository:
    def __init__(self) -> None:
        self.raw_events: list[dict[str, Any]] = []
        self.canonical_events: list[CanonicalTelemetry] = []
        self.latest_state: dict[str, CanonicalTelemetry] = {}
        self.message_ids: set[str] = set()
        self.last_sequence: dict[str, int] = {}
        self.quality_events: list[dict[str, Any]] = []
        self.coordination_requests: dict[str, dict[str, Any]] = {}
        self.revalidation_results: dict[str, list[dict[str, Any]]] = {}
        self.outbound_outbox: list[dict[str, Any]] = []
        self.coordination_responses: list[dict[str, Any]] = []
        self.coordination_message_ids: set[str] = set()
        self.audit_log: list[dict[str, Any]] = []
        self.mock_revision_feed: list[dict[str, Any]] = []
        self.zone_versions: dict[str, int] = {}
        self.zone_event_log: dict[str, list[dict[str, Any]]] = {}
        self.scenarios: dict[str, dict[str, Any]] = {}
        self.reset()

    def reset(self) -> None:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.zones = [
            {"zone_id": "ZONE-A", "name": "Virtual Zone A", "center": [35.1796, 128.9382], "boundary": [[35.176, 128.934], [35.184, 128.934], [35.184, 128.944], [35.176, 128.944]]},
            {"zone_id": "ZONE-B", "name": "Virtual Zone B", "center": [35.171, 128.95], "boundary": [[35.168, 128.946], [35.176, 128.946], [35.176, 128.956], [35.168, 128.956]]},
            {"zone_id": "ZONE-C", "name": "Virtual Zone C", "center": [35.188, 128.925], "boundary": [[35.184, 128.92], [35.192, 128.92], [35.192, 128.932], [35.184, 128.932]]},
        ]
        self.operators = [{"operator_id": "OP-A", "name": "Operator A"}, {"operator_id": "OP-B", "name": "Operator B"}, {"operator_id": "OP-C", "name": "Operator C"}]
        self.intents = _seed_intents(now)
        self.latest_state = {}
        self.raw_events = []
        self.canonical_events = []
        self.message_ids = set()
        self.last_sequence = {}
        self.quality_events = []
        self.coordination_requests = {}
        self.revalidation_results = {}
        self.outbound_outbox = []
        self.coordination_responses = []
        self.coordination_message_ids = set()
        self.audit_log = []
        self.mock_revision_feed = []
        self.zone_versions = {zone["zone_id"]: 1 for zone in self.zones}
        self.zone_event_log = {zone["zone_id"]: [] for zone in self.zones}
        self.scenarios = {
            "abc-revalidation": {
                "scenario_id": "abc-revalidation",
                "name": "A-B-C revalidation fixture",
                "zone_id": "ZONE-A",
                "status": "STOPPED",
                "tick_seconds": 1,
                "updated_at": now.isoformat(),
            }
        }
        self._seed_latest(now)
        self.build_coordination()

    def _seed_latest(self, now: datetime) -> None:
        from app.canonical.schemas import Altitude, Energy, Envelope, Identity, Motion, Position, Quality, Source, Status

        for intent in self.intents:
            lat, lon = intent.route[0]
            item = CanonicalTelemetry(
                envelope=Envelope(message_id=f"seed-{intent.aircraft_id}", observed_at_utc=now, received_at_utc=now, sequence=1),
                source=Source(source_type="FIXTURE", vendor="MCL", profile="Fixture", protocol="internal", source_device_id=intent.aircraft_id),
                identity=Identity(operator_id=intent.operator_id, aircraft_id=intent.aircraft_id, operation_id=intent.operation_id, mission_id=f"M-{intent.operation_id}", zone_id=intent.zone_id),
                position=Position(lat_deg=lat, lon_deg=lon, altitude=Altitude(value_m=intent.altitude_m, reference=intent.altitude_ref), accuracy_m=3),
                motion=Motion(ground_speed_mps=8, vertical_speed_mps=0, heading_deg=90),
                status=Status(operation_state=intent.state, raw_state=intent.state, connection_state="ONLINE"),
                energy=Energy(remaining_pct=82),
                quality=Quality(validity=Validity.VALID, age_ms=0, warnings=[], transforms=["fixture_seed"]),
            )
            self.latest_state[intent.aircraft_id] = item

    def ingest(self, source_name: str, payload: dict[str, Any], telemetry: CanonicalTelemetry) -> tuple[bool, str, dict[str, Any] | None]:
        received_at = telemetry.envelope.received_at_utc or datetime.now(timezone.utc)
        processed_at = datetime.now(timezone.utc)
        self.raw_events.append({"source": source_name, "payload": payload, "received_at": received_at.isoformat()})
        mid = telemetry.envelope.message_id
        aircraft_id = telemetry.identity.aircraft_id
        zone_id = telemetry.identity.zone_id
        if mid in self.message_ids:
            self._quality_event(aircraft_id, zone_id, "duplicate_message_id", {"message_id": mid})
            return False, "duplicate", None
        self.message_ids.add(mid)
        seq = telemetry.envelope.sequence
        last_seq = self.last_sequence.get(aircraft_id)
        if seq is not None and last_seq is not None and seq <= last_seq:
            self.canonical_events.append(telemetry)
            telemetry.quality.validity = Validity.QUARANTINED
            telemetry.quality.warnings.append("out_of_order_sequence")
            self._quality_event(aircraft_id, zone_id, "out_of_order_sequence", {"sequence": seq})
            return False, "quarantined", None
        current = self.latest_state.get(aircraft_id)
        if current and telemetry.envelope.observed_at_utc <= current.envelope.observed_at_utc:
            self.canonical_events.append(telemetry)
            telemetry.quality.validity = Validity.QUARANTINED
            telemetry.quality.warnings.append("older_than_latest_observation")
            self._quality_event(aircraft_id, zone_id, "older_than_latest_observation", {"observed_at": telemetry.envelope.observed_at_utc.isoformat()})
            return False, "quarantined", None
        invalid = self._invalid_reason(telemetry)
        if invalid:
            telemetry.quality.validity = Validity.INVALID
            telemetry.quality.warnings.append(invalid)
            self.canonical_events.append(telemetry)
            self._quality_event(aircraft_id, zone_id, invalid, {})
            return False, "invalid", None
        self.canonical_events.append(telemetry)
        if seq is not None:
            self.last_sequence[aircraft_id] = seq
        self.latest_state[aircraft_id] = telemetry
        return True, "accepted", self.delta_event(telemetry, processed_at)

    def delta_event(self, telemetry: CanonicalTelemetry, processed_at: datetime | None = None) -> dict[str, Any]:
        zone_id = telemetry.identity.zone_id
        version = self._bump_zone(zone_id)
        processed = processed_at or datetime.now(timezone.utc)
        event = {
            "event_id": f"evt-{version}-{uuid4()}",
            "event_type": "telemetry.delta",
            "zone_id": zone_id,
            "cursor": version,
            "snapshot_version": version,
            "observed_at": telemetry.envelope.observed_at_utc.isoformat(),
            "received_at": telemetry.envelope.received_at_utc.isoformat(),
            "processed_at": processed.isoformat(),
            "published_at": datetime.now(timezone.utc).isoformat(),
            "payload": {"aircraft_id": telemetry.identity.aircraft_id, "latest_state": self._latest_state_payload(telemetry)},
        }
        self.zone_event_log.setdefault(zone_id, []).append(event)
        self.zone_event_log[zone_id] = self.zone_event_log[zone_id][-500:]
        return event

    def _bump_zone(self, zone_id: str) -> int:
        self.zone_versions[zone_id] = self.zone_versions.get(zone_id, 0) + 1
        return self.zone_versions[zone_id]

    def _quality_event(self, aircraft_id: str, zone_id: str, reason: str, detail: dict[str, Any]) -> None:
        self.quality_events.append(
            {
                "event_id": f"qe-{uuid4()}",
                "event_type": "quality.event",
                "aircraft_id": aircraft_id,
                "zone_id": zone_id,
                "reason": reason,
                "detail": detail,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    def _invalid_reason(self, item: CanonicalTelemetry) -> str | None:
        lat = item.position.lat_deg
        lon = item.position.lon_deg
        if not item.identity.aircraft_id or not item.identity.operator_id:
            return "missing_identity"
        if lat is None or lon is None:
            return "missing_coordinate"
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return "invalid_coordinate"
        return None

    def freshness(self, item: CanonicalTelemetry) -> Freshness:
        if item.status.connection_state == "OFFLINE":
            return Freshness.OFFLINE
        age = (datetime.now(timezone.utc) - item.envelope.observed_at_utc).total_seconds()
        if age >= settings.stale_seconds:
            return Freshness.STALE
        if age >= settings.delayed_seconds:
            return Freshness.DELAYED
        return Freshness.LIVE

    def snapshot(self, zone_id: str) -> dict[str, Any]:
        zone = self.zone(zone_id)
        version = self.zone_versions.get(zone_id, 1)
        aircraft = []
        latest_state: dict[str, Any] = {}
        last_normal: str | None = None
        for item in self.latest_state.values():
            if item.identity.zone_id == zone_id and item.quality.validity not in {Validity.INVALID, Validity.QUARANTINED}:
                data = self._latest_state_payload(item)
                latest_state[item.identity.aircraft_id] = data
                aircraft.append(
                    {
                        "aircraft_id": item.identity.aircraft_id,
                        "operator_id": item.identity.operator_id,
                        "operation_id": item.identity.operation_id,
                        "mission_id": item.identity.mission_id,
                        "latest_state": data,
                    }
                )
                if item.quality.validity == Validity.VALID and self.freshness(item) in {Freshness.LIVE, Freshness.DELAYED}:
                    observed = item.envelope.observed_at_utc.isoformat()
                    last_normal = observed if last_normal is None or observed > last_normal else last_normal
        intents = [intent_to_dict(i) for i in self.intents if i.zone_id == zone_id]
        return {
            "snapshot_id": f"{zone_id}-{version}",
            "snapshot_version": version,
            "cursor": version,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "zone": {
                **zone,
                "map_settings": {"center": zone["center"], "zoom": 14, "min_zoom": 12, "max_zoom": 19, "coordinate_order": "lat_lon"},
            },
            "operators": self.operators,
            "aircraft": aircraft,
            "missions": intents,
            "flight_intents": intents,
            "plan_paths": [{"operation_id": i["operation_id"], "aircraft_id": i["aircraft_id"], "operator_id": i["operator_id"], "route": i["route"], "altitude_m": i["altitude_m"], "starts_at": i["starts_at"], "ends_at": i["ends_at"]} for i in intents],
            "latest_state": latest_state,
            "quality": {"excluded_validity": ["INVALID", "QUARANTINED"], "stale_seconds": settings.stale_seconds, "delayed_seconds": settings.delayed_seconds},
            "freshness": {aircraft_id: state["freshness"] for aircraft_id, state in latest_state.items()},
            "last_normal_observed_at": last_normal,
            "overlap_candidates": self.overlaps(zone_id),
            "coordination_requests": list(self.coordination_requests.values()),
            "threshold_notice": "Virtual PoC thresholds only; not a flight-safety or legal approval basis.",
            "render_contract": {"requires_snapshot_after_ws_reconnect": True, "browser_interpolation_is_not_persisted": True},
        }

    def _latest_state_payload(self, item: CanonicalTelemetry) -> dict[str, Any]:
        data = item.model_dump(mode="json")
        freshness = self.freshness(item)
        data["freshness"] = freshness
        data["quality_summary"] = {"validity": item.quality.validity, "warnings": item.quality.warnings, "age_ms": item.quality.age_ms}
        data["last_normal_observed_at"] = item.envelope.observed_at_utc.isoformat() if item.quality.validity == Validity.VALID and freshness in {Freshness.LIVE, Freshness.DELAYED} else None
        return data

    def zone(self, zone_id: str) -> dict[str, Any]:
        for zone in self.zones:
            if zone["zone_id"] == zone_id:
                return zone
        raise KeyError(zone_id)

    def track(self, aircraft_id: str, since: datetime | None = None, until: datetime | None = None, limit: int = 200) -> dict[str, Any]:
        points = [e for e in self.canonical_events if e.identity.aircraft_id == aircraft_id and e.quality.validity not in {Validity.INVALID, Validity.QUARANTINED}]
        if aircraft_id in self.latest_state:
            current = self.latest_state[aircraft_id]
            if current not in points:
                points.append(current)
        if since:
            points = [e for e in points if e.envelope.observed_at_utc >= since]
        if until:
            points = [e for e in points if e.envelope.observed_at_utc <= until]
        points.sort(key=lambda e: e.envelope.observed_at_utc, reverse=True)
        return {"aircraft_id": aircraft_id, "track": [self._latest_state_payload(e) for e in points[:limit]], "since": since.isoformat() if since else None, "until": until.isoformat() if until else None}

    def overlaps(self, zone_id: str | None = None) -> list[dict[str, Any]]:
        intents = [i for i in self.intents if i.state in {"ACTIVE", "SCHEDULED"} and (zone_id is None or i.zone_id == zone_id)]
        return detect_overlaps(intents, settings.overlap_horizontal_m, settings.overlap_vertical_m, settings.overlap_time_window_seconds, settings.rule_version)

    def build_coordination(self) -> None:
        target = next(i for i in self.intents if i.operation_id == "OP-B-FLIGHT-B")
        thresholds = {"horizontal_m": settings.overlap_horizontal_m, "vertical_m": settings.overlap_vertical_m, "time_window_s": settings.overlap_time_window_seconds}
        first = revalidate_delay(target, 2, self.intents, thresholds, settings.rule_version)
        second = revalidate_delay(target, 4, self.intents, thresholds, settings.rule_version)
        request = {
            "request_id": "CR-A-B-001",
            "overlap_candidate_id": "OC-OP-A-FLIGHT-A-OP-B-FLIGHT-B",
            "status": "PROPOSED",
            "target_operation_id": target.operation_id,
            "target_operator_id": target.operator_id,
            "event_evidence": {"overlap_candidate_id": "OC-OP-A-FLIGHT-A-OP-B-FLIGHT-B", "rule_version": settings.rule_version, "source": "4d_overlap"},
            "recommendations": [
                {"recommendation_id": "REC-B-DELAY-2M", "type": "DEPARTURE_DELAY", "delay_minutes": 2, "status": first["status"], "visible_to_operator": False, "blocked_reason": "B-C overlap remains"},
                {"recommendation_id": "REC-B-DELAY-4M", "type": "DEPARTURE_DELAY", "delay_minutes": 4, "status": "PASSED", "visible_to_operator": True, "snapshot_id": second["snapshot_id"], "checked_at": second["checked_at"], "rule_version": second["rule_version"], "checked_operation_count": second["checked_operation_count"]},
                {"recommendation_id": "REC-B-REROUTE-INFO", "type": "REROUTE_REQUIRED", "status": "INFO_ONLY", "visible_to_operator": True, "risk_segment": "ZONE-A crossing fixture segment", "risk_time": "fixture window", "affected_altitude_range_m": [90, 110], "message": "Operator coordination is required; alternate route coordinates are not generated in Phase 1."},
            ],
            "operator_response_status": "PENDING",
            "resolution_status": "PROPOSED",
            "audit": [],
        }
        self.coordination_requests[request["request_id"]] = request
        self.revalidation_results[request["request_id"]] = [_public_revalidation(first), _public_revalidation(second)]
        self._audit(request["request_id"], "PROPOSED", "event_and_recommendations_linked", {"recommendation_ids": [r["recommendation_id"] for r in request["recommendations"]]})
        self.enqueue_outbound(request["request_id"])

    def operator_response(self, request_id: str, response: dict[str, Any]) -> dict[str, Any]:
        req = self.coordination_requests[request_id]
        message_id = response.get("message_id")
        if not message_id:
            raise ValueError("message_id is required")
        if message_id in self.coordination_message_ids:
            return {**req, "idempotent": True}
        decision = response.get("decision", "REFLECT_PLANNED")
        if decision not in {"REFLECT_PLANNED", "REFLECT_UNAVAILABLE", "SELF_REVISION_SUBMITTED"}:
            raise ValueError("unsupported coordination decision")
        self.coordination_message_ids.add(message_id)
        req["status"] = decision
        req["operator_response_status"] = decision
        req["resolution_status"] = decision
        record = {"request_id": request_id, "message_id": message_id, "decision": decision, "received_at": datetime.now(timezone.utc).isoformat(), "comment": response.get("comment")}
        self.coordination_responses.append(record)
        self._audit(request_id, decision, "operator_response_received", {"message_id": message_id})
        # REFLECT_PLANNED is an intention, explicitly not a resolved result.
        return req

    def add_revision(self, operation_id: str, body: dict[str, Any]) -> dict[str, Any]:
        old = next(i for i in self.intents if i.operation_id == operation_id)
        request_id = body.get("request_id") or next((key for key, req in self.coordination_requests.items() if req["target_operation_id"] == operation_id), None)
        message_id = body.get("message_id")
        if not request_id or request_id not in self.coordination_requests:
            raise ValueError("matching request_id is required")
        if not message_id:
            raise ValueError("message_id is required")
        if message_id in self.coordination_message_ids:
            return {"idempotent": True, "request_id": request_id, "operation_id": operation_id}
        self.coordination_message_ids.add(message_id)
        delay = int(body.get("delay_minutes", 4))
        from app.coordination.engine import apply_delay

        new_intent = apply_delay(old, delay)
        self.intents = [new_intent if i.operation_id == operation_id else i for i in self.intents]
        req = self.coordination_requests[request_id]
        req["status"] = "REVISION_RECEIVED"
        req["resolution_status"] = "REVISION_RECEIVED"
        revision = intent_to_dict(new_intent)
        revision["request_id"] = request_id
        revision["message_id"] = message_id
        self.mock_revision_feed.append(revision)
        self._audit(request_id, "REVISION_RECEIVED", "flight_intent_revision_received", {"message_id": message_id, "revision": new_intent.revision})
        # A fresh complete active/scheduled snapshot is mandatory after receipt.
        req["status"] = "REVALIDATING"
        req["resolution_status"] = "REVALIDATING"
        snapshot = self.snapshot(old.zone_id)
        final = self.overlaps(old.zone_id)
        unresolved = [o for o in final if operation_id in o["operation_ids"]]
        passed = not unresolved
        req["status"] = "RESOLVED" if passed else "RECOORDINATION_REQUIRED"
        req["resolution_status"] = req["status"]
        req["changed_revision"] = revision
        req["final_revalidation"] = {"status": "PASSED" if passed else "FAILED", "snapshot_id": snapshot["snapshot_id"], "snapshot_version": snapshot["snapshot_version"], "checked_operation_ids": [i.operation_id for i in self.intents if i.zone_id == old.zone_id and i.state in {"ACTIVE", "SCHEDULED"}], "overlaps": unresolved}
        self._audit(request_id, req["status"], "full_snapshot_revalidation_completed", {"snapshot_id": snapshot["snapshot_id"], "remaining_overlap_count": len(unresolved)})
        return {**revision, "coordination_status": req["status"], "final_revalidation": req["final_revalidation"]}

    def enqueue_outbound(self, request_id: str) -> dict[str, Any]:
        req = self.coordination_requests[request_id]
        message_id = f"out-{uuid4()}"
        payload = {"message_id": message_id, "request_id": request_id, "event_type": "coordination.request", "recommendation_types": [r["type"] for r in req["recommendations"] if r["visible_to_operator"]], "event_evidence": req["event_evidence"], "notice": "coordination only; no flight-control command or third-party route detail"}
        record = {"outbox_id": f"ob-{uuid4()}", "message_id": message_id, "request_id": request_id, "operator_id": req["target_operator_id"], "mqtt_topic": f"mcl/v1/out/{req['target_operator_id']}/coordination", "webhook_path": "/mock/operator/webhook", "payload": payload, "delivery_status": "PENDING", "attempt_count": 0, "acknowledged_at": None, "last_error": None, "created_at": datetime.now(timezone.utc).isoformat()}
        self.outbound_outbox.append(record)
        req["status"] = "OPERATOR_REVIEW"
        req["resolution_status"] = "OPERATOR_REVIEW"
        self._audit(request_id, "OPERATOR_REVIEW", "outbox_enqueued", {"outbox_id": record["outbox_id"], "message_id": message_id})
        return record

    def dispatch_outbox(self, outbox_id: str, outcome: str = "ACK") -> dict[str, Any]:
        record = next(item for item in self.outbound_outbox if item["outbox_id"] == outbox_id)
        record["attempt_count"] += 1
        outcome = outcome.upper()
        if outcome == "ACK":
            if record["delivery_status"] != "ACKED":
                record["delivery_status"] = "ACKED"
                record["acknowledged_at"] = datetime.now(timezone.utc).isoformat()
                self._audit(record["request_id"], "OPERATOR_REVIEW", "outbound_ack", {"outbox_id": outbox_id, "attempt": record["attempt_count"]})
            else:
                self._audit(record["request_id"], "OPERATOR_REVIEW", "duplicate_ack_ignored", {"outbox_id": outbox_id})
        elif outcome in {"TIMEOUT", "5XX"}:
            record["delivery_status"] = "RETRY_PENDING"
            record["last_error"] = outcome
            record["next_retry_at"] = (datetime.now(timezone.utc) + timedelta(seconds=min(60, 2 ** record["attempt_count"]))).isoformat()
            self._audit(record["request_id"], "OPERATOR_REVIEW", "outbound_retry_scheduled", {"outbox_id": outbox_id, "reason": outcome})
        else:
            raise ValueError("outcome must be ACK, TIMEOUT, or 5XX")
        return record

    def _audit(self, request_id: str, state: str, action: str, detail: dict[str, Any]) -> None:
        entry = {"audit_id": f"audit-{uuid4()}", "request_id": request_id, "state": state, "action": action, "detail": detail, "created_at": datetime.now(timezone.utc).isoformat()}
        self.audit_log.append(entry)
        if request_id in self.coordination_requests:
            self.coordination_requests[request_id].setdefault("audit", []).append(entry)

    def scenario_list(self) -> list[dict[str, Any]]:
        return list(self.scenarios.values())

    def scenario_set(self, scenario_id: str, status: str) -> dict[str, Any]:
        if scenario_id not in self.scenarios:
            raise KeyError(scenario_id)
        self.scenarios[scenario_id]["status"] = status
        self.scenarios[scenario_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self.scenarios[scenario_id]


def intent_to_dict(intent: FlightIntent) -> dict[str, Any]:
    return {
        "operation_id": intent.operation_id,
        "operator_id": intent.operator_id,
        "aircraft_id": intent.aircraft_id,
        "zone_id": intent.zone_id,
        "mission_type": intent.mission_type,
        "state": intent.state,
        "starts_at": intent.starts_at.isoformat(),
        "ends_at": intent.ends_at.isoformat(),
        "altitude_m": intent.altitude_m,
        "altitude_ref": intent.altitude_ref,
        "route": intent.route,
        "revision": intent.revision,
    }


def _public_revalidation(result: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in result.items() if key != "temporary_revision"}


def _seed_intents(now: datetime) -> list[FlightIntent]:
    base = now + timedelta(minutes=5)
    intents = [
        FlightIntent("OP-A-FLIGHT-A", "OP-A", "DR-A-01", "ZONE-A", "delivery", "ACTIVE", base, base + timedelta(minutes=2), 100, "AGL", [(35.1788, 128.937), (35.1804, 128.940)]),
        FlightIntent("OP-B-FLIGHT-B", "OP-B", "DR-B-01", "ZONE-A", "inspection", "SCHEDULED", base + timedelta(minutes=1), base + timedelta(minutes=2), 108, "AGL", [(35.1804, 128.937), (35.1789, 128.940)]),
        FlightIntent("OP-C-FLIGHT-C", "OP-C", "DR-C-01", "ZONE-A", "patrol", "SCHEDULED", base + timedelta(minutes=3), base + timedelta(minutes=4, seconds=20), 105, "AGL", [(35.1802, 128.9372), (35.179, 128.9402)]),
    ]
    zones = ["ZONE-A", "ZONE-B", "ZONE-C"]
    ops = ["OP-A", "OP-B", "OP-C"]
    missions = ["delivery", "inspection", "patrol"]
    for idx in range(12):
        zone = zones[idx % 3]
        op = ops[idx % 3]
        n = idx + 2
        lat = 35.176 + (idx % 5) * 0.0015 + (0.01 if zone == "ZONE-C" else 0)
        lon = 128.934 + (idx % 4) * 0.002 + (0.012 if zone == "ZONE-B" else 0)
        intents.append(FlightIntent(f"{op}-FLIGHT-{n:02d}", op, f"DR-{op[-1]}-{n:02d}", zone, missions[idx % 3], "ACTIVE" if idx % 2 == 0 else "SCHEDULED", base + timedelta(minutes=idx + 10), base + timedelta(minutes=idx + 13), 70 + idx * 3, "AGL", [(lat, lon), (lat + 0.001, lon + 0.001)]))
    return intents
