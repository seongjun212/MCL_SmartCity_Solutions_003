# Development Status

## Current phase

Phase 0 — development baseline established on 2026-07-31. This repository is not yet authorized for feature implementation, dependency installation, infrastructure startup, or a Git commit.

## Baseline sources reviewed

- `MCL_다사업자_드론_운항협업_상황공유플랫폼_기획안_v1.9_API규격_4D운항공간반영본.docx`
- `MCL_다사업자_드론_운항협업_상황공유_단계별_개발계획서_v0.5_API규격_4D운항공간반영본.docx`
- Existing `README.md` and this status file.
- No `AGENTS.md` was found in the project tree.

## Decision hierarchy

1. Technical implementation scope and phase allocation: development plan v0.5.
2. Service role, responsibility, and exclusions: proposal v1.9.
3. Where they differ, Phase 1 remains a virtual-data PoC prototype.
4. Production operations, real operator APIs, aircraft control, and legal approval are not brought into Phase 1.

## Repository inspection

- Git command reports that this working directory is not a Git repository; no commit was made.
- Existing structure is preserved: `backend/app/{adapters,canonical,coordination,events,realtime,storage}`, `infra/`, `README.md`, and existing configuration/source files.
- The existing README describes a broader runnable PoC. It was read but not changed in this baseline-only task; its run/install commands are not authorization to execute them now.

## Phase 1 baseline

The approved target is a virtual-data PoC: 3 zones, 3 operators, at least 15 simulated aircraft, and a nominal 1-second update cadence. It covers the Canonical Telemetry Schema v1.2, four Source Profiles, MQTT 5.0 collection, quality and lineage, REST Snapshot plus WebSocket Delta, a 4D FlightIntent prototype, A-B-C full-operation revalidation prototype, and Outbound Mock.

It excludes real operator API contracts and accounts, real aircraft or GCS control, legal flight approval/airspace control, production operations, automatic collision avoidance, and candidate/alternate-route generation.

## Documents prepared

- `docs/REQUIREMENTS_BASELINE.md`
- `docs/STAGED_IMPLEMENTATION_PLAN.md`
- `docs/SCOPE_AND_RESPONSIBILITY.md`
- `docs/API_PATH_DECISIONS.md`

## Next gate

Phase 1 implementation may start only after this baseline is approved. The first implementation action is Stage 2 (Schema, API, and Integration Contract), followed in the documented order; it is not started by this task.

## Stage 2 contract implementation — 2026-07-31

Implemented machine-readable contracts only: Canonical Telemetry v1.2, Source Profile, Integration Contract, FlightIntent, coordination event, WebSocket event, OpenAPI, AsyncAPI, quality/realtime/recommendation policies, normal/boundary/error fixtures, and an offline schema validation script. No server, UI, infrastructure, dependency installation, real endpoint, credential, real operator integration, or collision calculation was implemented.

Validation is intentionally dependency-free because Python is unavailable in the current shell and package installation is out of scope. `node scripts/validate-schemas.mjs` validates fixture contracts with a bounded JSON Schema subset used by these schemas and verifies API/event metadata. Remaining work: implementation stages 3–10, full standards-validator CI once dependencies are approved, and Phase 2 operator-specific contract approval.

## Stage 3 infrastructure and storage baseline — 2026-07-31

Added PostgreSQL 16/PostGIS and Mosquitto Compose definitions with health checks, separated local and validation environment examples, SQLAlchemy 2 storage declarations, Alembic configuration, and migration `20260731_01` for the Phase 1 persistence boundary. The migration creates PostGIS, the required raw/canonical/latest/quality/quarantine separation, immutable FlightIntent revision tables, explicit altitude/time fields, PostGIS geometry columns and GiST indexes, and outbox/coordination/revalidation records. Only `secret_ref` fields are modeled; secret values are not stored.

`node scripts/validate-schemas.mjs` still passes 20/20, and a static scan found no non-placeholder secret values in tracked runtime/config files. Docker CLI and a Python runtime are unavailable on this workstation: Compose validation, container health, PostGIS query, Alembic upgrade/downgrade, table/index inspection, and MQTT publish/subscribe smoke test are prepared in `scripts/verify-infra.ps1` but remain unexecuted. No Adapter, Simulator, map UI, 4D conflict engine, OIDC, multi-tenant, or HA implementation was added.

## Stage 4 source-profile baseline — 2026-07-31

