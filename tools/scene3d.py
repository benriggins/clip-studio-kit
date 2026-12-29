#!/usr/bin/env python3
"""Real 3D shots with Blender, made in code: titles in solid metal, a loaded barbell with their number on it.

usage:
  scene3d.py setup                                              download Blender once (about 400 MB, free; ask first)
  scene3d.py title "NO DAYS OFF" <out.mp4> [--seconds 2.5] [--accent "#E23B2E"] [--format 9:16] [--still 1.2]
  scene3d.py plates "225" <out.mp4> [--unit LB]                 plates slide on and lock; the number is the user's
  scene3d.py run <scene.py> <out.mp4>                           YOUR own scene: a file with def build(bpy, S, a)

Always look at a --still first: one frame takes seconds, a clip takes minutes (a few on a recent Mac, much longer on an old
PC). Renders one at a time. The result is a normal clip: use it as a shot in hype.json, or as an opener.

build(bpy, S, a) gets Blender, the scene and the arguments (a.text, a.seconds, a.accent as linear RGB, a.W, a.H, a.fps) and
must leave a camera, lights and keyframes behind. This is the place to go wild: water, sparks, cloth, a whole gym.
"""
import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / '.venv-3d'
PY = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
BPY = 'bpy==5.3.1'


def setup():
    uv = shutil.which('uv') or next((str(p) for p in (Path.home() / '.local/bin/uv', Path('/opt/homebrew/bin/uv')) if p.exists()), None)
    if not uv:
        sys.exit('ERROR: uv not found. Run the kit setup again.')
    subprocess.run([uv, 'venv', '--quiet', '--allow-existing', '--python', '3.13', str(VENV)], check=True)
    subprocess.run([uv, 'pip', 'install', '--python', str(PY), BPY], check=True)
    print('Blender is ready')


