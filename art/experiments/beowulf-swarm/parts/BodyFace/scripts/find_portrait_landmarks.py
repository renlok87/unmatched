"""Locate facial landmarks (iris centres, nose, mouth, chin) inside neutral_face_front.png.

Writes crops for visual verification into ../work/.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "source" / "neutral_face_front.png"
WORK = HERE.parent / "work"
WORK.mkdir(exist_ok=True)

img = Image.open(SRC).convert("RGB")
a = np.asarray(img, dtype=np.float32) / 255.0
H, W, _ = a.shape
r, g, b = a[..., 0], a[..., 1], a[..., 2]
# Iris: blue dominant over red, mid luminance, in eye band
blue = (b - r > 0.08) & (b > 0.35) & (b < 0.95)
band = np.zeros_like(blue)
band[int(H * 0.33):int(H * 0.50), int(W * 0.25):int(W * 0.75)] = True
m = blue & band
lab, n = ndimage.label(m)
sizes = ndimage.sum(m, lab, range(1, n + 1))
order = np.argsort(sizes)[::-1][:2]
cents = []
for k in order:
    cy, cx = ndimage.center_of_mass(m, lab, k + 1)
    ys, xs = np.nonzero(lab == k + 1)
    cents.append((float(cx), float(cy), int(sizes[k]), int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())))
cents.sort()
print("IMG", W, H)
for c in cents:
    print("IRIS cx=%.1f cy=%.1f size=%d xrange=%d..%d yrange=%d..%d" % c)

# Column profile on midline for luminance (nose tip highlight, mouth dark line, chin)
cx_mid = int(round((cents[0][0] + cents[1][0]) / 2)) if len(cents) == 2 else W // 2
lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
strip = lum[:, cx_mid - 40:cx_mid + 40].mean(axis=1)
for y in range(int(H * 0.40), int(H * 0.80), 8):
    print("ROW %4d lum=%.3f" % (y, strip[y]))

# Annotated debug image
dbg = img.copy()
d = ImageDraw.Draw(dbg)
for c in cents:
    d.ellipse([c[0] - 12, c[1] - 12, c[0] + 12, c[1] + 12], outline=(0, 255, 0), width=3)
d.line([cx_mid, 0, cx_mid, H], fill=(255, 0, 0), width=2)
for y in range(0, H, 64):
    d.line([cx_mid - 30, y, cx_mid + 30, y], fill=(255, 255, 0), width=2)
    d.text((cx_mid + 36, y - 6), str(y), fill=(255, 255, 0))
dbg.crop((cx_mid - 500, int(H * 0.30), cx_mid + 500, int(H * 0.30) + 1000)).save(WORK / "landmark_probe.png")
json.dump({"iris": cents, "mid_x": cx_mid}, open(WORK / "landmark_probe.json", "w"), indent=1)
