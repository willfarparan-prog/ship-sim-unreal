"""The National Hotel in Blender: see national.py for sources and sizes.

  Tools/landmarks/bl.sh national [--reuse] [--draft] [--audit] [--render day front street close night night_street match ...]
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deco_kit  # noqa: E402
import national as M  # noqa: E402
from deco_kit import *  # noqa: E402,F401,F403
from deco_kit import G, Facet, L, PI, Path, Z  # noqa: E402

W, D, WB, DB, C, XL, XR, YC, ZT, ZC = M.W, M.D, M.WB, M.DB, M.C, M.XL, M.XR, M.YC, M.ZT, M.ZC
WALL, PANELS, GREY, CREAM, MAROON, DARK, SILVER, STEEL = M.WALL, M.PANELS, M.GREY, M.CREAM, M.MAROON, M.DARK, M.SILVER, M.STEEL
AX, PY, FL, YARD = M.AX, M.PY, M.FL, M.YARD
GRIT = (176, 170, 158)
ROOF = 36.05                            # est: the block's roof deck
PROUD = 0.07
begin(M, seed=1940, wall=WALL, trim=PANELS, frame=M.FRAME, glass=(84, 102, 118), lit=0.20, roof=(196, 190, 178), drips=(ZT, 42.2, 36.3, 9.0))
RNG = deco_kit.RNG
_near = deco.neighbours                 # (the map gives the Delano 166 m and the Sagamore 7)
deco.neighbours = lambda mod, reach=110.0: [(i, p, {263592326: 41.0, 263592328: 21.0}.get(i, h)) for i, p, h in _near(mod, reach)]
V3 = lambda x, y, z=0.0: np.array([x, y, z], float)  # noqa: E731
smooth = lambda t: (lambda s: s * s * (3 - 2 * s))(min(1.0, max(0.0, t)))  # noqa: E731

FR = Facet((0, 0), (W, 0))              # the front: u = x; the recess lies at d = -YC
NO = Facet((0, DB), (0, 0))             # the Delano's side: u = DB - y
SO = Facet((W, 0), (W, DB))             # the Sagamore's side: u = y
BK = Facet((WB, DB), (0, DB))           # the back: u = WB - x


# --- Pieces ---------------------------------------------------------------------------------------------------
def fw(f, u0, u1, z0, z1, holes=(), colour=None, paint=(), d=0.0, step=(0.75, 0.8), foot=False, kind="Stucco", dirt=1.0):
    """A weathered wall on facet f, d out from it."""
    if not hasattr(f, "path"):
        f.path = Path.plan([tuple(f.at(0, 0)[:2]), tuple(f.at(f.L, 0)[:2])], closed=False)
    wall(f.path, u0, u1, z0, z1, holes, colour, paint, kind, d, foot, step=step, dirt=dirt)


def rev(f, u0, u1, z0, z1, d0, d1, colour, kind="Stucco"):
    """The cheeks, head and foot of an opening from d0 in to d1."""
    c = L(colour)
    f.poly(kind, [(u0, z0, d0), (u0, z0, d1), (u0, z1, d1), (u0, z1, d0)], c, want=(1, 0, 0))
    f.poly(kind, [(u1, z0, d0), (u1, z0, d1), (u1, z1, d1), (u1, z1, d0)], c, want=(-1, 0, 0))
    f.poly(kind, [(u0, z0, d0), (u1, z0, d0), (u1, z0, d1), (u0, z0, d1)], dirty(colour, 0.15), want=(0, 1, 0))
    f.poly(kind, [(u0, z1, d0), (u1, z1, d0), (u1, z1, d1), (u0, z1, d1)], c, want=(0, -1, 0))


def win(f, u0, u1, zh, d0=0.0, units=2, depth=0.11, colour=WALL, gh=None, lit=None, lip=True):
    """The hotel's window: white sashes side by side, two lights over two, in a hole of the wall at d0."""
    z0 = zh - (gh or M.GH)
    rev(f, u0, u1, z0, zh, d0, d0 - depth, colour)
    hung(f, u0, u1, z0, zh, units=units, grid=(1, 2), d=d0 - depth, alpha=room(lit, RNG.choices(("dark", "curtain", "blind"), (89, 7, 4))[0]))
    f.box("Stucco", u0 - 0.03, u1 + 0.03, z0 - 0.045, z0, d0 - 0.02, d0 + 0.035, dirty(colour, 0.12), 0.14, "olrTB")
    if lip:
        f.box("Stucco", u0 - 0.03, u1 + 0.03, zh, zh + 0.04, d0, d0 + 0.03, dirty(colour, 0.35), 0.14, "olrTB")
    return u0, u1, z0, zh


def hole(u0, u1, zh, gh=None):
    return u0, u1, zh - (gh or M.GH), zh


def rim(f, u0, u1, zr, zt, d0=0.0, thick=0.28, colour=WALL):
    """A parapet's flat top and its inside."""
    f.poly("Stucco", [(u0, zt, d0), (u1, zt, d0), (u1, zt, d0 - thick), (u0, zt, d0 - thick)], dirty(colour, 0.22), 0.2, want=(0, 1, 0))
    f.poly("Stucco", [(u0, zr, d0 - thick), (u1, zr, d0 - thick), (u1, zt, d0 - thick), (u0, zt, d0 - thick)], dirty(colour, 0.20), 0.2, want=(0, 0, -1))


