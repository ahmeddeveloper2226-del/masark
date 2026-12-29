// Everything that is calculated and drawn by itself: { kind, params, say } -> something the stage can show.
import shapes from "./shapes.js";
import space from "./space.js";
import exact from "./exact.js";
import more from "./more.js";
import light from "./light.js";
const ALL = { ...shapes, ...space, ...exact, ...more, ...light };
export const kinds = Object.keys(ALL);
export const build = (p) => { const make = ALL[p.kind]; if (!make) throw new Error("unknown figure " + p.kind); return make(p.params || {}, p.say || []); };
