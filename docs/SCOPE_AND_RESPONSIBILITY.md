# Scope and Responsibility

## MCL role

MCL is a multi-operator situation-sharing and collaboration-support platform. It receives the minimum permitted operational information from participating operators, standardizes and qualifies it, presents a shared situation view, detects rule-based candidates, communicates bounded coordination information, and preserves the evidence needed to reproduce a decision.

MCL does not replace an operator's control system. Operator identity, mission/customer detail, flight planning, aircraft operation, and acceptance of a coordination response remain with the operator. Cross-operator displays use anonymous operation identifiers and minimum necessary information.

## Source priority and data boundary

The preferred real-data order is: operator read-only control API, then approved read-only GCS Gateway, then a tracker only when both are unavailable/insufficient and device/legal/cost/data-integration conditions are approved. Phase 1 simulates these sources; it neither connects to real systems nor establishes their contract.

K-DRIMS is excluded from the development integration target. Customer, goods, pilot, and commercial-volume detail are out of collection scope.

## Explicit exclusions

- Direct aircraft commands: start, return, land, flight mode, route, or altitude changes.
- Automatic collision avoidance or a claim of flight-safety assurance.
- Candidate/alternate route or waypoint generation. MCL may state a constrained time/space/altitude range only.
- Legal flight permission, approval, airspace-control decision, or regulatory compliance determination.
- Real operator API, GCS, tracker hardware attachment, or operating credentials in Phase 1.
- Production-grade multi-tenant operations, broad RBAC, audit operations, HA/DR, SLOs, and deployment.

## Coordination boundary

A recommendation is conditional information, not a command. It may state an allowlisted constraint and its validation snapshot. `REFLECT_PLANNED` is not resolution: a revised FlightIntent must be supplied and must pass whole active/scheduled-operation revalidation before a resolved state is possible. The Phase 1 counterpart is only a deterministic mock of this state flow.
