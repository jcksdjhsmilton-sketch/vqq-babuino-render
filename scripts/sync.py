#!/usr/bin/env python3
"""Gera out/timeline.json (frases, palavras, shots, HUD, legendas) e out/chunks.json.

Com MP3/WAV do ElevenLabs: corta silêncio/respiração e sincroniza pelo áudio real.
Sem áudio: estima ~3 palavras/s (serve para teste e preview).
"""
import argparse, json, math, os, re, subprocess, sys, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
BYTES_FRAME = 4  # 16-bit estéreo
GAP_SENT = 0.12  # pausa entre frases (já sem respiração)
GAP_INTRA = 0.07
PAD = 0.03


def strip_stars(t):
    return t.replace("*", "")


def parse_keys(text):
    """'Você tem a *bunda vermelha*.' -> [(palavra, key)]"""
    out, key, after_star = [], False, False
    for part in re.split(r"(\*)", text):
        if part == "*":
            key = not key
            after_star = True
            continue
        toks = part.split()
        if toks and part[0] not in " \t" and out and after_star and not re.search(r"\w", toks[0]):
            out[-1] = (out[-1][0] + toks[0], out[-1][1])  # pontuação colada na palavra anterior
            toks = toks[1:]
        for w in toks:
            out.append((w, key))
        after_star = False
    return out


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe_duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path])
    return float(r.stdout.strip())


def detect_speech(path, dur):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-af", "silencedetect=noise=-38dB:d=0.07", "-f", "null", "-"])
    sil, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            sil.append((start, min(dur, float(m.group(1)))))
            start = None
    if start is not None:
        sil.append((start, dur))
    speech, cur = [], 0.0
    for s, e in sil:
        if s - cur >= 0.05:
            speech.append((cur, s))
        cur = max(cur, e)
    if dur - cur >= 0.05:
        speech.append((cur, dur))
    return speech


def weights(words):
    return [max(2, len(re.sub(r"\W", "", w))) + (2 if w[-1] in ",:;" else 0) for w, _ in words]


def spread_words(words, spans, t_extra_end=None):
    """Distribui as palavras ao longo dos trechos de fala (spans = [(ini, fim)])."""
    wt = weights(words)
    tot = float(sum(wt))
    total_speech = sum(e - s for s, e in spans)

    def at(frac):  # fração 0..1 -> tempo
        x = frac * total_speech
        for s, e in spans:
            if x <= e - s + 1e-9:
                return s + x
            x -= e - s
        return spans[-1][1]

    out, acc = [], 0.0
    for (w, key), k in zip(words, wt):
        a, b = acc / tot, (acc + k) / tot
        out.append({"w": w, "key": key, "start": round(at(a), 3), "end": round(at(b), 3)})
        acc += k
    return out


def align(speech, wts):
    """Divide os trechos de fala em len(wts) grupos consecutivos (um por frase).
    Custo: diferença entre a duração de fala do grupo e a esperada (proporcional ao tamanho do texto),
    só aceitando fronteiras em pausas >= min_gap. Retorna owner[i] (índice da frase de cada trecho) ou None."""
    n, m = len(wts), len(speech)
    dur = [e - s for s, e in speech]
    total = sum(dur)
    exp = [total * w / float(sum(wts)) for w in wts]
    pre = [0.0]
    for d in dur:
        pre.append(pre[-1] + d)
    for min_gap in (0.25, 0.15, 0.0):
        INF = float("inf")
        f = [[INF] * (m + 1) for _ in range(n + 1)]
        back = [[-1] * (m + 1) for _ in range(n + 1)]
        f[0][0] = 0.0
        for k in range(1, n + 1):
            for i in range(k, m + 1):
                for j in range(k - 1, i):
                    if f[k - 1][j] == INF:
                        continue
                    gap = (speech[j][0] - speech[j - 1][1]) if j > 0 else 1.0
                    if j > 0 and gap < min_gap:
                        continue
                    dg = pre[i] - pre[j]
                    e = max(exp[k - 1], 0.6)
                    c = f[k - 1][j] + ((dg - exp[k - 1]) / e) ** 2 - 0.5 * min(gap, 0.8)
                    if c < f[k][i]:
                        f[k][i], back[k][i] = c, j
        if f[n][m] < INF:
            owner, i = [0] * m, m
            for k in range(n, 0, -1):
                j = back[k][i]
                for t in range(j, i):
                    owner[t] = k - 1
                i = j
            return owner
    return None


