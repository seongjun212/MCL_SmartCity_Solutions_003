from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import atan2, cos, radians, sin, sqrt
from typing import Any, Literal

AltitudeRef = Literal["MSL", "ELLIPSOID", "AGL", "HOME", "RELATIVE", "UNKNOWN"]
VolumeType = Literal["NORMAL", "CONTINGENCY", "EMERGENCY"]
RecommendationType = Literal["DEPARTURE_DELAY", "ALTITUDE_ADJUSTMENT", "WAIT_AT_REGISTERED_SAFE_POINT", "REROUTE_REQUIRED"]


@dataclass(frozen=True)
class Operation:
    operation_id: str
    operator_id: str
    aircraft_id: str
    mission_id: str
    mission_type: str
    zone_id: str


@dataclass(frozen=True)
class FlightIntentSegment:
    sequence: int
    geometry: list[tuple[float, float]]
    corridor_width_m: float
    min_altitude_m: float
    max_altitude_m: float
    altitude_reference: AltitudeRef
    entry_time_utc: datetime
    exit_time_utc: datetime
    quality: str = "VALID"


@dataclass(frozen=True)
class OperationVolume:
    segment_sequence: int
    volume_type: VolumeType
    buffer_m: float


@dataclass(frozen=True)
class FlightIntentRevision:
    operation: Operation
    plan_id: str
    revision_id: str
    previous_revision_id: str | None
    status: str
    valid_from_utc: datetime
    valid_to_utc: datetime
    segments: list[FlightIntentSegment]
    volumes: list[OperationVolume]
    quality: str = "VALID"


@dataclass(frozen=True)
class DynamicConstraint:
    constraint_id: str
    zone_id: str
    starts_at_utc: datetime
    ends_at_utc: datetime
    min_altitude_m: float
    max_altitude_m: float
    altitude_reference: AltitudeRef
    geometry: list[tuple[float, float]]
    reason: str
    fixture_only: bool = True


@dataclass(frozen=True)
class OverlapCandidate:
    candidate_id: str
    operation_ids: tuple[str, str]
    segment_sequences: tuple[int, int]
    volume_types: tuple[str, str]
    horizontal_distance_m: float | None
    vertical_gap_m: float | None
    time_gap_s: int
    rule_version: str
    status: str
    limitation_reasons: tuple[str, ...]
    evidence: dict[str, Any]


@dataclass(frozen=True)
class RecommendationCandidate:
    recommendation_id: str
    operation_id: str
    recommendation_type: RecommendationType
    status: str
    visible_to_operator: bool
    delay_minutes: int | None = None
    risk_time: str | None = None
    risk_space: str | None = None
    risk_altitude_range_m: tuple[float, float] | None = None
    blocked_reason: str | None = None
    revalidation_result_id: str | None = None


@dataclass(frozen=True)
class RevalidationSnapshot:
    snapshot_id: str
    target_operation_id: str
    target_revision_id: str
    rule_version: str
    checked_operation_ids: tuple[str, ...]
    plan_revision_ids: tuple[str, ...]
    quality: dict[str, str]
    created_at_utc: datetime
    fingerprint: str


@dataclass(frozen=True)
class RevalidationResult:
    result_id: str
    snapshot_id: str
    checked_at: datetime
    rule_version: str
    checked_operation_count: int
    status: str
    new_overlaps: list[OverlapCandidate]
    visible_recommendation_count: int
    audit_reasons: list[dict[str, Any]]


@dataclass(frozen=True)
class FlightIntent:
    operation_id: str
    operator_id: str
    aircraft_id: str
    zone_id: str
    mission_type: str
    state: str
    starts_at: datetime
    ends_at: datetime
    altitude_m: float
    altitude_ref: str
    route: list[tuple[float, float]]
    revision: int = 1
    corridor_width_m: float = 30
    altitude_band_m: float = 5
    quality: str = "VALID"


def utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def normalize_altitude_ref(value: str) -> AltitudeRef:
    normalized = value.upper()
    if normalized == "UNKNOWN":
        return "UNKNOWN"
    if normalized == "RELATIVE":
        return "RELATIVE"
    if normalized in {"MSL", "ELLIPSOID", "AGL", "HOME"}:
        return normalized  # type: ignore[return-value]
    return "UNKNOWN"


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371000 * 2 * atan2(sqrt(h), sqrt(1 - h))


def _xy(point: tuple[float, float], origin: tuple[float, float]) -> tuple[float, float]:
    lat, lon = point
    lat0, lon0 = origin
    x = radians(lon - lon0) * 6371000 * cos(radians((lat + lat0) / 2))
    y = radians(lat - lat0) * 6371000
    return x, y


def _point_segment_distance_m(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    px, py = _xy(p, a)
    ax, ay = 0.0, 0.0
    bx, by = _xy(b, a)
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom == 0:
        return distance_m(p, a)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    cx, cy = ax + t * dx, ay + t * dy
    return sqrt((px - cx) ** 2 + (py - cy) ** 2)


def _orientation(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    ax, ay = _xy(a, a)
    bx, by = _xy(b, a)
    cx, cy = _xy(c, a)
    return (by - ay) * (cx - bx) - (bx - ax) * (cy - by)


def _segments_intersect(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    def sign(value: float) -> int:
        if abs(value) < 1e-9:
            return 0
        return 1 if value > 0 else -1

    o1 = sign(_orientation(a, b, c))
    o2 = sign(_orientation(a, b, d))
    o3 = sign(_orientation(c, d, a))
    o4 = sign(_orientation(c, d, b))
    return o1 != o2 and o3 != o4


def route_distance_m(left: list[tuple[float, float]], right: list[tuple[float, float]]) -> float:
    distances: list[float] = []
    for a, b in zip(left, left[1:]):
        for c, d in zip(right, right[1:]):
            if _segments_intersect(a, b, c, d):
                return 0.0
            distances.extend([_point_segment_distance_m(a, c, d), _point_segment_distance_m(b, c, d), _point_segment_distance_m(c, a, b), _point_segment_distance_m(d, a, b)])
    if distances:
        return min(distances)
    return min(distance_m(a, b) for a in left for b in right)


def _bbox(route: list[tuple[float, float]], expansion_m: float) -> tuple[float, float, float, float]:
    lats = [p[0] for p in route]
    lons = [p[1] for p in route]
    lat_expand = expansion_m / 111_320
    lon_expand = expansion_m / (111_320 * max(0.2, cos(radians(sum(lats) / len(lats)))))
    return min(lats) - lat_expand, min(lons) - lon_expand, max(lats) + lat_expand, max(lons) + lon_expand


def _bbox_intersects(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _time_gap_s(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> int:
    return int(max((b_start - a_end).total_seconds(), (a_start - b_end).total_seconds(), 0))


def _altitude_gap_m(left: FlightIntentSegment, right: FlightIntentSegment, left_buffer: float, right_buffer: float) -> float:
    left_min = left.min_altitude_m - left_buffer
    left_max = left.max_altitude_m + left_buffer
    right_min = right.min_altitude_m - right_buffer
    right_max = right.max_altitude_m + right_buffer
    return max(right_min - left_max, left_min - right_max, 0)


def _volume_for(revision: FlightIntentRevision, segment: FlightIntentSegment, volume_type: VolumeType) -> OperationVolume:
    return next((v for v in revision.volumes if v.segment_sequence == segment.sequence and v.volume_type == volume_type), OperationVolume(segment.sequence, volume_type, 0))


def revision_from_intent(intent: FlightIntent) -> FlightIntentRevision:
    altitude_ref = normalize_altitude_ref(intent.altitude_ref)
    segment = FlightIntentSegment(
        sequence=1,
        geometry=intent.route,
        corridor_width_m=intent.corridor_width_m,
        min_altitude_m=intent.altitude_m - intent.altitude_band_m,
        max_altitude_m=intent.altitude_m + intent.altitude_band_m,
        altitude_reference=altitude_ref,
        entry_time_utc=utc(intent.starts_at),
        exit_time_utc=utc(intent.ends_at),
        quality=intent.quality,
    )
    return FlightIntentRevision(
        operation=Operation(intent.operation_id, intent.operator_id, intent.aircraft_id, f"M-{intent.operation_id}", intent.mission_type, intent.zone_id),
        plan_id=f"PLAN-{intent.operation_id}",
        revision_id=f"{intent.operation_id}-REV-{intent.revision}",
        previous_revision_id=f"{intent.operation_id}-REV-{intent.revision - 1}" if intent.revision > 1 else None,
        status=intent.state,
        valid_from_utc=utc(intent.starts_at),
        valid_to_utc=utc(intent.ends_at),
        segments=[segment],
        volumes=[
            OperationVolume(1, "NORMAL", 0),
            OperationVolume(1, "CONTINGENCY", 25),
        ],
        quality=intent.quality,
    )


def detect_4d_overlaps(revisions: list[FlightIntentRevision], thresholds: dict[str, Any], rule_version: str, volume_type: VolumeType = "NORMAL") -> list[OverlapCandidate]:
    candidates: list[OverlapCandidate] = []
    active = [r for r in revisions if r.status in {"ACTIVE", "SCHEDULED"}]
    for i, left in enumerate(active):
        for right in active[i + 1 :]:
            if left.operation.zone_id != right.operation.zone_id:
                continue
            for left_segment in left.segments:
                for right_segment in right.segments:
                    left_volume = _volume_for(left, left_segment, volume_type)
                    right_volume = _volume_for(right, right_segment, volume_type)
                    limitation_reasons: list[str] = []
                    if left.quality == "STALE" or right.quality == "STALE" or left_segment.quality == "STALE" or right_segment.quality == "STALE":
                        limitation_reasons.append("STALE_PLAN")
                    if left_segment.altitude_reference == "UNKNOWN" or right_segment.altitude_reference == "UNKNOWN":
                        limitation_reasons.append("UNKNOWN_ALTITUDE_REFERENCE")
                    if limitation_reasons:
                        candidates.append(_limited_candidate(left, right, left_segment, right_segment, left_volume, right_volume, rule_version, limitation_reasons))
                        continue

                    time_gap = _time_gap_s(left_segment.entry_time_utc, left_segment.exit_time_utc, right_segment.entry_time_utc, right_segment.exit_time_utc)
                    if time_gap > int(thresholds["time_window_s"]):
                        continue
                    expansion = float(thresholds["horizontal_m"]) + (left_segment.corridor_width_m + right_segment.corridor_width_m) / 2 + left_volume.buffer_m + right_volume.buffer_m
                    if not _bbox_intersects(_bbox(left_segment.geometry, expansion), _bbox(right_segment.geometry, expansion)):
                        continue
                    horizontal = route_distance_m(left_segment.geometry, right_segment.geometry)
                    horizontal_limit = float(thresholds["horizontal_m"]) + (left_segment.corridor_width_m + right_segment.corridor_width_m) / 2 + left_volume.buffer_m + right_volume.buffer_m
                    vertical_gap = _altitude_gap_m(left_segment, right_segment, left_volume.buffer_m, right_volume.buffer_m)
                    if horizontal <= horizontal_limit and vertical_gap <= float(thresholds["vertical_m"]):
                        candidates.append(
                            OverlapCandidate(
                                candidate_id=f"OC-{left.operation.operation_id}-{right.operation.operation_id}-S{left_segment.sequence}-{right_segment.sequence}-{volume_type}",
                                operation_ids=(left.operation.operation_id, right.operation.operation_id),
                                segment_sequences=(left_segment.sequence, right_segment.sequence),
                                volume_types=(volume_type, volume_type),
                                horizontal_distance_m=round(horizontal, 2),
                                vertical_gap_m=round(vertical_gap, 2),
                                time_gap_s=time_gap,
                                rule_version=rule_version,
                                status="OPEN",
                                limitation_reasons=tuple(),
                                evidence={
                                    "method": ["UTC_NORMALIZATION", "TIME_WINDOW", "2D_BOUNDING_BOX", "CORRIDOR_WIDTH", "ALTITUDE_BAND"],
                                    "horizontal_limit_m": round(horizontal_limit, 2),
                                    "vertical_threshold_m": thresholds["vertical_m"],
                                    "time_window_s": thresholds["time_window_s"],
                                    "plan_revision_ids": [left.revision_id, right.revision_id],
                                    "quality": {left.operation.operation_id: left.quality, right.operation.operation_id: right.quality},
                                },
                            )
                        )
    return candidates


def _limited_candidate(
    left: FlightIntentRevision,
    right: FlightIntentRevision,
    left_segment: FlightIntentSegment,
    right_segment: FlightIntentSegment,
    left_volume: OperationVolume,
    right_volume: OperationVolume,
    rule_version: str,
    reasons: list[str],
) -> OverlapCandidate:
    return OverlapCandidate(
        candidate_id=f"OC-LIMITED-{left.operation.operation_id}-{right.operation.operation_id}-S{left_segment.sequence}-{right_segment.sequence}",
        operation_ids=(left.operation.operation_id, right.operation.operation_id),
        segment_sequences=(left_segment.sequence, right_segment.sequence),
        volume_types=(left_volume.volume_type, right_volume.volume_type),
        horizontal_distance_m=None,
        vertical_gap_m=None,
        time_gap_s=_time_gap_s(left_segment.entry_time_utc, left_segment.exit_time_utc, right_segment.entry_time_utc, right_segment.exit_time_utc),
        rule_version=rule_version,
        status="LIMITED",
        limitation_reasons=tuple(reasons),
        evidence={
            "method": ["UTC_NORMALIZATION", "LIMITATION_CHECK"],
            "plan_revision_ids": [left.revision_id, right.revision_id],
            "quality": {left.operation.operation_id: left.quality, right.operation.operation_id: right.quality},
        },
    )


def overlap_to_dict(candidate: OverlapCandidate) -> dict[str, Any]:
    return {
        "candidate_id": candidate.candidate_id,
        "operation_ids": list(candidate.operation_ids),
        "segment_sequences": list(candidate.segment_sequences),
        "volume_types": list(candidate.volume_types),
        "horizontal_distance_m": candidate.horizontal_distance_m,
        "vertical_gap_m": candidate.vertical_gap_m,
        "vertical_distance_m": candidate.vertical_gap_m,
        "time_gap_s": candidate.time_gap_s,
        "rule_version": candidate.rule_version,
        "status": candidate.status,
        "limitation_reasons": list(candidate.limitation_reasons),
        "evidence": candidate.evidence,
    }


def detect_overlaps(intents: list[FlightIntent], horizontal_m: float, vertical_m: float, time_window_s: int, rule_version: str) -> list[dict[str, Any]]:
    thresholds = {"horizontal_m": horizontal_m, "vertical_m": vertical_m, "time_window_s": time_window_s}
    return [overlap_to_dict(item) for item in detect_4d_overlaps([revision_from_intent(intent) for intent in intents], thresholds, rule_version)]


def apply_delay(intent: FlightIntent, minutes: int) -> FlightIntent:
    return replace(intent, starts_at=intent.starts_at + timedelta(minutes=minutes), ends_at=intent.ends_at + timedelta(minutes=minutes), revision=intent.revision + 1)


def _snapshot_fingerprint(revisions: list[FlightIntentRevision], rule_version: str) -> str:
    rows = []
    for revision in sorted(revisions, key=lambda item: item.operation.operation_id):
        rows.append(f"{revision.operation.operation_id}|{revision.revision_id}|{revision.status}|{revision.quality}")
        for segment in revision.segments:
            rows.append(f"{segment.sequence}|{segment.geometry}|{segment.min_altitude_m}|{segment.max_altitude_m}|{segment.altitude_reference}|{segment.entry_time_utc.isoformat()}|{segment.exit_time_utc.isoformat()}|{segment.quality}")
        for volume in revision.volumes:
            rows.append(f"{volume.segment_sequence}|{volume.volume_type}|{volume.buffer_m}")
    return sha256((rule_version + "\n" + "\n".join(rows)).encode("utf-8")).hexdigest()[:16]


def build_revalidation_snapshot(target: FlightIntentRevision, revisions: list[FlightIntentRevision], rule_version: str) -> RevalidationSnapshot:
    ordered = sorted([r for r in revisions if r.status in {"ACTIVE", "SCHEDULED"}], key=lambda item: item.operation.operation_id)
    fingerprint = _snapshot_fingerprint(ordered, rule_version)
    return RevalidationSnapshot(
        snapshot_id=f"RS-{target.operation.operation_id}-{target.revision_id}-{fingerprint}",
        target_operation_id=target.operation.operation_id,
        target_revision_id=target.revision_id,
        rule_version=rule_version,
        checked_operation_ids=tuple(r.operation.operation_id for r in ordered),
        plan_revision_ids=tuple(r.revision_id for r in ordered),
        quality={r.operation.operation_id: r.quality for r in ordered},
        created_at_utc=datetime.now(timezone.utc),
        fingerprint=fingerprint,
    )


def revalidate_revision(target: FlightIntentRevision, all_revisions: list[FlightIntentRevision], thresholds: dict[str, Any], rule_version: str) -> RevalidationResult:
    snapshot = [target if item.operation.operation_id == target.operation.operation_id else item for item in all_revisions if item.status in {"ACTIVE", "SCHEDULED"}]
    rv_snapshot = build_revalidation_snapshot(target, snapshot, rule_version)
    overlaps = detect_4d_overlaps(snapshot, thresholds, rule_version)
    new_overlaps = [item for item in overlaps if target.operation.operation_id in item.operation_ids and not item.limitation_reasons]
    audit_reasons = [
        {
            "candidate_id": item.candidate_id,
            "blocking_operation_ids": list(item.operation_ids),
            "reason": "NEW_OVERLAP_AFTER_TEMPORARY_REVISION",
            "evidence": item.evidence,
        }
        for item in new_overlaps
    ]
    status = "PASSED" if not new_overlaps else "REJECTED_BY_REVALIDATION"
    return RevalidationResult(
        result_id=f"RR-{rv_snapshot.snapshot_id}",
        snapshot_id=rv_snapshot.snapshot_id,
        checked_at=datetime.now(timezone.utc),
        rule_version=rule_version,
        checked_operation_count=len(snapshot),
        status=status,
        new_overlaps=new_overlaps,
        visible_recommendation_count=1 if status == "PASSED" else 0,
        audit_reasons=audit_reasons,
    )


def result_to_dict(result: RevalidationResult) -> dict[str, Any]:
    return {
        "result_id": result.result_id,
        "snapshot_id": result.snapshot_id,
        "checked_at": result.checked_at.isoformat(),
        "rule_version": result.rule_version,
        "checked_operation_count": result.checked_operation_count,
        "status": result.status,
        "new_overlaps": [overlap_to_dict(item) for item in result.new_overlaps],
        "visible_recommendation_count": result.visible_recommendation_count,
        "audit_reasons": result.audit_reasons,
    }


def revalidate_delay(target: FlightIntent, minutes: int, all_intents: list[FlightIntent], thresholds: dict[str, Any], rule_version: str) -> dict[str, Any]:
    changed = apply_delay(target, minutes)
    revisions = [revision_from_intent(item) for item in all_intents]
    result = revalidate_revision(revision_from_intent(changed), revisions, thresholds, rule_version)
    data = result_to_dict(result)
    data["temporary_revision"] = changed
    data["recommendation"] = {
        "recommendation_id": f"REC-{target.operation_id}-DELAY-{minutes}M",
        "type": "DEPARTURE_DELAY",
        "delay_minutes": minutes,
        "status": result.status,
        "visible_to_operator": result.status == "PASSED",
        "revalidation_result_id": result.result_id,
    }
    return data
