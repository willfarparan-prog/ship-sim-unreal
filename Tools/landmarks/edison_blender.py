"""The Edison Hotel in Blender: see edison.py for sources and sizes.

  Tools/landmarks/bl.sh edison [--reuse] [--draft] [--audit] [--render day front street close side night night_street match ...]
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deco_kit  # noqa: E402
import edison as M  # noqa: E402
from deco_kit import *  # noqa: E402,F401,F403
from deco_kit import G, Facet, L, PI, Path, Z  # noqa: E402

W, D, RC, PV = M.W, M.D, M.RECESS, M.PAV
C0, C1, PR = M.C0, M.C1, M.PROUD
R0, R1, E0, SX, SY, ST = M.R0, M.R1, M.E0, M.SX, M.SY, M.STAIR
WALL, CREAM, BLUE, LILAC, RED, PINK = M.WALL, M.CREAM, M.BLUE, M.LILAC, M.RED, M.PINK
COPE = (192, 203, 214)
WHITE = (246, 245, 240)
FRAME = (240, 240, 236)
OCHRE = (222, 176, 92)
INK = (30, 30, 32)
TEAK = (176, 118, 70)
CANE = (206, 162, 100)
begin(M, seed=1935, wall=WALL, trim=WHITE, frame=FRAME, glass=(96, 112, 118), lit=0.42, roof=(152, 158, 156), drips=(5.22, 15.24, 17.1))
RNG = deco_kit.RNG
V3 = lambda x, y, z=0.0: np.array([x, y, z], float)  # noqa: E731

FR = Facet((0, 0), (W, 0))              # the front: u = x
EA = Facet((W, 0), (W, D))              # 10th Street: u = y
WE = Facet((W - RC, D), (SX, D))        # the alley: u = W - RC - x
SO = Facet((0, D), (0, 0))              # the court: u = D - y (its back part SX further in)
WU = lambda x: W - RC - x  # noqa: E731
SU = lambda y: D - y  # noqa: E731


# --- Pieces ---------------------------------------------------------------------------------------------------
def fw(f, u0, u1, z0, z1, holes=(), colour=None, paint=(), d=0.0, step=(0.5, 0.6), foot=True, kind="Stucco", dirt=1.0):
    """A weathered wall on facet f, d out from it."""
    if not hasattr(f, "path"):
        f.path = Path.plan([tuple(f.at(0, 0)[:2]), tuple(f.at(f.L, 0)[:2])], closed=False)
    wall(f.path, u0, u1, z0, z1, holes, colour, paint, kind, d, foot, step=step, dirt=dirt)


def rev(f, u0, u1, z0, z1, d0, d1, colour, top=True, bottom=True, kind="Stucco"):
    """The cheeks, head and foot of an opening from d0 in to d1."""
    c = L(colour)
    f.poly(kind, [(u0, z0, d0), (u0, z0, d1), (u0, z1, d1), (u0, z1, d0)], c, want=(1, 0, 0))
    f.poly(kind, [(u1, z0, d0), (u1, z0, d1), (u1, z1, d1), (u1, z1, d0)], c, want=(-1, 0, 0))
    if bottom:
        f.poly(kind, [(u0, z0, d0), (u1, z0, d0), (u1, z0, d1), (u0, z0, d1)], dirty(colour, 0.15), want=(0, 1, 0))
    if top:
        f.poly(kind, [(u0, z1, d0), (u1, z1, d0), (u1, z1, d1), (u0, z1, d1)], c, want=(0, -1, 0))


def arc_(uc, zs, r, rise=None, n=20, a0=180.0, a1=0.0):
    rise = r if rise is None else rise
    return [(uc + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), zs + rise * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def spandrel(f, uc, r, zs, ztop, d0, d1, colour, under=None, half=None, n=20):
    """Closes the corners over a round arch (springing at zs, radius r) up to ztop; its soffit goes in from d0 to d1.
    half: the hole's half width where it is wider than the arch."""
    a = arc_(uc, zs, r, n=n)
    for p, q in zip(a[:-1], a[1:]):
        f.poly("Stucco", [(*p, d0), (*q, d0), (q[0], ztop, d0), (p[0], ztop, d0)], [weather(colour, p[0], z, False) for z in (p[1], q[1], ztop, ztop)])
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        f.poly("Stucco", [(*p, d0), (*q, d0), (*q, d1), (*p, d1)], L(under or colour) * 0.97, want=(uc - m[0], zs - m[1] - 0.02, 0),
               normals=[(uc - v[0], zs - v[1], 0) for v in (p, q, q, p)])
    if half:
        for s in (-1, 1):
            u = sorted((uc + s * r, uc + s * half))
            f.quad("Stucco", *u, zs, ztop, d0, colour)


def ring(f, uc, zs, r0, r1, d0, d1, colour, n=28, a0=180.0, a1=0.0, kind="Stucco", alpha=0.12):
    """A raised half round moulding from r0 to r1, standing from d0 out to d1."""
    a, b = arc_(uc, zs, r0, n=n, a0=a0, a1=a1), arc_(uc, zs, r1, n=n, a0=a0, a1=a1)
    for k in range(n):
        f.poly(kind, [(*a[k], d1), (*a[k + 1], d1), (*b[k + 1], d1), (*b[k], d1)], colour, alpha)
        for q, s in ((a, -1), (b, 1)):
            m = ((q[k][0] + q[k + 1][0]) / 2 - uc, (q[k][1] + q[k + 1][1]) / 2 - zs)
            f.poly(kind, [(*q[k], d0), (*q[k + 1], d0), (*q[k + 1], d1), (*q[k], d1)], colour, alpha, want=(m[0] * s, m[1] * s, 0))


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


def panel(p, q, z0, z1, colour, kind="Stucco", alpha=0.12, back=False):
    """An upright sheet from plan point p to q, seen from its right-hand side."""
    n = V3(q[1] - p[1], p[0] - q[0])
    a = [(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)]
    G.poly(kind, a, colour, alpha, want=n)
    if back:
        G.poly(kind, a, colour, alpha, want=-n)


def win(f, u0, u1, z0, z1, d0=0.0, leaves=2, panes=1, rows=5, depth=0.17, sill_=True, alpha=None, blue=BLUE):
    """The Edison's casement: blue grey cheeks and sill, white leaves of small panes."""
    rev(f, u0, u1, z0, z1, d0, d0 - depth, blue)
    d, c = d0 - depth, tone(FRAME, 0.03, 0.005)
    alpha = deco_kit.room() if alpha is None else alpha
    frame_(f, u0, u1, z0, z1, d, 0.042, 0.06, c)
    lo, hi, a, b = z0 + 0.042, z1 - 0.042, u0 + 0.042, u1 - 0.042
    m, h = (a + b) / 2, 0.062
    if leaves == 2:
        f.box("Enamel", m - h, m + h, lo, hi, d, d + 0.068, c, 0.42, "olr")
    for p, q in (((a, m - h), (m + h, b)) if leaves == 2 else ((a, b),)):
        for e in (p, q - 0.032):                                              # the leaf's own stiles
            f.box("Enamel", e, e + 0.032, lo, hi, d, d + 0.044, c, 0.42, "olr")
        p, q = p + 0.032, q - 0.032
        pane(f, p, q, lo, hi, d + 0.008, alpha)
        for k in range(1, panes):
            x = p + (q - p) * k / panes
            f.box("Enamel", x - 0.011, x + 0.011, lo, hi, d, d + 0.028, c, 0.42, "olr")
        for k in range(rows + 1):
            z, w = lo + (hi - lo) * k / rows, 0.012 if 0 < k < rows else 0.028
            f.box("Enamel", p, q, max(lo, z - w), min(hi, z + w), d, d + 0.030, c, 0.42, "oTB")
    if sill_:
        f.box("Stucco", u0 - 0.06, u1 + 0.06, z0 - 0.11, z0, d0, d0 + 0.055, blue, 0.14, "olrTB")


def diamond(f, uc, zc, w, h, d0, d1, colour=WHITE):
    f.shape("Stucco", [[(uc - w, zc), (uc, zc - h), (uc + w, zc), (uc, zc + h)]], d1, colour, 0.12, d0)


def lunette(f, uc, r, d0=0.0, colour=FRAME):
    """The white gridded fanlight in the head of an arch, on its heavy transom, a row of panes under that."""
    d, zs, z0, z1, z2 = d0 - 0.10, M.SPRING, 3.31, 3.42, 3.70
    c, alpha = tone(colour, 0.02, 0.004), deco_kit.room(None, "dark")
    q = r - 0.02
    top = [p for p in arc_(uc, zs, q, n=24)]
    f.poly("Glass", [(uc - q, z1, d), (uc + q, z1, d)] + [(*p, d) for p in top[::-1]], deco_kit.STYLE.glass, alpha, normals=[(0.004, 0.006, 1)] * (len(top) + 2))
    ring(f, uc, zs, q - 0.055, q + 0.02, d, d + 0.07, c, 24, kind="Enamel", alpha=0.42)
    for s in (-1, 1):
        u = sorted((uc + s * (q - 0.055), uc + s * (q + 0.02)))
        f.box("Enamel", *u, z1, zs, d, d + 0.07, c, 0.42, "olr")
    f.box("Enamel", uc - r - 0.07, uc + r + 0.07, z0, z1, d, d0 + 0.06, c, 0.42, "olrTBi")
    f.box("Enamel", uc - q, uc + q, z2, z2 + 0.10, d, d0 - 0.005, c, 0.42, "oTB")
    f.poly("Stucco", [(uc - r, z0, d0 - 0.45), (uc + r, z0, d0 - 0.45), (uc + r, z0, d), (uc - r, z0, d)], CREAM, want=(0, -1, 0))
    n = 8 if r > 0.95 else 7
    for k in range(1, n):
        u = uc - q + 2 * q * k / n
        zt = zs + math.sqrt(max(0.0, (q - 0.04) ** 2 - (u - uc) ** 2))
        f.box("Enamel", u - 0.012, u + 0.012, z1, zt, d, d + 0.032, c, 0.42, "olr")
    for z in (z2 + 0.10 + 0.26, z2 + 0.10 + 0.54):
        if z < zs + r - 0.12:
            h = math.sqrt((q - 0.04) ** 2 - (z - zs) ** 2)
            f.box("Enamel", uc - h, uc + h, z - 0.012, z + 0.012, d, d + 0.030, c, 0.42, "oTB")


JOINT = L(CREAM) * np.array([0.52, 0.47, 0.42])


def scored(f, u0, u1, z0, z1, arches, r1, d0=0.0, course=0.335, foot=3.34):
    """Ashlar joints drawn in the plaster over a row of arches [(centre, half)]: level courses, voussoirs that
    break up to the next course; a dark line with a lit lip under it."""
    d = d0 + 0.0022
    zs = M.SPRING
    lv = [z for z in np.arange(z1 - 0.32, foot, -course)]

    def line(p, q, w=0.013):
        t = np.array([q[0] - p[0], q[1] - p[1]])
        ln = np.linalg.norm(t)
        if ln < 0.03:
            return
        n = np.array([-t[1], t[0]]) / ln * w / 2
        n = n if n[1] > 0 or abs(n[1]) < 1e-9 else -n
        f.poly("Stucco", [(p[0] - n[0], p[1] - n[1], d), (q[0] - n[0], q[1] - n[1], d), (q[0] + n[0], q[1] + n[1], d), (p[0] + n[0], p[1] + n[1], d)], JOINT, 0.3)
        lip = n * 1.9
        f.poly("Stucco", [(p[0] - lip[0], p[1] - lip[1], d), (q[0] - lip[0], q[1] - lip[1], d), (q[0] - n[0], q[1] - n[1], d), (p[0] - n[0], p[1] - n[1], d)], L(CREAM) * 1.12, 0.12)
    for i, z in enumerate(lv):
        cuts = [(c - math.sqrt(max(0, (r + r1) ** 2 - (z - zs) ** 2)), c + math.sqrt(max(0, (r + r1) ** 2 - (z - zs) ** 2))) for c, r in arches if abs(z - zs) < r + r1]
        for a, b in clip_spans(u0, u1, cuts):
            line((a, z), (b, z))
            zu = z + course if i else z1                                                    # upright joints in the course above
            if b - a > 1.6 or i == 0:
                n = max(1, round((b - a) / 1.35))
                for k in range(n):
                    u = a + (b - a) * (k + (0.5 if i % 2 else 0.18)) / n
                    if all(math.hypot(u - c, max(0, z - zs)) > r + r1 + 0.05 for c, r in arches):
                        line((u, z), (u, zu))
    for c, r in arches:
        for t in (12, 34, 56, 77, 103, 124, 146, 168):
            a = math.radians(t)
            far = r + r1 * (1.0 if t in (77, 103, 12, 168) else 1.12)
            line((c + (r + 0.012) * math.cos(a), zs + (r + 0.012) * math.sin(a)), (c + far * math.cos(a), zs + far * math.sin(a)))
        ts = [12, 34, 56, 77, 103, 124, 146, 168]
        for t, v in zip(ts[:-1], ts[1:]):                                                     # the voussoirs' stepped backs
            a, b = math.radians(t), math.radians(v)
            fa, fb = (r + r1 * (1.0 if q in (77, 103, 12, 168) else 1.12) for q in (t, v))
            p, q = (c + fa * math.cos(a), zs + fa * math.sin(a)), (c + fb * math.cos(b), zs + fb * math.sin(b))
            m = (p[0], q[1]) if (p[1] < q[1]) == (abs(p[0] - c) > abs(q[0] - c)) else (q[0], p[1])
            if t == 77:
                line(p, q)
            else:
                line(p, m)
                line(m, q)


def twist(f, uc, d, z0, z1, r, pitch, colour, deep=0.17, step=0.055, sides=11, strands=2):
    """A twisted (Solomonic) column standing before facet f, its axis d out: the visible 220 degrees."""
    n = max(4, int((z1 - z0) / step))
    ts = np.linspace(-1.95, 1.95, sides + 1)
    rad = lambda t, z: r * (1 + deep * math.cos(strands * t - 2 * PI * z / pitch))  # noqa: E731

    def at(t, z):
        q = rad(t, z)
        return (uc + q * math.sin(t), z, d + q * math.cos(t))

    def nrm(t, z):
        w = strands * t - 2 * PI * z / pitch
        rt, rz = -r * deep * strands * math.sin(w), r * deep * 2 * PI / pitch * math.sin(w)
        q = rad(t, z)
        return (math.sin(t) - rt / q * math.cos(t), -rz, math.cos(t) + rt / q * math.sin(t))
    c = L(colour)
    for k in range(n):
        za, zb = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        for a, b in zip(ts[:-1], ts[1:]):
            q = [(a, za), (b, za), (b, zb), (a, zb)]
            f.poly("Stucco", [at(*v) for v in q], [c * (0.80 + 0.20 * (rad(*v) / r - 1 + deep) / (2 * deep)) for v in q], 0.12, normals=[nrm(*v) for v in q],
                   want=(math.sin((a + b) / 2), 0, math.cos((a + b) / 2)))


def capital(f, uc, d, z0, z1, r, colour, w=None):
    """A small Corinthian capital: a bell in two tiers of curling leaves, volutes, a thin abacus."""
    h, w = z1 - z0, w or r * 1.75
    p = f.at(uc, 0, d)
    lathe("Stucco", (p[0], p[1]), [(r * 1.02, z0), (r * 1.18, z0 + h * 0.05), (r * 1.0, z0 + h * 0.10), (r * 1.0, z0 + h * 0.45), (r * 1.35, z0 + h * 0.85)], colour, 0.14, 12)
    for tier, (za, ln, out, ph) in enumerate(((0.08, 0.42, 0.55, 0.0), (0.34, 0.48, 0.75, 0.5))):
        for k in range(-3, 4):
            t = (k + ph) * PI / 4
            if abs(t) > 2.1:
                continue
            o, s = (math.sin(t), math.cos(t)), (math.cos(t), -math.sin(t))
            wv = r * 0.42
            pts = [(1.02, 0.0, 0.8), (1.10, 0.45, 1.0), (1.25, 0.80, 0.95), (1.25 + out * 0.45, 1.0, 0.7), (1.25 + out * 0.62, 0.86, 0.25)]
            row = [[(uc + o[0] * r * a + s[0] * wv * v * e, z0 + h * (za + ln * b), d + o[1] * r * a + s[1] * wv * v * e) for e in (-1, 0, 1)] for a, b, v in pts]
            for j in range(4):
                for i in range(2):
                    q = [row[j][i], row[j][i + 1], row[j + 1][i + 1], row[j + 1][i]]
                    cc = [L(colour) * v for v in (0.78, 0.78, 1.0, 1.0)]
                    f.poly("Stucco", q, cc, 0.12, want=(o[0], 0.35 if j == 3 else 0.0, o[1]))
                    if j >= 2:
                        f.poly("Stucco", [(a, b + (0.003 if j == 2 else -0.003), c - 0.002) for a, b, c in q], L(colour) * 0.72, 0.12, want=(-o[0], -0.6, -o[1]))
    for s in (-1, 1):                                                            # the corner volutes
        q = f.at(uc + s * w * 0.72, z0 + h * 0.80, d + w * 0.72)
        t = f.T * s * 0.707 + f.N * 0.707
        c = [q + t * 0.055 * math.cos(a) + Z * 0.055 * math.sin(a) for a in np.linspace(-0.6, 4.6, 9)]
        tube("Stucco", [f.at(uc + s * r * 0.9, z0 + h * 0.5, d + r * 0.9)] + [f.at(uc + s * w * 0.55, z0 + h * 0.92, d + w * 0.55)] + c, 0.020, colour, 0.14, 5)
    f.box("Stucco", uc - w, uc + w, z1 - h * 0.12, z1, d - w * 0.8, d + w, colour, 0.14, "olrTB")


def scallops(f, u0, u1, zb, zt, n, d0, colour, out=0.065):
    """A corbel table: a row of little hanging arches."""
    p = (u1 - u0) / n
    r = p / 2 - 0.035
    pts = [(u0, zt), (u0, zb)]
    for k in range(n):
        c = u0 + p * (k + 0.5)
        pts += [(c - r, zb)] if k else [(c - r, zb)]
        pts += arc_(c, zb + 0.06, r, n=8)
        pts += [(c + r, zb)]
    pts += [(u1, zb), (u1, zt)]
    f.shape("Stucco", [pts[::-1]], d0 + out, colour, 0.12, d0)


