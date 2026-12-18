// 360 panorama viewer: one sphere, two textures (Option A and B) cross-faded in a shader,
// so switching finish keeps the exact same view. Renders only when something changed.
import * as THREE from "three";

const R = 50;

// Direction for a point on the equirectangular image (u: 0..1 left->right, v: 0..1 top->bottom).
// Matches SphereGeometry's UVs after the x-flip used to view it from inside.
export function dirFromUV(u, v, out = new THREE.Vector3()) {
  const phi = u * Math.PI * 2, theta = v * Math.PI;
  return out.set(Math.cos(phi) * Math.sin(theta), Math.cos(theta), Math.sin(phi) * Math.sin(theta));
}

// Blender camera at C looking at world point P (z up)  ->  (u, v) on its panorama.
// Verified against a marker render: image centre looks north (+Y), east is to the right.
export function uvFromWorld(C, P) {
  const dx = P[0] - C[0], dy = P[1] - C[1], dz = P[2] - C[2];
  const yaw = Math.atan2(dx, dy);
  const pitch = Math.atan2(dz, Math.hypot(dx, dy));
  let u = 0.5 + yaw / (Math.PI * 2);
  u = ((u % 1) + 1) % 1;
  return { u, v: 0.5 - pitch / Math.PI };
}

// The rendered glide frames come in two cuts of one square master (91.5 deg both ways):
// 16:9 for landscape screens and 9:16 for upright ones. fw / fh are the frame's half-width and
// half-height as tangents. The 360 view and the glide player both frame with this.
const MASTER_T = Math.tan((91.49 * Math.PI) / 360);
export function frameSet(w, h) {
  return w < h
    ? { name: "tall", aspect: 9 / 16, fw: MASTER_T * 9 / 16, fh: MASTER_T }
    : { name: "wide", aspect: 16 / 9, fw: MASTER_T, fh: MASTER_T * 9 / 16 };
}

// Heading (u) for a walk from one standing point to another: face the way we walk, or, when the
// room names a point it wants you to see first, face that point from the destination.
export function walkHeading(fromPos, toPos, arriveAt = null) {
  const look = arriveAt || toPos, base = arriveAt ? toPos : fromPos;
  const u = 0.5 + Math.atan2(look[0] - base[0], look[1] - base[1]) / (Math.PI * 2);
  return ((u % 1) + 1) % 1;
}

export class PanoViewer {
  constructor(canvas, { onChange } = {}) {
    this.canvas = canvas;
    this.onChange = onChange;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.maxTex = this.renderer.capabilities.maxTextureSize;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(60, 1, 0.1, 200);
    this.u = 0.5; this.v = 0.5; this.fov = 60; this.zoom = 1; this.locked = false;
    this.vel = 0; this.dirty = true;
    this.textures = { A: null, B: null };
    this.loader = new THREE.TextureLoader();
    this.uploads = []; this.quietAt = 0; this.urgent = false;

    const geo = new THREE.SphereGeometry(R, 96, 64);
    geo.scale(-1, 1, 1);
    // Textures stay in NoColorSpace and the shader passes values straight through,
    // so the JPEG's sRGB pixels reach the screen unchanged.
    const makeMat = (u, transparent) => new THREE.ShaderMaterial({
      uniforms: u, transparent, depthWrite: false, depthTest: false,
      vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
      fragmentShader: `uniform sampler2D texA; uniform sampler2D texB; uniform float mixAB; uniform float veil; uniform float alpha; varying vec2 vUv;
        void main(){ vec3 a = texture2D(texA, vUv).rgb; vec3 b = texture2D(texB, vUv).rgb;
          vec3 c = mix(a, b, mixAB); c = mix(c, vec3(0.133,0.145,0.165), veil); gl_FragColor = vec4(c, alpha); }`,
    });
    const U = () => ({ texA: { value: null }, texB: { value: null }, mixAB: { value: 0 }, veil: { value: 0 }, alpha: { value: 1 } });
    this.uniforms = U();
    this.sphere = new THREE.Mesh(geo, makeMat(this.uniforms, false));
    // the next room, faded in on top of the current one during a walk
    this.nextUniforms = U();
    this.nextSphere = new THREE.Mesh(geo, makeMat(this.nextUniforms, true));
    this.nextSphere.renderOrder = 1; this.nextSphere.visible = false;
    this.scene.add(this.sphere, this.nextSphere);

    this._bindInput();
    this.resize();
    window.addEventListener("resize", () => this.resize());
    this.renderer.setAnimationLoop(() => this._tick());
  }

