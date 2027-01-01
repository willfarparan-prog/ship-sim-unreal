"""The Raleigh in Blender: see raleigh.py for sources and sizes.

  Tools/landmarks/bl.sh raleigh [--reuse] [--draft] [--audit] [--render day front street close court night night_street match ...]
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deco_kit  # noqa: E402
import raleigh as M  # noqa: E402
from deco_kit import *  # noqa: E402,F401,F403
from deco_kit import G, Facet, L, PI, Path, Z  # noqa: E402

W, D, R, YB, BO, XP, XS, PE, PP, XW, YU = M.W, M.D, M.R, M.YB, M.BO, M.XP, M.XS, M.PE, M.PP, M.XW, M.YU
WALL, PANELS, KEY, DARK, NAVY, RED, WHITE, BLACK = M.WALL, M.PANELS, M.KEY, M.DARK, M.NAVY, M.RED, M.WHITE, M.BLACK
HEADS, GH, GB, FL, TY, ZM, ZD, ZB, ZS, ZP, GHEAD = M.HEADS, M.GH, M.GB, M.FL, M.TY, M.ZM, M.ZD, M.ZB, M.ZS, M.ZP, M.GHEAD
ROOF = 26.45                            # est: the main roof's deck
GTOP = 6.25                             # est: the low ground floor's top behind
begin(M, seed=1775, wall=WALL, trim=PANELS, frame=M.FRAME, glass=(88, 106, 118), lit=0.24, roof=(198, 194, 184), drips=(ZM, ZB, 23.7, 20.6, 8.0))
RNG = deco_kit.RNG
_near = deco.neighbours                 # (the map has no heights for the Richmond and the South Seas next door)
deco.neighbours = lambda mod, reach=110.0: [(i, p, {263592317: 19.5, 263592318: 23.0, 381126195: 11.0, 917311823: 48.0, 263592315: 11.0}.get(i, h)) for i, p, h in _near(mod, reach)]
_cam = deco_kit.camera


def camera(shiftx=0.0, **k):
    """deco_kit's, with a sideways shifted lens (the elevated hotel picture has one)."""
    _cam(**k)
    deco_kit.scene.camera.data.shift_x = shiftx


deco_kit.camera = camera
V3 = lambda x, y, z=0.0: np.array([x, y, z], float)  # noqa: E731
smooth = lambda t: (lambda s: s * s * (3 - 2 * s))(min(1.0, max(0.0, t)))  # noqa: E731

FR = Facet((0, 0), (W, 0))              # the front: u = x
NO = Facet((0, D), (0, YB))             # 18th Street's side: u = D - y
SO = Facet((W, -PE), (W, YU))           # the Richmond's side: u = y + PE
BK = Facet((XW, D), (0, D))             # the wing's back: u = XW - x
WS = Facet((XW, YU), (XW, D))           # the wing's south side: u = y - YU
BB = Facet((W, YU), (XW, YU))           # the front block's back: u = W - x
BP = Path.plan([(-BO, YB), (-BO, BO, R), (XP[0], BO)], closed=False)          # the rounded corner
S0, ARC = YB - BO - R, R * PI / 2
sy = lambda y: YB - y  # noqa: E731
sx = lambda x: S0 + ARC + x - (R - BO)  # noqa: E731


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


def win(f, u0, u1, zh, d0=0.0, units=2, depth=0.12, colour=WALL, gh=None, lit=None):
    """The hotel's window: white one-over-one sashes side by side in a plain opening with a slim sill."""
    z0 = zh - (gh or GH)
    rev(f, u0, u1, z0, zh, d0, d0 - depth, colour)
    w = (u1 - u0) / units
    a = room(lit, RNG.choices(("curtain", "dark", "blind"), (58, 38, 4))[0])
    for k in range(units):
        hung(f, u0 + w * k, u0 + w * (k + 1), z0, zh, units=1, grid=(1, 1), d=d0 - depth, alpha=a if RNG.random() < 0.8 else room(lit))
    f.box("Enamel", u0 + w - 0.045, u0 + w + 0.045, z0, zh, d0 - depth, d0 - depth + 0.075, M.FRAME, 0.42, "olr") if units == 2 else None
    f.box("Stucco", u0 - 0.04, u1 + 0.04, z0 - 0.06, z0 + 0.004, d0 - 0.03, d0 + 0.045, dirty(colour, 0.10), 0.14, "olrTB")
    return u0, u1, z0, zh


def hole(u0, u1, zh, gh=None):
    return u0, u1, zh - (gh or GH), zh


def tall(f, u0, u1, z0, zh, d0=0.0, lit=None):
    """The ground floor's tall window: three lights over two narrow ones and a wide one."""
    d = d0 - 0.12
    rev(f, u0, u1, z0, zh, d0, d, WALL)
    c, w = M.FRAME, u1 - u0
    frame_(f, u0, u1, z0, zh, d, 0.07, 0.07, c)
    a, b, zt, zm = u0 + w * 0.27, u1 - w * 0.27, zh - 0.72, zh - 1.62
    dark = room(lit, "dark")
    for p, q in ((u0 + 0.07, a), (a, b), (b, u1 - 0.07)):
        pane(f, p, q, zt, zh - 0.07, d + 0.01, dark)
        if p == a:
            pane(f, p, q, z0 + 0.07, zt, d + 0.01, dark)
        else:
            pane(f, p, q, zm, zt, d + 0.01, dark)
            pane(f, p, q, z0 + 0.07, zm, d + 0.01, dark)
            f.box("Enamel", p, q, zm - 0.035, zm + 0.035, d, d + 0.05, c, 0.42, "oTB")
    for u in (a, b):
        f.box("Enamel", u - 0.035, u + 0.035, z0 + 0.07, zh - 0.07, d, d + 0.06, c, 0.42, "olr")
    f.box("Enamel", u0 + 0.07, u1 - 0.07, zt - 0.04, zt + 0.04, d, d + 0.065, c, 0.42, "oTB")
    f.box("Stucco", u0 - 0.05, u1 + 0.05, z0 - 0.07, z0 + 0.004, d0 - 0.03, d0 + 0.05, dirty(WALL, 0.12), 0.14, "olrTB")
    return u0, u1, z0, zh


def stonework(f, u0, u1, z0, z1, d, colour=KEY, size=(1.15, 0.62), gap=0.007, grow=True):
    """Sawn keystone in courses, each block its own shade."""
    n = max(1, round((z1 - z0) / size[1]))
    for j in range(n):
        a, b = z0 + (z1 - z0) * j / n, z0 + (z1 - z0) * (j + 1) / n
        m = max(1, round((u1 - u0) / size[0]))
        for i in range(m):
            p, q = u0 + (u1 - u0) * i / m, u0 + (u1 - u0) * (i + 1) / m
            f.quad("Stone", p + gap, q - gap, a + gap, b - gap, d, tone(colour, 0.06, 0.02), 0.2)
    f.quad("Stone", u0, u1, z0, z1, d - 0.006, L(colour) * 0.55, 0.3)


def soffit(x0, y0, x1, y1, z, c=WHITE, k=0.42):
    """An underside (no light comes up from the ground in the game: cloth glows a little by day, stucco goes black)."""
    G.poly("Fabric", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], L(c) * k, 0.5, want=-Z)


def stroke(f, pts, w, d0, d1, colour, kind="Enamel", tube_c=None):
    """A flat bar w wide along the points (u, z), standing from d0 to d1."""
    P = [np.array(p, float) for p in pts]
    n = len(P)
    off = []
    for i in range(n):
        t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        off.append(np.array([-t[1], t[0]]) * w / 2)
    for i in range(n - 1):
        a, b, c, d = P[i] - off[i], P[i + 1] - off[i + 1], P[i + 1] + off[i + 1], P[i] + off[i]
        f.poly(kind, [(*a, d1), (*b, d1), (*c, d1), (*d, d1)], colour, 0.45)
        for p, q, s in ((a, b, -1), (d, c, 1)):
            o = (off[i] + off[i + 1]) * s
            f.poly(kind, [(*p, d0), (*q, d0), (*q, d1), (*p, d1)], colour, 0.45, want=(o[0], o[1], 0))
    for i, s in ((0, -1), (n - 1, 1)):
        t = (P[1] - P[0]) if i == 0 else (P[-1] - P[-2])
        f.poly(kind, [(*(P[i] - off[i]), d0), (*(P[i] + off[i]), d0), (*(P[i] + off[i]), d1), (*(P[i] - off[i]), d1)], colour, 0.45, want=(t[0] * s, t[1] * s, 0))
    if tube_c:
        neon([f.at(*p, d1 + 0.022) for p in pts], tube_c, 0.028)


def cloth(pts_of, n, m, colours, alpha=0.5):
    """A hanging sheet: pts_of(i/n, j/m) -> point; n strips in turn in the colours, seen from both sides."""
    for i in range(n):
        c = L(colours[i % len(colours)])
        for j in range(m):
            q = [pts_of(*t) for t in ((i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m))]
            nn = np.cross(q[1] - q[0], q[3] - q[0])
            nn = nn / max(np.linalg.norm(nn), 1e-9)
            G.poly("Fabric", q, c, alpha, want=nn)
            G.poly("Fabric", [p - nn * 0.003 for p in q], c, alpha, want=-nn)


def parasol(x, y, z, r=1.25, h=2.45, rings=True, sides=8):
    """The hotel's black and white umbrella: rings (the terrace) or wedges (the pool), a scalloped edge, a fringe."""
    zr, zt = z + h - 0.38, z + h + 0.16
    m = 6
    for k in range(sides):
        a0, a1 = 2 * PI * k / sides, 2 * PI * (k + 1) / sides
        at = lambda t, q: V3(x + r * q * math.cos(t), y + r * q * math.sin(t), zt + (zr - zt) * q ** 1.25)  # noqa: E731
        o = V3(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2))
        for i in range(m):
            q0, q1 = i / m, (i + 1) / m
            c = (WHITE, BLACK)[(i + 1) % 2] if rings else (WHITE, BLACK)[k % 2]
            q = [at(a0, q0), at(a0, q1), at(a1, q1), at(a1, q0)] if i else [at(a0, 0), at(a0, q1), at(a1, q1)]
            G.poly("Fabric", q, c, 0.5, want=Z + o * 0.3)
            G.poly("Fabric", [p - Z * 0.005 for p in q], c, 0.5, want=-Z)
        e0, e1 = at(a0, 1.0), at(a1, 1.0)
        c = WHITE if rings else (WHITE, BLACK)[k % 2]
        low = [e1 + (e0 - e1) * t - Z * (0.09 + 0.07 * math.sin(PI * ((t * 3) % 1.0 if t < 1 else 0))) for t in np.linspace(0, 1, 13)]
        for s in (1, -1):
            G.poly("Fabric", [e0 + o * 0.002 * s, e1 + o * 0.002 * s] + [p + o * 0.002 * s for p in low], c, 0.5, want=o * s)
        tube("Enamel", [at(a0, 0.02) - Z * 0.02, at(a0, 0.5) - Z * 0.02, at(a0, 0.98) - Z * 0.02], 0.008, (224, 222, 214), 0.45, 4, caps=False)
    lathe("Enamel", (x, y), [(0.022, z), (0.022, zt), (0.04, zt + 0.03), (0.0, zt + 0.10)], (232, 230, 224), 0.4, 10)
    lathe("Enamel", (x, y), [(0.27, z), (0.27, z + 0.06), (0.05, z + 0.10), (0.04, z + 0.30), (0.0, z + 0.30)], (226, 224, 218), 0.6, 18)


# --- The rounded corner ---------------------------------------------------------------------------------------------------
DB_ = 0.15


