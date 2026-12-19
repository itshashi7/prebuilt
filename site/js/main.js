import { PanoViewer, uvFromWorld, walkHeading, frameSet } from "./viewer.js?v=202612192315";
import { createPlan } from "./plan.js?v=202612192315";
import { GlidePlayer } from "./glide.js?v=202612192315";
import { VideoGlide } from "./walkvideo.js?v=202612192315";
import { mountOrb } from "./orb.js?v=202612192315";
import { concept, finishes, views, products } from "./config.js?v=202612192315";

const $ = (s, r = document) => r.querySelector(s);
let smoother = null;
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------- crash recovery and light mode
// The page notes that it is open, and clears the note when it is closed, hidden or reloaded. If
// the note is still there on the next visit, the last visit ended in a crash (on a phone, almost
// always memory), so this one opens in light mode: smaller pictures, fewer frames kept ready and
// no background loading of other rooms. ?lite forces it; a button on the notice goes back to full
// quality (and a further crash would bring light mode back).
const ALIVE = "prebuilt-open";
const params = new URLSearchParams(location.search);
let crashedLast = false;
try { crashedLast = localStorage.getItem(ALIVE) === "1"; localStorage.setItem(ALIVE, "1"); } catch { /* private mode */ }
const markClosed = () => { try { localStorage.setItem(ALIVE, "0"); } catch {} };
addEventListener("pagehide", markClosed);
document.addEventListener("visibilitychange", () => { if (document.hidden) markClosed(); else try { localStorage.setItem(ALIVE, "1"); } catch {} });
const lite = params.has("lite") || crashedLast || (navigator.deviceMemory || 8) <= 2;
// phones keep less in memory: 2k room pictures and a shorter decode window for films and glides
const phone = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 820;

// started by index.html while the scripts load (fetched here if that didn't happen)
const early = window.__data || ["layout", "panos", "overview", "glide"].map((n) => fetch(`data/${n}.json`, { cache: "no-cache" }));
const optional = (p) => p.then((r) => (r.ok ? r.json() : null)).catch(() => null);
const [layout, panos, overview, glideMeta] = await Promise.all([
  early[0].then((r) => r.json()),
  early[1].then((r) => r.json()),
  optional(early[2]),
  optional(early[3]),
]);

// ---------------------------------------------------------------- concept and credit (About card)
$$("[data-concept-name]").forEach((e) => (e.textContent = concept.name));
$$("[data-concept-tag]").forEach((e) => (e.textContent = concept.tag));
$("[data-author]").textContent = concept.author;
$("[data-author-credit]").textContent = concept.credit;
const linkedin = $("[data-author-linkedin]");
if (concept.linkedin) linkedin.href = concept.linkedin; else linkedin.hidden = true;
const contact = $("[data-contact]");   // the About dialog
$$("[data-open-contact]").forEach((b) => b.addEventListener("click", () => contact.showModal()));
contact.addEventListener("click", (e) => { if (e.target === contact) contact.close(); });

// ---------------------------------------------------------------- state
// every visit opens in walnut by day: the intro film is rendered that way, so the film hands over
// to an identical 360 picture (a remembered white-oak choice would show as a jump)
const state = { cam: "living", finish: "A", mode: "day" };
const hasNight = Object.values(panos).every((p) => p.night && p.night.A["2k"]);
const pano = (id, mode = state.mode) => panos[id][mode] || panos[id].day;

// ---------------------------------------------------------------- plans
const introPlan = createPlan($("[data-intro-plan]"), layout, { mini: false });
const miniPlan = createPlan($("[data-mini-plan]"), layout, { mini: true, onSelect: (id) => goTo(id) });

// ---------------------------------------------------------------- viewer
const hotspotLayer = $("[data-hotspots]");
let hotspots = [];
const tmp = {};
// A doorway marker that would land under the room list, the title, the buttons, the plan or the
// Next pill steps aside (fades out) until the view turns it clear, so the two never overlap.
const keepOut = { at: 0, rects: [], origin: { x: 0, y: 0 } };
function keepOutRects() {
  const now = performance.now();
  if (now - keepOut.at > 300) {
    keepOut.at = now;
    const c = $(".pano").getBoundingClientRect();
    keepOut.origin = { x: c.left, y: c.top };
    keepOut.rects = [".walk-rail:not(.is-cramped)", ".room-title", ".tour-actions", "[data-plan-card]", "[data-walk-next]:not([hidden])", ".finish-switch"]
      .map((q) => $(q)).filter(Boolean).map((e) => e.getBoundingClientRect()).filter((r) => r.width && r.height);
  }
  return keepOut.rects;
}
const blocked = (h, x, y) => {
  const rects = keepOutRects(), ox = keepOut.origin.x, oy = keepOut.origin.y, m = 8;
  const l = ox + x - 15, t = oy + y - 15, r = l + (h.w || 120), b = t + 30;
  return rects.some((z) => l < z.right + m && r > z.left - m && t < z.bottom + m && b > z.top - m);
};
const viewer = new PanoViewer($(".pano"), {
  onChange(v) {
    for (const h of hotspots) {
      v.project(h.u, h.v, tmp);
      const show = tmp.visible && !blocked(h, tmp.x, tmp.y);
      // written only when they change: each write restyles the marker
      const tf = `translate(${tmp.x.toFixed(1)}px, ${tmp.y.toFixed(1)}px)`;
      if (h.tf !== tf) { h.tf = tf; h.el.style.transform = tf; }
      if (h.show !== show) { h.show = show; h.el.classList.toggle("is-hidden", !show); h.el.tabIndex = show ? 0 : -1; }
    }
    miniPlan.setHeading(v.u);
  },
});
viewer.small = lite || phone;   // 2k room pictures (see pickSize)
// ---------------------------------------------------------------- gesture guide
// The first time the tour comes into view: how to walk, then how to look, twice over, drawn
// as the gesture itself. The first touch, drag, wheel turn or key press ends it.
const coachEl = $("[data-coach]");
const touchFirst = matchMedia("(pointer: coarse)").matches;
if (touchFirst) {
  $("[data-coach-walk]").textContent = "Swipe up with two fingers to walk";
  $("[data-coach-look]").textContent = "Drag with one finger to look around";
}
const coach = {
  shown: false, timers: [],
  start() {
    if (this.shown) return;
    this.shown = true;
    const phases = ["walk", "look", "walk", "look"], each = 2600;
    coachEl.dataset.phase = phases[0];
    requestAnimationFrame(() => coachEl.classList.add("is-on"));
    phases.forEach((p, i) => i && this.timers.push(setTimeout(() => (coachEl.dataset.phase = p), i * each)));
    this.timers.push(setTimeout(() => this.stop(), phases.length * each));
    ["pointerdown", "wheel", "keydown", "touchstart"].forEach((ev) => addEventListener(ev, this.onInput, { passive: true, once: true }));
  },
  onInput: () => setTimeout(() => coach.stop(), 250),   // let the gesture that ends it start first
  stop() {
    this.timers.forEach(clearTimeout); this.timers = [];
    coachEl.classList.remove("is-on");
    setTimeout(() => { if (!coachEl.classList.contains("is-on")) delete coachEl.dataset.phase; }, 400);
  },
};
const hint = { classList: { add: () => coach.stop() } };   // walking off ends the guide too
viewer.interacted = () => { coach.stop(); viewer.interacted = null; };

function buildHotspots() {
  hotspotLayer.replaceChildren();
  const c = layout.cameras[state.cam].pos;
  hotspots = layout.links.filter((l) => l.from === state.cam).map((l) => {
    // at eye level (the camera's own height), so a marker sits on the horizon however near the
    // doorway is, instead of dropping toward the floor
    const { u, v } = uvFromWorld(c, [l.via[0], l.via[1], c[2]]);
    const el = document.createElement("button");
    el.type = "button";
    el.className = "hotspot";
    el.innerHTML = `<span class="hotspot-dot" aria-hidden="true"></span><span class="hotspot-label"></span>`;
    el.querySelector(".hotspot-label").textContent = views[l.to].title;
    el.setAttribute("aria-label", `Go to ${views[l.to].title}`);
    el.addEventListener("click", () => goTo(l.to, u));
    hotspotLayer.appendChild(el);
    return { el, u, v, w: el.offsetWidth };
  });
}

function roomMeta(id) {
  const room = layout.rooms[views[id].room];
  const [x0, y0, x1, y1] = room.rect;
  const area = Math.round((x1 - x0) * (y1 - y0));
  const name = room.label.replace(" (living + dining)", "");
  return views[id].title === name ? `${area} m²` : `${name}, ${area} m²`;
}

const statusBox = $("[data-status]"), statusText = $("[data-status-text]"), retry = $("[data-retry]");
let pending = null;
retry.addEventListener("click", () => { const p = pending; pending = null; if (p) goTo(...p); });
// Loading shows only the Composing orb (the words stay for screen readers); problems are spelled out.
const statusOrb = mountOrb($("[data-status-orb]"), { state: "composing", size: 20 });
function status(text, canRetry = false) {
  const loading = !!text && text.startsWith("Loading");
  statusBox.hidden = !text; statusText.textContent = text || ""; retry.hidden = !canRetry;
  statusBox.classList.toggle("is-loading", loading);
  loading ? statusOrb.start() : statusOrb.stop();
}

