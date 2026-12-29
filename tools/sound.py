#!/usr/bin/env python3
"""The sound desk: find, check, keep or MAKE the audio for a video. Only music the user has the right to use.

usage:
  sound.py make --style phonk [--seconds 30] [--bpm 145] [--seed 7] [--key A] [--name iron-hour]
                                         write an ORIGINAL beat on this computer (free, no service, theirs to use)
  sound.py styles                        every style it can make, with the mood and tempo
  sound.py audition phonk,trap,drill     12 s of each, on one page, so they choose by ear
  sound.py add <file> --title T --source "where from" --license "what it allows" [--url U] [--credit "…"]
                                         keep a track they own, licensed or downloaded, with its paperwork
  sound.py list                          the music library (my-studio/music)
  sound.py check <file>                  tempo, drop, loudness: is it good to cut to?
  sound.py sfx <name> [out.wav]          impacts, booms, risers, whooshes, tape stop, heartbeat (made here, free)
  sound.py brief --style phonk --seconds 30
                                         a ready prompt for a music service they already pay for

Read styles/AUDIO-GUIDE.md before advising anyone on where to get music. Never rip a song from a video, app or
streaming site. To cut to a song they will add inside Instagram or TikTok, use beats.py --grid.
"""
import argparse
import datetime
import json
import shutil
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import ROOT, STUDIO, die, ffmpeg, run, slug  # noqa: E402

SR = 48000
LIB = STUDIO / 'music'
LIB_FILE = LIB / 'library.json'
NOTES = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}
MINOR, PHRYG, MAJOR, HARM = [0, 2, 3, 5, 7, 8, 10], [0, 1, 3, 5, 7, 8, 10], [0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 11]

# Each style: tempo, what it feels like, and the parts the band plays. Add your own here or tune by ear.
STYLES = {
    'phonk':     dict(bpm=142, scale=PHRYG, about='Distorted 808, cowbell lead, relentless. The gym-edit default.',
                      kick='x...x...x...x...', clap='....x.......x...', hat='x.x.x.x.x.x.x.x.', bass='x..x..x...x.x...', lead='cowbell', drive=3.2, prog=[0, 0, 5, 6]),
    'trap':      dict(bpm=140, scale=HARM, about='Half-time, heavy sliding 808, rolling hats. Swagger and weight.',
                      kick='x......x..x.....', clap='........x.......', hat='x.xxx.x.xxx.x.xx', bass='x......x..x.....', lead='pluck', drive=2.0, prog=[0, 0, 5, 4]),
    'drill':     dict(bpm=142, scale=MINOR, about='Sliding bass, off-beat snares, dark keys. Tense and cocky.',
                      kick='x.....x...x.....', clap='......x.......x.', hat='x..x..x.x..x..x.', bass='x.....x...x..x..', lead='pluck', drive=1.8, slide=True, prog=[0, 5, 3, 4]),
    'hardstyle': dict(bpm=150, scale=MINOR, about='A distorted kick on every beat and a big screaming lead. PR energy.',
                      kick='x...x...x...x...', clap='....x.......x...', hat='..x...x...x...x.', bass='..x...x...x...x.', lead='saw', drive=5.0, prog=[0, 5, 2, 6]),
    'techno':    dict(bpm=134, scale=PHRYG, about='Four on the floor, dark, hypnotic. Training montage, night drive.',
                      kick='x...x...x...x...', clap='....x.......x...', hat='..x...x...x...x.', bass='..xx..xx..xx..xx', lead='stab', drive=2.4, prog=[0, 0, 0, 1]),
    'cinematic': dict(bpm=84, scale=MINOR, about='Taikos, low brass, strings that climb. Comeback stories, slow heavy lifts.',
                      kick='x.....x.x.......', clap='................', hat='................', bass='x.......x.......', lead='strings', drive=1.4, taiko=True, prog=[0, 5, 2, 6]),
    'boombap':   dict(bpm=90, scale=MINOR, about='Dusty drums, warm keys. Old-school gym, streetwear, day in the life.',
                      kick='x.....x..x......', clap='....x.......x...', hat='x.x.x.x.x.x.x.x.', bass='x.....x..x......', lead='keys', drive=1.2, swing=.12, dust=True, prog=[0, 3, 5, 4]),
    'lofi':      dict(bpm=80, scale=MINOR, about='Soft, hazy, unhurried. Vlogs, food, study, calm teaching.',
                      kick='x......x..x.....', clap='....x.......x...', hat='x.x.x.x.x.x.x.x.', bass='x......x..x.....', lead='keys', drive=1.0, swing=.14, dust=True, soft=True, prog=[0, 5, 2, 4]),
    'dnb':       dict(bpm=174, scale=MINOR, about='Fast broken drums, rolling bass. Sports, cars, gaming.',
                      kick='x.........x.....', clap='....x.......x...', hat='x.x.x.x.x.x.x.x.', bass='x..x....x..x..x.', lead='stab', drive=2.4, prog=[0, 5, 6, 4]),
    'house':     dict(bpm=124, scale=MINOR, about='Clean groove, bright chords. Fashion, travel, product, events.',
                      kick='x...x...x...x...', clap='....x.......x...', hat='..x...x...x...x.', bass='..x..x....x..x..', lead='chords', drive=1.1, prog=[0, 5, 2, 4]),
    'afro':      dict(bpm=108, scale=MINOR, about='Warm log drums and shakers. Dance, lifestyle, summer, food.',
                      kick='x..x..x...x..x..', clap='....x..x....x...', hat='x.xxx.xxx.xxx.xx', bass='x..x...x..x...x.', lead='pluck', drive=1.2, prog=[0, 5, 2, 4]),
    'uplift':    dict(bpm=118, scale=MAJOR, about='Hopeful, wide, clean. Brands, launches, family, before and after.',
                      kick='x...x...x...x...', clap='....x.......x...', hat='x.x.x.x.x.x.x.x.', bass='x...x...x...x...', lead='chords', drive=1.0, soft=True, prog=[0, 4, 5, 3]),
    'ambient':   dict(bpm=72, scale=MAJOR, about='No drums, slow light. Under a voice, travel, real estate, reflection.',
                      kick='................', clap='................', hat='................', bass='x...............', lead='strings', drive=1.0, soft=True, prog=[0, 5, 3, 4]),
}


