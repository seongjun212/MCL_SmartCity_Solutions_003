import { backendWsBase } from "@/lib/config";
import type { DeltaEvent } from "@/types/mcl";

type ConnectArgs = {
  zoneId: string;
  cursor?: number;
  snapshotVersion?: number;
  onHello: (message: Record<string, unknown>) => void;
  onDelta: (event: DeltaEvent) => void;
  onStatus: (status: "CONNECTING" | "OPEN" | "CLOSED" | "ERROR") => void;
};

export function connectZoneStream(args: ConnectArgs): () => void {
  const params = new URLSearchParams();
  if (args.cursor !== undefined) params.set("cursor", String(args.cursor));
  if (args.snapshotVersion !== undefined) params.set("snapshot_version", String(args.snapshotVersion));
  const suffix = params.toString() ? `?${params.toString()}` : "";
  const socket = new WebSocket(`${backendWsBase()}/zones/${encodeURIComponent(args.zoneId)}/stream${suffix}`);
  let intentionalClose = false;

  args.onStatus("CONNECTING");
  socket.onopen = () => args.onStatus("OPEN");
  socket.onerror = () => { if (!intentionalClose) args.onStatus("ERROR"); };
  socket.onclose = () => { if (!intentionalClose) args.onStatus("CLOSED"); };
  socket.onmessage = (message) => {
    let parsed: DeltaEvent | Record<string, unknown>;
    try { parsed = JSON.parse(message.data as string) as DeltaEvent | Record<string, unknown>; } catch { args.onStatus("ERROR"); return; }
    if (parsed.event_type === "stream.hello") {
      args.onHello(parsed);
      return;
    }
    if (parsed.event_type === "stream.resync_required") {
      args.onHello(parsed);
      return;
    }
    args.onDelta({ ...(parsed as DeltaEvent), rendered_at: new Date().toISOString() });
  };

  return () => { intentionalClose = true; socket.close(); };
}
