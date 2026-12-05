/**
 * three.js for the app's WebView: the same library as the website, with one change for phones.
 *
 * The skeleton viewer casts real shadows, and three.js redraws the whole shadow map EVERY frame.
 * But shadows only change when the bones move (exploding, fading); turning the model only moves
 * the camera. So the shadow map is refreshed every SHADOW_EVERY frames instead: half the GPU work
 * per frame, and the picture looks the same.
 *
 * skeleton.html's import map points "three" here; this file loads the real module by path.
 */
export * from "/assets/vendor/three/three.module.min.js";
import { WebGLRenderer as BaseRenderer } from "/assets/vendor/three/three.module.min.js";

const SHADOW_EVERY = 6; // ~10 shadow updates per second at 60 fps

export class WebGLRenderer extends BaseRenderer {
  constructor(params = {}) {
    // no stencil buffer: nothing uses it, and it saves GPU memory
    super({ ...params, stencil: false, powerPreference: "high-performance" });
    const render = this.render.bind(this);
    let frame = 0;
    this.render = (scene, camera) => {
      const sm = this.shadowMap;
      if (sm.enabled) {
        sm.autoUpdate = false;
        if (frame++ % SHADOW_EVERY === 0) sm.needsUpdate = true;
      }
      return render(scene, camera);
    };
  }
}