# ---------------------------------------------------------------- building blocks
def np_():
    import numpy as np
    return np


def tt(sec):
    np = np_()
    return np.arange(int(sec * SR)) / SR


def hz(semi):                                       # semitones from C2
    return 65.406 * 2 ** (semi / 12)


def band(x, lo=0, hi=22000, soft=.35):
    """Smooth band-pass in the frequency domain (whole buffers, no filter state)."""
    np = np_()
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    g = 1 / (1 + (lo / f) ** (2 / soft)) if lo else np.ones(len(f))
    g = g / (1 + (f / hi) ** (2 / soft))
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


def fade(x, a=.002, r=.01):
    np = np_()
    n, m = int(a * SR), int(r * SR)
    x = x.copy()
    if n:
        x[:n] *= np.linspace(0, 1, n)
    if m:
        x[-m:] *= np.linspace(1, 0, m)
    return x


def sweep(f0, f1, k, sec):
    np = np_()
    t = tt(sec)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * k)) / SR)


def kick(drive=1.5, sec=.34, f1=46):
    np = np_()
    t = tt(sec)
    x = sweep(190, f1, 34, sec) * np.exp(-t * 8) + .35 * band(np.random.default_rng(1).normal(0, 1, len(t)), 2500, 9000) * np.exp(-t * 240)
    return fade(np.tanh(x * drive * 1.3) / np.tanh(drive * 1.3), .0005, .04)


def hardkick(f, sec):
    np = np_()
    t = tt(sec)
    x = np.tanh(9 * sweep(420, f, 26, sec) * np.exp(-t * 2.2))
    x = np.tanh(2.2 * band(x, 45, 6500)) + .7 * sweep(210, f, 40, sec) * np.exp(-t * 6)
    return fade(x * .8, .0005, .05)


