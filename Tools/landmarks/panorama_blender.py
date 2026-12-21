"""Models Panorama Tower (panorama.py has its dimensions and sources) in Blender
and writes what the game takes: triangles by landmark material with their
colours.

  blender -b --factory-startup -P Tools/landmarks/panorama_blender.py [-- --render day night street ...]

Writes models/panorama_geo.npz and, with --render, pictures of exactly that data
to Saved/Landmarks/panorama/ (and panorama.blend there, to look round it).

The geometry is made in plain numpy (run it with `python3 panorama_blender.py
--geometry` to check the numbers without Blender); Blender only draws it.
The tower is built face by face from the OSM outline: each wall has a layout of
curtain-wall ends (G), cream balcony bays (B) and taupe piers (P), floor by
floor, with the belt of louvres, the blind plant storeys and the cap above.
"""
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import panorama as PT  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "panorama")

RNG = random.Random(1101)
Z = np.array([0.0, 0.0, 1.0])
FL = PT.FL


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

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, zofs=0.0, vscale=1.0):
        """A quad (4 points, in order round) facing `want`. Curtain's v runs up 3.2 m a storey
        from zofs (the floor it is on)."""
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
            uv = [(float(q @ t), (q[2] - zofs) * vscale) for q in p]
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
    """A Curtain alpha (>= 0.1) whose room is lit (want) or dark in the game's rule."""
    r = 0.79
    for _ in range(64):
        r = 0.10 + 0.89 * RNG.random()
        if lit(r) == want:
            return r
    return r


# --- Walls: u along (to the viewer's right), d in from the face (negative: out), z up -----------------
class Wall:
    def __init__(self, origin, n):
        self.o = np.array([origin[0], origin[1], 0.0])
        self.n = np.array([n[0], n[1], 0.0])
        self.t = np.array([-n[1], n[0], 0.0])

    def p(self, u, d, z):
        return self.o + self.t * u - self.n * d + Z * z

    def face(self, kind, which, u0, u1, d0, d1, z0, z1, colour, alpha, shade=1.0):
        if which == "F":
            pts, want = [self.p(u0, d0, z0), self.p(u1, d0, z0), self.p(u1, d0, z1), self.p(u0, d0, z1)], self.n
        elif which == "B":
            pts, want = [self.p(u0, d1, z0), self.p(u1, d1, z0), self.p(u1, d1, z1), self.p(u0, d1, z1)], -self.n
        elif which == "L":
            pts, want = [self.p(u0, d0, z0), self.p(u0, d1, z0), self.p(u0, d1, z1), self.p(u0, d0, z1)], -self.t
        elif which == "R":
            pts, want = [self.p(u1, d0, z0), self.p(u1, d1, z0), self.p(u1, d1, z1), self.p(u1, d0, z1)], self.t
        elif which == "D":
            pts, want = [self.p(u0, d0, z0), self.p(u1, d0, z0), self.p(u1, d1, z0), self.p(u0, d1, z0)], -Z
        else:
            pts, want = [self.p(u0, d0, z1), self.p(u1, d0, z1), self.p(u1, d1, z1), self.p(u0, d1, z1)], Z
        G.quad(kind, pts, want, colour, alpha, shade)

    def box(self, kind, u0, u1, d0, d1, z0, z1, colour, alpha, faces="F", shade=1.0, inner=0.7):
        for w in faces:
            self.face(kind, w, u0, u1, d0, d1, z0, z1, colour, alpha, shade if w in "FU" else shade * inner)

    def glass(self, u0, u1, d, z0, z1, colour, r, zofs):
        pts = [self.p(u0, d, z0), self.p(u1, d, z0), self.p(u1, d, z1), self.p(u0, d, z1)]
        G.quad("Curtain", pts, self.n, colour, r, 1.0, zofs, 3.2 / FL)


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


# --- Outlines: offsets, bands, fills ---------------------------------------------------------------------
def normals(poly, closed=True):
    """Outward unit normals of each edge of a counter-clockwise outline (x, y)."""
    P = np.asarray(poly, float)
    n = len(P)
    out = []
    for i in range(n if closed else n - 1):
        t = P[(i + 1) % n] - P[i]
        t /= np.linalg.norm(t)
        out.append(np.array([t[1], -t[0]]))
    return out