def bay():
    """Ribbon windows round the corner, a solid panel, a pair of sashes, storey over storey; the open terrace on top."""
    a, b = sy(M.BAND[0]), sx(M.BAND[1])
    flat = (sx(M.BAYW[0]), sx(M.BAYW[1]))
    G0_, G1_ = 2.35, M.GHEAD
    holes = [hole(a, b, h, GB) for h in HEADS[:5]] + [hole(*flat, h, GB) for h in HEADS] + [(a, sx(4.39), *M.OPEN), (a, b, G0_, G1_), (*flat, G0_, G1_)]
    wall(BP, 0, BP.length, 0, ZB, holes, WALL, step=(0.55, 0.7), foot=True)
    # the ribbons: three sashes on the side, seven round the curve, the panel
    cuts = [a + (S0 - a) * i / 3 for i in range(3)] + [S0 + ARC * i / 7 for i in range(8)]
    for h in list(HEADS[:5]) + [G1_]:
        z0, tall_ = (h - GB, False) if h != G1_ else (G0_, True)
        reveal(BP, (a, b, z0, h), DB_, WALL)
        for p, q in zip(cuts[:-1], cuts[1:]):
            f = Facet(BP.P(p, 0, -DB_), BP.P(q, 0, -DB_))
            if tall_:
                fixed(f, 0, f.L, z0, h, 1, 3, room(None, "dark"), bar=0.05)
            else:
                hung(f, 0, f.L, z0, h, 1, (1, 1), room(None, RNG.choices(("curtain", "dark"), (60, 40))[0]))
        for q in cuts[1:]:                                                       # the posts between them
            o = BP.N(min(q, b - 1e-3))
            c = BP.P(q, 0, -DB_ + 0.03)
            t = np.array([-o[1], o[0], 0])
            box_ = [c - t * 0.045 - o * 0.05, c + t * 0.045 - o * 0.05, c + t * 0.045 + o * 0.05, c - t * 0.045 + o * 0.05]
            for i, want in ((1, t), (2, o), (3, -t)):
                u, v = box_[i], box_[(i + 1) % 4]
                G.poly("Enamel", [u + Z * z0, v + Z * z0, v + Z * h, u + Z * h], M.FRAME, 0.42, want=want)
        f = Facet(BP.P(cuts[-1], 0, -0.09), BP.P(b, 0, -0.09))
        zm = (z0 + h) / 2
        fw(f, 0.04, f.L, z0, h, colour=WALL)
        f.box("Stucco", 0.04, f.L, zm - 0.03, zm + 0.03, 0, 0.03, dirty(WALL, 0.15), 0.14, "oTB")
        sill(BP, a, b, z0, 0.045, 0.06, 0.05, WALL, 0.04)
        g = Facet((BP.P(flat[0], 0)[0] - M.BAYW[0], BO), (20.0, BO))
        if tall_:
            rev(g, *M.BAYW, z0, h, 0, -DB_, WALL)
            fixed(g, *M.BAYW, z0, h, 2, 3, room(None, "dark"), d=-DB_, bar=0.05)
            sill(BP, *flat, z0, 0.045, 0.06, 0.05, WALL, 0.04)
    g = Facet((0, BO), (20.0, BO))
    for h in HEADS:
        win(g, *M.BAYW, h, 0.0, 2, DB_, WALL, GB)
    G.poly("Stucco", [(-BO, YB, 0), (0, YB, 0), (0, YB, ZB), (-BO, YB, ZB)], WALL, 0.12, want=(0, 1, 0))
    # the top storey: an open terrace behind the curved wall, beams across it, three bars round its opening
    z0, z1 = M.OPEN
    th = 0.24
    zf = 23.05
    strip(BP, a - 0.2, sx(4.45), zf, z0, -th, "Stucco", dirty(WALL, 0.10), 0.14, out=False)
    strip(BP, a - 0.2, sx(4.45), z1, ZB - 0.3, -th, "Stucco", dirty(WALL, 0.05), 0.14, out=False)
    flat_s(BP, a, sx(4.39), -th, 0, z0, "Stucco", dirty(WALL, 0.15), 0.16)
    flat_s(BP, a, sx(4.39), -th, 0, z1, "Fabric", L(WALL) * 0.5, 0.5, down=True)
    end_s(BP, a, z0, z1, -th, 0, "Stucco", WALL, left=False)
    end_s(BP, sx(4.39), z0, z1, -th, 0, "Stucco", WALL, left=True)
    for dz in (0.16, 0.30, 0.44):
        tube("Enamel", [BP.P(s, z0 + dz, -0.07) for s in np.linspace(a, sx(4.39), 26)], 0.021, M.FRAME, 0.35, 6)
    for s in np.linspace(a + 0.6, sx(4.39) - 0.5, 6):
        tube("Enamel", [BP.P(s, z0, -0.07), BP.P(s, z0 + 0.44, -0.07)], 0.018, M.FRAME, 0.35, 6)
    E, B_ = Facet((4.50, 6.0), (4.50, 0.3)), Facet((0.1, 6.0), (4.50, 6.0))      # the rooms' walls round it
    E = Facet((4.50, 0.3), (4.50, 6.0)) if E.n[0] > 0 else E
    fw(E, 0, E.L, zf, ROOF + 0.35, [(1.2, 2.1, zf, zf + 2.1)], WALL)
    rev(E, 1.2, 2.1, zf, zf + 2.1, 0, -0.1, WALL)
    glass_doors(E, 1.2, 2.1, zf, zf + 2.1, 1, 0, M.FRAME, d=-0.1)
    fw(B_, 0, B_.L, zf, ROOF + 0.35, [(1.4, 3.3, zf + 0.5, zf + 2.3)], WALL)
    win(B_, 1.4, 3.3, zf + 2.3, 0, 2, 0.1, gh=1.8)
    deck([tuple(p[:2]) for p in (BP.P(s, 0, -th) for s in np.linspace(a - 0.25, sx(4.45), 26))] + [(4.52, 0.10), (4.52, 6.02), (0.1, 6.02)], zf, (196, 178, 160))
    for k in range(6):                                                           # the beams fan out from the inner corner
        t = S0 * 0.2 + (sx(4.2) - S0 * 0.2) * k / 5
        p = BP.P(t, 26.30, -th + 0.02)
        q = V3(4.46, 5.96, 26.30) + V3(-0.35 * (5 - k) / 5 * 4, -0.35 * k / 5 * 4)
        beam(p, q, 0.13, 0.24, WALL, "Stucco", 0.14)
    for x, y, k in ((1.1, 3.1, 0.9), (2.6, 1.6, 1.0), (0.7, 5.2, 0.8)):
        pot(x, y, zf, 0.24 * k, 0.5 * k, (196, 108, 78), "ball")
    # its roof behind
    flat_s(BP, 0, BP.length, -th, 0, ZB, "Stucco", dirty(WALL, 0.22), 0.2)
    strip(BP, sx(4.45), BP.length, ROOF, ZB, -th, "Stucco", dirty(WALL, 0.2), 0.2, out=False)
    strip(BP, 0, sx(4.45), ZB - 0.3, ZB, -th, "Stucco", dirty(WALL, 0.15), 0.2, out=False)
    deck([(4.5, 0.25), (XP[0], 0.25), (XP[0], 7.3), (4.9, 7.3), (4.9, 28.3), (XW - 0.1, 28.3), (XW - 0.1, D - 0.1), (0.1, D - 0.1), (0.1, 6.0), (4.5, 6.0)], ROOF)


# --- The pylon --------------------------------------------------------------------------------------------------------------
def pylon():
    """Two strips of pale stone with a deep slot between them: three narrow windows a storey, two slim fins."""
    x0, x1, x2, x3 = XP
    d = PP
    zs = [M.HP + 0.05 + M.JOINT * k for k in range(-20, 3)]
    zs = [0.0] + [z for z in zs if z > 0.5]
    zs = [z for z in zs if z < M.ZLINE - 0.1] + [M.ZLINE]
    e = 0.006
    for a, b in ((x0, x1), (x2, x3)):
        for p, q in zip(zs[:-1], zs[1:]):
            n = max(1, round((q - p) / 0.8))
            for i in range(n):
                za, zb = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
                FR.poly("Stucco", [(a, za + (e if i == 0 else 0), d), (b, za + (e if i == 0 else 0), d), (b, zb - (e if i == n - 1 else 0), d), (a, zb - (e if i == n - 1 else 0), d)],
                        [weather(tone(PANELS, 0.012, 0.004), u, z, True) for u, z in ((a, za), (b, za), (b, zb), (a, zb))], 0.10)
        FR.quad("Stucco", a, b, 0, M.ZLINE, d - 0.008, L(PANELS) * 0.45, 0.3)
    for p, q in zip(zs[:-1], zs[1:]):                                            # the stone above the slot, in three
        if p < M.HP - 0.2:
            continue
        for i in range(3):
            a, b = x1 + (x2 - x1) * i / 3, x1 + (x2 - x1) * (i + 1) / 3
            FR.quad("Stucco", a + e, b - e, max(p, M.HP) + e, q - e, d, tone(PANELS, 0.015, 0.004), 0.10)
    FR.quad("Stucco", x1, x2, M.HP, M.ZLINE, d - 0.008, L(PANELS) * 0.45, 0.3)
    FR.box("Stucco", x0 - 0.02, x3 + 0.02, M.ZLINE, ZP, d - 0.1, d + 0.035, PANELS, 0.12, "olrTB")
    # the slot
    r = -M.RECESS
    wins = ((x1 + 0.03, M.FINS[0][0] - 0.01), (M.FINS[0][1] + 0.01, M.FINS[1][0] - 0.01), (M.FINS[1][1] + 0.01, x2 - 0.03))
    rows = [(h, GH) for h in HEADS[:5]] + [(M.HP - 0.02, 2.33)]
    fw(FR, x1, x2, 0, M.HP, [hole(a, b, h, g) for a, b in wins for h, g in rows] + [(a, b, 2.9, M.GHEAD) for a, b in wins], PANELS, d=r)
    for h, g in rows:
        for a, b in wins:
            win(FR, a, b, h, r, 1, 0.10, PANELS, g)
    for a, b in wins:
        win(FR, a, b, M.GHEAD, r, 1, 0.10, PANELS, M.GHEAD - 2.9)
    for u, s in ((x1, 1), (x2, -1)):
        FR.poly("Stucco", [(u, 0, r), (u, 0, d), (u, M.HP, d), (u, M.HP, r)], PANELS, 0.12, want=(s, 0, 0))
    G.poly("Fabric", [(x1, -d, M.HP), (x2, -d, M.HP), (x2, -r, M.HP), (x1, -r, M.HP)], L(PANELS) * 0.5, 0.5, want=-Z)
    for a, b in M.FINS:                                                          # the fins: rounded noses
        m, w = (a + b) / 2, (b - a) / 2
        prof = [(-w, r), (-w, -0.10)] + [(w * math.cos(t), -0.10 + w * 0.8 * math.sin(t)) for t in np.linspace(PI, 0, 9)[1:-1]] + [(w, -0.10), (w, r)]
        for (p0, d0), (p1, d1) in zip(prof[:-1], prof[1:]):
            for za, zb in zip(np.linspace(6.6, M.HP, 9)[:-1], np.linspace(6.6, M.HP, 9)[1:]):
                n0, n1 = ((0 if abs(p) < 1e-9 else p / w, max(0.0, dd + 0.10) / (w * 0.8)) for p, dd in ((p0, d0), (p1, d1)))
                FR.poly("Stucco", [(m + p0, za, d0), (m + p1, za, d1), (m + p1, zb, d1), (m + p0, zb, d0)], PANELS, 0.10, normals=[(n0[0], 0, n0[1] + 1e-3), (n1[0], 0, n1[1] + 1e-3), (n1[0], 0, n1[1] + 1e-3), (n0[0], 0, n0[1] + 1e-3)],
                        want=(p0 + p1, 0, d0 + d1 - 2 * r if abs(p0 - p1) > 1e-6 else 0))
    # its sides and top, back to the tower
    yt = M.TOWER["y"][0]
    for x, s, y1, lo in ((x0, -1, BO, 0.0), (x3, 1, 0.0, 0.0)):
        G.poly("Stucco", [(x, -d, lo), (x, y1, lo), (x, y1, ZP), (x, -d, ZP)], PANELS, 0.12, want=(s, 0, 0))
        G.poly("Stucco", [(x, y1, ROOF - 0.1), (x, yt, ROOF - 0.1), (x, yt, ZP), (x, y1, ZP)], WALL, 0.14, want=(s, 0, 0))
    deck([(x0, -d), (x3, -d), (x3, yt), (x0, yt)], ZP - 0.002, PANELS)


# --- The main front ----------------------------------------------------------------------------------------------------------------
def relief(f, uc, z0, z1, w=0.40):
    """A carved strip: leaves one over another, as a stalk."""
    def height(x, y):
        v = (y * (z1 - z0) / 0.30) % 1.0
        u = np.abs(x - 0.5) * 2
        leaf = np.clip(1 - np.abs(u - 0.15 - 0.75 * v) / 0.28, 0, 1) * np.clip(1.15 - u, 0, 1)
        stem = np.clip(1 - u / 0.14, 0, 1)
        return 0.012 + 0.020 * np.maximum(leaf, stem) + 0.004 * np.sin(y * 260)
    f.box("Stucco", uc - w / 2 - 0.03, uc + w / 2 + 0.03, z0, z1, -0.02, 0.012, dirty(WALL, 0.08), 0.14, "olrTB")
    f.relief("Stucco", uc - w / 2, uc + w / 2, z0 + 0.03, z1 - 0.02, height, 12, 84, WALL, 0.012, 0.16)


def front():
    """Three columns of windows with carved strips over them; the right-hand section stands proud, lower, a loggia at its top."""
    s = M.SUR
    hs = [hole(*c, h) for c in M.COLS for h in HEADS]
    fw(FR, XP[3], XS, 0, ZM, hs + [(*s["hole"], FL, s["head"])], WALL, step=(0.7, 0.75))
    for c in M.COLS:
        for h in HEADS:
            win(FR, *c, h)
        relief(FR, sum(c) / 2 + 0.05, HEADS[5] + 0.04, ZM)
    rim(FR, XP[3], XS, ROOF, ZM, 0, 0.28)
    lo, hi = M.LOGGIA
    hs = [hole(*M.COL_D, h) for h in HEADS[:5]]
    fw(FR, XS, W, 0, ZD, hs + [(*M.COL_D, lo, hi), (*M.COL_D, 2.9, M.GHEAD)], WALL, d=PE, step=(0.7, 0.75))
    for h in HEADS[:5]:
        win(FR, *M.COL_D, h, PE)
    win(FR, *M.COL_D, M.GHEAD, PE, gh=M.GHEAD - 2.9)
    FR.poly("Stucco", [(XS, 0, 0), (XS, 0, PE), (XS, ZD, PE), (XS, ZD, 0)], WALL, 0.12, want=(-1, 0, 0))
    G.poly("Stucco", [(XS, 0, ROOF), (XS, 0.28, ROOF), (XS, 0.28, ZM), (XS, 0, ZM)], WALL, 0.12, want=(1, 0, 0))
    rim(FR, XS, W, ROOF, ZD, PE, 0.28)
    # the loggia: an open room with a rail
    a, b = M.COL_D
    rev(FR, a, b, lo, hi, PE, PE - 0.26, WALL)
    yb = 1.5
    for x, t in ((a - 0.5, 1), (b + 0.5, -1)):
        G.poly("Stucco", [(x, 0.26 - PE, lo - 0.5), (x, yb, lo - 0.5), (x, yb, hi + 0.3), (x, 0.26 - PE, hi + 0.3)], dirty(WALL, 0.06), 0.14, want=(t, 0, 0))
    K = Facet((a - 0.5, yb), (b + 0.5, yb))
    K.quad("Stucco", 0, 1.3, lo - 0.5, hi + 0.3, 0, WALL)
    glass_doors(K, 1.3, 2.5, lo - 0.5, hi + 0.3, 1, 0.4, M.FRAME, d=0)
    K.quad("Stucco", 2.5, K.L, lo - 0.5, hi + 0.3, 0, WALL)
    deck(rect(a - 0.5, 0.26 - PE, b + 0.5, yb), lo - 0.5, (196, 178, 160))
    soffit(a - 0.5, 0.26 - PE, b + 0.5, yb, hi + 0.3, WALL)
    J = Facet((b + 0.5, 0.26 - PE), (a - 0.5, 0.26 - PE))                        # the front wall's inside
    for q in ((0, 0.5, lo - 0.5, hi + 0.3), (J.L - 0.5, J.L, lo - 0.5, hi + 0.3), (0.5, J.L - 0.5, lo - 0.5, lo), (0.5, J.L - 0.5, hi, hi + 0.3)):
        J.quad("Stucco", *q, 0, WALL)
    for dz in (0.14, 0.28, 0.42):
        FR.tube("Enamel", [(a, lo + dz, PE - 0.10), (b, lo + dz, PE - 0.10)], 0.020, M.FRAME, 0.35, 6)
    FR.tube("Enamel", [((a + b) / 2, lo, PE - 0.10), ((a + b) / 2, lo + 0.42, PE - 0.10)], 0.018, M.FRAME, 0.35, 6)


