"""Walk videos for the site: each rendered walk (render_glide.py --density 3, square masters in
renders/glide3) becomes four small H.264 files: a 16:9 cut for landscape screens and a 9:16 cut for
upright ones, each forwards and backwards. Played as video, a walk runs at a steady 60 frames a
second, decoded by the device's video hardware, instead of fading between still pictures.

python tools/encode_walks.py [--crf 22]

Writes site/assets/walk/<variant>/<wide|tall>/s<k>_<f|r>.mp4 and adds a "video" entry to
site/data/glide.json. Only variants with every frame rendered are encoded.
"""
import json, os, shutil, subprocess, sys, tempfile, time, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "renders", "glide3")
SITE = os.path.join(ROOT, "site")
FPS = 60
ap = argparse.ArgumentParser()
ap.add_argument("--crf", type=int, default=22)
ap.add_argument("--only", default="", help="segment numbers to encode")
ap.add_argument("--src", default=SRC, help="folder of the rendered walks")
a = ap.parse_args()
SRC = a.src

meta = json.load(open(os.path.join(SRC, "glide.json")))
only = {int(x) for x in a.only.split(",")} if a.only else None
# the same cuts as tools/sync_site.py makes from square masters (S x S): centred 16:9 and 9:16
CUTS = {"wide": "crop=iw:round(iw*9/16/2)*2:0:(ih-round(iw*9/16/2)*2)/2",
        "tall": "crop=round(ih*9/16/2)*2:ih:(iw-round(ih*9/16/2)*2)/2:0"}

def encode(pattern, out, cut):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", pattern,
           "-vf", f"{cut},format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf),
           "-profile:v", "high", "-g", "12", "-bf", "0",   # a keyframe every 0.2 s and no B-frames: quick to seek and to turn round
           "-movflags", "+faststart", "-an", out]
    subprocess.run(cmd, check=True)

report, videos = [], {}
t0 = time.time()
for var in ("day_A", "day_B", "night_A", "night_B"):
    vd = os.path.join(SRC, var)
    segs = [k for k in range(len(meta["segments"])) if only is None or k in only]
    ok = os.path.isdir(vd) and all(os.path.exists(os.path.join(vd, f"s{k}_{i:03d}.jpg"))
                                   for k in segs for i in range(meta["segments"][k]["count"]))
    if not ok:
        report.append(f"{var}: incomplete, skipped"); continue
    for k in segs:
        n = meta["segments"][k]["count"]
        tmp = tempfile.mkdtemp()
        try:
            for i in range(n):            # backwards copy, for the walk the other way
                shutil.copyfile(os.path.join(vd, f"s{k}_{i:03d}.jpg"), os.path.join(tmp, f"{n - 1 - i:03d}.jpg"))
            for set_, cut in CUTS.items():
                base = os.path.join(SITE, "assets", "walk", var, set_)
                encode(os.path.join(vd, f"s{k}_%03d.jpg"), os.path.join(base, f"s{k}_f.mp4"), cut)
                encode(os.path.join(tmp, "%03d.jpg"), os.path.join(base, f"s{k}_r.mp4"), cut)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        size = sum(os.path.getsize(os.path.join(SITE, "assets", "walk", var, s_, f"s{k}_{d}.mp4")) for s_ in CUTS for d in "fr")
        report.append(f"{var} s{k}: {n} frames, {size / 1e6:.1f} MB for all four files")
    videos[var] = {s_: f"assets/walk/{var}/{s_}/s{{k}}_{{d}}.mp4" for s_ in CUTS}

# the site's walk data: the dense render's segments (frame counts at 60 fps) plus the videos
site_meta = json.load(open(os.path.join(SITE, "data", "glide.json")))
dense = {k: v for k, v in meta.items() if k in ("hfov", "aspect", "step", "segments")}
site_meta.update(dense)
site_meta.pop("variants", None)          # the still-frame walks are replaced by the videos
site_meta["video"] = {"fps": FPS, "variants": videos, "version": time.strftime("%Y%m%d%H%M")}
json.dump(site_meta, open(os.path.join(SITE, "data", "glide.json"), "w"), indent=1)
print("\n".join(report)); print(f"{time.time() - t0:.0f} s")
