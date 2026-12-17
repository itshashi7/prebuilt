# Interior Walkthrough Demo — Plan

> **Status:** Planning. Nothing gets built until the owner says **"start"**.

## Context
A demo interior walkthrough website for a friend who does interior work. He'll present it to
builders and construction teams in meetings to show the interior packages he supplies.
It's a demo only: free stock and brand models for now, with his real products added later.

## The plan
1. **Starter code** (index.html, app.js, config.js, README.md): a scroll intro, a clickable
   floor plan and a Three.js 360° viewer with hotspots. Read it first, then reuse it rather than rewrite it.
   - ⚠️ *As of 2026-12-16 this folder is empty. The starter files must be added before step 5.*
2. **Blender apartment** (Python script, run headless in Blender 5.3): main hall (living + dining), kitchen,
   master bedroom, bathroom, staircase area. The script models the walls, floors, stairs, railings and
   cabinets. Furniture and fittings are imported from downloaded models.
3. **360° renders**: a photoreal Cycles equirectangular image of each room, in two finish options:
   - **Option A**: walnut + brass
   - **Option B**: white oak + matte black
4. **Intro video**: floor plan, then a camera glide into the hall.
5. **Website changes**:
   - A finish switcher (Option A / B) replaces day/night
   - A "Products in this room" panel
   - A contact card replaces the WhatsApp button
   - Hotspots placed at the real doorways
   - Smooth on phones, premium on a laptop or TV
6. **Verify**: check everything with screenshots before calling it done.

## Design brief — Modern & Contemporary (warm minimal)
The whole flat follows one set of rules, so every room reads as the same house.