// ---------------------------------------------------------------- room images: a small cache
// The walkthrough keeps the rooms around the current one decoded on the GPU, so a step can
// start the moment the scroll does. Everything else is freed.
const cache = new Map();   // "id:mode" -> { p: Promise, tex }
// files already downloaded (by the warm-up below): those decode straight from memory
const warm = new Set();
// one download per file, shared by the viewer and the warm-up: a room clicked while its file is
// still warming waits for that same download instead of starting a second one
const files = new Map();   // url -> Promise<Blob>
const warmCtl = new Map(); // background downloads in flight -> their AbortController
const claimed = new Set(); // files something on screen is waiting for: never cancelled
function getFile(url, low = false) {
  if (!low) claimed.add(url);
  let p = files.get(url);
  if (!p) {
    const ctl = low ? new AbortController() : null;
    if (ctl) warmCtl.set(url, ctl);
    p = fetch(url, { priority: low ? "low" : "high", signal: ctl?.signal }).then((r) => { if (!r.ok) throw new Error(`${r.status} ${url}`); return r.blob(); });
    p.then(() => warm.add(url), () => files.delete(url)).finally(() => warmCtl.delete(url));
    files.set(url, p);
  }
  return p;
}
viewer.blobFor = (url) => getFile(url);
// resolves once the queue has fetched this file (it never starts the download itself)
function whenFetched(url) {
  return new Promise((res, rej) => {
    let tries = 0;   // a download cancelled for a click is retried by the queue: wait for that one
    const check = () => { const p = files.get(url); p ? p.then(res, () => (++tries < 20 ? setTimeout(check, 300) : rej())) : setTimeout(check, 150); };
    check();
  });
}
// while a room or light you asked for is loading, the warm-up holds back so it gets all the bandwidth
let asked = 0;
// The intro film comes first: room pictures and walk videos wait until all its frames are in (or
// you jump to the tour). Downloading everything at once left a phone on 4G with no film frames
// for 6 s and a choppy film from "Step inside" to the living room (measured: complete at 15 s).
let filmFirst = !reduceMotion;
function filmDone() {
  if (!filmFirst) return;
  filmFirst = false;
  if (params.has("debug")) window.__filmDone = { at: Math.round(performance.now()), by: new Error().stack };
  pumpWarm(); glide._pump();
}
// film and glide frames already downloading are cancelled too (and fetched again later), so the
// room you asked for doesn't queue behind a dozen of them; room files are never cancelled
let bg = new AbortController();
function asking(p) {
  if (!asked) {
    bg.abort(); bg = new AbortController();
    for (const [url, ctl] of warmCtl) if (!claimed.has(url)) { ctl.abort(); warmQueue.unshift(url); }
  }
  asked++;
  p.finally(() => { asked--; pumpWarm(); glide._pump(); }).catch(() => {});
  return p;
}
function texFor(id, mode = state.mode) {
  const key = `${id}:${mode}`;
  let e = cache.get(key);
  if (!e) {
    if (!viewer.textures.A) viewer.hurry();     // the very first room: nothing to show until it is up
    e = { tex: null };
    const { A, B } = pano(id, mode);
    // full-size files not downloaded yet: show the 2k pair now (a quarter of the bytes) and
    // swap the full-size pictures in when they arrive
    const quick = viewer.pickSize(A) !== A["2k"] && !(warm.has(viewer.pickSize(A)) && warm.has(viewer.pickSize(B)));
    e.p = viewer.fetch(A, B, quick ? "2k" : null)
      .then((t) => {
        e.tex = t;
        // the full-size files come through the background queue (low priority, paused while
        // you wait for anything else), then swap in
        if (quick) {
          const big = [viewer.pickSize(A), viewer.pickSize(B)];
          warmFiles(big, true);
          Promise.all(big.map(whenFetched)).then(() => viewer.sharpen(t, A, B)).catch(() => {});
        }
        return t;
      }, (err) => { cache.delete(key); throw err; });
    cache.set(key, e);
  }
  return e.p;
}
// Once the first room is up, every room's files are downloaded quietly in the background,
// nearest first: the other light for this room (so day/night is instant), then the 2k files of
// every room, then the full-size ones. A click anywhere then only decodes, it never waits on the
// network. Data-saver connections get the 2k files only.
const warmQueue = [];
let warming = 0;
function warmFiles(urls, front = false) {
  const fresh = urls.filter((u) => u && !files.has(u));
  if (front) {                                   // already queued further back: move it up
    for (const u of fresh) { const at = warmQueue.indexOf(u); if (at >= 0) warmQueue.splice(at, 1); }
    warmQueue.unshift(...fresh);
  } else warmQueue.push(...fresh.filter((u) => !warmQueue.includes(u)));
  pumpWarm();
}
function pumpWarm() {
  while (!asked && !filmFirst && warming < 2 && warmQueue.length) {
    const url = warmQueue.shift();
    if (files.has(url)) continue;               // already downloading or done
    warming++;
    getFile(url, true).catch(() => {}).finally(() => { warming--; pumpWarm(); });
  }
}
function warmEverything() {
  const lite = navigator.connection?.saveData || /2g/.test(navigator.connection?.effectiveType || "");
  const ids = route.map((r) => r.id).filter((id) => panos[id]);
  const files = (mode, size) => ids.flatMap((id) => ["A", "B"].map((f) => (panos[id][mode] || panos[id].day)[f][size]));
  const other = state.mode === "day" ? "night" : "day";
  warmFiles([...files(state.mode, "2k"), ...(hasNight ? files(other, "2k") : [])]);
  if (lite) return;
  const big = (mode) => ids.flatMap((id) => ["A", "B"].map((f) => viewer.pickSize((panos[id][mode] || panos[id].day)[f])));
  warmFiles([...big(state.mode), ...(hasNight ? big(other) : [])]);
}
// this room's other light first, so the day/night switch has its pictures waiting
function warmOtherLight(id) {
  if (!hasNight) return;
  const other = pano(id, state.mode === "day" ? "night" : "day");
  warmFiles([other.A["2k"], other.B["2k"], viewer.pickSize(other.A), viewer.pickSize(other.B)], true);
}
const texNow = (id, mode = state.mode) => cache.get(`${id}:${mode}`)?.tex || null;
function prune(keepIds) {
  const keep = new Set(keepIds.map((id) => `${id}:${state.mode}`));
  const inUse = new Set([viewer.textures, viewer._hop?.texFrom, viewer._hop?.texTo]);
  for (const [key, e] of cache) {
    if (keep.has(key) || !e.tex || inUse.has(e.tex)) continue;
    e.tex.A.dispose(); e.tex.B.dispose(); cache.delete(key);
  }
}

// ---------------------------------------------------------------- the walkthrough route
// Scrolling walks this route. A step only ever goes through real doorways: where two stops
// share no doorway, the step passes through the room in between without stopping.
// It opens over the sofa toward the TV wall, takes in the public rooms, then the bedroom suite,
// and ends at the stair before rising out to the whole home.
const route = [
  { id: "living" },
  { id: "dining" },
  { id: "kitchen" },
  { id: "bedroom", via: ["dining"] },
  { id: "dressing" },
  { id: "bathroom", via: ["bedroom"] },
  { id: "staircase", via: ["bedroom", "dining", "living"] },
  { id: "overview" },
].filter((r) => r.id === "overview" || layout.cameras[r.id]);   // a room not in the plan yet is skipped
if (!overview) route.pop();   // no aerial render: the walk ends in the last room
const last = route.length - 1;
const stopOf = (id) => route.findIndex((r) => r.id === id);
const stopName = (i) => (i === last ? "Whole home" : views[route[i].id].title);
// rendered glides: segment k runs from route stop k to stop k + 1
// walks play as 60 fps video where they have been encoded (walkvideo.js), as still frames otherwise
const glide = glideMeta?.video ? new VideoGlide($("[data-glide]").parentElement, glideMeta, frameSet)
  : new GlidePlayer($("[data-glide]"), glideMeta, frameSet);
// walk videos wait while a room or light you asked for loads, and until the intro film is in
glide.paused = () => asked > 0 || filmFirst;
glide.signal = () => bg.signal;
if (lite || phone) { glide.ahead = lite ? 4 : 8; glide.behind = lite ? 1 : 2; }   // fewer decoded frames kept ready
const glideVariant = () => `${state.mode}_${state.finish}`;
glide.onLoad(() => { if (walk.hop?.glide) update(); });   // frames arriving mid-walk sharpen it at once
const glideFor = (k) => !reduceMotion && glideMeta && k >= 0 && k < (glideMeta.segments?.length || 0)
  && glideMeta.segments[k].from === route[k]?.id && glideMeta.segments[k].to === route[k + 1]?.id
  && glide.has(k, glideVariant());
// rooms kept ready on the GPU: this one and its neighbours on the route (plus, where a step has no
// rendered glide, the rooms the fallback walk passes through)
function idsAround(i) {
  const ids = new Set();
  for (const j of [i - 1, i, i + 1]) if (j >= 0 && j < last) ids.add(route[j].id);
  if (!glideFor(i)) (route[i + 1]?.via || []).forEach((v) => ids.add(v));
  if (!glideFor(i - 1)) (route[i]?.via || []).forEach((v) => ids.add(v));
  return [...ids];
}
function prefetchAround(i) {
  const ids = idsAround(i);
  ids.forEach((id) => texFor(id).catch(() => {}));
  prune(ids);
  // every glide loads in the background, nearest first: forward, back, then outward
  const order = [];
  for (let d = 0; d < last; d++) for (const k of [i + d, i - 1 - d]) if (k >= 0 && k < last && !order.includes(k)) order.push(k);
  glide.focus(glideVariant(), order.filter(glideFor));
  const starts = [];
  if (glideFor(i)) starts.push([i, 0]);
  if (glideFor(i - 1)) starts.push([i - 1, glide.count(i - 1) - 1]);
  glide.prime(starts);
}

let busy = false;
const titleEl = $("[data-room-title]");
// a room is now the current one: markers, title, plan, products
function settleRoom(id) {
  state.cam = id;
  viewer.setFinish(state.finish);
  buildHotspots();
  hotspotLayer.classList.remove("is-moving");
  miniPlan.setActive(id);
  titleEl.textContent = views[id].title; titleEl.dataset.id = id;
  $("[data-room-meta]").textContent = roomMeta(id);
  renderProducts();
  const i = stopOf(id);
  if (i >= 0 && walk.at !== last) walk.at = i;
  updateWalkUI();
  prefetchAround(walk.at);
  warmOtherLight(id);
}