# --- The crown --------------------------------------------------------------------------------------------------------------------------
def house(x0, y0, x1, y1, z0, z1, wins=(), rim_=0.35, sides="fblr", colour=WALL):
    """A roof house: walls with windows [(side, u0, u1, head, height)], a parapet, a deck. sides: f b l r."""
    F = dict(f=Facet((x0, y0), (x1, y0)), r=Facet((x1, y0), (x1, y1)), b=Facet((x1, y1), (x0, y1)), l=Facet((x0, y1), (x0, y0)))
    for k in sides:
        f = F[k]
        ws = [w for w in wins if w[0] == k]
        fw(f, 0, f.L, z0, z1, [hole(w[1], w[2], w[3], w[4]) for w in ws], colour, step=(1.0, 0.9))
        for _, a, b, h, g in ws:
            win(f, a, b, h, 0, 2 if b - a > 1.1 else 1, 0.1, colour, g)
        rim(f, 0, f.L, z1 - rim_, z1, 0, 0.2, colour)
    deck(rect(x0 + 0.1, y0 + 0.1, x1 - 0.1, y1 - 0.1), z1 - rim_)


def crown():
    """The penthouse in three steps, the tower with the R, the long raised middle of the wing."""
    (a0, a1, az, ab), (b0, b1, bz, bb), (c0, c1, cz, cb) = M.PH
    y = M.YH
    F = Facet((0, y), (W, y))
    seventh = [hole(*c, 29.05, 1.7) for c in M.COLS]
    fw(F, a0, a1, ROOF, az, [(*w, *M.PHZ) for w in M.PHW] + seventh[:2], WALL, step=(0.9, 0.9))
    for w in M.PHW:
        win(F, *w, M.PHZ[1], 0, 2, 0.12, gh=M.PHZ[1] - M.PHZ[0])
    for c in M.COLS[:2]:
        win(F, *c, 29.05, 0, 2, 0.12, gh=1.7)
    c = M.COLS[2]
    fw(F, a1, b1, ROOF, bz, [(max(c[0], a1), c[1], 27.35, 29.05)], WALL, step=(0.9, 0.9))
    win(F, max(c[0], a1), c[1], 29.05, 0, 2, 0.12, gh=1.7)
    fw(F, b1, c1, ROOF, cz, colour=WALL, step=(0.9, 0.9))
    F.box("Enamel", 17.05, 17.22, 33.55, 33.75, 0, 0.14, (70, 68, 66), 0.5)     # a lamp
    for x, yb, za, zb, xl in ((a1, ab, bz - 0.35, az, a0), (b1, bb, cz - 0.35, bz, b0), (c1, cb, ROOF, cz, c0)):
        r = Facet((x, y), (x, yb))
        k = Facet((x, yb), (xl, yb))
        for f in (r, k):
            fw(f, 0, f.L, za - (4.0 if f is k and za > ROOF else 0) * 0, zb, colour=WALL, step=(1.2, 1.0))
            rim(f, 0, f.L, zb - 0.35, zb, 0, 0.22)
        lo = {a1: a0, b1: a1, c1: b1}[x]
        rim(F, lo, x, zb - 0.35, zb, 0, 0.22)
    deck(rect(a0 + 0.1, y + 0.1, a1 - 0.1, ab - 0.1), az - 0.35)
    deck([(a1, y + 0.1), (b1 - 0.1, y + 0.1), (b1 - 0.1, bb - 0.1), (a0, bb - 0.1), (a0, ab), (a1, ab)], bz - 0.35, (176, 152, 134))
    deck([(b1, y + 0.1), (c1 - 0.1, y + 0.1), (c1 - 0.1, cb - 0.1), (a0, cb - 0.1), (a0, bb), (b1, bb)], cz - 0.35)
    G.poly("Stucco", [(a0, 3.3, ROOF), (a0, 7.2, ROOF), (a0, 7.2, az), (a0, 3.3, az)], WALL, 0.12, want=(-1, 0, 0))
    G.poly("Stucco", [(a0, 12.1, ROOF), (a0, ab, ROOF), (a0, ab, az), (a0, 12.1, az)], WALL, 0.12, want=(-1, 0, 0))
    rail = [(a1 + 0.3, y + 0.35), (b1 - 0.2, y + 0.35), (b1 - 0.2, bb - 0.2)]
    for x, yy, r in ((21.0, 4.0, 0.3), (22.9, 4.1, 0.34), (22.8, 13.9, 0.3)):   # the roof terrace's planting
        bush((x, yy, bz - 0.05), (r, r, r * 1.1), size=0.24)
    for x, yy in ((21.6, 7.5), (22.0, 11.0)):
        lounger(x, yy, 0.3, bz - 0.35)
    # the wing's raised middle
    n = M.NBOX
    (x0, x1), (y0, y1), zt = n["x"], n["y"], n["top"]
    side = [("l", u, u + 1.85, 29.2, 1.7) for u in (1.2, 4.6, 8.0, 11.4, 14.8, 18.0)] + [("l", u, u + 1.85, 32.2, 1.7) for u in (1.2, 4.6, 8.0, 11.4, 14.8, 18.0)]
    side += [("r", u, u + 1.85, h, 1.7) for u in (9.6, 13.0, 16.6) for h in (29.2, 32.2)] + [("b", 1.0, 2.85, 29.2, 1.7), ("b", 4.2, 6.05, 29.2, 1.7), ("b", 2.6, 4.45, 32.2, 1.7), ("f", 0.45, 2.05, 30.4, 1.75)]
    house(x0, y0, x1, y1, ROOF, zt, side)
    FF = Facet((x0, y0), (x1, y0))
    FF.box("Stucco", 0.5, 2.2, 31.2, 31.32, 0, 0.22, WALL, 0.14, "olrTB")
    # the tower
    t = M.TOWER
    (x0, x1), (y0, y1), cap, zs = t["x"], t["y"], t["cap"], t["slab"]
    for f in (Facet((x0, y0), (x1, y0)), Facet((x1, y0), (x1, y1)), Facet((x1, y1), (x0, y1)), Facet((x0, y1), (x0, y0))):
        fw(f, 0, f.L, ROOF, cap - 0.14, colour=WALL, step=(0.9, 0.9))
    T = Facet((0, y0), (W, y0))
    pa, pb = t["panel"]
    for a, b in ((x0, pa), (pb, x1)):                                            # the two shoulders' caps
        box("Stucco", (a - (0.12 if a == x0 else 0), y0 - 0.20, cap - 0.16), (b + (0.12 if b == x1 else 0), y1, cap), WALL, 0.14, "xXyYZ")
        soffit(a - (0.12 if a == x0 else 0), y0 - 0.20, b + (0.12 if b == x1 else 0), y0, cap - 0.16, WALL, 0.5)
    for s_, x in ((-1, x0), (1, x1)):
        for za in (cap - 0.16,):
            a, b = sorted((x, x + 0.12 * s_))
            soffit(a, y0, b, y1, za, WALL, 0.5)
    house(x0 + 0.25, y0 + 0.28, x1 - 0.25, y1 - 0.2, cap - 0.01, zs, rim_=0.2)
    hx0, hx1, hz = t["head"]
    house(hx0 + 0.02, y0 + 0.16, hx1, y0 + 2.4, cap - 0.01, hz, rim_=0.15)
    T.box("Stucco", pa, pb, ZP - 0.1, zs + 0.02, -0.35, 0.13, PANELS, 0.10, "olrT")
    for a, b in ((x0 + 0.20, pa - 0.10), (pb + 0.12, x1 - 0.14)):               # a shallow panel in each shoulder
        for u in (a, b):
            T.box("Stucco", u - 0.02, u + 0.02, ZP, cap - 0.2, 0, 0.018, WALL, 0.12, "olr")
    # the R: thin flat strokes, a tube down their middle
    r = M.RLET
    (u0, u1), (z0, z1), ub, zj = r["x"], r["z"], r["bowl"], r["join"]
    w = 0.10
    ua, zc, hh = u0 + w / 2, (z1 + zj) / 2, (z1 - zj) / 2 - w / 2
    bowl = [(ua, z1 - w / 2), (ua + 0.25, z1 - w / 2)] + [(ua + 0.25 + (ub - w / 2 - ua - 0.25) * math.sin(q), zc + hh * math.cos(q)) for q in np.linspace(0.12, PI - 0.12, 15)] + [(ua + 0.25, zj + w / 2), (ua, zj + w / 2)]
    leg = [(ua + 0.02, zj + w / 2), (ua + 0.22, zj - 0.05), (ua + 0.46, zj - 0.50), (ua + 0.72, zj - 1.12), (ua + 0.93, zj - 1.72), (u1 - w / 2, z0)]
    for pts in ([(ua, z0), (ua, z1)], bowl, leg):
        stroke(T, pts, w, 0.13, 0.20, RED, tube_c=(255, 44, 26))


# --- Plants and loungers ---------------------------------------------------------------------------------------------------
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


def royal(x, y, h, lean, fr, z=0.0, n=22):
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


def lounger(x, y, yaw, z=0.03, colour=(238, 237, 232)):
    """A white lounger, its head end toward yaw."""
    o, s = V3(math.cos(yaw), math.sin(yaw)), V3(-math.sin(yaw), math.cos(yaw))
    p = lambda a, b, h: V3(x, y, z + h) + o * a + s * b  # noqa: E731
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


