"""The Old Federal Building's own textures (Tools/landmarks/dyer_blender.py and
the game's M_LandmarkAshlar), all our own work: noise made here, colours taken
from photographs of the building (Wikimedia Commons, 2014-2022) and Google
Street View of October 2026 (looked at, nothing taken from them).

    Tools/roads/.venv/bin/python -I Tools/textures/dyer_maps.py

Writes Tools/landmarks/models/dyer_tex/:
    stone_c.png / stone_n.png    Florida keystone, 2.44 m a tile: cream coral
                                 limestone with its fossil pits and voids, shell
                                 and coral fragments, salmon and grey patches;
                                 roughness in alpha; normal DirectX
    joints_c.png / joints_n.png  the ashlar's coursing, 4.88 x 2.44 m a tile
                                 (0.61 m courses, blocks about 1.2 m, broken
                                 joints): a multiplier, each block its own tone,
                                 and the joints' grooves
    tile_c.png / tile_n.png      the roofs' terracotta barrel tile, 1.2 m along
                                 the eave by 1.25 m up the slope
    wear_front.png               the east front's weathering: a multiplier over
                                 x -0.5..78.2 m, z 0..20 m (grey patina heavier
                                 up high, streaks down from every cornice, sill
                                 and capital, soot under the big cornice, algae
                                 at the foot, the salmon stains of the pavilions)
    wear_side.png                the same for the north and south fronts, y 0..68 m
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
OUT = os.path.join(TOOLS, "landmarks", "models", "dyer_tex")
sys.path.insert(0, os.path.join(TOOLS, "landmarks"))


def noise(shape, seed, beta=2.0, lo=1.0, hi=None, aniso=1.0):
    """Periodic fractal noise, mean 0, sd 1: white noise shaped as 1/f^beta
    between lo and hi cycles a tile (tiles without a seam)."""
    h, w = shape
    hi = hi or max(h, w) / 2
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None] * h
    fx = np.fft.fftfreq(w)[None, :] * w
    r = np.sqrt((fx * aniso) ** 2 + fy ** 2)
    amp = np.where((r >= lo) & (r <= hi), np.maximum(r, 1) ** (-beta), 0)
    out = np.fft.ifft2(f * amp).real
    return ((out - out.mean()) / (out.std() + 1e-9)).astype(np.float32)


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def rgb(shape, c):
    return np.ones(shape + (3,), np.float32) * np.array(c, np.float32) / 255


def normal_map(height, metres_x, depth):
    """DirectX normals of a height field 0..1 over `depth` metres; the map is `metres_x` wide."""
    texel = metres_x / height.shape[1]
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * depth / (2 * texel)
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * depth / (2 * texel)
    n = np.dstack([-dx, -dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n


def save_rgba(name, colour, alpha):
    rgba = np.dstack([np.clip(colour, 0, 1), np.clip(alpha, 0, 1)])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, name))


def save_rgb(name, colour):
    Image.fromarray((np.clip(colour, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, name))


def blobs(shape, seed, count, r0, r1):
    """Round pits of radius r0..r1 pixels (a 0..1 depth), wrapped at the edges."""
    h, w = shape
    rng = np.random.default_rng(seed)
    out = np.zeros(shape, np.float32)
    for _ in range(count):
        r = r0 * (r1 / r0) ** rng.random() if r1 > r0 else r0
        cx, cy = rng.random() * w, rng.random() * h
        k = int(r * 1.6) + 2
        ys, xs = np.mgrid[-k:k + 1, -k:k + 1]
        sx, sy = 1 + 0.5 * rng.standard_normal() * 0.4, 1 + 0.5 * rng.standard_normal() * 0.4
        d = np.sqrt((xs / sx) ** 2 + (ys / sy) ** 2) / r
        pit = np.clip(1 - d, 0, 1) ** 0.6
        iy = (np.arange(-k, k + 1) + int(cy)) % h
        ix = (np.arange(-k, k + 1) + int(cx)) % w
        out[np.ix_(iy, ix)] = np.maximum(out[np.ix_(iy, ix)], pit)
    return out


# --- Keystone ------------------------------------------------------------------
def stone():
    """2048 px over 2.44 m (1.2 mm a pixel)."""
    S = (2048, 2048)
    base = rgb(S, (222, 214, 194))
    base = mix(base, rgb(S, (236, 230, 214)), noise(S, 1, 2.0, 2, 80) * 0.5 + 0.35)
    base = mix(base, rgb(S, (196, 186, 164)), noise(S, 2, 1.7, 4, 300) * 0.35 + 0.1)
    # salmon and ochre patches where iron stains the rock
    salmon = np.clip((noise(S, 3, 2.2, 2, 60) - 0.9) * 0.7, 0, 1) * np.clip(noise(S, 4, 1.4, 8, 300) * 0.5 + 0.6, 0, 1)
    base = mix(base, rgb(S, (226, 186, 158)), salmon * 0.55)
    # fossil fragments: pale shells and coral heads, fine branching
    shells = np.clip((noise(S, 5, 1.1, 24, 260) - 1.55) * 2.0, 0, 1) * np.clip(noise(S, 6, 2.0, 2, 40) + 0.4, 0, 1)
    coral = np.clip((np.abs(noise(S, 7, 1.6, 6, 120)) < 0.08) * 1.0 * np.clip(noise(S, 8, 2.0, 2, 30) - 0.3, 0, 1), 0, 1)
    colour = mix(base, rgb(S, (244, 240, 228)), shells * 0.9)
    colour = mix(colour, rgb(S, (204, 192, 170)), coral * 0.5)
    # the pores: many small pits and a few deep voids, dark inside
    pores = np.clip((noise(S, 9, 0.7, 60, 900) - 1.25) * 1.4, 0, 1)
    # voids: irregular, most a few millimetres, a few a couple of centimetres
    ragged = np.clip(noise(S, 15, 1.2, 40, 700) * 0.5 + 0.75, 0, 1)
    voids = blobs(S, 10, 2600, 1.5, 6) * 0.8 + blobs(S, 11, 320, 5, 22) * 0.95
    voids = np.clip((voids * ragged - 0.1) * 1.4, 0, 1)
    colour = mix(colour, rgb(S, (120, 112, 98)), pores * 0.75)
    colour = mix(colour, rgb(S, (96, 88, 76)), voids * 0.8)
    # grey grime gathers in the open texture
    grime = np.clip((noise(S, 12, 2.3, 1, 30) - 0.2) * 0.45, 0, 1)
    colour = mix(colour, rgb(S, (150, 146, 136)), grime * 0.35)
    colour *= (1 + noise(S, 13, 0.4, 200, 1024) * 0.035)[..., None]
    height = 0.65 + noise(S, 14, 1.9, 6, 300) * 0.06 - pores * 0.25 - voids * 0.65 + shells * 0.08
    rough = 0.84 + pores * 0.08 + voids * 0.06 - shells * 0.12
    save_rgba("stone_c.png", colour, rough)
    save_rgb("stone_n.png", normal_map(height, 2.44, 0.012) * 0.5 + 0.5)


def joints():
    """2048 x 1024 px over 4.88 x 2.44 m: four 0.61 m courses of blocks about
    1.22 m long (0.9 to 1.6), each course's joints broken from the last."""
    H, Wd = 1024, 2048
    ppm = Wd / 4.88
    rng = np.random.default_rng(21)
    tone = np.ones((H, Wd), np.float32)
    groove = np.zeros((H, Wd), np.float32)
    course_px = H / 4
    ys = np.arange(H)[:, None]
    xs = np.arange(Wd)[None, :]
    for c in range(4):
        y0, y1 = int(c * course_px), int((c + 1) * course_px)
        # joints along this course: random lengths that close the 4.88 m loop
        start = rng.uniform(0, 1.2)
        cuts, at = [start], start
        while True:
            at += rng.uniform(0.9, 1.6)
            if at > start + 4.88 - 0.8:
                break
            cuts.append(at)
        order = sorted(int(u * ppm) % Wd for u in cuts)
        for i, e in enumerate(order):
            nxt = order[(i + 1) % len(order)]
            span = ((xs - e) % Wd) < ((nxt - e) % Wd or Wd)
            tone[y0:y1][np.broadcast_to(span, (y1 - y0, Wd))] = rng.uniform(0.90, 1.08)
        for e in order:
            d = np.abs(((xs - e + Wd / 2) % Wd) - Wd / 2)
            g = np.clip(1 - d / 3.2, 0, 1)
            groove[y0:y1] = np.maximum(groove[y0:y1], np.broadcast_to(g, (y1 - y0, Wd)))
        d = np.minimum(np.abs(ys - y0), np.abs(ys - y1))
        groove = np.maximum(groove, np.clip(1 - d / 3.2, 0, 1) * np.ones((1, Wd)))
    # the arrises are worn: a joint wanders a little in width
    wobble = noise((H, Wd), 22, 1.5, 4, 200) * 0.25 + 1
    groove = np.clip(groove * wobble, 0, 1)
    tone_noise = noise((H, Wd), 23, 2.0, 2, 40) * 0.025
    mult = (tone + tone_noise)[..., None] * np.ones(3, np.float32)
    # mortar is a grey-buff lime, a touch darker than the stone, in shadow inside the groove
    mult = mix(mult, np.ones((H, Wd, 3), np.float32) * np.array([0.70, 0.68, 0.64], np.float32), groove * 0.85)
    save_rgb("joints_c.png", mult)
    save_rgb("joints_n.png", normal_map(1 - groove, 4.88, 0.006) * 0.5 + 0.5)