def beam(p, q, w, h, colour, kind="Enamel", alpha=0.4, side=None):
    """A square bar from p to q, w across and h deep."""
    p, q = np.array(p, float), np.array(q, float)
    t = (q - p) / np.linalg.norm(q - p)
    s = np.array(side, float) if side is not None else (np.cross(t, Z) if abs(t[2]) < 0.95 else V3(1, 0, 0))
    s = s - t * (s @ t)
    s /= np.linalg.norm(s)
    u = np.cross(s, t)
    a = [p + s * w / 2 * i + u * h / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b = [v + (q - p) for v in a]
    for k in range(4):
        j = (k + 1) % 4
        G.poly(kind, [a[k], a[j], b[j], b[k]], colour, alpha, want=(a[k] + a[j]) / 2 - p)
    G.poly(kind, a, colour, alpha, want=-t)
    G.poly(kind, b, colour, alpha, want=t)


def pillar(x0, x1, y0, y1, z0, z1, colour, step=(0.5, 0.7)):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        f = Facet(a, b)
        fw(f, 0, f.L, z0, z1, colour=colour, step=step)


# --- The tower's front ---------------------------------------------------------------------------------------------------
def panel_strip(f, u0, u1, wins, d=PROUD, z0=0.0, heads=M.HEADS, l=True, r=True, colour=PANELS):
    """A corner strip standing proud: windows one over another, a double line under each. wins: [(u0, u1, units)]."""
    hs = [hole(a, b, h) for a, b, _ in wins for h in heads]
    fw(f, u0, u1, z0, ZT, hs, colour, d=d)
    for h in heads:
        for a, b, n in wins:
            win(f, a, b, h, d, n, colour=colour, lip=False)
        f.box("Stucco", u0 + (0 if l else -0.0), u1, h, h + 0.05, d, d + 0.035, dirty(colour, 0.32), 0.14, "olrTB")          # the head line
        zs = h - M.GH
        for dz, o in ((0.60, 0.045), (0.72, 0.03)):
            f.box("Stucco", u0 - (0.045 if l else 0), u1 + (0.045 if r else 0), zs - dz - 0.045, zs - dz, d, d + o, colour, 0.12, "olrTB")


def medallion(xc):
    """The maroon bar on its octagon with the palm."""
    FR.box("Stucco", xc - 0.125, xc + 0.125, 33.28, 34.95, 0, 0.05, MAROON, 0.12, "olrTB")
    oct_ = lambda w, h, c: [(xc + x * w, 32.70 + z * h) for x, z in ((-c, -1), (c, -1), (1, -0.52), (1, 0.42), (c, 1), (-c, 1), (-1, 0.42), (-1, -0.52))]  # noqa: E731
    FR.shape("Stucco", [oct_(0.43, 0.62, 0.45), oct_(0.355, 0.545, 0.45)], 0.055, MAROON, 0.12, back=0.0)
    FR.shape("Stucco", [oct_(0.355, 0.545, 0.45)], 0.02, CREAM, 0.12)
    q = lambda pts: [(xc + x, 32.70 + z) for x, z in pts]  # noqa: E731
    FR.shape("Stucco", [q([(-0.19, -0.52), (0.19, -0.52), (0.15, -0.36), (0.075, -0.30), (0.075, 0.14), (-0.075, 0.14), (-0.075, -0.30), (-0.15, -0.36)])], 0.045, MAROON, 0.12, back=0.02)
    for s in (-1, 1):                                                           # its two rolled leaves
        FR.shape("Stucco", [q([(0.17 * s + 0.165 * math.cos(t), 0.24 + 0.125 * math.sin(t)) for t in np.linspace(0, 2 * PI, 15)[:-1]])], 0.05, MAROON, 0.12, back=0.02)
    FR.shape("Stucco", [q([(-0.13, 0.27), (0.13, 0.27), (0.07, 0.40), (-0.07, 0.40)])], 0.042, CREAM, 0.12, back=0.02)


def blocks():
    """The two pale side blocks with their corner windows."""
    for k in (0, 1):
        m = (lambda a, b: (a, b)) if k == 0 else (lambda a, b: (W - b, W - a))
        (o0, o1), (i0, i1) = m(*M.PANEL[0]), m(*M.PANEL[1])
        a, b = m(*M.OUT_X)
        lo = (k == 0)
        panel_strip(FR, o0 - (PROUD if lo else 0), o1 + (0 if lo else PROUD), [(a, b, 2)], l=lo, r=not lo)
        a, b = m(*M.IN_X)
        panel_strip(FR, i0 - (0 if lo else PROUD), i1 + (PROUD if lo else 0), [(a, b, 2)], l=not lo, r=lo)
        p0, p1 = m(M.PANEL[0][1], M.PANEL[1][0])
        fw(FR, p0, p1, 0.0, ZT, colour=WALL)
        for u, s in ((p0, 1), (p1, -1)):                                        # the strips' edges
            FR.poly("Stucco", [(u, 0, 0), (u, 0, PROUD), (u, ZT, PROUD), (u, ZT, 0)], PANELS, want=(s, 0, 0))
        medallion(3.98 if lo else W - 3.98)
        # round the corner into the recess
        f = Facet((XL, 0), (XL, YC)) if lo else Facet((XR, YC), (XR, 0))
        u = (0.24, 1.12) if lo else (YC - 1.12, YC - 0.24)
        panel_strip(f, -PROUD if lo else 0.0, YC if lo else YC + PROUD, [(*u, 1)], l=lo, r=not lo)
        # and round the outer one
        f = NO if lo else SO
        u = (DB - 1.24, DB - 0.26) if lo else (0.26, 1.24)
        panel_strip(f, DB - 1.55 if lo else -PROUD, DB + PROUD if lo else 1.55, [(*u, 1)], l=not lo, r=lo)
        uu = DB - 1.55 if lo else 1.55
        f.poly("Stucco", [(uu, 0, 0), (uu, 0, PROUD), (uu, ZT, PROUD), (uu, ZT, 0)], PANELS, want=(-1 if lo else 1, 0, 0))
        # the parapet's top and inside
        rim(FR, 0.0 if lo else XR, XL if lo else W, ROOF, ZT, 0, 0.29)
        rim(f, 0.0, DB if lo else 21.4, ROOF, ZT, 0, 0.29)
        for e, u0, u1 in ((FR, o0 - (PROUD if lo else 0), o1 + (0 if lo else PROUD)), (FR, i0 - (0 if lo else PROUD), i1 + (PROUD if lo else 0)), (f, DB - 1.55 if lo else 0.0, DB if lo else 1.55)):
            e.poly("Stucco", [(u0, ZT, 0), (u1, ZT, 0), (u1, ZT, PROUD), (u0, ZT, PROUD)], dirty(PANELS, 0.22), 0.2, want=(0, 1, 0))
        g = Facet((XL, 0), (XL, YC)) if lo else Facet((XR, YC), (XR, 0))
        rim(g, 0, YC, ROOF, ZT, PROUD, 0.36)


def middle():
    """The grey recess: three columns of windows, the striped pier, the boxes under the top ones."""
    d = -YC
    sl, sr = M.SIDE_X, (W - M.SIDE_X[1], W - M.SIDE_X[0])
    mx = M.MID_X
    rows = [M.HEAD0] + list(M.HEADS[:9])
    hs = [hole(*c, h) for c in (sl, sr, mx) for h in rows]
    en = M.ENTRY
    fw(FR, XL, XR, FL - 0.1, M.ZBAND, hs + [(en["x"][0], en["x"][1], FL - 0.1, en["head"])], GREY, [(XL, XR, 0, 8.0, WALL)], d=d, step=(0.7, 0.75))
    for h in rows:
        for c in (sl, sr):
            win(FR, *c, h, d, 2, 0.12, GREY, lit=True if h == M.HEAD0 else None)
        win(FR, *mx, h, d, 2, 0.20, CREAM, lit=True if h in rows[:1] else None, lip=False)
    p0, p1 = 12.76, 14.74
    for i, h in enumerate(rows):                                                 # the pier between the middle windows
        top = h - M.GH
        bot = rows[i + 1] if i + 1 < len(rows) else 8.2
        if bot - 0 < top - 0.1:
            FR.box("Stucco", p0, p1, bot, top, d, d + 0.05, CREAM, 0.12, "olrTB")
            for a, b in ((13.02, 13.15), (13.60, 13.90), (14.35, 14.48)):
                FR.box("Stucco", a, b, bot + 0.05, top - 0.13, d + 0.05, d + 0.075, MAROON, 0.12, "olrTB")
    for c in (sl, sr):
        m = (c[0] + c[1]) / 2
        FR.box("Stucco", m - 0.075, m + 0.075, M.HEAD0 + 0.04, M.ZBAND, d, d + 0.03, MAROON, 0.12, "olr")
        a, b = c[0] - 0.42, c[1] + 0.40                                          # the box under the window: rounded foot
        prof = [(0.0, 36.52), (0.30, 36.52), (0.39, 36.55), (0.43, 36.63), (0.43, 37.20), (0.40, 37.24), (0.0, 37.26)]
        band(FR.path, a, b, [(q + d, z) for q, z in prof], CREAM)
    for h in rows[1:]:                                                           # the small vents by the left return
        z = h - M.GH - 0.42
        FR.box("Enamel", 8.40, 8.66, z - 0.10, z + 0.08, d, d + 0.05, (120, 114, 108), 0.6, "olrTB")
        FR.box("Enamel", 8.42, 8.64, z - 0.08, z + 0.06, d + 0.05, d + 0.052, (66, 62, 60), 0.6, "o")
    # the raised part: its sides and back in the pale colour, the striped band all round
    faces = [(FR, XL, XR, d), (Facet((XR, YC), (XR, M.RAISED)), 0, M.RAISED - YC, 0), (Facet((XR, M.RAISED), (XL, M.RAISED)), 0, XR - XL, 0), (Facet((XL, M.RAISED), (XL, YC)), 0, M.RAISED - YC, 0)]
    for k, (f, a, b, e) in enumerate(faces):
        if k:
            fw(f, a, b, ROOF - 0.1, M.ZBAND, colour=WALL)
        f.box("Stucco", a - 0.03, b + 0.03, M.ZBAND, ZC, e - 0.02, e + 0.03, CREAM, 0.12, "olrB")
        f.box("Stucco", a - 0.035, b + 0.035, ZC - 0.05, ZC + 0.02, e - 0.03, e + 0.05, DARK, 0.2, "olrTB")
        f.box("Stucco", a - 0.035, b + 0.035, M.ZBAND - 0.02, M.ZBAND + 0.03, e, e + 0.045, DARK, 0.2, "olrTB")
        n = round((b - a) / 0.303)
        for i in range(n + 1):
            u = a + (b - a) * i / n
            if k == 0 and M.FOOT["x"][0] < u < M.FOOT["x"][1]:
                continue
            f.box("Stucco", u - 0.03, u + 0.03, M.ZBAND, ZC - 0.04, e + 0.03, e + 0.045, DARK, 0.2, "olr")
        rim(f, a, b, ZC - 0.75, ZC, e, 0.28)
    deck(rect(XL + 0.2, YC + 0.2, XR - 0.2, M.RAISED - 0.2), ZC - 0.75)


# --- The crown ------------------------------------------------------------------------------------------------------------
def crown():
    """The striped foot and bow, the open cupola, its silver dome and the pole."""
    (x0, x1), (y0, y1), cut = M.CUP["x"], M.CUP["y"], M.CUP["cut"]
    zb, z1 = M.CUP["band"], M.CUP["z1"]
    # the foot, a raised piece of the parapet
    a, b, zf = *M.FOOT["x"], M.FOOT["z"]
    prism("Stucco", [(a, YC - 0.035), (b, YC - 0.035), (b, y0 + 0.1), (a, y0 + 0.1)], M.ZBAND, zf, CREAM, 0.12)
    F = Facet((a, YC - 0.035), (b, YC - 0.035))
    for u in (0.03, 0.31, 0.59, 0.87, b - a - 0.87, b - a - 0.59, b - a - 0.31, b - a - 0.03):
        F.box("Stucco", u - 0.03, u + 0.03, M.ZBAND, zf - 0.03, 0, 0.015, DARK, 0.2, "olrT")
    for f in (Facet((a, y0), (a, YC - 0.035)), Facet((b, YC - 0.035), (b, y0))):
        for u in (0.18, 0.48, 0.78):
            f.box("Stucco", u - 0.03, u + 0.03, ZC, zf - 0.03, 0, 0.015, DARK, 0.2, "olrT")
    # the bowed panel with five stripes
    a, b, (zl, zt), y, out = *M.BOW["x"], M.BOW["z"], M.BOW["y"], M.BOW["out"]
    n = 40
    yy = lambda x: y - out * (1 - ((x - (a + b) / 2) / ((b - a) / 2)) ** 2)  # noqa: E731
    xs = [a + (b - a) * i / n for i in range(n + 1)]
    stripes = [12.99, 13.385, 13.78, 14.175, 14.57]
    xs = sorted(set(xs + [s + e for s in stripes for e in (-0.085, 0.085)]))
    ln = [V3(x, yy(x)) for x in xs]
    nn = [np.array([2 * out * -(x - (a + b) / 2) / ((b - a) / 2) ** 2 * -1, -1, 0]) for x in xs]
    nn = [v / np.linalg.norm(v) for v in nn]
    for i in range(len(xs) - 1):
        m = (xs[i] + xs[i + 1]) / 2
        on = any(abs(m - s) < 0.085 for s in stripes)
        o = 0.02 if on else 0.0
        G.poly("Stucco", [ln[i] + nn[i] * o + Z * zl, ln[i + 1] + nn[i + 1] * o + Z * zl, ln[i + 1] + nn[i + 1] * o + Z * zt, ln[i] + nn[i] * o + Z * zt], DARK if on else CREAM, 0.14 if on else 0.12,
               normals=[nn[i], nn[i + 1], nn[i + 1], nn[i]], want=nn[i])
        if on != (i > 0 and any(abs((xs[i - 1] + xs[i]) / 2 - s) < 0.085 for s in stripes)):
            G.poly("Stucco", [ln[i] + Z * zl, ln[i] + nn[i] * 0.02 + Z * zl, ln[i] + nn[i] * 0.02 + Z * zt, ln[i] + Z * zt], DARK, 0.14, want=(-1 if on else 1, 0, 0))
    back = [(b, y0 + 0.1), (a, y0 + 0.1)]
    loop = [tuple(p[:2]) for p in ln] + back
    deck(loop, zt, CREAM, alpha=0.2)
    lower = [tuple(p[:2]) for p in ln] + [(b, YC + 0.02), (a, YC + 0.02)]
    deck(lower, zl, CREAM, alpha=0.12, down=True)
    for x, s in ((a, -1), (b, 1)):
        G.poly("Stucco", [(x, y0 + 0.1, zl), (x, y, zl), (x, y, zt), (x, y0 + 0.1, zt)], CREAM, 0.12, want=(s, 0, 0))
    # the cupola: a square with its corners cut, an arched opening each way
    c0 = M.CUP["z0"]
    corners = [((x0 + cut, y0), (x1 - cut, y0)), ((x1, y0 + cut), (x1, y1 - cut)), ((x1 - cut, y1), (x0 + cut, y1)), ((x0, y1 - cut), (x0, y0 + cut))]
    zo = 44.72
    for k, (p, q) in enumerate(corners):
        f = Facet(p, q)
        m = f.L / 2 - (0.17 if k == 0 else 0)
        op = [(m - 0.83, zo), (m + 0.83, zo), (m + 0.83, 47.70), (m + 0.78, 47.98), (m + 0.66, 48.20), (m + 0.58, 48.50), (m - 0.58, 48.50), (m - 0.66, 48.20), (m - 0.78, 47.98), (m - 0.83, 47.70)]
        f.shape("Stucco", [[(0, c0), (f.L, c0), (f.L, zb), (0, zb)], op], 0, PANELS, 0.12, back=-0.34)
        g = Facet(f.at(f.L, 0, -0.34), f.at(0, 0, -0.34))                        # the wall's inside
        g.shape("Stucco", [[(0, zo), (f.L, zo), (f.L, 49.3), (0, 49.3)], [(f.L - u, z) for u, z in op][::-1]], 0, (236, 222, 190), 0.14)
        for s in (-1, 1):                                                        # the brown scrolls at the arch's ends
            f.shape("Stucco", [[(m + s * 0.98 + 0.13 * math.cos(t), 47.98 + 0.085 * math.sin(t)) for t in np.linspace(0, 2 * PI, 13)[:-1]]], 0.05, DARK, 0.2, back=0)
            f.tube("Stucco", [(m + s * 0.90, 48.03, 0.02), (m + s * 0.82, 48.16, 0.02), (m + s * 0.78, 48.36, 0.02), (m + s * 0.68, 48.52, 0.02), (m + s * 0.54, 48.56, 0.02)], 0.035, DARK, 0.2, 6)
        f.box("Stucco", 0.0, m - 0.9, 45.05, 45.09, 0, 0.02, dirty(PANELS, 0.3), 0.14, "oTB")
        f.box("Stucco", m + 0.9, f.L, 45.05, 45.09, 0, 0.02, dirty(PANELS, 0.3), 0.14, "oTB")
        h = Facet(q, corners[(k + 1) % 4][0])                                    # the cut corner after it
        nx = Facet(*corners[(k + 1) % 4])
        Facet(nx.at(0, 0, -0.34), f.at(f.L, 0, -0.34)).quad("Stucco", 0, math.dist(nx.at(0, 0, -0.34), f.at(f.L, 0, -0.34)), zo, 49.3, 0, (236, 222, 190), 0.14)
        fw(h, 0, h.L, c0, zb, colour=PANELS)
        for e in (f, h):                                                         # the striped band
            e.box("Stucco", -0.02, e.L + 0.02, zb, z1, -0.02, 0.05, CREAM, 0.12, "olrB")
            e.box("Stucco", -0.025, e.L + 0.025, z1 - 0.04, z1 + 0.03, -0.25, 0.07, DARK, 0.2, "olrTB")
            e.box("Stucco", -0.02, e.L + 0.02, zb - 0.03, zb + 0.02, 0, 0.06, DARK, 0.2, "olrTB")
            n = max(1, round(e.L / 0.33))
            for i in range(n + 1):
                u = e.L * i / n
                e.box("Stucco", u - 0.03, u + 0.03, zb, z1 - 0.03, 0.05, 0.065, DARK, 0.2, "olr")
    o8 = [q for p in corners for q in p]
    deck(o8, zo, (206, 196, 172))
    deck(o8, 49.3, (240, 228, 200), down=True)
    deck(o8, z1 - 0.02, (190, 186, 176))
    for s in (-0.2, 0.2):                                                        # the ladder and a duct inside
        tube("Enamel", [(13.05 + s, 5.9, zo), (13.05 + s, 5.9, 49.2)], 0.025, (92, 84, 76), 0.6, 5)
    for z in np.arange(zo + 0.3, 49.0, 0.32):
        tube("Enamel", [(12.85, 5.9, z), (13.25, 5.9, z)], 0.014, (92, 84, 76), 0.6, 4, caps=False)
    box("Enamel", (12.2, 6.1, 47.2), (14.4, 6.6, 47.65), (150, 140, 122), 0.6)
    # the dome
    (cx, cy), r, zc = M.DOME["c"], M.DOME["r"], M.DOME["z"]
    prof = [(r + 0.05, z1 - 0.02), (r + 0.05, z1 + 0.12), (r, z1 + 0.14), (r, zc)] + [(r * math.cos(t), zc + r * math.sin(t)) for t in np.linspace(0, PI / 2, 17)[1:]]
    lathe("Enamel", (cx, cy), prof, SILVER, 0.36, 48)
    for t in np.linspace(0, 2 * PI, 17)[:-1]:                                    # its seams
        tube("Enamel", [(cx + (r + 0.004) * math.cos(e) * math.cos(t), cy + (r + 0.004) * math.cos(e) * math.sin(t), zc + (r + 0.004) * math.sin(e)) for e in np.linspace(0, 1.5, 9)], 0.012, (160, 166, 172), 0.4, 4, caps=False)
    lathe("Enamel", (cx, cy), [(0.16, zc + r - 0.03), (0.16, zc + r + 0.10), (0.07, zc + r + 0.16), (0.055, M.H - 0.1), (0.05, M.H - 0.02), (0.0, M.H)], (232, 232, 228), 0.35, 12)
    lathe("Enamel", (cx, cy), [(0.0, M.H - 0.02), (0.09, M.H + 0.05), (0.0, M.H + 0.13)], (214, 196, 120), 0.3, 12)
    # the upper name on its rack
    s = M.UPPER
    (u0, u1), z, y = s["x"], s["z"], s["y"]
    N = Facet((u0, y), (u1, y))
    thin = deco_kit.neon
    deco_kit.neon = lambda points, colour, r=0.011, closed=False, sides=4, alpha=1.0: thin(points, colour, r, closed, 4, alpha)
    sign("NATIONAL", N.place(0.0, z, 0.0), s["h"], u1 - u0, face=(46, 88, 178), side=(64, 88, 140), depth=0.09, tube_colour=(84, 128, 250), neon_style="outline", tube_r=0.014, sw=0.21, gap=0.30, kind="Neon", alpha=0.42)
    deco_kit.neon = thin
    N.box("Enamel", -0.05, u1 - u0 + 0.05, z - 0.11, z - 0.03, -0.10, 0.06, (112, 118, 128), 0.5)
    N.box("Enamel", -0.05, u1 - u0 + 0.05, z + s["h"] * 0.62, z + s["h"] * 0.62 + 0.05, -0.09, -0.03, (120, 124, 128), 0.5)
    for u in np.linspace(0.1, u1 - u0 - 0.1, 7):
        N.box("Enamel", u - 0.02, u + 0.02, z - 0.1, z + s["h"] * 0.9, -0.12, -0.08, (120, 124, 128), 0.5)
        yb = YC if not (M.BOW["x"][0] < u + u0 < M.BOW["x"][1]) else yy(u + u0)
        beam((u0 + u, y + 0.1, z - 0.12), (u0 + u, yb, z - 0.12), 0.04, 0.04, (112, 118, 128), alpha=0.5)
        beam((u0 + u, y + 0.1, z - 0.16), (u0 + u, yb, z - 0.55), 0.03, 0.03, (112, 118, 128), alpha=0.5)


# --- The porch --------------------------------------------------------------------------------------------------------------
def plaque(f, uc):
    """A pillar's relief: a maroon fan on a stepped stem between cream wings, dark feet with the Greek key."""
    z0, z1, h = 6.42, 7.54, 0.33
    f.box("Stucco", uc - h - 0.015, uc + h + 0.015, z0, z1, 0, 0.03, CREAM, 0.12, "olrTB")
    q = lambda pts, dz=0.0: [(uc + x, z0 + z + dz) for x, z in pts]  # noqa: E731
    right = [(0.055, 0.40), (0.10, 0.47), (0.065, 0.53), (0.125, 0.60), (0.07, 0.67), (0.12, 0.74), (0.09, 0.82), (0.16, 0.92), (0.27, 1.00), (0.20, 1.06), (0.10, 1.095)]
    stem = [(-0.22, 0.18), (0.22, 0.18), (0.12, 0.33)] + right + [(-x, z) for x, z in right[::-1]] + [(-0.12, 0.33)]
    f.shape("Stucco", [q(stem)], 0.06, MAROON, 0.12, back=0.03)
    f.shape("Stucco", [q([(-h, 0.0), (h, 0.0), (h, 0.36), (0.13, 0.36), (0.13, 0.30), (-0.13, 0.30), (-0.13, 0.36), (-h, 0.36)])], 0.052, DARK, 0.12, back=0.03)
    for s in (-1, 1):
        key = [(0.24, 0.30), (0.24, 0.07), (0.10, 0.07), (0.10, 0.20), (0.17, 0.20), (0.17, 0.14)]
        for (ax, az), (bx, bz) in zip(key[:-1], key[1:]):
            lo, hi = sorted((uc + s * ax, uc + s * bx))
            f.box("Stucco", lo - 0.014, hi + 0.014, z0 + min(az, bz) - 0.014, z0 + max(az, bz) + 0.014, 0.055, 0.072, CREAM, 0.12, "olrTB")
        for k in range(4):                                                       # the wings' feathers
            a, b = (0.13, 0.52 + 0.135 * k), (0.315, 0.62 + 0.135 * k)
            f.tube("Stucco", [(uc + s * a[0], z0 + a[1], 0.034), (uc + s * b[0], z0 + b[1], 0.034)], 0.012, (196, 186, 170), 0.2, 4)


COFFER = (7.7, 2 * AX - 7.7, -3.8)


def porch():
    """Four square pillars, the maroon eave, the tall parapet with the lower name, the coffer and its fan."""
    ya, yb = PY, PY + 0.95
    for k, (x0, x1) in enumerate(M.COLS):
        pillar(x0, x1, ya, yb, 0.3, M.BEAM + 0.02, PANELS)
        f = Facet((x0, ya), (x1, ya))
        u = f.L / 2
        plaque(f, u)
        f.box("Enamel", u - 0.075, u + 0.075, 2.42, 4.88, 0, 0.022, (150, 160, 170), 0.35, "olrTB")     # the lamp slot
        f.quad("Glass", u - 0.045, u + 0.045, 2.46, 4.84, 0.026, (58, 74, 88), 0.93)
    p0, p1 = 3.73, 23.94
    e = M.EAVE
    # beams: along the front, down the sides; the soffit
    F = Facet((p0, ya), (p1, ya))
    fw(F, 0, F.L, M.BEAM, e["z"][0], colour=CREAM, step=(1.2, 0.5))
    B = Facet((p1, yb), (p0, yb))
    fw(B, 0, B.L, M.BEAM, M.SOFFIT, colour=CREAM, step=(1.5, 0.5))
    flat = lambda x0, y0, x1, y1, z, c: G.poly("Stucco", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], c, 0.12, want=-Z)  # noqa: E731
    for (a, b) in ((M.COLS[0][1], M.COLS[1][0]), (M.COLS[1][1], M.COLS[2][0]), (M.COLS[2][1], M.COLS[3][0])):
        flat(a, ya, b, yb, M.BEAM, CREAM)
    for x0, x1, out in ((p0, p0 + 0.35, -1), (p1 - 0.35, p1, 1)):
        for x, s in ((x0, -1), (x1, 1)):
            y = ya if (x == p0 or x == p1) else yb
            G.poly("Stucco", [(x, y, M.BEAM), (x, 0, M.BEAM), (x, 0, e["z"][0]), (x, y, e["z"][0])], CREAM, 0.12, want=(s, 0, 0))
        flat(x0, yb, x1, 0, M.BEAM, CREAM)
    for x0 in np.arange(p0, p1 - 0.1, 2.021):
        for y0, y1 in ((yb, -2.4), (-2.4, 0.0), (0.0, YC)):
            a, b = max(x0, XL if y0 >= 0 else 0), min(x0 + 2.021, XR if y0 >= 0 else 99)
            if b > a:
                flat(a, y0, b, y1, M.SOFFIT, tone(CREAM, 0.02))
    c0, c1, d0 = COFFER                                                          # the dark ceiling panel before the doors
    for x0, y0, x1, y1 in ((c0, d0, c1, 0.0), (max(c0, XL + 0.05), 0.0, min(c1, XR - 0.05), 0.42)):
        n = 6
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            flat(a, y0, b, y1, M.SOFFIT - 0.05, tone((78, 58, 57), 0.04))
    F = Facet((c0, d0), (c1, d0))
    F.quad("Stucco", 0, F.L, M.SOFFIT - 0.05, M.SOFFIT, 0, (78, 58, 57))
    # the eave
    (x0, x1), y0, (z0, z1) = e["x"], e["y"], e["z"]
    ring = [((x0, y0), (x1, y0)), ((x1, y0), (x1, 0)), ((x0, 0), (x0, y0))]
    for a, b in ring:
        f = Facet(a, b)
        fw(f, 0, f.L, z0, z1, colour=M.EAVE_C, step=(1.0, 0.5))
        f.box("Stucco", 0.0, f.L, z1, z1 + 0.05, -0.5, 0.02, (150, 142, 134), 0.35, "olrB")
    flat(x0, y0, x1, ya, z0, M.EAVE_C)
    flat(x0, ya, p0, 0, z0, M.EAVE_C)
    flat(p1, ya, x1, 0, z0, M.EAVE_C)
    G.poly("Stucco", [(x0, y0 - 0.02, z1 + 0.05), (x1, y0 - 0.02, z1 + 0.05), (x1, ya + 0.05, z1 + 0.10), (x0, ya + 0.05, z1 + 0.10)], (150, 142, 134), 0.35, want=Z)
    for a, b in ((x0 - 0.02, p0 + 0.05), (p1 - 0.05, x1 + 0.02)):
        G.poly("Stucco", [(a, y0, z1 + 0.05), (b, y0, z1 + 0.05), (b, 0, z1 + 0.05), (a, 0, z1 + 0.05)], (150, 142, 134), 0.35, want=Z)
    # the parapet and the roof behind it
    top = M.PARAPET
    for a, b in (((p0, ya), (p1, ya)), ((p1, ya), (p1, 0)), ((p0, 0), (p0, ya))):
        f = Facet(a, b)
        fw(f, 0, f.L, z1, top, colour=WALL, step=(0.8, 0.5))
        rim(f, 0, f.L, 8.12, top, 0, 0.24)
    deck([(p0 + 0.1, ya + 0.1), (p1 - 0.1, ya + 0.1), (p1 - 0.1, 0.05), (XR, 0.05), (XR, YC), (XL, YC), (XL, 0.05), (p0 + 0.1, 0.05)], 8.12)
    # the lower name
    s = M.LOWER
    (u0, u1), z, y = s["x"], s["z"], s["y"]
    N = Facet((u0, y), (u1, y))
    N.box("Enamel", -0.10, u1 - u0 + 0.12, top - 0.01, z, -0.10, 0.02, (226, 228, 228), 0.4)
    thin = deco_kit.neon
    deco_kit.neon = lambda points, colour, r=0.011, closed=False, sides=4, alpha=1.0: thin(points, colour, r, closed, 4, alpha)
    sign("NATIONAL", N.place(0.0, z, -0.06), s["h"], u1 - u0, face=(228, 228, 224), side=(170, 172, 174), depth=0.11, tube_colour=M.NEON_WHITE, neon_style="outline", tube_r=0.012, sw=0.17, gap=0.36, wide=0.74, kind="Neon", alpha=0.42)
    deco_kit.neon = thin
    fan(AX, -2.45, 6.55, M.SOFFIT)


