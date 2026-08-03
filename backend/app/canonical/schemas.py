from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class Validity(str, Enum):
    VALID = "VALID"
    WARNING = "WARNING"
    INVALID = "INVALID"
    QUARANTINED = "QUARANTINED"


class Freshness(str, Enum):
    LIVE = "LIVE"
    DELAYED = "DELAYED"
    STALE = "STALE"
    OFFLINE = "OFFLINE"


class Altitude(BaseModel):
    value_m: float | None = None
    reference: Literal["MSL", "AGL", "relative", "unknown"] = "unknown"


class Envelope(BaseModel):
    schema_version: str = "1.0"
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str = "telemetry"
    observed_at_utc: datetime
    received_at_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sequence: int | None = None


class Source(BaseModel):
    source_type: str
    vendor: str
    profile: str
    protocol: str
    source_device_id: str
    adapter_version: str = "poc-1"


class Identity(BaseModel):
    operator_id: str
    aircraft_id: str
    operation_id: str
    mission_id: str
    zone_id: str


class Position(BaseModel):
    lat_deg: float | None = None
    lon_deg: float | None = None
    altitude: Altitude = Field(default_factory=Altitude)
    accuracy_m: float | None = None


class Motion(BaseModel):
    ground_speed_mps: float | None = None
    vertical_speed_mps: float | None = None
    heading_deg: float | None = None


class Status(BaseModel):
    operation_state: str | None = None
    raw_state: str | None = None
    connection_state: str | None = None


class Energy(BaseModel):
    remaining_pct: float | None = None


class Quality(BaseModel):
    validity: Validity = Validity.VALID
    age_ms: int = 0
    warnings: list[str] = Field(default_factory=list)
    transforms: list[str] = Field(default_factory=list)
    lineage: dict[str, Any] = Field(default_factory=dict)


class CanonicalTelemetry(BaseModel):
    envelope: Envelope
    source: Source
    identity: Identity
    position: Position
    motion: Motion = Field(default_factory=Motion)
    status: Status = Field(default_factory=Status)
    energy: Energy = Field(default_factory=Energy)
    quality: Quality = Field(default_factory=Quality)

    @field_validator("position")
    @classmethod
    def validate_position(cls, value: Position) -> Position:
        if value.lat_deg is not None and not (-90 <= value.lat_deg <= 90):
            raise ValueError("invalid latitude")
        if value.lon_deg is not None and not (-180 <= value.lon_deg <= 180):
            raise ValueError("invalid longitude")
        return value
