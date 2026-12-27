"""The Blender toolkit of the South Beach buildings: what <name>_blender.py models with, how it
hands the triangles to the game and how it renders them.

    import tides as M
    from deco_kit import *
    begin(M, seed=1936, wall=M.WALL, trim=M.TRIM)
    BODY = Path.plan([(0, 0), (M.W, 0), (M.W, M.D), (0, M.D)])
    def model(): ...
    run(model, VIEWS)

  Tools/landmarks/bl.sh <name> [--reuse] [--draft] [--audit] [--save] [--render day night street match ...]

Everything is metres in the building's frame (deco.py): x along the front to the right, y into
the lot, z up. A Path is a plan outline walked anticlockwise (its outside on the right hand):
walls, holes, ledges, windows, signs and neon are laid along it by distance s, height z and
depth d out from the wall, so they follow rounded corners. A Facet is one flat upright plane
with u to the viewer's right, z up and d out. Colours are sRGB tuples (or linear arrays).

Materials (kind), their vertex alpha:
  Stucco 0.12 (more = dirtier)   Enamel: painted metal/wood/plastic, alpha = roughness
  Stone: keystone/terrazzo 0.2   Ground: 0.05 lawn, 0.25 pavers, 0.45 concrete (dark: a pale sidewalk is Stone 0.22), 0.65 flagstone, 0.95 mulch
  Glass: use room()              Neon: 1 tube, 0.5 LED strip
  Fabric: canvas                 Leaf: plants       Block: glass block (alpha random)
  Sprig: cards of leafy twigs, cut out (both sides; uv into models/deco_tex/sprigs.png)
  Terracotta: barrel tiles (uv: along the eave, up the slope)   Bronze   Tile   Marble   Coral   Brick
Leaf and Fabric faces are one-sided in the game: the helpers here make both sides.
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
import deco  # noqa: E402
from kit import lin, stroke_outline  # noqa: E402
from letters import ellipse, glyph, lay_out, tube_loops  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")
FONTS = "/System/Library/Fonts/Supplemental/"
PI = math.pi
Z = np.array([0.0, 0.0, 1.0])
RNG = random.Random(1)


class STYLE:
    """The building's defaults, set by begin()."""
    wall = (236, 234, 226)
    trim = (244, 243, 238)
    frame = (232, 232, 226)      # window frames
    glass = (120, 146, 152)
    grime = (118, 108, 94)
    roof = (168, 166, 160)
    iron = (30, 30, 32)
    lit = 0.45                   # how many windows are lit at night
    drips = ()                   # heights rain streaks start under (ledges, parapet)
    grain = 1.0


_M = None
SHOTS = None
scene = None


def begin(module, seed=1, **style):
    """Starts a building: module = its deco-style module; style: STYLE's names."""
    global _M, SHOTS, scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _M = module
    SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", module.__name__)
    RNG.seed(seed)
    for k, v in style.items():
        if not hasattr(STYLE, k):
            raise AttributeError("STYLE has no " + k)
        setattr(STYLE, k, v)


# --- Colours and weather --------------------------------------------------------------------------
_LIN = {}


def L(c):
    """An sRGB tuple as a linear array (arrays pass through)."""
    if not isinstance(c, tuple):
        return c
    if c not in _LIN:
        _LIN[c] = np.array(lin(c), float)
    return _LIN[c]


_H = np.random.RandomState(7).rand(4096)


def vn(x):
    """Value noise in one direction, 0..1."""
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return _H[i % 4096] * (1 - f) + _H[(i + 1) % 4096] * f


def streak(u):
    """Runs of dirty water: 0..1, in narrow columns gathered in patches."""
    return min(1.0, max(0.0, (0.40 * vn(u * 0.9 + 11) + 0.35 * vn(u * 4.1 + 71) + 0.25 * vn(u * 11.0 + 401) - 0.40) * 2.6))


def dirty(c, f, to=None):
    f = min(1.0, max(0.0, f))
    return L(c) * (1 - f) + L(to or STYLE.grime) * f


def given(*colours):
    """The first colour that was given (a colour may be an array, which has no truth value)."""
    return next(c for c in colours if c is not None)


def tone(c, spread=0.05, warm=0.02):
    """This piece's own shade of the colour."""
    f, w = 1 + RNG.uniform(-spread, spread), RNG.uniform(-warm, warm)
    return L(c) * np.array([f * (1 + w), f, f * (1 - 1.6 * w)])


def weather(c, s, z, foot=True, drips=None, amount=1.0):
    """Painted stucco at distance s along a wall and height z: uneven paint, streaks under what
    drips, a grey foot."""
    k = 0.035 * vn(s * 0.6 + z * 0.21) + 0.02 * vn(z * 1.3 + 90 + s * 0.13)
    for h in STYLE.drips if drips is None else drips:
        t = h - z
        if -0.01 <= t < 2.4:
            k += 0.20 * streak(s + h * 7.7) * (1 - t / 2.4) ** 1.5
    if foot and z < 0.9:
        k += 0.24 * (1 - max(z, 0) / 0.9) ** 2 * (0.45 + 0.55 * vn(s * 1.9 + 5))
    return dirty(c, k * amount)


# --- Triangle store -----------------------------------------------------------------------------
class Geo:
    """Triangles by material: positions, normals, linear colour + alpha, uv."""

    def __init__(self):
        self.d = {}

    def tri3(self, kind, p, n, c, a, uv):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(n[k])
            e[2].append((c[k][0], c[k][1], c[k][2], a[k]))
            e[3].append(uv[k])

    def poly(self, kind, pts, colour, alpha=0.12, normals=None, want=None, uv=None, uvo=(0.0, 0.0), tris=None):
        """A flat convex polygon (points in order round it), turned to face `want`. colour and
        alpha: one, or a list with one a corner."""
        p = [np.asarray(q, float) for q in pts]
        k = len(p)
        if tris is None:
            tris = [(0, i, i + 1) for i in range(1, k - 1)]
        nx = ny = nz = 0.0
        for i in range(k):
            ax, ay, az = p[i]
            bx, by, bz = p[(i + 1) % k]
            nx += (ay - by) * (az + bz)
            ny += (az - bz) * (ax + bx)
            nz += (ax - bx) * (ay + by)
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln < 1e-10:
            return
        n = np.array([nx / ln, ny / ln, nz / ln])
        flip = want is not None and float(n[0] * want[0] + n[1] * want[1] + n[2] * want[2]) < 0
        if flip:
            n = -n
        cs = [L(c) for c in colour] if isinstance(colour, list) else [L(colour)] * k
        al = alpha if isinstance(alpha, (list, np.ndarray)) else [alpha] * k
        ns = normals if normals is not None else [n] * k
        if uv is None:
            g = STYLE.grain if kind == "Stone" else 1.0
            if abs(n[2]) > 0.7:
                uv = [(q[0] * g + uvo[0], q[1] * g + uvo[1]) for q in p]
            else:
                h = math.hypot(n[0], n[1])
                t = (-n[1] / h, n[0] / h)
                uv = [((q[0] * t[0] + q[1] * t[1]) * g + uvo[0], q[2] * g + uvo[1]) for q in p]
        for t in tris:
            if flip:
                t = (t[0], t[2], t[1])
            self.tri3(kind, [p[i] for i in t], [ns[i] for i in t], [cs[i] for i in t], [al[i] for i in t], [uv[i] for i in t])

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}

    def count(self):
        return {k: len(v[0]) // 3 for k, v in self.d.items()}


G = Geo()


# --- Plain shapes ------------------------------------------------------------------------------------
def box(kind, lo, hi, colour, alpha=0.12, faces="xXyYzZ"):
    """An axis-aligned box; lower-case face = the low side of that axis."""
    x0, y0, z0 = (min(a, b) for a, b in zip(lo, hi))
    x1, y1, z1 = (max(a, b) for a, b in zip(lo, hi))
    q = {"x": ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], (-1, 0, 0)), "X": ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
         "y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)), "Y": ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], (0, 1, 0)),
         "z": ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)), "Z": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))}
    for f in faces:
        G.poly(kind, q[f][0], colour, alpha, want=q[f][1])


def rbox(kind, lo, hi, colour, alpha=0.12, r=0.015, bottom=False):
    """A box with its edges rounded over (one smooth chamfer): furniture, caps, planters."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    r = min(r, (x1 - x0) / 2.01, (y1 - y0) / 2.01, (z1 - z0) / 1.01)
    ring = [((x0 + r, y0), (0, -1)), ((x1 - r, y0), (0, -1)), ((x1, y0 + r), (1, 0)), ((x1, y1 - r), (1, 0)),
            ((x1 - r, y1), (0, 1)), ((x0 + r, y1), (0, 1)), ((x0, y1 - r), (-1, 0)), ((x0, y0 + r), (-1, 0))]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    top = [(min(max(p[0], x0 + r), x1 - r), min(max(p[1], y0 + r), y1 - r)) for p, _ in ring]
    for i in range(8):
        j = (i + 1) % 8
        (a, na), (b, nb) = ring[i], ring[j]
        na3, nb3 = np.array([*na, 0.0]), np.array([*nb, 0.0])
        G.poly(kind, [(*a, z0), (*b, z0), (*b, z1 - r), (*a, z1 - r)], colour, alpha, normals=[na3, nb3, nb3, na3], want=na3 + nb3)
        G.poly(kind, [(*a, z1 - r), (*b, z1 - r), (*top[j], z1), (*top[i], z1)], colour, alpha, normals=[na3, nb3, Z, Z], want=na3 + nb3 + Z)
    G.poly(kind, [(x0 + r, y0 + r, z1), (x1 - r, y0 + r, z1), (x1 - r, y1 - r, z1), (x0 + r, y1 - r, z1)], colour, alpha, want=Z)
    if bottom:
        G.poly(kind, [(*p, z0) for p, _ in ring], colour, alpha, want=-Z)
    del cx, cy


def profile_normals(prof):
    """For each segment of [(d, z)] (going up, solid behind) the normals (nd, nz) at its two
    ends, smoothed where the turn is gentle."""
    seg = []
    for a, b in zip(prof[:-1], prof[1:]):
        t = np.array([b[0] - a[0], b[1] - a[1]], float)
        t /= max(np.linalg.norm(t), 1e-9)
        seg.append(np.array([t[1], -t[0]]))
    out = []
    for i, n in enumerate(seg):
        ends = []
        for j in (i - 1, i + 1):
            m = n
            if 0 <= j < len(seg) and n @ seg[j] > 0.72:
                m = (n + seg[j]) / np.linalg.norm(n + seg[j])
            ends.append(m)
        out.append(ends)
    return out


def lathe(kind, c, prof, colour, alpha=0.12, seg=16, a0=0.0, a1=2 * PI):
    """A turned shape about the upright at c = (x, y): prof [(r, z)] from the bottom up."""
    pn = profile_normals([(r, z) for r, z in prof])
    for j in range(len(prof) - 1):
        for i in range(seg):
            t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
            q, ns, uv = [], [], []
            for t, k, e in ((t0, j, 0), (t1, j, 0), (t1, j + 1, 1), (t0, j + 1, 1)):
                r, z = prof[k]
                q.append((c[0] + r * math.cos(t), c[1] + r * math.sin(t), z))
                nr, nz = pn[j][e]
                ns.append(np.array([nr * math.cos(t), nr * math.sin(t), nz]))
                uv.append((t * max(prof[j][0], prof[j + 1][0]), z))
            m = sum(ns)
            if prof[j][0] < 1e-6:
                q, ns, uv = [q[0], q[2], q[3]], [ns[0], ns[2], ns[3]], [uv[0], uv[2], uv[3]]
            elif prof[j + 1][0] < 1e-6:
                q, ns, uv = q[:3], ns[:3], uv[:3]
            G.poly(kind, q, colour, alpha, normals=ns, want=m, uv=uv)


def cyl(kind, x, y, r0, z0, z1, colour, alpha=0.12, r1=None, sides=24, caps="Zz"):
    """A round upright, straight or tapered."""
    r1 = r0 if r1 is None else r1
    lathe(kind, (x, y), [(r0, z0), (r1, z1)], colour, alpha, sides)
    ring = [(math.cos(2 * PI * i / sides), math.sin(2 * PI * i / sides)) for i in range(sides)]
    if "Z" in caps and r1 > 0:
        G.poly(kind, [(x + a * r1, y + b * r1, z1) for a, b in ring], colour, alpha, want=Z)
    if "z" in caps and r0 > 0:
        G.poly(kind, [(x + a * r0, y + b * r0, z0) for a, b in ring], colour, alpha, want=-Z)


def tube(kind, path, r, colour, alpha=0.4, sides=6, closed=False, caps=True):
    """A round bar along a 3D polyline, smooth shaded; r: one radius or one a point."""
    path = [np.array(p, float) for p in path]
    keep = [i for i, p in enumerate(path) if i == 0 or np.linalg.norm(p - path[i - 1]) > 1e-5]
    rad = [r[i] for i in keep] if isinstance(r, (list, tuple)) else [r] * len(keep)
    path = [path[i] for i in keep]
    if closed and len(path) > 2 and np.linalg.norm(path[0] - path[-1]) < 1e-5:
        path, rad = path[:-1], rad[:-1]
    m = len(path)
    if m < 2:
        return
    rings, norms, a, last = [], [], None, None
    unit_ = lambda v: v / max(np.linalg.norm(v), 1e-9)  # noqa: E731
    for i, p in enumerate(path):
        t0 = unit_(p - path[(i - 1) % m]) if closed or i > 0 else None
        t1 = unit_(path[(i + 1) % m] - p) if closed or i < m - 1 else None
        t0, t1 = (t1 if t0 is None else t0), (t0 if t1 is None else t1)
        t = t0 + t1
        t = unit_(t) if np.linalg.norm(t) > 1e-3 else t1
        if a is None:
            a = np.cross(t, Z)
            if np.linalg.norm(a) < 1e-3:
                a = np.cross(t, [1.0, 0, 0])
        else:                                                               # turned with the bar, so that no bend flips it
            v, c = np.cross(last, t), float(last @ t)
            if c > -0.999:
                a = a + np.cross(v, a) + np.cross(v, np.cross(v, a)) / (1 + c)
        last = t
        a = unit_(a - t * (a @ t))
        b = np.cross(t, a)
        ds = [math.cos(2 * PI * k / sides) * a + math.sin(2 * PI * k / sides) * b for k in range(sides)]
        bend, wide = t1 - t0, 1 / max(float(t @ t1), 0.4)                   # as wide in the mitre as in the bar
        bend = unit_(bend) if np.linalg.norm(bend) > 1e-4 else bend * 0
        rings.append([p + rad[i] * (v + bend * float(v @ bend) * (wide - 1)) for v in ds])
        norms.append(ds)
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        for k in range(sides):
            k2 = (k + 1) % sides
            G.poly(kind, [rings[i][k], rings[i][k2], rings[j][k2], rings[j][k]], colour, alpha,
                   normals=[norms[i][k], norms[i][k2], norms[j][k2], norms[j][k]], want=norms[i][k] + norms[i][k2])
    if caps and not closed:
        G.poly(kind, rings[0], colour, alpha, want=path[0] - path[1])
        G.poly(kind, rings[-1], colour, alpha, want=path[-1] - path[-2])


def flat_poly(kind, loop, colour, want, alpha=0.12, holes=()):
    """Any flat outline in space (concave too), with holes. colour: one, or f(x, y, z)."""
    lps = [[Vector(q) for q in lp] for lp in [loop, *holes]]
    pts = [tuple(q) for lp in lps for q in lp]
    for t in tessellate_polygon(lps):
        q = [pts[i] for i in t]
        G.poly(kind, q, [colour(*p) for p in q] if callable(colour) else colour, alpha, want=want)


def deck(outline, z, colour=None, kind="Stucco", alpha=0.25, down=False):
    """A flat plan outline [(x, y)] at height z, facing up (or down)."""
    flat_poly(kind, [(p[0], p[1], z) for p in outline], STYLE.roof if colour is None else colour, -Z if down else Z, alpha)


def prism(kind, outline, z0, z1, colour, alpha=0.12, top=True, bottom=False, arris=0.0):
    """A plan outline extruded up, its corners eased by `arris`."""
    P = Path.plan([(p[0], p[1]) + tuple(p[2:]) for p in outline], arris=arris)
    strip(P, 0, P.length, z0, z1, 0, kind, colour, alpha)
    ring = P.outline()
    if top:
        deck(ring, z1, colour, kind, alpha)
    if bottom:
        deck(ring, z0, colour, kind, alpha, down=True)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# --- A plan outline as a path ----------------------------------------------------------------------
class Seg:
    __slots__ = ("line", "s", "ln", "a", "t", "c", "r", "a0", "a1", "hand", "arris", "ends")


class Path:
    """A line in plan with its outside on the right. Path.plan() makes one from corner points."""

    def __init__(self):
        self.segs = []
        self.length = 0.0
        self.sides = []         # for each plan point k: (s where its side starts, length trimmed off that start)

    def line(self, a, b):
        g = Seg()
        a, b = np.array(a, float), np.array(b, float)
        g.line, g.s, g.ln, g.a, g.arris, g.ends = True, self.length, float(np.linalg.norm(b - a)), a, False, (None, None)
        if g.ln < 1e-9:
            return self
        g.t = (b - a) / g.ln
        self.segs.append(g)
        self.length += g.ln
        return self

    def arc(self, c, r, a0, a1, hand=1, arris=False):
        """Round centre c: angles of the way out from the centre (0 = -y, 90 = +x, degrees). hand 1:
        the outside is away from c (a convex corner, a0 < a1); -1: toward it (a0 > a1)."""
        g = Seg()
        g.line, g.s, g.ln, g.c, g.r, g.a0, g.a1, g.hand, g.arris = False, self.length, r * math.radians(abs(a1 - a0)), np.array(c, float), r, a0, a1, hand, arris
        self.segs.append(g)
        self.length += g.ln
        return self

    @staticmethod
    def plan(points, closed=True, arris=0.02):
        """points: [(x, y)] or [(x, y, radius)] anticlockwise from above (a front along +x at
        y = 0 looks out to -y). Convex corners without a radius are eased by `arris`; ledges and
        mouldings stay mitred round those."""
        P = Path()
        n = len(points)
        xy = [np.array(p[:2], float) for p in points]
        rad = [(p[2] if len(p) > 2 and p[2] else None) for p in points]
        cut, arcs = [0.0] * n, [None] * n
        mitre = [None] * n                  # at a square corner: (length cut off, tangent of half the turn)
        for i in range(n):
            if not closed and i in (0, n - 1):
                continue
            u = xy[i] - xy[i - 1]
            v = xy[(i + 1) % n] - xy[i]
            u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
            turn = math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u @ v))
            r = rad[i]
            eased = False
            if r is None:
                half = math.tan(math.radians(turn) / 2)
                if turn > 8 and arris > 0:
                    r, eased = arris, True
                    mitre[i] = (r * half, half)
                else:
                    mitre[i] = (0.0, half) if abs(turn) < 170 else None
                    continue
            if abs(turn) < 0.5:
                continue
            cut[i] = r * math.tan(math.radians(abs(turn)) / 2)
            out = np.array([u[1], -u[0]])
            a0 = math.degrees(math.atan2(out[0], -out[1]))
            start = xy[i] - u * cut[i]
            if turn > 0:
                arcs[i] = (start - out * r, r, a0, a0 + turn, 1, eased)
            else:
                arcs[i] = (start + out * r, r, a0 + 180, a0 + 180 + turn, -1, False)
        for i in range(n):
            if arcs[i] and i > 0:
                P.arc(*arcs[i])
            if i == n - 1 and not closed:
                P.sides.append((P.length, 0.0))
                break
            P.sides.append((P.length, cut[i]))
            j = (i + 1) % n
            d = xy[j] - xy[i]
            d = d / np.linalg.norm(d)
            P.line(xy[i] + d * cut[i], xy[j] - d * cut[j])
            if P.segs:
                P.segs[-1].ends = (mitre[i], mitre[j])
        if closed and arcs[0]:
            P.arc(*arcs[0])
        P.closed = closed
        return P

    def S(self, k, u):
        """The distance along the path of the point u metres after plan point k, along its side."""
        s, cut = self.sides[k]
        return s + u - cut

    def seg(self, s):
        for i, g in enumerate(self.segs):
            if s <= g.s + g.ln + 1e-9:
                return i
        return len(self.segs) - 1

    def P(self, s, z, d=0.0, i=None):
        i = self.seg(s) if i is None else i
        g = self.segs[i]
        u = s - g.s
        if g.line:
            if d:                   # a line set in or out from the wall ends where it meets the next side's
                (e0, e1), v = g.ends, u
                if e0:
                    lim = -e0[0] - d * e0[1]
                    if d * e0[1] < 0:
                        u = max(u, lim)
                    elif e0[0] == 0 and abs(v) < 1e-6:
                        u = lim
                if e1:
                    lim = g.ln + e1[0] + d * e1[1]
                    if d * e1[1] < 0:
                        u = min(u, lim)
                    elif e1[0] == 0 and abs(v - g.ln) < 1e-6:
                        u = lim
            return np.array([g.a[0] + g.t[0] * u + g.t[1] * d, g.a[1] + g.t[1] * u - g.t[0] * d, z])
        th = math.radians(g.a0 + (g.a1 - g.a0) * u / g.ln)
        o = np.array([math.sin(th), -math.cos(th)])
        if g.arris:         # an eased square corner: what stands off it stays mitred
            na, nb = (np.array([math.sin(math.radians(a)), -math.cos(math.radians(a))]) for a in (g.a0, g.a1))
            if d >= 0:
                q = g.c + o * g.r + o * d / max(o @ na, o @ nb)
            elif g.r + d > 0:
                q = g.c + o * (g.r + d)
            else:
                q = g.c + (na + nb) * (g.r + d) / (1 + na @ nb)
        else:
            q = g.c + o * (g.r + d * g.hand)
        return np.array([q[0], q[1], z])

    def N(self, s, i=None, sharp=None):
        """The way out at s. sharp = the middle of the piece being drawn: flat normals round an
        eased corner for what stands off it."""
        i = self.seg(s) if i is None else i
        g = self.segs[i]
        if g.line:
            return np.array([g.t[1], -g.t[0], 0.0])
        a = g.a0 + (g.a1 - g.a0) * (s - g.s) / g.ln
        if g.arris and sharp is not None:
            a = g.a0 if sharp - g.s < g.ln / 2 else g.a1
        th = math.radians(a)
        return np.array([math.sin(th), -math.cos(th), 0.0]) * g.hand

    def T(self, s, i=None):
        """The way along at s."""
        n = self.N(s, i)
        return np.array([-n[1], n[0], 0.0])

    def spans(self, s0, s1, flat=0.9, curve=9.0):
        """[(segment, sa, sb)] covering s0..s1: pieces of `flat` metres, or `curve` degrees."""
        out = []
        for i, g in enumerate(self.segs):
            a, b = max(s0, g.s), min(s1, g.s + g.ln)
            if b - a < 1e-6:
                continue
            if g.line:
                n = max(1, int(math.ceil((b - a) / flat)))
            elif g.arris:
                n = 2
            else:
                n = max(1, int(math.ceil((b - a) / g.ln * abs(g.a1 - g.a0) / curve)))
            out += [(i, a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]
        return out

    def outline(self, d=0.0, s0=None, s1=None):
        """[(x, y)] along it, d out."""
        s0, s1 = 0.0 if s0 is None else s0, self.length if s1 is None else s1
        sp = self.spans(s0, s1, flat=1e9)
        pts = [tuple(self.P(a, 0, d, i)[:2]) for i, a, b in sp]
        if s0 > 0 or s1 < self.length - 1e-6 or not getattr(self, "closed", True):
            i, a, b = sp[-1]
            pts.append(tuple(self.P(b, 0, d, i)[:2]))
        return [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > 1e-5]

    def place(self, s0, z0, d0=0.0):
        """For signs: place(u, v, d) from (s0, z0), d0 out from the wall."""
        return lambda u, v, d=0.0: self.P(s0 + u, z0 + v, d0 + d)

    def facet(self, s0, s1, d=0.0):
        """The flat plane between two points of the path, d out."""
        return Facet(self.P(s0, 0, d), self.P(s1, 0, d))


class Facet:
    """An upright plane from plan point a to b (a on the viewer's left): at(u, z, d)."""

    def __init__(self, a, b):
        self.a = np.array(a[:2], float)
        v = np.array(b[:2], float) - self.a
        self.L = float(np.linalg.norm(v))
        self.u = v / self.L
        self.n = np.array([self.u[1], -self.u[0]])
        self.N = np.array([self.n[0], self.n[1], 0.0])
        self.T = np.array([self.u[0], self.u[1], 0.0])

    def at(self, u, z, d=0.0):
        return np.array([self.a[0] + self.u[0] * u + self.n[0] * d, self.a[1] + self.u[1] * u + self.n[1] * d, z])

    def place(self, u0, z0, d0=0.0):
        return lambda u, v, d=0.0: self.at(u0 + u, z0 + v, d0 + d)

    def poly(self, kind, pts, colour, alpha=0.12, normals=None, want=(0, 0, 1), **k):
        """pts [(u, z, d)]; normals and want in (u, z, d) too."""
        way = lambda q: self.T * q[0] + Z * q[1] + self.N * q[2]  # noqa: E731
        G.poly(kind, [self.at(*q) for q in pts], colour, alpha, None if normals is None else [way(q) / np.linalg.norm(q) for q in normals],
               way(want), **k)

    def quad(self, kind, u0, u1, z0, z1, d, colour, alpha=0.12, **k):
        self.poly(kind, [(u0, z0, d), (u1, z0, d), (u1, z1, d), (u0, z1, d)], colour, alpha, **k)

    def box(self, kind, u0, u1, z0, z1, d0, d1, colour, alpha=0.12, faces="olrTB"):
        """A bar standing from d0 out to d1: o outer, l left, r right, T top, B bottom, i inner."""
        if "o" in faces:
            self.quad(kind, u0, u1, z0, z1, d1, colour, alpha)
        if "i" in faces:
            self.quad(kind, u0, u1, z0, z1, d0, colour, alpha, want=(0, 0, -1))
        for f, u, sign in (("l", u0, -1), ("r", u1, 1)):
            if f in faces:
                self.poly(kind, [(u, z0, d0), (u, z0, d1), (u, z1, d1), (u, z1, d0)], colour, alpha, want=(sign, 0, 0))
        for f, z, sign in (("T", z1, 1), ("B", z0, -1)):
            if f in faces:
                self.poly(kind, [(u0, z, d0), (u1, z, d0), (u1, z, d1), (u0, z, d1)], colour, alpha, want=(0, sign, 0))

    def shape(self, kind, loops, d, colour, alpha=0.12, back=None):
        """A flat shape: outline and holes [(u, z)], facing out at depth d; back: its edges run
        back to that depth."""
        pts = [q for lp in loops for q in lp]
        for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops]):
            q = [pts[i] for i in t]
            self.poly(kind, [(a[0], a[1], d) for a in q], [colour(*a) for a in q] if callable(colour) else colour, alpha)
        if back is not None:
            c = colour if not callable(colour) else STYLE.trim
            for k, lp in enumerate(loops):
                area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(lp, lp[1:] + lp[:1]))
                turn = (1 if area > 0 else -1) * (1 if k == 0 else -1)
                for a, b in zip(lp, lp[1:] + lp[:1]):
                    if math.dist(a, b) > 1e-6:
                        self.poly(kind, [(*a, back), (*b, back), (*b, d), (*a, d)], c, alpha, want=((b[1] - a[1]) * turn, (a[0] - b[0]) * turn, 0))

    def tube(self, kind, path, r, colour, alpha=0.4, sides=6, closed=False):
        tube(kind, [self.at(*q) for q in path], r, colour, alpha, sides, closed)

    def relief(self, kind, u0, u1, z0, z1, height, nu, nz, colour, base=0.0, alpha=0.15, deep=(66, 55, 44)):
        """A carved or cast panel: height(x, y) in metres (arrays 0..1) over the plane at `base`."""
        X, Y = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nz + 1))
        H = height(X, Y)
        w, h = u1 - u0, z1 - z0
        Nn = np.stack([-np.gradient(H, w / nu, axis=1), -np.gradient(H, h / nz, axis=0), np.ones_like(H)], -1)
        Nn /= np.linalg.norm(Nn, axis=-1, keepdims=True)
        k = np.ones(9) / 9
        B = np.apply_along_axis(lambda r: np.convolve(np.pad(r, 4, "edge"), k, "valid"), 1, H)
        B = np.apply_along_axis(lambda r: np.convolve(np.pad(r, 4, "edge"), k, "valid"), 0, B)
        occ = np.clip((B - H) / 0.014, 0, 1) * 0.55
        for j in range(nz):
            for i in range(nu):
                ix = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
                self.poly(kind, [(u0 + X[q] * w, z0 + Y[q] * h, base + H[q]) for q in ix], [dirty(colour, occ[q], deep) for q in ix], alpha,
                          normals=[(Nn[q][0], Nn[q][1], Nn[q][2]) for q in ix])


