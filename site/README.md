# Interior walkthrough — presenter notes

Open `index.html` through a local server (the 360 viewer loads images, so `file://` will not work):

    python -m http.server 5173 --directory site

then visit http://localhost:5173. Everything (fonts, three.js, GSAP, images) is local, so it works offline in a meeting.

## Presenting
- Scroll the intro, or use **Skip to the walkthrough**.
- Drag (or swipe) to look around; pinch (or Ctrl + scroll) to zoom.
- Scroll up on a laptop, or swipe down with two fingers on a phone, to go back to the overview.
- Tap the dots at doorways to walk between rooms (hover shows the room name), or tap a dot on the plan.
- The sun/moon switch changes between day and night views; the swatch at bottom right opens on hover to change finish.
- **Keyboard (TV / clicker):** arrows look around, `1`–`6` jump to a room, `f` switches finish, `n` switches day/night, `p` opens the product list.

## Intro film
The scroll intro plays a Blender camera glide (`assets/intro/lg` for laptops/TVs, `assets/intro/sm` for phones). A stand-alone video of it is in `renders/intro.mp4` for slides or WhatsApp.
To re-render after changing the apartment: `blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/render_intro.py -- --frames 72 --width 1280 --samples 24 --out renders/intro`, then `python tools/sync_site.py`.

## Editing
- The concept name, the credit on the About card (name, LinkedIn), product lists and each room's opening view: `js/config.js`.
- Rooms, doors, cameras and hotspot positions come from `data/layout.json`, copied from `blender/layout.json` by `python tools/sync_site.py`.
- New renders: put `<room>_<A|B>.jpg` in `renders/pano/`, then run `python tools/sync_site.py`. It writes the 4096 and 2048 versions and the manifest.