def fan(x, y, z, zc, r=0.95):
    """The dark three-bladed ceiling fan."""
    c = (52, 46, 44)
    lathe("Enamel", (x, y), [(0.0, z - 0.16), (0.10, z - 0.12), (0.13, z), (0.10, z + 0.10), (0.03, z + 0.14), (0.02, zc - 0.10), (0.09, zc - 0.05), (0.09, zc)], c, 0.4, 14)
    for k in range(3):
        a = 0.6 + 2 * PI * k / 3
        o, s = V3(math.cos(a), math.sin(a)), V3(-math.sin(a), math.cos(a))
        q = [V3(x, y, z) + o * t + s * w + Z * w * 0.16 for t, w in ((r, -0.075), (r, 0.075), (0.35, 0.09), (0.12, 0.05), (0.12, -0.05), (0.35, -0.09))]
        for e in (1, -1):
            G.poly("Enamel", [p + Z * 0.004 * e for p in q], c, 0.45, want=Z * e)


def entrance():
    """The glazed front of the lobby in the recess, its lanterns, the letters, chairs and pots on the terrace."""
    en = M.ENTRY
    d = -YC
    (a, b), zh, zd = en["x"], en["head"], en["doors"]
    rev(FR, a, b, FL, zh, d, d - 0.22, WALL)
    fr = (188, 192, 194)
    e = d - 0.20
    w = (b - a) / 3
    for k in range(3):
        u0, u1 = a + w * k, a + w * (k + 1)
        glass_doors(FR, u0, u1, FL, zd, 2 if k == 1 else 1, 0.0, fr, d=e)
        fixed(FR, u0, u1, zd, zh, 1, 2, room(True, "dark"), fr, d=e, bar=0.05)
    FR.box("Stucco", a - 0.12, b + 0.12, zh, zh + 0.10, d, d + 0.05, CREAM, 0.12, "olrTB")
    for u in (a - 0.55, b + 0.55):                                               # the lanterns
        FR.box("Enamel", u - 0.05, u + 0.05, 4.05, 4.75, d, d + 0.06, (44, 38, 36), 0.45)
        FR.box("Enamel", u - 0.10, u + 0.10, 4.10, 4.16, d + 0.05, d + 0.27, (44, 38, 36), 0.45)
        FR.box("Enamel", u - 0.10, u + 0.10, 4.64, 4.72, d + 0.05, d + 0.27, (44, 38, 36), 0.45)
        FR.box("Neon", u - 0.075, u + 0.075, 4.16, 4.64, d + 0.08, d + 0.24, (255, 222, 170), 0.42)
        for s in (-1, 1):
            for t in (0.06, 0.25):
                FR.box("Enamel", u + s * 0.09 - 0.012, u + s * 0.09 + 0.012, 4.16, 4.64, d + t, d + t + 0.018, (44, 38, 36), 0.45)
    for u in (8.60, 17.62):
        sign("NH", FR.place(u, 4.22, d), 0.98, 1.36, face=(64, 56, 54), side=(48, 42, 40), depth=0.05, sw=0.24, gap=0.28)
    # the terrace: floor, low walls, rails
    x0, x1 = M.COLS[0][0], M.COLS[3][1]
    ys = -5.22
    tiles(x0, ys, x1, 0.0, FL, 0.90, ((112, 108, 104), (124, 119, 113), (104, 101, 98)), 0.006, alpha=0.16)
    tiles(XL, 0.0, XR, YC - 0.0, FL, 0.90, ((112, 108, 104), (124, 119, 113), (104, 101, 98)), 0.006, alpha=0.16)
    box("Fabric", (AX - 1.6, -4.7, FL), (AX + 1.6, -1.2, FL + 0.018), (50, 46, 46), 0.6, "xXyYZ")
    for k, (a, b) in enumerate(((M.COLS[0][1], M.COLS[1][0]), (M.COLS[2][1], M.COLS[3][0]))):
        for f, s in ((Facet((a, ys + 0.12), (b, ys + 0.12)), 1), (Facet((b, ys + 0.32), (a, ys + 0.32)), 0)):
            fw(f, 0, f.L, 0.5 if s else FL, 2.80, colour=WALL)
        box("Stucco", (a, ys + 0.10, 2.80), (b, ys + 0.34, 2.84), PANELS, 0.16)
        key_rail((a + 0.05, ys + 0.22), (b - 0.05, ys + 0.22), 2.84)
    for x, s in ((x0, -1), (x1, 1)):
        for f in (Facet((x0, 0), (x0, PY + 0.9)) if s < 0 else Facet((x1, PY + 0.9), (x1, 0)),):
            fw(f, 0, f.L, 0.0, 2.80, colour=WALL)
        xa, xb = (x, x + 0.2) if s < 0 else (x - 0.2, x)
        box("Stucco", (xa, PY + 0.9, 2.78), (xb, 0, 2.84), PANELS, 0.16)
        g = Facet((xb if s < 0 else xa, PY + 0.9), (xb if s < 0 else xa, 0)) if s < 0 else Facet((xa, 0), (xa, PY + 0.9))
        g.quad("Stucco", 0, g.L, FL, 2.80, 0, WALL)
        xm = (xa + xb) / 2
        key_rail((xm, PY + 1.0), (xm, -0.1), 2.84)
    # what stands on it
    for x, y, h in ((5.25, -4.2, 1.9), (6.9, -4.1, 2.1), (19.6, -4.2, 2.0), (22.2, -4.1, 1.8), (11.15, 0.75, 1.6), (16.5, 0.75, 1.6)):
        lathe("Enamel", (x, y), [(0.17, FL), (0.24, FL + 0.40), (0.26, FL + 0.44), (0.23, FL + 0.44), (0.0, FL + 0.40)], (70, 62, 58), 0.5, 16)
        pygmy(x, y, FL + 0.40, [(0.0, 0.0, h - 1.0)], 0.95, 11, 12)
    for x, y, a in ((8.3, -3.6, 0.6), (8.6, -2.0, -0.4), (5.9, -2.0, 2.4), (18.9, -3.4, 2.6), (19.2, -1.8, 3.4), (21.6, -2.0, 0.4)):
        chair(x, y, a, FL, (110, 84, 62), (222, 214, 198), "rattan")
    for x, y in ((8.1, -2.8), (19.6, -2.6)):
        table(x, y, FL, 0.30)


def key_rail(p, q, z):
    """The stainless rail on a terrace wall: three thin pipes whose ends turn in like a Greek key."""
    p, q = V3(*p), V3(*q)
    t = (q - p) / np.linalg.norm(q - p)
    for h, r in ((0.29, 0.024), (0.20, 0.013), (0.125, 0.013), (0.05, 0.013)):
        tube("Enamel", [p + Z * (z + h), q + Z * (z + h)], r, STEEL, 0.22, 8)
    n = max(1, round(np.linalg.norm(q - p) / 1.25))
    for k in range(n + 1):
        o = p + (q - p) * k / n
        tube("Enamel", [o + Z * z, o + Z * (z + 0.29)], 0.017, STEEL, 0.22, 6)
    for e, s in ((p, 1), (q, -1)):
        tube("Enamel", [e + Z * (z + 0.29), e + Z * (z + 0.05), e + t * s * 0.2 + Z * (z + 0.05), e + t * s * 0.2 + Z * (z + 0.17), e + t * s * 0.09 + Z * (z + 0.17)], 0.016, STEEL, 0.22, 6)


