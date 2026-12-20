"""HUD azul do canal, desenhado com Pillow direto sobre cada quadro (1080x1920)."""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLUE = (46, 134, 255)
BLUE_L = (130, 195, 255)
BLUE_D = (6, 18, 44)
WHITE = (236, 246, 255)
YEL = (255, 214, 10)
BLACK = (0, 0, 0)

DEJAVU = "/usr/share/fonts/truetype/dejavu/"
FONT_FILES = {
    "pix": ["PressStart2P-Regular.ttf", DEJAVU + "DejaVuSansMono-Bold.ttf"],
    "hud": ["Rajdhani-Bold.ttf", "Rajdhani-SemiBold.ttf", DEJAVU + "DejaVuSansCondensed-Bold.ttf", DEJAVU + "DejaVuSans-Bold.ttf"],
}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def col(c, a=1.0):
    return (c[0], c[1], c[2], int(255 * clamp(a)))


class Hud:
    def __init__(self, tl, fontdir=None):
        self.tl = tl
        self.fontdir = fontdir or os.path.join(ROOT, "fonts")
        self._fonts = {}
        self.pix_ok = os.path.exists(os.path.join(self.fontdir, FONT_FILES["pix"][0]))

    # ---------- utilidades
    def font(self, kind, size):
        key = (kind, size)
        if key not in self._fonts:
            f = None
            for name in FONT_FILES[kind]:
                p = name if os.path.isabs(name) else os.path.join(self.fontdir, name)
                if os.path.exists(p):
                    f = ImageFont.truetype(p, size)
                    break
            self._fonts[key] = f or ImageFont.load_default()
        return self._fonts[key]

    @staticmethod
    def lerp_keys(keys, t, default=0.0):
        """keys = [[tempo, valor], ...] -> valor interpolado (suavizado)."""
        if not keys:
            return default
        if t <= keys[0][0]:
            return keys[0][1]
        for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
            if t <= t1:
                return v0 + (v1 - v0) * smooth((t - t0) / max(1e-6, t1 - t0))
        return keys[-1][1]

    @staticmethod
    def state_at(keys, t):
        cur, since = keys[0][1], keys[0][0]
        for tk, v in keys:
            if tk <= t:
                if v != cur:
                    since = tk
                cur = v
        return cur, since

    def box(self, d, x, y, w, h, a, border=BLUE, fill=BLUE_D, fa=0.80, bw=2):
        d.rectangle([x, y, x + w, y + h], fill=col(fill, fa * a), outline=col(border, a), width=bw)
        for cx, cy in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
            d.rectangle([cx - 5, cy - 5, cx + 5, cy + 5], fill=col(border, a))

    def text(self, d, xy, s, kind, size, fill, a=1.0, anchor="la", stroke=0, sfill=BLACK):
        d.text(xy, s, font=self.font(kind, size), fill=col(fill, a), anchor=anchor,
               stroke_width=stroke, stroke_fill=col(sfill, a))

    def fit(self, d, s, kind, size, maxw):
        while size > 12 and d.textlength(s, font=self.font(kind, size)) > maxw:
            size -= 2
        return size

    @staticmethod
    def alpha(ev, t):
        lt = t - ev["start"]
        return min(smooth(lt / 0.18), smooth((ev["end"] - t) / 0.12))

    # ---------- elementos
    def draw_top(self, d, t):
        cur = self.tl["top"][0]
        for s in self.tl["top"]:
            if s["abs"] <= t + 1e-6:
                cur = s
        self.box(d, 32, 112, 430, 124, 1.0)
        self.text(d, (56, 126), cur["name"], "hud", 40, WHITE)
        self.text(d, (438, 130), cur["lv"], "hud", 34, YEL, anchor="ra")
        for i, (lab, v, c) in enumerate((("HP", cur["hp"], BLUE), ("ARM", cur["arm"], BLUE_L))):
            y = 178 + i * 26
            self.text(d, (56, y - 4), lab, "hud", 20, BLUE_L)
            d.rectangle([116, y, 438, y + 12], fill=col((20, 40, 80), 0.9))
            d.rectangle([116, y, 116 + int(322 * v), y + 12], fill=col(c, 1.0))
        self.box(d, 700, 112, 348, 56, 1.0)
        self.text(d, (874, 140), cur["era"], "hud", 30, WHITE, anchor="mm")

    def draw_chat(self, d, ev, t, a, dy):
        lines = ev["lines"]
        x, y = 72, 288 + dy
        h = 92 + len(lines) * 54
        self.box(d, x, y, 936, h, a)
        self.text(d, (x + 26, y + 20), "CHAT DO SERVIDOR", "hud", 26, BLUE_L, a)
        for i, ln in enumerate(lines):
            lt = t - ln["abs"]
            if lt < 0:
                continue
            la = a * smooth(lt / 0.12)
            ty = y + 64 + i * 54
            if ln.get("kind") == "sys":
                self.text(d, (x + 26, ty), ln["text"], "hud", 34, BLUE_L, la)
            else:
                n = ln["who"] + ":"
                self.text(d, (x + 26, ty), n, "hud", 34, BLUE_L, la)
                wn = d.textlength(n, font=self.font("hud", 34))
                self.text(d, (x + 26 + wn + 12, ty), ln["text"], "hud", 34, WHITE, la)

    def draw_banner(self, d, ev, t, a, dy):
        x, y = 72, 288 + dy
        self.box(d, x, y, 936, 214, a)
        self.text(d, (540, y + 34), ev["kicker"], "hud", 28, BLUE_L, a, anchor="mm")
        size = self.fit(d, ev["title"], "pix", 56, 860)
        self.text(d, (540, y + 104), ev["title"], "pix", size, WHITE, a, anchor="mm")
        sub = ""
        for s in ev["subs"]:
            if s["abs"] <= t + 1e-6:
                sub = s["text"]
        size = self.fit(d, sub, "hud", 34, 860)
        self.text(d, (540, y + 170), sub, "hud", size, YEL, a, anchor="mm")

    def draw_panel(self, d, ev, t, a, dy):
        x, y = 72, 288 + dy
        rows = ev["rows"]
        h = 150 + len(rows) * 58
        self.box(d, x, y, 640, h, a)
        self.text(d, (x + 24, y + 18), ev["title"], "hud", 26, BLUE_L, a)
        bar = ev["bar"]
        v = clamp(self.lerp_keys(bar["abs"], t, bar["abs"][0][1]))
        self.text(d, (x + 24, y + 58), bar["label"], "hud", 28, WHITE, a)
        self.text(d, (x + 616, y + 58), f"{int(round(v * 100))}%", "hud", 28, YEL, a, anchor="ra")
        d.rectangle([x + 24, y + 98, x + 616, y + 110], fill=col((20, 40, 80), 0.9 * a))
        d.rectangle([x + 24, y + 98, x + 24 + int(592 * v), y + 110], fill=col(BLUE, a))
        for i, r in enumerate(rows):
            ry = y + 132 + i * 58
            state, since = self.state_at(r["abs"], t)
            hl = 0 <= t - since < 1.1 and since > ev["start"]
            self.text(d, (x + 24, ry + 6), r["label"], "hud", 30, YEL if hl else WHITE, a)
            cw, ch = 104, 40
            cx = x + 616 - cw
            if state == "ON":
                d.rectangle([cx, ry, cx + cw, ry + ch], fill=col((40, 140, 255), a), outline=col(BLUE_L, a), width=2)
                self.text(d, (cx + cw / 2, ry + ch / 2), "ON", "hud", 26, WHITE, a, anchor="mm")
            else:
                d.rectangle([cx, ry, cx + cw, ry + ch], fill=col((10, 26, 60), 0.9 * a), outline=col(YEL if hl else BLUE, a), width=2)
                self.text(d, (cx + cw / 2, ry + ch / 2), state, "hud", 26, BLUE_L, a, anchor="mm")

    def draw_dica(self, d, ev, t, a, dy):
        x, y = 72, 288 + dy
        self.box(d, x, y, 936, 206, a)
        self.text(d, (x + 26, y + 20), ev["q"], "hud", 32, BLUE_L, a)
        self.text(d, (x + 910, y + 20), f"DICA {ev['n']}/3", "hud", 32, YEL, a, anchor="ra")
        for i in range(3):
            sx = x + 26 + i * 44
            if i < ev["n"]:
                d.rectangle([sx, y + 74, sx + 30, y + 104], fill=col(BLUE, a), outline=col(BLUE_L, a), width=2)
            else:
                d.rectangle([sx, y + 74, sx + 30, y + 104], outline=col(BLUE, a), width=2)
        size = self.fit(d, ev["hint"], "pix", 38, 880)
        self.text(d, (540, y + 150), ev["hint"], "pix", size, WHITE, a, anchor="mm")

    def draw_timeline(self, d, ev, t, a):
        x0, x1, y = 140, 940, 1744
        self.text(d, (540, y - 44), ev["label"], "hud", 28, BLUE_L, a, anchor="mm")
        d.rectangle([x0, y - 2, x1, y + 2], fill=col(BLUE, a))
        n = len(ev["nodes"])
        v = clamp(self.lerp_keys(ev["marks_abs"], t, 0.0))
        for i, lab in enumerate(ev["nodes"]):
            nx = x0 + (x1 - x0) * i / (n - 1)
            on = v >= i / (n - 1) - 1e-6
            d.ellipse([nx - 12, y - 12, nx + 12, y + 12], fill=col(BLUE if on else BLUE_D, a), outline=col(BLUE_L, a), width=3)
            self.text(d, (nx, y + 40), lab, "hud", 26, WHITE if on else BLUE_L, a, anchor="mm")
        mx = x0 + (x1 - x0) * v
        d.ellipse([mx - 18, y - 18, mx + 18, y + 18], fill=col(YEL, a), outline=col(WHITE, a), width=3)

    def draw_legend(self, d, ev, t, a, dy):
        x, y = 72, 330 + dy
        self.box(d, x, y, 936, 560, a, border=YEL, bw=4)
        self.text(d, (540, y + 52), ev["kicker"], "hud", 34, YEL, a, anchor="mm")
        size = self.fit(d, ev["title"], "pix", 84, 860)
        self.text(d, (540, y + 150), ev["title"], "pix", size, WHITE, a, anchor="mm")
        for i, chip in enumerate(ev["chips"]):
            cx = x + 40 + (i % 2) * 436
            cy = y + 250 + (i // 2) * 110
            ca = a * smooth((t - ev["start"] - 0.25 - 0.18 * i) / 0.15)
            d.rectangle([cx, cy, cx + 420, cy + 80], fill=col((10, 30, 70), 0.9 * ca), outline=col(BLUE_L, ca), width=3)
            size = self.fit(d, chip, "hud", 36, 390)
            self.text(d, (cx + 210, cy + 40), chip, "hud", size, WHITE, ca, anchor="mm")

    def draw_caption(self, d, t):
        cap = None
        for c in self.tl["captions"]:
            if c["start"] - 0.02 <= t < c["end"]:
                cap = c
        if not cap:
            return
        words = [(w["w"].upper(), w["key"]) for w in cap["words"]]
        txt = " ".join(w for w, _ in words)
        size = self.fit(d, txt, "pix", 58, 960)
        f = self.font("pix", size)
        sp = d.textlength(" ", font=f)
        total = sum(d.textlength(w, font=f) for w, _ in words) + sp * (len(words) - 1)
        x = 540 - total / 2
        y = 1290
        for w, key in words:
            d.text((x, y), w, font=f, fill=col(YEL if key else WHITE), anchor="lm", stroke_width=8, stroke_fill=col(BLACK))
            x += d.textlength(w, font=f) + sp

    # ---------- quadro
    def draw(self, img, t):
        d = ImageDraw.Draw(img, "RGBA")
        self.draw_top(d, t)
        for ev in self.tl["hud"]:
            if not (ev["start"] <= t < ev["end"]):
                continue
            a = self.alpha(ev, t)
            dy = int((1 - a) * -18)
            ty = ev["type"]
            if ty == "chat":
                self.draw_chat(d, ev, t, a, dy)
            elif ty == "banner":
                self.draw_banner(d, ev, t, a, dy)
            elif ty == "panel":
                self.draw_panel(d, ev, t, a, dy)
            elif ty == "dica":
                self.draw_dica(d, ev, t, a, dy)
            elif ty == "timeline":
                self.draw_timeline(d, ev, t, a)
            elif ty == "legend":
                self.draw_legend(d, ev, t, a, dy)
        self.draw_caption(d, t)
        return img
