"""Models the Southeast Financial Center (sefc.py has its dimensions and sources)
in Blender and writes what the game takes: triangles by landmark material with
their colours.

  blender -b --factory-startup -P Tools/landmarks/sefc_blender.py [-- --render day night street ...]

Writes models/sefc_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/sefc/ (and sefc.blend there, to look round it).

The tower is built bay by bay on its 15 ft grid: for every storey of every cell
the walls that face out (a neighbour absent at that storey) get a window bay,
so the crown's diagonal staircase, the north-east corner's six steps and the
south-east notch all fall out of the plan function in sefc.py.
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
import sefc as SF  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "sefc")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1984)

M, FL = SF.M, SF.FL
Z = np.array([0.0, 0.0, 1.0])


# --- Triangle store -----------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, vscale=1.0):
        """A quad (4 points, any order round) facing `want`."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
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
            uv = [(float(q @ t), q[2] * vscale) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for tri in ((0, 1, 2), (0, 2, 3)):
            for k in tri:
                e[0].append(p[k])
                e[1].append(n)
                e[2].append(rgb + [alpha])
                e[3].append(uv[k])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.035):
    """A colour a little off, per panel."""
    f = 1.0 + RNG.uniform(-amount, amount)
    g = 1.0 + RNG.uniform(-amount * 0.5, amount * 0.5)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f * g)), min(255, int(c[2] * f * g * g)))


# --- A wall: local coords u along it (to the viewer's right), d in from its face, z up --------
class Wall:
    def __init__(self, origin, n):
        self.o = np.array([origin[0], origin[1], 0.0])
        self.n = np.array([n[0], n[1], 0.0])
        self.t = np.array([-n[1], n[0], 0.0])

    def p(self, u, d, z):
        return self.o + self.t * u - self.n * d + Z * z

    def face(self, kind, which, u0, u1, d0, d1, z0, z1, colour, alpha, shade=1.0, vscale=1.0):
        """One face of the box: F front (d0, out), B back (d1), L (u0), R (u1), D bottom, U top."""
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
        G.quad(kind, pts, want, colour, alpha, shade, vscale)

    def box(self, kind, u0, u1, d0, d1, z0, z1, colour, alpha, faces="F", shade=1.0, inner=0.62, vscale=1.0):
        """faces: letters of the faces to make; all but F (the front) are shaded as reveals."""
        for w in faces:
            self.face(kind, w, u0, u1, d0, d1, z0, z1, colour, alpha, shade if w == "F" else shade * inner, vscale)


# --- Lit and dark rooms behind the glass (waldorf.py's M_LandmarkGlass rule) --------------------
def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            return r
    return r


def stain(z):
    """Grime: more near the pavement, a little everywhere."""
    return 0.07 + 0.30 * max(0.0, 1.0 - z / 22.0)


# --- The tower -------------------------------------------------------------------------------
SIDES = {"E": (-1, 0, (0.0, -1.0)), "W": (1, 0, (0.0, 1.0)), "S": (0, -1, (-1.0, 0.0)), "N": (0, 1, (1.0, 0.0))}


def cell_top(a, b):
    return SF.top_floor(a, b)


def exists(a, b, f):
    return SF.present(a, b) and f <= cell_top(a, b)


def wall_origin(side, a, b):
    if side == "E":
        return ((b - 1) * M, a * M)
    if side == "W":
        return (b * M, (a + 1) * M)
    if side == "S":
        return ((b - 1) * M, (a + 1) * M)
    return (b * M, a * M)


def along(side):
    """Cell offsets of the neighbours to the left and right (u = 0 and u = M) along a wall."""
    return {"E": ((0, -1), (0, 1)), "W": ((0, 1), (0, -1)), "S": ((1, 0), (-1, 0)), "N": ((-1, 0), (1, 0))}[side]


def continues(side, a, b, f, k):
    """Whether the wall goes on past its u = 0 (k = 0) or u = M end (k = 1) as a straight wall."""
    da, db = along(side)[k]
    na, nb = a + da, b + db
    if not exists(na, nb, f):
        return False
    sa, sb, _ = SIDES[side]
    return not exists(na + sa, nb + sb, f)


