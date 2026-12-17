"""Render one still at chosen settings, to weigh quality against time before a long glide render.

blender -b blender/apartment.blend --factory-startup --disable-autoexec --python blender/bench_frame.py -- \
    --pos 4.6,5.3 --yaw -125 --size 1920 --samples 14,48,96 --out renders/bench [--finish A --night]

Square frames, horizontal and vertical field of view both 91.5 deg (the glide master frame).
"""
import bpy, sys, os, math, argparse, time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import variant

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--pos", default="4.6,5.3")
ap.add_argument("--yaw", type=float, default=-125, help="degrees east of north")
ap.add_argument("--eye", type=float, default=1.5)
ap.add_argument("--size", type=int, default=1920)
ap.add_argument("--samples", default="14,48,96")
ap.add_argument("--threshold", type=float, default=0.01)
ap.add_argument("--finish", default="A", choices=["A", "B"])
ap.add_argument("--night", action="store_true")
ap.add_argument("--tag", default="")
ap.add_argument("--seeds", default="0")
ap.add_argument("--out", default="renders/bench")
a = ap.parse_args(argv)

scene = bpy.context.scene
root = os.path.dirname(os.path.dirname(bpy.data.filepath))
out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
os.makedirs(out, exist_ok=True)
variant.use_gpu(scene)
variant.apply(scene, a.finish, a.night)

HFOV = 2 * math.atan(math.tan(math.radians(30)) * 16 / 9)
cd = bpy.data.cameras.new("bench_cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0
cd.lens = 18.0 / math.tan(HFOV / 2); cd.clip_start = 0.05
cam = bpy.data.objects.new("bench_cam", cd); scene.collection.objects.link(cam)
x, y = (float(v) for v in a.pos.split(","))
cam.location = (x, y, a.eye); cam.rotation_mode = "XYZ"
cam.rotation_euler = (math.radians(90), 0, -math.radians(a.yaw))
scene.camera = cam
scene.render.resolution_x = scene.render.resolution_y = a.size
scene.render.use_persistent_data = True
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = a.threshold
try:
    scene.cycles.denoising_prefilter = "ACCURATE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
except Exception as ex:
    print("denoise opts", ex)
scene.render.image_settings.file_format = "JPEG"; scene.render.image_settings.quality = 92
for s in (int(v) for v in a.samples.split(",")):
  for seed in (int(v) for v in a.seeds.split(",")):
    scene.cycles.samples = s; scene.cycles.seed = seed
    t = time.time()
    scene.render.filepath = os.path.join(out, f"bench{a.tag}_{s}_{seed}")
    bpy.ops.render.render(write_still=True)
    print("BENCH", s, "seed", seed, "samples", round(time.time() - t, 1), "s", flush=True)
