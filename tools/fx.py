"""The effects rack for hype.py: camera moves, hits, looks, textures and type, all drawn frame by frame in code.

Two kinds of effect:
  MOVES  move the camera. Each takes the context and an amount and returns {z: zoom, x/y: shift (share of the frame),
         r: degrees}. Moves add up, and fast ones get real motion blur.
  FX     change the pixels: fn(img, c, amt) -> img. img is RGB uint8.

The context c for a frame:
  c.t edit time   c.u time inside the shot   c.d shot length   c.h seconds since the shot's hit (negative before it)
  c.b seconds since the last beat   c.n beat number   c.beat seconds per beat   c.W c.H   c.f frame number
  c.rng a repeatable random generator   c.accent the brand accent (RGB)   c.past earlier frames   c.mask() the subject

WRITE YOUR OWN: put a file in my-studio/fx/ with a dict FX = {"name": fn} and / or MOVES = {"name": fn}. It is loaded
automatically and can be used in any hype.json or look. This is the place for a look nobody else has.
"""
import importlib.util
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from _common import STUDIO  # noqa: E402

ease = lambda x: 0.0 if x <= 0 else 1.0 if x >= 1 else x * x * (3 - 2 * x)  # noqa: E731
decay = lambda x, k: math.exp(-k * x) if x >= 0 else 0.0  # noqa: E731


def wob(t, f, seed):
    """Smooth, repeatable noise in -1..1."""
    return .55 * math.sin(t * f * 6.283 + seed * 1.7) + .3 * math.sin(t * f * 11.9 + seed * 5.1) + .15 * math.sin(t * f * 23.7 + seed)


# ---------------------------------------------------------------- camera moves
def _shake(c, a):
    k = a * decay(c.h, 5.5)
    return {'x': .028 * k * wob(c.t, 11, 1), 'y': .022 * k * wob(c.t, 13, 2), 'r': 1.7 * k * wob(c.t, 9, 3), 'z': .03 * k}


def _rumble(c, a):                      # the strain before the hit
    k = a * (ease(1 + c.h / 1.2) if c.h < 0 else decay(c.h, 9))
    return {'x': .006 * k * wob(c.t, 14, 4), 'y': .006 * k * wob(c.t, 17, 5), 'z': .012 * k}


MOVES = {
    'punch': lambda c, a: {'z': .20 * a * decay(c.h, 7)},
    'pulse': lambda c, a: {'z': .055 * a * decay(c.b, 9)},
    'shake': _shake,
    'rumble': _rumble,
    'handheld': lambda c, a: {'x': .006 * a * wob(c.t, .6, 6), 'y': .006 * a * wob(c.t, .5, 7), 'r': .5 * a * wob(c.t, .4, 8), 'z': .02 * a},
    'push': lambda c, a: {'z': .13 * a * c.u / c.d},
    'pull': lambda c, a: {'z': .13 * a * (1 - c.u / c.d)},
    'tilt': lambda c, a: {'r': 2.6 * a * (1 if c.k % 2 else -1) * (1 - c.u / c.d), 'z': .07 * a},
    'drift': lambda c, a: {'x': .035 * a * (c.u / c.d - .5) * (1 if c.k % 2 else -1), 'z': .06 * a},
    'swing': lambda c, a: {'r': 3 * a * math.sin(c.n * math.pi) + 3.2 * a * (1 if c.n % 2 else -1) * decay(c.b, 6), 'z': .08 * a},
    'stomp': lambda c, a: {'y': .03 * a * decay(c.b, 14), 'z': .03 * a},
    # transitions in (first moments of the shot) and out (last moments)
    'whip-in': lambda c, a: {'x': (1.0 if c.k % 2 else -1.0) * a * (1 - ease(c.u / .20)) ** 2 * .9},
    'whip-out': lambda c, a: {'x': (1.0 if c.k % 2 else -1.0) * a * ease(1 - (c.d - c.u) / .14) ** 2 * .7},
    'whip-up': lambda c, a: {'y': a * (1 - ease(c.u / .20)) ** 2 * .8},
    'zoom-in': lambda c, a: {'z': 1.5 * a * (1 - ease(c.u / .22)) ** 2.5},
    'zoom-out': lambda c, a: {'z': 1.8 * a * ease(1 - (c.d - c.u) / .16) ** 2},
    'slam-in': lambda c, a: {'z': .5 * a * decay(c.u, 16), 'r': 2.5 * a * decay(c.u, 14) * (1 if c.k % 2 else -1)},
    'spin-in': lambda c, a: {'r': 95 * a * (1 - ease(c.u / .24)) ** 2.4, 'z': .6 * a * (1 - ease(c.u / .24))},
    'drop-in': lambda c, a: {'y': -.7 * a * decay(c.u, 9) * math.cos(c.u * 22)},
}


