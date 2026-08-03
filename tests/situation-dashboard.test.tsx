import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { KakaoSituationMap } from "@/components/KakaoSituationMap";
import { SituationDashboard } from "@/components/SituationDashboard";
import { loadKakaoMaps, resetKakaoMapsLoaderForTests } from "@/lib/kakao";
import type { DeltaEvent, Snapshot, SourceHealth, TelemetryState, Zone } from "@/types/mcl";

const zoneA: Zone = {
  zone_id: "ZONE-A",
  name: "Virtual Zone A",
  center: [35.1796, 128.9382],
  boundary: [[35.176, 128.934], [35.184, 128.934], [35.184, 128.944]],
  map_settings: { center: [35.1796, 128.9382], zoom: 14, min_zoom: 12, max_zoom: 19, coordinate_order: "lat_lon" },
};

const zoneB: Zone = {
  zone_id: "ZONE-B",
  name: "Virtual Zone B",
  center: [35.171, 128.95],
  boundary: [[35.168, 128.946], [35.176, 128.946], [35.176, 128.956]],
  map_settings: { center: [35.171, 128.95], zoom: 14, min_zoom: 12, max_zoom: 19, coordinate_order: "lat_lon" },
};

function telemetry(aircraftId: string, operatorId: string, freshness = "LIVE", operationState = "ACTIVE", mission = "delivery"): TelemetryState {
  return {
    envelope: { message_id: `m-${aircraftId}`, observed_at_utc: "2026-07-31T01:00:00Z", received_at_utc: "2026-07-31T01:00:01Z", sequence: 1 },
    source: { source_type: "FIXTURE", vendor: "MCL", profile: "Fixture", protocol: "internal", source_device_id: aircraftId },
    identity: { operator_id: operatorId, aircraft_id: aircraftId, operation_id: `OPN-${aircraftId}`, mission_id: `M-${aircraftId}`, zone_id: "ZONE-A" },
    position: { lat_deg: 35.179, lon_deg: 128.938, altitude: { value_m: 80, reference: "AGL" }, accuracy_m: 3 },
    motion: { ground_speed_mps: 8, heading_deg: 90 },
    status: { operation_state: operationState, raw_state: operationState, connection_state: freshness === "OFFLINE" ? "OFFLINE" : "ONLINE" },
    quality: { validity: "VALID", age_ms: 10, warnings: [], transforms: ["fixture_seed"] },
    freshness: freshness as TelemetryState["freshness"],
    last_normal_observed_at: freshness === "LIVE" ? "2026-07-31T01:00:00Z" : null,
  };
}

function snapshot(zone: Zone, states: TelemetryState[]): Snapshot {
  const missions = states.map((state, index) => ({
    operation_id: state.identity.operation_id,
    operator_id: state.identity.operator_id,
    aircraft_id: state.identity.aircraft_id,
    zone_id: zone.zone_id,
    mission_type: index % 2 === 0 ? "delivery" : "inspection",
    state: state.status.operation_state ?? "ACTIVE",
    starts_at: "2026-07-31T01:00:00Z",
    ends_at: "2026-07-31T01:10:00Z",
    altitude_m: state.position.altitude.value_m ?? 0,
    altitude_ref: state.position.altitude.reference,
    route: [[35.178, 128.937], [35.181, 128.94]] as [number, number][],
    revision: 1,
  }));
  return {
    snapshot_id: `${zone.zone_id}-1`,
    snapshot_version: 1,
    cursor: 1,
    generated_at: "2026-07-31T01:00:02Z",
    zone,
    operators: [{ operator_id: "OP-A", name: "Operator A" }, { operator_id: "OP-B", name: "Operator B" }],
    aircraft: states.map((state) => ({ aircraft_id: state.identity.aircraft_id, operator_id: state.identity.operator_id, operation_id: state.identity.operation_id, mission_id: state.identity.mission_id, latest_state: state })),
    missions,
    flight_intents: missions,
    plan_paths: missions.map((mission) => ({ operation_id: mission.operation_id, aircraft_id: mission.aircraft_id, operator_id: mission.operator_id, route: mission.route, altitude_m: mission.altitude_m, starts_at: mission.starts_at, ends_at: mission.ends_at })),
    latest_state: Object.fromEntries(states.map((state) => [state.identity.aircraft_id, state])),
    quality: { excluded_validity: ["INVALID", "QUARANTINED"], stale_seconds: 15, delayed_seconds: 5 },
    freshness: Object.fromEntries(states.map((state) => [state.identity.aircraft_id, state.freshness])),
    last_normal_observed_at: "2026-07-31T01:00:00Z",
    overlap_candidates: [],
    coordination_requests: [],
  };
}