  // Phones and older GPUs get the 2048 file; large screens with room for 4096 get the 4k file.
  pickSize(entry) {
    // phones and light mode stay on 2k: the same look on a phone screen, a quarter of the memory
    const big = !this.small && this.maxTex >= 4096 && Math.max(screen.width, screen.height) * (window.devicePixelRatio || 1) >= 1800;
    return big && entry["4k"] ? entry["4k"] : entry["2k"];
  }

  // A room's two images (one per finish) are decoded off the main thread, then handed to the GPU
  // one per frame, and only while nothing is moving: an upload of a 4k image takes tens of
  // milliseconds on a phone, which shows as a hitch in a walk. A walk that arrives in a room
  // still waiting for its upload calls hurry(), and holds its last (identical) frame meanwhile.
  async fetch(entryA, entryB, size = null) {
    const pick = (e) => (size && e[size]) || this.pickSize(e);
    const [A, B] = await Promise.all([this._decode(pick(entryA)), this._decode(pick(entryB))]);
    await Promise.all([this._upload(A), this._upload(B)]);
    return { A, B };
  }
  // A room first shown from its 2k files gets its full-size pictures swapped into the same
  // textures once they arrive: the same view, only sharper, with no second fade or walk.
  async sharpen(tex, entryA, entryB) {
    const big = (e) => this.pickSize(e);
    if (big(entryA) === entryA["2k"]) return;
    const bitmap = async (url) => createImageBitmap(await this._blob(url), { imageOrientation: "flipY" });
    const [a, b] = await Promise.all([bitmap(big(entryA)), bitmap(big(entryB))]);
    await Promise.all([[tex.A, a], [tex.B, b]].map(([t, bm]) => new Promise((res) => this.uploads.push({ t, res, swap: bm }))));
  }

  async _decode(url) {
    let t;
    if (typeof createImageBitmap === "function") {
      const bm = await createImageBitmap(await this._blob(url), { imageOrientation: "flipY" });
      t = new THREE.Texture(bm);
      t.flipY = false;                 // flipped while decoding: an ImageBitmap cannot be flipped on upload
      t.needsUpdate = true;
    } else {
      t = await this.loader.loadAsync(url);
    }
    t.addEventListener("dispose", () => { if (!t.swapping) t.gone = true; });   // a later sharpen skips a freed texture
    t.colorSpace = THREE.NoColorSpace;
    t.generateMipmaps = false;
    t.minFilter = THREE.LinearFilter;
    t.anisotropy = 1;
    return t;
  }

