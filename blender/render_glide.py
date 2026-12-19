"""Walkthrough glides: real camera moves between the tour's standing points, rendered frame by
frame and scrubbed by scroll on the site. Each glide starts and ends exactly on a 360 view
(same position, eye height, level, yaw and field of view), so the hand-off has no fade.

blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/render_glide.py -- \
    --finish A [--night] --size 1600 --samples 32 --out renders/glide [--only 0,2] [--preview]

Frames are square masters (horizontal and vertical field of view both 91.5 deg); tools/sync_site.py
cuts a 16:9 set for laptops and TVs and a 9:16 set for phones out of them, each at full sharpness.
Writes renders/glide/<day|night>_<A|B>/s<k>_<nnn>.jpg and renders/glide/glide.json (paths, frame counts, headings).
"""
import bpy, sys, os, math, json, argparse, time, shutil
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import variant

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--finish", default="A", choices=["A", "B"])
ap.add_argument("--night", action="store_true")
ap.add_argument("--size", type=int, default=1600, help="square master frame, pixels")
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--step", type=float, default=0.07, help="metres between frames")
ap.add_argument("--out", default="renders/glide")
ap.add_argument("--only", default="", help="segment numbers to render")
ap.add_argument("--preview", action="store_true", help="first, middle and last frame of each segment only")
ap.add_argument("--frames", default="", help="with --preview: these frame numbers instead")
ap.add_argument("--density", type=int, default=1, help="frames per --step: 3 adds two in-between frames to an existing render (60 fps video)")
ap.add_argument("--reuse", default="", help="folder of an existing --density 1 render: its frames are copied in, not rendered again")
a = ap.parse_args(argv)

scene = bpy.context.scene
root = os.path.dirname(os.path.dirname(bpy.data.filepath))
L = json.load(open(os.path.join(root, "blender", "layout.json")))
out_root = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
var = f"{'night' if a.night else 'day'}_{a.finish}"
out_dir = os.path.join(out_root, var); os.makedirs(out_dir, exist_ok=True)

variant.use_gpu(scene)
variant.apply(scene, a.finish, a.night)

# ---------------------------------------------------------------- the route (site/js/main.js `route`)
# standing points plus doorway points the camera passes through; door centres come from layout.json
C = {k: Vector(v["pos"][:2]) for k, v in L["cameras"].items()}
EYE = L["cameras"]["living"]["pos"][2]
SEGMENTS = [
    {"from": "living", "to": "dining", "via": []},                               # past the sofa's end into the dining side
    {"from": "dining", "to": "kitchen", "via": []},                              # through the wide kitchen opening
    {"from": "kitchen", "to": "bedroom", "via": [(8.2, 4.6), (9.0, 4.55), (10.1, 4.55), (10.55, 4.1)]},   # through the bedroom door on the latch side, straight until past the open leaf (≥0.45 m clear)
    {"from": "bedroom", "to": "dressing", "via": [(10.0, 4.9), (9.99, 5.6), (9.99, 6.0)]},     # across the bedroom and through the walk-in wardrobe doorway
    {"from": "dressing", "to": "bathroom",                                       # back out of the wardrobe, along the wall and through the bathroom door
     "via": [(9.99, 6.0), (10.1, 5.3), (11.0, 5.15), (11.78, 5.35), (11.76, 6.0), (11.85, 6.6)]},
    {"from": "bathroom", "to": "staircase",                                      # back out through both doors and across the hall to the stair
     "via": [(11.85, 6.6), (11.76, 6.0), (11.55, 5.2), (10.1, 4.55), (9.0, 4.55), (8.2, 4.62), (6.2, 5.15), (4.3, 5.75)]},
]
ARRIVE = {"dining": (7.1, 2.6), "bedroom": (13.0, 3.3), "dressing": (9.99, 9.6), "staircase": (3.1, 9.4)}   # site/js/config.js views[].arrive: walk in facing the table / the bed / the stair

def heading(d):                            # yaw east of north, radians
    return math.atan2(d.x, d.y)

