# Integration Contract

`schemas/integration-contract.schema.json` is the machine-readable per-operator contract template. `secret_ref` is a vault/reference identifier only; a secret value is prohibited from this repository and contract payload.

The contract fixes the endpoint/topic and protocol, authentication, five identity mappings, field/unit/enum/null/sentinel mapping, timestamp/update/SLA, altitude reference, message ID/sequence/idempotency, retry/rate-limit/ACK, buffer/checkpoint/backfill/DLQ, API/schema version and rollback, outbound event/response/revision, and visibility/retention.

Phase 1 contracts are Mock-only. A real API, account, secret, endpoint, sandbox, or hardware connection requires Phase 2 approval and an approved operator-specific contract test.

## Phase 1 outbound coordination Mock

The Mock persists one DB outbox record per coordination request and exposes a Webhook loopback, MQTT outbound topic/loopback, and cursor-based REST FlightIntent revision feed. Delivery retries on timeout and 5xx; ACK is idempotent. Every inbound coordination response and revision requires both `request_id` and `message_id`; duplicate messages are acknowledged without changing state.

Allowed coordination states are `PROPOSED`, `OPERATOR_REVIEW`, `REFLECT_PLANNED`, `REFLECT_UNAVAILABLE`, `SELF_REVISION_SUBMITTED`, `REVISION_RECEIVED`, `REVALIDATING`, `RESOLVED`, and `RECOORDINATION_REQUIRED`. `REFLECT_PLANNED` is an expression of intent only. It cannot resolve a request: a changed FlightIntent revision must arrive and trigger a fresh complete active/scheduled-operation snapshot revalidation. Only a passing result becomes `RESOLVED`; any remaining or newly detected overlap becomes `RECOORDINATION_REQUIRED`.

Outbound payloads are coordination notices only. They contain identifiers, recommendation categories, and minimized overlap evidence; they intentionally exclude flight-control commands, waypoints, generated routes, and another operator's detailed route.
