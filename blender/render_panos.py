"""Render 360 panoramas (or a top-down plan check) from apartment.blend.

blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/render_panos.py -- \
    --finish A --cams living,dining --width 1024 --samples 32 --out renders/test
    (--plan renders a top-down check of the whole flat instead of panoramas)
"""
import bpy, sys, os, math, argparse, time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--finish", default="A", choices=["A", "B"])
ap.add_argument("--cams", default="all")
ap.add_argument("--width", type=int, default=2048)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--out", default="renders/test")
ap.add_argument("--plan", action="store_true")
ap.add_argument("--overview", action="store_true", help="aerial finale view of the whole flat")
ap.add_argument("--exposure", type=float, default=None)
ap.add_argument("--world", type=float, default=None)
ap.add_argument("--texlimit", default="OFF")
ap.add_argument("--tile", type=int, default=2048)
ap.add_argument("--night", action="store_true")
ap.add_argument("--fmt", default="JPEG", choices=["JPEG", "PNG"])
ap.add_argument("--bands", type=int, default=1, help="render each panorama in N overlapping horizontal bands, so the denoiser fits when memory is short; tools/stitch_bands.py joins them")
a = ap.parse_args(argv)

scene = bpy.context.scene
root = os.path.dirname(os.path.dirname(bpy.data.filepath))
out_dir = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
os.makedirs(out_dir, exist_ok=True)

# --- GPU (CUDA; OptiX needs a newer driver on this machine)
prefs = bpy.context.preferences.addons["cycles"].preferences
for dev_type in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev_type; prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == dev_type]
        if gpus:
            for d in prefs.devices: d.use = d.type == dev_type
            scene.cycles.device = "GPU"; print("DEVICE", dev_type, [d.name for d in gpus]); break
    except Exception as ex:
        print("device", dev_type, "failed", ex)

# --- finish swap: every *_A material <-> *_B, plus per-option objects
other = "B" if a.finish == "A" else "A"
swapped = 0
for ob in bpy.data.objects:
    for s in ob.material_slots:
        m = s.material
        if m and m.name.endswith("_" + other):
            tgt = bpy.data.materials.get(m.name[:-1] + a.finish)
            if tgt: s.material = tgt; swapped += 1
    if ob.get("only") in ("A", "B"):
        show = ob["only"] == a.finish
        ob.hide_render = not show; ob.hide_viewport = not show
print("FINISH", a.finish, "slots swapped", swapped)

