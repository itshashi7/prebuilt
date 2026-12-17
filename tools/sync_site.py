"""Copy everything the website needs from the Blender side into site/.

python tools/sync_site.py [pano_source_dir]     (default: renders/pano, falls back to renders/test/r2)

- blender/layout.json        -> site/data/layout.json
- <room>_<A|B>.jpg panoramas -> site/assets/pano/<room>_<A|B>_2k.jpg (and _4k.jpg when the source is 4096 wide)
- walnut / oak swatches      -> site/assets/ui/swatch_A.jpg, swatch_B.jpg (cropped from the Blender textures)
"""
import json, os, shutil, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "renders", "pano")
if not os.path.isdir(src) or not any(f.endswith(".jpg") for f in os.listdir(src)):
    src = os.path.join(ROOT, "renders", "test", "r2")
src = os.path.abspath(src)

os.makedirs(os.path.join(SITE, "data"), exist_ok=True)
shutil.copyfile(os.path.join(ROOT, "blender", "layout.json"), os.path.join(SITE, "data", "layout.json"))

layout = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
pano_out = os.path.join(SITE, "assets", "pano"); os.makedirs(pano_out, exist_ok=True)
report = []
MODES = (("day", ""), ("night", "_night"))
for cam in layout["cameras"]:
    for mode, sfx in MODES:
        for f in ("A", "B"):
            p = os.path.join(src, f"{cam}_{f}{sfx}.jpg")
            if not os.path.exists(p):
                report.append(f"missing {cam}_{f}{sfx}"); continue
            im = Image.open(p).convert("RGB")
            w = im.width
            if w >= 4096:
                im.resize((4096, 2048), Image.LANCZOS).save(os.path.join(pano_out, f"{cam}_{f}{sfx}_4k.jpg"), quality=86, optimize=True, progressive=True)
            small = im.resize((2048, 1024), Image.LANCZOS) if w >= 2048 else im
            small.save(os.path.join(pano_out, f"{cam}_{f}{sfx}_2k.jpg"), quality=84, optimize=True, progressive=True)
            report.append(f"{cam}_{f}{sfx}: {w}px")

# manifest the site reads: panos[cam][day|night][A|B] = {2k, 4k}
manifest = {}
for cam in layout["cameras"]:
    manifest[cam] = {}
    for mode, sfx in MODES:
        manifest[cam][mode] = {}
        for f in ("A", "B"):
            e = {}
            for size in ("2k", "4k"):
                if os.path.exists(os.path.join(pano_out, f"{cam}_{f}{sfx}_{size}.jpg")):
                    e[size] = f"assets/pano/{cam}_{f}{sfx}_{size}.jpg"
            manifest[cam][mode][f] = e
json.dump(manifest, open(os.path.join(SITE, "data", "panos.json"), "w"), indent=1)

