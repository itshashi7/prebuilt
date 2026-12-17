"""Intro animation: the flat seen from above like its floor plan, then a camera glide down into the hall.
The last frame matches the website's first 360 view (living, same yaw and field of view), so the hand-off is seamless.

blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/render_intro.py -- \
    --frames 72 --size 1600 --samples 32 --out renders/intro [--preview]

Square master frames (like render_glide.py); tools/sync_site.py cuts the 16:9 and 9:16 sets.
"""
import bpy, sys, os, math, json, argparse, time
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=int, default=72)
ap.add_argument("--size", type=int, default=1600)
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--out", default="renders/intro")
ap.add_argument("--preview", action="store_true", help="render only a few frames to check the path")
ap.add_argument("--only", default="", help="comma-separated frame numbers to (re)render")
a = ap.parse_args(argv)

scene = bpy.context.scene
root = os.path.dirname(os.path.dirname(bpy.data.filepath))
L = json.load(open(os.path.join(root, "blender", "layout.json")))
out_dir = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
os.makedirs(out_dir, exist_ok=True)

# ---------------------------------------------------------------- GPU
prefs = bpy.context.preferences.addons["cycles"].preferences
for dev_type in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev_type; prefs.get_devices()
        if any(d.type == dev_type for d in prefs.devices):
            for d in prefs.devices: d.use = d.type == dev_type
            scene.cycles.device = "GPU"; print("DEVICE", dev_type); break
    except Exception:
        pass

# ---------------------------------------------------------------- shot design
N = a.frames
start_view_u = 0.1528                    # site/js/config.js views.living.u: over the sofa to the TV wall
yaw = (start_view_u - 0.5) * 2 * math.pi  # east of north
cam_end = Vector(L["cameras"]["living"]["pos"])
look_end = cam_end + Vector((math.sin(yaw), math.cos(yaw), 0)) * 5.0
VFOV_END = math.radians(60)               # three.js camera fov in the viewer (landscape)
HFOV_END = 2 * math.atan(math.tan(VFOV_END / 2) * 16 / 9)
HFOV_START = math.radians(52)

# the last stretch comes down over the kitchen wall moving the way the opening view looks (south-west)
P0, C1, C2, P3 = Vector((7.0, 5.0, 25.0)), Vector((7.2, 6.4, 13.0)), Vector((5.7, 6.05, 3.6)), cam_end
T0, T1, T3 = Vector((7.0, 5.0, 0.0)), Vector((5.0, 3.8, 0.0)), look_end
END_HEADING = yaw

def bez3(p0, p1, p2, p3, t):
    u = 1 - t
    return p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3

def bez2(p0, p1, p2, t):
    u = 1 - t
    return p0 * u * u + p1 * 2 * u * t + p2 * t * t

def smoother(t):
    return t * t * t * (t * (t * 6 - 15) + 10)

def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)

def cam_matrix(pos, target, up):
    f = (target - pos).normalized()
    r = f.cross(up)
    if r.length < 1e-6:
        r = f.cross(Vector((0, 1, 0)))
    r.normalize()
    u = r.cross(f).normalized()
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = pos
    return m