Added four declarative Source Profiles (`DJI_MQTT_V1`, `MAVLINK_COMMON_V1`, `PARROT_EVENT_V1`, `TRACKER_MIN_V1`), an adapter lifecycle SDK contract, and raw/golden/error fixture sets. Fixtures define the three-zone/three-operator/15+ aircraft virtual scenario and explicitly state that the 김해-area coordinates do not establish flight feasibility, airspace safety, or approval. They cover source-specific units and event structures plus duplicate, out-of-order, missing, delayed, invalid coordinate, sentinel, unknown altitude reference, unknown source/schema, authentication, 429, 5xx, and timeout cases.

No MQTT consumer, database latest-state update, WebSocket, UI, or real network adapter was added. Python remains unavailable, so executable Python adapter golden tests await runtime provisioning; dependency-free fixture completeness validation is available in `scripts/validate-profile-fixtures.mjs`.

## Stage 5 MQTT pipeline baseline — 2026-07-31

The existing FastAPI ingestion boundary and Repository pipeline preserve raw input before canonical handling, retain canonical/quality traces, suppress duplicate and out-of-order latest-state updates, and reject invalid positions from latest state. MQTT subscriptions now cover the documented telemetry/status/heartbeat plus outbound event and coordination channels; malformed messages are quarantined at callback scope so one source does not terminate other source processing. `config/realtime-policy.yaml` now version-controls publish interval, QoS, retain, topic templates, expiry/reconnect, delayed/offline, speed/jump, and expired-telemetry policy.

Actual MQTT/DB pipeline tests remain unexecuted because Python and Docker/Mosquitto are unavailable in this environment. WebSocket/UI work remains out of scope.

## Stage 6 snapshot and browser-stream API baseline — 2026-07-31

The existing FastAPI baseline exposes `GET /health`, `GET /zones`, `GET /zones/{id}/snapshot`, `WS /zones/{id}/stream`, `POST /ingest/{source}`, `GET /aircraft/{id}/track`, `GET /sources/health`, and `GET /overlap-candidates`. It uses Snapshot-first WebSocket recovery semantics and zone-local subscription queues. This stage adds the contract-aligned `GET /events` feed and documents the existing virtual scenario start/pause/reset routes in OpenAPI. No duplicate `/ingest/telemetry` route was added because the approved path is `/ingest/{source}`.

The running FastAPI/MQTT/WebSocket integration tests remain blocked by the absent Python and Docker/Mosquitto runtimes. OpenAPI metadata validation remains dependency-free.

## Historical record retained from the previous status document

The previous document recorded an earlier v1.8/v0.4 baseline, a root-level virtual-data PoC, a no-duplicate-subfolder constraint, a planned Docker/PostgreSQL/PostGIS/Mosquitto/FastAPI/Next.js implementation sequence, and no executed tests. It also recorded that all coordinates, zones, flight plans, and thresholds were virtual PoC data, and that real flight safety, legal approval, automatic collision avoidance, and real operator compatibility were not guaranteed.

That record is retained for traceability only. It is superseded for future planning by the v1.9/v0.5 sources and the documents listed above. Existing source and infrastructure files referenced by the historical record were not changed in this baseline task.

## Stage 6 realtime API implementation update - 2026-07-31

Implemented the Phase 1 browser deployment API against the formal path decisions without adding duplicate aliases. `POST /ingest/{source}` now supports `source=telemetry` for canonical telemetry and operator mock push values such as `op-a`, `op-b`, and `op-c`; this satisfies the apparent `/ingest/telemetry` capability through the approved parameterized route.

Snapshot responses now include zone boundary and map settings, operators, aircraft, missions, display plan paths, keyed `latest_state`, quality policy, freshness state, `last_normal_observed_at`, `snapshot_version`, and `cursor`. INVALID and QUARANTINED telemetry is retained in canonical/quality traces but excluded from browser latest state. Older observations and out-of-order sequence updates are quarantined so reconnect recovery cannot promote stale data to current state.

WebSocket `WS /zones/{zone_id}/stream` keeps snapshot-first recovery semantics. The server sends `stream.hello` with the current cursor/snapshot version, publishes deltas only, includes `observed_at`, `received_at`, `processed_at`, and `published_at`, and deliberately omits `rendered_at` so the browser can add it. Zone queues are bounded and zone-local, so a slow or failed connection in one zone does not stop another zone stream.

Added time-bounded aircraft track queries, source health with STALE/OFFLINE propagation, extensible overlap-candidate envelopes, event feed envelope, scenario status/start/stop/reset routes, and minimal development role enforcement via `x-mcl-role` (`admin` or `developer`) with placeholders for future operator and zone scope.

