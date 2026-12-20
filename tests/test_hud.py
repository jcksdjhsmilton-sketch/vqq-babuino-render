"""Teste do HUD + compose: fundo sintético, um quadro por evento de HUD, e um chunk de vídeo curto."""
import json, os, subprocess, sys, tempfile
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(out, exist_ok=True)
subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "sync.py"), "--out", out], check=True)
tl = json.load(open(os.path.join(out, "timeline.json"), encoding="utf-8"))
fps = tl["fps"]
fr = os.path.join(out, "bg"); os.makedirs(fr, exist_ok=True)
picks = set()
for ev in tl["hud"]:
    picks.add(int((ev["start"] + (ev["end"] - ev["start"]) * 0.55) * fps))
    picks.add(int((ev["end"] - 0.2) * fps))
for s in tl["sentences"]:
    picks.add(int((s["start"] + s["end"]) / 2 * fps))
picks = sorted(p for p in picks if 0 <= p < tl["frames"])[:48]
base = Image.new("RGB", (540, 960))
px = base.load()
for y in range(960):
    for x in range(540):
        px[x, y] = (110 + (x * 40) // 540, 170 - (y * 60) // 960, 90 + (y * 100) // 960)
for p in picks:
    base.save(os.path.join(fr, f"f_{p:05d}.png"))
r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "compose.py"), "--timeline", os.path.join(out, "timeline.json"),
                    "--frames", fr, "--mode", "sheet", "--list", ",".join(map(str, picks)), "--out", os.path.join(out, "hud_sheet.png")], capture_output=True, text=True)
print(r.stdout, r.stderr); assert r.returncode == 0
for f in range(0, 20):
    base.save(os.path.join(fr, f"f_{f:05d}.png"))
r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "compose.py"), "--timeline", os.path.join(out, "timeline.json"),
                    "--frames", fr, "--mode", "video", "--start", "0", "--end", "19", "--out", os.path.join(out, "chunk_test.mp4"),
                    "--crf", "20", "--preset", "ultrafast"], capture_output=True, text=True)
print(r.stdout, r.stderr); assert r.returncode == 0
p = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                    "stream=width,height,r_frame_rate,nb_read_frames,pix_fmt", "-of", "json", os.path.join(out, "chunk_test.mp4")], capture_output=True, text=True)
info = json.loads(p.stdout)["streams"][0]
print(info)
assert (info["width"], info["height"], info["nb_read_frames"], info["r_frame_rate"]) == (1080, 1920, "20", "30/1")
print("OK hud/compose")