def lattice(f, u0, u1, z0, z1, d0, d1):
    """The parapet's pierced panel: two zigzags that cross, open between."""
    rev(f, u0, u1, z0, z1, d0, d1, OCHRE)
    rev_c = [(255, 232, 178), (240, 204, 132)]
    n = 4
    p = (u1 - u0) / n
    for k in range(n):
        for i, (a, b) in enumerate(((z0, z1), (z1, z0))):
            beam(f.at(u0 + p * k, a, d0 - 0.06 - 0.012 * i), f.at(u0 + p * (k + 1), b, d0 - 0.06 - 0.012 * i), 0.09, 0.065, rev_c[0], "Stucco", 0.12, side=f.N)


def balustrade(f, u0, u1, d=0.0, z0=0.22, zt=1.20):
    """Cream slabs with cut-outs under a blue rail."""
    f.box("Stucco", u0, u1, 0.0, z0 + 0.18, d - 0.16, d - 0.02, CREAM, 0.16, "oiT")
    f.box("Stucco", u0, u1, zt - 0.11, zt, d - 0.20, d + 0.03, BLUE, 0.14, "oiTB")
    n = max(2, round((u1 - u0) / 0.52))
    w = (u1 - u0) / n
    back = Facet(f.at(u1, 0, d - 0.14), f.at(u0, 0, d - 0.14))
    for k in range(n):
        a, b, lo, hi = u0 + w * k + 0.09, u0 + w * (k + 1) - 0.09, z0 + 0.18, zt - 0.11
        m, h = (a + b) / 2, (b - a) / 2
        holes = [[(m - h * 0.48, lo + 0.22), (m + h * 0.48, lo + 0.22), (m + h * 0.48, hi - 0.10), (m - h * 0.48, hi - 0.10)],
                 [(m - h * 0.48, lo + 0.06), (m + h * 0.48, lo + 0.06), (m + h * 0.48, lo + 0.14), (m - h * 0.48, lo + 0.14)]]
        out = [(a, lo), (b, lo), (b, hi), (a, hi)]
        f.shape("Stucco", [out] + holes, d - 0.04, CREAM, 0.14, d - 0.14)
        back.shape("Stucco", [[(u1 - p, q) for p, q in lp][::-1] for lp in [out] + holes], 0.0, CREAM, 0.14)


def circles(f, u0, u1, z0, z1, n, d0, ground, disc, rim, r=None):
    """A frieze of discs in raised rings."""
    f.box("Stucco", u0, u1, z0, z1, d0, d0 + 0.02, ground, 0.14, "olrTB")
    w = (u1 - u0) / n
    r = r or min(w, z1 - z0) * 0.44
    for k in range(n):
        c, zc = u0 + w * (k + 0.5), (z0 + z1) / 2
        f.poly("Stucco", [(*q, d0 + 0.024) for q in circle(c, zc, r * 0.86, 18)], disc)
        ring(f, c, zc, r * 0.82, r, d0 + 0.02, d0 + 0.045, rim, 18, 0.0, 360.0)


# --- The street fronts ----------------------------------------------------------------------------------------------
F_ALL = (M.F2, M.F3, M.F4)
CZ0, CZ1 = M.CORNICE
MOULD = [(0.0, CZ0), (0.045, CZ0), (0.055, CZ0 + 0.045), (0.10, CZ0 + 0.07), (0.115, CZ0 + 0.13), (0.17, CZ0 + 0.17), (0.20, CZ0 + 0.19), (0.20, CZ1 - 0.02), (0.18, CZ1), (0.0, CZ1 + 0.015)]
ARC_TOP = lambda r: M.SPRING + r  # noqa: E731
FLOOR = 0.45


def parapet_bays(f, spans, u0, u1, d=0.0, zr=15.10):
    """Fillets' ground, pierced panels and the parapet's inside along [u0, u1]; spans: the panels."""
    z0, z1 = M.PIERCED
    holes = [(a, b, z0 + 0.02, z1) for a, b in spans]
    fw(f, u0, u1, M.FILLET[1] - 0.05, M.TOP - 0.10, holes, CREAM, d=d, foot=False)
    for a, b in spans:
        lattice(f, a, b, z0 + 0.02, z1, d, d - 0.20)
    ff = Facet(f.at(u1, 0, d - 0.20), f.at(u0, 0, d - 0.20))
    fw(ff, 0, ff.L, zr, M.TOP - 0.10, [(u1 - b, u1 - a, z0 + 0.02, z1) for a, b in spans], WALL, foot=False, step=(1.5, 1.2))


def front():
    arches = [(c, r) for c, r in M.FRONT_ARCHES]
    holes = [(c - r, c + r, 0.0, ARC_TOP(r)) for c, r in arches]
    for a, b, d in ((0, C0, 0.0), (C0, C1, PR), (C1, W, 0.0)):
        fw(FR, a, b, 0.0, CZ0 + 0.05, [h for h in holes if a <= h[0] < b], CREAM, d=d)
        scored(FR, a, b, 0.0, CZ0, [q for q in arches if a <= q[0] < b], 0.42, d)
    for c, r in arches:
        d = PR if C0 < c < C1 else 0.0
        spandrel(FR, c, r, M.SPRING, ARC_TOP(r), d, -0.36, CREAM)
        rev(FR, c - r, c + r, 0.0, M.SPRING, d, -0.36, CREAM, top=False, bottom=False)
        lunette(FR, c, r, d)
        balustrade(FR, c - r, c + r, d - 0.08)
    # the upper floors: corner bays, then the centre block with its strips and the great arch
    for k, (a, b) in enumerate(((0, C0), (C1, W))):
        u0, u1 = M.BAYS[k]
        fw(FR, a, b, CZ0 + 0.05, M.FILLET[1], [(u0, u1, *z) for z in F_ALL], foot=False)
        for z in F_ALL:
            win(FR, u0, u1, *z)
        parapet_bays(FR, [(u0 - 0.25, u1 + 0.25)], a, b)
    zb, strip_ = 6.10, 0.58
    hs = []
    for a, b in M.SINGLES:
        hs.append(((a + b) / 2 - strip_, (a + b) / 2 + strip_, zb, 14.02 + strip_))
    ra, rz = M.BIG_ARCH["inner"], M.BIG_ARCH["z"]
    hs.append((M.MID - ra, M.MID + ra, zb, rz + ra))
    fw(FR, C0, C1, CZ0 + 0.05, M.CENTRE_TOP - 0.2, hs, d=PR, foot=False)
    for (a, b), h in zip(M.SINGLES, hs):
        c, d = (a + b) / 2, PR - 0.055
        spandrel(FR, c, strip_, 14.02, h[3], PR, d, WALL)
        rev(FR, h[0], h[1], zb, 14.02, PR, d, WALL, top=False)
        fw(FR, h[0], h[1], zb, 14.02, [(a, b, *z) for z in F_ALL], d=d, foot=False)
        FR.poly("Stucco", [(h[0], 14.02, d), (h[1], 14.02, d)] + [(*q, d) for q in arc_(c, 14.02, strip_)[::-1][1:-1]], WALL)
        for z in F_ALL:
            win(FR, a, b, *z, d0=d, sill_=z is not M.F2)
        r = (b - a) / 2
        FR.poly("Stucco", [(*q, d + 0.004) for q in arc_(c, M.F4[1] + 0.02, r, n=18)], BLUE)
        ring(FR, c, M.F4[1] + 0.02, r, r + 0.045, d, d + 0.03, WHITE, 18)
        diamond(FR, c, M.F4[1] + 0.22, 0.10, 0.13, d, d + 0.025)
        for s in (-1, 1):                                                       # the strip's thin edge
            FR.tube("Stucco", [(c + s * (strip_ + 0.012), zb, PR + 0.004), (c + s * (strip_ + 0.012), 14.02, PR + 0.004)], 0.016, WHITE, 0.14, 6)
        FR.tube("Stucco", [(*q, PR + 0.004) for q in arc_(c, 14.02, strip_ + 0.012, n=18)], 0.016, WHITE, 0.14, 6)
    # the middle group
    c, d = M.MID, PR - 0.12
    pairs = [(c - M.PAIR[1], c - M.PAIR[0]), (c + M.PAIR[0], c + M.PAIR[1])]
    spandrel(FR, c, ra, rz, rz + ra, PR, d, WALL, BLUE, n=28)
    rev(FR, c - ra, c + ra, zb, rz, PR, d, WALL, top=False)
    zi = M.F4[1] + 0.03
    fw(FR, c - ra, c + ra, zb, zi, [(*p, *z) for p in pairs for z in F_ALL], paint=[(c - 0.19, c + 0.19, zb, zi, PINK)], d=d, foot=False)
    FR.poly("Stucco", [(c - ra, zi, d), (c + ra, zi, d), (c + ra, rz, d)] + [(*q, d) for q in arc_(c, rz, ra, n=28)[::-1][1:-1]] + [(c - ra, rz, d)], tone(PINK, 0.0))
    for a, b in pairs:
        for z in F_ALL:
            win(FR, a, b, *z, d0=d, sill_=z is not M.F2)
        m, r = (a + b) / 2, (b - a) / 2 + 0.01
        FR.shape("Stucco", [arc_(m, zi, r, n=18)[::-1]], d + 0.02, BLUE, 0.12, d)
        ring(FR, m, zi, r - 0.01, r + 0.035, d, d + 0.045, WHITE, 18)
        diamond(FR, m, zi + 0.20, 0.10, 0.13, d + 0.02, d + 0.045)
    for u, z in ((0, 0.13), (0, -0.13), (0.14, 0), (-0.14, 0)):
        diamond(FR, c + u, rz + 0.66 + z, 0.10, 0.10, d, d + 0.03)
    ring(FR, c, rz, ra + 0.03, M.BIG_ARCH["outer"], PR, PR + 0.05, BLUE, 32)
    ring(FR, c, rz, ra + 0.10, M.BIG_ARCH["outer"] - 0.07, PR + 0.05, PR + 0.07, tone(COPE, 0.0), 32)
    for s in (-1, 1):                                                           # the side shafts
        u = c + s * (ra + 0.13)
        p = FR.at(u, 0, PR + 0.01)
        lathe("Stucco", (p[0], p[1]), [(0.115, CZ1 + 0.55), (0.115, CZ1 + 0.63), (0.085, CZ1 + 0.68), (0.075, CZ1 + 0.74), (0.072, 13.66)], WHITE, 0.12, 12)
        capital(FR, u, PR + 0.01, 13.64, rz + 0.02, 0.085, WHITE, 0.16)
    ax = d + 0.13
    p = FR.at(c, 0, ax)
    lathe("Stucco", (p[0], p[1]), [(0.17, 6.14), (0.17, 6.22), (0.135, 6.26), (0.145, 6.31), (0.115, 6.36)], WHITE, 0.12, 14)
    twist(FR, c, ax, 6.34, 13.66, 0.108, 0.46, WHITE)
    capital(FR, c, ax, 13.62, 14.14, 0.11, WHITE, 0.20)
    # corbel table and coping of the centre block
    scallops(FR, C0 + 0.02, C1 - 0.02, 17.14, 17.52, 20, PR, WHITE)
    top = M.CENTRE_TOP
    B = Path.plan([(C0, 0.41), (C0, -PR), (C1, -PR), (C1, 0.41)], closed=False, arris=0.006)
    band(B, 0, B.length, [(0.0, 17.50), (0.07, 17.50), (0.10, 17.58), (0.10, 17.66), (0.17, 17.74), (0.19, 17.76), (0.19, top - 0.02), (0.17, top), (-0.45, top + 0.01)], COPE)
    for x, s in ((C0, -1), (C1, 1)):                                            # its cheeks over the corner bays
        for y0, y1 in ((-PR, 0.45),):
            G.poly("Stucco", [(x, y0, 5.3), (x, 0.0, 5.3), (x, 0.0, 16.2), (x, y0, 16.2)], WALL, want=(s, 0, 0))
            G.poly("Stucco", [(x, y0, 16.1), (x, y1, 16.1), (x, y1, 17.6), (x, y0, 17.6)], WALL, want=(s, 0, 0))
        G.poly("Stucco", [(x, -PR, 0), (x, 0, 0), (x, 0, 5.3), (x, -PR, 5.3)], CREAM, want=(s, 0, 0))
    bk = Facet((C1, 0.40), (C0, 0.40))
    fw(bk, 0, bk.L, 15.05, top + 0.008, foot=False, step=(1.5, 1.2))
    # balconettes at floor 2, the LED bars
    for (a, b), n in zip(((4.06, 5.44), (6.24, 9.41), (10.21, 11.59)), (3, 0, 3)):
        o = PR + 0.20 + (0.05 if n == 0 else 0)
        FR.box("Stucco", a, b, 6.02, 6.10, 0.0, o + 0.09, BLUE, 0.14, "olrTB")
        FR.box("Stucco", a + 0.04, b - 0.04, 5.93, 6.02, 0.0, o + 0.05, BLUE, 0.14, "olrB")
        FR.box("Stucco", a + 0.09, b - 0.09, CZ1 - 0.02, 5.93, 0.0, o, BLUE, 0.14, "olr")
        if n:
            circles(FR, a + 0.12, b - 0.12, 5.55, 5.90, 3, o, BLUE, CREAM, WHITE, 0.15)
        else:
            for u0, u1 in ((a + 0.36, M.MID - 0.17), (M.MID + 0.17, b - 0.36)):
                circles(FR, u0, u1, 5.55, 5.90, 3, o, BLUE, CREAM, WHITE, 0.15)
            for u0, u1 in ((a + 0.12, a + 0.33), (M.MID - 0.13, M.MID + 0.13), (b - 0.33, b - 0.12)):
                FR.box("Stucco", u0, u1, 5.55, 5.90, o, o + 0.035, BLUE, 0.14, "olrTB")
    for a, b in M.FLOODS:
        for u in (a + 0.12, b - 0.12):
            FR.box("Enamel", u - 0.02, u + 0.02, CZ1, CZ1 + 0.05, 0.14, 0.24, INK, 0.5)
        FR.box("Enamel", a, b, CZ1 + 0.045, CZ1 + 0.105, 0.15, 0.24, (96, 98, 104), 0.45, "oilrB")
        FR.poly("Neon", [(a + 0.02, CZ1 + 0.106, 0.16), (b - 0.02, CZ1 + 0.106, 0.16), (b - 0.02, CZ1 + 0.106, 0.23), (a + 0.02, CZ1 + 0.106, 0.23)], (150, 138, 190), 0.5, want=(0, 1, 0))


def ring_mouldings():
    """The cornice, the blue fillet, the grey and red one and the coping, round the corners."""
    P = Path.plan([(0, ST), (0, 0), (C0, 0), (C0, -PR), (6.24, -PR), (6.24, -PR - 0.10), (9.41, -PR - 0.10), (9.41, -PR), (C1, -PR), (C1, 0), (W, 0), (W, R0)], closed=False, arris=0.006)
    band(P, 0, P.length, MOULD, BLUE)
    for pts in ([(0, ST), (0, 0), (C0, 0)], [(C1, 0), (W, 0), (W, R0)]):
        q = Path.plan(pts, closed=False, arris=0.006)
        a, b = M.FILLET
        band(q, 0, q.length, [(0, a), (0.03, a), (0.045, a + 0.05), (0.045, b - 0.03), (0.02, b), (0, b)], BLUE)
        a, b, c = M.BAND
        band(q, 0, q.length, [(0, a), (0.03, a), (0.03, a + 0.07), (0.06, a + 0.09), (0.06, b), (0, b)], BLUE)
        band(q, 0, q.length, [(0.0, b), (0.07, b), (0.085, b + 0.03), (0.085, b + 0.07), (0.06, c - 0.01), (0, c)], RED)
        t = M.TOP
        band(q, 0, q.length, [(0, t - 0.27), (0.035, t - 0.26), (0.05, t - 0.22), (0.05, t - 0.02), (0.03, t), (-0.23, t + 0.01), (-0.25, t - 0.02), (-0.25, t - 0.12), (-0.20, t - 0.12)], COPE)


def pediment():
    """10th Street's window over the door: its gable on brackets, the cream and blue panel under it."""
    a, b, _ = M.SIDE[3]
    m, u0, u1 = (a + b) / 2, a - 0.50, b + 0.46
    for u in (a - 0.27, b + 0.05):
        EA.box("Stucco", u, u + 0.22, 7.62, 8.06, 0, 0.13, WHITE, 0.12)
        EA.box("Stucco", u - 0.02, u + 0.24, 7.86, 8.06, 0, 0.22, WHITE, 0.12)
        EA.box("Stucco", u + 0.03, u + 0.19, 7.50, 7.62, 0, 0.07, BLUE, 0.12)
    EA.box("Stucco", u0, u1, 8.06, 8.17, 0, 0.27, WHITE, 0.12)
    EA.shape("Stucco", [[(u0 + 0.10, 8.17), (u1 - 0.10, 8.17), (m, 8.68)]], 0.12, CREAM, 0.12, 0.0)
    for s, e in ((u0, m), (u1, m)):                                             # raking cornices
        for (o, h, dz) in ((0.27, 0.11, 0.05), (0.20, 0.06, -0.03)):
            p, q = (s, 8.20 + dz), (e, 8.74 + dz)
            loop = [(p[0], p[1]), (q[0], q[1]), (q[0], q[1] - h), (p[0], p[1] - h)]
            EA.shape("Stucco", [loop if s < e else loop[::-1]], o, WHITE, 0.12, 0.0)
    u0, u1 = a - 0.45, b + 0.45
    EA.box("Stucco", u0 - 0.06, u1 + 0.06, 6.22, 6.34, 0, 0.36, BLUE, 0.12)
    EA.box("Stucco", u0, u1, 5.66, 6.22, 0, 0.27, CREAM, 0.12, "olr")
    EA.box("Stucco", u0 - 0.07, u1 + 0.07, 5.52, 5.68, 0, 0.36, BLUE, 0.12)
    for p, q in ((u0 + 0.12, m - 0.42), (m + 0.42, u1 - 0.12)):
        for lo, hi, e in ((5.76, 6.14, 0.055),):
            EA.box("Stucco", p, q, lo, lo + e, 0.27, 0.295, BLUE, 0.12)
            EA.box("Stucco", p, q, hi - e, hi, 0.27, 0.295, BLUE, 0.12)
            EA.box("Stucco", p, p + e, lo + e, hi - e, 0.27, 0.295, BLUE, 0.12, "olr")
            EA.box("Stucco", q - e, q, lo + e, hi - e, 0.27, 0.295, BLUE, 0.12, "olr")
    ring(EA, m, 5.95, 0.17, 0.235, 0.27, 0.30, BLUE, 26, 0.0, 360.0)
    for x in (u0 - 0.055, u1 - 0.005):
        EA.box("Stucco", x, x + 0.06, 5.68, 6.22, 0.0, 0.30, BLUE, 0.12, "olr")
    for u in (u0 + 0.10, u1 - 0.36):                                            # scrolled brackets
        prof = [(0.0, 4.98), (0.09, 4.98), (0.16, 5.05), (0.17, 5.16), (0.27, 5.24), (0.32, 5.36), (0.32, 5.53), (0.0, 5.53)]
        for (d0, z0), (d1, z1) in zip(prof[1:-1], prof[2:]):
            EA.poly("Stucco", [(u, z0, d0), (u + 0.26, z0, d0), (u + 0.26, z1, d1), (u, z1, d1)], BLUE, want=(0, -(d1 - d0), z1 - z0 + 0.001))
        EA.poly("Stucco", [(u, 4.98, 0), (u + 0.26, 4.98, 0), (u + 0.26, 4.98, 0.09), (u, 4.98, 0.09)], BLUE, want=(0, -1, 0))
        for uu, s in ((u, -1), (u + 0.26, 1)):
            EA.poly("Stucco", [(uu, z, d) for d, z in prof], BLUE, want=(s, 0, 0))


