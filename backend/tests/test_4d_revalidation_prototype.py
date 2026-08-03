from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.coordination.engine import (
    FlightIntent,
    apply_delay,
    detect_4d_overlaps,
    detect_overlaps,
    result_to_dict,
    revalidate_delay,
    revalidate_revision,
    revision_from_intent,
)

THRESHOLDS = {"horizontal_m": 80, "vertical_m": 20, "time_window_s": 30}
RULE_VERSION = "test-rules-poc"
BASE = datetime(2026, 7, 31, 1, 0, tzinfo=timezone.utc)
ROUTE_A = [(35.0, 128.0), (35.001, 128.001)]
ROUTE_FAR = [(35.01, 128.01), (35.011, 128.011)]
ROUTE_NEAR = [(35.00025, 128.00035), (35.00125, 128.00135)]


def intent(operation_id: str, route=ROUTE_A, start=BASE, end=None, altitude=100, altitude_ref="AGL", corridor=30, quality="VALID") -> FlightIntent:
    return FlightIntent(
        operation_id=operation_id,
        operator_id=f"OP-{operation_id[-1]}",
        aircraft_id=f"DR-{operation_id[-1]}",
        zone_id="ZONE-T",
        mission_type="delivery",
        state="ACTIVE",
        starts_at=start,
        ends_at=end or start + timedelta(minutes=1),
        altitude_m=altitude,
        altitude_ref=altitude_ref,
        route=route,
        corridor_width_m=corridor,
        quality=quality,
    )


def open_ids(overlaps):
    return {tuple(item.operation_ids) for item in overlaps if item.status == "OPEN"}


def test_4d_fixture_same_2d_different_altitude() -> None:
    overlaps = detect_4d_overlaps([revision_from_intent(intent("OP-A", altitude=80)), revision_from_intent(intent("OP-B", altitude=140))], THRESHOLDS, RULE_VERSION)
    assert open_ids(overlaps) == set()


def test_4d_fixture_same_2d_different_time() -> None:
    overlaps = detect_4d_overlaps([revision_from_intent(intent("OP-A")), revision_from_intent(intent("OP-B", start=BASE + timedelta(minutes=5)))], THRESHOLDS, RULE_VERSION)
    assert open_ids(overlaps) == set()


def test_4d_fixture_same_time_altitude_spatially_separated() -> None:
    overlaps = detect_4d_overlaps([revision_from_intent(intent("OP-A")), revision_from_intent(intent("OP-B", route=ROUTE_FAR))], THRESHOLDS, RULE_VERSION)
    assert open_ids(overlaps) == set()


def test_4d_fixture_corridor_width_overlap_even_when_centerline_differs() -> None:
    overlaps = detect_4d_overlaps([revision_from_intent(intent("OP-A", corridor=80)), revision_from_intent(intent("OP-B", route=ROUTE_NEAR, corridor=80))], THRESHOLDS, RULE_VERSION)
    assert ("OP-A", "OP-B") in open_ids(overlaps)
    assert overlaps[0].evidence["horizontal_limit_m"] > THRESHOLDS["horizontal_m"]


def test_4d_fixture_unknown_altitude_reference_is_limited_not_confirmed() -> None:
    overlaps = detect_4d_overlaps([revision_from_intent(intent("OP-A")), revision_from_intent(intent("OP-B", altitude_ref="UNKNOWN"))], THRESHOLDS, RULE_VERSION)
    assert overlaps[0].status == "LIMITED"
    assert "UNKNOWN_ALTITUDE_REFERENCE" in overlaps[0].limitation_reasons


def test_4d_fixture_normal_vs_contingency_buffer_difference() -> None:
    left = revision_from_intent(intent("OP-A", route=ROUTE_A, corridor=5))
    right = revision_from_intent(intent("OP-B", route=[(35.00135, 128.00135), (35.00235, 128.00235)], corridor=5))
    normal = detect_4d_overlaps([left, right], {"horizontal_m": 5, "vertical_m": 20, "time_window_s": 30}, RULE_VERSION, "NORMAL")
    contingency = detect_4d_overlaps([left, right], {"horizontal_m": 5, "vertical_m": 20, "time_window_s": 30}, RULE_VERSION, "CONTINGENCY")
    assert normal == []
    assert len(contingency) == 1


