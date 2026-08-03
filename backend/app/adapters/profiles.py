from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.canonical.schemas import Altitude, CanonicalTelemetry, Energy, Envelope, Identity, Motion, Position, Quality, Source, Status, Validity


def _dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), timezone.utc)
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    return datetime.now(timezone.utc)


def _quality(observed: datetime, warnings: list[str], transforms: list[str]) -> Quality:
    age_ms = int((datetime.now(timezone.utc) - observed).total_seconds() * 1000)
    validity = Validity.WARNING if warnings else Validity.VALID
    return Quality(validity=validity, age_ms=max(age_ms, 0), warnings=warnings, transforms=transforms)


def adapt(source: str, payload: dict[str, Any]) -> CanonicalTelemetry:
    if source == "telemetry":
        return CanonicalTelemetry.model_validate(payload)
    if source.startswith("op-"):
        observed = _dt(payload.get("observed_at") or payload.get("timestamp"))
        operator_id = source.upper()
        aircraft_id = payload["aircraft_id"]
        zone_id = payload["zone_id"]
        return CanonicalTelemetry(
            envelope=Envelope(message_id=payload.get("message_id") or str(uuid4()), observed_at_utc=observed, sequence=payload.get("sequence")),
            source=Source(source_type="REST_PUSH", vendor="OPERATOR-MOCK", profile=operator_id, protocol="MOCK_PUSH", source_device_id=payload.get("source_device_id", aircraft_id)),
            identity=Identity(operator_id=payload.get("operator_id", operator_id), aircraft_id=aircraft_id, operation_id=payload.get("operation_id", f"{operator_id}-MOCK"), mission_id=payload.get("mission_id", f"M-{aircraft_id}"), zone_id=zone_id),
            position=Position(lat_deg=payload.get("lat"), lon_deg=payload.get("lon"), altitude=Altitude(value_m=payload.get("altitude_m"), reference=payload.get("altitude_ref", "AGL"))),
            motion=Motion(ground_speed_mps=payload.get("ground_speed_mps"), vertical_speed_mps=payload.get("vertical_speed_mps"), heading_deg=payload.get("heading_deg")),
            status=Status(operation_state=payload.get("operation_state", "ACTIVE"), raw_state=payload.get("raw_state", payload.get("operation_state", "ACTIVE")), connection_state=payload.get("connection_state", "ONLINE")),
            energy=Energy(remaining_pct=payload.get("battery_pct")),
            quality=_quality(observed, [], ["operator_mock_push"]),
        )
    if source == "dji":
        observed = _dt(payload.get("timestamp"))
        warnings: list[str] = []
        lat = payload.get("latitude")
        lon = payload.get("longitude")
        alt = payload.get("altitude_msl_m")
        if lat in (None, -999) or lon in (None, -999):
            warnings.append("missing_or_invalid_coordinate")
        return CanonicalTelemetry(
            envelope=Envelope(message_id=payload.get("message_id") or str(uuid4()), observed_at_utc=observed, sequence=payload.get("seq")),
            source=Source(source_type="REST_PULL", vendor="DJI-MOCK", profile="DJI", protocol="REST", source_device_id=payload["device_id"]),
            identity=Identity(operator_id=payload["operator"], aircraft_id=payload["aircraft"], operation_id=payload["operation"], mission_id=payload["mission"], zone_id=payload["zone"]),
            position=Position(lat_deg=lat, lon_deg=lon, altitude=Altitude(value_m=alt, reference="MSL"), accuracy_m=payload.get("accuracy")),
            motion=Motion(ground_speed_mps=payload.get("speed_mps"), vertical_speed_mps=payload.get("vz_mps"), heading_deg=payload.get("heading")),
            status=Status(operation_state=_state(payload.get("state")), raw_state=str(payload.get("state")), connection_state="ONLINE"),
            energy=Energy(remaining_pct=payload.get("battery_pct")),
            quality=_quality(observed, warnings, ["dji_field_map"]),
        )
    if source == "mavlink":
        observed = _dt(payload.get("time_boot_unix"))
        return CanonicalTelemetry(
            envelope=Envelope(message_id=payload.get("msgid") or f"mav-{payload['sysid']}-{payload.get('seq')}", observed_at_utc=observed, sequence=payload.get("seq")),
            source=Source(source_type="MQTT_PUBLISHER", vendor="MAVLINK-MOCK", profile="MAVLink", protocol="MQTT", source_device_id=str(payload["sysid"])),
            identity=Identity(operator_id=payload["op"], aircraft_id=payload["acid"], operation_id=payload["opid"], mission_id=payload["mid"], zone_id=payload["zone"]),
            position=Position(lat_deg=payload.get("lat_e7") / 10_000_000 if payload.get("lat_e7") is not None else None, lon_deg=payload.get("lon_e7") / 10_000_000 if payload.get("lon_e7") is not None else None, altitude=Altitude(value_m=payload.get("relative_alt_mm") / 1000 if payload.get("relative_alt_mm") is not None else None, reference="relative")),
            motion=Motion(ground_speed_mps=payload.get("vel_cm_s") / 100 if payload.get("vel_cm_s") is not None else None, heading_deg=payload.get("hdg_cdeg") / 100 if payload.get("hdg_cdeg") is not None else None),
            status=Status(operation_state=_state(payload.get("base_mode")), raw_state=str(payload.get("base_mode")), connection_state="ONLINE"),
            quality=_quality(observed, [], ["lat_e7_to_deg", "mm_to_m", "cmps_to_mps"]),
        )
    if source == "parrot":
        observed = _dt(payload.get("seen_at"))
        return CanonicalTelemetry(
            envelope=Envelope(message_id=payload.get("uuid") or str(uuid4()), observed_at_utc=observed, sequence=payload.get("counter")),
            source=Source(source_type="REST_PUSH", vendor="PARROT-MOCK", profile="Parrot", protocol="WEBHOOK", source_device_id=payload["serial"]),
            identity=Identity(operator_id=payload["operatorId"], aircraft_id=payload["aircraftId"], operation_id=payload["operationId"], mission_id=payload["missionId"], zone_id=payload["zoneId"]),
            position=Position(lat_deg=payload.get("geo", {}).get("lat"), lon_deg=payload.get("geo", {}).get("lng"), altitude=Altitude(value_m=payload.get("height_ft") * 0.3048 if payload.get("height_ft") is not None else None, reference="AGL")),
            motion=Motion(ground_speed_mps=payload.get("speed_kmh") / 3.6 if payload.get("speed_kmh") is not None else None),
            status=Status(operation_state=_state(payload.get("flightStatus")), raw_state=str(payload.get("flightStatus")), connection_state="ONLINE"),
            quality=_quality(observed, [], ["ft_to_m", "kmh_to_mps"]),
        )
    if source == "tracker":
        observed = _dt(payload.get("gnss_time"))
        alt_ref = payload.get("alt_ref") or "unknown"
        warnings = ["altitude_reference_unknown"] if alt_ref == "unknown" else []
        return CanonicalTelemetry(
            envelope=Envelope(message_id=payload.get("message_id") or str(uuid4()), observed_at_utc=observed, sequence=payload.get("sequence")),
            source=Source(source_type="TRACKER", vendor="LTE-GNSS-MOCK", profile="Tracker", protocol="MQTT", source_device_id=payload["tracker_id"]),
            identity=Identity(operator_id=payload["operator_id"], aircraft_id=payload["aircraft_id"], operation_id=payload["operation_id"], mission_id=payload["mission_id"], zone_id=payload["zone_id"]),
            position=Position(lat_deg=payload.get("lat"), lon_deg=payload.get("lon"), altitude=Altitude(value_m=payload.get("altitude_m"), reference=alt_ref)),
            status=Status(operation_state=payload.get("state"), raw_state=payload.get("state"), connection_state=payload.get("connection", "ONLINE")),
            quality=_quality(observed, warnings, ["tracker_field_map"]),
        )
    raise ValueError(f"unknown source profile: {source}")


def _state(raw: Any) -> str:
    table = {1: "SCHEDULED", 2: "ACTIVE", 3: "COMPLETED", "flying": "ACTIVE", "ready": "SCHEDULED", "ACTIVE": "ACTIVE"}
    return table.get(raw, "UNKNOWN")