# --- 18th Street's side, the back, the Richmond's side ---------------------------------------------------------------------
def side():
    """Six columns of windows, two of portholes, the wide corner rooms at the back, tall windows and the stone door below."""
    f = NO
    U = lambda y: D - y  # noqa: E731
    f.path = Path.plan([(0, D), (0, YB)], closed=False)
    hs, ups = [], []
    for y0, y1 in M.SIDE:
        for h in HEADS:
            ups.append((U(y1), U(y0), h, 1 if y1 - y0 < 1.4 else 2, GH))
    for h in HEADS:
        ups.append((U(M.SIDE_WIDE[1]), U(M.SIDE_WIDE[0]), h, 4, M.GWIDE))
    hs += [hole(a, b, h, g) for a, b, h, n, g in ups]
    for y in M.PORTS:
        for h in HEADS:
            hs.append(porthole(f.path, U(y), h + M.PORT_Z, M.PORT_R, 0.05, WALL, wall_colour=WALL))
    low = [(U(b), U(a), 2.35, GHEAD) for a, b in M.GSIDE]
    s = M.SDOOR
    (dy0, dy1), (hy0, hy1) = s["y"], s["hole"]
    hs += low + [(U(hy1), U(hy0), FL - 0.15, s["head"])]
    fw(f, 0, f.L, 0, ZS, hs, WALL, step=(0.8, 0.85), foot=True)
    for a, b, h, n, g in ups:
        win(f, a, b, h, 0, n, 0.12, gh=g)
    for q in low:
        tall(f, *q)
    rim(f, 0, f.L, ROOF, ZS, 0, 0.28)
    # the door: a pink keystone frame, dark double doors with a transom, marble steps with black rails
    a, b, ha, hb, z0 = U(dy1), U(dy0), U(hy1), U(hy0), FL - 0.15
    d = 0.16
    for q in ((a, ha, 0, s["top"]), (hb, b, 0, s["top"]), (ha, hb, s["head"], s["top"])):
        stonework(f, *q, d, KEY, (0.9, 0.62))
    f.box("Stone", a, b, 0, s["top"], 0, d - 0.006, KEY, 0.2, "lrT")
    f.box("Stone", a - 0.05, b + 0.05, s["top"] - 0.02, s["top"] + 0.09, 0, d + 0.05, KEY, 0.2, "olrTB")
    rev(f, ha, hb, z0, s["head"], d - 0.006, -0.25, KEY, "Stone")
    glass_doors(f, ha, hb, z0, s["head"], 2, 0.85, DARK, (200, 176, 120), d=-0.25)
    marble = (222, 220, 214)
    n = 7
    for k in range(n):
        h = z0 * (k + 1) / n
        out = 0.3 * (n - 1 - k) + (1.0 if k == n - 1 else 1.0)
        f.box("Stone", ha - 0.25, hb + 0.25, 0.0, h, d if k == n - 1 else d + 0.0, d + out, tone(marble, 0.03), 0.15, "olrT")
    for u in (ha - 0.33, hb + 0.33):                                             # cheek walls, white
        for p, q, za, zb in ((0.0, 1.0, z0 + 0.12, z0 + 0.12), (1.0, 2.9, z0 + 0.12, 0.30)):
            lo = [f.at(u - 0.09, 0, d + p), f.at(u + 0.09, 0, d + p), f.at(u + 0.09, 0, d + q), f.at(u - 0.09, 0, d + q)]
            hi = [lo[0] + Z * za, lo[1] + Z * za, lo[2] + Z * zb, lo[3] + Z * zb]
            G.poly("Stucco", hi, dirty(WALL, 0.1), 0.14, want=Z)
            for i, j in ((1, 2), (3, 0), (2, 3)):
                G.poly("Stucco", [lo[i], lo[j], hi[j], hi[i]], WALL, 0.14, want=(lo[i] + lo[j]) / 2 - sum(lo) / 4)
        rail = [f.at(u, z0 + 1.02, d + 0.1), f.at(u, z0 + 1.02, d + 1.0), f.at(u, 1.16, d + 2.85), f.at(u, 1.12, d + 3.05)]
        tube("Enamel", rail, 0.022, BLACK, 0.4, 8)
        for t, zt, zb in ((0.1, z0 + 1.02, z0 + 0.1), (1.0, z0 + 1.02, z0 + 0.1), (1.93, (z0 + 1.02 + 1.16) / 2, (z0 + 0.12 + 0.3) / 2), (2.85, 1.16, 0.28)):
            f.tube("Enamel", [(u, zb, d + t), (u, zt, d + t)], 0.016, BLACK, 0.4, 6)
    for y in (dy0 + 0.1, dy1 - 0.1):                                             # lanterns beside it
        u = U(y) + (-0.24 if y > 7 else 0.24)
        lamp(f, u, 3.55, "globe", (246, 236, 212), (60, 58, 56))
    # the garage door farther back, a downpipe or two
    g0, g1 = U(36.0), U(35.0)
    for y in (12.05, 30.9):
        f.tube("Enamel", [(U(y), 0.2, 0.06), (U(y), ZS - 0.5, 0.06)], 0.045, WALL, 0.5, 8)
        for z in np.arange(2.0, ZS - 1, 3.06):
            f.box("Enamel", U(y) - 0.07, U(y) + 0.07, z, z + 0.05, 0, 0.11, dirty(WALL, 0.2), 0.5, "olrTB")


def back():
    """The wing's back and south side, the front block's back, the Richmond's side: simple rows of windows; the low lounge."""
    # the wing's back: two wide corner windows a storey, a carved strip between them, a glazed bow below
    f = BK
    ws = [(0.75, 5.10, h, 4, M.GWIDE) for h in HEADS] + [(7.10, 11.25, h, 4, M.GWIDE) for h in HEADS]
    fw(f, 0, f.L, 0, ZS, [hole(a, b, h, g) for a, b, h, n, g in ws] + [(2.2, 9.6, FL, 5.3)], WALL, step=(0.9, 0.9))
    for a, b, h, n, g in ws:
        win(f, a, b, h, 0, n, 0.12, gh=g)
    rim(f, 0, f.L, ROOF, ZS, 0, 0.28)
    for a, b in zip(HEADS[:-1], HEADS[1:]):
        relief(f, 6.1, a - 1.9, b - 2.55, 0.5)
    c = np.array([XW - 5.9, D])                                                  # the bow
    r = 3.9
    B = Path.plan([(c[0] + 3.7, D)] + [(c[0] + 3.7 * math.cos(t), D + 2.3 * math.sin(t)) for t in np.linspace(0.28, PI - 0.28, 8)] + [(c[0] - 3.7, D)], closed=False)
    n = 9
    for i in range(n):
        a, b = B.length * i / n, B.length * (i + 1) / n
        g = Facet(B.P(a, 0)[:2], B.P(b, 0)[:2])
        g.quad("Stucco", 0, g.L, 0, FL + 0.06, 0, WALL)
        if i == n // 2:
            glass_doors(g, 0, g.L, FL + 0.06, 5.0, 2, 0.9, M.FRAME)
        else:
            fixed(g, 0, g.L, FL + 0.06, 5.0, 2, 3, room(None, "dark"), bar=0.045)
        g.quad("Stucco", 0, g.L, 5.0, 5.75, 0, WALL)
        g.box("Stucco", -0.03, g.L + 0.03, 5.62, 5.80, 0, 0.12, WALL, 0.14, "oTB")
    deck([tuple(B.P(B.length * i / n, 0, 0.06)[:2]) for i in range(n + 1)], 5.795, WALL)   # (under the band's top: no edge to see from below)
    # the wing's south side, over the lounge's roof
    f = WS
    L0 = 26.8 - YU
    ws = [(a, a + 1.88, h, 2, GH) for a in (1.5, 5.2, 9.0, 12.8, 16.6) for h in HEADS]
    lows = [(12.3, 14.1, 2.35, GHEAD), (15.2, 17.0, 2.35, GHEAD), (18.1, 19.9, 2.35, GHEAD)]
    fw(f, 0, f.L, 0, ZS, [hole(a, b, h, g) for a, b, h, n, g in ws] + lows, WALL, step=(1.1, 0.9))
    for a, b, h, n, g in ws:
        win(f, a, b, h, 0, n, 0.12, gh=g)
    for q in lows:
        tall(f, *q)
    rim(f, 0, f.L, ROOF, ZS, 0, 0.28)
    # the front block's back
    f = BB
    ws = [(a, a + 1.9, h, 2, GH) for a in (1.2, 5.0, 8.9, 12.6) for h in HEADS]
    fw(f, 0, f.L, GTOP - 0.4, ZM, [hole(a, b, h, g) for a, b, h, n, g in ws], WALL, step=(1.1, 0.9))
    for a, b, h, n, g in ws:
        win(f, a, b, h, 0, n, 0.12, gh=g)
    rim(f, 0, f.L, ROOF, ZM, 0, 0.28)
    # the Richmond's side
    f = SO
    ws = [(a, a + 1.88, h, 2, GH) for a in (3.2, 7.6, 12.4) for h in HEADS]
    fw(f, 0, f.L, 0, ZD, [hole(a, b, h, g) for a, b, h, n, g in ws] + [hole(a, b, GHEAD, 2.4) for a, b in ((7.6, 9.48), (12.4, 14.28))], WALL, step=(1.1, 0.9))
    for a, b, h, n, g in ws:
        win(f, a, b, h, 0, n, 0.12, gh=g)
    for a, b in ((7.6, 9.48), (12.4, 14.28)):
        win(f, a, b, GHEAD, 0, 2, 0.12, gh=2.4)
    rim(f, 0, f.L, ROOF, ZD, 0, 0.28)
    deck([(XP[3], 0.28), (XS, 0.28), (XS, 0.28 - PE), (W - 0.28, 0.28 - PE), (W - 0.28, YU - 0.28), (XP[3], YU - 0.28)], ROOF)
    deck([(XP[0], 7.0), (XP[3] + 0.02, 7.0), (XP[3] + 0.02, YU), (XP[0], YU)], ROOF + 0.005)
    # the lounge behind: one low storey with tall windows, doors to the terrace, a white awning along them
    yb = 26.8
    S_, K = Facet((W, YU), (W, yb)), Facet((W, yb), (XW, yb))
    fw(S_, 0, S_.L, 0, GTOP + 0.45, [(a, a + 1.9, 2.35, GHEAD) for a in (1.6, 4.8, 8.0)], WALL, step=(1.0, 0.9))
    for a in (1.6, 4.8, 8.0):
        tall(S_, a, a + 1.9, 2.35, GHEAD)
    ds = [(0.9 + 2.9 * k, 3.1 + 2.9 * k, FL, 4.6) for k in range(5)]
    fw(K, 0, K.L, 0, GTOP + 0.45, ds, WALL, step=(1.0, 0.9))
    for a, b, za, zb in ds:
        rev(K, a, b, za, zb, 0, -0.16, WALL)
        glass_doors(K, a, b, za, zb, 2, 0.75, M.FRAME, d=-0.16)
    for f in (S_, K):
        rim(f, 0, f.L, GTOP, GTOP + 0.45, 0, 0.25)
        f.box("Stucco", 0, f.L, GTOP + 0.05, GTOP + 0.16, 0, 0.05, WALL, 0.14, "oTB")
    deck(rect(XW, YU, W - 0.25, yb - 0.25), GTOP)
    awning(K, 0.4, K.L - 0.4, 5.55, 0.75, 2.5, WHITE, None, 0.24, 0.08, width=0.5, ends=True)
    for x, y in ((20.0, 19.5), (24.0, 21.0)):
        rooftop(x, y, GTOP)
    for x, y in ((2.6, 20.0), (2.9, 31.0), (16.0, 14.3)):
        rooftop(x, y, ROOF)
    bulkhead(9.5, 28.3, XW - 0.3, 32.0, ROOF, 2.9, WALL)


# --- The entrance and the terrace -----------------------------------------------------------------------------------------------
TZ = FL - 0.02


def entrance():
    """The pink keystone portal, the white canopy with the hotel's name on it, the scalloped awning and its striped curtains."""
    s = M.SUR
    (x0, x1), (h0, h1), top, head, d = s["x"], s["hole"], s["top"], s["head"], s["d"]
    x0 = max(x0, XP[3] + 0.0)
    for q in ((x0, h0, TZ, top), (h1, x1, TZ, top), (h0, h1, head, top)):
        stonework(FR, *q, d, KEY, (1.2, 0.72))
    FR.box("Stone", x0, x1, 0, top, 0, d - 0.008, KEY, 0.2, "lrT")
    FR.box("Stone", x0 - 0.0, x1, top - 0.02, top + 0.07, 0, d + 0.05, KEY, 0.2, "olrTB")
    rev(FR, h0, h1, TZ, head, d - 0.006, -0.35, KEY, "Stone")
    # dark frames: three panes high each side, four doors in the middle
    zt = 4.35
    for a, b, n in ((h0, 15.55, 3), (19.55, h1, 3)):
        w = (b - a) / n                                                          # (drapes at the sides, the lobby open in the middle)
        for k in range(n):
            style = "curtain" if (k == 0) == (a == h0) else "dark"
            fixed(FR, a + w * k, a + w * (k + 1), TZ, zt, 1, 2, room(True, style), DARK, -0.35, 0.05, edge=0.045)
            fixed(FR, a + w * k, a + w * (k + 1), zt, head, 1, 1, room(True, "curtain"), DARK, -0.35, 0.05, edge=0.045)
    for a in (15.55, 17.55):
        glass_doors(FR, a, a + 2.0, TZ, zt, 2, 0.0, DARK, (206, 184, 132), d=-0.35)
        fixed(FR, a, a + 2.0, zt, head, 2, 1, room(True, "curtain"), DARK, -0.35, 0.05, edge=0.08)
    # the canopy
    (c0, c1), (z0, z1), yc = M.CAN["x"], M.CAN["z"], M.CAN["y"]
    box("Stucco", (c0, yc, z0), (c1, -d + 0.02, z1), WHITE, 0.10, "xXyZ")
    box("Stucco", (c0 - 0.04, yc - 0.04, z1 - 0.06), (c1 + 0.04, -d + 0.02, z1 + 0.02), WHITE, 0.10, "xXyZz")
    soffit(c0, yc, c1, -d, z0, WHITE, 0.50)
    for x in (c0 + 2.0, (c0 + c1) / 2, c1 - 2.0):                                 # three round bronze lamps
        lathe("Bronze", (x, yc / 2 - 0.2), [(0.0, z0 - 0.10), (0.16, z0 - 0.10), (0.26, z0 - 0.05), (0.27, z0), (0.0, z0)], (150, 112, 72), 0.3, 24)
        lathe("Neon", (x, yc / 2 - 0.2), [(0.0, z0 - 0.108), (0.13, z0 - 0.102)], (255, 226, 176), 0.42, 20)
    for x in (c0 + 0.16, 14.95, 20.05, c1 - 0.16):                               # slim white posts
        tube("Enamel", [(x, yc + 0.20, TZ), (x, yc + 0.20, z0)], 0.05, WHITE, 0.4, 14, caps=False)
        lathe("Enamel", (x, yc + 0.20), [(0.10, TZ), (0.10, TZ + 0.03), (0.05, TZ + 0.06)], WHITE, 0.4, 14)
    # the name on top, standing free on a rail
    n = M.NAME
    y = yc + 0.22
    P = Facet((0, y), (W, y))
    sign("The", P.place(n["the"][0], n["z"] + 0.02), n["h"] * 0.92, n["the"][1] - n["the"][0], font="Brush Script.ttf", face=NAVY, depth=0.09, tube_colour=M.BLUE, tube_r=0.017, alpha=0.3, back=True)
    sign("RALEIGH", P.place(n["name"][0], n["z"]), n["h"], n["name"][1] - n["name"][0], font="Futura.ttc", face=NAVY, depth=0.09, tube_colour=M.BLUE, tube_r=0.017, alpha=0.3, back=True)
    for a, b in (n["the"], n["name"]):
        box("Enamel", (a - 0.05, y + 0.0, z1 + 0.02), (b + 0.05, y + 0.05, z1 + 0.05), WHITE, 0.4)
    # the awning over the steps, scalloped, its ends closed; curtains in black and white stripes tied to its front posts
    a0, a1 = 15.0, 20.0
    A = Facet((0, yc), (W, yc))
    z, drop, out, val = 6.02, 0.42, 3.1, 0.34
    nn = 20
    awning(A, a0, a1, z, drop, out, WHITE, None, val, 0.10, WHITE, 0.25, ends=False)
    for u, sg in ((a0, -1), (a1, 1)):
        for k in range(12):
            t0, t1 = out * k / 12, out * (k + 1) / 12
            zz = lambda t: z - drop * t / out - 0.03 * math.sin(PI * t / out)  # noqa: E731
            low = [(u, zz(t1) - val + 0.10 * (1 - math.sin(PI * q)), t1 + (t0 - t1) * q) for q in np.linspace(0, 1, 6)]
            for e in (1, -1):
                A.poly("Fabric", [(p[0] + 0.002 * e * sg, p[1], p[2]) for p in [(u, zz(t0), t0), (u, zz(t1), t1)] + low], WHITE, 0.5, want=(sg * e, 0, 0))
    yp = yc - out + 0.12
    zc = z - drop - 0.05
    gz = lambda yy: TZ if yy > TY else max(0.06, TZ - 0.165 * math.ceil((TY - yy) / 0.36))  # noqa: E731
    for x, sg in ((a0 + 0.06, 1), (a1 - 0.06, -1)):
        for yy in (yp, yc - 0.1):
            tube("Enamel", [(x, yy, gz(yy)), (x, yy, zc)], 0.032, WHITE, 0.4, 10, caps=False)
        for yy, w in ((yp, 0.62), (yc - 0.35, 0.55)):                            # a curtain gathered at a third of its height
            def sheet(s_, t, yy=yy, x=x, sg=sg, w=w):
                zf = gz(yy) + 0.05
                zz = zc - 0.02 + (zf - zc + 0.02) * t
                tie = math.exp(-((t - 0.62) / 0.13) ** 2)
                wide = w * (1 - 0.72 * tie) * (1 - 0.25 * t)
                return V3(x + sg * (0.03 + wide * s_), yy + 0.06 * math.sin(s_ * 26) * (1 - 0.5 * tie), zz)
            cloth(sheet, 12, 9, (BLACK, WHITE))
            tb = sheet(0.5, 0.62)
            tube("Fabric", [sheet(0.0, 0.62) + V3(0, -0.07), tb + V3(0, -0.08), sheet(1.0, 0.62) + V3(0, -0.07), sheet(1.0, 0.62) + V3(0, 0.07), sheet(0, 0.62) + V3(0, 0.07)], 0.022, WHITE, 0.5, 6, True)