// direct walk from a doorway marker, the plan or a key: the scroll position follows along
async function goTo(id, keepU = null) {
  if (busy || walk.hop || (id === state.cam && viewer.textures.A && walk.at !== last)) return;
  busy = true;
  viewer.hurry();                                 // the room you asked for goes to the GPU at once
  const veil = viewer.uniforms.veil;
  const slow = setTimeout(() => status(`Loading ${views[id].title.toLowerCase()}`), 350);
  let tex;
  try {
    tex = await asking(texFor(id));
  } catch {
    clearTimeout(slow);
    status(`${views[id].title} didn't load. Check the connection.`, true);
    pending = [id, keepU];
    if (viewer.textures.A) await tween(veil, "value", 0, 0.2);
    busy = false;
    return;
  }
  clearTimeout(slow); status(null);
  if (walk.at === last) { setFinale(0); walk.at = stopOf(state.cam); }
  // heading for the walk: toward the doorway that was tapped, or toward the other room from the plan
  const from = layout.cameras[state.cam]?.pos, to = layout.cameras[id].pos;
  const walkU = keepU ?? (from && viewer.textures.A ? uvFromWorld(from, [to[0], to[1], from[2]]).u : views[id].u);
  const firstRoom = !viewer.textures.A;
  hotspotLayer.classList.add("is-moving");
  if (id === state.cam && !firstRoom) {
    /* back from the whole-home view: the room is already on screen */
  } else if (firstRoom || reduceMotion) {
    if (!firstRoom && !reduceMotion) await tween(veil, "value", 1, 0.2);
    viewer.commit(tex, false);
    viewer.look(firstRoom ? views[id].u : walkU, 0.5);
  } else {
    await viewer.walk(tex, from, to, layout.rooms[layout.cameras[id].room].rect, window.gsap, views[id].arrive || null, { dispose: false });
  }
  walk.at = stopOf(id);
  settleRoom(id);
  veil.value = 0; viewer.dirty = true;
  scrollToStop(walk.at, false);
  busy = false;
  if (walk.trigger) update();
}

// ---------------------------------------------------------------- scroll-driven walkthrough
// Scroll position runs 0..last along the route. The camera follows it at walking pace (see
// paceWalk); when the scroll comes to rest it snaps to the next stop in the direction of
// travel, and the room is free to look around in.
const walk = { at: 0, hop: null, s: 0, target: 0, v: 0, jump: false, trigger: null, waiting: false, teleporting: false };

// Walking pace. The scroll sets where you are heading (target); the camera gets there at a
// person's walking speed, easing in and out like a camera dolly, however hard the wheel or
// finger flicks. Each step takes at least STEP_MIN seconds.
const WALK_SPEED = 1.25;   // metres per second
const STEP_MIN = 2.6;      // seconds
const FINALE_TIME = 0.8;   // the rise out to the whole home and the end card stay quick
const segLen = (k) => {
  const a = route[k]?.id, b = route[k + 1]?.id;
  if (!a || !b || b === "overview") return 0;
  if (glideMeta?.segments?.[k]?.from === a && glideMeta.segments[k].to === b) return glideMeta.segments[k].length;
  const ids = [a, ...(route[k + 1].via || []), b];
  let len = 0;
  for (let j = 0; j < ids.length - 1; j++) {
    const p = layout.cameras[ids[j]].pos, q = layout.cameras[ids[j + 1]].pos;
    len += Math.hypot(q[0] - p[0], q[1] - p[1]);
  }
  return len;
};
const segRate = (k) => (route[k + 1]?.id === "overview" ? 1 / FINALE_TIME
  : 1 / Math.max(STEP_MIN, segLen(k) / WALK_SPEED));                    // steps per second
function setWalkTarget(target) {
  walk.target = target;
  viewer.busy();                      // room images wait for the GPU until the walk comes to rest
  if (walk.jump || reduceMotion || Math.abs(target - walk.s) > 2) {   // jumps cut, they never walk past rooms
    walk.jump = false; walk.v = 0; walk.s = target; update(); return;
  }
  if (!walk.ticking) { walk.ticking = true; window.gsap.ticker.add(paceWalk); }
}
function paceWalk(_t, dtMs) {
  const dt = Math.min(0.05, dtMs / 1000);
  const diff = walk.target - walk.s;
  if (Math.abs(diff) < 2e-3 && Math.abs(walk.v) < 0.08) {
    walk.s = walk.target; walk.v = 0; walk.ticking = false; window.gsap.ticker.remove(paceWalk); update(); syncScroll(); return;
  }
  const k = diff > 0 ? Math.floor(walk.s + 1e-6) : Math.ceil(walk.s - 1e-6) - 1;   // step we are in
  const max = segRate(Math.max(0, Math.min(last - 1, k)));
  const acc = max * 2;                                             // ~0.5 s to reach full pace, same to stop
  // brake evenly so it arrives exactly, without a long creeping tail
  const want = Math.sign(diff) * Math.min(max, Math.sqrt(2 * acc * Math.abs(diff)));
  walk.v += Math.max(-acc * dt, Math.min(acc * dt, want - walk.v));
  walk.s += walk.v * dt;
  if ((diff > 0 && walk.s > walk.target) || (diff < 0 && walk.s < walk.target)) { walk.s = walk.target; walk.v = 0; }
  update();
}
const EPS = 0.004;
const rail = $("[data-walk-rail]"), railFill = $("[data-walk-fill]");
const nextBtn = $("[data-walk-next]"), nextLabel = $("[data-walk-next-label]");
const finaleEl = $("[data-finale]"), finaleView = $("[data-finale-view]"), finaleCard = $("[data-finale-card]");
const tourEl = $("#tour");

const railStops = route.map((r, i) => {
  const b = document.createElement("button");
  b.type = "button"; b.className = "walk-stop";
  b.innerHTML = `<span class="walk-dot" aria-hidden="true"></span><span class="walk-name"></span>`;
  b.querySelector(".walk-name").textContent = stopName(i);
  b.addEventListener("click", () => goToStop(i));
  rail.appendChild(b);
  return b;
});

// Touch: hold the dots and the list opens with every room named (like the page dots on the iPhone
// home screen); slide up or down and the room under the finger grows and is picked, let go to walk
// there. A quick tap on a dot still goes straight to it.
const scrub = { on: false, timer: 0, id: null, x: 0, y: 0, f: 0, target: -1, eat: false };
function scrubAt(clientY) {
  const r0 = railStops[0].getBoundingClientRect(), r1 = railStops[last].getBoundingClientRect();
  const c0 = r0.top + r0.height / 2, c1 = r1.top + r1.height / 2;
  scrub.f = Math.max(0, Math.min(last, ((clientY - c0) / (c1 - c0)) * last));
  const t = Math.round(scrub.f);
  railStops.forEach((b, i) => b.style.setProperty("--d", Math.min(3, Math.abs(i - scrub.f)).toFixed(3)));
  if (t !== scrub.target) {
    if (scrub.target >= 0) navigator.vibrate?.(6);
    scrub.target = t;
    railStops.forEach((b, i) => b.classList.toggle("is-target", i === t));
  }
}
function scrubEnd(pick) {
  clearTimeout(scrub.timer); scrub.timer = 0;
  if (!scrub.on) { scrub.id = null; return; }
  scrub.on = false; scrub.id = null; scrub.eat = true;           // the click that follows the lift is ours
  setTimeout(() => (scrub.eat = false), 400);
  rail.classList.remove("is-scrub");
  railStops.forEach((b) => b.classList.remove("is-target"));
  updateWalkUI.near = null; railStops.forEach((b) => (b._d = null)); updateWalkUI();   // sizes follow the walk again
  if (pick && scrub.target >= 0 && scrub.target !== walk.at) goToStop(scrub.target);
  scrub.target = -1;
}
rail.addEventListener("pointerdown", (e) => {
  if (e.pointerType === "mouse" || scrub.id !== null) return;
  scrub.id = e.pointerId; scrub.x = e.clientX; scrub.y = e.clientY;
  scrub.timer = setTimeout(() => {
    scrub.timer = 0; scrub.on = true;
    try { rail.setPointerCapture(scrub.id); } catch {}
    rail.classList.add("is-scrub"); coach.stop();
    navigator.vibrate?.(10);
    scrubAt(scrub.y);
  }, 320);
});
rail.addEventListener("pointermove", (e) => {
  if (e.pointerId !== scrub.id) return;
  if (scrub.on) { scrubAt(e.clientY); return; }
  if (Math.hypot(e.clientX - scrub.x, e.clientY - scrub.y) > 8) scrubEnd(false);   // moved before the hold: not a scrub
});
rail.addEventListener("pointerup", (e) => { if (e.pointerId === scrub.id) scrubEnd(true); });
rail.addEventListener("pointercancel", (e) => { if (e.pointerId === scrub.id) scrubEnd(false); });
rail.addEventListener("click", (e) => { if (scrub.eat) { e.stopPropagation(); e.preventDefault(); scrub.eat = false; } }, true);
rail.addEventListener("contextmenu", (e) => e.preventDefault());   // a long press opens the list, not a menu

// The room list sits in the free band between the room title and whatever is below it on the left
// (the plan on laptops, the plan button and Next on phones). Stops tighten to fit; if even tight
// stops don't fit (a phone on its side), the list steps aside and Next still walks the route.
function placeRail() {
  const tr = tourEl.getBoundingClientRect();
  if (!tr.height) return;
  const railLeft = rail.getBoundingClientRect().left, railRight = railLeft + 220;
  const top = $(".room-title").getBoundingClientRect().bottom - tr.top + 16;
  let bottom = tr.height - 16;
  for (const el of [$("[data-plan-card]"), nextBtn, $(".finish-switch")]) {
    const r = el.getBoundingClientRect();
    if (!r.height || el.hidden || r.right < railLeft || r.left > railRight) continue;   // not under the list
    bottom = Math.min(bottom, r.top - tr.top - 14);
  }
  const n = railStops.length, band = bottom - top;
  const stopH = Math.min(planRail.max, Math.floor((band - 8) / n - 2));
  const minH = matchMedia("(pointer: fine)").matches ? 22 : 30;     // fingers need taller stops
  rail.classList.toggle("is-cramped", stopH < minH);
  if (stopH < minH) return;
  const h = n * (stopH + 2) + 6;
  tourEl.style.setProperty("--stop-h", `${stopH}px`);
  tourEl.style.setProperty("--rail-top", `${Math.round(top + (band - h) / 2)}px`);
  tourEl.style.setProperty("--rail-shift", "0px");
}
const planRail = { max: 34 };   // dots sit closer than the old labelled list
addEventListener("resize", placeRail);
{ const ro = new ResizeObserver(() => placeRail()); [".room-title", "[data-plan-card]", "#tour"].forEach((q) => ro.observe($(q))); }

