"""Paint the surfaces of the Miami Beach Post Office (Tools/landmarks/post_office.py)
that no scan we hold has, into Tools/textures/ground/ beside the scans (not in git),
for Tools/unreal/setup.py's "landmarks" step:

    Tools/roads/.venv/bin/python -I Tools/textures/postoffice.py

Each surface becomes two 1024 x 1024 PNGs that tile without a seam:
    T_<name>_C  colour, roughness in alpha
    T_<name>_N  normal, DirectX
All of it is our own work (noise made here); the colours are taken from
photographs of the building.
"""
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "ground")
N = 1024


def noise(seed, beta=2.0, lo=1.0, hi=512.0, aniso=1.0):
    """Periodic fractal noise, mean 0, standard deviation 1: white noise shaped
    in the frequency plane (1 / f^beta between lo and hi cycles a tile)."""
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((N, N)))
    fy = np.fft.fftfreq(N)[:, None] * N
    fx = np.fft.fftfreq(N)[None, :] * N
    r = np.sqrt((fx * aniso) ** 2 + fy ** 2)
    amp = np.where((r >= lo) & (r <= hi), np.maximum(r, 1) ** (-beta), 0)
    out = np.fft.ifft2(f * amp).real
    return (out - out.mean()) / (out.std() + 1e-9)


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def rgb(c):
    return np.ones((N, N, 3)) * np.array(c, float) / 255


def save(name, colour, rough, height, metres, depth):
    """height 0..1 over `depth` metres, the tile `metres` across."""
    os.makedirs(OUT, exist_ok=True)
    rgba = np.dstack([np.clip(colour, 0, 1), np.clip(rough, 0, 1)])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_%s_C.png" % name))
    texel = metres / N
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * depth / (2 * texel)
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * depth / (2 * texel)
    n = np.dstack([-dx, -dy, np.ones_like(dx)])  # DirectX: green follows the image down
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "T_%s_N.png" % name))
    print("wrote T_%s_C / _N" % name)


def marble():
    """The entrance's pink marble and the steps (2 m a tile): salmon pink with
    rose and russet veins drawn out along one way, cream clouds."""
    warp = noise(1, 2.2, 1, 64) * 0.16 + noise(2, 1.6, 8, 256) * 0.035
    y, x = np.mgrid[0:N, 0:N] / N

    def veins(cycles_x, cycles_y, seed, sharp):
        phase = (x * cycles_x + y * cycles_y + warp + noise(seed, 2.0, 1, 128) * 0.12) % 1.0
        return (1 - np.abs(2 * phase - 1)) ** sharp

    colour = rgb((214, 164, 140))
    colour = mix(colour, rgb((232, 198, 176)), noise(3, 1.9, 2, 128) * 0.55 + 0.25)
    colour = mix(colour, rgb((196, 130, 108)), noise(4, 1.7, 3, 200) * 0.5)
    big = veins(1, 3, 5, 9) * np.clip(noise(6, 1.8, 2, 40) * 0.7 + 0.5, 0, 1)
    colour = mix(colour, rgb((150, 82, 70)), big * 0.85)
    fine = veins(3, 8, 7, 22) * np.clip(noise(8, 1.5, 4, 80) * 0.6 + 0.35, 0, 1)
    colour = mix(colour, rgb((132, 76, 68)), fine * 0.7)
    cream = veins(2, 5, 9, 16) * np.clip(noise(10, 1.8, 2, 60) * 0.7 + 0.2, 0, 1)
    colour = mix(colour, rgb((242, 226, 208)), cream * 0.8)
    colour *= (1 + noise(11, 0.6, 100, 512) * 0.025)[..., None]
    rough = 0.34 + noise(12, 1.6, 4, 200) * 0.05 + big * 0.08
    height = noise(13, 1.8, 16, 400) * 0.5 + 0.5
    save("PinkMarble", colour, rough, height, 2.0, 0.0008)


