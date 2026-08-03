import { backendHttpBase } from "@/lib/config";
import type { CoordinationRequest, EventFeed, Scenario, Snapshot, SourceHealth, TrackResponse, Zone } from "@/types/mcl";

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${backendHttpBase}${path}`, {
    ...init,
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!response.ok) throw new Error(`${path} failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export function fetchZones() {
  return getJson<Zone[]>("/zones");
}

export function fetchSnapshot(zoneId: string) {
  return getJson<Snapshot>(`/zones/${encodeURIComponent(zoneId)}/snapshot`);
}

export function fetchTrack(aircraftId: string) {
  const since = new Date(Date.now() - 10 * 60 * 1000).toISOString();
  return getJson<TrackResponse>(`/aircraft/${encodeURIComponent(aircraftId)}/track?since=${encodeURIComponent(since)}&limit=120`);
}

export function fetchSourceHealth() {
  return getJson<SourceHealth>("/sources/health");
}

export function fetchEvents(zoneId: string) {
  return getJson<EventFeed>(`/events?zone_id=${encodeURIComponent(zoneId)}&limit=80`);
}

export function fetchCoordinationRequests() {
  return getJson<CoordinationRequest[]>("/coordination-requests");
}

export function scenarioAction(scenarioId: string, action: "start" | "stop" | "reset") {
  return getJson<Scenario>(`/scenarios/${encodeURIComponent(scenarioId)}/${action}`, {
    method: "POST",
    headers: { "x-mcl-role": "developer" },
    body: "{}",
  });
}