def build_audio_timeline(rot, audio, outdir):
    sents = rot["sentences"]
    n = len(sents)
    dur = probe_duration(audio)
    speech = detect_speech(audio, dur)
    if not speech:
        raise SystemExit("Não achei fala no áudio.")
    wav = os.path.join(outdir, "_raw.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", audio, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", wav], check=True)
    with wave.open(wav, "rb") as w:
        raw = w.readframes(w.getnframes())

    mode = "gaps"
    owner = align(speech, [sum(weights(parse_keys(x["text"]))) for x in sents]) if len(speech) >= n else None
    if owner is None:
        mode = "proporcional"
        a, b = speech[0][0], speech[-1][1]
        speech = [(a, b)]
        owner = [0]

    # monta o áudio sem respiração
    chunks, cur_t, placed = [], 0.0, []
    for i, (s, e) in enumerate(speech):
        prev_gap = (s - speech[i - 1][1]) if i else 1.0
        next_gap = (speech[i + 1][0] - e) if i + 1 < len(speech) else 1.0
        ps, pe = min(PAD, prev_gap / 2), min(PAD, next_gap / 2)
        if i:
            gap = GAP_SENT if owner[i] != owner[i - 1] else GAP_INTRA
            chunks.append(b"\x00" * (int(gap * SR) * BYTES_FRAME))
            cur_t += int(gap * SR) / SR
        # Nunca use índice negativo: no primeiro trecho, o padding anterior
        # ultrapassa o início do arquivo e um slice negativo descartaria o
        # gancho inteiro ("Você tem a bunda vermelha").
        start_t = max(0.0, s - ps)
        end_t = min(dur, e + pe)
        i0, i1 = int(start_t * SR) * BYTES_FRAME, int(end_t * SR) * BYTES_FRAME
        chunks.append(raw[i0:i1])
        speech_offset = s - start_t
        placed.append((cur_t + speech_offset, cur_t + speech_offset + (e - s), owner[i]))
        cur_t += (i1 - i0) / BYTES_FRAME / SR
    out_wav = os.path.join(outdir, "audio_sync.wav")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(chunks))
    os.remove(wav)

    res = []
    if mode == "gaps":
        for k, sd in enumerate(sents):
            spans = [(a, b) for a, b, o in placed if o == k]
            res.append(spans)
    else:
        a, b, _ = placed[0]
        wt = [sum(weights(parse_keys(s["text"]))) for s in sents]
        tot, acc = float(sum(wt)), 0.0
        for k in range(n):
            res.append([(a + (b - a) * acc / tot, a + (b - a) * (acc + wt[k]) / tot)])
            acc += wt[k]
    return res, os.path.basename(out_wav), mode


def build_estimated(rot):
    res, t = [], 0.0
    for s in rot["sentences"]:
        k = len(parse_keys(s["text"]))
        d = max(0.7, k * 0.33)
        res.append([(t, t + d)])
        t += d + GAP_SENT
    return res


def make_captions(sentences):
    caps = []
    for s in sentences:
        cur = []
        for w in s["words"]:
            txt = " ".join(x["w"] for x in cur + [w])
            joined_key = bool(cur) and w["key"] and cur[-1]["key"] and len(txt) <= 22
            if cur and not joined_key and (len(txt) > 16 or len(cur) >= 4 or (w["key"] and not cur[-1]["key"] and len(cur) >= 2)):
                caps.append(cur); cur = []
            cur.append(w)
        if cur:
            caps.append(cur)
    out = []
    for i, c in enumerate(caps):
        start = c[0]["start"]
        end = c[-1]["end"]
        if i + 1 < len(caps) and 0 < caps[i + 1][0]["start"] - end < 0.25:
            end = caps[i + 1][0]["start"]
        out.append({"start": round(start, 3), "end": round(end + 0.05, 3), "words": c})
    return out