def terrace():
    """The raised terrace across the front: pale steps in the middle, white walls with a pink cap, tables under striped umbrellas."""
    x0, x1 = 7.7, W
    a, b = M.STEPS
    top = (206, 198, 184)
    tiles(x0 + 0.24, TY + 0.24, x1, -0.0, TZ, 0.62, (top, (212, 205, 192)), 0.007, lambda x, y: not (XP[0] < x < XP[3] and y > -PP) and not (x > XS and y > -PE), "Stone", 0.2, checker=True, spread=0.03)
    deck(rect(x0, TY, x1, 0.0), TZ - 0.02, (120, 114, 104), "Stone", 0.3)
    FT = Facet((x0, TY), (x1, TY))
    for p, q in ((0, a - x0 - 0.45), (b - x0 + 0.45, x1 - x0)):
        FT.quad("Stucco", p, q, 0, TZ + 0.42, 0, WALL)
    for p, q in ((x0, a - 0.45), (b + 0.45, x1)):
        box("Stucco", (p, TY, TZ), (q, TY + 0.24, TZ + 0.42), WALL, 0.14, "xXY")
        box("Stone", (p - 0.03, TY - 0.04, TZ + 0.42), (q + 0.03, TY + 0.28, TZ + 0.50), KEY, 0.2, "xXyYZz")
    E = Facet((x0, BO), (x0, TY))
    E.quad("Stucco", 0, E.L, 0, TZ + 0.42, 0, WALL)
    box("Stucco", (x0, TY + 0.24, TZ), (x0 + 0.24, 0.0, TZ + 0.42), WALL, 0.14, "X")
    box("Stone", (x0 - 0.04, TY - 0.04, TZ + 0.42), (x0 + 0.28, 0.0, TZ + 0.50), KEY, 0.2, "xXZz")
    E2 = Facet((x1, TY), (x1, -PE))
    E2.quad("Stucco", 0, E2.L, 0, TZ + 0.42, 0, WALL)
    box("Stucco", (x1 - 0.24, TY + 0.24, TZ), (x1, -PE, TZ + 0.42), WALL, 0.14, "xZ")
    # steps with white pedestals, each with a pot
    n = 8
    steps(a, b, TY, TZ, n, 0.36, 0.06, M.STEP)
    FT.quad("Stone", a - x0, b - x0, TZ - 0.18, TZ, 0.0, M.STEP, 0.2)
    for x in (a - 0.45, b):
        for (ya, yb, h) in ((TY - 0.9, TY + 0.24, TZ + 0.50), (TY - 2.55, TY - 0.9, TZ - 0.42)):
            box("Stucco", (x, ya, 0), (x + 0.45, yb, h), WALL, 0.14, "xXyY")
            box("Stone", (x - 0.03, ya - 0.03, h), (x + 0.48, yb, h + 0.07), KEY, 0.2, "xXyYZz")
        pot(x + 0.225, TY - 0.35, TZ + 0.57, 0.20, 0.42, (236, 234, 228), "ball")
        pot(x + 0.225, TY - 2.15, TZ - 0.35, 0.22, 0.48, (236, 234, 228), "ball")
    # side awnings, tables, umbrellas
    F0, F1 = Facet((0, -PP), (W, -PP)), Facet((0, -PE), (W, -PE))
    awning(F0, 8.0, 11.45, 4.95, 0.75, 2.9, WHITE, None, 0.26, 0.09, WHITE, 0.25, ends=True)
    awning(F1, 23.35, W - 0.15, 4.95, 0.75, 2.9, WHITE, None, 0.26, 0.09, WHITE, 0.25, ends=True)
    for x, y in ((13.1, -3.55), (22.0, -3.55), (10.6, -3.75), (25.0, -3.75)):
        parasol(x, y, TZ, 1.18, 2.35, True, 10)
    for k, (x, y) in enumerate(((9.1, -1.5), (10.9, -1.35), (9.0, -3.3), (12.6, -2.9), (13.6, -1.4), (21.5, -1.5), (22.5, -2.8), (24.5, -1.6), (26.2, -1.6), (26.2, -3.3))):
        cafe_set(x, y, TZ, 2, 0.5 + 0.9 * k, colour=(226, 222, 212), seat=(52, 52, 54), style="cafe")


# --- The garden and the drive ---------------------------------------------------------------------------------------------------
KY = lambda x: float(deco.kerb_y(M, x) or (-28.22 - 0.1715 * x))  # noqa: E731
BACK = lambda x: KY(x) + 3.5  # noqa: E731
XA = -1.7
DRIVE = [(25.55, -30.0), (26.35, -26.3), (26.95, -20.5), (27.0, -15.8), (26.4, -12.9), (25.0, -10.6), (23.2, -8.95), (20.98, -8.25), (17.0, -8.05), (11.0, -8.05), (5.6, -8.05), (1.0, -8.0), (XA, -8.0)]
LOOP = [(27.0, -18.3), (24.0, -18.6), (20.3, -18.4), (14.0, -17.5), (8.3, -16.75), (6.6, -15.9), (5.8, -14.3), (5.7, -11.5), (5.7, -8.0)]
HALF, LHALF = 1.9, 1.55


def smooth_line(P, n=3):
    P = [np.array(p, float) for p in P]
    for _ in range(n):
        P = [P[0]] + [q for a, b in zip(P[:-1], P[1:]) for q in (a * 0.75 + b * 0.25, a * 0.25 + b * 0.75)] + [P[-1]]
    out = [P[0]]
    for p in P[1:]:
        if np.linalg.norm(p - out[-1]) > 0.45:
            out.append(p)
    return out


_dr, _lo = smooth_line(DRIVE), smooth_line(LOOP)


def off_line(P, x, y):
    q = np.array([x, y])
    best = 1e9
    for a, b in zip(P[:-1], P[1:]):
        t = min(1, max(0, (q - a) @ (b - a) / ((b - a) @ (b - a))))
        best = min(best, np.linalg.norm(q - a - (b - a) * t))
    return best


dry = lambda x, y, m=0.35: off_line(_dr, x, y) > HALF + m and off_line(_lo, x, y) > LHALF + m  # noqa: E731


def ribbon(P, half, z, other, ohalf):
    """A dark asphalt drive with a low pale kerb each side, open where the other drive meets it."""
    n = len(P)
    off = []
    for i in range(n):
        t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        off.append(np.array([-t[1], t[0]]))
    for i in range(n - 1):
        m = 3
        for j in range(m):
            e0, e1 = -half + 2 * half * j / m, -half + 2 * half * (j + 1) / m
            q = [P[i] + off[i] * e0, P[i + 1] + off[i + 1] * e0, P[i + 1] + off[i + 1] * e1, P[i] + off[i] * e1]
            G.poly("Stone", [(*p, z if p[1] > BACK(p[0]) + 0.05 and p[0] > XA + 0.05 else 0.014) for p in q], tone(M.ASPHALT, 0.05, 0.01), 0.5, want=Z)
        for s in (1, -1):
            a, b = P[i] + off[i] * s * half, P[i + 1] + off[i + 1] * s * half
            c, d = P[i] + off[i] * s * (half + 0.14), P[i + 1] + off[i + 1] * s * (half + 0.14)
            mid = (a + b) / 2
            shut = lambda j: 0 <= j < n - 1 and not (off_line(other, *((P[j] + P[j + 1]) / 2 + (off[j] + off[j + 1]) / 2 * s * half)) < ohalf + 0.05  # noqa: E731
                                                     or ((P[j] + P[j + 1]) / 2 + (off[j] + off[j + 1]) / 2 * s * half)[1] < BACK(mid[0]) + 0.1)
            if not shut(i):
                continue
            k = tone((190, 184, 172), 0.05)
            for u, v, j, w in ((a, c, i - 1, P[i] - P[i + 1]), (b, d, i + 1, P[i + 1] - P[i])):
                if not shut(j):
                    G.poly("Stone", [(*u, 0.0), (*v, 0.0), (*v, 0.15), (*u, 0.15)], k * 0.9, 0.3, want=(*w, 0))
            G.poly("Stone", [(*a, 0.15), (*b, 0.15), (*d, 0.15), (*c, 0.15)], k, 0.25, want=Z)
            G.poly("Stone", [(*a, 0.0), (*b, 0.0), (*b, 0.15), (*a, 0.15)], k * 0.9, 0.3, want=(*(-off[i] * s), 0))
            G.poly("Stone", [(*c, 0.0), (*d, 0.0), (*d, 0.15), (*c, 0.15)], k * 0.9, 0.3, want=(*(off[i] * s), 0))


def hedge_line(a, b, w, z0, h, per=75, size=0.15, greens=None):
    """A clipped hedge along any line."""
    f = Facet(a, b)
    e = 0.06
    g = tuple(int(v * 0.42) for v in (greens or deco_kit.GREENS)[0])
    f.box("Leaf", e, f.L - e, z0, z0 + h - e, -w + e, -e, g, 0.1, "oilrT")
    area = [f.L * w, f.L * h, f.L * h, w * h, w * h]

    def one():
        k = RNG.choices(range(5), area)[0]
        u, v, deep = RNG.random(), RNG.random(), RNG.random() ** 2 * 0.06
        dark = (1 - 6 * deep) * (1 if k == 0 else 0.62 + 0.38 * v)
        lump = 0.03 * math.sin(u * f.L * 3.1)
        up, out = (u * f.L, z0 + h + lump - deep, -w * v), (0, 0.0, 1.0)
        t, nn = V3(*(f.at(1, 0) - f.at(0, 0))), V3(*(f.at(0, 0, 1) - f.at(0, 0, 0)))
        if k == 0:
            return f.at(*up), Z, dark
        if k < 3:
            return f.at(u * f.L, z0 + h * v, -deep if k == 1 else -w + deep), nn * (1 if k == 1 else -1) + Z * 0.35, dark
        return f.at(deep if k == 3 else f.L - deep, z0 + h * v, -w * u), t * (-1 if k == 3 else 1) + Z * 0.35, dark
    sprigs(one, size * 2.3, int(sum(area) * per * 0.40), greens or deco_kit.GREENS, "small", 0.35)


DEEP_ = [(46, 70, 40), (58, 84, 46), (70, 98, 52), (84, 112, 58)]
LIGHT_ = [(92, 122, 60), (108, 138, 70), (78, 108, 54), (122, 148, 82)]
SILVER = [(138, 150, 132), (122, 136, 118), (154, 164, 146), (108, 124, 104)]