def bass808(f, sec, drive, f_to=None):
    np = np_()
    t = tt(sec)
    fr = np.full(len(t), f) if f_to is None else f + (f_to - f) / (1 + np.exp(-(t - sec * .55) * 26))
    fr = fr + f * 1.2 * np.exp(-t * 60)
    ph = 2 * np.pi * np.cumsum(fr) / SR
    x = np.sin(ph) * np.exp(-t * 1.6)
    x = np.tanh(x * drive * 1.6) + .18 * np.tanh(4 * np.sin(2 * ph) * np.exp(-t * 3)) * (drive > 1.5)
    return fade(x * .8, .003, .03)


def noise(sec, seed=3):
    return np_().random.default_rng(seed).normal(0, 1, int(sec * SR))


def clap(soft=False):
    np = np_()
    t = tt(.28)
    e = sum(np.exp(-np.clip(t - d, 0, None) * 150) * (t >= d) for d in (0, .011, .022)) + 1.4 * np.exp(-np.clip(t - .03, 0, None) * 20) * (t >= .03)
    return fade(band(noise(.28), 900, 5200 if soft else 9500) * e * .42 + .3 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 32), .0005, .02)


def hat(op=False):
    np = np_()
    s = .26 if op else .06
    t = tt(s)
    m = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (3170, 4210, 5330, 6470, 7930))
    return fade(band(m * .12 + noise(s, 5) * .5, 7500, 17000) * np.exp(-t * (13 if op else 75)), .0005, .01)


def cowbell(f, sec):
    np = np_()
    t = tt(sec)
    x = np.sign(np.sin(2 * np.pi * f * t)) + .8 * np.sign(np.sin(2 * np.pi * f * 1.504 * t))
    return fade(np.tanh(1.7 * band(x, 380, 5200)) * (np.exp(-t * 7) * .8 + np.exp(-t * 45) * .5), .001, .02)


def saws(f, sec, voices=7, det=.011, bright=6500):
    np = np_()
    t = tt(sec)
    x = np.zeros(len(t))
    for i, d in enumerate(np.linspace(-det, det, voices)):
        x += 2 * ((f * (1 + d) * t + i * .137) % 1) - 1
    return band(x / voices * 1.6, 90, bright)


def pluck(f, sec):
    np = np_()
    t = tt(sec)
    m = np.sin(2 * np.pi * f * 2.0 * t) * 2.4 * np.exp(-t * 9)
    return fade(np.sin(2 * np.pi * f * t + m) * np.exp(-t * 4.2) * .8 + .2 * np.sin(4 * np.pi * f * t) * np.exp(-t * 8), .002, .03)


def keys(f, sec):
    np = np_()
    t = tt(sec)
    m = np.sin(2 * np.pi * f * 14 * t) * .22 * np.exp(-t * 18) + np.sin(2 * np.pi * f * t) * .7 * np.exp(-t * 2)
    trem = 1 + .12 * np.sin(2 * np.pi * 4.6 * t)
    return fade(np.sin(2 * np.pi * f * t + m) * np.exp(-t * 1.5) * trem * .6, .004, .08)


def taiko(sec=.9):
    np = np_()
    t = tt(sec)
    return fade(np.tanh(2 * sweep(130, 58, 16, sec) * np.exp(-t * 5.5)) + .25 * band(noise(sec, 9), 100, 1400) * np.exp(-t * 26), .001, .05)