function updateWalkUI() {
  const near = walk.hop ? Math.round(walk.s) : walk.at;
  if (near !== updateWalkUI.near) { updateWalkUI.near = near; railStops.forEach((b, i) => b.toggleAttribute("aria-current", i === near)); }
  // each dot's distance from where you are: sizes and names follow the walk continuously (in steps
  // of 0.02, too small to see, so the dots restyle every few frames of a walk rather than every one)
  const walking = !!(walk.hop || walk.ticking);
  if (walking !== updateWalkUI.walking) { updateWalkUI.walking = walking; rail.classList.toggle("is-walking", walking); }
  if (!scrub.on) railStops.forEach((b, i) => {
    const d = (Math.round(Math.min(3, Math.abs(i - walk.s)) * 50) / 50).toFixed(2);
    if (b._d !== d) { b._d = d; b.style.setProperty("--d", d); }
  });
  const next = walk.at + 1;
  if (nextBtn.hidden !== (walk.at >= last)) { nextBtn.hidden = walk.at >= last; placeRail(); }
  const label = next <= last ? (next === last && overview ? "See the whole home" : `Next: ${stopName(next)}`) : null;
  if (label && nextLabel.textContent !== label) nextLabel.textContent = label;
}

// Inside the tour the walk is driven directly (paceWalk eases it in and out once); the page
// position only follows it when it comes to rest, so the two can never disagree mid-walk.
function syncScroll() {
  const st = walk.trigger;
  if (!st || !smoother || !stepper.on || walk.hop || walk.ticking) return;
  const y = st.start + ((st.end - st.start) * walk.s) / last;
  if (Math.abs(smoother.scrollTop() - y) > 0.5) smoother.scrollTo(y, false);
}
function scrollToStop(i, smooth) {
  if (!walk.trigger) return;
  if (!smooth || reduceMotion) {          // cut: settle on the stop now (far ones fade through teleport)
    if (walk.ticking) { walk.ticking = false; window.gsap.ticker.remove(paceWalk); }
    walk.v = 0; walk.s = walk.target = i;
    update(); syncScroll();
    return;
  }
  setWalkTarget(i);
}

// ---------------------------------------------------------------- one gesture, one room
// Inside the tour the page doesn't free-scroll. Each wheel turn, swipe or Page key is one
// step to the next room (or back), walked at the same pace however hard the flick. A
// trackpad's momentum belongs to the gesture that started it, so it never carries you on
// past the next room. Scrolling up in the first room hands back to the intro.
const stepper = { on: false, acc: 0, last: 0, used: false, freedAt: 0, queued: null };
// on arrival the gesture in hand may walk on: keep scrolling and you keep walking, a room at a
// time. A dot clicked mid-walk is taken up here too.
// Each stop has a readable link (#walk-in-wardrobe, #whole-home), kept in the address bar as you
// arrive, so a room can be shared and a shared link opens on it. It replaces the entry rather
// than adding one: Back still leaves the page in one press instead of rewinding every room.
const slugOf = (i) => (route[i].id === "overview" ? "whole-home" : views[route[i].id].title.toLowerCase().replace(/[^a-z0-9]+/g, "-"));
let shownHash = null;
function showRoomInURL(i) {
  const hash = i === null ? "" : "#" + slugOf(i);
  if (hash === shownHash) return;
  shownHash = hash;
  history.replaceState(history.state, "", location.pathname + location.search + hash);
  if (hash) window.umami?.track("Room", { room: hash.slice(1) });   // which rooms people reach
}
function stopFromHash() {
  const h = decodeURIComponent(location.hash.slice(1)).toLowerCase();
  if (!h) return -1;
  return route.findIndex((r, i) => slugOf(i) === h || r.id === h);
}
function arrived() {
  tintBars();
  if (stepper.on) showRoomInURL(walk.at);
  if (stepper.used) { stepper.used = false; stepper.acc = 0; stepper.freedAt = performance.now(); }
  if (swipe.live && swipe.used) { swipe.used = false; swipe.acc = 0; swipe.rebase = true; }
  if (stepper.queued !== null && !busy && !walk.teleporting) {
    const q = stepper.queued; stepper.queued = null;
    if (q !== walk.at) queueMicrotask(() => goToStop(q));
  }
}
function tourMode(on) {
  if (stepper.on === on || !smoother) return;
  stepper.on = on;
  if (on) {
    tourEl.classList.add("is-live");   // in the tour its controls show, whatever the scroll position says
    document.documentElement.classList.remove("on-paper");
    filmDone();
    // the scroll or swipe that brought you in is spent: it stops in the living room, and only a
    // new one walks on (a trackpad's momentum carried you straight past it to the dining room)
    stepper.used = true; stepper.acc = 0; stepper.last = stepper.freedAt = performance.now();
    swipe.used = true;
  }
  smoother.paused(on);
  // the intro's screen sits above the tour; however its scrubbed fade ended, it is gone in the
  // tour (a class, so the intro's own animation keeps its values for the way back up)
  document.documentElement.classList.toggle("in-tour", on);
  if (on) coach.start(); else showRoomInURL(null);
  tintBars();
}

// Phone browsers paint their own bars (status bar, toolbar) in the page's background colour.
// In the tour that colour follows the room, as it looks at the screen's edges under their
// shading, so the picture reads edge to edge instead of between two dark bands.
const GRAPHITE = "#22252a";
const tintCanvas = document.createElement("canvas");
tintCanvas.width = 32; tintCanvas.height = 16;
const tintCtx = tintCanvas.getContext("2d", { willReadFrequently: true });
const tintCache = new WeakMap();
const themeMeta = $('meta[name="theme-color"]');
function roomEdgeColour() {
  const t = viewer.textures[state.finish] || viewer.textures.A;
  const im = t?.userData.thumb || t?.image;       // the viewer keeps a 32 x 16 copy of each room
  if (!im || !im.width) return null;
  let c = tintCache.get(im);
  if (!c) {
    try {
      tintCtx.drawImage(im, 0, 0, 32, 16);
      const d = tintCtx.getImageData(0, 4, 32, 8).data;          // the band around eye level
      let r = 0, g = 0, b = 0;
      for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
      const n = d.length / 4, k = 0.56;                          // the tour's edge shading, top and bottom
      c = [r / n * (1 - k) + 20 * k, g / n * (1 - k) + 22 * k, b / n * (1 - k) + 26 * k].map(Math.round);
    } catch { return null; }
    tintCache.set(im, c);
  }
  return `rgb(${c.join(",")})`;
}
function tintBars() {
  const c = (stepper.on && walk.at !== last && roomEdgeColour()) || GRAPHITE;
  if (tintBars.c === c) return;
  tintBars.c = c;
  document.documentElement.style.backgroundColor = c;
  document.body.style.backgroundColor = c;
  themeMeta?.setAttribute("content", c);
}
function stepBy(dir) {
  if (busy || walk.teleporting) return;
  if (!walk.hop && !walk.ticking) {
    const i = walk.at + dir;
    if (i < 0) {                                        // up from the first room: back to the intro
      tourMode(false);
      smoother.scrollTo(Math.max(0, walk.trigger.start - innerHeight * 0.9), !reduceMotion);
      return;
    }
    if (i <= last) goToStop(i);
    return;
  }
  // mid-walk: the same way is already under way; the other way turns back
  const heading = Math.sign(walk.target - walk.s) || (walk.hop ? Math.sign(walk.hop.b - walk.hop.a) : 0);
  if (dir !== heading) setWalkTarget(walk.hop ? walk.hop.a : walk.at);
}
// a resize (fullscreen on a TV, a phone turning) moves where each room sits on the page;
// the walk carries on and the page catches up when it comes to rest
// A re-measure (the window growing, as LinkedIn's in-app browser does when its sheet is pulled
// up) moves every scroll position but not the page's offset, which then fell before the tour:
// the tour slid off screen and closed. The room you were in is kept and put back.
let keepStop = null;
function holdForRefresh() { keepStop = stepper.on ? Math.round(walk.target ?? walk.s) : null; }
function resettleOnRefresh() {
  const i = keepStop; keepStop = null;
  if (i === null) { syncScroll(); return; }
  if (!stepper.on) tourMode(true);
  if (walk.hop || walk.ticking) syncScroll(); else scrollToStop(i, false);
}
// the end card scrolls itself only when it is taller than the screen (a phone on its side)
const ownScroll = (t) => { const c = t.closest?.(".finale-card"); return !!c && c.scrollHeight > c.clientHeight + 1; };
// a new gesture starts after a short pause in the wheel events
const GESTURE_GAP = 200;   // ms
addEventListener("wheel", (e) => {
  if (!stepper.on || e.ctrlKey || contact.open || e.target.closest?.(".products, dialog, textarea, select") || ownScroll(e.target)) return;
  e.preventDefault();
  const now = performance.now();
  if (now - stepper.last > GESTURE_GAP) { stepper.acc = 0; stepper.used = false; }
  stepper.last = now;
  if (stepper.used) return;
  const dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaMode === 2 ? e.deltaY * innerHeight : e.deltaY;
  // just after arriving, the faint tail of a trackpad's momentum doesn't count
  if (now - stepper.freedAt < 700 && Math.abs(dy) < 6) return;
  stepper.acc += dy;
  if (Math.abs(stepper.acc) >= 24) { stepper.used = true; stepBy(Math.sign(stepper.acc)); }
}, { passive: false, capture: true });
// phones: a two-finger swipe on the 360 view, or a one-finger swipe anywhere else
// (a finger still moving when you arrive walks on to the next room, like a held wheel)
const swipe = { acc: 0, used: true, live: false, rebase: false, one: false, x: 0, y: 0 };
const swipeStep = (dy) => {
  if (swipe.used) return;
  swipe.acc += dy;
  if (Math.abs(swipe.acc) > 32) { swipe.used = true; stepBy(Math.sign(swipe.acc)); }
};
viewer.onSwipeStart = () => { swipe.acc = 0; swipe.used = false; swipe.live = true; swipe.one = false; };
viewer.onSwipe = (dy) => (stepper.on ? swipeStep(dy) : window.scrollBy(0, dy));
addEventListener("touchstart", (e) => {
  if (e.touches.length > 1) return;                     // a second finger: the 360 view's two-finger swipe
  swipe.used = true; swipe.live = false;
  if (!stepper.on || contact.open) return;
  if (e.target.closest?.(".products, .finish-switch, .plan-mini, .hotspots, .walk-rail, dialog, button, a, input, textarea, select")) return;
  // the 360 view keeps one finger for looking around, except at the end, where it is hidden
  if (e.target.closest?.(".pano") && !tourEl.classList.contains("is-finale")) return;
  if (ownScroll(e.target)) return;
  swipe.acc = 0; swipe.used = false; swipe.live = true; swipe.one = true; swipe.rebase = false;
  swipe.x = e.touches[0].clientX; swipe.y = e.touches[0].clientY;
}, { passive: true });
addEventListener("touchmove", (e) => {
  if (!swipe.one || swipe.used || e.touches.length !== 1) return;
  const t = e.touches[0];
  if (swipe.rebase) { swipe.rebase = false; swipe.x = t.clientX; swipe.y = t.clientY; return; }
  const dx = t.clientX - swipe.x, dy = swipe.y - t.clientY;
  if (Math.abs(dy) > 32 && Math.abs(dy) > Math.abs(dx) * 1.3) { swipe.used = true; stepBy(Math.sign(dy)); }
}, { passive: true });
addEventListener("touchend", (e) => { if (!e.touches.length) swipe.live = false; }, { passive: true });

