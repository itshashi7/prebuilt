# Visit: scroll walk performance and dressing room (2026-12-17 16:15)

Scope: the scroll walkthrough (living → stairs → whole home) at phone (390×844 @3x) and
in-app pane sizes; the finale top view.

## Score: 8.7 / 10 (was 7.4 for this scope before the fix)

| Area | Before | After |
|---|---|---|
| Frame pacing during a walk (6× CPU slowdown, phone size) | median 36 ms, worst 133 ms, long tasks 81/64/62 ms | median 24 ms, worst 55 ms, one 51 ms task |
| Frame pacing, full speed (Chrome, 165 Hz) | median 6.1 ms, worst 54 ms | median 6.1 ms, worst 12 ms, no long tasks |
| In-app pane (capped at ~33 fps even when idle) | 1 s freeze, 456 ms long task | steady at the pane's own rate, no long tasks |
| Finale top view | black strip (sealed, unlit dressing room) | furnished walk-in wardrobe |

## What was wrong
1. **Room images decoded on the main thread mid-walk.** Each room carries two 4096 px JPEGs
   (one per finish). TextureLoader decoded them synchronously on upload: four decodes of
   ~400 ms (6× slowdown) inside one walk, as the neighbouring rooms were prefetched.
2. **GPU uploads of those images ran whenever they arrived**, including mid-walk.

## What changed
- `viewer.js`: images are fetched and decoded with `createImageBitmap` (worker threads),
  flipped while decoding; uploads go through a queue, one per frame, held while anything
  moves (`busy()`), released at rest or at once when a walk waits for a room (`hurry()`).
- `main.js`: walk, intro scroll and 360 drag mark the viewer busy; waiting for a room and
  the first room of the page hurry the queue.
- Dressing room built as a walk-in wardrobe; top views and the opening film re-rendered.

## Not checked
- Real iPhone Safari. WebKit's `createImageBitmap(blob)` decode path and canvas upload
  cost differ from Chrome; needs a test on the phone at the LAN address.
- Night and white-oak walks (not rendered yet; they use the fallback fade).

## Remaining notes
- ScrollSmoother `smooth: 1.1` on desktop makes the walk trail the wheel by about a second
  by design. If "laggy" means that delay rather than stutter, lower it (0.6–0.8).
- Bedroom wardrobe bulkhead still reads as a thick dark wall from above (minor).
