"""Models the South Beach lifeguard towers (lifeguard.py has where they stand and the
sources) in Blender and writes what the game takes: triangles by landmark material with
their colours, one npz a tower in models/lifeguard_geo/.

  blender -b --factory-startup -P Tools/landmarks/lifeguard_blender.py [-- --render tower_08 night_08 beach ...]

With --render, pictures of exactly that data go to Saved/Landmarks/lifeguard/ (and
lifeguard.blend there, with every tower side by side, to look round).

The frame: x to the tower's right as it faces the sea, y toward the sea, z up with the
sand at 0 here (shifted down LG.SAND on writing: the game's z = 0 is the sidewalk).
Every tower is built facing +y with its cabin on the -x side and its stair's top on the
+x side; style["mirror"] flips it.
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
import lifeguard as LG  # noqa: E402
import letters  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "lifeguard")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

Z = np.array([0.0, 0.0, 1.0])
GALV = (168, 172, 176)            # galvanised steel
TIMBER = (150, 124, 94)           # weathered deck boards
WHITE = (238, 236, 228)
GLASS = (48, 62, 70)
FRAME = (205, 208, 206)           # window frames: aluminium

FL = 1.80                         # the deck, above the sand
HC = 2.25                         # the cabin's walls, above the deck


# --- Triangle store ------------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self, mirror=False):
        self.d = {}
        self._lin = {}
        self.mirror = mirror

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def quad(self, kind, pts, want, colour, alpha=0.6, shade=1.0, uv=None):
        p = [np.asarray(q, float) for q in pts]
        want = np.asarray(want, float)
        if self.mirror:
            p = [np.array([-q[0], q[1], q[2]]) for q in p]
            want = np.array([-want[0], want[1], want[2]])
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            return
        n /= ln
        if np.dot(n, want) < 0:
            p = p[::-1]
            n = -n
            if uv is not None:
                uv = uv[::-1]
        if uv is None:
            if abs(n[2]) > 0.7:
                uv = [(q[0], q[1]) for q in p]
            else:
                t = np.array([-n[1], n[0], 0.0])
                uv = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(tuple(colour))]
        e = self.d.setdefault(kind, ([], [], [], []))
        tris = ((0, 1, 2),) if len(p) == 3 else ((0, 1, 2), (0, 2, 3))
        for tri in tris:
            for k in tri:
                e[0].append(p[k])
                e[1].append(n)
                e[2].append(rgb + [float(alpha)])
                e[3].append(uv[k])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self, dz=0.0):
        out = {}
        for k, v in self.d.items():
            if not v[0]:
                continue
            a = [np.array(x, float) for x in v]
            a[0][:, 2] += dz
            out[k] = a
        return out


def dark_room(rng):
    """A glass alpha whose room is dark at night (the towers are not lit)."""
    for _ in range(64):
        r = 0.79 + 0.21 * rng.random()
        if (r * 7.31 + 0.17) % 1.0 < 0.45:
            return r
    return 0.8


# --- One tower -----------------------------------------------------------------------------
class Tower:
    def __init__(self, style, idx):
        self.s = style
        self.g = Geo(style.get("mirror", False))
        self.rng = random.Random(1000 + idx)
        self.room = dark_room(self.rng)
        self.st = style.get("stair", 1)          # the stair's top is at x = st * ...

    # primitives -------------------------------------------------------------------------
    def box(self, kind, lo, hi, colour, alpha=0.6, faces="xXyYzZ", shade=1.0, inner=0.78):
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
            sh = shade if ch in "yzZ" else shade * inner
            self.g.quad(kind, pts, want, colour, alpha, sh)

    def bar(self, p0, p1, w, t, colour, alpha=0.4, kind="Enamel", up=(0, 0, 1)):
        """A square-section bar from p0 to p1, w wide and t thick (w along `up` x d)."""
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        if L < 1e-9:
            return
        d /= L
        a = np.cross(d, np.array(up, float))
        if np.linalg.norm(a) < 1e-6:
            a = np.cross(d, np.array([1.0, 0, 0]))
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        a, b = a * w / 2, b * t / 2
        c = [p0 - a - b, p0 + a - b, p0 + a + b, p0 - a + b]
        e = [p1 - a - b, p1 + a - b, p1 + a + b, p1 - a + b]
        for i in range(4):
            j = (i + 1) % 4
            out = (c[i] + c[j]) / 2 - p0
            self.g.quad(kind, [c[i], c[j], e[j], e[i]], out, colour, alpha)
        self.g.quad(kind, c, -d, colour, alpha)
        self.g.quad(kind, e, d, colour, alpha)

    def tube(self, p0, p1, r, colour, alpha=0.4, n=8, kind="Enamel"):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        d /= L
        a = np.cross(d, [0, 0, 1.0])
        if np.linalg.norm(a) < 1e-6:
            a = np.array([1.0, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        for k in range(n):
            t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            o0 = a * math.cos(t0) * r + b * math.sin(t0) * r
            o1 = a * math.cos(t1) * r + b * math.sin(t1) * r
            self.g.quad(kind, [p0 + o0, p0 + o1, p1 + o1, p1 + o0], (o0 + o1), colour, alpha)
        self.g.quad(kind, [p1 + a * r * math.cos(t) + b * r * math.sin(t) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)][:3], d, colour, alpha) if False else None

    def jitter(self, c, amount=0.03):
        f = 1.0 + self.rng.uniform(-amount, amount)
        return tuple(min(255, max(0, int(v * f))) for v in c)

    # a wall of vertical boards --------------------------------------------------------------
    def boards(self, axis, plane, out, u0, u1, z0, z1, colours, pitch, holes=(), proud=0.014, alpha=0.62, gap=0.006):
        """Boards over a wall face. axis 'y': the wall is the plane y = plane, u runs along x;
        'x': the plane x = plane, u runs along y. out = +1/-1: which way the face looks.
        Colours cycle. holes: (ua, ub, za, zb) cut out."""
        n = max(1, int(round((u1 - u0) / pitch)))
        w = (u1 - u0) / n
        for k in range(n):
            ua, ub = u0 + k * w + gap / 2, u0 + (k + 1) * w - gap / 2
            c = self.jitter(colours[k % len(colours)], 0.02)
            segs = [(z0, z1)]
            for (ha, hb, za, zb) in holes:
                if hb <= ua or ha >= ub:
                    continue
                nxt = []
                for (s0, s1) in segs:
                    if zb <= s0 or za >= s1:
                        nxt.append((s0, s1))
                        continue
                    if za > s0:
                        nxt.append((s0, za))
                    if zb < s1:
                        nxt.append((zb, s1))
                segs = nxt
            for (s0, s1) in segs:
                if s1 - s0 < 1e-3:
                    continue
                if axis == "y":
                    lo, hi = (ua, plane, s0), (ub, plane + out * proud, s1)
                    faces = "Y" if out > 0 else "y"
                else:
                    lo, hi = (plane, ua, s0), (plane + out * proud, ub, s1)
                    faces = "X" if out > 0 else "x"
                lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
                self.box("Enamel", lo, hi, c, alpha, faces)

    # parts --------------------------------------------------------------------------------
    def frame_and_deck(self):
        s = self.s
        # the runners (skids) and cross sleepers
        for x in (-1.55, 1.55):
            self.box("Enamel", (x - 0.12, -2.65, -0.10), (x + 0.12, 2.65, 0.20), s["skid"], 0.7)
        for y in (-1.55, 1.55):
            self.box("Enamel", (-1.67, y - 0.11, -0.05), (1.67, y + 0.11, 0.16), s["skid"], 0.7)
        # the posts
        for x in (-1.55, 1.55):
            for y in (-1.55, 1.55):
                self.box("Enamel", (x - 0.085, y - 0.085, 0.16), (x + 0.085, y + 0.085, FL - 0.22), s["post"], 0.5)
        # braces: an X on each side, just outside the posts
        for (axis, sgn) in (("y", 1), ("y", -1), ("x", 1), ("x", -1)):
            off = sgn * 0.11
            for (za, zb) in ((0.38, FL - 0.38), (FL - 0.38, 0.38)):
                if axis == "y":
                    p0, p1, up = (-1.46, 1.55 * sgn + off, za), (1.46, 1.55 * sgn + off, zb), (0, 1, 0)
                else:
                    p0, p1, up = (1.55 * sgn + off, -1.46, za), (1.55 * sgn + off, 1.46, zb), (1, 0, 0)
                self.bar(p0, p1, 0.075, 0.035, s["brace"], 0.35, up=up)
        # the deck beam round the edge, the joists' ends, and the boards
        for (lo, hi) in (((-1.92, -1.92, FL - 0.22), (1.92, -1.80, FL - 0.02)), ((-1.92, 1.80, FL - 0.22), (1.92, 1.92, FL - 0.02)),
                         ((-1.92, -1.80, FL - 0.22), (-1.80, 1.80, FL - 0.02)), ((1.80, -1.80, FL - 0.22), (1.92, 1.80, FL - 0.02))):
            self.box("Enamel", lo, hi, s["beam"], 0.55)
        self.box("Enamel", (-1.80, -1.80, FL - 0.20), (1.80, 1.80, FL - 0.14), (70, 58, 46), 0.8)
        n = 24
        w = 3.6 / n
        for k in range(n):
            c = self.jitter(s.get("floor", TIMBER), 0.05)
            self.box("Enamel", (-1.80 + k * w + 0.004, -1.80, FL - 0.14), (-1.80 + (k + 1) * w - 0.004, 1.80, FL - 0.02), c, 0.82, "Z")
        # the skirt under the deck: the front and the two sides, between the posts
        self.skirt()

    def skirt(self):
        s = self.s
        sk = s["skirt"]
        z0, z1 = 0.34, 1.28
        cols = sk["colours"]
        pitch = sk.get("pitch", 0.24)
        # the panels sit just inside the posts' outer faces
        self.box("Enamel", (-1.45, 1.50, z0), (1.45, 1.57, z1), cols[0], 0.6, "xXyYzZ")
        self.boards("y", 1.57, 1, -1.45, 1.45, z0, z1, cols, pitch)
        for sgn in (-1, 1):
            self.box("Enamel", (sgn * 1.50 - 0.035, -1.45, z0), (sgn * 1.50 + 0.035, 1.45, z1), cols[0], 0.6)
            self.boards("x", sgn * 1.535, sgn, -1.45, 1.45, z0, z1, cols, pitch)
        # a frame round the front panel
        self.box("Enamel", (-1.52, 1.50, z1), (1.52, 1.62, z1 + 0.07), s["trim"], 0.5)
        self.box("Enamel", (-1.52, 1.50, z0 - 0.07), (1.52, 1.62, z0), s["trim"], 0.5)
        if sk.get("text"):
            self.letters(sk["text"], (-1.2, 1.575, z0 + 0.20), 2.4, 0.46, sk.get("text_colour", WHITE), plane="y")
        if sk.get("stars"):
            for k in range(7):
                self.star((-1.2 + k * 0.4, 1.575, (z0 + z1) / 2 + 0.38), 0.13, WHITE)
        if self.s.get("motif") == "flower":
            for k in range(3):
                self.flower((-0.95 + k * 0.95, 1.572, (z0 + z1) / 2), 0.26, (205, 50, 130))

    def letters(self, text, at, width, height, colour, plane="y"):
        sw = 0.22
        glyphs, total = letters.lay_out(text, sw, gap=0.20, wide=0.80)
        sc = min(width / total, height)
        for (x0, strokes) in glyphs:
            for (line, closed) in strokes:
                pts = list(line) + ([line[0]] if closed else [])
                for a, b in zip(pts[:-1], pts[1:]):
                    pa = (at[0] + (x0 + a[0]) * sc + (width - total * sc) / 2, at[1], at[2] + a[1] * sc)
                    pb = (at[0] + (x0 + b[0]) * sc + (width - total * sc) / 2, at[1], at[2] + b[1] * sc)
                    self.bar(pa, pb, sw * sc * 0.9, 0.012, colour, 0.5, up=(0, 1, 0))

    def star(self, c, r, colour, plane="y"):
        pts = []
        for k in range(10):
            a = math.pi / 2 + k * math.pi / 5
            rr = r if k % 2 == 0 else r * 0.42
            pts.append((c[0] + rr * math.cos(a), c[1], c[2] + rr * math.sin(a)))
        for k in range(10):
            self.g.quad("Enamel", [(c[0], c[1], c[2]), pts[k], pts[(k + 1) % 10]], (0, 1, 0), colour, 0.5)

    def flower(self, c, r, colour):
        for k in range(5):
            a = math.pi / 2 + k * 2 * math.pi / 5
            for (da, dr) in ((-0.5, 0.0), (0.5, 0.0)):
                pass
            cx, cz = c[0] + r * 0.55 * math.cos(a), c[2] + r * 0.55 * math.sin(a)
            ring = [(cx + r * 0.5 * math.cos(t), c[1], cz + r * 0.5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
            for i in range(10):
                self.g.quad("Enamel", [(cx, c[1], cz), ring[i], ring[(i + 1) % 10]], (0, 1, 0), colour, 0.5)
        ring = [(c[0] + r * 0.28 * math.cos(t), c[1] + 0.003, c[2] + r * 0.28 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 10, endpoint=False)]
        for i in range(10):
            self.g.quad("Enamel", [(c[0], c[1] + 0.003, c[2]), ring[i], ring[(i + 1) % 10]], (0, 1, 0), (250, 220, 70), 0.5)

    def disc(self, c, r, colour, n=24, y_off=0.0, alpha=0.5, plane="y"):
        ring = [(c[0] + r * math.cos(t), c[1] + y_off, c[2] + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        for i in range(n):
            self.g.quad("Enamel", [(c[0], c[1] + y_off, c[2]), ring[i], ring[(i + 1) % n]], (0, 1, 0), colour, alpha)

    # the cabin ------------------------------------------------------------------------------
    CX0, CX1 = -1.70, 0.40            # the cabin's x extent
    CY0, CY1 = -1.70, 0.20            # its y extent

    def cabin(self):
        s = self.s
        x0, x1, y0, y1 = self.CX0, self.CX1, self.CY0, self.CY1
        z0, z1 = FL, FL + HC
        cols = s["walls"]
        pitch = s.get("pitch", 0.16)
        wall = s.get("wall_core", cols[0])
        # solid cores, a little inside the boards' planes
        t = 0.06
        self.box("Enamel", (x0, y0, z0), (x1, y1, z1), wall, 0.7, "xXyYzZ")
        # window on the front (sea side): x -1.3..-0.30, z 0.92..1.72 above the deck
        wx = s.get("win_x", (-1.30, -0.30))
        win = (wx[0], wx[1], z0 + 0.92, z0 + 1.72)
        side_win = (-0.55, 0.15, z0 + 1.10, z0 + 1.75)    # a small window on the -x wall
        self.boards("y", y1, 1, x0, x1, z0, z1, cols, pitch, holes=[(win[0], win[1], win[2], win[3])])
        self.boards("y", y0, -1, x0, x1, z0, z1, cols, pitch)
        self.boards("x", x0, -1, y0, y1, z0, z1, cols, pitch, holes=[(-1.30 + 0.0, -0.45, side_win[2], side_win[3])] if s.get("side_window", True) else [])
        self.boards("x", x1, 1, y0, y1, z0, z1, cols, pitch, holes=[(-1.15, -0.30, z0, z0 + 1.95)])
        # the window: a frame, the glass, a sliding sash
        self.window_y(win, y1, FRAME)
        if s.get("side_window", True):
            self.window_x((-1.30, -0.45, side_win[2], side_win[3]), x0, -1, s["trim"])
        # the door in the +x wall: a panel, a frame, a handle
        dz0, dz1 = z0, z0 + 1.95
        self.box("Enamel", (x1 - 0.01, -1.15, dz0), (x1 + 0.03, -0.30, dz1), s.get("door", s["trim"]), 0.55, "X")
        for (a, b) in ((-1.20, -1.15), (-0.30, -0.25)):
            self.box("Enamel", (x1 - 0.01, a, dz0), (x1 + 0.045, b, dz1 + 0.05), s["trim"], 0.5)
        self.box("Enamel", (x1 - 0.01, -1.20, dz1), (x1 + 0.045, -0.25, dz1 + 0.06), s["trim"], 0.5)
        self.box("Enamel", (x1 + 0.03, -0.42, dz0 + 1.0), (x1 + 0.07, -0.36, dz0 + 1.10), GALV, 0.3)
        # corner trim
        for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            self.box("Enamel", (x - 0.045, y - 0.045, z0), (x + 0.045, y + 0.045, z1), s["trim"], 0.55)
        # the eave band under the roof
        self.box("Enamel", (x0 - 0.04, y0 - 0.04, z1 - 0.12), (x1 + 0.04, y1 + 0.04, z1), s["trim"], 0.55)
        # notice boards on the front, beside the window and on the open side
        for (xa, xb, za, zb) in (() if s.get("motif") in ("sailboat", "flower") else ((-0.22, 0.30, z0 + 0.62, z0 + 1.45),)):
            self.box("Enamel", (xa, y1 + 0.012, za), (xb, y1 + 0.03, zb), WHITE, 0.45, "Y")
            for k in range(5):
                self.box("Enamel", (xa + 0.04, y1 + 0.03, zb - 0.09 - k * 0.14), (xb - 0.04, y1 + 0.034, zb - 0.12 - k * 0.14), (60, 80, 120) if k else (200, 60, 50), 0.5, "Y")
        # the sign on the front's left
        if s.get("motif") == "sailboat":
            self.sailboat((-0.8, y1 + 0.02, z0 + 1.35), 0.62) if False else None
        if s.get("motif") == "stars":
            pass

    def window_y(self, w, plane, frame):
        xa, xb, za, zb = w
        d = 0.0
        # jambs, head and sill
        self.box("Enamel", (xa - 0.06, plane - 0.03, za - 0.06), (xa, plane + 0.05, zb + 0.06), frame, 0.35)
        self.box("Enamel", (xb, plane - 0.03, za - 0.06), (xb + 0.06, plane + 0.05, zb + 0.06), frame, 0.35)
        self.box("Enamel", (xa - 0.06, plane - 0.03, zb), (xb + 0.06, plane + 0.05, zb + 0.06), frame, 0.35)
        self.box("Enamel", (xa - 0.08, plane - 0.03, za - 0.07), (xb + 0.08, plane + 0.09, za), frame, 0.35)
        # glass: two sashes (the sliding window)
        xm = (xa + xb) / 2
        self.g.quad("Glass", [(xa, plane - 0.01, za), (xb, plane - 0.01, za), (xb, plane - 0.01, zb), (xa, plane - 0.01, zb)], (0, 1, 0), GLASS, self.room)
        self.box("Enamel", (xm - 0.025, plane - 0.01, za), (xm + 0.025, plane + 0.045, zb), frame, 0.35)
        self.box("Enamel", (xa, plane - 0.01, (za + zb) / 2 - 0.015), (xb, plane + 0.02, (za + zb) / 2 + 0.015), frame, 0.35, "Y")

    def window_x(self, w, plane, out, frame):
        ya, yb, za, zb = w
        for (a, b) in ((ya - 0.05, ya), (yb, yb + 0.05)):
            self.box("Enamel", (plane - 0.04 if out < 0 else plane - 0.02, a, za - 0.05), (plane + 0.02 if out < 0 else plane + 0.04, b, zb + 0.05), frame, 0.45)
        for (a, b) in ((za - 0.05, za), (zb, zb + 0.05)):
            self.box("Enamel", (plane - 0.04 if out < 0 else plane - 0.02, ya - 0.05, a), (plane + 0.02 if out < 0 else plane + 0.04, yb + 0.05, b), frame, 0.45)
        self.g.quad("Glass", [(plane + 0.005, ya, za), (plane + 0.005, yb, za), (plane + 0.005, yb, zb), (plane + 0.005, ya, zb)], (out, 0, 0), GLASS, self.room)

    # the roof -------------------------------------------------------------------------------
    def roof(self):
        s = self.s
        x0, x1, y0, y1 = -2.05, 0.78, -1.95, 2.05
        zb = FL + HC + 0.02                # the underside at the back
        zf = FL + HC - 0.10                # at the front
        th = 0.13
        kind = s.get("roof_kind", "shed")
        top, edge, under = s["roof"], s["roof_edge"], s.get("roof_under", s["roof"])
        if kind == "barrel":
            self.barrel_roof(x0, x1, y0, y1, zb, top, edge, under)
            return
        # a lightly sloped shed roof: higher at the back
        pts_u = [(x0, y0, zb), (x1, y0, zb), (x1, y1, zf), (x0, y1, zf)]
        pts_t = [(p[0], p[1], p[2] + th) for p in pts_u]
        self.g.quad("Enamel", pts_t, Z, top, 0.55)
        self.g.quad("Enamel", pts_u, -Z, under, 0.7, 0.85)
        # fascia boards round the edge
        self.g.quad("Enamel", [pts_u[0], pts_u[1], pts_t[1], pts_t[0]], (0, -1, 0), edge, 0.5)
        self.g.quad("Enamel", [pts_u[3], pts_u[2], pts_t[2], pts_t[3]], (0, 1, 0), edge, 0.5)
        self.g.quad("Enamel", [pts_u[0], pts_u[3], pts_t[3], pts_t[0]], (-1, 0, 0), edge, 0.5)
        self.g.quad("Enamel", [pts_u[1], pts_u[2], pts_t[2], pts_t[1]], (1, 0, 0), edge, 0.5)
        # rafters showing under the overhang, and two struts from the front wall to the roof's front
        for k in range(5):
            x = x0 + 0.25 + k * (x1 - x0 - 0.5) / 4
            self.box("Enamel", (x - 0.03, self.CY1, zb - 0.09), (x + 0.03, y1 - 0.05, zb), s["trim"], 0.6, "xXyYZ")
        for x in (-1.45, 0.15):
            self.bar((x, self.CY1, FL + HC - 0.75), (x, 1.70, FL + HC - 0.02), 0.07, 0.05, s["trim"], 0.55, up=(1, 0, 0))
        if s.get("crown") == "zig":
            self.zig_crown(top, edge)
        if s.get("motif") == "cubist":
            pass

    def barrel_roof(self, x0, x1, y0, y1, zb, top, edge, under):
        """A rounded roof: an arc along y, the ends open (the green tower's)."""
        n = 14
        rise = 0.62
        ys = np.linspace(y0, y1, n + 1)
        th = 0.10

        def zc(y):
            u = (y - (y0 + y1) / 2) / ((y1 - y0) / 2)
            return zb + rise * (1 - u * u)
        for k in range(n):
            a, b = ys[k], ys[k + 1]
            ma = (a + b) / 2
            slope = -2 * rise * ((ma - (y0 + y1) / 2) / ((y1 - y0) / 2) ** 2)
            nrm = (0, -slope, 1)
            self.g.quad("Enamel", [(x0, a, zc(a) + th), (x1, a, zc(a) + th), (x1, b, zc(b) + th), (x0, b, zc(b) + th)], nrm, top, 0.5)
            self.g.quad("Enamel", [(x0, a, zc(a)), (x1, a, zc(a)), (x1, b, zc(b)), (x0, b, zc(b))], (0, slope, -1), under, 0.7, 0.85)
        # the edges: left and right fascia, front and back
        for (x, sgn) in ((x0, -1), (x1, 1)):
            for k in range(n):
                a, b = ys[k], ys[k + 1]
                self.g.quad("Enamel", [(x, a, zc(a)), (x, b, zc(b)), (x, b, zc(b) + th), (x, a, zc(a) + th)], (sgn, 0, 0), edge, 0.5)
        for (y, sgn) in ((y0, -1), (y1, 1)):
            self.g.quad("Enamel", [(x0, y, zc(y)), (x1, y, zc(y)), (x1, y, zc(y) + th), (x0, y, zc(y) + th)], (0, sgn, 0), edge, 0.5)
        # the struts
        for x in (-1.45, 0.15):
            self.bar((x, self.CY1, FL + HC - 0.75), (x, 1.70, zc(1.70) - 0.02), 0.07, 0.05, edge, 0.55, up=(1, 0, 0))

    def zig_crown(self, top, edge):
        """The lilac tower's crown: tall fins of angled panels along the roof (the roof's
        silhouette seen from the side is a zigzag)."""
        z0 = FL + HC + 0.13
        profile = [(-1.95, 0.0), (-1.95, 0.55), (-1.4, 1.35), (-1.05, 0.55), (-0.5, 1.45), (-0.05, 0.55), (0.45, 1.05), (0.75, 0.0)]
        for x in (-0.95, -0.15):
            pass
        # one fin panel standing on the roof's centre line (x), the profile in the y-z plane
        for xf in (-1.6, -0.9, -0.2, 0.5):
            h = [1.1, 1.55, 1.05, 0.75][[-1.6, -0.9, -0.2, 0.5].index(xf)]
            pts = [(xf, -1.9, z0), (xf, 0.1, z0 + 0.15), (xf, -0.3, z0 + h), (xf, -1.4, z0 + h * 0.62)]
            for sgn in (-1, 1):
                self.g.quad("Enamel", pts, (sgn, 0, 0), top if sgn > 0 else edge, 0.5)
            # angled roof plates between the fins
        for (xa, xb, h) in ((-1.6, -0.9, 1.1), (-0.9, -0.2, 1.3), (-0.2, 0.5, 0.9)):
            self.g.quad("Enamel", [(xa, -1.9, z0 + 0.05), (xb, -1.9, z0 + 0.05), (xb, -0.3, z0 + h), (xa, -0.3, z0 + h - 0.2)], (0, -0.5, 1), top, 0.45)
        for k in range(3):
            self.bar((-1.6 + 0.7 * k, -1.9, z0 + 0.06), (-1.6 + 0.7 * k, -0.3, z0 + 1.0 + 0.15 * k), 0.04, 0.03, edge, 0.5, up=(1, 0, 0))

    # rails, stair, flag ----------------------------------------------------------------------
    def rails(self):
        s = self.s
        col = s["rail"]
        top_col = s.get("rail_top", col)
        H = 1.02
        st = self.st
        # the front, but for the stair's opening; the +x side; the -x side in front of the cabin; a bit behind
        if st > 0:
            self.rail_run((-1.80, 1.80), (1.13, 1.80), H, col, top_col)
        else:
            self.rail_run((-1.13, 1.80), (1.80, 1.80), H, col, top_col)
        self.rail_run((1.80, -1.80), (1.80, 1.80), H, col, top_col)
        self.rail_run((-1.80, self.CY1), (-1.80, 1.80), H, col, top_col)
        self.rail_run((0.40, -1.80), (1.80, -1.80), H, col, top_col)

    def rail_run(self, a, b, H, col, top_col):
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        if L < 0.1:
            return
        d = (b - a) / L
        n_posts = max(2, int(round(L / 0.95)) + 1)
        for k in range(n_posts):
            p = a + d * L * k / (n_posts - 1)
            self.box("Enamel", (p[0] - 0.035, p[1] - 0.035, FL), (p[0] + 0.035, p[1] + 0.035, FL + H), col, 0.5)
        self.bar((a[0], a[1], FL + H), (b[0], b[1], FL + H), 0.10, 0.045, top_col, 0.5, up=(0, 0, 1))
        self.bar((a[0], a[1], FL + 0.58), (b[0], b[1], FL + 0.58), 0.07, 0.035, col, 0.5, up=(0, 0, 1))
        self.bar((a[0], a[1], FL + 0.12), (b[0], b[1], FL + 0.12), 0.07, 0.035, col, 0.5, up=(0, 0, 1))
        nb = int(L / 0.18)
        for k in range(1, nb):
            p = a + d * L * k / nb
            self.box("Enamel", (p[0] - 0.015, p[1] - 0.015, FL + 0.12), (p[0] + 0.015, p[1] + 0.015, FL + H), col, 0.5, "xXyY")

    def stair(self):
        s = self.s
        st = self.st
        col = s.get("stair_col", s["rail"])
        n = 10
        rise = FL / n
        run = 0.37
        y0, y1 = 1.98, 2.88
        # the landing: a platform out from the deck at the stair's top, level with it
        xl0, xl1 = (1.15, 1.92) if st > 0 else (-1.92, -1.15)
        self.box("Enamel", (xl0, 1.80, FL - 0.22), (xl1, y1 + 0.02, FL - 0.02), s["beam"], 0.55)
        self.box("Enamel", (xl0, 1.80, FL - 0.02), (xl1, y1 + 0.02, FL - 0.00), s.get("floor", TIMBER), 0.8, "Z")
        # treads: from the landing's inner edge down along the front, away from the corner
        xt = (1.15 if st > 0 else -1.15)
        for i in range(n):
            xa = xt - st * i * run
            xb = xt - st * (i + 1) * run
            ztop = FL - (i + 1) * rise
            lo = (min(xa, xb), y0, ztop - 0.045)
            hi = (max(xa, xb), y1, ztop)
            self.box("Enamel", lo, hi, self.jitter(s.get("floor", TIMBER), 0.05), 0.8, "xXyYzZ")
            # the riser
            self.box("Enamel", (min(xa, xb) + 0.01, y0 + 0.02, ztop - rise), (max(xa, xb) - 0.01, y1 - 0.02, ztop - 0.045), col, 0.6, "yY") if False else None
        # two stringers
        for y in (y0 + 0.03, y1 - 0.03):
            self.bar((xt, y, FL - 0.1), (xt - st * n * run, y, 0.0), 0.2, 0.05, col, 0.55, up=(0, 1, 0))
        # a handrail on the outer (+y) side, with posts, and one along the inner side
        for y in (y1 + 0.02, y0 - 0.04):
            self.bar((xt, y, FL + 0.95), (xt - st * n * run, y, 0.95 - 0.0), 0.08, 0.045, col, 0.5)
            for i in range(0, n + 1, 3):
                x = xt - st * i * run
                self.box("Enamel", (x - 0.03, y - 0.03, FL - i * rise - 0.02), (x + 0.03, y + 0.03, FL + 0.95 - i * rise), col, 0.5)
            self.bar((xt, y, FL + 0.50), (xt - st * n * run, y, 0.50), 0.05, 0.03, col, 0.5)

    def flag(self, base=None):
        s = self.s
        st = self.st
        base = np.array(base if base is not None else [-st * 1.85, 1.78, FL + 0.2], float)
        top = base + np.array([-st * 0.70, 0.37, 3.65])
        self.tube(base, top, 0.022, (232, 226, 210), 0.5, 8)
        # two flags streaming back from the pole, toward the land (-y), and a little toward +x
        for k, c in enumerate(s["flags"]):
            along = 0.96 - 0.20 * k
            hoist = base + (top - base) * along
            w, hgt = 0.95, 0.62
            wob = 0.12
            pts = []
            for i in range(5):
                u = i / 4
                for j in range(2):
                    v = j
                    p = hoist + np.array([-st * 0.05 * u - 0.05 * math.sin(u * 5) * wob, -w * u, -hgt * v * 0.92 + 0.07 * math.sin(u * 4 + k)])
                    pts.append(p)
            for i in range(4):
                a, b, c2, d = pts[i * 2], pts[i * 2 + 2], pts[i * 2 + 3], pts[i * 2 + 1]
                self.g.quad("Enamel", [a, b, c2, d], (1, 0, 0), c, 0.9)
                self.g.quad("Enamel", [a, b, c2, d], (-1, 0, 0), c, 0.9)
        self.tube(top, top + np.array([0, 0, 0.12]), 0.032, (240, 200, 60), 0.4, 6)

    # the whole -------------------------------------------------------------------------------
    def classic(self):
        self.frame_and_deck()
        self.cabin()
        self.roof()
        self.rails()
        self.stair()
        self.flag()
        if self.s.get("motif") == "sailboat":
            self.sailboat((-0.20, self.CY1 + 0.03, FL + 1.25), 0.44)
        if self.s.get("motif") == "stars":
            self.stars_band()
        if self.s.get("motif") == "flower":
            self.flower((-0.20, self.CY1 + 0.03, FL + 1.25), 0.34, (120, 190, 60))

    def sailboat(self, c, r):
        navy = self.s["navy"]
        self.disc(c, r, navy, 28, 0.0)
        # stripes of white across the lower half, a white sail and a yellow sun
        for k in range(4):
            z = c[2] - r * 0.22 - k * 0.12
            half = math.sqrt(max(r * r - (z - c[2]) ** 2, 0)) * 0.96
            self.g.quad("Enamel", [(c[0] - half, c[1] + 0.003, z), (c[0] + half, c[1] + 0.003, z), (c[0] + half, c[1] + 0.003, z - 0.032), (c[0] - half, c[1] + 0.003, z - 0.032)], (0, 1, 0), WHITE, 0.5)
        self.g.quad("Enamel", [(c[0] - 0.16, c[1] + 0.003, c[2] - 0.04), (c[0] + 0.10, c[1] + 0.003, c[2] - 0.04), (c[0] - 0.12, c[1] + 0.003, c[2] + 0.30)], (0, 1, 0), WHITE, 0.5)
        self.disc((c[0] + 0.24, 0, c[2] + 0.26), 0.07, (245, 205, 60), 10, c[1] + 0.003)

    def stars_band(self):
        # the red and white stripes already run down the cabin; the deck's beam is navy with white stars
        for k in range(8):
            self.star((-1.6 + k * 0.46, 1.925, FL - 0.12), 0.075, WHITE)
        for k in range(6):
            self.star((-1.3 + k * 0.5, 1.925, FL - 0.12), 0.0, WHITE) if False else None

    def build(self):
        form = self.s.get("form", "classic")
        if form == "round":
            self.round_tower()
        elif form == "lighthouse":
            self.lighthouse()
        else:
            self.classic()
        return self.g

    # round towers --------------------------------------------------------------------------
    def poly(self, kind, r, z0, z1, colours, n=16, alpha=0.6, holes_ang=None, cx=0.0, cy=0.0, shade=1.0):
        """A round wall of n flat panels, colours cycling; holes_ang: a range of angles (deg, 0 = +y) left open."""
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            am = (a0 + a1) / 2
            ang = (math.degrees(am)) % 360
            c = colours[k % len(colours)]
            p0 = (cx + r * math.sin(a0), cy + r * math.cos(a0))
            p1 = (cx + r * math.sin(a1), cy + r * math.cos(a1))
            out = (math.sin(am), math.cos(am), 0)
            self.g.quad("Enamel", [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)], out, c, alpha, shade)

    def round_tower(self):
        s = self.s
        # skids, posts and braces on a hexagon
        R = 1.75
        for x in (-1.4, 1.4):
            self.box("Enamel", (x - 0.12, -2.4, -0.10), (x + 0.12, 2.4, 0.20), s["skid"], 0.7)
        for y in (-1.4, 1.4):
            self.box("Enamel", (-1.55, y - 0.11, -0.05), (1.55, y + 0.11, 0.16), s["skid"], 0.7)
        pts = [(R * math.sin(2 * math.pi * k / 6 + math.pi / 6), R * math.cos(2 * math.pi * k / 6 + math.pi / 6)) for k in range(6)]
        for (x, y) in pts:
            self.tube((x, y, 0.10), (x, y, FL - 0.2), 0.07, s["post"], 0.4, 10)
        for k in range(6):
            a, b = pts[k], pts[(k + 1) % 6]
            self.bar((a[0], a[1], 0.4), (b[0], b[1], FL - 0.4), 0.07, 0.035, s["brace"], 0.35)
            self.bar((a[0], a[1], FL - 0.4), (b[0], b[1], 0.4), 0.07, 0.035, s["brace"], 0.35)
        # the deck: a disc, its edge beam, its boards
        n = 28
        Rd = 2.1
        ring = [(Rd * math.sin(2 * math.pi * k / n), Rd * math.cos(2 * math.pi * k / n)) for k in range(n)]
        for k in range(n):
            a, b = ring[k], ring[(k + 1) % n]
            self.g.quad("Enamel", [(a[0], a[1], FL - 0.22), (b[0], b[1], FL - 0.22), (b[0], b[1], FL - 0.02), (a[0], a[1], FL - 0.02)], (a[0] + b[0], a[1] + b[1], 0), s["beam"], 0.55)
            self.g.quad("Enamel", [(0, 0, FL - 0.02), (a[0], a[1], FL - 0.02), (b[0], b[1], FL - 0.02)], Z, self.jitter(s.get("floor", TIMBER), 0.06), 0.8)
            self.g.quad("Enamel", [(0, 0, FL - 0.22), (a[0], a[1], FL - 0.22), (b[0], b[1], FL - 0.22)], -Z, (60, 50, 40), 0.8)
        # the skirt: a ring panel under the deck
        self.poly("Enamel", 1.55, 0.36, 1.26, s["skirt"]["colours"], 24, 0.6)
        # the cabin: a round wall of panels, the sea side glazed
        r = 1.28
        z0, z1 = FL, FL + HC
        cols = s["walls"]
        nn = 20
        for k in range(nn):
            a0, a1 = 2 * math.pi * k / nn, 2 * math.pi * (k + 1) / nn
            am = (a0 + a1) / 2
            deg = math.degrees(am)
            p0 = (r * math.sin(a0), r * math.cos(a0))
            p1 = (r * math.sin(a1), r * math.cos(a1))
            out = (math.sin(am), math.cos(am), 0)
            wm = abs(((deg + 180) % 360) - 180)
            if wm < 62:                                         # the sea side: a band of windows
                self.g.quad("Enamel", [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z0 + 0.9), (p0[0], p0[1], z0 + 0.9)], out, cols[k % len(cols)], 0.6)
                self.g.quad("Enamel", [(p0[0], p0[1], z0 + 1.75), (p1[0], p1[1], z0 + 1.75), (p1[0], p1[1], z1), (p0[0], p0[1], z1)], out, cols[k % len(cols)], 0.6)
                self.g.quad("Glass", [(p0[0] * 0.98, p0[1] * 0.98, z0 + 0.9), (p1[0] * 0.98, p1[1] * 0.98, z0 + 0.9), (p1[0] * 0.98, p1[1] * 0.98, z0 + 1.75), (p0[0] * 0.98, p0[1] * 0.98, z0 + 1.75)], out, GLASS, self.room)
                # the mullion
                self.bar((p0[0] * 1.01, p0[1] * 1.01, z0 + 0.88), (p0[0] * 1.01, p0[1] * 1.01, z0 + 1.77), 0.06, 0.03, FRAME, 0.35)
            else:
                self.g.quad("Enamel", [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)], out, cols[k % len(cols)], 0.6)
        # trim bands at the floor and under the roof
        for (za, zb, c) in ((z0, z0 + 0.10, s["trim"]), (z1 - 0.14, z1, s["trim"])):
            self.poly("Enamel", r + 0.015, za, zb, [c], 20, 0.55)
        # the door: a panel on the land side
        # the roof: a flat dome disc, its rim
        Rr = 2.28
        zr = z1 + 0.04
        m = 28
        for k in range(m):
            a0, a1 = 2 * math.pi * k / m, 2 * math.pi * (k + 1) / m
            p0 = (Rr * math.sin(a0), Rr * math.cos(a0))
            p1 = (Rr * math.sin(a1), Rr * math.cos(a1))
            self.g.quad("Enamel", [(0, 0, zr + 0.22), (p0[0], p0[1], zr + 0.14), (p1[0], p1[1], zr + 0.14)], Z, s["roof"], 0.5)
            self.g.quad("Enamel", [(0, 0, zr), (p0[0], p0[1], zr), (p1[0], p1[1], zr)], -Z, s.get("roof_under", s["roof"]), 0.7, 0.9)
            am = (a0 + a1) / 2
            self.g.quad("Enamel", [(p0[0], p0[1], zr), (p1[0], p1[1], zr), (p1[0], p1[1], zr + 0.14), (p0[0], p0[1], zr + 0.14)], (math.sin(am), math.cos(am), 0), s["roof_edge"], 0.5)
        # posts holding the roof's overhang, three on the sea side
        for deg in (-50, 0, 50):
            a = math.radians(deg)
            self.tube((1.85 * math.sin(a), 1.85 * math.cos(a), FL), (1.85 * math.sin(a), 1.85 * math.cos(a), zr), 0.05, s["roof_edge"], 0.45, 8)
        # the rail round the deck's sea side and the stair's gap
        st = self.st
        for k in range(n):
            a0 = 2 * math.pi * k / n
            deg = math.degrees(a0) % 360
            a, b = ring[k], ring[(k + 1) % n]
            if st > 0 and 55 < deg < 110:
                continue
            if st < 0 and 250 < deg < 305:
                continue
            ra, rb = (a[0] * 0.97, a[1] * 0.97), (b[0] * 0.97, b[1] * 0.97)
            self.box("Enamel", (ra[0] - 0.03, ra[1] - 0.03, FL), (ra[0] + 0.03, ra[1] + 0.03, FL + 1.0), s["rail"], 0.5)
            self.bar((ra[0], ra[1], FL + 1.0), (rb[0], rb[1], FL + 1.0), 0.07, 0.05, s.get("rail_top", s["rail"]), 0.5)
            self.bar((ra[0], ra[1], FL + 0.55), (rb[0], rb[1], FL + 0.55), 0.05, 0.03, s["rail"], 0.5)
        # the stair, as the classic's, set clear of the disc
        self.stair_round()
        self.flag(base=(-st * 1.50, 1.45, FL + 0.2))

    def stair_round(self):
        s = self.s
        st = self.st
        col = s.get("stair_col", s["rail"])
        n, rise, run = 10, FL / 10, 0.37
        y0, y1 = 2.25, 3.1
        xt = 1.05 * st
        # a bridge from the deck's rim to the stair's top
        self.box("Enamel", (xt - 0.45, 1.55, FL - 0.22), (xt + 0.45, y1 + 0.02, FL - 0.02), s["beam"], 0.55)
        for i in range(n):
            xa = xt - st * i * run
            xb = xt - st * (i + 1) * run
            ztop = FL - (i + 1) * rise
            self.box("Enamel", (min(xa, xb), y0, ztop - 0.045), (max(xa, xb), y1, ztop), self.jitter(s.get("floor", TIMBER), 0.05), 0.8)
        for y in (y0 + 0.03, y1 - 0.03):
            self.bar((xt, y, FL - 0.1), (xt - st * n * run, y, 0.0), 0.2, 0.05, col, 0.55, up=(0, 1, 0))
        for y in (y1 + 0.02, y0 - 0.04):
            self.bar((xt, y, FL + 0.95), (xt - st * n * run, y, 0.95), 0.08, 0.045, col, 0.5)
            for i in range(0, n + 1, 3):
                x = xt - st * i * run
                self.box("Enamel", (x - 0.03, y - 0.03, FL - i * rise - 0.02), (x + 0.03, y + 0.03, FL + 0.95 - i * rise), col, 0.5)

    def lighthouse(self):
        s = self.s
        # the classic deck and cabin (striped in bands), and on its roof the tower
        self.frame_and_deck()
        x0, x1, y0, y1 = self.CX0, self.CX1, self.CY0, self.CY1
        # the cabin in red and white bands: horizontal, so build it by hand
        z0, z1 = FL, FL + HC
        bands = s["bands"]
        nb = 6
        bh = HC / nb
        for k in range(nb):
            c = bands[k % 2]
            za, zb = z0 + k * bh, z0 + (k + 1) * bh
            self.box("Enamel", (x0, y0, za), (x1, y1, zb), c, 0.55, "xXyY")
        self.box("Enamel", (x0, y0, z1 - 0.01), (x1, y1, z1), bands[0], 0.55, "zZ")
        win = (-1.30, -0.30, z0 + 0.92, z0 + 1.72)
        self.window_y(win, y1, FRAME)
        self.g.quad("Enamel", [(-0.0, y1 + 0.005, z0), (0.0, y1 + 0.005, z0)] + [(0.0, y1 + 0.005, z0), (0.0, y1 + 0.005, z0)], (0, 1, 0), WHITE, 0.5) if False else None
        dz1 = z0 + 1.95
        self.box("Enamel", (x1 - 0.01, -1.15, z0), (x1 + 0.03, -0.30, dz1), s["trim"], 0.55, "X")
        self.box("Enamel", (x1 + 0.03, -0.42, z0 + 1.0), (x1 + 0.07, -0.36, z0 + 1.10), GALV, 0.3)
        for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            self.box("Enamel", (x - 0.045, y - 0.045, z0), (x + 0.045, y + 0.045, z1), WHITE, 0.55)
        # the roof: a flat white deck, the tower rising from its middle
        self.box("Enamel", (x0 - 0.45, y0 - 0.35, z1), (x1 + 0.45, y1 + 1.7, z1 + 0.13), WHITE, 0.55)
        self.bar((x0 - 0.45, y1 + 1.7, z1 + 0.16), (x1 + 0.45, y1 + 1.7, z1 + 0.16), 0.0, 0.0, WHITE, 0.5) if False else None
        # the roof's rail (a low parapet in white)
        self.rails_roof(x0 - 0.40, x1 + 0.40, y0 - 0.30, y1 + 1.65, z1 + 0.13)
        # the tower: two banded stages, a gallery, a glazed lantern, a dome
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.1
        zt = z1 + 0.13
        for (ra, rb, h, k0) in ((0.95, 0.82, 1.45, 0),):
            nbn = 6
            bh = h / nbn
            for k in range(nbn):
                c = bands[(k + 1) % 2]
                self.poly("Enamel", ra - (ra - rb) * (k + 0.5) / nbn, zt + k * bh, zt + (k + 1) * bh, [c], 8, 0.55, cx=cx, cy=cy)
        zg = zt + 1.45
        # window in the lower stage's sea face
        self.disc((cx, 0, zg + 0.02), 0.0, WHITE, 4, 0.0) if False else None
        self.g.quad("Glass", [(cx - 0.32, cy + 0.80, zt + 0.55), (cx + 0.32, cy + 0.80, zt + 0.55), (cx + 0.32, cy + 0.80, zt + 1.05), (cx - 0.32, cy + 0.80, zt + 1.05)], (0, 1, 0), GLASS, self.room)
        # gallery: a ring slab and a rail
        n = 16
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            p0 = (cx + 1.12 * math.sin(a0), cy + 1.12 * math.cos(a0))
            p1 = (cx + 1.12 * math.sin(a1), cy + 1.12 * math.cos(a1))
            self.g.quad("Enamel", [(cx, cy, zg + 0.08), (p0[0], p0[1], zg + 0.08), (p1[0], p1[1], zg + 0.08)], Z, WHITE, 0.55)
            self.g.quad("Enamel", [(cx, cy, zg), (p0[0], p0[1], zg), (p1[0], p1[1], zg)], -Z, WHITE, 0.55, 0.8)
            am = (a0 + a1) / 2
            self.g.quad("Enamel", [(p0[0], p0[1], zg), (p1[0], p1[1], zg), (p1[0], p1[1], zg + 0.08), (p0[0], p0[1], zg + 0.08)], (math.sin(am), math.cos(am), 0), bands[0], 0.5)
            q0 = (cx + 1.06 * math.sin(a0), cy + 1.06 * math.cos(a0))
            q1 = (cx + 1.06 * math.sin(a1), cy + 1.06 * math.cos(a1))
            self.box("Enamel", (q0[0] - 0.02, q0[1] - 0.02, zg + 0.08), (q0[0] + 0.02, q0[1] + 0.02, zg + 0.98), (240, 240, 236), 0.5)
            self.bar((q0[0], q0[1], zg + 0.98), (q1[0], q1[1], zg + 0.98), 0.05, 0.04, (240, 240, 236), 0.5)
            self.bar((q0[0], q0[1], zg + 0.5), (q1[0], q1[1], zg + 0.5), 0.04, 0.025, (240, 240, 236), 0.5)
        # the lantern: eight glass panels between mullions, a red band and a dome
        zl = zg + 0.08
        nl = 8
        rl = 0.58
        for k in range(nl):
            a0, a1 = 2 * math.pi * k / nl + math.pi / nl, 2 * math.pi * (k + 1) / nl + math.pi / nl
            p0 = (cx + rl * math.sin(a0), cy + rl * math.cos(a0))
            p1 = (cx + rl * math.sin(a1), cy + rl * math.cos(a1))
            am = (a0 + a1) / 2
            out = (math.sin(am), math.cos(am), 0)
            self.g.quad("Enamel", [(p0[0], p0[1], zl), (p1[0], p1[1], zl), (p1[0], p1[1], zl + 0.2), (p0[0], p0[1], zl + 0.2)], out, bands[0], 0.5)
            self.g.quad("Glass", [(p0[0] * 0.995 + cx * 0.005, p0[1] * 0.995 + cy * 0.005, zl + 0.2), (p1[0] * 0.995 + cx * 0.005, p1[1] * 0.995 + cy * 0.005, zl + 0.2),
                                  (p1[0] * 0.995 + cx * 0.005, p1[1] * 0.995 + cy * 0.005, zl + 0.82), (p0[0] * 0.995 + cx * 0.005, p0[1] * 0.995 + cy * 0.005, zl + 0.82)], out, GLASS, self.room)
            self.bar((p0[0], p0[1], zl + 0.2), (p0[0], p0[1], zl + 0.84), 0.05, 0.05, bands[0], 0.5)
        # the cap: a band and the dome (a cone with a finial)
        for k in range(nl):
            a0, a1 = 2 * math.pi * k / nl + math.pi / nl, 2 * math.pi * (k + 1) / nl + math.pi / nl
            p0 = (cx + 0.66 * math.sin(a0), cy + 0.66 * math.cos(a0))
            p1 = (cx + 0.66 * math.sin(a1), cy + 0.66 * math.cos(a1))
            am = (a0 + a1) / 2
            q0 = (cx + 0.58 * math.sin(a0), cy + 0.58 * math.cos(a0))
            q1 = (cx + 0.58 * math.sin(a1), cy + 0.58 * math.cos(a1))
            self.g.quad("Enamel", [(p0[0], p0[1], zl + 0.82), (p1[0], p1[1], zl + 0.82), (p1[0], p1[1], zl + 0.97), (p0[0], p0[1], zl + 0.97)], (math.sin(am), math.cos(am), 0), bands[0], 0.5)
            self.g.quad("Enamel", [(p0[0], p0[1], zl + 0.97), (p1[0], p1[1], zl + 0.97), (cx, cy, zl + 1.40)], (math.sin(am), math.cos(am), 0.9), (235, 232, 226), 0.35)
        self.tube((cx, cy, zl + 1.38), (cx, cy, zl + 1.72), 0.025, (230, 226, 216), 0.4, 6)
        self.rails()
        self.stair()
        self.flag()

    def rails_roof(self, x0, x1, y0, y1, z):
        col = (240, 240, 236)
        for (a, b) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            a, b = np.array(a), np.array(b)
            L = np.linalg.norm(b - a)
            nposts = max(2, int(L / 0.9) + 1)
            for k in range(nposts):
                p = a + (b - a) * k / (nposts - 1)
                self.box("Enamel", (p[0] - 0.025, p[1] - 0.025, z), (p[0] + 0.025, p[1] + 0.025, z + 0.9), col, 0.5)
            self.bar((a[0], a[1], z + 0.9), (b[0], b[1], z + 0.9), 0.06, 0.04, col, 0.5)
            self.bar((a[0], a[1], z + 0.45), (b[0], b[1], z + 0.45), 0.04, 0.03, col, 0.5)


