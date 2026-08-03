declare global {
  interface Window {
    kakao?: { maps?: KakaoMapsApi };
  }
}

export type KakaoLatLng = unknown;
export type KakaoMapOptions = { center: KakaoLatLng; level: number };
export type KakaoMap = { setCenter: (latlng: KakaoLatLng) => void; setLevel?: (level: number) => void; relayout?: () => void };
export type KakaoOverlay = { setMap: (map: KakaoMap | null) => void };
export type KakaoPathOverlay = KakaoOverlay & { setPath?: (path: KakaoLatLng[]) => void };
export type KakaoCustomOverlay = KakaoOverlay & { setPosition?: (position: KakaoLatLng) => void; setContent?: (content: string | HTMLElement) => void };
export type KakaoPolygonOptions = { map: KakaoMap; path: KakaoLatLng[]; strokeWeight: number; strokeColor: string; strokeOpacity: number; fillColor: string; fillOpacity: number };
export type KakaoPolylineOptions = { map: KakaoMap; path: KakaoLatLng[]; strokeWeight: number; strokeColor: string; strokeOpacity: number; strokeStyle?: string };
export type KakaoCustomOverlayOptions = { map: KakaoMap; position: KakaoLatLng; content: string | HTMLElement; yAnchor?: number };
export type KakaoMapsApi = {
  load: (callback: () => void) => void;
  LatLng: new (lat: number, lng: number) => KakaoLatLng;
  Map: new (container: HTMLElement, options: KakaoMapOptions) => KakaoMap;
  Polygon: new (options: KakaoPolygonOptions) => KakaoPathOverlay;
  Polyline: new (options: KakaoPolylineOptions) => KakaoPathOverlay;
  CustomOverlay: new (options: KakaoCustomOverlayOptions) => KakaoCustomOverlay;
};

const scriptId = "mcl-kakao-maps-sdk";
const loadTimeoutMs = 20000;
let loadingPromise: Promise<void> | null = null;

function mapsApi(): KakaoMapsApi | null {
  const maps = window.kakao?.maps;
  return maps && typeof maps.load === "function" ? maps : null;
}

function readyPromise(): Promise<void> {
  const maps = mapsApi();
  if (!maps) return Promise.reject(new Error("Kakao Maps SDK loaded without a usable maps API"));
  return new Promise((resolve, reject) => {
    try { maps.load(resolve); } catch { reject(new Error("Kakao Maps SDK initialization failed")); }
  });
}

export function loadKakaoMaps(key: string): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (!key.trim()) return Promise.reject(new Error("Kakao Maps JavaScript key is required"));
  if (mapsApi()) return readyPromise();
  if (loadingPromise) return loadingPromise;

  loadingPromise = new Promise((resolve, reject) => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    let script = document.getElementById(scriptId) as HTMLScriptElement | null;
    const finish = () => { if (timer) clearTimeout(timer); loadingPromise = null; resolve(); };
    const fail = (message: string) => {
      if (timer) clearTimeout(timer);
      script?.remove();
      loadingPromise = null;
      reject(new Error(message));
    };
    const initialize = () => { readyPromise().then(finish).catch((error: Error) => fail(error.message)); };
    if (!script) {
      script = document.createElement("script");
      script.id = scriptId;
      script.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${encodeURIComponent(key)}&autoload=false`;
      script.async = true;
      script.onload = initialize;
      script.onerror = () => fail("Kakao Maps SDK script request failed");
      document.head.appendChild(script);
    } else {
      script.addEventListener("load", initialize, { once: true });
      script.addEventListener("error", () => fail("Kakao Maps SDK script request failed"), { once: true });
    }
    timer = setTimeout(() => fail("Kakao Maps SDK load timed out"), loadTimeoutMs);
  });
  return loadingPromise;
}

export function resetKakaoMapsLoaderForTests(): void {
  loadingPromise = null;
  document.getElementById(scriptId)?.remove();
}

export {};
