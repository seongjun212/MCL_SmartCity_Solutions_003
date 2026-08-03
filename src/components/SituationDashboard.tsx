"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchCoordinationRequests, fetchEvents, fetchSnapshot, fetchSourceHealth, fetchTrack, fetchZones, scenarioAction } from "@/lib/api";
import { connectZoneStream } from "@/lib/realtime";
import { freshnessTone, missionLabel, operatorTone, timeAgo } from "@/lib/format";
import { KakaoSituationMap } from "@/components/KakaoSituationMap";
import type { CoordinationRequest, DeltaEvent, EventFeed, Freshness, Snapshot, SourceHealth, TelemetryState, TrackResponse, Zone } from "@/types/mcl";

type Filters = {
  operator: string;
  mission: string;
  state: string;
  freshness: string;
};

const emptyFilters: Filters = { operator: "ALL", mission: "ALL", state: "ALL", freshness: "ALL" };

function applyDelta(snapshot: Snapshot, event: DeltaEvent): Snapshot {
  if (event.event_type !== "telemetry.delta" || !event.payload.aircraft_id || !event.payload.latest_state) return snapshot;
  if (event.cursor <= snapshot.cursor) return snapshot;
  const latest = event.payload.latest_state;
  if (latest.quality.validity === "INVALID" || latest.quality.validity === "QUARANTINED") return snapshot;
  const previous = snapshot.latest_state[event.payload.aircraft_id];
  if (previous && new Date(latest.envelope.observed_at_utc) <= new Date(previous.envelope.observed_at_utc)) return snapshot;

  const aircraft = snapshot.aircraft.some((item) => item.aircraft_id === event.payload.aircraft_id)
    ? snapshot.aircraft.map((item) => item.aircraft_id === event.payload.aircraft_id ? { ...item, latest_state: latest } : item)
    : [...snapshot.aircraft, { aircraft_id: event.payload.aircraft_id, operator_id: latest.identity.operator_id, operation_id: latest.identity.operation_id, mission_id: latest.identity.mission_id, latest_state: latest }];

  return {
    ...snapshot,
    cursor: event.cursor,
    snapshot_version: event.snapshot_version,
    latest_state: { ...snapshot.latest_state, [event.payload.aircraft_id]: latest },
    freshness: { ...snapshot.freshness, [event.payload.aircraft_id]: latest.freshness },
    aircraft,
  };
}

function interpolateTrack(previous: TelemetryState | undefined, next: TelemetryState): TelemetryState {
  if (!previous) return next;
  if (next.freshness === "DELAYED" || next.freshness === "STALE" || next.freshness === "OFFLINE") return next;
  if (previous.position.lat_deg === null || previous.position.lon_deg === null || next.position.lat_deg === null || next.position.lon_deg === null) return next;
  const ratio = 0.35;
  return {
    ...next,
    position: {
      ...next.position,
      lat_deg: previous.position.lat_deg + (next.position.lat_deg - previous.position.lat_deg) * ratio,
      lon_deg: previous.position.lon_deg + (next.position.lon_deg - previous.position.lon_deg) * ratio,
    },
  };
}