# --- The styles ---------------------------------------------------------------------------------
RED, NAVY, ORANGE = (196, 44, 44), (30, 52, 122), (238, 128, 44)


def style(**kw):
    base = dict(skid=(190, 150, 90), post=(160, 160, 150), brace=GALV, beam=(150, 150, 140), trim=(240, 238, 230), rail=(200, 200, 196),
                roof=(230, 228, 220), roof_edge=(240, 238, 230), flags=((244, 190, 40), (116, 48, 150)), floor=TIMBER,
                skirt=dict(colours=[(235, 235, 228)], pitch=0.3), walls=[(235, 235, 228)])
    base.update(kw)
    return base


STYLES = {
    "lighthouse": style(form="lighthouse", bands=(RED, (240, 238, 232)), walls=[RED], skirt=dict(colours=[RED, (240, 238, 232)], pitch=0.45),
                        skid=RED, post=(236, 232, 224), brace=(240, 238, 232), beam=(240, 238, 232), trim=(240, 238, 232), rail=(240, 238, 232),
                        roof=(240, 238, 232), roof_edge=RED, stair_col=(240, 238, 232), floor=(176, 150, 120)),
    "lilac": style(walls=[(112, 50, 160), (124, 58, 172)], pitch=0.22, trim=ORANGE, roof=(206, 172, 226), roof_edge=ORANGE, roof_under=(190, 160, 214),
                   beam=ORANGE, post=(196, 150, 218), brace=GALV, skid=ORANGE, rail=(236, 140, 46), rail_top=ORANGE,
                   skirt=dict(colours=[(112, 50, 160), (200, 156, 224)], pitch=0.32), crown="zig", stair_col=(206, 172, 226), cabin=1, stair=1,
                   flags=((244, 190, 40), (96, 40, 140))),
    "peach": style(walls=[(236, 172, 142), (242, 186, 158)], pitch=0.2, trim=(150, 212, 190), roof=(128, 206, 180), roof_edge=(52, 108, 190),
                   beam=(52, 108, 190), post=(60, 116, 196), skid=(130, 206, 182), rail=(150, 212, 190), skirt=dict(colours=[(130, 206, 182), (236, 172, 142)], pitch=0.3),
                   stair_col=(150, 212, 190), stair=-1),
    "sand": style(walls=[(240, 226, 192), (232, 214, 178)], pitch=0.2, trim=(232, 130, 58), roof=(226, 204, 158), roof_edge=(232, 130, 58),
                  beam=(232, 130, 58), post=(240, 226, 192), skid=(232, 130, 58), rail=(232, 130, 58), skirt=dict(colours=[(232, 130, 58), (240, 226, 192)], pitch=0.26),
                  stair_col=(232, 130, 58)),
    "coral": style(walls=[(238, 140, 120), (244, 156, 134)], pitch=0.2, trim=(70, 176, 166), roof=(96, 192, 172), roof_edge=(50, 100, 170),
                   beam=(50, 100, 170), post=(54, 104, 176), skid=(70, 176, 166), rail=(70, 176, 166), skirt=dict(colours=[(238, 140, 120), (70, 176, 166)], pitch=0.28),
                   stair_col=(70, 176, 166), stair=-1),
    "sailboat": style(walls=[(240, 240, 236)], pitch=0.4, trim=(236, 208, 56), win_x=(-1.55, -0.85), roof=(150, 112, 74), roof_edge=(236, 208, 56), roof_under=(220, 210, 180),
                      beam=(214, 208, 92), post=(214, 208, 92), brace=(236, 208, 56), skid=NAVY, rail=NAVY, rail_top=(236, 208, 56),
                      skirt=dict(colours=[NAVY], pitch=0.6, text="MIAMI BEACH", text_colour=(236, 208, 56)), motif="sailboat", navy=NAVY, stair_col=NAVY,
                      flags=((244, 150, 40), (116, 48, 150))),
    "green": style(walls=[(160, 214, 78), (168, 220, 90)], pitch=0.18, trim=(246, 212, 62), roof=(62, 170, 96), roof_edge=(246, 212, 62), roof_under=(220, 230, 160),
                   roof_kind="barrel", beam=(246, 212, 62), post=(56, 160, 100), brace=(230, 205, 70), skid=(56, 160, 100), rail=(246, 212, 62), rail_top=(60, 170, 96),
                   skirt=dict(colours=[(60, 170, 96)], pitch=0.6, text="MIAMI BEACH", text_colour=(232, 244, 150)), stair_col=(246, 212, 62), stair=-1),
    "stripes": style(walls=[(150, 190, 45), (236, 218, 64), (238, 232, 204), (236, 218, 64)], pitch=0.20, trim=(236, 122, 62), roof=(222, 152, 112),
                     roof_edge=(236, 122, 62), roof_under=(240, 228, 170), beam=(164, 192, 52), post=(116, 164, 44), brace=(116, 164, 44), skid=(236, 122, 62),
                     rail=(236, 122, 62), skirt=dict(colours=[(236, 122, 62), (236, 218, 64), (238, 232, 204), (150, 190, 45), (236, 218, 64), (238, 232, 204)], pitch=0.25),
                     stair_col=(236, 122, 62), flags=((214, 44, 40), (116, 48, 150))),
    "pink_round": style(form="round", walls=[(238, 108, 172), (246, 128, 188)], trim=(250, 214, 70), roof=(246, 134, 36), roof_edge=(246, 134, 36), roof_under=(240, 120, 176),
                        beam=(246, 134, 36), post=(204, 64, 144), brace=GALV, skid=(214, 220, 70), rail=(214, 220, 70), rail_top=(246, 134, 36),
                        skirt=dict(colours=[(238, 108, 172), (160, 60, 150)], pitch=0.3), stair_col=(214, 220, 70), floor=(214, 220, 70)),
    "terracotta": style(walls=[(236, 230, 218), (230, 222, 208)], pitch=0.22, trim=(224, 112, 62), roof=(224, 122, 74), roof_edge=(238, 232, 220), roof_under=(236, 230, 218),
                        beam=(224, 112, 62), post=(236, 230, 218), skid=(224, 112, 62), rail=(224, 112, 62), skirt=dict(colours=[(224, 112, 62), (236, 230, 218)], pitch=0.28),
                        stair_col=(224, 112, 62), stair=-1),
    "stars": style(walls=[RED, (240, 238, 232)], pitch=0.20, trim=NAVY, roof=(240, 238, 232), roof_edge=NAVY, roof_under=(232, 230, 224),
                   beam=NAVY, post=NAVY, brace=RED, skid=NAVY, rail=NAVY, rail_top=NAVY, skirt=dict(colours=[RED, (240, 238, 232)], pitch=0.22, stars=True),
                   motif="stars", stair_col=NAVY, flags=((244, 190, 40), (96, 40, 140)), wall_core=(240, 238, 232), door=NAVY, floor=(190, 190, 186)),
    "white_pink": style(walls=[(238, 234, 228), (240, 190, 200)], pitch=0.24, trim=(240, 150, 172), roof=(242, 176, 190), roof_edge=(240, 238, 232), roof_under=(238, 234, 228),
                        beam=(240, 150, 172), post=(238, 234, 228), skid=(240, 150, 172), rail=(240, 150, 172), skirt=dict(colours=[(238, 234, 228), (240, 150, 172)], pitch=0.26),
                        stair_col=(240, 150, 172)),
    "teal": style(walls=[(60, 166, 170), (72, 178, 180)], pitch=0.2, trim=(240, 230, 200), roof=(208, 108, 64), roof_edge=(240, 230, 200), roof_under=(240, 230, 200),
                  beam=(240, 230, 200), post=(40, 120, 132), skid=(40, 120, 132), rail=(240, 230, 200), skirt=dict(colours=[(60, 166, 170), (240, 230, 200)], pitch=0.3),
                  stair_col=(240, 230, 200), stair=-1),
    "round_white": style(form="round", walls=[(240, 238, 232), (160, 204, 232)], trim=(70, 120, 190), roof=(240, 238, 232), roof_edge=(70, 120, 190), roof_under=(230, 228, 222),
                         beam=(70, 120, 190), post=(60, 100, 170), brace=GALV, skid=(70, 120, 190), rail=(240, 238, 232), rail_top=(70, 120, 190),
                         skirt=dict(colours=[(240, 238, 232), (160, 204, 232)], pitch=0.3), stair_col=(70, 120, 190), stair=-1),
    "flower": style(walls=[(240, 240, 236)], pitch=0.4, trim=(110, 184, 62), roof=(240, 240, 236), roof_edge=(110, 184, 62), roof_under=(230, 230, 224),
                    beam=(110, 184, 62), post=(106, 178, 60), brace=(110, 184, 62), skid=(106, 178, 60), rail=(204, 48, 128), rail_top=(204, 48, 128),
                    skirt=dict(colours=[(240, 240, 236)], pitch=0.6), motif="flower", win_x=(-1.55, -0.85), stair_col=(204, 48, 128), stair=-1),
    "blue": style(walls=[(240, 240, 236), (232, 238, 246)], pitch=0.24, trim=(34, 80, 170), roof=(240, 240, 236), roof_edge=(34, 80, 170), roof_under=(232, 238, 246),
                  beam=(34, 80, 170), post=(34, 80, 170), skid=(34, 80, 170), rail=(34, 80, 170), skirt=dict(colours=[(240, 240, 236), (34, 80, 170)], pitch=0.28),
                  stair_col=(34, 80, 170)),
    "tangerine": style(walls=[(244, 242, 236), (252, 150, 44)], pitch=0.22, trim=(244, 134, 40), roof=(248, 128, 44), roof_edge=(244, 242, 236), roof_under=(246, 218, 180),
                       beam=(244, 134, 40), post=(244, 242, 236), skid=(244, 134, 40), rail=(244, 134, 40), skirt=dict(colours=[(252, 150, 44), (244, 242, 236)], pitch=0.26),
                       stair_col=(244, 134, 40), stair=-1),
    # the eight mid-beach towers north of 24th Street ----------------------------------------
    # round, white roof from the air; the old 30th Street stand was orange, lime and purple
    "round_orange": style(form="round", walls=[(250, 150, 40), (196, 216, 64)], trim=(116, 64, 156), roof=(242, 240, 234), roof_edge=(116, 64, 156), roof_under=(232, 230, 224),
                          beam=(116, 64, 156), post=(116, 64, 156), brace=GALV, skid=(116, 64, 156), rail=(196, 216, 64), rail_top=(250, 150, 40),
                          skirt=dict(colours=[(250, 150, 40), (196, 216, 64)], pitch=0.3), stair_col=(196, 216, 64), stair=1),
    # 35th Street, from its photograph: royal blue, lime rails and frame, orange roof edge
    "navy35": style(walls=[(44, 66, 176), (52, 76, 186)], pitch=0.2, trim=(212, 226, 64), roof=(206, 208, 206), roof_edge=(240, 130, 40), roof_under=(196, 198, 200),
                    beam=(212, 226, 64), post=(212, 226, 64), brace=(212, 226, 64), skid=(44, 66, 176), rail=(212, 226, 64), rail_top=(212, 226, 64),
                    skirt=dict(colours=[(44, 66, 176)], pitch=0.34), stair_col=(212, 226, 64), stair=1, flags=((244, 170, 40), (116, 48, 150))),
    # 41st Street, from its photograph: mint boards, white rails, pale-blue skirt (the roof mint, as the air shows)
    "mint41": style(walls=[(126, 200, 170), (136, 208, 180)], pitch=0.16, trim=(120, 200, 170), roof=(176, 224, 206), roof_edge=(110, 192, 166), roof_under=(230, 238, 234),
                    beam=(104, 188, 164), post=(104, 188, 164), brace=(104, 188, 164), skid=(104, 188, 164), rail=(238, 242, 240), rail_top=(238, 242, 240),
                    skirt=dict(colours=[(196, 210, 232), (210, 220, 238)], pitch=0.18), stair_col=(238, 242, 240), stair=-1, flags=((214, 44, 40), (116, 48, 150))),
    # a guess from the roof (mint) and the peach, mint and blue stands of the same years
    "peach45": style(walls=[(238, 170, 140), (244, 184, 156)], pitch=0.2, trim=(110, 200, 172), roof=(132, 210, 186), roof_edge=(60, 170, 150), roof_under=(236, 232, 224),
                     beam=(52, 110, 190), post=(52, 110, 190), brace=(110, 200, 172), skid=(120, 202, 176), rail=(110, 200, 172), rail_top=(110, 200, 172),
                     skirt=dict(colours=[(100, 196, 172)], pitch=0.3), stair_col=(110, 200, 172), stair=1),
    "ash": style(walls=[(238, 238, 232), (228, 232, 232)], pitch=0.22, trim=(120, 142, 164), roof=(232, 232, 228), roof_edge=(120, 142, 164), roof_under=(226, 228, 226),
                 beam=(120, 142, 164), post=(228, 232, 232), skid=(120, 142, 164), rail=(120, 142, 164), skirt=dict(colours=[(238, 238, 232), (120, 142, 164)], pitch=0.26),
                 stair_col=(120, 142, 164), stair=1),
    # the Mid-Beach Park stand, from its photograph: magenta, orange roof, lime rails, pink legs
    "magenta": style(walls=[(214, 54, 152), (226, 72, 166)], pitch=0.2, trim=(196, 212, 62), roof=(240, 152, 52), roof_edge=(196, 212, 62), roof_under=(236, 140, 56),
                     beam=(240, 152, 52), post=(190, 60, 150), brace=(196, 212, 62), skid=(196, 212, 62), rail=(196, 212, 62), rail_top=(196, 212, 62),
                     skirt=dict(colours=[(214, 54, 152), (178, 120, 200)], pitch=0.3), stair_col=(196, 212, 62), stair=-1, flags=((244, 190, 40), (116, 48, 150))),
    "sage": style(walls=[(238, 238, 228), (226, 234, 224)], pitch=0.22, trim=(92, 170, 142), roof=(232, 230, 218), roof_edge=(92, 170, 142), roof_under=(228, 228, 218),
                  beam=(92, 170, 142), post=(92, 170, 142), skid=(92, 170, 142), rail=(92, 170, 142), skirt=dict(colours=[(92, 170, 142), (238, 238, 228)], pitch=0.28),
                  stair_col=(92, 170, 142), stair=1),
    "rose": style(walls=[(246, 204, 210), (240, 240, 236)], pitch=0.2, trim=(226, 112, 144), roof=(244, 190, 202), roof_edge=(240, 238, 232), roof_under=(240, 236, 232),
                  beam=(226, 112, 144), post=(240, 238, 232), skid=(226, 112, 144), rail=(240, 238, 232), rail_top=(226, 112, 144),
                  skirt=dict(colours=[(246, 204, 210), (240, 240, 236)], pitch=0.26), stair_col=(214, 190, 150), stair=1),
}