Tests added in `backend/tests/test_phase6_realtime_api.py` cover Snapshot schema, zone changes, recent track time range, WebSocket Delta, reconnect Snapshot resynchronization, STALE/OFFLINE delivery, INVALID/QUARANTINED exclusion, 15+ aircraft one-second scenario tick baseline, and OpenAPI path alignment. `schemas/openapi.yaml`, `schemas/websocket-events.schema.json`, `fixtures/websocket-events.json`, and `docs/API_PATH_DECISIONS.md` were updated to match.

Validation results:

- `node scripts/validate-schemas.mjs`: passed 20/20.
- `py -m pytest backend\tests`: not executed because this workstation reports "No installed Python found!".
- Docker/Mosquitto/PostGIS runtime tests remain unexecuted in this environment.

## Stage 8 outbound coordination Mock implementation - 2026-07-31

Implemented a Phase 1 bidirectional operator-integration contract Mock only; no real operator endpoint, account, credential, broker connection, or aircraft/GCS control is used. The existing `outbound_outbox` persistence boundary now has Mock delivery records with MQTT topic metadata, minimized coordination payloads, ACK state, timeout/5xx exponential retry scheduling, retransmission attempts, and idempotent duplicate ACK handling. Payloads deliberately contain no control command, waypoint, generated route, or another operator's detailed route.

`POST /mock/operator/webhook` and `POST /mock/mqtt/{operator_id}/coordination` receive `coordination_response` or `flight_intent_revision` envelopes. `request_id` and `message_id` are mandatory and idempotent. `GET /mock/operators/{operator_id}/flight-intents?cursor=` provides the REST incremental revision Mock. Administrator endpoints expose the outbox and immutable per-request audit feed; the browser dashboard adds a coordination/audit panel for event evidence, recommendation type, response, changed revision, final revalidation snapshot/result, and block/recoordination state.

The state sequence is explicitly constrained to `PROPOSED`, `OPERATOR_REVIEW`, `REFLECT_PLANNED`, `REFLECT_UNAVAILABLE`, `SELF_REVISION_SUBMITTED`, `REVISION_RECEIVED`, `REVALIDATING`, `RESOLVED`, and `RECOORDINATION_REQUIRED`. `REFLECT_PLANNED` is intent only and never resolves coordination. Revision receipt forces a fresh complete active/scheduled FlightIntent snapshot revalidation; only a pass becomes `RESOLVED`, while a remaining or new overlap becomes `RECOORDINATION_REQUIRED`.

Contract updates: `schemas/openapi.yaml`, `schemas/asyncapi.yaml`, and `docs/INTEGRATION_CONTRACT.md` document the Mock endpoints, MQTT ACK/response topics, idempotency, retry, visibility boundary, and resolution rule. Added `backend/tests/test_phase8_outbound_mock.py` covering normal ACK, timeout, 5xx, retry, duplicate ACK, duplicate MQTT response, delayed planned response, REST incremental revision, passing revalidation, remaining/new overlap recoordination, and audit final-state consistency.

Validation executed: `node scripts/validate-schemas.mjs` passed 20/20; `npm.cmd run test -- --run` passed 8/8 UI tests. `py -m pytest backend/tests` could not run because no Python runtime is installed on this workstation. The backend Mock test file is therefore included but not executed here. `npm run lint` is not available in `package.json`.

## Stage 7 Next.js collaborative situation map - 2026-07-31

Implemented a Next.js App Router, TypeScript, Tailwind CSS browser UI at the repository root. The page consumes the previous REST Snapshot and WebSocket Delta contracts directly: it loads `GET /zones`, `GET /zones/{zone_id}/snapshot`, `GET /aircraft/{aircraft_id}/track`, `GET /sources/health`, `GET /events`, and scenario `start/stop/reset`, then applies `WS /zones/{zone_id}/stream` deltas after Snapshot synchronization. Reconnect and stream hello handling re-fetch Snapshot before applying current state.

The UI includes the requested top status bar, zone selector, Backend/MQTT/WebSocket status, scenario controls, virtual-data PoC marker, left-side operator/mission/state/freshness filters and aircraft list, central Kakao Maps situation map, and right-side selected operation details, quality/source/altitude reference, recent events, integration health, and a placeholder for future 4D/coordination work. It displays only public PoC operation fields: anonymous operation ID, operator code, mission purpose, state, altitude/reference, freshness, last received time, and data source. No customer, cargo, or pilot information is modeled or shown.