scene.cycles.samples = a.samples
suffix = ""
if a.night:
    # dusk outside (HDRI dimmed and pushed blue), every interior light up
    suffix = "_night"
    wn = scene.world.node_tree; bg = wn.nodes["Background"]
    src = bg.inputs["Color"].links[0].from_socket
    tint = wn.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0; tint.inputs[7].default_value = (0.22, 0.32, 0.75, 1)
    wn.links.new(src, tint.inputs[6]); wn.links.new(tint.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
    for m in bpy.data.materials:
        if m.name in ("LED", "LED_SOFT"):
            for n in m.node_tree.nodes:
                if n.type == "EMISSION": n.inputs["Strength"].default_value *= 1.6
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            d = ob.data
            if d.type == "AREA" and d.cycles.is_portal: continue
            d.energy *= {"SPOT": 1.7, "POINT": 2.2, "AREA": 1.6}.get(d.type, 1.5)
    scene.view_settings.exposure = 0.75
    try:   # like a camera white-balanced for warm interior light, so 3000 K reads warm, not amber
        scene.view_settings.use_white_balance = True
        scene.view_settings.white_balance_temperature = 4100
    except Exception as ex:
        print("white balance unavailable", ex)
# 4 GB card: cap texture size and tile size so the scene stays in VRAM
scene.render.use_persistent_data = True
scene.cycles.texture_limit_render = a.texlimit
scene.cycles.tile_size = a.tile
if a.world is not None:
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = a.world
if a.exposure is not None:
    scene.view_settings.exposure = a.exposure
scene.render.image_settings.file_format = a.fmt
if a.fmt == "JPEG": scene.render.image_settings.quality = 90

OVERLAP = 128                                   # pixels shared by neighbouring bands, blended by the stitcher
def shoot(path):
    """Render the still to path (no extension); with --bands, as overlapping horizontal bands."""
    if a.bands <= 1:
        scene.render.filepath = path; bpy.ops.render.render(write_still=True); return
    Hpx = scene.render.resolution_y; step = Hpx // a.bands
    scene.render.use_border = True; scene.render.use_crop_to_border = True
    if scene.render.image_settings.file_format != "PNG":
        scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"
    for i in range(a.bands):                    # band 0 is the top of the image
        top = 0 if i == 0 else i * step - OVERLAP // 2
        bot = Hpx if i == a.bands - 1 else (i + 1) * step + OVERLAP // 2
        scene.render.border_min_x, scene.render.border_max_x = 0.0, 1.0
        scene.render.border_min_y, scene.render.border_max_y = 1 - bot / Hpx, 1 - top / Hpx
        scene.render.filepath = f"{path}.band{i}of{a.bands}_{top}"
        bpy.ops.render.render(write_still=True)

if a.overview:
    # walkthrough finale: the same aerial camera the intro film opens with, but with the rooms
    # lit as they really are (ceilings stay in place for light and shadow, the camera sees through them)
    for ob in bpy.data.objects:
        if ob.name.startswith(("ceiling_", "droppanel_", "landing_", "cove_", "dl_", "dpend_led", "hb_led", "foyer_ring", "foyer_cable", "k_hood_stack")):
            ob.visible_camera = False
    # backdrop comes from the page (transparent film); a shade high above, unseen by the camera,
    # keeps the sky off the wall tops so they read as dark plan outlines, not glowing rims
    scene.render.film_transparent = True
    bpy.ops.mesh.primitive_plane_add(size=80, location=(7.0, 5.0, 6.6))
    shade = bpy.context.active_object; shade.name = "overview_shade"; shade.visible_camera = False
    sm = bpy.data.materials.new("overview_shade"); sm.use_nodes = True
    sm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    sm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    shade.data.materials.append(sm)
    cd = bpy.data.cameras.new("overview"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0
    cd.lens = 18.0 / math.tan(math.radians(52) / 2)           # render_intro.py HFOV_START
    co = bpy.data.objects.new("overview", cd); scene.collection.objects.link(co)
    co.location = (7.0, 5.0, 25.0); co.rotation_euler = (0, 0, 0)   # straight down, north up
    scene.camera = co
    scene.render.resolution_x = a.width; scene.render.resolution_y = a.width * 9 // 16
    if a.exposure is None:
        scene.view_settings.exposure += 0.9
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGBA"
    t = time.time(); shoot(os.path.join(out_dir, f"overview_{a.finish}{suffix}")); print("RENDERED overview", a.finish, suffix, round(time.time() - t, 1), "s")
    sys.exit(0)

if a.plan:
    # top-down orthographic check with ceilings, drop panels and the landing hidden
    for ob in bpy.data.objects:
        if ob.name.startswith(("ceiling_", "droppanel_", "cove_", "landing_", "dl_", "foyer_ring", "foyer_cable")) or "pendant" in ob.name or ob.name.startswith(("dpend", "k_hood_stack")):
            ob.hide_render = True
    for ob in bpy.data.objects:
        if ob.name.startswith("wall_"):
            pass
    cd = bpy.data.cameras.new("plan"); cd.type = "ORTHO"; cd.ortho_scale = 15.0
    co = bpy.data.objects.new("plan", cd); scene.collection.objects.link(co)
    co.location = (7.0, 5.0, 30.0); co.rotation_euler = (0, 0, 0)
    scene.camera = co
    scene.render.resolution_x = a.width; scene.render.resolution_y = int(a.width * 10.6 / 15.0)
    # cut-away: hide everything above 2.9 m that would cover the rooms
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 2.0
    sun = bpy.data.lights.new("plan_sun", "SUN"); sun.energy = 3.0
    so = bpy.data.objects.new("plan_sun", sun); so.rotation_euler = (math.radians(20), math.radians(10), 0)
    scene.collection.objects.link(so)
    scene.render.filepath = os.path.join(out_dir, f"plan_{a.finish}")
    t = time.time(); bpy.ops.render.render(write_still=True); print("RENDERED plan", round(time.time() - t, 1), "s")
    sys.exit(0)

cams = [o for o in bpy.data.objects if o.type == "CAMERA" and o.name.startswith("cam_")]
if a.cams != "all":
    want = {f"cam_{c}" for c in a.cams.split(",")}
    cams = [c for c in cams if c.name in want]
scene.render.resolution_x = a.width; scene.render.resolution_y = a.width // 2
# standing points come from layout.json (the .blend may hold older ones)
import json
_L = json.load(open(os.path.join(root, "blender", "layout.json")))
for cam in cams:
    p = _L["cameras"].get(cam.name[4:], {}).get("pos")
    if p: cam.location = p
for cam in cams:
    scene.camera = cam
    name = cam.name[4:]
    t = time.time(); shoot(os.path.join(out_dir, f"{name}_{a.finish}{suffix}"))
    print("RENDERED", name, a.finish, round(time.time() - t, 1), "s")
