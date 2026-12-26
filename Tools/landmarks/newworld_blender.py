"""Models the New World Center (newworld.py has its dimensions and sources) in Blender
and writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/newworld_blender.py [-- --render day night street ...]

Writes models/newworld_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/newworld/ (and newworld.blend there, to look round it).

The geometry is made in plain numpy (run it with `python3 newworld_blender.py
--geometry` to check the numbers without Blender); Blender only draws it. The
building is a white box with the glass wall on its east face: panes in a grid of steel
mullions with slim blades standing proud every 4 m, the heavy round columns at the
foot, the wavy canopy and the folded white box at the doors, the wallcast wall
beside it, the white vessels and boxes on the roof, the sign on the glass.
"""
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import newworld as NW  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "newworld")

RNG = random.Random(500)
Z = np.array([0.0, 0.0, 1.0])
W, D = NW.W, NW.D


# --- Triangle store ----------------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, zofs=0.0):
        """A quad (4 points, in order round) facing `want`. Curtain's v runs up from zofs."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            n = np.cross(p[2] - p[0], p[3] - p[0])
            ln = np.linalg.norm(n)
            if ln < 1e-9:
                return
        n /= ln
        if np.dot(n, want) < 0:
            p = p[::-1]
            n = -n
        if abs(n[2]) > 0.7:
            uv = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uv = [(float(q @ t), float(q[2] - zofs)) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for tri in ((0, 1, 2), (0, 2, 3)):
            for k in tri:
                e[0].append(p[k])
                e[1].append(n)
                e[2].append(rgb + [alpha])
                e[3].append(uv[k])

    def tri(self, kind, pts, want, colour, alpha=0.1, shade=1.0):
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        if np.dot(n, want) < 0:
            p = [p[0], p[2], p[1]]
            n = -n
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for q in p:
            e[0].append(q)
            e[1].append(n)
            e[2].append(rgb + [alpha])
            e[3].append((q[0], q[1]))

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.03):
    f = 1.0 + RNG.uniform(-amount, amount)
    g = 1.0 + RNG.uniform(-amount * 0.5, amount * 0.5)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f * g)), min(255, int(c[2] * f * g * g)))


def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    """A Curtain/Glass alpha (>= 0.1) whose room is lit (want) or dark in the game's rule."""
    r = 0.79
    for _ in range(64):
        r = 0.10 + 0.89 * RNG.random()
        if lit(r) == want:
            return r
    return r


