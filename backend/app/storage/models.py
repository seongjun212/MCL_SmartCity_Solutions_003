"""SQLAlchemy 2 storage model declarations for the Phase 1 persistence boundary.

These declarations intentionally contain no adapter, simulator, UI, or conflict-calculation logic.
"""
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import UserDefinedType


class Geometry(UserDefinedType):
    cache_ok = True
    def get_col_spec(self, **kw: Any) -> str: return "geometry"


class Base(DeclarativeBase):
    pass


class Zone(Base):
    __tablename__ = "zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    boundary: Mapped[Any] = mapped_column(Geometry(), nullable=True)


class Operator(Base):
    __tablename__ = "operators"
    id: Mapped[int] = mapped_column(primary_key=True)
    operator_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    secret_ref: Mapped[str | None] = mapped_column(String(500))


class Aircraft(Base):
    __tablename__ = "aircraft"
    id: Mapped[int] = mapped_column(primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    operator_id: Mapped[str] = mapped_column(String(80), index=True)


class Mission(Base):
    __tablename__ = "missions"
    id: Mapped[int] = mapped_column(primary_key=True)
    mission_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    operator_id: Mapped[str] = mapped_column(String(80), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class Operation(Base):
    __tablename__ = "operations"
    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    operator_id: Mapped[str] = mapped_column(String(80), index=True)
    aircraft_id: Mapped[str] = mapped_column(String(120), index=True)
    mission_id: Mapped[str | None] = mapped_column(String(120))


class IdentityRegistry(Base):
    __tablename__ = "identity_registry"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(String(120), index=True)
    raw_identity: Mapped[str] = mapped_column(String(255))
    entity_type: Mapped[str] = mapped_column(String(40))
    canonical_id: Mapped[str] = mapped_column(String(120), index=True)
    __table_args__ = (UniqueConstraint("source_id", "raw_identity", "entity_type"),)


class EventRecord(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[str | None] = mapped_column(String(120), index=True)
    operation_id: Mapped[str | None] = mapped_column(String(120), index=True)
    observed_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)


class RawEvent(EventRecord): __tablename__ = "raw_events"
class CanonicalEvent(EventRecord): __tablename__ = "canonical_events"
class QualityEvent(EventRecord): __tablename__ = "quality_events"
class QuarantineEvent(EventRecord):
    __tablename__ = "quarantine_events"
    reason_code: Mapped[str] = mapped_column(String(80), index=True)


class LatestState(Base):
    __tablename__ = "latest_state"
    aircraft_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    operation_id: Mapped[str | None] = mapped_column(String(120), index=True)
    zone_id: Mapped[str | None] = mapped_column(String(80), index=True)
    position: Mapped[Any] = mapped_column(Geometry(), nullable=True)
    altitude_value_m: Mapped[float | None] = mapped_column(Float)
    altitude_reference: Mapped[str | None] = mapped_column(String(20))
    observed_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)


class FlightIntent(Base):
    __tablename__ = "flight_intents"
    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[str] = mapped_column(String(120), index=True)
    plan_id: Mapped[str] = mapped_column(String(120))
    revision_id: Mapped[str] = mapped_column(String(120), unique=True)
    previous_revision_id: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(30))
    valid_from_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("operation_id", "revision_id"),)


class FlightIntentSegment(Base):
    __tablename__ = "flight_intent_segments"
    id: Mapped[int] = mapped_column(primary_key=True)
    flight_intent_id: Mapped[int] = mapped_column(ForeignKey("flight_intents.id"))
    sequence: Mapped[int] = mapped_column(Integer)
    geometry: Mapped[Any] = mapped_column(Geometry())
    corridor_width_m: Mapped[float] = mapped_column(Float)
    min_altitude_m: Mapped[float] = mapped_column(Float)
    max_altitude_m: Mapped[float] = mapped_column(Float)
    altitude_reference: Mapped[str] = mapped_column(String(20))
    entry_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    exit_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OperationVolume(Base):
    __tablename__ = "operation_volumes"
    id: Mapped[int] = mapped_column(primary_key=True)
    flight_intent_segment_id: Mapped[int] = mapped_column(ForeignKey("flight_intent_segments.id"))
    geometry: Mapped[Any] = mapped_column(Geometry())
    volume_type: Mapped[str] = mapped_column(String(20))
    buffer_m: Mapped[float] = mapped_column(Float)
    min_altitude_m: Mapped[float] = mapped_column(Float)
    max_altitude_m: Mapped[float] = mapped_column(Float)
    altitude_reference: Mapped[str] = mapped_column(String(20))
    start_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class JsonRecord(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(primary_key=True)
    record_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

class DynamicConstraint(JsonRecord): __tablename__ = "dynamic_constraints"
class ConformanceSnapshot(JsonRecord): __tablename__ = "conformance_snapshots"
class OverlapCandidate(JsonRecord): __tablename__ = "overlap_candidates"
class RecommendationCandidate(JsonRecord): __tablename__ = "recommendation_candidates"
class RevalidationSnapshot(JsonRecord): __tablename__ = "revalidation_snapshots"
class RevalidationResult(JsonRecord): __tablename__ = "revalidation_results"
class CoordinationRequest(JsonRecord): __tablename__ = "coordination_requests"
class CoordinationResponse(JsonRecord): __tablename__ = "coordination_responses"
class OutboundOutbox(JsonRecord):
    __tablename__ = "outbound_outbox"
    delivery_status: Mapped[str] = mapped_column(String(30), default="PENDING")
    delivery_attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))
    secret_ref: Mapped[str | None] = mapped_column(String(500))


Index("ix_zones_boundary_gist", Zone.boundary, postgresql_using="gist")
Index("ix_latest_state_position_gist", LatestState.position, postgresql_using="gist")
Index("ix_segments_geometry_gist", FlightIntentSegment.geometry, postgresql_using="gist")
Index("ix_volumes_geometry_gist", OperationVolume.geometry, postgresql_using="gist")
