#!/usr/bin/env python3
"""Render a cut list into finished picture, with ffmpeg doing the decoding, grading and encoding.

  python3 cut.py plan   cut.json                                   the timeline, and what looks wrong
  python3 cut.py frames cut.json --format wide --at 2 14.5 60      full-size stills of the finished picture
  python3 cut.py render cut.json --format wide [--only 3,4]        one file per shot, joined without re-encoding

The cut list format is in references/cutlist.md. In short: sources name files from the footage
ledger; shots run in order, each with an in point, a duration on screen, a speed, a framing
(centre x, centre y, zoom) that can move to a second framing, a grade, optional letterbox bars,
text, fades, and a dissolve into the next shot.

Pipeline per shot: ffmpeg decodes the source range with its prep (inverse telecine, deinterlace,
denoise), retimes it (frame blending when slowed) and applies the colour grade; Python places it
in the frame with sub-pixel accuracy (smooth moves, even on stills), mixes dissolves, draws bars,
text and fades; a second ffmpeg adds grain, glow and vignette and encodes. Each shot's file holds
its own dissolve into the next, so the files join with -c copy.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from dataclasses import dataclass, field

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from look import probe, IMAGE_EXT  # noqa: E402

PREP = {
    "none": "",
    "deinterlace": "yadif=deint=interlaced",
    "ivtc": "fieldmatch=combmatch=full,yadif=deint=interlaced,decimate",
    "decimate": "decimate",
}
MIX = {"ir": (0.95, 0.35, -0.30), "luma": (0.299, 0.587, 0.114), "red": (0.80, 0.25, -0.05),
       "green": (0.20, 0.90, -0.10), "blue": (0.10, 0.30, 0.60)}
POS = {"center": 0.5, "upper": 0.24, "lower": 0.76, "top": 0.12, "bottom": 0.885}


# ------------------------------------------------------------------ cut list

@dataclass
class Source:
    name: str
    path: str
    kind: str
    w: int
    h: int
    fps: float = 0.0
    duration: float = 0.0
    prep: str = "none"
    denoise: float = 0.0
    ledger: dict | None = None


@dataclass
class Shot:
    i: int
    d: dict
    src: Source | None
    n: int          # frames on screen
    dis: int        # frames dissolving into the next shot
    f0: int = 0     # first film frame

    def get(self, key, fmt, default=None):
        return self.d.get(f"{key}_{fmt}", self.d.get(key, default))


def load(path):
    base = os.path.dirname(os.path.abspath(path))
    cut = json.load(open(path))
    fps = float(cut.get("fps", 24))
    led_path = os.path.join(base, cut.get("footage", "footage/ledger.json"))
    ledger = {e["key"]: e for e in json.load(open(led_path))} if os.path.exists(led_path) else {}
    sources = {}
    for name, s in cut.get("sources", {}).items():
        entry = None
        if "key" in s:
            entry = ledger.get(s["key"])
            if not entry:
                sys.exit(f"source {name}: key {s['key']} is not in {led_path}")
            p = entry["file"]
            p = p if os.path.isabs(p) else os.path.join(base, p)
        else:
            p = s["file"] if os.path.isabs(s["file"]) else os.path.join(base, s["file"])
        if not os.path.exists(p):
            sys.exit(f"source {name}: {p} does not exist")
        info = probe(p)
        if info["kind"] == "image":
            sources[name] = Source(name, p, "image", info["width"], info["height"], ledger=entry)
        elif info["kind"] == "audio":
            sources[name] = Source(name, p, "audio", 0, 0, 0, info.get("duration", 0), ledger=entry)
        else:
            w, h = info["display"]
            sources[name] = Source(name, p, "video", w, h, info.get("fps", 0), info.get("duration", 0),
                                   s.get("prep", "none"), float(s.get("denoise", 0)), ledger=entry)
    if not cut.get("shots") or not 0 < fps <= 240:
        sys.exit("The cut needs shots and a valid frame rate.")
    shots, f = [], 0
    for i, d in enumerate(cut["shots"]):
        if "black" in d and "src" not in d:
            d = dict(d, dur=d["black"])
        src = sources.get(d.get("src")) if d.get("src") else None
        if d.get("src") and not src:
            sys.exit(f"shot {i + 1}: unknown source {d['src']}")
        if src is not None and src.kind == "audio":
            sys.exit(f"shot {i + 1}: {d['src']} is sound only; use it in the sound section")
        n = int(round(float(d["dur"]) * fps))
        dis = int(round(float(d.get("dissolve", 0)) * fps)) if i < len(cut["shots"]) - 1 else 0
        if n < 1 or dis < 0 or dis + (shots[-1].dis if shots else 0) >= n:
            sys.exit(f"Shot {i+1}: duration must exceed its combined dissolves.")
        if src is None and "black" not in d:
            sys.exit(f"Shot {i+1}: missing source. Use black for an intentional black card.")
        shots.append(Shot(i, d, src, n, dis))
    for i, s in enumerate(shots):
        s.f0 = f
        f += s.n - s.dis
    return cut, fps, sources, shots, base


# ------------------------------------------------------------------ grading (ffmpeg, at source size)

def grade_vf(name, o):
    o = o or {}
    vf = []
    if name in (None, "none"):
        pass
    elif name == "natural":
        vf.append(f"eq=saturation={o.get('sat', 0.92)}:contrast={o.get('contrast', 1.03)}")
    elif name in ("silver", "cyanotype", "sepia"):
        r, g, b = o.get("mix_rgb") or MIX[o.get("mix", "ir" if name == "silver" else "luma")]
        vf.append(f"colorchannelmixer=rr={r}:rg={g}:rb={b}:gr={r}:gg={g}:gb={b}:br={r}:bg={g}:bb={b}")
        if o.get("negative"):
            vf.append("negate")
        vf.append("curves=all='0/0.03 0.25/0.22 0.5/0.5 0.75/0.79 1/0.97'")
        if name == "cyanotype":
            vf.append("curves=r='0/0.02 0.5/0.20 1/0.82':g='0/0.08 0.5/0.40 1/0.93':b='0/0.22 0.5/0.62 1/0.98'")
        if name == "sepia":
            vf.append("curves=r='0/0.07 0.5/0.58 1/0.98':g='0/0.05 0.5/0.47 1/0.93':b='0/0.035 0.5/0.36 1/0.82'")
    elif name == "dye":
        vf.append(f"eq=saturation={o.get('sat', 0.65)}")
        vf.append("curves=r='0/0.06 0.5/0.60 1/0.985':g='0/0.034 0.5/0.42 1/0.945':b='0/0.046 0.5/0.39 1/0.84'")
    else:
        sys.exit(f"unknown grade {name}: use none, natural, silver, dye, sepia or cyanotype (or grade_opts.vf)")
    if name not in ("silver", "cyanotype", "sepia") and o.get("negative"):
        vf.append("negate")
    eq = []
    if "gamma" in o:
        eq.append(f"gamma={o['gamma']}")
    if "contrast" in o and name != "natural":
        eq.append(f"contrast={o['contrast']}")
    if "brightness" in o:
        eq.append(f"brightness={o['brightness']}")
    if eq:
        vf.append("eq=" + ":".join(eq))
    if o.get("vf"):
        vf.append(o["vf"])
    return vf


def levels_lut(lo, hi, gamma=1.0, floor=0.02, ceil=0.965):
    x = np.arange(256, dtype=np.float32) / 255.0
    y = np.clip((x - lo) / max(hi - lo, 1e-3), 0, 1) ** gamma
    y = floor + (ceil - floor) * y
    return np.clip(y * 255 + 0.5, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ reading a shot's frames

class Reader:
    """Yields the graded source frames of one shot, at film rate, from local frame `start`."""

    def __init__(self, shot: Shot, fps: float, look: dict):
        self.s, self.fps, self.k = shot, fps, 0
        d = shot.d
        self.still = None
        self.proc = None
        self.last = None
        src = shot.src
        gname = d.get("grade", look.get("grade", "natural"))
        gopts = dict(look.get("grade_opts", {}), **d.get("grade_opts", {}))
        vf_grade = grade_vf(gname, gopts)
        speed = float(d.get("speed", 1.0))
        if src is None:
            self.still = np.zeros((16, 16, 3), np.uint8)
            self.sw, self.sh = 16, 9
        elif src.kind == "image" or speed == 0:
            self.still = self._grab_still(src, d, vf_grade)
            self.sh, self.sw = self.still.shape[:2]
        else:
            self.sw, self.sh = src.w, src.h
            tin = float(d.get("in", 0))
            n_total = shot.n
            pre = 0.6 if src.prep in ("ivtc", "decimate") else 0.0
            ss = max(0.0, tin - pre)
            pre = tin - ss
            chain = []
            if PREP.get(src.prep):
                chain.append(PREP[src.prep])
            chain.append(f"scale={self.sw}:{self.sh}:flags=lanczos,setsar=1")
            if src.denoise:
                dn = src.denoise
                chain.append(f"hqdn3d={dn}:{dn}:{dn * 2.5}:{dn * 2.5}")
            chain.append(f"trim=start={pre:.4f},setpts=PTS-STARTPTS")
            if d.get("reverse"):
                chain.append(f"trim=duration={n_total / fps * speed:.6f},reverse,setpts=PTS-STARTPTS")
            chain.append(f"setpts=PTS/{speed}")
            blend = d.get("blend", speed < 0.999)
            if blend and speed < 0.999:
                chain.append(f"minterpolate=fps={fps}:mi_mode=blend")
            else:
                chain.append(f"fps={fps}")
            chain += vf_grade
            cmd = ["ffmpeg", "-v", "error", "-ss", f"{ss:.4f}", "-i", src.path, "-t", f"{n_total / fps + 1:.3f}",
                   "-an", "-vf", ",".join(chain), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10 ** 7)
            self.fsize = self.sw * self.sh * 3
        self.lut = self._levels(d, look, gopts)

    def _grab_still(self, src, d, vf_grade):
        if src.kind == "image":
            cmd = ["ffmpeg", "-v", "error", "-i", src.path]
            pre = []
        else:
            cmd = ["ffmpeg", "-v", "error", "-ss", f"{float(d.get('in', 0)):.3f}", "-i", src.path]
            pre = [PREP[src.prep]] if PREP.get(src.prep) else []
            pre.append(f"scale={src.w}:{src.h}:flags=lanczos,setsar=1")
        chain = pre + vf_grade + ["format=bgr24"]
        out = subprocess.run(cmd + ["-frames:v", "1", "-vf", ",".join(chain), "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True).stdout
        img = cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_COLOR) if out else None
        if img is None:
            sys.exit(f"could not read a frame from {src.path}")
        big = max(img.shape[:2])
        if big > 5760:  # a 50-megapixel scan: keep 3x headroom over 1080p-4K framing, drop the rest once
            f = 5760 / big
            img = cv2.resize(img, (int(img.shape[1] * f), int(img.shape[0] * f)), interpolation=cv2.INTER_AREA)
        return img

    def _levels(self, d, look, gopts):
        lv = d.get("levels", look.get("levels"))
        if lv in (None, False):
            return None
        if lv == "auto":
            samples = []
            if self.still is not None:
                samples = [self.still]
            else:
                # sample the decoded frames at three points of the shot without disturbing the stream
                tin, sp = float(self.s.d.get("in", 0)), float(self.s.d.get("speed", 1.0))
                for frac in (0.15, 0.5, 0.85):
                    t = tin + frac * self.s.n / self.fps * sp
                    img = self._grab_still(self.s.src, dict(self.s.d, **{"in": t}),
                                           grade_vf(self.s.d.get("grade", look.get("grade", "natural")), gopts))
                    samples.append(img)
            Y = np.concatenate([cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).ravel() for x in samples])
            lo, hi = np.percentile(Y, [0.5, 99.7]) / 255.0
            return levels_lut(float(lo), float(hi))
        lo, hi = lv[0], lv[1]
        g = lv[2] if len(lv) > 2 else 1.0
        return levels_lut(lo, hi, g)

    def _read_raw(self):
        b = self.proc.stdout.read(self.fsize)
        if len(b) < self.fsize:
            return None
        return np.frombuffer(b, np.uint8).reshape(self.sh, self.sw, 3)

    def next(self):
        if self.still is not None:
            img = self.still
        else:
            img = self._read_raw()
            if img is None:
                if self.last is None:
                    sys.exit(f"shot {self.s.i + 1}: no frames came out of {self.s.src.path} at in={self.s.d.get('in')}")
                img = self.last  # source ran out: hold the last frame (plan warns about this)
            self.last = img
        self.k += 1
        return cv2.LUT(img, self.lut) if self.lut is not None else img

    def close(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()


# ------------------------------------------------------------------ geometry, bars, text

def ease(p, kind):
    p = min(max(p, 0.0), 1.0)
    if kind == "linear":
        return p
    if kind == "in":
        return p * p
    if kind == "out":
        return 1 - (1 - p) ** 2
    return p * p * (3 - 2 * p)  # inout


def crop_rect(sw, sh, aspect, cx, cy, z):
    if sw / sh > aspect:
        h = sh
        w = sh * aspect
    else:
        w = sw
        h = sw / aspect
    w, h = w / z, h / z
    x = min(max(cx * sw - w / 2, 0), sw - w)
    y = min(max(cy * sh - h / 2, 0), sh - h)
    return x, y, w, h


def place(img, W, H, box, dx=0.0, dy=0.0):
    sh, sw = img.shape[:2]
    x, y, w, h = crop_rect(sw, sh, W / H, *box)
    s = W / w
    M = np.float32([[s, 0, -x * s + dx], [0, s, -y * s + dy]])
    interp = cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA
    return cv2.warpAffine(img, M, (W, H), flags=interp, borderMode=cv2.BORDER_REFLECT)


def bars_mask(frame, aspect):
    if not aspect:
        return frame
    H, W = frame.shape[:2]
    if aspect > W / H:
        vis = W / aspect
        b = (H - vis) / 2
        top, bot = int(math.floor(b)), int(math.ceil(H - b))
        frame[:top] = 0
        frame[bot:] = 0
        # soft edge on the boundary row, so the bar edge doesn't stair-step while it moves
        f = b - top
        if 0 < top < H and f > 0:
            frame[top] = (frame[top] * (1 - f)).astype(np.uint8)
            frame[bot - 1] = (frame[bot - 1] * (1 - f)).astype(np.uint8)
    elif aspect < W / H:
        vis = H * aspect
        b = int(round((W - vis) / 2))
        frame[:, :b] = 0
        frame[:, W - b:] = 0
    return frame


_FONT_DIRS = [os.path.join(HERE, "..", "assets", "fonts"), "/usr/share/fonts/opentype/inter",
              os.path.expanduser("~/Library/Fonts"), "/Library/Fonts"]
_font_cache = {}


def font(weight, size):
    from PIL import ImageFont
    key = (weight, size)
    if key in _font_cache:
        return _font_cache[key]
    for d in _FONT_DIRS:
        for name in (f"Inter-{weight}.otf", f"Inter-{weight}.ttf", "Inter-Regular.otf"):
            p = os.path.join(d, name)
            if os.path.exists(p):
                _font_cache[key] = ImageFont.truetype(p, size)
                return _font_cache[key]
    for p in ("/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            _font_cache[key] = ImageFont.truetype(p, size)
            return _font_cache[key]
    _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


_text_cache = {}


def text_mask(say, size, weight, tracking):
    from PIL import Image, ImageDraw
    key = (say, size, weight, tracking)
    if key in _text_cache:
        return _text_cache[key]
    f = font(weight, size)
    lines = say.split("\n")
    asc, desc = f.getmetrics()
    lh = int(round((asc + desc) * 1.22))

    def width(line):
        return int(sum(f.getlength(c) for c in line) + tracking * size * max(len(line) - 1, 0)) if tracking else int(f.getlength(line))
    Wm = max(width(l) for l in lines) + 8
    Hm = lh * len(lines) + 8
    im = Image.new("L", (Wm, Hm), 0)
    dr = ImageDraw.Draw(im)
    for j, line in enumerate(lines):
        x = (Wm - width(line)) / 2
        y = 4 + j * lh
        if tracking:
            for c in line:
                dr.text((x, y), c, font=f, fill=255)
                x += f.getlength(c) + tracking * size
        else:
            dr.text((x, y), line, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255.0
    _text_cache[key] = (a, asc + 4)
    return _text_cache[key]


def shade(frame, a, x0, y0, size, strength):
    """Darken a soft halo around the letters so a light line reads over light or busy picture."""
    H, W = frame.shape[:2]
    r = max(4, int(size * 0.8))
    m = np.pad(a.astype(np.float32), r)
    k = max(3, int(size * 0.14) * 2 + 1)
    m = cv2.dilate(m, np.ones((k, k), np.uint8))
    m = cv2.GaussianBlur(m, (0, 0), max(1.0, size * 0.32))
    m = np.clip(m * 1.8, 0, 1) * strength
    X0, Y0 = x0 - r, y0 - r
    xs, ys, xe, ye = max(0, X0), max(0, Y0), min(W, X0 + m.shape[1]), min(H, Y0 + m.shape[0])
    if xe <= xs or ye <= ys:
        return
    sub = m[ys - Y0:ye - Y0, xs - X0:xe - X0][..., None]
    frame[ys:ye, xs:xe] = (frame[ys:ye, xs:xe].astype(np.float32) * (1 - sub)).astype(np.uint8)


def draw_text(frame, t_local, items, shadow=0.0):
    H, W = frame.shape[:2]
    for it in items or []:
        at, dur = float(it.get("at", 0)), float(it.get("dur", 3))
        fade = float(it.get("fade", 0.5))
        if not (at <= t_local < at + dur):
            continue
        u = t_local - at
        alpha = min(1.0, u / fade if fade else 1.0, (dur - u) / fade if fade else 1.0)
        size = int(round(H * float(it.get("size", 0.045)) if it.get("size", 0.045) < 1 else it["size"]))
        a, base = text_mask(it["say"], size, it.get("weight", "Regular"), float(it.get("tracking", 0)))
        pos = it.get("pos", "lower")
        cx, cy = (pos if isinstance(pos, list) else (0.5, POS.get(pos, 0.76)))
        h, w = a.shape
        x0 = int(round(cx * W - w / 2))
        y0 = int(round(cy * H - h / 2))
        xs, ys, xe, ye = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
        if xe <= xs or ye <= ys:
            continue
        sh = float(it.get("shadow", shadow))
        if sh > 0:
            shade(frame, a, x0, y0, size, sh * alpha)
        sub = a[ys - y0:ye - y0, xs - x0:xe - x0][..., None] * alpha
        col = np.array(it.get("color", [232, 232, 228]), np.float32)[::-1]  # given as RGB
        roi = frame[ys:ye, xs:xe].astype(np.float32)
        frame[ys:ye, xs:xe] = (roi * (1 - sub) + col * sub).astype(np.uint8)
    return frame


def smooth_noise(f, seed, rate=0.35):
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 2 * np.pi, 4)
    fr = rng.uniform(0.6, 1.6, 4) * rate
    return float(np.sum(np.sin(f * fr + ph)) / 2.0)


def compose(shot: Shot, reader: Reader, fmt, W, H, fps, look, k, film_f):
    """Local frame k of a shot, finished except for the encoder's grain and vignette."""
    d = shot.d
    img = reader.next()
    p = ease(k / max(shot.n - 1, 1), shot.get("ease", fmt, "inout"))
    fr = shot.get("frame", fmt, [0.5, 0.5, 1.0])
    to = shot.get("to", fmt, None)
    if to is None and shot.src is not None and (shot.src.kind == "image" or float(d.get("speed", 1)) == 0):
        to = [fr[0], fr[1], fr[2] * float(look.get("still_push", 1.05))]  # stills always breathe a little
    box = [a + (b - a) * p for a, b in zip(fr, to)] if to else fr
    weave = float(look.get("weave", 0))
    dx = weave * smooth_noise(film_f, 11) if weave else 0.0
    dy = weave * smooth_noise(film_f, 23) if weave else 0.0
    out = place(img, W, H, box, dx, dy) if shot.src is not None else np.zeros((H, W, 3), np.uint8)
    t = k / fps
    gain = 1.0
    fi, fo = float(d.get("fade_in", 0)), float(d.get("fade_out", 0))
    if fi and t < fi:
        gain *= ease(t / fi, "inout")
    dur = shot.n / fps
    if fo and t > dur - fo:
        gain *= ease((dur - t) / fo, "inout")
    fl = float(look.get("flicker", 0))
    if fl:
        gain *= 1.0 + fl * smooth_noise(film_f, 37, 1.7)
    if abs(gain - 1.0) > 1e-3:
        out = cv2.convertScaleAbs(out, alpha=gain)
    b0 = shot.get("bars", fmt, look.get(f"bars_{fmt}", look.get("bars")))
    b1 = shot.get("bars_to", fmt, None)
    if f"bars_to_{fmt}" in d or "bars_to" in d:   # null is meaningful: open to the full frame
        full = W / H
        a0 = b0 or full
        a1 = b1 or full
        w0, w1 = d.get("bars_when", [0.0, 1.0])
        pb = ease((k / max(shot.n - 1, 1) - w0) / max(w1 - w0, 1e-6), "inout")
        aspect = a0 + (a1 - a0) * pb
    else:
        aspect = b0
    out = bars_mask(out, aspect)
    return draw_text(out, t, shot.get("text", fmt, []), float(look.get("text_shadow", 0.0)))


