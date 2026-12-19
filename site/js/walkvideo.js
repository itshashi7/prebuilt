// Rendered walks between standing points, played as video.
//
// Each walk is a small H.264 file at 60 frames a second (tools/encode_walks.py), one forwards and
// one backwards, in a 16:9 cut for landscape screens and a 9:16 cut for upright ones (frameSet in
// viewer.js). The device's video hardware decodes it, so a walk runs smoothly where the old
// still-picture walks could only fade from one picture to the next (10-18 pictures a second).
//
// Files are downloaded whole in the background, nearest walks first, and played from memory. The
// walks you can take next (on, and back) sit decoded on their first frame, so a walk starts the
// moment you ask. During a walk the page's own pacing (ease in, walking pace, ease out, turning
// back) stays in charge: the video's playback speed follows it, and it is only moved directly
// when it drifts too far. A walk ends on the exact last frame, which is the next room's 360 view.
//
// Same interface as GlidePlayer (glide.js), so main.js drives either.
const FETCHERS = 2;

export class VideoGlide {
  constructor(host, meta, frameSet) {
    this.host = host;                 // the element the videos sit in (over the 360 view)
    this.meta = meta;
    this.fps = meta.video.fps;
    this.frameSet = frameSet;
    this.variant = null;
    this.order = [];
    this.urls = new Map();            // "k:d" -> object URL of a downloaded file
    this.failed = new Set();
    this.inflight = new Set();
    this.queue = [];
    this.players = new Map();         // "k:d" -> { el, ready } kept decoded
    this.wanted = new Set();          // keys prime() asked to keep ready
    this.active = null;               // the player on screen
    this.listeners = new Set();
    this.set = null;
    this.visible = false;
    const size = () => {
      const set = frameSet(host.clientWidth || innerWidth, host.clientHeight || innerHeight).name;
      if (set !== this.set) { this.set = set; this._reset(); }
    };
    addEventListener("resize", size); size();
  }

  has(k, variant) { return !!this.meta?.segments[k] && !!this.meta.video.variants?.[variant]?.[this.set]; }
  // a walk can play now (its file is here); otherwise main.js falls back to the cross-fade walk
  ready(k, dir) { return this.urls.has(`${k}:${dir > 0 ? "f" : "r"}`); }
  count(k) { return this.meta.segments[k].count; }
  onLoad(fn) { this.listeners.add(fn); }
  paused() { return false; }
  _pump() { this._fetchNext(); }

  url(k, d) {
    const t = this.meta.video.variants[this.variant][this.set];
    return t.replace("{k}", k).replace("{d}", d) + (this.meta.video.version ? `?v=${this.meta.video.version}` : "");
  }

  _reset() {
    for (const p of this.players.values()) this._drop(p);
    this.players.clear();
    for (const u of this.urls.values()) URL.revokeObjectURL(u);
    this.urls.clear(); this.failed.clear(); this.inflight.clear(); this.queue = [];
    this.active = null; this.visible = false;
    this._fetchNext();
  }

  focus(variant, order) {
    this.order = order.filter((k) => this.has(k, variant));
    if (variant !== this.variant) { this.variant = variant; this._reset(); }
    // the walk on from here and the walk back first, then the other directions, nearest first
    const [here] = this.order, q = [];
    for (const k of this.order) q.push(`${k}:${k >= here ? "f" : "r"}`);
    for (const k of this.order) q.push(`${k}:${k >= here ? "r" : "f"}`);
    this.queue = q.filter((key) => !this.urls.has(key) && !this.failed.has(key));
    this._fetchNext();
  }