# --- Roof tile -----------------------------------------------------------------
def tile():
    """Spanish barrel tile, 1024 px over 1.2 m along the eave and 1.25 m up the
    slope: six pans and caps across, five courses, each tile its own fired
    colour, lichen and grime in the pans."""
    N = 1024
    y, x = np.mgrid[0:N, 0:N] / N
    cols, rows = 6, 5
    rng = np.random.default_rng(31)
    tones = np.array([(176, 86, 58), (160, 74, 50), (188, 102, 70), (148, 70, 48), (170, 92, 62), (196, 112, 78)], np.float32) / 255
    pick = rng.integers(0, len(tones), (rows, cols))
    shade = rng.uniform(0.88, 1.08, (rows, cols)).astype(np.float32)
    row = np.minimum((y * rows).astype(int), rows - 1)
    u = x * cols
    col = np.floor(u).astype(int) % cols
    fu, fv = u % 1.0, (y * rows) % 1.0
    colour = tones[pick[row, col]] * shade[row, col][..., None]
    cap = np.abs(fu - 0.5) < 0.27                       # the caps ride over the pans' joints
    S = (N, N)
    colour = mix(colour, rgb(S, (104, 58, 44)), np.clip(noise(S, 32, 2.0, 3, 80) * 0.3, 0, 1))
    lichen = np.clip((noise(S, 33, 1.5, 8, 260) - 1.3) * 1.2, 0, 1)
    colour = mix(colour, rgb(S, (70, 66, 58)), lichen * 0.7)
    colour = mix(colour, rgb(S, (150, 140, 120)), np.clip((noise(S, 35, 1.8, 6, 200) - 1.5) * 0.9, 0, 1) * 0.5)
    profile = np.where(cap, np.clip(np.cos(np.pi * (fu - 0.5) / 0.54), 0, 1) ** 0.5, 0.0)
    pan = ~cap
    channel = np.where(pan, -0.25, 0.0)
    shadow = pan * np.clip(1 - np.minimum(np.abs(fu - 0.23), np.abs(fu - 0.77)) / 0.06, 0, 1)
    colour = mix(colour, rgb(S, (52, 30, 24)), shadow * 0.55)
    colour = mix(colour, rgb(S, (60, 34, 26)), np.clip((0.07 - fv) / 0.07, 0, 1) * cap * 0.7)
    height = profile * 0.75 + channel + fv * 0.25
    rough = 0.72 + noise(S, 34, 1.5, 4, 120) * 0.05 + lichen * 0.1
    save_rgba("tile_c.png", colour, rough)
    save_rgb("tile_n.png", normal_map(height, 1.2, 0.07) * 0.5 + 0.5)


