"""Models the Ralston Building (ralston.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/ralston_blender.py [-- --render day night street match ...]

Writes models/ralston_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/ralston/ (and ralston.blend there, to look round it). --draft renders
smaller and quicker; --reuse draws the npz as it is, without modelling again.

Everything is modelled in a wall's own frame, (u, d, z): u to the viewer's right, d out
from the wall, z up; Face puts it in the building's (ralston.py's x, y, z).
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ralston as RA  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "ralston")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")
FONTS = "/System/Library/Fonts/Supplemental/"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1917)
W, D = RA.W, RA.D
T0, T1 = RA.TOWER
CREAM, YELLOW, SIDE, TEAL, TEAL_D, BLUE = RA.CREAM, RA.YELLOW, RA.SIDE, RA.TEAL, RA.TEAL_D, RA.BLUE
BROWN, GOLD, STONE, FRAME, IRON, BLACK = RA.BROWN, RA.GOLD, RA.STONE, RA.FRAME, RA.IRON, RA.BLACK


# --- Frames and the triangle store -----------------------------------------------------------
class Face:
    """A wall's frame: origin (x, y), which way u runs and which way is out."""

    def __init__(self, o, u, out, z=0.0):
        self.o = np.array([o[0], o[1], z], float)
        self.M = np.array([[u[0], u[1], 0], [out[0], out[1], 0], [0, 0, 1.0]])   # rows: u, d, z
        self.flip = np.linalg.det(self.M) < 0

    def at(self, P):
        return np.asarray(P, float) @ self.M + self.o


EAST = Face((0, 0), (1, 0), (0, -1))                  # NE 1st Avenue: u = x
NORTH = Face((W, 0), (0, 1), (1, 0))                  # NE 1st Street: u = y
TOWER_N = Face((T1, 0), (0, 1), (1, 0))               # the tower's side over the wing: u = y
SOUTH = Face((T0, RA.TOWER_D), (0, -1), (-1, 0))      # u = TOWER_D - y
WEST = Face((W, RA.TOWER_D), (-1, 0), (0, 1))         # u = W - x
FLAT = Face((0, 0), (1, 0), (0, 1))                   # u = x, d = y: for floors and things standing about

STORE = {}
_lin = {}


def linc(c):
    c = tuple(int(v) for v in c[:3])
    if c not in _lin:
        _lin[c] = np.array(lin(c))
    return _lin[c]


def jitter(c, amount=0.03):
    f = 1.0 + RNG.uniform(-amount, amount)
    g = 1.0 + RNG.uniform(-amount * 0.4, amount * 0.4)
    return (min(255, c[0] * f), min(255, c[1] * f * g), min(255, c[2] * f * g))


def put(kind, face, P, N, colour, alpha):
    """Triangle corners (n*3, 3) in the wall's frame, their normals, one colour, alpha (one or by corner)."""
    P, N = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
    if face.flip:
        P, N = P.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3), N.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
        if np.ndim(alpha):
            alpha = np.asarray(alpha).reshape(-1, 3)[:, ::-1].ravel()
    n = len(P)
    C = np.empty((n, 4))
    C[:, :3] = linc(colour)
    C[:, 3] = alpha
    STORE.setdefault(kind, []).append((face.at(P), N @ face.M, C))


# The chamfered box: 24 corners, each with its face's own normal, so the chamfers shade as round edges.
_S = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
_V = [(s, a) for s in _S for a in range(3)]
_VI = {v: i for i, v in enumerate(_V)}


def _box_tris():
    faces = []
    for a in range(3):
        o = [i for i in range(3) if i != a]
        for s in (-1, 1):
            loop = []
            for (p, q) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                c = [0, 0, 0]
                c[a], c[o[0]], c[o[1]] = s, p, q
                loop.append(_VI[(tuple(c), a)])
            faces.append(loop)
    for a in range(3):
        o = [i for i in range(3) if i != a]
        for p in (-1, 1):
            for q in (-1, 1):
                c0, c1 = [0, 0, 0], [0, 0, 0]
                c0[a], c1[a] = -1, 1
                for c in (c0, c1):
                    c[o[0]], c[o[1]] = p, q
                faces.append([_VI[(tuple(c0), o[0])], _VI[(tuple(c1), o[0])], _VI[(tuple(c1), o[1])], _VI[(tuple(c0), o[1])]])
    for s in _S:
        faces.append([_VI[(s, 0)], _VI[(s, 1)], _VI[(s, 2)]])
    pos = np.array([[s[i] * (1.0 if i == a else 0.8) for i in range(3)] for s, a in _V])
    tris = []
    for f in faces:
        n = np.cross(pos[f[1]] - pos[f[0]], pos[f[2]] - pos[f[0]])
        if n @ pos[f].mean(0) < 0:
            f = f[::-1]
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
    return np.array(tris)


_BT = _box_tris()
_BS = np.array([s for s, _ in _V], float)
_BA = np.array([a for _, a in _V])
_BN = np.zeros((24, 3))
_BN[np.arange(24), _BA] = _BS[np.arange(24), _BA]
_BF = _BT[:12]


def cbox(kind, face, u0, u1, d0, d1, z0, z1, colour, alpha=0.12, b=0.012, cut=0.0):
    """A box with chamfered edges (b); cut > 0 slices a long one so shadow and dirt can vary along it."""
    if cut:
        n = max(1, int(round((u1 - u0) / cut)))
        for i in range(n):
            a, c = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            cbox(kind, face, a, c, d0, d1, z0, z1, colour, alpha, 0.0 if 0 < i < n - 1 else 0.0)
        return
    lo, hi = np.array([u0, d0, z0], float), np.array([u1, d1, z1], float)
    c, h = (lo + hi) / 2, np.abs(hi - lo) / 2
    b = min(b, 0.45 * h.min())
    if b < 0.0015:
        V = c + _BS * h
        t = _BF
    else:
        V = c + _BS * (h - b)
        V[np.arange(24), _BA] += _BS[np.arange(24), _BA] * b
        t = _BT
    put(kind, face, V[t.ravel()], _BN[t.ravel()], colour, alpha)


def mesh(kind, face, verts, faces, colour, alpha=0.1, smooth=38.0, want=None, closed=False):
    """Any mesh in the wall's frame, smooth across edges flatter than `smooth` degrees. closed: turned
    out by its volume; want: turned to face that way; neither: as wound (anticlockwise from outside)."""
    V = np.asarray(verts, float)
    tris = np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])
    a, b, c = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    n = np.cross(b - a, c - a)
    if (closed and (a * n).sum() - (V.mean(0) * n).sum() < 0) or (want is not None and (n @ np.asarray(want, float)).sum() < 0):
        tris, n = tris[:, ::-1], -n
    area = np.linalg.norm(n, axis=1)
    ok = area > 1e-12
    tris, n, area = tris[ok], n[ok], area[ok]
    if not len(tris):
        return
    un = n / area[:, None]
    by = {}
    for i, t in enumerate(tris):
        for v in t:
            by.setdefault(v, []).append(i)
    cs = math.cos(math.radians(smooth))
    N = np.empty((len(tris), 3, 3))
    for i, t in enumerate(tris):
        for k, v in enumerate(t):
            js = by[v]
            if len(js) == 1:
                N[i, k] = un[i]
                continue
            js = np.array(js)
            s = n[js[un[js] @ un[i] >= cs]].sum(0)
            N[i, k] = s / (np.linalg.norm(s) + 1e-15)
    al = alpha if np.ndim(alpha) == 0 else np.asarray(alpha)[tris.ravel()]
    put(kind, face, V[tris.ravel()], N.reshape(-1, 3), colour, al)