  _fetchNext() {
    if (!this.variant || !this.has(this.order[0] ?? 0, this.variant)) return;
    while (this.inflight.size < FETCHERS && this.queue.length && !this.paused()) {
      const key = this.queue.shift();
      if (this.urls.has(key) || this.inflight.has(key) || this.failed.has(key)) continue;
      const [k, d] = key.split(":"), variant = this.variant, set = this.set;
      this.inflight.add(key);
      fetch(this.url(k, d), { priority: "low", signal: this.signal?.() })
        .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(r.status))))
        .then((b) => {
          if (variant !== this.variant || set !== this.set) return;
          this.urls.set(key, URL.createObjectURL(b));
          this._keepReady();
          this.listeners.forEach((fn) => fn());
        }, (err) => { if (err?.name !== "AbortError") this.failed.add(key); else this.queue.unshift(key); })
        .finally(() => { this.inflight.delete(key); if (variant === this.variant && set === this.set) this._fetchNext(); });
    }
  }

  // keep the next walks decoded on their first frame: frames [[k, 0]] mean walking on, [[k, last]] back
  prime(frames) {
    this.wanted = new Set(frames.map(([k, i]) => `${k}:${i === 0 ? "f" : "r"}`));
    this._keepReady();
  }

  // Opening or closing a video starts or stops a hardware decoder, 15-40 ms of GPU work each. Done
  // all at once on arrival (two closed, two opened) it dropped frames in the hand-off, so it waits
  // until the walk is over and the room is still, then does one at a time.
  _keepReady() {
    clearTimeout(this.keepTimer);
    if (this.active) return;                                  // hide() calls again when the walk ends
    const step = () => {
      if (this.active) return;
      for (const [key, p] of this.players) {
        if (!this.wanted.has(key)) { this._drop(p); this.players.delete(key); this.keepTimer = setTimeout(step, 150); return; }
      }
      for (const key of this.wanted) {
        if (this.urls.has(key) && !this.players.has(key)) { this._player(key); this.keepTimer = setTimeout(step, 150); return; }
      }
    };
    this.keepTimer = setTimeout(step, 400);
  }

  _player(key) {
    const el = document.createElement("video");
    el.className = "glide glide-video";
    el.muted = true; el.playsInline = true; el.preload = "auto";
    el.setAttribute("muted", ""); el.setAttribute("playsinline", ""); el.setAttribute("aria-hidden", "true");
    el.disablePictureInPicture = true;
    const p = { key, el, ready: false };
    el.addEventListener("loadeddata", () => { p.ready = true; }, { once: true });
    el.src = this.urls.get(key);
    this.host.appendChild(el);
    this.players.set(key, p);
    return p;
  }

  _drop(p) { p.el.pause(); p.el.removeAttribute("src"); p.el.load(); p.el.remove(); }

  // show frame f (fractional) of walk k, walking in direction dir
  show(k, f, dir = 1) {
    const key = `${k}:${dir > 0 ? "f" : "r"}`, n = this.count(k);
    let p = this.players.get(key);
    if (!p) { if (!this.urls.has(key)) return this.visible; p = this._player(key); }
    if (!p.ready) return this.visible;                       // decoding its first frame: hold
    const el = p.el;
    const t = ((dir > 0 ? f : n - 1 - f) / this.fps), end = (n - 1) / this.fps;
    const now = performance.now();
    if (this.active !== p) {                                 // a new walk, or turning back mid-walk
      el.playbackRate = 1;
      if (Math.abs(el.currentTime - t) > 0.5 / this.fps) el.currentTime = t;
      this._swapTo(p);
      p.lastT = t; p.lastNow = now;
    }
    // the walk's own pace, in seconds of video per second, from how far it moved since last frame
    const dt = Math.max(1, now - (p.lastNow ?? now)) / 1000;
    const pace = (t - (p.lastT ?? t)) / dt;
    p.lastT = t; p.lastNow = now;
    if (t >= end - 0.5 / this.fps) {                          // arriving: hold the exact last frame
      if (!el.paused) el.pause();
      // a video that ran to its end already shows the last frame: seeking again only adds decoder
      // work to the hand-off
      if (!el.ended && Math.abs(el.currentTime - end) > 0.25 / this.fps) el.currentTime = end;
      return true;
    }
    const drift = t - el.currentTime;
    if (Math.abs(drift) > 0.3 || pace < 0.03) {              // far off, or the walk paused: put it there
      if (!el.paused && pace < 0.03) el.pause();
      if (Math.abs(drift) > 1 / this.fps) el.currentTime = t;
    } else {
      // the speed is changed only when it is clearly off, and not more than every 150 ms: Chrome
      // resets its frame timing on each change, and changing it every frame (300-400 times a walk)
      // showed up as dropped frames
      const want = Math.min(3, Math.max(0.1, pace + drift * 2));
      if (el.paused || (Math.abs(want - el.playbackRate) > 0.1 * el.playbackRate && now - (p.rateAt || 0) > 150)) {
        el.playbackRate = want; p.rateAt = now;
      }
      // play() on an ended video restarts it from 0, so one that got to the end first waits there
      if (el.paused && !el.ended) el.play().catch(() => {});
    }
    return true;
  }

  // the new player goes on screen once it has drawn the right frame, so the switch never flashes
  _swapTo(p) {
    const old = this.active;
    this.active = p;
    const on = () => {
      if (this.active !== p) return;
      p.el.classList.add("is-on"); this.visible = true;
      if (old && old !== p) { old.el.classList.remove("is-on"); old.el.pause(); }
    };
    if (p.el.seeking) p.el.addEventListener("seeked", () => requestAnimationFrame(on), { once: true });
    else requestAnimationFrame(on);
  }

  hide() {
    const p = this.active;
    if (!p) return;
    const off = () => {
      if (this.active !== p) return;
      p.el.classList.remove("is-on"); p.el.pause(); this.visible = false; this.active = null;
      // back on the first frame for the next time this walk is taken, once the hand-off is over
      // (a rewind right away put decoder work into the frames of the hand-off)
      p.el.playbackRate = 1;
      setTimeout(() => { if (this.active !== p && p.el.isConnected && p.el.currentTime !== 0) p.el.currentTime = 0; }, 600);
      this._keepReady();
    };
    if (p.el.seeking) p.el.addEventListener("seeked", () => requestAnimationFrame(off), { once: true });
    else off();
  }
}
