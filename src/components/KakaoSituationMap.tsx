"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { loadKakaoMaps, type KakaoCustomOverlay, type KakaoMap, type KakaoOverlay, type KakaoPathOverlay } from "@/lib/kakao";
import { operatorTone } from "@/lib/format";
import type { Snapshot, TelemetryState, TrackResponse } from "@/types/mcl";

type Props = { snapshot: Snapshot | null; visibleAircraft: TelemetryState[]; selectedAircraftId: string | null; tracks: Record<string, TrackResponse>; onSelectAircraft: (aircraftId: string) => void };
type MarkerRecord = { overlay: KakaoCustomOverlay; button: HTMLButtonElement; handler: () => void };
const level = 5;
const fallbackCenter: [number, number] = [35.1796, 128.9382];
function validPoint(point: unknown): point is [number, number] { return Array.isArray(point) && point.length >= 2 && Number.isFinite(point[0]) && Number.isFinite(point[1]); }
function latLng(point: [number, number]) { if (!validPoint(point)) throw new Error("Kakao map received an invalid latitude/longitude"); return new window.kakao!.maps!.LatLng(point[0], point[1]); }
function debugMap(event: string, details?: unknown) { if (process.env.NODE_ENV === "development") console.debug("[MCL Kakao map]", event, details ?? ""); }

function paintMarker(button: HTMLButtonElement, item: TelemetryState, selected: boolean) {
  const stale = item.freshness === "STALE" || item.freshness === "OFFLINE";
  const delayed = item.freshness === "DELAYED";
  button.setAttribute("aria-label", item.identity.aircraft_id);
  button.textContent = item.identity.operator_id.replace("OP-", "");
  button.style.cssText = `width:${selected ? 34 : 28}px;height:${selected ? 34 : 28}px;border-radius:999px;border:2px solid ${selected ? "#111827" : "#ffffff"};background:${stale ? "#78716c" : operatorTone(item.identity.operator_id)};box-shadow:0 8px 18px rgba(15,23,42,.22);opacity:${stale ? ".58" : "1"};display:grid;place-items:center;color:white;font:700 11px system-ui;${delayed ? "outline:3px solid #f59e0b;" : ""}`;
}

