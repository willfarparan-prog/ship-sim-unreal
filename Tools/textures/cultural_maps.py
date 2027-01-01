"""Paint the quarry tile of the Miami-Dade Cultural Center's plaza
(Tools/landmarks/cultural_center.py) into Tools/textures/ground/ beside the scans
(not in git), for Tools/unreal/setup.py's "landmarks" step:

    Tools/roads/.venv/bin/python -I Tools/textures/cultural_maps.py

T_Quarry_C (colour, roughness in alpha) and T_Quarry_N, 2048 x 2048, one repeat of
Philip Johnson's crosshatch: 28 x 28 six-inch tiles, 4.2672 m square. The layout was
counted tile by tile off plaza photographs and an aerial: buff tiles crossed by pairs
of brick-red diagonals three tiles wide, a red stepped diamond in the middle of each
field. The colours are matched by eye; every tile is painted here.
"""
import os

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ground")
N, K, SIZE = 2048, 28, 4.2672


def noise(seed, power, lo, hi):
    """Tiling noise, mean 0, deviation 1, of `lo` to `hi` waves across."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(N) * N
    r = np.hypot(*np.meshgrid(f, f))
    amp = np.where((r >= lo) & (r <= hi), np.maximum(r, 1) ** -power, 0)
    v = np.fft.ifft2(np.fft.fft2(rng.normal(size=(N, N))) * amp).real
    return (v - v.mean()) / v.std()


def red(i, j):
    """Whether tile (i, j) from a field's centre is red."""
    a, b = (i + j + 14) % 28 - 14, (i - j + 14) % 28 - 14
    band = np.isin(np.abs(a), (9, 10, 11)) | np.isin(np.abs(b), (9, 10, 11))
    heart = (np.maximum(np.abs(a), np.abs(b)) <= 2)
    return band | heart


def main():
    y, x = np.mgrid[0:N, 0:N] / N * K
    i, j = x.astype(int), y.astype(int)
    fx, fy = np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1)
    rng = np.random.default_rng(1983)
    shade = rng.normal(1, .040, (K, K))[j, i]
    warm = rng.normal(0, .025, (K, K))[j, i]
    buff, brick = np.array([.770, .625, .465]), np.array([.500, .205, .155])
    r = red(i, j)[..., None]
    c = np.where(r, brick, buff) * shade[..., None]
    c = c * np.stack([1 + warm, 1 - 0 * warm, 1 - warm], -1)
    c *= (1 + .045 * noise(1, 1.3, 1, 10) + .035 * noise(2, .8, 60, 700))[..., None]
    grime = np.clip(noise(3, 1.6, 2, 60) - .9, 0, 1.4)[..., None]
    c *= 1 - .08 * grime
    d = np.minimum(fx, fy) * SIZE / K + noise(4, 1.0, 30, 300) * .0003
    joint = np.clip((.0052 - d) / .0016, 0, 1)
    grout = np.array([.40, .345, .285]) * (1 + .10 * noise(5, 1.2, 2, 200))[..., None]
    c = c * (1 - joint[..., None]) + grout * joint[..., None]
    rough = np.clip(.60 + .05 * noise(6, 1.2, 3, 200) + .28 * joint, 0, 1)
    h = (np.clip(d / .009, 0, 1) ** .5) * .0022 + rng.normal(0, .00025, (K, K))[j, i] + .00012 * noise(7, .8, 60, 600)
    s = N / SIZE / 2
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    put = lambda a: (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(put(np.concatenate([c, rough[..., None]], -1)), "RGBA").save(os.path.join(OUT, "T_Quarry_C.png"))
    Image.fromarray(put(n * .5 + .5), "RGB").save(os.path.join(OUT, "T_Quarry_N.png"))


if __name__ == "__main__":
    main()
