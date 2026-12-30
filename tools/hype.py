#!/usr/bin/env python3
"""The hype engine: raw clips + a song → a hard, beat-locked edit. Gym, sports, cars, travel, events, product, gaming.

usage:
  hype.py scan   <project> <clip or folder…>                     find the moments worth cutting to → moments.json + a sheet
  hype.py plan   <project> <name> --song <file> [--look dark-iron] [--seconds 18] [--format 9:16] [--like reference-name]
                                                                 moments + beats + a look → hype.json (edit it freely)
  hype.py frames <hype.json> 1.2 6.9 7.0                         look at exact frames before rendering (fast)
  hype.py render <hype.json> [--draft]                           → exports/<name>.mp4 and <name>-no-music.mp4
  hype.py check  <hype.json>                                     measures the finished file: do the cuts land on the beat?
  hype.py looks                                                  the looks (styles/looks.json + my-studio/looks.json)

No song file (they'll add the sound in Instagram or TikTok)? Pass a beat grid from beats.py --grid as --song.
Every decision lands in hype.json. The engine makes a strong first cut; Claude Code looks at the frames, moves moments,
changes curves, effects and titles, and renders again.

hype.json
  shots[]   src, at / dur (edit seconds), peak (the second in the SOURCE where the action lands), hit (edit seconds after
            the cut where that peak lands: put it on a beat), curve, moves [], fx [], focus [x, y] (0 to 1: which part to keep),
            zoom (1 = whole frame, 1.4 = a tighter crop), fit (crop | blur)
  curve     real · slow · fast · ramp (rush in, brake on the hit) · velocity (surges on every beat) · snap (fast, then
            settles) · freeze (stops dead on the hit) · rewind (hits, then runs back) · stutter · or your own list of
            [seconds from the hit, speed] points, e.g. [[-1, 0.4], [-0.1, 2.5], [0, 0.25], [0.8, 1.2]]
  moves/fx  names from fx.py, with an amount after a colon: "shake:1.4". Titles: see kinetic.py
  letterbox: picture width over height, e.g. 2.0 wide, 0.8 in a tall video. grade, grade_amount, texture [], song {file, start, gain_db}, natural_db (the clips' own sound at each hit;
  null = off), sfx [{name, at, db}]
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
from _common import CANVAS, ROOT, STUDIO, brand_or_empty, die, ffmpeg, ffprobe, pcm, probe, run  # noqa: E402

VIDEO = ('.mp4', '.mov', '.m4v', '.webm', '.mkv', '.avi')
LOOKS_FILE = ROOT / 'styles' / 'looks.json'
SR = 48000


def looks():
    d = json.loads(LOOKS_FILE.read_text())
    mine = STUDIO / 'looks.json'
    if mine.exists():
        for k, v in json.loads(mine.read_text()).items():
            d[k] = {**d.get(v.get('based_on', ''), {}), **v}
    return d


def accent():
    b = brand_or_empty()
    h = (b.get('hype', {}).get('accent') or b.get('colors', {}).get('accent', '#E23B2E')).lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------- reading footage
def color_filter(src):
    """iPhones film in HDR. Bring it down to normal colour so it isn't grey and washed out."""
    out = subprocess.run([ffprobe(), '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=color_transfer', '-of',
                          'csv=p=0', str(src)], capture_output=True, text=True).stdout
    if 'arib-std-b67' in out or 'smpte2084' in out:
        fl = subprocess.run([ffmpeg(), '-hide_banner', '-filters'], capture_output=True, text=True).stdout
        if ' zscale ' in fl:
            return ('zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.7:peak=10:desat=0,'
                    'zscale=t=bt709:m=bt709:r=tv,format=yuv420p,')
    return ''


def read(src, start, dur, w, h, fps, focus=(.5, .5), fit='crop', gray=False, zoom=1.0):
    """Frames of a span at a size, one at a time (nothing piles up in memory)."""
    import numpy as np
    fx, fy = focus
    if fit == 'blur':
        geo = (f'split[a][b];[a]scale={w // 8}:{h // 8}:force_original_aspect_ratio=increase,crop={w // 8}:{h // 8},boxblur=6:2,'
               f'scale={w}:{h},eq=brightness=-0.12[bg];[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];'
               f'[bg][fg]overlay=(W-w)/2:(H-h)/2')
    else:
        zw, zh = round(w * max(1, zoom)), round(h * max(1, zoom))
        geo = f'scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=bicubic,crop={w}:{h}:(iw-ow)*{fx:.3f}:(ih-oh)*{fy:.3f}'
    cmd = [ffmpeg(), '-v', 'error', '-ss', f'{max(0, start):.4f}', '-i', str(src), '-t', f'{dur:.4f}', '-an', '-filter_complex',
           f'[0:v]{color_filter(src) if not gray else ""}fps={fps:.4f},{geo},setsar=1,format={"gray" if gray else "rgb24"}[o]',
           '-map', '[o]', '-f', 'rawvideo', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=1 << 22)
    n = w * h * (1 if gray else 3)
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape((h, w) if gray else (h, w, 3))
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


# ---------------------------------------------------------------- scan: where are the moments?
def transients(src, info):
    """Loud, sudden sounds: plates landing, a bat, a door, a cheer."""
    import numpy as np
    if not info['has_audio']:
        return np.array([]), np.array([])
    x = pcm(src, sr=8000)
    n = len(x) // 80
    if n < 20:
        return np.array([]), np.array([])
    e = np.sqrt((x[:n * 80].reshape(n, 80) ** 2).mean(1)) + 1e-5
    base = np.convolve(np.pad(e, (60, 0), mode='edge'), np.ones(60) / 60, 'valid')[:n]
    r = np.log(e / (base + .004)).clip(0)
    pk = [i for i in range(2, n - 2) if r[i] > 1.1 and r[i] == r[max(0, i - 25):i + 26].max() and e[i] > .02]
    return np.array(pk) / 100, r[pk] if pk else np.array([])


