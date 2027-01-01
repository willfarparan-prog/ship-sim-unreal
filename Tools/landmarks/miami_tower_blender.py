"""Models Miami Tower (miami_tower.py has its dimensions and sources) in Blender and writes what
the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/miami_tower_blender.py [-- --render day night street ...]

Writes models/miami_tower_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/miami_tower/ (and miami_tower.blend there, to look round it).

The tower is one outline per level (outline(): the cut corner, two straight faces, the faceted
quarter circle of the outermost tier there, the notches at the tiers' ends), and every white band
and strip of glass is run round it.
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import miami_tower as MT  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "miami_tower")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1987)
PI = math.pi
Z = np.array([0.0, 0.0, 1.0])
DARK = (30, 32, 35)
STEEL = (176, 180, 184)


# --- Triangle store -----------------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self):
        self.d = {}
        self._lin = {}

    def poly(self, kind, pts, colour, alpha=0.3, want=None, normals=None, uv=None, shades=None, both=False):
        """A convex polygon facing `want`; shades: how bright its colour is at each corner."""
        p = [np.asarray(q, float) for q in pts]
        n = np.zeros(3)
        for i in range(1, len(p) - 1):
            n = n + np.cross(p[i] - p[0], p[i + 1] - p[0])
        ln = math.sqrt(n @ n)
        if ln < 1e-9:
            return
        n = n / ln
        idx = list(range(len(p)))
        if want is not None and n @ np.asarray(want, float) < 0:
            idx, n = idx[::-1], -n
        if uv is None:
            if abs(n[2]) > 0.7:
                uv = [(q[0], q[1]) for q in p]
            else:
                t = np.array([-n[1], n[0], 0.0]) / max(math.hypot(n[0], n[1]), 1e-9)
                uv = [(float(q @ t), q[2]) for q in p]
        c = self._lin.get(colour)
        if c is None:
            c = self._lin[colour] = tuple(lin(colour))
        e = self.d.setdefault(kind, ([], [], [], []))
        for i in range(1, len(p) - 1):
            for k in (idx[0], idx[i], idx[i + 1]):
                s = 1.0 if shades is None else shades[k]
                e[0].append(p[k])
                e[1].append(n if normals is None else normals[k])
                e[2].append((c[0] * s, c[1] * s, c[2] * s, alpha))
                e[3].append(uv[k])
        if both:
            self.poly(kind, [q - n * 0.002 for q in p], colour, alpha, want=-n, uv=uv, shades=shades)

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())


G = Geo()


def tone(c, spread=0.02, warm=0.008):
    f = 1.0 + RNG.uniform(-spread, spread)
    w = RNG.uniform(-warm, warm)
    return tuple(int(min(255, max(0, round(v * f * (1 + w * (1 - i)))))) for i, v in enumerate(c))


def v3(p, z):
    return np.array([p[0], p[1], z], float)


def box(kind, lo, hi, colour, alpha=0.3, faces="xXyYzZ", shade=1.0):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ch in faces:
        ax = "xyz".index(ch.lower())
        o = [i for i in (0, 1, 2) if i != ax]
        pts = []
        for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = lo.copy()
            p[ax] = hi[ax] if ch.isupper() else lo[ax]
            p[o[0]] = (hi if i else lo)[o[0]]
            p[o[1]] = (hi if j else lo)[o[1]]
            pts.append(p)
        want = np.zeros(3)
        want[ax] = 1.0 if ch.isupper() else -1.0
        G.poly(kind, pts, colour, alpha, want=want, shades=[shade] * 4)


def prism(kind, ring, z0, z1, colour, alpha=0.3, top=True, bottom=False, inside=False, sides=True):
    """An upright solid (or, inside, a pit) on a plan outline."""
    ring = [np.array(p[:2], float) for p in ring]
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1]))
    if sides:
        for p, q in zip(ring, ring[1:] + ring[:1]):
            e = q - p
            n = np.array([e[1], -e[0], 0.0]) * (1 if a > 0 else -1) * (-1 if inside else 1)
            G.poly(kind, [v3(p, z0), v3(q, z0), v3(q, z1), v3(p, z1)], colour, alpha, want=n)
    if top:
        flat(kind, ring, z0 if inside else z1, colour, alpha)
    if bottom:
        flat(kind, ring, z0, colour, alpha, up=False)


def flat(kind, ring, z, colour, alpha=0.3, up=True, shade=1.0):
    pts = [Vector((p[0], p[1], 0)) for p in ring]
    for t in tessellate_polygon([pts]):
        G.poly(kind, [v3(ring[i], z) for i in t], colour, alpha, want=(0, 0, 1 if up else -1), shades=[shade] * 3)


def tube(kind, path, r, colour, alpha=0.4, sides=6, cap=False):
    path = [np.array(p, float) for p in path]
    m = len(path)
    rad = list(r) if isinstance(r, (list, tuple, np.ndarray)) else [r] * m
    rings, norms, a = [], [], None
    for i, p in enumerate(path):
        t = path[min(i + 1, m - 1)] - path[max(i - 1, 0)]
        t = t / max(np.linalg.norm(t), 1e-9)
        if a is None:
            a = np.cross(t, Z)
            if np.linalg.norm(a) < 1e-3:
                a = np.cross(t, [1.0, 0, 0])
        a = a - t * (a @ t)
        a = a / max(np.linalg.norm(a), 1e-9)
        b = np.cross(t, a)
        ds = [math.cos(2 * PI * k / sides) * a + math.sin(2 * PI * k / sides) * b for k in range(sides)]
        rings.append([p + rad[i] * d for d in ds])
        norms.append(ds)
    for i in range(m - 1):
        for k in range(sides):
            q = (k + 1) % sides
            G.poly(kind, [rings[i][k], rings[i][q], rings[i + 1][q], rings[i + 1][k]], colour, alpha,
                   normals=[norms[i][k], norms[i][q], norms[i + 1][q], norms[i + 1][k]], want=norms[i][k] + norms[i][q])
    if cap:
        G.poly(kind, rings[-1], colour, alpha, want=path[-1] - path[-2])


def cyl(kind, c, r, z0, z1, colour, alpha=0.3, n=32, r1=None, top=True, inside=False):
    r1 = r if r1 is None else r1
    for i in range(n):
        a, b = 2 * PI * i / n, 2 * PI * (i + 1) / n
        da, db = np.array([math.cos(a), math.sin(a), 0]), np.array([math.cos(b), math.sin(b), 0])
        s = -1 if inside else 1
        o = np.array([c[0], c[1], 0.0])
        G.poly(kind, [o + da * r + Z * z0, o + db * r + Z * z0, o + db * r1 + Z * z1, o + da * r1 + Z * z1], colour, alpha,
               normals=[s * da, s * db, s * db, s * da], want=s * (da + db))
    if top and r1 > 0.001:
        G.poly(kind, [(c[0] + r1 * math.cos(2 * PI * i / n), c[1] + r1 * math.sin(2 * PI * i / n), z1) for i in range(n)], colour, alpha, want=Z)


# --- A flat face: u to the viewer's right, d out of the wall, z up ---------------------------------
class Face:
    def __init__(self, origin, right):
        self.o = np.array([origin[0], origin[1], 0.0])
        r = np.array([right[0], right[1], 0.0])
        self.t = r / np.linalg.norm(r)
        self.n = np.array([self.t[1], -self.t[0], 0.0])      # towards the viewer

    def p(self, u, d, z):
        return self.o + self.t * u + self.n * d + Z * z

    def quad(self, kind, u0, u1, z0, z1, d, colour, alpha=0.3, shades=None, uv=None, normals=None):
        G.poly(kind, [self.p(u0, d, z0), self.p(u1, d, z0), self.p(u1, d, z1), self.p(u0, d, z1)], colour, alpha,
               want=self.n, shades=shades, uv=uv, normals=normals)

    def box(self, kind, u0, u1, d0, d1, z0, z1, colour, alpha=0.3, faces="FLRTB", under=0.7):
        """d1 is the front."""
        P = self.p
        for f in faces:
            pts, want = {
                "F": ([P(u0, d1, z0), P(u1, d1, z0), P(u1, d1, z1), P(u0, d1, z1)], self.n),
                "K": ([P(u0, d0, z0), P(u1, d0, z0), P(u1, d0, z1), P(u0, d0, z1)], -self.n),
                "L": ([P(u0, d0, z0), P(u0, d1, z0), P(u0, d1, z1), P(u0, d0, z1)], -self.t),
                "R": ([P(u1, d0, z0), P(u1, d1, z0), P(u1, d1, z1), P(u1, d0, z1)], self.t),
                "T": ([P(u0, d0, z1), P(u1, d0, z1), P(u1, d1, z1), P(u0, d1, z1)], Z),
                "B": ([P(u0, d0, z0), P(u1, d0, z0), P(u1, d1, z0), P(u0, d1, z0)], -Z)}[f]
            G.poly(kind, pts, colour, alpha, want=want, shades=[under if f == "B" else 1.0] * 4)

    def glass(self, u0, u1, z0, z1, d, r, colour=MT.GLASS, tip=0.012):
        a, b = RNG.gauss(0, tip), RNG.gauss(0, tip)
        n = self.n + self.t * a + Z * b
        n = n / np.linalg.norm(n)
        self.quad("Curtain", u0, u1, z0, z1, d, colour, r, normals=[n] * 4,
                  uv=[(0, 1.1), (u1 - u0, 1.1), (u1 - u0, 3.05), (0, 3.05)])


_TEXT = {}


def text_shape(s, font, spacing=1.0):
    if (s, font) not in _TEXT:
        cu = bpy.data.curves.new("t", "FONT")
        for root in ("/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/"):
            if os.path.exists(root + font):
                cu.font = bpy.data.fonts.load(root + font, check_existing=True)
        cu.body = s
        cu.resolution_u = 4
        cu.space_character = spacing
        o = bpy.data.objects.new("t", cu)
        scene.collection.objects.link(o)
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = [(q.co.x, q.co.y) for q in me.vertices]
        tris = [tuple(t.vertices) for t in me.loop_triangles]
        count = {}
        for t in tris:
            for i in range(3):
                e = (t[i], t[(i + 1) % 3])
                count[tuple(sorted(e))] = count.get(tuple(sorted(e)), []) + [e]
        rim = [e[0] for e in count.values() if len(e) == 1]
        bpy.data.objects.remove(o)
        _TEXT[(s, font)] = v, tris, rim
    return _TEXT[(s, font)]


def letters(place, n, s, cap, colour, kind="Enamel", alpha=0.4, font="Trebuchet MS Bold.ttf", deep=0.0, side=None, back=0.0):
    """Type of cap height `cap`, centred: place(x, y, d) sets a point; deep: how far it stands out."""
    v, tris, rim = text_shape(s, font)
    h = max(y for _, y in text_shape("H", font)[0])
    k = cap / h
    x0, x1 = min(x for x, _ in v), max(x for x, _ in v)
    v = [((x - (x0 + x1) / 2) * k, y * k) for x, y in v]
    for t in tris:
        G.poly(kind, [place(*v[i], back + deep) for i in t], colour, alpha, want=n)
    if deep:
        for a, b in rim:
            pa, pb = place(*v[a], back), place(*v[b], back)
            qa, qb = place(*v[a], back + deep), place(*v[b], back + deep)
            G.poly("Enamel", [pa, pb, qb, qa], side or colour, 0.4, want=None, both=True)
    return (x1 - x0) * k


# --- Rooms behind the glass (M_LandmarkCurtainGlass: lit where frac(7.31 r + 0.17) >= 0.45) -------
def room(on):
    while True:
        r = 0.06 + 0.92 * RNG.random()
        f = (r * 7.31 + 0.17) % 1.0
        if (0.50 < f < 0.96) if on else (0.04 < f < 0.40):
            return r


class Office:
    """Lit windows come in runs along a floor; now and then a whole floor is on (the photographs)."""

    def __init__(self, k):
        vision = k % 2 == 1
        q = random.Random(1000 + k).random()
        self.p = (0.75 if q < 0.07 else 0.30 if q < 0.20 else 0.055) if vision else 0.012
        self.now = RNG.random() < self.p

    def next(self):
        if RNG.random() < 0.38:
            self.now = RNG.random() < self.p
        return room(self.now)


# --- The tower's outline ------------------------------------------------------------------------------
def frame(u, v):
    """From the cut-off corner (u east along the north face, v south along the west face) to the frame."""
    return np.array([MT.CX - u, MT.CY + v])


def curve(j):
    n = MT.FACETS[j]
    out = [(MT.R[j], 0.0)]
    for i in range(1, n):
        t = PI / 2 * i / n
        out.append(((MT.R[j] + MT.BULGE) * math.cos(t), (MT.R[j] + MT.BULGE) * math.sin(t)))
    return out + [(0.0, MT.R[j])]


CURVES = [curve(j) for j in range(4)]


def notch_foot(j):
    """Where tier j's 45-degree end meets the curve of the tier inside it."""
    (x0, y0), (x1, y1) = CURVES[j - 1][:2]
    e = MT.R[j] - MT.TIP
    # (e - s, s) on the segment
    t = (e - x0 - y0) / ((x1 - x0) + (y1 - y0))
    return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t


def outline(m, notched):
    """[(u, v)] round the building at a level whose outermost tier is m, and each side's name."""
    P, tags = [(MT.CUT, 0.0)], []
    for j in range(1, m + 1):
        if j in notched:
            P += [(MT.R[j - 1], 0.0), notch_foot(j), (MT.R[j] - MT.TIP, 0.0)]
            tags += ["n", "cut%d" % j, "end%d" % j]
    P.append((MT.R[m], 0.0))
    tags.append("n")
    P += CURVES[m][1:-1]
    tags += ["c%d.%d" % (m, i) for i in range(MT.FACETS[m])]
    P.append((0.0, MT.R[m]))
    for j in range(m, 0, -1):
        if j in notched:
            u, v = notch_foot(j)
            P += [(0.0, MT.R[j] - MT.TIP), (v, u), (0.0, MT.R[j - 1])]
            tags += ["w", "end%d" % j, "cut%d" % j]
    P.append((0.0, MT.CUT))
    tags += ["w", "ch"]
    return P, tags


class Ring:
    """An outline with its corner mitres, ready to run a band or a strip of glass round."""

    def __init__(self, P, tags, closed=True):
        self.P = [frame(*p) for p in P]
        self.uv = P
        self.tags = tags
        self.closed = closed
        k = len(self.P)
        m = k if closed else k - 1
        self.n = []
        for i in range(m):
            e = self.P[(i + 1) % k] - self.P[i]
            self.n.append(np.array([e[1], -e[0]]) / np.linalg.norm(e))
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(self.P, self.P[1:] + self.P[:1]))
        self.sign = 1 if area > 0 else -1
        self.n = [n * self.sign for n in self.n]
        self.mitre = []
        for i in range(k):
            a = self.n[i - 1] if (closed or i > 0) else self.n[0]
            b = self.n[i % m] if (closed or i < m) else self.n[-1]
            s = a + b
            q = 1 + a @ b
            self.mitre.append(s / q if q > 0.25 else s / 0.25)

    def at(self, i, f, d):
        """The point a fraction f along side i, d out."""
        j = (i + 1) % len(self.P)
        if f <= 0:
            return self.P[i] + self.mitre[i] * d
        if f >= 1:
            return self.P[j] + self.mitre[j] * d
        return self.P[i] + (self.P[j] - self.P[i]) * f + self.n[i] * d

    def length(self, i):
        return float(np.linalg.norm(self.P[(i + 1) % len(self.P)] - self.P[i]))


FACE_JOINTS = [18.4, 23.29, 28.18, 33.07, 38.4, 43.0, 47.5, 52.2]
LOW_JOINTS = {"n": [19.85 + 4.64 * k for k in range(1, 7)], "w": [18.90 + 4.72 * k for k in range(1, 7)]}


def cuts(ring, i, voids=()):
    """Where a side's panels part, as fractions along it."""
    tag, L = ring.tags[i], ring.length(i)
    if tag in ("n", "w"):
        a, b = ring.uv[i], ring.uv[(i + 1) % len(ring.uv)]
        q = 0 if tag == "n" else 1
        s0, s1 = a[q], b[q]
        f = [(s - s0) / (s1 - s0) for s in (LOW_JOINTS[tag] if max(s0, s1) > 50 and min(s0, s1) < 19 else FACE_JOINTS)]
    elif tag == "ch":
        f = [k / 6 for k in range(7)]
    elif tag[0] == "c" and "." in tag:
        f = [0, 0.5, 1]
    else:
        f = [0, 1]
    f = [q for q in f if 0.02 / L < q < 1 - 0.02 / L] + [0.0, 1.0]
    for a, b in voids:
        f = [q for q in f if not a - 0.004 < q < b + 0.004] + [a, b]
    return sorted(set(f))


NOSE = 0.055
_ARC = [(-90 + 60 * i) for i in range(4)]


def band_profile(z0, z1):
    """[(d, z, d, z, normal d, normal z at each end, shade)] from the soffit up and over."""
    r, out = NOSE, []
    out.append(((-0.13, z0), (0.03, z0), (0, -1), (0, -1), 0.62))
    for base, last in ((z0, False), (z1 - 2 * r, True)):
        arc = [(0.03 + r * math.cos(math.radians(a)), base + r + r * math.sin(math.radians(a)), math.cos(math.radians(a)), math.sin(math.radians(a))) for a in _ARC]
        if last:
            out.append(((0.0, base), (0.03, base), (0, -1), (0, -1), 0.6))
        for p, q in zip(arc[:-1], arc[1:]):
            out.append((p[:2], q[:2], p[2:], q[2:], 1.0))
        if not last:
            out.append(((0.03, base + 2 * r), (0.0, base + 2 * r), (0, 1), (0, 1), 0.9))
            out.append(((0.0, z0 + 2 * r), (0.0, z1 - 2 * r), (1, 0), (1, 0), "face"))
    out.append(((0.03, z1), (-0.13, z1), (0, 1), (0, 1), 1.0))
    return out


def sweep(ring, i, f0, f1, prof, colour, alpha, gap=0.006, kind="Enamel", dirt=0.0):
    """A moulding along part of side i: open joints at its ends unless they are corners."""
    L = ring.length(i)
    a = f0 if f0 <= 0 else f0 + gap / L
    b = f1 if f1 >= 1 else f1 - gap / L
    n = v3(ring.n[i], 0)
    for (d0, z0), (d1, z1), (a0, b0), (a1, b1), s in prof:
        n0, n1 = n * a0 + Z * b0, n * a1 + Z * b1
        if s == "face" and dirt:
            w = min(0.22, 0.2 * (b - a))
            stops = (a, a + 0.16 / L + w * 0.3, b - 0.16 / L - w * 0.3, b)
            tones = (1 - dirt, 1.0, 1.0, 1 - dirt * 0.8)
            for p, q, sp, sq in zip(stops[:-1], stops[1:], tones[:-1], tones[1:]):
                G.poly(kind, [v3(ring.at(i, p, d0), z0), v3(ring.at(i, q, d0), z0), v3(ring.at(i, q, d1), z1), v3(ring.at(i, p, d1), z1)],
                       colour, alpha, want=n, shades=[sp * 0.985, sq * 0.985, sq, sp])
            continue
        k = 1.0 if s == "face" else s
        G.poly(kind, [v3(ring.at(i, a, d0), z0), v3(ring.at(i, b, d0), z0), v3(ring.at(i, b, d1), z1), v3(ring.at(i, a, d1), z1)],
               colour, alpha, want=n0 + n1, normals=[n0, n0, n1, n1], shades=[k] * 4)


def band(ring, z0, z1, sides=None, voids=None, louvre=None, colour=MT.WHITE):
    prof = band_profile(z0, z1)
    for i, tag in enumerate(ring.tags):
        if sides and not sides(tag):
            continue
        vs = (voids or {}).get(tag, ())
        f = cuts(ring, i, vs)
        for j, (a, b) in enumerate(zip(f[:-1], f[1:])):
            if any(p - 1e-6 <= a and b <= q + 1e-6 for p, q in vs):
                continue
            if louvre and louvre(tag, ring, i, (a + b) / 2):
                vent(ring, i, a, b, z0, z1)
                continue
            sweep(ring, i, a, b, prof, tone(colour), 0.42 + RNG.uniform(-0.04, 0.05), dirt=RNG.uniform(0.02, 0.09))
            G.poly("Enamel", [v3(ring.at(i, a, -0.02), z0), v3(ring.at(i, b, -0.02), z0), v3(ring.at(i, b, -0.02), z1), v3(ring.at(i, a, -0.02), z1)],
                   (70, 70, 72), 0.8, want=v3(ring.n[i], 0))
            for zz, up in ((z0 + 0.004, -1), (z1 - 0.004, 1)):
                G.poly("Enamel", [v3(ring.at(i, a, -0.13), zz), v3(ring.at(i, b, -0.13), zz), v3(ring.at(i, b, 0.0), zz), v3(ring.at(i, a, 0.0), zz)], (70, 70, 72), 0.8, want=Z * up)


def vent(ring, i, a, b, z0, z1):
    """The plant floors' louvres where a white band would be."""
    n = v3(ring.n[i], 0)
    q = lambda f, d, z: v3(ring.at(i, f, d), z)  # noqa: E731
    G.poly("Enamel", [q(a, -0.10, z0), q(b, -0.10, z0), q(b, -0.10, z1), q(a, -0.10, z1)], (52, 58, 66), 0.7, want=n)
    m = 6
    for k in range(m):
        z = z0 + (z1 - z0) * k / m
        h = (z1 - z0) / m
        G.poly("Enamel", [q(a, 0.02, z + 0.01), q(b, 0.02, z + 0.01), q(b, -0.06, z + h * 0.8), q(a, -0.06, z + h * 0.8)], (150, 160, 172), 0.45, want=n + Z * 0.5)
    L = ring.length(i)
    c = max(2, round((b - a) * L / 1.1))
    for k in range(c + 1):
        f = a + (b - a) * k / c
        w = 0.03 / L
        G.poly("Enamel", [q(f - w, 0.03, z0), q(f + w, 0.03, z0), q(f + w, 0.03, z1), q(f - w, 0.03, z1)], (186, 192, 198), 0.4, want=n)