  // the page may share one download per file between this viewer and its background warm-up
  async _blob(url) {
    if (this.blobFor) return this.blobFor(url);
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${r.status} ${url}`);
    return r.blob();
  }

  _upload(t) { return new Promise((res) => this.uploads.push({ t, res })); }
  // something is moving (a walk, a drag, the intro): keep the GPU free for a moment
  busy(ms = 250) { this.quietAt = performance.now() + ms; }
  // a walk is waiting for a room: upload now
  hurry() { this.urgent = true; }

  // make a fetched room current; by default the previous one is freed. The scroll walkthrough
  // keeps its own small cache of neighbouring rooms and passes dispose = false.
  commit(tex, dispose = true) {
    const old = this.textures;
    this.textures = tex;
    this.uniforms.texA.value = tex.A; this.uniforms.texB.value = tex.B;
    if (dispose && old.A && old.A !== tex.A) { old.A.dispose(); old.B.dispose(); }
    this.dirty = true;
  }

  // ---- one step between two standing points, driven by a progress value (time or scroll)
  // Each panorama is wrapped round its real standing point in the flat
  // (Blender x east, y north, z up -> three: X = -north, Y = up, Z = -east, matching dirFromUV).
  // The room we leave streams past; the room we arrive in is wrapped round the destination and
  // fades up under us. Both are projected onto the wall we walk toward (its distance from the new
  // standing point), so the two images agree there and the dissolve has no double image.
  hopBegin(texFrom, texTo, fromPos, toPos, roomRect, u0, u1, { still = false } = {}) {
    const dist = Math.hypot(toPos[0] - fromPos[0], toPos[1] - fromPos[1]);
    const off = still ? new THREE.Vector3() : new THREE.Vector3(-(toPos[1] - fromPos[1]), 0, -(toPos[0] - fromPos[0]));
    let rOld = R, rNew = R, tIn = 0;
    if (!still) {
      const dx = (toPos[0] - fromPos[0]) / dist, dy = (toPos[1] - fromPos[1]) / dist;
      const [x0, y0, x1, y1] = roomRect;
      const hits = [];
      if (dx > 1e-6) hits.push((x1 - toPos[0]) / dx); if (dx < -1e-6) hits.push((x0 - toPos[0]) / dx);
      if (dy > 1e-6) hits.push((y1 - toPos[1]) / dy); if (dy < -1e-6) hits.push((y0 - toPos[1]) / dy);
      const ahead = Math.max(1.5, Math.min(...hits.filter((h) => h > 0)) - 0.1);
      rOld = dist + ahead; rNew = ahead;
      tIn = Math.max(0, (dist - rNew) / dist);          // where the camera enters the new room's sphere
    }
    this.uniforms.texA.value = texFrom.A; this.uniforms.texB.value = texFrom.B;
    this.sphere.scale.setScalar(rOld / R); this.sphere.position.set(0, 0, 0);
    this.nextSphere.scale.setScalar(rNew / R); this.nextSphere.position.copy(off);
    this.nextUniforms.texA.value = texTo.A; this.nextUniforms.texB.value = texTo.B;
    this.nextUniforms.mixAB.value = this.uniforms.mixAB.value;
    this.nextUniforms.alpha.value = 0;
    this.nextSphere.visible = true;
    this.locked = true; this.vel = 0;
    const du = (((u1 - u0) % 1) + 1.5) % 1 - 0.5;        // shortest way round
    this._hop = { texFrom, texTo, off, tIn, u0, du, still, dist };
  }

  // t: how far along the step (0..1); k: how far through the turn (0..1, already eased)
  hopSet(t, k) {
    const h = this._hop; if (!h) return;
    const smooth = (e0, e1, x) => { const q = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return q * q * (3 - 2 * q); };
    this.u = h.u0 + h.du * k;
    this.camera.position.copy(h.off).multiplyScalar(t);
    this.nextUniforms.alpha.value = h.still ? smooth(0.15, 0.85, t) : smooth(h.tIn + 0.04, 0.9, t);   // fade follows position
    this.dirty = true;
  }

  // finish the step standing in the new room (arrived) or back where it started
  hopEnd(arrived, dispose = false) {
    const h = this._hop; if (!h) return;
    this._hop = null;
    const keep = arrived ? h.texTo : h.texFrom;
    this.textures = h.texFrom;                            // so commit() frees the right one when asked to
    this.commit(keep, dispose);
    if (!arrived) this.u = h.u0;
    this.camera.position.set(0, 0, 0);
    this.sphere.scale.setScalar(1); this.nextSphere.scale.setScalar(1); this.nextSphere.position.set(0, 0, 0);
    this.nextSphere.visible = false; this.nextUniforms.texA.value = null; this.nextUniforms.texB.value = null;
    this.locked = false; this.dirty = true;
  }

  get hopping() { return !!this._hop; }

  async load(entryA, entryB) { this.commit(await this.fetch(entryA, entryB)); }

  // Walk to the next room. Each panorama is wrapped round its real standing point in the flat
  // (Blender x east, y north, z up -> three: X = -north, Y = up, Z = -east, matching dirFromUV).
  // The camera turns toward the next room and travels there; the room we leave streams past,
  // the room we arrive in is already wrapped round the destination and fades up under us.
  // Field of view never changes, and on arrival the camera sits at the new sphere's centre,
  // so the last frame of the walk is exactly the new room's normal view.
  walk(tex, fromPos, toPos, roomRect, gsap, arriveAt = null, { dispose = true, still = false } = {}) {
    return new Promise((resolve) => {
      const u1 = walkHeading(fromPos, toPos, arriveAt);
      this.hopBegin(this.textures, tex, fromPos, toPos, roomRect, this.u, u1, { still });
      const du = Math.abs(this._hop.du), dist = this._hop.dist;
      const st = { t: 0, k: 0 };
      const turn = 0.25 + du * 0.9;                       // bigger turns take a little longer
      const move = 0.75 + dist * 0.12;
      gsap.timeline({
        onUpdate: () => this.hopSet(st.t, st.k),
        onComplete: () => { this.hopEnd(true, dispose); resolve(); },
      })
        .to(st, { k: 1, duration: arriveAt ? move : Math.max(turn, move * 0.75), ease: arriveAt ? "sine.inOut" : "power2.inOut" }, 0)
        .to(st, { t: 1, duration: move, ease: "power2.inOut" }, 0);
    });
  }

  // Same standing point, different lighting: fade the new pair up over the current one.
  crossfade(tex, gsap, duration = 0.9, dispose = true) {
    return new Promise((resolve) => {
      this.nextSphere.position.set(0, 0, 0); this.nextSphere.scale.setScalar(1);
      this.nextUniforms.texA.value = tex.A; this.nextUniforms.texB.value = tex.B;
      this.nextUniforms.mixAB.value = this.uniforms.mixAB.value;
      const st = { a: 0 }; this.nextSphere.visible = true;
      gsap.to(st, { a: 1, duration, ease: "sine.inOut",
        onUpdate: () => { this.nextUniforms.alpha.value = st.a; this.dirty = true; },
        onComplete: () => {
          this.commit(tex, dispose); this.nextSphere.visible = false;
          this.nextUniforms.texA.value = null; this.nextUniforms.texB.value = null; resolve();
        } });
    });
  }

  setFinish(f) { this.uniforms.mixAB.value = this.nextUniforms.mixAB.value = f === "B" ? 1 : 0; this.dirty = true; }
  look(u, v = 0.5) { this.u = ((u % 1) + 1) % 1; this.v = v; this.vel = 0; this.dirty = true; }

  project(u, v, out) {
    const d = dirFromUV(u, v).multiplyScalar(R * 0.9);
    d.project(this.camera);
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    out.x = (d.x * 0.5 + 0.5) * w; out.y = (-d.y * 0.5 + 0.5) * h; out.visible = d.z < 1 && Math.abs(d.x) < 1.2 && Math.abs(d.y) < 1.2;
    return out;
  }

  resize() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this._applyFov();
  }

  _applyFov() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    // game-like field of view, the exact framing of the rendered glides (see frameSet), cover-fitted:
    // 60 deg vertical on 16:9 screens, the full 91.5 deg height on upright phones. So a glide's first
    // and last frame match the 360 view pixel for pixel.
    const f = frameSet(w, h), a = w / h;
    const match = (2 * Math.atan(a >= f.aspect ? f.fw / a : f.fh) * 180) / Math.PI;
    this.camera.fov = match * (this.fov / 60) * this.zoom;
    this.camera.updateProjectionMatrix();
    this.dirty = true;
  }

  _bindInput() {
    const c = this.canvas;
    let down = false, lx = 0, ly = 0, lt = 0;
    const pts = new Map();
    let pinch0 = 0, fov0 = this.fov, twoMode = null, cy0 = 0, cyLast = 0;
    const degPerPx = () => this.camera.fov / c.clientHeight;
    c.addEventListener("pointerdown", (e) => {
      if (this.locked) return;
      c.setPointerCapture(e.pointerId); pts.set(e.pointerId, e);
      down = true; lx = e.clientX; ly = e.clientY; lt = performance.now(); this.vel = 0;
      if (pts.size === 2) {
        const [p, q] = [...pts.values()];
        pinch0 = Math.hypot(p.clientX - q.clientX, p.clientY - q.clientY); fov0 = this.fov;
        twoMode = null; cy0 = cyLast = (p.clientY + q.clientY) / 2; down = false;
        this.onSwipeStart?.();
      }
      this.interacted?.();
    });
    c.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, e);
      if (pts.size === 2) {
        const [p, q] = [...pts.values()];
        const d = Math.hypot(p.clientX - q.clientX, p.clientY - q.clientY);
        const cy = (p.clientY + q.clientY) / 2;
        if (!twoMode && pinch0) {
          if (Math.abs(d / pinch0 - 1) > 0.12) twoMode = "pinch";
          else if (Math.abs(cy - cy0) > 14) twoMode = "scroll";
        }
        if (twoMode === "pinch") this.zoomTo(fov0 * pinch0 / d);
        else if (twoMode === "scroll") (this.onSwipe || ((d) => window.scrollBy(0, d)))(-(cy - cyLast));
        cyLast = cy;
        return;
      }
      if (!down) return;
      const dx = e.clientX - lx, dy = e.clientY - ly, now = performance.now();
      const k = degPerPx();
      this.u -= (dx * k) / 360;
      this.v = Math.min(0.92, Math.max(0.08, this.v - (dy * k) / 180));
      this.vel = -(dx * k) / 360 / Math.max(1, now - lt) * 16;
      lx = e.clientX; ly = e.clientY; lt = now; this.dirty = true; this.busy();
    });
    const up = (e) => { pts.delete(e.pointerId); if (pts.size === 0) down = false; if (pts.size < 2) pinch0 = 0; };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    // plain wheel / two-finger trackpad scroll moves the page (scrolling up leaves the tour);
    // pinch on a trackpad (ctrl + wheel) zooms
    c.addEventListener("wheel", (e) => {
      if (!e.ctrlKey) return;
      e.preventDefault(); this.zoomTo(this.fov * (1 + Math.sign(e.deltaY) * 0.06));
    }, { passive: false });
  }

  zoomTo(f) { this.fov = Math.min(75, Math.max(35, f)); this.resize(); }
  nudge(du, dv = 0) { if (this.locked) return; this.u += du; this.v = Math.min(0.92, Math.max(0.08, this.v + dv)); this.dirty = true; }

  _tick() {
    if (this.uploads.length && (this.urgent || performance.now() >= this.quietAt)) {
      const job = this.uploads.shift();
      if (job.swap) {                              // a sharper picture for a texture already in use
        if (job.t.gone) job.swap.close?.();
        else {
          // a bigger picture needs new GPU storage: free the old (the texture object and every
          // reference to it stay), then upload the new size
          const old = job.t.image;
          job.t.swapping = true; job.t.dispose(); job.t.swapping = false;
          job.t.image = job.swap; job.t.needsUpdate = true; this.renderer.initTexture(job.t);
          old?.close?.(); this.dirty = true;
        }
      } else this.renderer.initTexture(job.t);
      job.res();
      if (!this.uploads.length) this.urgent = false;
    }
    if (Math.abs(this.vel) > 1e-5) { this.u += this.vel; this.vel *= 0.82; this.dirty = true; }
    if (!this.dirty) return;
    if (this.canvas.closest("#tour") && !this.canvas.closest("#tour").classList.contains("is-live") && this.textures.A) return;
    this.u = ((this.u % 1) + 1) % 1;
    const t = dirFromUV(this.u, this.v).multiplyScalar(10).add(this.camera.position);
    this.camera.lookAt(t);
    this.renderer.render(this.scene, this.camera);
    this.dirty = false;
    this.onChange?.(this);
  }
}