# ---------------------------------------------------------------- everything below runs inside Blender's Python
def stage(bpy, a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    S.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons.get('cycles')
    S.cycles.device = 'CPU'
    if prefs:                                    # a graphics chip if there is one: Metal on a Mac, OptiX or CUDA on a PC
        for kind in ('METAL', 'OPTIX', 'CUDA', 'HIP'):
            try:
                prefs.preferences.compute_device_type = kind
                prefs.preferences.get_devices()
                if any(d.type == kind for d in prefs.preferences.devices):
                    for d in prefs.preferences.devices:
                        d.use = True
                    S.cycles.device = 'GPU'
                    break
            except TypeError:
                continue
    S.cycles.samples = a.samples
    S.cycles.use_denoising = True
    S.cycles.max_bounces = 5
    S.cycles.use_adaptive_sampling = True
    S.render.use_persistent_data = True
    S.render.resolution_x, S.render.resolution_y = a.W, a.H
    S.render.fps = a.fps
    S.frame_start, S.frame_end = 1, max(2, int(a.seconds * a.fps))
    S.view_settings.view_transform = 'AgX'
    S.view_settings.look = 'AgX - High Contrast'
    S.world = bpy.data.worlds.new('w')
    S.world.use_nodes = True
    S.world.node_tree.nodes['Background'].inputs[0].default_value = (.004, .004, .006, 1)
    return S


def metal(bpy, name, col, rough=.3, met=1.0, scratch=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Metallic'].default_value = met
    b.inputs['Roughness'].default_value = rough
    if scratch:                                  # worn iron: uneven shine and a cast surface
        n, r, bump = nt.nodes.new('ShaderNodeTexNoise'), nt.nodes.new('ShaderNodeMapRange'), nt.nodes.new('ShaderNodeBump')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 9, 8
        r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = rough * .55, min(1, rough * 1.9)
        bump.inputs['Strength'].default_value = .12
        nt.links.new(n.outputs[0], r.inputs['Value'])
        nt.links.new(r.outputs[0], b.inputs['Roughness'])
        nt.links.new(n.outputs[0], bump.inputs['Height'])
        nt.links.new(bump.outputs[0], b.inputs['Normal'])
    return m


def light(bpy, loc, tgt, energy, size, col=(1, 1, 1), sy=None):
    from mathutils import Vector
    d = bpy.data.lights.new('l', 'AREA')
    d.energy, d.size, d.color = energy, size, col
    if sy:
        d.shape, d.size_y = 'RECTANGLE', sy
    o = bpy.data.objects.new('l', d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def camera(bpy, S, loc, tgt, lens=50, f=None):
    from mathutils import Vector
    c = bpy.data.cameras.new('c')
    c.lens, c.sensor_width = lens, 36
    o = bpy.data.objects.new('c', c)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if f:
        c.dof.use_dof, c.dof.aperture_fstop, c.dof.focus_distance = True, f, (Vector(tgt) - Vector(loc)).length
    S.camera = o
    return o


def key(o, path, pairs, fps, how='BEZIER'):
    """pairs: [(seconds, value), …]"""
    for t, v in pairs:
        setattr(o, path, v)
        o.keyframe_insert(path, frame=1 + t * fps)


def floor(bpy, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z))
    bpy.context.object.data.materials.append(metal(bpy, 'floor', (.012, .012, .014), .32, 0))


def text(bpy, s, font, size=1.0, depth=.16, mat=None):
    c = bpy.data.curves.new('t', 'FONT')
    c.body, c.align_x, c.align_y = s, 'CENTER', 'CENTER'
    c.size, c.extrude, c.bevel_depth, c.bevel_resolution = size, depth, .012, 3
    if font:
        c.font = bpy.data.fonts.load(font)
    o = bpy.data.objects.new('t', c)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.pi / 2, 0, 0)
    if mat:
        c.materials.append(mat)
    bpy.context.view_layer.update()
    return o


def build_title(bpy, S, a):
    """Words slam down one by one onto a wet floor, a light sweeps across them, the camera leans in."""
    words = a.text.split() if a.H > a.W else [a.text]
    iron = metal(bpy, 'iron', (.42, .42, .45), .24)
    hot = metal(bpy, 'hot', a.accent, .3, .5)
    lines = [text(bpy, w, a.font, 1.0, .17, hot if i == len(words) - 1 and len(words) > 1 else iron) for i, w in enumerate(words)]
    k = 2.7 / max(o.dimensions.x for o in lines) if a.H > a.W else 5.4 / max(o.dimensions.x for o in lines)
    k = min(k, 2.2)
    hs = [o.dimensions.y for o in lines]
    gap = max(hs) * k * 1.06
    for i, o in enumerate(lines):
        z = (len(lines) - 1 - i) * gap + max(hs) * k / 2 + .02
        t = .10 + i * a.beat
        o.scale = (k, k, k)
        key(o, 'location', [(0, (0, -.2, z + 9)), (max(0, t - .14), (0, -.2, z + 5)), (t, (0, 0, z)), (t + .07, (0, 0, z + .05)), (t + .16, (0, 0, z))], a.fps)
        key(o, 'rotation_euler', [(max(0, t - .14), (math.pi / 2 - .5, .12, 0)), (t, (math.pi / 2, 0, 0))], a.fps)
    floor(bpy)
    h = gap * len(lines)
    light(bpy, (-4, -2.5, h + 1.5), (0, 0, h / 2), 420, 1.2, (1, .86, .72), 3)
    light(bpy, (4.5, 1.5, h + 1), (0, 0, h / 2), 520, .8, tuple(.35 + .65 * v for v in a.accent), 4)
    light(bpy, (0, 5, h + 2.5), (0, 0, h / 2), 500, 3)
    light(bpy, (0, -9, h + 3), (0, 0, h / 2), 420, 7, sy=1.2)      # gives the front faces something to reflect
    sw = light(bpy, (-6, -4.5, h * .6), (0, 0, h / 2), 900, .35, (1, 1, 1), 5)
    key(sw, 'location', [(0, (-7, -4.5, h * .6)), (a.seconds, (7, -4.5, h * .6))], a.fps)
    d = 8.2 if a.H > a.W else 9.5
    cam = camera(bpy, S, (.5, -d, h * .42), (0, 0, h * .50), 50 if a.H > a.W else 55, 4)
    base = [(0, (.9, -d - .4, h * .30))]
    for i in range(len(lines)):                                  # the camera feels every landing
        t = .10 + i * a.beat
        x, y, z = .9 - .8 * t / a.seconds, -d - .4 + 1.0 * t / a.seconds, h * .34
        base += [(t, (x, y, z)), (t + .035, (x + .03, y, z - .07)), (t + .09, (x - .02, y, z + .03)), (t + .16, (x, y, z))]
    key(cam, 'location', base + [(a.seconds, (.1, -d + .6, h * .38))], a.fps)


def build_plates(bpy, S, a):
    """Plates slide onto the bar and lock, one after another; the last one carries the number."""
    steel, iron, hot = metal(bpy, 'steel', (.62, .62, .65), .2), metal(bpy, 'iron', (.05, .05, .055), .42, .7), metal(bpy, 'hot', tuple(v * .6 for v in a.accent), .42, .15)

    def disc(r, th, m, x):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=r, depth=th, location=(x, 0, 1.4), rotation=(0, math.pi / 2, 0))
        o = bpy.context.object
        o.data.materials.append(m)
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments = .035, 4
        bpy.ops.object.shade_auto_smooth()
        return o
    disc(.07, 9, steel, 0)
    disc(.12, 2.4, steel, 1.55)
    n = 4
    face = None
    for i in range(n):
        x, m = .55 + i * .30, hot if i == n - 1 else iron
        parts = [disc(1.12 if i else 1.16, .25, m, x)]
        for r, w in ((.98, .03), (.42, .035)):
            bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=w, major_segments=128, location=(x + .125, 0, 1.4), rotation=(0, math.pi / 2, 0))
            bpy.context.object.data.materials.append(m if r > .9 else steel)
            bpy.ops.object.shade_smooth()
            parts.append(bpy.context.object)
        if i == n - 1:
            for s, z, k in ((a.text, 2.05, .46), (a.unit, .78, .34)):
                if s:
                    t = text(bpy, s, a.font, k, .03, steel)
                    t.rotation_euler = (math.pi / 2, 0, math.pi / 2)
                    t.location = (x + .15, 0, z)
                    parts.append(t)
            face = x + .15
        t = .12 + i * a.beat
        for o in parts:
            p = tuple(o.location)
            key(o, 'location', [(0, (p[0] + 5, *p[1:])), (max(0, t - .22), (p[0] + 3.2, *p[1:])), (t, p), (t + .05, (p[0] + .035, *p[1:])), (t + .11, p)], a.fps)
    floor(bpy)
    light(bpy, (5, -3.5, 4), (.8, 0, 1.4), 520, 1.0, (1, .87, .74), 3)
    light(bpy, (4, 4, 2.5), (.8, 0, 1.4), 420, .8, tuple(.4 + .6 * v for v in a.accent), 3)
    light(bpy, (-3, -4, 5), (0, 0, 1.4), 380, 2)
    sw = light(bpy, (7, -5, 2), (face, 0, 1.4), 520, .3, (1, 1, 1), 4)
    key(sw, 'location', [(0, (7, -6, 2)), (a.seconds, (7, 5, 2.4))], a.fps)
    d = 1.0 if a.H > a.W else .72
    cam = camera(bpy, S, (6.6 * d + 1.6, -5.2 * d, 1.9), (.9, 0, 1.4), 46, 2.8)
    end = camera(bpy, S, (6.3 * d + 1.6, -1.6 * d, 1.55), (.9, 0, 1.42), 46, 2.8)
    p1, r1 = tuple(end.location), tuple(end.rotation_euler)
    p0, r0 = tuple(cam.location), tuple(cam.rotation_euler)
    S.camera = cam
    key(cam, 'location', [(0, p0), (.12 + n * a.beat, p1), (a.seconds, (p1[0] - .5, p1[1] + .5, p1[2]))], a.fps)
    key(cam, 'rotation_euler', [(0, r0), (.12 + n * a.beat, r1), (a.seconds, r1)], a.fps)