def mix(a, b, alpha):
    return cv2.addWeighted(a, 1 - alpha, b, alpha, 0)


# ------------------------------------------------------------------ encoding

def look_vf(look, W, H):
    """The finishing chain on the whole frame: glow (in RGB), then luma-only grain and vignette."""
    glow = float(look.get("glow", 0))
    g = float(look.get("grain", 0.35))
    v = float(look.get("vignette", 0.25))
    parts = ["format=yuv420p"]
    if g > 0:
        parts.append(f"noise=c0s={g * 14:.1f}:c0f=t")
    if v > 0:
        parts.append(f"vignette=angle={0.15 + 0.55 * v:.3f}")
    if glow > 0:
        sigma = max(4, W / 160)
        return ("format=gbrp,split[a][b];[b]curves=all='0/0 0.72/0 1/1',gblur=sigma=%.1f,colorchannelmixer=rr=1:gg=0.62:bb=0.38[h];"
                "[a][h]blend=all_mode=screen:all_opacity=%.2f,%s" % (sigma, min(glow, 1.0), ",".join(parts)))
    return ",".join(parts)


def encoder(out_path, W, H, fps, look, crf, maxrate):
    vf = look_vf(look, W, H)
    flag = "-filter_complex" if ";" in vf else "-vf"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", flag, vf, "-c:v", "libx264", "-preset", look.get("preset", "veryfast"), "-crf", str(crf),
           "-maxrate", maxrate, "-bufsize", f"{int(float(maxrate.rstrip('M')) * 2)}M",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(fps), "-an", out_path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=10 ** 7)