def offset(poly, d, closed=True):
    """The outline moved out by d (negative: in), mitred at the corners."""
    P = np.asarray(poly, float)
    n = len(P)
    E = normals(P, closed)
    out = []
    for i in range(n):
        if closed:
            a, b = E[i - 1], E[i]
        else:
            a = E[max(i - 1, 0)]
            b = E[min(i, n - 2)]
        m = a + b
        m /= (1.0 + float(a @ b))
        out.append(P[i] + m * d)
    return np.array(out)


def band(kind, poly, d_out, d_in, z0, z1, colour, alpha, closed=True, faces="FUDI", shade=1.0, jit=0.0):
    """A ring (or an open run) round an outline: outer face at d_out, inner at d_in, from z0 to z1."""
    O = offset(poly, d_out, closed)
    I = offset(poly, d_in, closed)
    n = len(O)
    N = normals(poly, closed)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        nn = np.array([N[i][0], N[i][1], 0.0])
        c = jitter(colour, jit) if jit else colour
        if "F" in faces:
            G.quad(kind, [(*O[i], z0), (*O[j], z0), (*O[j], z1), (*O[i], z1)], nn, c, alpha, shade)
        if "U" in faces:
            G.quad(kind, [(*O[i], z1), (*O[j], z1), (*I[j], z1), (*I[i], z1)], Z, c, alpha, shade)
        if "D" in faces:
            G.quad(kind, [(*O[i], z0), (*O[j], z0), (*I[j], z0), (*I[i], z0)], -Z, c, alpha, shade * 0.75)
        if "I" in faces:
            G.quad(kind, [(*I[i], z0), (*I[j], z0), (*I[j], z1), (*I[i], z1)], -nn, c, alpha, shade * 0.8)


def area(poly):
    P = np.asarray(poly, float)
    return 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))


def triangulate(poly):
    """Ear clipping of a simple counter-clockwise outline: [(i, j, k)]."""
    P = np.asarray(poly, float)
    idx = list(range(len(P)))
    out = []

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-9 and cross(b, c, p) >= -1e-9 and cross(c, a, p) >= -1e-9

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(P[a], P[b], P[c]) <= 1e-9:
                continue
            if any(inside(P[o], P[a], P[b], P[c]) for o in idx if o not in (a, b, c)):
                continue
            out.append((a, b, c))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def fill(kind, poly, z, colour, alpha, shade=1.0, up=True):
    P = np.asarray(poly, float)
    for a, b, c in triangulate(P):
        G.tri(kind, [(*P[a], z), (*P[b], z), (*P[c], z)], Z if up else -Z, colour, alpha, shade)


# --- The tower ------------------------------------------------------------------------------------------------
# Layout along each wall, from its start (the walls run counter-clockwise from the east face's south end):
#   G curtain wall, B balcony bay, P pier. Widths are fitted to the wall's length.
def layouts():
    L = [float(np.linalg.norm(np.array(PT.TOWER[(i + 1) % 8]) - np.array(PT.TOWER[i]))) for i in range(8)]
    return L, {
        0: [("G", 7.0), ("P", 1.0), ("B", 14.2), ("P", 1.2), ("B", 15.0), ("P", 1.0), ("B", 5.0), ("G", None)],   # east, to the bay
        1: [("G", None)],
        2: [("G", 5.6), ("P", 1.0), ("B", None), ("P", 1.0), ("G", 5.6)],                                      # north
        3: [("G", None)],
        4: [("G", 9.0), ("P", 1.0), ("B", 14.6), ("P", 1.2), ("B", 15.6), ("P", 1.0), ("B", 5.2), ("G", None)],  # west
        5: [("G", None)],
        6: [("G", 5.6), ("P", 1.0), ("B", None), ("P", 1.0), ("G", 5.6)],                                      # south
        7: [("G", None)],
    }


def fitted(tokens, L):
    """Fill in the one token without a width."""
    fixed = sum(w for _, w in tokens if w is not None)
    out = []
    for k, w in tokens:
        out.append((k, (L - fixed) if w is None else w))
    return out


def floors():
    """(storey base z, 'lower' | 'upper') of each residential storey above the podium."""
    out = [(PT.PED + k * FL, "lower") for k in range(26)]
    top = PT.BELT_AT + PT.BELT_H
    out += [(top + k * FL, "upper") for k in range(34)]
    return out