def box(kind, lo, hi, colour, alpha, faces="xXyYzZ", shade=1.0):
    """An axis-aligned box in the frame: lower-case face = the low side of that axis."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ch in faces:
        ax = "xyz".index(ch.lower())
        high = ch.isupper()
        o = [0, 1, 2]
        o.remove(ax)
        pts = []
        for (i, j) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = lo.copy()
            p[ax] = hi[ax] if high else lo[ax]
            p[o[0]] = (hi if i else lo)[o[0]]
            p[o[1]] = (hi if j else lo)[o[1]]
            pts.append(p)
        want = np.zeros(3)
        want[ax] = 1.0 if high else -1.0
        G.quad(kind, pts, want, colour, alpha, shade)


def solid(kind, bottom, top, colour, alpha, shade=1.0, bottom_face=False):
    """A hexahedron from four bottom points to four top points (counter-clockwise from above)."""
    b = [np.asarray(p, float) for p in bottom]
    t = [np.asarray(p, float) for p in top]
    c = (sum(b) + sum(t)) / 8.0
    for i in range(4):
        j = (i + 1) % 4
        pts = [b[i], b[j], t[j], t[i]]
        G.quad(kind, pts, sum(pts) / 4 - c, colour, alpha, shade * (0.9 if i % 2 else 1.0))
    G.quad(kind, t, Z, colour, alpha, shade)
    if bottom_face:
        G.quad(kind, b, -Z, colour, alpha, shade * 0.7)


def vessel(kind, cx, cy, rx, ry, z0, ztop, colour, alpha, sides=28, rot=0.0, shade=1.0):
    """A rounded drum: an ellipse rx x ry turned by rot, from z0 to ztop(angle), flat bottom open."""
    ca, sa = math.cos(rot), math.sin(rot)

    def at(a, z):
        x, y = rx * math.cos(a), ry * math.sin(a)
        return np.array([cx + x * ca - y * sa, cy + x * sa + y * ca, z])

    for i in range(sides):
        a0, a1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        am = (a0 + a1) / 2
        out = np.array([math.cos(am) * ca - math.sin(am) * sa, math.cos(am) * sa + math.sin(am) * ca, 0.0])
        pts = [at(a0, z0), at(a1, z0), at(a1, ztop(a1)), at(a0, ztop(a0))]
        G.quad(kind, pts, out, colour, alpha, shade)
        G.tri(kind, [np.array([cx, cy, ztop(am)]), at(a0, ztop(a0)), at(a1, ztop(a1))], Z, colour, alpha, shade)


def cylinder(kind, cx, cy, r, z0, z1, colour, alpha, sides=14, cap=True, shade=1.0):
    vessel(kind, cx, cy, r, r, z0, lambda a: z1, colour, alpha, sides, 0.0, shade)


def surface(kind, f, nx, ny, thick, colour, alpha, edges=True, shade=1.0):
    """A thin sheet: f(u, v) -> (x, y, z) on 0..1 x 0..1, a top, an underside `thick` lower and the edges."""
    P = [[np.asarray(f(i / nx, j / ny), float) for j in range(ny + 1)] for i in range(nx + 1)]
    T = np.array([0.0, 0.0, -thick])
    for i in range(nx):
        for j in range(ny):
            q = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
            G.quad(kind, q, Z, colour, alpha, shade)
            G.quad(kind, [p + T for p in q], -Z, colour, alpha, shade * 0.8)
    if edges:
        for i in range(nx):
            for line in (lambda k: P[k][0], lambda k: P[k][ny]):
                a, b = line(i), line(i + 1)
                out = np.array([0, -1.0, 0]) if line(0) is P[0][0] else np.array([0, 1.0, 0])
                G.quad(kind, [a, b, b + T, a + T], out, colour, alpha, shade * 0.85)
        for j in range(ny):
            for k, sgn in ((0, -1.0), (nx, 1.0)):
                a, b = P[k][j], P[k][j + 1]
                G.quad(kind, [a, b, b + T, a + T], np.array([sgn, 0, 0]), colour, alpha, shade * 0.85)


def strip(kind, pts, width, z, colour, alpha):
    """A ribbon of flat ground along a polyline."""
    pts = [np.asarray(p, float) for p in pts]
    L, R = [], []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([-t[1], t[0]])
        L.append(p + n * width / 2)
        R.append(p - n * width / 2)
    for i in range(len(pts) - 1):
        G.quad(kind, [(*L[i], z), (*R[i], z), (*R[i + 1], z), (*L[i + 1], z)], Z, colour, alpha)


def smooth(pts, per=8):
    """Catmull-Rom through points."""
    P = [np.asarray(p, float) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P) - 2):
        for k in range(per):
            t = k / per
            a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
            out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3))
    out.append(P[-2])
    return out


# --- The facade ------------------------------------------------------------------------------------------
# Where the interior's white, tilted shapes show behind the glass: polygons in (x, z) on the east face.
INTERIOR = [
    [(15.0, 9.0), (27.0, 9.0), (33.0, 23.0), (21.0, 23.0)],
    [(36.0, 11.0), (44.0, 9.0), (49.0, 21.0), (40.0, 24.0)],
    [(2.0, 14.0), (10.0, 10.0), (12.0, 20.0), (3.0, 24.0)],
    [(46.0, 14.0), (54.0, 12.0), (54.0, 24.0), (50.0, 23.0)],
]


def in_poly(p, poly):
    x, y = p
    n = len(poly)
    inside = False
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            inside = not inside
    return inside


def glass_wall():
    d = 0.14                                   # the glass plane, behind the mullions
    z0, z1 = NW.LOBBY_H, NW.GLASS_H
    nrow = max(1, round((z1 - z0) / NW.PANE_H))
    ph = (z1 - z0) / nrow
    ncol = round(NW.GLASS_END / NW.PANE_W)
    pw = NW.GLASS_END / ncol
    for r in range(nrow):
        for c in range(ncol):
            x0, x1 = c * pw, (c + 1) * pw
            za, zb = z0 + r * ph, z0 + (r + 1) * ph
            centre = ((x0 + x1) / 2, (za + zb) / 2)
            white = any(in_poly(centre, poly) for poly in INTERIOR)
            tint = jitter(NW.GLASS_WHITE if white else NW.GLASS, 0.05)
            # the lobby and rooms are lit at night: most panes glow, the high ones less
            on = RNG.random() < (0.97 if zb < 19 else 0.90)
            G.quad("Curtain", [(x0, d, za), (x1, d, za), (x1, d, zb), (x0, d, zb)], np.array([0, -1.0, 0]), tint, room(on), 1.0, 0.0)
    # mullions, transoms and the blades
    for c in range(ncol + 1):
        x = c * pw
        box("Enamel", (x - 0.03, -0.14, z0), (x + 0.03, d, z1), NW.STEEL, 0.4, "yxX")
    for r in range(nrow + 1):
        z = z0 + r * ph
        box("Enamel", (0.0, -0.10, z - 0.03), (NW.GLASS_END, d, z + 0.03), NW.STEEL, 0.4, "yzZ")
    for k in range(0, int(NW.GLASS_END / NW.BAY) + 1):
        x = k * NW.BAY
        box("Enamel", (x - 0.045, -0.52, z0 - 0.6), (x + 0.045, -0.06, z1 + 1.6), NW.STEEL_LIGHT, 0.35, "yxXZ")
        # the clips where the blade meets each transom
        for r in range(0, nrow + 1, 2):
            z = z0 + r * ph
            box("Enamel", (x - 0.07, -0.20, z - 0.06), (x + 0.07, -0.04, z + 0.06), NW.STEEL, 0.4, "yXxZ")
    # the heavy beam over the lobby, the roof fascia
    box("Stucco", (0.0, -0.75, z0 - 0.7), (NW.GLASS_END, 0.55, z0 + 0.0), NW.WHITE_WARM, 0.25, "yzZ")
    box("Stucco", (-0.4, -0.65, z1), (NW.GLASS_END + 0.1, 0.9, NW.ROOF), NW.WHITE, 0.2, "yzZxX")
    # the glazed lobby: doors and fixed panes, 2 m modules, frames in steel
    lh = z0 - 0.7
    nb = round(NW.GLASS_END / 2.0)
    w = NW.GLASS_END / nb
    for k in range(nb):
        x0, x1 = k * w, (k + 1) * w
        on = RNG.random() < 0.97
        G.quad("Glass", [(x0, d, 0.18), (x1, d, 0.18), (x1, d, 2.6), (x0, d, 2.6)], np.array([0, -1.0, 0]), (60, 70, 74), room(on), 1.0, 0.0)
        G.quad("Glass", [(x0, d, 2.7), (x1, d, 2.7), (x1, d, lh), (x0, d, lh)], np.array([0, -1.0, 0]), (70, 82, 88), room(on), 1.0, 0.0)
        box("Enamel", (x0 - 0.04, -0.06, 0.0), (x0 + 0.04, d, lh), NW.STEEL, 0.4, "yxX")
    box("Enamel", (0.0, -0.08, 2.6), (NW.GLASS_END, d, 2.7), NW.STEEL, 0.4, "yzZ")
    box("Enamel", (0.0, -0.10, 0.0), (NW.GLASS_END, d, 0.18), NW.STEEL, 0.4, "yZ")
    # the heavy round steel columns at the foot, carrying the beam
    for x in (2.5, 11.2, 19.9, 28.6, 37.3, 46.0, 54.2):
        cylinder("Enamel", x, -1.15, 0.34, 0.0, z0 - 0.6, jitter(NW.STEEL, 0.03), 0.45, 16)
        cylinder("Enamel", x, -1.15, 0.50, z0 - 1.0, z0 - 0.6, NW.STEEL_LIGHT, 0.4, 16)
        cylinder("Enamel", x, -1.15, 0.45, 0.0, 0.3, NW.STEEL_LIGHT, 0.4, 16)
        # the brace up to the beam
        box("Enamel", (x - 0.11, -1.15, z0 - 0.6), (x + 0.11, -0.7, z0 - 0.7), NW.STEEL, 0.4, "yxXz")
    # a railing along the roof edge with the planting behind it, as the panorama shows
    for x in np.arange(0.0, NW.GLASS_END, 2.0):
        box("Enamel", (x - 0.03, -0.45, NW.ROOF), (x + 0.03, -0.39, NW.ROOF + 1.15), NW.STEEL_LIGHT, 0.4, "yxX")
    box("Enamel", (0.0, -0.46, NW.ROOF + 1.10), (NW.GLASS_END, -0.38, NW.ROOF + 1.18), NW.STEEL_LIGHT, 0.4, "yZ")


# --- The sign ----------------------------------------------------------------------------------------------
def letter_strokes(ch, sw):
    """Centre lines of one letter 1 tall: (advance, [(points, closed)])."""
    import letters
    if ch == "W":
        h = sw / 2
        w = 0.98
        return w, [([(h, 1 - h), (0.24, h), (0.49, 0.72), (0.74, h), (w - h, 1 - h)], False)]
    return letters.glyph(ch, sw, 0.62)


def sign(text, x0, z0, height, depth_y=-0.62, thick=0.10, colour=(206, 220, 255)):
    sw = 0.17
    x = 0.0
    glyphs = []
    for ch in text:
        if ch == " ":
            x += 0.40
            continue
        adv, strokes = letter_strokes(ch, sw)
        glyphs.append((x, strokes))
        x += adv + 0.14
    total = x - 0.14
    scale = height
    xo = x0 - total * scale / 2
    out = np.array([0.0, -1.0, 0.0])
    for gx, strokes in glyphs:
        for line, closed in strokes:
            pts = [np.asarray(p, float) for p in line]
            if closed:
                pts = pts + [pts[0]]
            # dense segments
            for a, b in zip(pts[:-1], pts[1:]):
                seg = b - a
                ln = np.linalg.norm(seg)
                if ln < 1e-6:
                    continue
                t = seg / ln
                nrm = np.array([-t[1], t[0]])
                hw = sw / 2 * scale
                A = np.array([xo + (gx + a[0]) * scale, z0 + a[1] * scale])
                B = np.array([xo + (gx + b[0]) * scale, z0 + b[1] * scale])
                # extend a little so joints close
                A2, B2 = A - t * hw * 0.9, B + t * hw * 0.9
                c = [A2 + nrm * hw, B2 + nrm * hw, B2 - nrm * hw, A2 - nrm * hw]
                front = [(p[0], depth_y - thick, p[1]) for p in c]
                G.quad("Neon", front, out, colour, 1.0)
                for i in range(4):
                    j = (i + 1) % 4
                    G.quad("Neon", [(c[i][0], depth_y - thick, c[i][1]), (c[j][0], depth_y - thick, c[j][1]),
                                    (c[j][0], depth_y, c[j][1]), (c[i][0], depth_y, c[i][1])],
                           np.array([(c[i][0] + c[j][0]) / 2 - (A[0] + B[0]) / 2, 0, (c[i][1] + c[j][1]) / 2 - (A[1] + B[1]) / 2]),
                           colour, 0.8, 0.85)


# --- The entrance --------------------------------------------------------------------------------------------
def canopy():
    """The wavy white sheet over the doors, with its curl at the south end."""
    x0, x1 = 35.5, 52.0
    zc = 4.7

    def f(u, v):
        x = x0 + (x1 - x0) * u
        out = 0.4 + 5.6 * v ** 0.9                       # how far it stands off the wall
        wave = 0.55 * math.sin(2 * math.pi * (u * 1.35 + 0.1)) * v
        curl = 1.7 * max(0.0, 0.34 - u) / 0.34 * v * v   # the south end lifts
        z = zc - 0.55 * v + wave + curl - 0.16 * (1 - abs(2 * u - 1)) * v
        return (x, -out, z)

    surface("Enamel", f, 28, 8, 0.32, NW.WHITE, 0.45)
    # its steel supports: a big round white column under the north end and a stub rib
    cylinder("Stucco", 51.0, -4.6, 0.62, 0.0, zc - 0.5, NW.WHITE, 0.2, 18)
    box("Enamel", (36.0, 0.0, zc - 0.6), (51.8, 0.6, zc - 0.25), NW.STEEL, 0.4, "yzZ")


def folded_box():
    """The tilted white box beside the canopy, two folded slabs leaning toward the south."""
    solid("Stucco", [(49.6, -0.4, 4.7), (55.0, -0.4, 4.7), (55.0, -4.8, 4.7), (49.6, -4.8, 4.7)],
          [(47.6, -2.0, 10.0), (52.0, -1.8, 10.3), (52.2, -5.8, 9.8), (47.8, -5.6, 9.5)], NW.WHITE, 0.2)
    solid("Stucco", [(52.4, -1.8, 4.7), (57.0, -1.8, 4.7), (57.0, -5.6, 4.7), (52.4, -5.6, 4.7)],
          [(51.2, -3.0, 8.4), (55.6, -3.2, 7.9), (55.9, -6.8, 7.5), (51.5, -6.6, 8.0)], NW.WHITE_WARM, 0.2)


def north_canopy():
    """The white tensile canopy over the 17th Street door, a crescent leaning on thin posts."""
    y0, y1 = 12.5, 34.0
    zc = 6.4

    def f(u, v):
        y = y0 + (y1 - y0) * u
        out = 0.3 + 5.0 * v * math.sin(math.pi * u) ** 0.7
        z = zc + 0.9 * math.sin(math.pi * u) * (1 - v) - 0.45 * v
        return (W + out, y, z)

    surface("Enamel", f, 22, 6, 0.10, NW.WHITE, 0.55)
    for y in (13.6, 18.0, 23.0, 28.0, 32.9):
        u = (y - y0) / (y1 - y0)
        out = 0.3 + 5.0 * math.sin(math.pi * u) ** 0.7
        cylinder("Enamel", W + out - 0.3, y, 0.07, 0.0, zc - 0.5, NW.STEEL_LIGHT, 0.4, 8)
    # the doors under it
    for k in range(3):
        y = 19.0 + k * 2.4
        G.quad("Glass", [(W + 0.06, y, 0.1), (W + 0.06, y + 2.3, 0.1), (W + 0.06, y + 2.3, 4.3), (W + 0.06, y, 4.3)],
               np.array([1.0, 0, 0]), (70, 82, 88), room(True), 1.0)
        box("Enamel", (W + 0.02, y - 0.04, 0.0), (W + 0.12, y + 0.04, 4.4), NW.STEEL, 0.4, "XyY")
    box("Enamel", (W + 0.02, 19.0, 4.3), (W + 0.12, 26.2, 4.45), NW.STEEL, 0.4, "XzZ")


# --- The white body -------------------------------------------------------------------------------------------
def reveals(poly_fn, n, u0, u1, z0, z1, step=2.44):
    """Thin horizontal panel joints across a wall: poly_fn(u, z) -> point; faint, as the photographs show."""
    z = z0 + step
    while z < z1 - 0.2:
        a, b = poly_fn(u0, z), poly_fn(u1, z)
        c = [a, b, b + Z * 0.025, a + Z * 0.025]
        G.quad("Stucco", c, n, (206, 205, 200), 0.35, 0.8)
        z += step


def body():
    R, N = NW.ROOF, NW.NORTH_ROOF
    gx = NW.GLASS_END
    white, warm = NW.WHITE, NW.WHITE_WARM
    # south face
    G.quad("Stucco", [(0, 0, 0), (0, D, 0), (0, D, R), (0, 0, R)], np.array([-1.0, 0, 0]), white, 0.18)
    reveals(lambda u, z: np.array([-0.012, u, z]), np.array([-1.0, 0, 0]), 0.5, D - 0.5, 0.0, R)
    # west face (the garage side), the two blocks
    G.quad("Stucco", [(0, D, 0), (gx, D, 0), (gx, D, R), (0, D, R)], np.array([0, 1.0, 0]), white, 0.25)
    G.quad("Stucco", [(gx, D, 0), (W, D, 0), (W, D, N), (gx, D, N)], np.array([0, 1.0, 0]), white, 0.25)
    reveals(lambda u, z: np.array([u, D + 0.012, z]), np.array([0, 1.0, 0]), 0.5, W - 0.5, 0.0, R, 3.0)
    # the step between the blocks, facing north above the north block's roof
    G.quad("Stucco", [(gx, 0, N), (gx, D, N), (gx, D, R), (gx, 0, R)], np.array([1.0, 0, 0]), white, 0.2)
    # the north face
    G.quad("Stucco", [(W, 0, 0), (W, D, 0), (W, D, N), (W, 0, N)], np.array([1.0, 0, 0]), white, 0.25)
    reveals(lambda u, z: np.array([W + 0.012, u, z]), np.array([1.0, 0, 0]), 0.5, D - 0.5, 0.0, N, 2.9)
    # the wallcast wall (east face of the north block)
    G.quad("Stucco", [(gx, 0, 0), (W, 0, 0), (W, 0, N), (gx, 0, N)], np.array([0, -1.0, 0]), white, 0.15)
    reveals(lambda u, z: np.array([u, -0.012, z]), np.array([0, -1.0, 0]), gx + 0.3, W - 0.3, 0.0, N, 1.2)
    # its base, a slim plinth, and the coping above
    box("Stucco", (gx, -0.18, 0.0), (W, 0.0, 0.5), (214, 212, 205), 0.3, "yZX")
    box("Stucco", (gx - 0.1, -0.30, N), (W + 0.30, 0.30, N + 0.35), warm, 0.2, "yXZ")
    # roofs and parapets
    G.quad("Stucco", [(0, 0, R), (gx, 0, R), (gx, D, R), (0, D, R)], Z, (196, 196, 192), 0.3)
    G.quad("Stucco", [(gx, 0, N), (W, 0, N), (W, D, N), (gx, D, N)], Z, (196, 196, 192), 0.3)
    box("Stucco", (-0.2, D - 0.30, R), (gx + 0.1, D + 0.2, R + 0.9), warm, 0.2, "xXyYz")
    box("Stucco", (-0.2, 0.0, R), (0.3, D + 0.2, R + 0.9), warm, 0.2, "xXZy")
    box("Stucco", (gx - 0.3, 0.0, N), (gx + 0.1, D, R + 0.5), warm, 0.2, "x")
    box("Stucco", (gx, D - 0.30, N), (W + 0.2, D + 0.2, N + 0.9), warm, 0.2, "yYZ")
    box("Stucco", (W - 0.3, 0.0, N), (W + 0.2, D + 0.2, N + 0.9), warm, 0.2, "xXZ")
    # the north block's roof garden: beds and the rail along the wallcast wall
    for (x0, x1, y0, y1) in ((50.5, 73.5, 16.5, 38.5), (74.0, 87.0, 6.0, 14.0)):
        G.quad("Ground", [(x0, y0, N + 0.12), (x1, y0, N + 0.12), (x1, y1, N + 0.12), (x0, y1, N + 0.12)], Z, (230, 240, 226), 0.05)
        box("Stucco", (x0 - 0.2, y0 - 0.2, N), (x1 + 0.2, y1 + 0.2, N + 0.12), (210, 208, 202), 0.3, "xXyYZ")
    # the west wall: roller doors, a louvre, and the bridge to the garage
    for x in (8.0, 14.0, 70.0, 78.0):
        zt = 3.2
        h = R if x < gx else N
        G.quad("Enamel", [(x, D + 0.05, 0.0), (x + 3.2, D + 0.05, 0.0), (x + 3.2, D + 0.05, zt), (x, D + 0.05, zt)],
               np.array([0, 1.0, 0]), (176, 176, 172), 0.6)
    box("Stucco", (46.5, D, 8.5), (51.5, D + 13.0, 12.5), warm, 0.25, "xXyYzZ")
    G.quad("Glass", [(46.5, D + 6.0, 9.0), (51.5, D + 6.0, 9.0), (51.5, D + 6.0, 12.0), (46.5, D + 6.0, 12.0)], np.array([0, -1.0, 0]), (70, 82, 88), room(True))
    # south face: a dark door and a service grille
    G.quad("Enamel", [(-0.05, 18.0, 0.0), (-0.05, 20.5, 0.0), (-0.05, 20.5, 2.6), (-0.05, 18.0, 2.6)], np.array([-1.0, 0, 0]), (60, 62, 64), 0.6)


def roof_forms():
    R = NW.ROOF
    white, warm = NW.WHITE, NW.WHITE_WARM
    # the tilted box over the hall
    c = np.array([29.0, 32.0])
    a = math.radians(14)
    ca, sa = math.cos(a), math.sin(a)

    def rot(x, y):
        return (c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)

    hx, hy = 7.0, 6.2
    bot = [(*rot(-hx, -hy), R), (*rot(hx, -hy), R), (*rot(hx, hy), R), (*rot(-hx, hy), R)]
    top = [(*rot(-hx, -hy), R + 5.2), (*rot(hx, -hy), R + 6.4), (*rot(hx, hy), R + 6.8), (*rot(-hx, hy), R + 5.6)]
    solid("Stucco", bot, top, white, 0.2)
    # the south roof box
    solid("Stucco", [(1.0, 22.0, R), (11.5, 22.0, R), (11.5, 40.0, R), (1.0, 40.0, R)],
          [(1.0, 22.0, R + 4.0), (11.5, 22.0, R + 4.0), (11.5, 40.0, R + 4.6), (1.0, 40.0, R + 4.6)], warm, 0.2)
    # the white vessels: drums with their tops cut at a slant
    vessel("Stucco", 22.0, 12.0, 6.2, 4.8, R, lambda a: R + 5.4 + 1.9 * math.cos(a - 0.7), white, 0.2, 32, 0.2)
    vessel("Stucco", 13.0, 14.0, 3.2, 2.7, R, lambda a: R + 4.2 + 1.4 * math.cos(a + 0.5), warm, 0.2, 24, -0.3)
    vessel("Stucco", 38.0, 15.0, 4.2, 3.4, R, lambda a: R + 2.6 + 1.0 * math.sin(a), white, 0.2, 28, 0.5)
    # the glazed roof over the atrium
    x0, x1, y0, y1 = 26.5, 47.5, 11.0, 28.5
    for i in range(6):
        for j in range(5):
            a0, a1 = x0 + (x1 - x0) * i / 6, x0 + (x1 - x0) * (i + 1) / 6
            b0, b1 = y0 + (y1 - y0) * j / 5, y0 + (y1 - y0) * (j + 1) / 5
            G.quad("Curtain", [(a0, b0, R + 0.35), (a1, b0, R + 0.35), (a1, b1, R + 0.35), (a0, b1, R + 0.35)], Z,
                   jitter((150, 184, 186), 0.04), room(RNG.random() < 0.7), 1.0)
    box("Enamel", (x0 - 0.1, y0 - 0.1, R), (x1 + 0.1, y1 + 0.1, R + 0.35), NW.STEEL, 0.4, "xXyY")
    # mechanical gear at the south end
    for y in (32.0, 36.5):
        cylinder("Enamel", 7.0, y, 1.25, R, R + 1.0, (150, 152, 150), 0.5, 16)
    box("Enamel", (2.4, 9.0, R), (9.8, 20.0, R + 2.3), (176, 176, 172), 0.6, "xXyYZ")
    for z in np.arange(R + 0.3, R + 2.1, 0.3):
        box("Enamel", (2.3, 9.0, z), (9.9, 20.0, z + 0.12), (130, 130, 128), 0.6, "xX")


# --- The park -----------------------------------------------------------------------------------------------------
def park():
    # the plaza in front of the glass and the wallcast wall
    G.quad("Ground", [(-10.0, -14.0, 0.03), (W + 10.0, -14.0, 0.03), (W + 10.0, 0.0, 0.03), (-10.0, 0.0, 0.03)], Z, NW.PAVING, 0.45)
    # the lawn beyond, with its meandering white paths
    G.quad("Ground", [(-12.0, -48.0, 0.0), (W + 12.0, -48.0, 0.0), (W + 12.0, -14.0, 0.0), (-12.0, -14.0, 0.0)], Z, NW.LAWN, 0.05)
    paths = [
        [(12.0, -14.0), (8.0, -22.0), (0.0, -30.0), (-9.0, -40.0)],
        [(18.0, -14.0), (30.0, -24.0), (44.0, -32.0), (56.0, -46.0)],
        [(50.0, -14.0), (52.0, -24.0), (64.0, -34.0), (82.0, -44.0)],
        [(80.0, -14.0), (88.0, -24.0), (98.0, -36.0)],
    ]
    for p in paths:
        strip("Ground", smooth(p), 3.2, 0.04, (246, 245, 242), 0.45)
    # lamp posts
    for x, y in NW.lamp_posts():
        cylinder("Enamel", x, y, 0.09, 0.0, 6.0, (70, 72, 76), 0.45, 8)
        box("Neon", (x - 0.35, y - 0.12, 6.0), (x + 0.35, y + 0.12, 6.16), NW.WARM, 0.5, "xXyYzZ")
    # a low planter bed along the foot of the wallcast wall
    for x in np.arange(57.0, 89.0, 3.6):
        box("Stucco", (x - 1.4, -2.2, 0.0), (x + 1.4, -1.0, 0.45), (206, 204, 198), 0.35, "xXyYZ")
        G.quad("Ground", [(x - 1.3, -2.1, 0.46), (x + 1.3, -2.1, 0.46), (x + 1.3, -1.1, 0.46), (x - 1.3, -1.1, 0.46)], Z, (150, 170, 120), 0.95)


def wallcast_screen():
    """What the wallcast shows at night: a 16:9 picture, blue-white, with vertical streaks as the photographs show."""
    gx = NW.GLASS_END
    w, h = 28.0, 15.75
    xc = (gx + W) / 2
    z0 = 1.2
    n = 56
    for i in range(n):
        a = xc - w / 2 + w * i / n
        b = xc - w / 2 + w * (i + 1) / n
        k = (math.sin(i * 1.7) * 0.5 + 0.5) * (math.sin(i * 0.37 + 2.0) * 0.4 + 0.6)
        col = (int(150 + 70 * k), int(185 + 55 * k), int(240 + 15 * k))
        G.quad("Neon", [(a, -0.04, z0), (b, -0.04, z0), (b, -0.04, z0 + h), (a, -0.04, z0 + h)], np.array([0, -1.0, 0]), col, 0.5)


def model():
    glass_wall()
    sign("NEW WORLD CENTER", 38.4, 15.9, 1.1)
    canopy()
    folded_box()
    north_canopy()
    body()
    roof_forms()
    park()
    wallcast_screen()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


# --- The game's data ---------------------------------------------------------------------------------------------
def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(NW.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


def main():
    model()
    data = G.arrays()
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    export(data)
    if "--render" not in args:
        return
    import newworld_pictures
    newworld_pictures.run(data, [a for a in args if a != "--render"])


if __name__ == "__main__":
    main()