Kakao Maps is loaded only with `NEXT_PUBLIC_KAKAO_MAP_JS_KEY`. No key value is stored in source, README, tests, or logs. When the environment variable is absent, the map area displays configuration guidance instead of a blank panel. Registered local domains remain `http://localhost:3000` and `http://127.0.0.1:3000`.

Realtime behavior implemented in the browser: Snapshot-first load, delta-only WebSocket application, Snapshot re-fetch on reconnect/hello/resync, stale cursor protection, short interpolation only between previous and new live positions, interpolation suppression for DELAYED/STALE/OFFLINE, no persistence of interpolated browser coordinates, and visible `rendered_at` measurement in the status bar.

Tests added in `tests/situation-dashboard.test.tsx` cover key-missing guidance, Snapshot loading, WebSocket Delta application and rendered_at display, zone change, filter/list synchronization, DELAYED/OFFLINE display, plan route versus actual track legend, and Kakao SDK mock component rendering.

Validation results:

- `npm.cmd install --no-audit --no-fund --loglevel=warn`: completed after slow registry downloads; `package-lock.json` was generated.
- `npm.cmd run test`: passed 8/8 Vitest tests. Required escalation on this Windows path because Vitest/esbuild config loading attempted filesystem reads blocked by the sandbox.
- `npm.cmd run build`: production build passed. Route `/` generated, first-load JS reported at 106 kB.
- `Invoke-WebRequest http://localhost:3000`: returned HTTP 200 after starting `npm.cmd run dev -- -p 3000`.
- Secret/key scan for `NEXT_PUBLIC_KAKAO_MAP_JS_KEY=`, `appkey=`, and common key markers outside `node_modules`/`.next`: no matches.

## Stage 8 4D operation-space and full-operation revalidation prototype - 2026-07-31

Implemented the Phase 1 P1-M16/P1-M18 prototype only. This is not an operational UTM/U-space system, does not implement real safety or legal separation criteria, does not create new route or alternate-route coordinates, does not generate waypoints, and does not generate aircraft-control payloads.

The in-memory coordination engine now models the requested prototype objects: `Operation`, `FlightIntentRevision`, `FlightIntentSegment`, `OperationVolume`, `DynamicConstraint` fixture object, `OverlapCandidate`, `RecommendationCandidate`, `RevalidationSnapshot`, and `RevalidationResult`. The previous simple `FlightIntent` remains as a compatibility fixture object for the existing Snapshot and scenario APIs.

4D analysis now normalizes UTC time and altitude reference, narrows candidates by time window and 2D bounding box, then checks corridor width, operation-volume buffer, altitude band, and simultaneous time-window intersection. Plan revision IDs, rule version, quality map, snapshot fingerprint, and audit evidence are recorded in revalidation output. UNKNOWN altitude reference and STALE plans produce `LIMITED` candidates with limitation reasons instead of confirmed comparisons.

PoC thresholds are managed in `config/recommendation-policy.yaml` and mirrored in backend settings defaults: horizontal threshold, vertical threshold, time window, normal buffer, contingency buffer, and default corridor width. The UI now displays the required notice: "본 수치는 PoC 기능시험을 위한 내부 설정값이며 실제 비행 안전기준이나 법적 분리기준이 아닙니다."

The A-B-C fixture was adjusted so A and B initially overlap, B +2 minutes resolves A-B but creates B-C, and B +4 minutes passes full revalidation. The +2 minute recommendation is stored as `REJECTED_BY_REVALIDATION`, has `visible_to_operator=false`, and exposes B-C blocking evidence through `GET /coordination-requests/{request_id}/revalidation`. The +4 minute recommendation stores `snapshot_id`, `checked_at`, `rule_version`, and `checked_operation_count`.

Scenario execution:

- Backend scenario state: `POST /scenarios/abc-revalidation/start`, `POST /scenarios/abc-revalidation/stop`, `POST /scenarios/abc-revalidation/reset`.
- Initial candidates: `GET /overlap-candidates?zone_id=ZONE-A`.
- Audit evidence for blocked recommendations: `GET /coordination-requests/CR-A-B-001/revalidation`.
- Prototype revalidation for an operation: `POST /flight-intents/OP-B-FLIGHT-B/revalidate` with JSON such as `{ "delay_minutes": 2 }` or `{ "delay_minutes": 4 }`.

Tests added in `backend/tests/test_4d_revalidation_prototype.py` cover all required 4D fixtures, same-snapshot reproducibility after revision change, hidden rejected B-C recommendation, audit evidence for the blocked candidate, and absence of route/waypoint/control payload generation.