def strip(ring, z0, z1, k, sides=None, voids=None, colour=MT.GLASS, halves=2, crown=False):
    """A ribbon of butt-jointed glass between two bands."""
    office = Office(k)
    for i, tag in enumerate(ring.tags):
        if sides and not sides(tag):
            continue
        vs = (voids or {}).get(tag, ())
        f = cuts(ring, i, vs)
        n = v3(ring.n[i], 0)
        t = np.array([-n[1], n[0], 0.0])
        L = ring.length(i)
        for a, b in zip(f[:-1], f[1:]):
            if any(p - 1e-6 <= a and b <= q + 1e-6 for p, q in vs):
                continue
            m = halves if (b - a) * L > 2.6 else 1
            for h in range(m):
                p, q = a + (b - a) * h / m, a + (b - a) * (h + 1) / m
                nn = n + t * RNG.gauss(0, 0.010) + Z * RNG.gauss(0, 0.010)
                nn = nn / np.linalg.norm(nn)
                pale = crown and tag[0] == "c" and "." in tag
                c = MT.GLASS_CROWN if pale else colour
                w = (q - p) * L
                G.poly("Curtain", [v3(ring.at(i, p, -0.10), z0), v3(ring.at(i, q, -0.10), z0), v3(ring.at(i, q, -0.10), z1), v3(ring.at(i, p, -0.10), z1)],
                       tone(c, 0.05), 0.02 if pale else office.next(), want=n, normals=[nn] * 4, uv=[(0, 1.1), (w, 1.1), (w, 3.05), (0, 3.05)])
                if p > 0:
                    e = 0.011 / L
                    G.poly("Enamel", [v3(ring.at(i, p - e, -0.092), z0), v3(ring.at(i, p + e, -0.092), z0), v3(ring.at(i, p + e, -0.092), z1), v3(ring.at(i, p - e, -0.092), z1)],
                           (26, 28, 31), 0.6, want=n)


def level(k, above=False):
    """The outline at band k (or in the glass above it)."""
    q = k + 0.5 if above else k
    m = max(j for j in range(4) if MT.TOP[j] >= q)
    return m, tuple(j for j in range(1, m + 1) if q > MT.NOTCH[j])


_RINGS = {}


def ring_at(key):
    if key not in _RINGS:
        _RINGS[key] = Ring(*outline(*key))
    return _RINGS[key]


# the openings: the entrance, the recess at floors 11 to 13, the penthouse's clear bay
CH = MT.CUT * math.sqrt(2)
HALL_C = (CH / 2 - 7.2, CH / 2 + 7.2)
HOLE_C = (CH / 2 - 0.5 - 2.22, CH / 2 - 0.5 + 2.22)


def side_from_north(c0, c1):
    """Fractions along the entrance front's side of the outline, which runs from the west face to the north one."""
    return 1 - c1 / CH, 1 - c0 / CH


def voids_at(k, above):
    out = {}
    if k < 3 and not (k == 3):
        out["ch"] = [side_from_north(*HALL_C)]
    if (20 <= k <= 21) or (above and 19 <= k <= 21):
        out["ch"] = [side_from_north(*HOLE_C)]
    if (90 <= k <= 91) or (above and 89 <= k <= 91):
        out["c0.3"] = [(0.25, 0.75)]
    return out


def crown_vents(tag, ring, i, f):
    if tag == "ch":
        return 1 / 6 < f < 5 / 6
    if tag in ("n", "w"):
        a, b = ring.uv[i], ring.uv[(i + 1) % len(ring.uv)]
        q = 0 if tag == "n" else 1
        return a[q] + (b[q] - a[q]) * f < 28.2
    return False


def exposed(k):
    """Below the podium's roof the curve is inside the garage."""
    if k < 20:
        return lambda tag: not (tag[0] == "c" and "." in tag) or tag in ("c3.0", "c3.1", "c3.7", "c3.8")
    return None


def tower():
    top = MT.TOP[0]
    for k in range(2, top + 1):
        ring = ring_at(level(k))
        band(ring, MT.bottom(k), MT.top(k), exposed(k), voids_at(k, False), crown_vents if k in (89, 90) else None)
        if k < top:
            ring = ring_at(level(k, True))
            strip(ring, MT.top(k), MT.bottom(k + 1), k, exposed(k), voids_at(k, True), crown=k >= 89)
    # the entrance front's own lower bands, either side of the hall
    ring = ring_at(level(0))
    ch = lambda t: t == "ch"  # noqa: E731
    v = {"ch": [side_from_north(*HALL_C)]}
    for k in (0, 1):
        band(ring, MT.bottom(k), MT.top(k), ch, v)
        strip(ring, MT.top(k), MT.bottom(k + 1), 2 * k, ch, v)
    strip(ring, 0.34, MT.bottom(0), 0, ch, v)
    # the rail and the strip over the ground floor's folded windows
    nw = lambda t: t in ("n", "w")  # noqa: E731
    rail = band_profile(MT.SOFFIT, MT.SOFFIT + 0.20)
    for i, tag in enumerate(ring.tags):
        if nw(tag):
            f = cuts(ring, i)
            for a, b in zip(f[:-1], f[1:]):
                sweep(ring, i, a, b, rail, tone(MT.WHITE), 0.42)
    strip(ring, MT.SOFFIT + 0.20, MT.bottom(2), 1, nw)
    ledges()
    hole()
    penthouse_bay()
    print("TOWER", G.tris())


def mirrored(p):
    return p[1], p[0]


def ledges():
    """The tiers' roofs, their parapets' backs and the floodlights along them."""
    for j in (1, 2, 3):
        zt = MT.top(MT.TOP[j])
        zd = zt - 1.05
        X, e = notch_foot(j), MT.R[j]
        outer = [(e - MT.TIP, 0.0)] + CURVES[j] + [(0.0, e - MT.TIP)]
        inner = [mirrored(X)] + CURVES[j - 1][1:-1][::-1] + [X]
        flat("Stucco", [frame(*p) for p in outer + inner], zd, MT.MEMBRANE, 0.25)
        # the parapet's cap and back, all round the ledge's open sides
        path = [X] + outer + [mirrored(X)]
        R = Ring(path, ["p"] * (len(path) - 1), closed=False)
        if (R.P[2] - R.P[0]) @ R.n[1] * -1 > 0 and False:
            pass
        out = 1.0 if np.dot(R.n[len(R.n) // 2], R.P[len(R.P) // 2] - frame(0, 0)) > 0 else -1.0
        for i in range(len(path) - 1):
            a0, a1 = R.at(i, 0, out * 0.03), R.at(i, 1, out * 0.03)
            b0, b1 = R.at(i, 0, -out * 0.36), R.at(i, 1, -out * 0.36)
            G.poly("Enamel", [v3(a0, zt), v3(a1, zt), v3(b1, zt), v3(b0, zt)], tone(MT.WHITE), 0.45, want=Z)
            G.poly("Enamel", [v3(b0, zd), v3(b1, zd), v3(b1, zt), v3(b0, zt)], tone(MT.WHITE), 0.6, want=v3(-out * R.n[i], 0), shades=[0.8, 0.8, 1, 1])
        # the wall behind the parapet, down to the deck
        C = Ring(CURVES[j - 1], ["c%d.%d" % (j - 1, i) for i in range(MT.FACETS[j - 1])], closed=False)
        sgn = 1.0 if np.dot(C.n[2], C.P[3] - frame(0, 0)) > 0 else -1.0
        if sgn < 0:
            C = Ring(CURVES[j - 1][::-1], C.tags, closed=False)
            C.n = [n * (1 if np.dot(n, C.P[k] - frame(0, 0)) > 0 else -1) for k, n in enumerate(C.n)]
        band(C, zd, zt)
        # floods: a black box on a bracket every 2.4 m, facing up the wall
        for i in range(2, len(path) - 3):
            L = R.length(i)
            m = max(1, round(L / 2.4))
            for h in range(m):
                f = (h + 0.5) / m
                p = R.at(i, f, -out * 0.62)
                n = -out * R.n[i]
                t = np.array([-n[1], n[0]])
                q = lambda s, d, z: v3(p + t * s + n * d, zd + z)  # noqa: E731
                w = 0.30
                G.poly("Enamel", [q(-w, 0, 0.75), q(w, 0, 0.75), q(w, -0.08, 1.18), q(-w, -0.08, 1.18)], DARK, 0.5, want=v3(-n, 0.2))
                G.poly("Neon", [q(-w, 0.03, 0.76), q(w, 0.03, 0.76), q(w, 0.10, 1.16), q(-w, 0.10, 1.16)], flood_colour(p), 0.5, want=v3(n, 0.4))
                for s in (-w, w):
                    G.poly("Enamel", [q(s, 0, 0.75), q(s, 0.03, 0.76), q(s, 0.10, 1.16), q(s, -0.08, 1.18)], DARK, 0.5, want=v3(t * s, 0))
                tube("Enamel", [q(0, 0, 0), q(0, 0, 0.8)], 0.03, DARK, 0.5, 4)


def flood_colour(p):
    a = math.degrees(math.atan2(p[1] - MT.CY, MT.CX - p[0]))
    return min(MT.ZONES, key=lambda z: abs(z[0] - a))[1]


def chamfer():
    """The entrance front as a Face: u from its north (left) end."""
    return Face(frame(MT.CUT, 0.0), (1, 1))


def hole():
    """The open recess at floors 11 to 13."""
    F = chamfer()
    u0, u1 = HOLE_C
    z0, z1, d = MT.top(19), MT.bottom(22), -3.4
    c = tone(MT.WHITE, 0.0)
    P = F.p
    G.poly("Stucco", [P(u0, 0, z0), P(u1, 0, z0), P(u1, d, z0), P(u0, d, z0)], (196, 194, 190), 0.3, want=Z)
    G.poly("Enamel", [P(u0, 0, z1), P(u1, 0, z1), P(u1, d, z1), P(u0, d, z1)], c, 0.5, want=-Z, shades=[0.75, 0.75, 0.45, 0.45])
    G.poly("Enamel", [P(u0, 0, z0), P(u0, d, z0), P(u0, d, z1), P(u0, 0, z1)], c, 0.5, want=F.t, shades=[0.95, 0.6, 0.6, 0.95])
    G.poly("Enamel", [P(u1, 0, z0), P(u1, d, z0), P(u1, d, z1), P(u1, 0, z1)], c, 0.5, want=-F.t, shades=[0.95, 0.6, 0.6, 0.95])
    glazed(F, u0, u1, z0, z1, d, 3, (z0 + 2.4,), 0.6, MT.TEAL)
    for z in (0.35, 0.7, 1.05):
        tube("Enamel", [P(u0, -0.15, z0 + z), P(u1, -0.15, z0 + z)], 0.022, STEEL, 0.35, 6)


def glazed(F, u0, u1, z0, z1, d, n, transoms=(), lit=0.5, colour=MT.GLASS, bar=0.035, frame_c=(196, 200, 202), alpha=None):
    zs = [z0, *transoms, z1]
    for i in range(n):
        a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        for p, q in zip(zs[:-1], zs[1:]):
            F.glass(a, b, p, q, d, alpha if alpha is not None else room(RNG.random() < lit), colour)
    for i in range(n + 1):
        u = u0 + (u1 - u0) * i / n
        F.box("Enamel", u - bar, u + bar, d, d + 0.09, z0, z1, frame_c, 0.35, "FLR")
    for z in zs:
        F.box("Enamel", u0, u1, d, d + 0.07, z - bar, z + bar, frame_c, 0.35, "FTB")


def facet_face(j, i):
    """A facet of tier j's curve as a Face (u from the viewer's left)."""
    a, b = frame(*CURVES[j][i]), frame(*CURVES[j][i + 1])
    F = Face(a, b - a)
    if F.n[:2] @ (a - frame(0, 0)) < 0:
        F = Face(b, a - b)
    return F, float(np.linalg.norm(b - a))


def penthouse_bay():
    F, L = facet_face(0, 3)
    glazed(F, L * 0.25, L * 0.75, MT.top(89), MT.bottom(92), -0.12, 4, (MT.top(90) + 0.6,), 0.9, (150, 186, 186), alpha=0.02)


# --- The roof ---------------------------------------------------------------------------------------------
def roof():
    zt = MT.top(93)
    zd = zt - 1.15
    ring = ring_at((0, ()))
    inner = [ring.at(i, 0, -0.42) for i in range(len(ring.P))]
    well = [np.array(p) for p in MT.WELL]
    # the deck, with the plant well cut out of it (bridged at one corner)
    near = min(range(len(inner)), key=lambda i: np.linalg.norm(inner[i] - well[0]))
    area = lambda P: sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1]))  # noqa: E731
    w = well if area(well) * area(inner) < 0 else well[::-1]
    s = min(range(4), key=lambda i: np.linalg.norm(w[i] - inner[near]))
    w = w[s:] + w[:s]
    flat("Stucco", inner[near:] + inner[:near] + [inner[near]] + w + [w[0]], zd, MT.MEMBRANE, 0.3)
    for i in range(len(ring.P)):
        a0, a1, b0, b1 = ring.at(i, 0, 0.03), ring.at(i, 1, 0.03), ring.at(i, 0, -0.42), ring.at(i, 1, -0.42)
        G.poly("Enamel", [v3(a0, zt), v3(a1, zt), v3(b1, zt), v3(b0, zt)], tone(MT.WHITE), 0.45, want=Z)
        G.poly("Enamel", [v3(b0, zd), v3(b1, zd), v3(b1, zt), v3(b0, zt)], tone(MT.WHITE), 0.6, want=v3(-ring.n[i], 0), shades=[0.8, 0.8, 1, 1])
        # the window-washing track, a little in from the edge
        c0, c1 = ring.at(i, 0, -1.9), ring.at(i, 1, -1.9)
        tube("Enamel", [v3(c0, zd + 0.22), v3(c1, zd + 0.22)], 0.05, (168, 168, 168), 0.5, 4)
    # the plant well: three dark cells
    prism("Stucco", MT.WELL, zd - 5.0, zd, (120, 122, 124), 0.5, top=True, inside=True)
    a, b, c, d = well
    for f in (1 / 3, 2 / 3):
        p, q = a + (b - a) * f, d + (c - d) * f
        n = (b - a) / np.linalg.norm(b - a) * 0.18
        prism("Stucco", [p - n, p + n, q + n, q - n], zd - 5.0, zd + 0.1, (196, 194, 190), 0.4)
    for f in (1 / 6, 1 / 2, 5 / 6):
        p = (a + (b - a) * f + d + (c - d) * f) / 2
        cyl("Enamel", p, 1.7, zd - 5.0, zd - 1.6, (150, 154, 156), 0.6, 20)
        cyl("Enamel", p, 1.45, zd - 1.6, zd - 1.58, (46, 48, 52), 0.7, 20)
    # its kerb
    W = Ring([(MT.CX - p[0], p[1] - MT.CY) for p in MT.WELL], ["k"] * 4)
    for i in range(4):
        p0, p1, q0, q1 = W.at(i, 0, 0.0), W.at(i, 1, 0.0), W.at(i, 0, 0.3), W.at(i, 1, 0.3)
        G.poly("Stucco", [v3(p0, zd + 0.45), v3(p1, zd + 0.45), v3(q1, zd + 0.45), v3(q0, zd + 0.45)], MT.MEMBRANE, 0.3, want=Z)
        G.poly("Stucco", [v3(q0, zd), v3(q1, zd), v3(q1, zd + 0.45), v3(q0, zd + 0.45)], MT.MEMBRANE, 0.3, want=v3(W.n[i], 0))
        G.poly("Stucco", [v3(p0, zd), v3(p1, zd), v3(p1, zd + 0.45), v3(p0, zd + 0.45)], MT.MEMBRANE, 0.3, want=v3(-W.n[i], 0))
    # the drum
    (cx, cy), r, zr = MT.DRUM
    n = 48
    for i in range(n):
        t0, t1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        d0, d1 = np.array([math.cos(t0), math.sin(t0), 0]), np.array([math.cos(t1), math.sin(t1), 0])
        o = np.array([cx, cy, 0.0])
        col = tone((232, 231, 229), 0.012)
        gap = d1 * 0.004 + (d0 - d1) * 0.012
        for z0, z1 in ((zd, zd + 2.1), (zd + 2.12, zd + 4.2), (zd + 4.22, zr)):
            G.poly("Enamel", [o + d0 * r + Z * z0, o + d1 * r + gap + Z * z0, o + d1 * r + gap + Z * z1, o + d0 * r + Z * z1], col, 0.5,
                   normals=[d0, d1, d1, d0], want=d0 + d1, shades=[0.93, 0.93, 1, 1])
        G.poly("Enamel", [o + d0 * (r - 0.03) + Z * zd, o + d1 * (r - 0.03) + Z * zd, o + d1 * (r - 0.03) + Z * zr, o + d0 * (r - 0.03) + Z * zr], (90, 90, 92), 0.8, want=d0 + d1)
        G.poly("Enamel", [o + d0 * r + Z * zr, o + d1 * r + Z * zr, o + d1 * (r - 0.3) + Z * zr, o + d0 * (r - 0.3) + Z * zr], col, 0.5, want=Z)
        G.poly("Enamel", [o + d0 * (r - 0.3) + Z * (zr - 0.35), o + d1 * (r - 0.3) + Z * (zr - 0.35), o + d1 * (r - 0.3) + Z * zr, o + d0 * (r - 0.3) + Z * zr], col, 0.6, want=-(d0 + d1))
    disc = [(cx + (r - 0.3) * math.cos(2 * PI * i / n), cy + (r - 0.3) * math.sin(2 * PI * i / n)) for i in range(n)]
    flat("Stucco", disc, zr - 0.35, (226, 224, 221), 0.35)
    # the old helipad's faint ring and H
    for i in range(n):
        t0, t1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        G.poly("Stucco", [(cx + q * math.cos(t), cy + q * math.sin(t), zr - 0.342) for q, t in ((5.2, t0), (5.2, t1), (5.45, t1), (5.45, t0))], (206, 178, 176), 0.4, want=Z)
    dn = np.array([1, -1]) / math.sqrt(2)
    tn = np.array([1, 1]) / math.sqrt(2)
    for a0, a1, b0, b1 in ((-1.4, -1.0, -1.7, 1.7), (1.0, 1.4, -1.7, 1.7), (-1.0, 1.0, -0.2, 0.2)):
        G.poly("Stucco", [v3(np.array([cx, cy]) + tn * p + dn * q, zr - 0.341) for p, q in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))], (208, 184, 182), 0.4, want=Z)
    # its white steel brackets, either side
    for s in (-1, 1):
        for off in (-1.3, 1.3):
            base = np.array([cx, cy]) + dn * off
            edge = base + tn * s * math.sqrt(r * r - off * off)
            far = base + tn * s * (r + 4.6)
            ends = (v3(edge, zr - 0.5), v3(edge, zd + 1.2), v3(far, zr - 2.6))
            for p, q in ((0, 2), (1, 2)):
                tube("Enamel", [ends[p], ends[q]], 0.13, (236, 236, 234), 0.4, 8)
        far = np.array([cx, cy]) + tn * s * (r + 4.6)
        tube("Enamel", [v3(far - dn * 1.6, zr - 2.6), v3(far + dn * 1.6, zr - 2.6)], 0.13, (236, 236, 234), 0.4, 8, True)
        # stairs and grilles beside it
        p = np.array([cx, cy]) + tn * s * (r + 3.2) + dn * 3.0
        S = Face(p - tn * 1.2, tn)
        S.box("Enamel", 0, 2.4, -1.6, 0, zd, zd + 1.5, (186, 188, 190), 0.6)
        for h in range(7):
            S.box("Enamel", 0.05, 2.35, 0.004, 0.03, zd + 0.12 + 0.19 * h, zd + 0.22 + 0.19 * h, (120, 124, 128), 0.5, "FTB")
        S.box("Enamel", 2.9, 4.3, -2.2, 0, zd, zd + 0.9, (204, 204, 202), 0.6)
    # masts and dishes, red obstruction lights
    q = random.Random(5)
    for i in range(16):
        t = 2 * PI * i / 16 + q.uniform(-0.12, 0.12)
        p = (cx + (r - 0.5) * math.cos(t), cy + (r - 0.5) * math.sin(t))
        h = q.uniform(1.2, 3.6)
        tube("Enamel", [(*p, zr - 0.3), (*p, zr + h)], 0.035, (206, 206, 206), 0.4, 5)
        if i % 3 == 0:
            box("Enamel", (p[0] - 0.14, p[1] - 0.14, zr + h - 1.3), (p[0] + 0.14, p[1] + 0.14, zr + h), (228, 228, 226), 0.5)
    for x, y, h in ((cx, cy, 7.0), (cx - 3, cy + 2, 4.6)):
        tube("Enamel", [(x, y, zr - 0.3), (x, y, zr + h)], [0.09, 0.03], (214, 214, 214), 0.4, 6)
    lamps = [(cx, cy, zr + 7.1), (cx - 3, cy + 2, zr + 4.7)] + [(*ring.at(i, 0, -0.2), zt + 0.75) for i in range(0, len(ring.P), 2)]
    for x, y, z in lamps:
        cyl("Neon", (x, y), 0.13, z - 0.14, z + 0.14, (255, 26, 14), 1.0, 8)
        if z < zt + 1:
            tube("Enamel", [(x, y, zt), (x, y, z - 0.14)], 0.03, DARK, 0.5, 4)
    # deck clutter: vents, a hatch
    for x, y in ((40.0, 6.0), (43.0, 14.0), (66.0, 27.0), (70.5, 32.0), (47.5, 27.5), (60.5, 31.0), (38.5, 20.0)):
        cyl("Enamel", (x, y), 0.22, zd, zd + 0.55, (150, 152, 152), 0.6, 10)
        cyl("Enamel", (x, y), 0.32, zd + 0.55, zd + 0.68, (96, 98, 100), 0.6, 10)