def model(i):
    """Tower i (0-based) as a Geo."""
    name = LG.TOWERS[i][5]
    t = Tower(STYLES[name], i)
    g = t.build()
    return g


# --- The game's data ---------------------------------------------------------------------------
def export(i, data):
    os.makedirs(LG.GEO_DIR, exist_ok=True)
    np.savez_compressed(os.path.join(LG.GEO_DIR, "%02d.npz" % (i + 1)), **{kind + s: v.astype(np.float32)
                                                               for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})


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


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = 0.6
    if kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Base Color"].default_value = (0.02, 0.03, 0.035, 1)
        try:
            b.inputs["Specular IOR Level"].default_value = 0.9
        except KeyError:
            pass
        return g.m
    g.link(colour, b.inputs["Base Color"])
    return g.m


def sand_material():
    m = bpy.data.materials.new("sand")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeMix")
    ramp.data_type = "RGBA"
    ramp.inputs[6].default_value = (0.52, 0.42, 0.29, 1)
    ramp.inputs[7].default_value = (0.66, 0.55, 0.39, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def plane(name, x0, y0, x1, y1, z, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def add_geo(data, offset=(0.0, 0.0), tag=""):
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind + tag)
        Pp = P.copy()
        Pp[:, 0] += offset[0]
        Pp[:, 1] += offset[1]
        me.from_pydata([tuple(v) for v in Pp], [], [(k * 3, k * 3 + 1, k * 3 + 2) for k in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, False))
        o = bpy.data.objects.new(kind + tag, me)
        scene.collection.objects.link(o)


def clear_scene():
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)


