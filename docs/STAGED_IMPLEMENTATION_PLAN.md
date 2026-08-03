# Staged Implementation Plan

This plan is ordered by development plan v0.5. Stages are gates, not authorization to skip ahead. The current task completes Stage 1 only; no implementation is started.

| Stage | Scope and completion evidence |
|---|---|
| 1. Requirements baseline | Approve the five baseline documents, Phase 1 boundary, IDs, API path decisions, and no-control rule. |
| 2. Schema, API, Integration Contract | Define Canonical v1.2, four Source Profiles, JSON/OpenAPI/AsyncAPI contracts, MQTT topics, REST/WS messages, FlightIntent prototype schemas, and Contract mock fixtures. |
| 3. Infrastructure and DB | Design/configure local Compose, Postgres/PostGIS, Mosquitto, migrations, and raw/canonical/latest/outbox/revision storage. No production HA. |
| 4. Source Profile, Adapter, Simulator | Build Profile Registry/Adapter SDK, Mock A pull, Mock B push/webhook, tracker simulator, golden fixtures, and error injection. |
| 5. MQTT collection, quality, storage | Connect MQTT 5.0 consumer, normalization, lineage, VALID/WARNING/INVALID/QUARANTINED, idempotency, freshness, and persistence. |
| 6. REST Snapshot and WebSocket | Deliver zone snapshot, Delta/reconnect contract, track/source health/overlap reads, and API/WS tests. |
| 7. Next.js and Kakao Maps | Create the virtual-zone situation board, filters, tracks, quality/freshness, and Snapshot+Delta recovery UI. |
| 8. 4D airspace and A-B-C revalidation prototype | Store intent revisions/segments/volumes; implement deterministic 4D candidate and full-snapshot A-B-C revalidation fixtures. No route generation. |
| 9. Outbound Mock and coordination state | Implement mock webhook/MQTT delivery, outbox, ACK/response state, and evidence-linked revalidation state. |
| 10. Integration test and documentation | Run schema/golden/contract/fault/API/WS/UI/4D tests, record acceptance evidence, limitations, and Gate 1 decision. |

## Stage gates

- Gate 1 (before implementation): this baseline is approved.
- Gate 2 (before real data): a real operator's approved Integration Contract, sample/sandbox data, access and protection terms are available; this is Phase 2, not a Phase 1 extension.
- Gate 3 (before operations): operating entity, recurring workflow, security/SLO/audit/HA requirements, and measured validation evidence are approved; this is Phase 3.
