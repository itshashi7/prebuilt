// Loading orb: the thinking-orbs engine (vendor/thinking-orbs, MIT) on a plain canvas, no framework.
// Same draw loop as the package's React component: one shared clock, light dots on the dark UI,
// paused while hidden, a still frame for reduced motion.
import { MODE_DRAWS, resolvePreset } from "../vendor/thinking-orbs/engine.es.js";

const reduce = matchMedia("(prefers-reduced-motion: reduce)");

export function mountOrb(canvas, { state = "breathing", size = 20, speed = 1 } = {}) {
  const dpr = Math.min(2, devicePixelRatio || 1);
  canvas.width = Math.round(size * dpr); canvas.height = Math.round(size * dpr);
  canvas.style.width = canvas.style.height = `${size}px`;
  const ctx = canvas.getContext("2d");
  const { mode, speed: base, opts } = resolvePreset(state, size);
  const draw = MODE_DRAWS[mode];
  const frame = (t) => { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, size, size); draw(ctx, size, t, true, opts); };
  let raf = 0, on = false;
  const loop = () => { frame((performance.now() / 1000) * base * speed); if (on) raf = requestAnimationFrame(loop); };
  const api = {
    start() { if (reduce.matches) { frame(0.6); return; } if (!on) { on = true; raf = requestAnimationFrame(loop); } },
    stop() { on = false; cancelAnimationFrame(raf); },
  };
  frame(0.6);
  return api;
}
