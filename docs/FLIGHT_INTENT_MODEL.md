# FlightIntent Model

`schemas/flight-intent.schema.json` defines a separate planned-operation object. Canonical Telemetry and FlightIntent connect only through `operation_id`; telemetry is an observation and cannot update route geometry or replace a plan revision.

An intent has an operation identity, immutable plan/revision and optional `previous_revision_id`, ordered LineString segments, corridor width, altitude min/max/reference, entry/exit UTC windows, normal/contingency/emergency volumes, lifecycle status, and validity period. Geometry is a planned representation, not a flight-control instruction.

This contract supports fixture storage and later deterministic analysis. It does not calculate conflicts, generate candidate/alternate routes, activate legal approvals, or control an aircraft.