async function goToStop(i) {
  if (busy || walk.hop || walk.ticking || walk.teleporting) { stepper.queued = i; return; }   // taken up on arrival
  if (Math.abs(i - walk.at) === 1) { scrollToStop(i, true); return; }   // a neighbour: walk there
  if (i === last) {                                                      // the whole home: from the last room
    if (state.cam !== route[last - 1].id) await goTo(route[last - 1].id);
    scrollToStop(last, true); return;
  }
  if (i !== walk.at) goTo(route[i].id);
}
nextBtn.addEventListener("click", () => goToStop(walk.at + 1));

// one step: a path of standing points, each leg turned and walked like a doorway walk
function makeHop(a, b) {
  if (b === last || a === last) return { a, b, finale: true, vRoom: b === last ? viewer.v : 0.5 };
  const k = Math.min(a, b);
  if (glideFor(k) && (!glide.ready || glide.ready(k, b > a ? 1 : -1))) {
    // a rendered glide (a video not downloaded yet walks with the cross-fade instead): turn on the spot to the way the footage looks (as you would before
    // walking off), then play it; it ends on exactly the next room's 360 view
    const seg = glideMeta.segments[k], dir = b > a ? 1 : -1;
    const uTo = dir > 0 ? seg.uStart : seg.uEnd;
    const du = ((((uTo - viewer.u) % 1) + 1.5) % 1) - 0.5;
    const turn = Math.abs(du) * 2 + Math.abs(viewer.v - 0.5) * 1.5 + Math.abs(viewer.fov / 60 - 1);
    return {
      a, b, k, dir, glide: true, variant: glideVariant(), ids: [route[b].id],
      u0: viewer.u, du, v0: viewer.v, z0: viewer.fov, uArrive: dir > 0 ? seg.uEnd : seg.uStart,
      tA: Math.min(0.32, 0.04 + turn * 0.45),
    };
  }
  const ids = b > a
    ? [route[a].id, ...(route[b].via || []), route[b].id]
    : [route[a].id, ...[...(route[a].via || [])].reverse(), route[b].id];
  const legs = []; let u = viewer.u, total = 0;
  for (let j = 0; j < ids.length - 1; j++) {
    const from = layout.cameras[ids[j]].pos, to = layout.cameras[ids[j + 1]].pos;
    const arriveAt = j === ids.length - 2 ? views[ids[j + 1]].arrive || null : null;
    const u1 = reduceMotion ? u : walkHeading(from, to, arriveAt);
    const len = Math.hypot(to[0] - from[0], to[1] - from[1]);
    legs.push({ fromId: ids[j], toId: ids[j + 1], from, to, rect: layout.rooms[layout.cameras[ids[j + 1]].room].rect, u0: u, u1, arriveAt, t0: total, len });
    total += len; u = u1;
  }
  legs.forEach((l) => { l.t0 /= total; l.t1 = l.t0 + l.len / total; });
  return { a, b, ids, legs, j: -1 };
}
// a rendered glide never waits: it plays whatever has arrived and the next room only has to be
// ready by the time you get there; the cross-fade fallback needs its rooms first
const hopReady = (h) => h.finale || h.glide || h.ids.every((id) => texNow(id));

function setGlide(h, t) {
  const sm = (x) => x * x * (3 - 2 * x);
  viewer.locked = true; viewer.vel = 0;
  if (t < h.tA) {                                   // turning on the spot, still in the 360 view
    const e = sm(t / h.tA);
    viewer.u = h.u0 + h.du * e; viewer.v = h.v0 + (0.5 - h.v0) * e;
    const fov = h.z0 + (60 - h.z0) * e;
    if (fov !== viewer.fov) { viewer.fov = fov; viewer.resize(); }
    viewer.dirty = true;
    glide.hide();
    return;
  }
  // the 360 view behind the footage only redraws when it changes (not on every frame of the walk)
  if (viewer.fov !== 60) { viewer.fov = 60; viewer.resize(); }
  if (viewer.u !== h.u0 + h.du || viewer.v !== 0.5) { viewer.u = h.u0 + h.du; viewer.v = 0.5; viewer.dirty = true; }
  const n = glide.count(h.k), f = (t - h.tA) / (1 - h.tA);
  glide.show(h.k, (h.dir > 0 ? f : 1 - f) * (n - 1), h.dir);
}
function endGlide(h, arrived) {
  if (arrived) {
    viewer.commit(texNow(route[h.b].id), false);
    viewer.look(h.uArrive, 0.5);
  } else {
    viewer.u = h.u0; viewer.v = h.v0;
    if (viewer.fov !== h.z0) { viewer.fov = h.z0; viewer.resize(); }
  }
  viewer.locked = false; viewer.dirty = true;
  // hand-off: the 360 view draws this exact picture on the next frame, then the footage steps aside
  requestAnimationFrame(() => requestAnimationFrame(() => { if (!walk.hop) glide.hide(); }));
}

// rising out of the last room: the camera tips down to the floor as the aerial view takes over,
// so the room and the plan meet at the same floor
function tiltForFinale(h, f) {
  const q = Math.min(1, f / 0.55), e = q * q * (3 - 2 * q);
  viewer.v = h.vRoom + (0.88 - h.vRoom) * e; viewer.dirty = true;
}
function setHop(h, t) {
  if (h.finale) { const f = h.b === last ? t : 1 - t; setFinale(f); tiltForFinale(h, f); return; }
  if (h.glide) { setGlide(h, t); return; }
  let j = h.legs.findIndex((l) => t <= l.t1);
  if (j < 0) j = h.legs.length - 1;
  const leg = h.legs[j];
  if (j !== h.j) {
    if (h.j >= 0) viewer.hopEnd(j > h.j, false);
    viewer.hopBegin(texNow(leg.fromId), texNow(leg.toId), leg.from, leg.to, leg.rect, leg.u0, leg.u1, { still: reduceMotion });
    h.j = j;
  }
  const x = Math.min(1, Math.max(0, (t - leg.t0) / (leg.t1 - leg.t0)));
  const pos = 0.8 * x + 0.2 * x * x * (3 - 2 * x);               // the pace itself eases; just a touch slower at doorways
  const q = Math.min(1, x / (leg.arriveAt ? 1 : 0.6));            // turn early in the leg
  viewer.hopSet(pos, q * q * (3 - 2 * q));
}

function endHop(h, arrived) {
  if (h.finale) {
    const toFinale = (h.b === last) === arrived;
    setFinale(toFinale ? 1 : 0);
    tiltForFinale(h, toFinale ? 1 : 0);
    return;
  }
  if (h.glide) { endGlide(h, arrived); return; }
  const leg = arrived ? h.legs[h.legs.length - 1] : h.legs[0];
  if (h.j >= 0) viewer.hopEnd(arrived, false);
  viewer.commit(texNow(arrived ? leg.toId : leg.fromId), false);   // in case the scroll skipped a leg
  viewer.u = arrived ? leg.u1 : leg.u0; viewer.dirty = true;
}

function waitForRoom(id) {
  if (walk.waiting) return;
  walk.waiting = true;
  viewer.hurry();
  const slow = setTimeout(() => status(`Loading ${views[id].title.toLowerCase()}`), 2500);
  texFor(id).then(() => { clearTimeout(slow); status(null); walk.waiting = false; update(); }, () => {
    clearTimeout(slow); walk.waiting = false;
    status(`${views[id].title} didn't load. Check the connection.`);
    setTimeout(() => status(null), 2500);
  });
}
function waitFor(h) {
  if (walk.waiting) return;
  walk.waiting = true;
  viewer.hurry();
  const name = views[route[h.b].id].title.toLowerCase();
  const slow = setTimeout(() => status(`Loading ${name}`), 350);
  Promise.all(h.ids.map((id) => texFor(id))).then(() => {
    clearTimeout(slow); status(null); walk.waiting = false; update();
  }, () => {
    clearTimeout(slow); walk.waiting = false;
    status(`${views[route[h.b].id].title} didn't load. Check the connection.`);
    setTimeout(() => status(null), 2500);
  });
}

function update() {
  if (!walk.trigger || busy || walk.teleporting) return;
  const s = walk.s;
  for (let guard = 0; guard < 8; guard++) {
    const h = walk.hop;
    if (!h) {
      const d = s - walk.at;
      if (Math.abs(d) < EPS) break;                                 // resting in a room
      if (Math.abs(d) > 2) { teleport(Math.round(s)); return; }     // a long jump (replay, keyboard)
      const hop = makeHop(walk.at, walk.at + Math.sign(d));
      if (!hopReady(hop)) { waitFor(hop); break; }
      walk.hop = hop;
      hotspotLayer.classList.add("is-moving");
      hint.classList.add("is-gone");
      openProducts(false);
      continue;
    }
    const t = (s - h.a) * Math.sign(h.b - h.a);
    if (t <= EPS || t >= 1 - EPS) {
      const arrived = t >= 1 - EPS;
      // a glide holds its last frame until the room it ends in is on the GPU (normally it already is)
      const endId = route[arrived ? h.b : h.a]?.id;
      if (h.glide && !texNow(endId)) { setHop(h, arrived ? 1 : 0); waitForRoom(endId); break; }
      endHop(h, arrived);
      walk.hop = null;
      walk.at = arrived ? h.b : h.a;
      if (walk.at !== last) settleRoom(route[walk.at].id);
      continue;
    }
    setHop(h, t);
    viewer.busy();
    // the title changes over as you pass through the doorway
    if (!h.finale) {
      const id = route[t > 0.5 ? h.b : h.a].id;
      if (titleEl.dataset.id !== id) { titleEl.dataset.id = id; titleEl.textContent = views[id].title; $("[data-room-meta]").textContent = roomMeta(id); }
    }
    break;
  }
  updateWalkUI();
  if (!walk.hop && !walk.ticking) { syncScroll(); arrived(); }
}