# --- Signs ------------------------------------------------------------------------------------------------------
LOGO = ((236, 60, 40), (250, 190, 30), (40, 110, 200), (60, 160, 70))


def logo(place, n, h, kind="Enamel", deep=0.12):
    """The bank's leaping figure: a head and four bent petals in its four colours."""
    parts = ((0.10, 0.36, 0.17, 0.10, 35, 0), (-0.22, 0.12, 0.27, 0.12, -28, 1), (0.24, 0.06, 0.25, 0.12, 30, 2), (-0.12, -0.26, 0.26, 0.12, 62, 3), (0.14, -0.30, 0.22, 0.10, -58, 0))
    for cx, cy, rx, ry, a, c in parts:
        a = math.radians(a)
        ring = []
        for i in range(20):
            t = 2 * PI * i / 20
            x, y = rx * math.cos(t), ry * math.sin(t) * (1 + 0.35 * math.cos(t))
            ring.append(place((cx + x * math.cos(a) - y * math.sin(a)) * h, (cy + x * math.sin(a) + y * math.cos(a) + 0.42) * h, deep))
        G.poly(kind, ring, LOGO[c], 0.5 if kind == "Neon" else 0.4, want=n)


def sign_on(place, n, words, cap, size_logo, deep=0.22, kind="Neon", font="Trebuchet MS Bold.ttf"):
    v, _, _ = text_shape(words, font)
    k = cap / max(y for _, y in text_shape("H", font)[0])
    w = (max(x for x, _ in v) - min(x for x, _ in v)) * k
    shift = size_logo * 0.45
    letters(lambda x, y, d: place(x + shift, y, d), n, words, cap, (252, 252, 250), kind, 0.5, font, deep, (216, 216, 214), 0.16)
    logo(lambda x, y, d: place(x + shift - w / 2 - size_logo * 0.52, y - 0.05 * cap, d + 0.16), n, size_logo, kind, deep)
    return w


def signs():
    F = chamfer()
    sign_on(lambda x, y, d: F.p(CH / 2 - 0.4 + x, d, 174.75 + y), F.n, "City National", 2.05, 2.8)
    # round the curve's south-west part: every letter on the facets it crosses
    pts = [frame(*p) for p in CURVES[0]][::-1]                 # from the south end, the viewer's left
    at = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        at.append(at[-1] + float(np.linalg.norm(b - a)))

    def place(x, y, d):
        s = 14.6 + x
        i = max(0, min(len(pts) - 2, sum(1 for q in at[1:-1] if q < s)))
        e = (pts[i + 1] - pts[i]) / (at[i + 1] - at[i])
        n = np.array([e[1], -e[0]])
        if n @ (pts[i] - frame(0, 0)) < 0:
            n = -n
        return v3(pts[i] + e * (s - at[i]) + n * d, 176.6 + y)
    n = pts[2] - frame(0, 0)
    sign_on(place, v3(n / np.linalg.norm(n), 0), "City National Bank", 1.52, 2.25)


# --- The ground floor: folded windows, side lobbies, the entrance ------------------------------------------------
def street_face(which):
    """The two street sides as Faces whose u is s, metres from the cut-off corner, or its negative."""
    if which == "n":
        return Face(frame(0, 0), (1, 0)), -1          # x grows to the viewer's right: s grows to the left
    return Face(frame(0, 0), (0, 1)), 1               # seen from the west, south is to the right


def side(F, h):
    """Points and faces along a street side in s, whichever way it runs."""
    def P(s, d, z):
        return F.p(h * s, d, z)

    def Q(kind, s0, s1, z0, z1, d, colour, alpha=0.3, **k):
        a, b = sorted((h * s0, h * s1))
        F.quad(kind, a, b, z0, z1, d, colour, alpha, **k)

    def B(kind, s0, s1, d0, d1, z0, z1, colour, alpha=0.3, faces="FLRTB", under=0.7):
        a, b = sorted((h * s0, h * s1))
        F.box(kind, a, b, d0, d1, z0, z1, colour, alpha, faces, under)
    return P, Q, B


NOSES = {"n": (19.85, 4.64), "w": (18.90, 4.72)}           # where the flat fronts end: the first, and the pitch
FOLD, FRONT, ROUND, DEEP = 1.46, 0.83, 0.55, 1.20
SILL = 0.27


def folded(which):
    F, h = street_face(which)
    P, Q, B = side(F, h)
    n0, step = NOSES[which]
    end = n0 + 6 * step + ROUND
    zs = MT.SOFFIT
    # the marble plinth, the pale sill behind it, the soffit and its lamps
    B("Marble", MT.CUT, end, -0.2, 0.03, 0.0, SILL - 0.03, MT.MARBLE, 0.2, "FTLR")
    G.poly("Stone", [P(MT.CUT, 0.0, SILL), P(end, 0.0, SILL), P(end, -DEEP, SILL), P(MT.CUT, -DEEP, SILL)], (196, 184, 166), 0.15, want=Z)
    G.poly("Enamel", [P(MT.CUT, 0.0, zs), P(MT.R[3], 0.0, zs), P(MT.R[3], -7.6, zs), P(MT.CUT, -7.6, zs)], (214, 210, 206), 0.6, want=-Z, shades=[0.8, 0.8, 0.5, 0.5])
    for k in range(7):
        t = n0 + step * k                          # the tangent where the front turns into the round nose
        a = MT.CUT if k == 0 else t - FRONT           # the flat front starts
        run = step - FRONT - ROUND if which == "w" and k == 1 else FOLD   # the first bay on the avenue has no tall pane
        z0, z1 = SILL, zs
        # the folded front: two ribbons of dark glass between white bands, on a flat and a slanting piece
        line = ([] if k == 0 else [(a - run, -DEEP)]) + [(a, 0.0), (t, 0.0)]
        for (s0, d0), (s1, d1) in zip(line[:-1], line[1:]):
            A, Bp = P(s0, d0, 0), P(s1, d1, 0)
            ends = (A, Bp) if h > 0 else (Bp, A)
            S = Face(ends[0][:2], (ends[1] - ends[0])[:2])
            L = float(np.linalg.norm(ends[1] - ends[0]))
            for zb, zt in ((MT.bottom(0), MT.top(0)), (MT.bottom(1) + 0.02, zs)):
                S.box("Enamel", 0, L, -0.05, 0.03, zb, zt, tone(MT.WHITE, 0.01), 0.42, "FTB")
            for zb, zt in ((z0 + 0.05, MT.bottom(0)), (MT.top(0), MT.bottom(1) + 0.02)):
                S.glass(0, L, zb, zt, -0.03, room(RNG.random() < 0.55), (58, 72, 80))
            S.box("Enamel", 0, L, -0.05, 0.035, z0, z0 + 0.05, (226, 226, 224), 0.4, "FTB")
            S.box("Enamel", -0.02, 0.02, -0.05, 0.035, z0, zs, (222, 222, 220), 0.4, "FLR")
            S.box("Enamel", L - 0.02, L + 0.02, -0.05, 0.035, z0, zs, (222, 222, 220), 0.4, "FLR")
        # the white nose, turning back into the wall
        c = tone(MT.WHITE, 0.01)
        m = 8
        for i in range(m):
            t0, t1 = PI / 2 * i / m, PI / 2 * (i + 1) / m
            q = [(t + ROUND * math.sin(x), -ROUND + ROUND * math.cos(x)) for x in (t0, t1)]
            nn = [P(math.sin(x), math.cos(x), 0) - P(0, 0, 0) for x in (t0, t1)]
            G.poly("Enamel", [P(*q[0], z0), P(*q[1], z0), P(*q[1], zs), P(*q[0], zs)], c, 0.42, normals=[nn[0], nn[1], nn[1], nn[0]], want=nn[0] + nn[1])
        e = t + ROUND
        G.poly("Enamel", [P(e, -ROUND, z0), P(e, -7.5 if k == 6 else -DEEP - 0.05, z0), P(e, -7.5 if k == 6 else -DEEP - 0.05, zs), P(e, -ROUND, zs)], c, 0.42,
               want=P(1, 0, 0) - P(0, 0, 0), shades=[0.95, 0.7, 0.7, 0.95])
        # the tall pale-green panes in the bay behind
        if k < 6:
            b = n0 + step * (k + 1) - FRONT - FOLD
            if which == "w" and k == 0:
                continue
            clear = k in (1, 4)
            lo, hi = sorted((h * e, h * b))
            F.glass(lo, hi, z0 + 0.04, zs, -DEEP, room(True) if clear else 0.02, (58, 76, 82) if clear else (108, 152, 156))
            F.box("Enamel", lo, hi, -DEEP, -DEEP + 0.05, z0, z0 + 0.06, (226, 226, 224), 0.4, "FT")
            for u in (lo, hi):
                F.box("Enamel", u - 0.03, u + 0.03, -DEEP, -DEEP + 0.06, z0, zs, (226, 226, 224), 0.4, "FLR")
            p = P((e + b) / 2, -0.6, zs - 0.01)
            cyl("Neon", p[:2], 0.075, zs - 0.03, zs - 0.012, (255, 214, 160), 0.5, 10)
            G.poly("Neon", [p + np.array([0.075 * math.cos(x), 0.075 * math.sin(x), -0.022]) for x in np.linspace(0, 2 * PI, 11)[:-1]], (255, 214, 160), 0.5, want=-Z)
    side_lobby(F, h, P, Q, B, end, which)


def side_lobby(F, h, P, Q, B, s0, which):
    """The glazed doors under the tower's end, beside the garage."""
    s1, d, zs = MT.R[3], -4.4, MT.SOFFIT
    zf = 0.18
    G.poly("Stone", [P(s0, 0, zf), P(s1, 0, zf), P(s1, d, zf), P(s0, d, zf)], (170, 168, 163), 0.2, want=Z)
    B("Stone", s0, s1, -0.1, 0.02, 0, zf, (160, 158, 154), 0.2, "FT")
    lo, hi = sorted((h * s0, h * s1))
    G.poly("Enamel", [P(s1, 0.0, 0), P(s1, d - 3.0, 0), P(s1, d - 3.0, zs), P(s1, 0.0, zs)], (206, 200, 192), 0.5, want=P(-1, 0, 0) - P(0, 0, 0), both=True)
    # the lit lobby behind the glass: timber wall, stone floor
    F.quad("Enamel", lo, hi, zf, zs, d - 3.0, (150, 98, 56), 0.5)
    for i in range(9):
        u = lo + (hi - lo) * i / 8
        F.box("Enamel", u - 0.015, u + 0.015, d - 3.0, d - 2.98, zf, zs, (78, 48, 26), 0.6, "F")
    G.poly("Stone", [P(s0, d, zf), P(s1, d, zf), P(s1, d - 3, zf), P(s0, d - 3, zf)], (190, 176, 156), 0.15, want=Z)
    G.poly("Enamel", [P(s0, d, zs), P(s1, d, zs), P(s1, d - 3, zs), P(s0, d - 3, zs)], (240, 226, 204), 0.7, want=-Z)
    n = 4
    for i in range(n + 1):
        u = lo + (hi - lo) * i / n
        F.box("Enamel", u - 0.04, u + 0.04, d - 0.02, d + 0.08, zf, zs, (190, 192, 194), 0.3, "FLR")
    for z in (zf + 0.05, zf + 2.4, zs - 0.05):
        F.box("Enamel", lo, hi, d - 0.02, d + 0.07, z - 0.04, z + 0.04, (190, 192, 194), 0.3, "FTB")
    for i in (1, 2):                                   # pull handles
        u = lo + (hi - lo) * (1.5 if i == 1 else 2.5) / n
        tube("Enamel", [F.p(u, d + 0.14, zf + 0.8), F.p(u, d + 0.14, zf + 1.5)], 0.018, STEEL, 0.25, 6)
    for i in range(3):
        p = P(s0 + 0.9 + 1.7 * i, -1.6, 0)
        G.poly("Neon", [p + np.array([0.09 * math.cos(x), 0.09 * math.sin(x), zs - 0.012]) for x in np.linspace(0, 2 * PI, 11)[:-1]], (255, 214, 160), 0.5, want=-Z)
    # the granite wall and rail in front of the garage's slanting end
    g = s1 + 0.8
    B("Stone", s1 - 1.2, g, 0.35, 0.65, 0, 1.25, (150, 146, 140), 0.25, "FKLRT")
    B("Enamel", s1 - 0.9, g - 0.3, 0.652, 0.662, 0.3, 1.1, (186, 190, 192), 0.35, "F")
    for z in (0.55, 0.92):
        tube("Enamel", [P(g + 0.1, 0.5, z), P(g + 1.8, 0.5, z)], 0.021, STEEL, 0.3, 6)
    for s in (g + 0.1, g + 0.95, g + 1.8):
        tube("Enamel", [P(s, 0.5, 0), P(s, 0.5, 0.92)], 0.021, STEEL, 0.3, 6)
    if which == "w":                                   # the Metromover's sign over the doors
        B("Enamel", s0 + 0.4, s1 - 0.2, -0.45, -0.32, 3.38, 3.98, (22, 84, 168), 0.4, "FLRTB")
        F2 = lambda x, y, e: F.p(h * (s0 + s1) / 2 - 0.7 + x, -0.318 + e, y)  # noqa: E731
        letters(lambda x, y, e: F2(x, 3.70 + y, e), F.n, "METROMOVER", 0.13, (250, 250, 250), font="Arial Bold.ttf")
        letters(lambda x, y, e: F2(x, 3.50 + y, e), F.n, "Knight Center Station", 0.11, (250, 250, 250), font="Arial.ttf")
        F.quad("Enamel", h * s1 - 1.6, h * s1 - 0.9, 3.5, 3.86, -0.316, (248, 248, 248), 0.4)


def stair(F, u0, u1, d1, z, n, rise, tread, colour):
    """Steps down from a floor's edge at d1, n risers."""
    for i in range(n):
        zt = z - rise * i
        d = d1 + tread * i
        F.box("Stone", u0, u1, d - 0.02, d, zt - rise, zt, tone(colour, 0.02), 0.25, "F")
        if i < n - 1:
            G.poly("Stone", [F.p(u0, d, zt - rise), F.p(u1, d, zt - rise), F.p(u1, d + tread, zt - rise), F.p(u0, d + tread, zt - rise)], tone(colour, 0.02), 0.25, want=Z)
        for u in (u0, u1):
            F.box("Stone", u - 0.01, u + 0.01, d1 - 0.5, d, zt - rise, zt, colour, 0.25, "LR")


def entrance():
    F = chamfer()
    a, b = HALL_C
    mid = CH / 2
    z0, z1, d = MT.FLOOR, MT.HALL, -3.8
    P = F.p
    white = MT.WHITE
    # floor, soffit with its downlights, side walls
    G.poly("Stone", [P(a, 0.6, z0), P(b, 0.6, z0), P(b, d, z0), P(a, d, z0)], (176, 173, 168), 0.2, want=Z)
    G.poly("Enamel", [P(a, 0.0, z1), P(b, 0.0, z1), P(b, d, z1), P(a, d, z1)], (222, 218, 214), 0.6, want=-Z, shades=[0.85, 0.85, 0.55, 0.55])
    for i in range(6):
        for e in (-0.9, -2.6):
            p = P(a + (b - a) * (i + 0.5) / 6, e, z1 - 0.012)
            G.poly("Neon", [p + np.array([0.11 * math.cos(x), 0.11 * math.sin(x), 0]) for x in np.linspace(0, 2 * PI, 13)[:-1]], (255, 216, 164), 0.5, want=-Z)
    for u, w in ((a, F.t), (b, -F.t)):
        o = w * -0.01
        G.poly("Enamel", [P(u, 0, z0) + o, P(u, d, z0) + o, P(u, d, z1) + o, P(u, 0, z1) + o], (70, 70, 72), 0.8, want=w)
        for i in range(3):
            q0, q1 = d * i / 3, d * (i + 1) / 3
            G.poly("Enamel", [P(u, q0 - 0.006, z0), P(u, q1 + 0.006, z0), P(u, q1 + 0.006, z1), P(u, q0 - 0.006, z1)], tone(white, 0.01), 0.45, want=w,
                   shades=[0.95 - 0.1 * i, 0.85 - 0.1 * i, 0.85 - 0.1 * i, 0.95 - 0.1 * i])
    # the back wall: white panels, the black portal, dark glass at its outer ends
    p0, p1 = mid - 2.36, mid + 2.36
    for u0, u1 in ((a, a + 1.5), (b - 1.5, b)):
        F.glass(u0, u1, z0, 3.6, d, room(True), (52, 64, 70))
        F.box("Enamel", u0, u1, d, d + 0.06, 3.55, 3.66, DARK, 0.4, "FB")
        F.quad("Enamel", u0, u1, 3.66, z1, d, tone(white, 0.01), 0.45, shades=[0.8] * 4)
    zs = [z0 + (z1 - z0) * i / 4 for i in range(5)]
    for u0, u1 in ((a + 1.5, p0), (p1, b - 1.5)):
        F.quad("Enamel", u0, u1, z0, z1, d - 0.02, (90, 90, 92), 0.7)
        for i in range(4):
            for j in range(2):
                q0, q1 = u0 + (u1 - u0) * j / 2, u0 + (u1 - u0) * (j + 1) / 2
                F.quad("Enamel", q0 + 0.006, q1 - 0.006, zs[i] + 0.006, zs[i + 1] - 0.006, d, tone(white, 0.012), 0.45, shades=[0.82] * 4)
    black = (22, 23, 26)
    F.box("Enamel", p0 - 0.10, p1 + 0.10, d - 0.5, d + 0.12, 3.8, 6.5, black, 0.28, "FLRTB")
    F.quad("Enamel", p0, p1, 6.5, z1, d, tone(white, 0.01), 0.45, shades=[0.75] * 4)
    for u0, u1 in ((p0 - 0.10, p0 + 0.05), (p1 - 0.05, p1 + 0.10)):
        F.box("Enamel", u0, u1, d - 0.5, d + 0.12, z0, 3.8, black, 0.28, "FLR")
    # the bank's sign
    F.box("Enamel", p0 + 0.0, p1 - 0.35, d + 0.12, d + 0.20, 4.70, 5.62, (232, 232, 230), 0.4, "FLRTB")
    f = d + 0.205
    m = (p0 + p1 - 0.35) / 2
    letters(lambda x, y, e: P(m + 0.28 + x, f + e, 5.14 + y), F.n, "City National Bank", 0.30, (30, 32, 36), font="Trebuchet MS Bold.ttf", deep=0.03)
    letters(lambda x, y, e: P(m + 0.95 + x, f + e, 4.84 + y), F.n, "Bci FINANCIAL GROUP", 0.15, (30, 32, 36), font="Arial.ttf", deep=0.02)
    logo(lambda x, y, e: P(m - 1.86 + x, f + e, 4.98 + y), F.n, 0.55, deep=0.03)
    # the lobby behind the doors: pale stone, a lit back wall
    e = d - 6.0
    F.quad("Enamel", p0, p1, z0, 3.8, e, (226, 206, 176), 0.6)
    F.box("Enamel", mid - 1.4, mid + 1.4, e + 1.0, e + 1.9, z0, z0 + 1.1, (96, 62, 38), 0.4, "FLRT")
    G.poly("Stone", [P(p0, d, z0), P(p1, d, z0), P(p1, e, z0), P(p0, e, z0)], (206, 196, 180), 0.1, want=Z)
    G.poly("Enamel", [P(p0, d, 3.8), P(p1, d, 3.8), P(p1, e, 3.8), P(p0, e, 3.8)], (244, 232, 212), 0.7, want=-Z)
    for u, w in ((p0, F.t), (p1, -F.t)):
        G.poly("Enamel", [P(u, d, z0), P(u, e, z0), P(u, e, 3.8), P(u, d, 3.8)], (222, 206, 182), 0.6, want=w)
    for i in range(3):
        G.poly("Neon", [P(p0 + 0.7 + 1.25 * i + x, d - 2.4 + y, 3.79) for x, y in ((0, 0), (0.9, 0), (0.9, -0.5), (0, -0.5))], (255, 222, 176), 0.5, want=-Z)
    silver = (188, 190, 193)
    for c in (mid - 1.14, mid + 1.14):
        for u in (c - 0.92, c, c + 0.92):
            F.box("Enamel", u - 0.06, u + 0.06, d - 0.05, d + 0.07, z0, 2.95, silver, 0.3, "FLRK")
        for z, w in ((z0 + 0.12, 0.12), (2.89, 0.07)):
            F.box("Enamel", c - 0.92, c + 0.92, d - 0.05, d + 0.07, z - w, z + w, silver, 0.3, "FTBK")
        for u in (c - 0.13, c + 0.13):
            tube("Enamel", [P(u, d + 0.13, z0 + 0.75), P(u, d + 0.13, z0 + 1.55)], 0.018, silver, 0.22, 6)
    for u in (p0 + 0.05, mid, p1 - 0.05):
        F.box("Enamel", u - 0.03, u + 0.03, d - 0.05, d + 0.05, z0, 3.8, silver, 0.3, "FLR")
    F.box("Enamel", p0, p1, d - 0.05, d + 0.06, 2.96, 3.04, silver, 0.3, "FTB")
    # the two great columns: smooth white drums with one joint
    for c in (mid - 4.05, mid + 4.05):
        o = P(c, -1.0, 0)[:2]
        for q0, q1 in ((z0 + 0.12, 3.86), (3.875, z1)):
            cyl("Enamel", o, 1.0, q0, q1, (230, 226, 222), 0.42, 48, top=False)
        cyl("Enamel", o, 0.985, z0, z1, (96, 96, 96), 0.7, 32, top=False)
        cyl("Enamel", o, 1.02, z0, z0 + 0.12, (150, 150, 150), 0.4, 48)
    # steps, handrails
    stair(F, a + 0.3, b - 0.3, 0.6, z0, 4, 0.15, 0.36, (170, 168, 164))
    for u in (mid + 2.2, mid + 2.32):
        for z in (0.55, 0.92):
            tube("Enamel", [P(u, 0.35, z0 + z), P(u, 0.65, z0 + z), P(u, 1.85, z)], 0.021, STEEL, 0.25, 6)
        for e_, z in ((0.45, z0), (1.80, 0.0)):
            tube("Enamel", [P(u, e_, z), P(u, e_, z + 0.92)], 0.021, STEEL, 0.25, 6)
    # planters of dark green marble before the wings, with the ramps' rails in front
    for u0, u1, s in ((0.4, a + 0.1, 1), (b - 0.1, CH - 0.4, -1)):
        F.box("Marble", u0, u1, 0.25, 2.3, 0, 1.0, MT.MARBLE, 0.2, "FLRTK")
        F.box("Ground", u0 + 0.15, u1 - 0.15, 0.4, 2.15, 1.0, 1.01, (92, 74, 56), 0.95, "T")
        shrubs(F, u0 + 0.35, u1 - 0.35, 0.55, 2.0, 1.0, 0.75, 7)
        r0, r1 = (u1 - 3.8, u1 + 0.6) if s > 0 else (u0 - 0.6, u0 + 3.8)
        for z in (0.5, 0.88):
            hi, lo = (r1, r0) if s > 0 else (r0, r1)
            tube("Enamel", [P(lo, 2.75, z), P(lo + s * 0.5, 2.75, z), P(hi - s * 0.5, 2.75, z + 0.42), P(hi, 2.75, z + 0.42)], 0.021, STEEL, 0.25, 6)
        for t in (0.0, 0.33, 0.66, 1.0):
            u = r0 + (r1 - r0) * t
            g = 0.42 * (t if s > 0 else 1 - t)
            tube("Enamel", [P(u, 2.75, 0), P(u, 2.75, 0.88 + g)], 0.021, STEEL, 0.25, 6)
    # marble base under the wings' glass
    for u0, u1 in ((0, a), (b, CH)):
        F.box("Marble", u0, u1, -0.15, 0.03, 0, 0.34, MT.MARBLE, 0.2, "FT")
    # the tenants' directory, a black slab on the pavement
    D = Face(np.array([69.9, 2.9]), (1, -0.85))
    D.box("Enamel", 0, 1.35, -0.25, 0, 0.05, 2.35, (18, 19, 21), 0.3, "FKLRT")
    for i in range(9):
        D.quad("Enamel", 0.12, 1.22, 2.02 - 0.2 * i, 2.13 - 0.2 * i, 0.003, (44, 46, 50), 0.3)
        letters(lambda x, y, e: D.p(0.62 + x, 0.006 + e, 2.05 - 0.2 * i + y), D.n, ("CITY NATIONAL BANK", "SKY LOBBY  11", "BCI MIAMI", "UBS", "CONFERENCE CENTER", "FITNESS", "METROMOVER", "GARAGE", "LEASING")[i], 0.055, (200, 202, 204), font="Arial.ttf")


