# API Path Decisions

## Rule

The development plan v0.5 is the formal route source. Proposal v1.9 paths are recorded only for comparison; a similar proposal route is not implemented alongside the chosen v0.5 route. All write operations require an idempotency/message identifier, schema/API version, correlation ID, request time, and scoped actor in the eventual contract.

## Route decisions

| Capability | Proposal v1.9 | Development plan v0.5 | Formal path / Phase decision |
|---|---|---|---|
| Zone list | `GET /zones` | `GET /zones` | `GET /zones` — Phase 1. |
| Zone initial state | `GET /zones/{id}/snapshot` | same | `GET /zones/{id}/snapshot` — Phase 1. |
| Zone delta stream | `WS /ws/zones/{id}` | `WS /zones/{id}/stream` | `WS /zones/{id}/stream` — Phase 1. Do not expose the `/ws/...` alias. |
| Push ingestion | `POST /ingest/telemetry`, `POST /ingest/operator/{id}/telemetry`, `POST /ingest/operator/{id}/events` | `POST /ingest/{source}` | `POST /ingest/{source}` — mock-only Phase 1/Phase 2 permitted source. Source Profile and payload event type differentiate telemetry/status/events; no duplicate ingest routes. |
| Aircraft track | `GET /aircraft/{id}/track` | same | `GET /aircraft/{id}/track` — Phase 1. |
| Source health | `GET /integrations/operators` | `GET /sources/health` | `GET /sources/health` — Phase 1. Integration registry is not a Phase 1 public API. |
| Overlap candidates | `GET /events` / later 4D overlap route | `GET /overlap-candidates` | `GET /overlap-candidates` — Phase 1 basic candidate evidence. |
| Coordination request | `POST/PATCH /collaboration-requests` | `POST/PATCH /coordination-requests` | `/coordination-requests` naming is formal, but public write routes are Phase 3. Phase 1 uses only the internal/mock state flow. |
| FlightIntent creation/revision | same core paths, proposed as Phase 2 | `POST /operations/{id}/flight-intents`; `POST /flight-intents/{id}/revisions` | These are formal for the Phase 1 prototype contract/fixture. No external real-operator endpoint is opened. |
| FlightIntent activation | same | `POST /flight-intents/{id}/activate` | Formal Phase 2–3 only; Phase 1 does not simulate regulatory/operational activation. |
| 4D overlaps | same | `GET /flight-intents/overlaps` | Formal Phase 1 prototype read. |
| Revalidation | same | `POST /flight-intents/{id}/revalidate`; `GET /coordination-requests/{id}/revalidation` | Formal: POST is Phase 1 prototype; GET is Phase 2–3. Prototype evidence can be fixture/test output, not a second endpoint. |
| Integration subscriptions/outbox | same family | `POST /integrations/operators/{id}/subscriptions`; `GET /integrations/operators/{id}/outbox` | Formal Phase 2–3; Phase 1 uses Outbound Mock configuration/receiver only. |
| Operator response callback | `/integration-callbacks/{operator_id}` and `/responses` | `POST /integration-callbacks/{id}/responses` | `POST /integration-callbacks/{id}/responses` — Phase 2–3; Phase 1 mock only. No unsuffixed callback path. |
| Contract validation | not separately named | `POST /integrations/operators/{id}/contracts/validate`; `GET /integrations/operators/{id}/contracts/{version}` | Formal: validate is Phase 1 mock contract test; contract query is Phase 2–3. |
| Conformance | `GET /operations/{id}/conformance` (later stage) | same | Reserved for Phase 2–3; excluded from Phase 1 real-data scope. |
| Dynamic constraints | `GET /airspace/constraints` (later stage) | same | Reserved for Phase 2–3; only fixture data may exist in the Phase 1 4D prototype. |
| Replay, metrics, reports, adapter admin | proposal varies/does not define all | `POST /replay/jobs`, `GET /validation/metrics`, `GET /reports/*`, `POST /admin/adapters/*` | Retain v0.5 paths as future contracts: replay/metrics Phase 2; reports Phase 2–3; adapter administration Phase 3. Not Phase 1 public functions. |

## Non-route contracts

MQTT is the Phase 1 primary collection contract, not a REST substitute. Use MQTT 5.0 topics `mcl/v1/in/.../telemetry|status|heartbeat` and `mcl/v1/out/.../events|coordination`; browser clients receive only REST Snapshot and WebSocket Delta. Actual external operator endpoint/topic values, authentication, signing keys, and rate limits are deliberately absent until Phase 2 Integration Contract approval.

## Phase 1 implementation note

The browser deployment API keeps the formal `POST /ingest/{source}` route. The apparent `POST /ingest/telemetry` capability is represented as `POST /ingest/{source}` with `source=telemetry`, and operator mock push is represented with source values such as `op-a`, `op-b`, and `op-c`. No additional `/ingest/telemetry`, `/ingest/operator/{id}/telemetry`, `/ws/...`, or pause alias route is implemented.

Scenario control uses `GET /scenarios`, `POST /scenarios/{scenario_id}/start`, `POST /scenarios/{scenario_id}/stop`, and `POST /scenarios/{scenario_id}/reset` for status/start/stop/reset.