// far jumps cut through a short fade instead of walking past every room
async function teleport(i) {
  walk.teleporting = true;
  const target = Math.min(i, last - 1);
  const id = route[target].id;
  let tex;
  try { tex = await texFor(id); } catch {
    status(`${views[id].title} didn't load. Check the connection.`);
    setTimeout(() => status(null), 2500);
    walk.teleporting = false; return;
  }
  if (walk.hop) { endHop(walk.hop, false); walk.hop = null; }
  const veil = viewer.uniforms.veil;
  await tween(veil, "value", 1, 0.2);
  viewer.commit(tex, false);
  viewer.look(views[id].u, 0.5);
  setFinale(0);
  walk.at = target;
  settleRoom(id);
  await tween(veil, "value", 0, 0.3);
  walk.teleporting = false;
  update();
}

// ---------------------------------------------------------------- finale: rise out to the whole home
const ovImgs = $$("[data-overview]");
function overviewSrc() {
  if (!overview) return;
  const small = Math.min(innerWidth, innerHeight) < 700 && innerWidth < 1100;
  const set = overview[state.mode] || overview.day;
  ovImgs.forEach((img) => { const e = set[img.dataset.overview]; if (e) img.src = small ? e.sm : e.lg; });
}
// where a floor point (Blender x, y) sits on the cropped aerial image, in %
function overviewPoint(x, y) {
  const [W, H] = overview.size, [cx0, cy0, cx1, cy1] = overview.crop;
  const half = overview.cam.pos[2] * Math.tan((overview.cam.hfov * Math.PI) / 360);
  const px = W / 2 + ((x - overview.cam.pos[0]) / (2 * half)) * W;
  const py = H / 2 - ((y - overview.cam.pos[1]) / ((2 * half * H) / W)) * H;
  return [((px - cx0) / (cx1 - cx0)) * 100, ((py - cy0) / (cy1 - cy0)) * 100];
}
if (overview) {
  overviewSrc();
  const p = layout.cameras[route[last - 1].id].pos;
  const [ox, oy] = overviewPoint(p[0], p[1]);
  finaleView.style.setProperty("--origin", `${ox}% ${oy}%`);
  addEventListener("resize", overviewSrc);
}
let finaleT = -1;
function setFinale(t) {
  if (!overview || t === finaleT) return;
  finaleT = t;
  const sm = (e0, e1, x) => { const q = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return q * q * (3 - 2 * q); };
  finaleEl.style.setProperty("--k", sm(0.05, 0.6, t).toFixed(4));
  finaleEl.style.setProperty("--zoom", (1 + 2.2 * Math.pow(1 - sm(0, 1, t), 2)).toFixed(4));
  tourEl.style.setProperty("--ui", (1 - sm(0, 0.35, t)).toFixed(4));
  tourEl.style.setProperty("--card", sm(0.72, 1, t).toFixed(4));
  tourEl.classList.toggle("is-finale", t > 0.02);
  const open = t >= 0.98;
  finaleCard.inert = !open;
  finaleCard.classList.toggle("is-open", open);
  finaleEl.setAttribute("aria-hidden", String(!open));
}

// end card: facts come from the plan and the product list, so they stay true when either changes
{
  const rooms = Object.values(layout.rooms).filter((r) => !r.hidden);
  const area = rooms.reduce((sum, r) => sum + (r.rect[2] - r.rect[0]) * (r.rect[3] - r.rect[1]), 0);
  $("[data-fact-spaces]").textContent = String(Object.keys(layout.cameras).filter((id) => views[id]).length);
  $("[data-fact-area]").textContent = `${Math.round(area)} m²`;
  $("[data-fact-products]").textContent = String(Object.values(products).reduce((n, l) => n + l.length, 0));
}
$("[data-finale-swap]").addEventListener("click", () => setFinish(state.finish === "A" ? "B" : "A"));
$("[data-replay]").addEventListener("click", () => {
  if (walk.teleporting) return;
  setFinale(0);
  scrollToStop(0, false);
});
// all the way back up: the film rewinds to the opening screen, and the tour is set back to the
// living room behind it, ready for the next walk in
$("[data-to-top]").addEventListener("click", () => {
  if (walk.teleporting || !smoother) return;
  tourMode(false);
  window.gsap.to(smoother, {
    scrollTop: 0, duration: reduceMotion ? 0 : 1.8, ease: "power2.inOut",
    onComplete: () => { setFinale(0); scrollToStop(0, false); },
  });
});

function tween(obj, key, to, dur) {
  return new Promise((res) => {
    window.gsap.to(obj, { [key]: to, duration: dur, ease: "power2.out", onUpdate: () => (viewer.dirty = true), onComplete: res });
  });
}

// ---------------------------------------------------------------- finish switch
function setFinish(f, animate = true) {
  state.finish = f;
  document.documentElement.dataset.finish = f;
  $$("[data-finish-btn]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.finishBtn === f)));
  if (typeof placeTrack === "function") placeTrack();
  const target = f === "B" ? 1 : 0;
  if (animate && !reduceMotion) tween(viewer.uniforms.mixAB, "value", target, 0.7);
  else viewer.setFinish(f);
  renderProducts();
  tintBars();
  $("[data-finale-finish]").textContent = finishes[f].name.toLowerCase();
  $("[data-finale-swap]").textContent = `See it in ${finishes[f === "A" ? "B" : "A"].name.toLowerCase()}`;
  if (walk.trigger) prefetchAround(walk.at);      // glides in the chosen finish
}
const finishBox = $(".finish-switch");
let closeTimer = 0;
const finishTrack = $(".finish-track");
// closed, the track slides so the chosen tile's swatch sits in the small window
const placeTrack = () => {
  if (!finishTrack) return;
  const sel = finishTrack.querySelector('[aria-pressed="true"]');
  if (sel) finishTrack.style.setProperty("--closed-x", `${-(sel.offsetLeft - 4)}px`);
};
addEventListener("resize", placeTrack);
const openFinish = (open) => { clearTimeout(closeTimer); placeTrack(); finishBox.classList.toggle("is-open", open); };
finishBox.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") openFinish(true); });
finishBox.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") closeTimer = setTimeout(() => openFinish(false), 180); });
finishBox.addEventListener("focusin", () => openFinish(true));
finishBox.addEventListener("focusout", (e) => { if (!finishBox.contains(e.relatedTarget)) openFinish(false); });
$$("[data-finish-btn]").forEach((b) => b.addEventListener("click", () => {
  if (!finishBox.classList.contains("is-open")) { openFinish(true); return; }   // first tap on touch just opens
  setFinish(b.dataset.finishBtn);
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) closeTimer = setTimeout(() => openFinish(false), 700);
}));
document.addEventListener("pointerdown", (e) => { if (!finishBox.contains(e.target)) openFinish(false); });

// day / night
const modeSwitch = $("[data-mode-switch]");
modeSwitch.disabled = !hasNight;
modeSwitch.title = hasNight ? "Switch between day and night" : "Night view not rendered yet";
let modeBusy = false;
modeSwitch.addEventListener("click", async () => {
  if (modeBusy || busy || walk.hop || walk.teleporting || !hasNight) return;
  modeBusy = true;
  const next = state.mode === "day" ? "night" : "day";
  modeSwitch.setAttribute("aria-checked", String(next === "night"));
  viewer.hurry();
  let tex = null;
  try {
    tex = await asking(texFor(state.cam, next));
  } catch (err) {
    // only a failed download is reported as one
    console.error("night/day view failed to load", err);
    modeSwitch.setAttribute("aria-checked", String(state.mode === "night"));
    status(`The ${next} view didn't load. Check the connection.`);
    setTimeout(() => status(null), 2500);
  }
  if (tex) {
    state.mode = next;
    document.documentElement.dataset.mode = next;
    if (reduceMotion) viewer.commit(tex, false); else await viewer.crossfade(tex, window.gsap, 0.9, false);
    overviewSrc();
    prefetchAround(walk.at);      // the other light's images are freed, this light's neighbours load
  }
  modeBusy = false;
  tintBars();
});

// ---------------------------------------------------------------- products panel
const panel = $("#products");
const toggleProducts = $("[data-toggle-products]");
function renderProducts() {
  const list = $("[data-product-list]");
  list.replaceChildren(...(products[state.cam] || []).map((p) => {
    const li = document.createElement("li");
    const n = document.createElement("span"); n.className = "product-name"; n.textContent = p.name;
    const s = document.createElement("span"); s.className = "product-spec"; s.textContent = p.spec || p[state.finish];
    li.append(n, s);
    return li;
  }));
  $("[data-products-title]").textContent = views[state.cam].title;
  $("[data-products-finish]").textContent = finishes[state.finish].name;
}
function openProducts(open) {
  panel.hidden = !open;
  toggleProducts.setAttribute("aria-expanded", String(open));
}
toggleProducts.addEventListener("click", () => openProducts(panel.hidden));
$("[data-close-products]").addEventListener("click", () => openProducts(false));
$$("[data-skip-intro]").forEach((a) => a.addEventListener("click", (e) => {
  e.preventDefault();
  if (smoother) smoother.scrollTo("#tour", !reduceMotion, "top top");
  else $("#tour").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
}));

// the name in the bar goes back to the top of the page (the hero), from anywhere
$("[data-to-top]").addEventListener("click", (e) => {
  e.preventDefault();
  if (smoother) smoother.scrollTo(0, !reduceMotion);
  else scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
  showRoomInURL(null);
});

// mini plan on phones folds into a button
const planCard = $("[data-plan-card]");
$("[data-toggle-plan]").addEventListener("click", (e) => {
  const open = !planCard.classList.contains("is-open");
  planCard.classList.toggle("is-open", open);
  e.currentTarget.setAttribute("aria-expanded", String(open));
});

