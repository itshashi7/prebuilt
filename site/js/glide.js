// Rendered camera glides between standing points, scrubbed by scroll.
//
// Loading never blocks a walk. Every glide of the current finish and light is fetched in the
// background, the nearest ones first, and each one coarse-to-fine (its two ends, then every 16th
// frame, every 8th, ... every frame), so any walk can start at once and only gets smoother while
// the rest arrives. Frames stay as compressed JPEG blobs and are decoded just ahead of the
// playhead, so memory stays small on phones.
//
// Frames come in two cuts of one square master: 16:9 for landscape screens, 9:16 for upright
// ones (frameSet in viewer.js), each drawn cover-fitted at the screen's full pixel density.
const FETCHERS = 6;      // parallel downloads
const DECODERS = 3;      // parallel decodes
const AHEAD = 16, BEHIND = 3;

export class GlidePlayer {
  constructor(canvas, meta, frameSet) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d", { alpha: false });
    this.meta = meta;
    this.frameSet = frameSet;
    this.variant = null;
    this.order = [];              // segment numbers, most wanted first
    this.blobs = new Map();       // "k:i" -> Blob
    this.inflight = new Set();
    this.bitmaps = new Map();     // "k:i" -> ImageBitmap
    this.decoding = new Set();
    this.pinned = new Set();      // start frames kept decoded for the next walk
    this.head = null;             // { k, f, dir } while a glide plays
    this.visible = false;
    this.drawn = "";
    this.listeners = new Set();
    this._coarse = new Map();
    this.cursor = new Map();      // segment -> how far its coarse-to-fine order is fully fetched
    this.set = null;
    const size = () => {
      const dpr = Math.min(devicePixelRatio || 1, 2);
      canvas.width = Math.round(canvas.clientWidth * dpr); canvas.height = Math.round(canvas.clientHeight * dpr);
      this.drawn = "";
      const set = frameSet(canvas.clientWidth || innerWidth, canvas.clientHeight || innerHeight).name;
      if (set !== this.set) { this.set = set; this._reset(); }
    };
    addEventListener("resize", size); size();
  }

  has(k, variant) { return !!this.meta?.segments[k] && !!this.meta.variants?.[variant]?.[this.set]; }
  count(k) { return this.meta.segments[k].count; }
  url(k, i) {
    const t = this.meta.variants[this.variant][this.set];
    return t.replace("{k}", k).replace("{n}", String(i).padStart(3, "0")) + (this.meta.version ? `?v=${this.meta.version}` : "");
  }
  // something new is ready: the walk may want to redraw
  onLoad(fn) { this.listeners.add(fn); }

  _reset() {
    for (const bm of this.bitmaps.values()) bm.close();
    this.blobs.clear(); this.bitmaps.clear(); this.inflight.clear(); this.decoding.clear(); this.pinned.clear(); this.cursor.clear();
    this.drawn = "";
    this._pump();
  }

  // the finish/light to load, and which glides matter most (nearest first)
  focus(variant, order) {
    // the new order first: a light or finish with no rendered glides has nothing to load
    this.order = order.filter((k) => this.has(k, variant));
    if (variant !== this.variant) { this.variant = variant; this._reset(); }
    this._pump();
  }

  // frame order for one glide: both ends, then ever finer strides
  _coarseOrder(n) {
    let o = this._coarse.get(n);
    if (o) return o;
    const seen = new Set(), out = [];
    const add = (i) => { if (i >= 0 && i < n && !seen.has(i)) { seen.add(i); out.push(i); } };
    add(0); add(n - 1);
    for (let s = 16; s >= 1; s /= 2) for (let i = 0; i < n; i += s) add(i);
    this._coarse.set(n, out);
    return out;
  }

  // the next frame to fetch. Each glide keeps a cursor into its coarse-to-fine order, so a glide
  // already fetched is skipped at once (rescanning every frame of every glide after each download
  // showed up as ~10 ms of the main thread in a trace)
  _next() {
    for (const k of this.order) {
      const o = this._coarseOrder(this.count(k));
      let c = this.cursor.get(k) || 0;
      while (c < o.length && this.blobs.has(`${k}:${o[c]}`)) c++;
      this.cursor.set(k, c);
      for (let j = c; j < o.length; j++) {
        const key = `${k}:${o[j]}`;
        if (!this.blobs.has(key) && !this.inflight.has(key)) return [k, o[j]];
      }
    }
    return null;
  }

  // the page can hold background loading while the visitor waits for something they asked for
  paused() { return false; }

  _pump() {
    if (!this.variant || !this.meta?.variants?.[this.variant]?.[this.set] || this.paused()) return;
    while (this.inflight.size < FETCHERS && !this.paused()) {
      const job = this._next();
      if (!job) return;
      const [k, i] = job, key = `${k}:${i}`, variant = this.variant, set = this.set;
      this.inflight.add(key);
      fetch(this.url(k, i), { priority: "low", signal: this.signal?.() }).then((r) => (r.ok ? r.blob() : Promise.reject(new Error(r.status)))).then((b) => {
        if (variant !== this.variant || set !== this.set) return;
        this.blobs.set(key, b);
        if (this.pinned.has(key) || this._nearHead(k, i)) this._decodeAround();
        this.listeners.forEach((fn) => fn());
      }, () => { /* a missing frame: neighbours cover it */ }).finally(() => {
        if (variant === this.variant && set === this.set) { this.inflight.delete(key); this._pump(); }
      });
    }
  }

  loaded(k) {
    let n = 0;
    for (let i = 0; i < this.count(k); i++) if (this.blobs.has(`${k}:${i}`)) n++;
    return n / this.count(k);
  }

  // keep these frames decoded (the first frame of each walk you might take next)
  prime(frames) {
    this.pinned = new Set(frames.map(([k, i]) => `${k}:${i}`));
    this._decodeAround();
  }

  _nearHead(k, i) {
    const h = this.head;
    if (!h || h.k !== k) return false;
    const d = (i - h.f) * h.dir;
    return d >= -(this.behind ?? BEHIND) && d <= (this.ahead ?? AHEAD);
  }

  _decode(key) {
    if (this.bitmaps.has(key) || this.decoding.has(key) || !this.blobs.has(key) || this.decoding.size >= DECODERS) return false;
    this.decoding.add(key);
    const set = this.set;
    createImageBitmap(this.blobs.get(key)).then((bm) => {
      if (set !== this.set) { bm.close(); return; }
      this.bitmaps.set(key, bm);
      if (this.visible) this.drawn = "";          // redraw with the exact frame
      this.listeners.forEach((fn) => fn());
    }, () => {}).finally(() => { this.decoding.delete(key); this._decodeAround(); });
    return true;
  }

  // decode what the playhead needs next, free what it has left behind
  _decodeAround() {
    const want = [];
    const h = this.head;
    if (h) {
      const n = this.count(h.k);
      for (let d = 0; d <= (this.ahead ?? AHEAD); d++) want.push(Math.round(h.f) + d * h.dir);
      for (let d = 1; d <= (this.behind ?? BEHIND); d++) want.push(Math.round(h.f) - d * h.dir);
      for (let j = want.length - 1; j >= 0; j--) if (want[j] < 0 || want[j] >= n) want.splice(j, 1);
    }
    const keys = h ? want.map((i) => `${h.k}:${i}`) : [];
    for (const key of [...keys, ...this.pinned]) if (!this._decode(key) && this.decoding.size >= DECODERS) break;
    const keep = new Set([...keys, ...this.pinned]);
    for (const [key, bm] of this.bitmaps) if (!keep.has(key)) { bm.close(); this.bitmaps.delete(key); }
  }

  // show frame f (fractional) of glide k, walking in direction dir; false if nothing is loaded yet
  show(k, f, dir = 1) {
    const n = this.count(k);
    f = Math.max(0, Math.min(n - 1, f));
    const moved = !this.head || this.head.k !== k || Math.round(this.head.f) !== Math.round(f) || this.head.dir !== dir;
    this.head = { k, f, dir };
    if (moved) this._decodeAround();
    const i0 = Math.floor(f), i1 = Math.min(n - 1, i0 + 1), w = f - i0;
    let a = this.bitmaps.get(`${k}:${i0}`), b = this.bitmaps.get(`${k}:${i1}`), ai = i0;
    if (!a && b && w > 0.5) { a = b; ai = i1; b = null; }
    if (!a) {                                     // nearest decoded frame while the exact one decodes
      let bd = Infinity;
      for (const [key, bm] of this.bitmaps) {
        const [kk, ii] = key.split(":").map(Number);
        if (kk === k && Math.abs(ii - f) < bd) { bd = Math.abs(ii - f); a = bm; ai = ii; }
      }
      b = null;
      if (!a) {                                    // nothing decoded yet: decode the nearest downloaded frame
        let best = null; bd = Infinity;
        for (let i = 0; i < n; i++) if (this.blobs.has(`${k}:${i}`) && Math.abs(i - f) < bd) { bd = Math.abs(i - f); best = i; }
        if (best !== null) this._decode(`${k}:${best}`);
        return this.visible;                       // keep whatever is on screen
      }
    }
    const key = `${k}:${ai}:${b && b !== a ? w.toFixed(2) : "x"}:${this.set}`;
    if (!this.visible) { this.canvas.classList.add("is-on"); this.visible = true; this.drawn = ""; }
    if (key === this.drawn) return true;
    this.drawn = key;
    this._draw(a, 1);
    if (b && b !== a && w > 0.02) this._draw(b, w);
    return true;
  }

  _draw(im, alpha) {
    const cw = this.canvas.width, ch = this.canvas.height;
    const sc = Math.max(cw / im.width, ch / im.height);       // cover, centred: matches the viewer's field of view
    const w = im.width * sc, h = im.height * sc;
    this.ctx.globalAlpha = alpha;
    this.ctx.drawImage(im, (cw - w) / 2, (ch - h) / 2, w, h);
    this.ctx.globalAlpha = 1;
  }

  hide() {
    this.head = null;
    if (!this.visible) return;
    this.canvas.classList.remove("is-on"); this.visible = false; this.drawn = "";
    this._decodeAround();
  }
}