def window_bay(W, f, z0, z1, a, b, end_l, end_r, spine=False):
    hp = SF.PIER / 2
    d = SF.REVEAL
    col = jitter(SF.GRANITE)
    wear = 0.55 + 0.9 * RNG.random()             # how dirty this bay is: rain runs, bird lime, the odd stained panel
    s = min(1.0, stain(z0) * wear + (0.10 if RNG.random() < 0.04 else 0.0))
    if spine:
        W.box("Stone", 0.0, M, 0.0, 0.1, z0, z1, jitter(SF.GRANITE, 0.02), s, faces="F" + ("L" if end_l else "") + ("R" if end_r else ""))
        return
    # piers
    W.box("Stone", 0.0, hp, 0.0, d, z0, z1, col, s, faces="FR" + ("L" if end_l else ""))
    W.box("Stone", M - hp, M, 0.0, d, z0, z1, col, s, faces="FL" + ("R" if end_r else ""))
    # spandrel and head
    sp = SF.SPANDREL
    W.box("Stone", hp, M - hp, 0.0, d, z0, z0 + sp, jitter(SF.GRANITE), min(1.0, s + 0.1), faces="FU")
    W.box("Stone", hp, M - hp, 0.0, d, z1 - SF.HEAD, z1, jitter(SF.GRANITE), s, faces="FD", inner=0.5)
    # panel joints: a vertical one down the middle of the spandrel, a horizontal one across each pier
    jc = (92, 90, 86)
    jw = 0.012
    ju = M / 2
    G.quad("Stone", [W.p(ju - jw, -0.003, z0), W.p(ju + jw, -0.003, z0), W.p(ju + jw, -0.003, z0 + sp), W.p(ju - jw, -0.003, z0 + sp)], W.n, jc, 0.12)
    zj = (z0 + z1) / 2
    for u0, u1 in ((0.0, hp), (M - hp, M)):
        G.quad("Stone", [W.p(u0, -0.003, zj - jw), W.p(u1, -0.003, zj - jw), W.p(u1, -0.003, zj + jw), W.p(u0, -0.003, zj + jw)], W.n, jc, 0.12)
    # glass (which room is behind it)
    r = room(RNG.random() < 0.30)
    zg0, zg1 = z0 + sp, z1 - SF.HEAD
    pts = [W.p(hp, d, zg0), W.p(M - hp, d, zg0), W.p(M - hp, d, zg1), W.p(hp, d, zg1)]
    G.quad("Curtain", pts, W.n, SF.GLASS, r, 1.0, 3.2 / FL)
    # the 2 x 2 bronze mullions
    mid = M / 2
    W.box("Bronze", mid - 0.03, mid + 0.03, d - 0.14, d, zg0, zg1, SF.MULLION, 1.0, faces="FLR")
    zm = (zg0 + zg1) / 2
    W.box("Bronze", hp, M - hp, d - 0.14, d, zm - 0.03, zm + 0.03, SF.MULLION, 1.0, faces="FUD")


def lobby_bay(W, a, b, end_l, end_r):
    d = 0.45
    z1 = 2 * SF.LOBBY
    pw = 0.60
    col = jitter(SF.GRANITE_DARK, 0.03)
    # piers, plinth and the band over the glass: polished dark granite
    W.box("Stone", 0.0, pw, 0.0, d, 0.0, z1, col, 0.3, faces="FR" + ("L" if end_l else ""))
    W.box("Stone", M - pw, M, 0.0, d, 0.0, z1, col, 0.3, faces="FL" + ("R" if end_r else ""))
    W.box("Stone", pw, M - pw, 0.0, d, 0.0, 0.9, col, 0.3, faces="FU")
    W.box("Stone", pw, M - pw, 0.0, d, z1 - 0.9, z1, col, 0.3, faces="FD", inner=0.5)
    # glass in three panes, a transom at the floor and one above
    za, zb = 0.9, z1 - 0.9
    for k in range(3):
        u0 = pw + (M - 2 * pw) * k / 3
        u1 = pw + (M - 2 * pw) * (k + 1) / 3
        for (y0, y1) in ((za, SF.LOBBY - 0.15), (SF.LOBBY + 0.15, 9.2), (9.2, zb)):
            r = room(RNG.random() < 0.55)
            pts = [W.p(u0, d, y0), W.p(u1, d, y0), W.p(u1, d, y1), W.p(u0, d, y1)]
            G.quad("Curtain", pts, W.n, SF.GLASS, r, 1.0, 3.2 / FL)
    for k in (1, 2):
        u = pw + (M - 2 * pw) * k / 3
        W.box("Bronze", u - 0.04, u + 0.04, d - 0.16, d, za, zb, SF.MULLION, 1.0, faces="FLR")
    for zt in (SF.LOBBY, 9.2):
        W.box("Bronze", pw, M - pw, d - 0.16, d, zt - 0.15, zt + 0.15, SF.MULLION, 1.0, faces="FUD")


