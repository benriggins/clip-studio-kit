#!/usr/bin/env python3
"""Map a song: tempo, every beat, the bars, how the energy moves, and where it drops. Everything beat-cut uses this.

usage: beats.py <song> [--bpm 140] [--drop 13.7] [--first 0.21]   prints the map and writes <song>.beats.json + <song>.beats.png
       beats.py --grid --bpm 140 --first 0.35 --drop 13.7 --seconds 60 --out <file.beats.json>
                                                        a map with NO audio file (for a song you'll add in the app)

--bpm / --drop / --first correct the machine when it is wrong (half or double tempo, or a grid that sits between the
beats, are the usual misses). The picture is for Claude
Code to look at: energy, beats, bars and the drop. No extra libraries: numpy only.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import die, pcm  # noqa: E402

SR, HOP, WIN = 22050, 256, 1024
FPS = SR / HOP


def _flux(x):
    """Onset strength (all bands) and low-band onset strength, per hop."""
    import numpy as np
    n = max(1, (len(x) - WIN) // HOP)
    w = np.hanning(WIN).astype('float32')
    on, low, rms, prev = np.zeros(n), np.zeros(n), np.zeros(n), None
    for a in range(0, n, 4096):                       # in blocks, so an hour-long file stays small in memory
        b = min(n, a + 4096)
        fr = np.lib.stride_tricks.sliding_window_view(x[a * HOP:(b - 1) * HOP + WIN], WIN)[::HOP] * w
        m = np.log1p(60 * np.abs(np.fft.rfft(fr, axis=1)).astype('float32'))
        d = np.diff(np.vstack([m[:1] if prev is None else prev, m]), axis=0).clip(0)
        prev = m[-1:]
        on[a:b] = d.mean(1)
        low[a:b] = d[:, 1:8].mean(1)
        rms[a:b] = np.sqrt((fr ** 2).mean(1))
    return on, low, rms


def _norm(v, secs=4.0):
    """Take away the local average so quiet and loud parts count the same."""
    import numpy as np
    k = max(3, int(secs * FPS))
    pad = np.pad(v, (k // 2, k - k // 2 - 1), mode='edge')
    avg = np.convolve(pad, np.ones(k) / k, 'valid')[:len(v)]
    o = (v - avg).clip(0)
    return o / (o.std() + 1e-9)


def tempo(on, lo=70, hi=190):
    import numpy as np
    n = len(on)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(on - on.mean(), size)
    ac = np.fft.irfft(f * np.conj(f), size)[:n]
    ac /= np.arange(n, 0, -1)
    grid = np.arange(lo, hi, 0.1)
    lag = FPS * 60 / grid
    at = lambda q: np.interp(q, np.arange(n), ac, right=0)  # noqa: E731
    score = at(lag) + .6 * at(2 * lag) + .4 * at(4 * lag) + .25 * at(8 * lag)
    prior = np.exp(-.5 * (np.log2(grid / 128) / .55) ** 2)            # people cut to 80-180
    return float(grid[int(np.argmax(score * prior))])


def track(on, bpm):
    """Dynamic-programming beat tracker (Ellis 2007): beats sit on onsets and stay close to the tempo."""
    import numpy as np
    per = FPS * 60 / bpm
    n = len(on)
    g = np.exp(-.5 * (np.arange(-6, 7) / 1.6) ** 2)
    loc = np.convolve(on, g, 'same')
    loc = loc / (loc.std() + 1e-9)
    a, b = int(round(-2 * per)), int(round(-per / 2))
    lags = np.arange(a, b)
    pen = -100 * np.log(-lags / per) ** 2
    cum, back = loc.copy(), np.full(n, -1)
    for i in range(-b, n):
        lo = i + lags
        ok = lo >= 0
        if not ok.any():
            continue
        s = cum[lo[ok]] + pen[ok]
        j = int(np.argmax(s))
        cum[i] = loc[i] + s[j]
        back[i] = lo[ok][j]
    end = int(np.argmax(cum[-int(per * 1.5):])) + n - int(per * 1.5) if n > per * 1.5 else int(np.argmax(cum))
    out = [end]
    while back[out[-1]] >= 0:
        out.append(back[out[-1]])
    return np.array(out[::-1])


def analyse(path, bpm=None, drop=None, first=None):
    import numpy as np
    x = pcm(path, sr=SR)
    if len(x) < SR * 2:
        die(f'{path} is too short to map (needs 2 seconds or more)')
    on_raw, low_raw, rms = _flux(x)
    on, low = _norm(on_raw), _norm(low_raw)
    mix = on + .8 * low
    bpm = float(bpm) if bpm else tempo(mix)
    b = track(mix, bpm)
    off = WIN / 2 / SR                               # a hop's time is the centre of its window
    t = b / FPS + off
    if len(t) > 8:                                   # straight-line fit: machine-made music is a perfect grid
        i = np.arange(len(t))
        k, c = np.polyfit(i, t, 1)
        for _ in range(3):
            r = np.abs(t - (k * i + c))
            keep = r < max(.012, 1.5 * np.median(r))
            k, c = np.polyfit(i[keep], t[keep], 1)
        if np.median(np.abs(t - (k * i + c))) < .02:
            bpm = 60 / k
            first = c - np.floor(c / k) * k
            t = np.arange(first, len(x) / SR, k)
    # onsets are felt at their attack: nudge the grid to where the energy really jumps
    env = np.sqrt(np.convolve(x ** 2, np.ones(64) / 64, 'same'))
    shift = []
    for q in t:
        a = int((q - .05) * SR)
        if a > 0 and a + int(.1 * SR) < len(env):
            seg = env[a:a + int(.1 * SR)]
            d = seg[128:] - seg[:-128]
            if d.max() > .15 * (env.max() + 1e-9):
                shift.append((int(np.argmax(d)) + 64) / SR - .05)
    if len(shift) > 6:
        t = t + float(np.median(shift))
    if first is not None and len(t):                 # the user told us where a beat is: keep the tempo, move the grid
        d = (first - t + 30 / bpm) % (60 / bpm) - 30 / bpm
        t = t + float(d[int(np.argmin(np.abs(t - first)))])
    t = t[(t >= 0) & (t < len(x) / SR)]
    beat_low = np.array([low_raw[max(0, int((q - off) * FPS) - 3):int((q - off) * FPS) + 5].max(initial=0) for q in t])
    ph = int(np.argmax([beat_low[p::4].mean() if len(beat_low[p::4]) else 0 for p in range(4)]))
    # energy per beat (loudness with weight on the low end), 0-1
    e = np.array([rms[max(0, int(q * FPS)):int((q + 60 / bpm) * FPS) + 1].mean() if int(q * FPS) < len(rms) else 0 for q in t])
    e = e / (np.percentile(e, 98) + 1e-9)
    bl = beat_low / (np.percentile(beat_low, 95) + 1e-9)
    if drop is None and len(t) > 16:
        cand = []
        for i in range(ph, len(t) - 8, 4):
            if t[i] < 1.5:
                continue
            before = max(0, i - 8)
            jump = (e[i:i + 8].mean() - e[before:i].mean()) + .7 * (bl[i:i + 8].mean() - bl[before:i].mean())
            # a drop lands: every beat of its first bar is loud, and the beat or two before it is not
            jump += .8 * (e[i:i + 4].min() - e[max(0, i - 2):i].mean()) + .4 * (bl[i] - bl[max(0, i - 2):i].mean())
            cand.append((jump, i))
        top = max(cand, default=(0, 0))[0]
        # two drops of about the same size: the first one is the one people wait for
        drop = float(t[next(i for j, i in cand if j >= .72 * top)]) if top > .45 else None
    if drop is not None and len(t):
        i = int(np.argmin(np.abs(t - drop)))
        drop, ph = float(t[i]), i % 4
    return {'file': str(path), 'seconds': round(len(x) / SR, 3), 'bpm': round(bpm, 2),
            'beats': [round(float(q), 4) for q in t], 'downbeat': ph, 'drop': drop and round(drop, 4),
            'energy': [round(float(min(1.5, v)), 3) for v in e]}


def grid(bpm, first=0.0, drop=None, seconds=60):
    """A beat map with no audio: for a song the user will add inside Instagram or TikTok."""
    step = 60 / bpm
    if drop is not None:
        first = drop % step
    t = []
    q = first
    while q < seconds:
        t.append(round(q, 4))
        q += step
    ph = 0
    if drop is not None and t:
        ph = min(range(len(t)), key=lambda i: abs(t[i] - drop)) % 4
    return {'file': None, 'seconds': seconds, 'bpm': bpm, 'beats': t, 'downbeat': ph, 'drop': drop,
            'energy': [(.45 if drop is not None and q < drop - .01 else 1.0) for q in t]}


def picture(m, out, wave=None):
    from PIL import Image, ImageDraw
    W, H = 1500, 260
    im = Image.new('RGB', (W, H), '#101216')
    d = ImageDraw.Draw(im)
    T = m['seconds']
    sx = lambda q: int(q / T * (W - 1))  # noqa: E731
    for i, (q, e) in enumerate(zip(m['beats'], m['energy'])):
        bar = i % 4 == m['downbeat']
        d.rectangle([sx(q), H - 30 - int(170 * min(1.2, e)), max(sx(q) + 1, sx(q + 60 / m['bpm']) - 1), H - 30],
                    fill='#C8473A' if m['drop'] is not None and q >= m['drop'] - .01 else '#4A6B8A')
        d.line([sx(q), H - 30, sx(q), H - (12 if bar else 22)], fill='#FFFFFF' if bar else '#777777')
    if m['drop'] is not None:
        d.line([sx(m['drop']), 0, sx(m['drop']), H], fill='#FFD84A', width=3)
        d.text((sx(m['drop']) + 6, 6), f'DROP {m["drop"]:.2f}s', fill='#FFD84A')
    for s in range(0, int(T) + 1, 5):
        d.text((sx(s) + 2, H - 12), str(s), fill='#999999')
    d.text((8, 6), f'{m["bpm"]:.1f} BPM   {T:.1f}s   {len(m["beats"])} beats', fill='#FFFFFF')
    im.save(out)


def load(song, bpm=None, drop=None, first=None):
    """The saved map for a song (or a *.beats.json), made on first use."""
    song = Path(song)
    if song.name.endswith('.beats.json'):
        return json.loads(song.read_text())
    f = song.with_name(song.name + '.beats.json')
    if f.exists() and f.stat().st_mtime >= song.stat().st_mtime and bpm is None and drop is None and first is None:
        return json.loads(f.read_text())
    m = analyse(song, bpm, drop, first)
    f.write_text(json.dumps(m))
    picture(m, song.with_name(song.name + '.beats.png'))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('song', nargs='?')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--drop', type=float)
    ap.add_argument('--grid', action='store_true')
    ap.add_argument('--first', type=float)
    ap.add_argument('--seconds', type=float, default=60)
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.grid:
        if not a.bpm or not a.out:
            die('--grid needs --bpm and --out')
        m = grid(a.bpm, a.first or 0.0, a.drop, a.seconds)
        Path(a.out).write_text(json.dumps(m))
        picture(m, str(a.out) + '.png')
        print(f'beat grid → {a.out}  ({a.bpm} BPM, drop {a.drop})')
        return
    if not a.song:
        die(__doc__)
    m = load(Path(a.song).resolve(), a.bpm, a.drop, a.first)
    print(f'{Path(a.song).name}: {m["bpm"]:.1f} BPM · {len(m["beats"])} beats · {m["seconds"]:.1f}s · '
          + (f'drop at {m["drop"]:.2f}s' if m['drop'] is not None else 'no clear drop (pass --drop if you hear one)'))
    print(f'  map → {a.song}.beats.png  (look at it; fix with --bpm, --drop, or --first <second a beat lands on>)')


if __name__ == '__main__':
    main()
