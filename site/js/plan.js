// Floor plan drawn from layout.json (the same file Blender builds from).
const NS = "http://www.w3.org/2000/svg";
const S = 100; // px per metre in the viewBox

function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

export function createPlan(host, layout, { mini = false, onSelect } = {}) {
  const [, , W, H] = layout.footprint;
  const X = (x) => x * S;
  const Y = (y) => (H - y) * S;
  const pad = 40;
  const svg = el("svg", {
    viewBox: `${-pad} ${-pad} ${W * S + pad * 2} ${H * S + pad * 2}`,
    class: mini ? "plan plan--mini" : "plan plan--large",
    role: "img",
    "aria-label": "Floor plan of the apartment",
  }, host);

  const gRooms = el("g", { class: "plan-rooms" }, svg);
  const gWalls = el("g", { class: "plan-walls" }, svg);
  const gDetail = el("g", { class: "plan-detail" }, svg);
  const gLabels = el("g", { class: "plan-labels" }, svg);
  const gCams = el("g", { class: "plan-cams" }, svg);

  // rooms
  for (const [id, r] of Object.entries(layout.rooms)) {
    if (r.hidden) continue;
    const [x0, y0, x1, y1] = r.rect;
    el("rect", { x: X(x0), y: Y(y1), width: (x1 - x0) * S, height: (y1 - y0) * S, class: "plan-room", "data-room": id }, gRooms);
    if (!mini) {
      const area = Math.round((x1 - x0) * (y1 - y0));
      const cx = X((x0 + x1) / 2), label = r.label.replace(" (living + dining)", "");
      const t = el("text", { x: cx, y: Y((y0 + y1) / 2) - 8, class: "plan-label" }, gLabels);
      const words = label.split(" ");
      if (x1 - x0 < 2 && words.length > 1) {   // a narrow room: one word per line, set a little smaller
        t.classList.add("plan-label--narrow");
        t.setAttribute("y", Y((y0 + y1) / 2) - 8 - 15 * (words.length - 1));
        words.forEach((w, i) => { const s = el("tspan", { x: cx, dy: i ? 30 : 0 }, t); s.textContent = w; });
      } else t.textContent = label;
      const a = el("text", { x: cx, y: Y((y0 + y1) / 2) + 26 + (x1 - x0 < 2 ? 15 * (words.length - 1) : 0), class: "plan-area" }, gLabels);
      a.textContent = `${area} m²`;
    }
  }

  // walls, with gaps at openings
  const wallPaths = [];
  for (const w of layout.walls) {
    const [ax, ay] = w.a, [bx, by] = w.b;
    const len = Math.hypot(bx - ax, by - ay);
    const ux = (bx - ax) / len, uy = (by - ay) / len;
    const P = (s) => [ax + ux * s, ay + uy * s];
    // ground-floor openings only (sill below 1 m counts as a gap in plan)
    const ops = (w.openings || []).filter((o) => o.sill < 2.5).sort((p, q) => p.at - q.at);
    let cur = 0;
    const segs = [];
    for (const o of ops) {
      if (o.type === "window" && o.sill > 0.9) continue; // high windows read as wall + thin glazing
      segs.push([cur, Math.max(cur, o.at)]);
      cur = Math.max(cur, o.at + o.w);
    }
    segs.push([cur, len]);
    for (const [s0, s1] of segs) {
      if (s1 - s0 < 0.01) continue;
      const [x0, y0] = P(s0), [x1, y1] = P(s1);
      const p = el("line", { x1: X(x0), y1: Y(y0), x2: X(x1), y2: Y(y1), "stroke-width": w.t * S, class: "plan-wall", pathLength: 1 }, gWalls);
      wallPaths.push(p);
    }
    for (const o of w.openings || []) {
      const [x0, y0] = P(Math.max(0, o.at)), [x1, y1] = P(Math.min(len, o.at + o.w));
      if (o.type === "window") {
        el("line", { x1: X(x0), y1: Y(y0), x2: X(x1), y2: Y(y1), class: "plan-glass", pathLength: 1 }, gDetail);
      } else if (o.type === "door_open" || o.type === "door_closed") {
        if (o.sill > 0.5) continue;
        // quarter-circle swing from the hinge side
        const hingeA = (o.hinge || "a") === "a";
        const [hx, hy] = hingeA ? [x0, y0] : [x1, y1];
        const [ex, ey] = hingeA ? [x1, y1] : [x0, y0];
        const nx = -uy, ny = ux;
        const sw = o.swing === -1 ? -1 : 1;
        const side = o.type === "door_closed" ? 1 : sw;
        const tipx = hx + nx * o.w * side, tipy = hy + ny * o.w * side;
        el("line", { x1: X(hx), y1: Y(hy), x2: X(tipx), y2: Y(tipy), class: "plan-door", pathLength: 1 }, gDetail);
        const sweep = 0; // drawn small; direction only matters visually
        el("path", { d: `M ${X(tipx)} ${Y(tipy)} A ${o.w * S} ${o.w * S} 0 0 ${sweep} ${X(ex)} ${Y(ey)}`, class: "plan-swing", pathLength: 1 }, gDetail);
      } else if (o.type === "open" && o.head < 3.1 && w.h > 3.1) {
        el("line", { x1: X(x0), y1: Y(y0), x2: X(x1), y2: Y(y1), class: "plan-overhead", pathLength: 1 }, gDetail);
      }
    }
  }

  // stair treads
  const st = layout.stair;
  const n = st.risers - 1, run = (st.x_bottom - st.x_top) / n;
  for (let i = 0; i <= n; i++) {
    const x = st.x_bottom - run * i;
    el("line", { x1: X(x), y1: Y(st.y[0]), x2: X(x), y2: Y(st.y[1]), class: "plan-tread", pathLength: 1 }, gDetail);
  }
  el("line", { x1: X(st.x_bottom), y1: Y(st.y[0]), x2: X(st.x_top), y2: Y(st.y[0]), class: "plan-tread", pathLength: 1 }, gDetail);
  if (st.lower) {          // short lower flight facing into the foyer + quarter landing
    const lo = st.lower, nl = lo.risers - 1, gl = (lo.y[1] - lo.y[0]) / nl;
    for (let k = 0; k <= nl; k++) {
      const y = lo.y[0] + gl * k;
      el("line", { x1: X(lo.x[0]), y1: Y(y), x2: X(lo.x[1]), y2: Y(y), class: "plan-tread", pathLength: 1 }, gDetail);
    }
    el("line", { x1: X(lo.x[0]), y1: Y(lo.y[0]), x2: X(lo.x[0]), y2: Y(lo.y[1]), class: "plan-tread", pathLength: 1 }, gDetail);
    const [qx0, qy0, qx1, qy1] = st.quarter;
    el("rect", { x: X(qx0), y: Y(qy1), width: (qx1 - qx0) * S, height: (qy1 - qy0) * S, class: "plan-landing" }, gDetail);
  }
  const [lx0, ly0, lx1, ly1] = st.landing;
  el("rect", { x: X(lx0), y: Y(ly1), width: (lx1 - lx0) * S, height: (ly1 - ly0) * S, class: "plan-landing" }, gDetail);

  // camera points
  const cams = {};
  for (const [id, c] of Object.entries(layout.cameras)) {
    const g = el("g", { class: "plan-cam", "data-cam": id, transform: `translate(${X(c.pos[0])} ${Y(c.pos[1])})` }, gCams);
    const cone = el("path", { d: "M0 0 L-58 -150 A 160 160 0 0 1 58 -150 Z", class: "plan-cone" }, g);
    el("circle", { r: mini ? 26 : 16, class: "plan-cam-hit" }, g);
    el("circle", { r: mini ? 13 : 9, class: "plan-cam-dot" }, g);
    if (onSelect) {
      g.setAttribute("tabindex", "0");
      g.setAttribute("role", "button");
      g.setAttribute("aria-label", `Go to ${c.label}`);
      g.addEventListener("click", () => onSelect(id));
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(id); } });
    }
    cams[id] = { g, cone };
  }
  if (onSelect) {
    for (const r of gRooms.querySelectorAll(".plan-room")) {
      r.addEventListener("click", () => {
        const id = Object.keys(layout.cameras).find((k) => layout.cameras[k].room === r.dataset.room);
        if (id) onSelect(id);
      });
    }
  }

  let active = null;
  return {
    svg, wallPaths,
    detail: gDetail, labels: gLabels, cams: gCams, rooms: gRooms,
    camPoint(id) { const c = layout.cameras[id]; return { x: X(c.pos[0]), y: Y(c.pos[1]) }; },
    setActive(id) {
      active = id;
      for (const [k, c] of Object.entries(cams)) c.g.classList.toggle("is-active", k === id);
      const room = layout.cameras[id].room;
      for (const r of gRooms.querySelectorAll(".plan-room")) r.classList.toggle("is-active", r.dataset.room === room);
    },
    // u: 0..1 across the panorama, 0.5 = north
    setHeading(u) {
      if (!active) return;
      const deg = (u - 0.5) * 360;
      cams[active].cone.setAttribute("transform", `rotate(${deg})`);
    },
  };
}