def curtain_run(Wl, u0, u1, zb, zt, tag, mod=1.5, lit_p=0.42):
    """A run of blue curtain wall for one storey: spandrel, vision glass in modules, mullions."""
    d = 0.15
    n = max(1, round((u1 - u0) / mod))
    w = (u1 - u0) / n
    sp = 0.95
    G.quad("Curtain", [Wl.p(u0, d, zb), Wl.p(u1, d, zb), Wl.p(u1, d, zb + sp), Wl.p(u0, d, zb + sp)], Wl.n,
           PT.SPANDREL, 0.02, 1.0, zb, 3.2 / FL)
    for k in range(n):
        a, b = u0 + k * w, u0 + (k + 1) * w
        r = room(RNG.random() < lit_p)
        Wl.glass(a, b, d, zb + sp, zt - 0.08, jitter(PT.GLASS, 0.05), r, zb)
        if k:
            Wl.box("Enamel", a - 0.025, a + 0.025, -0.07, d, zb, zt, PT.MULLION, 0.3, faces="FLR")
    Wl.box("Enamel", u0, u1, -0.07, d, zb + sp - 0.025, zb + sp + 0.025, PT.MULLION, 0.3, faces="FUD")
    Wl.box("Enamel", u0, u1, -0.10, d, zb - 0.07, zb + 0.04, PT.MULLION, 0.3, faces="FUD")


def balcony_bay(Wl, u0, u1, zb, zt, lit_p=0.42):
    """One storey of a cream balcony bay: slab edge, glass rail, the door wall behind."""
    BAL = 1.65
    d = 0.30
    slab_t = 0.34
    # the slab (its top is this storey's floor)
    Wl.box("Stucco", u0, u1, -BAL, 0.0, zb - slab_t, zb, jitter(PT.SLAB, 0.025), 0.22, faces="FUDLR", inner=0.8)
    # rail: glass with a thin cap
    Wl.glass(u0, u1, -BAL + 0.06, zb, zb + 1.08, PT.RAIL, 0.02, zb)
    Wl.box("Enamel", u0, u1, -BAL + 0.02, -BAL + 0.10, zb + 1.08, zb + 1.14, (206, 210, 214), 0.4, faces="FU")
    # the ends' returns, in glass
    for u in (u0, u1):
        pts = [Wl.p(u, -BAL + 0.06, zb), Wl.p(u, 0.0, zb), Wl.p(u, 0.0, zb + 1.08), Wl.p(u, -BAL + 0.06, zb + 1.08)]
        G.quad("Curtain", pts, Wl.t * (1 if u == u1 else -1), PT.RAIL, 0.02, 1.0, zb, 3.2 / FL)
    # the door wall, sliding units about 1.8 m
    n = max(1, round((u1 - u0) / 1.8))
    w = (u1 - u0) / n
    for k in range(n):
        a, b = u0 + k * w, u0 + (k + 1) * w
        r = room(RNG.random() < lit_p)
        Wl.glass(a, b, d, zb + 0.05, zt - slab_t, PT.DOOR, r, zb)
        if k:
            Wl.box("Enamel", a - 0.03, a + 0.03, d - 0.08, d, zb, zt - slab_t, (170, 174, 178), 0.4, faces="F")
    # the soffit of the slab above, the wall behind the glass
    G.quad("Stucco", [Wl.p(u0, d, zt - slab_t), Wl.p(u1, d, zt - slab_t), Wl.p(u1, -BAL, zt - slab_t), Wl.p(u0, -BAL, zt - slab_t)],
           -Z, (190, 182, 170), 0.25, 0.7)