def traveller(x, y, z, h, yaw, n=9, colour=(74, 112, 48)):
    """A traveller's palm: paddles in one flat fan on a short trunk."""
    o = V3(math.cos(yaw), math.sin(yaw))
    nn = V3(-o[1], o[0])
    tube("Enamel", [(x, y, z), (x, y, z + h * 0.30)], [0.16, 0.13], (128, 118, 96), 0.85, 9, caps=False)
    c0 = V3(x, y, z + h * 0.28)
    for k in range(n):
        a = math.radians(-64 + 128 * k / (n - 1)) + RNG.uniform(-0.05, 0.05)
        d = o * math.sin(a) + Z * math.cos(a)
        ln = h * RNG.uniform(0.34, 0.42)
        st = c0 + d * ln
        jut = nn * RNG.uniform(-0.12, 0.12)
        tube("Enamel", [c0, c0 + d * ln * 0.5, st + jut * 0.3], [0.05, 0.032, 0.02], (120, 142, 74), 0.6, 5, caps=False)
        bl, wd = h * RNG.uniform(0.38, 0.46), h * 0.056
        side_ = np.cross(d, nn)
        pts = [st + d * bl * t + (o * math.sin(a) * 0.5 - Z * 0.55) * bl * 0.5 * t * t + jut * (0.3 + t) for t in np.linspace(0, 1, 7)]
        c = tone(colour, 0.14, 0.04)
        for i in range(6):
            w0, w1 = (wd * math.sin(PI * min(1, (j / 6) * 0.90 + 0.07)) ** 0.55 for j in (i, i + 1))
            for sg in (1, -1):
                q = [pts[i], pts[i] + side_ * sg * w0 + nn * w0 * 0.22, pts[i + 1] + side_ * sg * w1 + nn * w1 * 0.22, pts[i + 1]]
                cc = c * (1.0 if sg > 0 else 0.88) * (1 if i % 2 else 0.94)
                m = np.cross(q[1] - q[0], q[3] - q[0])
                m = m / max(np.linalg.norm(m), 1e-9)
                m = m if m @ nn > 0 else -m
                G.poly("Leaf", q, cc, 0.1, want=m)
                G.poly("Leaf", [p - m * 0.0015 for p in q], cc * 0.82, 0.1, want=-m)


def banana(x, y, z, h, n=7, colour=(78, 118, 50), spread=1.0):
    """A banana or bird-of-paradise clump: long leaves that arch over, split here and there along their veins."""
    for k in range(n):
        a = 2.4 * k + RNG.uniform(-0.35, 0.35)
        o, s = V3(math.cos(a), math.sin(a)), V3(-math.sin(a), math.cos(a))
        hh = h * RNG.uniform(0.72, 1.05)
        young = k < 2
        lean = (0.06 if young else RNG.uniform(0.14, 0.30)) * hh * spread
        foot = V3(x, y, z) + o * RNG.uniform(0.03, 0.22)
        neck = foot + o * lean * 0.45 + Z * hh * 0.56
        tube("Enamel", [foot, (foot + neck) / 2 - o * 0.03, neck], [0.040, 0.028, 0.016], tone((116, 138, 74), 0.08), 0.6, 5, caps=False)
        ln, wd = hh * RNG.uniform(0.56, 0.66), hh * RNG.uniform(0.066, 0.086)
        el, pts = math.radians(84 if young else RNG.uniform(58, 74)), [neck]
        m = 9
        for i in range(m):                                                       # the midrib bends over by its own weight
            pts.append(pts[-1] + (o * math.cos(el) + Z * math.sin(el)) * ln / m)
            el -= (0.05 if young else 0.125) * (0.5 + 1.3 * i / m)
        c = tone(colour, 0.13, 0.04) * (1.12 if young else 1.0)
        split = [RNG.random() < 0.30 for _ in range(2 * m)]
        for i in range(m):
            t = (pts[i + 1] - pts[i]) / np.linalg.norm(pts[i + 1] - pts[i])
            up = np.cross(s, t)
            up = up if up[2] > 0 else -up
            w0, w1 = (wd * math.sin(PI * min(1.0, (j / m) * 0.93 + 0.06)) ** 0.55 for j in (i, i + 1))
            for sg in (1, -1):
                droop = RNG.uniform(0.10, 0.34)
                back_ = t * wd * 0.16 if split[2 * i + (sg > 0)] else t * 0.0
                e0 = pts[i] + s * sg * w0 * 0.97 + up * w0 * (0.30 - droop) + t * wd * 0.30
                e1 = pts[i + 1] + s * sg * w1 * 0.97 + up * w1 * (0.30 - droop) + t * wd * 0.30 - back_
                q = [pts[i], e0, e1, pts[i + 1]] if i < m - 1 else [pts[i], e0, pts[i + 1]]
                nn = np.cross(q[1] - q[0], q[2] - q[0])
                nn = nn / max(np.linalg.norm(nn), 1e-9)
                nn = nn if nn @ up > 0 else -nn
                v = RNG.uniform(0.90, 1.08)
                cols = [c * 1.16 * v, c * 0.90 * v, c * 0.84 * v, c * 1.14 * v] if len(q) == 4 else [c * 1.1 * v, c * 0.88 * v, c * 0.86 * v]
                soft = nn * 0.7 + up * 0.3
                soft = soft / np.linalg.norm(soft)
                G.poly("Leaf", q, cols, 0.1, normals=[soft] * len(q), want=nn)
                G.poly("Leaf", [p - nn * 0.0015 for p in q], [v_ * 0.80 for v_ in cols], 0.1, want=-nn)
        tube("Enamel", [p_ + Z * 0.004 for p_ in pts[::3]], [0.013, 0.010, 0.006, 0.003], (158, 172, 98), 0.6, 3, caps=False)


def garden():
    """The drive round its island, the thick planting between it and the hotel, the hedge on Collins Avenue."""
    line = [(x, BACK(x)) for x in np.linspace(XA, 30.9, 18)]
    flat_poly("Ground", [(*p, 0.0) for p in [*line, (30.9, 0.0), (XA, 0.0)]], (72, 58, 46), Z, 0.95)
    flat_poly("Ground", [(*p, 0.0) for p in [(W, 0.0), (30.9, 0.0), (30.9, D + 0.2), (W, D + 0.2)]], (72, 58, 46), Z, 0.95)
    ribbon(_dr, HALF, 0.055, _lo, LHALF)
    ribbon(_lo, LHALF, 0.048, _dr, HALF)
    # the walk from the drive to the steps
    tiles(M.STEPS[0], -7.15 + 1.0, M.STEPS[1], TY - 0.36 * 7 + 1.35, 0.06, 0.6, (M.STEP,), 0.007, None, "Stone", 0.2)
    # the hedge along Collins behind a low dark wall, open at the drive
    xs = np.linspace(XA + 0.4, 30.8, 15)
    for a, b in zip(xs[:-1], xs[1:]):
        for p, q in ([(a, b)] if b < 23.4 or a > 28.6 else [(a, min(b, 23.4))] if a < 23.4 else [(max(a, 28.6), b)] if b > 28.6 else []):
            A, B = (p, BACK(p) + 0.02), (q, BACK(q) + 0.02)
            f = Facet(A, B)
            f.box("Stone", 0, f.L, 0, 0.32, -0.20, 0, (48, 46, 46), 0.3, "oilrT")
            hedge_line((p, BACK(p) + 0.34), (q, BACK(q) + 0.34), 0.8, 0.0, 1.15, 74, 0.16, LIGHT_)
    # silver buttonwood along 18th Street
    for y in np.arange(BACK(XA) + 1.0, -10.4, 1.6):
        bush((XA + 0.75, y, 0.75), (0.85, 0.95, 0.9), SILVER, 0.26, "small", 1.5)
    # low leaves everywhere, then shrubs, then the big fans
    P = [*line[::1], (30.6, -5.2), (XA + 0.2, -5.2)]
    plant_bed(P, lambda x, y: 0.05, 4200, 0.50, (("lance", 0.45), ("broad", 0.55)), lambda x, y: 0.55 if y < -9.5 else 0.45,
              lambda x, y: dry(x, y, 0.2) and not (13.2 < x < 21.9 and y > -7.5) and y > BACK(x) + 1.0, DEEP_ + LIGHT_[:2])
    plant_bed(rect(0.3, -6.6, 7.3, -0.4), lambda x, y: 0.05, 420, 0.46, (("broad", 1.0),), 0.7, lambda x, y: math.hypot(x - 3.4, y - 3.4) > 3.9 and dry(x, y, 0.15), DEEP_ + LIGHT_[:2])
    for x, y, r in ((9.8, -12.3, 0.9), (13.0, -11.2, 0.8), (17.6, -11.4, 0.8), (21.6, -12.6, 1.0), (10.2, -14.6, 0.9), (16.4, -14.9, 0.9), (22.3, -15.6, 1.0), (3.2, -12.3, 1.2), (1.8, -17.3, 1.2), (3.3, -18.6, 1.3),
                    (6.8, -20.0, 1.2), (10.8, -21.0, 1.2), (14.6, -21.4, 1.1), (18.6, -21.6, 1.1), (22.4, -22.4, 1.2), (1.6, -21.3, 1.2), (29.7, -20.0, 1.0), (29.8, -16.2, 1.0), (29.5, -9.2, 1.1), (28.9, -6.6, 1.0),
                    (4.6, -5.3, 0.8), (6.3, -4.6, 0.8), (9.6, -5.6, 0.75), (12.0, -5.6, 0.75), (22.6, -5.6, 0.75), (25.2, -5.6, 0.75)):
        if dry(x, y, r * 0.55):
            bush((x, y, r * 0.55), (r, r, r * 0.85), DEEP_ if RNG.random() < 0.6 else LIGHT_, 0.42, RNG.choice(("small", "broad")), 2.1 if y > -7 else 1.3, heart=0.70)   # (fuller by the steps, where you stand next to them)
    for x, y, h, n in ((1.6, -11.9, 2.7, 7), (0.5, -15.4, 2.6, 7), (8.9, -20.6, 2.9, 8), (16.6, -21.4, 2.6, 7), (20.6, -21.6, 2.9, 8), (12.8, -22.6, 2.7, 7), (7.0, -24.0, 2.7, 8), (29.0, -22.6, 2.9, 7), (29.7, -11.4, 3.2, 8),
                       (22.0, -13.6, 2.5, 7), (5.4, -5.0, 1.9, 7), (29.0, -2.2, 3.3, 8), (29.0, 3.5, 3.3, 8), (28.9, 10.0, 3.2, 8)):
        if dry(x, y, 0.3):
            banana(x, y, 0.0, h, n)
    for x, y, h, yaw in ((3.0, -13.6, 4.6, 0.5), (8.7, -22.6, 4.8, 0.2), (21.4, -15.2, 4.4, 0.0), (29.4, -15.0, 5.4, 1.5), (29.3, 0.6, 5.6, 1.5)):
        if dry(x, y, 0.3):
            traveller(x, y, 0.0, h, yaw)
    for x, y, r in ((11.4, -13.6, 0.8), (14.6, -12.2, 0.75), (19.2, -13.6, 0.85), (14.2, -14.6, 0.7), (18.6, -15.9, 0.7), (7.9, -12.0, 0.75)):       # low spiky rosettes on the island, under the view of the sign
        if dry(x, y, 0.2):
            agave(x, y, 0.05, r, (120, 146, 104), 17)


