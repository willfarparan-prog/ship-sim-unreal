"""The Webster's own textures (Tools/landmarks/webster_blender.py), from our own
drawing and from Poly Haven leaves already downloaded (CC0):

    Tools/roads/.venv/bin/python -I Tools/textures/webster_maps.py

Writes Tools/landmarks/models/webster_tex/:
    wear_front.png  what weather has done to the front: a colour multiplier over
                    x -0.5..13.7 m, z 0..17 m (rain streaks off the sills and
                    copings, grime at the foot, uneven paint)
    wear_side.png   the same for the side walls: y 0..41 m, z 0..17 m
    leaf.png        searsia lucida's leaves (alpha cut), turned the hedge's green
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
OUT = os.path.join(TOOLS, "landmarks", "models", "webster_tex")
sys.path.append(os.path.join(TOOLS, "landmarks"))

LEAVES = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")),
                      "Plants", "searsia_lucida_4k.blend", "textures")


def noise(w, h, cell_w, cell_h, rng):
    """Smooth value noise 0..1 with cells of the given size in pixels."""
    small = rng.random((max(2, int(h / cell_h) + 2), max(2, int(w / cell_w) + 2)))
    image = Image.fromarray((small * 255).astype(np.uint8))
    return np.asarray(image.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


class Wall:
    """A wall's multiplier: metres along u (from u0) and up z, 80 pixels a metre."""

    def __init__(self, u0, u1, z1=17.0, ppm=80, seed=1):
        self.u0, self.z1, self.ppm = u0, z1, ppm
        self.w, self.h = int((u1 - u0) * ppm), int(z1 * ppm)
        self.rng = np.random.default_rng(seed)
        self.dirt = np.zeros((self.h, self.w), dtype=np.float32)

    def streak(self, u, z, length, width, strength):
        """A run of rain water down from (u, z), fading and thinning."""
        x = int((u - self.u0) * self.ppm)
        top = int((self.z1 - z) * self.ppm)
        n = int(length * self.ppm)
        half = max(1, int(width * self.ppm / 2))
        if n < 2 or x - 4 * half < 0 or x + 4 * half >= self.w or top < 0:
            return
        n = min(n, self.h - top)
        t = np.linspace(0, 1, n)[:, None]
        across = np.arange(-3 * half, 3 * half + 1)[None, :]
        wander = np.cumsum(self.rng.normal(0, 0.16, n))[:, None]
        profile = np.exp(-((across - wander) / (half * (1.0 - 0.5 * t))) ** 2)
        patch = profile * ((1 - t) ** 1.4) * strength
        view = self.dirt[top:top + n, x - 3 * half:x + 3 * half + 1]
        np.maximum(view, patch.astype(np.float32), out=view)

    def under(self, a, b, z, length, strength, ends=True, between=10):
        """Under a sill or coping from a to b: heavy at its ends, light between."""
        r = self.rng.random
        if ends:
            for u in (a, b):
                for _ in range(3):
                    self.streak(u + (r() - 0.5) * 0.06, z, length * (0.7 + 0.6 * r()), 0.025 + 0.04 * r(), strength)
        for _ in range(int(between * (b - a) / 2)):
            self.streak(a + r() * (b - a), z, length * (0.15 + 0.6 * r()), 0.012 + 0.025 * r(), strength * (0.3 + 0.5 * r()))

    def save(self, name):
        rng = self.rng
        v = self.z1 - np.arange(self.h)[:, None] / self.ppm                  # metres up, per row
        tone = (noise(self.w, self.h, 150, 120, rng) - 0.5) * 0.05 + (noise(self.w, self.h, 34, 34, rng) - 0.5) * 0.028
        splash = noise(self.w, self.h, 9, 7, rng)
        foot = np.clip((1.0 - v) / 1.0, 0, 1) * (0.55 + 0.9 * splash) * 0.22
        dirt = np.asarray(Image.fromarray((np.clip(self.dirt, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255
        dirt = dirt * (0.6 + 0.8 * noise(self.w, self.h, 5, 40, rng))
        amount = np.clip(dirt + foot, 0, 0.6)
        # dirt is warm grey-brown: it takes more of the blue than the red
        rgb = 1 - amount[..., None] * np.array([0.86, 0.98, 1.16], dtype=np.float32)
        rgb = np.clip((rgb + tone[..., None] - 0.012), 0, 1)
        # (power-of-two sizes, so that Unreal makes mips of it; the UVs are 0..1)
        size = (1024, 2048) if self.h > self.w else (2048, 1024)
        Image.fromarray((rgb * 255 + 0.5).astype(np.uint8), "RGB").resize(size, Image.LANCZOS).save(os.path.join(OUT, name))


def front():
    import webster as WB
    wall = Wall(-0.5, 13.7)
    a, b = WB.SIDE_WINDOWS
    for wx0, wx1 in ((a, b), (WB.W - b, WB.W - a), tuple(WB.CENTRE_WINDOWS)):
        for z0, _ in (WB.FLOOR2, WB.FLOOR3):
            wall.under(wx0 - 0.07, wx1 + 0.07, z0 - 0.09, 1.25, 0.34)
    for u0, u1 in ((0.0, WB.CENTRE[0]), (WB.CENTRE[1], WB.W)):
        wall.under(u0 + 0.05, u1 - 0.05, WB.WING_PARAPET - 0.04, 1.6, 0.26, False, 18)
        wall.under(u0 + 0.05, u1 - 0.05, WB.BELT - 0.05, 0.6, 0.22, False, 14)
    wall.under(WB.CENTRE[0] + 0.2, WB.CENTRE[1] - 0.2, WB.CENTRE_PARAPET - 0.05, 1.1, 0.2, False, 14)
    wall.save("wear_front.png")


def side():
    import webster as WB
    wall = Wall(0.0, 41.0, ppm=50, seed=7)
    for y in [1.2] + [5.2 + 4.2 * i for i in range(8)]:
        for z in (WB.FLOOR2[0], WB.FLOOR3[0]):
            wall.under(y - 0.06, y + 1.16, z - 0.08, 1.2, 0.28)
        if y > 3:
            wall.under(y - 0.06, y + 1.16, 1.22, 0.7, 0.24)
    wall.under(0.2, 40.0, WB.WING_PARAPET - 0.02, 2.2, 0.22, False, 14)
    wall.under(0.2, 40.0, WB.BELT - 0.05, 0.8, 0.16, False, 8)
    wall.save("wear_side.png")


def leaf():
    colour = Image.open(os.path.join(LEAVES, "searsia_lucida_diff_4k.jpg")).convert("RGB").resize((1024, 1024), Image.LANCZOS)
    alpha = Image.open(os.path.join(LEAVES, "searsia_lucida_alpha_4k.png")).convert("L").resize((1024, 1024), Image.LANCZOS)
    c = np.asarray(colour, dtype=np.float32) / 255
    # the scan's dusty olive to the fresh yellow-green of the clipped clusia hedge
    c = np.clip((c - 0.45) * 1.15 + 0.45, 0, 1) * np.array([0.86, 1.04, 0.52], dtype=np.float32)
    rgba = np.dstack([np.clip(c, 0, 1), np.asarray(alpha, dtype=np.float32) / 255])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "leaf.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    random.seed(3)
    front()
    side()
    leaf()
    print("wrote wear_front.png, wear_side.png, leaf.png to", OUT)


if __name__ == "__main__":
    main()
