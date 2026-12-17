# Chart

Stack: Static HTML, CSS and ES modules, with no build step. three.js 360 viewer, GSAP 3 with ScrollTrigger and ScrollSmoother, and local fonts and assets. Renders come from Blender 5.3 Cycles.
Platforms: Web. Phone first (iPhone Safari, Android Chrome), then laptop and TV, with keyboard keys for presenting.
Visits: on

## Top tasks
1. Walk the finished apartment room by room, starting from the intro on the home page. Scroll or swipe for the next room, drag to look around, or hold the room dots and slide to pick a room.
2. Switch finishes (walnut and brass, or white oak and matte black) and day or night in any room. Check "In this room" for the sample specification.
3. Reach the end card and the About card, which says what the concept is and who built it.

## Users and context
LinkedIn viewers and demo audiences, mostly on a phone, often seeing it once and briefly. The owner also presents it on a laptop or TV.

## Brand
- Name: "Prebuilt, A concept". A fictional concept brand, credited to Hashim Khan N (LinkedIn only).
- Color: graphite #22252a with plaster #ece9e4 text and mist #a3a7ab secondary text. The accent follows the finish on show: brass #c9a46a for A, oak #d8c6a5 for B (css/site.css :root).
- Type: Switzer 300–600 for everything. Light 300 for display headings and room titles.
- Keep: the iOS translucent material on labels, pills, sheets and the finish switch; the iOS sheet curve (--ios-ease); white page-dot room list; rendered imagery as the hero.
- Style: none (custom; iOS-style materials by owner's choice).

## Accepted
- glass-everywhere: frosted iOS materials are the look the owner asked for ("iOS translucent theme for labels and menu"), and they are used consistently. Owner, 2026-12-16.
- status-dot (.hotspot-dot): the white dots in the 360 view are the doorway buttons, not decoration next to labels. Owner, 2026-12-16.
- status-dot (.walk-dot): the page-dot room list the owner asked for. The dots grow and shrink with position, and a hold-and-slide picker sits on top. Owner, 2026-12-17.
- Sample products: product names are illustrative and labelled "Sample specification". They are not invented claims. 2026-12-17.
- animate-layout (.tour-bottom .finish-switch width, .hotspot-label max-width): one small, clipped panel. Its width is the owner-approved iOS-style opening, and the label slide is mouse and keyboard only. Cleanup on 2026-12-17 removed the superseded rules.
- Room dots block pinch zoom when a pinch starts on them (touch-action: none). Hold-and-slide needs this. The area is small, and zoom works everywhere else. 2026-12-17.

## Links
- Each stop has a hash link (#living … #walk-in-wardrobe … #whole-home). It uses replaceState, so Back leaves the page in one press. A shared link opens the tour on that stop.

## Off limits
- Self-promotion: no "hire me" pitch, services line, quote request, phone number or email. The owner's employer can see their profile. Credit stays name plus LinkedIn only.
- Tool credit: no AI tool credits anywhere on the site, in its metadata or in commits.
- Contact details: never invent a person, phone number or email.