def scan_clip(src, top=8):
    import numpy as np
    info = probe(src)
    fps = 15
    prev, mot, cx, cy, sharp, lum = None, [], [], [], [], []
    gx = None
    for f in read_small(src, info, fps):
        f = f.astype(np.float32)
        if gx is None:
            gy, gx = np.mgrid[0:f.shape[0], 0:f.shape[1]] / np.array([f.shape[0], f.shape[1]]).reshape(2, 1, 1)
        if prev is not None:
            d = np.abs(f - prev)
            d = (d - np.median(d) - 5).clip(0)              # the median is the camera moving, not the person
            s = d.sum() + 1e-6
            mot.append(d.mean())
            cx.append((d * gx).sum() / s)
            cy.append((d * gy).sum() / s)
        lum.append(f.mean())
        sharp.append(np.abs(f[1:, 1:] - f[:-1, :-1]).mean())
        prev = f
    if len(mot) < 6:
        return info, []
    mot, cx, cy, sharp, lum = (np.array(v) for v in (mot, cx, cy, sharp[1:], lum[1:]))
    sm = np.convolve(np.pad(mot, 1, mode='edge'), [.25, .5, .25], 'valid')
    n = len(sm)
    hits, power = transients(src, info)
    scale = np.percentile(sm, 95) + 1e-6
    out = []
    order = np.argsort(-sm)
    for i in order:                                        # the action: motion peaks, snapped to a sound if one is there
        t = (i + 1) / fps
        if t < .25 or t > info['duration'] - .2 or any(abs(t - m['t']) < .9 for m in out):
            continue
        j = int(np.argmin(np.abs(hits - t))) if len(hits) else None
        snd = j is not None and abs(hits[j] - t) < .4
        a, b = max(0, i - 4), min(n, i + 5)
        w = sm[a:b] + 1e-6
        out.append({'t': round(float(hits[j] if snd else t), 3), 'kind': 'impact' if snd else 'action',
                    'score': round(float(sm[i] / scale + (.5 * min(1, power[j] / 2.5) if snd else 0) + .15 * min(1, sharp[i] / 14)), 3),
                    'focus': [round(float((cx[a:b] * w).sum() / w.sum()), 3), round(float((cy[a:b] * w).sum() / w.sum()), 3)]})
        if len(out) >= top:
            break
    calm = sorted(range(4, n - 8), key=lambda i: sm[i - 4:i + 8].mean() - .02 * sharp[i])
    for i in calm:                                         # and one quiet stretch, for the intro
        t = (i + 1) / fps
        if all(abs(t - m['t']) > .7 for m in out) and lum[i] > 12:
            out.append({'t': round(t, 3), 'kind': 'calm', 'score': round(float(.3 + .2 * min(1, sharp[i] / 14)), 3), 'focus': [.5, .45]})
            break
    return info, sorted(out, key=lambda m: m['t'])


def read_small(src, info, fps):
    """Whole picture, small, true shape (for the scan)."""
    import numpy as np
    r = info['rotation'] or 0
    w0, h0 = (info['height'], info['width']) if abs(r) in (90, 270) else (info['width'], info['height'])
    k = 200 / max(w0, h0)
    w, h = max(2, int(w0 * k) // 2 * 2), max(2, int(h0 * k) // 2 * 2)
    p = subprocess.Popen([ffmpeg(), '-v', 'error', '-i', str(src), '-an', '-vf', f'fps={fps},scale={w}:{h},format=gray', '-f', 'rawvideo', '-'],
                         stdout=subprocess.PIPE, bufsize=1 << 20)
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w)
    p.stdout.close()
    p.wait()