def resolve(spec, ev_start, st, en):
    if "at" in spec:
        return st[spec["at"]] + spec.get("dt", 0.0)
    if "atend" in spec:
        return en[spec["atend"]] + spec.get("dt", 0.0)
    return ev_start + spec.get("t", 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    ap.add_argument("--chunk", type=int, default=60)
    ap.add_argument("--texto", action="store_true", help="só escreve roteiro/elevenlabs.txt")
    a = ap.parse_args()
    rot = json.load(open(os.path.join(ROOT, "roteiro", "roteiro.json"), encoding="utf-8"))

    if a.texto:
        lines = [strip_stars(s.get("tts", s["text"])) for s in rot["sentences"]]
        with open(os.path.join(ROOT, "roteiro", "elevenlabs.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("ok elevenlabs.txt")
        return

    os.makedirs(a.out, exist_ok=True)
    audio_name, mode = None, "estimado"
    if a.audio and os.path.exists(a.audio):
        spans, audio_name, mode = build_audio_timeline(rot, a.audio, a.out)
    else:
        spans = build_estimated(rot)

    sents, st, en = [], {}, {}
    for sd, sp in zip(rot["sentences"], spans):
        words = spread_words(parse_keys(sd["text"]), sp)
        item = {"id": sd["id"], "text": strip_stars(sd["text"]), "start": round(sp[0][0], 3), "end": round(sp[-1][1], 3), "words": words}
        sents.append(item); st[sd["id"]] = item["start"]; en[sd["id"]] = item["end"]

    duration = round(sents[-1]["end"] + rot.get("tail", 0.15), 3)
    fps = rot["fps"]
    frames = int(math.ceil(duration * fps))

    shots = []
    for i, sh in enumerate(rot["shots"]):
        s0 = 0.0 if i == 0 else st[sh["a"]]
        shots.append({"id": sh["id"], "start": round(s0, 3), "a": sh["a"], "b": sh["b"]})
    for i, sh in enumerate(shots):
        sh["end"] = shots[i + 1]["start"] if i + 1 < len(shots) else duration

    hud = []
    for ev in rot["hud"]:
        e = dict(ev)
        e["start"] = round(st[ev["a"]], 3)
        e["end"] = round(en[ev["b"]] + 0.12, 3)
        hud.append(e)
    # resolve tempos internos
    for e in hud:
        t0 = e["start"]
        for ln in e.get("lines", []):
            ln["abs"] = round(t0 + ln["t"], 3)
        for sb in e.get("subs", []):
            sb["abs"] = round(resolve(sb, t0, st, en), 3)
        if "bar" in e:
            e["bar"]["abs"] = [[round(resolve(sp, t0, st, en), 3), v] for sp, v in e["bar"]["values"]]
        for r in e.get("rows", []):
            r["abs"] = [[round(resolve(sp, t0, st, en), 3), v] for sp, v in r["keys"]]
        if "marks" in e:
            e["marks_abs"] = [[round(resolve(sp, t0, st, en), 3), v] for sp, v in e["marks"]]
    top = [dict(t, abs=round(st[t["at"]], 3)) for t in rot["top"]]
    top[0]["abs"] = 0.0

    tl = {
        "fps": fps, "duration": duration, "frames": frames, "audio": audio_name, "sync": mode,
        "sentences": sents, "shots": shots, "hud": hud, "top": top, "captions": make_captions(sents),
    }
    with open(os.path.join(a.out, "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(tl, f, ensure_ascii=False, indent=1)
    chunks = [{"i": i, "start": s, "end": min(frames - 1, s + a.chunk - 1)} for i, s in enumerate(range(0, frames, a.chunk))]
    with open(os.path.join(a.out, "chunks.json"), "w") as f:
        json.dump(chunks, f)
    print(f"sync={mode} duração={duration:.2f}s frames={frames} chunks={len(chunks)} palavras={sum(len(s['words']) for s in sents)}")


if __name__ == "__main__":
    main()
