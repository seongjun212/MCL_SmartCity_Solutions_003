# Phase 1 Requirements Baseline

## Baseline and precedence

This is the implementation baseline for the virtual-data PoC. Technical scope and staging follow the development plan v0.5. Service responsibility and exclusions follow proposal v1.9. A disagreement is resolved by retaining only a Phase 1 prototype, never by advancing an operational function.

## Phase 1 scope

Included: three virtual zones (ZONE-A/B/C), three virtual operators, at least 15 simulated aircraft, nominal 1-second updates; Canonical Telemetry Schema v1.2; four source profiles; adapter and simulator contract; MQTT 5.0 collection; raw/canonical/latest storage design; quality and lineage; REST Snapshot plus zone WebSocket Delta; common situation-board requirements; simple overlap candidates; 4D FlightIntent and A-B-C revalidation prototypes; Integration Contract mock tests; and Outbound Mock with ACK/response state.

Excluded: real operator contracts, accounts, API connections, live aircraft/GCS control, start/return/land commands, forced route changes, legal flight approval or airspace control, production RBAC/audit/SLO/HA, automatic collision avoidance, conformance monitoring based on real flight, and creation of candidate or alternate route coordinates. MCL may communicate constraints; replanning remains the operator's responsibility.

## Module requirements (P1-M)

| ID | Baseline module |
|---|---|
| P1-M01 | Source Profile Registry: protocol, field, unit, timestamp, altitude, enum, and invalid-value definitions. |
| P1-M02 | Adapter SDK contract: configure, connect, read, decode, map, validate, checkpoint, health. |
| P1-M03 | Two Mock Adapters: pull and push/webhook, including retry and duplicate handling. |
| P1-M04 | Tracker simulator with separate position and heartbeat data. |
| P1-M05 | Canonical Telemetry Schema v1.2. |
| P1-M06 | Quality and lineage: VALID, WARNING, INVALID, QUARANTINED and transform history. |
| P1-M07 | raw_events, canonical_events, latest_state, aircraft_identity_map storage model. |
| P1-M08 | Zone Snapshot + Delta WebSocket hub with reconnect recovery. |
| P1-M09 | Kakao Maps situation board: marker, route, track, list, filter, state, freshness. |
| P1-M10 | Rule-based overlap candidates with distance, altitude, time evidence. |
| P1-M11 | Development observability: ingest, transform, quarantine, latency, connection status. |
| P1-M12 | Automated schema, golden, fixture, API, WebSocket, and key UI-flow tests. |
| P1-M13 | MQTT 5.0 broker/consumer: ACL, QoS, expiry, heartbeat, LWT, reconnect, idempotency. |
| P1-M14 | Outbound Mock: webhook/MQTT events, ACK/response, outbox. |
| P1-M15 | Compatibility Test Kit: telemetry.v1 schema, MAVLink/commercial profiles, PX4 ULog fixture, golden mappings, capability matrix. |
| P1-M16 | Recommendation and complete revalidation prototype: allowlist, immutable intent revision, snapshot, A-B-C fixture. |
| P1-M17 | Integration Contract Kit: auth, IDs, fields, units, SLA, delivery, errors, backfill, versions, outbound ACK mock contract test. |
| P1-M18 | 4D FlightIntent prototype: operation, revision, segment, operation volume, dynamic constraint, conformance schemas and A-B-C fixture. |

## Functional requirements (P1-FR)

| ID | Requirement |
|---|---|
| P1-FR-01 | Select an assumed-authorized virtual zone. |
| P1-FR-02 | Fetch zone boundary, aircraft, mission, route, and latest state as one snapshot. |
| P1-FR-03 | Render virtual aircraft position/state changes as WebSocket Delta. |
| P1-FR-04 | Filter map and list together by operator, purpose, and state. |
| P1-FR-05 | Show only anonymous operation ID, operator, purpose, state, and last-received time by default. |
| P1-FR-06 | Expose validity, age, source, missing fields, and altitude reference. |
| P1-FR-07 | Show configured recent received positions as a track. |
| P1-FR-08 | Explicitly mark DELAYED/STALE after freshness threshold. |
| P1-FR-09 | Show rule-based pair candidates with distance, altitude difference, time difference. |
| P1-FR-10 | On reconnect, reload snapshot before resuming Delta. |
| P1-FR-11 | Trace source message_id and transforms from a canonical event. |
| P1-FR-12 | Preserve invalid raw data/reason and exclude it from latest state/map. |
| P1-FR-13 | API, GCS, and tracker simulators publish under the common MQTT topic/payload contract. |
| P1-FR-14 | Deliver overlap/quality events and coordination requests to Outbound Mock and record response state. |
| P1-FR-15 | Convert heterogeneous identity, time, position, altitude, units, and state through a versioned canonical schema with lineage. |
| P1-FR-16 | Do not display an A-B recommendation if it creates a new overlap with C or another operation. |
| P1-FR-17 | Automatically validate mock auth, identity, fields, time, delivery, errors, and versions against the Integration Contract. |
| P1-FR-18 | Store route, altitude, time window, corridor width, buffer, and revision separately and use them in overlap decisions. |