const baseSnapshot = snapshot(zoneA, [
  telemetry("DR-A-01", "OP-A", "LIVE", "ACTIVE"),
  telemetry("DR-B-01", "OP-B", "DELAYED", "ACTIVE"),
  telemetry("DR-C-01", "OP-A", "OFFLINE", "SCHEDULED"),
]);
const zoneBSnapshot = snapshot(zoneB, [telemetry("DR-BZ-01", "OP-B", "LIVE", "ACTIVE")]);
zoneBSnapshot.latest_state["DR-BZ-01"].identity.zone_id = "ZONE-B";
zoneBSnapshot.aircraft[0].latest_state.identity.zone_id = "ZONE-B";

const sourceHealth: SourceHealth = {
  generated_at: "2026-07-31T01:00:03Z",
  profiles: ["dji", "mavlink"],
  sources: [{ source: "fixture", status: "ONLINE", last_observed_at: "2026-07-31T01:00:01Z", aircraft_count: 3 }],
  mqtt: { keep_alive_s: 10, heartbeat_s: 5, reconnect_backoff_s: [1, 2, 4], lwt_offline: true },
};

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((message: { data: string }) => void) | null = null;
  constructor(public url: string) {
    MockWebSocket.instances.push(this);
    setTimeout(() => {
      this.onopen?.();
      this.emit({ event_type: "stream.hello", zone_id: "ZONE-A", requires_snapshot: true, cursor: 1, snapshot_version: 1 });
    }, 0);
  }
  close() {
    this.onclose?.();
  }
  emit(data: Record<string, unknown>) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }
}

function mockFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/zones")) return Response.json([zoneA, zoneB]);
    if (url.includes("/zones/ZONE-B/snapshot")) return Response.json(zoneBSnapshot);
    if (url.includes("/zones/ZONE-A/snapshot")) return Response.json(baseSnapshot);
    if (url.includes("/sources/health")) return Response.json(sourceHealth);
    if (url.includes("/events")) return Response.json({ generated_at: "2026-07-31T01:00:04Z", events: [{ event_id: "E-1", event_type: "quality.event", reason: "STALE" }] });
    if (url.includes("/aircraft/")) return Response.json({ aircraft_id: "x", since: null, until: null, track: [baseSnapshot.latest_state["DR-A-01"]] });
    if (url.includes("/scenarios/")) return Response.json({ scenario_id: "abc-revalidation", name: "fixture", zone_id: "ZONE-A", status: "RUNNING", tick_seconds: 1, updated_at: "2026-07-31T01:00:05Z" });
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => {
  resetKakaoMapsLoaderForTests();
  MockWebSocket.instances = [];
  vi.stubGlobal("WebSocket", MockWebSocket);
  mockFetch();
});

afterEach(() => {
  resetKakaoMapsLoaderForTests();
  vi.unstubAllGlobals();
  delete process.env.NEXT_PUBLIC_KAKAO_MAP_JS_KEY;
});