# --- Weathering by place ----------------------------------------------------------
def value_noise(w, h, cell_w, cell_h, rng):
    small = rng.random((max(2, int(h / cell_h) + 2), max(2, int(w / cell_w) + 2)))
    image = Image.fromarray((small * 255).astype(np.uint8))
    return np.asarray(image.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


class Wall:
    """A wall's multiplier: metres along u (from u0) and up z (0..z1)."""

    def __init__(self, u0, u1, z1=20.0, ppm=48, seed=1):
        self.u0, self.z1, self.ppm = u0, z1, ppm
        self.w, self.h = int((u1 - u0) * ppm), int(z1 * ppm)
        self.rng = np.random.default_rng(seed)
        self.dirt = np.zeros((self.h, self.w), np.float32)
        self.soot = np.zeros((self.h, self.w), np.float32)
        self.salmon = np.zeros((self.h, self.w), np.float32)
        self.v = self.z1 - np.arange(self.h)[:, None] / self.ppm

    def px(self, u, z):
        return int((u - self.u0) * self.ppm), int((self.z1 - z) * self.ppm)

    def streak(self, u, z, length, width, strength):
        x, top = self.px(u, z)
        n = int(length * self.ppm)
        half = max(1, int(width * self.ppm / 2))
        if n < 2 or x - 3 * half < 0 or x + 3 * half >= self.w or top < 0 or top >= self.h:
            return
        n = min(n, self.h - top)
        t = np.linspace(0, 1, n)[:, None]
        across = np.arange(-3 * half, 3 * half + 1)[None, :]
        wander = np.cumsum(self.rng.normal(0, 0.12, n))[:, None]
        profile = np.exp(-((across - wander) / (half * (1.0 - 0.45 * t))) ** 2)
        patch = profile * ((1 - t) ** 1.2) * strength
        view = self.dirt[top:top + n, x - 3 * half:x + 3 * half + 1]
        np.maximum(view, patch.astype(np.float32), out=view)

    def under(self, a, b, z, length, strength, density=10, ends=True):
        """Rain off a ledge from a to b: thicker at its ends, a curtain of thin runs between."""
        r = self.rng.random
        if ends:
            for u in (a, b):
                for _ in range(3):
                    self.streak(u + (r() - 0.5) * 0.08, z, length * (0.7 + 0.6 * r()), 0.04 + 0.05 * r(), strength)
        for _ in range(int(density * (b - a))):
            self.streak(a + r() * (b - a), z, length * (0.15 + 0.85 * r()), 0.015 + 0.05 * r(), strength * (0.25 + 0.6 * r()))

    def band(self, a, b, z0, z1, strength, grid=(0.5, 0.35)):
        """Soot and patina in a band (under a cornice's soffit), mottled."""
        x0, t = self.px(a, z1)
        x1, bo = self.px(b, z0)
        x0, x1 = max(0, x0), min(self.w, x1)
        t, bo = max(0, t), min(self.h, bo)
        if x1 <= x0 or bo <= t:
            return
        m = value_noise(x1 - x0, bo - t, grid[0] * self.ppm, grid[1] * self.ppm, self.rng)
        np.maximum(self.soot[t:bo, x0:x1], strength * np.clip(m * 1.6 - 0.25, 0, 1.3), out=self.soot[t:bo, x0:x1])

    def stain(self, a, b, z0, z1, strength):
        """The salmon iron stains in the stone of a wall."""
        x0, t = self.px(a, z1)
        x1, bo = self.px(b, z0)
        x0, x1 = max(0, x0), min(self.w, x1)
        t, bo = max(0, t), min(self.h, bo)
        m = value_noise(x1 - x0, bo - t, 1.1 * self.ppm, 0.8 * self.ppm, self.rng)
        np.maximum(self.salmon[t:bo, x0:x1], np.clip((m - 0.5) * 2.2, 0, 1) * strength, out=self.salmon[t:bo, x0:x1])

    def save(self, name, size, foot=2.0):
        rng, v = self.rng, self.v
        tone = (value_noise(self.w, self.h, 120, 90, rng) - 0.5) * 0.06 + (value_noise(self.w, self.h, 30, 26, rng) - 0.5) * 0.035
        # the whole front greys with height (more rain and less people rubbing it clean)
        patina = np.clip((v - 3) / 14, 0, 1) * 0.10 * (0.6 + 0.8 * value_noise(self.w, self.h, 60, 40, rng))
        splash = value_noise(self.w, self.h, 10, 6, rng)
        algae = np.clip((foot * 0.55 - v) / (foot * 0.55), 0, 1) ** 1.5 * np.clip(splash * 1.4 - 0.2, 0, 1) * 0.22
        dirt = np.asarray(Image.fromarray((np.clip(self.dirt, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(1.0)), np.float32) / 255
        dirt = dirt * (0.55 + 0.9 * value_noise(self.w, self.h, 4, 30, rng))
        soot = np.asarray(Image.fromarray((np.clip(self.soot, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(2.0)), np.float32) / 255
        grey = np.clip(dirt + patina + soot, 0, 0.72)
        # grey-black weathering takes a little more of the warm colour; algae is green-black
        out = 1 - grey[..., None] * np.array([0.92, 0.94, 0.96], np.float32)
        out = out * (1 - algae[..., None] * np.array([0.95, 0.85, 0.95], np.float32))
        sal = np.asarray(Image.fromarray((np.clip(self.salmon, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(6.0)), np.float32) / 255
        out = out * (1 - sal[..., None] * np.array([-0.02, 0.14, 0.24], np.float32))
        out = np.clip(out + tone[..., None], 0, 1.05) / 1.05
        Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").resize(size, Image.LANCZOS).save(
            os.path.join(OUT, name))


def front():
    import dyer as DY
    wall = Wall(-0.5, DY.W + 0.5, seed=3)
    B = DY.B
    # the big cornice over the colonnade: its soffit and the frieze under it
    wall.band(DY.BLOCK[0], DY.W - DY.BLOCK[0], B + DY.ARCHITRAVE[0] - 0.2, B + DY.CORNICE[1], 0.16, (1.4, 0.5))
    # streaks off it down the colonnade and the columns
    wall.under(DY.BLOCK[0], DY.W - DY.BLOCK[0], B + DY.ARCHITRAVE[0], 4.5, 0.30, density=6, ends=False)
    for x in DY.column_xs():
        for s in (-0.42, 0.42):
            wall.streak(x + s, B + DY.CAPITAL[0], 3.5 + 3 * wall.rng.random(), 0.06, 0.22)
    # the attic: rain off its cornice, the crest and the windows' sills
    wall.under(0.2, DY.W - 0.2, B + DY.ATTIC_EAVE - 0.3, 2.6, 0.34, density=12)
    wall.band(0.2, DY.W - 0.2, B + DY.ATTIC_EAVE - 0.8, B + DY.ATTIC_EAVE, 0.22)
    for x0, x1 in DY.attic_windows():
        wall.under(x0 - 0.05, x1 + 0.05, B + DY.ATTIC_WIN[0] - 0.08, 1.2, 0.32, density=8)
    # arched windows: from the archivolts' keystones and the spandrel panels' sills
    for x in DY.bay_centres():
        wall.under(x - DY.ARCH_W / 2 - 0.1, x + DY.ARCH_W / 2 + 0.1, B + DY.SPANDREL[0] - 0.05, 3.0, 0.26, density=6)
        wall.streak(x, B + DY.ARCH_TOP + 0.4, 1.2, 0.1, 0.2)
    # the pilaster blocks and pavilions: windows, medallions, and the salmon patches
    for a, b in DY.block_spans() + DY.pavilion_spans():
        wall.under(a + 0.1, b - 0.1, B + DY.ATTIC_EAVE - 0.3, 3.2, 0.30, density=8)
        wall.stain(a, b, 1.0, B + DY.ATTIC_EAVE - 1, 0.55)
    for cx, (z0, z1), w in DY.pavilion_windows() + DY.block_windows():
        wall.under(cx - w / 2 - 0.08, cx + w / 2 + 0.08, z0 - 0.1, 2.2, 0.34, density=9)
    wall.save("wear_front.png", (4096, 1024), foot=B)


def side():
    import dyer as DY
    wall = Wall(0.0, DY.D, seed=7)
    B = DY.B
    wall.band(0, DY.D, B + DY.ARCHITRAVE[0] - 0.2, B + DY.CORNICE[1], 0.14, (1.4, 0.5))
    wall.under(0.3, DY.D - 0.3, B + DY.ATTIC_EAVE - 0.3, 2.8, 0.32, density=12)
    wall.under(0.3, DY.D - 0.3, B + DY.ARCHITRAVE[0], 3.5, 0.26, density=8, ends=False)
    for y, w in DY.side_bays():
        for z0 in (B + DY.SIDE_WIN1[0], B + DY.SIDE_WIN2[0]):
            wall.under(y - w / 2 - 0.06, y + w / 2 + 0.06, z0 - 0.08, 2.0, 0.30, density=8)
    for a, b in ((0, DY.SIDE_CENTRE[0]), (DY.SIDE_CENTRE[1], DY.D)):
        wall.stain(a, b, 1.0, B + 12, 0.45)
    wall.save("wear_side.png", (4096, 1024), foot=B)


def main():
    os.makedirs(OUT, exist_ok=True)
    stone()
    joints()
    tile()
    front()
    side()
    print("wrote", ", ".join(sorted(os.listdir(OUT))), "to", OUT)


if __name__ == "__main__":
    main()