# --- Leaves ---------------------------------------------------------------------------------------------------------
GREENS = ((64, 86, 42), (78, 100, 50), (54, 74, 38), (96, 114, 62), (70, 92, 50))


def cards(centres, size, seed, colours=GREENS, up=0.35, fold=1.0):
    """Little bent leaves at the given points."""
    q = np.random.default_rng(seed)
    C = np.asarray(centres, float)
    C, size = C[q.random(len(C)) < 0.58], size * 1.28        # fewer and larger: the game draws every one
    n = len(C)
    N = q.normal(size=(n, 3)) + np.array([0, 0, up * 2])
    N /= np.linalg.norm(N, axis=1)[:, None]
    A = np.cross(N, q.normal(size=(n, 3)))
    A /= np.linalg.norm(A, axis=1)[:, None]
    B = np.cross(N, A)
    s = size * q.uniform(0.7, 1.3, n)[:, None]
    P = np.stack([C - A * s, C - B * s * 0.42, C + A * s, C + B * s * 0.42], 1)
    pick = q.integers(0, len(colours), n)
    raw(P, N, pick, colours)


def raw(P, N, pick, colours, kind="Leaf"):
    """Many quads at once (n, 4, 3), both sides, in one of a few colours each."""
    e = G.d.setdefault(kind, ([], [], [], []))
    lc = np.array([lin(c) + [1.0] for c in colours])
    T = P[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    face = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    flip = (np.einsum("ij,ij->i", face, N) < 0)
    order = np.where(np.repeat(flip, 6)[:, None], P[:, [0, 2, 1, 0, 3, 2]].reshape(-1, 3), T)
    back = np.where(np.repeat(flip, 6)[:, None], T, P[:, [0, 2, 1, 0, 3, 2]].reshape(-1, 3))
    NN, CC = np.repeat(N, 6, 0), np.repeat(lc[pick], 6, 0)
    for pts, nn in ((order, NN), (back, -NN)):
        e[0].extend(pts + nn * 0.0008)
        e[1].extend(nn)
        e[2].extend(CC)
        e[3].extend(pts[:, :2])


def hedge(lo, hi, seed, density=260, size=0.085, round_=False):
    """A clipped hedge: a dark core and leaves over its faces."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    q = np.random.default_rng(seed)
    c, r = (lo + hi) / 2, (hi - lo) / 2
    if round_:
        cyl("Leaf", c[:2], r[0] * 0.94, lo[2], hi[2] - 0.05, (30, 46, 22), 1.0, 16)
        m = int(density * (2 * PI * r[0] * (hi[2] - lo[2]) + PI * r[0] ** 2))
        t, side_ = q.uniform(0, 2 * PI, m), q.random(m) < 0.62
        rr = np.where(side_, r[0], r[0] * np.sqrt(q.random(m)))
        z = np.where(side_, q.uniform(lo[2], hi[2], m), hi[2])
        pts = np.stack([c[0] + rr * np.cos(t), c[1] + rr * np.sin(t), z], 1)
    else:
        box("Leaf", lo + [0.05, 0.05, 0], hi - 0.05, (30, 46, 22), 1.0, "xXyYZ")
        d = hi - lo
        areas = np.array([d[1] * d[2], d[1] * d[2], d[0] * d[2], d[0] * d[2], d[0] * d[1]])
        m = int(density * areas.sum())
        f = q.choice(5, m, p=areas / areas.sum())
        pts = lo + q.random((m, 3)) * d
        pts[f == 0, 0], pts[f == 1, 0], pts[f == 2, 1], pts[f == 3, 1], pts[f == 4, 2] = lo[0], hi[0], lo[1], hi[1], hi[2]
    cards(pts + q.normal(size=pts.shape) * 0.02, size, seed + 1)


def shrubs(F, u0, u1, d0, d1, z, h, seed):
    """Loose low planting on a bed."""
    q = np.random.default_rng(seed)
    area = (u1 - u0) * (d1 - d0)
    pts = []
    for _ in range(int(area * 4.5) + 1):
        c = F.p(q.uniform(u0, u1), q.uniform(d0, d1), z + h * q.uniform(0.35, 0.6))
        pts.append(c + q.normal(size=(90, 3)) * np.array([0.24, 0.24, h * 0.27]))
    pts = np.concatenate(pts)
    pts[:, 2] = np.maximum(pts[:, 2], z + 0.03)
    along, out = (pts - F.o) @ F.t, (pts - F.o) @ F.n
    pts = pts[(along > u0 - 0.2) & (along < u1 + 0.15) & (out > d0 - 0.2)]
    cards(pts, 0.075, seed + 3, up=0.5)


def royal_palm(x, y, height, seed, z=0.0, crown=17, size=1.0):
    """A royal palm: a pale bole swelling at its middle, a green crownshaft, arching feathery fronds."""
    q = random.Random(seed)
    t = np.linspace(0, 1, 12)
    lean = np.array([q.uniform(-.03, .03), q.uniform(-.03, .03), 1.0])
    path = np.array([x, y, z]) + lean * (height * t)[:, None]
    r = size * .20 * (1.0 + .28 * np.sin(PI * np.clip(t * 1.15, 0, 1)) - .34 * t + .30 * np.exp(-t * 20))
    n = int(height / .30)                               # ring by ring, each a little darker or paler
    for k in range(n):
        f0, f1 = k / n, (k + 1) / n
        pp = [path[0] + (path[-1] - path[0]) * f for f in (f0, f0 + .85 / n, f1)]
        rr = [float(np.interp(f, t, r)) for f in (f0, f0 + .85 / n, f1)]
        rr[0] -= .006
        tube("Enamel", pp, rr, tone((156, 149, 140), 0.05 + (0.10 if q.random() < .15 else 0)), .92, 12, True)
    top = path[-1].copy()
    tube("Leaf", [top, top + Z * .7, top + Z * 1.4], [r[-1] * 1.12, r[-1] * 1.05, r[-1] * .45], (116, 140, 70), 1.0, 12)
    top = top + Z * 1.25
    quads, cols = [], []
    for i in range(crown):
        a = 2 * PI * i * .382 + q.uniform(-.2, .2)
        f = i / crown
        lift = 1.30 - 1.60 * f + q.uniform(-.1, .1)
        L = 3.3 * size * q.uniform(.88, 1.1) * (1 - .25 * (f < .12))
        da = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 13)
        spine = top + np.outer(L * (s * (.55 + .4 * f) + .06 * s * s), da) + np.outer(L * (lift * s - (.62 + .25 * f) * s ** 2.1), Z)
        tube("Leaf", spine, list(.026 * (1 - .8 * s)), (122, 134, 70), 1.0, 4)
        across = np.cross(da, Z)
        for j in range(1, 12):
            along = spine[j + 1] - spine[j]
            along = along / np.linalg.norm(along)
            for sg in (-1, 1):
                for m in range(2):
                    b = spine[j] + (spine[j + 1] - spine[j]) * m / 2
                    ll = L * .28 * math.sin(PI * min(1, (j + m / 2) / 12.6) ** .75) + .06
                    droop = q.uniform(-.55, .12) * ll
                    mid = b + (across * sg * .78 + along * .5) * ll * .55 + Z * droop * .3
                    tip = b + (across * sg * .78 + along * .5) * ll + Z * droop
                    w = along * .060
                    quads.append([b - w * .6, b + w * .6, mid + w, mid - w])
                    quads.append([mid - w, mid + w, tip + w * .1, tip - w * .1])
                    cols += [q.randrange(4)] * 2
    P = np.array(quads)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    n *= np.where(n[:, 2:] < 0, -1, 1)
    raw(P, n, np.array(cols), ((76, 108, 44), (92, 122, 50), (62, 92, 40), (110, 134, 60)))


# --- The garage and the podium -----------------------------------------------------------------------------------------
TE = MT.CX - MT.R[3]                                   # the tower's east end on the street, x
TS = MT.CY + MT.R[3]                                   # its south end, y


def garage_ring():
    r = 3.6
    arc = [(MT.GX - r + r * math.sin(t), MT.GD - r + r * math.cos(t)) for t in np.linspace(0, PI / 2, 7)]
    P = [(TE + 1.0, MT.GY + 6.5), (TE - 5.5, MT.GY), (0.0, MT.GY), (0.0, MT.GD)] + arc + [(MT.GX, TS + 5.3), (MT.GX - 6.4, TS - 1.1)]
    tags = ["nd", "n", "e", "s"] + ["r"] * 6 + ["w", "wd"]
    R = Ring([(MT.CX - p[0], p[1] - MT.CY) for p in P], tags, closed=False)
    if R.n[2] @ np.array([-1.0, 0.0]) < 0:
        R.n = [-n for n in R.n]
        R.mitre = [-m for m in R.mitre]
    return R


def louvre_z(k):
    return 0.38 + MT.PITCH * k, 1.50 + MT.PITCH * k


N_DOOR = (0.8, 16.9)                                   # the car entrance and shop posters, x
S_OPEN = (7.8, 40.0)                                   # the station's side, x
S_GATE = (25.7, 45.4)
W_TRACK = (59.6, 65.9)                                 # where the Metromover goes in, y


def garage_voids(tag, ring, i, k, above):
    a, b = ring.P[i], ring.P[i + 1]

    def fr(axis, lo, hi):
        f = sorted((v - a[axis]) / (b[axis] - a[axis]) for v in (lo, hi))
        return [(max(0.0, f[0]), min(1.0, f[1]))]
    if tag == "n" and (k < 1 or (k == 1 and not above)):
        return fr(0, *N_DOOR)
    if tag == "s":
        if (k == 8) or (above and k in (7, 8)):
            return fr(0, *S_OPEN)
        if k == 0 or (k == 1 and not above):
            return fr(0, *S_GATE)
    if tag == "w" and ((7 <= k <= 9) or (above and 6 <= k <= 9)):
        return fr(1, *W_TRACK)
    return []


def garage():
    R = garage_ring()
    prof = []
    m = 12
    for k in range(19):
        z0, z1 = louvre_z(k)
        h = (z1 - z0) / m
        for i, tag in enumerate(R.tags):
            L = R.length(i)
            vs = garage_voids(tag, R, i, k, False)
            f = sorted({0.0, 1.0, *[q for v in vs for q in v]})
            n = v3(R.n[i], 0)
            for a, b in zip(f[:-1], f[1:]):
                if any(p - 1e-6 <= a and b <= q + 1e-6 for p, q in vs):
                    continue
                q = lambda g, d, z: v3(R.at(i, g, d), z)  # noqa: E731
                parts = max(1, round((b - a) * L / 4.57))
                for s in range(parts):
                    p0, p1 = a + (b - a) * s / parts, a + (b - a) * (s + 1) / parts
                    c = tone(MT.LOUVRE, 0.025)
                    for j in range(m):
                        z = z0 + h * j
                        G.poly("Enamel", [q(p0, 0.075, z), q(p1, 0.075, z), q(p1, 0.038, z + h * 0.74), q(p0, 0.038, z + h * 0.74)], c, 0.42, want=n)
                        G.poly("Enamel", [q(p0, 0.038, z + h * 0.74), q(p1, 0.038, z + h * 0.74), q(p1, 0.075, z + h), q(p0, 0.075, z + h)], c, 0.6, want=n - Z, shades=[0.6] * 4)
                    G.poly("Enamel", [q(p0, -0.15, z1), q(p1, -0.15, z1), q(p1, 0.075, z1), q(p0, 0.075, z1)], c, 0.5, want=Z)
                    G.poly("Enamel", [q(p0, -0.15, z0), q(p1, -0.15, z0), q(p1, 0.075, z0), q(p0, 0.075, z0)], c, 0.5, want=-Z, shades=[0.5] * 4)
                    if 0 < p0 < 1:                     # the joint between lengths
                        e = 0.02 / L
                        G.poly("Enamel", [q(p0 - e, 0.08, z0), q(p0 + e, 0.08, z0), q(p0 + e, 0.08, z1), q(p0 - e, 0.08, z1)], (120, 118, 116), 0.6, want=n)
            # the glass between
            if k == 18:
                continue
            vs = garage_voids(tag, R, i, k, True)
            f = sorted({0.0, 1.0, *[g for v in vs for g in v]})
            zt = louvre_z(k + 1)[0]
            for a, b in zip(f[:-1], f[1:]):
                if any(p - 1e-6 <= a and b <= g + 1e-6 for p, g in vs):
                    continue
                parts = max(1, round((b - a) * L / 2.3))
                t = np.array([-n[1], n[0], 0.0])
                for s in range(parts):
                    p0, p1 = a + (b - a) * s / parts, a + (b - a) * (s + 1) / parts
                    nn = n + t * RNG.gauss(0, 0.010) + Z * RNG.gauss(0, 0.010)
                    q = lambda g, d, z: v3(R.at(i, g, d), z)  # noqa: E731
                    w = (p1 - p0) * L
                    G.poly("Curtain", [q(p0, -0.12, z1), q(p1, -0.12, z1), q(p1, -0.12, zt), q(p0, -0.12, zt)], tone((62, 78, 88), 0.05), room(RNG.random() < 0.015), want=n,
                           normals=[nn / np.linalg.norm(nn)] * 4, uv=[(0, 1.4), (w, 1.4), (w, 2.7), (0, 2.7)])
                    if p0 > 0:
                        e = 0.02 / L
                        G.poly("Enamel", [q(p0 - e, -0.10, z1), q(p0 + e, -0.10, z1), q(p0 + e, -0.10, zt), q(p0 - e, -0.10, zt)], (34, 36, 40), 0.6, want=n)
    # the base and the coping
    zc = louvre_z(18)[1]
    for i, tag in enumerate(R.tags):
        n = v3(R.n[i], 0)
        q = lambda g, d, z: v3(R.at(i, g, d), z)  # noqa: E731
        vs = garage_voids(tag, R, i, 0, False)
        f = sorted({0.0, 1.0, *[g for v in vs for g in v]})
        for a, b in zip(f[:-1], f[1:]):
            if any(p - 1e-6 <= a and b <= g + 1e-6 for p, g in vs):
                continue
            G.poly("Marble", [q(a, -0.02, 0), q(b, -0.02, 0), q(b, -0.02, 0.38), q(a, -0.02, 0.38)], MT.MARBLE, 0.2, want=n)
        for z0, z1, d0, d1 in ((zc, MT.TERRACE_TOP, 0.05, 0.05), ):
            G.poly("Enamel", [q(0, d0, z0), q(1, d0, z0), q(1, d1, z1), q(0, d1, z1)], tone(MT.WHITE), 0.45, want=n)
            G.poly("Enamel", [q(0, d1, z1), q(1, d1, z1), q(1, -0.45, z1), q(0, -0.45, z1)], tone(MT.WHITE), 0.45, want=Z)
            G.poly("Enamel", [q(0, -0.45, MT.TERRACE), q(1, -0.45, MT.TERRACE), q(1, -0.45, z1), q(0, -0.45, z1)], tone(MT.WHITE), 0.6, want=-n)
    car_entrance()
    station_side()
    south_gate()
    track_opening()
    ubs()
    # the dark slots where its slanting ends meet the tower
    print("GARAGE", G.tris())


def poster(F, u0, u1, z0, z1, d, seed):
    """A leasing poster: a photograph's worth of coloured blocks over a caption."""
    q = random.Random(seed)
    pal = ((74, 46, 110), (30, 60, 120), (214, 120, 60), (40, 140, 150), (226, 200, 150), (180, 60, 90))
    F.quad("Enamel", u0, u1, z0, z1, d, pal[seed % 3], 0.5)
    w, h = u1 - u0, z1 - z0
    for _ in range(9):
        a, b = q.uniform(0.05, 0.7), q.uniform(0.32, 0.8)
        F.quad("Enamel", u0 + w * a, u0 + w * min(0.95, a + q.uniform(0.1, 0.3)), z0 + h * b, z0 + h * min(0.95, b + q.uniform(0.06, 0.25)), d + 0.002 + 0.0006 * _, tone(pal[q.randrange(6)], 0.15), 0.5)
    letters(lambda x, y, e: F.p((u0 + u1) / 2 + x, d + 0.012, z0 + h * 0.13 + y), F.n, ("STREET LEVEL", "RETAIL FOR LEASE", "THE HEART OF DOWNTOWN")[seed % 3], min(h * 0.07, 0.066 * w), (250, 250, 250), font="Arial Bold.ttf")


def car_entrance():
    """SE 2nd Street: three lanes, clearance bars, the shop posters beside them."""
    F = Face((0.0, MT.GY), (1, 0))
    P = F.p
    a, b = N_DOOR
    zt = louvre_z(1)[1] + 0.0                          # the glass strip over it starts here
    split = 12.4
    deep = -22.0
    concrete = (150, 148, 144)
    G.poly("Stucco", [P(a, 0.0, 0.02), P(split, 0.0, 0.02), P(split, deep, 0.02), P(a, deep, 0.02)], (96, 95, 93), 0.5, want=Z)
    G.poly("Stucco", [P(a, 0.0, zt), P(b, 0.0, zt), P(b, deep, zt), P(a, deep, zt)], concrete, 0.5, want=-Z, shades=[0.6, 0.6, 0.35, 0.35])
    F.quad("Stucco", a, split, 0.02, zt, deep, concrete, 0.6, shades=[0.35] * 4)
    for u, w in ((a, F.t), (split, -F.t)):
        G.poly("Stucco", [P(u, 0, 0), P(u, deep, 0), P(u, deep, zt), P(u, 0, zt)], (188, 186, 182), 0.5, want=w, shades=[0.95, 0.4, 0.4, 0.95])
    for u in (4.6, 8.6):
        for d in (-2.2, -10.0, -17.0):
            cyl("Stucco", P(u, d, 0)[:2], 0.38, 0, zt, (186, 184, 180), 0.45, 18, top=False)
    for u in (2.6, 6.6, 10.6):                         # strip lamps, clearance bars, lane signs, gates
        for d in (-3.0, -9.0, -15.0):
            F.box("Neon", u - 0.09, u + 0.09, d - 1.2, d, zt - 0.10, zt - 0.04, (236, 240, 255), 0.5, "FLRB")
    for u, word in ((2.7, "ENTER"), (6.7, "EXIT"), (10.7, "EXIT")):
        for s in (-1.1, 1.1):
            tube("Enamel", [P(u + s, -0.25, zt), P(u + s, -0.25, 2.42)], 0.012, DARK, 0.5, 4)
        F.box("Enamel", u - 1.35, u + 1.35, -0.32, -0.18, 2.22, 2.42, (238, 190, 24), 0.45, "FKLRTB")
        letters(lambda x, y, e: P(u + x, -0.175, 2.27 + y), F.n, "CLEARANCE 6'-8\"", 0.09, (20, 20, 20), font="Arial Bold.ttf")
        F.box("Enamel", u - 0.95, u + 0.95, -0.40, -0.30, 2.62, 2.98, (30, 30, 32), 0.4, "FKLRTB")
        letters(lambda x, y, e: P(u + x, -0.295, 2.70 + y), F.n, word, 0.21, (255, 90, 70) if word == "EXIT" else (250, 250, 250), "Neon", 0.5, "Arial Bold.ttf")
        G.poly("Stucco", [P(u - 0.10, 0.0 - 1.2, 0.03), P(u + 0.10, -1.2, 0.03), P(u + 0.10, -2.6, 0.03), P(u - 0.10, -2.6, 0.03)], (226, 226, 222), 0.5, want=Z)
        G.poly("Stucco", [P(u - 0.35, -2.6, 0.03), P(u + 0.35, -2.6, 0.03), P(u, -3.3, 0.03)], (226, 226, 222), 0.5, want=Z)
    for u in (4.6, 8.6, 12.0, 1.1):                    # islands, bollards, ticket machines
        F.box("Stucco", u - 0.35, u + 0.35, -6.5, -0.2, 0.02, 0.17, (222, 178, 44), 0.5, "FLR")
        F.box("Stucco", u - 0.35, u + 0.35, -6.5, -0.2, 0.02, 0.17, (168, 165, 158), 0.5, "T")
        cyl("Enamel", P(u, -0.45, 0)[:2], 0.08, 0.17, 1.15, (240, 196, 30), 0.45, 12)
        if u in (4.6, 8.6):
            F.box("Enamel", u - 0.20, u + 0.20, -4.3, -3.9, 0.17, 1.5, (222, 214, 60), 0.4, "FKLRT")
            tube("Enamel", [P(u, -4.6, 1.0), P(u + 2.9, -4.6, 1.0)], 0.035, (240, 240, 238), 0.4, 6)
    # the shop posters
    F.box("Enamel", split, b, -0.2, -0.05, 0, zt, (228, 228, 226), 0.45, "FLR")
    poster(F, split + 1.75, split + 3.05, 0.55, 2.95, -0.045, 1)
    F.quad("Enamel", split + 0.15, split + 1.6, 0.55, 2.95, -0.045, (24, 52, 120), 0.45)
    letters(lambda x, y, e: P(split + 0.87 + x, -0.04, 2.05 + y), F.n, "P", 0.55, (250, 250, 250), font="Arial Bold.ttf")
    letters(lambda x, y, e: P(split + 0.87 + x, -0.04, 1.62 + y), F.n, "PARKING", 0.14, (250, 250, 250), font="Arial Bold.ttf")
    poster(F, split + 3.15, b - 0.1, 0.55, 2.95, -0.045, 2)
    # the round blue P, standing out over the lanes
    c = P(7.7, 0.95, 0)
    disc = lambda s: [(c[0] + s * 0.07, c[1] + 0.5 * math.cos(t), 4.9 + 0.5 * math.sin(t)) for t in np.linspace(0, 2 * PI, 29)[:-1]]  # noqa: E731
    for s in (-1, 1):
        G.poly("Neon", disc(s), (24, 70, 190), 0.5, want=(s, 0, 0))
        S = Face((c[0] + s * 0.075, c[1]), (0, s))
        letters(lambda x, y, e: S.p(x, 0.0, 4.64 + y), S.n, "P", 0.52, (252, 252, 252), "Neon", 0.5, "Arial Bold.ttf")
    ring = [(c[1] + 0.5 * math.cos(t), 4.9 + 0.5 * math.sin(t)) for t in np.linspace(0, 2 * PI, 29)]
    for (y0, z0), (y1, z1) in zip(ring[:-1], ring[1:]):
        G.poly("Enamel", [(c[0] - 0.07, y0, z0), (c[0] + 0.07, y0, z0), (c[0] + 0.07, y1, z1), (c[0] - 0.07, y1, z1)], (210, 212, 214), 0.35, want=(0, y0 - c[1], z0 - 4.9))
    tube("Enamel", [P(7.7, 0.0, 4.9), P(7.7, 0.45, 4.9)], 0.05, STEEL, 0.35, 6)
    # the blue garage sign on its post
    S = Face((15.2, -3.2), (1, 0.12))
    tube("Enamel", [S.p(0.6, 0, 0), S.p(0.6, 0, 3.7)], 0.045, (150, 152, 154), 0.4, 8)
    S.box("Enamel", 0.0, 1.2, 0.05, 0.09, 2.2, 3.6, (24, 52, 130), 0.45, "FKLRTB")
    for z, s in ((3.22, "Convention/"), (3.02, "Knight Center"), (2.82, "Garage")):
        letters(lambda x, y, e: S.p(0.6 + x, 0.094, z + y), S.n, s, 0.115, (250, 250, 250), font="Arial Bold.ttf")
    S.quad("Enamel", 0.06, 1.14, 2.26, 2.62, 0.094, (238, 140, 40), 0.45)


def station_side():
    """The Metromover station's open side in the south face."""
    F = Face((MT.GX, MT.GD), (-1, 0))
    P = F.p
    a, b = MT.GX - S_OPEN[1], MT.GX - S_OPEN[0]
    z0, z1, d = louvre_z(7)[1], louvre_z(9)[0], -2.4
    G.poly("Stucco", [P(a, 0, z0), P(b, 0, z0), P(b, d, z0), P(a, d, z0)], (168, 160, 150), 0.4, want=Z)
    G.poly("Enamel", [P(a, 0, z1), P(b, 0, z1), P(b, d, z1), P(a, d, z1)], (196, 178, 158), 0.6, want=-Z, shades=[0.8] * 4)
    for u, w in ((a, F.t), (b, -F.t)):
        G.poly("Enamel", [P(u, 0, z0), P(u, d, z0), P(u, d, z1), P(u, 0, z1)], (214, 210, 204), 0.5, want=w)
    n = 14
    for i in range(n):
        u0, u1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        F.quad("Enamel", u0 + 0.01, u1 - 0.01, z0, z1 - 0.9, d, tone((214, 96, 40), 0.05), 0.45)
        F.quad("Enamel", u0 + 0.01, u1 - 0.01, z1 - 0.88, z1, d, tone((232, 150, 70), 0.04), 0.45)
        F.quad("Neon", u0 + 0.3, u1 - 0.3, z1 - 0.95, z1 - 0.88, d + 0.02, (255, 190, 110), 0.5)
    for z in (0.45, 0.8, 1.1):
        tube("Enamel", [P(a, -0.12, z0 + z), P(b, -0.12, z0 + z)], 0.022, STEEL, 0.3, 6)
    for i in range(18):
        u = a + (b - a) * i / 17
        tube("Enamel", [P(u, -0.12, z0), P(u, -0.12, z0 + 1.1)], 0.022, STEEL, 0.3, 6)


def south_gate():
    F = Face((MT.GX, MT.GD), (-1, 0))
    P = F.p
    a, b = MT.GX - S_GATE[1], MT.GX - S_GATE[0]
    zt, d = louvre_z(1)[1], -8.0
    G.poly("Stucco", [P(a, 0, 0.02), P(b, 0, 0.02), P(b, d, 0.02), P(a, d, 0.02)], (96, 95, 93), 0.5, want=Z)
    G.poly("Stucco", [P(a, 0, zt), P(b, 0, zt), P(b, d, zt), P(a, d, zt)], (150, 148, 144), 0.5, want=-Z, shades=[0.6, 0.6, 0.35, 0.35])
    F.quad("Stucco", a, b, 0, zt, d, (150, 148, 144), 0.6, shades=[0.35] * 4)
    for u, w in ((a, F.t), (b, -F.t)):
        G.poly("Stucco", [P(u, 0, 0), P(u, d, 0), P(u, d, zt), P(u, 0, zt)], (188, 186, 182), 0.5, want=w, shades=[0.95, 0.5, 0.5, 0.95])
    for u in (a + 0.3, a + 5.4, a + 5.9, b - 5.4, b - 0.3):
        F.box("Enamel", u - 0.11, u + 0.11, -0.3, -0.05, 0, zt, (238, 190, 24), 0.45, "FLR")
    for u in (a + 2.9, b - 2.9):
        F.box("Neon", u - 1.2, u + 1.2, -3.1, -2.9, zt - 0.1, zt - 0.04, (236, 240, 255), 0.5, "FLRB")


def track_opening():
    """The west face's opening for the inner loop."""
    F = Face((MT.GX, 0.0), (0, 1))
    P = F.p
    a, b = W_TRACK
    z0, z1, d = louvre_z(6)[1], louvre_z(10)[0], -9.0
    G.poly("Stucco", [P(a, 0, z0), P(b, 0, z0), P(b, d, z0), P(a, d, z0)], (150, 148, 142), 0.5, want=Z)
    G.poly("Stucco", [P(a, 0, z1), P(b, 0, z1), P(b, d, z1), P(a, d, z1)], (190, 186, 180), 0.5, want=-Z, shades=[0.7, 0.7, 0.3, 0.3])
    F.quad("Stucco", a, b, z0, z1, d, (120, 118, 114), 0.6, shades=[0.3] * 4)
    for u, w in ((a, F.t), (b, -F.t)):
        G.poly("Stucco", [P(u, 0, z0), P(u, d, z0), P(u, d, z1), P(u, 0, z1)], (206, 202, 196), 0.45, want=w, shades=[0.95, 0.35, 0.35, 0.95])
    for y in (1.2, 3.0, 4.8):
        F.box("Neon", a + y - 0.08, a + y + 0.08, -6.0, -2.5, z1 - 0.12, z1 - 0.05, (255, 236, 200), 0.5, "FLRB")


def ubs():
    F = Face((MT.GX, 0.0), (0, 1))
    z = louvre_z(0)[1]
    letters(lambda x, y, d: F.p(TS + 8.6 + x, -0.115 + d, z + 0.18 + y), F.n, "UBS", 0.42, (246, 246, 246), "Neon", 0.5, "Times New Roman Bold.ttf", 0.03)


def podium():
    """Floors 11 to 13 over the garage: the sky lobby, its grey roof, and the terrace's glass front."""
    zt, zr = MT.PODIUM_TOP, MT.PODIUM
    (dx0, dy0), (dx1, dy1) = MT.DIAG
    w1 = (73.2, dy0 + (dy1 - dy0) * 73.2 / 74.4)
    P = [(TE + 1.0, MT.GY + 6.5), (TE - 5.5, MT.GY), (dx0, MT.GY), (dx0, dy0), w1, (MT.GX - 0.3, 58.4), (MT.GX - 0.3, TS + 2.6), (MT.GX - 3.4, TS - 0.5)]
    tags = ["nd", "n", "e", "diag", "s", "w", "wd"]
    R = Ring([(MT.CX - p[0], p[1] - MT.CY) for p in P], tags, closed=False)
    if R.n[2] @ np.array([-1.0, 0.0]) < 0:
        R.n, R.mitre = [-n for n in R.n], [-m for m in R.mitre]
    b1, b2 = (38.95, 39.70), (zt - 0.78, zt)
    for i, tag in enumerate(tags):
        L = R.length(i)
        n = max(1, round(L / 4.4))
        z0 = MT.TERRACE if tag in ("diag", "s", "w") else MT.TERRACE_TOP
        for j in range(n):
            a, b = j / n, (j + 1) / n
            for lo, hi in (b1, b2):
                sweep(R, i, a, b, band_profile(lo, hi), tone(MT.WHITE), 0.42, dirt=0.05)
        q = lambda f, d, z: v3(R.at(i, f, d), z)  # noqa: E731
        nn = v3(R.n[i], 0)
        for lo, hi in ((b1[0], b1[1]), (b2[0], b2[1])):
            G.poly("Enamel", [q(0, -0.02, lo), q(1, -0.02, lo), q(1, -0.02, hi), q(0, -0.02, hi)], (70, 70, 72), 0.8, want=nn)
        m = max(1, round(L / 1.5))
        t = np.array([-nn[1], nn[0], 0.0])
        for z_0, z_1, c, lit, step in ((z0, b1[0], MT.TEAL, 0.72, 1), (b1[1], b2[0], MT.GLASS, 0.2, 2)):
            for j in range(0, m, step):
                a, b = j / m, min(1, (j + step) / m)
                jn = nn + t * RNG.gauss(0, 0.01) + Z * RNG.gauss(0, 0.01)
                w = (b - a) * L
                G.poly("Curtain", [q(a, -0.14, z_0), q(b, -0.14, z_0), q(b, -0.14, z_1), q(a, -0.14, z_1)], tone(c, 0.04), room(RNG.random() < lit), want=nn,
                       normals=[jn / np.linalg.norm(jn)] * 4, uv=[(0, 0.9), (w, 0.9), (w, 3.05), (0, 3.05)])
                e = 0.035 / L
                if z_0 == z0:
                    G.poly("Enamel", [q(a - e, -0.06, z_0), q(a + e, -0.06, z_0), q(a + e, -0.06, z_1), q(a - e, -0.06, z_1)], (206, 208, 208), 0.35, want=nn)
        ca, cb = q(0, 0.03, zt), q(1, 0.03, zt)
        G.poly("Enamel", [ca, cb, q(1, -0.5, zt), q(0, -0.5, zt)], tone(MT.WHITE), 0.45, want=Z)
        G.poly("Enamel", [q(0, -0.5, zr), q(1, -0.5, zr), q(1, -0.5, zt), q(0, -0.5, zt)], tone(MT.WHITE), 0.6, want=-nn, shades=[0.8, 0.8, 1, 1])
    roof_c = (150, 146, 138)
    deck = [P[1], P[2], P[3], P[4], P[5], P[6], (66.0, 48.0), (46.0, 36.0), (30.0, 14.0)]
    flat("Stucco", deck, zr, roof_c, 0.6)
    # the white skylight, a few vents
    S = Face((19.6, 14.1), (-0.40, 0.92))
    box("Enamel", (17.3, 14.3, zr), (19.3, 19.2, zr + 1.1), (232, 231, 228), 0.4, "xXyYZ")
    for x, y in ((6.0, 6.0), (10.0, 20.0), (4.0, 15.0), (14.0, 9.0), (25.0, 29.0)):
        cyl("Enamel", (x, y), 0.2, zr, zr + 0.5, (170, 170, 168), 0.6, 10)


def clip(poly, region):
    """A convex polygon cut to a convex region (both anticlockwise or not)."""
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(region, region[1:] + region[:1]))
    out = [np.array(p, float) for p in poly]
    for p, q in zip(region, region[1:] + region[:1]):
        e = np.array(q, float) - p
        n = np.array([-e[1], e[0]]) * (1 if a > 0 else -1)
        got = []
        for i, c in enumerate(out):
            d = out[i - 1]
            sc, sd = (c - p) @ n, (d - p) @ n
            if (sc >= 0) != (sd >= 0):
                got.append(d + (c - d) * sd / (sd - sc))
            if sc >= 0:
                got.append(c)
        out = got
        if len(out) < 3:
            return []
    return out


