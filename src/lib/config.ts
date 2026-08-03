export const backendHttpBase = process.env.NEXT_PUBLIC_BACKEND_HTTP_BASE ?? "http://localhost:8000";

export function backendWsBase(): string {
  const explicit = process.env.NEXT_PUBLIC_BACKEND_WS_BASE;
  if (explicit) return explicit;
  return backendHttpBase.replace(/^http/, "ws");
}

export function hasKakaoKey(): boolean {
  return Boolean(process.env.NEXT_PUBLIC_KAKAO_MAP_JS_KEY);
}