export function KakaoSituationMap({ snapshot, visibleAircraft, selectedAircraftId, tracks, onSelectAircraft }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [container, setContainer] = useState<HTMLDivElement | null>(null);
  const mapRef = useRef<KakaoMap | null>(null);
  const boundaryRef = useRef<KakaoOverlay | null>(null);
  const planRefs = useRef(new Map<string, KakaoPathOverlay>());
  const trackRefs = useRef(new Map<string, KakaoPathOverlay>());
  const markerRefs = useRef(new Map<string, MarkerRecord>());
  const activeZoneRef = useRef<string | null>(null);
  const selectedCenterRef = useRef<string | null>(null);
  const layoutZoneRef = useRef<string | null>(null);
  const selectRef = useRef(onSelectAircraft);
  const statesRef = useRef<TelemetryState[]>(visibleAircraft);
  const [sdkState, setSdkState] = useState<"missing-key" | "loading" | "ready" | "error">("loading");
  const [, setMapError] = useState<string | null>(null);
  const key = process.env.NEXT_PUBLIC_KAKAO_MAP_JS_KEY;
  selectRef.current = onSelectAircraft;
  statesRef.current = visibleAircraft;
  const zoneId = snapshot?.zone.zone_id;
  const selected = useMemo(() => visibleAircraft.find((item) => item.identity.aircraft_id === selectedAircraftId) ?? null, [selectedAircraftId, visibleAircraft]);
  const center = snapshot && validPoint(snapshot.zone.map_settings?.center ?? snapshot.zone.center) ? snapshot.zone.map_settings?.center ?? snapshot.zone.center : fallbackCenter;
  const setContainerNode = useCallback((node: HTMLDivElement | null) => { containerRef.current = node; setContainer(node); }, []);

  const clearDynamic = useCallback(() => {
    boundaryRef.current?.setMap(null); boundaryRef.current = null;
    for (const overlay of planRefs.current.values()) overlay.setMap(null); planRefs.current.clear();
    for (const overlay of trackRefs.current.values()) overlay.setMap(null); trackRefs.current.clear();
    for (const record of markerRefs.current.values()) { record.button.removeEventListener("click", record.handler); record.overlay.setMap(null); }
    markerRefs.current.clear();
  }, []);

  useEffect(() => {
    if (!key) { setSdkState("missing-key"); return; }
    setSdkState("loading");
    loadKakaoMaps(key).then(() => { debugMap("SDK load complete"); setSdkState("ready"); }).catch((error: Error) => { debugMap("SDK load failed", error.message); setSdkState("error"); });
  }, [key]);

  useEffect(() => {
    if (sdkState !== "ready" || !container || !window.kakao?.maps) return;
    if (!mapRef.current) {
      try {
        const rect = container.getBoundingClientRect(); debugMap("Map constructor", { width: rect.width, height: rect.height, center });
        mapRef.current = new window.kakao.maps.Map(container, { center: latLng(center), level });
        debugMap("Map ref set", Boolean(mapRef.current));
      } catch (error) {
        const message = error instanceof Error ? error.message : "Unknown Kakao map creation error";
        debugMap("Map constructor failed", message); setMapError(message); return;
      }
    }
    if (activeZoneRef.current !== zoneId) {
      clearDynamic(); activeZoneRef.current = zoneId ?? null; selectedCenterRef.current = null; layoutZoneRef.current = null;
      mapRef.current.setCenter(latLng(center));
      mapRef.current.setLevel?.(level);
    }
  }, [sdkState, container, zoneId, clearDynamic]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !container) return;
    const relayout = () => {
      const rect = container.getBoundingClientRect(); debugMap("Container size", { width: rect.width, height: rect.height });
      if (rect.width <= 0 || rect.height <= 0) return;
      map.relayout?.();
      if (layoutZoneRef.current !== activeZoneRef.current) { map.setCenter(latLng(center)); layoutZoneRef.current = activeZoneRef.current; }
    };
    relayout();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(relayout); observer.observe(container);
    return () => observer.disconnect();
  }, [sdkState, container, zoneId]);

  useEffect(() => () => { clearDynamic(); mapRef.current = null; }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !snapshot || activeZoneRef.current !== zoneId) return;
    boundaryRef.current?.setMap(null);
    try { boundaryRef.current = new window.kakao!.maps!.Polygon({ map, path: snapshot.zone.boundary.filter(validPoint).map(latLng), strokeWeight: 3, strokeColor: "#0f766e", strokeOpacity: .9, fillColor: "#14b8a6", fillOpacity: .08 }); } catch (error) { debugMap("Boundary overlay failed", error); }
  }, [sdkState, zoneId, snapshot?.zone.boundary]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !snapshot || activeZoneRef.current !== zoneId) return;
    const wanted = new Set(snapshot.plan_paths.map((path) => path.operation_id));
    for (const [id, overlay] of planRefs.current) if (!wanted.has(id)) { overlay.setMap(null); planRefs.current.delete(id); }
    snapshot.plan_paths.forEach((path) => {
      const points = path.route.filter(validPoint).map(latLng); if (points.length < 2) return; const existing = planRefs.current.get(path.operation_id);
      if (existing?.setPath) existing.setPath(points);
      else planRefs.current.set(path.operation_id, new window.kakao!.maps!.Polyline({ map, path: points, strokeWeight: 4, strokeColor: operatorTone(path.operator_id), strokeOpacity: .42, strokeStyle: "dash" }));
    });
  }, [sdkState, zoneId, snapshot?.plan_paths]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !snapshot || activeZoneRef.current !== zoneId) return;
    const visibleIds = new Set(visibleAircraft.map((item) => item.identity.aircraft_id));
    for (const [id, record] of markerRefs.current) if (!visibleIds.has(id)) { record.button.removeEventListener("click", record.handler); record.overlay.setMap(null); markerRefs.current.delete(id); }
    visibleAircraft.forEach((item) => {
      const id = item.identity.aircraft_id;
      if (!Number.isFinite(item.position.lat_deg) || !Number.isFinite(item.position.lon_deg)) return;
      const position = latLng([item.position.lat_deg!, item.position.lon_deg!]);
      const current = markerRefs.current.get(id);
      if (current) { paintMarker(current.button, item, id === selectedAircraftId); current.overlay.setPosition?.(position); current.overlay.setContent?.(current.button); return; }
      const button = document.createElement("button"); paintMarker(button, item, id === selectedAircraftId);
      const handler = () => selectRef.current(id); button.addEventListener("click", handler);
      markerRefs.current.set(id, { button, handler, overlay: new window.kakao!.maps!.CustomOverlay({ map, position, content: button, yAnchor: .5 }) });
    });
  }, [sdkState, zoneId, visibleAircraft, selectedAircraftId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !snapshot || activeZoneRef.current !== zoneId) return;
    const wanted = new Set(Object.keys(tracks).filter((id) => markerRefs.current.has(id)));
    for (const [id, overlay] of trackRefs.current) if (!wanted.has(id)) { overlay.setMap(null); trackRefs.current.delete(id); }
    for (const [id, track] of Object.entries(tracks)) {
      const item = snapshot.latest_state[id]; if (!item || !markerRefs.current.has(id)) continue;
      const points = track.track.filter((state) => Number.isFinite(state.position.lat_deg) && Number.isFinite(state.position.lon_deg)).map((state) => latLng([state.position.lat_deg!, state.position.lon_deg!]));
      if (points.length < 2) continue;
      const existing = trackRefs.current.get(id); if (existing?.setPath) existing.setPath([...points].reverse());
      else trackRefs.current.set(id, new window.kakao!.maps!.Polyline({ map, path: [...points].reverse(), strokeWeight: 3, strokeColor: operatorTone(item.identity.operator_id), strokeOpacity: .9 }));
    }
  }, [sdkState, zoneId, tracks, snapshot?.latest_state]);

  useEffect(() => {
    const map = mapRef.current; const centerKey = selectedAircraftId ? `${zoneId}:${selectedAircraftId}` : null;
    if (!map || !selected || !centerKey || selectedCenterRef.current === centerKey || !Number.isFinite(selected.position.lat_deg) || !Number.isFinite(selected.position.lon_deg)) return;
    selectedCenterRef.current = centerKey; map.setCenter(latLng([selected.position.lat_deg!, selected.position.lon_deg!]));
  }, [sdkState, selectedAircraftId, zoneId]);

  return <section className="relative min-h-[620px] overflow-hidden border-x border-slate-200 bg-slate-100" aria-label="공동 상황 지도">
    <div ref={setContainerNode} data-testid="kakao-map" className="absolute inset-0 min-h-[620px]" />
    {sdkState === "missing-key" && <div className="absolute inset-0 grid place-items-center bg-slate-950/85 p-8 text-center text-white"><div className="max-w-md"><p className="text-lg font-semibold">Kakao Maps JavaScript API 키가 필요합니다.</p><p className="mt-3 text-sm text-slate-200">환경변수 NEXT_PUBLIC_KAKAO_MAP_JS_KEY를 설정하면 지도가 표시됩니다.</p></div></div>}
    {sdkState === "error" && <div className="absolute inset-0 grid place-items-center bg-rose-950/80 p-8 text-center text-white"><p>지도 SDK를 불러오지 못했습니다. 키 종류와 등록 도메인을 확인하세요.</p></div>}
    <div className="absolute right-4 top-4 flex gap-2 rounded border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-sm"><span>계획 경로</span><span>실제 항적</span></div>
  </section>;
}
