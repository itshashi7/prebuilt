Dr. Unslopovich's diagnosis
Verdict: The walk-in earns its place and the concept framing is honest; the one thing letting it down is a pale header that disappears into the bright final frames of the intro film.
Stack: Static HTML, CSS and ES modules; three.js 360 viewer, GSAP ScrollTrigger and ScrollSmoother; Blender Cycles renders. Web, phone first, plus laptop and TV.
Reviewed: The opening screen, the tour (bedroom → walk-in wardrobe → bathroom → stair → whole home), the products sheet, the end card and the About card. Running site in Chrome at 375×812, 768×1024, 1280×800 and 1920×1080, with the DOM probe at 375 and the detector on site/ (8 files).
Score: 21/24 Discharged  Task path 4 · Truth 4 · Native fit 3 · States 3 · Access 3 · Specificity 4
Performance: Not profiled this visit. The last profile (2026-12-17 17:45) measured a 12 ms median frame and a worst of 42 ms at 4× CPU slowdown at phone size; the walk-in adds one 360 and 118 glide frames of the same size and kind.

Noticeable
- css/site.css:52 The header ("Prebuilt", "A concept", "About") has no backing of its own. On the last frames of the intro film it sits on the pale ceiling: "A concept" in mist #a3a7ab measures about 1.3:1 at 375 wide, and the white text is weak too. It is the first thing a LinkedIn visitor reads. -> Give the brand bar a soft top scrim (a graphite gradient that fades out by about 80 px) or the same text-shadow the room list already uses, and lift "A concept" to plaster at around 70% opacity.

Minor
- js/main.js (route and goTo): A room is not in the URL. Back does not step back through rooms, and a link cannot open straight on, say, the walk-in. That matters for a post where someone wants to share one room. -> Write #room to the URL on arrival with replaceState, and read it at load to start there.
- css/site.css:508–580: The finish picker carries three stacked generations of styles. The detector flags 7 size animations, and most of them belong to superseded blocks. -> Delete the two superseded blocks and keep the "definitive" one.
- css/site.css (walk-rail, pointer: coarse): `touch-action: none` on the room dots, needed for hold-and-slide, also blocks pinch zoom when a pinch starts on the dots. The area is small and zoom still works everywhere else. -> Accepted trade-off; record it in the chart if you agree.

Waived
- glass-everywhere, status-dot (.hotspot-dot, .walk-dot): accepted in the chart, 2026-12-16/17.

Worth keeping
- The walk-in is a real stop, not a fade: a rendered glide through the doorway, its own 360, six sample products, a doorway button back to the bedroom, and a label that fits the narrow room on the plan.
- The end-card facts come from the data (7 spaces, 140 m², 45 sample products), so they changed by themselves when the room was added.
- The About card is honest: a concept note, "fictional" stated plainly, credit by name and LinkedIn only, nothing for hire, no AI credit.
- The hold-and-slide room picker is native in spirit (iOS page dots), and a quick tap still goes straight to a room.
- Real <button>, <a> and <dialog> throughout. Focus ring in the accent (1.6px brass). No page overflow at any width. No controls without names and no targets under 24 px (probe).

Not checked
- Performance on this visit (see above), and on a real phone.
- A real iPhone: the hold-and-slide picker and the walk-in glide on device.
- 200% zoom, reduced-motion emulation, and a screen reader pass.
- Glides in white oak and at night: not rendered, so those versions fade between rooms by design.
- Probe contrast "fails" on the faded tour controls at the end card were checked: they are hidden controls at opacity 0 (--ui), not visible text.

---

## After treatment (2026-12-17 23:21): all three findings fixed

Score: 23/24 Discharged  Task path 4 · Truth 4 · Native fit 4 · States 3 · Access 4 · Specificity 4
- Native fit 3 -> 4
- Access 3 -> 4

**What changed**
- **Header** (css/site.css, .brandbar):
  - A soft graphite shade now sits under the bar. It fades out about 44 px below.
  - The text has a light shadow.
  - "A concept" is now plaster at 74% instead of mist.
  - Checked on the brightest intro frame at 375 wide: all three labels read clearly. On the graphite intro the shade is invisible.
- **Room links** (js/main.js: slugOf, showRoomInURL, stopFromHash, openFromLink):
  - Each stop writes a readable hash when you arrive: #living, #dining, #kitchen, #master-bedroom, #walk-in-wardrobe, #master-bathroom, #entrance-and-stair, #whole-home.
  - It uses replaceState, so Back still leaves in one press.
  - Leaving the tour clears the hash.
  - Opening a link skips the film and starts on that stop.
  - Checked: walking updates the hash; #walk-in-wardrobe opens the walk-in; #whole-home opens the end card; stepping back out of the living room clears the hash.
- **Finish picker styles** (css/site.css): removed the two superseded generations and kept a short tile-layout block.
  - Two values the old phone rules were still winning with (12 px gap, 0.84rem name) were moved into the current rules.
  - Measured before and after, closed and open, at 1280 and 375: every tile, swatch, ball and name has the same position and size.
- **Detector:** 7 hits -> 2. Both are accepted in the chart.

**Rewritten:** none. No copy changed.

**Still not checked**
- A real iPhone.
- Performance this visit.
- 200% zoom, reduced motion, and a screen reader pass.