def beach(night, sun_from=(-0.45, 0.55)):
    """Sand to the horizon, the sea beyond (+y), the sky and the sun."""
    sand = sand_material()
    plane("sand", -400, -400, 400, 36, LG.SAND, sand)
    shore = bpy.data.materials.new("wet")
    shore.use_nodes = True
    shore.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.30, 0.22, 1)
    shore.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.3
    plane("wet", -400, 36, 400, 46, LG.SAND - 0.3, shore)
    sea = bpy.data.materials.new("sea")
    sea.use_nodes = True
    sb = sea.node_tree.nodes["Principled BSDF"]
    sb.inputs["Base Color"].default_value = (0.01, 0.20, 0.22, 1)
    sb.inputs["Roughness"].default_value = 0.35
    plane("sea", -3000, 44, 3000, 4000, LG.SAND - 0.9, sea)
    backdrop()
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
        el = math.radians(46)
        sky.sun_elevation = el
        sky.sun_rotation = math.atan2(sun_from[0], sun_from[1])
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.7
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 2.6, (1.0, 0.95, 0.85), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        v = Vector((sun_from[0], sun_from[1], math.tan(el) * math.hypot(*sun_from))).normalized()
        o.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.006, 0.010, 0.030, 1)
        bg.inputs["Strength"].default_value = 1.0
        # the moon: a pale directional light, low
        d = bpy.data.lights.new("moon", "SUN")
        d.energy, d.color, d.angle = 0.55, (0.62, 0.72, 1.0), math.radians(0.6)
        o = bpy.data.objects.new("moon", d)
        scene.collection.objects.link(o)
        v = Vector((-0.5, -0.4, 0.75)).normalized()
        o.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
        # the promenade's lamps and the hotels' glow, from the land side
        for x in (-30.0, 0.0, 30.0):
            a = bpy.data.lights.new("lamp", "AREA")
            a.size, a.size_y, a.energy, a.color = 3.0, 3.0, 2500.0, (1.0, 0.72, 0.42)
            ao = bpy.data.objects.new("lamp", a)
            scene.collection.objects.link(ao)
            ao.location = (x, -45.0, 7.0)
            ao.rotation_euler = Vector((0.0, 1.0, -0.25)).to_track_quat("-Z", "Y").to_euler()