def tower():
    L, lay = layouts()
    zs = floors()
    belt0, belt1 = PT.BELT_AT, PT.BELT_AT + PT.BELT_H
    crown0 = PT.CROWN_AT
    roof = PT.ROOF
    deck = roof - 1.4
    for i in range(8):
        p0 = np.array(PT.TOWER[i])
        n = normals(PT.TOWER)[i]
        Wl = Wall(p0, n)
        toks = fitted(lay[i], L[i])
        u = 0.0
        # runs of the wall, with the storeys through them
        for kind, w in toks:
            u0, u1 = u, u + w
            u = u1
            if kind == "P":
                for z0, z1 in ((PT.PED, belt0), (belt1, crown0)):
                    Wl.box("Stucco", u0, u1, -0.55, 0.3, z0, z1, jitter(PT.PIER, 0.02), 0.28, faces="FLR", inner=0.75)
                Wl.box("Stucco", u0, u1, -0.30, 0.3, crown0, deck, jitter(PT.PLANT, 0.02), 0.3, faces="FLR", inner=0.75)
                continue
            # a wide balcony bay is cut by slim piers every 7 m or so
            subs = [(u0, u1)]
            if kind == "B" and (u1 - u0) > 9.0:
                k = int(round((u1 - u0) / 7.2))
                pw = 0.7
                w = ((u1 - u0) - (k - 1) * pw) / k
                subs = [(u0 + j * (w + pw), u0 + j * (w + pw) + w) for j in range(k)]
                for j in range(1, k):
                    a = u0 + j * (w + pw) - pw
                    for z0, z1 in ((PT.PED, belt0), (belt1, crown0)):
                        Wl.box("Stucco", a, a + pw, -0.45, 0.3, z0, z1, jitter(PT.PIER, 0.02), 0.28, faces="FLR", inner=0.75)
            for zb, _ in zs:
                zt = zb + FL
                for a, b in subs:
                    if kind == "G":
                        curtain_run(Wl, a, b, zb, zt, i)
                    else:
                        balcony_bay(Wl, a, b, zb, zt)
            # the blind plant storeys under the cap: glass tabs at the ends (G), solid between (B)
            zc = crown0
            if kind == "G":
                for k in range(3):
                    zb = zc + k * (deck - zc) / 3
                    curtain_run(Wl, u0, u1, zb, zb + (deck - zc) / 3, i, lit_p=0.15)
                zt2 = deck - 2 * (deck - zc) / 3
                Wl.box("Neon", u0, u1, -0.16, -0.10, zt2, deck, PT.BLUE_LED, 0.5, faces="F")
            else:
                Wl.box("Stucco", u0, u1, -0.30, 0.3, zc, deck, jitter(PT.PLANT, 0.02), 0.3, faces="FLR", inner=0.75)
                for k in range(1, 3):
                    zr = zc + k * (deck - zc) / 3
                    Wl.box("Enamel", u0, u1, -0.32, -0.28, zr - 0.04, zr + 0.04, (120, 118, 112), 0.8, faces="F")
        # the belt: louvres between ledges, all round
        Wl.box("Stucco", 0.0, L[i], -0.15, 0.3, belt0, belt1, jitter(PT.LOUVRE, 0.02), 0.3, faces="F")
        for z in np.arange(belt0 + 0.15, belt1 - 0.1, 0.34):
            Wl.box("Enamel", 0.0, L[i], -0.30, -0.12, z, z + 0.14, PT.LOUVRE, 0.5, faces="FUD", inner=0.6)
    # ledges of the belt, the plant storeys' base and the cap, mitred round the outline
    band("Stucco", PT.TOWER, 0.55, -0.2, belt0 - 0.30, belt0, PT.LEDGE, 0.25, faces="FUD")
    band("Stucco", PT.TOWER, 0.55, -0.2, belt1, belt1 + 0.30, PT.LEDGE, 0.25, faces="FUD")
    band("Stucco", PT.TOWER, 0.60, 0.0, crown0 - 0.35, crown0, PT.LEDGE, 0.25, faces="FUD")
    # the cap: a pale slab edge with a parapet, lit blue underneath
    band("Stucco", PT.TOWER, 0.95, -0.55, roof - 1.45, roof, PT.LEDGE, 0.25, faces="FUDI")
    band("Neon", PT.TOWER, 0.88, 0.40, roof - 1.62, roof - 1.45, PT.BLUE_LED, 0.5, faces="D")
    fill("Stucco", offset(PT.TOWER, -0.55), deck, PT.PLANT, 0.3)
    fill("Stucco", PT.TOWER, PT.PED, (150, 150, 146), 0.3, up=False)
    roof_gear(deck)
    # blue LED on the glass tabs' tops and the cap's corners
    for i in range(8):
        pass