# ---------------------------------------------------------------- sound effects
def sfx(name, sec=None):
    """Mono one-shots. Each is synthesised here, so there is nothing to license."""
    np = np_()
    if name == 'impact':                 # weight hitting a floor: sub drop, body, a little metal
        t = tt(1.5)
        x = 1.0 * sweep(120, 33, 7, 1.5) * np.exp(-t * 2.8) + .6 * band(noise(1.5), 60, 900) * np.exp(-t * 17)
        x += .13 * sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in ((612, 9), (977, 11), (1483, 13), (2210, 17)))
        x = np.tanh(1.8 * x)
    elif name == 'boom':
        t = tt(2.2)
        x = np.tanh(1.6 * sweep(72, 28, 3.2, 2.2) * np.exp(-t * 1.7))
    elif name == 'clank':                # plates and bar
        t = tt(.9)
        x = sum(a * np.sin(2 * np.pi * f * t + f) * np.exp(-t * d) for f, d, a in
                ((431, 10, .5), (1187, 9, .5), (1730, 12, .4), (2611, 14, .35), (3853, 18, .3), (5290, 24, .2)))
        x += .8 * band(noise(.9, 4), 200, 6000) * np.exp(-t * 60)
    elif name == 'riser':
        s = sec or 2.0
        t = tt(s)
        u = t / s
        x = band(noise(s, 6), 500, 12000) * u ** 2.4 * .7 + .35 * np.sin(2 * np.pi * np.cumsum(120 * 2 ** (u * 3.2)) / SR) * u ** 2
    elif name == 'reverse':              # a swell that sucks into the cut
        s = sec or 1.0
        t = tt(s)
        x = (band(noise(s, 7), 250, 9000) * np.exp(-t * (5 / s)))[::-1] * .9
    elif name == 'whoosh':
        s = sec or .45
        t = tt(s)
        u = t / s
        e = np.exp(-((u - .55) / .2) ** 2)
        x = (band(noise(s, 8), 250, 1800) * (1 - u) + band(noise(s, 8), 900, 7000) * u) * e
    elif name == 'tick':
        t = tt(.05)
        x = np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 130)
    elif name == 'stutter':
        t = tt(.3)
        x = np.sign(np.sin(2 * np.pi * 90 * t)) * (np.sin(2 * np.pi * 26 * t) > 0) * .5 * np.exp(-t * 2)
    elif name == 'tapestop':
        s = sec or .7
        t = tt(s)
        x = saws(1, .01)[:0]
        ph = 2 * np.pi * np.cumsum(220 * np.clip(1 - t / s, 0, 1) ** 1.6) / SR
        x = np.tanh(2 * np.sin(ph)) * (1 - t / s) * .5
    elif name == 'heartbeat':
        x = np.zeros(int(1.0 * SR))
        for at, g in ((0, 1), (.27, .75)):
            k = sweep(80, 42, 20, .28) * np.exp(-tt(.28) * 12) * g
            x[int(at * SR):int(at * SR) + len(k)] += k
    elif name == 'shutter':
        x = np.zeros(int(.16 * SR))
        for at, g in ((0, 1), (.07, .7)):
            k = band(noise(.05, 11), 1500, 9000) * np.exp(-tt(.05) * 110) * g
            x[int(at * SR):int(at * SR) + len(k)] += k
    elif name == 'glitch':
        r = np.random.default_rng(12)
        x = np.concatenate([np.sign(np.sin(2 * np.pi * r.integers(80, 3200) * tt(.022))) * r.uniform(.1, .5) for _ in range(12)])
    else:
        die(f'unknown sound "{name}". Use one of: {", ".join(SFX)}')
    return fade(x / (np.abs(x).max() + 1e-9) * .9, .0005, .02)


SFX = ['impact', 'boom', 'clank', 'riser', 'reverse', 'whoosh', 'tick', 'stutter', 'tapestop', 'heartbeat', 'shutter', 'glitch']


# ---------------------------------------------------------------- the band
def write_wav(path, x):
    """x: float array, mono or (n, 2)."""
    import wave
    np = np_()
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
    return path