def pavers(region, z, size, angle, colour, spread=0.07, alpha=0.25, kind="Stone", joint=0.005, seed=1, skip=None):
    """Square slabs at an angle over a convex region, on dark joints."""
    xs, ys = [p[0] for p in region], [p[1] for p in region]
    c, s = math.cos(angle), math.sin(angle)
    r = max(max(xs) - min(xs), max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    if skip:
        flat("Stucco", region, z - 0.006, (104, 102, 98), 0.7)
    lo = lambda v: int(math.floor(v / size))  # noqa: E731
    q0 = [(x * c + y * s, -x * s + y * c) for x, y in region]
    for i in range(lo(min(p[0] for p in q0)), lo(max(p[0] for p in q0)) + 1):
        for j in range(lo(min(p[1] for p in q0)), lo(max(p[1] for p in q0)) + 1):
            if not skip:                               # its bed, cut as the slabs are: the game's sidewalks climb (climb())
                bed = clip([(x * c - y * s, x * s + y * c) for x, y in (((i + a) * size, (j + b) * size) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)))], region)
                if len(bed) >= 3:
                    G.poly("Stucco", [v3(p, z - 0.006) for p in bed], (104, 102, 98), 0.7, want=Z)
            g = joint
            sq = [((i + a) * size + (g if a == 0 else -g), (j + b) * size + (g if b == 0 else -g)) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            pts = clip([(x * c - y * s, x * s + y * c) for x, y in sq], region)
            if len(pts) < 3 or (skip and skip(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))):
                continue
            rnd = random.Random(i * 7919 + j * 104729 + seed)
            f = 1 + rnd.uniform(-spread, spread) - (0.10 if rnd.random() < 0.05 else 0)
            G.poly(kind, [v3(p, z) for p in pts], tuple(int(v * f) for v in colour), alpha, want=Z,
                   shades=[1 - 0.05 * rnd.random() for _ in pts])