# --- Walls -----------------------------------------------------------------------------------------------
def _breaks(vals, lo, hi, step):
    vals = sorted(v for v in vals if lo - 1e-9 <= v <= hi + 1e-9)
    out = [vals[0]]
    for q in vals[1:]:
        if q - out[-1] < 1e-5:
            continue
        n = max(1, int(math.ceil((q - out[-1]) / step)))
        p = out[-1]
        out += [p + (q - p) * i / n for i in range(1, n + 1)]
    return out


def wall(path, s0, s1, z0, z1, holes=(), colour=None, paint=(), kind="Stucco", d=0.0, foot=True, drips=None, step=(0.35, 0.6), alpha=0.12, dirt=1.0):
    """The wall from s0 to s1 and z0 to z1. holes: [(sa, sb, za, zb)] left out (windows close
    them). paint: [(sa, sb, za, zb, colour)] painted areas, the last on top. step: how finely it
    is cut for its weathering (hidden sides: (3, 3))."""
    base = given(colour, STYLE.wall)
    holes = [h[:4] for h in holes]
    ss = {s0, s1}
    for i, a, b in path.spans(s0, s1, flat=1e9):
        ss |= {a, b}
    zs = {z0, z1}
    for h in list(holes) + [p[:4] for p in paint]:
        ss |= {min(max(h[0], s0), s1), min(max(h[1], s0), s1)}
        zs |= {min(max(h[2], z0), z1), min(max(h[3], z0), z1)}
    ss, zs = _breaks(ss, s0, s1, step[0]), _breaks(zs, z0, z1, step[1])
    lift = d
    for a, b in zip(ss[:-1], ss[1:]):
        m = (a + b) / 2
        i = path.seg(m)
        na, nb = path.N(a, i), path.N(b, i)
        cols = [h for h in holes if h[0] < m < h[1]]
        pts = [p for p in paint if p[0] < m < p[1]]
        for v0, v1 in zip(zs[:-1], zs[1:]):
            zm = (v0 + v1) / 2
            if any(h[2] < zm < h[3] for h in cols):
                continue
            c = base
            for p in pts:
                if p[2] < zm < p[3]:
                    c = p[4]
            if dirt:
                cs = [weather(c, s, z, foot, drips, dirt) for s, z in ((a, v0), (b, v0), (b, v1), (a, v1))]
            else:
                cs = c
            G.poly(kind, [path.P(a, v0, lift, i), path.P(b, v0, lift, i), path.P(b, v1, lift, i), path.P(a, v1, lift, i)], cs, alpha,
                   normals=[na, nb, nb, na], want=na + nb, uv=[(a, v0), (b, v0), (b, v1), (a, v1)])


def strip(path, s0, s1, z0, z1, d, kind, colour, alpha=0.12, out=True):
    """A plain band at depth d along the path."""
    for i, a, b in path.spans(s0, s1):
        off = (a + b) / 2 if abs(d) > 0.004 else None
        na, nb = path.N(a, i, off), path.N(b, i, off)
        if not out:
            na, nb = -na, -nb
        G.poly(kind, [path.P(a, z0, d, i), path.P(b, z0, d, i), path.P(b, z1, d, i), path.P(a, z1, d, i)], colour, alpha,
               normals=[na, nb, nb, na], want=na + nb, uv=[(a, z0), (b, z0), (b, z1), (a, z1)])


def flat_s(path, s0, s1, d0, d1, z, kind, colour, alpha=0.12, down=False):
    """A level strip from d0 out to d1."""
    for i, a, b in path.spans(s0, s1):
        G.poly(kind, [path.P(a, z, d0, i), path.P(b, z, d0, i), path.P(b, z, d1, i), path.P(a, z, d1, i)], colour, alpha, want=-Z if down else Z)


def end_s(path, s, z0, z1, d0, d1, kind, colour, alpha=0.12, left=True):
    """The end face of something on the wall at s."""
    i = path.seg(s + (1e-6 if left else -1e-6))
    t = path.T(s, i) * (-1 if left else 1)
    G.poly(kind, [path.P(s, z0, d0, i), path.P(s, z0, d1, i), path.P(s, z1, d1, i), path.P(s, z1, d0, i)], colour, alpha, want=t)


def box_s(path, s0, s1, z0, z1, d0, d1, kind, colour, alpha=0.12, faces="oTBlr"):
    """A bar bent along the path: o outer, i inner, T top, B bottom, l and r its ends."""
    if "o" in faces:
        strip(path, s0, s1, z0, z1, d1, kind, colour, alpha)
    if "i" in faces:
        strip(path, s0, s1, z0, z1, d0, kind, colour, alpha, out=False)
    if "T" in faces:
        flat_s(path, s0, s1, d0, d1, z1, kind, colour, alpha)
    if "B" in faces:
        flat_s(path, s0, s1, d0, d1, z0, kind, colour, alpha, down=True)
    if "l" in faces:
        end_s(path, s0, z0, z1, d0, d1, kind, colour, alpha, True)
    if "r" in faces:
        end_s(path, s1, z0, z1, d0, d1, kind, colour, alpha, False)


def band(path, s0, s1, prof, colour=None, kind="Stucco", caps=True, wear=0.10, alpha=0.12):
    """A moulding swept along the path: prof [(d, z)] from the foot up, over the top and back.
    The full length of a closed path joins up."""
    c0 = L(given(colour, STYLE.trim))
    pn = profile_normals(prof)
    for i, a, b in path.spans(s0, s1, flat=0.8):
        m = (a + b) / 2
        na, nb = path.N(a, i, m), path.N(b, i, m)
        for j in range(len(prof) - 1):
            (d0, z0), (d1, z1) = prof[j], prof[j + 1]
            e0, e1 = pn[j]
            q = [path.P(a, z0, d0, i), path.P(b, z0, d0, i), path.P(b, z1, d1, i), path.P(a, z1, d1, i)]
            ns = [na * e0[0] + Z * e0[1], nb * e0[0] + Z * e0[1], nb * e1[0] + Z * e1[1], na * e1[0] + Z * e1[1]]
            w = wear * (1.9 if ns[0][2] > 0.5 else 0.7)
            cs = [dirty(c0, w * (0.3 + streak(s))) for s in (a, b, b, a)]
            G.poly(kind, q, cs, alpha, normals=ns, want=sum(ns))
    if caps and not (getattr(path, "closed", False) and s1 - s0 > path.length - 1e-4):
        for s, left in ((s0, True), (s1, False)):
            i = path.seg(s + (1e-6 if left else -1e-6))
            flat_poly(kind, [path.P(s, z, d, i) for d, z in prof], c0, path.T(s, i) * (-1 if left else 1), alpha)


def coping(path, s0, s1, z, thick, h=0.10, over=0.04, colour=None):
    """A parapet's cap: `thick` wide, standing `over` proud both sides, its top at z."""
    e = 0.012
    band(path, s0, s1, [(0.0, z - h), (over, z - h), (over, z - e), (over - e, z), (-thick - over + e, z), (-thick - over, z - e), (-thick - over, z - h), (-thick, z - h)], colour)


def parapet(path, s0, s1, z_roof, z_top, thick=0.22, colour=None, cap=None, capped=True):
    """The inside and the top of a parapet whose outside is part of the wall."""
    strip(path, s0, s1, z_roof, z_top, -thick, "Stucco", dirty(given(colour, STYLE.wall), 0.22), 0.2, out=False)
    if capped:
        coping(path, s0, s1, z_top + 0.06, thick, colour=cap)
    else:
        flat_s(path, s0, s1, -thick, 0.0, z_top, "Stucco", given(cap, colour, STYLE.trim), 0.2)
        for s, left in ((s0, True), (s1, False)):
            end_s(path, s, z_roof, z_top, -thick, 0.0, "Stucco", given(colour, STYLE.wall), 0.15, left)


def stepped(path, steps, z0, z_roof, colour=None, thick=0.22, paint=(), cap=0.05, cap_colour=None):
    """A stepped (ziggurat) parapet over a wall that ends at z0: steps [(s0, s1, z)] left to right."""
    n = len(steps)
    for k, (a, b, z) in enumerate(steps):
        wall(path, a, b, z0, z, (), colour, paint, foot=False)
        strip(path, a, b, z_roof, z, -thick, "Stucco", dirty(given(colour, STYLE.wall), 0.2), 0.2, out=False)
        box_s(path, a - cap * 0.6, b + cap * 0.6, z, z + cap, -thick - cap * 0.6, cap * 0.6, "Stucco", given(cap_colour, STYLE.trim), 0.14, "oiTBlr")
        for s, left, j in ((a, True, k - 1), (b, False, k + 1)):
            lo = steps[j][2] if 0 <= j < n else z_roof
            if lo < z - 1e-4:
                end_s(path, s, max(lo, z_roof), z, -thick, 0.0, "Stucco", given(colour, STYLE.wall), 0.14, left)


