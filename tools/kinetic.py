"""Moving type for hype.py: words that slam, stack, hide behind the subject, count up, or type themselves.

A title in hype.json:
  {"text": "ONE MORE", "at": 6.9, "dur": 1.2, "style": "slam", "behind": true, "y": "auto", "size": 1.0, "color": "#fff",
   "font": "captions"}
Styles: slam (big, lands hard) · stack (outlined copies above and below, the middle one solid) · words (one word per
beat) · type (typewriter) · tag (small, wide-spaced, with a line) · count (rolls up to the number in the text, e.g.
"225 LB") · tally (just a big number that punches in: use one title per rep) · wide (cinema title, letters breathe apart).
The words are the user's. Never invent a weight, a rep count, a name or a claim.
"""
import functools
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from _common import FONTS, ROOT, brand_or_empty, die

STYLES = ['slam', 'stack', 'words', 'type', 'tag', 'count', 'tally', 'wide']


@functools.lru_cache
def font_path(role):
    f = brand_or_empty().get('fonts', {}).get(role)
    if f and (ROOT / f['file']).exists():
        return str(ROOT / f['file'])
    for p in (ROOT / role if role else None, FONTS / 'Anton-Regular.ttf', *sorted(FONTS.glob('*.ttf'))):
        if p and p.is_file():
            return str(p)
    die('no fonts yet: run tools/fetch_fonts.py')


@functools.lru_cache(64)
def _font(role, px):
    return ImageFont.truetype(font_path(role), max(8, int(px)))


def rgb(h, default=(255, 255, 255)):
    if not h:
        return default
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