def diagonal(f, u0, u1, z0, z1, d, colour=(26, 26, 28), pitch=0.165, w=0.026):
    """Black diamond trellis, seen from both sides."""
    H, B = z1 - z0, u1 - u0
    for s in (1, -1):
        for c in np.arange(pitch * 0.5, B + H, pitch):
            p, q = ((c, 0.0) if c <= B else (B, c - B)), ((0.0, c) if c <= H else (c - H, H))
            if s < 0:
                p, q = (B - p[0], p[1]), (B - q[0], q[1])
            a = np.array([q[0] - p[0], q[1] - p[1]])
            ln = np.linalg.norm(a)
            if ln < 0.05:
                continue
            n = np.array([-a[1], a[0]]) / ln * w / 2
            pts = [(u0 + v[0], z0 + v[1]) for v in ((p[0] - n[0], p[1] - n[1]), (q[0] - n[0], q[1] - n[1]), (q[0] + n[0], q[1] + n[1]), (p[0] + n[0], p[1] + n[1]))]
            for e, k in ((0.006 * s, 1), (0.006 * s - 0.0008, -1)):
                f.poly("Enamel", [(*v, d + e) for v in pts], colour, 0.5, want=(0, 0, k))


def side():
    """10th Street's front block: seven arches, the side door, three floors of windows."""
    arches = [(c, M.SIDE_HALF) for c in M.SIDE_ARCHES]
    h = M.SIDE_HALF
    fw(EA, 0, R0, 0.0, CZ0 + 0.05, [(c - h, c + h, 0.0, ARC_TOP(h)) for c, _ in arches], CREAM)
    scored(EA, 0, R0, 0.0, CZ0, arches, 0.40)
    for i, (c, r) in enumerate(arches):
        a, b = c - h, c + h
        spandrel(EA, c, r, M.SPRING, ARC_TOP(r), 0, -0.42, CREAM)
        rev(EA, a, b, 0.0, M.SPRING, 0, -0.42, CREAM, top=False, bottom=False)
        lunette(EA, c, r)
        if i == 0:
            balustrade(EA, a, b, -0.05)
        elif i != 3:
            fw(EA, a, b, 0.0, 1.05, (), CREAM, d=-0.10)
            circles(EA, a + 0.02, b - 0.02, 0.50, 0.92, 6, -0.098, LILAC, LILAC, CREAM, 0.185)
            for z0, z1 in ((0.38, 0.47), (0.95, 1.05)):
                EA.box("Stucco", a, b, z0, z1, -0.10, -0.075, LILAC, 0.14, "oTB")
            EA.box("Stucco", a, b, 1.05, 1.21, -0.42, -0.02, CREAM, 0.14, "oTBi")
            EA.quad("Stucco", a, b, FLOOR - 0.03, 1.05, -0.30, CREAM, want=(0, 0, -1))
        if i != 3:
            diagonal(EA, a, b, 1.21, 3.31, -0.30)
            for u in (a + 0.02, (a + b) / 2, b - 0.02):
                EA.box("Enamel", u - 0.02, u + 0.02, 1.21, 3.31, -0.32, -0.28, (26, 26, 28), 0.5, "oilr")
    edges = [0.0] + [v for c, _ in arches for v in (c - h, c + h)] + [R0]
    for a, b in zip(edges[::2], edges[1::2]):                                      # imposts
        for z0, z1, o in ((3.17, 3.30, 0.028), (3.30, 3.34, 0.045)):
            EA.box("Stucco", a + (0.0 if a else 0.0), b, z0, z1, 0, o, CREAM, 0.14, "olrTB")
    # the door: two red steps, a rail, a dark leaf folded back, a plaque-like menu
    c = M.SIDE_ARCHES[3]
    for k, (d1, z) in enumerate(((0.30, 0.17), (0.0, 0.31), (-0.30, FLOOR))):
        EA.box("Stone", c - h, c + h, 0.0, z, d1 - 0.32, d1, (164, 122, 112), 0.24, "oTlr")
    for u in (c + h - 0.12,):
        EA.tube("Enamel", [(u, 0.40, -0.35), (u, 1.32, -0.35), (u, 1.05, 0.28), (u, 0.20, 0.28)], 0.02, (120, 120, 122), 0.3, 6)
    EA.box("Enamel", c - h + 0.02, c - h + 0.07, FLOOR, 3.28, -1.45, -0.44, INK, 0.45, "oilrTB")
    spans = [(a, b, *z) for a, b, n in M.SIDE if n for z in F_ALL] + [(M.SIDE[1][0], M.SIDE[1][1], *z) for z in M.SLOT]
    fw(EA, 0, R0, CZ0 + 0.05, M.FILLET[1], spans, foot=False)
    for a, b, n in M.SIDE:
        for z in (F_ALL if n else M.SLOT):
            if n:
                win(EA, a, b, *z, panes=2, rows=5)
            else:
                win(EA, a, b, *z, leaves=1, rows=3)
    parapet_bays(EA, [((a + b) / 2 - 0.88, (a + b) / 2 + 0.88) for a, b, n in M.SIDE if n], 0, R0)
    pediment()
    for u, z, big in ((0.33, 2.32, 1), (0.33, 1.98, 0), (-0.32, 2.0, 0)):              # the bronze plaques at the corner
        f, u, d = (EA, u, 0.0) if u > 0 else (FR, W + u, 0.0)
        w, hh = (0.21, 0.13) if big else (0.17, 0.075)
        loop = [(u - w, z - hh), (u + w, z - hh), (u + w, z + hh), (u + w * 0.5, z + hh), (u + w * 0.35, z + hh + 0.05), (u, z + hh + 0.075), (u - w * 0.35, z + hh + 0.05), (u - w * 0.5, z + hh), (u - w, z + hh)]
        f.shape("Enamel", [loop], d + 0.03, (44, 50, 48), 0.4, d)
        if big:
            sign("EDISON", f.place(u - 0.155, z - 0.035, d + 0.031), 0.075, 0.31, face=(196, 172, 112), depth=0.006)
        for k in range(2):
            f.quad("Enamel", u - w * 0.7, u + w * 0.7, z - hh + 0.03 + 0.03 * k, z - hh + 0.04 + 0.03 * k, d + 0.0315, (176, 156, 104), 0.5)


def fluted(f, u0, u1, z0, z1, d, n=5, colour=WHITE):
    w = (u1 - u0) / n
    f.box("Stucco", u0, u1, z0, z1, d - 0.02, d + 0.012, colour, 0.12, "olrTB")
    for k in range(n):
        f.box("Stucco", u0 + w * (k + 0.18), u0 + w * (k + 0.82), z0, z1, d + 0.012, d + 0.045, tone(colour, 0.015), 0.12, "olrTB")