def roof_gear(deck):
    """Elevator overruns, the plant's louvred screen, the cell mast."""
    col = PT.PLANT
    top = PT.ROOF
    for (x0, x1, y0, y1, h) in ((6.0, 20.0, 8.0, 24.0, 4.6), (30.0, 44.0, 9.0, 23.0, 3.4), (50.0, 60.0, 11.0, 22.0, 2.6)):
        box("Stucco", (x0, y0, deck), (x1, y1, deck + h), jitter(col, 0.03), 0.3, "xXyYZ")
        for z in np.arange(deck + 0.8, deck + h - 0.4, 0.45):
            box("Enamel", (x0 - 0.04, y0 - 0.04, z), (x1 + 0.04, y1 + 0.04, z + 0.14), PT.LOUVRE, 0.5, "xXyY")
    # the cell mast: a lattice of four legs to 265 m
    cx, cy = 8.0, 16.0
    for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
        box("Enamel", (cx + dx - 0.05, cy + dy - 0.05, top), (cx + dx + 0.05, cy + dy + 0.05, PT.MAST - 6.0), (190, 190, 192), 0.4, "xXyY")
    for z in np.arange(top + 1.5, PT.MAST - 6.0, 3.0):
        box("Enamel", (cx - 0.52, cy - 0.52, z), (cx + 0.52, cy + 0.52, z + 0.05), (190, 190, 192), 0.4, "xXyYzZ")
    box("Enamel", (cx - 0.06, cy - 0.06, PT.MAST - 6.0), (cx + 0.06, cy + 0.06, PT.MAST), (190, 190, 192), 0.4, "xXyY")
    box("Neon", (cx - 0.12, cy - 0.12, PT.MAST - 0.3), (cx + 0.12, cy + 0.12, PT.MAST), (255, 40, 30), 1.0, "xXyYZ")