def scan(project, items):
    from PIL import Image, ImageDraw
    files = []
    for q in items:
        q = Path(q).expanduser().resolve()
        files += sorted(f for f in q.iterdir() if f.suffix.lower() in VIDEO) if q.is_dir() else [q]
    if not files:
        die('no video files found there')
    d = ROOT / 'projects' / project
    d.mkdir(parents=True, exist_ok=True)
    clips, tiles = [], []
    for k, f in enumerate(files):
        info, ms = scan_clip(f)
        cid = f'C{k + 1:02d}'
        r = info['rotation'] or 0
        w, h = (info['height'], info['width']) if abs(r) in (90, 270) else (info['width'], info['height'])
        clips.append({'id': cid, 'file': str(f), 'seconds': round(info['duration'], 2), 'size': [w, h], 'fps': round(info['fps'], 2),
                      'moments': ms})
        for m in ms:
            fr = next(read(f, m['t'], .2, 180, 320, 10, m['focus']), None)
            if fr is not None:
                im = Image.fromarray(fr)
                dr = ImageDraw.Draw(im)
                dr.rectangle([0, 0, 180, 16], fill=(0, 0, 0))
                dr.text((4, 3), f'{cid} {m["t"]:.2f}s {m["kind"]} {m["score"]:.2f}', fill=(255, 220, 60))
                tiles.append(im)
        print(f'  {cid} {f.name}: {info["duration"]:.1f}s, {w}x{h} @ {info["fps"]:.0f} fps, {len(ms)} moments')
    cols = 8
    sheet = Image.new('RGB', (180 * cols, 320 * max(1, -(-len(tiles) // cols))))
    for i, t in enumerate(tiles):
        sheet.paste(t, (180 * (i % cols), 320 * (i // cols)))
    sheet.save(d / 'moments.jpg', quality=85)
    (d / 'moments.json').write_text(json.dumps({'clips': clips}, indent=1))
    n = sum(len(c['moments']) for c in clips)
    print(f'{len(clips)} clips, {n} moments → {d / "moments.json"}\nlook at {d / "moments.jpg"}: set "best": true on the '
          'strongest one, "skip": true on duds, fix any "t" that misses the action')


# ---------------------------------------------------------------- plan: put moments on beats
def beatmap(song, args):
    from beats import load
    return load(Path(song).resolve(), args.bpm, args.drop)


def plan(a):
    d = ROOT / 'projects' / a.project
    mf = d / 'moments.json'
    if not mf.exists():
        die(f'run hype.py scan {a.project} <clips> first')
    L = looks()
    if a.like and not Path(a.like).is_file():            # a reference's name works as well as its file
        a.like = ROOT / 'my-studio' / 'references' / a.like / 'like.json'
        if not a.like.is_file():
            die(f'no reference at {a.like}: run reference.py <video> --name <name> first')
    like = json.loads(Path(a.like).read_text()) if a.like else {}
    look_name = a.look or like.get('look') or default_look()
    if look_name not in L:
        die(f'unknown look {look_name}. Looks: {", ".join(L)}')
    K = json.loads(json.dumps(L[look_name]))
    for k, v in like.get('settings', {}).items():
        K[k] = {**K.get(k, {}), **v} if isinstance(v, dict) and isinstance(K.get(k), dict) else v
    m = beatmap(a.song, a)
    beat = 60 / m['bpm']
    pool = [{**q, 'clip': c['id'], 'src': c['file'], 'len': c['seconds'], 'size': c['size']}
            for c in json.loads(mf.read_text())['clips'] for q in c['moments'] if not q.get('skip')]
    if not pool:
        die('no usable moments: scan some clips first')
    # ---- which part of the song
    want = a.seconds or K.get('seconds', 18)
    beats = m['beats']
    drop = m['drop']
    n_beats = max(8, int(round(want / beat / 4)) * 4)
    if drop is not None:
        di = min(range(len(beats)), key=lambda i: abs(beats[i] - drop))
        lead = min(di, max(4, int(round(n_beats * K.get('drop_at', .3) / 4)) * 4))
        i0 = di - lead
    else:
        i0, lead = m['downbeat'], 0
    n_beats = min(n_beats, len(beats) - i0 - 1)
    if n_beats < 8:
        die('the song is too short after its drop for an edit of this length: use a longer song or fewer --seconds')
    t0 = beats[i0]
    T = [round(beats[i0 + i] - t0, 4) for i in range(n_beats + 1)]
    E = m['energy'][i0:i0 + n_beats]
    # ---- cut the beats into shots
    cuts = K['cuts']
    seg, i, turn = [], 0, {}
    outro = cuts.get('outro', 4)
    while i < n_beats:
        if K.get('hook') and i == 0 and lead >= 8:
            sec, n = 'hook', cuts.get('hook', 2)
        elif i < lead - 4:
            sec, n = 'intro', cuts.get('intro', 4)
            n = min(n, lead - 4 - i)
        elif i < lead:
            sec, n = 'build', lead - i
        elif i >= n_beats - outro:
            sec, n = 'outro', n_beats - i
        elif i + 2 < n_beats and i > lead and E[i] < .62 and E[min(i + 1, len(E) - 1)] < .62:
            sec = 'break'
            n = 1
            while i + n < n_beats - outro and E[i + n] < .62:
                n += 1
        else:
            sec = 'drop'
            pat = cuts.get('drop', [2])
            pat = pat if isinstance(pat, list) else [pat]
            n = pat[turn.get('drop', 0) % len(pat)]
        n = n if isinstance(n, float) and n < 1 else max(1, int(n))
        lim = n_beats - outro if sec == 'drop' else n_beats
        n = min(n, lim - i) if lim > i else n_beats - i
        seg.append([sec, i, n])
        turn[sec] = turn.get(sec, 0) + 1
        i += n
    # the drop shot is one continuous take: the pull before the drop, the lockout on it
    k = next((q for q, s in enumerate(seg) if s[0] == 'build'), None)
    if k is not None and k + 1 < len(seg) and K.get('through', True):
        seg[k][2] += seg[k + 1][2]
        seg[k][0] = 'through'
        del seg[k + 1]
    # ---- never show the same moment twice: with few clips, hold each one longer
    act = sorted([q for q in pool if q['kind'] != 'calm'], key=lambda q: -(q['score'] + (5 if q.get('best') else 0)))
    calm = [q for q in pool if q['kind'] == 'calm'] + act[::-1]
    have = len(act) + sum(q['kind'] == 'calm' for q in pool)
    while len(seg) > have and len(seg) > 1:
        c = [q for q in range(1, len(seg)) if seg[q][0] == seg[q - 1][0] == 'drop'] or [q for q in range(1, len(seg)) if seg[q][0] not in ('through',) and seg[q - 1][0] != 'through'] or [1]
        q = min(c, key=lambda q: seg[q][2] + seg[q - 1][2])
        seg[q - 1][2] += seg[q][2]
        del seg[q]
    if have < 10:
        print(f'note: {have} usable moments, so shots are held longer (nothing is shown twice). 10 to 20 clips cut much harder.')
    used, shots, last = {}, [], None

    def free(q, lo, hi):
        return sum(max(0, min(hi, b) - max(lo, a_)) for a_, b in used.get(q['src'], []))

    def pick(cands, span):
        nonlocal last
        best, bs = None, -1e9
        for r, q in enumerate(cands):
            if q.get('done'):
                continue
            over = free(q, q['t'] - span * .55, q['t'] + span * .55)
            s = -r * .12 - over * 4 - (1.0 if q['clip'] == last else 0)
            if s > bs:
                best, bs = q, s
        if best is None:
            die('ran out of moments')
        best['done'] = True
        last = best['clip']
        used.setdefault(best['src'], []).append((best['t'] - span * .55, best['t'] + span * .55))
        return best
    chosen = {}
    span_of = lambda s: (T[min(n_beats, s[1] + s[2])] - T[s[1]])  # noqa: E731
    pri = {'through': 0, 'outro': 1, 'hook': 2, 'drop': 3, 'break': 4, 'intro': 5}
    for q in sorted(range(len(seg)), key=lambda q: (pri.get(seg[q][0], 3), q)):
        cands = calm if seg[q][0] in ('intro', 'break') else act + calm
        chosen[q] = pick(cands, min(span_of(seg[q]), 1.6))
    cnt = {}
    W, H = CANVAS[a.format]
    for q, s in enumerate(seg):
        sec, i, n = s
        mm = chosen[q]
        at, dur = T[i], round(span_of(s), 4)
        base = 'build' if sec == 'through' else sec
        c = cnt.get(base, 0)
        cnt[base] = c + 1
        cyc = lambda key, sct, default: (lambda v: v[c % len(v)] if v else default)(K.get(key, {}).get(sct) or K.get(key, {}).get('drop') or [])  # noqa: E731
        curve = cyc('curves', base, 'real')
        fx = list(cyc('hits', 'drop' if sec in ('through', 'hook') else base, []))
        if sec == 'through':
            hit = T[lead] - at
            fx = list(K.get('drop_fx', fx))
            curve = K.get('drop_curve', 'ramp')
        elif sec in ('intro', 'break'):
            hit, fx = dur * .5, list(cyc('hits', base, []) if K.get('hits', {}).get(base) else [])
        elif sec == 'hook':
            hit = beat
        elif sec == 'outro':
            hit = min(beat, dur / 2)
        else:
            hit = 0.0 if n < 2 else (beat if c % 2 == 0 else 0.0)
        mv = [q2 for q2 in fx if q2.split(':')[0] in movenames()]
        fx = [q2 for q2 in fx if q2 not in mv]
        mv += K.get('moves', {}).get(base, K.get('moves', {}).get('all', []))
        tr = K.get('cut_in', {}).get(base) or []
        if q and tr and tr[c % len(tr)] != 'cut':
            t_in = tr[c % len(tr)]
            (mv if t_in.split(':')[0] in movenames() else fx).append(t_in)
            t_out = {'whip-in': 'whip-out', 'zoom-in': 'zoom-out'}.get(t_in.split(':')[0])
            if t_out and shots and shots[-1]['dur'] > .3:
                shots[-1]['moves'].append(t_out)
        if q == 0 and sec == 'intro':
            fx.append('fade-in')
        if q == len(seg) - 1 and K.get('end', 'fade') == 'fade':
            fx.append('fade-out')
        w, h = mm['size']
        fx0 = mm['focus']
        # the same clip again gets a tighter frame: reads as a second camera, and hides that it is one clip
        seen_n = sum(x['clip'] == mm['clip'] for x in shots)
        zoom = [1.0, 1.4, 1.0, 1.7][seen_n % 4] if K.get('punch_in', True) else 1.0
        zoom = round(min(zoom, max(1.4 if zoom > 1 else 1.0, min(w, h) / min(W, H))), 2)       # 1.7 only when the file has the pixels
        spare = (zoom * max(1, (w / h) / (W / H)), zoom * max(1, (h / w) / (H / W)))        # how much picture there is beyond the frame
        focus = [round(min(1, max(0, (f * k - .5) / (k - 1))), 3) if k > 1.02 else .5 for f, k in zip(fx0, spare)]
        shots.append({'id': f'S{q + 1:02d}', 'section': 'drop' if sec == 'through' else sec, 'src': mm['src'], 'clip': mm['clip'], 'seconds': mm['len'], 'at': at,
                      'dur': dur, 'peak': mm['t'], 'hit': round(hit, 4), 'curve': curve, 'moves': mv, 'fx': fx, 'focus': focus, 'zoom': zoom, 'fit': 'crop',
                      'natural': mm['kind'] == 'impact'})
    total = round(T[n_beats], 4)
    sfx = []
    lvl = K.get('sfx', 'light')
    if lvl != 'none':
        g = {'hard': 0, 'light': -7}.get(lvl, -7)
        if lead:
            sfx += [{'name': 'reverse', 'at': round(max(0, T[lead] - 2 * beat), 4), 'db': -15 + g, 'seconds': round(2 * beat, 3)},
                    {'name': 'impact', 'at': T[lead], 'db': -8 + g}]
        for s in shots:
            if s['section'] == 'hook':
                sfx.append({'name': 'boom', 'at': round(s['at'] + s['hit'], 4), 'db': -10 + g})
            if any(x.startswith('whip') for x in s['moves']) and s['at'] > 0 and lvl == 'hard':
                sfx.append({'name': 'whoosh', 'at': round(max(0, s['at'] - .2), 4), 'db': -20 + g})
            if any(x.startswith(('cutout', 'ink-hit')) for x in s['fx']):
                sfx.append({'name': 'shutter', 'at': round(s['at'] + s['hit'], 4), 'db': -14 + g})
        sfx.append({'name': 'boom', 'at': round(shots[-1]['at'], 4), 'db': -12 + g})
    titles = []
    for j, tx in enumerate(a.title or []):
        st = (K.get('titles') or ['slam'])[j % len(K.get('titles') or ['slam'])]
        spot = [s for s in shots if s['section'] in ('drop', 'outro')] or shots
        s = spot[0] if j == 0 else spot[min(len(spot) - 1, round(j * (len(spot) - 1) / max(1, len(a.title) - 1)))]
        at = round(s['at'] + s['hit'], 4) if j == 0 and lead else s['at']
        ws = len(tx.split())
        end = s['at'] + s['dur']
        titles.append({'text': tx, 'at': at, 'dur': round(max(beat * ws if st == 'words' else 2 * beat, min(end - at, 4 * beat)), 4), 'style': st,
                       'behind': bool(K.get('behind')) and st in ('slam', 'stack', 'count', 'tally'), 'y': 'auto', 'font': K.get('font', 'captions')})
    song = m.get('file')
    tl = {'id': a.name, 'look': look_name, 'canvas': {'width': W, 'height': H, 'fps': a.fps or K.get('fps', 30)}, 'bpm': m['bpm'], 'seconds': total,
          'song': {'file': song, 'start': round(t0, 4), 'gain_db': 0, 'beats': str(Path(a.song).resolve())}, 'beats': T, 'drop': T[lead] if lead else None,
          'grade': K.get('grade', 'none'), 'grade_amount': K.get('grade_amount', 1), 'texture': K.get('texture', []), 'letterbox': min(K.get('letterbox', 0), .8 if W < H else 9),
          'natural_db': K.get('natural_db', -8), 'shots': shots, 'titles': titles, 'sfx': sfx}
    out = d / a.name
    out.mkdir(parents=True, exist_ok=True)
    (out / 'hype.json').write_text(json.dumps(tl, indent=1))
    print(f'{a.name}: {len(shots)} shots in {total:.1f}s at {m["bpm"]:.0f} BPM, look "{look_name}"'
          + (f', drop at {T[lead]:.2f}s' if lead else ', no drop') + f'\n→ {out / "hype.json"}')
    return out / 'hype.json'


def default_look():
    return (brand_or_empty().get('hype', {}).get('looks') or ['dark-iron'])[0]


def movenames():
    from fx import MOVES
    return MOVES


# ---------------------------------------------------------------- time: which source frame is on screen?
CURVES = {
    'real': [[-9, 1], [9, 1]], 'slow': [[-9, .42], [9, .42]], 'fast': [[-9, 1.9], [9, 1.9]],
    'ramp': [[-3, .55], [-.75, .5], [-.35, 1.7], [-.06, 2.7], [0, .22], [.45, .30], [1.1, 1.0]],
    'snap': [[-.6, 2.4], [-.05, 2.0], [0, 1.6], [.16, .55], [.6, .8]],
    'freeze': [[-3, .6], [-.8, .7], [-.3, 1.9], [-.03, 2.2], [0, 0], [9, 0]],
    'glide': [[-2, 1.5], [-.5, 1.0], [0, .35], [1.2, .35]],
}


def source_times(s, beat, beats, fps):
    """Source second for every output frame of the shot. The peak always lands exactly on the hit."""
    import numpy as np
    n = max(1, int(round((s['at'] + s['dur']) * fps)) - int(round(s['at'] * fps)))
    f0 = int(round(s['at'] * fps))
    sub = 8                                               # integrate the speed curve finely
    dt = 1 / fps / sub
    u = (np.arange(n * sub + 1) * dt) + f0 / fps - s['at']
    h = u - s['hit']
    c = s.get('curve', 'real')
    if c == 'velocity':                                   # a surge on every beat, slow between
        bs = np.array([b for b in beats if b <= s['at'] + s['dur'] + 1] or [0])
        ph = np.array([(q + s['at']) - bs[bs <= q + s['at'] + 1e-6].max(initial=bs[0]) for q in u])
        v = .32 + 2.5 * np.exp(-ph * (4.2 / beat))
    elif c == 'rewind':
        v = np.where(h < 0, 1.3, np.where(h < .12, .25, -1.5))
    elif c == 'stutter':
        v = np.where(h < 0, 1.0, 0.0)
    else:
        pts = CURVES.get(c, c)
        if isinstance(pts, str):
            die(f'unknown curve {c}: use one of {", ".join([*CURVES, "velocity", "rewind", "stutter"])}, or a list of points')
        v = np.interp(h, [p[0] for p in pts], [p[1] for p in pts])
    pos = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * dt)])
    pos = pos - np.interp(s['hit'], u, pos) + s['peak']
    if c == 'stutter':                                    # the hit, machine-gunned
        hh = h.clip(0)
        pos = np.where(h >= 0, s['peak'] - .09 + (hh % (beat / 4)) * 1.2, pos)
    p = pos[::sub][:n]
    end = s['seconds'] - .05
    over, under = p.max() - end, -p.min()
    if over > 0 and under < 0:                            # near the end of the clip: slide back rather than freeze
        p = p - min(over, p.min())
    elif under > 0 and over < 0:
        p = p + min(under, -over)
    return p.clip(0, max(0, end)), np.abs(v[::sub][:n])


class Footage:
    """One shot's frames, held as light JPEGs so rewinds and stutters are free and memory stays small."""

    def __init__(self, s, times, W, H, out_fps):
        import cv2
        info = probe(s['src'])
        slow = len(times) > 1 and (abs(times[-1] - times[0]) / len(times) * out_fps) < .8
        self.fps = min(info['fps'] or 30, 60 if slow else max(30, out_fps))
        self.t0 = max(0, times.min() - .1)
        span = times.max() - self.t0 + .15
        self.f = [cv2.imencode('.jpg', f[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
                  for f in read(s['src'], self.t0, span, W, H, self.fps, s.get('focus', (.5, .5)), s.get('fit', 'crop'),
                                zoom=s.get('zoom', 1.0))]
        if not self.f:
            die(f'could not read {s["src"]} at {self.t0:.2f}s')
        self.cache, self.flow = {}, {}
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)

    def raw(self, i):
        import cv2
        i = max(0, min(len(self.f) - 1, i))
        if i not in self.cache:
            if len(self.cache) > 4:
                self.cache.pop(next(iter(self.cache)))
            self.cache[i] = cv2.imdecode(self.f[i], cv2.IMREAD_COLOR)[..., ::-1].copy()
        return self.cache[i]

    def between(self, i, q):
        """A new frame between two real ones, made from the motion itself: this is what smooth slow motion is."""
        import cv2
        import numpy as np
        a, b = self.raw(i), self.raw(i + 1)
        if i not in self.flow:
            ga, gb = (cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA) for x in (a, b))
            f, g = self.dis.calc(ga, gb, None), self.dis.calc(gb, ga, None)
            h, w = a.shape[:2]
            # flow that fails to explain the next frame (something small moving very fast) makes ghosts: don't use it
            back = cv2.remap(gb, (np.dstack(np.meshgrid(np.arange(ga.shape[1]), np.arange(ga.shape[0]))) + f).astype(np.float32), None, cv2.INTER_LINEAR)
            miss = np.percentile(cv2.absdiff(back, ga), 99.6)
            self.good = miss < 34
            self.flow = {i: tuple(cv2.resize(x, (w, h)) * 4 for x in (f, g))}
            self.grid = np.dstack(np.meshgrid(np.arange(w), np.arange(h))).astype(np.float32)
        if not self.good:
            return a if q < .5 else b
        f, g = self.flow[i]
        wa = cv2.remap(a, (self.grid - f * q).astype(np.float32), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        wb = cv2.remap(b, (self.grid - g * (1 - q)).astype(np.float32), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return cv2.addWeighted(wa, 1 - q, wb, q, 0)

    def at(self, t, speed, out_fps):
        import cv2
        x = (t - self.t0) * self.fps
        i, q = int(np_floor(x)), x - np_floor(x)
        step = speed * self.fps / out_fps
        if step > 1.6:                                    # fast: blend the frames we skip, like a real shutter
            k = min(4, int(step + .5))
            acc = self.raw(int(round(x))).astype('float32')
            for j in range(1, k):
                acc += self.raw(int(round(x - j * step / k)))
            return cv2.convertScaleAbs(acc / k)
        if step < .8 and .12 < q < .88 and i + 1 < len(self.f):
            return self.between(i, q)
        return self.raw(int(round(x)))


def np_floor(x):
    import math
    return math.floor(x)


# ---------------------------------------------------------------- render
def parse(names):
    out = []
    for q in names:
        n, _, a = str(q).partition(':')
        amt, arg = 1.0, None
        for part in a.split(',') if a else []:
            try:
                amt = float(part)
            except ValueError:
                arg = part
        out.append((n, amt, arg))
    return out


def frames(tl, W, H, only=None):
    """Yield finished frames. only: a list of output frame numbers (for a quick look)."""
    import cv2
    import numpy as np
    import kinetic
    from fx import FX, GRADES, MOVES, comp, grader
    from subject import mask as find_subject
    fps = tl['canvas']['fps']
    beat = 60 / tl['bpm']
    beats = tl['beats']
    if tl.get('grade', 'none') not in GRADES:
        die(f'unknown grade {tl["grade"]}: use one of {", ".join(GRADES)}')
    grade = grader(tl.get('grade'), tl.get('grade_amount', 1))
    tex = parse(tl.get('texture', []))
    S, acc = SimpleNamespace(), accent()
    past = []
    for s in tl['shots']:
        for n, _, _ in parse(s.get('moves', [])):
            if n not in MOVES:
                die(f'{s["id"]}: unknown move "{n}". Moves: {", ".join(MOVES)}')
        for n, _, _ in parse(s.get('fx', [])):
            if n not in FX:
                die(f'{s["id"]}: unknown effect "{n}". Effects: {", ".join(FX)}')
    lb = tl.get('letterbox') or 0
    bar = int((H - W / lb) / 2) if lb and W / H < lb else 0
    for k, s in enumerate(tl['shots']):
        f0 = int(round(s['at'] * fps))
        times, speed = source_times(s, beat, beats, fps)
        want = [i for i in range(len(times)) if only is None or f0 + i in only]
        if not want:
            continue
        warm = max(0, want[0] - 10) if only is not None and any(q.startswith(('echo', 'panels')) for q in s['fx']) else want[0]
        ft = Footage(s, times[[min(want), max(want)]] if only is not None and len(want) == 1 else times, W, H, fps)
        moves, fxs = parse(s.get('moves', [])), parse(s.get('fx', []))
        past = []
        frozen = {}
        for i in range(warm, len(times)):
            if only is not None and i > want[-1]:
                break
            t = (f0 + i) / fps
            bi = max(0, int(np.searchsorted(beats, t + 1e-3)) - 1)
            c = SimpleNamespace(t=t, u=max(0, t - s['at']), d=s['dur'], h=t - s['at'] - s['hit'], b=t - beats[bi], n=bi, beat=beat, W=W, H=H,
                                f=f0 + i, k=k, rng=np.random.default_rng(f0 + i), accent=acc, past=past, S=S, fxarg=None)
            if abs(c.h) < .5 / fps:
                c.h = 0.0
            img = ft.at(times[i], speed[i], fps)
            hold = speed[i] == 0                              # a freeze: the picture is the same, so its mask is too

            def mv(tt):
                q = SimpleNamespace(**{**c.__dict__, 't': c.t + tt, 'u': max(0, c.u + tt), 'h': c.h + tt if c.h + tt >= 0 or c.h < 0 else 0, 'b': max(0, c.b + tt)})
                z, x, y, r = 0.0, 0.0, 0.0, 0.0
                for n, a_, _ in moves:
                    o = MOVES[n](q, a_)
                    z, x, y, r = z + o.get('z', 0), x + o.get('x', 0), y + o.get('y', 0), r + o.get('r', 0)
                M = cv2.getRotationMatrix2D((W / 2, H / 2), r, 1 + z)
                M[0, 2] += x * W
                M[1, 2] += y * H
                return M
            if moves:
                M = mv(0)
                pts = np.array([[0, 0, 1], [W, 0, 1], [0, H, 1], [W, H, 1]]).T
                M2 = mv(.5 / fps)
                travel = np.abs(M2 @ pts - M @ pts).max()
                nb = 1 if travel < 7 else 5 if travel < 60 else 9
                if nb == 1:
                    img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
                else:
                    a_ = np.zeros((H, W, 3), np.float32)
                    for q in np.linspace(-.35, .35, nb):
                        a_ += cv2.warpAffine(img, mv(q / fps), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
                    img = cv2.convertScaleAbs(a_ / nb)
            clean = img
            memo = {}

            def subj():
                if 'm' not in memo:
                    if hold and frozen.get('m') is not None and not moves:
                        memo['m'] = frozen['m']
                    else:
                        memo['m'] = find_subject(clean)
                        frozen['m'] = memo['m']
                return memo['m']
            c.mask = subj
            img = grade(img)
            for n, a_, arg in fxs:
                c.fxarg = arg
                img = FX[n](img, c, a_)
            live = [q for q in tl.get('titles', []) if q['at'] <= t < q['at'] + q['dur']]
            for q in live:
                img = kinetic.draw(img, q, c, subj() if q.get('behind') else None)
            for n, a_, arg in tex:
                c.fxarg = arg
                img = FX[n](img, c, a_)
            if bar > 0:
                img = img.copy()
                img[:bar] = 0
                img[-bar:] = 0
            past.append(img)
            if len(past) > 10:
                past.pop(0)
            if only is None or f0 + i in only:
                yield f0 + i, img


def soundtrack(tl, out, with_song=True):
    """Song + impacts + the clips' own sound at each hit."""
    import numpy as np
    import sound
    n = int(tl['seconds'] * SR)
    mix = np.zeros((n, 2), np.float32)
    db = lambda v: 10 ** (v / 20)  # noqa: E731

    def stereo(path, start, dur):
        raw = subprocess.run([ffmpeg(), '-v', 'error', '-ss', f'{max(0, start):.4f}', '-t', f'{dur:.4f}', '-i', str(path), '-vn', '-ac', '2', '-ar', str(SR),
                              '-f', 'f32le', '-'], capture_output=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    sg = tl.get('song') or {}
    if with_song and sg.get('file'):
        x = stereo(sg['file'], sg.get('start', 0), tl['seconds'] + .1)[:n] * db(sg.get('gain_db', 0))
        fi, fo = int(.02 * SR), int(.45 * SR)
        x[:fi] *= np.linspace(0, 1, fi)[:, None]
        mix[:len(x)] += x
        if len(x) == n:
            mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    nd = tl.get('natural_db')
    if nd is not None:
        for s in tl['shots']:
            if not s.get('natural') or not probe(s['src'])['has_audio']:
                continue
            pre, ln = .05, min(.9, s['dur'] - s['hit'] + .15)
            x = stereo(s['src'], s['peak'] - pre, pre + ln)
            if not len(x):
                continue
            x = x / (np.abs(x).max() + 1e-6) * db(nd)
            r = int(.35 * len(x))
            x[-r:] *= np.linspace(1, 0, r)[:, None] ** 2
            i = int((s['at'] + s['hit'] - pre) * SR)
            j = max(0, -i)
            i = max(0, i)
            x = x[j:j + n - i]
            mix[i:i + len(x)] += x
    for q in tl.get('sfx', []):
        x = (sound.sfx(q['name'], q.get('seconds')) if q['name'] in sound.SFX else stereo(ROOT / q['name'], 0, 30).mean(1)) * db(q.get('db', -12))
        i = int(q['at'] * SR)
        x = x[:max(0, n - i)]
        mix[i:i + len(x)] += x[:, None]
    pk = np.abs(mix).max()
    if pk < 1e-4:
        return None
    return sound.write_wav(out, np.tanh(mix / max(1, pk) * 1.02))


class OneAtATime:
    """Video renders are heavy: a second one waits its turn, so the computer stays usable."""

    def __enter__(self):
        self.f = ROOT / 'cache' / 'render.lock'
        self.f.parent.mkdir(exist_ok=True)
        said = False
        while True:
            try:
                fd = os.open(self.f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    old = time.time() - self.f.stat().st_mtime > 3600 or not alive(int(self.f.read_text() or 0))
                except (OSError, ValueError):
                    old = False
                if old:
                    self.f.unlink(missing_ok=True)
                    continue
                if not said:
                    print('another render is running; waiting for it to finish …', flush=True)
                    said = True
                time.sleep(2)

    def __exit__(self, *_):
        self.f.unlink(missing_ok=True)


def alive(pid):
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}'], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def load_tl(path):
    p = Path(path).resolve()
    p = p / 'hype.json' if p.is_dir() else p
    return p, json.loads(p.read_text())


def render(path, draft=False, quiet=False):
    from render import loudness, master
    p, tl = load_tl(path)
    W, H, fps = tl['canvas']['width'], tl['canvas']['height'], tl['canvas']['fps']
    if draft:
        W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
    ex = p.parent / 'exports'
    ex.mkdir(exist_ok=True)
    out = ex / f'{tl["id"]}{"-draft" if draft else ""}.mp4'
    pic = p.parent / f'.pic{"-draft" if draft else ""}.mp4'
    t0, n = time.time(), 0
    total = int(round(tl['seconds'] * fps))
    with OneAtATime():
        q = ['-crf', '24', '-preset', 'veryfast'] if draft else ['-crf', '17', '-preset', 'medium', '-maxrate', '18M', '-bufsize', '36M']
        enc = subprocess.Popen([ffmpeg(), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                                '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', *q, '-colorspace', 'bt709',
                                '-color_primaries', 'bt709', '-color_trc', 'bt709', str(pic)], stdin=subprocess.PIPE)
        for f, img in frames(tl, W, H):
            enc.stdin.write(img.tobytes())
            n += 1
            if not quiet and n % (fps * 3) == 0:
                print(f'  {n / fps:.0f}s of {total / fps:.0f}s', flush=True)
        enc.stdin.close()
        if enc.wait():
            die('ffmpeg could not write the video')
        done = []
        for dest, song in ((out, True), (ex / f'{tl["id"]}-no-music.mp4', False)):
            if song is False and draft:
                continue
            wav = p.parent / '.mix.wav'
            if not soundtrack(tl, wav, song):
                run([ffmpeg(), '-y', '-v', 'error', '-i', pic, '-c', 'copy', '-movflags', '+faststart', dest])
                done.append((dest, None, None))
                continue
            tmp = p.parent / '.join.mov'
            run([ffmpeg(), '-y', '-v', 'error', '-i', pic, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'pcm_s16le', '-shortest', tmp])
            if song and not draft:
                lufs, tp = master(tmp, dest)
            else:                                             # the no-music copy keeps its natural level, for the app's mixer
                run([ffmpeg(), '-y', '-v', 'error', '-i', tmp, '-c:v', 'copy', '-af', 'alimiter=limit=0.84', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', dest])
                lufs, tp = loudness(dest)
            done.append((dest, lufs, tp))
            tmp.unlink(missing_ok=True)
            wav.unlink(missing_ok=True)
        pic.unlink(missing_ok=True)
    for dest, lufs, tp in done:
        print(f'{dest}' + (f'   {lufs} LUFS, peak {tp} dBTP' if lufs is not None else '   (silent)'))
    print(f'{n} frames in {time.time() - t0:.0f}s')
    return out


def look_at(path, times, out=None, width=360):
    """A sheet of exact finished frames."""
    from PIL import Image, ImageDraw
    p, tl = load_tl(path)
    W, H, fps = tl['canvas']['width'], tl['canvas']['height'], tl['canvas']['fps']
    k = .5
    W, H = int(W * k) // 2 * 2, int(H * k) // 2 * 2
    want = sorted({min(int(round(tl['seconds'] * fps)) - 1, int(round(float(t) * fps))) for t in times})
    tiles = []
    for f, img in frames(tl, W, H, set(want)):
        im = Image.fromarray(img).resize((width, int(width * H / W)))
        s = next(q for q in reversed(tl['shots']) if int(round(q['at'] * fps)) <= f)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, width, 15], fill=(0, 0, 0))
        d.text((4, 2), f'{f / fps:.2f}s {s["id"]} {s["clip"]} {s["curve"] if isinstance(s["curve"], str) else "custom"}', fill=(255, 220, 60))
        tiles.append(im)
    cols = min(6, len(tiles))
    sheet = Image.new('RGB', (width * cols, tiles[0].height * -(-len(tiles) // cols)))
    for i, t in enumerate(tiles):
        sheet.paste(t, (width * (i % cols), tiles[0].height * (i // cols)))
    out = Path(out) if out else p.parent / 'frames.jpg'
    sheet.save(out, quality=88)
    print(f'{len(tiles)} frames → {out}')


# ---------------------------------------------------------------- check: trust the file, not the plan
def check(path, video=None):
    """Find the cuts in the finished picture and the beats in the finished sound, and compare."""
    import numpy as np
    p, tl = load_tl(path)
    v = Path(video) if video else p.parent / 'exports' / f'{tl["id"]}.mp4'
    if not v.exists():
        v = v.with_name(f'{tl["id"]}-draft.mp4')
    if not v.exists():
        die('render it first')
    fps = tl['canvas']['fps']
    info = probe(v)
    small = np.array([f.astype(np.float32) for f in read_small(v, {**info, 'rotation': 0}, fps)])
    d = np.abs(np.diff(small, axis=0)).mean((1, 2))
    cuts = [s['at'] for s in tl['shots'][1:]]
    ok, bad = 0, []
    for c in cuts:
        i = int(round(c * fps)) - 1                            # the change shows between frame i and i + 1
        a, b = max(0, i - 6), min(len(d), i + 7)
        near = int(np.clip(i, 1, len(d) - 2))
        there = d[near - 1:near + 2].max()                     # a jump at the planned frame, give or take one
        rest = np.median(np.r_[d[a:near - 1], d[near + 2:b]]) if b - a > 5 else 0
        on = min(abs(c - q) for q in tl['beats']) < .6 / fps
        if on and there > max(2.0, 1.5 * rest):
            ok += 1
        else:
            seen = a + int(np.argmax(d[a:b]))
            bad.append(f'{c:.2f}s ({(seen - i) / fps * 1000:+.0f} ms{"" if on else ", planned off the beat"})')
    print(f'{v.name}: {info["duration"]:.2f}s, {info["width"]}x{info["height"]}, {len(cuts)} cuts')
    print(f'  picture cuts on the beat grid (within one frame): {ok} of {len(cuts)}' + (f'   look at: {", ".join(bad)}' if bad else ''))
    if (tl.get('song') or {}).get('file') and info['has_audio']:
        x = pcm(v, sr=22050)
        e = np.sqrt(np.convolve(x ** 2, np.ones(110) / 110, 'same'))
        errs = []
        for b in tl['beats'][:-1]:
            a0, a1 = int(max(0, b - .06) * 22050), int((b + .06) * 22050)
            g = e[a0 + 110:a1] - e[a0:a1 - 110]
            if len(g) and g.max() > .10 * e.max():
                errs.append((a0 + int(np.argmax(g)) + 55) / 22050 - b)
        if errs:
            print(f'  beats heard in the sound vs the grid: typical gap {np.median(np.abs(errs)) * 1000:.0f} ms over {len(errs)} beats '
                  f'{"✓" if np.median(np.abs(errs)) < .035 else "✗ fix the map with beats.py --bpm / --first"}')
    same = {}
    for s in tl['shots']:
        t, _ = source_times(s, 60 / tl['bpm'], tl['beats'], fps)
        for o, lo, hi in same.get(s['src'], []):
            q = min(hi, t.max()) - max(lo, t.min())
            if q > .3:
                print(f'  note: {s["id"]} shows {q:.1f}s of footage already seen in {o}')
        same.setdefault(s['src'], []).append((s['id'], t.min(), t.max()))
    from render import loudness
    if info['has_audio']:
        lufs, tp = loudness(v)
        print(f'  loudness {lufs} LUFS, true peak {tp} dBTP')
    return ok, len(cuts)


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument('cmd', choices=['scan', 'plan', 'frames', 'render', 'check', 'looks'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--song')
    ap.add_argument('--look')
    ap.add_argument('--like')
    ap.add_argument('--seconds', type=float)
    ap.add_argument('--format', default='9:16', choices=list(CANVAS))
    ap.add_argument('--fps', type=int)
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--drop', type=float)
    ap.add_argument('--title', action='append', help='words on screen, in order (the user\'s own words)')
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.cmd == 'looks':
        for n, k in looks().items():
            print(f'{n:<14} {k["about"]}\n{"":<14} for: {", ".join(k.get("for", []))} · music: {", ".join(k.get("music", []))}')
    elif a.cmd == 'scan':
        if len(a.args) < 2:
            die('usage: hype.py scan <project> <clip or folder…>')
        scan(a.args[0], a.args[1:])
    elif a.cmd == 'plan':
        if len(a.args) < 2 or not a.song:
            die('usage: hype.py plan <project> <name> --song <file>')
        a.project, a.name = a.args[:2]
        plan(a)
    elif a.cmd == 'frames':
        look_at(a.args[0], a.args[1:] or [0, 1, 2, 3], a.out)
    elif a.cmd == 'render':
        render(a.args[0], a.draft)
    else:
        check(a.args[0], a.args[1] if len(a.args) > 1 else None)


if __name__ == '__main__':
    main()