def street():
    """The rose walks out to the kerbs of Collins Avenue and 18th Street, round the corner."""
    yb = BACK(XA)
    beds = ((-1.15, 9.6), (29.9, 34.9))
    walk_round(XA, 127.6, yb, XA, False, 1.0, M.ROSE, 0.95, painted=9.0)
    xa, xb, n = XA, 30.9, 34
    kerb = [KY(xa + (xb - xa) * i / n) for i in range(n + 1)]
    for i in range(n):
        a, b = xa + (xb - xa) * i / n, xa + (xb - xa) * (i + 1) / n
        for j in range(4):
            q = []
            for x, k, t in ((a, kerb[i], j / 4), (b, kerb[i + 1], j / 4), (b, kerb[i + 1], (j + 1) / 4), (a, kerb[i], (j + 1) / 4)):
                q.append((x, k + 0.16 + (3.5 - 0.16) * t))
            G.poly("Stone", [(*p, 0.018) for p in q], L(M.ROSE) * 0.4, 0.3, want=Z)
            cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            G.poly("Stone", [(p[0] + (0.005 if p[0] < cx else -0.005), p[1] + (0.005 if p[1] < cy else -0.005), 0.03) for p in q], tone(M.ROSE, 0.055, 0.012), 0.2, uvo=(RNG.random(), RNG.random()), want=Z)
        c = tone((206, 202, 192), 0.05)
        G.poly("Stone", [(a, kerb[i], 0.032), (b, kerb[i + 1], 0.032), (b, kerb[i + 1] + 0.16, 0.032), (a, kerb[i] + 0.16, 0.032)], c, 0.2, want=Z)
        G.poly("Stone", [(a, kerb[i], -0.14), (b, kerb[i + 1], -0.14), (b, kerb[i + 1], 0.032), (a, kerb[i], 0.032)], c * 0.9, 0.3, want=(0, -1, 0))
    # the strip of planting against the side wall
    flat_poly("Ground", [(*p, 0.012) for p in rect(XA, 0.0, 0.0, 124.0)], (72, 58, 46), Z, 0.95)
    for a, b in ((-7.0 + 7.0, 5.9), (9.5, D + 0.1)):
        box("Stone", (XA - 0.0, a, 0), (XA + 0.14, b, 0.20), (196, 190, 178), 0.3, "xXyYZ")
        hedge(XA + 0.18, a + 0.1, -0.12 if b > 8 else XA + 0.9, b - 0.1, 0.0, 0.85 if b > 8 else 0.7, 42, 0.17, LIGHT_)
    box("Stone", (XA - 0.1, 6.0, 0.0), (0.0, 9.4, 0.032), (214, 208, 198), 0.2, "xyYZ")
    for y, h in ((12.0, 2.6), (18.3, 2.4), (21.7, 2.8), (27.6, 2.6), (31.4, 2.8), (35.6, 2.5)):
        banana(-0.95, y, 0.1, h * 0.95, 6, spread=0.6)
    for y in (10.1, 14.9, 24.5, 33.6):
        pot(-2.5, y, 0.03, 0.27, 0.6, (236, 234, 228), "ball")
    # a seagrape, bicycle stands, the bench and the blue post box (the signals and the street lamps are the game's own)
    tree(-4.9, 22.5, 6.2, 2.6, 0.0, 3, 0.16, 0.3, [(70, 100, 52), (82, 112, 58), (98, 126, 66), (88, 118, 60), (118, 116, 62)], "broad", 0.5)
    for k in range(6):
        y = 12.5 + 0.9 * k
        tube("Enamel", [(-6.9, y, 0.0), (-6.9, y, 0.75), (-6.55, y, 0.9), (-6.2, y, 0.75), (-6.2, y, 0.0)], 0.025, (186, 188, 190), 0.35, 7)
    steel = (176, 180, 182)
    x, y = 9.5, KY(9.5) + 2.35                                                    # the bus bench
    for k in range(4):
        box("Enamel", (x - 0.9, y - 0.22 + 0.13 * k, 0.45), (x + 0.9, y - 0.12 + 0.13 * k, 0.49), (64, 96, 92), 0.5)
    for k in range(3):
        box("Enamel", (x - 0.9, y + 0.27, 0.58 + 0.13 * k), (x + 0.9, y + 0.31, 0.68 + 0.13 * k), (64, 96, 92), 0.5)
    for dx in (-0.8, 0.0, 0.8):
        for p, q in (((x + dx, y - 0.2, 0.03), (x + dx, y - 0.2, 0.45)), ((x + dx, y + 0.29, 0.03), (x + dx, y + 0.29, 0.95))):
            beam(p, q, 0.05, 0.05, (60, 62, 64))
    x, y = 7.3, KY(7.3) + 0.6                                                     # the bus stop's sign
    tube("Enamel", [(x, y, 0.0), (x, y, 2.9)], 0.03, steel, 0.4, 8)
    box("Enamel", (x - 0.015, y - 0.02, 2.2), (x + 0.015, y + 0.43, 2.85), (38, 82, 140), 0.4)
    x, y = 13.0, KY(13.0) + 0.85
    for dx in (-0.2, 0.2):
        for dy in (-0.18, 0.18):
            box("Enamel", (x + dx - 0.03, y + dy - 0.03, 0.03), (x + dx + 0.03, y + dy + 0.03, 0.22), (38, 62, 120), 0.5)
    rbox("Enamel", (x - 0.26, y - 0.24, 0.2), (x + 0.26, y + 0.24, 1.05), (38, 62, 120), 0.45, 0.02, True)
    arc = [(0.24 * math.cos(t), 1.05 + 0.26 * math.sin(t)) for t in np.linspace(0, PI, 11)]
    for (a0, z0), (a1, z1) in zip(arc[:-1], arc[1:]):
        G.poly("Enamel", [(x - 0.26, y + a0, z0), (x + 0.26, y + a0, z0), (x + 0.26, y + a1, z1), (x - 0.26, y + a1, z1)], (38, 62, 120), 0.45, want=(0, a0 + a1, z0 + z1 - 2.1))
    for s in (-1, 1):
        G.poly("Enamel", [(x + 0.26 * s, y + a, z) for a, z in arc], (38, 62, 120), 0.45, want=(s, 0, 0))


# --- The pool court ----------------------------------------------------------------------------------------------------------------
PL = [tuple(p) for p in (M.POOL if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(M.POOL, M.POOL[1:] + M.POOL[:1])) > 0 else M.POOL[::-1])]
DK = 0.09                                                                        # the pool deck's level


def resample(P, d=0.30):
    P = rounded(P, 2)
    out = [P[0]]
    for p in P[1:]:
        if math.dist(p, out[-1]) > d:
            out.append(p)
    return out if math.dist(out[0], out[-1]) > d * 0.5 else out[:-1]


def grow(P, d):
    """shrink(), its loops in tight corners left out."""
    Q = shrink(P, d)
    keep = []
    for i, q in enumerate(Q):
        if min(math.dist(q, p) for p in P) > abs(d) * 0.90:
            keep.append(q)
    return keep


def ring(P, Q, z, colour, kind="Stone", alpha=0.25):
    """The flat band between two outlines (Q inside P)."""
    flat_poly(kind, [(*p, z) for p in P], colour, Z, alpha, holes=[[(*q, z) for q in Q]])


def drop_edge(P, z0, z1, colour, inward=True, kind="Enamel", alpha=0.2):
    for a, b in zip(P, P[1:] + P[:1]):
        o = V3(b[1] - a[1], a[0] - b[0]) * (-1 if inward else 1)
        G.poly(kind, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], colour, alpha, want=o)


def pool():
    """The scalloped pool: a white lip and a black line round it, a pale ring, the deep basin edged in black again."""
    P = resample(PL)
    lip, blk = grow(P, -0.34), grow(P, -0.0) if False else P
    inn = grow(P, 0.20)
    ring(lip, P, DK + 0.018, (226, 222, 212))
    drop_edge(lip, DK - 0.05, DK + 0.018, (206, 202, 192), False, "Stone")
    drop_edge(P, DK, DK + 0.018, (206, 202, 192), True, "Stone")
    ring(P, inn, DK + 0.014, (34, 36, 42), "Enamel", 0.25)
    zw = DK - 0.05
    drop_edge(inn, zw - 0.02, DK + 0.014, (34, 36, 42))
    R_ = [(M.POOL_X + w, y) for y, w in M.DEEP]
    L_ = [(M.POOL_X - w, y) for y, w in M.DEEP]
    B = resample(L_ + R_[::-1])                                                   # down the left, up the right: anticlockwise
    b1 = grow(B, 0.24)
    pale, blue = (132, 200, 222), (34, 138, 196)
    flat_poly("Enamel", [(*p, zw) for p in inn], lambda x, y, z: tone(pale, 0.03, 0.01), Z, 0.05, holes=[[(*p, zw) for p in B]])
    ring(B, b1, zw + 0.004, (30, 32, 38), "Enamel", 0.2)
    b2 = grow(b1, 0.10)
    ring(b1, b2, zw + 0.004, (214, 226, 228), "Enamel", 0.2)
    ys = [p[1] for p in b2]
    deep = lambda x, y, z: L(pale) * 0.25 + L(blue) * 0.75 * (0.85 + 0.15 * math.sin(y * 0.7 + x * 0.5))  # noqa: E731
    flat_poly("Enamel", [(*p, zw) for p in b2], deep, Z, 0.04)
    # the diving block, ladders
    (x0, x1), (y0, y1) = M.BLOCK["x"], M.BLOCK["y"]
    rbox("Stucco", (x0, y0, zw - 0.02), (x1, y1, DK + 0.62), (240, 240, 236), 0.10, 0.03)
    rbox("Stucco", (x0 + 0.25, y0 - 0.55, DK + 0.50), (x1 - 0.25, y0 + 0.02, DK + 0.62), (240, 240, 236), 0.10, 0.02, True)
    for x, y, t in ((5.15, 69.5, PI), (25.1, 69.5, 0.0), (14.9, 54.35, -PI / 2), (9.35, 84.0, 2.4), (21.0, 84.0, 0.7)):
        o, s = V3(math.cos(t), math.sin(t)), V3(-math.sin(t), math.cos(t))
        for k in (-0.24, 0.24):
            p = V3(x, y, 0) + s * k
            tube("Enamel", [p - o * 0.35 + Z * (zw - 0.05), p - o * 0.30 + Z * (DK + 0.62), p - o * 0.05 + Z * (DK + 0.86), p + o * 0.30 + Z * (DK + 0.80), p + o * 0.42 + Z * DK], 0.021, (206, 210, 212), 0.2, 8)


def paved(x0, y0, x1, y1, size, P):
    """Pale paving slab by slab, cut to the pool's outline (the lip covers the cut)."""
    nx, ny = round((x1 - x0) / size), round((y1 - y0) / size)
    sx_, sy_ = (x1 - x0) / nx, (y1 - y0) / ny
    e, m = 0.005, 4
    shades = (M.DECK, (206, 196, 178), (220, 212, 196))
    for j in range(ny):
        for i in range(nx):
            a, b, c, d = x0 + sx_ * i + e, x0 + sx_ * (i + 1) - e, y0 + sy_ * j + e, y0 + sy_ * (j + 1) - e
            us, vs = np.linspace(a, b, m + 1), np.linspace(c, d, m + 1)
            wet = np.array([[inside(P, u, v) for u in us] for v in vs]) if 3.5 < (a + b) / 2 < 26.8 and 52.0 < (c + d) / 2 < 91.0 else np.zeros((m + 1, m + 1), bool)
            col, uvo = tone(RNG.choice(shades), 0.035, 0.012), (RNG.random(), RNG.random())
            if not wet.any():
                G.poly("Stone", [(a, c, DK), (b, c, DK), (b, d, DK), (a, d, DK)], col, 0.25, uvo=uvo, want=Z)
                continue
            for p in range(m):
                for q in range(m):
                    if not wet[q:q + 2, p:p + 2].any():
                        G.poly("Stone", [(us[p], vs[q], DK), (us[p + 1], vs[q], DK), (us[p + 1], vs[q + 1], DK), (us[p], vs[q + 1], DK)], col, 0.25, uvo=uvo, want=Z)


def deck_court():
    """Pale paving to the hedges, loungers, striped umbrellas, planters for the date palms."""
    x0, x1, y0, y1 = 0.2, 29.3, D + 0.05, 91.0
    P = resample(PL)
    lip = grow(P, -0.34)
    soil = (72, 58, 46)
    flat_poly("Stone", [(*p, DK - 0.014) for p in rect(x0, y0, x1, y1)], L(M.DECK) * 0.94, Z, 0.25, holes=[[(*p, DK - 0.014) for p in lip]])
    flat_poly("Stone", [(*p, DK - 0.014) for p in rect(14.2, 26.8, W, y0)], L(M.DECK) * 0.94, Z, 0.25)
    flat_poly("Stone", [(*p, DK - 0.014) for p in rect(XW, 26.8, 14.2, y0)], L(M.DECK) * 0.94, Z, 0.25)
    paved(x0, y0, x1, y1, 0.92, P)
    # the raised restaurant terrace behind the lounge, its corner rounded, three round steps
    c, r = (19.5, 33.6), 3.0
    T_ = [(XW, 26.8), (W, 26.8), (W, 36.2)] + [(x, 36.2) for x in (23.0,)] + [(20.0 + 3.0 * math.cos(t), 33.2 + 3.0 * math.sin(t)) for t in np.linspace(PI / 2, PI, 10)] + [(17.0, 30.6), (XW, 30.6)]
    Q = Path.plan(T_)
    for k in range(5):
        h = TZ * (5 - k) / 5
        o = Q.outline(0.34 * k)
        prism("Stone", [tuple(p[:2]) for p in o], 0.0, h, (214, 206, 190), 0.2)
    tiles(XW + 0.1, 26.9, W - 0.1, 36.1, TZ + 0.012, 0.6, ((206, 198, 184), (214, 207, 194)), 0.007, lambda x, y: inside(shrink([tuple(p[:2]) for p in Q.outline(0)], 0.3), x, y), "Stone", 0.2, checker=True, spread=0.03)
    for x, y in ((21.2, 31.6), (24.9, 31.8), (22.9, 34.6)):
        parasol(x, y, TZ, 1.35, 2.4, True, 10)
    for k, (x, y) in enumerate(((14.0, 28.5), (17.0, 28.4), (20.0, 28.4), (23.0, 28.5), (25.8, 28.6), (20.6, 32.4), (22.0, 31.0), (24.2, 32.6), (25.7, 31.0), (22.3, 35.3), (23.9, 34.4))):
        cafe_set(x, y, TZ + 0.012, 2, 0.4 + 0.7 * k, colour=(226, 222, 212), seat=(52, 52, 54))
    # the date palms' round planters
    for x, y, k in M.DATES:
        lathe("Stucco", (x, y), [(0.80, DK), (1.02, DK + 0.30), (1.08, DK + 0.56), (1.08, DK + 0.64), (0.94, DK + 0.64), (0.90, DK + 0.50)], (238, 237, 232), 0.12, 32)
        lathe("Ground", (x, y), [(0.93, DK + 0.52), (0.0, DK + 0.54)], soil, 0.95, 20)
        leaves(lambda x=x, y=y: (lambda t, q: ((x + q * math.cos(t), y + q * math.sin(t), DK + 0.62 + 0.14 * RNG.random()), (math.cos(t) * 0.5, math.sin(t) * 0.5, 1)))(RNG.uniform(0, 6.28), 0.30 + 0.62 * RNG.random() ** 0.6),
               0.13, 190, [(70, 100, 52), (88, 118, 60), (196, 60, 44), (110, 138, 70)], 0.5)
    # loungers in rows with an umbrella between every pair
    n = 0
    for k in range(13):                                                          # along 18th Street's hedge
        y = 50.5 + 2.35 * k
        if all(math.dist((2.0, y), q[:2]) > 1.9 for q in M.DATES):
            lounger(2.1, y, PI + 0.03 * (k % 3 - 1), DK)
            n += 1
        if k % 3 == 1:
            parasol(1.25, y + 1.18, DK, 1.25, 2.35, k % 2 == 1, 10)
    for k in range(13):
        y = 50.5 + 2.35 * k
        if all(math.dist((27.9, y), q[:2]) > 1.9 for q in M.DATES):
            lounger(28.0, y, 0.03 * (k % 3 - 1), DK)
        if k % 3 == 1:
            parasol(28.75, y + 1.18, DK, 1.25, 2.35, k % 2 == 0, 10)
    for k in range(7):                                                           # the far end, facing the pool
        lounger(11.6 + 1.15 * k, 91.9 - 0.2, PI / 2, DK)
    for x, y in ((12.2, 93.2), (14.5, 93.6), (17.2, 93.2)):
        parasol(x, y, DK, 1.3, 2.4, False, 10)
    for k in range(4):                                                           # low tables and chairs by the building
        cafe_set(4.0 + 3.4 * k, 44.6 + 0.9 * (k % 2), DK, 3, 0.5 * k, colour=(226, 222, 212), seat=(52, 52, 54))
        parasol(4.0 + 3.4 * k + 0.1, 44.6 + 0.9 * (k % 2) + 0.05, DK, 1.35, 2.4, k % 2 == 0, 10)
    print("   loungers on the left", n)