def backdrop():
    """Low dune scrub and pastel hotels well back from the beach, so the horizon reads."""
    rng = random.Random(7)
    scrub = bpy.data.materials.new("scrub")
    scrub.use_nodes = True
    scrub.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.10, 0.17, 0.07, 1)
    scrub.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    plane("dune", -400, -95, 400, -70, LG.SAND + 0.9, scrub)
    for k in range(34):
        x = -330 + k * 20 + rng.uniform(-4, 4)
        w, d, h = rng.uniform(14, 24), rng.uniform(16, 24), rng.uniform(14, 40)
        c = rng.choice([(0.80, 0.74, 0.62), (0.86, 0.80, 0.70), (0.78, 0.66, 0.62), (0.70, 0.78, 0.78), (0.88, 0.86, 0.80), (0.60, 0.70, 0.76)])
        m = bpy.data.materials.new("hotel")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c[0], c[1], c[2], 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        y0 = -130 - rng.uniform(0, 30)
        me = bpy.data.meshes.new("hotel")
        v = [(x, y0, 0), (x + w, y0, 0), (x + w, y0 - d, 0), (x, y0 - d, 0), (x, y0, h), (x + w, y0, h), (x + w, y0 - d, h), (x, y0 - d, h)]
        me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        o = bpy.data.objects.new("hotel", me)
        scene.collection.objects.link(o)
        me.materials.append(m)


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 6000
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
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.2 if "night" in name else -1.75
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