// ---------------------------------------------------------------- keyboard (presenting on a TV)
const camIds = Object.keys(layout.cameras);
window.addEventListener("keydown", (e) => {
  if (contact.open || e.target.closest("input, textarea")) return;
  const tour = $("#tour").getBoundingClientRect();
  if (tour.top > innerHeight * 0.5) return;
  const step = 0.02;
  const onControl = e.target.closest("button, a, [role='button']");
  if (stepper.on && (e.key === "PageDown" || (e.key === " " && !e.shiftKey && !onControl))) stepBy(1);
  else if (stepper.on && (e.key === "PageUp" || (e.key === " " && e.shiftKey && !onControl))) stepBy(-1);
  else if (e.key === "ArrowLeft") viewer.nudge(-step);
  else if (e.key === "ArrowRight") viewer.nudge(step);
  else if (e.key === "ArrowUp") viewer.nudge(0, -step);
  else if (e.key === "ArrowDown") viewer.nudge(0, step);
  else if (e.key === "f") setFinish(state.finish === "A" ? "B" : "A");
  else if (e.key === "n") modeSwitch.click();
  else if (e.key === "p") openProducts(panel.hidden);
  else if (/^[1-9]$/.test(e.key) && +e.key <= camIds.length) goTo(camIds[+e.key - 1]);
  else return;
  e.preventDefault();
});

// ---------------------------------------------------------------- intro: plan draws itself, then dives into the living room
// Blender camera-glide frames, scrubbed by scroll (falls back to the plan zoom if they are missing)
async function loadFilm() {
  let meta = null;
  try { const r = await fetch("data/intro.json", { cache: "no-cache" }); if (r.ok) meta = await r.json(); } catch { /* no film */ }
  if (!meta) return null;
  // the 9:16 cut for upright screens, 16:9 otherwise (older films only have one size set)
  const tpl = meta[frameSet(innerWidth, innerHeight).name] || meta.lg;
  const ver = meta.version ? `?v=${meta.version}` : "";
  // Frames are downloaded in the background and kept compressed (about 120 KB each). Only the
  // handful around the playhead are decoded (about 6 MB each on a phone), so the whole film never
  // sits in memory at once: decoding all 144 frames up front needs over 800 MB, more than iOS
  // allows a Safari tab, which is what crashed it.
  const n = meta.count;
  const blobs = new Array(n).fill(null);
  const bms = new Map();          // frame -> ImageBitmap, near the playhead only
  const decoding = new Set();
  // Frames kept ready around the playhead, most of them on the side you are scrolling toward (up
  // or down), decoded several at a time. Only a window ahead used to be kept, so scrolling up, or
  // down quickly, drew the film's first frame instead (measured: up to 128 frames off).
  const AHEAD = lite ? 4 : phone ? 8 : 16, BEHIND = lite ? 2 : phone ? 4 : 6, PARALLEL = lite ? 2 : phone ? 3 : 4;
  let head = 0, dir = 1;
  const lo = () => Math.floor(head) - (dir > 0 ? BEHIND : AHEAD), hi = () => Math.floor(head) + 1 + (dir > 0 ? AHEAD : BEHIND);
  const near = (i) => i === 0 || i === n - 1 || (i >= lo() && i <= hi());
  function decodeAround() {
    for (const [i, bm] of bms) if (!near(i)) { bm.close(); bms.delete(i); }
    const h = Math.floor(head), want = [h, h + 1];
    for (let d = 1; d <= Math.max(AHEAD, BEHIND) + 1; d++) {        // nearest first, the way you are going first
      if (d <= AHEAD + 1) want.push(h + dir * d + (dir > 0 ? 1 : 0));
      if (d <= BEHIND) want.push(h - dir * d + (dir > 0 ? 0 : 1));
    }
    want.push(0, n - 1);
    for (const i of want) {
      if (decoding.size >= PARALLEL) return;
      if (i < 0 || i >= n || !blobs[i] || bms.has(i) || decoding.has(i) || !near(i)) continue;
      decoding.add(i);
      const opts = lite ? { resizeWidth: Math.max(1, Math.round(canvas.width * 0.75)), resizeQuality: "medium" } : undefined;
      (opts ? createImageBitmap(blobs[i], opts) : createImageBitmap(blobs[i])).then((bm) => {
        if (!near(i)) { bm.close(); return; }
        bms.set(i, bm);
        if (Math.abs(i - head) < 2 || i === 0) { last = -1; draw(head); }
      }, () => {}).finally(() => { decoding.delete(i); decodeAround(); });
    }
  }
  const load = async (i) => {
    for (let tries = 0; tries < 4; tries++) {
      try {
        while (asked && !filmFirst) await new Promise((r) => setTimeout(r, 120));   // a room you asked for goes first (in the intro the film does)
        const r = await fetch(tpl.replace("{n}", String(i + 1).padStart(3, "0")) + ver, { priority: i ? "low" : "high", signal: bg.signal });
        blobs[i] = await r.blob();
        decodeAround();
        return;
      } catch (err) {
        if (err?.name !== "AbortError") return;   // missing frame: the nearest decoded one is drawn instead
      }
    }
  };
  // coarse to fine: every 8th frame first, then every 4th, 2nd and the rest, so the whole move
  // is usable within seconds on a slow link and only gets smoother as the rest arrive
  const order = [];
  for (const step of [8, 4, 2, 1]) for (let i = 0; i < n; i += step) if (!order.includes(i)) order.push(i);
  if (!order.includes(n - 1)) order.splice(1, 0, n - 1);
  // four downloads always running (batches of four each waited on their slowest frame)
  const rest = order.filter((i) => i);
  let next = 0;
  const worker = async () => { while (next < rest.length) await load(rest[next++]); };
  (async () => { await load(0); await Promise.all([worker(), worker(), worker(), worker()]); })().finally(filmDone);
  const canvas = $("[data-intro-film]"), ctx = canvas.getContext("2d");
  let last = -1;
  const size = () => {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(canvas.clientWidth * dpr); canvas.height = Math.round(canvas.clientHeight * dpr);
    last = -1; draw(head);
  };
  // f is fractional: between two frames the next one is faded in by the fraction, so the camera
  // moves continuously instead of jumping from picture to picture (as the room glides do)
  const put = (im, alpha) => {
    const cw = canvas.width, ch = canvas.height, s = Math.max(cw / im.width, ch / im.height);
    const w = im.width * s, h = im.height * s;
    ctx.globalAlpha = alpha;
    ctx.drawImage(im, (cw - w) / 2, (ch - h) / 2, w, h);
  };
  function draw(f) {
    f = Math.max(0, Math.min(n - 1, f));
    if (f !== head) dir = f > head ? 1 : -1;
    if (Math.floor(f) !== Math.floor(head)) { head = f; decodeAround(); } else head = f;
    // the exact frame, or while it decodes the nearest one that is ready, on either side (never
    // a fall all the way back to the first frame)
    let k = Math.floor(f);
    if (!bms.has(k)) {
      let best = -1, bd = Infinity;
      for (const i of bms.keys()) { const d = Math.abs(i - f); if (d < bd) { bd = d; best = i; } }
      if (best < 0 || bd > AHEAD + 2) { if (window.__filmStats) window.__filmStats.holds++; return; }   // nothing close is ready: hold the picture on screen
      k = best;
    }
    const im = bms.get(k);
    if (window.__filmStats) { const st = window.__filmStats; st.draws++; const gap = Math.abs(Math.floor(f) - k); st.gaps.push(gap); if (gap > 3) st.far++; }
    if (!im) return;
    const next = k === Math.floor(f) ? bms.get(k + 1) : null;
    const t = next ? Math.round((f - k) * 24) / 24 : 0;   // 24 blend steps per frame
    const key = k + t;
    if (key === last) return;
    last = key;
    put(im, 1);
    if (t > 0) put(next, t);
    ctx.globalAlpha = 1;
  }
  addEventListener("resize", size); size();
  if (params.has("debug")) window.__film = { blobs, bms, decoding };
  return { count: n, draw };
}

