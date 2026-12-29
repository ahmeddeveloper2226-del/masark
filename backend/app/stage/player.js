// The page in which one animation plays, inside the app (a WebView) and inside the dashboard (an iframe).
// It is told what to do with window.masark.<name>(value), or with a message {do: name, value}; it answers with JSON:
//   {hello} it is there · {ready, steps, total} loaded · {step} · {playing, ended} · {shot} a picture of now · {fail} it cannot play this
import { CSS, Stage } from "./engine.js";

const tell = (m) => { const s = JSON.stringify(m); if (window.MasarkStage) window.MasarkStage.postMessage(s); else if (window.parent !== window) window.parent.postMessage({ stage: s }, location.origin); else (window.told ||= []).push(m); };
const style = document.createElement("style"); style.textContent = CSS; document.head.append(style);
const phone = matchMedia("(pointer: coarse)").matches;
let stage = null, slow = 0, quiet = null;

/** A weak phone gets fewer points on the picture instead of a slow film. */
const watch = () => { let last = 0; const see = (n) => { if (stage?.playing) { if (last) { slow = n - last > 45 ? slow + 1 : Math.max(0, slow - 0.5); if (slow > 25 && (stage.o.ratio ?? 2) > 0.8) { stage.o.ratio = Math.max(0.8, Math.min(stage.o.ratio ?? 2, devicePixelRatio || 1) * 0.72); stage.fit(); slow = -20; } } last = n; } else last = 0; requestAnimationFrame(see); }; requestAnimationFrame(see); };

const can = {
  load(p) { clearTimeout(quiet); try { if (!stage.show || p) stage.pause(); stage.load(typeof p === "string" ? JSON.parse(p) : p); } catch (e) { tell({ fail: String(e?.message || e).slice(0, 200) }); } },
  play: () => stage.play(), pause: () => stage.pause(), seek: (t) => stage.seek(t),
  step(i) { stage.pause(); stage.seek(stage.show?.steps[i] ?? 0); stage.play(); },
  end() { stage.pause(); stage.seek(stage.show?.total ?? 0); },
  turn: ([a, b]) => stage.turn(a, b),
  shot() { try { stage.draw(); tell({ shot: stage.canvas.toDataURL("image/jpeg", 0.72) }); } catch { /* the picture is an extra */ } },
};
try {
  stage = new Stage(document.getElementById("stage"), { say: tell, tap: window.parent !== window, ratio: phone ? 2 : 2 }); watch();
  window.masark = Object.fromEntries(Object.entries(can).map(([k, f]) => [k, (v) => { try { f(v); } catch (e) { tell({ fail: String(e?.message || e).slice(0, 200) }); } }]));
  window.addEventListener("message", (e) => { if (e.origin === location.origin && e.data && window.masark[e.data.do]) window.masark[e.data.do](e.data.value); });
  document.addEventListener("visibilitychange", () => document.hidden && stage.pause());
  tell({ hello: true });
} catch (e) { tell({ fail: String(e?.message || e).slice(0, 200) }); }