# ------------------------------------------------------------------ commands

def fmt_size(cut, fmt):
    sizes = cut.get("formats", {"wide": [1920, 1080]})
    if fmt not in sizes:
        sys.exit(f"format {fmt} is not in the cut list's formats: {list(sizes)}")
    return sizes[fmt]


def cmd_plan(cut, fps, sources, shots, base):
    total = shots[-1].f0 + shots[-1].n
    print(f"{cut.get('title', 'untitled')}: {len(shots)} shots, {total / fps:.2f}s at {fps:g} fps; formats {list(cut.get('formats', {'wide': 0}))}")
    warn = []
    for s in shots:
        d = s.d
        sp = float(d.get("speed", 1))
        name = d.get("name", "")
        if s.src is None:
            what = "black"
        elif s.src.kind == "image":
            what = f"{s.src.name} (still)"
        else:
            tin = float(d.get("in", 0))
            span = s.n / fps * sp
            what = f"{s.src.name} {tin:.2f}→{tin + span:.2f} ×{sp:g}"
            if tin + span > s.src.duration + 0.05:
                warn.append(f"shot {s.i + 1}: needs the source to {tin + span:.2f}s but it ends at {s.src.duration:.2f}s (last frame will hold)")
        dis = f" ⤳{s.dis / fps:.2f}" if s.dis else ""
        print(f"{s.i + 1:>3}. {s.f0 / fps:7.2f}–{(s.f0 + s.n) / fps:7.2f}  {what:<38}{dis}  {name}")
        if s.dis and (s.dis >= s.n or (s.i + 1 < len(shots) and s.dis >= shots[s.i + 1].n)):
            warn.append(f"shot {s.i + 1}: the dissolve is as long as a shot it joins")
        for t in d.get("text", []) or []:
            words = len(t["say"].split())
            need = 1.2 + 0.3 * words
            if float(t.get("dur", 3)) < need:
                warn.append(f"shot {s.i + 1}: \"{t['say'][:30]}\" is on for {t.get('dur', 3)}s; {words} words read in about {need:.1f}s")
    for src in sources.values():
        if src.ledger is None and not cut["sources"][src.name].get("made"):
            warn.append(f"source {src.name} is a bare file, not from the ledger: check.py rights will flag it")
    target = cut.get("length")
    if target and abs(total / fps - float(target)) > 0.5:
        warn.append(f"length is {total / fps:.2f}s, the brief says {target}s")
    for w in warn:
        print("  ! " + w)


