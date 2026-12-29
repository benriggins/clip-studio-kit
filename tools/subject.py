"""Find the person in a frame, on any computer: a soft mask, 0-255, the size of the frame.

Uses MediaPipe Selfie Segmentation (Apache-2.0, 249 KB, tools/models/) through OpenCV, so there is nothing extra to
install and nothing leaves the computer. It is trained on people near the camera: on a small or half-hidden figure it
can miss, and then the caller falls back to an effect that needs no mask. Always look at a frame before shipping one.

usage: subject.py <image> <mask.png>       try it on one frame
"""
import sys
from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).parent / 'models' / 'selfie_segmentation.tflite'
_net = None


def _infer(rgb):
    global _net
    if _net is None:
        _net = cv2.dnn.readNetFromTFLite(str(MODEL))
    blob = cv2.dnn.blobFromImage(rgb, 1 / 255, (256, 256))
    _net.setInput(blob)
    return cv2.resize(np.squeeze(_net.forward()).astype(np.float32), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)


def mask(rgb):
    """Two passes: find the person, then look again closer. Edges are snapped to the picture. None = no clear subject."""
    h, w = rgb.shape[:2]
    s = min(1.0, 720 / max(h, w))
    im = cv2.resize(rgb, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    H, W = im.shape[:2]
    m = _infer(im)
    ys, xs = np.where(m > .5)
    if len(ys) < .012 * H * W:
        return None
    x0, x1, y0, y1 = np.percentile(xs, 1), np.percentile(xs, 99), np.percentile(ys, 1), np.percentile(ys, 99)
    px, py = .28 * (x1 - x0) + 12, .16 * (y1 - y0) + 12
    a, b, c, d = int(max(0, x0 - px)), int(min(W, x1 + px)), int(max(0, y0 - py)), int(min(H, y1 + py))
    if (b - a) * (d - c) < .8 * H * W and b - a > 60 and d - c > 60:
        near = np.zeros_like(m)
        near[c:d, a:b] = _infer(im[c:d, a:b])
        m = np.maximum(near, .55 * m)
    m = np.clip(m, 0, 1)
    if hasattr(cv2, 'ximgproc'):
        m = cv2.ximgproc.guidedFilter(im, m, 8, 1e-3)
    else:                                          # guided filter by hand: hug the edges in the picture
        g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        k = (17, 17)
        mg, mm = cv2.blur(g, k), cv2.blur(m, k)
        A = (cv2.blur(g * m, k) - mg * mm) / (cv2.blur(g * g, k) - mg * mg + 2e-3)
        m = cv2.blur(A, k) * g + cv2.blur(mm - A * mg, k)
    m = np.clip((m - .32) / .36, 0, 1)
    if m.mean() < .012 or m.mean() > .93:
        return None
    return cv2.resize((m * 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    im = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    r = mask(im)
    if r is None:
        sys.exit('no clear subject')
    cv2.imwrite(sys.argv[2], r)
    print(f'subject covers {100 * (r > 127).mean():.0f}% of the frame → {sys.argv[2]}')