def ledge(path, s0, s1, z0, z1, proj, colour=None, edge=None, edge_h=0.07, round_l=True, round_r=True, lip=0.012, kind="Stucco"):
    """An eyebrow: a slab out from the wall, its free ends rounded in plan, its edges eased.
    edge: a colour for a stripe along the top of its edge."""
    c = L(given(colour, STYLE.trim))
    r = proj * 0.96
    ss = {s0, s1}
    for i, a, b in path.spans(s0, s1, flat=0.6):
        ss |= {a, b}
    for k in range(1, 9):
        t = r * (1 - math.cos(k * PI / 16))
        if round_l and s0 + t < s1:
            ss.add(s0 + t)
        if round_r and s1 - t > s0:
            ss.add(s1 - t)
    ss = sorted(ss)

    def depth(s):
        dd = proj
        for on, e in ((round_l, s - s0), (round_r, s1 - s)):
            if on and e < r:
                dd = min(dd, proj - r + math.sqrt(max(r * r - (r - e) ** 2, 0.0)))
        return max(dd, 0.02)

    def slope(s):
        h = 0.004
        a, b = max(s0, s - h), min(s1, s + h)
        return max(-6.0, min(6.0, (depth(b) - depth(a)) / max(b - a, 1e-6)))
    rows = [(z0, -lip), (z0 + lip, 0.0)]
    if edge:
        rows += [(z1 - edge_h, 0.0)]
    rows += [(z1 - lip, 0.0), (z1, -lip)]
    for a, b in zip(ss[:-1], ss[1:]):
        if b - a < 1e-5:
            continue
        m = (a + b) / 2
        i = path.seg(m)
        da, db = depth(a), depth(b)
        ns = []
        for s in (a, b):
            v = path.N(s, i, m) - path.T(s, i) * slope(s)
            ns.append(v / np.linalg.norm(v))
        for (za, ia), (zb, ib) in zip(rows[:-1], rows[1:]):
            cc = edge if edge and za >= z1 - edge_h - 1e-6 else c
            ca, cb = (dirty(cc, 0.10 * streak(s)) for s in (a, b))
            up = Z * (0.8 if ib < ia else -0.8 if ib > ia else 0)
            G.poly(kind, [path.P(a, za, da + ia, i), path.P(b, za, db + ia, i), path.P(b, zb, db + ib, i), path.P(a, zb, da + ib, i)],
                   [ca, cb, cb, ca], 0.12, normals=None if up.any() else [ns[0], ns[1], ns[1], ns[0]], want=ns[0] + ns[1] + up)
        G.poly(kind, [path.P(a, z1, 0, i), path.P(b, z1, 0, i), path.P(b, z1, db - lip, i), path.P(a, z1, da - lip, i)], [dirty(c, 0.16 + 0.15 * streak(s)) for s in (a, b, b, a)], 0.2, want=Z)
        G.poly(kind, [path.P(a, z0, 0, i), path.P(b, z0, 0, i), path.P(b, z0, db - lip, i), path.P(a, z0, da - lip, i)], c * 0.97, 0.12, want=-Z)
    for s, on, left in ((s0, round_l, True), (s1, round_r, False)):
        end_s(path, s, z0, z1, 0, depth(s), kind, c, 0.12, left)


def clip_spans(s0, s1, cuts):
    """[s0, s1] with the intervals `cuts` taken out."""
    out, cur = [], s0
    for a, b in sorted(cuts):
        if b <= s0 or a >= s1:
            continue
        if a > cur + 0.02:
            out.append((cur, a))
        cur = max(cur, b)
    if s1 > cur + 0.02:
        out.append((cur, s1))
    return out


def lines(path, s0, s1, zs, h=0.08, out=0.03, colour=None, holes=(), alpha=0.12):
    """Raised speed lines centred at heights zs, broken at the holes."""
    for z in zs:
        cuts = [(q[0] - 0.05, q[1] + 0.05) for q in holes if q[2] - h < z < q[3] + h]
        for a, b in clip_spans(s0, s1, cuts):
            band(path, a, b, [(0, z - h / 2), (out, z - h / 2 + 0.008), (out, z + h / 2 - 0.008), (0, z + h / 2)], colour)


def flutes(path, s0, s1, z0, z1, n, deep=0.04, colour=None, round_=True, kind="Stucco"):
    """Upright reeding (round_: half-round ribs) or fluting (hollows) across s0..s1."""
    w = (s1 - s0) / n
    k = 6
    for j in range(n):
        q = []
        for i in range(k + 1):
            t = i / k
            a = PI * t
            q.append((s0 + w * (j + t), deep * math.sin(a) * (1 if round_ else -1), math.cos(a) * (-1 if round_ else 1)))
        for (sa, da, ta), (sb, db, tb) in zip(q[:-1], q[1:]):
            i = path.seg((sa + sb) / 2)
            na, nb = (path.N(s, i) * math.sqrt(max(0.05, 1 - t * t)) + path.T(s, i) * t for s, t in ((sa, ta), (sb, tb)))
            cs = [weather(given(colour, STYLE.trim), sa, z0, False), weather(given(colour, STYLE.trim), sa, z1, False)]
            G.poly(kind, [path.P(sa, z0, da, i), path.P(sb, z0, db, i), path.P(sb, z1, db, i), path.P(sa, z1, da, i)], [cs[0], cs[0], cs[1], cs[1]], 0.12,
                   normals=[na, nb, nb, na], want=na + nb)
        if round_:
            for z, up in ((z0, False), (z1, True)):
                G.poly(kind, [path.P(s, z, dd) for s, dd, _ in q], given(colour, STYLE.trim), 0.12, want=Z if up else -Z)


# --- Windows -----------------------------------------------------------------------------------------------
def room(lit=None, style=None):
    """What is behind a pane, as its Glass alpha. style: blind, curtain, dark or a mix."""
    lit = RNG.random() < STYLE.lit if lit is None else lit
    style = style or RNG.choices(("dark", "curtain", "blind"), (40, 42, 18))[0]
    lo, hi = {"dark": (0.79, 0.995), "blind": (0.05, 0.41), "curtain": (0.43, 0.77)}[style]
    r = lo
    for _ in range(300):
        r = RNG.uniform(lo, hi)
        if ((r * 7.31 + 0.17) % 1.0 >= 0.45) == lit:
            break
    return r


def pane(f, u0, u1, z0, z1, d, alpha, colour=None, tip=0.010):
    """A sheet of glass, tipped a hair so that each reflects its own bit of sky."""
    a, b = RNG.uniform(-tip, tip), RNG.uniform(-tip, tip)
    f.poly("Glass", [(u0, z0, d), (u1, z0, d), (u1, z1, d), (u0, z1, d)], given(colour, STYLE.glass), alpha, normals=[(a, b, 1)] * 4)


def reveal(path, h, depth, colour=None):
    """The four faces of an opening going in `depth`."""
    s0, s1, z0, z1 = h[:4]
    c = L(given(colour, STYLE.wall)) * 0.97
    for s, left in ((s0, False), (s1, True)):       # (its left cheek looks right)
        i = path.seg(s + (1e-6 if s == s0 else -1e-6))
        t = path.T(s, i) * (1 if s == s0 else -1)
        G.poly("Stucco", [path.P(s, z0, 0, i), path.P(s, z0, -depth, i), path.P(s, z1, -depth, i), path.P(s, z1, 0, i)], c, 0.12, want=t)
    flat_s(path, s0, s1, -depth, 0, z0, "Stucco", dirty(c, 0.18), 0.2)
    flat_s(path, s0, s1, -depth, 0, z1, "Stucco", c, 0.12, down=True)


def facets(path, s0, s1, depth, curve=22.0):
    """Flat planes `depth` behind the wall from s0 to s1: one a straight side, several round a
    curve, meeting on the mitre at a square corner."""
    out = []
    for i, g in enumerate(path.segs):
        a, b = max(s0, g.s), min(s1, g.s + g.ln)
        if b - a < 1e-6 or g.arris:
            continue
        n = 1 if g.line else max(1, int(round((b - a) / g.ln * abs(g.a1 - g.a0) / curve)))
        for k in range(n):
            sa, sb = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            p, q = path.P(sa, 0, -depth, i), path.P(sb, 0, -depth, i)
            if k == 0 and i > 0 and path.segs[i - 1].arris and s0 < g.s - 1e-6:
                p = path.P(path.segs[i - 1].s + path.segs[i - 1].ln / 2, 0, -depth, i - 1)
            if k == n - 1 and i + 1 < len(path.segs) and path.segs[i + 1].arris and s1 > g.s + g.ln + 1e-6:
                q = path.P(path.segs[i + 1].s + path.segs[i + 1].ln / 2, 0, -depth, i + 1)
            out.append(Facet(p, q))
    return out


def frame_(f, u0, u1, z0, z1, d, w, t, colour, alpha=0.42):
    """A rectangular frame of bars w wide standing t proud of depth d, facing in and out."""
    f.box("Enamel", u0, u0 + w, z0, z1, d, d + t, colour, alpha, "olr")
    f.box("Enamel", u1 - w, u1, z0, z1, d, d + t, colour, alpha, "olr")
    f.box("Enamel", u0 + w, u1 - w, z0, z0 + w, d, d + t, colour, alpha, "oTB")
    f.box("Enamel", u0 + w, u1 - w, z1 - w, z1, d, d + t, colour, alpha, "oTB")


def casement(f, u0, u1, z0, z1, cols=((1.0, 1), (1.6, 2), (1.0, 1)), rows=4, alpha=None, frame=None, d=0.0, bar=0.011):
    """A steel casement in facet f with its glass at depth d: cols [(share of the width, panes)],
    `rows` panes high."""
    c = tone(frame or STYLE.frame, 0.03, 0.005)
    alpha = room() if alpha is None else alpha
    if isinstance(cols, int):
        cols = [(1.0, 1)] * cols
    frame_(f, u0, u1, z0, z1, d, 0.045, 0.055, c)
    total = sum(w for w, _ in cols)
    u, span = u0 + 0.045, u1 - u0 - 0.09
    lo, hi = z0 + 0.045, z1 - 0.045
    for k, (w, panes) in enumerate(cols):
        a, b = u, u + span * w / total
        u = b
        pane(f, a, b, lo, hi, d + 0.006, alpha)
        if k:
            f.box("Enamel", a - 0.025, a + 0.025, lo, hi, d, d + 0.048, c, 0.42, "olr")
        for p in range(1, panes):
            x = a + (b - a) * p / panes
            f.box("Enamel", x - bar, x + bar, lo, hi, d, d + 0.026, c, 0.42, "olr")
        for r in range(1, rows):
            z = lo + (hi - lo) * r / rows
            f.box("Enamel", a, b, z - bar, z + bar, d, d + 0.022, c, 0.42, "oTB")


def hung(f, u0, u1, z0, z1, units=1, grid=(1, 1), alpha=None, frame=None, d=0.0, meet=0.5, lower=None):
    """Single-hung aluminium windows side by side: a fixed light over a sash 3 cm behind it.
    grid: glazing bars (columns, rows) in the upper light; lower: in the sash (same if None)."""
    c = tone(frame or STYLE.frame, 0.03, 0.005)
    w = (u1 - u0) / units
    for k in range(units):
        a, b = u0 + w * k, u0 + w * (k + 1)
        r = room() if alpha is None else alpha
        frame_(f, a, b, z0, z1, d - 0.03, 0.05, 0.085, c)
        zm = z0 + (z1 - z0) * meet
        f.box("Enamel", a + 0.05, b - 0.05, zm - 0.03, zm + 0.03, d - 0.03, d + 0.04, c, 0.42, "oTB")
        for (q0, q1, dd), (gc, gr) in (((zm + 0.03, z1 - 0.05, d), grid), ((z0 + 0.05, zm - 0.03, d - 0.03), lower or grid)):
            pane(f, a + 0.05, b - 0.05, q0, q1, dd, r)
            for i in range(1, gc):
                x = a + 0.05 + (w - 0.10) * i / gc
                f.box("Enamel", x - 0.011, x + 0.011, q0, q1, dd, dd + 0.02, c, 0.42, "olr")
            for i in range(1, gr):
                z = q0 + (q1 - q0) * i / gr
                f.box("Enamel", a + 0.05, b - 0.05, z - 0.011, z + 0.011, dd, dd + 0.018, c, 0.42, "oTB")


def fixed(f, u0, u1, z0, z1, cols=1, rows=1, alpha=None, frame=None, d=0.0, bar=0.03, style=None, edge=0.05):
    """Plain glazing (shopfronts, modern windows, sliders): cols by rows of large panes."""
    c = frame or STYLE.frame
    frame_(f, u0, u1, z0, z1, d, edge, 0.06, c)
    w, h = (u1 - u0 - 2 * edge) / cols, (z1 - z0 - 2 * edge) / rows
    one = alpha if alpha is not None else room(style=style)
    for i in range(cols):
        a = u0 + edge + w * i
        for j in range(rows):
            pane(f, a, a + w, z0 + edge + h * j, z0 + edge + h * (j + 1), d + 0.012, one)
        if i:
            f.box("Enamel", a - bar / 2, a + bar / 2, z0 + edge, z1 - edge, d, d + 0.05, c, 0.42, "olr")
    for j in range(1, rows):
        z = z0 + edge + h * j
        f.box("Enamel", u0 + edge, u1 - edge, z - bar / 2, z + bar / 2, d, d + 0.045, c, 0.42, "oTB")


def sill(path, s0, s1, z, out=0.05, h=0.06, back=0.05, colour=None, over=0.05):
    band(path, s0 - over, s1 + over, [(0.0, z - h), (out, z - h), (out, z - 0.012), (out - 0.012, z + 0.004), (-back, z + 0.012)], colour)


def window(path, h, make=casement, depth=0.13, with_sill=True, surround=None, alpha=None, **how):
    """A window in a hole of the wall: its reveal, `make` (casement, hung, fixed) in each flat
    piece behind it (round corners too), a sill. surround: (width, out, colour) a raised border."""
    s0, s1, z0, z1 = h[:4]
    reveal(path, h, depth)
    fs = facets(path, s0, s1, depth)
    alpha = room() if alpha is None and len(fs) > 1 else alpha
    total = sum(f.L for f in fs)
    for f in fs:
        k = dict(how)
        if len(fs) > 1 and make is hung and "units" in k:
            k["units"] = max(1, round(k["units"] * f.L / total))
        make(f, 0.0, f.L, z0, z1, alpha=alpha, **k)
    if with_sill:
        sill(path, s0, s1, z0)
    if surround:
        w, out, c = surround
        for a, b, lo, hi in ((s0 - w, s0, z0, z1), (s1, s1 + w, z0, z1), (s0 - w, s1 + w, z1, z1 + w)):
            box_s(path, a, b, lo, hi, 0, out, "Stucco", c)


def ac_unit(f, uc, z, w=0.66, h=0.42, out=0.30):
    """A window air conditioner's back, with its louvres."""
    f.box("Enamel", uc - w / 2, uc + w / 2, z, z + h, -0.1, out, (206, 202, 190), 0.6)
    for k in range(9):
        zz = z + 0.05 + (h - 0.1) * k / 9
        f.box("Enamel", uc - w / 2 + 0.05, uc + w / 2 - 0.05, zz, zz + 0.014, out, out + 0.01, (120, 116, 106), 0.7, "oTB")


def circle(cx, cz, r, n=32, a0=0.0, a1=360.0):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n)]


def porthole(path, s, z, r=0.42, ring=0.06, colour=None, glass=True, bars=True, blind=None, wall_colour=None):
    """A round window at (s, z) on a straight wall. Returns the hole to leave in the wall."""
    f = Facet(path.P(s - r - 0.1, 0), path.P(s + r + 0.1, 0))
    m = r + 0.1
    hole = (s - m, s + m, z - m, z + m)
    disc = circle(m, z, r, 36)
    f.shape("Stucco", [[(0, z - m), (2 * m, z - m), (2 * m, z + m), (0, z + m)], disc], 0.0, lambda u, v: weather(given(wall_colour, STYLE.wall), s - m + u, v))
    c = given(colour, STYLE.trim)
    for a, b in zip(disc, disc[1:] + disc[:1]):
        f.poly("Stucco", [(*a, 0), (*b, 0), (*b, -0.12), (*a, -0.12)], L(c) * 0.95, 0.12, want=(m - (a[0] + b[0]) / 2, z - (a[1] + b[1]) / 2, 0))
    if ring:
        out, inn = circle(m, z, r + ring, 36), disc
        for i in range(36):
            j = (i + 1) % 36
            f.poly("Stucco", [(*inn[i], 0.035), (*inn[j], 0.035), (*out[j], 0.025), (*out[i], 0.025)], c)
            f.poly("Stucco", [(*out[i], 0), (*out[j], 0), (*out[j], 0.025), (*out[i], 0.025)], c, want=(out[i][0] - m, out[i][1] - z, 0))
            f.poly("Stucco", [(*inn[i], 0), (*inn[j], 0), (*inn[j], 0.035), (*inn[i], 0.035)], c, want=(m - inn[i][0], z - inn[i][1], 0))
    if glass:
        tip = (RNG.uniform(-0.01, 0.01), RNG.uniform(-0.01, 0.01), 1)
        f.poly("Glass", [(*q, -0.10) for q in disc], STYLE.glass, room(style="dark"), normals=[tip] * 36)
        f.tube("Enamel", [(*q, -0.09) for q in circle(m, z, r - 0.015, 36)], 0.02, STYLE.frame, 0.42, 6, True)
        if bars:
            f.box("Enamel", m - 0.014, m + 0.014, z - r, z + r, -0.10, -0.07, STYLE.frame, 0.42, "olr")
            f.box("Enamel", m - r, m + r, z - 0.014, z + 0.014, -0.10, -0.07, STYLE.frame, 0.42, "oTB")
    else:
        f.poly("Stucco", [(*q, -0.05) for q in disc], blind or c)
    return hole