def terrace():
    """The 11th floor's sky terrace: pale pavers, the pool with its planted island, standing stones, trees."""
    z = MT.TERRACE
    (cx, cy), r = MT.POOL
    (x0, y0), (x1, y1) = MT.DIAG
    line = lambda x: y0 + (y1 - y0) * x / x1  # noqa: E731
    base = [(0.45, line(0.45)), (0.45, MT.GD - 0.45), (71.3, MT.GD - 0.45), (MT.GX - 0.45, 70.9), (MT.GX - 0.45, line(74.0))]
    # the pool: a round basin cut by the podium's front, its west side a stepped planted bank
    arc = []
    for a in np.linspace(math.radians(-124), math.radians(90), 48):
        arc.append((cx - r * math.cos(a + 0) if False else cx + r * math.sin(-a - PI / 2) * -1 if False else cx - r * math.cos(a), cy + r * math.sin(a)))
    arc = [p for p in arc if p[1] > line(p[0]) + 1.0]
    bank = [(31.0, 59.0), (31.0, 56.0), (35.5, 55.0), (35.5, 51.5), (40.0, 51.0)]
    pool = arc + bank + [(41.0, line(41.0) + 1.0)]
    first = pool[0]
    pool[0] = (first[0], line(first[0]) + 1.0)
    for sgn in (0,):
        R = Ring([(MT.CX - p[0], p[1] - MT.CY) for p in pool], ["p"] * len(pool))
        inner = [R.at(i, 0, -0.45) for i in range(len(pool))]
        outer = [R.at(i, 0, 0.35) for i in range(len(pool))]
    m = len(pool)
    for i in range(m):
        j = (i + 1) % m
        n = v3(R.n[i], 0)
        G.poly("Stone", [v3(outer[i], z + 0.42), v3(outer[j], z + 0.42), v3(inner[j], z + 0.42), v3(inner[i], z + 0.42)], tone((214, 206, 194), 0.02), 0.2, want=Z)
        G.poly("Stone", [v3(outer[i], z), v3(outer[j], z), v3(outer[j], z + 0.42), v3(outer[i], z + 0.42)], (204, 196, 184), 0.3, want=n)
        G.poly("Tile", [v3(inner[i], z), v3(inner[j], z), v3(inner[j], z + 0.42), v3(inner[i], z + 0.42)], (150, 206, 226), 0.3, want=-n)
    flat("Curtain", inner, z + 0.34, (96, 178, 206), 0.02)
    for t in (3.2, 3.6):                               # the ring on its floor
        pass
    # the terrace's floor, slab by slab, clear of the pool
    rim = [tuple(p) for p in inner]
    c2 = lambda x, y: inside((x, y), rim)  # noqa: E731
    pavers(base, z + 0.02, 1.0, 0.0, (206, 198, 186), 0.05, 0.3, "Stone", 0.005, 7, c2)
    # the planted island, its palms
    isl = [(29.5 + 4.2 * math.cos(t) * (1 + 0.15 * math.sin(3 * t)), 51.0 + 2.7 * math.sin(t)) for t in np.linspace(0, 2 * PI, 25)[:-1]]
    prism("Stone", isl, z + 0.1, z + 0.62, (150, 140, 124), 0.5, top=False)
    flat("Ground", isl, z + 0.6, (92, 74, 56), 0.95)
    q = np.random.default_rng(4)
    pts = []
    for _ in range(26):
        a, f = q.uniform(0, 2 * PI), math.sqrt(q.random())
        c = np.array([29.5 + 3.7 * f * math.cos(a), 51.0 + 2.2 * f * math.sin(a), z + 1.05])
        pts.append(c + q.normal(size=(120, 3)) * [0.42, 0.42, 0.24])
    cards(np.concatenate(pts), 0.17, 8, up=0.5)
    for i, (x, y, h) in enumerate(((26.8, 49.6, 6.2), (31.6, 51.8, 7.0), (29.2, 52.4, 5.4), (24.0, 53.4, 5.0), (20.8, 50.2, 5.6))):
        if x < 25:                                     # two in the water, on round plinths
            cyl("Stone", (x, y), 0.9, z + 0.1, z + 0.6, (190, 182, 170), 0.3, 20)
        royal_palm(x, y, h, 60 + i, z + 0.5, 14, 0.85)
    # the grove's bed, with low planting; its trees are the game's (props)
    grove = [(28.8, 71.2), (28.8, 61.8), (34.0, 58.6), (37.6, 53.8), (43.2, 53.4), (54.0, 55.4), (66.0, 60.6), (69.4, 66.0), (66.0, 71.2)]
    prism("Stone", grove, z, z + 0.5, (198, 190, 178), 0.4, top=False)
    flat("Ground", grove, z + 0.48, (92, 74, 56), 0.95)
    pts = []
    for _ in range(150):
        x, y = q.uniform(29, 69), q.uniform(53.6, 71)
        if inside((x, y), grove):
            pts.append(np.array([x, y, z + 0.95]) + q.normal(size=(60, 3)) * [0.5, 0.5, 0.22])
    cards(np.concatenate(pts), 0.21, 9, up=0.6)
    for i, (x, y, h, w) in enumerate(((62.5, 63.8, 7.6, 4.2), (55.6, 59.8, 8.4, 4.6), (48.4, 57.6, 8.8, 4.7), (41.2, 56.6, 8.4, 4.4), (35.0, 60.6, 7.8, 4.2),
                                       (59.0, 68.2, 7.2, 4.0), (51.6, 66.4, 8.6, 4.8), (43.8, 65.0, 8.8, 4.8), (36.6, 67.0, 7.4, 4.2))):
        shade_tree(x, y, z + 0.45, h, w, 300 + i)
    # the tall hedge down the east side, the corner bed
    box("Stone", (0.5, 26.5, z), (3.9, 64.6, z + 0.5), (198, 190, 178), 0.4, "XyYZ")
    tall_hedge(0.6, 4.0, 27.0, 64.2, z + 0.5, 4.7)
    corner = [(4.6 + 2.9 * math.cos(t), 69.0 + 2.6 * math.sin(t)) for t in np.linspace(0, 2 * PI, 21)[:-1]]
    prism("Stone", corner, z, z + 0.45, (198, 190, 178), 0.4, top=False)
    flat("Ground", corner, z + 0.43, (92, 74, 56), 0.95)
    cards(np.concatenate([np.array([4.6 + 2.1 * math.cos(a) * f, 69.0 + 1.9 * math.sin(a) * f, z + 0.85]) + q.normal(size=(110, 3)) * [0.4, 0.4, 0.2]
                          for a, f in ((i * 0.9, 0.25 + 0.7 * ((i * 7) % 5) / 5) for i in range(16))]), 0.12, 10, up=0.5)
    # the standing stones, two of them in square beds
    for i, a in enumerate((-52, -30, -9, 12, 32, 52)):
        t = math.radians(a)
        stone(cx - (r + 2.6) * math.cos(t), cy + (r + 2.6) * math.sin(t), z, 2.2 + 0.5 * (i % 3), 20 + i)
    for i, (x, y) in enumerate(((18.3, 63.2), (22.9, 65.6))):
        box("Stone", (x - 1.3, y - 1.3, z), (x + 1.3, y + 1.3, z + 0.45), (190, 182, 170), 0.3, "xXyYZ")
        hedge((x - 1.15, y - 1.15, z + 0.4), (x + 1.15, y + 1.15, z + 0.72), 90 + i, 260, 0.08)
        stone(x, y, z + 0.45, 2.3, 30 + i)
    stone(5.0, 68.6, z + 0.4, 2.2, 41)
    # tables, chairs and loungers along the south parapet
    for x in (24.4, 21.8, 19.2):
        table(x, 71.6, z)
    for x in (15.6, 13.6, 11.6):
        box("Enamel", (x - 0.8, 71.0, z + 0.32), (x + 0.8, 71.75, z + 0.44), (236, 234, 230), 0.5, "xXyYzZ")
        box("Enamel", (x - 0.8, 71.75, z + 0.32), (x + 0.8, 71.9, z + 0.92), (236, 234, 230), 0.5, "xXyYzZ")
        for a, b in ((-0.7, 71.1), (0.7, 71.1), (-0.7, 71.8), (0.7, 71.8)):
            box("Enamel", (x + a - 0.03, b - 0.03, z), (x + a + 0.03, b + 0.03, z + 0.32), DARK, 0.4, "xXyY")
    # a glass rail on the coping
    print("TERRACE", G.tris())


def inside(p, ring):
    c = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            c = not c
    return c


def shade_tree(x, y, z, h, spread, seed):
    """A broad evergreen of the sky terrace: a forked trunk under a dense, lumpy crown."""
    q = np.random.default_rng(seed)
    bark = (112, 98, 82)
    base = np.array([x, y, z])
    fork = base + [q.uniform(-.2, .2), q.uniform(-.2, .2), h * 0.24]
    tube("Enamel", [base, base + [0, 0, 0.35], fork], [0.42, 0.27, 0.22], bark, 0.95, 9)
    lobes = []
    n = 9
    for i in range(n):
        a = 2 * PI * (i * 0.382) + q.uniform(-.3, .3)
        f = math.sqrt((i + 0.4) / n)
        c = base + [spread * 0.68 * f * math.cos(a), spread * 0.68 * f * math.sin(a), h * (0.80 - 0.30 * f * f + q.uniform(-.05, .05))]
        lobes.append((c, spread * q.uniform(0.40, 0.52)))
        mid = fork + (c - fork) * 0.5 + [0, 0, -0.25]
        tube("Enamel", [fork, mid, c], [0.15, 0.09, 0.03], bark, 0.95, 5)
    pts, tones = [], []
    for c, rad in lobes:                               # leaves over each lobe's outside, sprays not a skin
        m = 46
        d = q.normal(size=(m, 3))
        d[:, 2] = np.abs(d[:, 2]) * 0.9 - 0.25
        d /= np.linalg.norm(d, axis=1)[:, None]
        hub = c + d * np.array([rad, rad, rad * 0.62]) * q.uniform(0.80, 1.08, (m, 1))
        for o in hub:
            if any(np.linalg.norm((o - c2) / [r2, r2, r2 * 0.62]) < 0.72 for c2, r2 in lobes if c2 is not c):
                continue
            pts.append(o + q.normal(size=(9, 3)) * [0.30, 0.30, 0.16])
        cyl("Leaf", c[:2], rad * 0.62, c[2] - rad * 0.24, c[2] + rad * 0.20, (30, 44, 22), 1.0, 9, r1=rad * 0.12)
    sun = ((58, 80, 36), (72, 94, 44), (48, 68, 32), (88, 106, 54), (64, 84, 40))
    cards(np.concatenate(pts), 0.25, seed + 1, sun if seed % 3 else tuple((int(a * 1.18), int(b * 1.06), c) for a, b, c in sun), up=0.8)


def tall_hedge(x0, x1, y0, y1, z, h):
    q = np.random.default_rng(12)
    pts = []
    for y in np.arange(y0, y1, 0.55):
        for _ in range(5):
            c = np.array([q.uniform(x0 + 0.4, x1 - 0.4), y + q.uniform(-0.3, 0.3), z + h * q.uniform(0.15, 0.95)])
            pts.append(c + q.normal(size=(70, 3)) * [0.42, 0.34, 0.42])
    P = np.concatenate(pts)
    P[:, 2] = np.maximum(P[:, 2], z)
    cards(P, 0.25, 13, up=0.3)
    box("Leaf", (x0 + 0.95, y0 + 0.6, z), (x1 - 0.95, y1 - 0.6, z + h - 1.2), (28, 42, 20), 1.0, "xXyYZ")


def stone(x, y, z, h, seed):
    """A rough standing stone."""
    q = np.random.default_rng(seed)
    n, m = 10, 6
    rad = np.array([0.48, 0.52, 0.46, 0.40, 0.31, 0.16])
    ph = q.uniform(0, 2 * PI)
    rings = []
    for k in range(m):
        zz = z + h * k / (m - 1)
        rings.append([np.array([x + rad[k] * (1 + q.uniform(-.14, .14)) * math.cos(2 * PI * i / n + ph) * 1.05, y + rad[k] * (1 + q.uniform(-.14, .14)) * math.sin(2 * PI * i / n + ph) * 0.72, zz + (q.uniform(-.07, .07) if k else -0.05)]) for i in range(n)])
    col = tone((176, 166, 150), 0.06)
    P = np.array(rings)                                 # smoothed, with a little of the chisel left
    mid = P.mean(1)

    def nrm(k, i):
        a, b = P[k][(i + 1) % n] - P[k][i - 1], P[min(k + 1, m - 1)][i] - P[max(k - 1, 0)][i]
        v = np.cross(a, b)
        v = v / np.linalg.norm(v)
        return v if v @ (P[k][i] - mid[k]) > 0 else -v
    for k in range(m - 1):
        for i in range(n):
            j = (i + 1) % n
            q4 = [(k, i), (k, j), (k + 1, j), (k + 1, i)]
            pts, ns = [P[a][b % n] for a, b in q4], [nrm(a, b % n) for a, b in q4]
            out = sum(ns)
            for t in ((0, 1, 2), (0, 2, 3)):
                G.poly("Stone", [pts[w] for w in t], col, 0.5, want=out, normals=[ns[w] for w in t])
    G.poly("Stone", rings[-1], col, 0.5, want=Z)


def table(x, y, z):
    cyl("Enamel", (x, y), 0.42, z + 0.71, z + 0.74, (236, 236, 234), 0.35, 20)
    cyl("Enamel", (x, y), 0.03, z, z + 0.71, DARK, 0.4, 8)
    cyl("Enamel", (x, y), 0.24, z, z + 0.02, DARK, 0.4, 16)
    for a in (0.4, 2.5, 4.6):
        c = np.array([x + 0.72 * math.cos(a), y + 0.72 * math.sin(a)])
        S = Face(c - 0.21 * np.array([-math.sin(a), math.cos(a)]), (-math.sin(a), math.cos(a)))
        S.box("Enamel", 0, 0.42, -0.21, 0.21, z + 0.43, z + 0.46, (92, 96, 98), 0.45, "FKLRTB")
        k = 1 if S.n[:2] @ np.array([math.cos(a), math.sin(a)]) > 0 else -1
        S.box("Enamel", 0, 0.42, *sorted((k * 0.19, k * 0.22)), z + 0.46, z + 0.84, (92, 96, 98), 0.45, "FKLRTB")
        for u in (0.03, 0.39):
            for d in (-0.18, 0.18):
                p = S.p(u, d, z)
                tube("Enamel", [p, p + Z * 0.43], 0.012, DARK, 0.4, 4)


# --- The Metromover's guideway ---------------------------------------------------------------------------------------
def guideway(path, z, w=3.0):
    """Two concrete running beams on a steel box, a power rail and a walkway's railing."""
    P = [np.array(p, float) for p in path]
    m = len(P)
    ts = []
    for i in range(m):
        t = P[min(i + 1, m - 1)] - P[max(i - 1, 0)]
        ts.append(t / np.linalg.norm(t))
    ns = [np.array([t[1], -t[0]]) for t in ts]
    con, steel = (188, 182, 170), (176, 172, 162)

    def run(kind, d0, d1, z0, z1, c, alpha=0.5, faces="LRTB"):
        for i in range(m - 1):
            q = lambda j, d, zz: v3(P[j] + ns[j] * d, zz)  # noqa: E731
            cc = tone(c, 0.03)
            up = {"L": ((d0, z0), (d0, z1), -1, 0), "R": ((d1, z0), (d1, z1), 1, 0), "T": ((d0, z1), (d1, z1), 0, 1), "B": ((d0, z0), (d1, z0), 0, -1)}
            for f in faces:
                (a, za), (b, zb), dn, dz = up[f]
                G.poly(kind, [q(i, a, za), q(i + 1, a, za), q(i + 1, b, zb), q(i, b, zb)], cc, alpha, want=v3(ns[i] * dn, dz), shades=[0.6 if f == "B" else 1.0] * 4)
        if faces == "LRTB":
            for j, s in ((0, -1), (m - 1, 1)):
                G.poly(kind, [v3(P[j] + ns[j] * d, zz) for d, zz in ((d0, z0), (d1, z0), (d1, z1), (d0, z1))], c, alpha, want=v3(ts[j] * s, 0))
    run("Stucco", -w / 2, w / 2, z - 0.35, z - 0.10, con)
    for s in (-1, 1):
        run("Stucco", *sorted((s * 0.55, s * 1.10)), z - 0.10, z + 0.12, (200, 195, 184))
        run("Enamel", *sorted((s * 0.62, s * 1.02)), z - 1.35, z - 0.35, steel, 0.55)
        run("Stucco", *sorted((s * (w / 2 - 0.12), s * w / 2)), z - 0.10, z + 0.28, con)
    run("Enamel", -0.06, 0.06, z - 0.10, z + 0.18, (92, 90, 88), 0.4)
    out = []
    for i in range(m):
        out.append(v3(P[i] + ns[i] * (-w / 2 + 0.06), z + 0.28))
    for h in (0.45, 0.85):
        tube("Enamel", [p + Z * h for p in out], 0.02, (176, 178, 178), 0.4, 5)
    L = 0.0
    for a, b in zip(out[:-1], out[1:]):
        n = max(1, round(np.linalg.norm(b - a) / 1.8))
        for k in range(n):
            p = a + (b - a) * k / n
            tube("Enamel", [p, p + Z * 0.85], 0.02, (176, 178, 178), 0.4, 4)


def pier(x, y, z, along, big=1.0):
    """A flared concrete column under the guideway."""
    t = np.array(along, float) / np.linalg.norm(along)
    F = Face(np.array([x, y]) - np.array([-t[1], t[0]]) * 0, (-t[1], t[0]))
    c = (196, 190, 178)
    F.box("Stucco", -0.75 * big, 0.75 * big, -0.55, 0.55, 0, z - 2.6, c, 0.5, "FKLR")
    P = F.p
    lo, hi, a, b = z - 2.6, z - 1.35, 0.75 * big, 1.7
    for d, n in ((0.55, F.n), (-0.55, -F.n)):
        G.poly("Stucco", [P(-a, d, lo), P(a, d, lo), P(b, d, lo + 0.6), P(b, d, hi), P(-b, d, hi), P(-b, d, lo + 0.6)], c, 0.5, want=n)
    for s in (-1, 1):
        G.poly("Stucco", [P(s * a, -0.55, lo), P(s * a, 0.55, lo), P(s * b, 0.55, lo + 0.6), P(s * b, -0.55, lo + 0.6)], c, 0.5, want=F.t * s - Z, shades=[0.7] * 4)
        G.poly("Stucco", [P(s * b, -0.55, lo + 0.6), P(s * b, 0.55, lo + 0.6), P(s * b, 0.55, hi), P(s * b, -0.55, hi)], c, 0.5, want=F.t * s)
    G.poly("Stucco", [P(-b, -0.55, hi), P(b, -0.55, hi), P(b, 0.55, hi), P(-b, 0.55, hi)], c, 0.5, want=Z)


LOOP = [(66.5, 62.9), (75.0, 62.8), (80.2, 60.2), (84.1, 56.4), (87.6, 51.5), (90.0, 46.5), (91.4, 41.0), (91.9, 35.6), (91.8, 29.9), (91.3, 16.0), (90.4, 1.0), (89.4, -15.0)]


def smooth_path(P, step=1.6):
    P = [np.array(p, float) for p in P]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        n = max(2, int(np.linalg.norm(p2 - p1) / step))
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return out + [P[-1]]


def metromover():
    guideway(smooth_path(LOOP), MT.DECK + 0.9)
    for x, y, t in ((91.9, 36.0, (0, 1)), (91.1, 12.0, (0, 1)), (89.5, -13.7, (0, 1))):
        pier(x, y, MT.DECK + 0.9, t)
    y = MT.GD + 2.6
    guideway([(x, y) for x in np.arange(-2.0, 92.0, 2.15)], MT.DECK)
    for x in np.arange(2.1, 74.0, 14.4):                # the concrete arms that carry it off the garage
        F = Face((x, MT.GD), (-1, 0))
        P = F.p
        c = (168, 162, 148)
        for u, w in ((-0.4, -F.t), (0.4, F.t)):
            G.poly("Stucco", [P(u, 0, MT.DECK - 3.0), P(u, 4.2, MT.DECK - 2.0), P(u, 4.2, MT.DECK - 1.35), P(u, 0, MT.DECK - 1.35)], c, 0.6, want=w)
        G.poly("Stucco", [P(-0.4, 0, MT.DECK - 3.0), P(0.4, 0, MT.DECK - 3.0), P(0.4, 4.2, MT.DECK - 2.0), P(-0.4, 4.2, MT.DECK - 2.0)], c, 0.6, want=-Z, shades=[0.7] * 4)
        G.poly("Stucco", [P(-0.4, 4.2, MT.DECK - 2.0), P(0.4, 4.2, MT.DECK - 2.0), P(0.4, 4.2, MT.DECK - 1.35), P(-0.4, 4.2, MT.DECK - 1.35)], c, 0.6, want=F.n)
        G.poly("Stucco", [P(-0.4, 0, MT.DECK - 1.35), P(0.4, 0, MT.DECK - 1.35), P(0.4, 4.2, MT.DECK - 1.35), P(-0.4, 4.2, MT.DECK - 1.35)], c, 0.6, want=Z)
    pier(89.9, y, MT.DECK, (1, 0))               # (on the avenue's far sidewalk)


# --- The pavement ------------------------------------------------------------------------------------------------------
# The kerbs, and their corner's radius: the north one the game's own (Content/Data/roads.bin). The game's
# SE 1st Avenue lies 1.3 m nearer the tower than the real one: the west kerb is between the two (real 78.3, game 76.95).
KN, KW, KR = -4.72, 77.4, 6.0
PALMS_N = [23.9, 30.0, 36.1, 42.2, 48.3, 54.4, 60.6]
POLES_N = [27.0, 33.1, 39.2, 45.2, 51.3, 57.5]
PALMS_W = [24.6, 30.8, 37.0, 43.2, 49.4, 55.6, 61.8, 68.0]
POLES_W = [20.1, 26.4, 32.7, 39.0, 45.3]


def pavement():
    z = 0.012
    c = (184, 182, 177)
    x1, y1 = KW - KR, KN + KR
    e = 78.6
    # (the corner itself is as tight as the game's, whose two sidewalks run on until they meet)
    arc = [(KW - 0.7 + 0.7 * math.sin(t), KN + 0.7 - 0.7 * math.cos(t)) for t in np.linspace(0, PI / 2, 9)]
    d = PI / 4
    pavers([(-2.6, KN + 0.16), (x1, KN + 0.16), (x1, MT.CY), (-2.6, MT.CY)], z, 1.5, d, c, 0.035)
    pavers([(56.6, MT.CY), (x1, MT.CY), (x1, 15.4)], z, 1.5, d, c, 0.035)
    pavers([(x1, y1), (MT.CX, y1), (MT.CX, 18.2), (x1, 15.4)], z, 1.5, d, c, 0.035)
    inner = [(x1, KN + 0.16)] + [(KW - 0.7 + 0.54 * math.sin(t), KN + 0.7 - 0.54 * math.cos(t)) for t in np.linspace(0, PI / 2, 9)] + [(KW - 0.16, y1)]
    pavers([(x1, y1)] + inner, z, 1.5, d, c, 0.035)
    pavers([(MT.CX, y1), (KW - 0.16, y1), (KW - 0.16, e - 5), (MT.CX, e - 5)], z, 1.5, d, c, 0.035)
    pavers([(MT.CX, e - 5), (KW - 0.16, e - 5), (76.8, e), (MT.CX, e)], z, 1.5, d, c, 0.035)       # back to the game's kerb
    pavers([(71.0, 66.0), (MT.CX, 66.0), (MT.CX, e), (71.0, e)], z, 1.5, d, c, 0.035)              # round the garage's corner
    # the kerb
    line = [(-2.6, KN)] + arc + [(KW, e - 5), (76.96, e)]
    R = Ring([(MT.CX - p[0], p[1] - MT.CY) for p in line], ["k"] * (len(line) - 1), closed=False)
    s = 1 if R.n[0] @ np.array([0, -1.0]) > 0 else -1
    for i in range(len(line) - 1):
        m = max(1, round(R.length(i) / 3.0))
        for k in range(m):
            a, b = k / m, (k + 1) / m
            cc = tone((176, 173, 166), 0.03)
            q = lambda f, dd, zz: v3(R.at(i, f, s * dd), zz)  # noqa: E731
            g = 0.004 / R.length(i)
            G.poly("Stucco", [q(a + g, 0, z), q(b - g, 0, z), q(b - g, -0.16, z), q(a + g, -0.16, z)], cc, 0.4, want=Z)
            G.poly("Stucco", [q(a + g, 0.03, -0.15), q(b - g, 0.03, -0.15), q(b - g, 0, z), q(a + g, 0, z)], cc, 0.6, want=v3(s * R.n[i], 0), shades=[0.7, 0.7, 1, 1])
    # the drive into the garage
    G.poly("Stucco", [(0.8, KN - 0.02, z + 0.004), (12.4, KN - 0.02, z + 0.004), (12.4, MT.GY, 0.03), (0.8, MT.GY, 0.03)], (186, 180, 170), 0.6, want=Z)
    for i in range(1, 5):
        x = 0.8 + 11.6 * i / 5
        box("Stucco", (x - 0.008, KN, z + 0.005), (x + 0.008, MT.GY, 0.034), (110, 106, 100), 0.7, "Z")
    # palms in clipped hedges, poles with their floodlights
    for i, x in enumerate(PALMS_N):
        planted(x, -3.05, 100 + i, 9.0 + 0.35 * ((i * 5) % 4))
    planted(67.3, -1.6, 120, 10.4)
    for i, y in enumerate(PALMS_W):
        planted(76.55, y, 140 + i, 8.8 + 0.35 * ((i * 3) % 4))
    for x in POLES_N:
        pole(x, -3.1, (0, 1))
    for y in POLES_W:
        pole(76.6, y, (-1, 0))
    # the flagpoles before the entrance
    for (u, v), k in (((9.1, 2.6), 0), ((2.5, 8.9), 1)):
        flagpole(*frame(u, v), k)
    bin_and_lamps()


