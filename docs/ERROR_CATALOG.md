# Error Catalog

| Code | Meaning | Phase 1 handling |
|---|---|---|
| `SCHEMA_INVALID` | Payload violates its JSON Schema. | Preserve raw input and quarantine. |
| `IDENTITY_UNKNOWN` | Operator, aircraft, operation, mission, or source cannot be mapped. | Quarantine; never invent an ID. |
| `ALTITUDE_REFERENCE_UNKNOWN` | Altitude exists but its reference is not confirmed. | Keep value/reference as supplied; WARNING and restrict 4D use. |
| `POSITION_OUT_OF_RANGE` | Latitude, longitude, or accuracy is invalid. | INVALID; exclude from latest state. |
| `DUPLICATE_MESSAGE` | Same message ID or idempotency key is received. | Preserve raw trace; do not duplicate canonical/latest state. |
| `OUT_OF_ORDER_MESSAGE` | Sequence/observed time precedes accepted latest state. | Preserve raw trace; do not regress latest state. |
| `STALE_TELEMETRY` | Data age exceeds the configured freshness threshold. | WARNING/STALE; display as non-current. |
| `SENTINEL_VALUE` | Source value is a profile-declared sentinel. | Apply profile policy, normally quarantine. |
| `AUTHENTICATION_FAILED` | Contract authentication/signature check fails. | Reject; no retry without corrected credentials. |
| `RATE_LIMITED` | Source or receiver limit is reached. | Follow contract retry/rate-limit policy. |
| `OUTBOUND_ACK_TIMEOUT` | Mock/outbound recipient did not acknowledge. | Retry through outbox and record final status. |
| `VERSION_INCOMPATIBLE` | API/schema/profile version is not in the contract. | Block activation; use approved rollback path. |

No error outcome authorizes a control command, route generation, or legal approval decision.