def render_segment(shots, i, fmt, W, H, fps, look, path, crf, maxrate):
    s = shots[i]
    start = shots[i - 1].dis if i > 0 else 0
    nxt = shots[i + 1] if s.dis and i + 1 < len(shots) else None
    ra = Reader(s, fps, look)
    for _ in range(start):  # these frames were drawn in the previous file, inside its dissolve
        ra.next()
    rb = Reader(nxt, fps, look) if nxt else None
    enc = encoder(path + ".tmp.mp4", W, H, fps, look, crf, maxrate)
    try:
        for k in range(start, s.n):
            film_f = s.f0 + k
            fa = compose(s, ra, fmt, W, H, fps, look, k, film_f)
            if rb is not None and k >= s.n - s.dis:
                j = k - (s.n - s.dis)
                fb = compose(nxt, rb, fmt, W, H, fps, look, j, film_f)
                fa = mix(fa, fb, ease((j + 1) / (s.dis + 1), "inout"))
            enc.stdin.write(fa.tobytes())
        enc.stdin.close()
        if enc.wait() != 0:
            sys.exit(f"encoder failed on shot {i + 1}")
    finally:
        ra.close()
        if rb:
            rb.close()
    os.replace(path + ".tmp.mp4", path)


def cmd_render(cut, fps, sources, shots, base, fmt, only, crf, maxrate, outdir):
    W, H = fmt_size(cut, fmt)
    look = dict(cut.get("look", {}))
    outdir = outdir or os.path.join(base, "render", fmt)
    os.makedirs(outdir, exist_ok=True)
    want = set(only) if only else set(range(1, len(shots) + 1))
    files = []
    for s in shots:
        p = os.path.join(outdir, f"{s.i + 1:03d}.mp4")
        files.append(p)
        if (s.i + 1) in want or not os.path.exists(p):
            print(f"shot {s.i + 1}/{len(shots)}  {s.d.get('name', '')}", flush=True)
            render_segment(shots, s.i, fmt, W, H, fps, look, p, crf, maxrate)
    lst = os.path.join(outdir, "join.txt")
    with open(lst, "w") as f:
        for p in files:
            f.write("file '" + os.path.basename(p) + "'\n")
    pic = os.path.join(base, f"picture_{fmt}.mp4")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                        "-movflags", "+faststart", pic + ".tmp.mp4"])
    if r.returncode:
        sys.exit("joining the shot files failed")
    os.replace(pic + ".tmp.mp4", pic)
    total = shots[-1].f0 + shots[-1].n
    print(f"{pic}: {total / fps:.2f}s, {W}x{H}")


