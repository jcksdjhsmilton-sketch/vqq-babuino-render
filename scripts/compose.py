#!/usr/bin/env python3
"""Aplica o HUD nos quadros 3D.

  --mode video : lê f_#####.png de --start a --end, joga no ffmpeg e gera um mp4 (chunk)
  --mode sheet : monta uma folha de contato (PNG) com os quadros listados em --list
"""
import argparse, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from hud import Hud, W, H


def load_frame(path):
    im = Image.open(path).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--frames", required=True, help="pasta com f_#####.png")
    ap.add_argument("--mode", default="video", choices=["video", "sheet"])
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=0)
    ap.add_argument("--list", default="", help="sheet: quadros separados por vírgula")
    ap.add_argument("--out", required=True)
    ap.add_argument("--crf", default="12")
    ap.add_argument("--preset", default="slow")
    a = ap.parse_args()
    tl = json.load(open(a.timeline, encoding="utf-8"))
    fps = tl["fps"]
    hud = Hud(tl)

    if a.mode == "sheet":
        idx = [int(x) for x in a.list.split(",") if x]
        thumbs = []
        for f in idx:
            im = load_frame(os.path.join(a.frames, f"f_{f:05d}.png"))
            hud.draw(im, f / fps)
            thumbs.append(im.resize((270, 480), Image.LANCZOS))
        cols = 8
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (270 * cols, 480 * rows), (0, 0, 0))
        for i, th in enumerate(thumbs):
            sheet.paste(th, ((i % cols) * 270, (i // cols) * 480))
        sheet.save(a.out)
        # imagens individuais em tamanho maior (540x960) para conferir detalhe
        d = os.path.splitext(a.out)[0] + "_full"
        os.makedirs(d, exist_ok=True)
        for f in idx:
            im = load_frame(os.path.join(a.frames, f"f_{f:05d}.png"))
            hud.draw(im, f / fps)
            im.resize((540, 960), Image.LANCZOS).save(os.path.join(d, f"q_{f:05d}.jpg"), quality=88)
        print("folha:", a.out, len(idx), "quadros")
        return

    vf = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", a.preset, "-crf", a.crf, "-vf", vf,
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-profile:v", "high", "-g", str(fps), "-bf", "2", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(a.start, a.end + 1):
        im = load_frame(os.path.join(a.frames, f"f_{f:05d}.png"))
        hud.draw(im, f / fps)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg falhou")
    print("chunk:", a.out, a.end - a.start + 1, "quadros")


if __name__ == "__main__":
    main()