async function intro() {
  const { gsap, ScrollTrigger, ScrollSmoother } = window;
  // In-app browsers (LinkedIn, Instagram) can start with a zero or tiny window for a moment.
  // Every scroll position below is measured from it, so wait for a real one (at most 2 s):
  // measured at zero, a fresh load counted as already inside and opened the tour, misplaced.
  for (let i = 0; i < 120 && innerHeight < 200; i++) await new Promise((r) => requestAnimationFrame(r));
  gsap.registerPlugin(ScrollTrigger, ScrollSmoother);
  ScrollTrigger.config({ ignoreMobileResize: true });
  // small toolbar resizes are ignored above; a big change (the in-app browser settling) re-measures
  let laidOutAt = innerHeight;
  addEventListener("resize", () => { if (Math.abs(innerHeight - laidOutAt) > 150) { laidOutAt = innerHeight; ScrollTrigger.refresh(); } });
  ScrollTrigger.addEventListener("refreshInit", holdForRefresh);
  ScrollTrigger.addEventListener("refresh", resettleOnRefresh);
  smoother = ScrollSmoother.create({
    wrapper: "#smooth-wrapper", content: "#smooth-content",
    smooth: reduceMotion ? 0 : 0.7, smoothTouch: reduceMotion ? 0 : 0.1, effects: false,
    // keeps phone toolbars still while scrolling; the 360 view and panels keep their own gestures
    normalizeScroll: { ignore: ".pano, .finish-switch, .products, .finale-card, .plan-mini, .hotspots" },
  });
  ScrollTrigger.create({ trigger: "#intro", start: "top top", end: "bottom bottom", pin: ".intro-stage", pinSpacing: false });
  // the tour wakes (UI + rendering) only when the intro has handed over to it
  ScrollTrigger.create({ trigger: "#intro", start: "top top", end: "bottom bottom",
    onUpdate: (st) => { $("#tour").classList.toggle("is-live", st.progress > 0.9 || stepper.on); viewer.busy(); } });
  // the walkthrough: the tour holds still while scrolling walks the route, one screen per step
  walk.trigger = ScrollTrigger.create({
    trigger: "#tour", start: "top top", end: () => "+=" + Math.round(innerHeight * 1.5 * last),
    pin: true, anticipatePin: 1, invalidateOnRefresh: true,
    // no onUpdate: in the tour the scroll follows the walk, never the other way round
    // (a reload that lands inside the tour is placed by syncTourMode)
  });
  // arriving from the intro (or landing exactly on the first room): stop the scroll there,
  // whatever its momentum, and hand the wheel and swipes to the stepper
  ScrollTrigger.create({
    trigger: "#tour", start: "top top+=2", end: "max",
    onToggle: (st) => {
      if (st.isActive && !stepper.on) {
        const st0 = walk.trigger.start, y = smoother.scrollTop();
        if (walk.at === 0 && !walk.hop && y > st0 + 2) smoother.scrollTo(st0, false);   // momentum from the intro
        tourMode(true);
      } else if (!st.isActive && smoother.scrollTop() < walk.trigger.start - 1) tourMode(false);
    },
  });
  updateWalkUI();
  syncTourMode();
  const steps = $$(".intro-line");
  const svg = introPlan.svg;
  const p = introPlan.camPoint("living");
  const vb = svg.viewBox.baseVal;
  const origin = `${((p.x - vb.x) / vb.width) * 100}% ${((p.y - vb.y) / vb.height) * 100}%`;

  if (reduceMotion) return;   // the hero photo stays; the tour follows it
  const rules = buildRules(svg);   // cloned before the plan's parts are hidden below
  gsap.set([introPlan.labels, introPlan.rooms, introPlan.cams, introPlan.detail], { autoAlpha: 0 });
  gsap.set(introPlan.wallPaths, { strokeDasharray: 1, strokeDashoffset: 1 });
  gsap.set(steps, { autoAlpha: 0, y: 24 });

  // "One set of rules": from 1.5 the plan turns to paper, tilts and splits into its four layers,
  // each rule lit in turn, then stacks back into the flat plan; everything after moves by R
  const R = 2.4, RULE0 = 2.0, RULE_LEN = 0.45;
  const tl = gsap.timeline({
    defaults: { ease: "none" },
    scrollTrigger: { trigger: "#intro", start: "top top", end: "bottom bottom", scrub: 0.25 },
    onUpdate: () => {
      const t = tl.time();
      // the paper look (dark bar) belongs to the intro only, whatever the timeline reads in the tour
      document.documentElement.classList.toggle("on-paper", !stepper.on && t > 1.65 && t < 3.75);
      rules.show(Math.max(0, Math.min(3, Math.floor((t - RULE0) / RULE_LEN))));
    },
  });
  // the hero photo (the finished room) lifts away to the bare plan, which draws itself as you scroll
  tl.to(".intro-hero-copy", { autoAlpha: 0, y: -32, duration: 0.3 }, 0.05)
    .to(".intro-hero", { autoAlpha: 0, scale: 1.04, duration: 0.45 }, 0.15)
    .to(introPlan.wallPaths, { strokeDashoffset: 0, duration: 0.7, stagger: { amount: 0.35 } }, 0.2)
    .to(introPlan.detail, { autoAlpha: 1, duration: 0.3 }, 1.1)
    .to(introPlan.rooms, { autoAlpha: 1, duration: 0.4 }, 1.1)
    .to(introPlan.labels, { autoAlpha: 1, duration: 0.3 }, 1.3)
    .to(steps[0], { autoAlpha: 1, y: 0, duration: 0.3 }, 1.5)
    // to paper: the flat plan hands over to its layers, which tilt and part
    .to(".intro-stage", { backgroundColor: "#e7e1d6", duration: 0.3 }, 1.5)
    .to(svg, { autoAlpha: 0, duration: 0.2 }, 1.55)
    .to(rules.stack, { autoAlpha: 1, duration: 0.2 }, 1.55)
    .to(rules.stack, { "--tilt": 1, "--gap": 1, duration: 0.45, ease: "power1.inOut" }, 1.6)
    .to(".rules-word", { autoAlpha: 1, duration: 0.2 }, 1.85)
    // back together and back to the dark plan
    .to(".rules-word", { autoAlpha: 0, duration: 0.15 }, 3.45)
    .to(rules.stack, { "--tilt": 0, "--gap": 0, duration: 0.4, ease: "power1.inOut" }, 3.4)
    .to(rules.stack, { autoAlpha: 0, duration: 0.2 }, 3.75)
    .to(svg, { autoAlpha: 1, duration: 0.2 }, 3.75)
    .to(".intro-stage", { backgroundColor: "#22252a", duration: 0.3 }, 3.65)
    .to(introPlan.cams, { autoAlpha: 1, duration: 0.3 }, 2.2 + R)
    .to(steps[0], { autoAlpha: 0, y: -24, duration: 0.3 }, 2.6 + R);

  const film = await filmLoad;
  if (film) {
    // the drawn plan becomes the rendered home, then the camera glides down into the hall
    const play = { f: 0 };
    tl.to(["[data-intro-film]", ".intro-scrim"], { autoAlpha: 1, duration: 0.4 }, 2.7 + R)
      .to(".intro-plan", { autoAlpha: 0, duration: 0.4 }, 2.7 + R)
      .to(steps[1], { autoAlpha: 1, y: 0, duration: 0.3 }, 2.9 + R)
      .to(play, { f: film.count - 1, duration: 2.4, ease: "none", onUpdate: () => { film.draw(play.f); alignStart(); } }, 3.1 + R)
      .to([steps[1], ".intro-scrim"], { autoAlpha: 0, duration: 0.3 }, 4.7 + R)
      // no fade out: the film holds its last frame (the living room's opening view, which the
      // 360 underneath is aligned to) until the tour is fully in place, then the 360 takes over
      // in one frame (html.in-tour), so the hand-off is one continuous picture
      .to({}, { duration: 0.5 }, 5.5 + R);
  } else {
    tl.to(steps[1], { autoAlpha: 1, y: 0, duration: 0.3 }, 2.8 + R)
      .to(introPlan.labels, { autoAlpha: 0, duration: 0.3 }, 3.0 + R)
      .to(svg, { scale: 5, transformOrigin: origin, duration: 1.2, ease: "power2.in" }, 3.1 + R)
      .to(".intro-stage", { autoAlpha: 0, duration: 0.35 }, 3.95 + R);
  }
  ScrollTrigger.refresh();
  syncTourMode();
  openFromLink();
}
// The plan split into the four finish layers ("One set of rules"), bottom to top: each a copy of
// the drawn plan showing one part, stacked in 3D. --tilt and --gap (0..1) are scrubbed by the intro.
function buildRules(svg) {
  const stack = document.createElement("div");
  stack.className = "rules-stack";
  stack.setAttribute("aria-hidden", "true");
  ["floor", "walls", "doors", "ceiling"].forEach((kind, i) => {
    const c = svg.cloneNode(true);
    c.removeAttribute("role"); c.removeAttribute("aria-label");
    c.classList.add("rules-layer", `rules-layer--${kind}`);
    c.style.setProperty("--i", i);
    if (kind === "floor") {   // herringbone-ish oak boards
      c.insertAdjacentHTML("afterbegin", `<defs><pattern id="rules-oak" width="36" height="36" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="36" height="36" fill="#c9a57a"/><rect width="18" height="36" fill="#b8915f"/><rect y="17" width="36" height="2" fill="#a7814f"/></pattern></defs>`);
    }
    stack.append(c);
  });
  svg.after(stack);
  const layers = [...stack.children], items = $$("[data-rules-list] li"), words = $$("[data-rules-word] span");
  let on = -1;
  return {
    stack,
    show(k) {
      if (k === on) return;
      on = k;
      for (const list of [layers, items, words]) list.forEach((el, i) => el.classList.toggle("is-on", i === k));
    },
  };
}
// The film ends on exactly the living room's opening view (same spot, direction, tilt and field
// of view). While it plays, the 360 waiting underneath is put back on that view, however it was
// left last time, so the hand-off from film to 360 shows one continuous picture, never a fade
// between two different ones.
function alignStart() {
  if (stepper.on || walk.hop || walk.ticking || busy || state.cam !== "living" || walk.at !== 0) return;
  if (Math.abs(viewer.u - views.living.u) < 1e-4 && Math.abs(viewer.v - 0.5) < 1e-4 && viewer.fov === 60 && viewer.zoom === 1) return;
  viewer.zoom = 1; viewer.zoomTo(60);
  viewer.look(views.living.u, 0.5);
}
// a shared link to a room (#walk-in-wardrobe) skips the film and opens the tour there
function openFromLink() {
  const i = stopFromHash(), st = walk.trigger;
  if (i < 0 || !st || !smoother) return;
  smoother.scrollTo(st.start + ((st.end - st.start) * i) / last, false);
  tourMode(true);
  scrollToStop(i, false);
}
// a reload that lands inside the tour settles on the nearest room
function syncTourMode() {
  const st = walk.trigger;
  // a fresh load at the top is never inside the tour, whatever the measurements say
  if (!st || smoother.scrollTop() < 1 || smoother.scrollTop() < st.start - 1) return;
  tourMode(true);
  scrollToStop(Math.round(st.progress * last), false);
}

// ---------------------------------------------------------------- start
setFinish(state.finish, false);
// the film is needed before the first room is: its download starts now
const filmLoad = reduceMotion ? Promise.resolve(null) : loadFilm().then((f) => { if (!f) filmDone(); return f; }, () => (filmDone(), null));
setTimeout(filmDone, 45000);   // never hold the rest back for good (a very slow link)
await goTo("living");
window.gsap ? intro() : window.addEventListener("load", intro);
if (!lite) setTimeout(warmEverything, 2500);   // after the first room and the film's first frames are in
document.documentElement.classList.add("is-ready");
// after a crash: say what happened and offer the full version back
if (lite && crashedLast && !params.has("lite")) {
  const note = document.createElement("div");
  note.className = "lite-note"; note.setAttribute("role", "status");
  note.innerHTML = `<span>The last visit ran out of memory, so this one opened in light mode.</span>
    <button type="button" class="text-button" data-full>Full quality</button>
    <button type="button" class="icon-button" data-close aria-label="Dismiss"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg></button>`;
  document.body.appendChild(note);
  note.querySelector("[data-full]").addEventListener("click", () => {
    markClosed();
    // the crash note is cleared, so this reload opens in full quality; if it crashes again,
    // the next visit is back in light mode
    const u = new URL(location.href); u.searchParams.delete("lite");
    location.replace(u);
  });
  note.querySelector("[data-close]").addEventListener("click", () => note.remove());
  setTimeout(() => note.classList.add("is-on"), 400);
}
if (new URLSearchParams(location.search).has("debug")) window.__tour = { viewer, goTo, state, walk, cache, scrollToStop, update, stepBy, stepper, warm, warmQueue };