@functools.lru_cache(96)
def layer(text, role, px, fill, stroke=0, outline_only=False, track=0.0, maxw=None):
    """Text as an RGBA array, tight. Shrinks to fit maxw."""
    f = _font(role, px)
    gap = int(px * track)

    def width(ft, g):
        return max(sum(ft.getlength(ch) + g for ch in ln) - g if g else ft.getlength(ln) for ln in text.split('\n'))
    if maxw and width(f, gap) > maxw:
        px = px * maxw / width(f, gap)
        f, gap = _font(role, px), int(px * track)
    lines = text.split('\n')
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * .92)
    pad = stroke + 10
    W, H = int(width(f, gap)) + 2 * pad, lh * len(lines) + 2 * pad
    im = Image.new('RGBA', (W, H), (*fill, 0) if not outline_only else (*fill, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = pad + (W - 2 * pad - (sum(f.getlength(c) + gap for c in ln) - gap if gap else f.getlength(ln))) / 2
        for part in (ln if gap else [ln]):
            if outline_only:
                d.text((x, pad + i * lh), part, font=f, fill=(0, 0, 0, 0), stroke_width=max(2, stroke), stroke_fill=(*fill, 255))
                d.text((x, pad + i * lh), part, font=f, fill=(*fill, 0))
            else:
                d.text((x, pad + i * lh), part, font=f, fill=(*fill, 255), stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += f.getlength(part) + gap
    a = np.array(im)
    ys = np.where(a[..., 3].any(1))[0]
    return a[ys[0]:ys[-1] + 1] if len(ys) else a


def paste(img, lay, cx, cy, scale=1.0, alpha=1.0, rot=0.0, hold=None):
    """Alpha-blend a layer centred at cx, cy. hold: a mask (0-255) of what stays IN FRONT of it (the subject)."""
    if alpha <= .01 or scale <= .02:
        return img
    h, w = lay.shape[:2]
    H, W = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
    bw, bh = int(w * scale + abs(rot) * h * scale * .02) + 4, int(h * scale + abs(rot) * w * scale * .02) + 4
    M[0, 2] += bw / 2 - w / 2
    M[1, 2] += bh / 2 - h / 2
    lay = cv2.warpAffine(lay, M, (bw, bh), flags=cv2.INTER_LINEAR if scale > .7 else cv2.INTER_AREA)
    x, y = int(cx - bw / 2), int(cy - bh / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + bw), min(H, y + bh)
    if x1 <= x0 or y1 <= y0:
        return img
    lay = lay[y0 - y:y1 - y, x0 - x:x1 - x]
    a = lay[..., 3].astype(np.float32) / 255 * alpha
    if hold is not None:
        a = a * (1 - hold[y0:y1, x0:x1].astype(np.float32) / 255)
    a = a[..., None]
    out = img.copy()
    out[y0:y1, x0:x1] = (out[y0:y1, x0:x1] * (1 - a) + lay[..., :3] * a).astype(np.uint8)
    return out


def shade(img, lay, cx, cy, scale, alpha, hold):
    """A soft dark halo so white type reads on a bright gym window."""
    s = np.zeros((lay.shape[0] // 4 + 40, lay.shape[1] // 4 + 40, 4), np.uint8)
    s[20:20 + lay.shape[0] // 4, 20:20 + lay.shape[1] // 4, 3] = cv2.resize(lay[..., 3], (lay.shape[1] // 4, lay.shape[0] // 4))
    s = cv2.GaussianBlur(s, (0, 0), 9)
    return paste(img, s, cx, cy, 4 * scale, .55 * alpha, 0, hold)


def draw(img, tl, c, mask=None):
    """Draw one title on the frame at edit time c.t."""
    H, W = img.shape[:2]
    u = c.t - tl['at']
    if u < 0 or u >= tl['dur']:
        return img
    left = tl['dur'] - u
    st, text = tl.get('style', 'slam'), tl['text']
    if tl.get('upper', st not in ('type', 'wide') or None) is not False and st != 'type':
        text = text.upper()
    role = tl.get('font', 'captions')
    col = rgb(tl.get('color'))
    acc = tuple(int(v) for v in c.accent)
    y = tl.get('y', 'auto')
    if y == 'auto':                                       # behind a person: high enough that the head only covers the feet
        y = tl.get('_y')                                  # of the letters. Otherwise: a safe upper-middle line
        if y is None:
            y = .70 if st == 'tag' else .30
            if tl.get('behind') and mask is not None:
                rows = np.where((mask > 127).mean(1) > .02)[0]
                if len(rows):
                    y = float(np.clip(rows[0] / H + .012, .16, .5))
            tl['_y'] = y
    cx, cy = W * tl.get('x', .5), H * y
    base = W * (.27 if W < H else .15) * tl.get('size', 1.0)
    hold = mask if tl.get('behind') and mask is not None else None
    out_a = min(1, left / .10) if st in ('tag', 'wide', 'type') else 1.0

    def put(im, lay, y=cy, sc=1.0, al=1.0, r=0.0, x=cx, halo=True):
        if halo and hold is None:
            im = shade(im, lay, x, y, sc, al, hold)
        return paste(im, lay, x, y, sc, al, r, hold)

    if st == 'slam':
        lay = layer(text, role, base * (1.35 if hold is not None else 1), col, 0, False, 0, int(W * (.92 if hold is not None else .88)))
        sc = 1 + 1.1 * np.exp(-u * 26) + .05 * u
        if u < .10:                                       # smear on the way in
            for k in (1.28, 1.14):
                img = paste(img, lay, cx, cy, sc * k, .22, 0, hold)
        return put(img, lay, sc=sc)
    if st == 'stack':
        lay = layer(text, role, base, col, 0, False, 0, int(W * .9))
        line = layer(text, role, base, col, max(2, int(W / 420)), True, 0, int(W * .9))
        step = lay.shape[0] * 1.10
        n = int(H / step / 2) + 2
        roll = (u * .18 % 1) * step
        for i in range(-n, n + 1):
            if i:
                on = u > abs(i) * .028
                img = paste(img, line, cx, cy + i * step + (roll if abs(i) else 0) * (1 if i > 0 else -1), 1, (.85 - .10 * abs(i)) * on, 0, hold)
        return put(img, lay, sc=1 + .5 * np.exp(-u * 24))
    if st == 'words':
        ws = text.split()
        i = min(len(ws) - 1, int(u / max(.12, tl.get('every') or c.beat)))
        v = u - i * max(.12, tl.get('every') or c.beat)
        lay = layer(ws[i], role, base * 1.25, acc if tl.get('accent') is not False and i == len(ws) - 1 else col, 0, False, 0, int(W * .9))
        return put(img, lay, sc=1 + .45 * np.exp(-v * 24), r=(1 if i % 2 else -1) * 1.6)
    if st == 'type':
        n = int(u / .045)
        lay = layer(text[:n] + ('_' if int(u * 4) % 2 == 0 or n < len(text) else ' '), role, base * .30, col, 0, False, .04, int(W * .86)) if n else None
        return put(img, lay, al=out_a) if lay is not None and lay.size else img
    if st == 'tag':
        lay = layer(text, tl.get('font', 'body'), base * .17, col, 0, False, .30, int(W * .86))
        k = min(1, u / .22)
        k = 1 - (1 - k) ** 3
        y0 = int(cy + lay.shape[0] * 1.3)
        half = int(lay.shape[1] / 2 * k)
        img = put(img, lay, al=k * out_a)
        o = img.copy()
        cv2.line(o, (int(cx) - half, y0), (int(cx) + half, y0), acc, max(2, W // 360), cv2.LINE_AA)
        return cv2.addWeighted(img, 1 - out_a, o, out_a, 0)
    if st == 'wide':
        k = 1 - (1 - min(1, u / .5)) ** 3
        lay = layer(text, tl.get('font', 'display'), base * .42, col, 0, False, round(.10 + .10 * u / tl['dur'], 2), int(W * .94))
        return put(img, lay, al=k * out_a)
    if st in ('count', 'tally'):
        m = re.search(r'\d+', text)
        if st == 'count' and m:
            k = min(1, u / min(.7, tl['dur'] * .6))
            text = text[:m.start()] + str(int(round(int(m.group()) * (1 - (1 - k) ** 3)))) + text[m.end():]
            v = u - min(.7, tl['dur'] * .6)
            sc = 1 + (.22 * np.exp(-v * 18) if v >= 0 else .015 * np.sin(u * 90))
        else:
            sc = 1 + .7 * np.exp(-u * 22)
        num = layer(text, role, base * (1.15 if st == 'count' else 1.7), acc if st == 'tally' or tl.get('accent') else col, 0, False, 0, int(W * .9))
        return put(img, num, sc=sc)
    die(f'unknown title style {st}: use one of {", ".join(STYLES)}')
