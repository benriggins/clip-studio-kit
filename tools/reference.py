#!/usr/bin/env python3
"""Learn from videos the user loves: measure how a reference is cut, then edit THEIR footage with the same energy.

usage: reference.py <video…> [--name ref-1]       → my-studio/references/<name>/  report.json, like.json, sheet.jpg
       reference.py compare <reference name> <finished.mp4>      how close did we get?

The file must be one the user has (their own export, a download the site offers, or a screen recording for study).
Never rip videos or songs. A link or screenshots work too: look at them and write down what you see instead.
What is borrowed is the craft (pace, light, rhythm, type size), never the footage, the music, the logo or the words.
Then: hype.py plan … --like my-studio/references/<name>/like.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import STUDIO, die, probe, slug  # noqa: E402

DIR = STUDIO / 'references'


def measure(video):
    import numpy as np
    from hype import read
    info = probe(video)
    r = info['rotation'] or 0
    w0, h0 = (info['height'], info['width']) if abs(r) in (90, 270) else (info['width'], info['height'])
    k = 160 / max(w0, h0)
    w, h = max(2, int(w0 * k) // 2 * 2), max(2, int(h0 * k) // 2 * 2)
    fps = min(30, info['fps'] or 30)
    prev, ph, diff, hist, lum, sat, tint, con = None, None, [], [], [], [], [], []
    for i, f in enumerate(read(video, 0, info['duration'], w, h, fps)):
        g = f.mean(2)
        q = np.histogramdd(f.reshape(-1, 3), bins=(6, 6, 6), range=((0, 256),) * 3)[0].ravel() / (w * h)
        if prev is not None:
            diff.append(np.abs(g - prev).mean())
            hist.append(np.abs(q - ph).sum() / 2)
        prev, ph = g, q
        lum.append(g.mean())
        con.append(np.percentile(g, 95) - np.percentile(g, 5))
        mx, mn = f.max(2).astype(float), f.min(2).astype(float)
        sat.append(((mx - mn) / (mx + 8)).mean())
        tint.append(float(f[..., 0].mean()) - float(f[..., 2].mean()))
    diff, hist, lum = np.array(diff), np.array(hist), np.array(lum)
    n = len(diff)
    med = np.array([np.median(np.r_[diff[max(0, i - 8):i], diff[i + 1:i + 9]]) for i in range(n)])
    flash = [i for i in range(2, len(lum) - 3) if lum[i] > 1.5 * min(lum[i - 2], lum[i + 3]) + 25 and lum[i] == lum[max(0, i - 4):i + 5].max()]
    cuts = []
    for i in np.argsort(-(diff / (med + 3)) * hist):
        if hist[i] < .24 or diff[i] < 2.6 * med[i] + 5:
            continue
        if all(abs(i - c) > .12 * fps for c in cuts):
            cuts.append(int(i))
    cuts = sorted(cuts)
    at = [0.0] + [round((c + 1) / fps, 3) for c in cuts] + [round(info['duration'], 3)]
    shots = np.diff(at)
    out = {'file': str(video), 'seconds': round(info['duration'], 2), 'shape': f'{w0}x{h0}', 'cuts': len(cuts),
           'cuts_per_minute': round(len(cuts) / info['duration'] * 60, 1), 'typical_shot': round(float(np.median(shots)), 2),
           'shortest_shots': round(float(np.percentile(shots, 10)), 2), 'longest_shot': round(float(shots.max()), 2), 'cut_times': at[1:-1],
           'brightness': round(float(lum.mean()) / 255, 2), 'contrast': round(float(np.mean(con)) / 255, 2), 'colour': round(float(np.mean(sat)), 2),
           'warmth': round(float(np.mean(tint)), 1), 'flashes': len(flash), 'motion': round(float(np.median(diff)), 1)}
    if info['has_audio'] and info['duration'] > 4:
        from beats import analyse
        m = analyse(video)
        b = np.array(m['beats'])
        gap = [float(np.abs(b - c).min()) for c in at[1:-1]] if len(b) else []
        beat = 60 / m['bpm']
        out.update({'bpm': m['bpm'], 'drop': m['drop'], 'cuts_on_beat': round(float(np.mean([g < .07 for g in gap])), 2) if gap else None,
                    'beats_per_shot': round(float(np.median(shots)) / beat, 2)})
        if m['drop'] is not None:
            a = [s for s, t in zip(shots, at) if t < m['drop'] - .05]
            z = [s for s, t in zip(shots, at) if t >= m['drop'] - .05]
            out['shot_before_drop'] = round(float(np.median(a)), 2) if a else None
            out['shot_after_drop'] = round(float(np.median(z)), 2) if z else None
    return out


def suggest(r):
    """The nearest look, with its pace, length and light turned toward the reference."""
    from hype import looks
    beat = 60 / r['bpm'] if r.get('bpm') else .43
    q = lambda s: max(1, min(16, round(s / beat))) if s else None  # noqa: E731
    after, before = q(r.get('shot_after_drop') or r['typical_shot']), q(r.get('shot_before_drop') or r['typical_shot'] * 1.6)
    light = {'dark-iron': (.22, .18), 'phonk-red': (.25, .35), 'raw': (.42, .16), 'comic': (.42, .45), 'golden-era': (.45, .3), 'film-lift': (.25, .3),
             'game-day': (.45, .45), 'night-drive': (.22, .45), 'wander': (.5, .35), 'clean-cut': (.62, .25), 'after-dark': (.25, .5),
             'glitch': (.35, .45), 'soft-film': (.5, .25)}
    best, bs = 'dark-iron', 9e9
    for n, k in looks().items():
        pace = k['cuts'].get('drop', [2])
        pace = sum(pace) / len(pace) if isinstance(pace, list) else pace
        lb, cs = light.get(n, (.4, .3))
        s = abs(pace - after) * .5 + abs(lb - r['brightness']) * 3 + abs(cs - r['colour']) * 2.5
        s += .5 * (r['flashes'] > 3) * (not any('flash' in x or 'strobe' in x for h in k['hits'].get('drop', []) for x in h))
        if s < bs:
            best, bs = n, s
    p = [after] if after != 1 else [1, 1, 2]
    if r['shortest_shots'] < .6 * r['typical_shot']:
        p = [after, max(1, after // 2), max(1, after // 2), after]
    grade = ('mono' if r['colour'] < .07 else 'iron' if r['brightness'] < .3 and r['colour'] < .28 else 'night' if r['brightness'] < .3 and r['warmth'] < 0
             else 'blood' if r['brightness'] < .33 and r['warmth'] > 18 else 'gold' if r['warmth'] > 22 else 'teal' if r['warmth'] < -8 else None)
    set_ = {'cuts': {'intro': min(8, max(2, before)), 'drop': p}, 'seconds': round(min(45, max(8, r['seconds'])), 1)}
    if grade:
        set_['grade'] = grade
    return {'look': best, 'settings': set_, 'from': r['file']}


def sheet(video, r, out):
    from PIL import Image, ImageDraw
    from hype import read
    ts = [0.0] + r['cut_times']
    ts = [t + .06 for t in ts]
    if len(ts) > 32:
        ts = [ts[int(i * len(ts) / 32)] for i in range(32)]
    w0, h0 = (int(v) for v in r['shape'].split('x'))
    w = 200 if h0 > w0 else 320
    h = int(w * h0 / w0) // 2 * 2
    tiles = []
    for t in ts:
        f = next(read(video, min(t, r['seconds'] - .1), .2, w, h, 10), None)
        if f is not None:
            im = Image.fromarray(f)
            ImageDraw.Draw(im).text((5, 4), f'{t:.1f}s', fill=(255, 220, 60), stroke_width=2, stroke_fill=(0, 0, 0))
            tiles.append(im)
    cols = 8 if h0 > w0 else 5
    s = Image.new('RGB', (w * cols, h * -(-len(tiles) // cols)))
    for i, t in enumerate(tiles):
        s.paste(t, (w * (i % cols), h * (i // cols)))
    s.save(out, quality=85)


def words(r):
    s = [f'{r["seconds"]:.0f}s, {r["cuts"]} cuts, a typical shot lasts {r["typical_shot"]:.2f}s (shortest {r["shortest_shots"]:.2f}s, longest {r["longest_shot"]:.1f}s)']
    if r.get('bpm'):
        s.append(f'music near {r["bpm"]:.0f} BPM; {100 * (r["cuts_on_beat"] or 0):.0f}% of cuts land on a beat; about {r["beats_per_shot"]:g} beats per shot')
    if r.get('drop') is not None:
        s.append(f'the drop is at {r["drop"]:.1f}s: shots go from {r.get("shot_before_drop") or 0:.2f}s before it to {r.get("shot_after_drop") or 0:.2f}s after')
    s.append(('dark' if r['brightness'] < .32 else 'bright' if r['brightness'] > .55 else 'mid-bright') + ', '
             + ('almost no colour' if r['colour'] < .15 else 'strong colour' if r['colour'] > .42 else 'muted colour') + ', '
             + ('warm' if r['warmth'] > 12 else 'cool' if r['warmth'] < -5 else 'neutral') + f', {r["flashes"]} flashes')
    return s


def main(argv):
    if not argv or argv[0].startswith('-'):
        die(__doc__)
    if argv[0] == 'compare':
        f = DIR / argv[1] / 'report.json'
        if not f.exists():
            die(f'no reference called {argv[1]} in {DIR}')
        a, b = json.loads(f.read_text()), measure(Path(argv[2]).resolve())
        print(f'{"":<20}{"reference":>12}{"ours":>12}')
        for k in ('typical_shot', 'cuts_per_minute', 'cuts_on_beat', 'brightness', 'contrast', 'colour', 'warmth', 'flashes'):
            print(f'{k:<20}{str(a.get(k)):>12}{str(b.get(k)):>12}')
        return
    name = argv[argv.index('--name') + 1] if '--name' in argv else None
    files = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] != '--name')]
    for i, f in enumerate(files):
        v = Path(f).expanduser().resolve()
        if not v.exists():
            die(f'{v} not found')
        n = slug(name if name and len(files) == 1 else f'{name}-{i + 1}' if name else v.stem)
        d = DIR / n
        d.mkdir(parents=True, exist_ok=True)
        r = measure(v)
        like = suggest(r)
        (d / 'report.json').write_text(json.dumps(r, indent=1))
        (d / 'like.json').write_text(json.dumps(like, indent=1))
        sheet(v, r, d / 'sheet.jpg')
        print(f'{n}\n  ' + '\n  '.join(words(r)) + f'\n  nearest look: {like["look"]}\n  look at {d / "sheet.jpg"} for what numbers miss: framing, '
              'type, light, story')


if __name__ == '__main__':
    main(sys.argv[1:])