def tube(kind, face, path, r, colour, alpha=0.4, sides=6, flat=1.0, caps=True):
    """A round bar along a polyline; r one radius or one a point; flat squashes it toward the wall (d)."""
    P = [np.array(p, float) for p in path]
    keep = [0] + [i for i in range(1, len(P)) if np.linalg.norm(P[i] - P[i - 1]) > 1e-5]
    R = [r] * len(P) if np.ndim(r) == 0 else list(r)
    P, R = [P[i] for i in keep], [R[i] for i in keep]
    if len(P) < 2:
        return
    ref = np.array([0, 1.0, 0])
    V, F = [], []
    for i, p in enumerate(P):
        t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
        t /= np.linalg.norm(t) + 1e-15
        a = np.cross(t, ref)
        if np.linalg.norm(a) < 0.15:
            a = np.cross(t, [1.0, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        for k in range(sides):
            w = 2 * math.pi * k / sides
            q = R[i] * (math.cos(w) * a + math.sin(w) * b)
            q[1] *= flat
            V.append(p + q)
    for i in range(len(P) - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            F.append((i * sides + k, i * sides + k1, (i + 1) * sides + k1, (i + 1) * sides + k))
    if caps:
        F.append(tuple(range(sides))[::-1])
        F.append(tuple((len(P) - 1) * sides + k for k in range(sides)))
    mesh(kind, face, V, F, colour, alpha, smooth=70 if sides > 4 else 30, closed=True)


def lathe(kind, face, cu, cd, prof, colour, alpha=0.2, n=10, smooth=40):
    """A turned shape: prof [(radius, z)] from the bottom up."""
    V, F = [], []
    for r, z in prof:
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            V.append((cu + r * math.cos(a), cd + r * math.sin(a), z))
    for i in range(len(prof) - 1):
        for k in range(n):
            k1 = (k + 1) % n
            F.append((i * n + k, i * n + k1, (i + 1) * n + k1, (i + 1) * n + k))
    F.append(tuple(range(n))[::-1])
    F.append(tuple((len(prof) - 1) * n + k for k in range(n)))
    mesh(kind, face, V, F, colour, alpha, smooth, closed=True)


def moulding(kind, face, prof, u0, u1, colour, alpha=0.18, ends="ff", base=0.0, step=0.5):
    """A moulding along u: prof [(d, z)] from the top to the bottom, d out from `base`. ends: f = cut
    square, m = mitred, to meet the same moulding coming round the corner."""
    n = max(1, int(round((u1 - u0) / step)))
    k = len(prof)
    V = []
    for i in range(n + 1):
        t = i / n
        for d, z in prof:
            a = u0 - (base + d if ends[0] == "m" else 0.0)
            b = u1 + (base + d if ends[1] == "m" else 0.0)
            V.append((a + (b - a) * t, base + d, z))
    F = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(n) for j in range(k - 1)]
    mesh(kind, face, V, F, colour, alpha, 32, want=(0, 1, 0))
    for e, u, s in ((ends[0], u0, -1), (ends[1], u1, 1)):
        if e == "f":
            for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
                if abs(z0 - z1) > 1e-6 and max(d0, d1) > 1e-6:
                    mesh(kind, face, [(u, base + d0, z0), (u, base + d1, z1), (u, 0.0, z1), (u, 0.0, z0)], [(0, 1, 2, 3)], colour, alpha, want=(s, 0, 0))


def cornice(z0, z1, out, steps="classic"):
    """A classical profile between two heights: fillet, cyma, corona, ovolo, fillet."""
    h = z1 - z0
    pts = [(0, z1), (out, z1), (out, z1 - 0.13 * h)]
    for i in range(1, 6):
        t = i / 5
        pts.append((out * (0.96 - 0.26 * (0.5 - 0.5 * math.cos(math.pi * t))), z1 - (0.13 + 0.25 * t) * h))
    pts += [(out * 0.66, z1 - 0.38 * h), (out * 0.66, z1 - 0.60 * h), (out * 0.46, z1 - 0.62 * h)]
    for i in range(1, 6):
        a = math.pi / 2 * i / 5
        pts.append((out * (0.18 + 0.28 * math.cos(a)), z1 - (0.62 + 0.24 * math.sin(a)) * h))
    pts += [(out * 0.12, z1 - 0.88 * h), (out * 0.12, z0), (0, z0)]
    return pts


# --- Walls ---------------------------------------------------------------------------------------
GRID = 0.30


def wall(face, u0, u1, z0, z1, holes, colour, d=0.0, kind="Stucco", alpha=None, grid=GRID):
    """A wall's face with rectangular holes (u0, u1, z0, z1), cut fine enough for shadow and dirt."""
    us = sorted({u0, u1} | {v for h in holes for v in h[:2] if u0 < v < u1})
    zs = sorted({z0, z1} | {v for h in holes for v in h[2:4] if z0 < v < z1})

    def fine(vs):
        out = [vs[0]]
        for a, b in zip(vs[:-1], vs[1:]):
            n = max(1, int(math.ceil((b - a) / grid - 1e-6)))
            out += [a + (b - a) * (i + 1) / n for i in range(n)]
        return np.array(out)
    us, zs = fine(us), fine(zs)
    uc, zc = (us[1:] + us[:-1]) / 2, (zs[1:] + zs[:-1]) / 2
    keep = np.ones((len(uc), len(zc)), bool)
    for h in holes:
        keep &= ~((uc[:, None] > h[0]) & (uc[:, None] < h[1]) & (zc[None] > h[2]) & (zc[None] < h[3]))
    I, J = np.nonzero(keep)
    a = np.stack([us[I], np.full(len(I), d), zs[J]], 1)
    b = np.stack([us[I + 1], np.full(len(I), d), zs[J]], 1)
    c = np.stack([us[I + 1], np.full(len(I), d), zs[J + 1]], 1)
    e = np.stack([us[I], np.full(len(I), d), zs[J + 1]], 1)
    # in the (u, d, z) frame, out = +d: anticlockwise seen from outside is a, e, c, b there
    P = np.stack([a, e, c, a, c, b], 1).reshape(-1, 3)
    put(kind, face, P, np.tile([0, 1.0, 0], (len(P), 1)), colour, DIRT if alpha is None else alpha)


DIRT = -1.0      # an alpha to be worked out by place at the end (weather())


def quad(kind, face, pts, want, colour, alpha=0.12, cut=0.0):
    p = [np.array(q, float) for q in pts]
    if not cut:
        mesh(kind, face, p, [(0, 1, 2, 3)], colour, alpha, want=want)
        return
    nu = max(1, int(np.linalg.norm(p[1] - p[0]) / cut))
    nv = max(1, int(np.linalg.norm(p[3] - p[0]) / cut))
    V = [(p[0] * (1 - s) + p[1] * s) * (1 - t) + (p[3] * (1 - s) + p[2] * s) * t
         for s in np.linspace(0, 1, nu + 1) for t in np.linspace(0, 1, nv + 1)]
    F = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
    mesh(kind, face, V, F, colour, alpha, want=want)


def reveal(face, h, depth, colour, d=0.0, sill=True):
    u0, u1, z0, z1 = h
    for pts, want in (([(u0, d, z0), (u0, d - depth, z0), (u0, d - depth, z1), (u0, d, z1)], (1, 0, 0)),
                      ([(u1, d, z0), (u1, d - depth, z0), (u1, d - depth, z1), (u1, d, z1)], (-1, 0, 0)),
                      ([(u0, d, z1), (u1, d, z1), (u1, d - depth, z1), (u0, d - depth, z1)], (0, 0, -1)),
                      ([(u0, d, z0), (u1, d, z0), (u1, d - depth, z0), (u0, d - depth, z0)], (0, 0, 1))):
        quad("Stucco", face, pts, want, colour, 0.2)


# --- Windows ---------------------------------------------------------------------------------------
def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    """An alpha the game's Glass lights (or not) at night."""
    r = 0.9
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            break
    return r


def pane(face, u0, u1, z0, z1, d, colour, alpha):
    """One light of glass, tipped a hair so each catches the sky differently."""
    a, b = RNG.gauss(0, 0.006), RNG.gauss(0, 0.006)
    n = np.array([a, 1.0, b]) / math.sqrt(1 + a * a + b * b)
    P = [(u0, d, z0), (u0, d, z1), (u1, d, z1), (u0, d, z0), (u1, d, z1), (u1, d, z0)]
    put("Glass", face, P, np.tile(n, (6, 1)), colour, alpha)


def window(face, u0, u1, z0, z1, across, d=0.0, depth=0.085, tint=RA.GLASS, wall_c=CREAM, up=2, units=1, on=0.24, thick=0.052):
    """An aluminium window in a hole: `units` side by side, each `across` lights wide and two sashes high,
    the meeting rail heavier; a blind down behind some of the lights."""
    reveal(face, (u0, u1, z0, z1), depth + 0.02, wall_c, d)
    g = d - depth                                   # the glass
    f0, f1 = g - 0.01, g + 0.055
    t = thick
    r = room(RNG.random() < on)
    cbox("Enamel", face, u0, u1, f0, f1, z0, z0 + t, FRAME, 0.42, 0.006)
    cbox("Enamel", face, u0, u1, f0, f1, z1 - t, z1, FRAME, 0.42, 0.006)
    for a in (u0, u1 - t):
        cbox("Enamel", face, a, a + t, f0, f1, z0, z1, FRAME, 0.42, 0.006)
    uw = (u1 - u0) / units
    zm = (z0 + z1) / 2
    for k in range(units):
        a, b = u0 + k * uw, u0 + (k + 1) * uw
        if k:
            cbox("Enamel", face, a - 0.055, a + 0.055, f0, f1 + 0.012, z0, z1, FRAME, 0.42, 0.006)
        cbox("Enamel", face, a, b, f0, f1 - 0.008, zm - 0.036, zm + 0.036, FRAME, 0.42, 0.006)
        lw = (b - a) / across
        for i in range(across):
            if i:
                w = 0.030 if units == 1 else 0.013
                cbox("Enamel", face, a + i * lw - w, a + i * lw + w, f0, f1 - 0.02, z0, z1, FRAME, 0.42, 0.005)
            blind = RNG.random() < 0.09
            for (za, zb) in ((z0, zm), (zm, z1)):
                c = tint
                if blind and (zb == z1 or RNG.random() < 0.5):
                    c = (128, 134, 156)
                pane(face, a + i * lw, a + (i + 1) * lw, za, zb, g, jitter(c, 0.07), r)
    # the sill
    LEDGES.append((face, u0 - 0.05, u1 + 0.05, z0, 1.3))


LEDGES = []       # (face, u0, u1, z, reach): where dirt runs down from


def sill(face, u0, u1, z, colour=YELLOW, h=0.13, out=0.10, over=0.09):
    cbox("Stucco", face, u0 - over, u1 + over, -0.02, out, z - h, z, colour, 0.22, 0.014)
    LEDGES.append((face, u0 - over, u1 + over, z - h, 1.1))


# --- Ornament -------------------------------------------------------------------------------------
def leaf(face, u, d, z, ang, length, width, lift=0.03, curl=0.0, colour=TEAL, lobes=3, alpha=0.24):
    """An acanthus leaf in relief: its base at (u, d, z), pointing `ang` degrees from up (clockwise),
    its midrib raised, its edge lobed, its tip curling out by `curl`."""
    a = math.radians(ang)
    ax, side = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
    base = np.array([u, d, z])
    n = lobes * 2 + 1
    V = []
    for i in range(n + 1):
        t = i / n
        w = width / 2 * math.sin(math.pi * min(1.0, 0.16 + 0.84 * t) ** 0.8) ** 0.8 if t < 1 else 0.0
        w *= 1.0 if i % 2 else 0.74
        out = curl * t ** 3
        rib = lift * (1 - 0.65 * t) + out
        c = base + ax * length * (t - 0.10 * curl / max(length, 1e-6) * t ** 4)
        V += [c - side * w + [0, out * 0.96 + 0.002, 0], c + [0, rib, 0], c + side * w + [0, out * 0.96 + 0.002, 0]]
    F = []
    for i in range(n):
        for s in (0, 1):
            F.append((i * 3 + s, i * 3 + s + 1, (i + 1) * 3 + s + 1, (i + 1) * 3 + s))
    mesh("Stucco", face, V, F, colour, alpha, 50, want=(0, 1, 0))
    if curl > 0.03:       # the back of a leaf that stands off the wall
        mesh("Stucco", face, V, F, colour, alpha, 50, want=(0, -1, 0))


def spiral(cu, cz, r0, r1, a0, a1, n=14):
    """Points of a scroll in the wall's plane, angles in degrees anticlockwise from u."""
    out = []
    for i in range(n + 1):
        t = i / n
        r, a = r0 + (r1 - r0) * t, math.radians(a0 + (a1 - a0) * t)
        out.append((cu + r * math.cos(a), cz + r * math.sin(a)))
    return out


def scroll(face, pts, d, r, colour=TEAL, taper=0.45, sides=5):
    n = len(pts)
    tube("Stucco", face, [(u, d, z) for u, z in pts], [r * (1 - (1 - taper) * i / (n - 1)) for i in range(n)], colour, 0.24, sides, 0.9)


def blob(face, u, d, z, ru, rd, rz, colour, alpha=0.24, n=7):
    """A berry, boss or bud: half a ball against the wall."""
    V, F = [(u, d + rd, z)], []
    for j, e in enumerate((50, 12, -20)):
        for k in range(n):
            a = 2 * math.pi * k / n
            c = math.cos(math.radians(e))
            V.append((u + ru * c * math.cos(a), d + rd * math.sin(math.radians(e)), z + rz * c * math.sin(a)))
    for k in range(n):
        k1 = (k + 1) % n
        F.append((0, 1 + k, 1 + k1))
        for j in range(2):
            F.append((1 + j * n + k, 1 + (j + 1) * n + k, 1 + (j + 1) * n + k1, 1 + j * n + k1))
    mesh("Stucco", face, V, F, colour, alpha, 80, want=(0, 1, 0))


def ring(face, u, d, z, r, t, colour, n=18, alpha=0.24, sides=5):
    pts = [(u + r * math.cos(2 * math.pi * k / n), d, z + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    tube("Stucco", face, pts, t, colour, alpha, sides, 1.0, caps=False)


def rosette(face, u, d, z, r, colour=TEAL_D):
    """The round bosses between the windows: a dished ring, eight petals, a button."""
    lathe_d(face, u, z, [(r, d), (r, d + 0.035), (r * 0.90, d + 0.055), (r * 0.78, d + 0.030), (r * 0.74, d + 0.022)], colour, 18)
    for k in range(8):
        leaf(face, u + 0.10 * r * math.sin(k * math.pi / 4), d + 0.022, z + 0.10 * r * math.cos(k * math.pi / 4), k * 45, r * 0.68, r * 0.50, 0.035, 0.0, jitter((110, 154, 146), 0.06), 1)
    blob(face, u, d + 0.03, z, r * 0.24, 0.045, r * 0.24, (150, 186, 160))


def lathe_d(face, u, z, prof, colour, n=16, kind="Stucco", alpha=0.24):
    """A turned shape whose axis comes out of the wall: prof [(radius, d)] from the wall out."""
    V, F = [], []
    for r, d in prof:
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append((u + r * math.cos(a), d, z + r * math.sin(a)))
    for i in range(len(prof) - 1):
        for k in range(n):
            k1 = (k + 1) % n
            F.append((i * n + k, i * n + k1, (i + 1) * n + k1, (i + 1) * n + k))
    F.append(tuple(range(n))[::-1])
    F.append(tuple((len(prof) - 1) * n + k for k in range(n)))
    mesh(kind, face, V, F, colour, alpha, 40, closed=True)


def frame_moulding(face, u0, u1, z0, z1, w, out, colour, d=0.0, alpha=0.18, kind="Stucco"):
    """A picture-frame moulding (its outer edge given), mitred, with a rounded face."""
    prof = [(0.0, 0.0), (0.12, 0.75), (0.35, 1.0), (0.62, 0.86), (0.86, 0.42), (1.0, 0.0)]
    V, F = [], []
    m = len(prof)
    for (u, z, su, sz) in ((u0, z0, 1, 1), (u1, z0, -1, 1), (u1, z1, -1, -1), (u0, z1, 1, -1)):
        for t, h in prof:
            V.append((u + su * t * w, d + h * out, z + sz * t * w))
    for k in range(4):
        k1 = (k + 1) % 4
        for j in range(m - 1):
            F.append((k * m + j, k1 * m + j, k1 * m + j + 1, k * m + j + 1))
    mesh(kind, face, V, F, colour, alpha, 40, want=(0, 1, 0))


def arabesque(face, uc, z0, z1, d, wide=0.34, colour=TEAL):
    """The candelabra of scrolls and leaves on the pilasters' panels."""
    h = z1 - z0
    s = h / 1.30
    Zt = lambda t: z0 + h * t  # noqa: E731
    tube("Stucco", face, [(uc, d, Zt(t)) for t in (0.10, 0.3, 0.55, 0.8, 0.90)], [0.024 * s, 0.020 * s, 0.026 * s, 0.018 * s, 0.012 * s], colour, 0.24, 5)
    leaf(face, uc, d, Zt(0.13), 180, 0.17 * s, 0.13 * s, 0.03, colour=colour, lobes=2)
    leaf(face, uc, d, Zt(0.86), 0, 0.19 * s, 0.14 * s, 0.035, colour=colour, lobes=2)
    for side in (-1, 1):
        for (t, r, a0, turn, w) in ((0.20, 0.075, 250, 400, 1.0), (0.40, 0.088, 250, 420, 1.0), (0.63, 0.078, 240, 400, 0.9)):
            c = (uc + side * wide * 0.30 * w, Zt(t))
            pts = spiral(0, 0, r * s, r * s * 0.22, a0 - 180, a0 - 180 + turn, 16)
            pts = [(c[0] + side * p[0], c[1] + p[1]) for p in pts]
            scroll(face, [(uc, Zt(t) - 0.13 * s)] + pts, d, 0.022 * s, colour)
            blob(face, c[0], d, c[1], 0.022 * s, 0.03, 0.022 * s, colour)
            leaf(face, uc + side * 0.02, d, Zt(t) + 0.05 * s, side * 48, 0.17 * s, 0.105 * s, 0.034, colour=jitter((128, 164, 154), 0.06), lobes=2)
            leaf(face, c[0] + side * 0.02 * s, d, Zt(t) - 0.05 * s, side * 125, 0.14 * s, 0.085 * s, 0.030, colour=jitter((128, 164, 154), 0.06), lobes=1)
        leaf(face, uc, d, Zt(0.78), side * 38, 0.15 * s, 0.07 * s, 0.028, colour=colour, lobes=2)
        leaf(face, uc, d, Zt(0.13), side * 128, 0.15 * s, 0.07 * s, 0.026, colour=colour, lobes=2)
    for t in (0.30, 0.52, 0.745):
        blob(face, uc, d, Zt(t), 0.030 * s, 0.045, 0.034 * s, colour)


def pilaster_panel(face, u0, u1, z0, z1, d, fill=YELLOW):
    """A sunk panel framed in a moulding, with its arabesque."""
    frame_moulding(face, u0, u1, z0, z1, 0.05, 0.035, YELLOW, d)
    arabesque(face, (u0 + u1) / 2, z0 + 0.09, z1 - 0.09, d + 0.004, (u1 - u0) * 0.95)


def capital(face, u0, u1, z0, z1, d):
    """A Corinthian capital on a pilaster: two rows of acanthus, volutes at the corners, an abacus."""
    uc, w, h = (u0 + u1) / 2, u1 - u0, z1 - z0
    cbox("Stucco", face, u0, u1, -0.02, d, z0, z1, TEAL_D, 0.3, 0.01)
    moulding("Stucco", face, [(0, z0 + 0.05), (0.035, z0 + 0.04), (0.045, z0), (0.035, z0 - 0.04), (0, z0 - 0.05)], u0 - 0.02, u1 + 0.02, YELLOW, base=d)
    for row, (n, zb, L, wd, curl, dd) in enumerate(((4, z0 + 0.05, 0.40 * h, 0.27, 0.10, 0.012), (3, z0 + 0.20 * h, 0.50 * h, 0.27, 0.13, 0.004), (4, z0 + 0.40 * h, 0.42 * h, 0.17, 0.10, 0.0))):
        for k in range(n):
            u = uc + (k - (n - 1) / 2) * (w * 0.94 / n)
            leaf(face, u, d + dd, zb, (k - (n - 1) / 2) * 3, L, wd * w / 0.85, 0.045, curl, jitter((124, 162, 154), 0.08), 3)
    for s in (-1, 1):
        c = (uc + s * w * 0.42, z1 - 0.25 * h)
        pts = [(c[0] + s * p[0], c[1] + p[1]) for p in spiral(0, 0, 0.155, 0.025, 200, 200 - 560, 22)]
        scroll(face, [(uc + s * w * 0.12, z0 + 0.48 * h)] + pts, d + 0.09, 0.034, jitter((132, 168, 158), 0.04), 0.6, 6)
        blob(face, c[0], d + 0.07, c[1], 0.03, 0.05, 0.03, TEAL)
    blob(face, uc, d + 0.05, z1 - 0.13 * h, 0.075, 0.08, 0.07, (140, 172, 160))
    moulding("Stucco", face, [(0, z1), (0.12, z1), (0.12, z1 - 0.04), (0.085, z1 - 0.075), (0.07, z1 - 0.10), (0, z1 - 0.10)], u0 - 0.015, u1 + 0.015, jitter(TEAL, 0.03), base=d)


def festoons(face, u0, u1, z0, z1, d, n):
    """The frieze of hanging garlands: leaves and fruit along each swag, a rosette, ribbon and drop at each tie."""
    pitch = (u1 - u0) / n
    h = z1 - z0
    green, fruit = (100, 144, 138), (140, 172, 158)
    for k in range(n + 1):
        u = u0 + k * pitch
        blob(face, u, d, z1 - 0.13 * h, 0.075, 0.09, 0.075, fruit, n=8)
        for a in range(0, 360, 60):
            leaf(face, u, d + 0.01, z1 - 0.13 * h, a, 0.12, 0.075, 0.04, colour=green, lobes=1)
        for i in range(4):
            leaf(face, u, d + 0.015, z1 - (0.24 + 0.14 * i) * h, 180 + (-14 if i % 2 else 14), 0.17, 0.11 - 0.014 * i, 0.045, colour=jitter(green, 0.06), lobes=1)
        for s in (-1, 1):
            if (k == 0 and s < 0) or (k == n and s > 0):
                continue
            tube("Stucco", face, [(u + s * x, d + 0.01, z1 - (0.10 + y) * h) for x, y in ((0.03, 0), (0.12, -0.04), (0.17, 0.10), (0.13, 0.24), (0.19, 0.36))], [0.014, 0.018, 0.016, 0.014, 0.006], green, 0.24, 5, 0.8)
        if k == n:
            continue
        m = 15
        for i in range(m + 1):
            t = i / m
            x = u + 0.05 + (pitch - 0.10) * t
            sag = 4 * t * (1 - t)
            zc = z1 - (0.16 + 0.60 * sag) * h
            slope = math.degrees(math.atan2((0.60 * h) * 4 * (1 - 2 * t), pitch))
            size = 0.074 + 0.052 * sag
            blob(face, x, d, zc, size * 0.85, size * 1.05, size * 0.85, jitter(fruit if i % 2 else green, 0.10), n=6)
            for s in (-1, 1):
                leaf(face, x, d + 0.02, zc, 90 + slope + s * 52 * (1 if t < 0.5 else -1) + (0 if t < 0.5 else 180), size * 2.0, size * 1.05, 0.05, colour=jitter(green, 0.10), lobes=1)


SPIRE = [(0.120, 0.0), (0.155, 0.04), (0.158, 0.11), (0.120, 0.16), (0.100, 0.19), (0.132, 0.23), (0.134, 0.30), (0.100, 0.35), (0.082, 0.38), (0.108, 0.42), (0.108, 0.49),
         (0.080, 0.54), (0.064, 0.57), (0.084, 0.61), (0.082, 0.67), (0.058, 0.72), (0.046, 0.75), (0.060, 0.79), (0.054, 0.85), (0.036, 0.90), (0.026, 1.00), (0.006, 1.16)]


def cove(t):
    """The crown's cove: (out, height) at t from 0 (the wall) to 1 (its lip)."""
    a = t * math.pi / 2
    z0, z1 = RA.CROWN[0] + 0.20, RA.CROWN[1] - 0.16
    return 0.10 + 0.50 * (1 - math.cos(a)), z0 + (z1 - z0) * math.sin(a)


def crown(face, u0, u1, ends, finials):
    z0, z1 = RA.CROWN
    moulding("Stucco", face, cornice(z0 - 0.02, z0 + 0.20, 0.17), u0, u1, YELLOW, ends=ends)
    lip = 0.60
    prof = [(0.0, z1), (lip + 0.07, z1), (lip + 0.07, z1 - 0.07), (lip + 0.02, z1 - 0.10), (lip, z1 - 0.16)]
    prof += [cove(1 - i / 10) for i in range(11)] + [(0.0, z0 + 0.19)]
    moulding("Stucco", face, prof, u0, u1, YELLOW, ends=ends)
    for u in finials:
        # the bracket: a strap laid on the cove, a leaf on it, its foot a drop
        hw = 0.15
        V, F = [], []
        pts = [cove(i / 9) for i in range(10)] + [(lip + 0.09, z1 - 0.09), (lip + 0.11, z1 + 0.02)]
        for i, (o, z) in enumerate(pts):
            t = i / (len(pts) - 1)
            bulge = 0.055 + 0.030 * math.sin(math.pi * t)
            nx, nz = math.cos(t * 1.5), -math.sin(t * 1.5)
            for (s, b) in ((-1, 0.0), (-0.82, 1.0), (-0.3, 0.78), (0, 1.1), (0.3, 0.78), (0.82, 1.0), (1, 0.0)):
                V.append((u + s * hw, o + nx * bulge * b, z + nz * bulge * b))
        for i in range(len(pts) - 1):
            for s in range(6):
                F.append((i * 7 + s, i * 7 + s + 1, (i + 1) * 7 + s + 1, (i + 1) * 7 + s))
        mesh("Stucco", face, V, F, jitter(TEAL, 0.05), 0.24, 40, want=(0, 1, -0.4))
        leaf(face, u, 0.13, z0 + 0.24, 180, 0.24, 0.19, 0.05, 0.0, jitter(TEAL, 0.05), 2)
        blob(face, u, 0.13, z0 + 0.24, 0.09, 0.09, 0.06, TEAL)
        # the pedestal and its spire
        spire(face, u, lip - 0.06, z1)


def spire(face, u, d, z):
    cbox("Stucco", face, u - 0.125, u + 0.125, d - 0.125, d + 0.125, z, z + 0.05, TEAL, 0.24, 0.01)
    cbox("Stucco", face, u - 0.10, u + 0.10, d - 0.10, d + 0.10, z + 0.05, z + 0.12, TEAL, 0.24, 0.01)
    lathe("Stucco", face, u, d, [(r, z + 0.10 + h * (RA.FINIAL_TOP - z - 0.10) / 1.16) for r, h in SPIRE], jitter((112, 154, 148), 0.06), 0.24, 9)


# --- Letters ---------------------------------------------------------------------------------------
_fonts = {}


def text(face, words, font, size_z, u, z, d0, depth, colour, kind="Enamel", alpha=0.35, bold=0.0, bevel=0.006, width=None, centre=True, side=None, hollow=False):
    """Letters size_z high (their capitals) from the wall's d0 out by depth: a font's outlines as solid shapes."""
    if font not in _fonts:
        _fonts[font] = bpy.data.fonts.load(FONTS + font)
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.font, cu.size, cu.offset = words, _fonts[font], 1.0, bold
    cu.resolution_u = 5
    o = bpy.data.objects.new("t", cu)
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    h = o.dimensions.y or 1.0
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = 0.5, 0.0, 0
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    V = np.array([v.co for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    zz = V[:, 2].copy()
    s = size_z / h
    lo, hi = V[:, :2].min(0), V[:, :2].max(0)
    su = s if width is None else width / (hi[0] - lo[0])
    U = (V[:, 0] - (lo[0] + hi[0]) / 2 * (1 if centre else 0) - (0 if centre else lo[0])) * su + u
    P = np.stack([U, d0 + (zz + 0.5) * depth, (V[:, 1] - lo[1]) * s + z], 1)
    front = [f for f in F if min(zz[list(f)]) > 0.49]
    sides = [f for f in F if min(zz[list(f)]) < 0.0 < max(zz[list(f)])]
    mesh(kind, face, P, front, colour, alpha, want=(0, 1, 0))
    # the sides: Blender winds them outward in its own frame; (u, z, d) is right-handed as x, y, z there,
    # so in (u, d, z) they are turned over
    if sides:
        mesh("Enamel", face, P, [f[::-1] for f in sides], side or colour, 0.35, 30)
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    return (hi[0] - lo[0]) * su


GLOBE_HOLES = [
    # the Americas and the edge of Africa and Europe, cut out of the disc (unit circle)
    [(-0.60, 0.62), (-0.30, 0.80), (0.02, 0.86), (0.10, 0.72), (-0.02, 0.60), (0.12, 0.52), (0.00, 0.40), (-0.12, 0.30), (-0.10, 0.20), (-0.24, 0.26), (-0.30, 0.14), (-0.16, 0.06), (-0.22, 0.02), (-0.44, 0.18), (-0.58, 0.34), (-0.74, 0.44)],
    [(-0.16, 0.02), (0.06, 0.04), (0.20, -0.06), (0.40, -0.16), (0.32, -0.36), (0.18, -0.50), (0.10, -0.66), (0.02, -0.84), (-0.06, -0.80), (-0.04, -0.56), (-0.12, -0.34), (-0.26, -0.14)],
    [(0.62, 0.52), (0.78, 0.48), (0.90, 0.30), (0.93, 0.10), (0.80, 0.04), (0.62, 0.12), (0.54, 0.28)],
    [(0.34, 0.80), (0.50, 0.76), (0.56, 0.64), (0.42, 0.62), (0.34, 0.70)],
]


def globe(face, u, z, r, d0, depth, colour=GOLD):
    """The WPM globe: a gold disc with the continents cut out of it."""
    cu = bpy.data.curves.new("g", "CURVE")
    cu.dimensions, cu.fill_mode, cu.extrude = "2D", "BOTH", 0.5
    for loop in [[(math.cos(2 * math.pi * k / 40), math.sin(2 * math.pi * k / 40)) for k in range(40)]] + GLOBE_HOLES:
        sp = cu.splines.new("POLY")
        sp.points.add(len(loop) - 1)
        for p, q in zip(sp.points, loop):
            p.co = (q[0], q[1], 0, 1)
        sp.use_cyclic_u = True
    o = bpy.data.objects.new("g", cu)
    scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    V = np.array([v.co for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    P = np.stack([u + V[:, 0] * r, d0 + (V[:, 2] + 0.5) * depth, z + V[:, 1] * r], 1)
    mesh("Enamel", face, P, [f for f in F if min(V[list(f), 2]) > 0.49], colour, 0.33, want=(0, 1, 0))
    for f in F:
        if min(V[list(f), 2]) < 0 < max(V[list(f), 2]):
            # each side quad faces out of the solid: away from the disc's middle on the rim, toward it in the holes
            q = P[list(f)]
            m = V[list(f), :2].mean(0)
            rim = np.linalg.norm(m) > 0.985
            e = V[f[1], :2] - V[f[0], :2]
            if np.linalg.norm(e) < 1e-6:
                e = V[f[2], :2] - V[f[1], :2]
            w = np.array([m[0], 0, m[1]]) if rim else -np.array([e[1], 0, -e[0]])
            mesh("Enamel", face, q, [tuple(range(len(f)))], (150, 120, 70), 0.4, want=w)
    o.to_mesh_clear()
    bpy.data.objects.remove(o)


# --- The tower's front -------------------------------------------------------------------------------
PIL = 0.10            # the pilasters stand this far out
SETBACK = -0.06       # the window bays' wall, behind the piers


def tower_front():
    E = EAST
    holes = [(a, b, z0, z1) for a, b, n in RA.COLS for z0, z1 in RA.ROWS]
    mez = [(1.15, 4.00, RA.MEZZ[0], RA.MEZZ[1]), (4.74, 8.10, RA.MEZZ[0], RA.MEZZ[1])]
    wall(E, T0, T1, RA.AWNING[1] - 0.25, RA.CORNICE[0] + 0.02, mez, (232, 224, 206))
    wall(E, T0, T1, RA.CORNICE[0], RA.CROWN[0] + 0.1, holes, CREAM)
    for a, b, z0, z1 in mez:
        reveal(E, (a, b, z0, z1), 0.14, CREAM)
        r = room(False)
        n = 3
        for k in range(n):
            u0, u1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            pane(E, u0, u1, z0, z1, -0.12, jitter(RA.GLASS_CLEAR, 0.08), r)
            cbox("Enamel", E, u0 - 0.03, u0 + 0.03, -0.13, -0.05, z0, z1, FRAME, 0.42, 0.006)
        cbox("Enamel", E, b - 0.05, b, -0.13, -0.05, z0, z1, FRAME, 0.42, 0.006)
        for z in (z0, z1 - 0.05):
            cbox("Enamel", E, a, b, -0.13, -0.05, z, z + 0.05, FRAME, 0.42, 0.006)

    # windows, their sills, and the spandrels between them
    for c, (a, b, n) in enumerate(RA.COLS):
        for k, (z0, z1) in enumerate(RA.ROWS):
            window(E, a, b, z0, z1, n)
            if k == 0 or k == 6:
                sill(E, a, b, z0, YELLOW if k else CREAM, 0.10, 0.07, 0.06)
            else:
                sill(E, a, b, z0, YELLOW, 0.12, 0.085, 0.10)
            if 1 <= k <= 4:
                p0, p1 = z1 + 0.13, RA.ROWS[k + 1][0] - 0.20
                frame_moulding(E, a - 0.04, b + 0.04, p0, p1, 0.075, 0.045, (238, 226, 198))
                frame_moulding(E, a + 0.09, b - 0.09, p0 + 0.13, p1 - 0.13, 0.03, 0.018, CREAM)
                rosette(E, (a + b) / 2, 0.004, (p0 + p1) / 2, 0.165)

    # pilasters: the shaft from the sign band to the capitals; panelled ones at the second floor and the top
    for i, (a, b) in enumerate(RA.PILASTERS):
        z0, z1 = RA.SIGN_BAND[1], RA.CAPITAL[0]
        n = 12
        for k in range(n):
            wall(E, a, b, z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n, [], YELLOW, PIL)
        for u, w in ((a, (-1, 0, 0)), (b, (1, 0, 0))):
            for lo, hi, dd in ((z0, z1, PIL), (RA.CORNICE[1], RA.SIGN_BAND[0], PIL), (RA.SWAGS[1], RA.CROWN[0], PIL)):
                quad("Stucco", E, [(u, 0, lo), (u, 0, hi), (u, dd, hi), (u, dd, lo)], w, YELLOW, 0.2)
        for e in (a, b):      # an arris bead down each edge
            tube("Stucco", E, [(e, PIL, z) for z in np.linspace(z0, z1, 14)], 0.012, YELLOW, 0.2, 5)
        cbox("Stucco", E, a - 0.04, b + 0.04, 0, PIL + 0.05, z0, z0 + 0.22, YELLOW, 0.25, 0.02)
        moulding("Stucco", E, [(0, z0 + 0.32), (0.02, z0 + 0.30), (0.05, z0 + 0.22), (0, z0 + 0.22)], a - 0.02, b + 0.02, YELLOW, base=PIL)
        capital(E, a - 0.01, b + 0.01, *RA.CAPITAL, PIL)
        # second floor: a plinth and the panel
        lo, hi = RA.CORNICE[1], RA.SIGN_BAND[0]
        wall(E, a, b, lo, hi, [], YELLOW, PIL)
        cbox("Stucco", E, a - 0.045, b + 0.045, 0, PIL + 0.05, lo, lo + 0.42, YELLOW, 0.25, 0.02)
        moulding("Stucco", E, [(0, lo + 0.52), (0.03, lo + 0.48), (0.05, lo + 0.42), (0, lo + 0.42)], a - 0.02, b + 0.02, YELLOW, base=PIL)
        pilaster_panel(E, a + 0.15, b - 0.15, lo + 0.62, hi - 0.08, PIL)
        # the top storey
        lo, hi = RA.SWAGS[1], RA.CROWN[0]
        wall(E, a, b, lo, hi, [], YELLOW, PIL)
        cbox("Stucco", E, a - 0.03, b + 0.03, 0, PIL + 0.035, lo, lo + 0.26, YELLOW, 0.25, 0.015)
        pilaster_panel(E, a + 0.19, b - 0.19, lo + 0.36, hi - 0.14, PIL)
        LEDGES.append((EAST, a, b, RA.SWAGS[0], 2.2))

    # the cornice over the ground storey: yellow over white, breaking forward under the pilasters
    z0, z1 = RA.CORNICE
    moulding("Stucco", E, cornice(z0, z1, 0.30), T0, T1, YELLOW, ends="mf")
    cbox("Stucco", E, T0 - 0.02, T1, 0, 0.05, z0 - 0.16, z0 - 0.04, CREAM, 0.25, 0.01)
    frame_moulding(E, T0 + 0.05, T1 - 0.1, 4.66, 5.22, 0.035, 0.03, (222, 214, 196))
    LEDGES.append((E, T0, T1, z0 - 0.1, 1.2))

    # the sign band
    z0, z1 = RA.SIGN_BAND
    cbox("Stucco", E, T0 - 0.0, T1, 0, 0.14, z0 + 0.08, z1 - 0.26, YELLOW, 0.24, 0.01)
    moulding("Stucco", E, cornice(z1 - 0.30, z1, 0.36), T0, T1, YELLOW, ends="mf")
    moulding("Stucco", E, [(0, z0 + 0.10), (0.17, z0 + 0.10), (0.175, z0 + 0.05), (0.13, z0), (0, z0 - 0.02)], T0, T1, YELLOW, ends="ff")
    text(E, "WORLD PRECIOUS METALS", "Times New Roman Bold.ttf", 0.27, 5.95, z0 + 0.16, 0.14, 0.035, (150, 122, 78), width=4.75, bold=0.004)
    LEDGES.append((E, T0, T1, z0, 1.0))

    # the swags between two mouldings
    z0, z1 = RA.SWAGS
    cbox("Stucco", E, T0 - 0.13, T1 + 0.13, 0, 0.13, z0, z1 - 0.05, YELLOW, 0.2, 0.01)
    moulding("Stucco", E, cornice(z0, z0 + 0.20, 0.13), T0, T1, YELLOW, ends="mm", base=0.13)
    moulding("Stucco", E, cornice(z1 - 0.26, z1, 0.34), T0, T1, YELLOW, ends="mm", base=0.10)
    festoons(E, T0 + 0.45, T1 - 0.45, z0 + 0.19, z1 - 0.25, 0.13, 7)
    LEDGES.append((E, T0, T1, z0, 1.5))

    # the crown: eleven spires along the front, one round each corner
    lefts = [T0 + 0.05 + (T1 - T0 - 0.10) * k / 10 for k in range(11)]
    crown(E, T0, T1, "mm", lefts)
    wall(E, T0, T1, RA.CROWN[0], RA.CROWN[1] - 0.05, [], CREAM)
    for face, u0, u1, ends in ((TOWER_N, 0.0, 0.95, "mf"), (Face((T0, 0), (0, 1), (-1, 0)), 0.0, 0.95, "mf")):
        crown(face, u0, u1, ends, [0.52])
        z0, z1 = RA.SWAGS
        cbox("Stucco", face, 0, 0.95, 0, 0.13, z0, z1 - 0.05, YELLOW, 0.2, 0.01)
        moulding("Stucco", face, cornice(z0, z0 + 0.20, 0.13), 0, 0.95, YELLOW, ends="mf", base=0.13)
        moulding("Stucco", face, cornice(z1 - 0.26, z1, 0.34), 0, 0.95, YELLOW, ends="mf", base=0.10)

    balcony(8.86, 10.96)
    balcony(1.06, 3.16)


def balcony(u0, u1):
    """A shallow iron balcony on two teal consoles: bellied balusters under a flat rail."""
    E = EAST
    z = 8.72
    out = 0.78
    cbox("Stucco", E, u0, u1, 0.0, out, z, z + 0.12, CREAM, 0.3, 0.02)
    moulding("Stucco", E, [(0, z), (0.05, z), (0.03, z - 0.05), (0, z - 0.09)], u0 + 0.02, u1 - 0.02, YELLOW, base=out - 0.10)
    for uc in (u0 + 0.30, u1 - 0.30):
        console(E, uc, z)
    top, low = z + 0.94, z + 0.20
    i0, i1, dd = u0 + 0.05, u1 - 0.05, out - 0.05
    loop = [(i0, 0.02), (i0, dd), (i1, dd), (i1, 0.02)]
    for zz, r in ((top, 0.021), (top - 0.10, 0.011), (low, 0.013)):
        for (a, b) in zip(loop[:-1], loop[1:]):
            tube("Enamel", E, [(a[0], a[1], zz), (b[0], b[1], zz)], r, IRON, 0.5, 6)
    cbox("Enamel", E, i0 - 0.02, i1 + 0.02, dd - 0.022, dd + 0.022, top + 0.012, top + 0.026, IRON, 0.45, 0.004)
    belly = [(0.0, 0.0), (0.045, 0.05), (0.10, 0.13), (0.115, 0.20), (0.085, 0.30), (0.03, 0.39), (0.0, 0.48), (0.0, 0.64)]

    def baluster(u, d, ou, od, r=0.0085):
        tube("Enamel", E, [(u + ou * o, d + od * o, low + h) for o, h in belly], r, IRON, 0.5, 5)
    n = int(round((i1 - i0) / 0.115))
    for k in range(1, n):
        baluster(i0 + (i1 - i0) * k / n, dd, 0, 1)
    for u, s in ((i0, -1), (i1, 1)):
        for k in range(1, 6):
            baluster(u, 0.02 + (dd - 0.02) * k / 6, s, 0)
        tube("Enamel", E, [(u, dd, z + 0.12), (u, dd, top + 0.03)], 0.016, IRON, 0.5, 6)
        blob3("Enamel", E, u, dd, top + 0.055, 0.032, IRON)
    # rings between the upper rails
    for k in range(n):
        u = i0 + (i1 - i0) * (k + 0.5) / n
        pts = [(u + 0.036 * math.cos(a), dd, top - 0.05 + 0.036 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)]
        tube("Enamel", E, pts, 0.006, IRON, 0.5, 4, caps=False)


def blob3(kind, face, u, d, z, r, colour, alpha=0.45):
    lathe(kind, face, u, d, [(r * 0.2, z - r * 0.97), (r * 0.75, z - r * 0.66), (r, z), (r * 0.75, z + r * 0.66), (r * 0.2, z + r * 0.97)], colour, alpha, 8, 80)


def console(face, uc, ztop, w=0.26, h=0.52, out=0.52):
    """A scrolled bracket: an S in profile, ribbed on its face."""
    prof = [(out, ztop), (out, ztop - 0.07)]
    for a in np.linspace(60, -110, 9):
        prof.append((out - 0.13 + 0.13 * math.cos(math.radians(a)), ztop - 0.19 + 0.12 * math.sin(math.radians(a))))
    for t in np.linspace(0.15, 1, 6):
        prof.append((0.30 - 0.20 * t ** 0.8, ztop - 0.31 - (h - 0.36) * t))
    prof += [(0.09, ztop - h), (0.0, ztop - h - 0.03)]
    V, F = [], []
    ribs = ((-1, 0.0), (-0.80, 0.022), (-0.62, 0.0), (-0.24, 0.018), (0.24, 0.018), (0.62, 0.0), (0.80, 0.022), (1, 0.0))
    for d, z in prof:
        for s, r in ribs:
            V.append((uc + s * w / 2, d + r, z))
    m = len(ribs)
    for i in range(len(prof) - 1):
        for j in range(m - 1):
            F.append((i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j))
    mesh("Stucco", face, V, F, TEAL, 0.24, 40, want=(0, 1, 0))
    for s in (-1, 1):
        for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
            mesh("Stucco", face, [(uc + s * w / 2, d0, z0), (uc + s * w / 2, d1, z1), (uc + s * w / 2, 0, z1), (uc + s * w / 2, 0, z0)], [(0, 1, 2, 3)], TEAL_D, 0.3, want=(s, 0, 0))
        ringp = spiral(out - 0.13, ztop - 0.19, 0.10, 0.02, 60, -400, 16)
        tube("Stucco", face, [(uc + s * (w / 2 + 0.004), d, z) for d, z in ringp], 0.013, TEAL, 0.24, 4)
    leaf(face, uc, 0.16, ztop - h + 0.02, 180, 0.16, 0.2, 0.04, 0, TEAL, 2)


# --- The tower's sides and back --------------------------------------------------------------------------
def tower_sides():
    top, step = RA.SIDE_TOP, RA.STEP_Y
    low = RA.CROWN[1] - 0.02
    rows = RA.ROWS
    # the north side, over the wing's roof
    N = TOWER_N
    hs = [(1.55, 2.55, z0, z1) for z0, z1 in rows[2:]] + [(9.15, 10.15, z0, z1) for z0, z1 in rows[2:]]
    slots = [(13.0, 14.7, z1 - 0.36, z1) for z0, z1 in rows[2:]]
    wall(N, 0.0, RA.TOWER_D, 10.6, low, hs + slots, SIDE)
    wall(N, step, RA.TOWER_D, low, top, [], SIDE)
    for h in hs:
        window(N, *h, 2, wall_c=SIDE, tint=RA.GLASS_CLEAR if RNG.random() < 0.6 else (150, 158, 168))
        sill(N, h[0], h[1], h[2], SIDE, 0.09, 0.06, 0.05)
    for a, b, z0, z1 in slots:                                  # the stair's long slots, barred
        reveal(N, (a, b, z0, z1), 0.25, SIDE)
        quad("Enamel", N, [(a, -0.25, z0), (b, -0.25, z0), (b, -0.25, z1), (a, -0.25, z1)], (0, 1, 0), (40, 40, 42), 0.8)
        for z in (z0 + 0.12, z0 + 0.24):
            tube("Enamel", N, [(a, -0.03, z), (b, -0.03, z)], 0.012, (150, 150, 150), 0.5, 5)
    sign_row(N, 4.35, 9.75, 27.25, 0.92)
    # the south side: the front block, the light court, the rear block
    S = SOUTH
    Y = lambda y: RA.TOWER_D - y  # noqa: E731
    c0, c1 = RA.COURT
    hs = [(Y(2.98), Y(2.08), z0, z1) for z0, z1 in rows[1:]]
    wall(S, Y(c0), Y(0), 0.0, low, hs, SIDE)
    wall(S, Y(c0), Y(step), low, top, [], SIDE)
    hr = [(Y(12.75), Y(11.75), z0, z1) for z0, z1 in rows[1:]]
    wall(S, 0.0, Y(c1), 0.0, 27.75, hr, SIDE)
    for h in hs + hr:
        window(S, *h, 2, wall_c=SIDE, tint=RA.GLASS_CLEAR if RNG.random() < 0.7 else (150, 158, 168))
        sill(S, h[0], h[1], h[2], SIDE, 0.09, 0.06, 0.05)
    sign_row(S, Y(5.55), Y(1.25), 27.35, 0.86)
    x1 = T0 + RA.COURT_IN
    for face, u0, u1, cols in ((Face((T0, c0), (-1, 0), (0, 1)), -RA.COURT_IN, 0.0, [(-2.3, -1.4)]),          # faces the court from the front
                               (Face((x1, c1), (0, -1), (-1, 0)), 0.0, c1 - c0, [(0.5, 1.3), (2.2, 3.0)]),
                               (Face((T0, c1), (1, 0), (0, -1)), 0.0, RA.COURT_IN, [(1.2, 2.1)])):
        h = [(a, b, z0, z1) for a, b in cols for z0, z1 in rows[1:]]
        wall(face, u0, u1, 0.0, 27.75, h, SIDE, grid=0.45)
        for q in h:
            window(face, *q, 2, wall_c=SIDE, tint=RA.GLASS_CLEAR)
            sill(face, q[0], q[1], q[2], SIDE, 0.09, 0.06, 0.05)
    # the west wall, with its fire escape
    B = WEST
    X = lambda x: W - x  # noqa: E731
    hb = [(X(b), X(a), z0, z1) for a, b in ((2.2, 3.3), (5.0, 6.1), (8.4, 9.5)) for z0, z1 in rows[1:]]
    wall(B, X(T1), X(T0), 0.0, 27.75, hb, SIDE, grid=0.45)
    for h in hb:
        window(B, *h, 2, wall_c=SIDE, tint=RA.GLASS_CLEAR)
    fire_escape(B, X(9.9), X(6.7), [z0 - 0.15 for z0, z1 in rows[1:]])
    # the roof and the parapets' tops
    zr = 26.6
    for xa, xb, ya, yb in ((T0, T1, 0.1, c0), (x1, T1, c0, c1), (T0, T1, c1, RA.TOWER_D)):
        quad("Stucco", FLAT, [(xa, ya, zr), (xb, ya, zr), (xb, yb, zr), (xa, yb, zr)], (0, 0, 1), RA.ROOF_C, 0.5, 1.0)
    p = 0.28
    for (a, b, c, d, z) in ((T1 - p, T1, step, RA.TOWER_D, top), (T0, T0 + p, step, c0, top), (T0, T0 + p, c1, RA.TOWER_D, 27.75),
                            (T0, T1 - p, RA.TOWER_D - p, RA.TOWER_D, 27.75), (T0, x1, c0 - p, c0, 27.75), (x1, x1 + p, c0 - p, c1 + p, 27.75), (T0, x1, c1, c1 + p, 27.75)):
        cbox("Stucco", FLAT, a + 0.012, b - 0.012, c + 0.012, d - 0.012, zr, z, SIDE, 0.25, 0.0)
        cbox("Stucco", FLAT, a - 0.03, b + 0.03, c - 0.03, d + 0.03, z, z + 0.07, (214, 204, 186), 0.35, 0.015)
    for a in (T0, T1 - p):
        cbox("Stucco", FLAT, a, a + p, 0.0, step, zr, low, SIDE, 0.25, 0.0)
    cbox("Stucco", FLAT, T0, T1, 0.0, 0.3, zr, low, SIDE, 0.25, 0.0)
    # the stair and lift head, the cooling plant
    cbox("Stucco", FLAT, 6.6, 11.0, 10.4, 14.6, zr, 29.4, SIDE, 0.3, 0.02)
    cbox("Stucco", FLAT, 6.5, 11.1, 10.3, 14.7, 29.4, 29.5, (206, 198, 182), 0.4, 0.015)
    for x, y, w, h in ((4.9, 11.0, 1.5, 1.1), (8.0, 5.4, 2.0, 1.4), (5.2, 5.0, 1.2, 0.9)):
        cbox("Enamel", FLAT, x, x + w, y, y + w * 0.8, zr + 0.15, zr + h, (168, 170, 168), 0.55, 0.02)


def sign_row(face, u0, u1, z, h):
    """A row sign on a wall: the globe, then WPM."""
    r = h * 0.60
    globe(face, u0 + r, z + h / 2, r, 0.03, 0.05)
    a = u0 + 2 * r + 0.18
    text(face, "WPM", "SuperClarendon.ttc", h, (a + u1) / 2, z, 0.03, 0.06, GOLD, bold=0.028, width=u1 - a)


def sign_stack(face, u, w):
    """The corner's upright sign: the globe over W, P, M."""
    globe(face, u, 8.80, 0.36, 0.03, 0.06)
    for ch, z in (("W", 7.68), ("P", 6.90), ("M", 6.12)):
        text(face, ch, "SuperClarendon.ttc", 0.60, u, z, 0.03, 0.06, GOLD, bold=0.028, width={"W": w, "P": w * 0.78, "M": w}[ch])


def fire_escape(face, u0, u1, floors):
    c = (92, 90, 88)
    for z in floors:
        cbox("Enamel", face, u0, u1, 0.05, 1.0, z - 0.05, z, c, 0.6, 0.0)
        for zz in (z + 0.5, z + 1.0):
            tube("Enamel", face, [(u0, 0.03, zz), (u0, 1.0, zz), (u1, 1.0, zz), (u1, 0.03, zz)], 0.018, c, 0.6, 4)
        for u in np.linspace(u0, u1, 7):
            tube("Enamel", face, [(u, 1.0, z), (u, 1.0, z + 1.0)], 0.012, c, 0.6, 4)
    for a, b in zip(floors[:-1], floors[1:]):
        for d in (0.30, 0.85):
            tube("Enamel", face, [(u0 + 0.4, d, a), (u1 - 0.5, d, b)], 0.03, c, 0.6, 4)
        for k in range(1, 12):
            t = k / 12
            cbox("Enamel", face, u0 + 0.4 + (u1 - u0 - 0.9) * t - 0.11, u0 + 0.4 + (u1 - u0 - 0.9) * t + 0.11, 0.30, 0.85, a + (b - a) * t - 0.015, a + (b - a) * t + 0.01, c, 0.6, 0.0)


# --- The corner wing -----------------------------------------------------------------------------------
def rough_panel(face, u0, u1, z0, z1):
    """A yellow frame round a field of blue roughcast."""
    cbox("Stucco", face, u0, u1, -0.01, 0.035, z0, z1, YELLOW, 0.2, 0.012)
    frame_moulding(face, u0 + 0.10, u1 - 0.10, z0 + 0.10, z1 - 0.10, 0.05, 0.03, YELLOW, 0.035)
    a, b, c, e = u0 + 0.15, u1 - 0.15, z0 + 0.15, z1 - 0.15
    nu, nz = max(2, int((b - a) / 0.045)), max(2, int((e - c) / 0.045))
    V = [(a + (b - a) * (i + (RNG.uniform(-0.3, 0.3) if 0 < i < nu else 0)) / nu, 0.037 + (RNG.random() ** 2 * 0.030 if 0 < i < nu and 0 < j < nz else 0),
          c + (e - c) * (j + (RNG.uniform(-0.3, 0.3) if 0 < j < nz else 0)) / nz) for i in range(nu + 1) for j in range(nz + 1)]
    F = [(i * (nz + 1) + j, (i + 1) * (nz + 1) + j, (i + 1) * (nz + 1) + j + 1, i * (nz + 1) + j + 1) for i in range(nu) for j in range(nz)]
    mesh("Stucco", face, V, F, RA.BLUE_ROUGH, 0.15, 25, want=(0, 1, 0))
    LEDGES.append((face, u0, u1, z0, 0.7))


def wing_wall(face, u0, u1, cols, ends, keys, mezz):
    """One street front of the wing: cols [(u0, u1, units)]."""
    holes = [(a, b, *RA.WING_L2) for a, b, n in cols] + [(a, b, *RA.WING_L3) for a, b, n in cols]
    mh = [(a, b, *RA.MEZZ_WING) for a, b in mezz]
    wall(face, u0, u1, RA.AWNING[1] - 0.25, RA.KEY[0] + 0.02, mh, (230, 218, 194))
    wall(face, u0, u1, RA.KEY[0], RA.EAVE_Z + 0.15, holes, CREAM)
    for a, b, z0, z1 in mh:
        reveal(face, (a, b, z0, z1), 0.12, CREAM)
        r = room(RNG.random() < 0.3)
        pane(face, a, b, z0, z1, -0.10, jitter(RA.GLASS_CLEAR, 0.1), r)
        for q in ((a, a + 0.04, z0, z1), (b - 0.04, b, z0, z1), (a, b, z0, z0 + 0.04), (a, b, z1 - 0.04, z1)):
            cbox("Enamel", face, q[0], q[1], -0.11, -0.05, q[2], q[3], (92, 88, 84), 0.5, 0.004)
    for a, b, n in cols:
        units, across = (2, 2) if n == 4 else (1, 2)
        window(face, a, b, *RA.WING_L2, across, units=units)
        window(face, a, b, *RA.WING_L3, across, units=units)
        sill(face, a, b, RA.WING_L3[0], YELLOW, 0.16, 0.12, 0.13)
        rough_panel(face, a - 0.08, b + 0.08, RA.WING_L2[1] + 0.26, RA.WING_L3[0] - 0.26)
    # the yellow course between the second-floor windows
    cuts = [u0] + [v for a, b, n in cols for v in (a, b)] + [u1]
    for a, b in zip(cuts[::2], cuts[1::2]):
        cbox("Stucco", face, a, b, -0.01, 0.012, RA.KEY[1], RA.KEY[1] + 0.34, YELLOW, 0.25, 0.004, 0.5)
    # the band of long panels between a white cornice and a yellow roll
    z0, z1 = RA.KEY
    moulding("Stucco", face, cornice(z1 - 0.20, z1, 0.22), u0, u1, CREAM, ends=ends)
    cbox("Stucco", face, u0, u1, -0.01, 0.05, z0 + 0.10, z1 - 0.18, YELLOW, 0.24, 0.0, 0.5)
    moulding("Stucco", face, [(0, z0 + 0.13), (0.10, z0 + 0.12), (0.125, z0 + 0.07), (0.10, z0 + 0.02), (0.04, z0), (0, z0 - 0.03)], u0, u1, YELLOW, ends=ends)
    n = keys
    p = (u1 - u0 - 0.12) / n
    for k in range(n):
        a = u0 + 0.06 + k * p
        frame_moulding(face, a + 0.07, a + p - 0.07, z0 + 0.22, z1 - 0.26, 0.045, 0.022, BLUE, 0.05)
    cbox("Stucco", face, u0, u1, 0.04, 0.062, z0 + 0.135, z0 + 0.165, BLUE, 0.2, 0.0, 1.0)
    LEDGES.append((face, u0, u1, z0, 1.0))
    # the frieze: medallions, round and square by turns, with a bar between each
    z0, z1 = RA.FRIEZE
    cbox("Stucco", face, u0, u1, -0.01, 0.05, z0, z1 + 0.1, YELLOW, 0.2, 0.0, 0.5)
    moulding("Stucco", face, [(0, z0 + 0.06), (0.05, z0 + 0.05), (0.06, z0), (0.02, z0 - 0.05), (0, z0 - 0.06)], u0, u1, YELLOW, ends=ends, base=0.04)
    n = int(round((u1 - u0) / 0.98))
    for k in range(n):
        u = u0 + (u1 - u0) * (k + 0.5) / n
        zc = (z0 + z1) / 2 + 0.03
        if k % 2:
            lathe_d(face, u, zc, [(0.105, 0.05), (0.105, 0.075), (0.08, 0.085), (0.055, 0.065), (0.0, 0.10)], TEAL_D, 14)
        else:
            lathe_d(face, u, zc, [(0.125, 0.05), (0.11, 0.08), (0.05, 0.07), (0.0, 0.105)], TEAL_D, 4)
        cbox("Stucco", face, u + 0.5 * (u1 - u0) / n - 0.012, u + 0.5 * (u1 - u0) / n + 0.012, 0.04, 0.07, zc - 0.09, zc + 0.09, TEAL, 0.24, 0.004)


def pent_roof(face, u0, u1, hip0, hip1):
    """The pent roof over a wall: barrel tiles (each one modelled), its eave on rafter tails. hip: which
    end is cut back at 45 degrees to meet the other street's roof (1) or square (0)."""
    e, z0 = RA.EAVE_OUT, RA.EAVE_Z
    back, z1 = RA.TILE_TOP
    run, rise = e + back, z1 - z0
    L = math.hypot(run, rise)
    ax, up = np.array([-run / L, rise / L]), np.array([rise / L, run / L])     # (d, z): up the slope, off it

    def lim(s):
        d = e + ax[0] * s
        return u0 - (d if hip0 else 0.0), u1 + (d if hip1 else 0.0)
    # deck, soffit boards, fascia, rafters
    a0, b0 = lim(0)
    a1, b1 = lim(L)
    quad("Stucco", face, [(a0, e, z0 - 0.02), (b0, e, z0 - 0.02), (b1, -back, z1 - 0.02), (a1, -back, z1 - 0.02)], (0, 0.5, 1), (120, 62, 44), 0.5, 1.0)
    quad("Stucco", face, [(a0, e, z0 - 0.045), (b0, e, z0 - 0.045), (u1 + 0.0, 0.0, z0 - 0.045), (u0, 0.0, z0 - 0.045)], (0, 0, -1), (222, 214, 196), 0.3, 0.6)
    cbox("Stucco", face, a0, b0, e - 0.03, e, z0 - 0.13, z0 + 0.0, (226, 218, 202), 0.25, 0.006)
    n = int((u1 - u0) / 0.55)
    for k in range(n + 1):
        u = u0 + 0.05 + (u1 - u0 - 0.1) * k / n
        cbox("Stucco", face, u - 0.045, u + 0.045, 0.0, e - 0.05, z0 - 0.15, z0 - 0.045, (226, 218, 202), 0.25, 0.008)
    # the tiles: pans (shadow-dark, low) and covers (barrels), each course lapping the one below
    pitch, course, r = 0.245, 0.36, 0.082
    ncol = int(math.ceil((b0 - a0) / pitch))
    ncrs = int(math.ceil(L / course))
    seg = 6
    VV, NN = [], []
    cols = []
    for i in range(ncol):
        uc = a0 + (i + 0.5) * (b0 - a0) / ncol
        for j in range(ncrs):
            s0, s1 = j * course - (0.05 if j == 0 else 0.03), min(L, (j + 1) * course + 0.02)
            lo, hi = lim((s0 + s1) / 2)
            if not (lo - 0.02 <= uc <= hi + 0.02):
                continue
            du, tilt = RNG.uniform(-0.007, 0.007), RNG.uniform(-0.003, 0.003)
            col = jitter(RNG.choice([(208, 128, 92), (196, 112, 78), (220, 148, 112), (182, 104, 78), (212, 140, 106), (190, 120, 94)]), 0.07)
            for cover in (True, False):
                V, F = [], []
                for q, s in enumerate((s0, s1)):
                    rr = (r + (0.010 if q == 0 else -0.006)) if cover else r
                    base = (0.018 if cover else 0.0) + (0.022 if q == 0 else 0.0)
                    for k in range(seg + 1):
                        a = math.pi * k / seg
                        cu = rr * math.cos(a)
                        h = base + rr * math.sin(a) * (1.0 if cover else -0.35) + (0.0 if cover else 0.03)
                        uu = uc + du + cu + (0.0 if cover else pitch / 2)
                        d_, z_ = np.array([e, z0]) + ax * s + up * (h + tilt * k)
                        V.append((uu, d_, z_))
                for k in range(seg):
                    F.append((k, k + 1, seg + 1 + k + 1, seg + 1 + k))
                if not cover and uc + pitch > hi:
                    continue
                mesh("Stucco", face, V, F, col if cover else (128, 66, 48), 0.22 + 0.2 * RNG.random(), 60, want=(0, up[0], up[1]))
                if cover:       # the tile's open end, its thickness and the dark under it
                    m = seg + 1
                    ends = V[:m] + [tuple(np.array(v) + (np.array([uc + du, 0, 0]) - np.array([v[0], 0, 0])) * 0.16 + np.array([0, -up[0], -up[1]]) * 0.012) for v in V[:m]]
                    mesh("Stucco", face, ends, [(k, k + 1, m + k + 1, m + k) for k in range(seg)], jitter(col, 0.05), 0.3, 60, want=(0, 1, -0.3))
                    if j == 0:
                        mesh("Stucco", face, [(uc + du, e + 0.0, z0 + 0.02)] + ends[m:], [(0, k + 1, k + 2) for k in range(seg)], (70, 40, 32), 0.6, want=(0, 1, 0))


def wing():
    we = [(a, b, 4) for a, b in RA.WING_E]
    wing_wall(EAST, T1, W, we, "fm", 8, [(11.75, 12.75), (13.05, 14.45), (14.85, 15.80), (16.10, 17.15), (17.50, 18.70)])
    wing_wall(NORTH, 0.0, D, RA.WING_N, "mf", 15, [(0.36 + 1.42 * k, 1.50 + 1.42 * k) for k in range(10)])
    pent_roof(EAST, T1 + 0.03, W, 0, 1)
    pent_roof(NORTH, 0.0, D, 1, 0)
    # the hip: a row of big barrels up to the corner pier
    e, (back, z1) = RA.EAVE_OUT, RA.TILE_TOP
    for k in range(9):
        t0, t1 = k / 9, (k + 1.12) / 9
        p = [np.array([W + e - (e + back) * t, -e + (e + back) * t, RA.EAVE_Z + (z1 - RA.EAVE_Z) * t + 0.06]) for t in (t0, t1)]
        p[0][2] += 0.02
        tube("Stucco", FLAT, p, [0.115, 0.098], jitter((204, 124, 90), 0.08), 0.3, 10)
    # the parapet behind the tiles, the piers at the corner and the ends, the flat roof
    zb = 11.6
    cbox("Stucco", FLAT, T1, W - back, back - 0.02, back + 0.28, zb, z1 + 0.10, SIDE, 0.3, 0.02)
    cbox("Stucco", FLAT, W - back - 0.28, W - back + 0.02, back, D, zb, z1 + 0.10, SIDE, 0.3, 0.02)
    cbox("Stucco", FLAT, T1, W - back, D - 0.28, D, zb - 2, z1 + 0.10, SIDE, 0.3, 0.02)
    quad("Stucco", FLAT, [(T1, back, zb + 0.1), (W - back, back, zb + 0.1), (W - back, D, zb + 0.1), (T1, D, zb + 0.1)], (0, 0, 1), RA.ROOF_C, 0.5, 1.0)
    for (a, b, c, d, z) in ((W - 1.45, W - 0.55, 0.55, 1.45, RA.PIER_TOP), (T1 + 0.02, T1 + 0.72, 0.35, 1.35, RA.PIER_TOP - 0.25), (W - 1.5, W - 0.6, D - 0.75, D - 0.05, RA.PIER_TOP - 0.05)):
        cbox("Stucco", FLAT, a, b, c, d, 11.0, z, CREAM, 0.3, 0.015)
        cbox("Stucco", FLAT, a - 0.06, b + 0.06, c - 0.06, d + 0.06, z - 0.02, z + 0.08, CREAM, 0.35, 0.02)
    # the roof's west gable end and the wing's back wall
    mesh("Stucco", FLAT, [(W, D, RA.EAVE_Z - 0.1), (W + e, D, RA.EAVE_Z - 0.05), (W - back, D, z1), (W - back, D, RA.EAVE_Z - 0.1)], [(0, 1, 2, 3)], CREAM, 0.3, want=(0, 1, 0))
    wall(Face((W, D), (-1, 0), (0, 1)), 0.0, W - T1, 0.0, RA.EAVE_Z + 0.1, [], SIDE, grid=0.6)
    sign_stack(EAST, 18.60, 0.74)
    sign_stack(NORTH, 0.78, 0.74)
    # the camera over the second-floor windows on NE 1st Street
    lathe_d(NORTH, 4.36, 8.60, [(0.075, 0.0), (0.075, 0.05), (0.06, 0.09), (0.06, 0.16)], (222, 214, 196), 12)


# --- The street storey --------------------------------------------------------------------------------
def slabs(face, u0, u1, z0, z1, d=0.0, tone=STONE, wide=0.92, high=0.90):
    """Cut stone facing in slabs with fine joints, each its own tone."""
    if u1 - u0 < 0.02 or z1 - z0 < 0.02:
        return
    nu, nz = max(1, int(round((u1 - u0) / wide))), max(1, int(round((z1 - z0) / high)))
    quad("Stucco", face, [(u0, d - 0.012, z0), (u1, d - 0.012, z0), (u1, d - 0.012, z1), (u0, d - 0.012, z1)], (0, 1, 0), (120, 104, 84), 0.5)
    for i in range(nu):
        for j in range(nz):
            a, b = u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu
            c, e = z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz
            cbox("Stone", face, a + 0.0025, b - 0.0025, d - 0.03, d, c + 0.0025, e - 0.0025, jitter(tone, 0.055), 0.10, 0.004)


def shop_window(face, u0, u1, z0, z1, panes=2, depth=0.10, metal=(190, 190, 186)):
    """A jeweller's window: stone round it, an aluminium frame, blinds at the top, stands with the stock."""
    reveal(face, (u0, u1, z0, z1), depth + 0.55, (220, 204, 176))
    g = -depth
    back = -0.62
    quad("Stucco", face, [(u0, back, z0), (u1, back, z0), (u1, back, z1), (u0, back, z1)], (0, 1, 0), (196, 186, 170), 0.1)
    for k, (h, dd) in enumerate(((0.10, -0.25), (0.34, -0.40), (0.58, -0.52))):
        cbox("Enamel", face, u0 + 0.05, u1 - 0.05, dd - 0.10, dd + 0.10, z0 + h - 0.05, z0 + h, (240, 240, 238), 0.35, 0.006)
        n = int((u1 - u0) / 0.16)
        for i in range(n):
            u = u0 + 0.12 + (u1 - u0 - 0.24) * i / max(1, n - 1)
            if RNG.random() < 0.6:       # a bust with a chain, or a tray
                lathe("Enamel", face, u, dd, [(0.035, z0 + h), (0.030, z0 + h + 0.03), (0.045, z0 + h + 0.09), (0.018, z0 + h + 0.14)], (32, 30, 34) if RNG.random() < 0.6 else (236, 232, 224), 0.5, 7)
                tube("Bronze", face, [(u + 0.03 * math.cos(t), dd + 0.04 * abs(math.sin(t)), z0 + h + 0.10 + 0.03 * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 6)], 0.004, (255, 214, 120), 0.3, 4)
            else:
                cbox("Bronze", face, u - 0.05, u + 0.05, dd - 0.03, dd + 0.03, z0 + h, z0 + h + 0.03, (255, 210, 120), 0.3, 0.004)
    # the lamps' strip, bright by day too
    cbox("Neon", face, u0 + 0.06, u1 - 0.06, -0.30, -0.27, z1 - 0.10, z1 - 0.07, (255, 230, 196), 0.5, 0.0)
    fb = 0.05
    for a in np.linspace(u0, u1 - fb, panes + 1):
        cbox("Enamel", face, a, a + fb, g - 0.03, g + 0.03, z0, z1, metal, 0.35, 0.006)
    for z in (z0, z1 - fb):
        cbox("Enamel", face, u0, u1, g - 0.03, g + 0.03, z, z + fb, metal, 0.35, 0.006)
    # roller blinds part way down
    for k in range(panes):
        a, b = u0 + (u1 - u0) * k / panes + 0.05, u0 + (u1 - u0) * (k + 1) / panes - 0.02
        cbox("Enamel", face, a, b, g - 0.07, g - 0.06, z1 - 0.42, z1 - 0.05, (214, 214, 200), 0.8, 0.0)


def door_pair(face, u0, u1, z0, z1, d, metal=(196, 196, 194), alpha=None, transom=0.0):
    """A pair of aluminium and glass doors with push bars, a transom light over them."""
    ztop = z1 - transom
    m = (u0 + u1) / 2
    for a in (u0, u1 - 0.05):
        cbox("Enamel", face, a, a + 0.05, d - 0.06, d + 0.06, z0, z1, metal, 0.32, 0.006)
    for z in ([z1 - 0.05] + ([ztop - 0.05] if transom else [])):
        cbox("Enamel", face, u0, u1, d - 0.06, d + 0.06, z, z + 0.05, metal, 0.32, 0.006)
    if transom:
        cbox("Enamel", face, m - 0.02, m + 0.02, d - 0.03, d + 0.03, ztop, z1, metal, 0.32, 0.006)
    lobby(face, u0, u1, z0, z1, d - 0.07)
    for a, b in ((u0 + 0.05, m - 0.004), (m + 0.004, u1 - 0.05)):
        for (p, q, y0, y1) in ((a, a + 0.09, z0, ztop - 0.05), (b - 0.09, b, z0, ztop - 0.05), (a, b, z0, z0 + 0.22), (a, b, ztop - 0.15, ztop - 0.05)):
            cbox("Enamel", face, p, q, d - 0.02, d + 0.025, y0, y1, metal, 0.32, 0.006)
        tube("Enamel", face, [(a + 0.05, d + 0.06, z0 + 1.02), (b - 0.05, d + 0.06, z0 + 1.02)], 0.014, metal, 0.25, 8)
        h = b - 0.045 if a < m - 0.1 and b < m + 0.01 else a + 0.045
        tube("Enamel", face, [(h, d + 0.02, z0 + 0.85), (h, d + 0.07, z0 + 0.87), (h, d + 0.07, z0 + 1.23), (h, d + 0.02, z0 + 1.25)], 0.013, (30, 30, 32), 0.35, 8)


def lobby(face, u0, u1, z0, z1, d, deep=2.3):
    """What the doors' glass shows: a small marble hall, its ceiling light, a lift at the back."""
    b = d - deep
    wall_c, trim = (232, 214, 184), (150, 112, 70)
    for u, w in ((u0, 1), (u1, -1)):
        quad("Stucco", face, [(u, d, z0), (u, b, z0), (u, b, z1), (u, d, z1)], (w, 0, 0), wall_c, 0.08, 0.5)
        cbox("Enamel", face, min(u, u + w * 0.03), max(u, u + w * 0.03), b, d, z0 + 0.95, z0 + 1.02, trim, 0.4, 0.004)
    quad("Stucco", face, [(u0, b, z0), (u1, b, z0), (u1, b, z1), (u0, b, z1)], (0, 1, 0), wall_c, 0.08, 0.5)
    quad("Stucco", face, [(u0, b, z1), (u1, b, z1), (u1, d, z1), (u0, d, z1)], (0, 0, -1), (240, 232, 214), 0.05, 0.5)
    n = 4
    for i in range(n):
        for j in range(6):
            p, q = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            s, t = b + deep * j / 6, b + deep * (j + 1) / 6
            quad("Stone", face, [(p, s, z0 + 0.004), (q, s, z0 + 0.004), (q, t, z0 + 0.004), (p, t, z0 + 0.004)], (0, 0, 1), (226, 214, 192) if (i + j) % 2 else (96, 70, 56), 0.05)
    m = (u0 + u1) / 2
    cbox("Bronze", face, m - 0.46, m + 0.46, b, b + 0.04, z0, z0 + 2.12, trim, 0.4, 0.008)
    for s in (-1, 1):
        cbox("Bronze", face, m + min(s * 0.01, s * 0.40), m + max(s * 0.01, s * 0.40), b + 0.02, b + 0.055, z0, z0 + 2.05, (196, 164, 110), 0.3, 0.006)
    cbox("Neon", face, m - 0.30, m + 0.30, b + 0.7, b + 1.5, z1 - 0.02, z1 - 0.004, (255, 226, 184), 0.5, 0.0)


def awning(face, u0, u1, d=RA.AWNING_OUT, caps="", hidden=()):
    """The marquee: a flat deck hung on rods, its edge a skirt of painted boards, each cut round at the bottom."""
    z0, z1 = RA.AWNING
    zt = z1 - 0.17
    cbox("Enamel", face, u0, u1, 0.0, d - 0.02, zt - 0.10, z1 - 0.04, (92, 66, 56), 0.75, 0.0, 0.6)         # the deck
    quad("Enamel", face, [(u0, 0, zt - 0.11), (u1, 0, zt - 0.11), (u1, d - 0.03, zt - 0.11), (u0, d - 0.03, zt - 0.11)], (0, 0, -1), (212, 200, 180), 0.7, 0.5)
    skirt(face, u0, u1, d, zt, z0, hidden)
    n = max(1, int((u1 - u0) / 1.8))                       # the capping, in lengths
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
        cbox("Enamel", face, a + 0.002, b - 0.002, d - 0.05, d + 0.045, zt, z1 + RNG.uniform(-0.004, 0.004), jitter((118, 76, 64), 0.05), 0.55, 0.012)
    for s in caps:
        u = u0 if s == "L" else u1
        q = Face(face.at([(u, 0, 0)])[0][:2], face.M[1][:2], -face.M[0][:2] if s == "L" else face.M[0][:2])
        skirt(q, 0.0, d, 0.0, zt, z0)
        cbox("Enamel", q, 0.0, d + 0.045, -0.05, 0.045, zt, z1, (118, 76, 64), 0.55, 0.012)


def skirt(face, u0, u1, d, zt, z0, hidden=()):
    w = 0.128
    n = int(round((u1 - u0) / w))
    w = (u1 - u0) / n
    r = w * 0.5
    for k in range(n):
        uc = u0 + (k + 0.5) * w
        if any(a < uc < b for a, b in hidden):
            continue
        hw = w / 2 - 0.004
        c = jitter(BROWN if RNG.random() < 0.85 else (120, 76, 66), 0.09)
        zb = z0 + r * 0.6 + RNG.uniform(-0.004, 0.004)
        out = [(uc - hw, zt + 0.02), (uc + hw, zt + 0.02), (uc + hw, zb)] + [(uc + hw * math.cos(a), zb - r * 0.6 * math.sin(a)) for a in np.linspace(0, math.pi, 7)[1:-1]] + [(uc - hw, zb)]
        slab_shape(face, out, d - 0.018, d + RNG.uniform(-0.002, 0.003), c, 0.6)


def slab_shape(face, ring_uz, d0, d1, colour, alpha=0.6, kind="Enamel", b=0.005):
    """A board of a given outline (convex), its face edges eased."""
    P = np.array(ring_uz, float)
    c = P.mean(0)
    n = len(P)
    ins = P + (c - P) / (np.linalg.norm(c - P, axis=1)[:, None] + 1e-9) * b * 1.4
    V = [(u, d1, z) for u, z in ins] + [(u, d1 - b, z) for u, z in P] + [(u, d0, z) for u, z in P]
    F = [tuple(range(n))]
    for k in range(n):
        k1 = (k + 1) % n
        F += [(k, k1, n + k1, n + k), (n + k, n + k1, 2 * n + k1, 2 * n + k)]
    F.append(tuple(2 * n + k for k in range(n))[::-1])
    mesh(kind, face, V, F, colour, alpha, 50, closed=True)


def hood():
    """The entrance's hood: a box of upright boards with a round arch through it, vaulted in boards."""
    E = EAST
    a, b, top = RA.HOOD
    uc, r, zs = RA.ARCH
    d = RA.AWNING_OUT + 0.02
    zb = RA.AWNING[0]
    w = 0.145
    n = int(round((b - a) / w))
    w = (b - a) / n

    def low(u):
        x = abs(u - uc)
        return zs + math.sqrt(r * r - x * x) if x < r else zb
    for k in range(n):
        u0, u1 = a + k * w + 0.003, a + (k + 1) * w - 0.003
        us = [u0 + (u1 - u0) * i / 4 for i in range(5)]
        inside = [abs(u - uc) < r for u in us]
        c = jitter(BROWN if RNG.random() < 0.8 else (124, 80, 70), 0.10)
        if any(inside) and not all(inside):          # the board the jamb falls in
            e = uc - r if u0 < uc else uc + r
            for (p, q) in ((u0, e), (e, u1)):
                if q - p > 0.004:
                    m = (p + q) / 2
                    ub = [p + (q - p) * i / 3 for i in range(4)]
                    lo = [low(v) if abs(m - uc) < r else zb for v in ub]
                    slab_shape(E, [(p, top - 0.05), (q, top - 0.05)] + [(v, z) for v, z in zip(ub[::-1], lo[::-1])], d - 0.03, d, c)
        else:
            slab_shape(E, [(u0, top - 0.05), (u1, top - 0.05)] + [(v, low(v)) for v in us[::-1]], d - 0.03, d + RNG.uniform(-0.002, 0.002), c)
    for u, s in ((a, -1), (b, 1)):                    # its sides, boarded
        q = Face((u, 0.0), (0, -1), (s, 0))
        m = 9
        for k in range(m):
            p0, p1 = d * k / m + 0.003, d * (k + 1) / m - 0.003
            slab_shape(q, [(p0, zb + 0.35), (p1, zb + 0.35), (p1, top - 0.05), (p0, top - 0.05)], -0.03, 0.0, jitter(BROWN, 0.09))
    cbox("Enamel", E, a - 0.045, b + 0.045, 0.0, d + 0.055, top - 0.07, top + 0.045, (112, 70, 58), 0.55, 0.014)
    # the vault: boards running in, dark with the shade
    m = 22
    for k in range(m):
        t0, t1 = math.pi * k / m, math.pi * (k + 1) / m
        P = [(uc + rr * math.cos(t), zs + rr * math.sin(t)) for rr, t in ((r, t0 + 0.012), (r, t1 - 0.012), (r + 0.03, t1 - 0.012), (r + 0.03, t0 + 0.012))]
        V = [(u, 0.0, z) for u, z in P] + [(u, d - 0.03, z) for u, z in P]
        mesh("Enamel", E, V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)], jitter((92, 54, 46), 0.08), 0.65, 20, closed=True)
    for s in (-1, 1):                                  # below the springing
        q = Face((uc + s * r, 0.0), (0, -1), (-s, 0))
        m = 9
        for k in range(m):
            slab_shape(q, [((d - 0.03) * k / m + 0.002, zb), ((d - 0.03) * (k + 1) / m - 0.002, zb), ((d - 0.03) * (k + 1) / m - 0.002, zs + 0.02), ((d - 0.03) * k / m + 0.002, zs + 0.02)], -0.02, 0.0, jitter(BROWN, 0.08))
    # the fanlight on the wall under it
    V = [(uc, 0.012, zs)] + [(uc + 0.94 * r * math.cos(t), 0.012, zs + 0.94 * r * math.sin(t)) for t in np.linspace(0, math.pi, 17)]
    mesh("Glass", E, V, [(0, k + 1, k + 2) for k in range(16)], RA.GLASS_CLEAR, room(True), want=(0, 1, 0))
    for t in np.linspace(0, math.pi, 6):
        tube("Enamel", E, [(uc, 0.02, zs + 0.02), (uc + 0.94 * r * math.cos(t), 0.02, zs + 0.94 * r * math.sin(t))], 0.014, (60, 50, 46), 0.5, 4)
    tube("Enamel", E, [(uc + 0.94 * r * math.cos(t), 0.02, zs + 0.94 * r * math.sin(t)) for t in np.linspace(0, math.pi, 17)], 0.02, (60, 50, 46), 0.5, 5)
    # WPM and its globe on the boards
    globe(E, 9.02, 4.52, 0.275, d + 0.004, 0.035)
    text(E, "WPM", "SuperClarendon.ttc", 0.44, 10.11, 4.31, d + 0.004, 0.04, GOLD, bold=0.028, width=1.50)


def rods():
    """The awning's hangers: painted rods from square plates with a boss, down to the deck."""
    def rod(face, u, z, du, d=1.22):
        cbox("Enamel", face, u - 0.12, u + 0.12, 0.0, 0.07, z - 0.12, z + 0.12, (86, 132, 146), 0.5, 0.012)
        frame_moulding(face, u - 0.10, u + 0.10, z - 0.10, z + 0.10, 0.03, 0.02, TEAL, 0.07)
        lathe_d(face, u, z, [(0.05, 0.07), (0.055, 0.10), (0.03, 0.13), (0.0, 0.135)], TEAL, 8)
        foot = (u + du, d, RA.AWNING[1] + 0.02)
        tube("Enamel", face, [(u, 0.11, z), foot], 0.017, BLUE, 0.45, 8)
        cbox("Enamel", face, foot[0] - 0.05, foot[0] + 0.05, d - 0.06, d + 0.06, RA.AWNING[1] - 0.04, RA.AWNING[1] + 0.03, BLUE, 0.5, 0.008)
    for u in (0.55, 2.62, 4.75, 6.91):
        rod(EAST, u, 4.92, -0.1)
    for u in (11.90, 13.56, 15.33, 17.17, 19.02):
        rod(EAST, u, 4.40, 0.35 if u < 18 else 0.2)
    for u in (0.30, 2.10, 3.95, 5.75, 7.55, 9.35, 11.15, 12.95, 14.70):
        rod(NORTH, u, 4.40, 0.0)


def street_storey():
    E, N = EAST, NORTH
    top = RA.AWNING[1] - 0.2
    # --- the tower: the Tipsy Flamingo (black fronts), then the entrance
    slabs(E, T0, 0.95, 0.0, top)
    black_front(E, 0.95, 4.45, [(1.30, 2.60), (2.72, 4.02)])
    # the bar's recessed door between stone cheeks
    for u, w in ((4.45, 1), (5.48, -1)):
        slabs(Face((u, 0.0), (0, 1) if w > 0 else (0, 1), (w, 0)), 0.0, 1.1, 0.0, top)
    quad("Ground", E, [(4.45, 0, 0.02), (5.48, 0, 0.02), (5.48, -1.1, 0.02), (4.45, -1.1, 0.02)], (0, 0, 1), (190, 176, 160), 0.45)
    door_leaf(E, 4.50, 5.43, 0.02, 2.35, -1.08, (26, 24, 26))
    quad("Enamel", E, [(4.45, -1.1, 2.3), (5.48, -1.1, 2.3), (5.48, -1.1, top), (4.45, -1.1, top)], (0, 1, 0), (30, 28, 30), 0.6)
    black_front(E, 5.48, 8.79, [(6.45, 7.32), (7.44, 8.31)], posters=("LADIES|NIGHT", "HAPPY|HOUR"))
    text(E, "TIPSY", "Futura.ttc", 0.13, 5.95, 1.72, 0.03, 0.01, (236, 60, 50), "Neon", 0.5, 0.012)
    text(E, "FLAMINGO", "Futura.ttc", 0.10, 5.95, 1.57, 0.03, 0.01, (236, 60, 50), "Neon", 0.5, 0.010)
    # the entrance: a stone frame, "40" on the lintel, the pair of doors
    slabs(E, 8.79, 9.30, 0.0, top)
    slabs(E, 9.30, 10.98, 2.70, 3.10, 0.0, wide=1.7, high=0.5)
    text(E, "40", "SuperClarendon.ttc", 0.24, 10.12, 2.79, 0.0, 0.02, (28, 26, 26), bold=0.02)
    for u, w in ((9.30, 1), (10.98, -1)):
        slabs(Face((u, 0.0), (0, 1), (w, 0)), 0.0, 0.35, 0.0, 2.72, wide=0.4)
    cbox("Stone", E, 9.30, 10.98, -0.40, 0.02, 0.0, 0.13, (196, 182, 156), 0.4, 0.02)
    door_pair(E, 9.30, 10.98, 0.13, 2.70, -0.32, transom=0.42)
    for u in (9.75, 10.14, 10.55):                           # the lobby's globes, through the transom
        blob3("Neon", E, u, -0.27, 2.50, 0.05, (255, 206, 140), 0.5)
    slabs(E, 10.98, 12.06, 0.0, top)
    cbox("Enamel", E, 11.14, 11.52, 0.0, 0.012, 1.25, 1.50, (236, 234, 230), 0.4, 0.004)
    text(E, "FDC", "Arial Bold.ttf", 0.115, 11.33, 1.355, 0.012, 0.003, (200, 40, 36))
    frame_moulding(E, 11.15, 11.51, 1.26, 1.49, 0.012, 0.004, (200, 40, 36), 0.012, kind="Enamel")
    # the siamese connection on the pavement
    tube("Enamel", E, [(11.35, 0.22, 0.0), (11.35, 0.22, 0.42)], 0.05, (150, 146, 138), 0.45, 10)
    for s in (-1, 1):
        tube("Enamel", E, [(11.35, 0.22, 0.42), (11.35 + s * 0.10, 0.30, 0.50)], [0.055, 0.05], (150, 146, 138), 0.4, 10)
        tube("Enamel", E, [(11.35 + s * 0.10, 0.30, 0.50), (11.35 + s * 0.12, 0.33, 0.52)], 0.062, (168, 164, 156), 0.35, 10)

    # --- the wing: the side passage's gate, the jeweller, the corner
    gate(E, 12.06, 13.00)
    slabs(E, 13.00, 13.46, 0.0, top)
    slabs(E, 13.46, 15.59, 0.0, 0.78)
    slabs(E, 13.46, 15.59, 2.71, top)
    shop_window(E, 13.46, 15.59, 0.78, 2.71)
    slabs(E, 15.59, 16.87, 0.0, top)
    slabs(E, 18.58, W, 0.0, top, wide=0.75)
    slabs(N, 0.0, 0.36, 0.0, top)
    vestibule()
    slabs(N, 2.30, 3.34, 0.0, top)
    u = 3.34
    for a, b in ((3.34, 5.12), (5.45, 7.23), (7.56, 9.34), (9.67, 11.45)):
        slabs(N, u, a, 0.0, top) if a > u else None
        slabs(N, a, b, 0.0, 0.66)
        slabs(N, a, b, 2.62, top)
        shop_window(N, a, b, 0.66, 2.62)
        u = b
    slabs(N, u, 12.10, 0.0, top)
    shutter(N, 12.10, 14.30, 0.0, 2.55)
    slabs(N, 12.10, 14.30, 2.55, top)
    slabs(N, 14.30, D, 0.0, top)

    # --- the awning, broken by the hood, and round the corner
    zz = RA.HOOD
    awning(E, 0.0, zz[0], caps="L")
    awning(E, zz[1], W + RA.AWNING_OUT)
    awning(N, 0.0, D, caps="R")
    hood()
    rods()
    # the bar's name standing on the awning: pink faces, gilt sides, a line of bulbs in each
    z = RA.AWNING[1] + 0.02
    rim = (206, 160, 78)
    w1 = text(E, "TIPSY", "Futura.ttc", 0.70, 0.24, z, 1.20, 0.155, rim, "Enamel", 0.3, 0.045, centre=False, side=rim, width=2.07)
    text(E, "TIPSY", "Futura.ttc", 0.66, 0.26, z + 0.02, 1.34, 0.022, RA.PINK, "Neon", 0.5, 0.0, centre=False, side=rim, width=2.03)
    w1 = 2.05
    text(E, "FLAMINGO", "Futura.ttc", 0.70, 0.24 + w1 + 0.42, z, 1.20, 0.155, rim, "Enamel", 0.3, 0.045, centre=False, side=rim, width=4.30)
    text(E, "FLAMINGO", "Futura.ttc", 0.66, 0.26 + w1 + 0.42, z + 0.02, 1.34, 0.022, RA.PINK, "Neon", 0.5, 0.0, centre=False, side=rim, width=4.26)
    # round lamps under the awning
    for u in (1.8, 5.0, 7.4, 12.6, 14.6, 17.6):
        lamp(E, u)
    for u in (1.3, 4.2, 7.2, 10.2, 13.0):
        lamp(N, u)


def lamp(face, u):
    z = RA.AWNING[1] - 0.285
    lathe("Enamel", face, u, 0.75, [(0.13, z), (0.14, z + 0.02), (0.10, z + 0.03)], (226, 226, 222), 0.4, 14)
    lathe("Neon", face, u, 0.75, [(0.04, z - 0.025), (0.09, z - 0.015), (0.11, z + 0.002)], (255, 222, 178), 0.5, 12)


def black_front(face, u0, u1, wins, posters=None):
    """The bar's front: black boards, framed windows; with posters, red neon round dark glass and their words."""
    top = RA.AWNING[1] - 0.2
    z0, z1 = 0.83, 2.60
    holes = [(a, b, z0, z1) for a, b in wins]
    wall(face, u0, u1, 0.0, top, holes, BLACK, 0.0, "Enamel", 0.5)
    for u in np.arange(u0, u1 + 0.01, (u1 - u0) / max(1, round((u1 - u0) / 1.1))):
        if not any(a - 0.03 < u < b + 0.03 for a, b in wins):
            cbox("Enamel", face, max(u0, u - 0.02), min(u1, u + 0.02), 0.0, 0.012, 0.12, top, (34, 32, 34), 0.45, 0.004)
    cbox("Enamel", face, u0, u1, 0.0, 0.03, 0.0, 0.12, (30, 28, 30), 0.5, 0.006)
    cbox("Enamel", face, wins[0][0] - 0.12, wins[-1][1] + 0.12, 0.0, 0.07, z0 - 0.10, z0 - 0.04, (150, 78, 96), 0.5, 0.008)
    for k, (a, b) in enumerate(wins):
        reveal(face, (a, b, z0, z1), 0.08, (40, 36, 40))
        pane(face, a, b, z0, z1, -0.07, (22, 22, 30), room(False))
        red = (255, 52, 34)
        i = 0.045
        c = 0.10
        loop = []
        for (u, z, s0) in ((b - i - c, z1 - i - c, 0), (a + i + c, z1 - i - c, 90), (a + i + c, z0 + i + c, 180), (b - i - c, z0 + i + c, 270)):
            loop += [(u + c * math.cos(math.radians(s0 + t)), -0.045, z + c * math.sin(math.radians(s0 + t))) for t in (0, 30, 60, 90)]
        tube("Neon", face, loop + loop[:1], 0.009, red, 1.0, 6, caps=False)
        uc = (a + b) / 2
        if posters:
            l1, l2 = posters[k].split("|")
            text(face, l1, "Arial Bold.ttf", 0.15, uc, 1.86, -0.05, 0.008, red, "Neon", 0.5)
            text(face, l2, "Arial Bold.ttf", 0.15, uc, 1.65, -0.05, 0.008, red, "Neon", 0.5)
        for z in ((z1 - 0.32, z0 + 0.30) if posters else (z1 - 0.40,)):       # a four-pointed star
            V = [(uc + rr * math.sin(math.radians(t)), -0.045, z + rr * 1.25 * math.cos(math.radians(t))) for t, rr in zip(range(0, 360, 45), (0.10, 0.02) * 4)] + [(uc, -0.043, z)]
            mesh("Neon", face, V, [(8, q, (q + 1) % 8) for q in range(8)], (255, 214, 190), 0.5, want=(0, 1, 0))


def door_leaf(face, u0, u1, z0, z1, d, colour):
    cbox("Enamel", face, u0, u1, d - 0.05, d, z0, z1, colour, 0.45, 0.01)
    for a, b in ((z0 + 0.15, z0 + 0.95), (z0 + 1.1, z1 - 0.18)):
        frame_moulding(face, u0 + 0.13, u1 - 0.13, a, b, 0.04, 0.02, colour, d, 0.45, "Enamel")
    tube("Bronze", face, [(u1 - 0.09, d + 0.0, z0 + 0.95), (u1 - 0.09, d + 0.06, z0 + 0.97), (u1 - 0.09, d + 0.06, z0 + 1.25), (u1 - 0.09, d, z0 + 1.27)], 0.012, (220, 180, 100), 0.3, 6)


def gate(face, u0, u1):
    """A passage behind an iron gate."""
    top = RA.AWNING[1] - 0.2
    slabs(face, u0, u1, 2.55, top)
    for u, w in ((u0, 1), (u1, -1)):
        slabs(Face(face.at([(u, 0, 0)])[0][:2], -face.M[1][:2], w * face.M[0][:2]), 0.0, 2.6, 0.0, 2.55)
    quad("Stucco", face, [(u0, -2.6, 0), (u1, -2.6, 0), (u1, -2.6, 2.55), (u0, -2.6, 2.55)], (0, 1, 0), (150, 134, 112), 0.3, 0.4)
    quad("Stucco", face, [(u0, 0, 2.55), (u1, 0, 2.55), (u1, -2.6, 2.55), (u0, -2.6, 2.55)], (0, 0, -1), (190, 176, 152), 0.3, 0.4)
    quad("Ground", face, [(u0, 0, 0.02), (u1, 0, 0.02), (u1, -2.6, 0.02), (u0, -2.6, 0.02)], (0, 0, 1), (170, 156, 138), 0.45)
    c = (44, 38, 36)
    for a in (u0 + 0.02, u1 - 0.06):
        cbox("Enamel", face, a, a + 0.04, -0.12, -0.08, 0.04, 2.45, c, 0.5, 0.004)
    for z in (0.10, 1.10, 2.41):
        cbox("Enamel", face, u0 + 0.02, u1 - 0.02, -0.115, -0.085, z, z + 0.04, c, 0.5, 0.004)
    for u in np.linspace(u0 + 0.06, u1 - 0.06, 9)[1:-1]:
        tube("Enamel", face, [(u, -0.10, 0.1), (u, -0.10, 2.45)], 0.009, c, 0.5, 5)


def shutter(face, u0, u1, z0, z1):
    """A roll-down shutter of punched slats."""
    n = int((z1 - z0) / 0.085)
    for k in range(n):
        a = z0 + (z1 - z0) * k / n
        V, F = [], []
        for u in (u0, u1):
            for d, z in ((-0.10, a), (-0.065, a + 0.02), (-0.06, a + 0.045), (-0.075, a + 0.075), (-0.10, a + 0.085)):
                V.append((u, d, z))
        F = [(j, j + 1, 5 + j + 1, 5 + j) for j in range(4)]
        mesh("Enamel", face, V, F, jitter((74, 68, 62), 0.04), 0.5, 50, want=(0, 1, 0))
    for u in (u0, u1 - 0.06):
        cbox("Enamel", face, u, u + 0.06, -0.12, 0.0, z0, z1, (96, 90, 84), 0.5, 0.006)


def vestibule():
    """The open corner behind its pier: a shutter box over each opening, the jeweller's doors inside."""
    E, N = EAST, NORTH
    top = RA.AWNING[1] - 0.2
    x0, y1, zc = 16.87, 2.30, 2.62
    for face, a, b in ((E, x0, 18.58), (N, 0.36, y1)):
        slabs(face, a, b, zc + 0.12, top)
        cbox("Enamel", face, a, b, -0.30, -0.02, zc - 0.22, zc + 0.12, (66, 60, 56), 0.5, 0.02)
        for k in range(5):
            cbox("Enamel", face, a, b, -0.03, -0.012, zc - 0.21 + k * 0.066, zc - 0.16 + k * 0.066, (84, 78, 72), 0.45, 0.006)
    # the pier's inner faces
    slabs(Face((18.58, 0.0), (0, 1), (-1, 0)), 0.0, 0.36, 0.0, zc, wide=0.4)
    slabs(Face((W, 0.36), (-1, 0), (0, 1)), 0.0, W - 18.58, 0.0, zc)
    slabs(Face((x0, 0.0), (0, 1), (1, 0)), 0.0, y1, 0.0, zc)
    # the back wall: glass and the pair of doors
    B = Face((x0, y1), (1, 0), (0, -1))
    w = W - x0
    slabs(B, 0.0, 0.30, 0.0, zc)
    shop_window(B, 1.96, w - 0.06, 0.35, zc - 0.1, 1)
    slabs(B, 1.96, w, 0.0, 0.35)
    door_pair(B, 0.30, 1.96, 0.03, 2.50, -0.06)
    slabs(B, 0.30, 1.96, 2.50, zc, wide=1.7)
    quad("Stucco", FLAT, [(x0, 0, zc), (W, 0, zc), (W, y1, zc), (x0, y1, zc)], (0, 0, -1), (226, 218, 200), 0.2, 0.4)
    quad("Ground", FLAT, [(x0, 0, 0.025), (W, 0, 0.025), (W, y1, 0.025), (x0, y1, 0.025)], (0, 0, 1), (206, 192, 170), 0.45, 0.5)
    lathe("Neon", FLAT, 18.1, 1.0, [(0.05, zc - 0.03), (0.10, zc - 0.02), (0.12, zc)], (255, 222, 178), 0.5, 12)


# --- The pavement ------------------------------------------------------------------------------------
CURB_E, CURB_N = 3.35, 4.40       # the curbs, out from the walls (Street View rays)


def pavement():
    z = 0.015
    walk = (238, 218, 202)
    R = 2.6                       # the curb's corner
    x0, x1, y0, y1 = RA.LOT[0], W + CURB_N, -CURB_E, D + 0.5
    # slabs of about 1.5 m with a tooled joint
    def patch(a, b, c, d):
        nx, ny = max(1, int(round((b - a) / 1.5))), max(1, int(round((d - c) / 1.5)))
        for i in range(nx):
            for j in range(ny):
                p = (a + (b - a) * i / nx + 0.004, a + (b - a) * (i + 1) / nx - 0.004, c + (d - c) * j / ny + 0.004, c + (d - c) * (j + 1) / ny - 0.004)
                if p[1] > x1 - R + 0.05 and p[2] < y0 + R - 0.05:
                    continue
                quad("Ground", FLAT, [(p[0], p[2], z), (p[1], p[2], z), (p[1], p[3], z), (p[0], p[3], z)], (0, 0, 1), jitter(walk, 0.05), 0.45, 0.75)
    quad("Stucco", FLAT, [(x0, y0, z - 0.012), (x1 - R, y0, z - 0.012), (x1 - R, 0, z - 0.012), (x0, 0, z - 0.012)], (0, 0, 1), (96, 84, 76), 0.4)
    quad("Stucco", FLAT, [(W, y0 + R, z - 0.012), (x1, y0 + R, z - 0.012), (x1, y1, z - 0.012), (W, y1, z - 0.012)], (0, 0, 1), (96, 84, 76), 0.4)
    patch(x0, x1 - R, y0 + 0.18, 0.0)
    patch(W, x1 - 0.18, y0 + R, y1)
    # the corner's ramp, fanned, with its yellow tactile strip
    c = (x1 - R, y0 + R)
    n = 10
    for k in range(n):
        a, b = -math.pi / 2 + math.pi / 2 * k / n, -math.pi / 2 + math.pi / 2 * (k + 1) / n
        r = R - 0.18
        tac = 3 <= k <= 6
        r1 = r - 0.62 if tac else r
        P = [(c[0] + q * math.cos(t), c[1] + q * math.sin(t), z) for q, t in ((0.0, a), (r1, a), (r1, b))]
        mesh("Ground", FLAT, P, [(0, 1, 2)], jitter(walk, 0.03), 0.45, want=(0, 0, 1))
        if tac:
            P = [(c[0] + q * math.cos(t), c[1] + q * math.sin(t), z + 0.004) for q, t in ((r1, a), (r, a), (r, b), (r1, b))]
            mesh("Stucco", FLAT, P, [(0, 1, 2, 3)], (222, 176, 62), 0.35, want=(0, 0, 1))
            for q in np.arange(r1 + 0.06, r - 0.02, 0.10):
                m = max(1, int((b - a) * q / 0.10))
                for i in range(m):
                    t = a + (b - a) * (i + 0.5) / m
                    lathe("Stucco", FLAT, c[0] + q * math.cos(t), c[1] + q * math.sin(t), [(0.024, z), (0.016, z + 0.011)], (226, 182, 70), 0.35, 6)
    if y0 + R < 0:
        patch(x1 - R, W + 0.0, y0 + R, 0.0) if W > x1 - R else None
    # the curb
    path = [(x0, y0), (x1 - R, y0)] + [(c[0] + R * math.cos(t), c[1] + R * math.sin(t)) for t in np.linspace(-math.pi / 2, 0, 11)[1:]] + [(x1, y1)]
    V, F = [], []
    pts = [np.array(p) for p in path]
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        t = t / np.linalg.norm(t)
        nn = np.array([t[1], -t[0]])
        for o, zz in ((-0.18, z), (-0.03, z), (0.0, z - 0.03), (0.0, -0.16)):
            V.append((*(p + nn * o), zz))
    m = 4
    F = [(i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1) for i in range(len(pts) - 1) for j in range(3)]
    mesh("Stucco", FLAT, V, F, (170, 160, 148), 0.4, 50, want=(0, -0.3, 1))


def furniture():
    """What stands on the pavement: the hedge at the curb, the two bins, the hydrant, the lamp, a grating."""
    F_ = FLAT
    # the clipped hedge in its bed
    x0, x1, y0, y1 = 0.3, 3.7, -3.05, -2.25     # (the real one runs to about 5.4: the game stands a bin there)
    cbox("Stucco", F_, x0 - 0.08, x1 + 0.08, y0 - 0.08, y1 + 0.08, 0.0, 0.05, (150, 140, 128), 0.4, 0.01)
    hedge(x0, x1, y0, y1, 0.44)
    bin_(9.40, -2.60, 188, (34, 58, 160))
    bin_(10.25, -2.50, 176, (32, 56, 122))
    # the fire hydrant
    x, y = W + 3.0, 0.4
    ye = (232, 178, 34)
    lathe("Enamel", F_, x, y, [(0.17, 0.015), (0.17, 0.05), (0.11, 0.06), (0.105, 0.42), (0.15, 0.44), (0.15, 0.48), (0.125, 0.50), (0.12, 0.60), (0.085, 0.68), (0.03, 0.72), (0.03, 0.77)], ye, 0.45, 14)
    for a, r in ((0, 0.055), (180, 0.055), (270, 0.075)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        tube("Enamel", F_, [(x + 0.08 * c, y + 0.08 * s, 0.40), (x + 0.19 * c, y + 0.19 * s, 0.40)], r, ye, 0.45, 10)
        tube("Enamel", F_, [(x + 0.18 * c, y + 0.18 * s, 0.40), (x + 0.215 * c, y + 0.215 * s, 0.40)], r * 1.15, (208, 156, 26), 0.45, 6)
    # the avenue's lamp: a fluted post, a pair of lanterns
    lamp_post(-0.25, -2.75)
    # old chewing gum and drips, as on every pavement downtown
    for _ in range(260):
        gx, gy, gr = RNG.uniform(-0.4, W + 4.0), RNG.uniform(-3.0, -0.2), RNG.uniform(0.012, 0.030)
        if gx > W and RNG.random() < 0.7:
            gx, gy = RNG.uniform(W + 0.2, W + 4.0), RNG.uniform(-0.6, D)
        e = RNG.uniform(0.7, 1.3)
        mesh("Stucco", F_, [(gx, gy, 0.0185)] + [(gx + gr * math.cos(t), gy + gr * e * math.sin(t), 0.0165) for t in np.linspace(0, 2 * math.pi, 8)[:-1]], [(0, 1 + k, 1 + (k + 1) % 7) for k in range(7)], (74, 64, 58), 0.5, want=(0, 0, 1))
    # a steel grating in the pavement
    quad("Enamel", F_, [(11.3, -2.0, 0.045), (12.0, -2.0, 0.045), (12.0, -0.8, 0.045), (11.3, -0.8, 0.045)], (0, 0, 1), (30, 30, 32), 0.6)
    for k in range(17):
        cbox("Enamel", F_, 11.3, 12.0, -2.0 + k * 0.074, -2.0 + k * 0.074 + 0.018, 0.040, 0.058, (92, 90, 88), 0.5, 0.0)
    for a in (11.28, 11.98):
        cbox("Enamel", F_, a, a + 0.04, -2.02, -0.78, 0.015, 0.060, (92, 90, 88), 0.5, 0.0)


def bin_(x, y, yaw, colour):
    a = math.radians(yaw)
    F_ = Face((x, y), (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))
    V = [(sx * w, sy * d, z) for z, w, d in ((0.10, 0.24, 0.27), (0.98, 0.30, 0.36)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mesh("Enamel", F_, V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0)], colour, 0.5, closed=True)
    cbox("Enamel", F_, -0.32, 0.32, -0.38, 0.38, 0.95, 1.00, colour, 0.5, 0.012)
    mesh("Enamel", F_, [(-0.32, -0.40, 1.00), (0.32, -0.40, 1.00), (0.32, 0.36, 1.00), (-0.32, 0.36, 1.00), (-0.28, -0.30, 1.07), (0.28, -0.30, 1.07), (0.28, 0.34, 1.09), (-0.28, 0.34, 1.09)],
         [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], jitter(colour, 0.08), 0.45, want=(0, 0, 1))
    for s in (-0.27, 0.27):
        tube("Enamel", F_, [(s - 0.035, 0.30, 0.115), (s + 0.035, 0.30, 0.115)], 0.105, (24, 24, 26), 0.8, 14)
    tube("Enamel", F_, [(-0.24, 0.42, 0.98), (0.24, 0.42, 0.98)], 0.016, colour, 0.5, 6)


def hedge(x0, x1, y0, y1, h):
    """A clipped hedge: a dark core with leaves standing off it."""
    cbox("Leaf", FLAT, x0 + 0.06, x1 - 0.06, y0 + 0.06, y1 - 0.06, 0.04, h - 0.06, (26, 42, 20), 1.0, 0.03)
    rnd = np.random.default_rng(40)
    n = int(1500 * (x1 - x0) * (y1 - y0 + 2 * h) / 2.2)
    P, N, Cs = [], [], []
    for _ in range(n):
        s = rnd.random() * (y1 - y0 + 2 * h)
        x = x0 + rnd.random() * (x1 - x0)
        if s < h:
            p, o = np.array([x, y0, 0.03 + s]), np.array([0, -1, 0.3])
        elif s < h + y1 - y0:
            p, o = np.array([x, y0 + s - h, h]), np.array([0, 0, 1.0])
        else:
            p, o = np.array([x, y1, 0.03 + s - h - (y1 - y0)]), np.array([0, 1, 0.3])
        if rnd.random() < 0.10:
            p[0], o = (x0 if rnd.random() < 0.5 else x1), np.array([0, 0, 0.3])
            o[0] = -1 if p[0] == x0 else 1
            p[1] = y0 + rnd.random() * (y1 - y0)
            p[2] = 0.03 + rnd.random() * h
        p = p + o * rnd.uniform(-0.05, 0.035)
        d = rnd.normal(size=3) + o * 0.9
        d /= np.linalg.norm(d)
        q = np.cross(d, rnd.normal(size=3))
        q /= np.linalg.norm(q)
        nn = np.cross(d, q)
        if nn @ o < 0:
            q, nn = -q, -nn
        L, w = rnd.uniform(0.05, 0.085), rnd.uniform(0.016, 0.026)
        a, b, c, e = p, p + d * L * 0.5 + q * w, p + d * L, p + d * L * 0.5 - q * w
        shade = (o * 0.6 + nn * 0.4)
        shade /= np.linalg.norm(shade)
        for tri, sg in (((a, b, c), 1), ((a, c, e), 1), ((a, c, b), -1), ((a, e, c), -1)):
            P += list(tri)
            N += [shade * (1 if sg > 0 else 0.8)] * 3
        g = rnd.uniform(0.75, 1.3)
        Cs += [np.array(linc((62, 96, 42))) * g * (1.25 if rnd.random() < 0.15 else 1.0)] * 12
    C = np.ones((len(P), 4))
    C[:, :3] = np.array(Cs)
    STORE.setdefault("Leaf", []).append((np.array(P), np.array(N), C))


def lamp_post(x, y):
    F_ = FLAT
    c = (30, 34, 32)
    lathe("Enamel", F_, x, y, [(0.24, 0.015), (0.24, 0.10), (0.20, 0.14), (0.19, 0.50), (0.15, 0.56), (0.13, 0.80), (0.095, 0.90), (0.085, 1.0), (0.062, 3.7), (0.085, 3.74), (0.085, 3.80), (0.05, 3.86), (0.05, 4.1)], c, 0.45, 14)
    for s in (-1, 1):
        tube("Enamel", F_, [(x, y, 3.85), (x + s * 0.18, y, 3.80), (x + s * 0.34, y, 3.92), (x + s * 0.36, y, 4.06)], 0.022, c, 0.45, 8)
        cx = x + s * 0.36
        lathe("Enamel", F_, cx, y, [(0.04, 4.02), (0.10, 4.08), (0.11, 4.12)], c, 0.45, 10)
        lathe("Neon", F_, cx, y, [(0.10, 4.12), (0.145, 4.30), (0.135, 4.44), (0.10, 4.50)], (255, 208, 150), 0.5, 12)
        lathe("Enamel", F_, cx, y, [(0.12, 4.49), (0.13, 4.52), (0.06, 4.62), (0.02, 4.66), (0.012, 4.76)], c, 0.45, 12)


# --- Weathering, shadow, and the data -------------------------------------------------------------------
def fbm(x, y, seed=0):
    """Cheap smooth noise about 0..1."""
    v = np.zeros_like(x)
    a = 0.5
    for k in range(4):
        f = 0.55 * 2.1 ** k
        v += a * np.sin(x * f * 1.7 + seed * 1.3 + 2.1 * np.sin(y * f * 0.9 + k)) * np.cos(y * f * 1.3 + seed * 2.7 + 1.7 * np.sin(x * f * 0.7 - k))
        a *= 0.55
    return np.clip(0.5 + v, 0, 1)


def weather(data):
    """The stain (alpha) of every wall marked DIRT, by place: grime near the pavement, soft blotches, and
    streaks run down from the ledges and sills."""
    P, N, C = data["Stucco"]
    m = C[:, 3] < 0
    p, n = P[m], N[m]
    u = np.where(np.abs(n[:, 1]) > 0.5, p[:, 0], p[:, 1])
    z = p[:, 2]
    a = 0.06 + 0.16 * fbm(u * 0.8, z * 0.5, 1) + 0.22 * np.clip(1 - z / 5.0, 0, 1)
    side = (np.abs(n[:, 1]) < 0.5) & (z > 10.9)
    a += np.where(side, 0.08 + 0.10 * fbm(u * 2.2, z * 0.18, 5), 0.0)
    for face, u0, u1, zl, reach in LEDGES:
        o, nd = face.o, face.M[1]
        dist = np.abs((p - o) @ nd)
        uu = (p - o) @ face.M[0]
        k = (dist < 0.3) & ((n @ nd) > 0.9) & (uu > u0 - 0.02) & (uu < u1 + 0.02) & (z < zl + 0.01) & (z > zl - reach)
        if k.any():
            t = 1 - (zl - z[k]) / reach
            s = 0.4 + 0.6 * np.clip(np.sin(uu[k] * 9.1 + 0.6) * np.sin(uu[k] * 4.3 + zl), 0, 1)
            edge = np.exp(-np.minimum(uu[k] - u0, u1 - uu[k]) / 0.12) * 0.5
            a[k] += 0.30 * t ** 1.5 * np.clip(s + edge, 0, 1.2)
    C[m, 3] = np.clip(a, 0.03, 0.75)
    # the stone's grime: soft, by height and place
    P, N, C = data["Stone"]
    u = P[:, 0] + P[:, 1]
    C[:, 3] = np.clip(0.06 + 0.30 * fbm(u * 1.5, P[:, 2] * 1.1, 3) * np.clip(1.2 - P[:, 2] / 3.0, 0.2, 1) + 0.40 * np.exp(-P[:, 2] / 0.22), 0.03, 0.7)


def uvs(P, N):
    """World-metre UVs by each triangle's main axis, as the other landmarks have them."""
    T = P.reshape(-1, 3, 3)
    n = np.repeat(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), 3, 0)
    a = np.abs(n)
    U = np.empty((len(P), 2))
    top = (a[:, 2] >= a[:, 0]) & (a[:, 2] >= a[:, 1])
    ew = ~top & (a[:, 0] >= a[:, 1])
    ns = ~top & ~ew
    U[top] = P[top][:, :2]
    U[ew] = np.stack([P[ew][:, 1] * np.where(n[ew][:, 0] > 0, 1, -1), P[ew][:, 2]], 1)
    U[ns] = np.stack([P[ns][:, 0] * np.where(n[ns][:, 1] > 0, -1, 1), P[ns][:, 2]], 1)
    return U


def add_mesh(name, P, N, C, U=None):
    n = len(P)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", P.astype(np.float32).ravel())
    me.loops.add(n)
    me.loops.foreach_set("vertex_index", np.arange(n, dtype=np.int32))
    me.polygons.add(n // 3)
    me.polygons.foreach_set("loop_start", np.arange(0, n, 3, dtype=np.int32))
    me.update()
    col = me.color_attributes.new("col", "FLOAT_COLOR", "CORNER")
    col.data.foreach_set("color", C.astype(np.float32).ravel())
    if U is not None:
        uv = me.uv_layers.new(name="uv")
        uv.data.foreach_set("uv", U.astype(np.float32).ravel())
    me.validate(clean_customdata=False)
    me.polygons.foreach_set("use_smooth", np.ones(n // 3, bool))
    me.normals_split_custom_set(N.astype(np.float32).tolist())
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def bake_shadow(data):
    """Soft contact shadow, baked by Cycles into the vertex colours (the game has no bounced light)."""
    use_cycles(48)
    kinds = [k for k in data if k not in ("Neon", "Glass", "Leaf")]
    objs = {}
    mat = bpy.data.materials.new("bake")
    mat.use_nodes = True
    for k in data:
        P, N, C = data[k]
        o = add_mesh("b" + k, P + N * 0.0, N, np.ones((len(P), 4)))
        o.data.materials.append(mat)
        objs[k] = o
    world = bpy.data.worlds.new("bake")
    scene.world = world
    world.light_settings.distance = 1.6
    scene.render.bake.target = "VERTEX_COLORS"
    for k in kinds:
        o = objs[k]
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        o.data.color_attributes.active_color = o.data.color_attributes["col"]
        bpy.ops.object.bake(type="AO")
        ao = np.empty(len(o.data.loops) * 4, np.float32)
        o.data.color_attributes["col"].data.foreach_get("color", ao)
        ao = ao.reshape(-1, 4)[:, 0]
        s = 0.50 + 0.50 * np.clip(ao, 0, 1) ** 0.75
        C = data[k][2]
        # the shadow is a little warm: the walls light each other
        C[:, 0] *= s ** 0.88
        C[:, 1] *= s
        C[:, 2] *= s ** 1.10
        print("AO", k, len(C) // 3, "mean", round(float(ao.mean()), 3))
    for o in objs.values():
        bpy.data.objects.remove(o)


def model():
    tower_front()
    tower_sides()
    wing()
    street_storey()
    pavement()
    furniture()
    data = {}
    for k, parts in STORE.items():
        P, N, C = (np.concatenate([p[i] for p in parts]) for i in range(3))
        T = P.reshape(-1, 3, 3)
        ok = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-10
        k3 = np.repeat(ok, 3)
        P, N, C = P[k3], N[k3], C[k3]
        # a normal that points through its own triangle would shade black: use the flat one
        T = P.reshape(-1, 3, 3)
        g = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        g = np.repeat(g / np.linalg.norm(g, axis=1)[:, None], 3, 0)
        bad = (N * g).sum(1) < 0.05
        N[bad] = g[bad]
        data[k] = [P, N, C]
        if bad.mean() > 0.01:
            print("NORMALS", k, "replaced", round(float(bad.mean()), 4))
    weather(data)
    print("TRIANGLES", sum(len(v[0]) // 3 for v in data.values()), {k: len(v[0]) // 3 for k, v in data.items()})
    bake_shadow(data)
    return {k: [P, N, C, uvs(P, N)] for k, (P, N, C) in data.items()}


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(RA.GEOMETRY, **{kind + s: v.astype(np.float32) for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", os.path.getsize(RA.GEOMETRY) // 1024, "KB")


# --- Pictures of that data ---------------------------------------------------------------------------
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
            elif isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[2]

    def scan(self, name, per, strength):
        """A Poly Haven scan as the game packs it (colour + roughness, normal): (colour out, roughness out)."""
        uv = self.new("ShaderNodeUVMap", uv_map="uv")
        sc = self.new("ShaderNodeVectorMath", operation="SCALE")
        self.link(uv.outputs[0], sc.inputs[0])
        sc.inputs["Scale"].default_value = 1 / per
        c = self.new("ShaderNodeTexImage")
        c.image = bpy.data.images.load(os.path.join(GROUND_TEX, "T_%s_C.png" % name), check_existing=True)
        c.image.alpha_mode = "CHANNEL_PACKED"
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(GROUND_TEX, "T_%s_N.png" % name), check_existing=True)
        n.image.colorspace_settings.name = "Non-Color"
        for t in (c, n):
            self.link(sc.outputs[0], t.inputs["Vector"])
        nm = self.new("ShaderNodeNormalMap", uv_map="uv")
        nm.inputs["Strength"].default_value = strength
        self.link(n.outputs["Color"], nm.inputs["Color"])
        self.link(nm.outputs[0], self.bsdf.inputs["Normal"])
        return c.outputs["Color"], c.outputs["Alpha"]


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    if kind in ("Stucco", "Stone"):
        scan, rough = g.scan("Stucco" if kind == "Stucco" else "Keystone", 1.6 if kind == "Stucco" else 2.0, 0.55)
        grey = g.new("ShaderNodeRGBToBW")
        g.link(scan, grey.inputs[0])
        # the scan's light and dark about its own middle, over the paint
        tone = g.math("ADD", 0.72, g.math("MULTIPLY", grey.outputs[0], 0.62 if kind == "Stucco" else 0.75))
        cc = g.new("ShaderNodeCombineColor")
        for i in range(3):
            g.link(tone, cc.inputs[i])
        base = g.mix(1.0, colour, cc.outputs[0], "MULTIPLY")
        base = g.mix(g.math("MULTIPLY", alpha, 0.85), base, g.mix(1.0, base, (0.40, 0.33, 0.26, 1), "MULTIPLY"))
        b.inputs["Roughness"].default_value = 0.85 if kind == "Stucco" else 0.6
    elif kind == "Ground":
        scan, rough = g.scan("Walk", 2.0, 0.8)
        base = g.mix(1.0, colour, scan, "MULTIPLY")
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.8
        b.inputs["Roughness"].default_value = 0.3
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.6
    elif kind == "Neon":
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 5.0 if night else 0.16
        b.inputs["Roughness"].default_value = 0.4
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["Specular IOR Level"].default_value = 0.9
        base = g.mix(1.0, colour, (0.55, 0.55, 0.60, 1), "MULTIPLY")
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            g.link(g.mix(pick, (1.0, 0.50, 0.19, 1), (1.0, 0.68, 0.38, 1)), b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 0.38), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    return g.m


def plain(name, lo, hi, c, rough=0.9):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    me = bpy.data.meshes.new(name)
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
    me.materials.append(m)


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        add_mesh(kind, P, N, C, U).data.materials.append(preview_material(kind, night))
    # stand-ins, for the pictures only: the streets, the neighbours
    plain("ground", (-300, -300, -0.6), (300, 300, -0.13), (0.055, 0.055, 0.058))
    plain("walk1", (-120, -CURB_E, -0.12), (RA.LOT[0], 0, 0.01), (0.34, 0.29, 0.25))
    plain("walk2", (W, D + 0.5, -0.12), (W + CURB_N, 90, 0.01), (0.34, 0.29, 0.25))
    plain("walk3", (-120, -19.0, -0.12), (28, -15.5, 0.01), (0.34, 0.29, 0.25))
    for x in range(-60, 60, 9):
        plain("line", (x, -9.3, -0.13), (x + 3, -9.18, -0.125), (0.7, 0.7, 0.68))
    plain("suland", (-9.0, 0.0, 0.0), (0.27, 20, 8.4), (0.03, 0.03, 0.033))
    plain("shops", (-26.0, 0.2, 0.0), (-9.0, 20, 6.0), (0.33, 0.24, 0.22))
    plain("bank", (-70.0, 0.0, 0.0), (-27.0, 24, 38.0), (0.42, 0.34, 0.24))
    plain("arcade", (4.0, D + 0.05, 0.0), (W - 0.05, D + 40, 6.5), (0.62, 0.50, 0.28))
    plain("across", (-40.0, -40.0, 0.0), (18.0, -19.0, 11.0), (0.10, 0.10, 0.11))
    plain("gesu side", (36.0, 0.0, 0.0), (60.0, 40.0, 14.0), (0.45, 0.38, 0.30))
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
        # late morning: the sun in the east-south-east, high (as in the August panorama)
        el, sun = math.radians(52), Vector((-0.42, -0.72, 0.0)).normalized()
        sun = Vector((sun.x * math.cos(el), sun.y * math.cos(el), math.sin(el)))
        sky.sun_elevation = el
        sky.sun_rotation = math.atan2(sun.x, sun.y)
        sky.sun_disc = False
        tint = nt.nodes.new("ShaderNodeMix")
        tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
        tint.inputs[0].default_value = 1.0
        tint.inputs[7].default_value = (1.0, 0.92, 0.80, 1)      # a photo's white balance
        nt.links.new(sky.outputs[0], tint.inputs[6])
        nt.links.new(tint.outputs[2], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.24
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.4, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = (-sun).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.012, 0.018, 0.048, 1)
        bg.inputs["Strength"].default_value = 0.8
        # the street's own lamps, for the pictures only (the game has its own)
        for x, y in ((-24, -16.5), (6, -16.5), (30, -16.5), (28.5, 14), (-30, -2.8)):
            d = bpy.data.lights.new("street", "POINT")
            d.color, d.energy, d.shadow_soft_size = (1.0, 0.72, 0.45), 420, 0.3
            o = bpy.data.objects.new("street", d)
            scene.collection.objects.link(o)
            o.location = (x, y, 8.5)
        for L in RA.lights():
            rect = L["kind"] == "rect"
            d = bpy.data.lights.new("l", "AREA" if rect else "POINT")
            d.color = lin(L["colour"])
            o = bpy.data.objects.new("l", d)
            scene.collection.objects.link(o)
            o.location = L["at"]
            if rect:
                d.shape, d.size, d.size_y = "RECTANGLE", L["width"], L["height"]
                d.energy = L["lumens"] * 0.10
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
            else:
                d.energy, d.shadow_soft_size = L["lumens"] * 0.10, 0.12


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_start, d.clip_end = 0.05, 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def pano(cam, heading, tilt, fov, size=(1456, 827)):
    """A solved Street View camera: (x, y, z, heading and pitch corrections), the URL's heading, tilt, fov.
    The front looks east, so x runs north and y west: heading 270 looks along +y."""
    x, y, z, dh, dp = cam
    h, p = math.radians(heading + dh), math.radians(tilt - 90 + dp)
    # the frame is turned from true north by the avenue's own 0.74 degrees
    t = h - math.radians(0.74) * -1
    look = Vector((math.cos(t) * math.cos(p), -math.sin(t) * math.cos(p), math.sin(p)))
    e = Vector((x, y, z))
    return tuple(e), tuple(e + look * 10), fov, size


CAM_A = (10.86, -4.86, 2.41, 1.52, -0.10)
CAM_B = (25.93, -17.96, 2.25, 2.54, -0.85)
CAM_D = (28.53, 4.66, 2.58, 1.15, -1.43)
VIEWS = {
    "day": ((34.0, -31.0, 8.0), (9.0, 2.0, 13.4), 50, (1300, 1500)),
    "front": ((W / 2, -62.0, 13.0), (W / 2, 0.0, 13.8), 28, (1200, 1500)),
    "street": ((-14.0, -11.5, 1.7), (9.0, -0.5, 9.5), 66, (1500, 1100)),
    "corner": ((29.5, -14.0, 1.7), (11.5, 2.0, 8.6), 68, (1500, 1100)),
    "crown": ((13.5, -16.0, 24.0), (6.6, 0.0, 25.2), 32, (1500, 1000)),
    "ornament": ((9.4, -8.0, 7.0), (6.9, 0.0, 8.3), 44, (1500, 1000)),
    "entrance": ((11.6, -7.6, 1.7), (9.7, 0.0, 2.9), 52, (1500, 1000)),
    "bar": ((0.6, -7.2, 1.7), (5.2, 0.0, 2.4), 50, (1500, 1000)),
    "wing": ((33.0, -10.0, 6.0), (16.5, 3.5, 7.2), 42, (1500, 1000)),
    "northside": ((30.0, 17.0, 1.7), (16.0, 6.0, 9.0), 70, (1500, 1100)),
    "south": ((-28.0, -12.0, 12.0), (4.0, 7.0, 18.0), 44, (1200, 1300)),
    "aerial": ((46.0, -44.0, 46.0), (8.5, 6.0, 12.0), 34, (1500, 1100)),
    "match": pano(CAM_B, 235, 122, 75),
    "matchB1": pano(CAM_B, 217, 108, 35),
    "matchB2": pano(CAM_B, 232, 95, 40),
    "matchA1": pano(CAM_A, 270, 90, 90),
    "matchA2": pano(CAM_A, 270, 125, 75),
    "matchD": pano(CAM_D, 200, 105, 90),
}


def use_cycles(samples):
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


def render(name, samples, scale):
    use_cycles(samples)
    scene.render.resolution_percentage = scale
    scene.cycles.use_denoising = True
    scene.cycles.sample_clamp_indirect = 4.0
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.60 if "night" not in name else 0.35
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:
        z = np.load(RA.GEOMETRY)
        data = {n[:-2]: [z[n[:-2] + s].astype(float) for s in ("_P", "_N", "_C", "_U")] for n in z.files if n.endswith("_P")}
    else:
        data = model()
        export(data)
    wanted = [a for a in args if not a.startswith("--")]
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    draft = "--draft" in args
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, 24 if draft else 128, 60 if draft else 100)
    if "--blend" in args:
        picture_scene(data, False)
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "ralston.blend"))


main()