def parapet(W, z, end_l, end_r):
    col = jitter(SF.GRANITE, 0.02)
    W.box("Stone", 0.0, M, 0.0, 0.34, z, z + SF.PARAPET, col, 0.25, faces="FBU" + ("L" if end_l else "") + ("R" if end_r else ""))


def tower():
    walls = 0
    for b in range(SF.ROWS):
        for a in range(SF.COLS):
            if not SF.present(a, b):
                continue
            T = cell_top(a, b)
            for side, (sa, sb, n) in SIDES.items():
                W = Wall(wall_origin(side, a, b), n)
                for f in range(1, T + 1):
                    if exists(a + sa, b + sb, f):
                        continue
                    if f == 2:
                        continue                   # the lobby is one two-storey bay (storey 1)
                    end_l = not continues(side, a, b, f, 0)
                    end_r = not continues(side, a, b, f, 1)
                    if f == 1:
                        lobby_bay(W, a, b, end_l, end_r)
                    else:
                        spine = side == "W" and a == SF.COLS - 1 and b in SF.SPINE
                        window_bay(W, f, SF.base(f), SF.base(f + 1), a, b, end_l, end_r, spine)
                    walls += 1
                    if f == T:
                        parapet(W, SF.base(f + 1), end_l, end_r)
            # the roof deck of the cell
            zt = SF.base(T + 1)
            x0, x1, y0, y1 = (b - 1) * M, b * M, a * M, (a + 1) * M
            G.quad("Stucco", [(x0, y0, zt), (x1, y0, zt), (x1, y1, zt), (x0, y1, zt)], Z, SF.ROOF_C, 0.18)
    print("TOWER wall-bays", walls)


def roof_gear():
    """The mechanical screen, the masts."""
    z0, z1 = SF.ROOF_DECK, SF.SCREEN_TOP
    x0, x1, y0, y1 = 13.5, 40.7, 22.0, 34.8
    col = (150, 150, 146)
    t = 0.22
    for lo, hi in (((x0, y0, z0), (x1, y0 + t, z1)), ((x0, y1 - t, z0), (x1, y1, z1)),
                   ((x0, y0, z0), (x0 + t, y1, z1)), ((x1 - t, y0, z0), (x1, y1, z1))):
        box("Stucco", lo, hi, col, 0.2, "xXyYZ")
    for x in np.linspace(x0, x1, 6)[1:-1]:      # the steel inside
        box("Bronze", (x - 0.1, y0, z0 + 0.6), (x + 0.1, y1, z0 + 0.9), (96, 96, 98), 1.0, "xXyYzZ")
    box("Bronze", (27.0 - 0.14, 28.0 - 0.14, z0), (27.0 + 0.14, 28.0 + 0.14, SF.MAST_TOP), (150, 40, 40), 1.0, "xXyY")
    # red aviation obstruction lights: the mast top and the screen's corners
    for x, y, z in ((27.0, 28.0, SF.MAST_TOP + 0.25), (x0, y0, z1 + 0.3), (x1, y0, z1 + 0.3), (x0, y1, z1 + 0.3), (x1, y1, z1 + 0.3)):
        box("Neon", (x - 0.22, y - 0.22, z - 0.2), (x + 0.22, y + 0.22, z + 0.2), (255, 30, 20), 1.0, "xXyYZ")
    for x, y, h in ((18.0, 26.0, 2.5), (36.0, 31.0, 2.0), (22.0, 31.0, 1.6)):
        box("Bronze", (x - 0.06, y - 0.06, z0), (x + 0.06, y + 0.06, z0 + h + 1.0), (180, 180, 182), 1.0, "xXyY")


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


# --- The garage -----------------------------------------------------------------------------
def garage():
    x0, y0, x1, y1 = SF.GARAGE
    H = SF.GARAGE_H
    col = SF.GARAGE_C
    # the four faces, each as a Wall run left to right as seen from outside
    runs = [
        ("E", Wall((x0, y0), (0.0, -1.0)), x1 - x0),      # towards the plaza (east)
        ("W", Wall((x1, y1), (0.0, 1.0)), x1 - x0),
        ("S", Wall((x0, y1), (-1.0, 0.0)), y1 - y0),
        ("N", Wall((x1, y0), (1.0, 0.0)), y1 - y0),
    ]
    for name, W, L in runs:
        garage_face(W, L, H, col)
    # roof and its parapet
    G.quad("Stucco", [(x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H)], Z, SF.ROOF_C, 0.2)
    for W, L in ((runs[0][1], runs[0][2]), (runs[1][1], runs[1][2]), (runs[2][1], runs[2][2]), (runs[3][1], runs[3][2])):
        W.box("Stone", 0.0, L, 0.0, 0.4, H, H + 1.2, col, 0.25, faces="FBULR")