def steps_():
    """Five broad steps that widen toward the drive, planted blocks beside them, two rails and the two in the middle."""
    r = (FL - YARD) / 5
    rows = [(10.72, -5.70, 4), (10.62, -6.15, 3), (10.02, -6.70, 2), (9.87, -7.22, 1)]
    zs = [FL - r * (k + 1) for k in range(4)]
    prev = -5.22
    box("Stone", (10.70, -5.30, 0.9), (2 * AX - 10.70, prev, FL), M.STEP, 0.2, "yZ")
    for (x0, y, _), z in zip(rows, zs):
        x1 = 2 * AX - x0
        slab([(x0, y), (x1, y), (x1, -5.2), (x0, -5.2)], z - r - 0.05, z, M.STEP, tuple(int(v * 0.95) for v in M.STEP), nose=0.018)
        for x in np.linspace(x0, x1, 7)[1:-1]:                                   # joints
            box("Stone", (x - 0.003, y + 0.005, z), (x + 0.003, y + 0.40, z + 0.001), (128, 124, 118), 0.4, "Z")
        box("Stone", (x0 + 0.02, y + 0.05, z), (x1 - 0.02, y + 0.085, z + 0.002), (120, 116, 112), 0.4, "Z")
    for s in (-1, 1):
        X = lambda x: x if s < 0 else 2 * AX - x  # noqa: E731
        a, b = sorted((X(8.87), X(10.60)))
        prism("Stucco", [(a, -6.52), (b, -6.52), (b, PY), (a, PY)], 0.7, 1.93, WALL, 0.14, top=True)
        for x, y in ((9.15, -6.1), (9.7, -6.22), (10.2, -6.08)):
            agave(X(x), y, 1.90, 0.55)
        line = [V3(X(10.89), -5.20, FL + 0.88), V3(X(9.90), -7.28, YARD + 0.82), V3(X(9.55), -7.40, YARD + 0.80)]
        for dz, q in ((0.0, 0.026), (-0.10, 0.014), (-0.18, 0.014), (-0.26, 0.014)):
            tube("Enamel", [p + Z * dz for p in line[:2]] + ([line[2]] if dz == 0 else []), q, STEEL, 0.2, 8)
        e = line[2]
        k = (line[1] - line[2]) / np.linalg.norm(line[1] - line[2])
        tube("Enamel", [e, e - Z * 0.30, e - Z * 0.30 + k * 0.30, e - Z * 0.12 + k * 0.30, e - Z * 0.12 + k * 0.12], 0.022, STEEL, 0.2, 8)
        tube("Enamel", [line[1], V3(X(9.90), -7.28, YARD - 0.05)], 0.024, STEEL, 0.2, 8)
        tube("Enamel", [line[0], V3(X(10.89), -5.20, FL)], 0.024, STEEL, 0.2, 8)
        x = AX + s * 0.79                                                       # the middle rails
        c = (60, 56, 56)
        tube("Enamel", [(x, -4.9, FL), (x, -4.9, FL + 0.92), (x, -5.25, FL + 0.92), (x, -7.0, YARD + 1.0), (x, -7.25, YARD + 1.0), (x, -7.25, YARD - 0.05)], 0.024, c, 0.3, 8)
        tube("Enamel", [(x, -5.25, FL + 0.50), (x, -7.0, YARD + 0.58)], 0.014, c, 0.3, 6)


# --- Plants ----------------------------------------------------------------------------------------------------------------------
def frond(base, az, el, ln, droop, n, leaf, wide, colour, rib=0.014, seg=6, plume=0.0, sag=0.35, first=0.14, ribc=(150, 156, 92), curl=0.0, fwds=(0.45, 0.35), full=False):
    """One feather leaf: a rib that arches over, leaflets of one triangle a side (seen from both)."""
    pts, e, a = [np.array(base, float)], el, az
    for i in range(seg):
        o = V3(math.cos(a), math.sin(a))
        pts.append(pts[-1] + (o * math.cos(e) + Z * math.sin(e)) * ln / seg)
        e = max(e - droop * (0.6 + 0.8 * i / seg), -1.5)
        a += curl
    tube("Enamel", pts, [rib * (1 - 0.8 * i / seg) for i in range(seg + 1)], ribc, 0.6, 3, caps=False)
    for i in range(n):
        u = first + (1 - first) * (i + 0.5) / n
        j = min(seg - 1, int(u * seg))
        p = pts[j] + (pts[j + 1] - pts[j]) * (u * seg - j)
        fwd = (pts[j + 1] - pts[j]) / np.linalg.norm(pts[j + 1] - pts[j])
        side = np.cross(fwd, Z)
        side = side / np.linalg.norm(side) if np.linalg.norm(side) > 0.05 else V3(-math.sin(a), math.cos(a))
        up = np.cross(side, fwd)
        up = up if up[2] > 0 else -up
        ll = leaf * math.sin(PI * min(1.0, 0.20 + 0.74 * u)) ** 0.6
        for s in (1, -1):
            v = side * s * 0.85 + fwd * (fwds[0] + fwds[1] * u) + up * (0.18 + RNG.uniform(-plume, plume))
            v /= np.linalg.norm(v)
            tip = p + v * ll * RNG.uniform(0.88, 1.1) - Z * ll * sag * RNG.uniform(0.7, 1.3)
            w = fwd * wide
            nn = np.cross(w, tip - p)
            nn /= max(np.linalg.norm(nn), 1e-9)
            nn = nn if nn[2] > 0 else -nn
            c = tone(colour, 0.10, 0.03)
            q = [p - w * 0.6, p + w * 0.6, tip]
            soft = nn * 0.6 + Z * 0.4
            soft /= np.linalg.norm(soft)
            if full:                                                            # broadest a third of the way out
                m1, m2 = p + (tip - p) * 0.40 - w * 0.55 + Z * ll * sag * 0.22, p + (tip - p) * 0.40 + w * 0.55 + Z * ll * sag * 0.22
                q = [p, m2, tip, m1]
            G.poly("Leaf", q, [c * 0.80, c, c * 1.12, c] if full else [c * 0.85, c * 0.85, c * 1.12], 0.1, normals=[soft] * len(q), want=nn)
            G.poly("Leaf", [t - nn * 0.0012 for t in q], [c * 0.66, c * 0.8, c * 0.95, c * 0.8] if full else [c * 0.72, c * 0.72, c * 0.95], 0.1, want=-nn)


def pygmy(x, y, z, stems, fr=1.62, n=34, leaf=34):
    """A pygmy date palm: thin leaning knobbly stems [(dx, dy, height)], a round crown of fine arching feathers."""
    for dx, dy, h in stems:
        foot, top = V3(x + dx * 0.25, y + dy * 0.25, z - 0.05), V3(x + dx, y + dy, z + h)
        mid = (foot + top) / 2 + V3(dx, dy) * 0.16
        path = [foot, foot + (mid - foot) * 0.5 + V3(dx, dy) * 0.04, mid, mid + (top - mid) * 0.5 + V3(dx, dy) * 0.03, top]
        tube("Enamel", path, [0.115, 0.092, 0.084, 0.090, 0.120], (86, 78, 70), 0.9, 8, caps=False)
        clump(tuple(top), 0.13, 0.13, 0.16, 26, 0.12, greens=[(132, 106, 70), (112, 90, 60)])
        for k in range(n):
            old = k / (n - 1)
            frond(top + Z * 0.06, 2.39996 * k + RNG.uniform(-0.2, 0.2), math.radians(84 - 104 * old ** 0.85 + RNG.uniform(-6, 6)), fr * RNG.uniform(0.85, 1.08) * (0.75 if k < 3 else 1), 0.31, leaf, fr * 0.235, 0.023,
                  [(100, 124, 82), (114, 138, 92), (88, 110, 72), (128, 150, 104)][k % 4], 0.009, 4, 0.45, 0.32)


def royal(x, y, h, lean, fr, z=0.9, n=22):
    """A royal palm: a smooth grey column, the green shaft, a crown of plumes."""
    top = V3(x + lean[0], y + lean[1], h - 1.25)
    foot = V3(x, y, z - 0.3)
    prof = [(0.0, 0.30), (0.04, 0.25), (0.12, 0.205), (0.35, 0.20), (0.55, 0.215), (0.75, 0.195), (0.93, 0.165), (1.0, 0.155)]
    m = 34
    pts, rs = [], []
    for i in range(m + 1):
        t = i / m
        pts.append(foot + (top - foot) * t)
        rs.append(np.interp(t, [p[0] for p in prof], [p[1] for p in prof]))
    for i in range(m):
        g = RNG.uniform(0.94, 1.05)
        f0 = pts[i] + (pts[i + 1] - pts[i]) * 0.93
        tube("Enamel", [pts[i], f0], [rs[i], rs[i + 1]], (168 * g, 162 * g, 150 * g), 0.85, 12, caps=False)
        tube("Enamel", [f0, pts[i + 1]], [rs[i + 1]] * 2, (134, 126, 114), 0.9, 12, caps=False)
    shaft = [top, top + Z * 0.15, top + Z * 0.75, V3(x + lean[0], y + lean[1], h)]
    tube("Enamel", shaft, [0.165, 0.185, 0.145, 0.085], (148, 150, 106), 0.35, 12, caps=False)
    c = V3(x + lean[0], y + lean[1], h - 0.10)
    for k in range(n):
        old = k / (n - 1)
        frond(c, 2.39996 * k + RNG.uniform(-0.25, 0.25), math.radians(82 - 98 * old ** 0.85 + RNG.uniform(-6, 6)), fr * RNG.uniform(1.02, 1.18) * (0.8 if k < 2 else 1), 0.160 + 0.075 * old, 66, 0.92, 0.058,
              [(96, 118, 82), (110, 132, 92), (86, 106, 74)][k % 3], 0.024, 8, 0.85, 0.42, 0.08, (104, 122, 76), 0.0, (0.28, 0.30), True)
    frond(c, 1.1, math.radians(88), fr * 0.6, 0.02, 10, 0.2, 0.02, (116, 142, 78), 0.03, 4)                # the spear


def bismarck(x, y, z, h, r, n=25):
    """A Bismarck palm: stiff silver-blue fans on pale stalks."""
    tube("Enamel", [(x, y, z - 0.2), (x, y, z + h * 0.5), (x + 0.03, y, z + h)], [0.27, 0.20, 0.17], (128, 116, 100), 0.9, 11, caps=False)
    for k in range(20):                                                          # old leaf bases
        a, t = 2.4 * k, k / 20
        o = V3(math.cos(a), math.sin(a))
        p = V3(x, y, z + 0.1 + (h - 0.1) * t) + o * (0.24 - 0.07 * t)
        beam(p, p + o * 0.10 + Z * 0.22, 0.09, 0.03, (142, 128, 110), alpha=0.9)
    top = V3(x + 0.03, y, z + h)
    for k in range(n):
        old = k / (n - 1)
        a, el = 2.39996 * k, math.radians(84 - 80 * old ** 1.15 + RNG.uniform(-5, 5))
        o = V3(math.cos(a), math.sin(a))
        d = o * math.cos(el) + Z * math.sin(el)
        stalk = r * RNG.uniform(0.46, 0.60)
        e = top + d * stalk - Z * 0.05
        tube("Enamel", [top, top + d * stalk * 0.5 + Z * 0.03, e], [0.032, 0.024, 0.018], (176, 184, 168), 0.6, 5, caps=False)
        s = V3(-math.sin(a), math.cos(a))
        t = 0.06 + 0.26 * old                                                   # each fan nods at the end of its stalk and turns a little
        d = o * math.cos(el - t) + Z * math.sin(el - t)
        up = np.cross(s, d)
        up = up if up[2] > 0 or el > 1.3 else -up
        t = RNG.uniform(-0.55, 0.55)
        s, up = s * math.cos(t) + up * math.sin(t), up * math.cos(t) - s * math.sin(t)
        rr = r * RNG.uniform(0.46, 0.55)
        m = 24
        col = [(158, 172, 162), (142, 156, 148), (172, 184, 172)][k % 3]
        for i in range(m):                                                       # folded rays, their tips free
            t0, t1 = -2.35 + 4.7 * i / m, -2.35 + 4.7 * (i + 1) / m
            tm = (t0 + t1) / 2
            ray = lambda t, q: e + (d * math.cos(t) + s * math.sin(t)) * rr * q - up * rr * 0.18 * q * q  # noqa: E731, B023
            mid0, tip = ray(tm, 0.62) + up * rr * 0.060, ray(tm, 1.0 - 0.10 * abs(tm) / 2.35) - Z * rr * 0.06
            c = tone(col, 0.06, 0.02)
            for q in ([e, ray(t0, 0.62), mid0], [e, mid0, ray(t1, 0.62)], [ray(t0, 0.62), tip, mid0], [mid0, tip, ray(t1, 0.62)]):
                nn = np.cross(q[1] - q[0], q[2] - q[0])
                nn /= max(np.linalg.norm(nn), 1e-9)
                nn = nn if nn @ up > 0 else -nn
                G.poly("Leaf", q, c, 0.1, want=nn)
                G.poly("Leaf", [p - nn * 0.0015 for p in q], c * 0.8, 0.1, want=-nn)


def agave(x, y, z, r, colour=(104, 134, 84), n=15):
    for k in range(n):
        a, el = 2.4 * k, math.radians(80 - 58 * k / n)
        o, s = V3(math.cos(a), math.sin(a)), V3(-math.sin(a), math.cos(a))
        ln = r * RNG.uniform(0.85, 1.15)
        p0 = V3(x, y, z)
        p1 = p0 + (o * math.cos(el) + Z * math.sin(el)) * ln * 0.55
        p2 = p0 + (o * math.cos(el - 0.25) + Z * math.sin(el - 0.25)) * ln
        c = tone(colour, 0.12, 0.04)
        for q in ([p0 - s * 0.025, p0 + s * 0.025, p1 + s * 0.035, p1 - s * 0.035], [p1 - s * 0.035, p1 + s * 0.035, p2]):
            nn = np.cross(q[1] - q[0], q[2] - q[0])
            nn /= np.linalg.norm(nn)
            nn = nn if nn[2] > 0 else -nn
            G.poly("Leaf", q, c, 0.1, want=nn)
            G.poly("Leaf", [t - nn * 0.0015 for t in q], c * 0.8, 0.1, want=-nn)


