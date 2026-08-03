import type { Freshness } from "@/types/mcl";

export function timeAgo(value?: string | null): string {
  if (!value) return "-";
  const diff = Date.now() - new Date(value).getTime();
  if (!Number.isFinite(diff)) return "-";
  if (diff < 1000) return "방금";
  const seconds = Math.floor(diff / 1000);
  if (seconds < 60) return `${seconds}s 전`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m 전`;
  return new Date(value).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });
}

export function missionLabel(value?: string): string {
  if (value === "delivery") return "배송";
  if (value === "inspection") return "점검";
  if (value === "patrol") return "순찰";
  return value ?? "-";
}

export function freshnessTone(freshness: Freshness): string {
  if (freshness === "LIVE") return "bg-emerald-100 text-emerald-800 border-emerald-200";
  if (freshness === "DELAYED") return "bg-amber-100 text-amber-900 border-amber-200";
  if (freshness === "STALE") return "bg-stone-200 text-stone-800 border-stone-300";
  return "bg-rose-100 text-rose-800 border-rose-200";
}

export function operatorTone(operatorId: string): string {
  if (operatorId.endsWith("A")) return "#2563eb";
  if (operatorId.endsWith("B")) return "#dc2626";
  if (operatorId.endsWith("C")) return "#16a34a";
  return "#7c3aed";
}