def arch_top(path, s0, s1, z, rise=None, depth=0.14, colour=None, n=20):
    """Closes the corners over an arched opening whose arch springs at z: leave the hole
    (s0, s1, z0, z + rise) in the wall. Returns z + rise."""
    f = Facet(path.P(s0, 0), path.P(s1, 0))
    w = f.L
    rise = w / 2 if rise is None else rise
    arc = [(w / 2 - w / 2 * math.cos(PI * i / n), z + rise * math.sin(PI * i / n)) for i in range(n + 1)]
    c = given(colour, STYLE.wall)
    for (a, b) in zip(arc[:-1], arc[1:]):
        f.poly("Stucco", [(*a, 0), (*b, 0), (b[0], z + rise, 0), (a[0], z + rise, 0)], [weather(c, s0 + q[0], q[1], False) for q in (a, b, b, a)])
        f.poly("Stucco", [(*a, 0), (*b, 0), (*b, -depth), (*a, -depth)], L(c) * 0.97, want=(w / 2 - (a[0] + b[0]) / 2, z - (a[1] + b[1]) / 2 - 0.05, 0))
    return z + rise


# --- Doors -------------------------------------------------------------------------------------------------
def glass_doors(f, u0, u1, z0, z1, leaves=2, transom=0.0, frame=(196, 198, 198), pull=(190, 186, 176), alpha=None, d=0.0, kick=0.10):
    """Glazed doors in facet f at depth d, long pulls, a transom light over them."""
    alpha = room(True, "dark") if alpha is None else alpha
    zt = z1 - transom if transom else z1
    frame_(f, u0, u1, z0, z1, d, 0.055, 0.075, frame, 0.32)
    if transom:
        f.box("Enamel", u0 + 0.055, u1 - 0.055, zt - 0.03, zt + 0.03, d, d + 0.07, frame, 0.32, "oTB")
        pane(f, u0 + 0.055, u1 - 0.055, zt + 0.03, z1 - 0.055, d + 0.02, alpha)
        zt -= 0.03
    else:
        zt -= 0.055
    w = (u1 - u0 - 0.11) / leaves
    for k in range(leaves):
        a, b = u0 + 0.055 + w * k + 0.004, u0 + 0.055 + w * (k + 1) - 0.004
        frame_(f, a, b, z0 + 0.012, zt, d + 0.01, 0.06, 0.045, frame, 0.32)
        f.box("Enamel", a + 0.06, b - 0.06, z0 + 0.012, z0 + 0.06 + kick, d + 0.01, d + 0.05, frame, 0.32, "oT")
        pane(f, a + 0.06, b - 0.06, z0 + 0.06 + kick, zt - 0.06, d + 0.03, alpha)
        for g in (a - 0.004, b + 0.004):                                     # the stops behind the gaps
            f.box("Enamel", g - 0.012, g + 0.012, z0, zt, d - 0.002, d + 0.008, frame, 0.4, "o")
        side = b - 0.11 if (k % 2 == 0 and leaves > 1) or leaves == 1 else a + 0.11
        f.tube("Enamel", [(side, z0 + 0.80, d + 0.05), (side, z0 + 0.80, d + 0.11), (side, z0 + 1.45, d + 0.11), (side, z0 + 1.45, d + 0.05)], 0.013, pull, 0.25, 8)


def shopfront(f, u0, u1, z0, z1, bays=3, bulk=0.35, transom=0.55, frame=(150, 152, 154), door=None, alpha=None, bulk_colour=None):
    """A shop window: a low bulkhead, large panes, transom lights; door = the bay that opens."""
    w = (u1 - u0) / bays
    for k in range(bays):
        a, b = u0 + w * k, u0 + w * (k + 1)
        if door is not None and k == door:
            glass_doors(f, a, b, z0, z1, 2 if w > 1.5 else 1, transom, frame, alpha=alpha)
            continue
        f.box("Stucco", a, b, z0, z0 + bulk, 0, 0.05, given(bulk_colour, STYLE.trim), 0.2, "oT")
        fixed(f, a, b, z0 + bulk, z1 - transom, 1, 1, room(True, "dark") if alpha is None else alpha, frame)
        fixed(f, a, b, z1 - transom, z1, 1, 1, room(True, "dark") if alpha is None else alpha, frame)


def block_wall(f, u0, u1, z0, z1, size=0.195, colour=(196, 214, 212), d=0.0):
    """Glass block, laid in a grid with thin joints."""
    nu, nz = max(1, round((u1 - u0) / size)), max(1, round((z1 - z0) / size))
    a, b = (u1 - u0) / nu, (z1 - z0) / nz
    f.quad("Stucco", u0, u1, z0, z1, d - 0.012, (196, 194, 186), 0.2)
    for i in range(nu):
        for j in range(nz):
            f.quad("Block", u0 + a * i + 0.005, u0 + a * (i + 1) - 0.005, z0 + b * j + 0.005, z0 + b * (j + 1) - 0.005, d, tone(colour, 0.05), RNG.random())


# --- Signs and neon ------------------------------------------------------------------------------------------
def neon(points, colour, r=0.011, closed=False, sides=6, alpha=1.0):
    """A neon tube along a 3D line (keep it 3 cm off the wall)."""
    tube("Neon", points, r, colour, alpha, sides, closed)


def neon_s(path, s0, s1, z, colour, d=0.04, r=0.011, posts=0.9):
    """A neon line along the wall on glass standoffs."""
    pts = [path.P(a, z, d, i) for i, a, b in path.spans(s0, s1, flat=1.5)]
    i, a, b = path.spans(s0, s1, flat=1.5)[-1]
    pts.append(path.P(b, z, d, i))
    neon(pts, colour, r)
    n = int((s1 - s0) / posts)
    for k in range(n):
        s = s0 + (k + 0.5) * (s1 - s0) / n
        tube("Enamel", [path.P(s, z, 0), path.P(s, z, d)], 0.007, (225, 230, 230), 0.2, 5)


def _dense(line, step):
    out = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        n = max(1, int(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(1, n + 1)]
    return out


def _raise(place, rings, tris, d0, d1, face, side, kind, alpha, back=False):
    """A flat letter pushed out from d0 to d1: rings [outer or hole loops], tris of (u, v)."""
    front = place(0, 0, 1.0) - place(0, 0, 0.0)
    for t in tris:
        G.poly(kind, [place(*q, d1) for q in t], face, alpha, want=front)
        if back:
            G.poly(kind, [place(*q, d0) for q in t], side, alpha, want=-front)
    for ring, turn in rings:
        for a, b in zip(ring, ring[1:] + ring[:1]):
            nu, nv = (b[1] - a[1]) * turn, (a[0] - b[0]) * turn
            if math.hypot(nu, nv) < 1e-7:
                continue
            want = place(a[0] + nu, a[1] + nv, 0) - place(a[0], a[1], 0)
            G.poly(kind, [place(*a, d0), place(*b, d0), place(*b, d1), place(*a, d1)], side, alpha, want=want)


_GLYPHS = {}


def _font_shapes(text, font):
    """[(triangles, loops)] of a word set in one of the Mac's fonts, capitals 1 tall, and its width."""
    key = (text, font)
    if key in _GLYPHS:
        return _GLYPHS[key]

    def mesh(body):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body = body
        cu.font = bpy.data.fonts.load(font if os.path.isabs(font) else FONTS + font, check_existing=True)
        cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "BOTH", 5
        o = bpy.data.objects.new("t", cu)
        scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        v = [(p.co.x, p.co.y) for p in me.vertices]
        fs = [tuple(p.vertices) for p in me.polygons]
        bpy.data.objects.remove(o)
        return v, fs
    hv, _ = mesh("H")
    k = 1 / max(p[1] for p in hv)
    v, fs = mesh(text)
    v = [(round(x * k, 6), round(y * k, 6)) for x, y in v]
    x0 = min(p[0] for p in v)
    v = [(x - x0, y) for x, y in v]
    ids = {}
    v2 = [ids.setdefault(p, len(ids)) for p in v]           # points that fall together are one
    pts = list(ids)
    faces = [[v2[i] for i in f] for f in fs]
    tris = [[pts[f[0]], pts[f[i]], pts[f[i + 1]]] for f in faces for i in range(1, len(f) - 1) if len({f[0], f[i], f[i + 1]}) == 3]
    edges = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            if a != b:
                edges[(a, b)] = edges.get((a, b), 0) + 1
    rim = {a: b for a, b in edges if (b, a) not in edges}
    loops = []
    while rim:
        a, b = rim.popitem()
        lp = [a]
        while b in rim and b != a:
            lp.append(b)
            b = rim.pop(b)
        if len(lp) > 2:
            loops.append([pts[i] for i in lp])
    _GLYPHS[key] = (tris, loops, max(p[0] for p in v))
    return _GLYPHS[key]


def _more_letters(ch, sw, wide):
    """Letters that letters.py has not got, or not well."""
    h = sw / 2
    w, t = wide, 1 - h
    if ch == "G":
        return w, [(ellipse(w / 2, 0.5, w / 2 - h, 0.5 - h, 48, 330) + [(w - h, 0.46), (w * 0.55, 0.46)], False)]
    if ch == "J":
        w = wide * 0.72
        return w, [([(w - h, t), (w - h, 0.34)] + ellipse(w / 2, 0.34, w / 2 - h, 0.34 - h, 0, -165)[1:], False)]
    if ch in "PRB":                                       # (their bowls level, not drooping to the stem)
        w = wide * (0.9 if ch == "B" else 1.0)

        def bowl(x, hi, lo, r):
            return [(h, hi), (x, hi)] + ellipse(x, (hi + lo) / 2, r - x, (hi - lo) / 2, 90, -90)[1:] + [(h, lo)]
        out = [([(h, h), (h, t)], False)]
        if ch == "B":
            return w, out + [(bowl(w * 0.50, t, 0.53, w - h - 0.03), False), (bowl(w * 0.54, 0.53, h, w - h), False)]
        out.append((bowl(w * 0.50, t, 0.45, w - h), False))
        return w, out + ([([(w * 0.45, 0.45), (w - h, h)], False)] if ch == "R" else [])
    if ch == "Q":
        return w, [(ellipse(w / 2, 0.5, w / 2 - h, 0.5 - h, 0, 360)[:-1], True), ([(w * 0.58, 0.32), (w - h, h)], False)]
    if ch == "'":
        return sw * 1.2, [([(sw * 0.6, t), (sw * 0.6, 0.72)], False)]
    if ch in ".-":
        w = sw * (1.2 if ch == "." else 2.0)
        return w, [([(0.02, h if ch == "." else 0.5), (w - 0.02, h if ch == "." else 0.5)], False)]
    return None


def _lay_out(text, sw, gap, wide):
    out, x = [], 0.0
    for i, ch in enumerate(text):
        w, strokes = _more_letters(ch, sw, wide) or glyph(ch, sw, wide)
        out.append((x, strokes))
        x += w + (gap if i < len(text) - 1 else 0)
    return out, x


def _trim(loop, lo, hi):
    """A closed outline cut off level at lo and hi."""
    for lim, sg in ((lo, 1), (hi, -1)):
        out = []
        for a, b in zip(loop, loop[1:] + loop[:1]):
            ia, ib = (a[1] - lim) * sg >= 0, (b[1] - lim) * sg >= 0
            if ia:
                out.append(tuple(a))
            if ia != ib:
                t = (lim - a[1]) / (b[1] - a[1])
                out.append((a[0] + (b[0] - a[0]) * t, lim))
        loop = [q for k, q in enumerate(out) if math.dist(q, out[k - 1]) > 1e-6]
    return loop


def _reach(line, sw):
    """An open stroke whose ends stand on the foot or the head line run on past it, to be cut level."""
    line = [tuple(q) for q in line]
    for end, nxt in ((0, 1), (-1, -2)):
        (x, y), (u, v) = line[end], line[nxt]
        dx, dy = x - u, y - v
        ln = math.hypot(dx, dy)
        if ln > 1e-6 and abs(dy) / ln > 0.35 and (abs(y - sw / 2) < 0.02 and dy < 0 or abs(y - 1 + sw / 2) < 0.02 and dy > 0):
            e = (sw / 2 + (sw / 2 * abs(dx) / ln if abs(dx) / ln > 0.02 else 0)) / (abs(dy) / ln)
            line[end] = (x + dx / ln * e, y + dy / ln * e)
    return line


def sign(text, place, height, length=None, font=None, face=(240, 240, 236), side=None, depth=0.08, tube_colour=None, neon_style="centre", tube_r=0.012,
         sw=0.2, gap=0.16, wide=0.78, kind="Enamel", alpha=0.42, rim=None, slant=0.0, back=False):
    """A word in raised letters (back=True: letters that stand free, seen from behind too). place(u, v, d) -> 3D (Path.place, Facet.place, or your own for a
    vertical sign). font None: letters.py's 1930s sans, whose strokes take a neon tube down the
    middle (neon_style "centre") or round their edge ("outline"); else a font file of FONTS
    (e.g. "Futura.ttc", "Brush Script.ttf", "DIN Condensed Bold.ttf"): neon goes round the edge.
    height: of the capitals; length: squeezes or stretches it to fit. Returns its length."""
    side = side or face
    if font:
        tris, loops, w = _font_shapes(text, font)
        sx = (length / w) if length else height
        m = lambda q: (q[0] * sx + slant * q[1] * height, q[1] * height)  # noqa: E731
        rings = [([m(p) for p in lp], 1.0) for lp in loops]          # (the font's faces go round anticlockwise, holes clockwise)
        _raise(place, rings, [[m(p) for p in t] for t in tris], 0.0, depth, face, side, kind, alpha, back)
        for lp, _ in rings:
            if tube_colour:
                neon([place(*q, depth + tube_r * 1.6) for q in _dense(lp + [lp[0]], 0.05)][:-1], tube_colour, tube_r, True)
            if rim:
                tube("Enamel", [place(*q, depth + 0.003) for q in lp], 0.007, rim, 0.4, 5, True)
        return w * sx
    glyphs, w = _lay_out(text, sw, gap, wide)
    sx = (length / w) if length else height
    for off, strokes in glyphs:
        for line, closed in strokes:
            full = line if closed else _reach(line, sw)             # (every letter exactly as tall as the next)
            outer, holes = stroke_outline(full, sw, closed)
            outer = _trim([tuple(q) for q in outer], 0.0, 1.0)
            m = lambda q, o=off: ((q[0] + o) * sx + slant * q[1] * height, q[1] * height)  # noqa: E731
            rs = [[m(p) for p in r] for r in [outer] + list(holes)]
            flat = [p for r in rs for p in r]
            tris = [[flat[i] for i in t] for t in tessellate_polygon([[Vector((*p, 0)) for p in r] for r in rs])]
            rings = []
            for k, r in enumerate(rs):
                area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))
                rings.append((r, 1.0 if (area > 0) == (k == 0) else -1.0))
            _raise(place, rings, tris, 0.0, depth, face, side, kind, alpha, back)
            if rim:
                for r in rs:
                    tube("Enamel", [place(*q, depth + 0.003) for q in r], 0.008, rim, 0.45, 5, True)
            if tube_colour and neon_style == "outline":
                for lp in tube_loops(line, closed, sw):
                    lp = _trim([tuple(q) for q in lp[:-1]], sw * 0.16, 1 - sw * 0.16)
                    lp.append(lp[0])
                    neon([place(*m(q), depth + tube_r * 1.6) for q in _dense(lp, 0.07)][:-1], tube_colour, tube_r, True)
            elif tube_colour:
                run_ = _dense(list(line) + ([line[0]] if closed else []), 0.07)
                neon([place(*m(q), depth + tube_r * 1.6) for q in (run_[:-1] if closed else run_)], tube_colour, tube_r, closed)
    return w * sx


def vertical(text, at, top, cap, pitch, width=None, **how):
    """Letters one under another: at(u, z, d) -> 3D with u centred on the sign; how: sign()'s."""
    for k, ch in enumerate(text):
        if ch == " ":
            continue
        z = top - cap - k * pitch
        w = width or cap * 0.72
        if ch == "I":
            w = w * 0.3
        sign(ch, lambda u, v, d=0.0, z=z, w=w: at(u - w / 2, z + v, d), cap, w, **how)


# --- Porches and terraces ---------------------------------------------------------------------------------------
def slab(outline, z0, z1, top=(188, 182, 170), side=None, kind="Stone", alpha=0.2, nose=0.02):
    """A porch floor or a step over a plan outline [(x, y[, radius])]."""
    P = Path.plan(outline)
    band(P, 0, P.length, [(0, z0), (0, z1 - nose), (-nose * 0.4, z1 - nose * 0.3), (-nose, z1)], side or top, kind, alpha=alpha)
    deck(P.outline(-nose), z1, top, kind, alpha)
    return P


def steps(x0, x1, y, z1, n, tread=0.32, z0=0.03, colour=(190, 186, 176), sides=False):
    """Straight steps down toward the street from a floor's edge at y (each a slab in front of it)."""
    h = (z1 - z0) / n
    for k in range(1, n):
        slab(rect(x0 - (tread * k if sides else 0), y - tread * k, x1 + (tread * k if sides else 0), y + 0.02), 0.0, z1 - h * k, colour)


def tiles(x0, y0, x1, y1, z, size=0.6, colours=((196, 190, 178),), joint=0.006, keep=None, kind="Stone", alpha=0.2, checker=False, spread=0.05, bond=0.0, slope=None):
    """Paving or terrazzo laid piece by piece on a dark bed; keep(x, y): where."""
    sx, sy = size if isinstance(size, tuple) else (size, size)
    nx, ny = max(1, round((x1 - x0) / sx)), max(1, round((y1 - y0) / sy))
    sx, sy = (x1 - x0) / nx, (y1 - y0) / ny
    zf = slope or (lambda x, y: z)
    for j in range(ny):
        off = bond * sx * (j % 2)
        for i in range(-1 if off else 0, nx):
            a, b = max(x0, x0 + sx * i + off), min(x1, x0 + sx * (i + 1) + off)
            c, d = y0 + sy * j, y0 + sy * (j + 1)
            if b - a < 0.02 or (keep and not keep((a + b) / 2, (c + d) / 2)):
                continue
            col = colours[(i + j) % len(colours)] if checker else RNG.choice(colours)
            e = joint / 2
            G.poly(kind, [(x, y, zf(x, y)) for x, y in ((a + e, c + e), (b - e, c + e), (b - e, d - e), (a + e, d - e))], tone(col, spread, 0.012), alpha,
                   uvo=(RNG.random(), RNG.random()), want=Z)
            if joint > 0.004:
                G.poly(kind, [(x, y, zf(x, y) - 0.012) for x, y in ((a, c), (b, c), (b, d), (a, d))], L(col) * 0.35, 0.4, want=Z)