## Acceptance criteria (P1-AC)

| ID | Acceptance criterion |
|---|---|
| P1-AC-01 | Show 15+ aircraft across all three zones. |
| P1-AC-02 | In normal tests, 99%+ of expected position messages reach the screen within 2 seconds. |
| P1-AC-03 | Measure observed_at-to-render P95 at 2 seconds or less. |
| P1-AC-04 | Stopping/starting either Mock source does not stop other processing or map queries. |
| P1-AC-05 | Handle payload-version differences through Profile/Adapter without common UI/DB schema changes. |
| P1-AC-06 | Classify missing, duplicate, out-of-order, invalid, and stale fixtures as specified. |
| P1-AC-07 | Target MQTT/WebSocket reconnect within 10 seconds and matching Snapshot/Delta state. |
| P1-AC-08 | Repeat schema, golden, adapter, and key API automated tests. |
| P1-AC-09 | Outbox/audit agree with retransmission, duplicate, ACK, and response states. |
| P1-AC-10 | Switching MAVLink/PX4-style and commercial-API-style fixtures leaves common map, quality, and event logic unchanged. |
| P1-AC-11 | In A-B-C fixture, display zero recommendations that create a new B-C overlap; snapshot/evidence match audit data. |
| P1-AC-12 | Normal, auth-error, missing-field, duplicate, out-of-order, and version-mismatch fixtures match expected contract results 100%. |
| P1-AC-13 | Different altitude/time for the same route is excluded; the same 4D occupancy is detected; snapshot replay is consistent. |

## Data and integration baseline

**Canonical Telemetry Schema v1.2** has the versioned envelope and `message_id`, UTC `observed_at`, source, identity, position (including altitude value/reference), motion, status, energy, quality, and lineage/transforms. Unknown source values remain null; they are not inferred. Canonical records retain source IDs and conversion history.

**Source Profile set (four):** DJI-style commercial API, MAVLink-style, Parrot-style, and tracker-minimal. Every profile has raw fixtures, expected canonical golden output, field mapping, state mapping, invalid-value rules, and error fixtures. These are representations of public/common structures, not vendor integrations.

**Integration Contract** is a per-operator versioned agreement template and mock test artifact covering authentication, ID mapping, allowed fields, units, timestamp/altitude reference, cadence/SLA, topic/endpoint, QoS/delivery, idempotency, error/retry, backfill/replay, version compatibility, outbound signature/ACK/response, retention, and change/rollback rules. No real credentials or endpoints are in this Phase 1 baseline.

**MQTT 5.0:** a single Mock Mosquitto broker; telemetry QoS 0, retain false, 3-second message expiry; status/heartbeat QoS 1 with sequence/message ID; 5-second heartbeat; 10-second keepalive; session expiry 60 seconds; LWT OFFLINE; 1/2/4/8-second jittered reconnect. Topics are `mcl/v1/in/.../telemetry|status|heartbeat` and `mcl/v1/out/.../events|coordination`. Raw events are retained, but stale/duplicate/out-of-order data cannot replace latest state.

**Browser contract:** REST Snapshot is the initial/recovery truth and a zone-scoped WebSocket Delta carries only changes. A browser always reloads Snapshot before resubscribing after a disconnect.

## 4D and outbound prototypes

The 4D FlightIntent prototype models operation, immutable intent revision, segment, operation volume, dynamic constraint, and conformance snapshot. It evaluates X/Y/Z/T occupancy using route geometry, altitude band/reference, time window, corridor width, normal/contingency/emergency buffer, rule version, and fixed input snapshot.

The A-B-C revalidation prototype temporarily applies an allowlisted condition to B, rechecks every ACTIVE/SCHEDULED intent in the frozen snapshot (including C), and rejects the recommendation if a new conflict appears. It produces evidence, scope, rule version, and result; it does not generate a route.

Outbound Mock sends quality/overlap/coordination business events by mocked webhook or MQTT and records idempotent delivery, ACK, response, retry, and final state. Payloads must never contain aircraft-control commands.