def inside(a):
    import bpy
    S = stage(bpy, a)
    if a.cmd == 'run':
        import importlib.util
        spec = importlib.util.spec_from_file_location('scene', a.text)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.build(bpy, S, a)
    else:
        {'title': build_title, 'plates': build_plates}[a.cmd](bpy, S, a)
    S.render.image_settings.file_format = 'PNG'
    S.render.use_motion_blur = a.still is None
    frames = [1 + int(a.still * a.fps)] if a.still is not None else range(S.frame_start, S.frame_end + 1)
    for f in frames:
        S.frame_set(f)
        S.render.filepath = str(Path(a.tmp) / f'{f:05d}.png')
        bpy.ops.render.render(write_still=True)
        print(f'@frame {f}', flush=True)


def outside(argv, a):
    sys.path.insert(0, str(Path(__file__).parent))
    from _common import CANVAS, FONTS, brand_or_empty, die, ffmpeg, run
    from hype import OneAtATime
    if not PY.exists():
        die('3D needs Blender, a free one-time download of about 400 MB. Ask the user, then run: scene3d.py setup')
    f = brand_or_empty().get('fonts', {}).get('captions', {}).get('file')
    font = next((str(p) for p in ((ROOT / f) if f else FONTS / '-', FONTS / 'Anton-Regular.ttf') if p.is_file()), '')
    b = brand_or_empty()
    acc = a.accent or b.get('hype', {}).get('accent') or b.get('colors', {}).get('accent') or '#E23B2E'
    W, H = CANVAS[a.format]
    k = a.scale
    with tempfile.TemporaryDirectory() as td, OneAtATime():
        cmd = [str(PY), str(Path(__file__).resolve()), a.cmd, a.text, a.out, '--inside', '--tmp', td, '--font', font, '--accent', acc, '--seconds', str(a.seconds),
               '--W', str(int(W * k) // 2 * 2), '--H', str(int(H * k) // 2 * 2), '--fps', str(a.fps), '--samples', str(a.samples), '--beat', str(a.beat), '--unit', a.unit]
        if a.still is not None:
            cmd += ['--still', str(a.still)]
        total = 1 if a.still is not None else int(a.seconds * a.fps)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        tail, n = [], 0
        for ln in p.stdout:
            tail = (tail + [ln.rstrip()])[-12:]
            if ln.startswith('@frame'):
                n += 1
                if n % 15 == 0:
                    print(f'  {n} of {total} frames', flush=True)
        if p.wait() or n < total:
            die('Blender stopped:\n' + '\n'.join(tail))
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        if a.still is not None:
            shutil.copy(next(Path(td).glob('*.png')), out.with_suffix('.png'))
            print(f'still → {out.with_suffix(".png")}')
        else:
            run([ffmpeg(), '-y', '-v', 'error', '-framerate', a.fps, '-start_number', 1, '-i', Path(td) / '%05d.png', '-vf',
                 f'scale={W}:{H}:flags=lanczos', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out])
            print(f'3D clip → {out}')


def main():
    argv = sys.argv[1:]
    if argv[:1] == ['setup']:
        return setup()
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument('cmd', choices=['title', 'plates', 'run'])
    ap.add_argument('text')
    ap.add_argument('out')
    ap.add_argument('--seconds', type=float, default=2.5)
    ap.add_argument('--format', default='9:16')
    ap.add_argument('--accent')
    ap.add_argument('--unit', default='')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--beat', type=float, default=.42, help='seconds between landings: 60 / BPM puts them on the beat')
    ap.add_argument('--still', type=float, help='render one frame at this second')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--scale', type=float, default=.75, help='render size against the final size (1 = full)')
    for h in ('--tmp', '--font'):
        ap.add_argument(h, help=argparse.SUPPRESS)
    ap.add_argument('--W', type=int, help=argparse.SUPPRESS)
    ap.add_argument('--H', type=int, help=argparse.SUPPRESS)
    ap.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.inside:
        h = a.accent.lstrip('#')
        a.accent = tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
        inside(a)
    else:
        outside(argv, a)


if __name__ == '__main__':
    main()
