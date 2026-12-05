/**
 * Entry point of the website's interactive tools inside the Masark app (WebView).
 * The page is served by the app's own localhost server (lib/core/web/local_asset_server.dart),
 * so ES modules, the import map and fetch("/assets/data/world.json") work exactly like on the website.
 *
 *   /skeleton.html?lang=ar&theme=dark   -> 3D skeleton (Biology)
 *   /map.html?lang=en&theme=light       -> interactive world map (Geography)
 *
 * Talks to Flutter through the "MasarkApp" JavaScript channel: "ready" or "error:<message>".
 * Flutter can call window.masarkSetTheme("dark" | "light") and window.masarkBack() (returns true when
 * it closed something inside the tool, e.g. the search panel or a selected bone).
 */
const params = new URLSearchParams(location.search);
const lang = params.get("lang") === "en" ? "en" : "ar";
const root = document.documentElement;
root.lang = lang;
root.dir = lang === "ar" ? "rtl" : "ltr";
root.dataset.theme = params.get("theme") === "dark" ? "dark" : "light";

const post = (msg) => {
  try { window.MasarkApp && window.MasarkApp.postMessage(String(msg)); } catch { /* not in the app */ }
};
let mounted = false;
window.addEventListener("error", (e) => { if (!mounted) post("error:" + (e.message || "script error")); });
window.addEventListener("unhandledrejection", (e) => {
  if (!mounted) post("error:" + ((e.reason && e.reason.message) || e.reason || "load error"));
});

window.masarkSetTheme = (theme) => { root.dataset.theme = theme === "dark" ? "dark" : "light"; };

/** Android back button: close an open panel first (the viewers close search / deselect on Escape). */
window.masarkBack = () => {
  const visible = (sel) => document.querySelector(sel + ":not([hidden])");
  // a running quiz: the quiz tool button toggles it off
  if (visible(".sk-quiz") || visible(".gm-quiz")) {
    const btn = document.querySelector('[data-t="quiz"]');
    if (btn) { btn.click(); return true; }
  }
  // the search panel or a selected item: the viewers close these on Escape
  if (visible(".sk-search") || visible(".gm-search") || visible(".sk-card") || visible(".gm-card")) {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    return true;
  }
  return false;
};

// Phones report a 2.5-3.5x pixel ratio and both viewers draw at up to 2x. At 1.5x a phone screen
// still looks sharp and there are ~44% fewer pixels to draw on every frame: smoother turning,
// panning and zooming. (Both viewers read window.devicePixelRatio, so this is the only change.)
const MAX_PIXEL_RATIO = 1.5;
try {
  const real = window.devicePixelRatio || 1;
  Object.defineProperty(window, "devicePixelRatio", {
    configurable: true,
    get: () => Math.min(real, MAX_PIXEL_RATIO),
  });
} catch { /* keep the real ratio */ }

const tool = document.body.dataset.tool;
const host = document.getElementById("host");
try {
  if (tool === "skeleton") {
    const { mountSkeleton } = await import("/assets/js/skeleton/skeleton-viewer.js");
    window.masarkTool = await mountSkeleton(host, { lang });
  } else {
    const { mountGeoMap } = await import("/assets/js/geo/geo-viewer.js");
    window.masarkTool = await mountGeoMap(host, { lang });
  }
  mounted = true;
  post("ready");
} catch (e) {
  post("error:" + ((e && e.message) || e));
}