def planted(x, y, seed, h):
    if seed % 2:
        hedge((x - 0.72, y - 0.72, 0.01), (x + 0.72, y + 0.72, 0.62), seed, round_=True)
    else:
        hedge((x - 0.68, y - 0.68, 0.01), (x + 0.68, y + 0.68, 0.60), seed)
    royal_palm(x, y, h, seed)


def pole(x, y, n):
    """A square white mast, tapering, with five black LED floodlights on a cross-arm, aimed at the tower."""
    n = np.array(n, float)
    F = Face((x, y), (n[1], -n[0]))                    # facing away from the wall; u along the street
    c = (232, 230, 227)
    h, a, b = 8.7, 0.21, 0.15
    P = F.p
    for (u0, d0), (u1, d1), w in (((-1, 1), (1, 1), F.n), ((1, 1), (1, -1), F.t), ((1, -1), (-1, -1), -F.n), ((-1, -1), (-1, 1), -F.t)):
        G.poly("Enamel", [P(u0 * a, d0 * a, 0.0), P(u1 * a, d1 * a, 0.0), P(u1 * b, d1 * b, h), P(u0 * b, d0 * b, h)], c, 0.42, want=w, shades=[0.88, 0.88, 1, 1])
    G.poly("Enamel", [P(-b, -b, h), P(b, -b, h), P(b, b, h), P(-b, b, h)], c, 0.42, want=Z)
    F.box("Enamel", -0.28, 0.28, -0.28, 0.28, 0, 0.03, (150, 150, 150), 0.4, "FKLRT")
    tube("Enamel", [P(0, 0, h), P(0, 0, h + 0.7)], 0.05, DARK, 0.45, 8)
    for z in (h + 0.12, h + 0.62):
        tube("Enamel", [P(-1.0, 0, z), P(1.0, 0, z)], 0.035, DARK, 0.45, 6)
    col = flood_colour(np.array([x, y]))
    for u, z, up in ((-0.85, h + 0.12, 0.6), (0.0, h + 0.12, 0.75), (0.85, h + 0.12, 0.6), (-0.45, h + 0.62, 0.95), (0.45, h + 0.62, 0.95)):
        o = P(u, -0.22, z + 0.18)
        aim = -F.n * math.cos(up) + Z * math.sin(up)
        v = np.cross(F.t, aim)
        for f, e, kind in ((0.10, 0.26, "Neon"), ):
            q = [o + F.t * s0 * 0.24 + v * s1 * 0.17 for s0, s1 in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            back = [p - aim * 0.16 for p in q]
            G.poly("Enamel", back, DARK, 0.5, want=-aim)
            for i in range(4):
                j = (i + 1) % 4
                G.poly("Enamel", [q[i], q[j], back[j], back[i]], DARK, 0.5, want=(q[i] + q[j]) / 2 - o)
            G.poly("Neon", [o + aim * 0.002 + (p - o) * 0.86 for p in q], col, 0.5, want=aim)
            G.poly("Enamel", q, DARK, 0.4, want=aim)
        tube("Enamel", [P(u, 0, z), o - aim * 0.1], 0.02, DARK, 0.45, 4)


def flagpole(x, y, which):
    h = 15.0
    tube("Enamel", [(x, y, 0), (x, y, h * 0.6), (x, y, h)], [0.10, 0.08, 0.045], (226, 228, 230), 0.3, 12)
    cyl("Enamel", (x, y), 0.20, 0, 0.12, (170, 172, 174), 0.3, 16)
    cyl("Bronze", (x, y), 0.09, h, h + 0.14, (226, 186, 90), 0.3, 12)
    # a flag of 2.7 x 1.6 m in a light wind
    W, H, n = 2.7, 1.6, 26
    d = np.array([0.80, -0.60])
    s = np.array([0.60, 0.80])
    top = h - 0.25

    def at(u, v):
        w = 0.16 * u * math.sin(4.2 * u - 1.0 + v * 0.7)
        p = np.array([x, y]) + d * (0.06 + u * W * 0.93) + s * w
        return v3(p, top - v * H - 0.16 * u * u - 0.05 * math.sin(5 * u))
    rows = 13
    red, white, blue = (186, 24, 42), (242, 242, 240), (28, 44, 100)
    for j in range(rows if which == 0 else 13):
        for i in range(n):
            u0, u1, v0, v1 = i / n, (i + 1) / n, j / 13, (j + 1) / 13
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            if which == 0:
                c = blue if (um < 0.40 and j < 7) else (red if j % 2 == 0 else white)
            else:
                c = red if min(abs(vm - um), abs(vm - (1 - um))) < 0.075 else white
                if math.hypot((um - 0.5) * W / H, vm - 0.5) < 0.21:
                    c = (206, 176, 96)
            pts = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
            G.poly("Enamel", pts, c, 0.8, want=v3(s, 0), both=True)
    if which == 0:
        for r in range(9):
            for k in range(6 if r % 2 == 0 else 5):
                u = 0.40 * ((k + (0.5 if r % 2 == 0 else 1.0)) / 6)
                v = 7 / 13 * (r + 0.7) / 9.4
                for g in (1, -1):
                    G.poly("Enamel", [at(u, v) + v3(s, 0) * 0.012 * g + v3(d, 0) * 0.022 * math.cos(t) + Z * 0.022 * math.sin(t) for t in np.linspace(0, 2 * PI, 6)[:-1]], white, 0.8, want=v3(s, 0) * g)


def bin_and_lamps():
    for x, y in ((70.0, -3.3), (77.2, 17.6)):
        cyl("Enamel", (x, y), 0.27, 0.05, 0.95, (44, 46, 48), 0.45, 20)
        cyl("Enamel", (x, y), 0.30, 0.95, 1.02, (30, 32, 34), 0.45, 20)
        for i in range(20):
            t = 2 * PI * i / 20
            tube("Enamel", [(x + 0.285 * math.cos(t), y + 0.285 * math.sin(t), 0.12), (x + 0.285 * math.cos(t), y + 0.285 * math.sin(t), 0.9)], 0.012, (62, 64, 66), 0.45, 4)


def model():
    tower()
    roof()
    signs()
    folded("n")
    folded("w")
    entrance()
    garage()
    podium()
    terrace()
    metromover()
    pavement()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.dirname(MT.GEOMETRY), exist_ok=True)
    np.savez_compressed(MT.GEOMETRY, **{kind + s: v.astype(np.float32) for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -------------------------------------------------------------------------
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

    def mix(self, fac, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v if i == 0 else (v, v, v, 1)
            else:
                self.link(v, n.inputs[i])
        return n.outputs[2]

    def times(self, a, b):
        return self.mix(1.0, a, b, "MULTIPLY")

    def image(self, path, data=False, per=1.0, vector=None):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        if vector is None:
            coord = self.new("ShaderNodeTexCoord")
            scale = self.new("ShaderNodeVectorMath", operation="SCALE")
            self.link(coord.outputs["UV"], scale.inputs[0])
            scale.inputs["Scale"].default_value = 1 / per
            vector = scale.outputs[0]
        self.link(vector, n.inputs["Vector"])
        return n

    def normal(self, path, per, strength, vector=None):
        n = self.image(path, True, per, vector)
        split = self.new("ShaderNodeSeparateColor")
        self.link(n.outputs["Color"], split.inputs[0])
        join = self.new("ShaderNodeCombineColor")
        self.link(split.outputs[0], join.inputs[0])
        self.link(self.math("SUBTRACT", 1.0, split.outputs[1]), join.inputs[1])
        self.link(split.outputs[2], join.inputs[2])
        out = self.new("ShaderNodeNormalMap", uv_map="uv")
        out.inputs["Strength"].default_value = strength
        self.link(join.outputs[0], out.inputs["Color"])
        return out.outputs[0]


def scaled_uv(g, su, sv):
    coord = g.new("ShaderNodeUVMap", uv_map="uv")
    scale = g.new("ShaderNodeVectorMath", operation="MULTIPLY")
    g.link(coord.outputs["UV"], scale.inputs[0])
    scale.inputs[1].default_value = (1 / su, 1 / sv, 1)
    return scale.outputs[0]

def grey(g, image):
    """A scan as a tone about its own mean (what the game's Stone and Stucco do with it)."""
    bw = g.new("ShaderNodeRGBToBW")
    g.link(image.outputs["Color"], bw.inputs[0])
    px = np.empty(len(image.image.pixels), np.float32)
    image.image.pixels.foreach_get(px)
    m = float((px.reshape(-1, 4)[::7, :3] @ np.array([0.2126, 0.7152, 0.0722])).mean())
    if image.image.colorspace_settings.name == "sRGB":
        rgb = px.reshape(-1, 4)[::7, :3]
        m = float((np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])).mean())
    return g.math("DIVIDE", bw.outputs[0], max(m, 0.01))

def scan(name):
    return os.path.join(GROUND_TEX, "T_%s_C.png" % name), os.path.join(GROUND_TEX, "T_%s_N.png" % name)



def preview_material(kind, night):
    """The game's landmark materials, near enough: the same scans at the same scale."""
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour

    def rgb(*v):
        n = g.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*v, 1)
        return n.outputs[0]
    if kind in ("Stone", "Stucco"):
        c, n = scan("Keystone" if kind == "Stone" else "Stucco")
        per = 1.23 if kind == "Stone" else 2.0
        t = grey(g, g.image(c, per=per))
        base = g.times(colour, g.math("ADD", 0.5 if kind == "Stone" else 0.68, g.math("MULTIPLY", t, 0.5 if kind == "Stone" else 0.32)))
        g.link(g.normal(n, per, 0.5), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.82
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.75
        b.inputs["Roughness"].default_value = 0.34
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind in ("Marble", "Tile"):
        b.inputs["Roughness"].default_value = 0.16
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.5
    elif kind == "Ground":
        b.inputs["Roughness"].default_value = 0.95
    elif kind == "Neon":                                      # a lamp or a lit sign: a plain bright face by day
        g.link(g.times(colour, 0.85), b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = NEON_NIGHT if night else 0.25
        b.inputs["Roughness"].default_value = 0.4
    elif kind == "Curtain":
        # the game's curtain wall: a dark tint that mirrors the sky, a room behind it by the vertex alpha
        solid = g.math("LESS_THAN", alpha, 0.04)
        base = g.mix(solid, g.times(colour, 0.18), g.times(colour, 0.85))
        b.inputs["IOR"].default_value = 2.33
        b.inputs["Roughness"].default_value = 0.03
        if night:
            uv = g.new("ShaderNodeUVMap", uv_map="uv")
            sep = g.new("ShaderNodeSeparateXYZ")
            g.link(uv.outputs[0], sep.inputs[0])
            on = g.math("MULTIPLY", g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45), g.math("SUBTRACT", 1.0, solid))
            h = g.math("FRACT", g.math("DIVIDE", sep.outputs[1], 3.2))
            shade = g.math("ADD", 0.35, g.math("MULTIPLY", 0.9, h))
            part = g.math("ADD", 0.55, g.math("MULTIPLY", 0.6, g.math("FRACT", g.math("MULTIPLY", alpha, 53.0))))
            hue = g.mix(g.math("FRACT", g.math("MULTIPLY", alpha, 91.0)), rgb(1.0, 0.70, 0.38), rgb(1.0, 0.88, 0.70))
            g.link(hue, b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", g.math("MULTIPLY", on, g.math("MULTIPLY", shade, part)), 0.62), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    if kind != "Leaf":                                         # the game does not draw back faces: nor does this
        out = g.nt.nodes["Material Output"]
        last = out.inputs[0].links[0].from_socket
        clear, both, geo, ray = (g.new("ShaderNode" + n) for n in ("BsdfTransparent", "MixShader", "NewGeometry", "LightPath"))
        g.link(g.math("MULTIPLY", geo.outputs["Backfacing"], ray.outputs["Is Camera Ray"]), both.inputs[0])
        g.link(last, both.inputs[1])
        g.link(clear.outputs[0], both.inputs[2])
        g.link(both.outputs[0], out.inputs[0])
    return g.m


NEON_NIGHT = 5.0


def block(name, lo, hi, c, rough=0.9, kind=None):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)] if z1 > z0 else [(0, 1, 2, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    g = Nodes(name)
    b = g.bsdf
    b.inputs["Roughness"].default_value = rough
    if kind == "windows":                                    # a neighbour: rows of windows in a plain wall
        co = g.new("ShaderNodeTexCoord")
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(co.outputs["Object"], sep.inputs[0])
        h = g.math("ADD", sep.outputs[0], sep.outputs[1])
        a = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", h, 1 / 3.4)), 0.55)
        d = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", sep.outputs[2], 1 / 3.6)), 0.55)
        w = g.new("ShaderNodeRGB")
        w.outputs[0].default_value = (*c, 1)
        k = g.new("ShaderNodeRGB")
        k.outputs[0].default_value = (0.05, 0.07, 0.09, 1)
        g.link(g.mix(g.math("MULTIPLY", a, d), w.outputs[0], k.outputs[0]), b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*c, 1)
    me.materials.append(g.m)
    return o

def import_prop(path, height):
    """A glb or gltf as one parent, its foot at the origin, `height` tall."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    s = height / (hi.z - lo.z) if height else 1.0
    M = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) if height else Vector((0, 0, 0)))
    out = []
    for o in new:
        if o.type == "MESH":
            o.data.name = o.name
            out.append((o.data, M @ o.matrix_world))
    for o in new:
        bpy.data.objects.remove(o)
    return out


_PROPS = {}
TREES = {"IslandTree0%d" % i: "island_tree_0%d" % i for i in (1, 2, 3)}


def import_palm(name):
    """The game's date palm from its source model, an old text FBX that Blender does not read."""
    import re
    folder = os.path.join(PROJECT, "Saved", "Import", "plants", name)
    path = next(os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.endswith(".fbx"))
    with open(path, errors="replace") as f:
        text = f.read()
    pictures = dict(re.findall(r'Connect: "OO", "Texture::([^"]+)", "Model::([^"]+)"', text))
    pictures = {m: t for t, m in pictures.items()}
    out = []
    for body in re.split(r'\n\tModel: |\n Model: ', text.split("Connections:")[0])[1:]:
        model = re.match(r'"Model::([^"]+)"', body)
        if not model or "Vertices:" not in body:
            continue

        def numbers(key, kind):
            m = re.search(r"\b" + key + r":([-\d.,e+\s]+)", body)
            return np.array([kind(q) for q in m.group(1).replace("\n", "").replace(" ", "").replace("\t", "").strip(",").split(",")])
        V, I, T = numbers("Vertices", float).reshape(-1, 3), numbers("PolygonVertexIndex", int), numbers("UV", float).reshape(-1, 2)
        faces, now = [], []
        for i in I:
            now.append(int(i) if i >= 0 else int(-i - 1))
            if i < 0:
                faces.append(now)
                now = []
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x / 100, -z / 100, y / 100) for x, y, z in V], [], faces)
        uv = me.uv_layers.new(name="uv")
        for l in me.loops:
            uv.data[l.index].uv = T[l.vertex_index]
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        pic = os.path.join(os.path.dirname(path), re.sub(r"_(png|jpg)$", r".\1", pictures[model.group(1)]))
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        im = nt.nodes.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(pic)
        nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(im.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.7
        me.materials.append(m)
        out.append((me, Matrix()))
    pts = np.array([v.co for me, _ in out for v in me.vertices])
    print("PALM", name, "parts", len(out), "from", pts.min(0).round(2), "to", pts.max(0).round(2))
    return out


def set_out_props():
    """The game's props where miami_tower.props() puts them, from their source models."""
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        table = {q["name"]: q for q in json.load(f)["kinds"]}
    for p in MT.props():
        key = p["kind"] if "kind" in p else p["mesh"].split("SM_")[-1]
        if key not in _PROPS:
            if "mesh" in p:
                _PROPS[key] = import_palm(key) if "Palm" in key else import_prop(os.path.join(PROJECT, "Tools", "plants", "polyhaven", TREES[key], TREES[key] + "_2k.gltf"), 0)
                pts = [m @ Vector(c) for me, m in _PROPS[key] for c in (v.co for v in list(me.vertices)[::40])]
                print("PLANT", key, "from", [round(min(p[i] for p in pts), 2) for i in range(3)], "to", [round(max(p[i] for p in pts), 2) for i in range(3)])
            else:
                path = os.path.join(pieces, key.split("_")[0], key + ".glb")
                if not os.path.exists(path):
                    path = os.path.join(pieces, "Hydrant", key + ".glb") if "Hydrant" in key else path
                _PROPS[key] = import_prop(path, table[key]["size"][2]) if os.path.exists(path) else []
            if not _PROPS[key]:
                print("NO MODEL", key)
        M = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in _PROPS[key]:
            o = bpy.data.objects.new(key, me)
            scene.collection.objects.link(o)
            o.matrix_world = M @ m


NEIGHBOURS = [   # OpenStreetMap: height, outline in the frame (for the pictures' reflections and shadows only)
    (9, ((-36.5, 164.5), (-42.6, 158.5), (-46.9, 154.4), (-59.0, 166.8), (-55.8, 169.8), (-48.6, 176.8))),
    (7, ((53.0, 138.5), (52.8, 124.9), (52.6, 111.8), (50.5, 111.8), (38.6, 112.0), (38.7, 118.1), (39.0, 135.8), (25.5, 136.0), (25.5, 138.8))),
    (56, ((95.3, 137.6), (95.7, 153.0), (102.0, 159.6), (93.7, 170.9), (91.9, 172.6), (87.8, 174.0), (85.7, 181.0), (87.2, 185.8), (85.4, 189.0), (68.5, 195.2), (66.9, 198.4), (60.5, 174.1), (59.8, 146.8), (63.9, 138.4))),
    (9, ((166.0, -21.9), (174.7, -21.4), (175.0, -25.6), (166.2, -26.1))),
    (12, ((122.1, -16.3), (128.5, -16.4), (128.1, -40.9), (121.7, -40.8))),
    (12, ((98.0, -16.7), (117.6, -16.9), (117.4, -25.7), (115.9, -26.0), (115.7, -29.3), (118.2, -29.6), (118.0, -36.1), (116.0, -36.4), (116.0, -44.8), (94.1, -45.1), (94.9, -19.6))),
    (10, ((111.4, 167.4), (121.9, 167.3), (121.8, 160.7), (111.3, 160.8))),
    (17, ((-0.6, -15.1), (68.6, -16.1), (72.6, -19.1), (72.0, -83.9), (68.4, -87.0), (-0.7, -86.6))),
    (13, ((93.1, -82.8), (93.1, -52.4), (96.4, -49.1), (113.8, -49.3), (116.1, -51.4), (115.7, -64.9), (117.6, -64.9), (117.1, -83.4), (114.2, -86.2), (97.4, -86.2))),
    (46, ((-45.6, 0.2), (-51.0, 2.4), (-68.6, 5.4), (-75.3, 38.4), (-71.2, 46.2), (-67.1, 50.6), (-56.0, 56.5), (-50.2, 61.3), (-45.1, 64.5), (-9.9, 64.1), (-4.0, 61.9), (-6.2, 6.3), (-10.2, 1.5), (-13.7, -0.5))),
    (106, ((-112.4, 10.5), (-178.1, 10.9), (-198.3, 11.1), (-198.2, 30.7), (-197.8, 80.2), (-122.5, 79.7), (-103.5, 79.5), (-103.6, 75.9), (-101.7, 75.9), (-102.1, 14.7), (-112.4, 14.7))),
    (9, ((-54.6, -12.8), (-49.0, -12.9), (-30.8, -13.2), (-31.1, -68.7), (-45.6, -68.4), (-49.0, -68.4), (-55.2, -68.4))),
    (55, ((-95.0, -55.9), (-95.4, -86.7), (-133.2, -86.3), (-132.8, -55.3))),
    (51, ((181.4, -86.9), (181.4, -52.4), (181.5, -30.1), (181.5, -14.9), (196.6, -14.9), (196.6, -16.3), (202.6, -16.3), (202.6, -15.2), (207.7, -15.2), (207.7, -16.6), (212.3, -16.6), (212.2, -89.5), (192.5, -89.5), (181.4, -89.5))),
    (44, ((-74.1, -68.3), (-55.2, -68.4), (-49.0, -68.4), (-45.6, -68.4), (-45.6, -69.7), (-33.5, -69.7), (-33.6, -86.5), (-49.0, -86.5), (-75.5, -86.4), (-75.5, -68.3))),
    (9, ((242.3, -67.9), (242.0, -88.1), (239.7, -90.6), (211.9, -90.2), (212.2, -89.5), (212.4, -67.7))),
    (46, ((-36.1, 64.3), (-37.2, 0.0), (-45.6, 0.2), (-45.6, 2.3), (-51.0, 2.4), (-52.1, 7.5), (-56.8, 7.6), (-56.1, 50.4), (-56.0, 56.5), (-50.2, 56.4), (-50.2, 61.3), (-45.1, 61.2), (-45.1, 64.5))),
    (9, ((120.9, -87.2), (121.3, -53.2), (123.0, -53.1), (123.3, -44.9), (128.4, -44.5), (128.0, -52.0), (151.2, -52.3), (151.0, -86.7), (124.2, -86.5), (123.8, -87.7))),
    (9, ((212.4, -52.9), (212.4, -67.7), (242.3, -67.9), (241.8, -53.7))),
    (60, ((-58.9, -12.7), (-54.6, -12.8), (-55.2, -68.4), (-74.1, -68.3), (-73.5, -15.0), (-66.1, -15.1), (-66.1, -13.6), (-58.9, -13.6))),
    (48, ((212.3, -16.6), (242.3, -16.4), (241.8, -53.7), (212.4, -52.9))),
    (55, ((-161.7, -13.7), (-155.5, -13.7), (-138.3, -13.6), (-94.5, -13.3), (-92.7, -14.3), (-91.8, -15.7), (-92.1, -55.9), (-95.0, -55.9), (-132.8, -55.3), (-133.2, -86.3), (-161.5, -86.0))),
    (9, ((151.0, -86.7), (151.2, -52.3), (171.1, -52.4), (181.4, -52.4), (181.4, -86.9))),
    (45, ((195.7, 160.1), (192.8, 166.0), (190.6, 169.9), (188.5, 173.6), (194.5, 177.9), (183.9, 195.8), (230.4, 225.4), (240.3, 206.1), (232.8, 202.2), (240.1, 188.1), (231.5, 183.6))),
    (9, ((119.8, -106.9), (93.4, -106.3), (91.0, -109.4), (90.4, -144.1), (105.5, -144.3), (105.3, -148.1), (119.4, -148.2))),
    (26, ((149.9, -179.2), (150.0, -147.5), (151.0, -107.2), (119.8, -106.9), (119.4, -148.2), (119.1, -178.6))),
    (9, ((165.3, -179.1), (165.5, -143.4), (165.3, -108.0), (154.1, -107.9), (154.0, -147.5), (150.0, -147.5), (149.9, -179.2))),
    (9, ((43.8, -179.3), (59.5, -179.5), (59.6, -144.7), (59.6, -137.2), (59.5, -129.0), (59.5, -114.0), (59.5, -108.8), (42.1, -108.8), (42.1, -119.7), (40.3, -119.7), (40.3, -143.3), (43.8, -143.3))),
    (9, ((4.9, -106.0), (23.6, -106.0), (23.6, -113.1), (22.0, -113.1), (22.0, -142.5), (6.9, -142.5), (6.9, -112.6), (4.9, -112.5))),
    (9, ((75.4, -105.5), (75.4, -114.5), (59.5, -114.5), (59.5, -114.0), (59.5, -108.8), (59.5, -105.5))),
    (9, ((75.4, -114.5), (75.4, -129.0), (59.5, -129.0), (59.5, -114.5))),
    (130, ((-74.8, -125.8), (-74.6, -107.7), (-16.2, -108.4), (-16.4, -126.5))),
    (9, ((23.6, -106.0), (23.6, -113.1), (23.7, -143.3), (28.9, -143.3), (40.3, -143.3), (40.3, -119.7), (42.1, -119.7), (42.1, -108.8), (42.1, -106.0))),
    (9, ((-12.0, -105.5), (4.0, -105.6), (3.8, -142.4), (-1.2, -142.3), (-7.5, -142.3), (-12.2, -142.3))),
    (9, ((59.5, -129.0), (75.4, -129.0), (75.4, -137.2), (72.2, -137.2), (59.6, -137.2))),
    (32, ((152.7, 140.3), (152.6, 143.7), (149.8, 143.6), (149.6, 151.9), (148.9, 171.4), (156.5, 171.7), (160.6, 171.8), (167.9, 172.0), (168.5, 152.3), (168.6, 149.8), (168.8, 143.5), (167.7, 143.5), (166.3, 143.5), (166.4, 140.7), (161.6, 140.5), (157.5, 140.4))),
    (14, ((261.9, 39.0), (258.2, 39.8), (250.8, 41.2), (244.1, 42.5), (240.5, 43.2), (240.1, 41.1), (238.9, 41.3), (237.7, 41.5), (238.1, 43.7), (234.3, 44.4), (236.1, 53.8), (236.4, 55.2), (244.0, 53.7), (251.1, 52.3), (263.9, 49.8), (263.7, 48.3))),
    (7, ((60.0, 153.8), (95.7, 153.0), (95.5, 144.8), (95.3, 137.6), (88.0, 137.8), (63.9, 138.4), (64.1, 146.7), (59.8, 146.8))),
    (4, ((25.5, 138.8), (-15.9, 141.1), (-28.4, 133.5), (-32.9, 126.4), (-30.1, 118.4), (-24.9, 119.4), (-27.4, 124.9), (8.0, 122.3), (35.2, 121.0), (38.7, 118.1), (25.5, 136.0))),
    (56, ((60.0, 153.8), (60.5, 174.1), (66.3, 173.9), (87.8, 174.0), (91.9, 173.9), (91.9, 172.6), (93.8, 172.6), (93.7, 170.9), (102.3, 170.7), (102.0, 159.6), (95.8, 159.8), (95.7, 153.0))),
    (15, ((59.8, 138.4), (25.5, 138.8), (-15.9, 141.1), (-17.6, 151.9), (-16.0, 167.8), (-8.8, 182.1), (12.2, 204.8), (19.1, 208.9), (31.9, 212.9), (43.7, 214.2), (56.7, 211.8), (60.5, 174.1), (59.8, 146.8))),
    (106, ((-198.2, 30.7), (-123.4, 30.8), (-122.5, 79.7), (-103.5, 79.5), (-103.6, 75.9), (-101.7, 75.9), (-102.1, 14.7), (-112.4, 14.7), (-112.4, 10.5), (-178.1, 10.9), (-198.3, 11.1))),
    (48, ((-198.2, 30.7), (-123.4, 30.8), (-122.5, 79.7), (-197.8, 80.2))),
    (4, ((-56.1, 50.4), (-67.1, 50.6), (-67.2, 46.2), (-71.2, 46.2), (-71.4, 38.3), (-75.3, 38.4), (-76.0, 5.6), (-68.6, 5.4), (-68.6, 2.8), (-51.0, 2.4), (-52.1, 7.5), (-56.8, 7.6))),
    (26, ((-37.2, 0.0), (-13.7, -0.5), (-10.3, -0.6), (-10.2, 1.5), (-6.3, 1.4), (-6.2, 6.3), (-5.3, 6.3), (-4.0, 61.9), (-9.9, 62.1), (-9.9, 64.1), (-36.1, 64.3))),
    (197, ((-101.5, 124.1), (-105.3, 112.8), (-144.1, 113.1), (-144.2, 128.2), (-147.1, 128.5), (-147.5, 157.7), (-143.8, 157.5), (-144.2, 172.1), (-132.4, 172.1), (-106.7, 172.2), (-101.4, 159.9), (-103.1, 158.6))),
    (74, ((-168.6, 113.3), (-149.3, 113.1), (-144.1, 113.1), (-144.2, 128.2), (-147.1, 128.5), (-147.5, 157.7), (-143.8, 157.5), (-144.2, 172.1), (-164.3, 172.0), (-167.7, 172.0))),
    (7, ((192.8, 166.0), (183.0, 154.4), (189.1, 140.7), (189.0, 135.4), (201.2, 133.9), (213.6, 135.9), (224.7, 141.3), (233.1, 149.4), (237.4, 157.5), (238.8, 164.4), (237.7, 173.0), (234.8, 179.3), (195.7, 160.1))),
    (9, ((-49.0, -68.4), (-49.0, -86.5), (-75.5, -86.4), (-75.5, -68.3), (-74.1, -68.3), (-55.2, -68.4))),
    (9, ((-49.0, -68.4), (-45.6, -68.4), (-45.6, -69.7), (-33.5, -69.7), (-33.6, -86.5), (-49.0, -86.5))),
]


SKY = 0.36


def city(night):
    """The streets and the blocks around, plain: for the glass to mirror and the sun to shade."""
    asphalt = (0.115, 0.114, 0.112)

    def lay(name, x0, y0, z0, x1, y1, z1, col):
        block(name, (x0, y0, z0), (x1, y1, z1), col)
    lay("ground", -6000, -6000, -0.16, 1500, 6000, -0.16, (0.20, 0.21, 0.185))
    lay("second_street", -900, -16.5, -0.15, 900, KN + 0.02, -0.15, asphalt)
    lay("first_avenue", KW - 0.02, -900, -0.145, 92.5, 900, -0.145, asphalt)
    lay("third_street", -900, 79.0, -0.14, 900, 90.5, -0.14, asphalt)
    lay("corner", 71.0, -4.6, -0.155, 78.4, 3.0, -0.155, asphalt)
    for i in range(-30, 30):
        if 60 < 6 * i < 96:
            continue
        lay("dash", 6.0 * i, -10.6, -0.148, 6.0 * i + 2.6, -10.48, -0.148, (0.62, 0.62, 0.60))
    for i in range(6):
        lay("bar", 71.0 + 1.1 * i - 0.3, -15.6, -0.147, 71.0 + 1.1 * i + 0.3, KN - 0.7, -0.147, (0.66, 0.66, 0.64))
        lay("bar", KW + 0.9, 0.5 + 1.1 * i - 0.3, -0.142, 91.4, 0.5 + 1.1 * i + 0.3, -0.142, (0.66, 0.66, 0.64))
    mat = {}
    q = random.Random(3)
    far = os.path.join(SHOTS, "city.json")                 # the wider city, if it has been extracted
    more = [(h, [tuple(p) for p in ring]) for h, ring in json.load(open(far))] if os.path.exists(far) else []
    for n, (h, ring) in enumerate(NEIGHBOURS + more):
        k = n % 6
        me = bpy.data.meshes.new("city")
        a = sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(ring, ring[1:] + ring[:1]))
        ring = list(ring) if a > 0 else list(ring)[::-1]
        m = len(ring)
        me.from_pydata([(x, y, -0.15) for x, y in ring] + [(x, y, h) for x, y in ring], [], [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [tuple(range(m, 2 * m))])
        o = bpy.data.objects.new("city", me)
        scene.collection.objects.link(o)
        if k not in mat:
            mat[k] = city_material(k, night)
        me.materials.append(mat[k])


def city_material(k, night):
    g = Nodes("city%d" % k)
    b = g.bsdf
    b.inputs["Roughness"].default_value = 0.5
    wall = ((0.62, 0.60, 0.56), (0.50, 0.46, 0.40), (0.36, 0.40, 0.44), (0.70, 0.69, 0.67), (0.46, 0.40, 0.34), (0.55, 0.57, 0.58))[k]
    co = g.new("ShaderNodeNewGeometry")
    sep, nor = g.new("ShaderNodeSeparateXYZ"), g.new("ShaderNodeSeparateXYZ")
    g.link(co.outputs["Position"], sep.inputs[0])
    g.link(co.outputs["Normal"], nor.inputs[0])
    h = g.math("SUBTRACT", g.math("MULTIPLY", sep.outputs[0], nor.outputs[1]), g.math("MULTIPLY", sep.outputs[1], nor.outputs[0]))
    u, v = g.math("MULTIPLY", h, 1 / (2.4 + 0.5 * k)), g.math("MULTIPLY", sep.outputs[2], 1 / 3.7)
    side_ = g.math("LESS_THAN", nor.outputs[2], 0.5)
    pane = g.math("MULTIPLY", g.math("MULTIPLY", g.math("LESS_THAN", g.math("FRACT", u), 0.62), g.math("LESS_THAN", g.math("FRACT", v), 0.56)), side_)

    def rgb(*c):
        n = g.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*c, 1)
        return n.outputs[0]
    g.link(g.mix(pane, rgb(*wall), rgb(0.05, 0.07, 0.085)), b.inputs["Base Color"])
    g.link(g.math("SUBTRACT", 0.75, g.math("MULTIPLY", pane, 0.65)), b.inputs["Roughness"])
    if night:
        cell = g.new("ShaderNodeCombineXYZ")
        g.link(g.math("FLOOR", u), cell.inputs[0])
        g.link(g.math("FLOOR", v), cell.inputs[1])
        w = g.new("ShaderNodeTexWhiteNoise")
        g.link(cell.outputs[0], w.inputs["Vector"])
        g.link(rgb(1.0, 0.74, 0.46), b.inputs["Emission Color"])
        g.link(g.math("MULTIPLY", g.math("MULTIPLY", pane, g.math("GREATER_THAN", w.outputs["Value"], 0.80)), 0.5), b.inputs["Emission Strength"])
    return g.m