# ---------------------------------------------------------------- pixels
def burst(img, k):
    """A flash like a real one: light floods the bright parts first, so blacks stay black instead of turning to fog."""
    if k < .01:
        return img
    x = img.astype(np.float32)
    lift = np.clip(x.max(2, keepdims=True) / 70, 0, 1)     # deep shadows get less, so their noise isn't blown up
    x = x * (1 + 4.5 * k * lift) + 255 * .8 * k ** 3 + 24 * k
    return np.clip(x, 0, 255).astype(np.uint8)


def mixc(img, col, a):
    a = max(0.0, min(1.0, a))
    if a <= .003:
        return img
    return cv2.addWeighted(img, 1 - a, np.full_like(img, col), a, 0)


def small(img, k=4):
    return cv2.resize(img, (img.shape[1] // k, img.shape[0] // k), interpolation=cv2.INTER_AREA)


def big(img, like):
    return cv2.resize(img, (like.shape[1], like.shape[0]), interpolation=cv2.INTER_LINEAR)


def gray3(img):
    return cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)


def rgbsplit(img, c, a, when=None):
    k = a * (decay(c.h, 6) if when is None else when)
    d = int(img.shape[1] * .018 * k)
    if d < 1:
        return img
    out = img.copy()
    out[:, d:, 0] = img[:, :-d, 0]
    out[:, :-d, 2] = img[:, d:, 2]
    return out


def glow(img, c, a, when=1.0):
    s = small(img, 6)
    hot = cv2.subtract(s, np.full_like(s, 120))
    b = cv2.GaussianBlur(hot, (0, 0), s.shape[1] * .035)
    return cv2.addWeighted(img, 1, big(b, img), 1.1 * a * when, 0)


def radial(img, c, a, when=None):
    """Zoom blur from the centre."""
    k = a * (decay(c.h, 8) if when is None else when)
    if k < .04:
        return img
    h, w = img.shape[:2]
    acc = small(img, 2).astype(np.float32)
    sh, sw = acc.shape[:2]
    base = acc.copy()
    for i in range(1, 6):
        z = 1 + .035 * k * i
        M = np.float32([[z, 0, sw / 2 * (1 - z)], [0, z, sh / 2 * (1 - z)]])
        acc += cv2.warpAffine(base, M, (sw, sh), borderMode=cv2.BORDER_REFLECT)
    y, x = np.mgrid[0:sh, 0:sw]
    m = np.clip(np.hypot((x - sw / 2) / sw, (y - sh / 2) / sh) * 2.6 - .25, 0, 1).astype(np.float32)[..., None]
    b = big(np.clip(acc / 6, 0, 255).astype(np.uint8), img)
    return cv2.convertScaleAbs(img * (1 - big(m, img)[..., None]) + b * big(m, img)[..., None])


def ink(img, c, a):
    """Two-tone comic print: hard black shapes on paper or the accent colour."""
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    g = cv2.GaussianBlur(cv2.createCLAHE(3.0, (6, 6)).apply(g), (0, 0), 2.2)
    e = cv2.dilate(cv2.Canny(small(g, 2), 45, 120), np.ones((3, 3), np.uint8))
    e = cv2.GaussianBlur(cv2.resize(e, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_CUBIC), (0, 0), 1.6)
    t = float(np.median(g))
    m = np.clip((g.astype(np.float32) - t * 1.12) / 9 + .5, 0, 1)
    m *= 1 - .9 * np.clip((e.astype(np.float32) - 95) / 60, 0, 1)
    paper = np.array(c.accent if c.fxarg != 'paper' else (240, 234, 222), np.float32)
    out = (m[..., None] * paper).astype(np.uint8)
    return cv2.addWeighted(img, 1 - a, out, a, 0) if a < 1 else out


def halftone(img, c, a):
    h, w = img.shape[:2]
    p = max(6, w // 108)
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    s = (np.sin((x + y) * math.pi / p) * np.sin((x - y) * math.pi / p) + 1) * 127
    dots = ((g.astype(np.float32) * 1.15 > s) * 255).astype(np.uint8)
    o = cv2.merge([dots] * 3)
    return cv2.addWeighted(img, 1 - .6 * a, cv2.multiply(img, o, scale=1 / 255), .6 * a, 0)


def neon(img, c, a, when=1.0):
    """Glowing outlines in the accent colour over a darkened picture."""
    k = a * when
    if k < .03:
        return img
    g = cv2.GaussianBlur(cv2.cvtColor(small(img, 2), cv2.COLOR_RGB2GRAY), (0, 0), 1.6)
    e = cv2.dilate(cv2.Canny(g, 45, 120), np.ones((3, 3), np.uint8))
    col = np.zeros((*e.shape, 3), np.uint8)
    col[e > 0] = c.accent
    halo = cv2.GaussianBlur(col, (0, 0), 7)
    line = big(cv2.add(cv2.add(col, halo), halo), img)
    return cv2.add(cv2.convertScaleAbs(img, alpha=1 - .55 * k), cv2.convertScaleAbs(line, alpha=k))


def echo(img, c, a):
    """Ghost trail: earlier frames burn through the bright parts."""
    out = img
    for q, g in ((3, .55), (6, .38), (9, .24)):
        if len(c.past) >= q and c.past[-q].shape == img.shape:
            out = cv2.max(out, cv2.convertScaleAbs(c.past[-q], alpha=g * a))
    return out


def glitch(img, c, a, when=None):
    k = a * (max(decay(c.h, 7), .9 * (c.u < .10)) if when is None else when)
    if k < .06:
        return img
    r, out = c.rng, img.copy()
    h, w = img.shape[:2]
    for _ in range(int(14 * k)):
        y, bh = int(r.integers(0, h - 8)), int(r.integers(4, max(5, int(h * .06))))
        out[y:y + bh] = np.roll(img[y:y + bh], int(r.normal(0, .09 * w * k)), axis=1)
    for _ in range(int(5 * k)):
        y, x = int(r.integers(0, h - 60)), int(r.integers(0, w - 60))
        out[y:y + int(r.integers(8, 50)), x:x + int(r.integers(40, w // 3)), int(r.integers(0, 3))] = 255
    return rgbsplit(out, c, 1.4 * a, k)


def vhs(img, c, a):
    h, w = img.shape[:2]
    y = cv2.cvtColor(img, cv2.COLOR_RGB2YCrCb)
    ch = cv2.blur(cv2.resize(y[..., 1:], (w // 6, h // 2)), (9, 1))
    ch = np.roll(cv2.resize(ch, (w, h)), int(w * .009), axis=1)
    y = np.dstack([cv2.GaussianBlur(y[..., 0], (0, 0), sigmaX=1.5, sigmaY=.3), ch])
    o = cv2.cvtColor(y.astype(np.uint8), cv2.COLOR_YCrCb2RGB)
    rows = (np.sin(np.arange(h) * .013 + c.t * 9) * 1.6 + c.rng.normal(0, .8, h)).astype(np.int32)
    band_ = int((c.t * .23 % 1.25) * h)
    rows[max(0, band_ - 26):band_] += c.rng.integers(-26, 26)
    ix = (np.arange(w)[None] + rows[:, None]) % w
    o = np.take_along_axis(o, ix[..., None].repeat(3, 2), 1)
    o[::3] = (o[::3] * .86).astype(np.uint8)
    n = cv2.resize(c.rng.normal(0, 13 * a, (h // 2, w // 2)).astype(np.float32), (w, h))
    return cv2.convertScaleAbs(o.astype(np.float32) * .93 + n[..., None] + 12)


def burn(img, c, a, when=None):
    """Film burn / light leak sweeping through a cut."""
    k = a * (max(0, 1 - c.u / .35, 1 - (c.d - c.u) / .16) if when is None else when)
    if k < .03:
        return img
    h, w = img.shape[0] // 8, img.shape[1] // 8
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w, y / h
    q = c.k * 1.7
    f = np.exp(-((x - (.1 + .8 * ((c.u * 2.2 + q) % 1))) / .34) ** 2 - ((y - .5 - .35 * math.sin(q)) / .55) ** 2)
    f += .6 * np.exp(-((x - .95 + .2 * math.sin(q * 3)) / .2) ** 2)
    m = np.clip(f * 1.5 * k, 0, 1.4)[..., None]
    leak = np.clip(m * np.array([255, 120, 34], np.float32) + np.clip(m - .75, 0, 1) * np.array([0, 190, 210], np.float32), 0, 255)
    return cv2.add(img, big(leak.astype(np.uint8), img))


def grain(img, c, a):
    h, w = img.shape[:2]
    if getattr(c.S, 'grain', None) is None or c.S.grain.shape[1:] != (h, w):
        r = np.random.default_rng(5)
        c.S.grain = np.stack([cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), .8) for _ in range(5)]) * 14
    n = np.roll(c.S.grain[c.f % 5], (c.f * 37 % h, c.f * 91 % w), (0, 1)) * a
    pos = cv2.convertScaleAbs(np.clip(n, 0, 255))
    neg = cv2.convertScaleAbs(np.clip(-n, 0, 255))
    return cv2.subtract(cv2.add(img, cv2.merge([pos] * 3)), cv2.merge([neg] * 3))


def dust(img, c, a):
    r, out = np.random.default_rng(c.f // 2 * 7 + 3), img.copy()
    h, w = img.shape[:2]
    for _ in range(int(r.poisson(5 * a))):
        x, y = int(r.integers(0, w)), int(r.integers(0, h))
        cv2.ellipse(out, (x, y), (int(r.integers(1, 5)), int(r.integers(1, 9))), float(r.integers(0, 180)), 0, 360, (225, 220, 210), -1, cv2.LINE_AA)
    if r.random() < .16 * a:
        x = int(r.integers(0, w))
        cv2.line(out, (x, 0), (x + int(r.integers(-14, 14)), h), (205, 200, 190), 1, cv2.LINE_AA)
    return out


def vignette(img, c, a):
    k = (img.shape[:2], round(a, 2))
    if getattr(c.S, 'vig_k', None) != k:
        h, w = img.shape[:2]
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.hypot((x / w - .5) * 1.25, (y / h - .5))
        m = 1 - np.clip((d - .30) / .5, 0, 1) ** 1.6 * .75 * a
        c.S.vig, c.S.vig_k = cv2.merge([(m * 255).astype(np.uint8)] * 3), k
    return cv2.multiply(img, c.S.vig, scale=1 / 255)


def mirror(img, c, a):
    h, w = img.shape[:2]
    q = img[:, w // 4:w // 4 + w // 2]
    return np.hstack([q, q[:, ::-1]])[:, :w]


def tile(img, c, a):
    """The picture jumps to a grid of itself: 2x2, then 3x3 on the next beat."""
    h, w = img.shape[:2]
    n = 2 + (c.n % 2)
    s = cv2.resize(img, (w // n + 1, h // n + 1), interpolation=cv2.INTER_AREA)
    return np.tile(s, (n, n, 1))[:h, :w]


def panels(img, c, a):
    """Three stacked slices of the same moment, a few frames apart."""
    h, w = img.shape[:2]
    out = img.copy()
    for i, lag in ((0, 8), (2, 4)):
        src = c.past[-lag] if len(c.past) >= lag and c.past[-lag].shape == img.shape else img
        src = cv2.resize(src, (int(w * 1.0), int(h * 1.0)))
        a0, a1 = i * h // 3, (i + 1) * h // 3
        out[a0:a1] = src[h // 3:h // 3 + (a1 - a0)]
    for i in (1, 2):
        out[i * h // 3 - 3:i * h // 3 + 3] = 8
    return out


def thermal(img, c, a):
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), (0, 0), 3)
    m = cv2.cvtColor(cv2.applyColorMap(cv2.equalizeHist(g), cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB)
    return cv2.addWeighted(img, 1 - a, m, a, 0)


def cutout(img, c, a):
    """The freeze-frame sticker: subject in full colour with a clean outline, world behind it turned to print."""
    m = c.mask()
    if m is None:
        return ink(img, c, 1.0)
    h, w = img.shape[:2]
    th = max(4, w // 90)
    hard = (m > 110).astype(np.uint8) * 255
    hard = cv2.morphologyEx(hard, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    line = cv2.GaussianBlur(cv2.dilate(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * th + 1,) * 2)), (0, 0), 1.2)
    bg = ink(cv2.convertScaleAbs(img, alpha=.75), c, 1.0)
    pop = 1 + .10 * a * decay(c.h, 5) + .035 * a * min(1, max(0, c.h))
    M = np.float32([[pop, 0, w / 2 * (1 - pop)], [0, pop, h * .55 * (1 - pop)]])
    wa = lambda q: cv2.warpAffine(q, M, (w, h), borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
    lm, sm, fg = wa(line), wa(cv2.GaussianBlur(hard, (0, 0), 1.4)), wa(cv2.convertScaleAbs(img, alpha=1.12, beta=6))
    out = comp(bg, np.full_like(img, 250), lm)
    return comp(out, fg, sm)


def comp(under, over, m):
    m3 = cv2.merge([m] * 3)
    return cv2.add(cv2.multiply(over, m3, scale=1 / 255), cv2.multiply(under, cv2.bitwise_not(m3), scale=1 / 255))


def isolate(img, c, a):
    """Everything but the subject falls into the dark (or goes black and white)."""
    m = c.mask()
    if m is None:
        return vignette(img, c, 1.3 * a)
    return comp(cv2.addWeighted(img, 1 - .8 * a, gray3(img), .16 * a, 0), img, cv2.GaussianBlur(m, (0, 0), 6))


FX = {
    # on the hit
    'flash': lambda i, c, a: burst(i, min(1, a) * decay(c.h, 15)),
    'blackout': lambda i, c, a: mixc(i, 0, a * (1 if -.09 < c.h < 0 else 0)),
    'invert': lambda i, c, a: cv2.bitwise_not(i) if 0 <= c.h < .07 * a else i,
    'strobe': lambda i, c, a: mixc(i, 255 if int(c.h * 15) % 2 == 0 else 0, .85 * a) if 0 <= c.h < .30 else i,
    'rgb': rgbsplit,
    'radial': radial,
    'glitch': glitch,
    'bw-hit': lambda i, c, a: gray3(i) if c.h < 0 else i,
    'red-hit': lambda i, c, a: cv2.addWeighted(i, 1, cv2.merge([cv2.cvtColor(i, cv2.COLOR_RGB2GRAY)] + [np.zeros(i.shape[:2], np.uint8)] * 2), .9 * a * decay(c.h, 4), 0),
    'neon-hit': lambda i, c, a: neon(i, c, a, decay(c.h, 3.2)),
    'glow-hit': lambda i, c, a: glow(i, c, 1.6 * a, decay(c.h, 4)),
    'cutout': lambda i, c, a: cutout(i, c, a) if c.h >= 0 else i,
    'ink-hit': lambda i, c, a: ink(i, c, 1.0) if 0 <= c.h < .24 * a else i,
    # the whole shot
    'ink': ink, 'halftone': halftone, 'neon': neon, 'echo': echo, 'mirror': mirror, 'tile': tile, 'panels': panels,
    'thermal': thermal, 'glow': glow, 'isolate': isolate, 'burn': burn,
    'bw': lambda i, c, a: cv2.addWeighted(i, 1 - a, gray3(i), a, 0),
    'beatflash': lambda i, c, a: burst(i, .22 * a * decay(c.b, 16)),
    'fade-in': lambda i, c, a: mixc(i, 0, 1 - ease(c.u / (.5 * a))),
    'fade-out': lambda i, c, a: mixc(i, 0, ease(1 - (c.d - c.u) / (.5 * a))),
    # textures, for the whole edit
    'grain': grain, 'dust': dust, 'vhs': vhs, 'vignette': vignette,
}


# ---------------------------------------------------------------- grades: (contrast points, saturation, shadow tint, highlight tint)
GRADES = {
    'none':    None,
    'iron':    ([(0, 0), (40, 16), (128, 118), (205, 226), (255, 255)], .62, (-4, 2, 8), (6, 3, -4)),
    'blood':   ([(0, 0), (48, 14), (128, 116), (200, 226), (255, 255)], .70, (10, -5, -4), (12, -2, -8)),
    'bleach':  ([(0, 4), (45, 24), (128, 136), (200, 238), (255, 255)], .42, (0, 2, 4), (4, 4, 0)),
    'teal':    ([(0, 6), (60, 48), (128, 126), (200, 212), (255, 250)], .95, (-10, 4, 14), (14, 5, -12)),
    'night':   ([(0, 2), (60, 40), (128, 120), (200, 218), (255, 255)], 1.12, (-6, -2, 20), (8, -4, 14)),
    'gold':    ([(0, 8), (60, 56), (128, 134), (200, 212), (255, 250)], 1.02, (6, 2, -6), (14, 7, -14)),
    'film':    ([(0, 16), (60, 62), (128, 132), (200, 206), (255, 242)], .88, (2, 5, 8), (10, 6, -6)),
    'clean':   ([(0, 0), (60, 56), (128, 134), (200, 212), (255, 255)], 1.08, (0, 0, 0), (0, 0, 0)),
    'punchy':  ([(0, 0), (56, 40), (128, 132), (200, 222), (255, 255)], 1.32, (0, 0, 4), (4, 2, 0)),
    'mono':    ([(0, 0), (48, 20), (128, 122), (200, 228), (255, 255)], 0.0, (0, 0, 0), (0, 0, 0)),
    'tape':    ([(0, 26), (60, 72), (128, 134), (200, 200), (255, 232)], .80, (10, 0, 14), (10, 4, -10)),
}


def grader(name, strength=1.0):
    g = GRADES.get(name or 'none')
    if not g:
        return lambda i: i
    pts, sat, lo, hi = g
    x = np.arange(256)
    base = np.interp(x, *zip(*pts))
    u = x / 255
    lut = np.stack([np.clip(x + strength * (base - x + lo[k] * (1 - u) ** 2 * (u > .01) + hi[k] * u ** 1.5), 0, 255) for k in range(3)], -1)
    lut = lut.astype(np.uint8)[None]
    s = 1 + strength * (sat - 1)
    L = np.array([.299, .587, .114])
    M = (np.eye(3) * s + np.ones((3, 1)) * L * (1 - s)).astype(np.float32)
    return lambda i: cv2.LUT(cv2.transform(i, M), lut)


# ---------------------------------------------------------------- your own effects
def load_custom():
    d = STUDIO / 'fx'
    for f in sorted(d.glob('*.py')) if d.exists() else []:
        spec = importlib.util.spec_from_file_location(f'myfx_{f.stem}', f)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        FX.update(getattr(m, 'FX', {}))
        MOVES.update(getattr(m, 'MOVES', {}))
        GRADES.update(getattr(m, 'GRADES', {}))


load_custom()