def garage_face(W, L, H, col):
    n = max(2, round(L / SF.GARAGE_PITCH))
    pitch = L / n
    ww = 1.05                                   # a window's width and height
    rows = 16
    hall = 9.0
    z_first = hall
    # banking hall: glazed bays between piers
    pier = 0.7
    for k in range(n):
        u0, u1 = k * pitch, (k + 1) * pitch
        W.box("Stone", u0, u0 + pier / 2, 0.0, 0.5, 0.0, hall, jitter(col, 0.02), 0.3, faces="FR")
        W.box("Stone", u1 - pier / 2, u1, 0.0, 0.5, 0.0, hall, jitter(col, 0.02), 0.3, faces="FL")
        r = room(RNG.random() < 0.40)
        pts = [W.p(u0 + pier / 2, 0.5, 0.6), W.p(u1 - pier / 2, 0.5, 0.6), W.p(u1 - pier / 2, 0.5, hall - 0.5), W.p(u0 + pier / 2, 0.5, hall - 0.5)]
        G.quad("Curtain", pts, W.n, SF.GLASS, r, 1.0, 3.2 / FL)
        W.box("Stone", u0 + pier / 2, u1 - pier / 2, 0.0, 0.5, 0.0, 0.6, SF.GRANITE_DARK, 0.3, faces="FU")
        W.box("Stone", u0 + pier / 2, u1 - pier / 2, 0.0, 0.5, hall - 0.5, hall, SF.GRANITE_DARK, 0.3, faces="FD")
    # the floors above: granite panels pierced by small cross-barred windows
    zs = [z_first + SF.GARAGE_ROW * (r_ + 0.5) for r_ in range(rows)]
    cols = [((k + 0.5) * pitch - ww / 2, (k + 0.5) * pitch + ww / 2) for k in range(n)]
    edges = [0.0] + [v for c in cols for v in c] + [L]
    for k in range(n + 1):                       # the full-height strips between the window columns
        u0, u1 = edges[2 * k], edges[2 * k + 1]
        W.box("Stone", u0, u1, 0.0, 0.35, z_first, H, jitter(col, 0.025), 0.25,
              faces="F" + ("L" if k == 0 else "") + ("R" if k == n else ""))
    for k, (a0, a1) in enumerate(cols):
        uc = (a0 + a1) / 2
        zprev = z_first
        for zc in zs:
            zb, zt = zc - ww / 2, zc + ww / 2
            W.box("Stone", a0, a1, 0.0, 0.35, zprev, zb, jitter(col, 0.025), 0.25, faces="F")
            r = room(RNG.random() < 0.15)
            W.box("Stone", a0, a1, 0.0, 0.35, zb, zt, col, 0.25, faces="LRDU", inner=0.55)
            pts = [W.p(a0, 0.35, zb), W.p(a1, 0.35, zb), W.p(a1, 0.35, zt), W.p(a0, 0.35, zt)]
            G.quad("Curtain", pts, W.n, SF.GLASS, r, 1.0, 3.2 / FL)
            W.box("Stone", uc - 0.04, uc + 0.04, 0.1, 0.35, zb, zt, jitter(SF.GRANITE, 0.02), 0.25, faces="FLR")
            W.box("Stone", a0, a1, 0.1, 0.35, zc - 0.04, zc + 0.04, jitter(SF.GRANITE, 0.02), 0.25, faces="FUD")
            zprev = zt
        W.box("Stone", a0, a1, 0.0, 0.35, zprev, H, jitter(col, 0.025), 0.25, faces="F")


def plaza():
    """Pale stone paving: round the tower's foot and across the plaza to the garage."""
    x0, x1, y0, y1 = -SF.M - 9.0, 13 * SF.M + 5.0, -7.0, SF.GARAGE[1] + 0.2
    G.quad("Ground", [(x0, y0, 0.02), (x1, y0, 0.02), (x1, y1, 0.02), (x0, y1, 0.02)], Z, (240, 240, 238), 0.45)