def walk_to_kerb(x0, x1, y_back=0.0, colour=(214, 160, 148), size=0.6, z=0.03, kerb=True, keep=None, kind="Stone"):
    """The sidewalk in front, from y_back out to the game's own kerb line (deco.kerb_y), so no
    strip of the game's ground shows. Ocean Drive's and Collins's walks are rose-tinted concrete."""
    n = max(1, round((x1 - x0) / size))
    ks = [deco.kerb_y(_M, x0 + (x1 - x0) * i / n) for i in range(n + 1)]
    last = next((k for k in ks if k is not None), y_back - 3.5)
    ks = [last := (k if k is not None else last) for k in ks]
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        m = max(1, round((y_back - (ks[i] + ks[i + 1]) / 2 - 0.15) / size))
        for j in range(m):
            q = []
            for x, k, t in ((a, ks[i], j / m), (b, ks[i + 1], j / m), (b, ks[i + 1], (j + 1) / m), (a, ks[i], (j + 1) / m)):
                q.append((x, k + 0.15 + (y_back - k - 0.15) * t))
            cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            if keep and not keep(cx, cy):
                continue
            G.poly(kind, [(*p, z - 0.012) for p in q], L(colour) * 0.4, 0.3, want=Z)
            e = 0.004
            q = [(p[0] + (e if p[0] < cx else -e), p[1] + (e if p[1] < cy else -e), z) for p in q]
            G.poly(kind, q, tone(colour, 0.05, 0.012), 0.2, uvo=(RNG.random(), RNG.random()), want=Z)
        if kerb:
            c = tone((186, 182, 172), 0.04)
            G.poly("Stone", [(a, ks[i], z), (b, ks[i + 1], z), (b, ks[i + 1] + 0.15, z), (a, ks[i] + 0.15, z)], c, 0.2, want=Z)
            G.poly("Stone", [(a, ks[i], -0.14), (b, ks[i + 1], -0.14), (b, ks[i + 1], z), (a, ks[i], z)], c * 0.9, 0.3, want=(0, -1, 0))


def walk_round(x_far, y_far, y_back=0.0, x_wall=None, right=True, r=2.6, colour=(214, 160, 148), size=0.76, kerb=(186, 182, 172), paint=(222, 176, 52),
               painted=7.0, keep=None, kind="Stone"):
    """A corner building's sidewalks, out to the game's own kerbs (deco.kerb_y, kerb_x): the front from
    x_far (the end away from the corner) to the side wall x_wall, the rounded corner of radius r, the
    side street back to y_far. right: the side street is at x = W, else at x = 0. The kerb is painted
    yellow for `painted` metres each way round the corner (paint=None: not). keep(x, y) False: no paving."""
    w = float(_M.W)
    x_wall = (w if right else 0.0) if x_wall is None else x_wall
    T = (lambda x, y: (x, y)) if right else (lambda x, y: (-x, y))          # worked out as if on the right
    xw, xf = (x_wall, x_far) if right else (-x_wall, -x_far)
    ky = lambda x: deco.kerb_y(_M, T(x, 0)[0])  # noqa: E731
    kx = lambda y: (lambda v: None if v is None else (v if right else -v))(deco.kerb_x(_M, y, right))  # noqa: E731
    ys = [v for v in (ky(xf + (xw - xf) * t) for t in (0.05, 0.5, 0.95)) if v is not None] or [y_back - 3.5]
    xs = [v for v in (kx(y_back + (y_far - y_back) * t) for t in (0.05, 0.5, 0.95)) if v is not None] or [xw + 3.0]
    fy = lambda x: v if (v := ky(x)) is not None else ys[-1]  # noqa: E731
    fx = lambda y: v if (v := kx(y)) is not None else xs[0]  # noqa: E731
    X, Y = fx(y_back), fy(xw)
    r = min(r, X - xw - 0.2, y_back - Y - 0.2) if min(X - xw, y_back - Y) > 0.5 else 0.3
    cx, cy = X - r, Y + r

    def cell(q):
        m = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
        if keep and not keep(*T(*m)):
            return
        G.poly(kind, [(*T(*p), 0.018) for p in q], L(colour) * 0.4, 0.3, want=Z)
        G.poly(kind, [(*T(p[0] + (0.004 if p[0] < m[0] else -0.004), p[1] + (0.004 if p[1] < m[1] else -0.004)), 0.03) for p in q], tone(colour, 0.05, 0.012), 0.2,
               uvo=(RNG.random(), RNG.random()), want=Z)

    def edge(p, q, near):
        """The kerb from p to q (its street edge), out of the way of cars."""
        c = tone(paint if paint and near < painted else kerb, 0.05)
        d = np.array([q[0] - p[0], q[1] - p[1]])
        d /= max(np.linalg.norm(d), 1e-9)
        o = np.array([d[1], -d[0]]) * 0.15                                  # toward the street
        a, b = (p[0] - o[0], p[1] - o[1]), (q[0] - o[0], q[1] - o[1])
        G.poly("Stone", [(*T(*v), 0.032) for v in (p, q, b, a)], c, 0.2, want=Z)
        t = np.array([*T(o[0], o[1]), 0.0])
        G.poly("Stone", [(*T(*p), -0.14), (*T(*q), -0.14), (*T(*q), 0.032), (*T(*p), 0.032)], c * 0.9, 0.3, want=t)
        G.poly("Stone", [(*T(*a), 0.0), (*T(*b), 0.0), (*T(*b), 0.032), (*T(*a), 0.032)], c * 0.8, 0.3, want=-t)

    def strip_(n, at, m_of, near):
        """n rows of cells between the wall line and the kerb; at(i/n) -> (wall point, kerb point)."""
        for i in range(n):
            (a, ka), (b, kb) = at(i / n), at((i + 1) / n)
            m = m_of(a, ka)
            f = lambda p, k, t: (p[0] + (k[0] - p[0]) * t, p[1] + (k[1] - p[1]) * t)  # noqa: E731
            ln = max(math.dist(a, ka), 0.3)
            e = 1 - 0.15 / ln
            for j in range(m):
                cell([f(a, ka, e * j / m), f(a, ka, e * (j + 1) / m), f(b, kb, e * (j + 1) / m), f(b, kb, e * j / m)])
            edge(ka, kb, near((ka[0] + kb[0]) / 2, (ka[1] + kb[1]) / 2))
    many = lambda a, k: max(1, round((math.dist(a, k) - 0.15) / size))  # noqa: E731
    near = lambda px, py: min(abs(px - cx), 1e9) if py < cy else abs(py - cy)  # noqa: E731
    n = max(1, round((cx - xf) / size))
    strip_(n, lambda t: ((xf + (cx - xf) * t, y_back), (xf + (cx - xf) * t, fy(xf + (cx - xf) * t) if xf + (cx - xf) * t < xw else Y)), many, near)
    n = max(1, round((y_far - y_back) / size))
    strip_(n, lambda t: ((xw, y_back + (y_far - y_back) * t), (fx(y_back + (y_far - y_back) * t), y_back + (y_far - y_back) * t)), many, near)
    n = max(1, round((y_back - cy) / size))                                 # between the corner's round and the side street
    strip_(n, lambda t: ((cx, cy + (y_back - cy) * t), (X, cy + (y_back - cy) * t)), many, near)
    m = 8
    at = lambda rr, t: (cx + rr * math.cos(t), cy + rr * math.sin(t))  # noqa: E731
    for i in range(m):
        t0, t1 = -PI / 2 + PI / 2 * i / m, -PI / 2 + PI / 2 * (i + 1) / m
        for ra, rb in ((0.0, r * 0.35), (r * 0.35, r * 0.68), (r * 0.68, r - 0.15)):
            q = [at(ra, t0), at(rb, t0), at(rb, t1), at(ra, t1)]
            G.poly(kind, [(*T(*p), 0.030) for p in (q if ra else q[:3])], tone(colour, 0.04), 0.2, want=Z)
        edge(at(r, t0), at(r, t1), 0.0)
    for a, b, want in (((xf, y_back), (xf, fy(xf)), T(-1, 0)), ((xw, y_far), (fx(y_far), y_far), (0, 1))):      # the paving's two ends
        G.poly(kind, [(*T(*a), -0.14), (*T(*b), -0.14), (*T(*b), 0.018), (*T(*a), 0.018)], colour, 0.3, want=(*want, 0))


def column(x, y, z0, z1, r=0.17, colour=None, base=True, cap=True, fluted=0, kind="Stucco"):
    """A round column with a simple base and cap."""
    c = given(colour, STYLE.trim)
    a, b = z0 + (0.12 if base else 0), z1 - (0.14 if cap else 0)
    if base:
        lathe(kind, (x, y), [(r * 1.28, z0), (r * 1.28, z0 + 0.06), (r * 1.16, z0 + 0.085), (r * 1.0, z0 + 0.12)], c, 0.14, 24)
    lathe(kind, (x, y), [(r, a), (r, b)], c, 0.12, 28)
    for k in range(fluted):
        t = 2 * PI * k / fluted
        tube(kind, [(x + r * math.cos(t), y + r * math.sin(t), a + 0.05), (x + r * math.cos(t), y + r * math.sin(t), b - 0.05)], r * 0.09, c, 0.12, 6)
    if cap:
        lathe(kind, (x, y), [(r, b), (r * 1.14, b + 0.03), (r * 1.14, b + 0.05), (r * 1.32, b + 0.09), (r * 1.32, z1), (0.0, z1)], c, 0.12, 24)


def railing(line, z, h=0.95, colour=None, style="pipes", post=1.4, r=0.02):
    """A metal railing along a plan line [(x, y)]: pipes (3 level bars), bars (upright), glass or
    deco (circles between rails)."""
    c = given(colour, STYLE.iron)
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        n = max(1, round(ln / post))
        P = lambda t, zz: (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z + zz)  # noqa: E731
        tube("Enamel", [P(0, h), P(1, h)], r * 1.25, c, 0.35, 8)
        for k in range(n + 1):
            tube("Enamel", [P(k / n, 0), P(k / n, h)], r, c, 0.35, 8)
        if style == "pipes":
            for q in (0.30, 0.62):
                tube("Enamel", [P(0, h * q), P(1, h * q)], r * 0.85, c, 0.35, 6)
        elif style == "bars":
            tube("Enamel", [P(0, 0.09), P(1, 0.09)], r * 0.9, c, 0.35, 6)
            m = max(2, round(ln / 0.115))
            for k in range(1, m):
                tube("Enamel", [P(k / m, 0.09), P(k / m, h)], 0.0075, c, 0.35, 5, caps=False)
        elif style == "glass":
            f = Facet((x0, y0), (x1, y1))
            for k in range(n):
                f.poly("Glass", [(ln * k / n + 0.05, z + 0.08, 0.004), (ln * (k + 1) / n - 0.05, z + 0.08, 0.004), (ln * (k + 1) / n - 0.05, z + h - 0.05, 0.004), (ln * k / n + 0.05, z + h - 0.05, 0.004)], (170, 196, 196), 0.9)
        elif style == "deco":
            for q in (0.10, 0.78):
                tube("Enamel", [P(0, h * q), P(1, h * q)], r * 0.8, c, 0.35, 6)
            rr = h * 0.31
            m = max(1, round(ln / (rr * 2.15)))
            tx, ty = (x1 - x0) / ln, (y1 - y0) / ln
            for k in range(m):
                a = P((k + 0.5) / m, h * 0.44)
                tube("Enamel", [(a[0] + tx * rr * math.cos(t), a[1] + ty * rr * math.cos(t), a[2] + rr * math.sin(t)) for t in np.linspace(0, 2 * PI, 25)[:-1]], 0.009, c, 0.35, 5, True)


def awning(f, u0, u1, z, drop=0.75, out=1.4, colour=(240, 238, 230), stripe=None, valance=0.22, scallop=0.0, frame=(200, 200, 196), width=0.24, retract=False, ends=None):
    """A sloping canvas awning on a pipe frame: its top edge at z on the wall, a hanging valance.
    retract: the kind that winds in: a case on the wall, two folding arms, open ends. ends: closed
    with canvas or not (as a rule only the fixed ones are)."""
    ends = not retract if ends is None else ends
    n = max(1, round((u1 - u0) / width))
    w = (u1 - u0) / n
    sag = 0.03
    for k in range(n):
        a, b = u0 + w * k, u0 + w * (k + 1)
        c = tone(stripe if stripe and k % 2 else colour, 0.02, 0.005)
        m = 5
        for j in range(m):
            t0, t1 = j / m, (j + 1) / m
            q = lambda t: (z - drop * t - sag * math.sin(PI * t), out * t)  # noqa: E731
            (za, da), (zb, db) = q(t0), q(t1)
            nn = (0, out, drop)
            pts = [(a, zb, db), (b, zb, db), (b, za, da), (a, za, da)]
            f.poly("Fabric", pts, c, 0.5, want=nn)
            f.poly("Fabric", [(p[0], p[1] - 0.004, p[2]) for p in pts], c, 0.5, want=(0, -out, -drop))
        zv = z - drop
        low = [(b, zv - valance), (a, zv - valance)]
        if scallop:
            low = [((a + b) / 2 + w / 2 * math.cos(t), zv - valance + scallop - scallop * math.sin(t)) for t in np.linspace(0, PI, 7)]
        for d, s in ((out + 0.002, 1), (out - 0.002, -1)):
            f.poly("Fabric", [(p[0], p[1], d) for p in [(a, zv), (b, zv)] + low], c, 0.5, want=(0, 0, s))
    for u, s in ((u0, -1), (u1, 1)) if ends else ():                        # the closed ends
        for e in (0.0, 0.003):
            f.poly("Fabric", [(u + e * -s, z, 0.0), (u + e * -s, z - drop, 0.0), (u + e * -s, z - drop - valance, out), (u + e * -s, z - drop, out)], colour, 0.5, want=(s if e == 0 else -s, 0, 0))
    if retract:
        f.box("Enamel", u0 - 0.04, u1 + 0.04, z - 0.09, z + 0.07, 0.0, 0.15, frame, 0.4, "olrTB")
        f.box("Enamel", u0, u1, z - drop - 0.05, z - drop + 0.012, out - 0.055, out - 0.004, frame, 0.4, "oilrTB")
        for u, s in ((u0 + 0.35, 1), (u1 - 0.35, -1)):
            elbow = (u + s * min(0.55, (u1 - u0) * 0.25), z - drop * 0.52 - 0.09, out * 0.50)
            f.tube("Enamel", [(u, z - 0.10, 0.10), elbow, (u + s * 0.08, z - drop - 0.03, out - 0.04)], 0.021, frame, 0.4, 7)
        return
    for u in np.linspace(u0 + 0.03, u1 - 0.03, max(2, round((u1 - u0) / 1.8) + 1)):
        f.tube("Enamel", [(u, z - 0.03, 0.01), (u, z - drop - 0.03, out - 0.02), (u, z - drop - 0.03, 0.01)], 0.013, frame, 0.4, 6)
    f.tube("Enamel", [(u0 + 0.02, z - drop - 0.02, out - 0.02), (u1 - 0.02, z - drop - 0.02, out - 0.02)], 0.014, frame, 0.4, 6)


def umbrella(x, y, z=0.03, r=1.45, h=2.45, colour=(238, 236, 228), valance=0.16, pole=(214, 210, 200), sides=8, square=False, base="round", base_colour=(96, 96, 98)):
    """A café umbrella: ribs, tight canvas in panels, a valance, a pole in a round base."""
    if square:
        sides = 4
    t0 = PI / sides
    rim = [(x + r / (math.cos(t0) if square else 1) * math.cos(t0 + 2 * PI * k / sides), y + r / (math.cos(t0) if square else 1) * math.sin(t0 + 2 * PI * k / sides)) for k in range(sides)]
    zr, zt = z + h - 0.30, z + h + 0.16
    m = 5
    for k in range(sides):
        a, b = np.array([*rim[k], zr]), np.array([*rim[(k + 1) % sides], zr])
        top = np.array([x, y, zt])
        c = tone(colour, 0.02, 0.006)
        n = np.cross(b - a, top - a)
        n /= np.linalg.norm(n)
        if n[2] < 0:
            n = -n
        for i in range(m):
            p0, p1 = i / m, (i + 1) / m
            q = []
            for p, e in ((p0, a), (p0, b), (p1, b), (p1, a)):
                q.append(e + (top - e) * p - Z * 0.05 * math.sin(PI * p))
            q = q if p1 < 1 else q[:3]
            G.poly("Fabric", q, c, 0.5, want=Z)
            G.poly("Fabric", [v - Z * 0.004 for v in q], c, 0.5, want=-Z)
        o = np.array([(a + b)[0] / 2 - x, (a + b)[1] / 2 - y, 0])
        for s in (1, -1):
            e = o / np.linalg.norm(o) * 0.002 * s
            G.poly("Fabric", [a + e, b + e, b + e - Z * valance, a + e - Z * valance], c, 0.5, want=o * s)
        tube("Enamel", [a - Z * 0.012, a + (top - a) * 0.5 - Z * 0.062, top - Z * 0.03], 0.009, pole, 0.45, 5)
        tube("Enamel", [a + (top - a) * 0.5 - Z * 0.066, (x, y, zr - 0.25)], 0.007, pole, 0.45, 5)
    lathe("Enamel", (x, y), [(0.024, z), (0.024, zt), (0.045, zt + 0.02), (0.02, zt + 0.09), (0.0, zt + 0.10)], pole, 0.4, 10)
    if base == "round":
        lathe("Enamel", (x, y), [(0.29, z), (0.29, z + 0.05), (0.10, z + 0.09), (0.045, z + 0.32), (0.0, z + 0.32)], base_colour, 0.6, 20)
    elif base == "square":                                                  # a slab with a collar, as under the big market ones
        rbox("Enamel", (x - 0.36, y - 0.36, z), (x + 0.36, y + 0.36, z + 0.07), base_colour, 0.6, 0.012)
        lathe("Enamel", (x, y), [(0.10, z + 0.07), (0.05, z + 0.12), (0.045, z + 0.40), (0.0, z + 0.40)], base_colour, 0.5, 14)


def table(x, y, z=0.03, r=0.36, top=(236, 234, 228), leg=(60, 60, 62), square=False, set_=True):
    if square:
        rbox("Enamel", (x - r, y - r, z + 0.715), (x + r, y + r, z + 0.75), top, 0.45, 0.008, True)
    else:
        lathe("Enamel", (x, y), [(0.0, z + 0.715), (r, z + 0.715), (r + 0.006, z + 0.733), (r, z + 0.75), (0.0, z + 0.75)], top, 0.4, 28)
    lathe("Enamel", (x, y), [(0.22, z), (0.22, z + 0.02), (0.05, z + 0.05), (0.03, z + 0.09), (0.03, z + 0.715)], leg, 0.4, 14)
    if set_:                                                              # glasses, a menu, a small flower
        for k in range(2):
            a = RNG.uniform(0, 6.28)
            gx, gy = x + r * 0.5 * math.cos(a), y + r * 0.5 * math.sin(a)
            lathe("Enamel", (gx, gy), [(0.028, z + 0.752), (0.004, z + 0.757), (0.004, z + 0.82), (0.034, z + 0.86), (0.03, z + 0.93), (0.028, z + 0.93), (0.030, z + 0.865), (0.0, z + 0.85)], (206, 216, 218), 0.08, 9)
        lathe("Enamel", (x + 0.03, y), [(0.03, z + 0.75), (0.036, z + 0.80), (0.02, z + 0.84)], (232, 230, 222), 0.3, 10)
        clump((x + 0.03, y, z + 0.89), 0.05, 0.05, 0.045, 16, 0.05, greens=[(214, 70, 96), (240, 200, 90), (92, 124, 60)])