def test_4d_fixture_boundary_contact_counts_as_overlap() -> None:
    left = intent("OP-A", altitude=100)
    right = intent("OP-B", start=BASE + timedelta(minutes=1, seconds=30), altitude=125)
    overlaps = detect_4d_overlaps([revision_from_intent(left), revision_from_intent(right)], {"horizontal_m": 80, "vertical_m": 15, "time_window_s": 30}, RULE_VERSION)
    assert ("OP-A", "OP-B") in open_ids(overlaps)
    assert overlaps[0].time_gap_s == 30
    assert overlaps[0].vertical_gap_m == 15


def test_same_snapshot_decision_is_reproducible_after_revision_change() -> None:
    original = [revision_from_intent(intent("OP-A")), revision_from_intent(intent("OP-B"))]
    changed = revision_from_intent(apply_delay(intent("OP-B"), 3))
    first = result_to_dict(revalidate_revision(changed, original, THRESHOLDS, RULE_VERSION))
    second = result_to_dict(revalidate_revision(changed, original, THRESHOLDS, RULE_VERSION))
    volatile = {"checked_at"}
    assert {k: v for k, v in first.items() if k not in volatile} == {k: v for k, v in second.items() if k not in volatile}


def test_abc_two_minute_delay_rejected_and_hidden_from_operator() -> None:
    a = intent("OP-A-FLIGHT-A", start=BASE, end=BASE + timedelta(minutes=2), altitude=100)
    b = intent("OP-B-FLIGHT-B", start=BASE + timedelta(minutes=1), end=BASE + timedelta(minutes=2), altitude=108)
    c = intent("OP-C-FLIGHT-C", start=BASE + timedelta(minutes=3), end=BASE + timedelta(minutes=4, seconds=20), altitude=105)
    result = revalidate_delay(b, 2, [a, b, c], THRESHOLDS, RULE_VERSION)
    assert result["status"] == "REJECTED_BY_REVALIDATION"
    assert result["visible_recommendation_count"] == 0
    assert result["recommendation"]["visible_to_operator"] is False
    assert any("OP-C-FLIGHT-C" in item["blocking_operation_ids"] for item in result["audit_reasons"])


def test_abc_four_minute_delay_passes_full_revalidation() -> None:
    a = intent("OP-A-FLIGHT-A", start=BASE, end=BASE + timedelta(minutes=2), altitude=100)
    b = intent("OP-B-FLIGHT-B", start=BASE + timedelta(minutes=1), end=BASE + timedelta(minutes=2), altitude=108)
    c = intent("OP-C-FLIGHT-C", start=BASE + timedelta(minutes=3), end=BASE + timedelta(minutes=4, seconds=20), altitude=105)
    result = revalidate_delay(b, 4, [a, b, c], THRESHOLDS, RULE_VERSION)
    assert result["status"] == "PASSED"
    assert result["snapshot_id"]
    assert result["checked_at"]
    assert result["rule_version"] == RULE_VERSION
    assert result["checked_operation_count"] == 3


def test_no_route_waypoint_or_aircraft_control_payload_is_generated() -> None:
    a = intent("OP-A-FLIGHT-A", start=BASE, end=BASE + timedelta(minutes=2), altitude=100)
    b = intent("OP-B-FLIGHT-B", start=BASE + timedelta(minutes=1), end=BASE + timedelta(minutes=2), altitude=108)
    result = revalidate_delay(b, 2, [a, b], THRESHOLDS, RULE_VERSION)
    text = str(result).lower()
    assert "waypoint" not in text
    assert "command" not in text
    assert "new_route" not in text
    assert "generated_route" not in text
    assert result["recommendation"]["type"] == "DEPARTURE_DELAY"
