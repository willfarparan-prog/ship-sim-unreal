"""Models One Thousand Museum (one_thousand_museum.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with their
colours, soft shadow baked in (the game has no bounced light to make it).

  blender -b --factory-startup -P Tools/landmarks/one_thousand_museum_blender.py [-- --render day face street base]

Writes models/one_thousand_museum_geo.npz and, with --render, pictures of exactly that
data to Saved/Landmarks/one_thousand_museum/ (and the .blend there, to look round it).

The mesh is built directly as numpy triangles in the model frame (x north along the east
face, y west, z up); each face of the tower is drawn in its own (u, e, z) frame (u along
the face, e out from the centre) and turned into place by Frame.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import one_thousand_museum as OT  # noqa: E402
from kit import lin  # noqa: E402
from waldorf import FRIT, RAIL, lit, room  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "one_thousand_museum")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = np.random.default_rng(2019)

W, D, CX, CY = OT.W, OT.D, OT.CX, OT.CY
ROOF, TOP, LOBBY, FLOOR_H, FLOORS = OT.ROOF, OT.TOP, OT.LOBBY, OT.FLOOR_H, OT.FLOORS

# --- Colours (sRGB) -----------------------------------------------------------------------
GFRC = (236, 238, 236)          # the exoskeleton: white, smooth, a little weathered
GFRC_SHADE = (222, 226, 226)
GLASS = (26, 46, 74)            # dark blue curtain wall
LOBBY_GLASS = (22, 30, 40)
MULLION = (46, 54, 64)
SLAB = (214, 216, 214)
RAILC = (120, 150, 165)
SLOT = (30, 34, 38)             # the garage's openings behind its screen
ROOFING = (150, 152, 150)
POOL = (40, 150, 172)
PAVE = (206, 206, 202)

# --- The exoskeleton (estimates from the photographs; see one_thousand_museum.py) ---------
G_E = 16.2                      # the glass plane: out from the centre
RIB_E = 17.4                    # the ribs' axis
POST_U, POST_E = 17.0, 17.0     # the corner columns' axis
POST_R = 1.5
ZX = 104.0                      # where the two ribs of a face cross (48% of the height)
ZM = 155.0                      # where they have swung out to the corner columns (72%)
FOOT = 8.5                      # the inner ribs' feet, from the face's middle
LEG2 = 14.2                     # the second legs' feet
MERGE2 = 36.0                   # where a second leg joins its inner rib
PW = 2.5                        # rib width along the face
EXP = 1.7                       # the ribs' curve: they kiss at the cross, nearly upright
BAL_FROM = 34.0                 # the balconies start over the arches
BAL_DEEP = 2.6


# --- Triangles by material --------------------------------------------------------------
class Soup:
    def __init__(self):
        self.d = {}

    def tri(self, a, b, c, kind, colour, alpha, n=None):
        a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
        flat = np.cross(b - a, c - a)
        ln = np.linalg.norm(flat)
        if ln < 1e-10:
            return
        flat = flat / ln
        e = self.d.setdefault(kind, ([], [], []))
        if n is None:
            na = nb = nc = flat
        else:
            na, nb, nc = (np.asarray(v, float) for v in n)
            if (na + nb + nc) @ flat < 0:        # wind with the normals
                b, c, nb, nc = c, b, nc, nb
        col = list(lin(colour)) + [alpha]
        e[0].extend([a, b, c])
        e[1].extend([na, nb, nc])
        e[2].extend([col, col, col])

    def quad(self, a, b, c, d, kind, colour, alpha=1.0, n=None):
        if n is None:
            self.tri(a, b, c, kind, colour, alpha)
            self.tri(a, c, d, kind, colour, alpha)
        else:
            self.tri(a, b, c, kind, colour, alpha, (n[0], n[1], n[2]))
            self.tri(a, c, d, kind, colour, alpha, (n[0], n[2], n[3]))

    def box(self, lo, hi, kind, colour, alpha=1.0, skip=()):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        q = {
            "-y": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
            "+y": ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
            "-x": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            "+x": ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
            "+z": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
            "-z": ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)),
        }
        for k, v in q.items():
            if k not in skip:
                self.quad(*v, kind, colour, alpha)


S = Soup()


class Frame:
    """A face of the tower: u along it, e out from the centre, z up. k = 0 is the east face
    (out along -y); the rest turn a quarter at a time (north, west, south)."""

    OUT = [(0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)]

    def __init__(self, k):
        self.E = np.array(self.OUT[k])
        self.U = np.array([self.E[1], -self.E[0]])

    def p(self, u, e, z):
        return np.array([CX + self.U[0] * u + self.E[0] * e, CY + self.U[1] * u + self.E[1] * e, z])

    def v(self, du, de, dz):
        return np.array([self.U[0] * du + self.E[0] * de, self.U[1] * du + self.E[1] * de, dz])


FRAMES = [Frame(k) for k in range(4)]


# --- Sweeps: a rounded section along a path ----------------------------------------------
def sweep(F, path, ha, hb, kind="Enamel", colour=GFRC, alpha=0.5, around=14, power=0.62, closed_ends=True):
    """path: [(u, e, z)] in a face's frame; ha, hb: half the section's width along the face
    and out from it (a number or a list per point). Smooth normals."""
    path = np.asarray(path, float)
    n = len(path)
    ha = np.broadcast_to(np.asarray(ha, float), (n,))
    hb = np.broadcast_to(np.asarray(hb, float), (n,))
    G = np.zeros((n, around, 3))
    for i in range(n):
        t = path[min(i + 1, n - 1)] - path[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        a = np.array([1.0, 0, 0]) - t * t[0]
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        if b[1] < 0:
            b = -b
        for j in range(around):
            ph = 2 * math.pi * j / around
            c, s = math.cos(ph), math.sin(ph)
            c, s = math.copysign(abs(c) ** power, c), math.copysign(abs(s) ** power, s)
            G[i, j] = path[i] + a * ha[i] * c + b * hb[i] * s
    W3 = np.zeros_like(G)
    for i in range(n):
        for j in range(around):
            di = G[min(i + 1, n - 1), j] - G[max(i - 1, 0), j]
            dj = G[i, (j + 1) % around] - G[i, (j - 1) % around]
            nn = np.cross(dj, di)
            ln = np.linalg.norm(nn)
            nn = nn / ln if ln > 1e-12 else np.array([0, 0, 1.0])
            centre = path[i]
            if nn @ (G[i, j] - centre) < 0:
                nn = -nn
            W3[i, j] = nn
    for i in range(n - 1):
        for j in range(around):
            j2 = (j + 1) % around
            idx = [(i, j), (i, j2), (i + 1, j2), (i + 1, j)]
            P = [F.p(*G[a, b]) for a, b in idx]
            N = [F.v(*W3[a, b]) for a, b in idx]
            S.quad(*P, kind, colour, alpha, n=N)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def rib_u(z, foot=FOOT):
    """The position, from the face's middle, of the rib that has its foot on the negative
    side, as it climbs: in towards the cross (slowly, then fast), through it, and out to the
    far corner column (fast, then slowly): an hourglass whose ribs meet at an angle."""
    if z <= ZX:
        t = z / ZX
        return -foot * max(0.0, 1 - t * t) ** 0.8
    s = min(1.0, (z - ZX) / (ZM - ZX))
    return (POST_U - 1.7) * max(0.0, 1 - (1 - s) ** 2) ** 0.8


def zs(z0, z1, step=2.4):
    n = max(2, int(math.ceil((z1 - z0) / step)) + 1)
    return np.linspace(z0, z1, n)


def exoskeleton(F, k):
    # the two inner ribs: they cross at ZX
    for sgn in (-1, 1):
        z = zs(0.0, ZM + 3.0)
        path = []
        for zz in z:
            u = rib_u(min(zz, ZM)) * -sgn if sgn else 0
            path.append((u, RIB_E, zz))
        thick_a = np.interp(z, [0, 18, 40, ZX, ZM], [2.9, 2.2, 1.5, PW / 2, PW / 2])
        sweep(F, path, thick_a, np.interp(z, [0, 40, ZX], [1.8, 1.15, 1.0]))
        # a second leg beside each foot, joining the rib over the arch
        zl = zs(0.0, MERGE2 + 8)
        pl = []
        for zz in zl:
            s = smooth(zz / MERGE2)
            target = rib_u(min(zz, ZM)) * -sgn
            foot = LEG2 * sgn
            pl.append((foot * (1 - s) + target * s, RIB_E + 0.2 * (1 - s), zz))
        sweep(F, pl, np.interp(zl, [0, 22, MERGE2 + 8], [1.8, 1.1, 0.9]), np.interp(zl, [0, MERGE2 + 8], [1.4, 0.9]))
    # the corner column (once a corner: this face's +u end)
    zc = zs(0.0, TOP + 0.3)
    path = [(POST_U, POST_E, z) for z in zc]
    ha = np.interp(zc, [0, 20, 40, TOP], [3.0, 2.0, POST_R, POST_R - 0.15])
    sweep(F, path, ha, ha, around=18)


def crown(F):
    """The face's top: a beam in a saddle between the corner columns (the corners
    higher), under a glass parapet."""
    us = np.linspace(-POST_U, POST_U, 26)
    top = ROOF + 0.35 + 4.0 * (us / POST_U) ** 2 + (TOP - ROOF - 4.35) * 0
    path = [(u, RIB_E - 0.3, z) for u, z in zip(us, top)]
    sweep(F, path, 0.5, 0.55, power=0.9)
    # a glass screen over the roof edge
    for a, b in zip(us[:-1], us[1:]):
        za = ROOF + 0.35 + 4.0 * (a / POST_U) ** 2
        zb = ROOF + 0.35 + 4.0 * (b / POST_U) ** 2
        P = [F.p(a, G_E + 0.4, ROOF), F.p(b, G_E + 0.4, ROOF), F.p(b, G_E + 0.4, zb), F.p(a, G_E + 0.4, za)]
        S.quad(*P, "Curtain", RAILC, RAIL)


# --- The glass wall, floor by floor ----------------------------------------------------------
PANE = 1.52


def curtain(F, k):
    n_p = int(round(2 * 15.5 / PANE))
    w = 2 * 15.5 / n_p
    nrm = F.v(0, 1, 0)
    side = F.v(1, 0, 0)
    for f in range(FLOORS + 2):
        z0 = 0.0 if f == 0 else LOBBY + (f - 1) * FLOOR_H
        z1 = LOBBY if f == 0 else min(LOBBY + f * FLOOR_H, ROOF)
        if z1 <= z0 + 0.1:
            continue
        r = None
        for i in range(n_p):
            u0, u1 = -15.5 + i * w, -15.5 + (i + 1) * w
            if f == 0:
                col, rr = LOBBY_GLASS, FRIT
            else:
                if i % 3 == 0:
                    r = room(RNG, lit_more=f > 40, on=0.42)
                col, rr = tuple(min(255, c * (1 + RNG.normal(0, 0.05))) for c in GLASS), r
            tilt = nrm + side * RNG.normal(0, 0.012) + np.array([0, 0, RNG.normal(0, 0.012)])
            tilt /= np.linalg.norm(tilt)
            S.quad(F.p(u0, G_E, z0), F.p(u1, G_E, z0), F.p(u1, G_E, z1), F.p(u0, G_E, z1),
                   "Curtain", col, rr, n=(tilt, tilt, tilt, tilt))
        # the floor's edge line
        if f > 0:
            band(F, -15.5, 15.5, G_E, z0 - 0.07, z0 + 0.07, 0.16, SLAB)
    # the corner: the glass turns to meet the next face's
    for z0, z1 in ((0.0, LOBBY), (LOBBY, ROOF)):
        a, b = F.p(15.5, G_E, z0), F.p(15.5, G_E, z1)
        nf = FRAMES[(FRAMES.index(F) + 1) % 4]
        c, d = nf.p(-15.5, G_E, z1), nf.p(-15.5, G_E, z0)
        S.quad(a, d, c, b, "Curtain", GLASS, 0.9)
    # mullions
    for i in range(n_p + 1):
        u = -15.5 + i * w
        for z0, z1 in ((0, LOBBY), (LOBBY, ROOF)):
            box_in(F, u - 0.03, u + 0.03, G_E, G_E + 0.1, z0, z1, MULLION)


def band(F, u0, u1, e, z0, z1, deep, colour, kind="Enamel", alpha=0.5):
    """A thin box on a face: u0..u1, out from e to e + deep, z0..z1."""
    box_in(F, u0, u1, e, e + deep, z0, z1, colour, kind, alpha)


def box_in(F, u0, u1, e0, e1, z0, z1, colour, kind="Enamel", alpha=0.5, skip=("in",)):
    P = lambda u, e, z: F.p(u, e, z)
    quads = {
        "out": ((u0, e1, z0), (u1, e1, z0), (u1, e1, z1), (u0, e1, z1)),
        "start": ((u0, e0, z0), (u0, e1, z0), (u0, e1, z1), (u0, e0, z1)),
        "end": ((u1, e1, z0), (u1, e0, z0), (u1, e0, z1), (u1, e1, z1)),
        "top": ((u0, e1, z1), (u1, e1, z1), (u1, e0, z1), (u0, e0, z1)),
        "bottom": ((u0, e0, z0), (u1, e0, z0), (u1, e1, z0), (u0, e1, z0)),
        "in": ((u1, e0, z0), (u0, e0, z0), (u0, e0, z1), (u1, e0, z1)),
    }
    for name, q in quads.items():
        if name not in skip:
            S.quad(*(P(*c) for c in q), kind, colour, alpha)


# --- Balconies: half-ellipse slabs in the side bays, one a floor ---------------------------
def balconies(F, k):
    for f in range(FLOORS):
        z = LOBBY + f * FLOOR_H
        if z < BAL_FROM or z > ZM + 4:
            continue
        r = rib_u(min(z, ZM))
        for sgn in (-1, 1):
            # the bay between the rib that is on this side and the corner column
            if sgn < 0:
                u0, u1 = -(POST_U - POST_R - 0.2), -(abs(r) + PW / 2 + 0.25)
                if r < 0:      # before the cross the rib is on its own side...
                    pass
            else:
                u0, u1 = abs(r) + PW / 2 + 0.25, POST_U - POST_R - 0.2
            # (the two ribs are mirror images: the one nearer this side is at |r|)
            if u1 - u0 < 1.7:
                continue
            slab(F, u0, u1, z)


def slab(F, u0, u1, z):
    hw = (u1 - u0) / 2
    uc = (u0 + u1) / 2
    deep = min(BAL_DEEP, hw * 0.85)
    n = 12
    us = np.linspace(u0, u1, n + 1)
    es = [G_E + 0.05 + deep * max(0.0, 1 - ((u - uc) / hw) ** 2) ** 0.55 for u in us]
    t = 0.22
    for i in range(n):
        a, b = (us[i], es[i]), (us[i + 1], es[i + 1])
        c0, c1 = (us[i], G_E + 0.05), (us[i + 1], G_E + 0.05)
        S.quad(F.p(c0[0], c0[1], z), F.p(c1[0], c1[1], z), F.p(b[0], b[1], z), F.p(a[0], a[1], z),
               "Enamel", SLAB, 0.55)                                        # top (clockwise from above: out is up)
        S.quad(F.p(a[0], a[1], z - t), F.p(b[0], b[1], z - t), F.p(c1[0], c1[1], z - t), F.p(c0[0], c0[1], z - t),
               "Enamel", SLAB, 0.55)                                        # soffit
        S.quad(F.p(a[0], a[1], z - t), F.p(a[0], a[1], z), F.p(b[0], b[1], z), F.p(b[0], b[1], z - t),
               "Enamel", SLAB, 0.55)                                        # the curved edge
        S.quad(F.p(b[0], b[1], z), F.p(a[0], a[1], z), F.p(a[0], a[1], z + 1.05), F.p(b[0], b[1], z + 1.05),
               "Curtain", RAILC, RAIL)                                      # glass rail
        S.quad(F.p(a[0], a[1], z), F.p(b[0], b[1], z), F.p(b[0], b[1], z + 1.05), F.p(a[0], a[1], z + 1.05),
               "Curtain", RAILC, RAIL)


def centre_bands(F):
    """Above the cross the middle of the face has curved slab edges at every floor."""
    for f in range(FLOORS):
        z = LOBBY + f * FLOOR_H
        if z < ZX or z > ROOF - 2:
            continue
        r = rib_u(min(z, ZM))
        half = min(r, POST_U - POST_R - 0.3) - PW / 2 - 0.2
        if half < 2.0:
            continue
        us = np.linspace(-half, half, 11)
        for a, b in zip(us[:-1], us[1:]):
            ea = G_E + 0.05 + 0.5 * (1 - (a / half) ** 2)
            eb = G_E + 0.05 + 0.5 * (1 - (b / half) ** 2)
            S.quad(F.p(a, G_E + 0.05, z - 0.16), F.p(b, G_E + 0.05, z - 0.16), F.p(b, eb, z - 0.16), F.p(a, ea, z - 0.16),
                   "Enamel", SLAB, 0.55)
            S.quad(F.p(a, ea, z - 0.16), F.p(b, eb, z - 0.16), F.p(b, eb, z), F.p(a, ea, z), "Enamel", SLAB, 0.55)
            S.quad(F.p(a, G_E + 0.05, z), F.p(b, G_E + 0.05, z), F.p(b, eb, z), F.p(a, ea, z), "Enamel", SLAB, 0.55)


def arch_fins(F, k):
    """In the arches between a face's second legs and its corner columns: curved vertical blades."""
    for sgn in (-1, 1):
        u0, u1 = sgn * (LEG2 + 1.5), sgn * (POST_U - 2.4)
        if u0 > u1:
            u0, u1 = u1, u0
        n = 7
        for i in range(n):
            u = u0 + (u1 - u0) * (i + 0.5) / n
            z = zs(1.0, 26.0, 2.0)
            path = [(u, G_E + 0.5 + 0.55 * math.sin(math.pi * min(1, zz / 26.0)), zz) for zz in z]
            sweep(F, path, 0.09, 0.9, around=6, power=1.0, alpha=0.5)