export function SituationDashboard() {
  const [zones, setZones] = useState<Zone[]>([]);
  const [zoneId, setZoneId] = useState("ZONE-A");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [rendered, setRendered] = useState<Record<string, TelemetryState>>({});
  const [tracks, setTracks] = useState<Record<string, TrackResponse>>({});
  const [selectedAircraftId, setSelectedAircraftId] = useState<string | null>(null);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [backendStatus, setBackendStatus] = useState<"CHECKING" | "ONLINE" | "ERROR">("CHECKING");
  const [wsStatus, setWsStatus] = useState<"CONNECTING" | "OPEN" | "CLOSED" | "ERROR">("CLOSED");
  const [integrationStatus, setIntegrationStatus] = useState<"CHECKING" | "READY" | "DEGRADED">("CHECKING");
  const [sourceHealth, setSourceHealth] = useState<SourceHealth | null>(null);
  const [events, setEvents] = useState<EventFeed | null>(null);
  const [coordination, setCoordination] = useState<CoordinationRequest[]>([]);
  const [scenarioStatus, setScenarioStatus] = useState("STOPPED");
  const [lastRenderedAt, setLastRenderedAt] = useState<string | null>(null);
  const latencySamples = useRef<number[]>([]);
  const [latencySummary, setLatencySummary] = useState<{ sampleCount: number; withinTwoSecondsPct: number | null; p95Ms: number | null }>({ sampleCount: 0, withinTwoSecondsPct: null, p95Ms: null });
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const deltaTimers = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const zoneRef = useRef(zoneId);
  const cursorRef = useRef({ zoneId, cursor: 0, snapshotVersion: 0 });
  const snapshotRequest = useRef(0);
  const streamAttempt = useRef(0);
  const [streamGeneration, setStreamGeneration] = useState(0);
  const syncingRef = useRef(false);
  const pendingDeltas = useRef<DeltaEvent[]>([]);
  zoneRef.current = zoneId;

  const clearDeltaTimers = useCallback(() => {
    for (const timer of deltaTimers.current.values()) clearTimeout(timer);
    deltaTimers.current.clear();
  }, []);

  const loadSnapshot = useCallback(async (targetZoneId: string) => {
    const requestId = ++snapshotRequest.current;
    setBackendStatus("CHECKING");
    const next = await fetchSnapshot(targetZoneId);
    if (targetZoneId !== zoneRef.current || requestId !== snapshotRequest.current) return null;
    setSnapshot(next);
    setRendered(next.latest_state);
    clearDeltaTimers();
    cursorRef.current = { zoneId: targetZoneId, cursor: next.cursor, snapshotVersion: next.snapshot_version };
    setSelectedAircraftId((current) => current && next.latest_state[current] ? current : Object.keys(next.latest_state)[0] ?? null);
    setBackendStatus("ONLINE");
    setIntegrationStatus("CHECKING");
    void Promise.allSettled([
      fetchSourceHealth(),
      fetchEvents(targetZoneId),
      Promise.all(Object.keys(next.latest_state).slice(0, 20).map(async (aircraftId) => [aircraftId, await fetchTrack(aircraftId)] as const)),
      fetchCoordinationRequests(),
    ]).then((results) => {
      if (targetZoneId !== zoneRef.current || requestId !== snapshotRequest.current) return;
      let degraded = false;
      const [health, feed, trackEntries, requests] = results;
      if (health.status === "fulfilled") setSourceHealth(health.value); else degraded = true;
      if (feed.status === "fulfilled") setEvents(feed.value); else degraded = true;
      if (trackEntries.status === "fulfilled") setTracks(Object.fromEntries(trackEntries.value)); else degraded = true;
      if (requests.status === "fulfilled") setCoordination(requests.value); else degraded = true;
      setIntegrationStatus(degraded ? "DEGRADED" : "READY");
    });
    return next;
  }, [clearDeltaTimers]);

  useEffect(() => {
    fetchZones().then((items) => {
      setZones(items);
      if (items[0] && !items.some((item) => item.zone_id === zoneId)) setZoneId(items[0].zone_id);
    }).catch(() => setBackendStatus("ERROR"));
  }, []);

  useEffect(() => {
    loadSnapshot(zoneId).catch(() => setBackendStatus("ERROR"));
  }, [zoneId, loadSnapshot]);

  const applyIncomingDelta = useCallback((event: DeltaEvent) => {
    if (event.zone_id !== zoneRef.current || event.cursor <= cursorRef.current.cursor) return;
    cursorRef.current = { zoneId: event.zone_id, cursor: event.cursor, snapshotVersion: event.snapshot_version };
    const renderedAt = event.rendered_at ?? new Date().toISOString();
    setLastRenderedAt(renderedAt);
    const latencyMs = new Date(renderedAt).getTime() - new Date(event.observed_at).getTime();
    if (Number.isFinite(latencyMs) && latencyMs >= 0) {
      const samples = [...latencySamples.current, latencyMs].slice(-120); latencySamples.current = samples;
      const ordered = [...samples].sort((left, right) => left - right);
      setLatencySummary({ sampleCount: samples.length, withinTwoSecondsPct: Math.round((samples.filter((value) => value <= 2000).length / samples.length) * 10000) / 100, p95Ms: ordered[Math.max(0, Math.ceil(ordered.length * .95) - 1)] });
    }
    setSnapshot((current) => current ? applyDelta(current, event) : current);
    if (!event.payload.aircraft_id || !event.payload.latest_state) return;
    const aircraftId = event.payload.aircraft_id; const latest = event.payload.latest_state;
    const previousTimer = deltaTimers.current.get(aircraftId); if (previousTimer) clearTimeout(previousTimer);
    setRendered((current) => ({ ...current, [aircraftId]: interpolateTrack(current[aircraftId], latest) }));
    deltaTimers.current.set(aircraftId, setTimeout(() => { deltaTimers.current.delete(aircraftId); if (event.zone_id === zoneRef.current) setRendered((current) => ({ ...current, [aircraftId]: latest })); }, 260));
    setTracks((current) => ({ ...current, [aircraftId]: { aircraft_id: aircraftId, since: current[aircraftId]?.since ?? null, until: null, track: [latest, ...(current[aircraftId]?.track ?? [])].slice(0, 120) } }));
  }, []);

  useEffect(() => {
    if (snapshot?.zone.zone_id !== zoneId) return;
    let closed = false;
    const cleanup = connectZoneStream({
      zoneId,
      cursor: cursorRef.current.cursor,
      snapshotVersion: cursorRef.current.snapshotVersion,
      onStatus: (status) => {
        setWsStatus(status);
        if ((status === "CLOSED" || status === "ERROR") && !closed && !reconnectTimer.current) reconnectTimer.current = setTimeout(() => { reconnectTimer.current = null; setStreamGeneration((value) => value + 1); }, 1500);
      },
      onHello: () => {
        if (closed) return;
        syncingRef.current = true;
        loadSnapshot(zoneId).then(() => {
          if (closed) return;
          const queued = pendingDeltas.current.sort((left, right) => left.cursor - right.cursor); pendingDeltas.current = []; syncingRef.current = false;
          queued.forEach(applyIncomingDelta);
        }).catch(() => { if (!closed) { syncingRef.current = false; setBackendStatus("ERROR"); } });
      },
      onDelta: (event) => {
        if (syncingRef.current) pendingDeltas.current.push(event); else applyIncomingDelta(event);
      },
    });
    return () => {
      closed = true;
      cleanup();
      pendingDeltas.current = [];
      clearDeltaTimers();
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
    };
  }, [zoneId, snapshot?.zone.zone_id, streamGeneration, loadSnapshot, applyIncomingDelta, clearDeltaTimers]);

  const visibleAircraft = useMemo(() => {
    const states = Object.values(rendered);
    return states.filter((item) => {
      const mission = snapshot?.missions.find((intent) => intent.operation_id === item.identity.operation_id);
      return (filters.operator === "ALL" || item.identity.operator_id === filters.operator)
        && (filters.mission === "ALL" || mission?.mission_type === filters.mission)
        && (filters.state === "ALL" || item.status.operation_state === filters.state)
        && (filters.freshness === "ALL" || item.freshness === filters.freshness);
    });
  }, [rendered, filters, snapshot]);

  const selected = selectedAircraftId ? rendered[selectedAircraftId] ?? snapshot?.latest_state[selectedAircraftId] : null;
  const selectedMission = selected ? snapshot?.missions.find((intent) => intent.operation_id === selected.identity.operation_id) : null;
  const operators = snapshot?.operators ?? [];
  const missions = Array.from(new Set((snapshot?.missions ?? []).map((item) => item.mission_type)));
  const states = Array.from(new Set(Object.values(snapshot?.latest_state ?? {}).map((item) => item.status.operation_state).filter(Boolean))) as string[];

  async function runScenario(action: "start" | "stop" | "reset") {
    const result = await scenarioAction("abc-revalidation", action);
    setScenarioStatus(result.status);
    await loadSnapshot(zoneId);
  }

  return (
    <main className="min-h-screen bg-slate-100 text-slate-950">
      <header className="border-b border-slate-200 bg-white px-5 py-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold tracking-normal">MCL 공동 상황도</h1>
            <p className="text-xs text-slate-500">가상데이터 PoC · 현재 권역 {zoneId}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <StatusPill label="Backend" value={backendStatus} />
            <StatusPill label="MQTT" value={sourceHealth ? "CONFIGURED" : "NOT VERIFIED"} />
            <StatusPill label="Integrations" value={integrationStatus} />
            <StatusPill label="WebSocket" value={wsStatus} />
            <span className="rounded border border-slate-200 bg-slate-50 px-2 py-1 text-slate-600">rendered_at {lastRenderedAt ? new Date(lastRenderedAt).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "-"}</span>
            <span className="rounded border border-slate-200 bg-slate-50 px-2 py-1 text-slate-600" title="observed_at to rendered_at rolling window">latency n={latencySummary.sampleCount} · ≤2s {latencySummary.withinTwoSecondsPct === null ? "-" : `${latencySummary.withinTwoSecondsPct}%`} · P95 {latencySummary.p95Ms === null ? "-" : `${latencySummary.p95Ms}ms`}</span>
            <select className="h-8 rounded border border-slate-300 bg-white px-2" value={zoneId} onChange={(event) => setZoneId(event.target.value)} aria-label="권역 선택">
              {zones.map((zone) => <option key={zone.zone_id} value={zone.zone_id}>{zone.name}</option>)}
            </select>
            <button className="h-8 rounded border border-emerald-700 bg-emerald-700 px-3 text-white" onClick={() => runScenario("start")}>시작</button>
            <button className="h-8 rounded border border-slate-300 bg-white px-3" onClick={() => runScenario("stop")}>일시정지</button>
            <button className="h-8 rounded border border-slate-300 bg-white px-3" onClick={() => runScenario("reset")}>초기화</button>
            <span className="rounded border border-amber-300 bg-amber-50 px-2 py-1 font-semibold text-amber-900">가상데이터 PoC</span>
          </div>
        </div>
      </header>

      <div className="grid min-h-[calc(100vh-65px)] grid-cols-1 lg:grid-cols-[320px_minmax(520px,1fr)_360px]">
        <aside className="border-r border-slate-200 bg-white p-4">
          <FilterPanel filters={filters} setFilters={setFilters} operators={operators.map((item) => item.operator_id)} missions={missions} states={states} />
          <section className="mt-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold">기체 목록</h2>
              <span className="text-xs text-slate-500">{visibleAircraft.length}대 표시</span>
            </div>
            <div className="space-y-2" data-testid="aircraft-list">
              {visibleAircraft.map((item) => (
                <button
                  key={item.identity.aircraft_id}
                  className={`w-full rounded border p-3 text-left transition ${selectedAircraftId === item.identity.aircraft_id ? "border-slate-900 bg-slate-50" : "border-slate-200 bg-white hover:bg-slate-50"}`}
                  onClick={() => setSelectedAircraftId(item.identity.aircraft_id)}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm font-semibold">{item.identity.operation_id}</span>
                    <span className={`rounded border px-2 py-0.5 text-[11px] ${freshnessTone(item.freshness)}`}>{item.freshness}</span>
                  </div>
                  <div className="mt-2 flex items-center gap-2 text-xs text-slate-600">
                    <span style={{ color: operatorTone(item.identity.operator_id) }} className="font-semibold">{item.identity.operator_id}</span>
                    <span>{missionLabel(snapshot?.missions.find((mission) => mission.operation_id === item.identity.operation_id)?.mission_type)}</span>
                    <span>{item.status.operation_state ?? "-"}</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-500">마지막 수신 {timeAgo(item.envelope.received_at_utc)}</p>
                </button>
              ))}
            </div>
          </section>
        </aside>

        <KakaoSituationMap snapshot={snapshot} visibleAircraft={visibleAircraft} selectedAircraftId={selectedAircraftId} tracks={tracks} onSelectAircraft={setSelectedAircraftId} />

        <aside className="border-l border-slate-200 bg-white p-4">
          <section>
            <h2 className="text-sm font-semibold">선택 운항 상세</h2>
            {selected ? (
              <div className="mt-3 space-y-3 text-sm">
                <Detail label="익명 운항 ID" value={selected.identity.operation_id} />
                <Detail label="운영사 코드" value={selected.identity.operator_id} />
                <Detail label="운항 목적" value={missionLabel(selectedMission?.mission_type)} />
                <Detail label="상태" value={selected.status.operation_state ?? "-"} />
                <Detail label="고도" value={`${selected.position.altitude.value_m ?? "-"} m`} />
                <Detail label="고도 기준" value={selected.position.altitude.reference} />
                <Detail label="freshness" value={selected.freshness} />
                <Detail label="마지막 수신시각" value={selected.envelope.received_at_utc} />
                <Detail label="데이터 출처" value={`${selected.source.profile} · ${selected.source.protocol}`} />
                <Detail label="quality" value={`${selected.quality.validity}${selected.quality.warnings.length ? ` · ${selected.quality.warnings.join(", ")}` : ""}`} />
              </div>
            ) : <p className="mt-3 text-sm text-slate-500">기체를 선택하세요.</p>}
          </section>

          <section className="mt-6">
            <h2 className="text-sm font-semibold">최근 이벤트</h2>
            <div className="mt-2 max-h-44 space-y-2 overflow-auto text-xs">
              {(events?.events ?? []).slice(-8).reverse().map((event, index) => (
                <div key={String(event.event_id ?? event.request_id ?? index)} className="rounded border border-slate-200 bg-slate-50 p-2">
                  <p className="font-semibold">{String(event.event_type ?? event.status ?? "event")}</p>
                  <p className="mt-1 text-slate-500">{String(event.reason ?? event.request_id ?? event.created_at ?? "")}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="mt-6">
            <h2 className="text-sm font-semibold">integration health</h2>
            <div className="mt-2 space-y-2 text-xs">
              {(sourceHealth?.sources ?? []).map((source) => (
                <div key={source.source} className="flex items-center justify-between rounded border border-slate-200 px-2 py-2">
                  <span>{source.source}</span>
                  <span>{source.status} · {source.aircraft_count}대</span>
                </div>
              ))}
            </div>
          </section>

          <section className="mt-6 rounded border border-dashed border-slate-300 bg-slate-50 p-3">
            <h2 className="text-sm font-semibold">4D·조정</h2>
            <p className="mt-2 text-xs text-slate-500">다음 단계에서 overlap candidate, coordination request, revalidation 상세를 연결합니다.</p>
            <p className="mt-3 rounded border border-amber-300 bg-amber-50 p-2 text-xs font-medium text-amber-950">본 수치는 PoC 기능시험을 위한 내부 설정값이며 실제 비행 안전기준이나 법적 분리기준이 아닙니다.</p>
          </section>

          <section className="mt-6" aria-label="관리자 조정 및 감사">
            <h2 className="text-sm font-semibold">관리자 조정 · 감사</h2>
            {coordination.map((request) => (
              <div key={request.request_id} className="mt-2 rounded border border-slate-200 p-3 text-xs">
                <p className="font-semibold">{request.request_id} · {request.status}</p>
                <p className="mt-1 text-slate-600">근거 {request.event_evidence?.overlap_candidate_id ?? "-"} · 권고 {request.recommendations.map((item) => item.type).join(", ")}</p>
                <p className="mt-1 text-slate-600">운영사 응답 {request.operator_response_status} · 변경 revision {request.changed_revision?.revision ?? "미수신"}</p>
                <p className="mt-1 text-slate-600">최종 재검증 {request.final_revalidation?.status ?? "대기"} · 차단/재조정 {request.resolution_status}</p>
                <p className="mt-1 text-slate-500">감사 {request.audit.length}건 · snapshot {request.final_revalidation?.snapshot_id ?? "-"}</p>
              </div>
            ))}
          </section>
        </aside>
      </div>
    </main>
  );
}

function StatusPill({ label, value }: { label: string; value: string }) {
  const good = ["ONLINE", "OPEN", "CONFIGURED"].includes(value);
  const bad = ["ERROR", "CLOSED"].includes(value);
  return <span className={`rounded border px-2 py-1 ${good ? "border-emerald-200 bg-emerald-50 text-emerald-800" : bad ? "border-rose-200 bg-rose-50 text-rose-800" : "border-slate-200 bg-slate-50 text-slate-700"}`}>{label} {value}</span>;
}

function FilterPanel({ filters, setFilters, operators, missions, states }: { filters: Filters; setFilters: (filters: Filters) => void; operators: string[]; missions: string[]; states: string[] }) {
  return (
    <section aria-label="필터">
      <h2 className="text-sm font-semibold">필터</h2>
      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <Select label="운영사" value={filters.operator} values={operators} onChange={(operator) => setFilters({ ...filters, operator })} />
        <Select label="운항 목적" value={filters.mission} values={missions} formatter={missionLabel} onChange={(mission) => setFilters({ ...filters, mission })} />
        <Select label="운항 상태" value={filters.state} values={states} onChange={(state) => setFilters({ ...filters, state })} />
        <Select label="품질" value={filters.freshness} values={["LIVE", "DELAYED", "STALE", "OFFLINE"] satisfies Freshness[]} onChange={(freshness) => setFilters({ ...filters, freshness })} />
      </div>
    </section>
  );
}

function Select({ label, value, values, formatter, onChange }: { label: string; value: string; values: string[]; formatter?: (value: string) => string; onChange: (value: string) => void }) {
  return (
    <label className="space-y-1">
      <span className="text-slate-500">{label}</span>
      <select className="h-8 w-full rounded border border-slate-300 bg-white px-2" value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="ALL">전체</option>
        {values.map((item) => <option key={item} value={item}>{formatter ? formatter(item) : item}</option>)}
      </select>
    </label>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-2">
      <span className="text-xs text-slate-500">{label}</span>
      <span className="max-w-[210px] break-words text-right font-medium">{value}</span>
    </div>
  );
}