| Element | Rule (all rooms) |
|---|---|
| Walls | Warm-white matte plaster (#E9E5DE). One feature wall per room: fluted wood behind the TV, an upholstered and wood headboard wall, full-height tiles in the bathroom, stone and wood in the kitchen |
| Ceilings | 3.0 m, flat white. A floating drop panel with a 3000 K LED cove around the edge, plus recessed downlights. The staircase area is double height (6.4 m) |
| Floors | Herringbone parquet in the hall and bedroom. Terrazzo in the foyer, kitchen and bathroom |
| Joinery | Flat slab and fluted panels, handleless or slim pulls, 60 mm shadow-gap skirting in the wall colour |
| Doors | Flush, full height (2.4 m), slim lever in the finish metal |
| Metal | Slim 20 mm profiles. Brushed brass (A) or matte black (B) |
| Light | 3000 K everywhere: cove, downlights, pendants, mirror backlight |
| Stair | Floating cantilevered wood treads, frameless glass balustrade, slim metal handrail |

**What the two options change** (everything else stays the same):

| | Option A — Warm | Option B — Nordic contemporary |
|---|---|---|
| Wood | Walnut | White oak |
| Metal | Brushed brass | Matte black |
| Lacquer (kitchen and wardrobe) | Greige | Soft white |
| Sofa fabric | Cream bouclé | Light-grey linen |
| Accent textiles | Caramel / terracotta | Charcoal / stone |
| Accent chair | Mid-century lounge chair | Black leather and oak armchair |

**Downloaded pieces I dropped because they look too traditional** (they stay on disk):
- Tufted dining chair: replaced by a script-built plain upholstered chair
- Ornate brass vase: replaced by a script-built cylinder vase in the finish metal
- Both white moulded picture frames: replaced by script-built thin-frame abstract art
- Rustic wooden bowl: replaced by a script-built ceramic bowl
- The terracotta plant pots are recoloured to matte stone ceramic.

**Shared layout:** `blender/layout.json` holds the room sizes, openings, stair and 360 camera points. The Blender build, the website floor plan and the doorway hotspots all read from it.

## 3D model checklist

### How the models were chosen (2026-12-16)
- **Downloads come only from Poly Haven.** Every model and texture is **CC0**, so it's free for commercial use
  with no credit needed. No account is required, so I can fetch the files myself.
  Format: `.blend` at 2k, saved to `assets/polyhaven/<id>/`.
- **No brand (Jaquar / Kohler) files are used:**
  - I couldn't find any public Jaquar 3D files on 3D Warehouse, BIMobject or Jaquar's own site.
  - Kohler's free models are on 3D Warehouse as SketchUp `.skp` files, or as Revit/BIM files. Both need a login, and Blender 5.3 can't import either format (it has no SKP importer, and Collada was removed).
  - The friend doesn't necessarily supply these brands, and showing another company's branded products in his sales demo could mislead clients.
  - So taps, showers, the WC and the basin are **script-built generic fittings** in brass (A) and matte black (B). His real product models will replace them later.
- **Many items moved to Script-built.** Poly Haven's sofas, beds, tables and TVs are vintage or ornate
  (Chesterfield sofas, Gothic beds, CRT TVs), which looks wrong in a premium modern flat. A downloaded model
  usually has one baked-in material, so its walnut can't be swapped for oak. Scripted pieces use the
  finish materials directly, so the A/B switch works everywhere. These rows are marked **Script-built (moved)**.
- **Status values:** `Script-built` · `Script-built (moved)` · `Chosen — I fetch` · `Downloaded` · `Imported`.
- **Downloaded 2026-12-16:** all 32 assets, checked against Poly Haven's MD5 checksums. 872 MB on disk: the `.blend` packages include every texture map, so they are bigger than the 265 MB estimate.

### Structure (all rooms)
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| All | Walls, ceilings, false-ceiling cove + LED strip | both | — | — | — | Script-built |
| All | Floors (tile / wood plank layouts) | both | — | — | — | Script-built |
| All | Skirting, door frames, window frames + glass | both | — | — | — | Script-built |
| All | Interior doors (flush panel + handle) | both | — | — | — | Script-built |
| All | Curtain / sheer panels | both | — | — | — | Script-built |

### Hall (living)
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Hall | 3-seater sofa (bouclé A / linen B) | both | — | — | — | Script-built (moved) |
| Hall | Accent armchair — mid-century lounge (walnut + leather) | A | https://polyhaven.com/a/mid_century_lounge_chair | `assets/polyhaven/mid_century_lounge_chair/mid_century_lounge_chair_2k.blend` | CC0 | Downloaded |
| Hall | Accent armchair — black leather + light wood | B | https://polyhaven.com/a/modern_arm_chair_01 | `assets/polyhaven/modern_arm_chair_01/modern_arm_chair_01_2k.blend` | CC0 | Downloaded |
| Hall | Coffee table | both | — | — | — | Script-built (moved) |
| Hall | Side table | both | — | — | — | Script-built (moved) |
| Hall | TV unit / media console | both | — | — | — | Script-built |
| Hall | Wall panelling behind TV | both | — | — | — | Script-built |
| Hall | Flat-screen TV | both | — | — | — | Script-built (moved) |
| Hall | Area rug | both | — | — | — | Script-built (moved) |
| Hall | Cushions (retextured to match each finish) | both | https://polyhaven.com/a/throw_pillows_01 | `assets/polyhaven/throw_pillows_01/throw_pillows_01_2k.blend` | CC0 | Downloaded |

### Dining
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Dining | Dining table (6-seater) | both | — | — | — | Script-built (moved) |
| Dining | Dining chairs (×6, plain upholstered, script-built — Poly Haven chair is tufted) | both | https://polyhaven.com/a/dining_chair_02 | `assets/polyhaven/dining_chair_02/dining_chair_02_2k.blend` | CC0 | Downloaded |
| Dining | Crockery unit / sideboard | both | — | — | — | Script-built |
| Dining | Centrepiece bowl | both | https://polyhaven.com/a/wooden_bowl_01 | `assets/polyhaven/wooden_bowl_01/wooden_bowl_01_2k.blend` | CC0 | Downloaded — not used (rustic; script-built ceramic bowl instead) |
| Dining | Fruit for bowl (apples) | both | https://polyhaven.com/a/food_apple_01 | `assets/polyhaven/food_apple_01/food_apple_01_2k.blend` | CC0 | Downloaded |

### Kitchen
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Kitchen | Base + wall cabinets, tall unit | both | — | — | — | Script-built |
| Kitchen | Countertop + backsplash | both | — | — | — | Script-built |
| Kitchen | Cabinet handles (brass A / black B) | both | — | — | — | Script-built |
| Kitchen | Undermount sink | both | — | — | — | Script-built (moved) |
| Kitchen | Sink mixer, brushed brass (generic) | A | — | — | — | Script-built (moved) |
| Kitchen | Sink mixer, matte black (generic) | B | — | — | — | Script-built (moved) |
| Kitchen | Glass hob | both | — | — | — | Script-built (moved) |
| Kitchen | Slim chimney / hood | both | — | — | — | Script-built (moved) |
| Kitchen | Built-in oven + microwave | both | — | — | — | Script-built (moved) |
| Kitchen | Refrigerator (panel-ready, in tall unit) | both | — | — | — | Script-built (moved) |
| Kitchen | Bar stools | both | — | — | — | Script-built (moved) |
| Kitchen | Prop: cutting board | both | https://polyhaven.com/a/wooden_cutting_board | `assets/polyhaven/wooden_cutting_board/wooden_cutting_board_2k.blend` | CC0 | Downloaded |
| Kitchen | Prop: lemons | both | https://polyhaven.com/a/lemon | `assets/polyhaven/lemon/lemon_2k.blend` | CC0 | Downloaded |

### Master bedroom
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Bedroom | King bed, platform + upholstered headboard | both | — | — | — | Script-built (moved) |
| Bedroom | Bedding (duvet, pillows; cloth-simulated) | both | — | — | — | Script-built (moved) |
| Bedroom | Bedside tables (×2) | both | — | — | — | Script-built (moved) |
| Bedroom | Wardrobe (sliding/hinged) | both | — | — | — | Script-built |
| Bedroom | Headboard wall panelling | both | — | — | — | Script-built |
| Bedroom | Dresser / study desk | both | — | — | — | Script-built (moved) |
| Bedroom | Desk chair (reuses script-built dining chair) | both | https://polyhaven.com/a/dining_chair_02 | `assets/polyhaven/dining_chair_02/dining_chair_02_2k.blend` | CC0 | Downloaded |
| Bedroom | Lounge chair (reuses hall armchair A / B) | both | https://polyhaven.com/a/mid_century_lounge_chair · https://polyhaven.com/a/modern_arm_chair_01 | `assets/polyhaven/mid_century_lounge_chair/mid_century_lounge_chair_2k.blend` · `assets/polyhaven/modern_arm_chair_01/modern_arm_chair_01_2k.blend` | CC0 | Downloaded |
| Bedroom | Rug | both | — | — | — | Script-built (moved) |

### Bathroom
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Bathroom | Wall-hung WC + flush plate (generic) | both | — | — | — | Script-built (moved) |
| Bathroom | Counter-top wash basin (generic) | both | — | — | — | Script-built (moved) |
| Bathroom | Vanity cabinet + counter | both | — | — | — | Script-built |
| Bathroom | Basin mixer, brushed brass (generic) | A | — | — | — | Script-built (moved) |
| Bathroom | Basin mixer, matte black (generic) | B | — | — | — | Script-built (moved) |
| Bathroom | Rain shower + arm, brushed brass | A | — | — | — | Script-built (moved) |
| Bathroom | Rain shower + arm, matte black | B | — | — | — | Script-built (moved) |
| Bathroom | Shower diverter / valve plate | both | — | — | — | Script-built (moved) |
| Bathroom | Health faucet | both | — | — | — | Script-built (moved) |
| Bathroom | Glass shower partition | both | — | — | — | Script-built |
| Bathroom | Mirror (LED-backlit) | both | — | — | — | Script-built |
| Bathroom | Towel rail, robe hook, roll holder | both | — | — | — | Script-built (moved) |
| Bathroom | Floor drain / shower channel | both | — | — | — | Script-built |

### Staircase area
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Staircase | Stair structure, treads, risers | both | — | — | — | Script-built |
| Staircase | Railing (glass panels + handrail) | both | — | — | — | Script-built |
| Staircase | Under-stair storage / niche | both | — | — | — | Script-built |
| Staircase | Large indoor plant (money tree) | both | https://polyhaven.com/a/pachira_aquatica_01 | `assets/polyhaven/pachira_aquatica_01/pachira_aquatica_01_2k.blend` | CC0 | Downloaded |
| Staircase | Large framed print | both | https://polyhaven.com/a/hanging_picture_frame_02 | `assets/polyhaven/hanging_picture_frame_02/hanging_picture_frame_02_2k.blend` | CC0 | Downloaded — not used (classic frame; script-built art instead) |

### Decor and lighting (shared across rooms)
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| Decor | Dining pendants, brass dome | A | — | — | — | Script-built (moved) |
| Decor | Dining pendants, matte-black dome | B | — | — | — | Script-built (moved) |
| Decor | Hall statement light (linear / ring LED) | both | — | — | — | Script-built (moved) |
| Decor | Kitchen counter + bedroom pendants (white globe) | both | https://polyhaven.com/a/modern_ceiling_lamp_01 | `assets/polyhaven/modern_ceiling_lamp_01/modern_ceiling_lamp_01_2k.blend` | CC0 | Downloaded |
| Decor | Recessed downlights / spotlights | both | — | — | — | Script-built |
| Decor | Floor lamp | both | — | — | — | Script-built (moved) |
| Decor | Table / bedside lamps | both | — | — | — | Script-built (moved) |
| Decor | Bathroom mirror light | both | — | — | — | Script-built (moved) |
| Decor | Plant, small tree in pot | both | https://polyhaven.com/a/potted_plant_01 | `assets/polyhaven/potted_plant_01/potted_plant_01_2k.blend` | CC0 | Downloaded |
| Decor | Plant, large-leaf in pot | both | https://polyhaven.com/a/potted_plant_02 | `assets/polyhaven/potted_plant_02/potted_plant_02_2k.blend` | CC0 | Downloaded |
| Decor | Plant, succulent in white pot | both | https://polyhaven.com/a/potted_plant_04 | `assets/polyhaven/potted_plant_04/potted_plant_04_2k.blend` | CC0 | Downloaded |
| Decor | Plant, calathea | both | https://polyhaven.com/a/calathea_orbifolia_01 | `assets/polyhaven/calathea_orbifolia_01/calathea_orbifolia_01_2k.blend` | CC0 | Downloaded |
| Decor | Vase, white ceramic (round) | both | https://polyhaven.com/a/ceramic_vase_01 | `assets/polyhaven/ceramic_vase_01/ceramic_vase_01_2k.blend` | CC0 | Downloaded |
| Decor | Vase, white ceramic (tall square) | both | https://polyhaven.com/a/ceramic_vase_03 | `assets/polyhaven/ceramic_vase_03/ceramic_vase_03_2k.blend` | CC0 | Downloaded |
| Decor | Vase, brass | A | https://polyhaven.com/a/brass_vase_01 | `assets/polyhaven/brass_vase_01/brass_vase_01_2k.blend` | CC0 | Downloaded — not used (too ornate; script-built vase instead) |
| Decor | Book set (shelves, coffee table) | both | https://polyhaven.com/a/decorative_book_set_01 | `assets/polyhaven/decorative_book_set_01/decorative_book_set_01_2k.blend` | CC0 | Downloaded |
| Decor | Standing photo frame | both | https://polyhaven.com/a/standing_picture_frame_02 | `assets/polyhaven/standing_picture_frame_02/standing_picture_frame_02_2k.blend` | CC0 | Downloaded — not used (classic frame; script-built art instead) |
| Decor | Wall clock (minimal) | both | https://polyhaven.com/a/wall_clock | `assets/polyhaven/wall_clock/wall_clock_2k.blend` | CC0 | Downloaded |
| Decor | Switch plates / sockets | both | — | — | — | Script-built |

### Textures, materials and HDRI
| Room | Item | Needed for | Source link | Downloaded file path | Licence | Status |
|---|---|---|---|---|---|---|
| All | Walnut veneer (joinery, panelling, tables) | A | https://polyhaven.com/a/american_walnut_veneer | `assets/polyhaven/american_walnut_veneer/american_walnut_veneer_2k.blend` | CC0 | Downloaded |
| All | White oak veneer (joinery, panelling, tables) | B | https://polyhaven.com/a/white_oak_veneer | `assets/polyhaven/white_oak_veneer/white_oak_veneer_2k.blend` | CC0 | Downloaded |
| Hall, bedroom | Herringbone parquet floor | both | https://polyhaven.com/a/herringbone_parquet | `assets/polyhaven/herringbone_parquet/herringbone_parquet_2k.blend` | CC0 | Downloaded |
| Kitchen, bathroom | Marble (countertop, vanity top) | both | https://polyhaven.com/a/marble_01 | `assets/polyhaven/marble_01/marble_01_2k.blend` | CC0 | Downloaded |
| Kitchen, bathroom | Terrazzo floor tiles | both | https://polyhaven.com/a/terrazzo_tiles | `assets/polyhaven/terrazzo_tiles/terrazzo_tiles_2k.blend` | CC0 | Downloaded |
| Bathroom | Long white wall tiles | both | https://polyhaven.com/a/long_white_tiles | `assets/polyhaven/long_white_tiles/long_white_tiles_2k.blend` | CC0 | Downloaded |
| All | Wall plaster | both | https://polyhaven.com/a/plastered_wall_04 | `assets/polyhaven/plastered_wall_04/plastered_wall_04_2k.blend` | CC0 | Downloaded |
| Hall | Sofa fabric, bouclé | A | https://polyhaven.com/a/wool_boucle | `assets/polyhaven/wool_boucle/wool_boucle_2k.blend` | CC0 | Downloaded |
| Hall, bedroom | Sofa / headboard fabric, linen | B | https://polyhaven.com/a/rough_linen | `assets/polyhaven/rough_linen/rough_linen_2k.blend` | CC0 | Downloaded |
| Hall, bedroom | Rug wool | both | https://polyhaven.com/a/caban | `assets/polyhaven/caban/caban_2k.blend` | CC0 | Downloaded |
| All | Brushed brass / matte black metal | A / B | — | — | — | Script-built (procedural shader) |
| Environment | HDRI window view (city balcony, soft daylight) | both | https://polyhaven.com/a/hotel_rooftop_balcony | `assets/polyhaven/hotel_rooftop_balcony/hotel_rooftop_balcony_4k.hdr` | CC0 | Downloaded |

**Count:** 21 models + 10 textures + 1 HDRI to fetch from Poly Haven (872 MB on disk, all CC0, no login), all downloaded.
Script-built: 22 original rows + 34 moved rows + procedural brass/black metal.
**Nothing for you to download by hand.**

## Website — what a visitor sees
1. **Open the link** (phone, laptop or TV). A short scroll-driven intro moves from the floor plan into the hall.
2. **Floor plan:** tap a room to enter its 360° view. Each room is one fixed standing point: drag or swipe to look around. It is not a free walk.
3. **Doorway hotspots** sit at the real doorways and jump to the next room. Positions come from `blender/layout.json` → `links`.
4. **Option A / Option B toggle:** switches the whole house between walnut + brass and white oak + matte black, keeping the same view direction.
5. **"Products in this room" panel:** generic sample names for now (e.g. "Wall-mounted basin mixer, brushed brass"), replaced by his real products later. No Jaquar or Kohler labels on generic fittings.
6. **Contact card** at the end: name, phone, email, logo.

**Skills per phase:**
- Overall look: frontend-design
- Intro: gsap-scrolltrigger
- 360 viewer: threejs-textures, threejs-interaction, threejs-performance
- Phones: mobile-native
- Final review: unslop-anything and impeccable

Not used: bunshin (spawns many paid agents) and superdesign (cloud account).

**Hotspot maths (verified with a marker render):** panorama centre = north (+Y). For a camera at C and a doorway point P:
- yaw = atan2(Px−Cx, Py−Cy)
- u = 0.5 + yaw/360
- v = 0.5 − pitch/180, with pitch = atan2(Pz−Cz, horizontal distance)

**Delivery:** 4096×2048 JPEG panoramas (the phone GPU texture limit is 4096), with a 2048 version for slow connections. three.js and the fonts are hosted locally so the site works offline in meetings.

## Progress
- **2026-12-16 — Blender apartment built** (`blender/build_apartment.py` → `blender/apartment.blend`, 535 objects). All six rooms are modelled to the design brief, Options A/B swap via `*_A` / `*_B` material pairs, and test renders were checked for both options.
  - Render command: `blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/render_panos.py -- --finish A --width 4096 --samples 64 --out renders/pano`
  - GPU: CUDA on the RTX 3050 Ti. OptiX needs a newer NVIDIA driver.
- **2026-12-17 — Website built from scratch** in `site/` (the starter code was never found). It has:
  - the scroll intro: the plan draws from layout.json and zooms into the hall
  - the 360 viewer with an A/B crossfade
  - doorway hotspots, verified against the marker render in three.js
  - the mini plan with a view cone, the products panel, the contact card and keyboard controls
  - loading and error states, and a skip link
  - Skills used: frontend-design, gsap-scrolltrigger, threejs-textures, mobile-native, unslop-anything (review recorded in `site/.unslop-anything/visits/`).
- **GPU:** Blender 5.3 needs NVIDIA driver 580 or newer. On 2026-12-17 the Studio driver was updated from 546.30 to 621.47, and Cycles now renders on the RTX 3050 Ti through OptiX. A 4K panorama at 48 samples takes about 100 s, against 8–10 minutes on the CPU.
- **2026-12-17 — Final panoramas done.** There are 12 at 4096×2048 (6 rooms × A/B), 48 samples, denoised, in `renders/pano/`. They are synced to `site/assets/pano/` as 4k and 2k JPEGs (11 MB total), checked in the browser: 4k loads on desktop, no console errors, and room-to-room navigation works.
- **2026-12-17 — Intro animation done** (`blender/render_intro.py`): 72 frames, 1280×720, Option A.
  - The camera starts top-down on the cut-away plan and glides into the hall. Ceilings are hidden from above and real from below.
  - It ends on the exact view, position and field of view where the 360 tour opens, so the site hands off without a cut.
  - On the site, scroll scrubs the frames: the drawn plan → rendered top view → glide → live tour.
  - `renders/intro.mp4` (4.5 s, 2 MB) is for slides and messages.
- **2026-12-17 — Walk-in wardrobe opened up.** A 0.78 m doorway (`open_dressing`) in the bedroom's north wall replaces the old built-in wardrobe, and the dressing room is now a tour stop: bedroom → walk-in wardrobe → bathroom.
  - It has its own camera, 360s, products, a plan label and glides in and out.
  - The garments are shaped (shoulders, hangers, soft folds), and the wardrobe downlights are 4000 K so clothes keep their true colour.
  - **Low-memory renders:** with about 2 GB of RAM free, the denoiser runs out of memory on a full 4096×2048 frame, and the image comes out almost black. Render 4K 360s with `--tile 4096 --bands 4` (top views with `--bands 3`), then join the bands with `python tools/stitch_bands.py renders/pano`. 2K frames and 1600² glide frames render fine whole.
- **Next:**
  - real contact details in `site/js/config.js`
  - test on a real phone