# --- Roof, base and podium --------------------------------------------------------------------
def roof():
    # the deck: a rounded square
    n = 40
    ring = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        ring.append((CX + 17.4 * math.copysign(abs(c) ** 0.36, c), CY + 17.4 * math.copysign(abs(s) ** 0.36, s)))
    for z0, z1 in ((ROOF - 0.5, ROOF),):
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            S.quad((a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), "Enamel", GFRC, 0.5)
            S.tri((CX, CY, z1), (b[0], b[1], z1), (a[0], a[1], z1), "Enamel", ROOFING, 0.8)
    # the helipad: 17 m (OSM), a dark disc with a white ring and H
    r0 = 8.5
    for i in range(48):
        a0, a1 = 2 * math.pi * i / 48, 2 * math.pi * (i + 1) / 48
        pts = lambda r, a, z: (CX + r * math.cos(a), CY + r * math.sin(a), z)
        S.tri(pts(0, 0, ROOF + 0.12), pts(r0, a1, ROOF + 0.12), pts(r0, a0, ROOF + 0.12), "Enamel", (70, 74, 76), 0.8)
        S.quad(pts(r0 - 0.7, a0, ROOF + 0.14), pts(r0 - 0.7, a1, ROOF + 0.14), pts(r0 - 0.3, a1, ROOF + 0.14),
               pts(r0 - 0.3, a0, ROOF + 0.14), "Enamel", (236, 236, 230), 0.8)
        S.quad(pts(r0, a0, ROOF), pts(r0, a1, ROOF), pts(r0, a1, ROOF + 0.12), pts(r0, a0, ROOF + 0.12), "Enamel",
               (150, 152, 150), 0.8)
    for dx0, dx1, dy0, dy1 in ((-0.35, 0.35, -2.2, 2.2), (-2.2, 2.2, -0.35, 0.35)):
        S.box((CX + dx0, CY + dy0, ROOF + 0.14), (CX + dx1, CY + dy1, ROOF + 0.17), "Enamel", (240, 240, 235), 0.8)