cd = bpy.data.cameras.new("intro_cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0; cd.clip_start = 0.05
cam = bpy.data.objects.new("intro_cam", cd); scene.collection.objects.link(cam)
cam.rotation_mode = "QUATERNION"
scene.camera = cam
scene.frame_start, scene.frame_end = 1, N

# ---------------------------------------------------------------- ceilings: invisible from above, real from below
# camera sees a ceiling face only if it faces down and is not seen from behind;
# light/shadow rays see it with weight K, keyed from 0 (open sky, plan look) to 1 (real room)
m = bpy.data.materials["CEILING"]; nt = m.node_tree
out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
surf = out.inputs["Surface"].links[0].from_socket
geo = nt.nodes.new("ShaderNodeNewGeometry"); lp = nt.nodes.new("ShaderNodeLightPath")
sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Normal"], sep.inputs[0])
down = nt.nodes.new("ShaderNodeMath"); down.operation = "LESS_THAN"; down.inputs[1].default_value = 0.5
nt.links.new(sep.outputs["Z"], down.inputs[0])
front = nt.nodes.new("ShaderNodeMath"); front.operation = "SUBTRACT"; front.inputs[0].default_value = 1.0
nt.links.new(geo.outputs["Backfacing"], front.inputs[1])
camvis = nt.nodes.new("ShaderNodeMath"); camvis.operation = "MULTIPLY"
nt.links.new(down.outputs[0], camvis.inputs[0]); nt.links.new(front.outputs[0], camvis.inputs[1])
K = nt.nodes.new("ShaderNodeValue"); K.name = "INTRO_K"; K.outputs[0].default_value = 0.0
sel = nt.nodes.new("ShaderNodeMix"); sel.data_type = "FLOAT"
nt.links.new(lp.outputs["Is Camera Ray"], sel.inputs["Factor"])
nt.links.new(K.outputs[0], sel.inputs[2]); nt.links.new(camvis.outputs[0], sel.inputs[3])
tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(sel.outputs[0], mx.inputs["Fac"]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(surf, mx.inputs[2])
nt.links.new(mx.outputs[0], out.inputs["Surface"])

# the camera sees the site's graphite backdrop instead of the sky image's ground; lighting still comes from the sky
wn = scene.world.node_tree
bg = wn.nodes["Background"]; wout = next(n for n in wn.nodes if n.type == "OUTPUT_WORLD")
flat = wn.nodes.new("ShaderNodeBackground"); flat.inputs["Color"].default_value = (0.0159, 0.0185, 0.0232, 1)  # #22252a
wlp = wn.nodes.new("ShaderNodeLightPath"); wmx = wn.nodes.new("ShaderNodeMixShader")
wn.links.new(wlp.outputs["Is Camera Ray"], wmx.inputs["Fac"])
wn.links.new(bg.outputs[0], wmx.inputs[1]); wn.links.new(flat.outputs[0], wmx.inputs[2])
wn.links.new(wmx.outputs[0], wout.inputs["Surface"])

# floating LED strips and downlight discs would read as glowing outlines from above: show them once inside
led_objs = [o for o in bpy.data.objects if o.name.startswith(("cove_", "dl_", "dpend_led", "hb_led", "foyer_ring_led"))]

# ---------------------------------------------------------------- keyframes, one per frame
for i in range(N):
    fr = i + 1
    s = i / (N - 1)
    e = smoother(s)
    pos = bez3(P0, C1, C2, P3, e)
    if 2.78 < pos.z < 3.10:      # never stop inside the floating ceiling panel or the gap above it
        pos.z = 2.78
    tgt = bez2(T0, T1, T3, smoothstep(0.0, 1.0, e))
    # the plan turns under the camera from north-up to the way the room view faces, then the horizon levels
    th = END_HEADING * smoothstep(0.05, 0.75, e)
    up = Vector((math.sin(th), math.cos(th), 0)).lerp(Vector((0, 0, 1)), smoothstep(0.3, 0.85, e)).normalized()
    cam.matrix_world = cam_matrix(pos, tgt, up)
    cam.keyframe_insert("location", frame=fr); cam.keyframe_insert("rotation_quaternion", frame=fr)
    hfov = HFOV_START + (HFOV_END - HFOV_START) * smoothstep(0.35, 1.0, e)
    cd.lens = 18.0 / math.tan(hfov / 2)          # 36 mm sensor, horizontal fit
    cd.keyframe_insert("lens", frame=fr)
    K.outputs[0].default_value = smoothstep(3.9, 3.05, pos.z) if pos.z > 3.05 else 1.0
    K.outputs[0].keyframe_insert("default_value", frame=fr)
    inside = pos.z < 3.0
    for o in led_objs:
        o.visible_camera = inside
        o.keyframe_insert("visible_camera", frame=fr)
    k = K.outputs[0].default_value
    scene.view_settings.exposure = -0.15 + (1.2 + 0.15) * k   # brighten exactly as the ceilings close off the sky
    scene.view_settings.keyframe_insert("exposure", frame=fr)

# constant steps for the on/off visibility keys
for o in led_objs:
    if o.animation_data and o.animation_data.action:
        for fc in getattr(o.animation_data.action, "fcurves", []):
            for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"

scene.render.resolution_x = scene.render.resolution_y = a.size
scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = 0.01
try:
    scene.cycles.denoising_prefilter = "ACCURATE"; scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
except Exception as ex:
    print("denoise opts", ex)
scene.cycles.samples = a.samples
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = "JPEG"; scene.render.image_settings.quality = 93
scene.render.fps = 24

frames = [int(x) for x in a.only.split(',')] if a.only else ([1, N // 4, N // 2, (3 * N) // 4, N - 6, N] if a.preview else range(1, N + 1))
t0 = time.time()
for fr in frames:
    scene.frame_set(fr)
    scene.render.filepath = os.path.join(out_dir, f"frame_{fr:03d}")
    bpy.ops.render.render(write_still=True)
    print("FRAME", fr, round(time.time() - t0, 1), "s", flush=True)
print("DONE", len(frames), "frames", round(time.time() - t0, 1), "s")