def chair(x, y, yaw, z=0.03, colour=(214, 208, 196), seat=None, style="cafe"):
    """A chair looking along yaw (radians from +x): cafe (metal, woven seat), rattan (armchair)
    or stool (bar height)."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.22, y - c * 0.22), (x - s * 0.22, y + c * 0.22))       # its front plane looks along yaw
    f.a = f.a - 0  # (at(u, z, d): u across, d forward)
    seat = seat or colour
    h = 0.45 if style != "stool" else 0.74
    for u in (0.03, 0.41):
        tube("Enamel", [f.at(u, z, 0.20), f.at(u, z + h, 0.18)], 0.013, colour, 0.4, 6)
        if style == "stool":
            tube("Enamel", [f.at(u, z, -0.20), f.at(u, z + h, -0.18)], 0.013, colour, 0.4, 6)
        else:
            tube("Enamel", [f.at(u, z, -0.24), f.at(u, z + h, -0.19), f.at(u, z + h + 0.42, -0.25)], 0.013, colour, 0.4, 6)
    rb = [f.at(0.0, z + h - 0.01, 0.20), f.at(0.44, z + h - 0.01, 0.20), f.at(0.44, z + h - 0.01, -0.20), f.at(0.0, z + h - 0.01, -0.20)]
    G.poly("Enamel", [p + Z * 0.035 for p in rb], seat, 0.75, want=Z)
    G.poly("Enamel", rb, seat, 0.75, want=-Z)
    for a, b in zip(rb, rb[1:] + rb[:1]):
        G.poly("Enamel", [a, b, b + Z * 0.035, a + Z * 0.035], seat, 0.7, want=(a + b) / 2 - (rb[0] + rb[2]) / 2)
    if style == "stool":
        tube("Enamel", [f.at(0.03, z + 0.28, 0.19), f.at(0.41, z + 0.28, 0.19)], 0.011, colour, 0.4, 6)
        return
    n = 4 if style == "cafe" else 7
    for k in range(n):
        zz = z + h + 0.14 + 0.27 * k / (n - 1)
        q = -0.205 - 0.045 * k / (n - 1)
        tube("Enamel", [f.at(0.03, zz, q), f.at(0.13, zz, q - 0.03), f.at(0.31, zz, q - 0.03), f.at(0.41, zz, q)], 0.017 if style == "rattan" else 0.011, seat, 0.6, 5)
    if style == "rattan":
        for u in (0.0, 0.44):
            tube("Enamel", [f.at(u, z + h, 0.19), f.at(u, z + 0.65, 0.17), f.at(u, z + 0.67, -0.2)], 0.018, seat, 0.6, 6)


def cafe_set(x, y, z=0.03, chairs=2, yaw=None, top=(236, 234, 228), colour=(214, 208, 196), seat=None, style="cafe", r=0.36, square=False):
    """A laid table with chairs drawn up to it."""
    table(x, y, z, r, top, square=square)
    yaw = RNG.uniform(0, PI) if yaw is None else yaw
    for k in range(chairs):
        a = yaw + 2 * PI * k / chairs + RNG.uniform(-0.12, 0.12)
        q = r + 0.30 + RNG.uniform(-0.04, 0.08)
        chair(x + q * math.cos(a), y + q * math.sin(a), a + PI + RNG.uniform(-0.15, 0.15), z, colour, seat, style)


def planter(x0, y0, x1, y1, z=0.03, h=0.55, colour=(232, 230, 224), kind="Stucco", plant="hedge", plant_h=0.5):
    """A box planter with soil and hedge, grass or flowers in it."""
    t = 0.05
    rbox(kind, (x0, y0, z), (x1, y1, z + h), colour, 0.16, 0.012)
    box("Ground", (x0 + t, y0 + t, z + h + 0.001), (x1 - t, y1 - t, z + h + 0.004), (112, 88, 66), 0.95, "Z")
    if plant == "hedge":
        hedge(x0 + 0.03, y0 + 0.03, x1 - 0.03, y1 - 0.03, z + h, plant_h, 170)
    elif plant == "grass":
        grass(x0 + t, y0 + t, x1 - t, y1 - t, z + h, int((x1 - x0) * (y1 - y0) * 180), plant_h)
    elif plant == "flowers":
        hedge(x0 + 0.03, y0 + 0.03, x1 - 0.03, y1 - 0.03, z + h, plant_h, 150, blossom=(226, 60, 110))


def menu_stand(x, y, yaw=0.0, z=0.03, colour=(58, 46, 38)):
    f = Facet((x - 0.24 * math.cos(yaw), y - 0.24 * math.sin(yaw)), (x + 0.24 * math.cos(yaw), y + 0.24 * math.sin(yaw)))
    tube("Enamel", [(x, y, z), (x, y, z + 1.0)], 0.022, colour, 0.4, 8)
    lathe("Enamel", (x, y), [(0.2, z), (0.2, z + 0.02), (0.02, z + 0.05)], colour, 0.4, 16)
    f.box("Enamel", 0, 0.48, z + 1.0, z + 1.62, -0.02, 0.02, colour, 0.4, "oilrTB")
    f.quad("Enamel", 0.03, 0.45, z + 1.03, z + 1.59, 0.024, (240, 236, 224), 0.5)
    for k in range(9):
        f.quad("Enamel", 0.08, 0.40 - 0.06 * (k % 3), z + 1.10 + k * 0.05, z + 1.115 + k * 0.05, 0.026, (110, 96, 84), 0.6)


def lamp(f, u, z, kind="globe", colour=(236, 228, 206), metal=(200, 198, 190)):
    """A wall lamp by day (its night light is in the module's lights())."""
    if kind == "globe":
        f.tube("Enamel", [(u, z - 0.1, 0.0), (u, z - 0.12, 0.13), (u, z - 0.05, 0.16)], 0.012, metal, 0.35, 6)
        p = f.at(u, z, 0.16)
        lathe("Neon", (p[0], p[1]), [(0.0, z - 0.06)] + [(0.085 * math.sin(t), z + 0.03 - 0.085 * math.cos(t)) for t in np.linspace(0.3, PI, 9)], colour, 0.5, 14)
    else:                                                                    # an up-and-down cylinder
        p = f.at(u, z, 0.10)
        lathe("Enamel", (p[0], p[1]), [(0.055, z - 0.16), (0.055, z + 0.16)], metal, 0.35, 16)
        for zz, s in ((z - 0.155, -1), (z + 0.155, 1)):
            G.poly("Neon", [(p[0] + 0.05 * math.cos(t), p[1] + 0.05 * math.sin(t), zz) for t in np.linspace(0, 2 * PI, 13)[:-1]], colour, 0.5, want=Z * s)


# --- Plants -------------------------------------------------------------------------------------------------------
GREENS = [(56, 84, 34), (70, 102, 42), (88, 120, 50), (48, 72, 32), (104, 132, 58)]


# Sprig: cards of small leafy twigs (Tools/textures/deco_sprigs.py), cut out, lit from both sides, two
# triangles each; the vertex colour is the leaf's own. row, first column, columns:
SPRIGS = {"small": (0, 0, 4), "broad": (1, 0, 4), "lance": (2, 0, 4), "bloom": (3, 0, 2), "frond": (3, 2, 2)}


def sprigs(one, size, n, greens=None, kind="small", jitter=0.35):
    """n cards, size across (small: leaves size/6 long; broad: size/4.5; lance: size/6), where one()
    says: (point, outward[, shade 0..1]). kind: SPRIGS."""
    row, col, cols = SPRIGS[kind]
    for _ in range(int(n)):
        p, o, *sh = one()
        p, o = np.array(p, float), np.array(o, float)
        o /= max(np.linalg.norm(o), 1e-6)
        d = o + np.array([RNG.gauss(0, jitter) for _ in range(3)])
        d /= max(np.linalg.norm(d), 1e-6)
        t = np.cross(d, [RNG.gauss(0, 1) for _ in range(3)])
        t /= max(np.linalg.norm(t), 1e-6)
        b = np.cross(d, t)
        h = size * RNG.uniform(0.78, 1.18) / 2
        c = tone(RNG.choice(greens or GREENS), 0.14, 0.045) * (sh[0] if sh else 1.0)
        k = col + RNG.randrange(cols)
        u0, u1, v0, v1 = (k + 0.01) / 4, (k + 0.99) / 4, (3 - row + 0.01) / 4, (3 - row + 0.99) / 4
        soft = o * 0.75 + d * 0.45                                          # (the mass is lit as a mass, not card by card)
        soft /= np.linalg.norm(soft)
        G.poly("Sprig", [p - t * h - b * h, p + t * h - b * h, p + t * h + b * h, p - t * h + b * h], c, 1.0, normals=[soft] * 4, want=o,
               uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def _leafy(c):
    return c[1] >= c[0] * 0.98 and c[1] >= c[2]


def leaves(one, size, n, greens=None, jitter=0.5, round_=False, upright=0.0, kind=None):
    """What n single leaves of `size` would cover, in sprigs; colours that are not green bloom."""
    greens = list(greens or GREENS)
    for bunch, k in (([c for c in greens if _leafy(c)], kind or "small"), ([c for c in greens if not _leafy(c)], "bloom")):
        if bunch:
            sprigs(one, size * 2.3, max(3, round(n * 0.36 * len(bunch) / len(greens))), bunch, "bloom" if round_ else k, min(jitter, 0.45))


def _dir():
    v = np.array([RNG.gauss(0, 1) for _ in range(3)])
    return v / np.linalg.norm(v)


def _heart(greens):
    return tuple(int(v * 0.42) for v in (greens or GREENS)[0])


def hedge(x0, y0, x1, y1, z0, h, per=130, size=0.10, greens=None, blossom=None, kind="small"):
    """A clipped hedge or a bed of low leaves, h high."""
    e = min(0.07, (x1 - x0) * 0.2, (y1 - y0) * 0.2)
    box("Leaf", (x0 + e, y0 + e, z0), (x1 - e, y1 - e, z0 + h - e), _heart(greens), 0.1, "xXyYZ")
    a, b = x1 - x0, y1 - y0
    area = [a * b, a * h, a * h, b * h, b * h]
    ph = [RNG.uniform(0, 6.28) for _ in range(2)]

    def one():
        k = RNG.choices(range(5), area)[0]
        u, v, deep = RNG.random(), RNG.random(), RNG.random() ** 2 * 0.06
        lump = 0.035 * math.sin(u * a * 3.1 + v * 2 + ph[0]) * math.cos(v * b * 2.7 + ph[1])
        dark = 1 - 6 * deep
        if k == 0:
            return (x0 + a * u, y0 + b * v, z0 + h + lump - deep), (0, 0, 1), dark
        dark *= 0.62 + 0.38 * v                                             # (a hedge's foot is in its own shade)
        if k < 3:
            return (x0 + a * u, y0 + deep - lump if k == 1 else y1 - deep + lump, z0 + h * v), (0, -1 if k == 1 else 1, 0.35), dark
        return (x0 + deep - lump if k == 3 else x1 - deep + lump, y0 + b * u, z0 + h * v), (-1 if k == 3 else 1, 0, 0.35), dark
    leaves(lambda: (lambda p, o, d: (np.array(p) - np.array(o) * 0.045, o, d * 0.5))(*one()), size * 1.1, int(sum(area) * per * 0.7), greens, 0.12, kind=kind)      # (a flat dark layer over the heart)
    leaves(one, size, int(sum(area) * per * 1.1), greens, 0.4, kind=kind)
    if blossom:
        leaves(one, size * 0.7, int(sum(area) * per * 0.22), [blossom, tuple(int(min(255, v * 1.1)) for v in blossom)], 0.4, True)


def clump(c, rx, ry, rz, count, size=0.14, greens=None, kind=None):
    """A loose ball of leaves."""
    c = np.array(c, float)

    def one():
        v = _dir()
        q = RNG.uniform(0.45, 1.0) ** 0.5
        return c + v * q * np.array([rx, ry, rz]), v, (0.45 + 0.55 * (q - 0.67) / 0.33) * (0.85 + 0.15 * v[2])
    leaves(one, size, count, greens, 0.5, kind=kind)


def bush(c, r, greens=None, size=0.20, kind="small", cover=2.6, low=-0.6, heart=0.84):
    """A dense mound: a dark heart in a skin of sprigs. r: (rx, ry, rz); nothing below `low` radii."""
    c, r = np.array(c, float), np.array(r if hasattr(r, "__len__") else (r, r, r), float)
    if heart:
        n = 9
        for i in range(n):
            for j in range(6):
                q = []
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    w = PI * (0.0 + b / 6)
                    v = np.array([math.sin(w) * math.cos(2 * PI * a / n), math.sin(w) * math.sin(2 * PI * a / n), max(-math.cos(w), low)])
                    q.append(c + v * r * heart)
                G.poly("Leaf", q if 0 < j < 5 else (q[1:] if j == 0 else q[:3]), _heart(greens), 0.1, want=sum(q) / 4 - c)
    ph = [RNG.uniform(0, 6.28) for _ in range(3)]

    def one():
        v = _dir()
        while v[2] < low:
            v = _dir()
        deep = RNG.random() ** 2 * 0.18
        lump = 1 + 0.09 * (math.sin(v[0] * 5 + ph[0]) + math.sin(v[1] * 5 + ph[1]) + math.sin(v[2] * 4 + ph[2])) / 1.6
        return c + v * r * lump * (1.02 - deep), v, (1 - 2.2 * deep) * (0.72 + 0.28 * max(v[2], -0.5))
    m = float((((r[0] * r[1]) ** 1.6 + (r[0] * r[2]) ** 1.6 + (r[1] * r[2]) ** 1.6) / 3) ** (1 / 1.6) * 4 * PI) * (1 - low) / 2
    sprigs(one, size, m * cover / (size * size * 0.44), greens, kind, 0.35)


def tree(x, y, h=7.0, spread=3.4, z=0.0, stems=1, trunk=0.20, fork=0.34, greens=None, kind="small", size=0.36, bark=(128, 116, 100),
         depth=0.62, lobes=None, cover=1.7, lean=(0.0, 0.0), clear=None, rough=0.0):
    """A street tree with a full crown. h: its top; spread: the crown's radius; fork: where the
    trunk parts (share of h); depth: the crown's height over its width; stems: a strangler fig has
    6 to 8. clear(x, y, z) True leaves a card out (a wall, a sign). rough: how far the crown sinks
    between its boughs, off a smooth dome (0 a clipped ball, 0.3 a street tree, 0.4 an old one). Black olive and live oak: small;
    seagrape, fig, gumbo limbo: broad; silver buttonwood: lance and greens like (172, 180, 160)."""
    greens = greens or [(70, 100, 44), (88, 118, 52), (104, 134, 58), (58, 86, 38)]
    top = np.array([x + lean[0], y + lean[1], z + h])
    rz = spread * depth
    mid = top - Z * rz
    n = lobes or int(13 + spread * 3.6)
    lr = spread * 0.36
    balls = []
    swell = [(_dir() * np.array([1, 1, 0.6]), RNG.choice([1.0, 1.0, -1.25]) * RNG.uniform(0.6, 1.0)) for _ in range(9 if rough else 0)]

    def reach(o):                                                           # boughs: where the crown stands out, where it falls back
        return 1.0 if not rough else 1 + rough * max(-1.4, min(0.45, sum(s * math.exp(-5.0 * (1 - float(np.dot(o, d / np.linalg.norm(d))))) for d, s in swell)))
    for k in range(n):                                                      # round the crown, more above than below
        u = 1 - 1.45 * (k + 0.5) / n
        a = 2.39996 * k + RNG.uniform(-0.25, 0.25)
        w = math.sqrt(max(0.0, 1 - u * u))
        o = np.array([w * math.cos(a), w * math.sin(a), u])
        q = lr * RNG.uniform(0.70, 1.32) * ((1 - 0.5 * rough + rough * RNG.uniform(-0.6, 0.6)) if rough else 1.0)
        balls.append((mid + o * np.array([spread - lr * 0.9, spread - lr * 0.9, max(rz - lr * 0.62, 0.2)]) * RNG.uniform(0.74, 1.10) * reach(o) + _dir() * lr * 0.22, q))
    foot = np.array([x, y, z])
    forks = []
    for k in range(stems):
        a = 2 * PI * k / stems + RNG.uniform(-0.3, 0.3)
        o = np.array([math.cos(a), math.sin(a), 0.0]) if stems > 1 else np.zeros(3)
        b, e = foot + o * trunk * 1.5, foot + (mid - foot) * fork * 1.5 + o * spread * 0.26 * (stems > 1)
        e[2] = z + h * fork
        m = (b + e) / 2 + np.array([RNG.uniform(-0.12, 0.12), RNG.uniform(-0.12, 0.12), 0]) - o * 0.12
        r = trunk * (1.0 if stems == 1 else 0.62)
        tube("Enamel", [b - Z * 0.12, b + Z * 0.05, b + (m - b) * 0.25, m, e], [r * 1.7, r * 1.42, r * 1.08, r * 0.92, r * 0.60], bark, 0.9, 10)
        for j in range(3 if stems == 1 else 2):                             # roots
            q = a + 2.1 * j + RNG.uniform(-0.4, 0.4)
            v = np.array([math.cos(q), math.sin(q), 0.0])
            tube("Enamel", [b + Z * r * 1.6, b + v * r * 1.9 + Z * r * 0.5, b + v * r * 3.4 - Z * 0.04], [r * 0.55, r * 0.42, r * 0.16], bark, 0.9, 6)
        forks.append((e, r * 0.82, m))
    for c, q in balls:
        e, r, m = min(forks, key=lambda f: np.linalg.norm(f[0][:2] - c[:2]))
        k = (e + c) / 2 + np.array([RNG.uniform(-0.25, 0.25), RNG.uniform(-0.25, 0.25), -0.10 * np.linalg.norm(c - e)])
        r1 = max(0.028, r * (0.62 if stems > 1 else 0.48))
        in_ = e + (m - e) * min(0.5, 0.6 / max(np.linalg.norm(m - e), 0.1))      # (it leaves from inside the stem, along it)
        tube("Enamel", [in_, e, k, c, c + (c - k) * 0.35], [r1 * 1.15, r1, r1 * 0.66, r1 * 0.42, r1 * 0.18], bark, 0.9, 7, caps=False)
        for _ in range(3):
            v = _dir() * q * 0.8
            tube("Enamel", [k + (c - k) * 0.6, c + v * 0.4 - Z * 0.05, c + v], [r1 * 0.4, r1 * 0.25, r1 * 0.1], bark, 0.9, 4, caps=False)
    for i, (c, q) in enumerate(balls):
        others = [b for j, b in enumerate(balls) if j != i]
        for _ in range(int(4 * PI * q * q * 0.80 * cover / (size * size * 0.44))):
            v = _dir()
            deep = RNG.random() ** 2 * 0.42
            p = c + v * q * np.array([1, 1, 0.80]) * (1.05 - deep)
            if any(np.linalg.norm((p - b[0]) / np.array([1, 1, 0.80])) < b[1] * 0.80 for b in others) or (clear and clear(*p)):
                continue
            out = (p - mid) / np.array([spread, spread, rz])
            up = (p[2] - (mid[2] - rz)) / (2 * rz)
            shade = min(1.0, (1 - 1.1 * deep) * (0.50 + 0.36 * up + 0.22 * max(v[2], 0)))
            sprigs(lambda: (p, v * 0.6 + out + Z * 0.25, shade), size, 1, greens, kind, 0.40)  # noqa: B023


def ball(x, y, z, r, n=None, greens=None):
    """A clipped ball."""
    bush((x, y, z), r, greens, min(0.16, 0.07 + r * 0.22), "small", 2.4, low=-1.0, heart=0.90)


def pot(x, y, z=0.03, r=0.24, h=0.55, colour=(232, 232, 228), plant="ball"):
    """A round pot with a ball, topiary, grass or a small tree."""
    lathe("Enamel", (x, y), [(r * 0.7, z), (r * 0.76, z + 0.02), (r, z + h - 0.05), (r * 1.07, z + h - 0.04), (r * 1.07, z + h), (r * 0.94, z + h), (r * 0.92, z + h - 0.06), (0.0, z + h - 0.05)], colour, 0.55, 22)
    if plant == "ball":
        ball(x, y, z + h + r * 0.85, r * 1.05)
    elif plant == "topiary":
        tube("Enamel", [(x, y, z + h - 0.05), (x, y, z + h + 1.4)], 0.02, (92, 74, 54), 0.9, 6)
        for dz, q in ((0.30, 0.25), (0.80, 0.20), (1.24, 0.15)):
            ball(x, y, z + h + dz, q)
    elif plant == "grass":
        grass(x - r * 0.6, y - r * 0.6, x + r * 0.6, y + r * 0.6, z + h - 0.05, 60, 0.6)
    else:
        tube("Enamel", [(x, y, z + h - 0.06), (x + 0.03, y, z + h + 0.6), (x, y + 0.02, z + h + 1.1)], 0.028, (110, 90, 66), 0.85, 7)
        clump((x, y, z + h + 1.45), 0.45, 0.45, 0.5, 420, 0.15)


def grass(x0, y0, x1, y1, z, count, height=0.6, greens=((84, 112, 52), (108, 134, 62), (70, 98, 46), (128, 146, 78))):
    """Arching blades from tufts (liriope, fakahatchee)."""
    for _ in range(count):
        base = np.array([RNG.uniform(x0, x1), RNG.uniform(y0, y1), z])
        a = RNG.uniform(0, 2 * PI)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        h = height * RNG.uniform(0.6, 1.15)
        reach = h * RNG.uniform(0.25, 0.75)
        side = np.cross(out, Z) * 0.011
        c = RNG.choice(greens)
        pts = [base + out * reach * t + Z * h * (1.9 * t - 1.05 * t * t) for t in (0.0, 0.33, 0.66, 1.0)]
        for k in range(3):
            w0, w1 = 1.0 - k / 3.2, 1.0 - (k + 1) / 3.2
            q = [pts[k] - side * w0, pts[k] + side * w0, pts[k + 1] + side * w1, pts[k + 1] - side * w1]
            n = np.cross(side, pts[k + 1] - pts[k])
            n /= np.linalg.norm(n)
            n = -n if n[2] < 0 else n
            G.poly("Leaf", q, c, 0.1, want=n)
            G.poly("Leaf", [p - n * 0.001 for p in q], c, 0.1, want=-n)


def broadleaf(x, y, z, h=1.6, n=9, colour=(62, 104, 44), tip=None):
    """Bird of paradise, philodendron, banana: big arching leaves on stalks."""
    for k in range(n):
        a = 2.4 * k + RNG.uniform(-0.3, 0.3)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        hh = h * RNG.uniform(0.65, 1.1)
        lean = RNG.uniform(0.15, 0.5) * hh
        base, neck = np.array([x, y, z]), np.array([x, y, z]) + out * lean * 0.5 + Z * hh * 0.55
        tube("Enamel", [base, neck], [0.016, 0.009], (88, 116, 56), 0.7, 5, caps=False)
        side = np.array([-out[1], out[0], 0.0])
        ln = hh * 0.55
        rib = [neck + out * lean * 1.1 * t + Z * ln * (1.35 * t - 0.75 * t * t) for t in np.linspace(0, 1, 7)]
        c = tone(tip if tip and k % 4 == 0 else colour, 0.15, 0.04)
        for i in range(6):
            w0, w1 = (ln * 0.27 * math.sin(PI * min(1, (j / 6) * 0.92 + 0.04)) ** 0.8 for j in (i, i + 1))
            for sg in (1, -1):
                q = [rib[i], rib[i] + side * sg * w0 + Z * w0 * 0.25, rib[i + 1] + side * sg * w1 + Z * w1 * 0.25, rib[i + 1]]
                nn = np.cross(q[1] - q[0], q[3] - q[0]) if w0 > 0.005 else np.cross(q[2] - q[0], q[3] - q[0])
                nn = nn / max(np.linalg.norm(nn), 1e-9)
                nn = -nn if nn[2] < 0 else nn
                G.poly("Leaf", q, c, 0.1, want=nn)
                G.poly("Leaf", [p - nn * 0.0015 for p in q], c * 0.8, 0.1, want=-nn)


def coconut(x, y, h, lean=(-0.45, 0.1), fr=2.9, n=22):
    """A single coconut palm, h to its crown: ringed grey trunk, loose arching fronds whose narrow leaflets
    hang, the oldest ones straw-coloured against the trunk (about 1,000 triangles a frond; the game's own
    palm, deco.palm, is a pair of trunks and costs nothing here)."""
    b, top = np.array([x, y, -0.05]), np.array([x + lean[0], y + lean[1], h])
    at = lambda t: b + (top - b) * t + np.array([lean[0], lean[1], 0]) * (-0.55 * t * (1 - t))  # noqa: E731
    m = round(h / 0.125)                                                             # a leaf scar every 12 cm: a dark line, a pale swell
    big = 0.9 + 0.025 * h
    rad = lambda t: (0.17 * math.exp(-t * h / 0.45) + 0.125 - 0.035 * t) * big  # noqa: E731
    base = np.array([RNG.uniform(0.95, 1.05) for _ in range(m)])
    sides = 9
    ds = [np.array([math.cos(2 * PI * q / sides), math.sin(2 * PI * q / sides), 0.0]) for q in range(sides + 1)]
    for k in range(m):
        g = base[k]
        for t0, t1, f0, f1, c in ((k / m, (k + 0.74) / m, 1.03, 0.985, (146 * g, 135 * g, 120 * g)), ((k + 0.74) / m, (k + 1) / m, 0.985, 1.03, (112 * g, 101 * g, 88 * g))):
            p0, p1, r0, r1, c = at(t0), at(t1), rad(t0) * f0, rad(t1) * f1, tone(c, 0.05)
            for u, v in zip(ds[:-1], ds[1:]):
                G.poly("Enamel", [p0 + u * r0, p0 + v * r0, p1 + v * r1, p1 + u * r1], c, 0.9, normals=[u, v, v, u], want=u + v)
    G.poly("Enamel", [at(1.0) + u * rad(1.0) * 1.03 for u in ds[:-1]], (112, 101, 88), 0.9, want=Z)
    clump(tuple(top + Z * 0.02), 0.20, 0.20, 0.26, 90, 0.16, greens=[(150, 118, 76), (124, 96, 62), (168, 138, 92)])        # the fibre under the crown
    unit = lambda v: v / max(np.linalg.norm(v), 1e-9)  # noqa: E731
    straw, dry = L((186, 164, 104)), max(2, round(n * 0.14))
    for k in range(n):
        a = 2.39996 * k + RNG.uniform(-0.22, 0.22)
        old = k / (n - 1)
        dead = k >= n - dry
        el = math.radians(84 - 112 * old ** 0.9 + RNG.uniform(-5, 5)) - (math.radians(18) if dead else 0)
        ln = fr * RNG.uniform(0.86, 1.08) * (0.74 if k < 3 else 0.84 if dead else 1.0)
        turn = RNG.uniform(-0.028, 0.028)                                            # no frond lies in one plane
        rib, e, az = [top + Z * 0.05], el, a
        for i in range(14):
            o = np.array([math.cos(az), math.sin(az), 0.0])
            rib.append(rib[-1] + (o * math.cos(e) + Z * math.sin(e)) * ln / 14)
            e = max(e - math.radians(2.6 + 6.4 * (i / 14)) * (0.75 + 0.55 * max(0.0, math.cos(el))), math.radians(-86))
            az += turn
        c0 = [(112, 136, 48), (134, 152, 60), (98, 124, 46), (156, 164, 78)][k % 4] if not dead else [(176, 150, 92), (152, 126, 80)][k % 2]
        tube("Enamel", rib, [0.028 * (1 - 0.85 * i / 14) for i in range(15)], (164, 164, 92) if not dead else (170, 146, 96), 0.6, 4)
        cnt = 44
        for i in range(cnt):
            u = 0.13 + 0.87 * (i + 0.5) / cnt
            j = min(13, int(u * 14))
            p = rib[j] + (rib[j + 1] - rib[j]) * (u * 14 - j)
            fwd = unit(rib[j + 1] - rib[j])
            side = unit(np.cross(fwd, Z)) if abs(fwd[2]) < 0.97 else np.array([-math.sin(az), math.cos(az), 0.0])
            up = np.cross(side, fwd)
            up = up if up[2] > 0 else -up
            for sg in (1, -1):
                if dead and RNG.random() < 0.18:
                    continue                                                        # gaps where leaflets have dropped
                ll = fr * 0.30 * math.sin(PI * min(1.0, 0.17 + 0.79 * u)) ** 0.62 * RNG.uniform(0.86, 1.12)
                d = unit(side * sg * 0.78 + fwd * (0.42 + 0.45 * u) + up * RNG.uniform(0.10, 0.34))
                sag = RNG.uniform(0.34, 0.62) * (0.8 + 0.6 * old) * (1.5 if dead else 1.0)
                w = unit(fwd - d * (fwd @ d)) * 0.0185 * (0.8 if dead else 1.0)
                pts, dd = [p], d
                for f in (0.34, 0.36, 0.30):
                    pts.append(pts[-1] + dd * ll * f)
                    dd = unit(dd - Z * sag)
                c = tone(c0, 0.10, 0.03)
                tip = c * 0.72 + straw * 0.28 if not dead else c * 0.9
                for (q0, q1), (w0, w1), (e0, e1) in zip(zip(pts[:-1], pts[1:]), ((0.55, 1.0), (1.0, 0.72), (0.72, 0.0)), ((c, c), (c, c), (c, tip))):
                    nn = unit(np.cross(q1 - q0, w))
                    nn = nn if nn[2] > 0 else -nn
                    qd = [q0 - w * w0, q0 + w * w0, q1 + w * w1, q1 - w * w1] if w1 else [q0 - w * w0, q0 + w * w0, q1]
                    cs = [e0, e0, e1, e1] if w1 else [e0, e0, e1]
                    G.poly("Leaf", qd, cs, 0.1, want=nn)
                    G.poly("Leaf", [v - nn * 0.0012 for v in qd], [v * 0.85 for v in cs], 0.1, want=-nn)


# --- Roofs ---------------------------------------------------------------------------------------------------------
def roof(path, z, inset=0.22, colour=None):
    deck(path.outline(-inset), z, colour)


def rooftop(x, y, z, w=1.6, d=1.0, h=1.1):
    """A packaged air conditioner on its kerb, with louvres and a fan."""
    box("Stucco", (x - 0.05, y - 0.05, z), (x + w + 0.05, y + d + 0.05, z + 0.12), (150, 148, 142), 0.4, "xXyYZ")
    rbox("Enamel", (x, y, z + 0.12), (x + w, y + d, z + 0.12 + h), (206, 206, 198), 0.55, 0.015)
    for f, ln in ((Facet((x, y), (x + w, y)), w), (Facet((x + w, y), (x + w, y + d)), d)):
        for k in range(10):
            zz = z + 0.25 + (h - 0.3) * k / 10
            f.box("Enamel", 0.08, ln - 0.08, zz, zz + 0.03, 0, 0.012, (150, 150, 144), 0.6, "oTB")
    lathe("Enamel", (x + w / 2, y + d / 2), [(min(w, d) * 0.36, z + 0.12 + h), (min(w, d) * 0.36, z + 0.2 + h), (min(w, d) * 0.31, z + 0.2 + h), (min(w, d) * 0.31, z + 0.13 + h), (0, z + 0.14 + h)], (90, 90, 88), 0.6, 20)


def bulkhead(x0, y0, x1, y1, z, h, colour=None):
    """A stair or lift house on the roof."""
    P = Path.plan(rect(x0, y0, x1, y1))
    wall(P, 0, P.length, z, z + h, foot=False, colour=colour, step=(0.8, 0.8))
    coping(P, 0, P.length, z + h + 0.08, 0.15)
    deck(P.outline(-0.1), z + h, None)


def tiled_slope(p0, p1, q1, q0, colour=(186, 104, 72)):
    """A slope of barrel tile: p0 to p1 along the eave (left to right from outside), q0, q1 above."""
    p0, p1, q1, q0 = (np.array(p, float) for p in (p0, p1, q1, q0))
    e = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.cross(p1 - p0, q0 - p0)
    n /= np.linalg.norm(n)
    n = -n if n[2] < 0 else n
    up = np.cross(n, e)
    uv = [(float((p - p0) @ e), float((p - p0) @ up)) for p in (p0, p1, q1, q0)]
    G.poly("Terracotta", [p0, p1, q1, q0], colour, 0.2, want=n, uv=uv)
    # the open ends of the tiles along the eave
    ln = float(np.linalg.norm(p1 - p0))
    k = int(ln / 0.2)
    for i in range(k):
        c = p0 + e * ln * (i + 0.5) / k
        tube("Stucco", [c - up * 0.02 + n * 0.015, c + up * 0.10 + n * 0.02], 0.062, tone(colour, 0.12, 0.03), 0.4, 8)


# --- Handing it over -------------------------------------------------------------------------------------------------
def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(deco.geometry(_M.__name__), **{kind + s: v.astype(np.float32) for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    total = sum(len(v[0]) // 3 for v in data.values())
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", total)
    if total > 400000:
        print("GEOMETRY WARNING: over 400,000 triangles; thin out leaves, wall steps or curves")
    for k, (P, N, C, U) in data.items():
        if not (np.isfinite(P).all() and np.isfinite(N).all()):
            print("GEOMETRY ERROR: not finite in", k)


# --- Pictures ------------------------------------------------------------------------------------------------------------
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

    def rgb(self, *v):
        n = self.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*v, 1)
        return n.outputs[0]

    def uv(self, su, sv):
        coord = self.new("ShaderNodeUVMap", uv_map="uv")
        scale = self.new("ShaderNodeVectorMath", operation="MULTIPLY")
        self.link(coord.outputs["UV"], scale.inputs[0])
        scale.inputs[1].default_value = (1 / su, 1 / sv, 1)
        return scale.outputs[0]

    def image(self, name, su, sv, data=False):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(GROUND_TEX, "T_%s_%s.png" % (name, "N" if data else "C")), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        self.link(self.uv(su, sv), n.inputs["Vector"])
        return n

    def bump(self, name, su, sv, strength=1.0):
        n = self.image(name, su, sv, True)
        split, join = self.new("ShaderNodeSeparateColor"), self.new("ShaderNodeCombineColor")
        self.link(n.outputs["Color"], split.inputs[0])
        self.link(split.outputs[0], join.inputs[0])
        self.link(self.math("SUBTRACT", 1.0, split.outputs[1]), join.inputs[1])
        self.link(split.outputs[2], join.inputs[2])
        out = self.new("ShaderNodeNormalMap", uv_map="uv")
        out.inputs["Strength"].default_value = strength
        self.link(join.outputs[0], out.inputs["Color"])
        self.link(out.outputs[0], self.bsdf.inputs["Normal"])

    def grey(self, name, su, sv):
        """A scan as a tone about its own mean, which is what the game's Stucco and Stone take."""
        im = self.image(name, su, sv)
        bw = self.new("ShaderNodeRGBToBW")
        self.link(im.outputs["Color"], bw.inputs[0])
        px = np.empty(len(im.image.pixels), np.float32)
        im.image.pixels.foreach_get(px)
        v = px.reshape(-1, 4)[::7, :3]
        v = np.where(v < 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
        return self.math("DIVIDE", bw.outputs[0], max(float((v @ np.array([0.2126, 0.7152, 0.0722])).mean()), 0.01))


def preview_material(kind, night):
    """The game's landmark materials, near enough: the same scans at the same scale."""
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    if kind in ("Stone", "Stucco"):
        name, per, k = ("Keystone", 1.23, 0.5) if kind == "Stone" else ("Stucco", 2.0, 0.32)
        base = g.times(colour, g.math("ADD", 1 - k, g.math("MULTIPLY", g.grey(name, per, per), k)))
        g.bump(name, per, per)
        b.inputs["Roughness"].default_value = 0.86
    elif kind in ("Brick", "Terracotta", "Marble", "Coral", "Tile", "Quarry"):
        name, su, sv, rough = {"Brick": ("Brick", 1.26, 1.242, 0.85), "Terracotta": ("RoofTile", 1.2, 1.25, 0.8), "Marble": ("PinkMarble", 2, 2, 0.3),
                               "Coral": ("Coral", 1.2, 1.2, 0.8), "Tile": ("RoofTile", 1.2, 1.25, 0.25), "Quarry": ("Quarry", 4.2672, 4.2672, 0.7)}[kind]
        base = g.times(colour, g.math("ADD", 0.45, g.math("MULTIPLY", g.grey(name, su, sv), 0.55))) if kind in ("Terracotta", "Tile") else g.times(colour, g.image(name, su, sv).outputs["Color"])
        g.bump(name, su, sv)
        b.inputs["Roughness"].default_value = rough
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.75
        b.inputs["Roughness"].default_value = 0.34
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.55
        b.inputs["Specular IOR Level"].default_value = 0.3
    elif kind == "Sprig":
        im = g.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(os.path.join(HERE, "models", "deco_tex", "sprigs.png"), check_existing=True)
        im.image.alpha_mode = "CHANNEL_PACKED"
        g.link(g.uv(1.0, 1.0), im.inputs["Vector"])
        base = g.times(g.times(colour, im.outputs["Color"]), g.rgb(2.3, 2.3, 2.3))
        b.inputs["Roughness"].default_value = 0.5
        b.inputs["Specular IOR Level"].default_value = 0.3
        thru, mx, cut, gone = g.new("ShaderNodeBsdfTranslucent"), g.new("ShaderNodeMixShader"), g.new("ShaderNodeMixShader"), g.new("ShaderNodeBsdfTransparent")
        g.link(g.times(base, g.rgb(1.15, 1.25, 0.6)), thru.inputs[0])
        mx.inputs[0].default_value = 0.28
        g.link(b.outputs[0], mx.inputs[1])
        g.link(thru.outputs[0], mx.inputs[2])
        g.link(g.math("GREATER_THAN", im.outputs["Alpha"], 0.4), cut.inputs[0])
        g.link(gone.outputs[0], cut.inputs[1])
        g.link(mx.outputs[0], cut.inputs[2])
        g.link(cut.outputs[0], g.nt.nodes["Material Output"].inputs[0])
    elif kind == "Neon":
        g.link(colour, b.inputs["Emission Color"])
        strip_ = g.math("ADD", 0.35, g.math("MULTIPLY", 0.65, g.math("GREATER_THAN", alpha, 0.75)))
        g.link(g.math("MULTIPLY", strip_, getattr(_M, "NEON_BRIGHTNESS", 9.0) if night else 0.0), b.inputs["Emission Strength"])
        base = g.mix(0.65, colour, g.rgb(0.85, 0.88, 0.9))
        b.inputs["Roughness"].default_value = 0.15
    elif kind in ("Block", "BlockDim"):
        b.inputs["Roughness"].default_value = 0.12
        base = g.times(colour, g.math("ADD", 0.45, g.math("MULTIPLY", alpha, 0.3)))
        if night:
            g.link(g.times(colour, g.rgb(1.0, 0.72, 0.42)), b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = 0.5
    elif kind == "Ground":
        tint = lambda n, per: g.times(colour, g.math("ADD", 0.45, g.math("MULTIPLY", g.grey(n, per, per), 0.55)))  # noqa: E731
        base = g.mix(g.math("GREATER_THAN", alpha, 0.15), g.image("Lawn", 2.0, 2.0).outputs["Color"], tint("Pavers", 2.0))
        base = g.mix(g.math("GREATER_THAN", alpha, 0.35), base, g.times(tint("Concrete", 3.0), 0.3))        # (as dark as the game makes it)
        base = g.mix(g.math("GREATER_THAN", alpha, 0.90), base, tint("Wild", 1.6))
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Fabric":
        b.inputs["Roughness"].default_value = 0.9
        thru, mx = g.new("ShaderNodeBsdfTranslucent"), g.new("ShaderNodeMixShader")
        g.link(colour, thru.inputs[0])
        mx.inputs[0].default_value = 0.3
        g.link(b.outputs[0], mx.inputs[1])
        g.link(thru.outputs[0], mx.inputs[2])
        g.link(mx.outputs[0], g.nt.nodes["Material Output"].inputs[0])
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Specular IOR Level"].default_value = 0.9
        uv = g.new("ShaderNodeUVMap", uv_map="uv")
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(uv.outputs[0], sep.inputs[0])
        slat = g.math("ADD", 0.72, g.math("MULTIPLY", 0.28, g.math("SINE", g.math("MULTIPLY", sep.outputs[1], 2 * PI / 0.045))))
        fold = g.math("ADD", 0.85, g.math("MULTIPLY", 0.15, g.math("SINE", g.math("MULTIPLY", sep.outputs[0], 38.0))))
        behind = g.mix(g.math("GREATER_THAN", alpha, 0.42), g.times(g.rgb(0.42, 0.30, 0.19), slat), g.times(g.rgb(0.78, 0.74, 0.64), fold))
        behind = g.mix(g.math("GREATER_THAN", alpha, 0.78), behind, g.rgb(0.05, 0.05, 0.055))
        base = g.mix(0.55, g.times(colour, 0.12), behind)
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            hue = g.mix(g.math("GREATER_THAN", alpha, 0.78), behind, g.rgb(0.9, 0.9, 0.95))
            opening = g.math("ADD", 0.45, g.math("MULTIPLY", 0.55, g.math("GREATER_THAN", alpha, 0.78)))
            g.link(g.times(hue, g.rgb(1.0, 0.72, 0.42)), b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", g.math("MULTIPLY", on, opening), 1.1), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    if AUDIT and kind not in ("Leaf", "Fabric", "Sprig"):               # what the game leaves out: faces seen from behind
        geo, mx, em = g.new("ShaderNodeNewGeometry"), g.new("ShaderNodeMixShader"), g.new("ShaderNodeEmission")
        em.inputs[0].default_value, em.inputs[1].default_value = (1, 0, 0.8, 1), 6.0
        out = g.nt.nodes["Material Output"]
        old = out.inputs[0].links[0].from_socket if out.inputs[0].links else b.outputs[0]
        seen = g.new("ShaderNodeLightPath")                    # (seen by the camera only, or it lights the rest pink)
        g.link(g.math("MULTIPLY", geo.outputs["Backfacing"], seen.outputs["Is Camera Ray"]), mx.inputs[0])
        g.link(old, mx.inputs[1])
        g.link(em.outputs[0], mx.inputs[2])
        g.link(mx.outputs[0], out.inputs[0])
    return g.m


AUDIT = False


def _plain(name, c, rough=0.9):
    g = Nodes(name)
    g.bsdf.inputs["Base Color"].default_value = (*c, 1)
    g.bsdf.inputs["Roughness"].default_value = rough
    return g.m


def _object(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def _windowed(night):
    """A neighbour's wall: rows of windows in plain stucco, by the map's own outlines."""
    g = Nodes("neighbour")
    info = g.new("ShaderNodeObjectInfo")
    ramp = g.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    tones = [(0.72, 0.70, 0.64), (0.66, 0.68, 0.68), (0.74, 0.62, 0.52), (0.62, 0.70, 0.66), (0.76, 0.72, 0.56), (0.70, 0.60, 0.60)]
    while len(cr.elements) < len(tones):
        cr.elements.new(0.5)
    for k, t in enumerate(tones):
        cr.elements[k].position = k / len(tones)
        cr.elements[k].color = (*t, 1)
    g.link(info.outputs["Random"], ramp.inputs[0])
    uv = g.new("ShaderNodeUVMap", uv_map="uv")
    sep = g.new("ShaderNodeSeparateXYZ")
    g.link(uv.outputs[0], sep.inputs[0])
    a = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", g.math("FRACT", g.math("DIVIDE", sep.outputs[0], 3.2)), 0.5)), 0.22)
    d = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", g.math("FRACT", g.math("DIVIDE", sep.outputs[1], 3.1)), 0.55)), 0.23)
    win = g.math("MULTIPLY", a, d)
    g.link(g.mix(win, ramp.outputs[0], g.rgb(0.05, 0.07, 0.09)), g.bsdf.inputs["Base Color"])
    if night:
        noise = g.new("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        cell = g.new("ShaderNodeCombineXYZ")
        g.link(g.math("FLOOR", g.math("DIVIDE", sep.outputs[0], 3.2)), cell.inputs[0])
        g.link(g.math("FLOOR", g.math("DIVIDE", sep.outputs[1], 3.1)), cell.inputs[1])
        g.link(info.outputs["Random"], cell.inputs[2])
        g.link(cell.outputs[0], noise.inputs[0])
        g.bsdf.inputs["Emission Color"].default_value = (1.0, 0.70, 0.40, 1)
        g.link(g.math("MULTIPLY", win, g.math("MULTIPLY", g.math("GREATER_THAN", noise.outputs[0], 0.72), 0.5)), g.bsdf.inputs["Emission Strength"])
    return g.m


def surroundings(night, clear=()):
    """The map's neighbours as plain blocks, the game's roads and sidewalks."""
    mat = _windowed(night)
    for i, p, h in deco.neighbours(_M, 150):
        if i in clear:
            continue
        area = sum(p[k - 1][0] * p[k][1] - p[k][0] * p[k - 1][1] for k in range(len(p)))
        p = p if area > 0 else p[::-1]
        n = len(p)
        o = _object("nb%d" % i, [(*q, -0.1) for q in p] + [(*q, h) for q in p], [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n, 2 * n))], mat)
        layer = o.data.uv_layers.new(name="uv")
        for f in o.data.polygons:
            for l in f.loop_indices:
                v = o.data.vertices[o.data.loops[l].vertex_index].co
                q = o.data.vertices[f.vertices[0]].co
                flat = abs(f.normal.z) > 0.5
                layer.data[l].uv = (0.0, 0.0) if flat else (math.hypot(v.x - q.x, v.y - q.y), max(v.z, 0) - 0.4)
    _object("land", [(-600, -600, -0.17), (700, -600, -0.17), (700, 700, -0.17), (-600, 700, -0.17)], [(0, 1, 2, 3)], _plain("land", (0.36, 0.34, 0.29)))
    asphalt, walk = _plain("asphalt", (0.115, 0.113, 0.11)), _plain("walk", (0.50, 0.44, 0.40))
    paint = _plain("paint", (0.62, 0.47, 0.08))
    for r in deco.roads(_M, 170):
        P = [np.array(q) for q in r["pts"]]
        for k, (a, b) in enumerate(zip(P[:-1], P[1:])):
            ln = np.linalg.norm(b - a)
            if ln < 0.05:
                continue
            t = (b - a) / ln
            nn = np.array([-t[1], t[0]])
            a, b = a - t * 0.3, b + t * 0.3
            hw = r["half"]
            q = lambda e, z: [(*(a + nn * e[0]), z), (*(b + nn * e[0]), z), (*(b + nn * e[1]), z), (*(a + nn * e[1]), z)]  # noqa: E731
            _object("road", q((-hw, hw), -0.10 + 0.001 * k % 0.01), [(0, 1, 2, 3)], asphalt)
            for lo, hi in ((hw, hw + max(sum(r["left"]), 2.0)), (-hw - max(sum(r["right"]), 2.0), -hw)):
                _object("walk", q((lo, hi), -0.115), [(0, 1, 2, 3)], walk)
            if hw > 3.2:
                for e in (-0.14, 0.06):
                    _object("line", q((e, e + 0.09), -0.088), [(0, 1, 2, 3)], paint)


_PROPS = {}


def import_prop(path, height):
    """A glb or gltf as [(mesh, matrix)], its foot at the origin, `height` tall (0: as it is)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    s = height / (hi.z - lo.z) if height else 1.0
    mat = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) if height else Vector((0, 0, 0)))
    out = [(o.data, mat @ o.matrix_world) for o in new if o.type == "MESH"]
    for o in new:
        bpy.data.objects.remove(o)
    return out


def import_palm(name):
    """The game's coconut or date palm from its source, an old text FBX Blender does not read."""
    import re
    folder = os.path.join(PROJECT, "Saved", "Import", "plants", name)
    path = next(os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.endswith(".fbx"))
    with open(path, errors="replace") as f:
        text = f.read()
    pictures = {m: t for t, m in re.findall(r'Connect: "OO", "Texture::([^"]+)", "Model::([^"]+)"', text)}
    out = []
    for body in re.split(r"\n\tModel: |\n Model: ", text.split("Connections:")[0])[1:]:
        model = re.match(r'"Model::([^"]+)"', body)
        if not model or "Vertices:" not in body or model.group(1) not in pictures:
            continue

        def numbers(key, kind):
            m = re.search(r"\b" + key + r":([-\d.,e+\s]+)", body)
            return np.array([kind(q) for q in re.sub(r"\s", "", m.group(1)).strip(",").split(",")])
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
        if os.path.exists(pic):
            im = nt.nodes.new("ShaderNodeTexImage")
            im.image = bpy.data.images.load(pic, check_existing=True)
            nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
            nt.links.new(im.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.7
        me.materials.append(m)
        out.append((me, Matrix()))
    return out


def set_out_props():
    """The game's props where the module's props() puts them, from their source models."""
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        table = {q["name"]: q for q in json.load(f)["kinds"]}
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    for p in _M.props():
        key = p["kind"] if "kind" in p else p["mesh"].split("SM_")[-1]
        if key not in _PROPS:
            try:
                if "mesh" in p:
                    _PROPS[key] = import_palm(key)
                else:
                    path = os.path.join(pieces, key.split("_")[0], key + ".glb")
                    _PROPS[key] = import_prop(path, table[key]["size"][2]) if os.path.exists(path) else []
            except Exception as e:                              # a picture without it, not no picture
                print("PROP", key, "not shown:", e)
                _PROPS[key] = []
            if not _PROPS[key]:
                print("NO MODEL", key)
        mat = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in _PROPS[key]:
            o = bpy.data.objects.new(key, me)
            scene.collection.objects.link(o)
            o.matrix_world = mat @ m


PREVIEW_WATTS = 0.66            # a game lumen, about: it shows washes about three times a plain preview


def picture_scene(data, night, props=True, clear=()):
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
        me.color_attributes.new("col", "FLOAT_COLOR", "POINT").data.foreach_set("color", C.astype(np.float32).ravel())
        me.uv_layers.new(name="uv").data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * n)
        me.normals_split_custom_set_from_vertices(N.astype(np.float32))
        me.materials.append(preview_material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    if props:
        set_out_props()
    surroundings(night, clear)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if not night:
        az, el = getattr(_M, "SUN", (118.0, 42.0))               # compass and height of the picture's sun
        a, b = deco.frame(_M).compass(az)
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        sky.sun_elevation = math.radians(el)
        sky.sun_rotation = math.atan2(a, b)
        sky.sun_disc = False
        haze = nt.nodes.new("ShaderNodeMix")
        haze.data_type = "RGBA"
        haze.inputs[0].default_value = 0.50
        haze.inputs[7].default_value = (0.80, 0.80, 0.79, 1)
        nt.links.new(sky.outputs[0], haze.inputs[6])
        path = nt.nodes.new("ShaderNodeLightPath")
        see = nt.nodes.new("ShaderNodeMix")                     # but the camera sees it blue
        see.data_type = "RGBA"
        nt.links.new(path.outputs["Is Camera Ray"], see.inputs[0])
        nt.links.new(haze.outputs[2], see.inputs[6])
        nt.links.new(sky.outputs[0], see.inputs[7])
        nt.links.new(see.outputs[2], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.40
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.0, (1.0, 0.93, 0.83), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        k = math.cos(math.radians(el))
        o.rotation_euler = (-Vector((a * k, b * k, math.sin(math.radians(el))))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for x in np.arange(-60, _M.W + 61, 24.0):               # the street's own lamps, dim
            y = deco.kerb_y(_M, float(x))
            d = bpy.data.lights.new("street", "SPOT")
            d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = 420, lin((255, 214, 170)), 2.5, 0.8, 0.3
            o = bpy.data.objects.new("street", d)
            scene.collection.objects.link(o)
            o.location = (x, (y if y is not None else -6.0) - 1.0, 8.5)
        for q in _M.lights():
            if q["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = q["width"], q["height"]
                d.energy, d.color = q["lumens"] * PREVIEW_WATTS, lin(q["colour"])
                o = bpy.data.objects.new("a", d)
                o.rotation_euler = Vector(q["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = q["lumens"] * PREVIEW_WATTS * 0.55, lin(q["colour"])
                d.shadow_soft_size = 0.12
                o = bpy.data.objects.new("p", d)
            scene.collection.objects.link(o)
            o.location = q["at"]


def camera(eye, at=None, fov=45, size=(1500, 1000), yaw=None, pitch=0.0, roll=0.0, shift=0.0, **_):
    """fov: vertical, degrees. yaw (radians from straight in toward +x) and pitch, or a point `at`."""
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.shift_y = shift
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    look = Vector(at) - Vector(eye) if yaw is None else Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    q = look.to_track_quat("-Z", "Y")
    if roll:
        from mathutils import Quaternion
        q = Quaternion(look.normalized(), roll) @ q
    o.rotation_euler = q.to_euler()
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
    scene.cycles.use_adaptive_sampling = True
    scene.render.use_persistent_data = True
    scene.cycles.transparent_max_bounces = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.55 if name.startswith("night") else -1.05
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def standard_views(W, H, D=20.0):
    """day (three-quarter), front, street (along the sidewalk), left, back and aerial, for a
    building W wide and H high; write your own for what matters."""
    m = max(W, H)
    c = W / 2
    return {
        "day": dict(eye=(W + 0.55 * m + 4, -0.95 * m - 9, 2.6), at=(c + W * 0.05, 1.0, H * 0.46), fov=48),
        "front": dict(eye=(c, -1.7 * m - 10, H * 0.42), at=(c, 0, H * 0.48), fov=2 * math.degrees(math.atan(0.60 * max(H * 1.12, W * 0.78) / (1.7 * m + 10)))),
        "street": dict(eye=(-9.0, -4.6, 1.7), at=(W * 0.62, 0.6, H * 0.36), fov=62),
        "close": dict(eye=(W * 0.78, -8.5, 1.65), at=(W * 0.42, 1.5, 2.9), fov=58),
        "left": dict(eye=(-0.75 * m - 6, -0.8 * m - 6, 3.0), at=(W * 0.4, 3, H * 0.45), fov=48),
        "aerial": dict(eye=(W + m, -1.5 * m - 8, H + m), at=(c, D * 0.3, H * 0.4), fov=36),
        "back": dict(eye=(-m * 0.8, D + m * 1.1 + 8, H + m * 0.5), at=(c, D * 0.6, H * 0.4), fov=42),
    }


def run(model, views, bare=(), clear=()):
    """The script's command line. views: name -> camera()'s arguments (night_<view> renders it at
    night; night = night_day). bare: views without the game's props; clear: OSM ways of
    neighbours to leave out (in the way of a camera)."""
    global AUDIT
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    AUDIT = "--audit" in args
    path = deco.geometry(_M.__name__)
    if "--reuse" in args:
        d = np.load(path)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = G.arrays()
        export(data)
    wanted = [a for a in args if not a.startswith("--")]
    os.makedirs(SHOTS, exist_ok=True)
    draft = "--draft" in args
    scene.render.resolution_percentage = 55 if draft else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        for with_props in (True, False):
            some = [n for n in names if ((n.replace("night_", "") in bare) != with_props)]
            if not some:
                continue
            picture_scene(data, night, with_props, clear)
            for name in some:
                view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
                camera(**views[view])
                render(name + ("_audit" if AUDIT else ""), 20 if draft else 96)
    if "--save" in args:
        picture_scene(data, False, True, clear)
        camera(**views["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, _M.__name__ + ".blend"), compress=True)
        print("SAVED", os.path.join(SHOTS, _M.__name__ + ".blend"))