def chaikin(poly, rounds=3):
    p = [np.array(v, float) for v in poly]
    for _ in range(rounds):
        q = []
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            q += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        p = q
    return p


def podium():
    ring = chaikin(OT.PODIUM, 3)
    n = len(ring)
    H = OT.PODIUM_H
    floor_h = 3.3
    # the walls: a white screen with the garage's long openings behind it, a band at each floor
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        length = np.linalg.norm(b - a)
        if length < 1e-6:
            continue
        d = (b - a) / length
        out = np.array([d[1], -d[0]])           # the ring runs anticlockwise seen from above (x north, y west)
        if np.dot(out, (a + b) / 2 - np.array([CX + 10, CY + 20])) < 0:
            out = -out
        nrm = (out[0], out[1], 0.0)
        for f in range(int(H / floor_h)):
            z0, z1 = f * floor_h, (f + 1) * floor_h
            if f == 0:
                S.quad((a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), "Enamel", GFRC, 0.5, n=[nrm] * 4)
                continue
            m0, m1 = z0 + 0.45, z1 - 0.65
            for (za, zb, kind, col, al) in ((z0, m0, "Enamel", GFRC, 0.5), (m0, m1, "Curtain", SLOT, FRIT),
                                            (m1, z1, "Enamel", GFRC, 0.5)):
                S.quad((a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb), kind, col, al, n=[nrm] * 4)
    # a screen of vertical louvres over the openings (every 1.6 m along the walls)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        length = np.linalg.norm(b - a)
        if length < 1.0:
            continue
        d = (b - a) / length
        out = np.array([d[1], -d[0]])
        if np.dot(out, (a + b) / 2 - np.array([CX + 10, CY + 20])) < 0:
            out = -out
        for s in np.arange(0.4, length, 1.6):
            p0 = a + d * s
            S.box((p0[0] - 0.05 - abs(out[0]) * 0.0, p0[1] - 0.05, floor_h), (p0[0] + 0.05, p0[1] + 0.05, H - 0.7),
                  "Enamel", GFRC, 0.5) if False else None
    # roof deck, parapet and the pool
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        S.quad((a[0], a[1], H), (b[0], b[1], H), (b[0], b[1], H + 1.0), (a[0], a[1], H + 1.0), "Enamel", GFRC, 0.5)
    poly = [(float(p[0]), float(p[1])) for p in ring]
    fan_roof(poly, H + 0.02, ROOFING)
    pool = [(CX + 3.0 + 7.0 * math.cos(t), CY + 36.0 + 9.5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    fan_roof(pool, H + 0.05, POOL, kind="Glass", alpha=0.3)


def fan_roof(poly, z, colour, kind="Enamel", alpha=0.8):
    """A flat top over a simple polygon (ear clipping through Blender's tessellator)."""
    from mathutils import geometry
    loops = [[Vector((p[0], p[1], 0)) for p in poly]]
    for t in geometry.tessellate_polygon(loops):
        a, b, c = (poly[i] for i in t)
        S.tri((a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z), kind, colour, alpha, n=((0, 0, 1),) * 3)


def paving():
    quad = [(-16.0, -14.0), (70.0, -14.0), (70.0, 70.0), (-16.0, 70.0)]
    holes = ring_hole = None
    # the plaza east and south of the tower, out to the sidewalks
    z = -0.02
    for (x0, y0, x1, y1) in ((-16.0, -14.0, 70.0, -1.8), (-16.0, -1.8, -1.0, 70.0)):
        S.quad((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), "Ground", PAVE, 0.25, n=[(0, 0, 1)] * 4)
    # the tower's own floor inside the legs (dark stone)
    S.quad((0, 0, z + 0.01), (W, 0, z + 0.01), (W, D, z + 0.01), (0, D, z + 0.01), "Ground", (84, 86, 88), 0.45,
           n=[(0, 0, 1)] * 4)


def model():
    for k, F in enumerate(FRAMES):
        exoskeleton(F, k)
        curtain(F, k)
        balconies(F, k)
        centre_bands(F)
        arch_fins(F, k)
        crown(F)
    roof()
    podium()
    paving()


# --- Bake: soft shadow (the game has no bounced light) ---------------------------------------
def hemisphere(count):
    out = []
    for i in range(count):
        r = math.sqrt((i + 0.5) / count)
        a = i * 2.39996
        out.append((r * math.cos(a), r * math.sin(a), math.sqrt(1 - r * r)))
    return out


RAYS = hemisphere(24)
REACH = 2.6


def openness(P, N, bvh):
    keys = np.round(np.concatenate([P, N], 1), 2)
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    value = np.ones(len(unique))
    for n, row in enumerate(unique):
        p, normal = Vector(row[:3]), Vector(row[3:]).normalized()
        if normal.length < 0.5:
            continue
        t = normal.orthogonal().normalized()
        b = normal.cross(t)
        origin = p + normal * 0.02
        hit = 0.0
        for x, y, z in RAYS:
            direction = t * x + b * y + normal * z
            where = bvh.ray_cast(origin, direction, REACH)
            if where[0] is not None:
                hit += 1 - (where[3] / REACH) ** 2
        value[n] = 1 - hit / len(RAYS)
    return value[index.reshape(-1)]


def bake():
    out = {}
    verts, faces = [], []
    for kind in ("Enamel",):
        P = np.array(S.d[kind][0])
        s = len(verts)
        verts += [tuple(v) for v in P]
        faces += [(s + i, s + i + 1, s + i + 2) for i in range(0, len(P), 3)]
    bvh = BVHTree.FromPolygons(verts, faces)
    print("BAKE", len(faces), "occluding triangles")
    for kind, (P, N, C) in S.d.items():
        P, N, C = np.array(P), np.array(N), np.array(C)
        if kind == "Enamel":
            o = openness(P, N, bvh)
            C[:, :3] *= (1 - 0.5 * (1 - o))[:, None]
        out[kind] = (P, N, C, np.zeros((len(P), 2)))
        print("KIND", kind, len(P) // 3)
    return out


# --- Pictures -----------------------------------------------------------------------------------
class Nodes:
    def __init__(self, kind):
        self.m = bpy.data.materials.new(kind)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.bsdf = self.nt.nodes["Principled BSDF"]

    def new(self, type, **values):
        n = self.nt.nodes.new(type)
        for k, v in values.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, *inputs):
        n = self.new("ShaderNodeMath", operation=op)
        for i, v in enumerate(inputs):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    g.link(colour, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    if kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Ground":
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Curtain":
        # as M_LandmarkCurtainGlass: sky-reflecting; alpha picks the room (dark mostly), lit panes glow at night
        b.inputs["Roughness"].default_value = 0.035
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["IOR"].default_value = 1.6
        if night:
            frac = g.math("FRACT", g.math("ADD", g.math("MULTIPLY", alpha, 7.31), 0.17))
            on = g.math("MULTIPLY", g.math("GREATER_THAN", frac, 0.45), g.math("GREATER_THAN", alpha, 0.04))
            on = g.math("MULTIPLY", on, g.math("LESS_THAN", alpha, 0.79))
            rgb = g.new("ShaderNodeRGB")
            rgb.outputs[0].default_value = (1.0, 0.62, 0.32, 1)
            g.link(rgb.outputs[0], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.2), b.inputs["Emission Strength"])
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.05
    return g.m


def box_object(name, lo, hi, colour):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*lin(colour), 1)
    bs.inputs["Roughness"].default_value = 0.12
    o.data.materials.append(m)
    return o


def to_frame(xg, zg):
    """Game metres (x east, z south) to the model frame."""
    return -2443.5 - zg, -7254.5 - xg


def neighbours():
    """The towers either side, for the pictures only (OSM boxes and heights)."""
    for name, (xa, xb), (za, zb), h, col in (
            ("900 Biscayne Bay", (-7305.0, -7250.0), (-2416.7, -2330.6), 200.0, (70, 110, 120)),
            ("Ten Museum Park", (-7307.2, -7257.8), (-2528.3, -2497.2), 178.3, (170, 180, 186)),
            ("Marina Blue", (-7310.0, -7262.0), (-2340.0, -2300.0), 187.0, (60, 100, 150))):
        x0, y0 = to_frame(xa, za)
        x1, y1 = to_frame(xb, zb)
        box_object(name, (min(x0, x1), min(y0, y1), 0), (max(x0, x1), max(y0, y1), h), col)


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        for p in me.polygons:
            p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(v) for v in N])
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    neighbours()
    # the ground and the streets: Biscayne Boulevard east, NE 10th Street south
    for name, (x0, y0, x1, y1, z), c in (("ground", (-500, -500, 500, 500, -0.05), 0.16),
                                         ("biscayne", (-500, -78, 500, -52, -0.03), 0.04),
                                         ("tenth", (-24.5, -500, -13.0, 500, -0.03), 0.04)):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        o.data.materials.append(m)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.016, 0.045, 1) if night else (0.24, 0.44, 0.82, 1)
    bg.inputs["Strength"].default_value = 1.0 if night else 0.9
    if not night:
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.6, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # a December morning: the sun in the south-east (x is north, -y east)
        o.rotation_euler = Vector((0.5, 0.7, -0.5)).to_track_quat("-Z", "Y").to_euler()
    else:
        for L in OT.lights():
            colour = L["colour"]
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.22, lin(colour)
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 3000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def render(name, samples):
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


# Views in the frame: x north, y west (east is -y), z up
VIEWS = {
    "face": ((CX, -470.0, 108.0), (CX, 0.0, 108.0), 27, (900, 1400)),
    "bay": ((-190.0, -480.0, 12.0), (CX, CY, 104.0), 29, (900, 1400)),
    "park": ((-60.0, -150.0, 6.0), (CX, CY, 70.0), 52, (1000, 1400)),
    "street": ((-30.0, -34.0, 1.7), (CX, CY, 42.0), 72, (1100, 1400)),
    "base": ((-34.0, -46.0, 1.7), (CX, CY - 4, 24.0), 58, (1500, 1000)),
    "crown": ((90.0, -150.0, 150.0), (CX, CY, 195.0), 30, (1200, 1100)),
    "aerial": ((CX, CY - 1, 640.0), (CX, CY, 0.0), 12, (1100, 1100)),
}


def main():
    model()
    data = bake()
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(OT.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 64
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else name
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "one_thousand_museum.blend"))


main()
