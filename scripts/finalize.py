#!/usr/bin/env python3
"""Junta os chunks (cópia sem recodificar) e coloca o áudio. Uso: finalize.py <pasta_chunks> <timeline.json> <audio|-> <saida.mp4>"""
import glob, json, os, subprocess, sys
d, tl_path, audio, out = sys.argv[1:5]
tl = json.load(open(tl_path, encoding="utf-8"))
chunks = sorted(glob.glob(os.path.join(d, "**", "chunk_*.mp4"), recursive=True))
assert chunks, "sem chunks"
lst = os.path.join(d, "list.txt")
open(lst, "w").write("".join("file '%s'\n" % os.path.abspath(c) for c in chunks))
v = os.path.join(d, "video_noaudio.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", v], check=True)
dur = str(tl["frames"] / tl["fps"])
if audio != "-" and os.path.exists(audio):
    a = ["-i", audio]
else:
    a = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", v, *a, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                "-af", "apad", "-t", dur, "-movflags", "+faststart", out], check=True)
print("final:", out, len(chunks), "chunks", dur, "s")