def inside(P, x, y):
    c = False
    for (x0, y0), (x1, y1) in zip(P, P[1:] + P[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def shrink(P, d):
    """An outline (anticlockwise) drawn in by d."""
    out = []
    for i in range(len(P)):
        a, b, c = (np.array(P[(i + k) % len(P)], float) for k in (-1, 0, 1))
        u, v = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
        n = np.array([-u[1], u[0]]) + np.array([-v[1], v[0]])
        out.append(tuple(b + n / max(n @ n, 0.4) * 2 * d))
    return out


def rounded(P, n=3):
    """Chaikin's corners off a closed outline."""
    P = [np.array(p, float) for p in P]
    for _ in range(n):
        P = [q for a, b in zip(P, P[1:] + P[:1]) for q in (a * 0.75 + b * 0.25, a * 0.25 + b * 0.75)]
    return [tuple(p) for p in P]


# --- The forecourt ---------------------------------------------------------------------------------------------------------------
KERB = lambda x: -22.04 - 0.1705 * x  # noqa: E731
BACK = lambda x: KERB(x) + 4.55  # noqa: E731


def surf(x, y):
    """The drive's height: it climbs from the sidewalk to the steps, less toward the two ends."""
    t = smooth((y - BACK(x)) / (-8.4 - BACK(x)))
    side = smooth((x - 0.8) / 6.0) * (0.50 + 0.50 * smooth((30.0 - x) / 6.0))
    return 0.03 + (YARD - 0.03) * t * side


ISLAND = rounded([(7.3, -17.0), (9.2, -19.2), (13.0, -20.35), (18.4, -21.2), (21.4, -21.3), (21.0, -18.6), (19.2, -15.4), (16.0, -13.5), (12.6, -13.2), (9.6, -14.4)], 2)
BED_L = rounded([(3.0, -5.0), (3.0, -7.9), (4.5, -9.1), (7.2, -9.2), (8.9, -8.2), (9.1, -6.9), (8.7, -5.6), (8.65, -5.0)], 1)
BED_R = [(2 * AX - x, y) for x, y in BED_L[::-1]]
BED_S = [(26.4, -17.2), (30.5, -17.8), (30.5, 0.0), (28.6, 0.0), (28.4, -5.0), (26.2, -8.0), (25.4, -12.0)]


def curb(P, top, w=0.17, soil=(66, 52, 42)):
    """A bed: a maroon kerb round it, its top at top(x, y), soil inside."""
    q = shrink(P, w)
    n = len(P)
    for i in range(n):
        a, b, c, d = P[i], P[(i + 1) % n], q[(i + 1) % n], q[i]
        za, zb = top(*a), top(*b)
        c0 = tone(M.CURB, 0.06)
        out = V3(b[1] - a[1], a[0] - b[0])
        G.poly("Stone", [(*a, surf(*a) - 0.15), (*b, surf(*b) - 0.15), (*b, zb), (*a, za)], c0 * 0.9, 0.3, want=out)
        G.poly("Stone", [(*a, za), (*b, zb), (*c, zb), (*d, za)], c0, 0.25, want=Z)
        G.poly("Stone", [(*d, za - 0.12), (*c, zb - 0.12), (*c, zb), (*d, za)], c0 * 0.8, 0.3, want=-out)
    flat_poly("Ground", [(*p, top(*p) - 0.08) for p in q], soil, Z, 0.95)
    return q


def plant_bed(P, top, n, size, kinds, h, clear=lambda x, y: True, greens=None):
    """Low leaves over a bed: h(x, y) high at random points in it."""
    xs, ys = [p[0] for p in P], [p[1] for p in P]

    def one():
        while True:
            x, y = RNG.uniform(min(xs), max(xs)), RNG.uniform(min(ys), max(ys))
            if inside(P, x, y) and clear(x, y):
                break
        k = RNG.random() ** 0.6
        hh = h(x, y) if callable(h) else h
        return (x, y, top(x, y) - 0.06 + hh * k), (RNG.gauss(0, 0.5), RNG.gauss(0, 0.5), 0.9), 0.38 + 0.62 * k
    for kind, share in kinds:
        sprigs(one, size, n * share, greens, kind, 0.40)


def liriope(P, top, n, clear, h=0.70):
    """Tufts of long dark straps that arch over (three triangles a strap, seen from both sides)."""
    xs, ys = [p[0] for p in P], [p[1] for p in P]
    for _ in range(n):
        while True:
            x, y = RNG.uniform(min(xs), max(xs)), RNG.uniform(min(ys), max(ys))
            if inside(P, x, y) and clear(x, y):
                break
        z, k = top(x, y) - 0.08, RNG.uniform(0.8, 1.25)
        for i in range(11):
            a = 2.4 * i + RNG.uniform(-0.4, 0.4)
            o, s = V3(math.cos(a), math.sin(a)), V3(-math.sin(a), math.cos(a)) * 0.014
            r, u = h * k * RNG.uniform(0.35, 1.0), h * k * RNG.uniform(0.75, 1.1)
            b = V3(x, y, z) + o * 0.05
            m, e = b + o * r * 0.42 + Z * u, b + o * r * 1.05 + Z * u * 0.62
            c = tone(RNG.choice([(76, 94, 64), (88, 108, 72), (66, 84, 58), (102, 122, 82)]), 0.12, 0.03)
            for q, cs in (([b - s, b + s, m + s * 0.9, m - s * 0.9], [c * 0.45, c * 0.45, c, c]), ([m - s * 0.9, m + s * 0.9, e], [c, c, c * 1.15])):
                nn = np.cross(q[1] - q[0], q[2] - q[0])
                nn /= max(np.linalg.norm(nn), 1e-9)
                nn = nn if nn[2] > 0 else -nn
                G.poly("Leaf", q, cs, 0.1, want=nn)
                G.poly("Leaf", [p - nn * 0.0012 for p in q], [v * 0.8 for v in cs], 0.1, want=-nn)


def street():
    """The rose sidewalk to the kerb, the crescent of grey-brown pavers, the island and the beds."""
    xa, xb = -1.35, 30.9
    n = 20
    kerb = [float(deco.kerb_y(M, x) or KERB(x)) for x in (xa + (xb - xa) * i / n for i in range(n + 1))]
    for i in range(n):
        a, b = xa + (xb - xa) * i / n, xa + (xb - xa) * (i + 1) / n
        for j in range(3):
            q = []
            for x, k, t in ((a, kerb[i], j / 3), (b, kerb[i + 1], j / 3), (b, kerb[i + 1], (j + 1) / 3), (a, kerb[i], (j + 1) / 3)):
                q.append((x, k + 0.16 + (BACK(x) - k - 0.16) * t))
            G.poly("Stone", [(*p, 0.018) for p in q], L(M.WALK) * 0.35, 0.3, want=Z)
            cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            e = 0.007
            m = tone(M.WALK, 0.07, 0.014)
            G.poly("Stone", [(p[0] + (e if p[0] < cx else -e), p[1] + (e if p[1] < cy else -e), 0.03) for p in q], m, 0.2, uvo=(RNG.random(), RNG.random()), want=Z)
        c = tone((208, 204, 194), 0.05)
        G.poly("Stone", [(a, kerb[i], 0.03), (b, kerb[i + 1], 0.03), (b, kerb[i + 1] + 0.16, 0.03), (a, kerb[i] + 0.16, 0.03)], c, 0.2, want=Z)
        G.poly("Stone", [(a, kerb[i], -0.14), (b, kerb[i + 1], -0.14), (b, kerb[i + 1], 0.03), (a, kerb[i], 0.03)], c * 0.9, 0.3, want=(0, -1, 0))
        G.poly("Stone", [(a, BACK(a) - 0.12, 0.036), (b, BACK(b) - 0.12, 0.036), (b, BACK(b) + 0.14, 0.040), (a, BACK(a) + 0.14, 0.040)], tone((158, 146, 138), 0.05), 0.25, want=Z)
    under = [shrink(P, 0.14) for P in (ISLAND, BED_L, BED_R)]
    keep = lambda x, y: (y > BACK(x) - 0.05 and not inside(under[0], x, y) and not inside(under[1], x, y) and not inside(under[2], x, y) and not inside(BED_S, x, y)  # noqa: E731
                         and not (M.COLS[0][0] < x < M.COLS[3][1] and y > -5.6) and not (10.0 < x < 2 * AX - 10.0 and y > -6.95) and not (8.87 < x < 2 * AX - 8.87 and y > -6.45))
    tiles(-0.6, -22.4, 30.6, 0.0, 0, (0.46, 0.23), M.PAVER, 0.008, keep, "Stone", 0.25, bond=0.5, spread=0.07, slope=surf)
    top = lambda x, y: max(0.34, surf(x, y) + 0.17)  # noqa: E731
    for P in (ISLAND, BED_L, BED_R):
        q = curb(P, top)
        if P is ISLAND:
            clear = lambda x, y: not (12.5 < x < 15.1 and -20.1 < y < -18.4) and not (12.4 < x < 15.1 and -16.5 < y < -15.7)  # noqa: E731
            plant_bed(q, top, 800, 0.40, (("lance", 1.0),), lambda x, y: 0.45, clear, [(60, 80, 54), (72, 94, 60), (52, 70, 50)])
            liriope(q, top, 430, clear)
            plant_bed([(12.9, -20.45), (15.6, -20.85), (15.6, -19.95), (12.9, -19.95)], top, 330, 0.17, (("small", 1.0),), 0.50, clear, [(150, 152, 84), (126, 138, 74), (168, 158, 92), (104, 124, 66)])
        else:
            m = shrink(q, 0.55)
            for i in range(len(q)):                                              # white pebbles along the kerb
                a, b, c, d = q[i], q[(i + 1) % len(q)], m[(i + 1) % len(q)], m[i]
                G.poly("Stone", [(*p, top(*p) - 0.05) for p in (a, b, c, d)], tone((206, 204, 198), 0.05), 0.4, want=Z)
            for _ in range(130):
                k = RNG.randrange(len(q))
                t, s = RNG.random(), RNG.random()
                p = (np.array(q[k]) * (1 - t) + np.array(q[(k + 1) % len(q)]) * t) * (1 - s) + (np.array(m[k]) * (1 - t) + np.array(m[(k + 1) % len(q)]) * t) * s
                e = RNG.uniform(0.03, 0.06)
                m0 = [V3(p[0] + e * math.cos(t), p[1] + e * 0.8 * math.sin(t), top(*p) - 0.06) for t in np.linspace(0, 2 * PI, 7)[:-1]]
                c0 = tone((222, 220, 214), 0.05)
                for u, v in zip(m0, m0[1:] + m0[:1]):
                    G.poly("Stone", [u, v, V3(p[0], p[1], top(*p) - 0.05 + e * 0.8)], c0, 0.3, want=(u + v) / 2 - V3(p[0], p[1], top(*p) - 0.2))
            plant_bed(m, top, 420, 0.38, (("lance", 0.5), ("broad", 0.5)), 0.55, greens=[(54, 74, 42), (68, 90, 48), (82, 104, 58)])
    # hedges and what stands in the beds
    hedge(3.05, -8.25, 4.85, -7.0, surf(4, -7.6), 2.25, 60, 0.17, [(56, 76, 50), (68, 90, 56), (80, 104, 64)])
    hedge(5.0, -5.95, 8.4, -5.25, 1.2, 1.0, 60, 0.15)
    hedge(19.4, -5.95, 22.7, -5.25, 1.2, 1.0, 60, 0.15)
    hedge(18.0, -8.3, 19.9, -7.3, 1.1, 1.35, 60, 0.17, [(56, 76, 50), (68, 90, 56), (80, 104, 64)])
    bismarck(5.40, -8.25, 1.15, 2.45, 3.0, 22)
    bismarck(22.3, -8.35, 1.15, 0.9, 1.9, 13)
    for (x, y, h, lean, fr) in M.ROYALS:
        royal(x, y, h, lean, fr)
    # the boundary with the Sagamore: dark trees over a hedge
    flat_poly("Ground", [(*p, max(surf(*p), 0.05) + 0.02) for p in BED_S], (70, 58, 46), Z, 0.95)
    deep = [(50, 66, 50), (60, 80, 56), (70, 92, 62), (86, 110, 72)]
    for x, y, z, r in ((25.5, -10.6, 4.5, (1.7, 1.7, 2.5)), (28.0, -9.3, 5.3, (2.2, 1.9, 2.9)), (28.9, -12.6, 4.0, (1.6, 2.2, 2.4)), (28.3, -8.8, 7.9, (0.8, 0.8, 1.2)), (26.3, -12.4, 2.6, (1.5, 1.4, 1.9)), (29.5, -6.0, 4.0, (1.0, 2.2, 2.6))):
        bush((x, y, z), r, deep, 0.36, "small", 1.55, -0.8)
        for k in range(9):                                                      # boughs that break the outline
            a = 2.4 * k + x
            o = V3(math.cos(a), math.sin(a), RNG.uniform(-0.2, 0.9))
            o /= np.linalg.norm(o)
            if x + o[0] * (r[0] + 0.4) < 30.5:
                clump(tuple(V3(x, y, z) + o * np.array(r) * 0.95), 0.40, 0.40, 0.42, 26, 0.34, deep + [(92, 118, 62)], "small")
        tube("Enamel", [(x, y, 0.0), (x + 0.1, y - 0.1, z)], [0.11, 0.07], (104, 92, 80), 0.9, 7, caps=False)
    hedge(28.9, -17.0, 30.4, 0.0, 0.1, 1.7, 26, 0.22, deep)
    # the pygmy date palms of the island
    st = lambda k: [[(0.60, -0.45, 2.0), (-0.85, 0.25, 2.8)], [(0.85, 0.30, 2.8), (-0.60, -0.35, 2.0)], [(0.95, 0.0, 2.4), (-0.55, 0.45, 3.1)]][k % 3]  # noqa: E731
    for k, (x, y, s) in enumerate(M_PYGMY):
        z = top(x, y) - 0.05
        pygmy(x, y, z, [(a, b, c * s) for a, b, c in st(k)], 1.90)


M_PYGMY = [(9.3, -16.4, 1.12), (10.9, -18.6, 0.92), (11.2, -15.2, 1.22), (15.9, -15.0, 1.25), (16.6, -18.3, 1.05), (18.4, -16.2, 1.18), (19.6, -19.4, 1.0)]


def island_works():
    """The water wall with the name, the bronze figure with the gold ball on its black plinth."""
    x0, x1, y, zt = 12.55, 15.03, -16.1, 3.68
    F = Facet((x0, y), (x1, y))
    cols = 34
    for f, s in ((F, 1), (Facet((x1, y + 0.05), (x0, y + 0.05)), -1)):
        for i in range(cols):                                                    # wet frosted glass, streaked by the water
            u0, u1 = f.L * i / cols, f.L * (i + 1) / cols
            zs = [1.05, 1.35, 1.7, 2.05, 2.4, 2.8, 3.2, 3.6]
            g = [0.52 + 0.75 * (3.7 - z) / 2.7 * vn(np.array([i * 0.55 + 7 * s + z * 1.7]))[0] + RNG.uniform(-0.10, 0.12) for z in zs]
            for (za, ga), (zb, gb) in zip(zip(zs[:-1], g[:-1]), zip(zs[1:], g[1:])):
                ca, cb = L((146, 158, 166)) * ga, L((146, 158, 166)) * gb
                f.poly("Enamel", [(u0, za, 0), (u1, za, 0), (u1, zb, 0), (u0, zb, 0)], [ca, ca, cb, cb], 0.14)
    for u in (0.0, x1 - x0):
        F.box("Enamel", u - 0.04, u + 0.04, 0.75, zt, -0.09, 0.05, (176, 180, 182), 0.28, "oilrT")
    F.box("Enamel", -0.04, x1 - x0 + 0.04, zt - 0.08, zt, -0.11, 0.07, (176, 180, 182), 0.28, "oilrTB")
    F.box("Stone", -0.25, x1 - x0 + 0.25, 0.55, 1.05, -0.40, 0.42, (92, 88, 86), 0.25, "oilrT")
    F.box("Enamel", -0.18, x1 - x0 + 0.18, 1.045, 1.052, -0.33, 0.35, (70, 92, 98), 0.05, "T")
    for text, z, h in (("NATIONAL HOTEL", 2.78, 0.17), ("1677 COLLINS AVENUE", 2.50, 0.115), ("MIAMI BEACH", 2.27, 0.115)):
        ln = h * 0.74 * len(text)
        sign(text, F.place((x1 - x0 - ln) / 2, z, 0.0), h, ln, font="Futura.ttc", face=(236, 240, 242), depth=0.008, alpha=0.35)
    # the plinth
    rbox("Enamel", (13.30, -19.86, 0.25), (15.06, -18.70, 1.95), (56, 54, 60), 0.38, 0.012)
    figure(14.20, -19.25, 1.95)


def limb(pts, rs, colour, sides=10):
    """A smooth limb through the points (Catmull-Rom), its thickness following."""
    P, R = [np.array(p, float) for p in pts], list(rs)
    Q, q = [], []
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    for i in range(len(P) - 1):
        a, b, c, d = ext[i:i + 4]
        for k in range(4):
            t = k / 4
            Q.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
            q.append(R[i] + (R[i + 1] - R[i]) * smooth(t))
    tube("Bronze", Q + [P[-1]], q + [R[-1]], colour, 0.34, sides)


def figure(x, y, z):
    """The bronze: a heavy body bent back like a bow, the arms run together over the head; the gold ball by its knee."""
    c = (74, 68, 66)
    p = lambda a, b, h: (x + a, y + b, z + h)  # noqa: E731
    for a, k, s in ((-0.50, -0.08, -1), (-0.13, 0.14, 1)):                       # feet, calves, knees, thighs
        limb([p(a, k, 0.04), p(a - 0.02, k + 0.03, 0.34), p(a + 0.03, k - 0.02, 0.62), p(a - 0.05 * s, k, 0.92), p(-0.33 + 0.10 * s, k * 0.8, 1.24)], [0.058, 0.098, 0.074, 0.122, 0.150], c, 14)
        limb([p(a, k + 0.04, 0.06), p(a + 0.03, k - 0.15, 0.06), p(a + 0.05, k - 0.27, 0.03)], [0.066, 0.055, 0.030], c, 8)
    limb([p(-0.32, 0.02, 1.08), p(-0.40, 0.02, 1.30), p(-0.53, 0.01, 1.62), p(-0.61, 0.0, 2.02), p(-0.55, 0.0, 2.38), p(-0.42, 0.0, 2.62)], [0.165, 0.210, 0.158, 0.222, 0.215, 0.115], c, 18)
    for s in (-1, 1):                                                            # buttocks, chest, shoulders
        limb([p(-0.31, 0.10 * s, 1.16), p(-0.30, 0.10 * s, 1.30), p(-0.36, 0.09 * s, 1.44)], [0.070, 0.118, 0.060], c, 12)
        limb([p(-0.68, 0.05 * s, 2.00), p(-0.70, 0.11 * s, 2.13), p(-0.62, 0.16 * s, 2.28)], [0.060, 0.110, 0.070], c, 12)
        limb([p(-0.56, 0.17 * s, 2.32), p(-0.45, 0.23 * s, 2.52), p(-0.31, 0.21 * s, 2.80), p(-0.16, 0.17 * s, 3.04), p(0.03, 0.10 * s, 3.36), p(0.13, 0.06 * s, 3.52), p(0.23, 0.04 * s, 3.72)],
             [0.105, 0.108, 0.082, 0.062, 0.056, 0.042, 0.018], c, 12)
    limb([p(-0.42, 0.0, 2.56), p(-0.36, 0.0, 2.68)], [0.080, 0.070], c, 10)
    limb([p(-0.36, 0.0, 2.66), p(-0.31, 0.0, 2.78), p(-0.24, 0.0, 2.90), p(-0.21, 0.0, 2.97)], [0.060, 0.112, 0.105, 0.040], c, 14)
    b, r = V3(*p(0.05, -0.12, 0.89)), 0.155
    lathe("Bronze", (b[0], b[1]), [(max(r * math.cos(t), 0.0), b[2] + r * math.sin(t)) for t in np.linspace(-PI / 2, PI / 2, 13)], (214, 180, 116), 0.12, 20)
    tube("Bronze", [p(0.05, -0.10, 0.0), p(0.05, -0.12, 0.78)], 0.018, c, 0.34, 6)
    agave(x + 0.12, y - 0.30, z, 0.62, (150, 164, 132), 11)


def furniture():
    """The gate pier, the valet's ropes and cone, the city's signs, the gate at the left end."""
    # the lantern pier at the Sagamore's side
    x0, x1, y0, y1 = 28.22, 28.92, -19.20, -18.50
    brown = (98, 84, 74)
    pillar(x0, x1, y0, y1, 0.0, 2.02, brown)
    rbox("Stucco", (x0 - 0.06, y0 - 0.06, 2.02), (x1 + 0.06, y1 + 0.06, 2.12), (112, 96, 86), 0.16, 0.01, True)
    P = Facet((x0, y0), (x1, y0))
    P.box("Enamel", 0.16, 0.54, 0.62, 1.86, 0, 0.035, (196, 186, 160), 0.4, "olrTB")
    P.quad("Neon", 0.20, 0.50, 0.66, 1.82, 0.037, (255, 232, 190), 0.42)
    for z in (0.95, 1.24, 1.53):
        P.box("Enamel", 0.20, 0.50, z, z + 0.012, 0.037, 0.045, (160, 150, 128), 0.4, "oTB")
    for a, b in ((x0 + 0.10, x0 + 0.15), (x1 - 0.15, x1 - 0.10)):
        for c, d in ((y0 + 0.10, y0 + 0.15), (y1 - 0.15, y1 - 0.10)):
            box("Enamel", (a, c, 2.12), (b, d, 2.92), (232, 232, 226), 0.4)
    box("Neon", (x0 + 0.13, y0 + 0.13, 2.18), (x1 - 0.13, y1 - 0.13, 2.88), (255, 240, 214), 0.42)
    rbox("Enamel", (x0 + 0.05, y0 + 0.05, 2.90), (x1 - 0.05, y1 - 0.05, 2.98), (232, 232, 226), 0.4, 0.01, True)
    rbox("Enamel", (x0 + 0.22, y0 + 0.22, 2.98), (x1 - 0.22, y1 - 0.22, 3.08), (232, 232, 226), 0.4, 0.01)
    # the valet's stanchions
    pts = [(4.44, -10.88), (5.27, -12.18), (6.96, -12.01), (8.05, -11.26)]
    gold = (206, 168, 92)
    for x, y in pts:
        z = surf(x, y)
        lathe("Bronze", (x, y), [(0.16, z), (0.16, z + 0.02), (0.05, z + 0.05), (0.022, z + 0.08), (0.022, z + 0.93), (0.04, z + 0.95), (0.04, z + 0.98), (0.0, z + 1.02)], gold, 0.22, 14)
    for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
        za, zb = surf(a, b) + 0.88, surf(c, d) + 0.88
        tube("Fabric", [(a + (c - a) * t, b + (d - b) * t, za + (zb - za) * t - 0.30 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 11)], 0.022, (150, 34, 40), 0.5, 7)
    cx, cy = 4.05, -9.85
    z = surf(cx, cy)
    rbox("Enamel", (cx - 0.18, cy - 0.18, z), (cx + 0.18, cy + 0.18, z + 0.03), (36, 34, 34), 0.7, 0.01)
    for a, b, c in ((0.03, 0.30, (236, 96, 40)), (0.30, 0.42, (240, 238, 232)), (0.42, 0.52, (236, 96, 40)), (0.52, 0.60, (240, 238, 232)), (0.60, 0.72, (236, 96, 40))):
        r = lambda t: 0.135 - 0.15 * t  # noqa: E731
        cyl("Enamel", cx, cy, r(a), z + a, z + b, c, 0.5, r(b), 16, "Z")
    # the service gate below the left windows and its signs
    a, b = 0.62, 2.03
    FR.box("Enamel", a, b, 0.05, 1.68, PROUD, PROUD + 0.04, (52, 52, 54), 0.5, "olrT")
    for k in range(12):
        u = a + 0.08 + (b - a - 0.16) * k / 11
        FR.box("Enamel", u - 0.022, u + 0.022, 0.14, 1.60, PROUD + 0.04, PROUD + 0.062, (72, 72, 74), 0.5, "olr")
    FR.box("Enamel", 0.12, 0.46, 1.46, 1.62, PROUD, PROUD + 0.015, (240, 240, 236), 0.4, "olrTB")
    FR.box("Enamel", 0.17, 0.42, 1.05, 1.32, PROUD, PROUD + 0.02, (188, 40, 40), 0.4, "olrTB")
    # the city's blue wayfinding sign, the parking sign
    x, y = 16.19, -23.93
    tube("Enamel", [(x, y, 0.0), (x, y, 2.75)], 0.055, (178, 182, 184), 0.4, 8)
    lathe("Enamel", (x, y), [(0.11, 0.0), (0.11, 0.05), (0.06, 0.08)], (150, 152, 152), 0.5, 10)
    x0, x1, y0, y1 = x + 0.0, x + 0.11, -24.22, -23.18                          # it hangs across the walk and is read from the south
    S = Facet((x1, y0), (x1, y1))
    S.quad("Enamel", 0, S.L, 2.60, 4.62, 0.0, (112, 152, 184), 0.4)
    for i, t in enumerate(("Fillmore Jackie", "Gleason Theater", "Convention", "Center", "Holocaust", "Memorial")):
        sign(t, S.place(0.09, 4.30 - 0.21 * i - 0.12 * (i // 2), 0.0), 0.10, min(0.86, 0.062 * len(t)), font="Futura.ttc", face=(236, 240, 242), depth=0.002)
    S.tube("Enamel", [(0.52, 2.84, 0.006), (0.14, 2.84, 0.006)], 0.014, (240, 242, 242), 0.4, 4)
    S.tube("Enamel", [(0.26, 2.94, 0.006), (0.14, 2.84, 0.006), (0.26, 2.74, 0.006)], 0.014, (240, 242, 242), 0.4, 4)
    box("Enamel", (x0, y0, 2.60), (x1, y1, 4.62), (138, 142, 144), 0.45, "xyYzZ")
    for z in (3.05, 4.2):
        box("Enamel", (x0 - 0.012, y0 + 0.05, z), (x0, y1 - 0.05, z + 0.05), (118, 122, 124), 0.45, "xyYzZ")
    # the street lamp: a round metal pole on a square foot, its arm out over the road; the parking signs on it
    x, y = 9.95, -22.17
    pole = (182, 185, 186)
    for z0, z1, r in ((0.0, 0.10, 0.30), (0.10, 0.62, 0.24)):
        rbox("Enamel", (x - r, y - r, z0), (x + r, y + r, z1), (150, 150, 146), 0.6, 0.02)
    tube("Enamel", [(x, y, 0.6), (x, y, 3.5), (x, y, 7.0), (x, y, 10.4), (x, y - 0.12, 10.85), (x, y - 0.55, 11.25), (x, y - 1.5, 11.65), (x, y - 3.1, 11.95)], [0.135, 0.12, 0.10, 0.082, 0.075, 0.065, 0.055, 0.045], pole, 0.4, 12)
    G.ellipsoid("Enamel", (x, y - 3.45, 11.97), (0.16, 0.42, 0.09), pole, 0.4) if hasattr(G, "ellipsoid") else rbox("Enamel", (x - 0.15, y - 3.85, 11.90), (x + 0.15, y - 3.05, 12.03), pole, 0.4, 0.04)
    G.poly("Neon", [(x - 0.11, y - 3.75, 11.895), (x + 0.11, y - 3.75, 11.895), (x + 0.11, y - 3.25, 11.895), (x - 0.11, y - 3.25, 11.895)], (255, 226, 178), 0.42, want=-Z)
    q = Facet((x + 0.14, y - 0.17), (x + 0.14, y + 0.17))
    for z, h in ((2.90, 0.42), (2.42, 0.38)):
        q.box("Enamel", 0.0, 0.34, z, z + h, 0, 0.012, (236, 238, 238), 0.4, "oilrTB")
    sign("P", q.place(0.10, 2.98, 0.012), 0.25, 0.15, font="Futura.ttc", face=(40, 84, 160), depth=0.002)
    q.tube("Enamel", [(0.28, 2.61, 0.018), (0.08, 2.61, 0.018)], 0.014, (40, 84, 160), 0.4, 4)
    q.tube("Enamel", [(0.15, 2.68, 0.018), (0.08, 2.61, 0.018), (0.15, 2.54, 0.018)], 0.012, (40, 84, 160), 0.4, 4)
    box("Enamel", (x + 0.13, y + 0.20, 2.75), (x + 0.142, y + 0.68, 3.56), (150, 176, 196), 0.4)            # the back one, toward the hotel
    beam((x, y + 0.1, 3.2), (x + 0.13, y + 0.25, 3.2), 0.03, 0.03, pole)
    x, y = 6.86, -17.95                                                         # the manhole in the walk
    ground = 0.034 if y < BACK(x) else surf(x, y) + 0.004
    flat_poly("Bronze", [(x + 0.42 * math.cos(t), y + 0.42 * math.sin(t), ground + 0.004) for t in np.linspace(0, 2 * PI, 25)[:-1]], (74, 70, 68), Z, 0.5)
    for k in range(-3, 4):
        w = math.sqrt(0.36 ** 2 - (k * 0.1) ** 2)
        box("Bronze", (x - w, y + k * 0.1 - 0.012, ground + 0.004), (x + w, y + k * 0.1 + 0.012, ground + 0.010), (92, 88, 84), 0.5, "xXyYZ")


# --- Sides, back and roof (est) ------------------------------------------------------------------------------------------------------
def sides():
    """Flat pale walls with single and double windows; the south one steps out where the lift tower stands."""
    heads = M.HEADS
    two, one = 1.60, 0.86
    ys = ((4.3, one), (7.4, two), (11.0, two), (14.6, two), (18.2, one))
    yb = ((23.6, one), (26.4, two), (30.0, two), (33.6, two))
    ST = 21.4                                                                   # where the south side steps out
    SB = Facet((WB, ST), (WB, DB))
    for f, u0, u1, ww in ((SO, 1.55, ST, [(y - w / 2, y + w / 2, w) for y, w in ys]), (SB, 0.0, DB - ST, [(y - ST - w / 2, y - ST + w / 2, w) for y, w in yb]),
                          (NO, 0.0, DB - 1.55, [(DB - y - w / 2, DB - y + w / 2, w) for y, w in ys + yb])):
        fw(f, u0, u1, 0.0, ZT, [hole(a, b, h) for a, b, _ in ww for h in heads[:10]], WALL, step=(1.6, 1.5))
        for a, b, w in ww:
            for h in heads[:10]:
                win(f, a, b, h, 0.0, 2 if w > 1 else 1)
    G.poly("Stucco", [(W, ST, 0), (WB, ST, 0), (WB, ST, ZT), (W, ST, ZT)], WALL, 0.12, want=(0, -1, 0))
    rim(SB, 0, SB.L, ROOF, ZT, 0, 0.36)
    # the back: five windows across, a pair at each corner
    cols = [(1.05, 1.62), (6.2, 1.62), (10.1, 1.62), (WB / 2, 1.62), (WB - 10.1, 1.62), (WB - 6.2, 1.62), (WB - 1.05, 1.62)]
    hs = [(u - w / 2, u + w / 2) for u, w in cols]
    fw(BK, 0, WB, 4.70, ZT, [hole(a, b, h) for a, b in hs for h in heads[:9]], WALL, step=(1.4, 1.4))
    for i, (a, b) in enumerate(hs):
        for h in heads[:9]:
            win(BK, a, b, h)
            if i in (0, 6):
                for dz in (0.60, 0.72):
                    BK.box("Stucco", 0.0 if i == 0 else WB - 2.1, 2.1 if i == 0 else WB, h - M.GH - dz - 0.045, h - M.GH - dz, 0, 0.045, PANELS, 0.12, "olrTB")
    rim(BK, 0, WB, ROOF, ZT, 0, 0.36)


def roofs():
    """The block's deck, the corner houses, the penthouse, plant, ladders and the painters' rig."""
    deck([(0.1, 0.1), (XL, 0.1), (XL, YC), (XR, YC), (XR, 0.1), (W - 0.1, 0.1), (W - 0.1, 21.4), (WB - 0.1, 21.4), (WB - 0.1, DB - 0.1), (0.1, DB - 0.1)], ROOF)
    for x0, y0, x1, y1, h in ((20.6, 21.9, 27.9, 31.0, 3.6), (0.25, 27.4, 6.4, DB - 0.25, 3.0), (21.8, 31.3, WB - 0.25, DB - 0.25, 2.6), (8.6, 27.6, 19.6, 34.6, 3.1)):
        bulkhead(x0, y0, x1, y1, ROOF, h, WALL)
    P = Facet((19.6, 34.6), (8.6, 34.6))                                         # the penthouse's four small windows, its lamps
    for u in (2.6, 4.5, 6.4, 8.3):
        fixed(P, u - 0.62, u + 0.62, ROOF + 0.95, ROOF + 2.35, 2, 1)
    P.box("Stucco", 0, 11.0, ROOF + 2.85, ROOF + 2.95, 0, 0.06, MAROON, 0.2, "olrTB")
    f = Facet((27.9, 21.9), (27.9, 31.0))
    for a, b in ((1.2, 3.4), (5.2, 7.6)):                                        # louvres
        f.box("Enamel", a, b, ROOF + 1.1, ROOF + 2.9, 0, 0.03, (188, 186, 178), 0.5, "olrTB")
        for k in range(11):
            z = ROOF + 1.2 + 0.15 * k
            f.box("Enamel", a + 0.05, b - 0.05, z, z + 0.05, 0.03, 0.06, (150, 148, 142), 0.5, "oTB")
    for x, y in ((3.0, 12.0), (3.2, 16.0), (22.4, 13.0), (24.6, 13.2), (12.0, 14.0), (15.5, 14.2), (12.2, 19.0), (16.0, 22.0)):
        rooftop(x, y, ROOF, 1.7, 1.1, 1.2)
    # caged ladders up to the raised part
    for x, s in ((XL, -1), (XR, 1)):
        c = (150, 152, 154)
        for t in (-0.22, 0.22):
            tube("Enamel", [(x + s * 0.18, 4.2 + t, ROOF), (x + s * 0.18, 4.2 + t, ZC + 0.9)], 0.022, c, 0.4, 5)
        for z in np.arange(ROOF + 0.3, ZC + 0.8, 0.32):
            tube("Enamel", [(x + s * 0.18, 3.98, z), (x + s * 0.18, 4.42, z)], 0.012, c, 0.4, 4, caps=False)
        for z in np.arange(ROOF + 2.4, ZC + 0.9, 0.85):
            tube("Enamel", [(x + s * (0.18 + 0.62 * math.sin(t)), 4.2 - 0.36 * math.cos(t), z) for t in np.linspace(0, PI, 9)], 0.014, c, 0.4, 4)
        for t in (0.6, PI / 2, PI - 0.6):
            tube("Enamel", [(x + s * (0.18 + 0.62 * math.sin(t)), 4.2 - 0.36 * math.cos(t), z) for z in (ROOF + 2.4, ZC + 0.8)], 0.010, c, 0.4, 4)
    # the pipe rig on the right block (Aug 2026)
    c = (148, 154, 162)
    y0, y1, zt = 0.75, 1.95, 39.45
    xs = (22.4, 23.9, 25.4, 26.9)
    for y in (y0, y1):
        for x in xs:
            tube("Enamel", [(x, y, ROOF), (x, y, zt + 0.1)], 0.032, c, 0.4, 6)
        for z, x in ((37.95, 21.0), (zt, xs[0])):
            tube("Enamel", [(x, y, z), (xs[-1] + 0.1, y, z)], 0.028, c, 0.4, 6)
        for u, v in zip(xs[:-1], xs[1:]):
            tube("Enamel", [(u, y, 37.95), (v, y, zt - 0.1)], 0.022, c, 0.4, 5)
    tube("Enamel", [(21.0, y0, ROOF), (21.0, y0, 38.0)], 0.028, c, 0.4, 6)
    for x in xs:
        tube("Enamel", [(x, y0, zt), (x, y1, zt)], 0.028, c, 0.4, 6)
    beam((21.6, 1.0, 38.50), (28.7, 1.0, 38.66), 0.12, 0.18, (164, 168, 172), alpha=0.45)
    box("Enamel", (26.6, 0.7, 38.25), (27.4, 1.3, 38.75), (120, 124, 128), 0.5)


# --- Behind: the low bar, the pool wing, the court (est) -----------------------------------------------------------------------------------
G0 = 0.45                               # the court's level: its pools lie in it, above the game's ground
E0 = 128.4


def back_house():
    """The low part behind the tower, open to the pool."""
    y1, z = 42.9, 5.2
    f = Facet((WB, y1), (0, y1))
    for g in (Facet((WB, DB), (WB, y1)), Facet((0, y1), (0, DB))):
        fw(g, 0, g.L, 0, z, colour=WALL, step=(1.5, 1.2))
    bays = [(1.2 + 3.35 * k, 3.95 + 3.35 * k) for k in range(8)]
    fw(f, 0, WB, 0, z, [(a, b, G0, 3.7) for a, b in bays], WALL, step=(1.3, 1.2))
    for k, (a, b) in enumerate(bays):
        rev(f, a, b, G0, 3.7, 0, -0.35, WALL)
        if k % 2:
            glass_doors(f, a, b, G0, 3.7, 3, 0.7, (150, 140, 126), d=-0.33)
        else:
            fixed(f, a, b, G0, 3.7, 3, 2, room(True), (150, 140, 126), d=-0.33)
    for k in range(4):
        awning(f, bays[2 * k][0] - 0.1, bays[2 * k][1] + 0.1, 3.95, 0.6, 1.5, (120, 92, 72), frame=(120, 110, 100))
    P = Path.plan([(0, DB), (WB, DB), (WB, y1), (0, y1)])
    deck(P.outline(0.0), z - 0.45)
    for g in (f, Facet((WB, DB), (WB, y1)), Facet((0, y1), (0, DB))):
        rim(g, 0, g.L, z - 0.45, z, 0, 0.24)


def wing():
    """Three storeys of pool rooms: frosted sliders behind balconies, glass block, a roof painted with water lilies."""
    x1, y0, y1 = 10.3, 42.9, D
    fl = [G0, 3.55, 6.65]
    zr = 9.75
    xw = 8.75                                                                   # the rooms' front, behind the balconies
    N = Facet((0, y1), (0, y0))
    n = 12
    b = (y1 - y0) / n
    hs = [(b * k + 1.6, b * k + 3.0, z + 1.0, z + 2.2) for k in range(n) for z in fl]
    fw(N, 0, N.L, 0, zr, hs, WALL, step=(2.5, 1.6))
    for h in hs:
        rev(N, *h, 0, -0.1, WALL)
        fixed(N, h[0], h[1], h[2], h[3], 2, 1, d=-0.1)
    E = Facet((x1, y1), (0, y1))
    fw(E, 0, E.L, 0, zr, colour=WALL, step=(1.6, 1.4))
    S = Facet((xw, y0), (xw, y1))
    doors = [(b * k + 0.5, b * (k + 1) - 0.55) for k in range(n)]
    for i, z in enumerate(fl):
        top = (fl[i + 1] if i < 2 else zr) - 0.32
        fw(S, 0, S.L, z, top + 0.32, [(a, c, z, z + 2.45) for a, c in doors], WALL, step=(2.5, 1.6))
        for k, (a, c) in enumerate(doors):
            rev(S, a, c, z, z + 2.45, 0, -0.08, WALL)
            if k == 0:
                block_wall(S, a, c, z, z + 2.45, 0.30, d=-0.06)
            else:
                fixed(S, a, c, z, z + 2.45, 3, 1, room(None, "curtain"), (196, 200, 200), d=-0.08)
        if i:                                                                   # balconies
            box("Stucco", (xw, y0, z - 0.26), (x1, y1, z - 0.02), PANELS, 0.14, "XYyzZ")
            for k in range(n):
                railing([(x1 - 0.06, y0 + b * k + 0.12), (x1 - 0.06, y0 + b * (k + 1) - 0.12)], z - 0.02, 1.0, (128, 132, 134), "pipes", 1.6, 0.018)
                box("Stucco", (xw, y0 + max(b * k - 0.06, 0.0), z - 0.04), (x1 - 0.02, y0 + b * k + 0.06, top + 0.05), WALL, 0.14, "XyY")
    box("Stucco", (xw, y0, zr - 0.34), (x1 + 0.12, y1, zr), PANELS, 0.14, "XYyz")
    box("Stucco", (xw - 0.02, y1 - 0.14, G0 - 0.3), (x1 - 0.004, y1 - 0.004, zr - 0.30), WALL, 0.14, "yX")   # the end wall seen from the last balconies
    # the ground floor's garden walls, with painted panels
    paints = [(196, 92, 84), (92, 140, 150), (214, 170, 92), (120, 150, 104)]
    for k in range(1, n):
        y = y0 + b * k
        box("Stucco", (xw, y - 0.07, G0), (x1 + 1.0, y + 0.07, G0 + 1.7), WALL, 0.14)
        if k % 2:
            f = Facet((xw + 0.02, y + 1.0), (xw + 0.02, y + 1.02))
            box("Enamel", (x1 + 0.98, y - 0.05, G0 + 0.5), (x1 + 1.02, y + 0.05, G0 + 1.5), paints[k % 4], 0.5)
    # the roof
    base = (92, 172, 186)
    P = Path.plan([(0, y0), (x1 + 0.12, y0), (x1 + 0.12, y1), (0, y1)])
    for g in (N, Facet((x1 + 0.12, y1), (0, y1)), Facet((x1 + 0.12, y0), (x1 + 0.12, y1)), Facet((0, y0), (x1 + 0.12, y0))):
        rim(g, 0, g.L, zr - 0.12, zr + 0.14, 0, 0.2, PANELS)
        fw(g, 0, g.L, zr - 0.02, zr + 0.14, colour=PANELS, step=(3, 1))
    ys = np.linspace(y0 + 0.15, y1 - 0.15, 26)
    for a, c in zip(ys[:-1], ys[1:]):
        for u, v in ((0.15, 3.5), (3.5, 7.0), (7.0, x1)):
            G.poly("Stucco", [(u, a, zr - 0.10), (v, a, zr - 0.10), (v, c, zr - 0.10), (u, c, zr - 0.10)], tone(base, 0.12, 0.03), 0.2, want=Z)
    disc = lambda x, y, r, z, c, a0=0.0, a1=2 * PI, m=16: flat_poly("Stucco", [(x + r * math.cos(t), y + r * math.sin(t), z) for t in np.linspace(a0, a1, m)[:-1 if a1 - a0 > 6.2 else None]] + ([] if a1 - a0 > 6.2 else [(x, y, z)]), c, Z, 0.2)  # noqa: E731
    pads = []
    for _ in range(400):
        r = RNG.uniform(1.0, 2.0)
        x, y = RNG.uniform(r + 0.2, x1 - r), RNG.uniform(y0 + r + 0.3, y1 - r - 0.3)
        if all(math.hypot(x - q[0], y - q[1]) > (r + q[2]) * 0.86 for q in pads):
            pads.append((x, y, r))
    for i, (x, y, r) in enumerate(pads):
        a = RNG.uniform(0, 6)
        disc(x, y, r, zr - 0.09 + 0.002 * (i % 4), RNG.choice([(86, 148, 78), (110, 168, 88), (70, 130, 84)]), a, a + 5.75, 20)
        if i % 3 == 0:
            for ring, m, c in ((r * 0.95, 9, (238, 158, 186)), (r * 0.62, 7, (248, 204, 218))):
                for k in range(m):
                    t = a + 2 * PI * k / m
                    o, s = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
                    q = [np.array([x, y]), np.array([x, y]) + o * ring * 0.55 - s * ring * 0.22, np.array([x, y]) + o * ring, np.array([x, y]) + o * ring * 0.55 + s * ring * 0.22]
                    flat_poly("Stucco", [(*p, zr - 0.074 + 0.004 * (m == 7) + 0.0004 * k) for p in q], c, Z, 0.2)
            disc(x, y, r * 0.17, zr - 0.062, (240, 206, 92))


def pool(x0, y0, x1, y1, edge=((40, 44, 52), (222, 224, 220))):
    """A pool: its water a little under the walk, a checked tile edge round it."""
    zw = G0 - 0.12
    n = max(1, round((y1 - y0) / 4.0))
    for k in range(n):
        a, b = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
        G.poly("Enamel", [(x0, a, zw), (x1, a, zw), (x1, b, zw), (x0, b, zw)], tone((66, 172, 186), 0.05, 0.015), 0.04, want=Z)
    for cx, cy in ((x0 - 0.45, y0 - 0.45), (x1, y0 - 0.45), (x1, y1), (x0 - 0.45, y1)):          # the tiled edge's corners
        for i in range(4):
            u, v = cx + 0.225 * (i % 2), cy + 0.225 * (i // 2)
            G.poly("Tile", [(u, v, G0 + 0.012), (u + 0.225, v, G0 + 0.012), (u + 0.225, v + 0.225, G0 + 0.012), (u, v + 0.225, G0 + 0.012)], edge[(i % 2 + i // 2) % 2], 0.2, want=Z)
    for f in (Facet((x0, y1), (x1, y1)), Facet((x1, y0), (x0, y0)), Facet((x0, y0), (x0, y1)), Facet((x1, y1), (x1, y0))):
        f.quad("Tile", 0, f.L, zw - 0.02, G0 + 0.012, 0, (120, 176, 186), 0.2)
        f.poly("Tile", [(-0.45, G0 - 0.05, -0.45), (f.L + 0.45, G0 - 0.05, -0.45), (f.L + 0.45, G0 + 0.012, -0.45), (-0.45, G0 + 0.012, -0.45)], edge[0], 0.2, want=(0, 0, -1))   # its outer lip, down into the paving joints
        m = max(1, round(f.L / 0.45))
        for i in range(m):
            a, b = f.L * i / m, f.L * (i + 1) / m
            for r in (0, 1):
                f.poly("Tile", [(a, G0 + 0.012, -0.225 * r), (b, G0 + 0.012, -0.225 * r), (b, G0 + 0.012, -0.225 * (r + 1)), (a, G0 + 0.012, -0.225 * (r + 1))], edge[(i + r) % 2], 0.2, want=(0, 1, 0))


POOLS = ((13.4, 54.0, 18.0, 112.3), (11.3, 116.0, 20.5, 127.0))


def lounger(x, y, yaw, colour=(236, 234, 228)):
    """A white lounger, its head end toward yaw."""
    o, s = V3(math.cos(yaw), math.sin(yaw)), V3(-math.sin(yaw), math.cos(yaw))
    p = lambda a, b, h: V3(x, y, G0 + h) + o * a + s * b  # noqa: E731
    seat, back = [p(-1.0, -0.33, 0.36), p(-1.0, 0.33, 0.36), p(0.35, 0.33, 0.36), p(0.35, -0.33, 0.36)], [p(0.35, -0.33, 0.36), p(0.35, 0.33, 0.36), p(0.98, 0.33, 0.80), p(0.98, -0.33, 0.80)]
    for q in (seat, back):
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n = n / np.linalg.norm(n) * (1 if n[2] > 0 else -1)
        up = [v + n * 0.08 for v in q]
        G.poly("Fabric", up, colour, 0.5, want=n)
        G.poly("Fabric", q, (170, 168, 160), 0.5, want=-n)
        for a, b, c, d in zip(q, q[1:] + q[:1], up[1:] + up[:1], up):
            G.poly("Fabric", [a, b, c, d], colour, 0.5, want=(a + b) / 2 - sum(q) / 4)
    for a in (-0.85, 0.3):
        for b in (-0.28, 0.28):
            beam(p(a, b, 0.0), p(a, b, 0.36), 0.045, 0.045, (214, 212, 206), alpha=0.5)


def court():
    """The long pool between its palms, cabanas and lawn on the south side, the square pool, the pavilion."""
    x0, x1, y0, y1 = 10.3, 30.4, 42.9, E0
    wet = lambda x, y: any(a - 0.45 < x < c + 0.45 and b - 0.45 < y < d + 0.45 for a, b, c, d in POOLS)  # noqa: E731
    lawn = lambda x, y: 22.6 < x < 27.4 and 50.0 < y < 108.0  # noqa: E731
    brick = ((176, 142, 122), (164, 130, 112), (186, 154, 132), (170, 146, 128))
    S = 0.9
    for a, c in ((0.0, 13.0), (13.0, 18.4), (18.4, x1)):                         # laid in strips so that it meets the pool's edge
        for lo, hi in ((y0, 53.6), (53.6, 112.7), (112.7, 115.6), (115.6, 127.4), (127.4, y1)):
            aa = max(a, x0) if lo < D - 1 else a
            if hi == 112.7 and lo == 53.6 and a == 13.0:
                continue
            if lo == 53.6 and a == 0.0:
                tiles(x0, lo, c, D, G0, S, brick, 0.012, None, "Stone", 0.25, spread=0.07)
                tiles(0.0, D, c, hi, G0, S, brick, 0.012, None, "Stone", 0.25, spread=0.07)
                continue
            keep = lambda x, y: not lawn(x, y) and not (10.85 < x < 20.95 and 115.55 < y < 127.45)  # noqa: E731
            if lo == 115.6:
                for u, v in {0.0: ((0.0, 10.85),), 13.0: (), 18.4: ((20.95, x1),)}[a]:
                    tiles(u, lo, v, hi, G0, S, brick, 0.012, None, "Stone", 0.25, spread=0.07)
                continue
            tiles(aa, lo, c, hi, G0, S, brick, 0.012, keep, "Stone", 0.25, spread=0.07)
    for p in POOLS:
        pool(*p)
    G.poly("Ground", [(22.55, 49.8, G0 - 0.02), (27.45, 49.8, G0 - 0.02), (27.45, 108.2, G0 - 0.02), (22.55, 108.2, G0 - 0.02)], (92, 132, 62), 0.05, want=Z)
    # its edges: walls under the hedges, a planted end toward the beach
    for a, b, c, d in ((x1 - 0.02, DB, x1 + 0.18, y1), (0.0, y1 - 0.02, x1 + 0.18, y1 + 0.18), (-0.18, D, 0.0, y1 + 0.18), (WB, DB, x1, DB + 0.2)):
        box("Stucco", (a, b, -0.1), (c, d, 1.9 if a > 20 else 1.2), WALL, 0.16)
    deck([(WB, DB), (x1, DB), (x1, y0), (WB, y0)], G0, (150, 134, 120), "Stone")
    green = [(48, 78, 32), (60, 92, 38), (76, 108, 46)]
    hedge(28.9, 46.0, 30.3, 127.8, G0, 2.6, 9, 0.40, green)
    for x, y, r in ((29.2, 52, 1.5), (29.3, 66, 1.7), (29.2, 82, 1.5), (29.3, 98, 1.8), (29.0, 114, 1.6)):
        bush((x, y, G0 + 2.6), (1.1, r, 1.5), green, 0.55, "broad", 1.6)
    # bougainvillea and planting along the wing
    for k in range(10):
        y = 47.6 + 5.1 * k
        clump((11.05, y, G0 + 1.4), 0.45, 0.8, 1.1, 90, 0.17, [(196, 60, 120), (212, 84, 138), (74, 108, 48), (88, 122, 54)])
    for y in np.arange(49.0, 102.0, 5.3):
        broadleaf(10.75, y, G0, 1.7, 7)
    # loungers, cabanas
    for k, y in enumerate(np.arange(56.5, 103.0, 3.9)):
        lounger(11.75, y + 0.6, PI / 2 + 0.05 * (k % 3 - 1))
    canvas = (134, 104, 82)
    for y in np.arange(53.0, 105.0, 8.6):
        a, b, c, d, z = 23.4, y, 26.8, y + 4.0, G0 + 2.75
        for x in (a, c):
            for t in (b, d):
                beam((x, t, G0), (x, t, z), 0.09, 0.09, (110, 84, 64), alpha=0.6)
        apex = V3((a + c) / 2, (b + d) / 2, z + 0.85)
        cs = [V3(a, b, z), V3(c, b, z), V3(c, d, z), V3(a, d, z)]
        for p, q in zip(cs, cs[1:] + cs[:1]):
            n = np.cross(q - p, apex - p)
            n /= np.linalg.norm(n)
            G.poly("Fabric", [p, q, apex], canvas, 0.5, want=n if n[2] > 0 else -n)
            G.poly("Fabric", [v - Z * 0.02 for v in (p, q, apex)], canvas, 0.5, want=-Z)
            o = (p + q) / 2 - V3((a + c) / 2, (b + d) / 2, z)
            for s in (1, -1):
                w = o / np.linalg.norm(o) * 0.003 * s
                G.poly("Fabric", [p + w, q + w, q + w - Z * 0.32, p + w - Z * 0.32], tone(canvas, 0.03), 0.5, want=o * s)
        for s in (1, -1):                                                       # its back drape
            G.poly("Fabric", [(c - 0.02 + 0.003 * s, b, G0 + 0.05), (c - 0.02 + 0.003 * s, d, G0 + 0.05), (c - 0.02 + 0.003 * s, d, z), (c - 0.02 + 0.003 * s, b, z)], (196, 178, 154), 0.5, want=(s, 0, 0))
        lounger(24.9, y + 1.2, 0.0)
        lounger(24.9, y + 2.8, 0.0)
        umbrella(21.5, y + 6.0, G0, 1.25, 2.4, (226, 214, 190))
        lathe("Enamel", (20.7, y + 6.3), [(0.16, G0), (0.03, G0 + 0.04), (0.03, G0 + 0.44), (0.25, G0 + 0.45), (0.25, G0 + 0.48), (0.0, G0 + 0.48)], (226, 224, 218), 0.4, 14)
    # the troughs and the little cascade between the pools, the hand rails
    for a, b in ((8.8, 13.2), (18.2, 22.6)):
        box("Stucco", (a, 113.4, G0), (b, 114.3, G0 + 0.5), (214, 208, 196), 0.14)
        hedge(a + 0.1, 113.5, b - 0.1, 114.2, G0 + 0.45, 0.35, 40, 0.24, green, kind="lance")
    box("Stone", (13.4, 113.2, G0), (18.0, 114.6, G0 + 0.42), (168, 150, 134), 0.25)
    box("Enamel", (13.7, 113.4, G0 + 0.42), (17.7, 114.4, G0 + 0.425), (80, 178, 190), 0.05, "Z")
    for x in (13.55, 17.85):
        for y in (54.6, 111.6):
            tube("Enamel", [(x - 0.25, y, G0), (x - 0.25, y, G0 + 0.85), (x + 0.45, y, G0 + 0.75), (x + 0.5, y, G0 - 0.1)], 0.022, STEEL, 0.2, 7)
    # the pavilion: white posts, a low hipped roof of white shingles
    a, b, c, d = 0.9, 111.2, 8.7, 120.0
    z = G0 + 2.7
    for x in (a + 0.3, (a + c) / 2, c - 0.3):
        for y in (b + 0.3, (b + d) / 2, d - 0.3):
            if not (abs(x - (a + c) / 2) < 0.1 and abs(y - (b + d) / 2) < 0.1):
                box("Stucco", (x - 0.12, y - 0.12, G0), (x + 0.12, y + 0.12, z), PANELS, 0.14, "xXyY")
    rbox("Stucco", (a + 1.0, b + 1.0, G0), (c - 2.2, d - 1.0, G0 + 1.05), (226, 220, 206), 0.14, 0.02)
    rbox("Stone", (a + 0.9, b + 0.9, G0 + 1.05), (c - 2.1, d - 0.9, G0 + 1.12), (150, 132, 114), 0.2, 0.012)
    cs = [V3(a - 0.4, b - 0.4, z), V3(c + 0.4, b - 0.4, z), V3(c + 0.4, d + 0.4, z), V3(a - 0.4, d + 0.4, z)]
    apex = V3((a + c) / 2, (b + d) / 2, z + 2.6)
    deck([tuple(p[:2]) for p in cs], z - 0.02, (214, 206, 190), down=True)
    for p, q in zip(cs, cs[1:] + cs[:1]):
        o = (p + q) / 2 - V3(*apex[:2], z)
        m = 13
        for i in range(m):                                                      # shingle courses
            t0, t1 = i / m, (i + 1) / m
            A, B, E_, F_ = p + (apex - p) * t0, q + (apex - q) * t0, q + (apex - q) * t1, p + (apex - p) * t1
            c_ = tone((232, 230, 224), 0.05, 0.01)
            G.poly("Stucco", [A + Z * 0.035, B + Z * 0.035, E_, F_] if i < m - 1 else [A + Z * 0.035, B + Z * 0.035, apex], c_, 0.16, want=o + Z * 3)
            G.poly("Stucco", [A, B, B + Z * 0.035, A + Z * 0.035], c_ * 0.7, 0.2, want=o)
        G.poly("Stucco", [p - Z * 0.18, q - Z * 0.18, q + Z * 0.02, p + Z * 0.02], PANELS, 0.14, want=o)
    hedge(0.1, 105.0, 1.0, 110.4, G0, 1.6, 14, 0.3, green)
    hedge(9.2, 120.4, 10.4, 127.0, G0, 1.1, 20, 0.28, green)
    hedge(21.4, 116.2, 22.6, 127.0, G0, 1.1, 20, 0.28, green)
    for x, y in ((24.6, 117.0), (24.6, 120.4), (24.6, 123.8), (27.0, 118.6), (27.0, 122.0)):
        lounger(x, y, 0.0)


def model():
    was = 0
    for part in (blocks, middle, crown, porch, entrance, steps_, street, island_works, furniture, sides, roofs, back_house, wing, court):
        part()
        now = sum(G.count().values())
        print("PART %-15s %7d" % (part.__name__, now - was))
        was = now
    n = G.count()
    print("TRIANGLES", sum(n.values()), n, "LIGHTS", len(M.lights()))


m_ = M.CAMERAS
VIEWS = standard_views(W, 50.0, 40.0)
VIEWS.update(
    dbg=dict(eye=(14.5, -24.5, 2.6), at=(19.0, -15.0, 0.6), fov=30), dbg2=dict(eye=(30.0, -30.0, 5.0), at=(6.0, -8.0, 2.0), fov=50),
    day=dict(eye=(35.0, -38.6, 2.0), at=(13.2, 0.0, 26.5), fov=64),
    front=dict(eye=(C, -112.0, 22.0), at=(C, 0, 27.5), fov=33),
    street=dict(eye=(2.0, -30.0, 1.75), at=(15.0, -6.0, 7.2), fov=68),
    close=dict(eye=(10.6, -12.6, 2.95), at=(15.6, -4.0, 4.3), fov=66),
    left=dict(eye=(-46.0, -34.0, 30.0), at=(6.0, 16.0, 20.0), fov=52),
    right=dict(eye=(66.0, -20.0, 34.0), at=(20.0, 20.0, 19.0), fov=52),
    back=dict(eye=(36.0, 152.0, 30.0), at=(12.5, 62.0, 13.0), fov=48),
    above=dict(eye=(56.0, -48.0, 78.0), at=(13.0, 30.0, 14.0), fov=52),
    court=dict(eye=(15.7, 131.5, 6.5), at=(15.0, 60.0, 9.0), fov=58),
    pool=dict(eye=(17.6, 46.0, 2.6), at=(12.2, 92.0, 3.6), fov=58),
    crown=dict(eye=(26.0, -22.0, 44.0), at=(C, 3.0, 46.0), fov=42),
    match=m_["B3"], mB0=m_["B0"], mA2=m_["A2"], mA1=m_["A1"], mB1=m_["B1"], mB7=m_["B7"], mB8=m_["B8"], mA3=m_["A3"], mA4=m_["A4"], mA5=m_["A5"], mA6=m_["A6"], mBa=m_["Ba"], mBc=m_["Bc"], mV0=m_["V0"], mV1=m_["V1"], mV2=m_["V2"])

if __name__ == "__main__" and not os.environ.get("NATPROF"):
    run(model, VIEWS, clear=(435538900,))
if os.environ.get("NATPROF"):
    exec(open(os.environ["NATPROF"]).read())