def striped_cone(x, y, z0, z1, r, n=28):
    for k in range(n):
        a0, a1 = 2 * PI * k / n, 2 * PI * (k + 1) / n
        c = L((236, 232, 220) if k % 2 else (176, 138, 92))
        m = 4
        p = lambda a, t: V3(x + r * (1 - t) * math.cos(a), y + r * (1 - t) * math.sin(a), z0 + (z1 - z0) * (t * 0.75 + 0.25 * t * t))  # noqa: E731
        for j in range(m):
            q = [p(a0, j / m), p(a1, j / m), p(a1, (j + 1) / m), p(a0, (j + 1) / m)]
            q = q if j < m - 1 else q[:3]
            nn = V3(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 1.2)
            G.poly("Fabric", q, c, 0.5, want=nn)
            G.poly("Fabric", [v - Z * 0.006 for v in q], c, 0.5, want=-nn)
        e0, e1, o = p(a0, 0), p(a1, 0), V3(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2))
        low = [e1 + (e0 - e1) * t - Z * (0.20 + 0.08 * math.sin(PI * t)) for t in np.linspace(0, 1, 6)]
        for s in (1, -1):
            G.poly("Fabric", [e0 + o * 0.002 * s, e1 + o * 0.002 * s] + [v + o * 0.002 * s for v in low], c, 0.5, want=o * s)
    lathe("Enamel", (x, y), [(0.09, z1 - 0.06), (0.09, z1 + 0.04), (0.02, z1 + 0.10), (0.02, z1 + 0.55), (0.06, z1 + 0.62), (0.0, z1 + 0.70)], WHITE, 0.4, 12)


def beach_end():
    """The round bath house under its striped cone, the two white huts, the palm garden's path to the beach walk."""
    x, y, r = M.BATH
    n = 16
    for k in range(n):
        a0, a1 = 2 * PI * k / n, 2 * PI * (k + 1) / n
        f = Facet((x + (r - 0.35) * math.cos(a0), y + (r - 0.35) * math.sin(a0)), (x + (r - 0.35) * math.cos(a1), y + (r - 0.35) * math.sin(a1)))
        if k in (11, 13, 15):                                                 # the bar's open hatches toward the pool
            f.quad("Stucco", 0, f.L, 0, 1.08, 0, WALL)
            f.box("Stone", 0, f.L, 1.05, 1.13, -0.1, 0.30, (222, 218, 210), 0.2, "olrTB")
            f.quad("Stucco", 0, f.L, 2.45, 3.0, 0, WALL)
            f.quad("Stucco", 0, f.L, 1.13, 2.45, -0.9, (96, 74, 54), 0.3)
            for s, u in ((1, 0.0), (-1, f.L)):
                f.poly("Stucco", [(u, 1.13, -0.9), (u, 1.13, 0), (u, 2.45, 0), (u, 2.45, -0.9)], WALL, want=(s, 0, 0))
            f.poly("Stone", [(0, 1.13, -0.9), (f.L, 1.13, -0.9), (f.L, 1.13, -0.1), (0, 1.13, -0.1)], (150, 140, 128), want=(0, 1, 0))
        else:
            f.quad("Stucco", 0, f.L, 0, 3.0, 0, WALL)
            if k % 3 == 1:
                f.box("Enamel", 0.25, f.L - 0.25, 0.1, 2.2, 0, 0.03, (62, 86, 96), 0.4, "olrT")
    striped_cone(x, y, 2.85, 5.6, r + 0.35)
    for k in range(4):
        a = -PI / 2 + 0.42 * (k - 1.2)
        chair(x + (r + 0.55) * math.cos(a), y + (r + 0.55) * math.sin(a), a + PI, DK, (226, 222, 212), (52, 52, 54), "stool")
    for (x0, y0, x1, y1, h, doors) in ((23.7, 91.3, 28.95, 97.5, 3.6, 2), (24.4, 98.2, 29.75, 126.4, 3.8, 8)):
        fs = [Facet((x0, y0), (x1, y0)), Facet((x1, y0), (x1, y1)), Facet((x1, y1), (x0, y1)), Facet((x0, y1), (x0, y0))]
        for i, f in enumerate(fs):
            hs = [(f.L * (k + 0.5) / doors - 0.9, f.L * (k + 0.5) / doors + 0.9, 0.12, 2.5) for k in range(doors)] if i == 3 else [(f.L / 2 - 0.9, f.L / 2 + 0.9, 1.0, 2.4)] if i in (0, 2) else []
            fw(f, 0, f.L, 0, h, hs, WALL, step=(1.2, 1.0))
            for q in hs:
                rev(f, *q, 0, -0.1, WALL)
                (glass_doors(f, *q, 2, 0, M.FRAME, d=-0.1) if i == 3 else fixed(f, *q, 2, 1, room(None, "dark"), d=-0.1))
            rim(f, 0, f.L, h - 0.3, h, 0, 0.2)
        deck(rect(x0 + 0.1, y0 + 0.1, x1 - 0.1, y1 - 0.1), h - 0.3)
        awning(fs[3], 0.3, fs[3].L - 0.3, 3.05, 0.45, 1.5, WHITE, BLACK, 0.22, 0.07, width=0.34, ends=True)
    # the garden: sand and lawn, a path of pale slabs, hammocks
    flat_poly("Ground", [(*p, 0.02) for p in [(XA + 1.7, 91.0), (30.9, 91.0), (30.9, 127.6), (XA + 1.7, 127.6)]], (255, 255, 255), Z, 0.05)
    tiles(9.4, 91.0, 21.0, 96.4, DK, 0.92, (M.DECK, (206, 196, 178)), 0.010, None, "Stone", 0.25, spread=0.035)
    drop_edge(rect(9.4, 91.0, 21.0, 96.4), 0.0, DK, M.DECK, False, "Stone")
    tiles(14.0, 96.4, 16.2, 127.5, 0.06, (1.1, 0.8), (M.DECK, (206, 196, 178)), 0.05, None, "Stone", 0.25, spread=0.04)
    for a, b in (((8.0, 107.0), (11.2, 109.8)), ((18.0, 110.4), (21.4, 107.8)), ((7.0, 115.0), (11.4, 117.4))):
        a, b = V3(*a), V3(*b)
        for p in (a, b):
            tube("Enamel", [p, p + Z * 1.9], [0.07, 0.055], (120, 96, 70), 0.8, 8)
        t, s = b - a, np.cross(b - a, Z) / np.linalg.norm(b - a)
        sag = lambda u, v: a + t * (0.12 + 0.76 * u) + Z * (1.5 - 1.0 * math.sin(PI * (0.10 + 0.80 * u)) + 0.16 * (2 * v - 1) ** 2) + s * (v - 0.5) * 0.95 * math.sin(PI * (0.08 + 0.84 * u))  # noqa: E731
        cloth(sag, 10, 6, ((232, 228, 214), (206, 196, 172)))
        for e, p in ((0.0, a), (1.0, b)):
            for v in (0.0, 0.5, 1.0):
                tube("Enamel", [p + Z * 1.72, sag(e, v)], 0.008, (226, 220, 204), 0.7, 4, caps=False)
    box("Stone", (0.0, 127.3, 0), (13.6, 127.5, 0.9), WALL, 0.3, "xXyYZ")
    box("Stone", (16.6, 127.3, 0), (30.9, 127.5, 0.9), WALL, 0.3, "xXyYZ")


def court_plants():
    """Hedges and leaves down both sides of the pool, round the building's back and in the beach garden."""
    def along(x0, x1, y0, y1, h, big):
        hedge(x0, y0, x1, y1, 0.0, h, 10, 0.32, DEEP_)
        n = int((y1 - y0) / 2.6)
        for k in range(n):
            y = y0 + (y1 - y0) * (k + 0.5) / n + RNG.uniform(-0.5, 0.5)
            x = (x0 + x1) / 2
            if k % 2:
                banana(x, y, 0.1, RNG.uniform(2.6, 3.4), 6)
            else:
                bush((x, y, h * 0.9), (0.75, 1.1, 1.0), LIGHT_ if k % 4 else DEEP_, 0.42, "broad" if k % 4 else "small", 1.1)
    along(-1.35, 0.15, D + 0.4, 90.6, 1.9, True)
    along(29.35, 30.75, D + 0.4, 90.6, 2.1, True)
    along(-1.35, -0.2, 91.0, 127.0, 1.6, True)
    hedge(28.0, YU, 30.6, D, 0.0, 1.5, 14, 0.28, DEEP_)
    for k, (x, y) in enumerate(((1.2, 38.6), (3.2, 40.4), (9.8, 40.2), (11.0, 41.2), (16.2, 38.0), (18.0, 39.0), (26.4, 39.0), (28.2, 41.0), (28.4, 44.6), (1.0, 45.5))):
        bush((x, y, 0.6), (1.0, 1.0, 0.85), DEEP_ if k % 2 else LIGHT_, 0.40, "broad", 1.3)
        if k % 2 == 0:
            banana(x + 0.3, y + 0.3, 0.1, 2.9, 7)
    for k, (x, y) in enumerate(((2.0, 99.0), (6.4, 101.6), (2.4, 108.0), (5.0, 112.0), (19.4, 101.0), (22.6, 104.0), (22.4, 113.0), (18.6, 119.0), (11.0, 104.0), (10.8, 121.0), (3.6, 119.6), (21.8, 123.6), (7.6, 125.0), (18.6, 126.0))):
        bush((x, y, 0.8), (1.5, 1.4, 1.15), DEEP_ if k % 2 else LIGHT_, 0.46, "small" if k % 3 else "broad", 1.0)


# --- All of it --------------------------------------------------------------------------------------------------------------------
def model():
    was = 0
    parts = (bay, pylon, front, crown, side, back, entrance, terrace, garden, street, pool, deck_court, beach_end, court_plants)
    for part in parts[:8] if os.environ.get("RALEIGH_BARE") else parts:
        part()
        now = sum(G.count().values())
        print("PART %-15s %7d" % (part.__name__, now - was))
        was = now
    n = G.count()
    print("TRIANGLES", sum(n.values()), n, "LIGHTS", len(M.lights()))


m_ = M.CAMERAS
VIEWS = standard_views(W, 39.0, 40.0)
VIEWS.update(
    day=dict(eye=(-13.5, -47.0, 2.2), at=(13.0, 2.0, 17.8), fov=58),
    front=dict(eye=(14.0, -60.0, 19.0), at=(14.0, 0, 18.4), fov=43),
    street=dict(eye=(-5.2, -29.6, 1.75), at=(11.5, -3.0, 9.4), fov=66),
    close=dict(eye=(14.4, -13.4, 1.9), at=(18.2, -2.0, 5.0), fov=62),
    left=dict(eye=(-21.0, 47.0, 9.0), at=(2.0, 14.0, 13.5), fov=60),
    door=dict(eye=(-7.4, 2.6, 1.7), at=(0.0, 9.0, 3.2), fov=58),
    right=dict(eye=(58.0, -42.0, 38.0), at=(16.0, 10.0, 15.0), fov=42),
    back=dict(eye=(30.0, 122.0, 36.0), at=(12.5, 30.0, 9.0), fov=50),
    above=dict(eye=(14.0, 46.0, 96.0), at=(14.0, 46.5, 0.0), fov=62),
    court=dict(eye=(15.2, 103.0, 7.5), at=(14.6, 40.0, 9.5), fov=58),
    poolside=dict(eye=(5.0, 49.0, 2.4), at=(17.6, 76.0, 2.0), fov=60),
    down=dict(eye=(14.0, 33.0, 31.0), at=(15.0, 72.0, 0.0), fov=56),
    rear=dict(eye=(9.0, 52.0, 3.4), at=(17.5, 27.0, 6.4), fov=64),
    crown=dict(eye=(-8.0, -32.0, 36.0), at=(12.0, 4.0, 32.0), fov=38),
    terrace=dict(eye=(27.6, -11.0, 3.2), at=(13.0, -2.5, 3.6), fov=62),
    corner=dict(eye=(-12.0, -22.0, 24.0), at=(3.0, 2.0, 23.0), fov=34),
    mL=dict(eye=(8.494, -33.591, 18.087), yaw=-0.00179, pitch=0.00649, fov=71.5, shiftx=0.1113, shift=-0.0155, size=(682, 904)),
    mF1=m_["F1"], match=m_["P1"], mP2=m_["P2"], mP4=m_["P4"], mN1=m_["N1"], mN2=m_["N2"], mN3=m_["N3"])

if __name__ == "__main__":
    if os.environ.get("RALEIGH_SUN"):                                            # the pool side by morning
        M.SUN = tuple(float(v) for v in os.environ["RALEIGH_SUN"].split(","))
    run(model, VIEWS, clear=(435576057, 435729332, 435807524))