def cmd_frames(cut, fps, sources, shots, base, fmt, times, outdir):
    W, H = fmt_size(cut, fmt)
    look = dict(cut.get("look", {}))
    outdir = outdir or os.path.join(base, "frames", fmt)
    os.makedirs(outdir, exist_ok=True)
    for t in times:
        f = int(round(t * fps))
        covering = [s for s in shots if s.f0 <= f < s.f0 + s.n]
        if not covering:
            print(f"{t}: past the end")
            continue
        layers = []
        for s in covering:
            k = f - s.f0
            d = dict(s.d)
            sp = float(d.get("speed", 1))
            if s.src is not None and s.src.kind == "video" and sp != 0:
                # decode just this frame: move the in point instead of reading up to it
                d = dict(d, **{"in": float(d.get("in", 0)) + (k / fps) * sp if not d.get("reverse") else float(d.get("in", 0)) + (s.n - k) / fps * sp})
            single = Shot(s.i, d, s.src, s.n, s.dis, s.f0)
            r = Reader(single, fps, look)
            r.next = (lambda rr=r, img=None: _first_frame(rr))  # noqa: E731
            layers.append((s, compose(single, r, fmt, W, H, fps, look, k, f)))
            r.close()
        img = layers[0][1]
        if len(layers) == 2:
            s0 = layers[0][0]
            j = f - (s0.f0 + s0.n - s0.dis)
            img = mix(img, layers[1][1], ease((j + 1) / (s0.dis + 1), "inout"))
        # run the same encoder look on the still so grain, glow and vignette show
        vf = look_vf(look, W, H)
        flag = "-filter_complex" if ";" in vf else "-vf"
        p = os.path.join(outdir, f"{fmt}_{t:07.2f}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-i", "-",
                        flag, vf, "-frames:v", "1", "-q:v", "2", p], input=img.tobytes())
        print(p)


def _first_frame(r):
    if r.still is not None:
        img = r.still
    else:
        img = r._read_raw()
        if img is None:
            sys.exit(f"no frame at shot {r.s.i + 1}'s in point {r.s.d.get('in')}")
    return cv2.LUT(img, r.lut) if r.lut is not None else img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("plan", "frames", "render"))
    ap.add_argument("cut")
    ap.add_argument("--format", default="wide")
    ap.add_argument("--at", nargs="*", type=float, default=[])
    ap.add_argument("--only", default="", help="shot numbers to re-render, e.g. 3,4 (others are reused if present)")
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--maxrate", default="20M")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cut, fps, sources, shots, base = load(a.cut)
    if a.cmd == "plan":
        cmd_plan(cut, fps, sources, shots, base)
    elif a.cmd == "frames":
        cmd_frames(cut, fps, sources, shots, base, a.format, a.at, a.out)
    else:
        only = [int(x) for x in a.only.split(",") if x.strip()]
        cmd_render(cut, fps, sources, shots, base, a.format, only, a.crf, a.maxrate, a.out)


if __name__ == "__main__":
    main()
