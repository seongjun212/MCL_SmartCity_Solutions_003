from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app, repo


client = TestClient(app)
HEADERS = {"x-mcl-role": "developer"}
REQUEST = "CR-A-B-001"


def setup_function() -> None:
    repo.reset()


def test_outbox_ack_timeout_5xx_retry_and_duplicate_ack_are_auditable() -> None:
    outbox = client.get("/admin/outbox", headers=HEADERS).json()[0]
    timeout = client.post(f"/admin/outbox/{outbox['outbox_id']}/dispatch", json={"outcome": "TIMEOUT"}, headers=HEADERS)
    assert timeout.json()["delivery_status"] == "RETRY_PENDING"
    failed = client.post(f"/admin/outbox/{outbox['outbox_id']}/dispatch", json={"outcome": "5XX"}, headers=HEADERS)
    assert failed.json()["attempt_count"] == 2
    ack = client.post(f"/admin/outbox/{outbox['outbox_id']}/dispatch", json={"outcome": "ACK"}, headers=HEADERS)
    assert ack.json()["delivery_status"] == "ACKED"
    duplicate = client.post(f"/admin/outbox/{outbox['outbox_id']}/dispatch", json={"outcome": "ACK"}, headers=HEADERS)
    assert duplicate.json()["delivery_status"] == "ACKED"
    actions = [item["action"] for item in client.get(f"/coordination-requests/{REQUEST}/audit").json()]
    assert "outbound_retry_scheduled" in actions and "duplicate_ack_ignored" in actions


def test_webhook_mqtt_idempotency_planned_is_not_resolved_and_revision_passes() -> None:
    response = {"message_type": "coordination_response", "request_id": REQUEST, "message_id": "response-1", "decision": "REFLECT_PLANNED"}
    first = client.post("/mock/mqtt/OP-B/coordination", json=response)
    assert first.status_code == 200
    assert first.json()["result"]["status"] == "REFLECT_PLANNED"
    duplicate = client.post("/mock/operator/webhook", json=response)
    assert duplicate.json()["result"]["idempotent"] is True
    request = client.get("/coordination-requests").json()[0]
    assert request["resolution_status"] == "REFLECT_PLANNED"
    revision = client.post("/mock/operator/webhook", json={"message_type": "flight_intent_revision", "request_id": REQUEST, "operation_id": "OP-B-FLIGHT-B", "message_id": "revision-4m", "delay_minutes": 4})
    assert revision.status_code == 200
    assert revision.json()["result"]["coordination_status"] == "RESOLVED"
    feed = client.get("/mock/operators/OP-B/flight-intents?cursor=0").json()
    assert len(feed["items"]) == 1


def test_revision_with_remaining_or_new_overlap_requires_recoordination_and_audit_matches() -> None:
    client.post("/mock/operator/webhook", json={"message_type": "coordination_response", "request_id": REQUEST, "message_id": "delayed-response", "decision": "SELF_REVISION_SUBMITTED"})
    revision = client.post("/mock/operator/webhook", json={"message_type": "flight_intent_revision", "request_id": REQUEST, "operation_id": "OP-B-FLIGHT-B", "message_id": "revision-2m", "delay_minutes": 2})
    assert revision.json()["result"]["coordination_status"] == "RECOORDINATION_REQUIRED"
    request = client.get("/coordination-requests").json()[0]
    assert request["final_revalidation"]["status"] == "FAILED"
    actions = [item["action"] for item in client.get(f"/coordination-requests/{REQUEST}/audit").json()]
    assert actions[-1] == "full_snapshot_revalidation_completed"