def rounded_path(pts, step):
    """Polyline with every corner rounded (quadratic), sampled every `step` metres."""
    dense = [pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        r = min(0.6, (p1 - p0).length * 0.45, (p2 - p1).length * 0.45)
        a_ = p1 + (p0 - p1).normalized() * r; b_ = p1 + (p2 - p1).normalized() * r
        dense.append(a_)
        for k in range(1, 12):
            t = k / 12; u = 1 - t
            dense.append(a_ * u * u + p1 * 2 * u * t + b_ * t * t)
        dense.append(b_)
    dense.append(pts[-1])
    # resample by arc length
    seg = [(dense[i + 1] - dense[i]).length for i in range(len(dense) - 1)]
    total = sum(seg)
    n = max(2, round(total / step) + 1)
    out, acc, j = [], 0.0, 0
    for i in range(n):
        s = total * i / (n - 1)
        while j < len(seg) - 1 and acc + seg[j] < s:
            acc += seg[j]; j += 1
        f = 0 if seg[j] == 0 else (s - acc) / seg[j]
        out.append(dense[j].lerp(dense[j + 1], min(1, max(0, f))))
    return out, total

def unwrap(prev, ang):
    while ang - prev > math.pi: ang -= 2 * math.pi
    while ang - prev < -math.pi: ang += 2 * math.pi
    return ang

def yaws_for(path, arrive):
    """Look where you walk (tangent smoothed over ~0.7 m), turning toward the room's focal point near the end."""
    n = len(path); look = max(1, round(0.35 / a.step))
    raw = []
    for i in range(n):
        d = path[min(n - 1, i + look)] - path[max(0, i - look)]
        raw.append(heading(d))
    for i in range(1, n): raw[i] = unwrap(raw[i - 1], raw[i])
    w = max(1, round(0.35 / a.step))
    sm = [sum(raw[max(0, i - w):min(n, i + w + 1)]) / (min(n, i + w + 1) - max(0, i - w)) for i in range(n)]
    sm[0] = raw[0]; sm[-1] = raw[-1]
    if arrive:
        end = unwrap(sm[-1], heading(Vector(arrive) - path[-1]))
        k0 = max(0, n - round(1.6 / a.step))
        for i in range(k0, n):
            t = (i - k0) / max(1, n - 1 - k0); e = t * t * (3 - 2 * t)
            sm[i] = sm[i] * (1 - e) + end * e
    return sm

# ---------------------------------------------------------------- camera: same projection the viewer uses
HFOV = 2 * math.atan(math.tan(math.radians(30)) * 16 / 9)   # 91.5 deg: the viewer's 60 deg vertical on 16:9
cd = bpy.data.cameras.new("glide_cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0
cd.lens = 18.0 / math.tan(HFOV / 2); cd.clip_start = 0.05
cam = bpy.data.objects.new("glide_cam", cd); scene.collection.objects.link(cam)
cam.rotation_mode = "XYZ"; scene.camera = cam
scene.render.resolution_x = scene.render.resolution_y = a.size     # square: 91.5 deg both ways
scene.cycles.samples = a.samples
scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = 0.01
scene.cycles.use_denoising = True
try:   # steadier denoising: less low-frequency blotching that crawls on plain walls as the camera moves
    scene.cycles.denoising_prefilter = "ACCURATE"; scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
except Exception as ex:
    print("denoise opts", ex)
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = "JPEG"; scene.render.image_settings.quality = 93

meta = {"hfov": math.degrees(HFOV), "aspect": [1, 1], "step": a.step / a.density, "segments": []}
only = {int(x) for x in a.only.split(",")} if a.only else None
t0 = time.time(); frames_done = 0
for k, s in enumerate(SEGMENTS):
    pts = [C[s["from"]]] + [Vector(v) for v in s["via"]] + [C[s["to"]]]
    path, length = rounded_path(pts, a.step)
    yaws = yaws_for(path, ARRIVE.get(s["to"]))
    if a.density > 1:
        # the same positions and headings as the --density 1 render at every density-th frame (so its
        # frames are reused unchanged), with in-between positions on the same path and headings
        # interpolated smoothly (Catmull-Rom) through the original ones
        D = a.density
        path = [path[i // D].lerp(path[i // D + 1], (i % D) / D) if i % D else path[i // D] for i in range((len(path) - 1) * D + 1)]
        def cr(j):
            i0 = int(j); f = j - i0
            if f == 0: return yaws[i0]
            p0, p1, p2, p3 = yaws[max(0, i0 - 1)], yaws[i0], yaws[i0 + 1], yaws[min(len(yaws) - 1, i0 + 2)]
            return 0.5 * (2 * p1 + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3)
        yaws = [cr(i / D) for i in range(len(path))]
    u = lambda y: ((0.5 + y / (2 * math.pi)) % 1 + 1) % 1
    meta["segments"].append({"from": s["from"], "to": s["to"], "count": len(path), "length": round(length, 3),
                             "uStart": round(u(yaws[0]), 5), "uEnd": round(u(yaws[-1]), 5)})
    if only is not None and k not in only:
        continue
    if not a.preview: idx = range(len(path))
    elif a.frames: idx = [int(x) for x in a.frames.split(",") if int(x) < len(path)]
    else: idx = sorted({0, len(path) // 2, len(path) - 1})
    for i in idx:
        dst = os.path.join(out_dir, f"s{k}_{i:03d}.jpg")
        if a.reuse and a.density > 1 and i % a.density == 0:
            src = os.path.join(a.reuse, var, f"s{k}_{i // a.density:03d}.jpg")
            if os.path.exists(src):
                if not os.path.exists(dst): shutil.copyfile(src, dst)
                continue
        if os.path.exists(dst):            # resumable: frames already rendered are kept
            continue
        p = path[i]
        cam.location = (p.x, p.y, EYE)
        cam.rotation_euler = (math.radians(90), 0, -yaws[i])
        scene.render.filepath = os.path.join(out_dir, f"s{k}_{i:03d}")
        bpy.ops.render.render(write_still=True)
        frames_done += 1
    print("SEGMENT", k, s["from"], "->", s["to"], len(path), "frames", round(length, 2), "m", round(time.time() - t0, 1), "s", flush=True)

json.dump(meta, open(os.path.join(out_root, "glide.json"), "w"), indent=1)
print("DONE", var, frames_done, "frames", round(time.time() - t0, 1), "s")
