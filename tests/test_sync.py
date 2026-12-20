"""Teste do sync: áudio sintético (tons + pausas) -> as 23 frases precisam ser recuperadas."""
import json, math, os, random, subprocess, sys, wave, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rot = json.load(open(os.path.join(ROOT, "roteiro", "roteiro.json"), encoding="utf-8"))
SR = 48000
rnd = random.Random(7)
tmp = tempfile.mkdtemp()
wav = os.path.join(tmp, "fake.wav")
frames = bytearray()
def tone(d, f=220):
    n = int(d * SR)
    return b"".join(int(9000 * math.sin(2 * math.pi * (f + (i // 4000) * 30) * i / SR)).to_bytes(2, "little", signed=True) * 2 for i in range(n))
def sil(d):
    return b"\x00\x00\x00\x00" * int(d * SR)
frames += sil(0.35)
for k, s in enumerate(rot["sentences"]):
    nw = len(s["text"].split())
    parts = 2 if nw >= 5 else 1  # pausa curta no meio (vírgula) nas frases longas
    d = nw * 0.30
    for p in range(parts):
        frames += tone(d / parts, 200 + k * 7)
        if p + 1 < parts:
            frames += sil(0.14)
    frames += sil(rnd.uniform(0.35, 0.6))
frames += sil(0.4)
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(frames))
out = os.path.join(tmp, "out")
r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "sync.py"), "--audio", wav, "--out", out], capture_output=True, text=True)
print(r.stdout, r.stderr)
assert r.returncode == 0
tl = json.load(open(os.path.join(out, "timeline.json"), encoding="utf-8"))
assert tl["sync"] == "gaps", tl["sync"]
S = tl["sentences"]
assert len(S) == 23
for a, b in zip(S, S[1:]):
    assert a["end"] <= b["start"] + 1e-6, (a["id"], a["end"], b["start"])
    assert b["start"] - a["end"] < 0.2, "pausa ficou grande"
with wave.open(os.path.join(out, tl["audio"]), "rb") as w:
    adur = w.getnframes() / w.getframerate()
assert abs(adur - S[-1]["end"]) < 0.12, (adur, S[-1]["end"])
assert tl["duration"] > S[-1]["end"] and tl["frames"] == math.ceil(tl["duration"] * 30)
assert [s["id"] for s in tl["shots"]][0] == "hook" and tl["shots"][0]["start"] == 0.0
assert tl["shots"][-1]["end"] == tl["duration"]
print("OK sync com áudio:", round(tl["duration"], 2), "s;", len(tl["captions"]), "legendas")
r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "sync.py"), "--out", os.path.join(tmp, "est")], capture_output=True, text=True)
print(r.stdout.strip()); assert r.returncode == 0, r.stderr
