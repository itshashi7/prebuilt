"""Print the contents of each downloaded Poly Haven .blend and the Cycles devices. Run headless."""
import bpy, os, sys, json
root = sys.argv[sys.argv.index("--") + 1]
out = {}
prefs = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
    try:
        prefs.compute_device_type = t
        prefs.get_devices()
        devs = [d.name for d in prefs.devices if d.type == t]
        if devs:
            out.setdefault("_devices", {})[t] = devs
    except Exception:
        pass
for aid in sorted(os.listdir(root)):
    d = os.path.join(root, aid)
    if not os.path.isdir(d):
        continue
    blends = [f for f in os.listdir(d) if f.endswith(".blend")]
    if not blends:
        continue
    with bpy.data.libraries.load(os.path.join(d, blends[0]), link=False) as (src, _):
        out[aid] = {"collections": list(src.collections), "objects": list(src.objects), "materials": list(src.materials)}
print("JSON>>" + json.dumps(out))