def model():
    tower()
    roof_gear()
    garage()
    plaza()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


# --- The game's data ---------------------------------------------------------------------------
def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(SF.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data ---------------------------------------------------------------------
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
    b.inputs["Roughness"].default_value = {"Stone": 0.5, "Stucco": 0.85, "Ground": 0.9}.get(kind, 0.5)
    base = colour
    if kind in ("Stone", "Stucco"):
        # a little grain in the preview (the game's scans do the real work)
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 6.0
        mixn = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mixn.inputs[0].default_value = 0.30
        g.link(colour, mixn.inputs[6])
        g.link(noise.outputs["Color"], mixn.inputs[7])
        gain = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        gain.inputs[0].default_value = 1.0
        g.link(mixn.outputs[2], gain.inputs[6])
        gain.inputs[7].default_value = (0.72, 0.72, 0.74, 1) if kind == "Stone" else (1, 1, 1, 1)
        base = gain.outputs[2]
        b.inputs["Roughness"].default_value = 0.42 if kind == "Stone" else 0.85
    elif kind == "Curtain":
        # the game's curtain wall: dark glass, the sky and the city in it (Fresnel from 0.16); lit rooms at night
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = 0.05
        b.inputs["Specular IOR Level"].default_value = 0.3
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.35, 0.40, 0.52, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            on = g.math("MULTIPLY", on, g.math("GREATER_THAN", alpha, 0.04))
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.62, 0.30, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.82, 0.58, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mix = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mix.inputs[0])
            g.link(warm.outputs[0], mix.inputs[6])
            g.link(cool.outputs[0], mix.inputs[7])
            g.link(mix.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.2), b.inputs["Emission Strength"])
    elif kind == "Neon":
        b.inputs["Emission Strength"].default_value = 6.0 if night else 0.0
        g.link(colour, b.inputs["Emission Color"])
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.35
        b.inputs["Roughness"].default_value = 0.4
    g.link(base, b.inputs["Base Color"])
    return g.m


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # the ground: pale paving round the plaza, dark road and the bay to the east
    for name, quad, c in (("ground", (-900, -900, 900, 900, -0.05), 0.12),
                          ("biscayne", (-40, -34, 200, -14, -0.03), 0.045)):
        x0, y0, x1, y1, z = quad
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)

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
        sky.sun_elevation = math.radians(38)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        sky.air_density = 1.0
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 2.8, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # the sun in the south-east, about 38 degrees up (+x is north, -y east)
        o.rotation_euler = (-Vector((-0.55, -0.55, 0.62))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in SF.lights():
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
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def earth_view(target, dist, heading, tilt, fov=35.0, size=(1401, 681)):
    """Google Earth's camera (target in the frame, range, compass heading, tilt from straight down)."""
    t, h = math.radians(tilt), math.radians(heading)
    e, n = math.sin(h), math.cos(h)                      # east, north
    # the frame's +x is 0.79 degrees west of north, +y is west
    fx = -0.01373 * e + 0.99991 * n
    fy = -0.99991 * e - 0.01373 * n
    look = Vector((fx * math.sin(t), fy * math.sin(t), -math.cos(t)))
    eye = Vector(target) - look * dist
    return eye, Vector(target), fov, size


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
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.9
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


TARGET = (25.83, 21.58, 190.0)      # Earth views look at the crown
VIEWS = {
    "day": ((-10.0, -330.0, 70.0), (27.0, 20.0, 112.0), 40, (1200, 1500)),
    "street": ((-20.0, -72.0, 2.0), (27.0, 14.0, 96.0), 66, (1200, 1500)),
    "plaza": ((5.0, 60.0, 1.8), (30.0, 5.0, 60.0), 62, (1400, 1100)),
    "aerial": ((-170.0, -190.0, 260.0), (30.0, 50.0, 20.0), 36, (1600, 1000)),
    "crownSE": earth_view(TARGET, 130, 315, 82),
    "crownE": earth_view(TARGET, 130, 270, 82),
    "crownS": earth_view(TARGET, 130, 0, 82),
    "crownNE": earth_view(TARGET, 130, 225, 82),
    "crownW": earth_view((25.83, 21.58, 190.0), 230, 90, 80),
    "nadir": earth_view((25.83, 21.58, 225.0), 170, 0, 0),
}


def main():
    model()
    data = G.arrays()
    export(data)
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
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "sefc.blend"))


main()