describe("SituationDashboard", () => {
  it("clears a failed Kakao SDK request so a later call can retry", async () => {
    const first = loadKakaoMaps("test-key");
    document.getElementById("mcl-kakao-maps-sdk")?.dispatchEvent(new Event("error"));
    await expect(first).rejects.toThrow("script request failed");
    const retry = loadKakaoMaps("test-key");
    expect(document.querySelectorAll("#mcl-kakao-maps-sdk")).toHaveLength(1);
    document.getElementById("mcl-kakao-maps-sdk")?.dispatchEvent(new Event("load"));
    await expect(retry).rejects.toThrow("usable maps API");
  });

  it("shows key missing guidance instead of a blank map", async () => {
    render(<KakaoSituationMap snapshot={baseSnapshot} visibleAircraft={Object.values(baseSnapshot.latest_state)} selectedAircraftId="DR-A-01" tracks={{}} onSelectAircraft={vi.fn()} />);
    expect(await screen.findByText("Kakao Maps JavaScript API 키가 필요합니다.")).toBeInTheDocument();
    expect(screen.getByText(/NEXT_PUBLIC_KAKAO_MAP_JS_KEY/)).toBeInTheDocument();
  });

  it("loads Snapshot and renders aircraft list", async () => {
    render(<SituationDashboard />);
    expect(await screen.findByText("MCL 공동 상황도")).toBeInTheDocument();
    expect(await within(screen.getByTestId("aircraft-list")).findByText("OPN-DR-A-01")).toBeInTheDocument();
    expect(screen.getByText("가상데이터 PoC")).toBeInTheDocument();
  });

  it("applies WebSocket Delta with rendered_at measured in browser", async () => {
    render(<SituationDashboard />);
    await within(screen.getByTestId("aircraft-list")).findByText("OPN-DR-A-01");
    await waitFor(() => expect(MockWebSocket.instances.length).toBeGreaterThan(0));
    const next = telemetry("DR-A-01", "OP-A", "LIVE", "ACTIVE");
    next.envelope.sequence = 2;
    next.envelope.observed_at_utc = "2026-07-31T01:00:10Z";
    next.envelope.received_at_utc = new Date().toISOString();
    next.status.operation_state = "COMPLETED";
    next.position.lat_deg = 35.18;
    const delta: DeltaEvent = {
      event_id: "D-1",
      event_type: "telemetry.delta",
      zone_id: "ZONE-A",
      cursor: 2,
      snapshot_version: 2,
      observed_at: next.envelope.observed_at_utc,
      received_at: next.envelope.received_at_utc,
      processed_at: "2026-07-31T01:00:11Z",
      published_at: "2026-07-31T01:00:11Z",
      payload: { aircraft_id: "DR-A-01", latest_state: next },
    };
    act(() => {
      MockWebSocket.instances.at(-1)?.emit(delta);
    });
    expect(await within(screen.getByTestId("aircraft-list")).findByText("COMPLETED")).toBeInTheDocument();
    expect(screen.getByText(/rendered_at/)).not.toHaveTextContent("rendered_at -");
    expect(MockWebSocket.instances).toHaveLength(1);
  });

  it("changes zone and reloads Snapshot", async () => {
    render(<SituationDashboard />);
    fireEvent.change(await screen.findByLabelText("권역 선택"), { target: { value: "ZONE-B" } });
    await waitFor(() => expect(within(screen.getByTestId("aircraft-list")).getByText("OPN-DR-BZ-01")).toBeInTheDocument());
    expect(MockWebSocket.instances).toHaveLength(2);
    expect(MockWebSocket.instances[0].onclose).not.toBeNull();
  });

  it("keeps filters synchronized with list and map inputs", async () => {
    render(<SituationDashboard />);
    await within(screen.getByTestId("aircraft-list")).findByText("OPN-DR-A-01");
    const filters = screen.getByLabelText("필터");
    fireEvent.change(within(filters).getByLabelText("운영사"), { target: { value: "OP-B" } });
    const list = screen.getByTestId("aircraft-list");
    expect(within(list).queryByText("OPN-DR-A-01")).not.toBeInTheDocument();
    expect(within(list).getByText("OPN-DR-B-01")).toBeInTheDocument();
  });

  it("shows DELAYED and OFFLINE as non-normal states", async () => {
    render(<SituationDashboard />);
    expect(await screen.findByText("DELAYED")).toBeInTheDocument();
    expect(screen.getAllByText("OFFLINE").length).toBeGreaterThan(0);
  });

  it("distinguishes plan routes from actual tracks in the map legend", async () => {
    render(<KakaoSituationMap snapshot={baseSnapshot} visibleAircraft={Object.values(baseSnapshot.latest_state)} selectedAircraftId="DR-A-01" tracks={{}} onSelectAircraft={vi.fn()} />);
    expect(await screen.findByText("계획 경로")).toBeInTheDocument();
    expect(screen.getByText("실제 항적")).toBeInTheDocument();
  });

  it("renders with a mocked Kakao SDK", async () => {
    process.env.NEXT_PUBLIC_KAKAO_MAP_JS_KEY = "test-key";
    const overlay = { setMap: vi.fn() };
    vi.stubGlobal("kakao", {
      maps: {
        load: (callback: () => void) => callback(),
        LatLng: vi.fn(),
        Map: vi.fn(() => ({ setCenter: vi.fn() })),
        Polygon: vi.fn(() => overlay),
        Polyline: vi.fn(() => overlay),
        CustomOverlay: vi.fn(() => overlay),
        event: { addListener: vi.fn() },
      },
    });
    const rendered = render(<KakaoSituationMap snapshot={baseSnapshot} visibleAircraft={Object.values(baseSnapshot.latest_state)} selectedAircraftId="DR-A-01" tracks={{ "DR-A-01": { aircraft_id: "DR-A-01", since: null, until: null, track: [baseSnapshot.latest_state["DR-A-01"], { ...baseSnapshot.latest_state["DR-A-01"], position: { ...baseSnapshot.latest_state["DR-A-01"].position, lat_deg: 35.181 } }] } }} onSelectAircraft={vi.fn()} />);
    await waitFor(() => expect(window.kakao!.maps!.Map).toHaveBeenCalled());
    expect(window.kakao!.maps!.Polygon).toHaveBeenCalled();
    expect(window.kakao!.maps!.Polyline).toHaveBeenCalled();
    expect(window.kakao!.maps!.CustomOverlay).toHaveBeenCalled();
    rendered.rerender(<KakaoSituationMap snapshot={{ ...baseSnapshot, cursor: 2, snapshot_version: 2 }} visibleAircraft={Object.values(baseSnapshot.latest_state).map((item) => ({ ...item, position: { ...item.position, lat_deg: (item.position.lat_deg ?? 0) + .001 } }))} selectedAircraftId="DR-A-01" tracks={{}} onSelectAircraft={vi.fn()} />);
    expect(window.kakao!.maps!.Map).toHaveBeenCalledTimes(1);
  });

  it("creates the base map once without aircraft and relayouts a sized container", async () => {
    process.env.NEXT_PUBLIC_KAKAO_MAP_JS_KEY = "test-key";
    const map = { setCenter: vi.fn(), setLevel: vi.fn(), relayout: vi.fn() };
    const overlay = { setMap: vi.fn() };
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 800, height: 620, top: 0, left: 0, right: 800, bottom: 620, x: 0, y: 0, toJSON: () => ({}) } as DOMRect);
    vi.stubGlobal("kakao", {
      maps: {
        load: (callback: () => void) => callback(), LatLng: vi.fn(), Map: vi.fn(() => map),
        Polygon: vi.fn(() => overlay), Polyline: vi.fn(() => overlay), CustomOverlay: vi.fn(() => overlay),
      },
    });
    const rendered = render(<KakaoSituationMap snapshot={snapshot(zoneA, [])} visibleAircraft={[]} selectedAircraftId={null} tracks={{}} onSelectAircraft={vi.fn()} />);
    await waitFor(() => expect(window.kakao!.maps!.Map).toHaveBeenCalledTimes(1));
    expect(map.relayout).toHaveBeenCalled();
    rendered.rerender(<KakaoSituationMap snapshot={{ ...snapshot(zoneA, []), cursor: 2 }} visibleAircraft={[]} selectedAircraftId={null} tracks={{}} onSelectAircraft={vi.fn()} />);
    expect(window.kakao!.maps!.Map).toHaveBeenCalledTimes(1);
  });
});
