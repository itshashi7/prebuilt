"""Join panoramas rendered in bands (render_panos.py --bands N) into one JPEG, blending the overlaps.

python tools/stitch_bands.py renders/pano
"""
import os, re, sys
from collections import defaultdict
from PIL import Image

d = sys.argv[1]
groups = defaultdict(list)
for f in os.listdir(d):
    m = re.match(r"(.+)\.band(\d+)of(\d+)_(\d+)\.png$", f)
    if m: groups[m.group(1)].append((int(m.group(2)), int(m.group(3)), int(m.group(4)), f))
for base, parts in groups.items():
    parts.sort()
    n = parts[0][1]
    if len(parts) != n:
        print("incomplete", base); continue
    ims = [(top, Image.open(os.path.join(d, f))) for _, _, top, f in parts]
    mode = "RGBA" if ims[0][1].mode == "RGBA" else "RGB"   # top views keep their transparent backdrop
    ims = [(top, im.convert(mode)) for top, im in ims]
    W = ims[0][1].width; H = ims[-1][0] + ims[-1][1].height
    out = Image.new(mode, (W, H))
    for k, (top, im) in enumerate(ims):
        if k == 0:
            out.paste(im, (0, top)); continue
        prev_bot = ims[k - 1][0] + ims[k - 1][1].height
        ov = prev_bot - top                       # rows both bands cover
        mask = Image.linear_gradient("L").resize((W, ov))   # 0 at the top of the overlap -> 255 at the bottom
        full = Image.new("L", im.size, 255); full.paste(mask, (0, 0))
        out.paste(Image.composite(im, out.crop((0, top, W, top + im.height)), full), (0, top))
    if mode == "RGBA": out.save(os.path.join(d, base + ".png"))
    else: out.save(os.path.join(d, base + ".jpg"), quality=90)
    for *_, f in parts: os.remove(os.path.join(d, f))
    print("stitched", base, out.size)
