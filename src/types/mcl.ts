export type Freshness = "LIVE" | "DELAYED" | "STALE" | "OFFLINE";
export type Validity = "VALID" | "WARNING" | "INVALID" | "QUARANTINED";

export type Zone = {
  zone_id: string;
  name: string;
  center: [number, number];
  boundary: [number, number][];
  map_settings?: {
    center: [number, number];
    zoom: number;
    min_zoom: number;
    max_zoom: number;
    coordinate_order: "lat_lon";
  };
};

export type Operator = {
  operator_id: string;
  name: string;
};

export type TelemetryState = {
  envelope: {
    message_id: string;
    observed_at_utc: string;
    received_at_utc: string;
    sequence?: number | null;
  };
  source: {
    source_type: string;
    vendor: string;
    profile: string;
    protocol: string;
    source_device_id: string;
    adapter_version?: string;
  };
  identity: {
    operator_id: string;
    aircraft_id: string;
    operation_id: string;
    mission_id: string;
    zone_id: string;
  };
  position: {
    lat_deg: number | null;
    lon_deg: number | null;
    altitude: {
      value_m: number | null;
      reference: string;
    };
    accuracy_m?: number | null;
  };
  motion?: {
    ground_speed_mps?: number | null;
    vertical_speed_mps?: number | null;
    heading_deg?: number | null;
  };
  status: {
    operation_state?: string | null;
    raw_state?: string | null;
    connection_state?: string | null;
  };
  quality: {
    validity: Validity;
    age_ms: number;
    warnings: string[];
    transforms: string[];
    lineage?: Record<string, unknown>;
  };
  freshness: Freshness;
  quality_summary?: {
    validity: Validity;
    warnings: string[];
    age_ms: number;
  };
  last_normal_observed_at?: string | null;
};

export type AircraftSummary = {
  aircraft_id: string;
  operator_id: string;
  operation_id: string;
  mission_id: string;
  latest_state: TelemetryState;
};

export type FlightIntent = {
  operation_id: string;
  operator_id: string;
  aircraft_id: string;
  zone_id: string;
  mission_type: "delivery" | "inspection" | "patrol" | string;
  state: string;
  starts_at: string;
  ends_at: string;
  altitude_m: number;
  altitude_ref: string;
  route: [number, number][];
  revision: number;
};

export type Snapshot = {
  snapshot_id: string;
  snapshot_version: number;
  cursor: number;
  generated_at: string;
  zone: Zone;
  operators: Operator[];
  aircraft: AircraftSummary[];
  missions: FlightIntent[];
  flight_intents: FlightIntent[];
  plan_paths: Pick<FlightIntent, "operation_id" | "aircraft_id" | "operator_id" | "route" | "altitude_m" | "starts_at" | "ends_at">[];
  latest_state: Record<string, TelemetryState>;
  quality: {
    excluded_validity: Validity[];
    stale_seconds: number;
    delayed_seconds: number;
  };
  freshness: Record<string, Freshness>;
  last_normal_observed_at: string | null;
  overlap_candidates: unknown[];
  coordination_requests: unknown[];
};

export type CoordinationRequest = {
  request_id: string;
  status: string;
  resolution_status: string;
  event_evidence?: { overlap_candidate_id?: string; rule_version?: string };
  recommendations: Array<{ recommendation_id: string; type: string; status: string }>;
  operator_response_status: string;
  changed_revision?: { revision: number; message_id: string };
  final_revalidation?: { status: string; snapshot_id: string; overlaps: unknown[] };
  audit: Array<{ audit_id: string; state: string; action: string; created_at: string }>;
};

export type DeltaEvent = {
  event_id: string;
  event_type: "telemetry.delta" | "quality.delta" | "coordination.delta" | "source_health.delta" | "stream.resync_required";
  zone_id: string;
  cursor: number;
  snapshot_version: number;
  observed_at: string;
  received_at: string;
  processed_at: string;
  published_at: string;
  payload: {
    aircraft_id?: string;
    latest_state?: TelemetryState;
    [key: string]: unknown;
  };
  rendered_at?: string;
};

export type SourceHealth = {
  generated_at: string;
  profiles: string[];
  sources: Array<{
    source: string;
    status: "ONLINE" | "STALE" | "OFFLINE";
    last_observed_at: string | null;
    aircraft_count: number;
  }>;
  mqtt: {
    keep_alive_s: number;
    heartbeat_s: number;
    reconnect_backoff_s: number[];
    lwt_offline: boolean;
  };
};

export type EventFeed = {
  generated_at: string;
  events: Array<Record<string, unknown>>;
};

export type Scenario = {
  scenario_id: string;
  name: string;
  zone_id: string;
  status: string;
  tick_seconds: number;
  updated_at: string;
};

export type TrackResponse = {
  aircraft_id: string;
  track: TelemetryState[];
  since: string | null;
  until: string | null;
};