# --- The podium ---------------------------------------------------------------------------------------------
def podium():
    P = np.array(PT.PODIUM)
    n = len(P)
    hotel = set(range(1, 14))                  # edges 1..13: the bay arc
    levels = 17
    pf = PT.PED_FL
    # ground storey, edge by edge
    N = normals(P)
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        Wl = Wall(a, N[i])
        if i in hotel:
            # the glazed lobby: piers and big panes
            k = max(1, round(L / 3.2))
            w = L / k
            for j in range(k):
                u0, u1 = j * w, (j + 1) * w
                Wl.box("Stucco", u0, u0 + 0.35, -0.4, 0.6, 0.0, PT.LOBBY, jitter((214, 210, 202), 0.02), 0.25, faces="FLR")
                r = room(RNG.random() < 0.8)
                Wl.glass(u0 + 0.35, u1, 0.5, 0.45, PT.LOBBY - 0.5, PT.DOOR, r, 0.0)
            Wl.box("Stucco", 0.0, L, -0.4, 0.6, PT.LOBBY - 0.5, PT.LOBBY, jitter((226, 224, 218), 0.02), 0.25, faces="FUD")
            Wl.box("Stucco", 0.0, L, -0.4, 0.6, 0.0, 0.45, (120, 116, 110), 0.25, faces="FU")
        else:
            Wl.box("Stucco", 0.0, L, 0.0, 0.5, 0.0, PT.LOBBY, jitter(PT.GARAGE_BAND, 0.02), 0.3, faces="F")
            k = max(1, round(L / 8.4))
            w = L / k
            for j in range(k):
                u0 = j * w + 1.4
                u1 = (j + 1) * w - 1.4
                if u1 - u0 > 1.0 and RNG.random() < 0.6:
                    Wl.glass(u0, u1, 0.1, 0.4, 4.2, PT.DOOR, room(RNG.random() < 0.5), 0.0)
                    Wl.box("Enamel", u0, u1, -0.1, 0.1, 4.2, 4.4, PT.LOUVRE, 0.5, faces="F")
    # the 17 levels above
    arc = np.array([P[i] for i in range(1, 15)])
    for lv in range(levels):
        zb = PT.LOBBY + lv * pf
        zt = zb + pf
        # hotel: continuous balcony bands round the arc
        BAL = 1.3
        band("Stucco", arc, 0.0, -BAL, zb - 0.36, zb, jitter(PT.HOTEL_SLAB, 0.02), 0.22, closed=False, faces="FUD")
        # glass rail and the glazing behind, in the arc's own offsets
        rail = offset(arc, -0.07, closed=False)
        wall = offset(arc, -BAL, closed=False)
        Nn = normals(arc, closed=False)
        for j in range(len(arc) - 1):
            nn = np.array([Nn[j][0], Nn[j][1], 0.0])
            G.quad("Curtain", [(*rail[j], zb), (*rail[j + 1], zb), (*rail[j + 1], zb + 1.05), (*rail[j], zb + 1.05)], nn,
                   PT.HOTEL_GLASS, 0.02, 1.0, zb, 3.2 / FL)
            seg = np.linalg.norm(wall[j + 1] - wall[j])
            k = max(1, round(seg / 1.9))
            for m in range(k):
                f0, f1 = m / k, (m + 1) / k
                A = wall[j] + (wall[j + 1] - wall[j]) * f0
                B = wall[j] + (wall[j + 1] - wall[j]) * f1
                G.quad("Curtain", [(*A, zb + 0.05), (*B, zb + 0.05), (*B, zt - 0.36), (*A, zt - 0.36)], nn, PT.DOOR,
                       room(RNG.random() < 0.40), 1.0, zb, 3.2 / FL)
        band("Enamel", arc, -0.02, -0.10, zb + 1.05, zb + 1.11, (214, 218, 222), 0.4, closed=False, faces="FU")
    # garage walls: slab bands and louvred screens between columns
    gar = [0] + list(range(14, n))
    for i in gar:
        a, b = P[i], P[(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        if L < 1.0:
            continue
        Wl = Wall(a, N[i])
        k = max(1, round(L / 8.4))
        w = L / k
        for lv in range(levels):
            zb = PT.LOBBY + lv * pf
            zt = zb + pf
            Wl.box("Stucco", 0.0, L, -0.15, 0.4, zb - 0.45, zb + 0.55, jitter(PT.GARAGE_BAND, 0.015), 0.3, faces="FU")
            # the screen: dark slats over lit decks
            r = room(RNG.random() < 0.40)
            Wl.glass(0.0, L, 0.35, zb + 0.55, zt - 0.45, PT.DOOR, r, zb)
            for s in np.arange(zb + 0.62, zt - 0.5, 0.42):
                Wl.box("Enamel", 0.0, L, -0.08, 0.1, s, s + 0.20, PT.GARAGE_SCREEN, 0.5, faces="FUD", inner=0.6)
        for j in range(k + 1):
            u = j * w
            Wl.box("Stucco", max(0.0, u - 0.32), min(L, u + 0.32), -0.3, 0.45, PT.LOBBY - 0.5, PT.PED, jitter(PT.GARAGE_BAND, 0.02), 0.3, faces="FLR")
    # the podium's roof edge and deck
    band("Stucco", P, 0.0, -0.45, PT.PED - 0.5, PT.PED + 1.15, PT.HOTEL_SLAB, 0.22, faces="FUI")
    fill("Stucco", offset(P, -0.45), PT.PED, (190, 188, 182), 0.25)
    band("Neon", arc, -0.05, -0.20, PT.PED - 0.62, PT.PED - 0.5, PT.GREEN_LED, 0.5, closed=False, faces="D")
    # the paving round it
    fill("Ground", offset(P, 1.5), 0.02, PT.PAVING, 0.45)


def model():
    tower()
    podium()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


# --- The game's data ---------------------------------------------------------------------------------------------
def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(PT.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -------------------------------------------------------------------------------------------
def enu(e, n, up=0.0):
    """A compass direction (east, north) as a vector in the frame (x 14.2 degrees east of north, y west)."""
    a = np.array([0.24503963, 0.96951306])      # the frame's +x in (east, north)
    b = np.array([-0.96951306, 0.24503963])     # +y
    v = np.array([e, n])
    return np.array([float(v @ a), float(v @ b), up])


def main():
    model()
    data = G.arrays()
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if "--geometry" in args:
        export(data)
        return
    export(data)
    if "--render" not in args:
        return
    import panorama_pictures
    panorama_pictures.run(data, [a for a in args if a != "--render"], enu)


if __name__ == "__main__":
    main()