# tower views: (eye, at, fov, size) relative to a tower at the origin facing +y
def tower_views(i):
    return {
        "front": ((-4.0, 13.5, 2.4), (-0.2, 0.0, 3.5), 40, (1000, 1250)),
        "three": ((9.0, 10.0, 2.4), (-0.1, 0.2, 3.4), 40, (1000, 1250)),
        "left": ((-10.5, 7.0, 2.2), (-0.1, 0.2, 3.4), 40, (1000, 1250)),
        "back": ((6.0, -11.5, 2.6), (-0.1, 0.2, 3.5), 40, (1000, 1250)),
        "stand": ((-2.0, 6.0, 1.7), (-0.2, 0.0, 3.1), 62, (1000, 1250)),
        "photo": ((-9.5, -7.5, 1.6), (0.0, 0.0, 3.0), 40, (1250, 1000)),
        "sea": ((-10.5, -10.0, 1.7), (0.0, 0.0, 3.2), 36, (1250, 1000)),
    }


def sheet_row(ids, offsets):
    pass


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = [int(a) for a in args if a.isdigit()]
    datas = {}
    for i in range(len(LG.TOWERS)):
        g = model(i)
        data = g.arrays(LG.SAND)
        datas[i] = data
        export(i, data)
        print("TOWER", i + 1, LG.TOWERS[i][1], LG.TOWERS[i][5], g.tris(), "triangles")
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render" and not a.isdigit()]
    samples = 48
    for w in wanted:
        night = w.startswith("night")
        parts = w.replace("night_", "").split("_")
        # forms: front_08, three_08, night_front_08, row (all towers along the beach), pair_a_b
        if parts[0] in ("front", "three", "left", "back", "stand", "photo", "sea") and len(parts) == 2:
            i = int(parts[1]) - 1
            clear_scene()
            beach(night)
            add_geo(datas[i])
            # the sand is at LG.SAND: the model's z is already shifted, so the tower stands on it
            camera(*tower_views(i)[parts[0]])
            render(w, samples)
        elif parts[0] == "row":
            # the whole beach at a glance: every tower in a line, 14 m apart, seen from the sea
            clear_scene()
            beach(night)
            for i, d in datas.items():
                add_geo(d, (i * 14.0 - 7.0 * (len(datas) - 1), 0.0), tag="_%d" % i)
            camera((0.0, 150.0, 40.0), (0.0, 0.0, 3.0), 38, (2000, 700))
            render(w, samples)
    clear_scene()
    beach(False)
    for i, d in datas.items():
        add_geo(d, (i * 10.0, 0.0), tag="_%d" % i)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "lifeguard.blend"))


main()