Validation results:

- `py -m pytest backend\tests\test_4d_revalidation_prototype.py`: not executed because this workstation reports "No installed Python found!".
- `python --version`: failed because Python is not installed or not on PATH.
- `npm.cmd run test`: passed 8/8 existing frontend tests.
- `npm.cmd run build`: production build passed.
- `node scripts\validate-schemas.mjs`: passed 20/20.
- Static scan for route/waypoint/control-generation terms found only denylist policy entries and the negative test assertions.

## Integration verification and documentation update - 2026-07-31

This integration-only update preserved the existing repository contents and added no major feature area. It corrected the virtual scenario publisher so one running scenario emits zone-local Delta updates continuously at the configured one-second cadence and prevents duplicate publisher tasks on repeated start. The dashboard now keeps one WebSocket per Snapshot/zone lifecycle (instead of reconnecting on every cursor change) and measures a rolling 120-sample observed_at-to-rendered_at window with a <=2 second ratio and P95 display.

The required handoff documents are now present: README, architecture, data model, API/events, scenarios, test plan/results, limitations, security notes, operations runbook, and Phase 2 transition. `scripts/runtime-window.ps1` supplies a 300-second bounded runtime check and reusable 1-hour/8-hour commands; neither long duration was run.

Executed in this update: `node scripts/validate-schemas.mjs` passed 20/20; `node scripts/validate-profile-fixtures.mjs` passed 5/5; `npm.cmd run test` passed 8/8; `npm.cmd run build` passed. Backend pytest, Docker/PostGIS/MQTT, reconnect runtime verification, browser latency acceptance, and the 300-second runtime smoke were not run because the current PowerShell still cannot resolve Python or `py` and therefore cannot start the backend. They are explicitly not claimed as passed.

## Final pytest and smoke verification - 2026-07-31

Python verification used `C:\Users\서성준\AppData\Local\Programs\Python\Python311\python.exe` (Python 3.11.9). `backend\.venv` did not exist, so it was recreated with that interpreter and the exact packages in `backend\requirements.txt` were installed. `backend\.venv\Scripts\python.exe -m pip check` reported `No broken requirements found.`

Executed pytest command: `Push-Location backend; .\.venv\Scripts\python.exe -m pytest tests -q; Pop-Location`. Result: 23 passed, 0 failed, 0 skipped in 1.65 seconds. Pytest emitted one `pytest-asyncio` deprecation warning for an unset `asyncio_default_fixture_loop_scope`; it did not affect the test result.

Two existing Phase 1 defects were discovered and minimally corrected: the track API now accepts an unescaped `+00:00` UTC offset decoded as a query-string space, and the realtime bus now schedules delivery on each subscriber's owning event loop. The first caused `test_recent_track_time_range_query` to return 422; the second caused the WebSocket Delta test to stall. Targeted verification passed (`test_recent_track_time_range_query`, WebSocket Delta, then all Phase 6 tests), followed by the complete suite.

Docker smoke status: not executed because `docker --version`, `docker compose version`, and `docker info` all failed with `CommandNotFoundException` in the current PowerShell. Docker daemon availability could not be determined; no Compose services, PostgreSQL/PostGIS, Mosquitto, migration, backend server, or smoke-test endpoint/MQTT/WebSocket check was started. This is recorded as environment unmet, not as a smoke-test failure. The remaining verification is to provision Docker CLI/daemon and then execute the documented Compose health, migration, and runtime smoke sequence.

## Frontend runtime stabilization - 2026-07-31

The Kakao map now keeps one map instance for the selected zone and updates boundary, plan, track, and aircraft overlays incrementally. Selection recenters only for a new explicit selection or zone change. The SDK loader now shares concurrent requests, reports missing SDK APIs, removes failed scripts, clears failed cached state, and supports a later retry. The dashboard keeps the stream by zone rather than snapshot object identity, ignores stale cursors, queues deltas during hello-triggered snapshot synchronization, clears interpolation timers, and treats auxiliary API failure as integration degradation instead of backend failure. MQTT remains `CONFIGURED`/`NOT VERIFIED`; no broker lifecycle claim is made.

Validation executed after this change: TypeScript no-emit check passed; Vitest passed 8/8; Next production build passed; backend pytest passed 23/23. A browser/SDK network check, Docker/PostGIS/Mosquitto smoke, and real MQTT publish/consume remain unexecuted. Kakao JavaScript key type and registered domains require external Kakao Developers confirmation.