# square master frames (intro film, glides) are cut into a 16:9 set for landscape screens and a
# 9:16 set for upright ones, each at the master's full sharpness (site/js/viewer.js frameSet)
import time
VERSION = time.strftime("%Y%m%d%H%M")
def cuts(im):
    S = im.width
    if im.height != S:                       # an older non-square render: one set for both
        return {"wide": im, "tall": im}
    c = round(S * 9 / 16)
    return {"wide": im.crop((0, (S - c) // 2, S, (S - c) // 2 + c)), "tall": im.crop(((S - c) // 2, 0, (S - c) // 2 + c, S))}

# intro film frames (Blender camera glide down into the living room)
intro_src = os.path.join(ROOT, "renders", "intro")
frames = sorted(f for f in os.listdir(intro_src) if f.startswith("frame_") and f.endswith(".jpg")) if os.path.isdir(intro_src) else []
if frames:
    for set_ in ("wide", "tall"):
        os.makedirs(os.path.join(SITE, "assets", "intro", set_), exist_ok=True)
    for i, f in enumerate(frames, 1):
        for set_, im in cuts(Image.open(os.path.join(intro_src, f)).convert("RGB")).items():
            im.save(os.path.join(SITE, "assets", "intro", set_, f"f{i:03d}.jpg"), quality=82, optimize=True)
    json.dump({"count": len(frames), "version": VERSION, "wide": "assets/intro/wide/f{n}.jpg", "tall": "assets/intro/tall/f{n}.jpg"},
              open(os.path.join(SITE, "data", "intro.json"), "w"), indent=1)
    report.append(f"intro: {len(frames)} frames")

# walkthrough finale: aerial view of the whole flat per finish and light, cropped to the flat
# (transparent backdrop kept as WebP alpha); the site maps floor points onto it from the camera below
ov_src = os.path.join(ROOT, "renders", "overview")
if os.path.isdir(ov_src) and os.path.exists(os.path.join(ov_src, "overview_A.png")):
    d = os.path.join(SITE, "assets", "overview"); os.makedirs(d, exist_ok=True)
    first = Image.open(os.path.join(ov_src, "overview_A.png"))
    W, H = first.size
    x0, y0, x1, y1 = first.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    m = round(W * 0.01)
    box = (max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m))
    ov = {"size": [W, H], "crop": list(box), "cam": {"pos": [7.0, 5.0, 25.0], "hfov": 52}}
    for mode, sfx in MODES:
        ov[mode] = {}
        for f in ("A", "B"):
            p = os.path.join(ov_src, f"overview_{f}{sfx}.png")
            if not os.path.exists(p):
                report.append(f"missing overview_{f}{sfx}"); continue
            im = Image.open(p).convert("RGBA").crop(box)
            for size, w in (("lg", 2000), ("sm", 1100)):
                im.resize((w, round(w * im.height / im.width)), Image.LANCZOS).save(os.path.join(d, f"{mode}_{f}_{size}.webp"), quality=86, method=6)
            ov[mode][f] = {"lg": f"assets/overview/{mode}_{f}_lg.webp", "sm": f"assets/overview/{mode}_{f}_sm.webp"}
    json.dump(ov, open(os.path.join(SITE, "data", "overview.json"), "w"), indent=1)
    report.append(f"overview: crop {box}")

# walkthrough glides: rendered camera moves between standing points (render_glide.py, square
# masters in renders/glide2); only complete variants are listed
gl_src = os.path.join(ROOT, "renders", "glide2")
if os.path.exists(os.path.join(gl_src, "glide.json")):
    meta = json.load(open(os.path.join(gl_src, "glide.json")))
    meta["variants"] = {}; meta["version"] = VERSION
    for var in ("day_A", "day_B", "night_A", "night_B"):
        vd = os.path.join(gl_src, var)
        need = [(k, i) for k, s in enumerate(meta["segments"]) for i in range(s["count"])]
        if not os.path.isdir(vd) or not all(os.path.exists(os.path.join(vd, f"s{k}_{i:03d}.jpg")) for k, i in need):
            report.append(f"glide {var}: incomplete, skipped"); continue
        for set_ in ("wide", "tall"):
            os.makedirs(os.path.join(SITE, "assets", "glide", var, set_), exist_ok=True)
        for k, i in need:
            for set_, im in cuts(Image.open(os.path.join(vd, f"s{k}_{i:03d}.jpg")).convert("RGB")).items():
                im.save(os.path.join(SITE, "assets", "glide", var, set_, f"s{k}_{i:03d}.jpg"), quality=82, optimize=True)
        meta["variants"][var] = {s_: f"assets/glide/{var}/{s_}/s{{k}}_{{n}}.jpg" for s_ in ("wide", "tall")}
        report.append(f"glide {var}: {len(need)} frames")
    json.dump(meta, open(os.path.join(SITE, "data", "glide.json"), "w"), indent=1)

ui = os.path.join(SITE, "assets", "ui"); os.makedirs(ui, exist_ok=True)
for f, aid in (("A", "american_walnut_veneer"), ("B", "white_oak_veneer")):
    tex = Image.open(os.path.join(ROOT, "assets", "polyhaven", aid, "textures", f"{aid}_diff_2k.jpg")).convert("RGB")
    s = tex.width // 3
    chip = tex.crop((s, s, s + s, s + s)).resize((320, 320), Image.LANCZOS)
    if f == "A":   # the raw walnut scan reads grey; give the chip walnut's warm mid-brown
        from PIL import ImageOps
        chip = ImageOps.colorize(ImageOps.autocontrast(chip.convert("L"), cutoff=1), black=(46, 28, 18), white=(176, 124, 84))
    chip.save(os.path.join(ui, f"swatch_{f}.jpg"), quality=86)

# new version tag on scripts and styles so phones never keep a stale copy
import subprocess
subprocess.run([sys.executable, os.path.join(ROOT, "tools", "bust_cache.py"), SITE], check=True)
print("source:", src)
print("\n".join(report))
