"""Neighbourhood buildings (Tools/landmarks/collins_12th.py): a real footprint
(any polygon) raised to its height, with recessed windows, ledges, balconies,
shopfronts, awnings, a parapet and a roof. Simpler than a landmark: the point is
a built-up street round one.
"""
import math

import numpy as np

from kit import unit
from letters import channel_letter, lay_out

FRAME = (232, 234, 232)
DARK_FRAME = (52, 56, 60)
GLASS = (96, 112, 128)
ROOF = (168, 164, 156)
WARM = (255, 196, 132)


def lit_room(rng, lit, lo=0.0, hi=1.0):
    """A Glass alpha in [lo, hi) whose room is lit at night or not
    (M_LandmarkGlass's rule, setup.py)."""
    while True:
        r = lo + (hi - lo) * float(rng.random())
        if (((r * 7.31 + 0.17) % 1.0) >= 0.45) == lit:
            return r


class Edge:
    """One wall of a footprint: u along it, z up, d out of it."""

    def __init__(self, a, b):
        self.a = np.asarray(a, float)
        d = np.asarray(b, float) - self.a
        self.L = float(np.linalg.norm(d))
        self.t = d / max(self.L, 1e-9)
        self.n = np.array([self.t[1], -self.t[0]])  # out of an anticlockwise ring

    def p(self, u, z, d=0.0):
        q = self.a + self.t * u + self.n * d
        return (float(q[0]), float(q[1]), float(z))


def face(m, e, u0, u1, z0, z1, d, mat, colour, alpha=0.5):
    """A rectangle on the wall, facing out."""
    if u1 - u0 > 1e-3 and z1 - z0 > 1e-3:
        m.quad(e.p(u0, z0, d), e.p(u1, z0, d), e.p(u1, z1, d), e.p(u0, z1, d), mat, colour, alpha)


def obox(m, e, u0, u1, z0, z1, d0, d1, mat, colour, alpha=0.5, back=False):
    """A box on the wall from d0 to d1 out of it (its back left off unless asked)."""
    if u1 - u0 < 1e-3 or z1 - z0 < 1e-3 or d1 - d0 < 1e-3:
        return
    p = e.p
    face(m, e, u0, u1, z0, z1, d1, mat, colour, alpha)
    if back:
        m.quad(p(u1, z0, d0), p(u0, z0, d0), p(u0, z1, d0), p(u1, z1, d0), mat, colour, alpha)
    m.quad(p(u1, z0, d1), p(u1, z0, d0), p(u1, z1, d0), p(u1, z1, d1), mat, colour, alpha)
    m.quad(p(u0, z0, d0), p(u0, z0, d1), p(u0, z1, d1), p(u0, z1, d0), mat, colour, alpha)
    m.quad(p(u0, z1, d1), p(u1, z1, d1), p(u1, z1, d0), p(u0, z1, d0), mat, colour, alpha)
    m.quad(p(u0, z0, d0), p(u1, z0, d0), p(u1, z0, d1), p(u0, z0, d1), mat, colour, alpha)


def holed(m, e, u0, u1, z0, z1, openings, colour, alpha=0.2, mat="Stucco", deep=0.18):
    """A band of wall from z0 to z1 with openings [(ua, ub, za, zb)] side by side
    (the same za, zb for all), and their reveals."""
    if not openings:
        face(m, e, u0, u1, z0, z1, 0.0, mat, colour, alpha)
        return
    za, zb = openings[0][2], openings[0][3]
    face(m, e, u0, u1, z0, za, 0.0, mat, colour, alpha)
    face(m, e, u0, u1, zb, z1, 0.0, mat, colour, alpha)
    at = u0
    for ua, ub, _, _ in openings:
        face(m, e, at, ua, za, zb, 0.0, mat, colour, alpha)
        at = ub
        p = e.p
        m.quad(p(ua, za, 0), p(ub, za, 0), p(ub, za, -deep), p(ua, za, -deep), mat, colour, alpha)
        m.quad(p(ua, zb, -deep), p(ub, zb, -deep), p(ub, zb, 0), p(ua, zb, 0), mat, colour, alpha)
        m.quad(p(ua, za, 0), p(ua, za, -deep), p(ua, zb, -deep), p(ua, zb, 0), mat, colour, alpha)
        m.quad(p(ub, za, -deep), p(ub, za, 0), p(ub, zb, 0), p(ub, zb, -deep), mat, colour, alpha)
    face(m, e, at, u1, za, zb, 0.0, mat, colour, alpha)


def glaze(m, e, ua, ub, za, zb, rng, fine, frame=FRAME, mullions=2, transom=True, deep=0.18, lit=None, glass=GLASS):
    """The window in an opening: its glass set back, a frame and mullions."""
    if lit is None:
        alpha = float(rng.random())
    else:
        alpha = lit_room(rng, lit, 0.42, 0.78)  # curtains
    face(m, e, ua, ub, za, zb, -deep, "Glass", glass, alpha)
    if not fine:
        obox(m, e, (ua + ub) / 2 - 0.035, (ua + ub) / 2 + 0.035, za, zb, -deep, -deep + 0.04, "Paint", frame, 0.4)
        return
    t, d0, d1 = 0.055, -deep, -deep + 0.05
    for u0, u1, z0, z1 in ((ua, ub, za, za + t), (ua, ub, zb - t, zb), (ua, ua + t, za, zb), (ub - t, ub, za, zb)):
        obox(m, e, u0, u1, z0, z1, d0, d1, "Paint", frame, 0.4)
    for i in range(1, mullions):
        u = ua + (ub - ua) * i / mullions
        obox(m, e, u - 0.028, u + 0.028, za, zb, d0, d1 - 0.01, "Paint", frame, 0.4)
    if transom:
        zt = zb - (zb - za) * 0.3
        obox(m, e, ua, ub, zt - 0.022, zt + 0.022, d0, d1 - 0.015, "Paint", frame, 0.4)


