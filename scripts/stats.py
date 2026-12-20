#!/usr/bin/env python3
"""Brilho médio de cada preview e checagem do loop (último quadro ~ primeiro quadro)."""
import os, sys
from PIL import Image, ImageChops, ImageStat
d = sys.argv[1]
fs = sorted(f for f in os.listdir(d) if f.endswith(".png"))
for f in fs:
    im = Image.open(os.path.join(d, f)).convert("RGB")
    m = ImageStat.Stat(im.convert("L")).mean[0]
    print(f"{f}: brilho médio {m:.0f}/255  {im.size}")
a = Image.open(os.path.join(d, fs[0])).convert("RGB")
b = Image.open(os.path.join(d, fs[-1])).convert("RGB").resize(a.size)
diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
print(f"LOOP: diferença média primeiro x último quadro = {diff:.1f}/255 (menor é melhor)")