def compose(style, seconds=30, bpm=None, seed=1, key='A', intro=None):
    """An original piece: quiet intro, build, DROP, a breath in the middle, second drop, ending. Returns (audio, map)."""
    np = np_()
    if style not in STYLES:
        die(f'unknown style {style}. Use one of: {", ".join(STYLES)}')
    st = STYLES[style]
    r = np.random.default_rng(seed)
    bpm = float(bpm or st['bpm'])
    beat = 60 / bpm
    bar = beat * 4
    bars = max(6, int(round(seconds / bar)))
    soft, drums = st.get('soft'), 'x' in st['kick']
    n_in = intro if intro is not None else (max(1, round(bars * .3)) if not soft else 1)
    n_in = min(n_in, bars - 4)
    rest = bars - n_in
    brk = n_in + (rest // 2 // 2 * 2) if rest >= 8 and not soft else None     # one breath bar before the second drop
    total = int((bars * bar + 2.0) * SR)
    L = {k: np.zeros(total) for k in ('kick', 'drum', 'bass', 'lead', 'pad', 'fx')}

    def put(track, x, at, g=1.0):
        i = int(at * SR)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:max(0, total - i)]
        L[track][i:i + len(x)] += x * g

    root = NOTES[key.upper()] - (12 if NOTES[key.upper()] > 7 else 0)
    sc = st['scale']
    deg = lambda d: root + 12 * (d // 7) + sc[d % 7]  # noqa: E731
    K = hardkick(hz(root), beat * .92) if style == 'hardstyle' else kick(st['drive'] if not soft else 1)
    CL, H1, HO, TK = clap(soft), hat(), hat(True), taiko()
    s16 = beat / 4
    # the hook: a two-bar motif drawn from the scale, answered in bars three and four
    steps = {'cowbell': 'x..x..x.x..x..x.', 'pluck': 'x...x..x....x.x.', 'saw': 'x..x..x..x..x.x.', 'stab': 'x.....x.......x.',
             'keys': 'x.....x...x.....', 'chords': 'x..x..x...x.....', 'strings': 'x.......x.......'}[st['lead']]
    motif = [int(q) for q in r.choice([0, 2, 4, 5, 7, 4, 2, 1], 16)]
    motif[0] = 7 if st['lead'] in ('cowbell', 'saw') else 4
    answer = motif[:8] + [int(q) for q in r.choice([0, 1, 2, 4, 6, 7], 8)]
    for b in range(bars):
        t0 = b * bar
        chord = st['prog'][(b // (1 if soft or st.get('taiko') else 2)) % 4]
        in_intro, build = b < n_in, b == n_in - 1
        breath = brk is not None and b == brk - 1
        full = not in_intro and not breath
        fill = (b + 1) % 4 == 0 and full
        for i in range(16):
            sw = s16 * st.get('swing', 0) * 2 if i % 2 else 0
            at = t0 + i * s16 + sw
            hum = float(r.normal(0, .0015)) if st.get('swing') else 0
            if full or (soft and not in_intro):
                if st['kick'][i] == 'x':
                    put('kick', TK if st.get('taiko') else K, at, 1.0)
                if st['clap'][i] == 'x':
                    put('drum', CL, at + hum, .75 if not soft else .45)
                if st['hat'][i] == 'x':
                    put('drum', HO if i == 14 and b % 2 else H1, at + hum, (.34 if i % 4 else .24) * (.6 if soft else 1))
                if fill and i >= 12 and drums and not soft:
                    put('drum', TK if st.get('taiko') else CL, at, .3 + .12 * (i - 12))
                if style in ('trap', 'drill') and b % 2 and i in (6, 13):
                    for q in range(3):
                        put('drum', H1, at + q * s16 / 3, .26)
            if build and drums and not soft:                 # snare roll that doubles into the drop
                if i < 14 and (i % 4 == 0 or i >= 8 and i % 2 == 0 or i >= 12):
                    put('drum', CL, at, .2 + .03 * i)
            if st['bass'][i] == 'x' and (full or soft):
                nx = next((q for q in range(i + 1, 16) if st['bass'][q] == 'x'), 16)
                f = hz(deg(chord) + (12 if deg(chord) < -5 else 0))
                ln = min(bar, (nx - i) * s16) * .96
                to = hz(deg(chord) + 12) if st.get('slide') and i in (6, 13) else None
                if style in ('house', 'techno', 'dnb'):
                    put('bass', fade(np.tanh(1.8 * saws(f, ln, 3, .006, 900)) * .8, .003, .02), at)
                else:
                    put('bass', bass808(f, ln, st['drive'], to), at, .85 if not soft else .6)
            if steps[i] == 'x' and not breath and not (in_intro and b == 0 and st['lead'] in ('saw', 'stab')):
                d = (answer if b % 4 >= 2 else motif)[i]
                g = .55 if in_intro else 1.0
                f = hz(deg(d + chord if st['lead'] != 'cowbell' else d) + 24)
                if st['lead'] == 'cowbell':
                    put('lead', cowbell(f * 1.0, .32), at, .34 * g)
                elif st['lead'] == 'pluck':
                    put('lead', pluck(f, .9), at, .34 * g)
                elif st['lead'] == 'saw':
                    put('lead', fade(saws(f, s16 * 2.6, 7, .013, 9000), .003, .04), at, .42 * g)
                elif st['lead'] == 'keys':
                    for q in (0, 2, 4, 6):
                        put('lead', keys(hz(deg(chord + q) + 24), beat * 1.9), at + q * .004, .15 * g)
                elif st['lead'] in ('chords', 'stab'):
                    for q in (0, 2, 4):
                        x = saws(hz(deg(chord + q) + 24), s16 * (2.2 if st['lead'] == 'stab' else 3), 5, .009, 5200)
                        put('lead', fade(x * np.exp(-tt(s16 * (2.2 if st['lead'] == 'stab' else 3)) * 6)[:len(x)], .003, .03), at, .2 * g)
        # a bed under everything: it is what makes a quiet intro feel like it is going somewhere
        for q in (0, 2, 4):
            x = saws(hz(deg(chord + q) + 12), bar * 1.04, 5, .007, 1500 if not st['lead'] == 'strings' else 3200)
            put('pad', fade(x, bar * .18, bar * .2), t0, (.16 if in_intro or breath else .07) * (2.2 if st['lead'] == 'strings' or soft else 1))
        if st['lead'] == 'strings':
            f = hz(deg((motif[b % 8] + chord) % 10) + 24)
            put('lead', fade(saws(f, bar * 1.02, 6, .006, 4200), .12, .2), t0, .16)
            if st.get('taiko') and full and b % 2 == 0:
                put('pad', fade(np.tanh(3 * saws(hz(deg(chord)), bar * .9, 5, .01, 700)), .02, .5), t0, .3)
    drop = n_in * bar
    if drums and not soft:
        rl = min(2 * bar, drop)
        if rl > .6:
            put('fx', sfx('riser', rl), drop - rl, .30)
        put('fx', sfx('impact'), drop, .55)
        if brk is not None:
            put('fx', sfx('reverse', bar * .5), brk * bar - bar * .5, .3)
            put('fx', sfx('impact'), brk * bar, .5)
    put('fx', sfx('boom'), bars * bar, .5 if not soft else 0)
    # the pump: everything ducks when the kick lands
    env = np.ones(total)
    if drums:
        shape = 1 - (.72 if not soft else .3) * np.exp(-tt(.26) * 13)
        for b in range(n_in, bars):
            if brk is not None and b == brk - 1:
                continue
            for i in range(16):
                if st['kick'][i] == 'x':
                    j = int((b * bar + i * s16) * SR)
                    seg = env[j:j + len(shape)]
                    seg[:] = np.minimum(seg, shape[:len(seg)])
    # the breath: a beat of near silence right before the drop makes it hit twice as hard
    if drums and not soft:
        for at in [drop] + ([brk * bar] if brk is not None else []):
            a, z = int((at - beat * .5) * SR), int(at * SR)
            if a > 0:
                for k in ('kick', 'drum', 'lead', 'pad', 'bass'):
                    L[k][a:z] *= np.linspace(1, 0, z - a) ** 4
    intro_n = int(drop * SR)

    def muffled(x):                                  # the intro opens up like a door
        y = band(x[:intro_n + SR], 0, 750)
        w = np.clip(np.linspace(0, 1.15, intro_n) ** 2.2, 0, 1)
        out = x.copy()
        out[:intro_n] = y[:intro_n] * (1 - w) + x[:intro_n] * w
        return out

    if intro_n > SR and drums and not soft:
        L['lead'], L['pad'] = muffled(L['lead']), muffled(L['pad'])

    def room(x, g, ms=(31, 47, 73, 113, 157, 211)):
        y = np.zeros((total, 2))
        for q, m in enumerate(ms):
            n = int(m * SR / 1000)
            y[n:, q % 2] += x[:-n] * g * .72 ** q
        return y

    lead2 = L['lead'] * env ** .6
    mono = L['kick'] * .92 + L['drum'] * .62 + L['bass'] * env * .82 + lead2 * .8 + L['pad'] * env + L['fx']
    x = np.stack([mono, mono], 1) + room(lead2, .30) + room(L['pad'] * env, .5) + room(L['drum'], .10) + room(L['fx'], .2)
    if st.get('dust'):
        dust = band(noise(total / SR + .1, 21)[:total], 900, 6000) * .006
        pops = np.zeros(total)
        pops[r.integers(0, total, int(total / SR * 7))] = r.uniform(-.25, .25, int(total / SR * 7))
        x += (dust + band(pops, 700, 8000))[:, None]
    end = int((bars * bar + 1.6) * SR)
    x = x[:end]
    x[-int(1.2 * SR):] *= np.linspace(1, 0, int(1.2 * SR))[:, None]
    body = np.sqrt((x[intro_n:intro_n + int(8 * SR)] ** 2).mean()) + 1e-9
    x = np.tanh(x * (.24 if not soft else .15) / body * 1.25) / 1.05
    beats = [round(i * beat, 4) for i in range(int(len(x) / SR / beat))]
    energy = [(.45 if q < drop - .01 or (brk is not None and (brk - 1) * bar - .01 <= q < brk * bar - .01) else 1.0) for q in beats]
    return x, {'seconds': round(len(x) / SR, 3), 'bpm': bpm, 'beats': beats, 'downbeat': 0,
               'drop': round(drop, 4) if drums and not soft else None, 'energy': energy}


# ---------------------------------------------------------------- library
def library():
    return json.loads(LIB_FILE.read_text()) if LIB_FILE.exists() else []


def remember(entry):
    LIB.mkdir(parents=True, exist_ok=True)
    lib = [e for e in library() if e['file'] != entry['file']] + [entry]
    LIB_FILE.write_text(json.dumps(lib, indent=1))


def make(style, seconds, bpm=None, seed=1, key='A', name=None, out=None):
    x, m = compose(style, seconds, bpm, seed, key)
    out = Path(out) if out else LIB / f'{slug(name or f"{style}-{int(m["bpm"])}-{seed}")}.wav'
    write_wav(out, x)
    m['file'] = str(out)
    out.with_name(out.name + '.beats.json').write_text(json.dumps(m))
    from beats import picture
    picture(m, out.with_name(out.name + '.beats.png'))
    return out, m


def add(file, title, source, licence, url='', credit=''):
    src = Path(file).expanduser().resolve()
    if not src.exists():
        die(f'{src} not found')
    if not source or not licence:
        die('say where the track came from (--source) and what its licence allows (--license): that is the paperwork '
            'the user needs if a platform ever asks')
    LIB.mkdir(parents=True, exist_ok=True)
    dest = LIB / f'{slug(title or src.stem)}{src.suffix.lower()}'
    if src != dest:
        shutil.copy2(src, dest)
    remember({'file': dest.name, 'title': title or src.stem, 'source': source, 'license': licence, 'url': url,
              'credit': credit, 'added': datetime.date.today().isoformat()})
    return dest


def check(file):
    from beats import load
    from render import loudness
    f = Path(file).resolve()
    m = load(f)
    lufs, tp = loudness(f)
    print(f'{f.name}\n  tempo     {m["bpm"]:.1f} BPM')
    print(f'  drop      {"%.2f s" % m["drop"] if m["drop"] is not None else "none found"}')
    print(f'  loudness  {lufs} LUFS, peak {tp} dBTP')
    tip = []
    if m['drop'] is None:
        tip.append('no clear drop: good for steady cuts or under a voice; for a hype edit pick one with a drop')
    elif m['drop'] > 25:
        tip.append(f'the drop is late: the edit will start about {max(0, m["drop"] - 7):.0f} s into the song')
    if m['bpm'] < 95:
        tip.append('slow: cut on every beat, or on half-beats at the drop')
    if lufs is not None and lufs < -22:
        tip.append('very quiet file: look for a better copy')
    for q in tip:
        print(f'  note      {q}')
    print(f'  map       {f}.beats.png')


def audition(names, seconds=12):
    from stylelab import page
    LIB.mkdir(parents=True, exist_ok=True)
    d = LIB / 'audition'
    d.mkdir(exist_ok=True)
    cards = []
    for n in names:
        make(n, seconds, out=d / f'{n}.wav')
        run([ffmpeg(), '-y', '-v', 'error', '-i', d / f'{n}.wav', '-b:a', '160k', d / f'{n}.mp3'])
        (d / f'{n}.wav').unlink()
        cards.append((n, f'{n}.mp3', STYLES[n]['about'] + f' ({STYLES[n]["bpm"]} BPM)'))
        print(f'  {n}')
    out = d / 'audition.html'
    out.write_text(page('Pick your sound', 'Original beats made on your computer. Say which ones you like, which you '
                        'never want to hear again, and what each is missing.', [('Styles', '', 'wide', cards)]))
    import os
    if not os.environ.get('CLIP_NO_OPEN'):
        webbrowser.open(out.as_uri())
    print(f'audition → {out}')


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument('cmd', choices=['make', 'styles', 'audition', 'add', 'list', 'check', 'sfx', 'brief'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--style', default='phonk')
    ap.add_argument('--seconds', type=float, default=30)
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--key', default='A')
    for o in ('name', 'title', 'source', 'license', 'url', 'credit', 'out'):
        ap.add_argument(f'--{o}', default=None)
    a = ap.parse_args()
    if a.cmd == 'styles':
        for n, s in STYLES.items():
            print(f'{n:<10} {s["bpm"]:>3} BPM  {s["about"]}')
    elif a.cmd == 'make':
        out, m = make(a.style, a.seconds, a.bpm, a.seed, a.key, a.name, a.out)
        if out.parent == LIB:
            remember({'file': out.name, 'title': a.name or out.stem, 'source': 'made with Clip Studio (sound.py)',
                      'license': 'original, made on this computer', 'url': '', 'credit': '',
                      'recipe': {'style': a.style, 'seed': a.seed, 'bpm': m['bpm'], 'key': a.key},
                      'added': datetime.date.today().isoformat()})
        print(f'made {out}  ({a.style}, {m["bpm"]:.0f} BPM, {m["seconds"]:.0f} s'
              + (f', drop at {m["drop"]:.2f} s)' if m['drop'] is not None else ', no drop)'))
        print('another take: change --seed. Different energy: --style, --bpm, --key.')
    elif a.cmd == 'audition':
        audition([q for q in (a.args[0].split(',') if a.args else STYLES) if q])
    elif a.cmd == 'add':
        d = add(a.args[0] if a.args else die('which file?'), a.title, a.source, a.license, a.url or '', a.credit or '')
        print(f'saved {d}')
        check(d)
    elif a.cmd == 'list':
        for e in library() or []:
            print(f'{e["file"]:<34} {e["title"]}  ·  {e["source"]}  ·  {e["license"]}' + (f'  ·  credit: {e["credit"]}' if e.get('credit') else ''))
        if not library():
            print('empty. sound.py make, or sound.py add <file>')
    elif a.cmd == 'check':
        check(a.args[0] if a.args else die('which file?'))
    elif a.cmd == 'sfx':
        if not a.args:
            print(', '.join(SFX))
            return
        out = Path(a.args[1]) if len(a.args) > 1 else STUDIO / 'sfx' / f'{a.args[0]}.wav'
        print(write_wav(out, sfx(a.args[0])))
    else:
        s = STYLES.get(a.style) or die(f'unknown style {a.style}')
        bar = 240 / (a.bpm or s['bpm'])
        d = max(1, round(a.seconds / bar * .3)) * bar
        print(f'{a.style} instrumental, {a.bpm or s["bpm"]:.0f} BPM, {a.seconds:.0f} seconds, no vocals. {s["about"]} '
              f'Quiet, filtered intro that builds with a riser, half a beat of silence, then the drop at exactly '
              f'{d:.1f} seconds. Full energy after it, one short breath in the middle, a hard clean ending. '
              'Original melody, not in the style of any named artist.')


if __name__ == '__main__':
    main()
