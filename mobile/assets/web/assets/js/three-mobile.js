/**
 * three.js for the app's WebView: the same library as the website, with a phone-friendly renderer.
 * skeleton.html's import map points "three" here; this file loads the real module by path, so the
 * website's skeleton viewer runs unchanged. What the renderer does differently on a phone:
 *
 *  1. Draws a frame only when something on screen changed. The viewer asks for a frame 60 times a
 *     second even when the model stands still; now an idle model costs (almost) nothing, so the phone
 *     stays cool and the GPU is free the moment the student touches it again.
 *  2. Shadows: the floor still gets the skeleton's shadow, but bones no longer shadow each other
 *     (every bone pixel sampled the shadow map, the most expensive part of each frame), the soft
 *     filter becomes the plain one, and the shadow map is refreshed every SHADOW_EVERY frames
 *     (shadows only change when bones move; turning the model only moves the camera).
 *  3. Resolution adapts: if the phone can't keep ~45 fps, the pixel ratio steps down (never below 1).
 *  4. No stencil buffer (nothing uses it): less GPU memory.
 */
export * from "/assets/vendor/three/three.module.min.js";
import {
  WebGLRenderer as BaseRenderer, PCFSoftShadowMap, PCFShadowMap, ShadowMaterial,
} from "/assets/vendor/three/three.module.min.js";

const SHADOW_EVERY = 6;      // ~10 shadow updates per second while moving
const SLOW_FRAME_MS = 22;    // median frame slower than this (~45 fps) -> lower the resolution
const MIN_PIXEL_RATIO = 1;
// camera change smaller than this (vs the last DRAWN frame) is invisible: the tail of the orbit damping
const CAMERA_EPS = 1e-5;

export class WebGLRenderer extends BaseRenderer {
  constructor(params = {}) {
    super({ ...params, stencil: false, powerPreference: "high-performance" });
    const render = this.render.bind(this);
    const prepared = new WeakSet();
    let frame = 0, lastSig = null, lastCam = new Float64Array(16), lastW = 0, lastH = 0;
    const times = []; let lastT = 0;

    // one cheap number that changes when anything that is drawn changes
    const signature = (scene) => {
      let sig = 0, i = 0;
      scene.traverse((o) => {
        i++;
        if (!o.isMesh) return;
        const m = o.material;
        // the pulsing floor ring / glow alone is not a reason to redraw an idle model
        if (m && m.transparent && m.depthWrite === false && !o.userData.p) return;
        const p = o.position;
        sig += i * ((o.visible ? 1 : 0) * 7.3 + p.x * 11.1 + p.y * 13.7 + p.z * 17.9);
        if (m) {
          sig += i * ((m.opacity ?? 1) * 19.3 + (m.emissiveIntensity ?? 0) * 23.1);
          if (m.emissive) sig += i * (m.emissive.r * 29.7 + m.emissive.g * 31.3 + m.emissive.b * 37.1);
        }
      });
      return sig;
    };

    let shadowStale = false;
    this.render = (scene, camera) => {
      // off-screen passes (environment map, etc.) render exactly as on the website
      if (this.getRenderTarget() !== null) return render(scene, camera);

      // first frame of a scene: bones stop receiving shadows (the floor keeps its shadow)
      if (!prepared.has(scene)) {
        prepared.add(scene);
        scene.traverse((o) => {
          if (o.isMesh && o.receiveShadow && !(o.material instanceof ShadowMaterial)) o.receiveShadow = false;
        });
      }
      const sm = this.shadowMap;
      if (sm.enabled && sm.type === PCFSoftShadowMap) sm.type = PCFShadowMap;

      // skip the frame when nothing visible changed
      camera.updateMatrixWorld();
      const e = camera.matrixWorld.elements, size = this.domElement;
      let same = size.width === lastW && size.height === lastH;
      for (let k = 0; k < 16 && same; k++) if (Math.abs(e[k] - lastCam[k]) > CAMERA_EPS) same = false;
      const sig = signature(scene);
      if (same && lastSig !== null && Math.abs(sig - lastSig) < 1e-6) {
        lastT = 0;
        if (!shadowStale) return;
        // the scene just came to rest: one last frame with an up-to-date shadow, then idle
        shadowStale = false;
        sm.needsUpdate = true;
        return render(scene, camera);
      }
      lastSig = sig; lastW = size.width; lastH = size.height; lastCam.set(e);

      // adaptive resolution: measure only back-to-back frames (not idle gaps)
      const now = performance.now();
      if (lastT && now - lastT < 120) {
        times.push(now - lastT);
        if (times.length >= 40) {
          const median = times.sort((a, b) => a - b)[20];
          times.length = 0;
          const pr = this.getPixelRatio();
          if (median > SLOW_FRAME_MS && pr > MIN_PIXEL_RATIO) this.setPixelRatio(Math.max(MIN_PIXEL_RATIO, pr - 0.25));
        }
      }
      lastT = now;

      if (sm.enabled) {
        sm.autoUpdate = false;
        const update = frame++ % SHADOW_EVERY === 0;
        if (update) sm.needsUpdate = true;
        shadowStale = !update;
      }
      return render(scene, camera);
    };
  }
}