def picture_scene(data, night, props=True):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.vertices.add(3 * n)
        me.vertices.foreach_set("co", P.astype(np.float32).ravel())
        me.loops.add(3 * n)
        me.loops.foreach_set("vertex_index", np.arange(3 * n, dtype=np.int32))
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32))
        me.update()
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * n)
        me.normals_split_custom_set_from_vertices(N.astype(np.float32))
        me.materials.append(preview_material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    if props:
        set_out_props()
    city(night)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if not night:
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        sky.sun_elevation = math.radians(44)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        # what it throws on the stone is half cloud: greyer than the blue the camera sees
        bw, mix, path = (nt.nodes.new("ShaderNode" + n) for n in ("RGBToBW", "Mix", "LightPath"))
        mix.data_type = "RGBA"
        nt.links.new(sky.outputs[0], bw.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = "MULTIPLY_ADD"
        nt.links.new(path.outputs["Is Camera Ray"], f.inputs[0])
        f.inputs[1].default_value, f.inputs[2].default_value = -0.75, 0.75
        nt.links.new(f.outputs[0], mix.inputs["Factor"])
        nt.links.new(sky.outputs[0], next(i for i in mix.inputs if i.name == "A" and i.type == "RGBA"))
        nt.links.new(bw.outputs[0], next(i for i in mix.inputs if i.name == "B" and i.type == "RGBA"))
        nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bg.inputs["Color"])
        bg.inputs["Strength"].default_value = SKY
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 5.2, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # a spring noon and after: the sun south, a little east or west of it by the view
        o.rotation_euler = (-Vector(SUN)).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.020, 0.028, 0.070, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in MT.lights():
            if q["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = q["width"], q["height"]
                d.energy, d.color = q["lumens"] * 0.55, lin(q["colour"])
                o = bpy.data.objects.new("a", d)
                o.rotation_euler = Vector(q["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
                o.visible_glossy = False
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = q["lumens"] * 0.24, lin(q["colour"])
                d.shadow_soft_size = 0.12
                o = bpy.data.objects.new("p", d)
            d.use_shadow = True
            scene.collection.objects.link(o)
            o.location = q["at"]


SUN = (-0.62, 0.36, 0.72)                              # mid-morning: from the south-east, high
SUN_NW = (0.70, -0.30, 0.62)                           # a summer afternoon, on the street fronts

# Google's cameras (Earth, then Street View), for pictures beside theirs: eye, look, up, fov, size
MATCH = {
    "se330": ((-14.20, 135.68, 179.57), (0.47293, -0.86382, -0.17365), (0.08339, -0.15231, 0.98481), 35, (1174, 795)),
    "nw135": ((108.59, -30.69, 179.44), (-0.68416, 0.71593, -0.13917), (-0.09615, 0.10062, 0.99027), 35, (1174, 795)),
    "s340": ((-2.39, 155.01, 86.64), (0.28308, -0.83634, -0.46947), (0.15052, -0.44469, 0.88295), 35, (1174, 795)),
    "w40": ((247.35, 23.95, 42.93), (-0.99913, 0.02267, -0.03490), (-0.03489, 0.00079, 0.99939), 35, (1174, 795)),
    "w130": ((247.35, 23.95, 132.93), (-0.99913, 0.02267, -0.03490), (-0.03489, 0.00079, 0.99939), 35, (1174, 795)),
    "sw50": ((159.63, 131.30, 59.62), (-0.73336, -0.58754, -0.34202), (-0.26692, -0.21385, 0.93969), 35, (1174, 795)),
    "terr": ((-19.88, 105.79, 82.02), (0.51217, -0.63929, -0.57358), (0.35862, -0.44764, 0.81915), 35, (1174, 795)),
    "n100": ((37.91, 40.44, 202.00), (-0.00000, -0.00017, -1.00000), (-0.02269, -0.99974, 0.00017), 35, (1174, 795)),
    "sv_ent": ((81.47, -16.30, 2.35), (-0.68825, 0.72022, 0.08716), (0.06021, -0.06301, 0.99619), 40, (1323, 896)),
    "sv_ent45": ((81.47, -16.30, 2.35), (-0.48853, 0.51121, 0.70711), (0.48853, -0.51121, 0.70711), 90, (1323, 896)),
    "sv_n1": ((45.19, -9.21, 2.35), (0.02269, 0.99974, -0.00000), (0.00000, 0.00000, 1.00000), 60, (1323, 896)),
    "sv_n2": ((25.51, -9.34, 2.35), (0.02269, 0.99974, -0.00000), (0.00000, 0.00000, 1.00000), 60, (1323, 896)),
    "sv_metro": ((82.29, 51.79, 2.35), (-0.98455, 0.02234, 0.17365), (0.17360, -0.00394, 0.98481), 90, (1323, 896)),
    "sv_w": ((83.02, 19.48, 2.35), (-0.99974, 0.02269, -0.00000), (-0.00000, 0.00000, 1.00000), 60, (1323, 896)),
    "sv_sw": ((84.02, 83.30, 2.35), (-0.47084, -0.77440, 0.42262), (0.21956, 0.36111, 0.90631), 90, (1323, 896)),
    "sv_gar": ((5.42, -9.23, 2.35), (0.35773, 0.91754, 0.17365), (-0.06308, -0.16179, 0.98481), 90, (1323, 896)),
    "sv_ne": ((-14.92, -9.04, 2.35), (0.72049, 0.48051, 0.50000), (-0.41598, -0.27742, 0.86603), 90, (1323, 896)),
    "sv_s": ((38.95, 88.88, 2.35), (-0.02191, -0.96568, 0.25882), (0.00587, 0.25875, 0.96593), 90, (1323, 896)),
}

# eye, target, vertical fov, size
VIEWS = {
    "day": ((226.0, -168.0, 66.0), (46.0, 26.0, 95.0), 45, (1200, 1600)),
    "curve": ((-95.0, 262.0, 112.0), (42.0, 32.0, 97.0), 42, (1200, 1600)),
    "street": ((85.5, -14.8, 1.7), (52.0, 9.0, 13.0), 68, (1600, 1100)),
    "sidewalk": ((21.0, -2.6, 1.7), (60.0, 0.6, 4.2), 60, (1600, 1100)),
    "entrance": ((80.6, -6.0, 1.7), (65.6, 9.4, 4.1), 52, (1600, 1100)),
    "folds": ((45.4, -2.5, 1.65), (40.6, 0.9, 2.25), 66, (1500, 1100)),
    "crown": ((150.0, -78.0, 182.0), (58.0, 14.0, 173.0), 24, (1600, 1100)),
    "roof": ((-20.0, 95.0, 232.0), (54.0, 20.0, 172.0), 33, (1600, 1100)),
    "terrace": ((4.0, 78.0, 52.0), (32.0, 47.0, 35.0), 60, (1600, 1100)),
    "poolside": ((12.0, 68.5, 36.9), (40.0, 38.0, 45.0), 62, (1600, 1100)),
    "garage": ((-12.0, -15.0, 1.8), (18.0, 6.0, 13.0), 66, (1500, 1100)),
    "station": ((104.0, 100.0, 9.0), (62.0, 52.0, 18.0), 50, (1600, 1100)),
    "bands": ((96.0, -24.0, 62.0), (60.0, 9.0, 62.0), 16, (1500, 1100)),
}


def camera(name):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    if name in MATCH:
        eye, look, up, fov, size = MATCH[name]
        look, up = Vector(look).normalized(), Vector(up).normalized()
        right = look.cross(up).normalized()
        o.matrix_world = Matrix.Translation(Vector(eye)) @ Matrix((right, up, -look)).transposed().to_4x4()
    else:
        eye, at, fov, size = VIEWS[name]
        o.location = eye
        o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    d.angle_y = math.radians(fov)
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
    scene.render.use_persistent_data = True
    scene.cycles.transparent_max_bounces = 24
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.55 if "night" in name else (0.15 if name.startswith("sv_") else -0.62)
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath, flush=True)



AFTERNOON = ("day", "street", "sidewalk", "entrance", "folds", "crown", "bands", "garage", "nw135")


def main():
    global SUN
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(MT.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = G.arrays()
        export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    samples = int(args[args.index("--samples") + 1]) if "--samples" in args else 96
    names = [a for a in args[args.index("--render") + 1:] if a.replace("night_", "") in VIEWS or a.replace("night_", "") in MATCH or a in ("night", "match")]
    if "match" in names:
        names = [n for n in names if n != "match"] + list(MATCH)
    morning = SUN
    for night in (False, True):
        mine = [n for n in names if n.startswith("night") == night]
        for noon in (False, True):
            batch = [n for n in mine if (n.replace("night_", "") in AFTERNOON) == noon] if not night else (mine if not noon else [])
            if not batch:
                continue
            SUN = SUN_NW if noon else morning
            picture_scene(data, night, "--no-props" not in args)
            for n in batch:
                camera("day" if n == "night" else n.replace("night_", ""))
                render(n, samples)
            if not night and "--blend" in args:
                bpy.ops.file.pack_all()
                bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "miami_tower.blend"))


main()
