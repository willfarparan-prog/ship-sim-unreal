"""The Freedom Tower's rough stucco, thrown on with a trowel in overlapping strokes: a tiling
3 m of it as a tone (trowel_c.png) and a normal map (trowel_n.png), drawn here from nothing.

  Tools/roads/.venv/bin/python Tools/textures/freedom.py
"""
import os

import numpy as np
from PIL import Image

N, SIZE = 1024, 3.0
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "landmarks", "models", "freedom_tex")
rnd = np.random.RandomState(1925)


def noise(beta, seed):
    r = np.random.RandomState(seed)
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(N), np.fft.fftfreq(N)))
    f[0, 0] = 1
    q = np.fft.ifft2(np.fft.fft2(r.normal(size=(N, N))) * f ** (-beta)).real
    return (q - q.mean()) / q.std()


H = np.zeros((N, N))
warp = noise(1.6, 5) * 0.16
for i in range(1500):
    a, b = rnd.uniform(38, 105), rnd.uniform(16, 42)              # a stroke's half length and width, pixels
    t = rnd.normal(0.35, 0.75)
    cx, cy = rnd.randint(0, N, 2)
    R = int(a * 1.35)
    y, x = np.mgrid[-R:R + 1, -R:R + 1]
    iy, ix = (y + cy) % N, (x + cx) % N
    u, v = x * np.cos(t) + y * np.sin(t), -x * np.sin(t) + y * np.cos(t)
    e = np.sqrt((u / a) ** 2 + (v / b) ** 2) + warp[iy, ix]
    m = np.clip((1.0 - e) / 0.10, 0, 1)                           # a crisp lip
    new = 0.62 * H[iy, ix] + rnd.uniform(0.6, 2.6) + 1.5 * (v / b) * rnd.choice((-1, 1))       # mm; pressed thin along one edge
    H[iy, ix] = H[iy, ix] * (1 - m) + new * m
H += 0.22 * noise(0.9, 8) + 0.5 * noise(1.9, 9)
mm = SIZE * 1000 / N
gx, gy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * mm), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * mm)
k = 1.9
n = np.stack([-gx * k, -gy * k, np.ones_like(H)], -1)             # y down the picture, as the other scans have it
n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255).round().astype(np.uint8)).save(os.path.join(OUT, "trowel_n.png"))
B = np.fft.ifft2(np.fft.fft2(H) * np.exp(-(np.hypot(*np.meshgrid(np.fft.fftfreq(N), np.fft.fftfreq(N))) * 60) ** 2)).real
c = 0.72 + 0.045 * np.clip((H - B) / 1.2, -1.6, 1.0) + 0.018 * noise(1.5, 11) + 0.010 * noise(0.3, 12)
c = np.clip(c, 0, 1)
Image.fromarray((np.stack([c, c * 0.995, c * 0.985], -1) * 255).round().astype(np.uint8)).save(os.path.join(OUT, "trowel_c.png"))
print("trowel", H.std(), n[..., 2].mean())