def tall_window(f, uc, half, z0, zs, d, w=0.20, depth=0.14, lit=None):
    """A tall round-headed window between fluted boards: spokes in its head, small panes below."""
    a, b = uc - half, uc + half
    for u0, u1 in ((a - w, a), (b, b + w)):
        fluted(f, u0, u1, z0 - 0.02, zs + half + 0.06, d, 4)
    f.box("Stucco", a - w - 0.03, b + w + 0.03, zs + half + 0.06, zs + half + 0.13, d, d + 0.06, WHITE, 0.12)
    f.box("Stucco", a - w - 0.05, b + w + 0.05, z0 - 0.12, z0 - 0.02, d, d + 0.09, BLUE, 0.12)
    dd = d - depth
    spandrel(f, uc, half, zs, zs + half + 0.06, d + 0.012, dd, WHITE, BLUE, n=16)
    rev(f, a, b, z0 - 0.02, zs, d + 0.012, dd, BLUE, top=False)
    alpha = deco_kit.room(lit, "curtain")
    f.poly("Glass", [(a, z0, dd + 0.004), (b, z0, dd + 0.004)] + [(*q, dd + 0.004) for q in arc_(uc, zs, half, n=16)[::-1]], deco_kit.STYLE.glass, alpha, normals=[(0.003, 0.004, 1)] * 19)
    c = tone(FRAME, 0.02)
    ring(f, uc, zs, half - 0.045, half, dd, dd + 0.05, c, 16, kind="Enamel", alpha=0.42)
    ring(f, uc, zs, half * 0.42, half * 0.42 + 0.024, dd, dd + 0.03, c, 12, kind="Enamel", alpha=0.42)
    for t in (30, 60, 90, 120, 150):
        q = [(uc + half * r * math.cos(math.radians(t)), zs + half * r * math.sin(math.radians(t)), dd + 0.016) for r in (0.42, 0.97)]
        f.tube("Enamel", q, 0.012, c, 0.42, 4)
    for u in (a, b - 0.045):
        f.box("Enamel", u, u + 0.045, z0, zs, dd, dd + 0.05, c, 0.42, "olr")
    f.box("Enamel", uc - 0.015, uc + 0.015, z0, zs, dd, dd + 0.03, c, 0.42, "olr")
    n = max(3, round((zs - z0) / 0.36))
    for k in range(n + 1):
        z, h = z0 + (zs - z0) * k / n, 0.03 if k in (0, n // 2, n) else 0.013
        f.box("Enamel", a + 0.045, b - 0.045, z - h, z + h, dd, dd + 0.034, c, 0.42, "oTB")


def recesses():
    """The narrow set-back lengths of 10th Street on each side of the pavilion."""
    for a, b, wa, wb, uc, half in ((R0, R1, 22.86, 23.84, 23.33, 0.50), (E0, D, 35.44, 36.41, 35.80, 0.47)):
        top = 15.62
        g = (uc - half, uc + half, 0.66, 3.66 + half + 0.06)
        fw(EA, a, b, 0.0, top - 0.10, [(wa, wb, *z) for z in F_ALL] + [g], d=-RC)
        for z in F_ALL:
            win(EA, wa, wb, *z, d0=-RC)
        tall_window(EA, uc, half, 0.68, 3.66, -RC)
        EA.box("Stucco", a, b, top - 0.12, top, -RC - 0.26, -RC + 0.05, COPE, 0.14, "oiTBr")
        fw(Facet((W - RC - 0.24, b), (W - RC - 0.24, a)), 0, b - a, 14.9, top - 0.1, (), WALL, foot=False)
    panel((W, R0), (W - RC, R0), 0.0, 5.3, CREAM)
    panel((W, R0), (W - RC, R0), 5.3, 14.1, WALL)
    panel((W, R0), (W - RC, R0), 14.1, 16.1, CREAM)
    for y, s in ((R1, -1), (E0, 1)):
        for z0, z1, c in ((0, 6.0, CREAM), (6.0, 18.7, WALL)):
            G.poly("Stucco", [(W + PV, y, z0), (W - RC - 0.3, y, z0), (W - RC - 0.3, y, z1), (W + PV, y, z1)], c, want=(0, s, 0))
    # the fire department's sign, valves and hydrant connection at the alley corner
    f, d = EA, -RC
    f.box("Enamel", 36.72, 37.22, 1.93, 2.62, d, d + 0.02, (186, 44, 44), 0.4)
    sign("FDC", f.place(36.79, 2.36, d + 0.021), 0.18, 0.36, font="Arial Bold.ttf", face=(240, 238, 232), depth=0.003)
    for a, b, z in ((36.88, 37.06, 2.22), (36.77, 37.17, 2.09), (36.80, 37.14, 2.03)):
        f.quad("Enamel", a, b, z, z + 0.035, d + 0.0215, (232, 214, 208), 0.4)
    for u in (36.80, 37.16):
        f.tube("Enamel", [(u, 1.22, d), (u, 1.22, d + 0.26)], 0.05, (178, 34, 36), 0.4, 8)
        f.tube("Enamel", [(u + 0.13 * math.cos(t), 1.22 + 0.13 * math.sin(t), d + 0.26) for t in np.linspace(0, 2 * PI, 15)[:-1]], 0.012, (178, 34, 36), 0.4, 5, True)
        for t in (0.3, 2.4, 4.5):
            f.tube("Enamel", [(u, 1.22, d + 0.26), (u + 0.13 * math.cos(t), 1.22 + 0.13 * math.sin(t), d + 0.26)], 0.009, (178, 34, 36), 0.4, 4)
    f.tube("Enamel", [(36.95, 0.72, d), (36.95, 0.72, d + 0.16)], 0.065, (150, 146, 136), 0.35, 10)
    f.tube("Enamel", [(37.0, 1.35, d + 0.05), (37.05, 1.62, d + 0.05), (36.98, 1.72, d + 0.05)], 0.012, (120, 120, 120), 0.4, 5)


def pavilion():
    """The five-storey pavilion of 10th Street: three arches, twisted columns, a balcony on scrolls."""
    P0, P1 = M.PAV_CORNICE
    d, h, r, zs = PV, 1.17, 1.03, 3.62
    fw(EA, R1, E0, 0.0, P0 + 0.05, [(c - h, c + h, 0.0, zs + r) for c in M.PAV_ARCHES], CREAM, d=d)
    for c in M.PAV_ARCHES:
        spandrel(EA, c, r, zs, zs + r, d, d - 0.50, CREAM, half=h)
        for s in (-1, 1):                                                       # corbelled imposts
            for z0, z1, e in ((3.06, 3.20, 0.045), (3.20, 3.36, 0.095), (3.36, zs, h - r)):
                u = sorted((c + s * h, c + s * (h - e)))
                EA.box("Stucco", *u, z0, z1, d - 0.50, d + (0.02 if z1 < 3.5 else 0.0), CREAM, 0.14, "olrTB")
        rev(EA, c - h, c + h, 0.0, 3.06, d, d - 0.50, CREAM, top=False, bottom=False)
    # its joints, by the same rule (the arches spring a little higher)
    keep, M.SPRING = M.SPRING, zs
    scored(EA, R1, E0, 0.0, P0, [(c, r) for c in M.PAV_ARCHES], 0.42, d, foot=3.6)
    M.SPRING = keep
    Q = Path.plan([(W - RC, R1), (W + PV, R1), (W + PV, E0), (W - RC, E0)], closed=False, arris=0.006)
    k = P0 - CZ0
    band(Q, 0, Q.length, [(a, z + k + (0.01 if z > CZ1 - 0.05 else 0)) for a, z in MOULD], BLUE)
    # the upper wall
    F = [(z0, z1) for z0, z1 in M.PAV_Z]
    five = (15.05, 16.42)
    singles = [(a, a + 0.53) for a in M.PAV_PAIRS]
    mids = [(a, a + 0.42) for a in M.PAV_MID]
    g0, g1 = 28.10, 31.10                                                       # the ornate bay
    ar = 0.72
    ac = (g0 + g1) / 2
    top = 18.95
    holes = [(*p, *z) for p in singles for z in F] + [(a, b, five[0], five[1] + 0.265) for a, b in singles] + [(ac - ar, ac + ar, 14.0, 16.45 + ar)]
    holes += [(*p, *z) for p in mids for z in F]
    paint = [(g0 + 0.30, g1 - 0.30, F[i][1], F[i + 1][0], CREAM) for i in (0, 1)] + [(g0 + 0.30, g1 - 0.30, F[2][1], 14.0, CREAM)]
    fw(EA, R1, E0, P0 + 0.05, top - 0.2, holes, paint=paint, d=d, foot=False)
    for a, b in singles:
        for z in F:
            win(EA, a, b, *z, d0=d, leaves=1, sill_=False)
        win(EA, a, b, *five, d0=d, leaves=1, rows=4, sill_=False)
        spandrel(EA, (a + b) / 2, 0.265, five[1], five[1] + 0.265, d, d - 0.17, WALL, BLUE, n=10)
        EA.poly("Stucco", [(*q, d - 0.05) for q in arc_((a + b) / 2, five[1], 0.265, n=12)], BLUE)
    for i in (0, 2):                                                            # one sill to a pair
        a, b = singles[i][0], singles[i + 1][1]
        for z in [q[0] for q in F] + [five[0]]:
            EA.box("Stucco", a - 0.07, b + 0.07, z - 0.11, z, d, d + 0.06, BLUE, 0.14, "olrTB")
    for a, b in mids:
        for z in F:
            win(EA, a, b, *z, d0=d, leaves=1, sill_=False)
            EA.box("Stucco", a - 0.03, b + 0.03, z[0] - 0.05, z[0], d, d + 0.035, WHITE, 0.14, "olrTB")
        for i in (0, 1):                                                        # herringbone in the spandrels
            z0, z1, m = F[i][1] + 0.05, F[i + 1][0] - 0.09, (a + b) / 2
            for z in np.arange(z0, z1 - 0.16, 0.075):
                for s in (-1, 1):
                    q = [(m, z + 0.155), (m + s * 0.19, z), (m + s * 0.19, z + 0.030), (m, z + 0.185)]
                    EA.poly("Stucco", [(*v, d + 0.007) for v in q], L(CREAM) * 1.08, 0.12)
                    EA.poly("Stucco", [(q[0][0], q[0][1] - 0.018, d + 0.004), (q[1][0], q[1][1] - 0.018, d + 0.004), (*q[1], d + 0.007), (*q[0], d + 0.007)], L(CREAM) * 0.6, 0.12)
    cols = [(mids[0][1] + mids[1][0]) / 2, (mids[1][1] + mids[2][0]) / 2]
    for u in cols:
        p = EA.at(u, 0, d + 0.11)
        lathe("Stucco", (p[0], p[1]), [(0.17, P1 + 0.0), (0.17, P1 + 0.09), (0.13, P1 + 0.13), (0.145, P1 + 0.18), (0.115, P1 + 0.22)], WHITE, 0.12, 12)
        twist(EA, u, d + 0.11, P1 + 0.20, 12.68, 0.105, 0.42, WHITE)
        capital(EA, u, d + 0.11, 12.66, 13.10, 0.105, BLUE, 0.18)
    for u in (g0 + 0.16, g1 - 0.16):                                            # plain round shafts at its edges
        p = EA.at(u, 0, d + 0.05)
        lathe("Stucco", (p[0], p[1]), [(0.19, P1), (0.19, P1 + 0.10), (0.15, P1 + 0.16), (0.14, P1 + 0.24), (0.135, 12.70)], WHITE, 0.12, 16)
        capital(EA, u, d + 0.07, 12.66, 13.10, 0.125, BLUE, 0.19)
    # the balcony on four scrolls
    out, z0, z1 = d + 0.80, 13.52, 14.36
    for u in (g0 + 0.16, *cols, g1 - 0.16):
        prof = [(d, 13.10), (d + 0.22, 13.10), (d + 0.27, 13.16), (d + 0.25, 13.22), (d + 0.36, 13.25), (d + 0.47, 13.33), (d + 0.46, 13.40), (d + 0.62, 13.42), (d + 0.70, 13.47), (d + 0.70, z0), (d, z0)]
        for (a, za), (b, zb) in zip(prof[:-2], prof[1:-1]):
            EA.poly("Stucco", [(u - 0.12, za, a), (u + 0.12, za, a), (u + 0.12, zb, b), (u - 0.12, zb, b)], WHITE, want=(0, -(b - a) if b > a else -0.01, (zb - za) + 0.001))
        for s in (-1, 1):
            loop = [EA.at(u + s * 0.12, z, a) for a, z in prof]
            flat_poly("Stucco", loop, WHITE, EA.T * s, 0.12)
    EA.box("Stucco", g0 - 0.03, g1 + 0.03, z0, z0 + 0.15, d, out, CREAM, 0.12, "olrTB")
    EA.box("Stucco", g0 - 0.06, g1 + 0.06, z0 + 0.10, z0 + 0.16, d, out + 0.03, CREAM, 0.12, "olrTB")
    EA.box("Stucco", g0 - 0.08, g1 + 0.08, z1 - 0.10, z1, out - 0.17, out + 0.06, BLUE, 0.12, "oilrTB")
    posts = np.linspace(g0 + 0.09, g1 - 0.09, 5)
    for u in posts:
        EA.box("Stucco", u - 0.10, u + 0.10, z0 + 0.16, z1 - 0.10, out - 0.14, out, CREAM, 0.12, "oilr")
    for a, b in zip(posts[:-1], posts[1:]):
        a, b = a + 0.10, b - 0.10
        for z in (z0 + 0.19, z1 - 0.13):
            EA.box("Stucco", a, b, z - 0.025, z + 0.025, out - 0.10, out - 0.04, WHITE, 0.12, "oiTB")
        for s in (-1, 1):
            for (p, q) in (((a, z0 + 0.21), (b, z1 - 0.15)), ((a, (z0 + z1) / 2 + 0.03), ((a + b) / 2, z1 - 0.15)), (((a + b) / 2, z0 + 0.21), (b, (z0 + z1) / 2 + 0.03))):
                p, q = (p, q) if s > 0 else ((a + b - p[0], p[1]), (a + b - q[0], q[1]))
                beam(EA.at(*p, out - 0.07), EA.at(*q, out - 0.07), 0.05, 0.03, WHITE, "Stucco", 0.12, side=EA.N)
    for u, s in ((g0 + 0.05, -1), (g1 - 0.05, 1)):                              # its ends
        EA.box("Stucco", u - 0.05, u + 0.05, z0 + 0.16, z1 - 0.10, d, out - 0.14, CREAM, 0.12, "lrT")
        EA.box("Stucco", u - 0.12, u + 0.12, z1 - 0.10, z1, d, out - 0.17, BLUE, 0.12, "lrTB")
    spandrel(EA, ac, ar, 16.45, 16.45 + ar, d, d - 0.20, WALL, BLUE, n=20)
    rev(EA, ac - ar, ac + ar, 14.0, 16.45, d, d - 0.20, BLUE, top=False)
    ring(EA, ac, 16.45, ar, ar + 0.13, d, d + 0.04, BLUE, 24)
    c = tone(FRAME, 0.02)
    dd = d - 0.20
    EA.poly("Glass", [(ac - ar, 14.0, dd), (ac + ar, 14.0, dd)] + [(*q, dd) for q in arc_(ac, 16.45, ar)[::-1]], deco_kit.STYLE.glass, room(None, "curtain"), normals=[(0.004, 0.003, 1)] * 23)
    ring(EA, ac, 16.45, ar - 0.06, ar, dd, dd + 0.05, c, 20, kind="Enamel", alpha=0.42)
    for u in np.linspace(ac - ar + 0.03, ac + ar - 0.03, 5):
        zt = 16.45 + math.sqrt(max(0, ar ** 2 - (u - ac) ** 2)) * 0.97
        EA.box("Enamel", u - 0.02, u + 0.02, 14.0, zt, dd, dd + 0.04, c, 0.42, "olr")
    for z in (14.6, 15.2, 15.8, 16.45):
        EA.box("Enamel", ac - ar, ac + ar, z - 0.014, z + 0.014, dd, dd + 0.035, c, 0.42, "oTB")
    # corbels and coping
    scallops(EA, R1 + 0.02, E0 - 0.02, 18.14, 18.52, 20, d, WHITE)
    x0 = 4.30
    B = Path.plan([(x0, E0), (x0, R1), (W + PV, R1), (W + PV, E0)], arris=0.006)
    band(B, 0, B.length, [(0, 18.50), (0.07, 18.50), (0.10, 18.58), (0.10, 18.68), (0.17, 18.75), (0.18, 18.78), (0.18, top - 0.02), (0.16, top), (-0.30, top + 0.01), (-0.32, top - 0.1), (-0.25, top - 0.1)], COPE)
    for a, b in ((B.S(0, 0), B.S(0, E0 - R1)), (B.S(1, 0), B.S(1, W + PV - x0)), (B.S(3, 0), B.S(3, W + PV - x0))):
        wall(B, a, b, 14.9, 18.52, (), foot=False, step=(1.2, 0.9))
    strip(B, 0, B.length, 18.0, top, -0.25, "Stucco", dirty(WALL, 0.2), 0.2, out=False)
    deck(B.outline(-0.24), 18.05, (186, 188, 184), "Stucco", 0.3)
    for u in (25.35, 33.95):                                                    # the LED bars on its cornice
        EA.box("Enamel", u - 0.55, u + 0.55, P1 + 0.03, P1 + 0.09, 0.17, 0.26, (96, 98, 104), 0.45, "oilrB")
        EA.poly("Neon", [(u - 0.53, P1 + 0.091, 0.18), (u + 0.53, P1 + 0.091, 0.18), (u + 0.53, P1 + 0.091, 0.25), (u - 0.53, P1 + 0.091, 0.25)], (150, 138, 190), 0.5, want=(0, 1, 0))


def loggia():
    """Behind the pavilion's arches: rough grey plaster, a door under a round-headed light, brass globes."""
    y0, y1, x0, x1 = 25.05, 34.50, M.LOGGIA, W + PV - 0.50
    grey = (214, 208, 201)
    f = Facet((x0, y0), (x0, y1))
    u = lambda y: y - y0  # noqa: E731
    w1, dr = (26.10, 26.88), (29.18, 30.82)
    hs = [(u(w1[0]) - 0.02, u(w1[1]) + 0.02, 0.62, 4.15), (u(dr[0]), u(dr[1]), 0.10, 3.40 + 0.82)]
    fw(f, 0, y1 - y0, 0.0, 4.95, hs, grey, step=(0.5, 0.5))
    tall_window(f, u(sum(w1) / 2), 0.39, 0.72, 3.66, 0.0, 0.22, 0.10)
    m, r = u(sum(dr) / 2), 0.82
    spandrel(f, m, r, 3.40, 3.40 + r, 0.0, -0.16, grey, WHITE)
    rev(f, m - r, m + r, 0.10, 3.40, 0.0, -0.16, WHITE, top=False)
    fluted(f, m - r - 0.26, m - r, 0.10, 4.05, 0.0, 4)
    fluted(f, m + r, m + r + 0.26, 0.10, 4.05, 0.0, 4)
    f.box("Stucco", m - r - 0.30, m + r + 0.30, 2.30, 2.40, -0.10, 0.16, WHITE, 0.14, "oTBlr")
    al = room(True, "dark")
    f.poly("Glass", [(m - r, 2.40, -0.14), (m + r, 2.40, -0.14)] + [(*q, -0.14) for q in arc_(m, 3.40, r)[::-1]], (110, 124, 128), al, normals=[(0, 0.004, 1)] * 23)
    for k in range(-2, 3):
        x = m + k * r * 0.36
        f.box("Enamel", x - 0.014, x + 0.014, 2.40, 3.40 + math.sqrt(r * r - (x - m) ** 2) * 0.98, -0.14, -0.10, FRAME, 0.42, "olr")
    for z in (2.90, 3.40):
        f.box("Enamel", m - r, m + r, z - 0.014, z + 0.014, -0.14, -0.10, FRAME, 0.42, "oTB")
    glass_doors(f, m - r, m + r, 0.10, 2.30, 2, 0.0, (40, 40, 42), alpha=al, d=-0.12)
    f.box("Enamel", m - r + 0.1, m + r - 0.1, 2.12, 2.27, -0.02, 0.05, INK, 0.4)
    for k in range(8):
        f.box("Enamel", m - 0.34 + 0.087 * k, m - 0.275 + 0.087 * k, 2.17, 2.225, 0.05, 0.053, (240, 238, 232), 0.4, "o")
    G.poly("Stone", [(x0, y0, 0.10), (x1 + 0.4, y0, 0.10), (x1 + 0.4, y1, 0.10), (x0, y1, 0.10)], (150, 146, 142), 0.2, want=Z)
    G.poly("Stucco", [(x0, y0, 4.95), (x1, y0, 4.95), (x1, y1, 4.95), (x0, y1, 4.95)], (214, 208, 196), 0.12, want=-Z)
    panel((x1 + 0.02, y0), (x0, y0), 0.0, 4.95, grey, back=False)
    e = Facet((x1 + 0.02, y1), (x0, y1))
    e = Facet((x0, y1), (x1 + 0.02, y1))                                        # its far end, with a window of its own
    fw(e, 0, e.L, 0.0, 4.95, [(0.42, 0.88 + 0.02, 0.62, 4.15)], grey, step=(0.5, 0.5))
    tall_window(e, 0.66, 0.24, 0.72, 3.80, 0.0, 0.26, 0.10)
    ins = Facet((x1, y1), (x1, y0))                                             # the arcade's own back
    n = M.PAV_ARCHES
    fw(ins, 0, y1 - y0, 0.0, 4.95, [(y1 - c - 1.17, y1 - c + 1.17, 0.0, 4.65) for c in n], CREAM, step=(1.0, 1.0))
    for c in n:
        spandrel(ins, y1 - c, 1.03, 3.62, 4.65, 0.0, -0.01, CREAM, half=1.17)
    # petal globes on their cords
    for y in (26.55, 29.55, 32.70):
        x = 14.85
        tube("Enamel", [(x, y, 4.95), (x, y, 3.52)], 0.006, INK, 0.4, 4)
        lathe("Neon", (x, y), [(0.0, 3.10), (0.07, 3.13), (0.09, 3.20), (0.07, 3.27), (0.0, 3.30)], (255, 214, 150), 0.5, 10)
        for j, (zz, rr, k0) in enumerate(((3.40, 0.18, 0.0), (3.25, 0.27, 0.5), (3.10, 0.28, 0.0), (2.96, 0.20, 0.5))):
            for k in range(8):
                t = (k + k0) * PI / 4
                o, s = V3(math.cos(t), math.sin(t)), V3(-math.sin(t), math.cos(t))
                b = V3(x, y, zz) + o * rr
                q = [b - s * 0.075 + Z * 0.05, b + s * 0.075 + Z * 0.05, b + s * 0.055 - Z * 0.11 + o * 0.03, b - s * 0.055 - Z * 0.11 + o * 0.03]
                cc = tone((188, 146, 84), 0.1)
                G.poly("Enamel", q, cc, 0.25, want=o)
                G.poly("Enamel", [v - o * 0.004 for v in q], cc * 1.1, 0.3, want=-o)
    # the shop's sign across the middle arch
    c = M.PAV_ARCHES[1]
    d = PV - 0.10
    EA.box("Enamel", c - 1.16, c + 1.16, 2.60, 2.63, d - 0.03, d, (90, 90, 92), 0.4, "oilrTB")
    sign("MAMMAMIA", EA.place(c - 1.05, 2.86, d - 0.02), 0.30, 2.05, font="Arial Rounded Bold.ttf", face=(246, 245, 240), side=(214, 212, 206), depth=0.06)
    sign("Gelato italiano", EA.place(c - 0.66, 2.62, d + 0.004), 0.20, 1.30, font="Brush Script.ttf", face=(246, 245, 240), depth=0.02)
    for y, a in ((28.9, 0.6), (31.2, 2.4), (28.2, -0.6)):
        shell_chair(14.75 if y != 28.2 else 15.0, y, a)
    lathe("Enamel", (14.7, 30.9), [(0.0, 0.82), (0.32, 0.82), (0.32, 0.85), (0.0, 0.85)], (236, 234, 228), 0.4, 18)
    lathe("Enamel", (14.7, 30.9), [(0.2, 0.10), (0.03, 0.14), (0.03, 0.82)], (90, 90, 92), 0.4, 10)
    # the plaques on its piers and a cut-out ice cream by the door
    for y, z in ((31.13, 1.85), (31.13, 1.56), (28.12, 1.60)):
        loop = [(y - 0.13, z - 0.10), (y + 0.13, z - 0.10), (y + 0.13, z + 0.08), (y + 0.05, z + 0.12), (y, z + 0.15), (y - 0.05, z + 0.12), (y - 0.13, z + 0.08)]
        EA.shape("Enamel", [loop], PV + 0.025, (46, 52, 58), 0.4, PV)
        for k in range(3):
            EA.quad("Enamel", y - 0.09, y + 0.09, z - 0.06 + 0.04 * k, z - 0.05 + 0.04 * k, PV + 0.0265, (170, 160, 130), 0.5)
    g = Facet((14.62, 32.95), (14.70, 33.37))
    for q, c in (([(0.12, 0.12), (0.30, 0.12), (0.36, 0.75), (0.06, 0.75)], (222, 168, 84)), ([(0.02, 0.75), (0.40, 0.75), (0.38, 0.98), (0.21, 1.22), (0.04, 0.98)], (150, 74, 76))):
        g.poly("Enamel", [(*v, 0.0) for v in q], c, 0.4)
        g.poly("Enamel", [(*v, -0.012) for v in q], (230, 226, 218), 0.4, want=(0, 0, -1))


def shell_chair(x, y, yaw, colour=(178, 88, 74), z=0.10):
    """A moulded shell on thin legs."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.22, y - c * 0.22), (x - s * 0.22, y + c * 0.22))
    rows = [(0.16, 0.44, 0.16), (0.0, 0.42, 0.21), (-0.14, 0.46, 0.21), (-0.20, 0.62, 0.20), (-0.23, 0.80, 0.17), (-0.24, 0.86, 0.10)]
    for (d0, h0, w0), (d1, h1, w1) in zip(rows[:-1], rows[1:]):
        for u0, u1, e0, e1 in ((-1, 0, 0.05, 0), (0, 1, 0, 0.05)):
            q = [(0.22 + u0 * w0, z + h0 + e0, d0 + e0 * 0.4), (0.22 + u1 * w0, z + h0 + e1, d0 + e1 * 0.4), (0.22 + u1 * w1, z + h1 + e1, d1 + e1 * 0.4), (0.22 + u0 * w1, z + h1 + e0, d1 + e0 * 0.4)]
            f.poly("Enamel", q, colour, 0.4, want=(0, 1, 0.4))
            f.poly("Enamel", [(a, b - 0.008, e - 0.006) for a, b, e in q], colour, 0.4, want=(0, -1, -0.4))
    for u in (0.06, 0.38):
        for a, b in ((0.10, 0.18), (-0.10, -0.20)):
            f.tube("Enamel", [(0.22 + (u - 0.22) * 0.6, z + 0.41, a), (u, z, b)], 0.009, (150, 150, 150), 0.3, 5)


def blade():
    """The vertical EDISON: a coral blade off the corner, white letters in double tubes, fins round its outer edge."""
    s = M.SIGN
    thin = deco_kit.neon
    deco_kit.neon = lambda points, colour, r=0.011, closed=False, sides=4, alpha=1.0: thin(points, colour, r, closed, 4, alpha)
    x, t, y0, y1, z0, z1 = s["x"], s["t"] / 2, s["y0"], s["y1"], s["z0"] + 0.10, s["z1"] - 0.10
    n = 10
    nose = [(x + t * math.sin(a), y0 + t + 0.02 - t * math.cos(a)) for a in np.linspace(-PI / 2, PI / 2, n + 1)]
    out = [(x - t, y1)] + nose + [(x + t, y1)]
    prism("Enamel", out[:1] + out[1:], z0, z1, M.BLADE, 0.45, top=True, bottom=True)
    fins = [z1 + 0.03, 11.35, 9.98, 8.72, z0 - 0.04]
    for k, z in enumerate(fins):                                                # white capsules round the nose
        e = 0.055
        full = k in (0, 4)
        back = y1 if full else y0 + 0.42
        loop = [(x - t - e, back)] + [(x + (t + e) * math.sin(a), y0 + t + 0.02 - (t + e) * math.cos(a)) for a in np.linspace(-PI / 2, PI / 2, n + 1)] + [(x + t + e, back)]
        prism("Enamel", loop, z - 0.035, z + 0.035, WHITE, 0.35, top=True, bottom=True)
        line = [V3(p[0] + (p[0] - x) * 0.10, p[1] - 0.018 * (1 if p[1] < y0 + t else 0), z) for p in loop]
        neon(line, M.NEON_BLUE if full else M.NEON_PINK, 0.012)
    for s_ in (-1, 1):                                                          # the blue tube up its back
        xx = x + s_ * (t + 0.030)
        box("Enamel", (min(x + s_ * t, x + s_ * (t + 0.018)), y1 - 0.09, z0), (max(x + s_ * t, x + s_ * (t + 0.018)), y1 - 0.02, z1), WHITE, 0.35)
        neon([(xx + s_ * 0.006, y1 - 0.055, z0 + 0.02), (xx + s_ * 0.006, y1 - 0.055, z1 - 0.02)], M.NEON_BLUE, 0.013)
        f = Facet((x + t, y0 + 0.02), (x + t, y1)) if s_ > 0 else Facet((x - t, y1), (x - t, y0 + 0.02))
        uc = f.L / 2 + (0.02 if s_ < 0 else -0.02) + (0.03 if s_ > 0 else -0.03) * -1
        vertical("EDISON", lambda u, z, d=0.0, f=f, uc=uc: f.at(uc + u, z, d), 12.05, 0.56, 0.695, 0.44, face=(226, 230, 244), side=(206, 208, 220), depth=0.05, tube_colour=M.NEON_WHITE, kind="Neon", alpha=0.42,
                 neon_style="outline", tube_r=0.0105, sw=0.25)
    deco_kit.neon = thin
    # what holds it: the grey mast on the wall, two arms and stays
    box("Enamel", (x - 0.05, -0.075, 7.05), (x + 0.05, -0.0, z1 + 0.05), (176, 178, 180), 0.45)
    for z in (z1 - 0.12, z0 + 0.12):
        box("Enamel", (x - 0.035, y1, z - 0.035), (x + 0.035, -0.02, z + 0.035), (176, 178, 180), 0.45)
    tube("Enamel", [(14.44, 0.0, 12.10), (x - t, y0 + 0.55, z1 - 0.03)], 0.012, (206, 206, 204), 0.4, 5)
    tube("Enamel", [(14.44, 0.0, 12.10), (x - t, y1, 11.65)], 0.010, (206, 206, 204), 0.4, 5)
    FR.box("Enamel", 14.38, 14.50, 12.02, 12.18, 0, 0.02, (190, 190, 188), 0.4)


def _own_letters():
    """The sign's round E and its N like an arch, handed to the kit's sign()."""
    was = deco_kit._more_letters

    def more(ch, sw, wide):
        h = sw / 2
        w, t = wide, 1 - h
        if ch == "E":
            k = w * 0.52
            bow = [(w - h * 0.9, t), (k, t)] + [(k + (k - h) * math.cos(a), 0.5 + (0.5 - h) * math.sin(a)) for a in np.linspace(PI / 2, 3 * PI / 2, 15)[1:-1]] + [(k, h), (w - h * 0.9, h)]
            return w, [(bow, False), ([(h * 1.1, 0.5), (w - h * 1.6, 0.5)], False)]
        if ch == "N":
            r = w / 2 - h
            return w, [([(h, h), (h, t - r)] + [(w / 2 - r * math.cos(a), t - r + r * math.sin(a)) for a in np.linspace(0, PI, 13)[1:-1]] + [(w - h, t - r), (w - h, h)], False)]
        return was(ch, sw, wide)
    deco_kit._more_letters = more


# --- Behind and beside -------------------------------------------------------------------------------------------------
def pipe(f, u, z0, z1, d=0.0, colour=(196, 192, 182)):
    f.tube("Enamel", [(u, z0, d + 0.07), (u, z1, d + 0.07)], 0.05, colour, 0.5, 8)
    for z in np.arange(z0 + 0.8, z1, 2.2):
        f.box("Enamel", u - 0.075, u + 0.075, z, z + 0.05, d, d + 0.13, dirty(colour, 0.2), 0.5, "olrTB")


def west():
    """The alley side: plain plaster, windows of several kinds, the stair tower with its half-landing lights."""
    f, X = WE, WU
    hs = []
    big, small = [(13.07, 11.75), (5.92, 4.65)], (7.55, 6.68)
    for a, b in big:
        hs += [(X(a), X(b), *z, 2, 2, 5) for z in F_ALL]
    hs += [(X(small[0]), X(small[1]), z, z + 1.38, 2, 1, 4) for z in (12.78, 9.60, 6.45, 3.46)]
    hs += [(X(10.87), X(9.95), z, z + 1.40, 2, 1, 4) for z in (13.80, 10.98, 7.85, 4.70)]
    hs += [(X(5.92), X(4.65), 3.14, 4.80, 2, 2, 5), (X(10.85), X(10.05), 15.86, 17.18, 2, 1, 4), (X(7.66), X(6.80), 15.86, 17.18, 2, 1, 4), (X(10.7), X(9.85), 0.95, 2.0, 1, 2, 3)]
    doors = [(X(8.42), X(7.52), 0.0, 2.05), (X(5.3), X(4.42), 0.0, 2.05)]
    a, b = M.STAIR_TOWER
    fw(f, 0, f.L, 0.0, 15.5, [h[:4] for h in hs if h[2] < 15] + doors)
    fw(f, X(b), X(a), 15.5, 18.6, [h[:4] for h in hs if h[2] > 15], foot=False)
    for h in hs:
        win(f, *h[:4], leaves=h[4], panes=h[5], rows=h[6])
    for u0, u1, z0, z1 in doors:
        rev(f, u0, u1, z0, z1, 0, -0.14, WALL)
        f.box("Enamel", u0, u1, z0, z1, -0.18, -0.13, (58, 58, 60), 0.55, "o")
        for k in range(3):
            f.box("Enamel", u0 + 0.1, u1 - 0.1, 0.25 + 0.6 * k, 0.75 + 0.6 * k, -0.13, -0.118, (66, 66, 68), 0.55)
        f.tube("Enamel", [(u1 - 0.1, 0.95, -0.12), (u1 - 0.1, 1.15, -0.09)], 0.012, (160, 156, 146), 0.35, 5)
    T = Path.plan([(a, D), (a, E0), (b, E0), (b, D)], arris=0.006)
    band(T, 0, T.length, [(0, 18.42), (0.06, 18.44), (0.09, 18.52), (0.09, 18.68), (0.07, 18.70), (-0.24, 18.71)], COPE)
    for k in (0, 2):
        wall(T, T.S(k, 0), T.S(k, D - E0), 14.9, 18.5, (), foot=False, step=(1.0, 0.9))
    deck(T.outline(-0.2), 18.12, (186, 188, 184), "Stucco", 0.3)
    strip(T, 0, T.length, 18.05, 18.71, -0.24, "Stucco", dirty(WALL, 0.2), 0.2, out=False)
    Q = Path.plan([(W - RC, D), (b, D)], closed=False)
    for p, q in ((W - RC, b), (a, SX)):
        P_ = Path.plan([(p, D), (q, D)], closed=False)
        coping(P_, 0, P_.length, 15.62, 0.24, 0.12, 0.05, COPE)
        parapet(P_, 0, P_.length, 14.9, 15.52, 0.24, capped=False)
    panel((SX + 0.24, D), (SX, D), 14.9, M.TOP - 0.1, WALL)
    G.poly("Stucco", [(SX - 0.05, D, M.TOP - 0.14), (SX + 0.27, D, M.TOP - 0.14), (SX + 0.27, D, M.TOP), (SX - 0.05, D, M.TOP)], COPE, 0.2, want=(0, 1, 0))
    pipe(f, X(11.45), 0.2, 15.2, colour=(150, 124, 98))
    pipe(f, X(3.55), 0.2, 15.2)
    for u, z in ((X(12.35), 4.95), (X(3.9), 4.75), (X(9.3), 3.1)):
        louvre(f, u - 0.17, u + 0.17, z, z + 0.26, 0.0, (206, 204, 196))
    f.tube("Enamel", [(X(14.6), 3.4, 0.03), (X(11.0), 3.32, 0.03), (X(6.4), 3.42, 0.03), (X(3.0), 3.36, 0.03)], 0.014, (52, 52, 54), 0.5, 5)
    for k in range(3):                                                         # meters
        f.box("Enamel", X(13.9) + k * 0.42, X(13.9) + 0.32 + k * 0.42, 1.0, 1.62, 0, 0.14, (150, 152, 150), 0.5)
        f.tube("Enamel", [(X(13.9) + 0.16 + k * 0.42, 1.62, 0.07), (X(13.9) + 0.16 + k * 0.42, 3.3, 0.05)], 0.018, (150, 152, 150), 0.4, 5)


def louvre(f, u0, u1, z0, z1, d=0.0, colour=(214, 214, 210), out=0.03):
    f.quad("Enamel", u0, u1, z0, z1, d + 0.004, (52, 52, 52), 0.7)
    frame_(f, u0, u1, z0, z1, d, 0.03, out, colour, 0.5)
    n = max(3, round((z1 - z0) / 0.045))
    for k in range(n):
        z = z0 + 0.03 + (z1 - z0 - 0.06) * (k + 0.2) / n
        f.box("Enamel", u0 + 0.03, u1 - 0.03, z, z + 0.026, d + 0.004, d + out * 0.75, colour, 0.5, "oTB")


SOUTH = [(10.35, 11.55), (13.35, 14.55), (16.70, 17.65), (20.30, 21.55), (24.25, 25.55), (28.0, 29.2), (31.3, 32.5), (35.0, 36.2)]


def south():
    """The court side: the front bays, the open stair behind its raked wall, the long back part."""
    f, U = SO, SU
    a, b = U(ST), U(0)
    front_ = [(U(2.92), U(1.92), 2), (U(4.24), U(3.26), 2), (U(5.50), U(4.94), 0)]
    door = (U(5.55), U(4.15), 0.0, 3.05)
    ac, r = U(2.05), 0.88
    fw(f, a, b, 0.0, CZ0 + 0.05, [(ac - r, ac + r, 0.0, ARC_TOP(r)), door], CREAM)
    scored(f, a, b, 0.0, CZ0, [(ac, r)], 0.42, foot=3.7)
    spandrel(f, ac, r, M.SPRING, ARC_TOP(r), 0, -0.36, CREAM)
    rev(f, ac - r, ac + r, 0.0, M.SPRING, 0, -0.36, CREAM, top=False, bottom=False)
    lunette(f, ac, r)
    balustrade(f, ac - r, ac + r, -0.08)
    rev(f, *door, 0, -0.25, CREAM)
    glass_doors(f, door[0], door[1], 0.08, 3.05, 2, 0.6, (236, 236, 232), d=-0.22)
    f.box("Stone", door[0] - 0.1, door[1] + 0.1, 0.0, 0.10, -0.25, 0.42, (176, 104, 92), 0.2, "olrT")
    hs = [(p, q, *(z if n else (z[0] + 0.55, z[1]))) for p, q, n in front_ for z in F_ALL]
    fw(f, a, b, CZ0 + 0.05, M.FILLET[1], hs, foot=False)
    for h in hs:
        win(f, *h, leaves=2 if h[1] - h[0] > 0.7 else 1, rows=5 if h[1] - h[0] > 0.7 else 3)
    parapet_bays(f, [(U(4.5), U(2.7))], a, b)
    # the stair: a wall raked with its flight, dark behind
    c = U(SY)
    rake = lambda u: 8.10 + (9.70 - 8.10) * (u - c) / (a - c)  # noqa: E731
    fw(f, c, a, 0.0, 8.10, (), WALL)
    f.shape("Stucco", [[(c, 8.10), (a, 8.10), (a, 9.70)]], 0.0, WALL)
    p, q = f.at(c, 8.10, 0), f.at(a, 9.70, 0)
    G.poly("Stucco", [p, q, q - f.N * 0.16, p - f.N * 0.16], COPE, 0.2, want=Z)
    G.poly("Stucco", [f.at(c, 5.0, -0.16), f.at(a, 6.6, -0.16), f.at(a, 9.70, -0.16), f.at(c, 8.10, -0.16)], dirty(WALL, 0.2), want=-f.N)
    n = 9
    for k in range(n):                                                         # its steps
        u0, u1, z = c + (a - c) * k / n, c + (a - c) * (k + 1) / n, 7.0 + 1.55 * k / n
        f.box("Stucco", u0, u1, z - 0.4, z, -SX, -0.16, (176, 176, 172), 0.25, "Tl")
    panel((SX, SY), (0, SY), 0.0, 8.10, WALL)
    fw(Facet((SX, ST), (0, ST)), 0, SX, 6.0, M.TOP - 0.1, [(0.6, 1.5, 9.0, 11.0)], WALL, foot=False)
    G.poly("Enamel", [(SX - 0.6, ST - 0.05, 9.0), (SX - 1.5, ST - 0.05, 9.0), (SX - 1.5, ST - 0.05, 11.0), (SX - 0.6, ST - 0.05, 11.0)], (70, 74, 78), 0.5, want=(0, 1, 0))
    fw(f, U(SY), U(ST), 6.0, M.TOP - 0.1, d=-SX, foot=False)
    panel((SX, ST - 0.22), (SX, ST), 14.9, M.TOP, WALL)
    panel((SX, ST), (SX + 0.26, ST), 14.9, M.TOP - 0.02, WALL)                       # the end of the parapet behind the stair
    fw(Facet((0, ST - 0.22), (SX, ST - 0.22)), 0, SX, 15.0, M.TOP, (), WALL, foot=False)
    G.poly("Stucco", [(0, ST - 0.22, M.TOP), (SX, ST - 0.22, M.TOP), (SX, ST, M.TOP), (0, ST, M.TOP)], COPE, 0.2, want=Z)
    G.poly("Stucco", [(SX, ST, M.TOP), (0, ST, M.TOP), (0, ST, M.TOP - 0.12), (SX, ST, M.TOP - 0.12)], COPE, 0.2, want=(0, 1, 0))
    # the long back part
    hs = [(U(q), U(p), *z) for p, q in SOUTH for z in F_ALL]
    low = [(U(q), U(p), 0.95, 2.95) for p, q in SOUTH[2:]]
    drs = [(U(11.6), U(10.3), 0.0, 2.6), (U(14.6), U(13.3), 0.0, 2.6)]
    fw(f, 0, U(SY), 0.0, M.FILLET[1] - 0.05, hs + low + drs, d=-SX)
    for h in hs + low:
        win(f, *h, d0=-SX, panes=1)
    for h in drs:
        rev(f, *h, -SX, -SX - 0.16, WALL)
        glass_doors(f, h[0], h[1], 0.05, h[3], 2, 0.5, (232, 232, 228), d=-SX - 0.14)
    f.box("Stucco", 0, U(SY), 4.86, 4.98, -SX, -SX + 0.05, BLUE, 0.14, "oTB")
    parapet_bays(f, [(U((p + q) / 2 + 0.75), U((p + q) / 2 - 0.75)) for p, q in SOUTH], 0, U(ST), d=-SX)
    B = Path.plan([(SX, D), (SX, ST)], closed=False)
    coping(B, 0, B.length, M.TOP, 0.22, 0.14, 0.05, COPE)
    for y in (12.45, 19.0, 23.0, 30.3):
        pipe(f, U(y), 0.2, 15.0, -SX, (214, 212, 204))
    for y, z in ((18.2, 8.3), (26.6, 11.3)):
        louvre(f, U(y) - 0.2, U(y) + 0.2, z, z + 0.3, -SX, (206, 204, 196))


def roofs():
    """Grey felt on the front block, a terrace with a hedge and lounge seats, a walk along the south side, plant."""
    z = 15.10
    felt = [(150, 160, 158), (140, 151, 150), (160, 168, 165), (132, 144, 144)]
    for y in np.arange(0.2, 14.0, 1.15):
        x = 0.2 if y < ST - 1.2 else SX + 0.2
        while x < W - 0.2:
            w = RNG.uniform(1.8, 3.6)
            x1, y1 = min(W - 0.2, x + w), min(14.1, y + 1.15)
            if True:
                G.poly("Stucco", [(x, y, z), (x1, y, z), (x1, y1, z), (x, y1, z)], tone(RNG.choice(felt), 0.05), 0.4, want=Z)
                G.poly("Stucco", [(x, y, z + 0.004), (x1, y, z + 0.004), (x1, y + 0.03, z + 0.004), (x, y + 0.03, z + 0.004)], (112, 122, 122), 0.4, want=Z)
            x = x1
    G.poly("Stucco", [(0.2, 4.9, z - 0.01), (SX + 0.2, 4.9, z - 0.01), (SX + 0.2, ST - 0.2, z - 0.01), (0.2, ST - 0.2, z - 0.01)], (140, 150, 150), 0.4, want=Z)
    G.poly("Stucco", [(SX + 0.1, 5.0, z - 0.01), (W - 0.2, 5.0, z - 0.01), (W - 0.2, 14.1, z - 0.01), (SX + 0.1, 14.1, z - 0.01)], (140, 150, 150), 0.4, want=Z)
    for x, y in ((4.2, 3.6), (9.6, 7.4), (12.6, 4.4), (6.8, 11.5)):
        cyl("Enamel", x, y, 0.07, z, z + 0.45, (170, 170, 166), 0.5, sides=10)
        cyl("Enamel", x, y, 0.13, z + 0.45, z + 0.52, (150, 150, 148), 0.5, sides=10)
    box("Stucco", (2.4, 14.1, z), (W - 0.2, 14.35, z + 0.42), WALL, 0.2, "xXyYZ")
    rooftop(5.6, 8.8, z, 1.8, 1.1, 1.0)
    rooftop(8.6, 9.6, z, 1.5, 1.0, 0.9)
    tiles(2.4, 14.35, W - 0.2, R1, z + 0.03, (1.2, 1.2), ((204, 194, 176), (196, 186, 168)))
    tiles(2.4, R1, 4.3, D - 0.25, z + 0.03, (0.95, 1.2), ((204, 194, 176), (196, 186, 168)))
    tiles(2.4, ST + 3.0, 4.2, 14.1, z + 0.05, (0.9, 1.2), ((204, 194, 176), (196, 186, 168)))
    planter(4.6, 15.9, 14.9, 16.7, z + 0.03, 0.5, (206, 200, 188), "Stucco", None)
    hedge(4.66, 15.96, 14.84, 16.64, z + 0.5, 0.82, 55, 0.17)
    for x, y, yaw in ((6.2, 18.2, 0), (9.6, 18.2, 0), (13.0, 18.4, 0), (6.6, 21.8, 1), (12.2, 21.8, 1)):       # lounge seats round low tables
        w, dd = (2.0, 0.85) if yaw == 0 else (0.85, 2.0)
        rbox("Enamel", (x - w / 2, y - dd / 2, z + 0.10), (x + w / 2, y + dd / 2, z + 0.34), (92, 84, 76), 0.6, 0.02)
        rbox("Fabric", (x - w / 2 + 0.05, y - dd / 2 + 0.05, z + 0.34), (x + w / 2 - 0.05, y + dd / 2 - 0.05, z + 0.48), (214, 208, 196), 0.5, 0.03)
        if yaw == 0:
            rbox("Fabric", (x - w / 2, y + dd / 2 - 0.2, z + 0.34), (x + w / 2, y + dd / 2, z + 0.82), (206, 200, 188), 0.5, 0.03)
        else:
            rbox("Fabric", (x + w / 2 - 0.2, y - dd / 2, z + 0.34), (x + w / 2, y + dd / 2, z + 0.82), (206, 200, 188), 0.5, 0.03)
    for x, y in ((8.0, 19.9), (11.4, 20.2), (9.2, 22.8)):
        lathe("Enamel", (x, y), [(0.0, z + 0.36), (0.42, z + 0.36), (0.42, z + 0.40), (0.0, z + 0.40)], (150, 104, 66), 0.5, 18)
        lathe("Enamel", (x, y), [(0.22, z + 0.03), (0.16, z + 0.36)], (70, 62, 54), 0.5, 12)
    for x, y in ((5.0, 23.8), (14.8, 23.8), (3.1, 16.4)):
        pot(x, y, z + 0.03, 0.26, 0.5, (196, 190, 178), "grass")
    G.poly("Stucco", [(4.3, E0, 14.9), (4.3, D - 0.2, 14.9), (4.3, D - 0.2, z + 0.03), (4.3, E0, z + 0.03)], (196, 188, 172), 0.3, want=(1, 0, 0))
    # the pavilion's own roof
    rooftop(8.4, 27.6, 18.05, 2.4, 1.6, 1.2)
    rooftop(8.6, 30.6, 18.05, 1.8, 1.2, 1.0)
    G.poly("Stucco", [(4.3, E0, 14.95), (W - 0.4, E0, 14.95), (W - 0.4, D - 0.2, 14.95), (4.3, D - 0.2, 14.95)], (150, 154, 152), 0.35, want=Z)
    rooftop(12.4, 35.4, 14.95, 1.4, 0.9, 0.8)
    fw(Facet((W + PV, E0), (4.3, E0)), 0, 2.0, 14.9, 15.1, foot=False)


def inside():
    """What the open arches show: a dining room as deep as the front bays, a hall along 10th Street."""
    z, zc = FLOOR, 4.95
    warm, ceil = (222, 204, 168), (120, 98, 76)
    x0, y1, xw = 0.36, 7.2, 9.6
    tiles(x0, 0.30, W - 0.42, y1, z, (0.6, 0.6), ((150, 122, 104), (158, 130, 112), (142, 114, 98)))
    tiles(xw, y1, W - 0.42, 22.0, z, (0.6, 0.6), ((150, 122, 104), (158, 130, 112), (142, 114, 98)))
    G.poly("Stucco", [(x0, 0.3, zc), (W - 0.42, 0.3, zc), (W - 0.42, y1, zc), (x0, y1, zc)], ceil, want=-Z)
    G.poly("Stucco", [(xw, y1, zc), (W - 0.42, y1, zc), (W - 0.42, 22.0, zc), (xw, 22.0, zc)], ceil, want=-Z)
    bw = Facet((x0, y1), (xw, y1))
    fw(bw, 0, xw - x0, z - 0.03, zc, [(2.2, 4.4, z, 3.2)], warm, step=(1.2, 1.2))
    rev(bw, 2.2, 4.4, z, 3.2, 0, -0.3, warm, bottom=False)
    G.poly("Stucco", [(x0 + 2.2, y1 + 0.3, z), (x0 + 4.4, y1 + 0.3, z), (x0 + 4.4, y1 + 0.3, 3.2), (x0 + 2.2, y1 + 0.3, 3.2)], (74, 54, 44), want=(0, -1, 0))
    fw(Facet((xw, y1), (xw, 22.0)), 0, 22.0 - y1, z - 0.03, zc, [], warm, step=(1.2, 1.2))
    panel((xw, 22.0), (W - 0.42, 22.0), z, zc, warm)
    # backs of the arcades (the plaster between the arches, seen from within)
    bk = Facet((W - 0.42, 0.36), (x0, 0.36))
    L_ = W - 0.42
    fw(bk, 0, bk.L, z, zc, [(L_ - c - r, L_ - c + r, z, ARC_TOP(r)) for c, r in M.FRONT_ARCHES], warm, step=(1.2, 1.2))
    for c, r in M.FRONT_ARCHES:
        spandrel(bk, L_ - c, r, M.SPRING, ARC_TOP(r), 0, 0.0, warm)
    bs = Facet((W - 0.42, 22.0), (W - 0.42, 0.36))
    fw(bs, 0, bs.L, z, zc, [(22.0 - c - 1.17, 22.0 - c + 1.17, z, ARC_TOP(1.17)) for c in M.SIDE_ARCHES], warm, step=(1.2, 1.2))
    for c in M.SIDE_ARCHES:
        spandrel(bs, 22.0 - c, 1.17, M.SPRING, ARC_TOP(1.17), 0, 0.0, warm)
    so = Facet((x0, 0.36), (x0, y1))
    fw(so, 0, so.L, z - 0.03, zc, [(2.05 - 0.88 - 0.36, 2.05 + 0.88 - 0.36, z, 3.30)], warm, step=(1.2, 1.2))
    for f, cs in ((bk, [(L_ - c, r) for c, r in M.FRONT_ARCHES]), (bs, [(22.0 - c, 1.17) for c in M.SIDE_ARCHES])):
        for c, r in cs:                                                         # the fanlights from inside
            f.poly("Enamel", [(c - r, 3.33, -0.02), (c + r, 3.33, -0.02)] + [(*q, -0.02) for q in arc_(c, M.SPRING, r, n=16)[::-1]], (150, 166, 172), 0.25)
            for k in range(1, 6):
                u = c - r + 2 * r * k / 6
                f.box("Enamel", u - 0.014, u + 0.014, 3.30, M.SPRING + math.sqrt(r * r - (u - c) ** 2) * 0.98, -0.02, 0.0, FRAME, 0.45, "olr")
            for zz in (3.36, 3.75, 4.10):
                h = r if zz < M.SPRING else math.sqrt(r * r - (zz - M.SPRING) ** 2)
                f.box("Enamel", c - h, c + h, zz - (0.06 if zz < 3.4 else 0.02), zz + 0.02, -0.03, 0.0, FRAME, 0.45, "oTBi")
    # a bar at the back, bottles behind it
    rbox("Enamel", (5.6, 5.6, z), (9.3, 6.2, z + 1.08), (98, 62, 42), 0.4, 0.02)
    rbox("Marble", (5.5, 5.5, z + 1.08), (9.4, 6.3, z + 1.13), (226, 222, 212), 0.2, 0.01)
    for k in range(3):
        box("Enamel", (5.6, 6.9, z + 1.3 + 0.45 * k), (9.3, 7.15, z + 1.33 + 0.45 * k), (120, 80, 54), 0.4)
        for i in range(16):
            x = 5.75 + 0.22 * i + RNG.uniform(-0.03, 0.03)
            cyl("Enamel", x, 7.02, 0.035, z + 1.33 + 0.45 * k, z + 1.33 + 0.45 * k + RNG.uniform(0.2, 0.3), RNG.choice([(70, 96, 60), (150, 96, 40), (196, 200, 196), (110, 40, 36), (52, 60, 84)]), 0.15, sides=6)
    for x, y in ((1.9, 2.6), (4.6, 2.4), (7.6, 2.6), (10.8, 2.4), (13.6, 2.6), (13.0, 5.4), (3.2, 4.9), (12.6, 9.6), (12.6, 16.4)):
        round_table(x, y, z)
        for a in (0.3, 0.3 + PI):
            bistro(x + 0.72 * math.cos(a), y + 0.72 * math.sin(a), a + PI, z)
    for x, yaw in ((1.98, 0.1), (3.85, -0.2), (5.5, 0.2), (6.95, 0.0), (11.65, 0.25)):
        fan(x, 1.25, 1.50, z, 0.40, yaw)
    for c in M.SIDE_ARCHES[1:]:                                                 # plants behind the trellis
        if c != M.SIDE_ARCHES[3]:
            broadleaf(W - 1.35, c + 0.4, 0.95, 1.5, 7, (74, 112, 54))
            bush((W - 0.72, c - 0.45, 1.65), (0.26, 0.5, 0.55), size=0.22, kind="broad", cover=1.6)
    for c, r in M.FRONT_ARCHES:                                                 # tied curtains
        for s in (-1, 1):
            drape(c + s * (r - 0.02), 0.48, z + 0.1, 3.45, s)


def drape(x, y, z0, z1, s, w=0.34, colour=(226, 214, 190)):
    """A gathered curtain, tied back toward the pier."""
    n, rows = 7, 6
    at = lambda i, j: V3(x - s * (w * (0.35 + 0.65 * abs(math.cos(PI * 0.55 * j / rows + 0.4))) * i / n), y + 0.035 * (i % 2), z1 + (z0 - z1) * j / rows)  # noqa: E731
    for i in range(n):
        for j in range(rows):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            c = L(colour) * (0.82 + 0.22 * (i % 2))
            G.poly("Fabric", q, c, 0.5, want=(0, -1, 0))
            G.poly("Fabric", [v + V3(0, 0.004, 0) for v in q], c, 0.5, want=(0, 1, 0))


# --- The street and the court ----------------------------------------------------------------------------------------------
def fan(x, y, zc, zf, r=0.31, yaw=0.0):
    """A black drum-cage fan on its post (as in victor_blender.py)."""
    ink = (34, 34, 36)
    tube("Enamel", [(x, y + 0.08, zf + 0.03), (x, y + 0.08, zc)], 0.021, ink, 0.4, 7)
    lathe("Enamel", (x, y + 0.08), [(0.24, zf), (0.24, zf + 0.03), (0.05, zf + 0.06), (0.0, zf + 0.06)], ink, 0.5, 16)
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - r * c, y - r * s), (x + r * c, y + r * s))
    P = lambda a, q, d: (r + a * math.cos(q), zc + a * math.sin(q), d)  # noqa: E731
    for d in (0.0, 0.13):
        for k, rr in enumerate((r, r * 0.72, r * 0.42)):
            f.tube("Enamel", [P(rr, t, d + (0.02 * (1 - rr / r) if d else -0.02 * (1 - rr / r))) for t in np.linspace(0, 2 * PI, 15)[:-1]], 0.010 if k == 0 else 0.004, ink, 0.4, 3, True)
        for t in np.linspace(0, 2 * PI, 13)[:-1]:
            f.tube("Enamel", [P(r * 0.18, t, d + (0.017 if d else -0.017)), P(r, t, d)], 0.0035, ink, 0.4, 3)
    for k in range(4):
        t = PI / 2 * k + 0.4
        q = [P(0.03, t, 0.055), P(r * 0.86, t, 0.045), P(r * 0.88, t + 0.62, 0.075), P(0.03, t + 0.9, 0.075)]
        for v in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            f.poly("Enamel", v, (196, 198, 200), 0.3)
            f.poly("Enamel", [(u, z, d - 0.0015) for u, z, d in v], (196, 198, 200), 0.3, want=(0, 0, -1))
    f.tube("Enamel", [(r, zc, -0.10), (r, zc, 0.09)], 0.055, ink, 0.4, 9)


def bistro(x, y, yaw, z=0.03):
    """A bent cane chair without arms: an oval back and a round-cornered seat, woven white with grey blue chevrons."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.22, y - c * 0.22), (x - s * 0.22, y + c * 0.22))
    cane, h = tone(CANE, 0.06), 0.45
    ink, pale = (112, 122, 138), (238, 237, 231)
    for u, d0, d1 in ((0.05, 0.17, 0.22), (0.39, 0.17, 0.22), (0.05, -0.17, -0.25), (0.39, -0.17, -0.25)):
        tube("Enamel", [f.at(*q) for q in [(u + (0.02 if u < 0.2 else -0.02), z + h - 0.02, d0), (u - (0.02 if u < 0.2 else -0.02), z, d1)]], 0.015, cane, 0.45, 4, caps=False)
    f.tube("Enamel", [(0.06, z + 0.24, 0.19), (0.38, z + 0.24, 0.19), (0.38, z + 0.24, -0.20), (0.06, z + 0.24, -0.20)], 0.009, cane, 0.45, 3, True)
    e = lambda k: -0.19 - 0.12 * (k / 0.47) ** 1.2  # noqa: E731                 # the back leans away as it rises
    half = lambda k: 0.205 * (1 - (abs(k - 0.20) / 0.285) ** (3.0 if k > 0.2 else 4.0)) ** 0.36  # noqa: E731
    ks = [0.0, 0.10, 0.22, 0.34, 0.41, 0.455, 0.478]
    edge = [(0.22 - half(k), z + h + k, e(k)) for k in ks] + [(0.22, z + h + 0.485, e(0.485))] + [(0.22 + half(k), z + h + k, e(k)) for k in ks[::-1]]
    tube("Enamel", [f.at(*q) for q in edge], 0.015, cane, 0.45, 4, caps=False)
    for a, b in zip(ks[1:-1], ks[2:]):
        q = [(0.22 - half(a), z + h + a, e(a)), (0.22 + half(a), z + h + a, e(a)), (0.22 + half(b), z + h + b, e(b)), (0.22 - half(b), z + h + b, e(b))]
        f.poly("Enamel", q, pale, 0.6)
        f.poly("Enamel", [(u, v, d - 0.010) for u, v, d in q], pale, 0.6, want=(0, 0, -1))
    for k in np.arange(0.12, 0.40, 0.052):                                       # chevrons on both faces of the back
        for t in (-1, 1):
            w = half(k + 0.02) - 0.012
            q = [(0.22, k), (0.22 + t * w, k + 0.050), (0.22 + t * w, k + 0.072), (0.22, k + 0.022)]
            for dd, n in ((0.003, 1), (-0.013, -1)):
                f.poly("Enamel", [(u, z + h + v, e(v) + dd) for u, v in q], ink, 0.6, want=(0, 0, n))
    seat = [(0.05, -0.20), (0.39, -0.20), (0.43, -0.10), (0.42, 0.14), (0.35, 0.215), (0.09, 0.215), (0.02, 0.14), (0.01, -0.10)]
    f.poly("Enamel", [(u, z + h + 0.012, d) for u, d in seat], pale, 0.6, want=(0, 1, 0))
    for (a, b), (c_, d) in zip(seat, seat[1:] + seat[:1]):
        f.poly("Enamel", [(a, z + h - 0.02, b), (c_, z + h - 0.02, d), (c_, z + h + 0.012, d), (a, z + h + 0.012, b)], cane, 0.5, want=((a + c_) / 2 - 0.22, 0, (b + d) / 2))
    for k in np.arange(-0.17, 0.14, 0.062):
        for t in (-1, 1):
            f.poly("Enamel", [(0.22, z + h + 0.0145, k), (0.22 + t * 0.185, z + h + 0.0145, k + 0.045), (0.22 + t * 0.185, z + h + 0.0145, k + 0.069), (0.22, z + h + 0.0145, k + 0.024)], ink, 0.6, want=(0, 1, 0))


def laid(x, y, z, r, n=2):
    for k in range(n):
        a = 2 * PI * k / n + 0.3
        p = (x + r * math.cos(a), y + r * math.sin(a))
        lathe("Enamel", p, [(0.125, z + 0.002), (0.125, z + 0.018), (0.0, z + 0.010)], (240, 240, 236), 0.2, 10)
        lathe("Enamel", (p[0] + 0.13, p[1] + 0.09), [(0.026, z), (0.03, z + 0.12), (0.0, z + 0.11)], (212, 220, 222), 0.08, 6)
    lathe("Enamel", (x, y), [(0.04, z), (0.045, z + 0.07), (0.0, z + 0.07)], (226, 224, 216), 0.3, 7)
    clump((x, y, z + 0.13), 0.08, 0.08, 0.06, 14, 0.07, greens=[(92, 136, 62), (120, 160, 80), (210, 90, 70)])


def round_table(x, y, z=0.03, r=0.40):
    c = tone(TEAK, 0.06)
    lathe("Enamel", (x, y), [(0.0, z + 0.70), (r, z + 0.70), (r + 0.008, z + 0.725), (r, z + 0.745), (0.0, z + 0.745)], c, 0.5, 22)
    for k in range(4):
        a = PI / 4 + PI / 2 * k
        o = V3(math.cos(a), math.sin(a))
        beam(V3(x, y, z) + o * 0.26, V3(x, y, z + 0.70) + o * 0.10, 0.07, 0.07, tone(TEAK, 0.08), alpha=0.5)
    laid(x, y, z + 0.745, r * 0.6)


def square_table(x, y, z=0.03, a=0.42, b=0.42):
    rbox("Enamel", (x - a, y - b, z + 0.70), (x + a, y + b, z + 0.745), tone(TEAK, 0.06), 0.5, 0.006, True)
    for s in (-1, 1):
        for t in (-1, 1):
            beam((x + s * (a - 0.07), y + t * (b - 0.07), z), (x + s * (a - 0.20), y + t * (b - 0.07), z + 0.70), 0.07, 0.07, tone(TEAK, 0.08), alpha=0.5)
    laid(x, y, z + 0.745, min(a, b) * 0.6, 4 if a > 0.5 else 2)


def seats(x, y, sq=True, n=2, yaw=0.0, z=0.03):
    (square_table if sq else round_table)(x, y, z)
    for k in range(n):
        a = yaw + 2 * PI * k / n
        q = 0.74 + RNG.uniform(-0.03, 0.08)
        bistro(x + q * math.cos(a), y + q * math.sin(a), a + PI + RNG.uniform(-0.18, 0.18), z)


def garland(pts, n, size=0.17, spread=0.09):
    """Leaves wound round a post or along a rail."""
    pts = [np.array(p, float) for p in pts]

    def one():
        k = RNG.randrange(len(pts) - 1)
        t = RNG.random()
        o = V3(RNG.gauss(0, 1), RNG.gauss(0, 1), RNG.gauss(0, 0.6))
        o /= np.linalg.norm(o)
        return pts[k] + (pts[k + 1] - pts[k]) * t + o * spread, o, 0.65 + 0.35 * max(0, o[2] + 0.4)
    sprigs(one, size, n, [(48, 82, 36), (62, 98, 44), (78, 116, 54), (40, 70, 32)])


def parasol(x0, x1, y0, y1, ze=2.56, zt=3.05, mast=None, colour=(236, 230, 216)):
    """A big square market umbrella: taut canvas on dark struts, its mast at the back wound with leaves."""
    ink = (62, 60, 56)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rim = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    top = V3(cx, cy, zt)
    m = 4
    for k in range(4):
        a, b = V3(*rim[k], ze), V3(*rim[(k + 1) % 4], ze)
        mid = (a + b) / 2 - Z * 0.035
        c = tone(colour, 0.02, 0.006)
        for p, q in ((a, mid), (mid, b)):
            for i in range(m):
                t0, t1 = i / m, (i + 1) / m
                sag = lambda t: Z * 0.03 * math.sin(PI * t)  # noqa: E731
                v = [p + (top - p) * t0 - sag(t0), q + (top - q) * t0 - sag(t0), q + (top - q) * t1 - sag(t1), p + (top - p) * t1 - sag(t1)]
                v = v if i < m - 1 else v[:3]
                G.poly("Fabric", v, c, 0.5, want=Z)
                G.poly("Fabric", [w - Z * 0.006 for w in v], c * 0.94, 0.5, want=-Z)
        o = V3((a + b)[0] / 2 - cx, (a + b)[1] / 2 - cy)
        o /= np.linalg.norm(o)
        for p, q in ((a, mid), (mid, b)):
            for s in (1, -1):
                G.poly("Fabric", [p + o * 0.003 * s, q + o * 0.003 * s, q + o * 0.003 * s - Z * 0.09, p + o * 0.003 * s - Z * 0.09], c, 0.5, want=o * s)
        hub = V3(cx, cy, ze - 0.02)
        for e in (a, (a + b) / 2):                                              # struts, well under the cloth
            beam(hub + Z * 0.38, e + (top - e) * 0.03 - Z * 0.075, 0.028, 0.045, ink, alpha=0.45)
            j = hub + (e - hub) * 0.52
            j[2] = e[2] + (zt - e[2]) * 0.50 - 0.10
            beam(hub - Z * 0.16, j, 0.022, 0.034, ink, alpha=0.45)
    cyl("Enamel", cx, cy, 0.05, ze - 0.22, zt - 0.05, ink, 0.45, sides=10)
    if mast:
        mx, my = mast
        rbox("Enamel", (mx - 0.42, my - 0.42, 0.03), (mx + 0.42, my + 0.42, 0.16), (58, 58, 60), 0.6, 0.012)
        beam((mx, my, 0.1), (mx, my, 2.44), 0.09, 0.09, ink, alpha=0.45)
        beam((mx, my, 2.38), (cx, cy, ze - 0.12), 0.07, 0.10, ink, alpha=0.45)
        garland([(mx, my, 0.15), (mx, my, 1.2), (mx, my, 2.4)], 170, 0.18, 0.13)
        garland([(mx, my, 2.38), (mx + (cx - mx) * 0.8, my + (cy - my) * 0.8, 2.42)], 40, 0.18, 0.10)


def fringed(x, y, r=1.45, zr=2.12, zt=2.86):
    """A tan umbrella with a scalloped edge and a white fringe."""
    tan, n = (208, 180, 140), 8
    pole = (120, 74, 48)
    pt = lambda k, rr, z: V3(x + rr * math.cos(2 * PI * k / n + 0.2), y + rr * math.sin(2 * PI * k / n + 0.2), z)  # noqa: E731
    for k in range(n):
        c = tone(tan, 0.03)
        for i in range(4):
            t0, t1 = i / 4, (i + 1) / 4
            zz = lambda t: zr + (zt - zr) * t ** 0.9  # noqa: E731
            q = [pt(k, r * (1 - t0), zz(t0)), pt(k + 1, r * (1 - t0), zz(t0)), pt(k + 1, r * (1 - t1), zz(t1)), pt(k, r * (1 - t1), zz(t1))]
            q = q if i < 3 else q[:3]
            G.poly("Fabric", q, c, 0.5, want=Z)
            G.poly("Fabric", [v - Z * 0.005 for v in q], c * 0.9, 0.5, want=-Z)
        a, b = pt(k, r, zr), pt(k + 1, r, zr)
        o = (a + b) / 2 - V3(x, y, zr)
        m = 6
        for i in range(m):
            p, q = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
            dp, dq = (0.12 + 0.07 * math.sin(PI * j / m) for j in (i, i + 1))
            for s in (1, -1):
                e = o * 0.002 * s
                G.poly("Fabric", [p + e, q + e, q + e - Z * dq, p + e - Z * dp], c, 0.5, want=o * s)
                for g in range(3):                                              # the fringe, strand by strand
                    u, v = (g + 0.08) / 3, (g + 0.80) / 3
                    a0, a1 = p + (q - p) * u - Z * (dp + (dq - dp) * u), p + (q - p) * v - Z * (dp + (dq - dp) * v)
                    G.poly("Fabric", [a0 + e, a1 + e, a1 + e - Z * 0.09, a0 + e - Z * 0.09], (240, 236, 224), 0.5, want=o * s)
        beam(pt(k, r * 0.97, zr - 0.02), V3(x, y, zt - 0.10), 0.018, 0.022, pole, alpha=0.5)
    cyl("Enamel", x, y, 0.024, 0.05, zt + 0.06, pole, 0.5, sides=8)
    lathe("Enamel", (x, y), [(0.03, zt), (0.045, zt + 0.06), (0.0, zt + 0.14)], pole, 0.5, 8)
    rbox("Stone", (x - 0.28, y - 0.28, 0.03), (x + 0.28, y + 0.28, 0.10), (206, 202, 194), 0.3, 0.012)


def thatch(x, y, r=1.5, zr=2.15, zt=3.05):
    """A palm-thatched parasol on a post."""
    straw = [(176, 156, 120), (154, 134, 100), (194, 174, 138), (136, 116, 84)]
    for lay, (r0, r1, z0, z1) in enumerate(((0.62, 1.0, 0.36, 0.0), (0.32, 0.72, 0.66, 0.26), (0.0, 0.42, 1.0, 0.55))):
        n = 30 - 6 * lay
        for k in range(n):
            a, b = 2 * PI * (k - 0.12) / n, 2 * PI * (k + 1.12) / n
            h = lambda t: zr + (zt - zr) * t + 0.02 * (k % 2)  # noqa: E731
            rr = r * r1 * RNG.uniform(0.90, 1.08)
            q = [V3(x + rr * math.cos(a), y + rr * math.sin(a), h(z1) - RNG.uniform(0, 0.10)), V3(x + rr * math.cos(b), y + rr * math.sin(b), h(z1) - RNG.uniform(0, 0.10)),
                 V3(x + r * r0 * math.cos(b), y + r * r0 * math.sin(b), h(z0)), V3(x + r * r0 * math.cos(a), y + r * r0 * math.sin(a), h(z0))]
            c = tone(RNG.choice(straw), 0.08)
            G.poly("Fabric", q, [c * 0.85, c * 0.85, c * 1.1, c * 1.1], 0.6, want=Z)
            G.poly("Fabric", [v - Z * 0.012 for v in q], c * 0.6, 0.6, want=-Z)
    tube("Enamel", [(x, y, 0.05), (x + 0.02, y, 1.4), (x, y, zt - 0.1)], 0.055, (126, 92, 62), 0.7, 8)
    lathe("Fabric", (x, y), [(0.12, zt - 0.10), (0.09, zt + 0.02), (0.0, zt + 0.10)], (150, 118, 74), 0.6, 10)


def box_plant(x, y, a=0.36, h=0.74, r=0.52, bh=0.42):
    """A tall black planter with a loose green bush."""
    rbox("Enamel", (x - a, y - a, 0.03), (x + a, y + a, 0.03 + h), (52, 54, 56), 0.55, 0.012)
    box("Ground", (x - a + 0.04, y - a + 0.04, h + 0.031), (x + a - 0.04, y + a - 0.04, h + 0.034), (92, 72, 54), 0.95, "Z")
    bush((x, y, h + 0.05 + bh * 0.62), (r, r, bh), [(82, 122, 48), (104, 146, 60), (66, 104, 42), (126, 164, 74)], 0.24, "broad", 2.2, -0.55)


def board(x, y, yaw=0.0):
    """The tall photo menu."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - 0.26 * c, y - 0.26 * s), (x + 0.26 * c, y + 0.26 * s))
    f.box("Enamel", 0, 0.52, 0.12, 1.88, -0.05, 0.05, (206, 206, 202), 0.4, "oilrTB")
    f.box("Enamel", -0.05, 0.57, 0.05, 0.12, -0.18, 0.18, (70, 70, 72), 0.5, "oilrTB")
    g = Facet((x + 0.26 * c, y + 0.26 * s), (x - 0.26 * c, y - 0.26 * s))
    for h in (f, g):
        h.quad("Enamel", 0.03, 0.49, 0.17, 1.84, 0.052, (240, 232, 212), 0.4)
        h.quad("Enamel", 0.06, 0.46, 1.58, 1.80, 0.054, (176, 84, 52), 0.4)
        h.quad("Enamel", 0.12, 0.40, 1.67, 1.72, 0.056, (246, 236, 214), 0.4)
        for k in range(12):
            for i in range(3):
                u, z = 0.065 + 0.145 * i, 0.22 + 0.112 * k
                h.quad("Enamel", u, u + 0.105, z + 0.028, z + 0.090, 0.054, tone(RNG.choice([(198, 120, 60), (180, 70, 48), (120, 140, 70), (220, 190, 130), (150, 100, 70)]), 0.15), 0.4)
                h.quad("Enamel", u, u + 0.09, z + 0.008, z + 0.016, 0.054, (90, 80, 70), 0.5)


def wicker(x, y, z=2.2, r=0.30):
    """A woven dome shade."""
    lathe("Enamel", (x, y), [(r, z), (r * 1.02, z + 0.02), (r * 0.92, z + 0.16), (r * 0.62, z + 0.29), (r * 0.18, z + 0.34), (0.0, z + 0.345)], (176, 124, 78), 0.8, 18)
    lathe("Enamel", (x, y), [(0.0, z + 0.33), (r * 0.58, z + 0.275), (r * 0.88, z + 0.15), (r * 0.97, z)], (206, 164, 110), 0.8, 18)
    for k in range(5):
        zz = z + 0.03 + 0.055 * k
        rr = r * (1.03 - 0.02 * k - 0.028 * k * k)
        tube("Enamel", [(x + rr * math.cos(t), y + rr * math.sin(t), zz) for t in np.linspace(0, 2 * PI, 17)[:-1]], 0.007, (140, 94, 58), 0.8, 4, True)
    lathe("Neon", (x, y), [(0.0, z + 0.08), (0.05, z + 0.12), (0.045, z + 0.17), (0.0, z + 0.19)], (255, 210, 146), 0.5, 8)
    tube("Enamel", [(x, y, z + 0.34), (x, y, z + 0.75)], 0.005, INK, 0.4, 4)


def bed(x0, y0, x1, y1, r=0.5):
    """A street tree bed: white gravel, a clipped hedge."""
    c = [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r), (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]
    prism("Stone", c, 0.0, 0.065, (232, 230, 224), 0.3)
    hedge(x0 + 0.35, y0 + 0.35, x1 - 0.35, y1 - 0.35, 0.06, 0.46, 200, greens=[(58, 98, 40), (74, 118, 48), (92, 138, 58)])


SLAB = 2.05


def street():
    """The walks to both kerbs, the terrace under its umbrellas, the beds with their palms."""
    x0, y1 = M.LOT[0], M.LOT[3]
    st = G.d.setdefault("Stone", ([], [], [], []))
    n0 = len(st[0])
    walk_round(x0, y1, 0.0, W, True, 1.0, M.WALK, SLAB, painted=9.0)                     # (the real corner is rounder: here it fills the game's square one)
    was, paint = L((186, 182, 172)), L((222, 176, 52))                               # Ocean Drive's kerb is yellow all along
    for n in range(n0, len(st[0])):
        p, c = st[0][n], st[2][n]
        if p[0] < W and c[2] > 0.62 * c[0] and p[1] < float(deco.kerb_y(M, p[0]) or -8.9) + 0.2:
            st[2][n] = (*(np.array(c[:3]) * paint / was), c[3])
    # its pale slabs: a run along the kerb, some odd ones (a slab's triangles share their first corner)
    ratio = L(M.WALK_PALE) / L(M.WALK)
    red = L(M.WALK)
    i = n0
    while i < len(st[0]):
        j = i + 3
        while j < len(st[0]) and np.allclose(st[0][j], st[0][i], atol=1e-4):
            j += 3
        v = np.array(st[0][i:j])
        q = (v.min(0) + v.max(0)) / 2
        c = np.array(st[2][i][:3])
        if abs(c[1] / c[0] - red[1] / red[0]) < 0.06:
            k = math.sin(round(q[0] / SLAB * 2) * 12.9 + round(q[1] / SLAB * 2) * 78.2) * 43758.5
            k -= math.floor(k)
            if q[0] > 12.0 and q[1] < -4.0:                                     # (cut cells round the corner stay red)
                pass
            elif (q[1] < -5.4 and k < 0.42) or (q[0] > 17.6 and q[1] > 5 and k < 0.6) or k < 0.10:
                for n in range(i, j):
                    st[2][n] = (*(np.array(st[2][n][:3]) * ratio), st[2][n][3])
        i = j
    for a, b in ((0.25, 7.78), (7.86, 15.45)):
        awning(FR, a, b, 3.27, 0.66, 1.75, M.AWNING, valance=0.12, frame=(214, 212, 206), retract=True)
    xs = (-1.45, 2.72, 6.92, 11.12, 15.30)
    for (a, b), mx in zip(zip(xs[:-1], xs[1:]), (0.75, 5.00, 9.40, 13.60)):
        parasol(a + 0.03, b - 0.03, -4.75, -1.62, mast=(mx, -1.45))
    for x, y in ((1.80, -3.95), (5.74, -3.92), (8.03, -3.95)):
        seats(x, y, False, 2, 0.05)
    for x, y, n, a in ((-0.72, -4.05, 2, 0.1), (3.30, -2.75, 4, 0.8), (6.60, -2.75, 2, 0.0), (11.95, -3.75, 2, 0.1), (12.2, -2.4, 2, 0.0), (0.4, -2.55, 2, 0.0), (9.0, -2.5, 2, 1.5)):
        seats(x, y, True, n, a)
    for x, y in ((9.75, -3.95), (-2.35, -4.55), (14.45, -3.0), (-5.75, -4.45), (-13.55, -4.15), (-3.2, -1.6), (-1.9, -1.6)):
        box_plant(x, y)
    board(10.84, -3.65)
    board(-5.0, -4.25)
    for x, z in ((0.75, 2.12), (4.35, 2.10), (9.95, 2.12), (13.2, 2.10)):
        wicker(x, -1.05, z, 0.27)
    for (c, r) in M.FRONT_ARCHES:                                               # leaves along the terrace rail
        garland([(c - r, -0.12, 1.14), (c + r, -0.12, 1.14)], 80, 0.19, 0.13)
        garland([(c - r, -0.16, 0.86), (c + r, -0.16, 0.98)], 60, 0.19, 0.13)
    # the beds at the corner and in 10th Street, the bin
    bed(9.7, -8.75, 12.5, -6.35)
    bed(16.75, -1.0, 18.9, 5.6)
    coconut(17.35, 0.45, 6.9, (0.35, -0.25), 2.6, 17)
    coconut(17.40, 4.45, 8.3, (0.30, 0.15), 2.7, 17)
    green = (30, 84, 58)
    lathe("Enamel", (17.9, -1.9), [(0.27, 0.03), (0.27, 0.10), (0.255, 0.12), (0.28, 0.98), (0.31, 1.00), (0.31, 1.05), (0.24, 1.05), (0.22, 0.95), (0.0, 0.93)], green, 0.45, 24)
    for t in np.linspace(0, 2 * PI, 25)[:-1]:
        tube("Enamel", [(17.9 + 0.272 * math.cos(t), -1.9 + 0.272 * math.sin(t), 0.12), (17.9 + 0.296 * math.cos(t), -1.9 + 0.296 * math.sin(t), 0.97)], 0.012, (24, 70, 48), 0.45, 4)


def pergola(x0, y0, x1, y1, z=2.75):
    """Red-brown timber posts and beams with slats."""
    wood = (142, 70, 46)
    for x in (x0, x1):
        for y in np.linspace(y0, y1, 4):
            beam((x, y, 0.05), (x, y, z), 0.15, 0.15, tone(wood, 0.06), alpha=0.6)
            for s in (-1, 1):
                if y0 <= y + s * 0.6 <= y1:
                    beam((x, y, z - 0.62), (x, y + s * 0.6, z - 0.03), 0.07, 0.08, wood, alpha=0.6)
        beam((x, y0 - 0.3, z + 0.08), (x, y1 + 0.3, z + 0.08), 0.08, 0.18, wood, alpha=0.6)
    for y in np.arange(y0, y1 + 0.1, 0.62):
        beam((x0 - 0.35, y, z + 0.23), (x1 + 0.35, y, z + 0.23), 0.05, 0.12, tone(wood, 0.08), alpha=0.6)


def sail(a, b, c, colour=(212, 184, 140)):
    """A three-cornered shade sail, sagging."""
    a, b, c = (np.array(p, float) for p in (a, b, c))
    n = 6
    P = lambda i, j: a + (b - a) * i / n + (c - a) * j / n - Z * 0.55 * 27 * (i / n) * (j / n) * max(0, 1 - i / n - j / n) / 2  # noqa: E731
    for i in range(n):
        for j in range(n - i):
            for t in ([P(i, j), P(i + 1, j), P(i, j + 1)], [P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)] if i + j < n - 1 else None):
                if t:
                    G.poly("Fabric", t, colour, 0.5, want=Z)
                    G.poly("Fabric", [v - Z * 0.006 for v in t], L(colour) * 0.92, 0.5, want=-Z)


def court():
    """The Edison's L-shaped patio beside it: cafe rows, a red pergola, thatched parasols, palms; the pool and a deck behind."""
    x0, y1 = M.LOT[0], M.LOT[3]
    pale = ((206, 190, 164), (196, 180, 154), (214, 198, 172))
    pool = (-12.4, 21.4, -0.5, 23.9)
    kp = lambda x, y: not (pool[0] - 0.05 < x < pool[2] + 0.05 and pool[1] - 0.05 < y < pool[3] + 0.05) and not (x > 0 and y < SY) and x < SX - 0.02  # noqa: E731
    tiles(x0, 0.0, 0.0, 21.4, 0.05, (0.74, 0.74), pale, keep=kp)
    tiles(0.0, SY, SX, 21.4, 0.05, (0.72, 0.72), pale, keep=kp)
    tiles(-0.5, 21.4, SX, 24.6, 0.05, (0.67, 0.64), pale)
    tiles(x0, 21.4, -12.4, 24.6, 0.05, (0.80, 0.64), pale)
    tiles(-12.4, 23.9, -0.5, 24.6, 0.05, (0.74, 0.7), pale)
    wood = [(150, 98, 66), (140, 90, 60), (160, 108, 74)]
    for y in np.arange(24.6, 31.8, 0.145):                                       # the timber deck
        for a, b in ((x0, -7.0), (-7.0, SX)):
            c = tone(RNG.choice(wood), 0.05)
            G.poly("Enamel", [(a, y + 0.006, 0.12), (b, y + 0.006, 0.12), (b, y + 0.139, 0.12), (a, y + 0.139, 0.12)], c, 0.7, want=Z)
    G.poly("Enamel", [(x0, 24.6, 0.105), (SX, 24.6, 0.105), (SX, 31.8, 0.105), (x0, 31.8, 0.105)], (60, 44, 34), 0.8, want=Z)
    panel((x0, 24.6), (SX, 24.6), 0.0, 0.12, (120, 80, 56))
    # the pool
    a, b, c, d = pool
    G.poly("Tile", [(a, b, -0.05), (c, b, -0.05), (c, d, -0.05), (a, d, -0.05)], (92, 196, 206), 0.06, want=Z)
    for p, q in (((c, b), (a, b)), ((a, d), (c, d)), ((a, b), (a, d)), ((c, d), (c, b))):
        panel(p, q, -0.05, 0.05, (120, 190, 200), "Tile", 0.1)
        n = V3(q[1] - p[1], p[0] - q[0])
        n /= np.linalg.norm(n)
        e = -n * 0.28
        G.poly("Stone", [(*p, 0.075), (*q, 0.075), (*(V3(*q) + e)[:2], 0.075), (*(V3(*p) + e)[:2], 0.075)], (226, 222, 212), 0.2, want=Z)
        G.poly("Stone", [(*p, 0.03), (*q, 0.03), (*q, 0.075), (*p, 0.075)], (214, 210, 200), 0.2, want=n)
    for s in (0.0, 0.42):
        tube("Enamel", [(-1.4 - s, 23.4, -0.05), (-1.4 - s, 23.5, 0.75), (-1.4 - s, 23.95, 0.9), (-1.4 - s, 24.25, 0.07)], 0.02, (200, 204, 206), 0.15, 6)
    # the front rows, as from the street
    pergola(-14.45, 2.2, -11.2, 9.6)
    parasol(-14.65, -9.10, -3.35, -0.10, 2.52, 3.10, mast=(-10.4, -0.35))
    parasol(-9.0, -3.60, -3.35, -0.10, 2.52, 3.10, mast=(-5.2, -0.35))
    for x, y, n in ((-12.45, -3.95, 2), (-10.05, -4.05, 2), (-7.55, -3.95, 2), (-12.4, -2.4, 2), (-9.9, -2.3, 2), (-7.3, -2.3, 2), (-5.2, -2.3, 2)):
        seats(x, y, True, n, 0.05)
    fringed(-4.45, -3.75)
    fringed(-1.75, -3.10, 1.40)
    for x, y, r in ((-8.6, 3.0, 1.45), (-5.6, 4.6, 1.5), (-9.0, 7.0, 1.5), (-5.4, 8.8, 1.45)):
        thatch(x, y, r)
        round_table(x + 0.55, y - 0.2, 0.05)
        for t in (0.4, 2.6, 4.6):
            bistro(x + 0.55 + 0.75 * math.cos(t), y - 0.2 + 0.75 * math.sin(t), t + PI, 0.05)
    for x, y in ((-12.8, 3.6), (-12.8, 6.0), (-12.8, 8.4)):
        seats(x, y, True, 2, 0.1, 0.05)
    sail((-10.6, 1.0, 3.6), (-3.2, 2.4, 4.3), (-6.8, 8.2, 3.5))
    sail((-3.0, 4.4, 4.2), (-10.0, 9.8, 3.6), (-3.2, 11.4, 3.7), (220, 194, 152))
    for x, y in ((-10.6, 1.0), (-3.2, 2.4), (-6.8, 8.2), (-3.0, 4.4), (-10.0, 9.8), (-3.2, 11.4)):
        z = {(-10.6, 1.0): 3.6, (-3.2, 2.4): 4.3, (-6.8, 8.2): 3.5, (-3.0, 4.4): 4.2, (-10.0, 9.8): 3.6, (-3.2, 11.4): 3.7}[(x, y)]
        cyl("Enamel", x, y, 0.05, 0.05, z + 0.1, (74, 74, 76), 0.4, sides=8)
    fan(-10.9, 0.5, 1.62, 0.05, 0.42, 0.1)
    fan(-7.6, 0.6, 1.62, 0.05, 0.42, -0.2)
    fan(-6.0, 0.8, 1.60, 0.05, 0.38, 0.3)
    # a flat white canopy behind them, on posts
    q = [(-7.4, 12.0), (0.6, 12.0), (0.6, 19.2), (-7.4, 19.2)]
    top = V3(-3.4, 15.6, 3.75)
    for k in range(4):
        p, r = V3(*q[k], 2.75), V3(*q[(k + 1) % 4], 2.75)
        for i in range(4):
            s0, s1 = i / 4, (i + 1) / 4
            v = [p + (top - p) * s0, r + (top - r) * s0, r + (top - r) * s1, p + (top - p) * s1]
            v = v if i < 3 else v[:3]
            G.poly("Fabric", v, tone((240, 238, 230), 0.015), 0.5, want=Z)
            G.poly("Fabric", [w - Z * 0.006 for w in v], (226, 224, 214), 0.5, want=-Z)
        cyl("Enamel", p[0], p[1], 0.05, 0.05, 2.8, (232, 232, 228), 0.4, sides=8)
        for s in (1, -1):
            o = V3((p + r)[0] / 2 + 3.4, (p + r)[1] / 2 - 15.6)
            G.poly("Fabric", [p, r, r - Z * 0.25, p - Z * 0.25], (240, 238, 230), 0.5, want=o * s)
    for x in (-6.0, -3.4, -0.9):
        for y in (13.4, 15.8, 18.0):
            seats(x, y, True, 2, 0.0, 0.05)
    # planting: palms by the front corner, the copper tree, shrubs along both walls
    coconut(-1.72, -0.58, 10.4, (-0.57, -0.63), 3.1, 23)                              # crossed from two panoramas (A and S)
    coconut(-4.95, -0.35, 9.65, (-1.65, -1.05), 3.2, 23)
    copper = [(168, 104, 62), (142, 88, 56), (120, 96, 52), (186, 126, 76)]
    tree(-4.62, -1.35, 4.5, 1.55, 0.05, 3, 0.07, 0.24, greens=copper, kind="broad", size=0.24, cover=0.62, rough=0.5)
    tree(-1.05, -1.42, 3.75, 1.35, 0.05, 3, 0.06, 0.24, greens=copper[1:3] + [(104, 112, 54), (92, 104, 48)], kind="broad", size=0.24, cover=0.62, rough=0.5)
    for x, y, r, h in ((-0.7, 1.4, 0.55, 0.7), (-0.6, 5.9, 0.6, 0.9), (-0.7, 7.4, 0.55, 0.8), (-2.6, 0.2, 0.55, 0.6), (-13.95, 0.8, 0.5, 0.8), (-13.95, 11.2, 0.6, 1.0), (-13.9, 13.4, 0.65, 1.2), (-13.6, 16.6, 0.8, 1.2),
                       (-13.8, 19.4, 0.7, 1.1), (-8.6, 20.2, 0.8, 0.8), (-6.2, 20.3, 0.7, 0.7), (-1.4, 20.4, 0.7, 0.9)):
        bush((x, y, 0.05 + h * 0.62), (r, r, h), [(58, 92, 40), (76, 116, 50), (98, 138, 62), (46, 78, 36)], 0.26, "broad", 1.35, -0.6)
    for x, y in ((-13.5, 14.8), (-11.8, 18.2), (0.9, 10.4), (1.2, 20.4), (-10.2, 11.6)):
        broadleaf(x, y, 0.05, 2.1, 9, (70, 116, 52))
    # the deck: loungers, two umbrellas; the plant yard's screen
    for x in (-12.6, -10.4, -6.2, -4.0, -0.2):
        lounger(x, 27.6)
    for x in (-11.5, -5.1):
        umbrella(x, 28.6, 0.12, 1.5, 2.55, (240, 236, 226), square=True, base="square")
    wall_ = Facet((x0, 31.8), (SX, 31.8))
    fw(wall_, 0, wall_.L, 0.0, 2.4, (), WALL, step=(1.2, 1.0))
    G.poly("Stucco", [(x0, 31.8, 2.4), (SX, 31.8, 2.4), (SX, 32.0, 2.4), (x0, 32.0, 2.4)], COPE, 0.2, want=Z)
    panel((SX, 32.0), (x0, 32.0), 0.0, 2.4, dirty(WALL, 0.2))
    G.poly("Stone", [(x0, 31.8, 0.05), (SX, 31.8, 0.05), (SX, y1, 0.05), (x0, y1, 0.05)], (176, 172, 164), 0.3, want=Z)
    for x in (-13.0, -10.2, -7.4):
        rooftop(x, 33.4, 0.05, 1.9, 1.2, 1.3)
    rooftop(-4.0, 33.2, 0.05, 2.4, 2.0, 1.9)
    e = Facet((SX, y1 - 0.1), (x0, y1 - 0.1))                                    # its wall to the alley, louvred screens above
    fw(e, 0, e.L, 0.0, 2.6, [(9.0, 10.4, 0.0, 2.1)], WALL, step=(1.2, 1.0))
    e.box("Enamel", 9.0, 10.4, 0.0, 2.1, -0.10, -0.05, (70, 78, 80), 0.5, "o")
    rev(e, 9.0, 10.4, 0.0, 2.1, 0.0, -0.2, WALL, bottom=False)
    for x, t in ((SX, 1), (x0, -1)):
        G.poly("Stucco", [(x, y1 - 0.3, 0), (x, y1 - 0.1, 0), (x, y1 - 0.1, 2.6), (x, y1 - 0.3, 2.6)], WALL, want=(t, 0, 0))
    e.box("Stucco", 0, e.L, 2.6, 2.68, -0.20, 0.03, COPE, 0.2, "oiTBr")
    fw(Facet((x0, y1 - 0.3), (SX, y1 - 0.3)), 0, e.L, 0.0, 2.6, [(e.L - 10.4, e.L - 9.0, 0.0, 2.1)], WALL, step=(1.6, 1.3))
    e.box("Enamel", 9.0, 10.4, 0.0, 2.1, -0.10, -0.05, (70, 78, 80), 0.5, "i")
    for k in range(4):
        u0 = 0.1 + 1.95 * k
        for q in (u0, u0 + 1.87):
            e.box("Enamel", q, q + 0.06, 2.68, 5.1, -0.14, -0.06, (222, 222, 218), 0.5, "oilrT")
        for z in np.arange(2.74, 5.0, 0.13):
            e.poly("Enamel", [(u0 + 0.06, z, -0.06), (u0 + 1.87, z, -0.06), (u0 + 1.87, z + 0.10, -0.12), (u0 + 0.06, z + 0.10, -0.12)], (226, 226, 222), 0.5)
            e.poly("Enamel", [(u0 + 0.06, z, -0.0605), (u0 + 1.87, z, -0.0605), (u0 + 1.87, z + 0.10, -0.1205), (u0 + 0.06, z + 0.10, -0.1205)], (206, 206, 202), 0.5, want=(0, 0, -1))


def lounger(x, y):
    f = (232, 230, 222)
    rbox("Enamel", (x - 0.33, y - 0.95, 0.34), (x + 0.33, y + 0.35, 0.39), (150, 100, 66), 0.6, 0.008, True)
    rbox("Fabric", (x - 0.31, y - 0.93, 0.39), (x + 0.31, y + 0.35, 0.47), f, 0.5, 0.02)
    p = [V3(x - 0.31, y + 0.35, 0.40), V3(x + 0.31, y + 0.35, 0.40), V3(x + 0.31, y + 0.92, 0.80), V3(x - 0.31, y + 0.92, 0.80)]
    n = V3(0, -0.40, 0.57)
    n /= np.linalg.norm(n)
    G.poly("Fabric", [v + n * 0.07 for v in p], f, 0.5, want=n)
    G.poly("Fabric", p, f, 0.5, want=-n)
    for a, b in zip(p, p[1:] + p[:1]):
        G.poly("Fabric", [a, b, b + n * 0.07, a + n * 0.07], f, 0.5, want=(a + b) / 2 - (p[0] + p[2]) / 2)
    for s in (-0.28, 0.28):
        for t in (-0.85, 0.25):
            beam((x + s, y + t, 0.12), (x + s, y + t, 0.34), 0.05, 0.05, (150, 100, 66), alpha=0.6)


COUNT = {}


def _counted():
    """EDISON_COUNT=1: triangles by helper, for the budget."""
    for name in ("coconut", "bush", "hedge", "tree", "broadleaf", "garland", "bistro", "laid", "fan", "win", "lunette", "tall_window", "sign", "vertical", "thatch", "fringed", "parasol",
                 "wicker", "box_plant", "rooftop", "twist", "capital", "tiles", "walk_round", "scored", "lattice", "balustrade", "umbrella", "pergola", "board", "pot", "diagonal", "fw", "circles", "drape", "square_table", "round_table"):
        f = globals()[name]

        def g(*a, f=f, name=name, **k):
            n = sum(G.count().values())
            out = f(*a, **k)
            c = COUNT.setdefault(name, [0, 0])
            c[0] += 1
            c[1] += sum(G.count().values()) - n
            return out
        globals()[name] = g


def model():
    if os.environ.get("EDISON_COUNT"):
        _counted()
    _own_letters()
    was = 0
    for part in (front, ring_mouldings, side, recesses, pavilion, loggia, blade, west, south, roofs, inside, street, court):
        part()
        now = sum(G.count().values())
        print("PART %-15s %7d" % (part.__name__, now - was))
        was = now
    if COUNT:
        print("COUNT", sorted(((v[1], v[0], k) for k, v in COUNT.items()), reverse=True))
    n = G.count()
    print("TRIANGLES", sum(n.values()), n, "LIGHTS", len(M.lights()))


m_ = {k: v for k, v in M.CAMERAS.items()}
VIEWS = standard_views(W, 17.0, D)
VIEWS.update(
    day=dict(eye=(27.6, -17.5, 2.6), at=(9.6, 4.0, 8.2), fov=56),
    front=dict(eye=(W / 2 - 1.5, -34.0, 6.0), at=(W / 2 - 1.5, 0, 8.6), fov=34),
    street=dict(eye=(-12.5, -7.6, 1.7), at=(8.0, 0.4, 5.0), fov=66),
    close=dict(eye=(4.2, -8.6, 1.65), at=(8.6, 1.0, 3.7), fov=62),
    side=dict(eye=(33.0, 13.0, 2.2), at=(W, 20.0, 8.6), fov=62),
    upper=dict(eye=(10.0, -12.5, 10.5), at=(9.6, 0, 12.4), fov=46),
    pav=dict(eye=(26.0, 24.0, 3.0), at=(W, 29.5, 9.8), fov=56),
    sign=dict(eye=(20.4, -5.2, 9.4), at=(15.2, -0.5, 10.2), fov=42),
    left=dict(eye=(-26.0, -15.0, 9.0), at=(2.0, 12.0, 6.0), fov=52),
    right=dict(eye=(44.0, 16.0, 8.0), at=(W, 18.0, 8.4), fov=52),
    back=dict(eye=(1.0, 43.2, 17.5), at=(3.4, 36.0, 7.0), fov=96),
    above=dict(eye=(26.0, -18.0, 44.0), at=(2.0, 16.0, 4.0), fov=48),
    court=dict(eye=(-9.0, -8.5, 1.8), at=(-5.0, 6.0, 2.2), fov=66),
    zlat=dict(eye=(W + 2.6, 6.3, 2.2), at=(W, 5.0, 2.4), fov=60),
    zglobe=dict(eye=(W + 1.2, 28.4, 1.7), at=(14.4, 29.6, 3.0), fov=70),
    zroof=dict(eye=(0.5, 41.5, 19.5), at=(9.0, 34.0, 15.6), fov=60),
    zin=dict(eye=(7.8, -0.9, 1.9), at=(9.0, 6.0, 2.2), fov=80),
    zin2=dict(eye=(1.9, -0.7, 1.9), at=(4.5, 6.0, 2.2), fov=80),
    zpipe=dict(eye=(12.5, 41.0, 13.0), at=(11.0, D, 15.0), fov=50),
    zsa=dict(eye=(-5.0, -5.0, 1.8), at=(0.0, 3.0, 2.2), fov=50),
    zl2=dict(eye=(W + 0.3, 5.4, 2.1), at=(W - 0.3, 5.0, 2.2), fov=30),
    zcourt=dict(eye=(-9.8, -0.6, 1.8), at=(-5.4, 9.0, 2.6), fov=66),
    zpool=dict(eye=(-13.5, 19.0, 5.5), at=(-4.0, 27.0, 1.0), fov=66),
    zlog=dict(eye=(W + 5.0, 27.6, 1.7), at=(W - 1.0, 29.8, 2.9), fov=60),
    zcap=dict(eye=(W + 2.0, 28.6, 12.2), at=(W, 29.4, 12.8), fov=50),
    zcap2=dict(eye=(7.2, -1.6, 13.4), at=(7.9, 0, 13.9), fov=60),
    match=m_["C3"], mA=m_["A"], mL=m_["L"], mC=m_["C"], mS=m_["S2"], mD=m_["D2"], mE=m_["E"], mN=m_["N0b"], mW=m_["Wv"], mB=m_["B2"])

if __name__ == "__main__":
    run(model, VIEWS, clear=(380875536,))