def spread(L, width, gap, margin):
    """Openings of `width` (at least) `gap` apart along a wall of length L."""
    room = L - 2 * margin
    n = int((room + gap) / (width + gap))
    if n < 1:
        return []
    pitch = room / n
    return [(margin + pitch * i + (pitch - width) / 2, margin + pitch * i + (pitch + width) / 2) for i in range(n)]


def awning(m, e, u0, u1, z, out, colour, drop=0.55):
    """A sloped canvas awning with its valance."""
    p = e.p
    m.quad(p(u0, z - drop, out), p(u1, z - drop, out), p(u1, z, 0.02), p(u0, z, 0.02), "Fabric", colour, 0.9)
    m.quad(p(u0, z - drop - 0.22, out), p(u1, z - drop - 0.22, out), p(u1, z - drop, out), p(u0, z - drop, out),
           "Fabric", colour, 0.9)
    for u, s in ((u0, -1), (u1, 1)):
        tri = (p(u, z, 0.02), p(u, z - drop, 0.02), p(u, z - drop, out))
        m.tri(*(tri if s > 0 else tri[::-1]), "Fabric", colour, 0.9)


def railing(m, e, u0, u1, z, d, colour=(226, 228, 228), posts=1.2):
    for h, r in ((1.02, 0.035), (0.62, 0.014), (0.28, 0.014)):
        m.tube([e.p(u0, z + h, d), e.p(u1, z + h, d)], r, "Paint", colour, 0.35, sides=4, caps=False)
    n = max(1, int((u1 - u0) / posts))
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        m.tube([e.p(u, z, d), e.p(u, z + 1.02, d)], 0.022, "Paint", colour, 0.35, sides=4, caps=False)


def sign(m, e, text, centre, z, height, face_colour, neon, out=0.06, sw=0.13, wide=0.66, gap=0.16, depth=0.08,
         tube=0.012):
    """Channel letters with neon along a wall, centred at u = centre."""
    glyphs, width = lay_out(text, sw, gap=gap, wide=wide)
    start = centre - width * height / 2
    for x, strokes in glyphs:
        def place(u, v, d, x=x):
            return np.array(e.p(start + (x + u) * height, z + v * height, out + d))
        channel_letter(m, strokes, place, depth, face_colour, neon, sw, tube,
                       mat="Stucco", sides=4, step=0.14)
    return width * height


def lamp(m, e, u, z, d, width, colour, lumens, reach, aim_out=0.25, height=0.12):
    """A strip light on a wall throwing down and a little out (night only)."""
    at = e.p(u, z, d)
    m.light(kind="rect", at=[round(v, 3) for v in at], aim=[round(float(e.n[0]) * aim_out, 3),
            round(float(e.n[1]) * aim_out, 3), -1.0], width=round(width, 2), height=height, colour=list(colour),
            lumens=lumens, reach=reach, barn=0)


def strip(m, e, u0, u1, z, d, colour, r=0.022):
    """A neon or LED line along a wall."""
    m.tube([e.p(u0, z, d), e.p(u1, z, d)], r, "Neon", colour, 0.5, sides=4, caps=False)


def roof(m, ring, z, rng, units=True, colour=ROOF):
    m.prism([tuple(q) for q in ring], z - 0.05, z, "Stucco", colour, 0.75, sides=False, bottom=False)
    if not units:
        return
    lo, hi = np.min(ring, 0), np.max(ring, 0)
    for _ in range(int(min(6, (hi[0] - lo[0]) * (hi[1] - lo[1]) / 90))):
        c = lo + (hi - lo) * (0.2 + 0.6 * rng.random(2))
        if not inside(c, ring):
            continue
        w, d, h = 0.8 + 1.4 * rng.random(), 0.8 + 1.4 * rng.random(), 0.6 + 0.8 * rng.random()
        m.box((c[0] - w / 2, c[1] - d / 2, z), (c[0] + w / 2, c[1] + d / 2, z + h), "Paint", (188, 190, 188), 0.7,
              skip=("-z",))


def inside(point, ring):
    x, y = point
    hit = False
    n = len(ring)
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def area(ring):
    r = np.asarray(ring, float)
    x, y = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def clean(ring, tol=0.25):
    """Anticlockwise, without doubled or all but collinear points."""
    pts = [np.asarray(q, float) for q in ring]
    out = []
    for q in pts:
        if not out or np.linalg.norm(q - out[-1]) > tol:
            out.append(q)
    if len(out) > 1 and np.linalg.norm(out[0] - out[-1]) <= tol:
        out.pop()
    again = True
    while again and len(out) > 3:
        again = False
        for i in range(len(out)):
            a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
            u, v = unit(b - a), unit(c - b)
            if abs(u[0] * v[1] - u[1] * v[0]) < 0.03 and np.dot(u, v) > 0:
                out.pop(i)
                again = True
                break
    if area(out) < 0:
        out.reverse()
    return out


def clip(ring, axis, limit, keep_below):
    """The part of a polygon on one side of the line (x or y) = limit."""
    out = []
    n = len(ring)
    for i in range(n):
        a, b = np.asarray(ring[i], float), np.asarray(ring[(i + 1) % n], float)
        ia = (a[axis] <= limit) == keep_below
        ib = (b[axis] <= limit) == keep_below
        if ia:
            out.append(a)
        if ia != ib and abs(b[axis] - a[axis]) > 1e-9:
            out.append(a + (b - a) * (limit - a[axis]) / (b[axis] - a[axis]))
    return out