def coral():
    """The window frames, copings and carvings (1.2 m): Keys coral limestone,
    buff grey, pitted, with shell and coral fragments, weathered dark in the pits."""
    base = rgb((196, 182, 158))
    base = mix(base, rgb((214, 204, 184)), noise(21, 2.0, 2, 96) * 0.6 + 0.3)
    base = mix(base, rgb((166, 150, 128)), noise(22, 1.6, 6, 256) * 0.45)
    pits = np.clip((noise(23, 0.9, 30, 300) - 1.35) * 1.6, 0, 1)
    holes = np.clip((noise(24, 1.2, 10, 90) - 1.7) * 2.0, 0, 1)
    shells = np.clip((noise(25, 1.0, 18, 140) - 1.5) * 2.2, 0, 1) * np.clip(noise(26, 2.0, 2, 30), 0, 1)
    colour = mix(base, rgb((232, 224, 206)), shells)
    colour = mix(colour, rgb((110, 98, 84)), pits * 0.8 + holes * 0.6)
    weather = np.clip((noise(27, 2.4, 1, 24) - 0.4) * 0.5, 0, 1)
    colour = mix(colour, rgb((112, 110, 100)), weather * 0.55)
    colour *= (1 + noise(28, 0.5, 120, 512) * 0.05)[..., None]
    height = 0.6 + noise(29, 1.8, 8, 200) * 0.08 - pits * 0.35 - holes * 0.5 + shells * 0.12
    rough = 0.86 + pits * 0.08 - shells * 0.1
    save("Coral", colour, rough, height, 1.2, 0.006)


def tile():
    """The roofs' glazed Ludowici tile, blue-green (1.2 m along x 1.25 m up the
    slope: six tiles by five courses), each tile its own glaze, a barrel curve
    across and a step at every course."""
    y, x = np.mgrid[0:N, 0:N] / N
    cols, rows = 6, 5
    rng = np.random.default_rng(31)
    tones = np.array([(66, 146, 168), (78, 160, 176), (56, 128, 156), (90, 168, 180), (62, 138, 164), (72, 150, 166)], float) / 255
    pick = rng.integers(0, len(tones), (rows, cols))
    shade = rng.uniform(0.9, 1.1, (rows, cols))
    row = np.minimum((y * rows).astype(int), rows - 1)
    shift = (row % 2) * 0.5 / cols
    u = (x + shift) * cols
    col = np.floor(u).astype(int) % cols
    fu, fv = u % 1.0, (y * rows) % 1.0
    colour = tones[pick[row, col]] * shade[row, col][..., None]
    colour = mix(colour, rgb((44, 96, 118)), np.clip(noise(32, 2.0, 3, 80) * 0.35, 0, 1))
    colour = mix(colour, rgb((150, 200, 204)), np.clip((noise(33, 1.6, 8, 200) - 1.4) * 0.8, 0, 1))
    barrel = np.sin(np.pi * np.clip(fu, 0.03, 0.97)) ** 0.6
    lap = np.clip((fv - 0.86) / 0.1, 0, 1)        # the shadow under the course above's butt
    gap = np.clip((0.045 - np.minimum(fu, 1 - fu)) / 0.03, 0, 1)
    colour = mix(colour, rgb((24, 52, 66)), gap * 0.85)
    colour = mix(colour, rgb((28, 62, 80)), np.clip((0.07 - fv) / 0.07, 0, 1) * 0.8)
    height = barrel * 0.55 + fv * 0.45 - lap * 0.05 - gap * 0.3
    rough = 0.18 + noise(34, 1.5, 4, 120) * 0.04 + gap * 0.6
    save("RoofTile", colour, rough, height, 1.2, 0.035)


def bronze():
    """Doors, rails, letters (1 m): dark statuary bronze, mottled, with a little
    brown-gold where hands and weather have rubbed it."""
    colour = rgb((106, 94, 76))
    colour = mix(colour, rgb((84, 78, 66)), noise(41, 2.0, 2, 90) * 0.6 + 0.2)
    colour = mix(colour, rgb((146, 120, 84)), np.clip((noise(42, 1.8, 3, 160) - 0.5) * 0.6, 0, 1))
    colour = mix(colour, rgb((100, 116, 100)), np.clip((noise(43, 2.2, 2, 40) - 1.2) * 0.6, 0, 1))
    colour *= (1 + noise(44, 0.6, 100, 512) * 0.04)[..., None]
    rough = 0.38 + noise(45, 1.6, 4, 200) * 0.08
    height = noise(46, 1.6, 20, 400) * 0.15 + 0.5
    save("Bronze", colour, rough, height, 1.0, 0.0015)


if __name__ == "__main__":
    marble()
    coral()
    tile()
    bronze()
