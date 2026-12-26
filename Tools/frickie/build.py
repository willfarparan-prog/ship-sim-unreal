"""Frickie's yacht: make her whole below the water and describe her to the sim.

  python3 Tools/frickie/build.py [path/to/yacht.zip]

Reads the model (default $SHIPSIM_ASSETS/Boats/frickies-yacht/source/yacht.zip), swaps its
flat bottom plate for a real one (keel, bulbous bow, skeg, bilge keels, twin
screws and rudders, fin stabilisers, bow thruster tunnels, bottom paint), and
writes
  Saved/Frickie/boat_frickie.glb    the model, for Tools/unreal/setup.py
                                    (SHIPSIM_STEPS=frickie)
  Content/Data/Extra/frickie.json   her figures, measured off that same shape

Needs numpy. The model itself is not kept in git.

Working coordinates are the model's own: metres, y up from the waterline the
paint is laid to, the bow toward -z, x to starboard. The sim wants y up from
the keel and z = 0 at the middle of the waterline: see sim().
"""
import json
import math
import os
import site
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(site.getusersitepackages())

import numpy as np

import fbx

PROJECT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(PROJECT, "Saved", "Frickie")
ZIP = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Boats", "frickies-yacht", "source", "yacht.zip")

ID = "frickie"
DRAUGHT = 3.9              # keel baseline below the waterline
BOW_WL, STERN_WL = -29.2, 39.4
L = STERN_WL - BOW_WL      # waterline length
MID = (STERN_WL + BOW_WL) / 2
BOOT = (0.15, 0.40)        # the white boot top, above the antifouling


def sim(p):
    """Model point to the sim's: y from the keel, z from mid waterline."""
    return np.array([p[0], p[1] + DRAUGHT, p[2] - MID])


# --- Materials ----------------------------------------------------------------

def paint(colour, metal=0.0, rough=0.5, glow=None):
    """A plain colour (given as sRGB 0..255; glTF wants linear)."""
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10 else c / 255 / 12.92 for c in colour]
    return dict(colour=lin, metal=metal, rough=rough, glow=glow)


NEW_MATS = {
    "fr_antifoul": paint((112, 34, 28), 0.0, 0.75),
    "fr_boot": paint((232, 234, 236), 0.0, 0.35),
    "fr_bronze": paint((178, 132, 72), 0.9, 0.34),
    "fr_steel": paint((150, 154, 158), 0.85, 0.3),
    "fr_dark": paint((14, 15, 17), 0.0, 0.85),
    # The lamp fittings glow as the browser's do (strength 3): Game/ShipBoat
    # finds them by that, and takes the blue ones for the underwater lights.
    "fr_lamp_red": paint((30, 30, 30), 0.05, 0.3, glow=[1, 0.023, 0.023]),
    "fr_lamp_green": paint((30, 30, 30), 0.05, 0.3, glow=[0.016, 1, 0.091]),
    "fr_lamp_white": paint((30, 30, 30), 0.05, 0.3, glow=[1, 1, 0.855]),
    "fr_lamp_blue": paint((30, 30, 30), 0.05, 0.3, glow=[0.05, 0.63, 1]),
}

# How the model's own materials should shine: (metal, rough, alpha, two sides).
SHINE = {
    "cj_boat_1": (0.05, 0.32, None, False),
    "cj_blue": (0.1, 0.3, None, False),
    "cj_chrome": (0.9, 0.2, None, False),
    "cj_brass": (0.9, 0.3, None, False),
    "cj_glass2cj_glass2_a": (0.5, 0.06, "BLEND", True),
    "cj_glass2_a": (0.4, 0.1, None, False),
    "cj_blinds_1cj_blinds_1_a": (0.0, 0.6, "MASK", True),
    "cj_leaf_cheesecj_leaf_cheese_a": (0.0, 0.8, "MASK", True),
    "bm_e2_yaughtflag": (0.0, 0.8, None, True),
}


# --- Triangles ----------------------------------------------------------------

class Model:
    """Triangles by material: each corner a position, a normal and a uv."""

    def __init__(self):
        self.mats = {}

    def tri(self, mat, p, n=None, uv=None):
        p = np.array(p, float)
        if n is None:
            f = np.cross(p[1] - p[0], p[2] - p[0])
            size = np.linalg.norm(f)
            if size < 1e-10:
                return
            n = np.array([f / size] * 3)
        if uv is None:
            uv = np.zeros((3, 2))
        self.mats.setdefault(mat, []).append((p, np.array(n, float), np.array(uv, float)))

    def facing(self, mat, a, b, c, out):
        """A flat triangle turned so that it faces the way `out` points."""
        a, b, c = np.array(a, float), np.array(b, float), np.array(c, float)
        if np.dot(np.cross(b - a, c - a), out) < 0:
            b, c = c, b
        self.tri(mat, [a, b, c])

    def grid(self, mat, P, out_from, smooth=True):
        """A surface of rows x columns of points, facing away from out_from(point)."""
        P = np.array(P, float)
        rows, cols = P.shape[:2]
        N = np.zeros_like(P)
        faces = []
        for i in range(rows - 1):
            for j in range(cols - 1):
                for ids in (((i, j), (i + 1, j), (i + 1, j + 1)), ((i, j), (i + 1, j + 1), (i, j + 1))):
                    a, b, c = (P[k] for k in ids)
                    f = np.cross(b - a, c - a)
                    if np.linalg.norm(f) < 1e-10:
                        continue
                    mid = (a + b + c) / 3
                    if np.dot(f, mid - out_from(mid)) < 0:
                        ids = (ids[0], ids[2], ids[1])
                        f = -f
                    faces.append(ids)
                    for k in ids:
                        N[k] += f
        N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-12
        for ids in faces:
            p = [P[k] for k in ids]
            self.tri(mat, p, [N[k] for k in ids] if smooth else None)

    def tube(self, mat, a, b, ra, rb=None, sides=14, caps=True):
        a, b = np.array(a, float), np.array(b, float)
        rb = ra if rb is None else rb
        d = b - a
        d /= np.linalg.norm(d)
        u = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        ring = [u * math.cos(t) + v * math.sin(t) for t in np.linspace(0, 2 * math.pi, sides + 1)]
        P = [[a + r * ra for r in ring], [b + r * rb for r in ring]]
        self.grid(mat, P, lambda m: a + d * np.dot(m - a, d))
        if caps:
            for end, r, way in ((a, ra, -d), (b, rb, d)):
                if r > 1e-3:
                    for i in range(sides):
                        self.facing(mat, end, end + ring[i] * r, end + ring[i + 1] * r, way)

    def foil(self, mat, root, tip, chord_dir, root_chord, tip_chord, root_thick, tip_thick, n=12):
        """A wing from root to tip (both at mid-chord), a symmetric section."""
        root, tip = np.array(root, float), np.array(tip, float)
        c = np.array(chord_dir, float)
        c /= np.linalg.norm(c)
        side = np.cross(tip - root, c)
        side /= np.linalg.norm(side)

        def section(at, chord, thick):
            pts = []
            xs = [(1 - math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]

            def half(x):
                return 5 * thick * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)

            for x in xs:
                pts.append(at + c * (x - 0.5) * chord + side * half(x))
            for x in reversed(xs[:-1]):
                pts.append(at + c * (x - 0.5) * chord - side * half(x))
            return pts

        A, B = section(root, root_chord, root_thick), section(tip, tip_chord, tip_thick)
        span = tip - root
        self.grid(mat, [A, B], lambda m: root + span * np.dot(m - root, span) / np.dot(span, span))
        for ring, at, way in ((A, root, -span), (B, tip, span)):
            for i in range(len(ring) - 1):
                self.facing(mat, at, ring[i], ring[i + 1], way)

    def box(self, mat, at, size):
        at, h = np.array(at, float), np.array(size, float) / 2
        for axis in range(3):
            for s in (-1, 1):
                o = [0, 0, 0]
                o[axis] = s
                u, v = (axis + 1) % 3, (axis + 2) % 3
                q = []
                for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = at.copy()
                    p[axis] += s * h[axis]
                    p[u] += du * h[u]
                    p[v] += dv * h[v]
                    q.append(p)
                self.facing(mat, q[0], q[1], q[2], o)
                self.facing(mat, q[0], q[2], q[3], o)


class Rays:
    """Where straight lines meet a set of triangles."""

    def __init__(self, tris):
        t = np.array(tris, float)
        self.a, self.e1, self.e2 = t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]

    def first(self, origin, way):
        o, d = np.array(origin, float), np.array(way, float)
        p = np.cross(d, self.e2)
        det = (self.e1 * p).sum(1)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = o - self.a
        u = (s * p).sum(1) * inv
        q = np.cross(s, self.e1)
        v = (q @ d) * inv
        t = (self.e2 * q).sum(1) * inv
        hit = ok & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7) & (t > 1e-6)
        return o + d * t[hit].min() if hit.any() else None


# --- The model as it comes ----------------------------------------------------

def unpack(path):
    """The FBX and its pictures, by plain file name, into the work folder."""
    src = os.path.join(WORK, "src")
    os.makedirs(src, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)
            if info.is_dir() or not name.lower().endswith((".fbx", ".png")):
                continue
            with open(os.path.join(src, name), "wb") as out:
                out.write(z.read(info))
    return src


def original(src):
    """Her triangles as the artist left them, less the flat bottom plate."""
    model_file = next(f for f in os.listdir(src) if f.lower().endswith(".fbx"))
    _, _, meshes = fbx.scene(os.path.join(src, model_file))
    pictures = {f.lower(): f for f in os.listdir(src) if f.lower().endswith(".png")}
    model, textures, plate = Model(), {}, []
    for m in meshes:
        for fi, (verts, corners) in enumerate(m["faces"]):
            mt = m["mats"][m["mat"][fi]]
            tex = next(iter(mt["tex"].values()), "").lower()
            key = tex[:-4] if tex.endswith(".png") else "fr_steel"
            if tex in pictures:
                textures[key] = os.path.join(src, pictures[tex])
            for k in range(1, len(verts) - 1):
                ids = (0, k, k + 1)
                p = np.array([m["V"][verts[j]] for j in ids])
                n = np.array([m["nrm"][corners[j]] for j in ids])
                uv = np.array([[m["uv"][corners[j]][0], 1 - m["uv"][corners[j]][1]] for j in ids])
                if key == "cj_blue" and p[:, 1].max() < -1.99:
                    plate.append(p)
                    continue
                model.tri(key, p, n, uv)
    return model, textures, np.array(plate)


# --- The new bottom -------------------------------------------------------------

def monotone(xs, ys):
    """A smooth curve through the points that never overshoots them."""
    xs, ys = np.array(xs, float), np.array(ys, float)
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.zeros_like(ys)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(ys) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def at(x):
        x = min(max(x, xs[0]), xs[-1])
        i = min(max(int(np.searchsorted(xs, x, "right")) - 1, 0), len(h) - 1)
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return float((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                     + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])

    return at


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


class Bottom:
    """The new underbody, hung from the edge the old flat plate left."""

    def __init__(self, plate):
        pts = plate.reshape(-1, 3)
        self.y0 = float(pts[:, 1].min())
        edge = {}
        for x, _, z in pts:
            if x >= -0.01:
                k = round(float(z), 3)
                edge[k] = max(edge.get(k, 0.0), float(x))
        self.zs = np.array(sorted(edge))
        self.bs = np.array([max(edge[z], 0.0) for z in self.zs])
        self.z0, self.z1 = float(self.zs[0]), float(self.zs[-1])
        # How far the keel hangs below the old plate, bow to stern: deep V
        # forward, full amidships, then a clean run up to clear the screws.
        self.depth = monotone([self.z0, -27, -24, -20, -15, -10, 5, 12, 18, 24, 29, 32, self.z1],
                              [0, 0.35, 0.95, 1.40, 1.65, 1.70, 1.70, 1.55, 1.05, 0.45, 0.10, 0, 0])

    def half(self, z):
        """Half breadth along the old plate's edge."""
        return float(np.interp(z, self.zs, self.bs))

    def y(self, z, t):
        """Height of the bottom at station z; t = 0 at the edge, 1 on the keel."""
        full = smooth(-24, -8, z)  # V sections forward, a round bilge aft of that
        vee = 0.35 * (1 - (1 - t) ** 2) + 0.65 * t
        round_ = 0.78 * (1 - (1 - t) ** 2.6) + 0.22 * t
        return self.y0 - self.depth(z) * (vee + (round_ - vee) * full)

    def point(self, z, t, side):
        return np.array([side * self.half(z) * (1 - t), self.y(z, t), z])

    def under(self, x, z):
        """Height of the bottom under (x, z)."""
        b = max(self.half(z), 1e-3)
        return self.y(z, min(max(1 - abs(x) / b, 0), 1))

    def build(self, model):
        stations = []
        for a, b in zip(self.zs[:-1], self.zs[1:]):
            n = max(1, int(math.ceil((b - a) / 1.4)))
            stations += list(np.linspace(a, b, n + 1)[:-1])
        stations.append(self.z1)
        across = [(i / 16) ** 1.35 for i in range(17)]
        for side in (1, -1):
            P = [[self.point(z, t, side) for t in across] for z in stations]
            model.grid("fr_antifoul", P, lambda m: np.array([0.0, 3.0, m[2]]))


def bulb(model):
    """A bulbous bow, running out ahead of the stem under water."""
    zs = [-31.7, -31.62, -31.4, -31.0, -30.3, -29.3, -28.2, -26.8, -25.2, -23.6]
    rs = [0.0, 0.24, 0.45, 0.66, 0.83, 0.90, 0.85, 0.70, 0.42, 0.0]
    ys = [-1.95, -1.95, -1.95, -1.96, -1.98, -2.03, -2.12, -2.28, -2.45, -2.6]
    ring = np.linspace(0, 2 * math.pi, 25)
    P = [[np.array([0.85 * r * math.cos(a), y + 1.05 * r * math.sin(a), z]) for a in ring] for z, r, y in zip(zs, rs, ys)]
    centre = monotone(zs, ys)
    model.grid("fr_antifoul", P, lambda m: np.array([0.0, centre(m[2]), m[2]]))


def skeg(model, hull):
    """The centreline keel and skeg that carry on aft as the bottom rises."""
    zs = list(np.linspace(-4, 27, 40))
    half = [0.24 * smooth(-4, 1, z) * (1 - 0.7 * smooth(21, 27, z)) + 0.02 for z in zs]
    low = [-3.80 if z <= 19 else -3.80 + (z - 19) / 8 * 1.5 for z in zs]
    top = [hull.y(z, 1) + 0.12 for z in zs]
    low = [min(a, t - 0.14) for a, t in zip(low, top)]
    for side in (1, -1):
        P = [[np.array([side * h, t, z]), np.array([side * h, a, z])] for z, h, a, t in zip(zs, half, low, top)]
        model.grid("fr_antifoul", P, lambda m: np.array([0.0, m[1], m[2]]), smooth=False)
    P = [[np.array([h, a, z]), np.array([-h, a, z])] for z, h, a in zip(zs, half, low)]
    model.grid("fr_antifoul", P, lambda m: m + np.array([0.0, 1.0, 0.0]), smooth=False)
    for end, way in ((0, -1), (-1, 1)):
        h, a, t, z = half[end], low[end], top[end], zs[end]
        model.facing("fr_antifoul", [h, t, z], [-h, t, z], [-h, a, z], [0, 0, way])
        model.facing("fr_antifoul", [h, t, z], [-h, a, z], [h, a, z], [0, 0, way])


def bilge_keels(model, hull):
    """A long thin fin on the turn of each bilge, against rolling."""
    t_at, deep = 0.17, 0.42
    zs = np.linspace(-9, 15, 33)
    for side in (1, -1):
        inner, outer = [], []
        for z in zs:
            p = hull.point(z, t_at, side)
            along = hull.point(z, t_at + 0.01, side) - hull.point(z, t_at - 0.01, side)
            out = np.array([side * abs(along[1]), -abs(along[0]), 0.0])
            out /= np.linalg.norm(out)
            taper = smooth(-9, -6, z) * (1 - smooth(12, 15, z))
            inner.append(p - out * 0.08)
            outer.append(p + out * (0.04 + deep * taper))
        for lift, way in ((0.04, 1), (-0.04, -1)):
            n = np.array([side * 0.7, 0.7, 0.0]) * way
            for i in range(len(zs) - 1):
                a, b, c, d = inner[i] + n * 0.04, outer[i] + n * 0.04, outer[i + 1] + n * 0.04, inner[i + 1] + n * 0.04
                model.facing("fr_antifoul", a, b, c, n)
                model.facing("fr_antifoul", a, c, d, n)
        for i in range(len(zs) - 1):
            n = np.array([side * 0.7, 0.7, 0.0]) * 0.04
            edge = outer[i] - inner[i]
            model.facing("fr_antifoul", outer[i] + n, outer[i] - n, outer[i + 1] - n, edge)
            model.facing("fr_antifoul", outer[i] + n, outer[i + 1] - n, outer[i + 1] + n, edge)


SCREW_X, SCREW_Y, SCREW_Z, SCREW_R = 3.0, -3.05, 31.0, 0.82


def screws(model, hull):
    for side in (1, -1):
        x = side * SCREW_X
        hub = np.array([x, SCREW_Y, SCREW_Z])
        # The shaft from where it leaves the hull, its boss, and the A-bracket.
        start = np.array([x, hull.under(x, 17.0) + 0.18, 17.0])
        model.tube("fr_steel", start, hub, 0.14)
        along = (hub - start) / np.linalg.norm(hub - start)
        model.tube("fr_antifoul", start - along * 0.5, start + along * 2.0, 0.34, 0.19)
        z = 29.3
        on_shaft = start + (hub - start) * ((z - start[2]) / (hub[2] - start[2]))
        for foot in (x - side * 0.75, x + side * 0.75):
            top = np.array([foot, hull.under(foot, z) + 0.12, z])
            model.foil("fr_steel", top, on_shaft, [0, 0, 1], 0.55, 0.42, 0.1, 0.09)
        model.tube("fr_steel", on_shaft - along * 0.35, on_shaft + along * 0.35, 0.24)
        # Five blades, the two screws handed opposite ways.
        model.tube("fr_bronze", hub - np.array([0, 0, 0.28]), hub + np.array([0, 0, 0.22]), 0.2)
        model.tube("fr_bronze", hub + np.array([0, 0, 0.22]), hub + np.array([0, 0, 0.6]), 0.19, 0.02)
        pitch = 1.5
        for blade in range(5):
            turn = blade * 2 * math.pi / 5
            for face in (1, -1):
                P = []
                for i in range(11):
                    k = i / 10
                    r = 0.16 + (SCREW_R - 0.16) * k
                    chord = 0.58 * math.sqrt(max(1 - ((k - 0.45) / 0.56) ** 2, 0.0)) + 0.02
                    phi = math.atan(pitch / (2 * math.pi * max(r, 0.3)))
                    row = []
                    for j in range(7):
                        u = (j / 6 - 0.5) * chord
                        thick = face * 0.03 * (1 - 0.6 * k) * (1 - (2 * j / 6 - 1) ** 2)
                        arc = (u * math.cos(phi) - thick * math.sin(phi)) / r
                        axial = u * math.sin(phi) + thick * math.cos(phi)
                        a = turn + arc
                        row.append(hub + np.array([side * r * math.cos(a), r * math.sin(a), axial]))
                    P.append(row)
                nz = np.array([0, 0, 1.0 * face])
                model.grid("fr_bronze", P, lambda m, nz=nz: m - nz)
        # The spade rudder in the screw's wash.
        zr = 33.1
        top = hull.under(x, zr)
        model.tube("fr_steel", [x, top + 0.3, zr - 0.2], [x, top - 0.25, zr - 0.2], 0.13)
        model.foil("fr_antifoul", [x, top - 0.1, zr], [x, -3.82, zr - 0.05], [0, 0, 1], 1.65, 1.35, 0.25, 0.18)


def fins(model, hull):
    """The stabiliser fins, out and down from the bilge amidships."""
    z, t = 1.5, 0.12
    for side in (1, -1):
        p = hull.point(z, t, side)
        along = hull.point(z, t + 0.01, side) - hull.point(z, t - 0.01, side)
        out = np.array([side * abs(along[1]), -abs(along[0]), 0.0])
        out /= np.linalg.norm(out)
        model.tube("fr_antifoul", p - out * 0.25, p + out * 0.1, 0.62, 0.5, sides=20)
        model.foil("fr_antifoul", p, p + out * 1.75, [0, 0, 1], 2.3, 1.5, 0.26, 0.14)


def thrusters(model, hull_rays):
    """The bow thruster's tunnel mouths, a ring and bars on each side."""
    z0, y0, r = -21.5, -1.34, 0.5

    def on_hull(side, dz, dy, out):
        hit = hull_rays.first([side * 30, y0 + dy, z0 + dz], [-side, 0, 0])
        return hit + np.array([side * out, 0, 0])

    ring = np.linspace(0, 2 * math.pi, 29)
    for side in (1, -1):
        way = [side, 0, 0]
        circles = [[on_hull(side, k * r * math.cos(a), k * r * math.sin(a), out) for a in ring]
                   for k, out in ((0.001, 0.025), (0.5, 0.025), (1.0, 0.025), (1.18, 0.04))]
        for i, mat in ((0, "fr_dark"), (1, "fr_dark"), (2, "fr_steel")):
            for j in range(len(ring) - 1):
                a, b = circles[i], circles[i + 1]
                model.facing(mat, a[j], b[j], b[j + 1], way)
                model.facing(mat, a[j], b[j + 1], a[j + 1], way)
        for dy in (-0.22, 0.02, 0.26):
            w = math.sqrt(r * r - dy * dy)
            ends = [-w, -w / 3, w / 3, w]
            for a, b in zip(ends[:-1], ends[1:]):
                q = [on_hull(side, a, dy - 0.035, 0.06), on_hull(side, b, dy - 0.035, 0.06),
                     on_hull(side, b, dy + 0.035, 0.06), on_hull(side, a, dy + 0.035, 0.06)]
                model.facing("fr_steel", q[0], q[1], q[2], way)
                model.facing("fr_steel", q[0], q[2], q[3], way)


def underwater_lamps(model, hull_rays):
    """Blue lights in the transom, under water."""
    for x in (-5.2, -2.2, 2.2, 5.2):
        y, r = -0.34, 0.19
        ring = np.linspace(0, 2 * math.pi, 15)

        def at(dx, dy):
            hit = hull_rays.first([x + dx, y + dy, 70], [0, 0, -1])
            return hit + np.array([0, 0, 0.05])

        centre = at(0, 0)
        for a, b in zip(ring[:-1], ring[1:]):
            model.facing("fr_lamp_blue", centre, at(r * math.cos(a), r * math.sin(a)), at(r * math.cos(b), r * math.sin(b)), [0, 0, 1])


def nav_lamps(model, rays):
    """The four navigation lamps; returns them as the sim lists them."""
    out = []

    def lamp(mat, colour, arc, at):
        model.box(mat, at, (0.22, 0.26, 0.22))
        s = sim(at)
        out.append({"x": float(s[0]), "y": float(s[1]), "z": float(s[2]), "colour": colour, "arc": arc})

    for side, mat, colour, arc in ((-1, "fr_lamp_red", "red", "port"), (1, "fr_lamp_green", "green", "starboard")):
        hit = rays.first([side * 30, 10.9, -3.0], [-side, 0, 0])
        lamp(mat, colour, arc, hit + np.array([side * 0.15, 0, 0]))
    hit = rays.first([0.05, 8.4, 70], [0, 0, -1])
    lamp("fr_lamp_white", "white", "stern", hit + np.array([-0.05, 0, 0.15]))
    hit = rays.first([0.02, 19.6, -60], [0, 0, 1])
    lamp("fr_lamp_white", "white", "masthead", hit + np.array([-0.02, 0, -0.15]))
    return out


# --- Paint --------------------------------------------------------------------

def split(tri, level):
    """Cut a triangle at height `level` into (below, above) triangles."""
    p, n, uv = tri
    out = ([], [])
    for above in (0, 1):
        poly = []
        for i in range(3):
            j = (i + 1) % 3
            di, dj = p[i][1] - level, p[j][1] - level
            if (di >= 0) == bool(above):
                poly.append((p[i], n[i], uv[i]))
            if (di >= 0) != (dj >= 0):
                t = di / (di - dj)
                poly.append((p[i] + (p[j] - p[i]) * t, n[i] + (n[j] - n[i]) * t, uv[i] + (uv[j] - uv[i]) * t))
        for k in range(1, len(poly) - 1):
            a, b, c = poly[0], poly[k], poly[k + 1]
            q = np.array([a[0], b[0], c[0]])
            if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) > 1e-8:
                out[above].append((q, np.array([a[1], b[1], c[1]]), np.array([a[2], b[2], c[2]])))
    return out


def bottom_paint(model):
    """Antifouling and a boot top over the blue below the waterline."""
    blue = model.mats.pop("cj_blue")
    for tri in blue:
        under, rest = split(tri, BOOT[0])
        model.mats.setdefault("fr_antifoul", []).extend(under)
        for t in rest:
            boot, above = split(t, BOOT[1])
            model.mats.setdefault("fr_boot", []).extend(boot)
            model.mats.setdefault("cj_blue", []).extend(above)


# --- Writing the model ----------------------------------------------------------

def write_glb(path, model, textures):
    """One glb, axes as Tools/export/models-page.js turns them: x = ahead."""
    blob = bytearray()
    views, accessors, materials, prims, images, texs = [], [], [], [], [], []

    def view(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target:
            v["target"] = target
        blob.extend(data)
        views.append(v)
        return len(views) - 1

    def accessor(arr, kind, ctype, target, bounds=False):
        a = {"bufferView": view(arr.tobytes(), target), "componentType": ctype, "count": len(arr), "type": kind}
        if bounds:
            a["min"], a["max"] = [float(x) for x in arr.min(0)], [float(x) for x in arr.max(0)]
        accessors.append(a)
        return len(accessors) - 1

    for index, (key, tris) in enumerate(sorted(model.mats.items())):
        mat = {"name": "boat_%s_m%d" % (ID, index)}
        if key in NEW_MATS:
            m = NEW_MATS[key]
            mat["pbrMetallicRoughness"] = {"baseColorFactor": m["colour"] + [1], "metallicFactor": m["metal"],
                                           "roughnessFactor": m["rough"]}
            if m["glow"]:
                mat["emissiveFactor"] = m["glow"]
                mat["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": 3}}
            mat["doubleSided"] = False
        else:
            metal, rough, alpha, two = SHINE.get(key, (0.0, 0.6, None, False))
            pbr = {"metallicFactor": metal, "roughnessFactor": rough}
            if key in textures:
                images.append({"bufferView": view(open(textures[key], "rb").read()), "mimeType": "image/png",
                               "name": "T_%s_%s" % (ID, key)})
                texs.append({"source": len(images) - 1, "sampler": 0, "name": "T_%s_%s" % (ID, key)})
                pbr["baseColorTexture"] = {"index": len(texs) - 1}
            mat["pbrMetallicRoughness"] = pbr
            mat["doubleSided"] = two
            if alpha:
                mat["alphaMode"] = alpha
        materials.append(mat)

        seen, pos, nrm, uvs, idx = {}, [], [], [], []
        for p, n, uv in tris:
            for k in range(3):
                s = sim(p[k])
                P = (-s[2], s[1], s[0])
                N = n[k] / (np.linalg.norm(n[k]) + 1e-12)
                N = (-N[2], N[1], N[0])
                corner = tuple(np.round(np.concatenate([P, N, uv[k]]), 4))
                if corner not in seen:
                    seen[corner] = len(pos)
                    pos.append(P)
                    nrm.append(N)
                    uvs.append(uv[k])
                idx.append(seen[corner])
        prims.append({"attributes": {"POSITION": accessor(np.array(pos, "<f4"), "VEC3", 5126, 34962, True),
                                     "NORMAL": accessor(np.array(nrm, "<f4"), "VEC3", 5126, 34962),
                                     "TEXCOORD_0": accessor(np.array(uvs, "<f4"), "VEC2", 5126, 34962)},
                      "indices": accessor(np.array(idx, "<u4"), "SCALAR", 5125, 34963), "material": index})

    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"name": "boat_" + ID, "mesh": 0}], "meshes": [{"name": "boat_" + ID, "primitives": prims}],
           "materials": materials, "textures": texs, "images": images,
           "samplers": [{"wrapS": 10497, "wrapT": 10497}], "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}], "extensionsUsed": ["KHR_materials_emissive_strength"]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(blob)))
        out.write(struct.pack("<I4s", len(text), b"JSON") + text)
        out.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


# --- What the sim needs to know ---------------------------------------------------

MAIN_DECK = 6.0 + DRAUGHT      # sim heights
PLATFORM = 2.5 + DRAUGHT       # the swim platform right aft
PLATFORM_S = 0.94
HOUSES = [  # watertight superstructure: half width, z from and to, base, top
    dict(x=5.6, z0=-23.5, z1=14.0, base=None, top=9.1 + DRAUGHT, rows=8),
    dict(x=4.0, z0=-8.0, z1=8.0, base=9.1 + DRAUGHT, top=11.8 + DRAUGHT, rows=4),
]


def figures(hull_rays, side_rays, model, lamps):
    """Pillars, waterline, deck and the rest, as Tools/export/boats.mjs writes them."""
    T = DRAUGHT

    def zof(s):
        return -L / 2 + s * L                       # sim z

    def model_z(s):
        return zof(s) + MID

    def breadth(s, y):
        """Half breadth at sim height y."""
        z = min(max(model_z(s), -37.5), STERN_WL - 0.05)
        hit = side_rays.first([40, y - T, z], [-1, 0, 0])
        return max(float(hit[0]), 0.0) if hit is not None else 0.0

    def keel(s):
        z = min(max(model_z(s), -31.5), STERN_WL - 0.05)
        hit = hull_rays.first([0.01, -30, z], [0, 1, 0])
        return float(hit[1]) + T if hit is not None else T

    def bottom(x, s):
        hit = hull_rays.first([x if abs(x) > 0.01 else 0.01, -30, model_z(s)], [0, 1, 0])
        return float(hit[1]) + T if hit is not None else T

    def deck(s):
        return MAIN_DECK + (PLATFORM - MAIN_DECK) * smooth(PLATFORM_S - 0.01, PLATFORM_S + 0.01, s)

    def half_deck(s):
        # The widest of a few heights: her sides are cut away in places.
        top = min(deck(s), MAIN_DECK) - 0.4
        return max(breadth(s, top), breadth(s, top - 1.1), breadth(s, T + 1.2))

    def in_house(x, z):
        for h in HOUSES:
            if h["base"] is None and h["z0"] < z < h["z1"] and abs(x) < h["x"]:
                return True
        return False

    # Buoyancy columns under the hull, then up the deckhouses.
    pillars = []
    nz, nx = 18, 4
    for k in range(nz):
        s = (k + 0.5) / nz
        half = max(breadth(s, T), 0.05)
        dx = 2 * half / nx
        for j in range(nx):
            x = -half + (j + 0.5) * dx
            y = bottom(x * 0.995, s)
            capped = in_house(x, zof(s)) or s > PLATFORM_S
            pillars.append({"x": x, "y": y, "z": zof(s), "area": dx * L / nz, "top": deck(s), "house": False, "capped": capped})
    columns = list(pillars)
    # Her flare: at each station, the section from the columns' side (her
    # breadth at the waterline) out to her side, up to the main deck (the sim
    # mirrors it to port). Above the water she is wider than the columns.
    flare = []
    for k in range(nz):
        s = (k + 0.5) / nz
        half = max(breadth(s, T), 0.05)
        top = min(deck(s), MAIN_DECK) - 0.1
        if top - T < 0.1:
            continue
        curve = [[half, T]] + [[max(breadth(s, T + (top - T) * t), half), T + (top - T) * t] for t in (1 / 3, 2 / 3, 1)]
        if curve[-1][0] - half >= max(0.02, 0.01 * curve[-1][0]):
            flare.append({"z": zof(s), "dz": L / nz, "pts": [[round(x, 4), round(y, 4)] for x, y in curve]})
    for h in HOUSES:
        dz = (h["z1"] - h["z0"]) / h["rows"]
        for k in range(h["rows"]):
            z = h["z0"] + (k + 0.5) * dz
            dx = 2 * h["x"] / 4
            for j in range(4):
                x = -h["x"] + (j + 0.5) * dx
                y = h["base"] if h["base"] is not None else MAIN_DECK
                pillars.append({"x": x, "y": y, "z": z, "area": dx * dz, "top": h["top"], "house": True, "capped": True})

    # Weight and balance, to set the height of the centre of gravity for a GM
    # of 2 m: stiff enough for a 70 m yacht without snapping back.
    vol = sum(p["area"] * (T - p["y"]) for p in columns if p["y"] < T)
    kb = sum(p["area"] * (T - p["y"]) * (T + p["y"]) / 2 for p in columns if p["y"] < T) / vol
    inertia = 0.0
    for k in range(nz):
        row = columns[k * nx:(k + 1) * nx]
        for p in row:
            if p["y"] < T:
                inertia += p["area"] * p["x"] ** 2
    gm = 2.0
    kg = round(kb + inertia / vol - gm, 2)
    lcb = sum(p["area"] * (T - p["y"]) * p["z"] for p in columns if p["y"] < T) / vol
    # The lamps are listed from the centre of gravity (Game/ShipLights), not the keel.
    lamps = [dict(lamp, y=lamp["y"] - kg, z=lamp["z"] - lcb) for lamp in lamps]

    def points(n):
        out = []
        for k in range(n + 1):
            s = k / n
            w = breadth(s, T)
            if w < 0.05:
                out.append({"x": 0, "y": T, "z": zof(s)})
            else:
                out += [{"x": w, "y": T, "z": zof(s)}, {"x": -w, "y": T, "z": zof(s)}]
        return out

    n_fender = max(12, round(L / 1.0))
    fittings = []
    for name, s, side in (("bow", 0.015, 0), ("stern", 0.985, 0), ("fwdPort", 0.12, -1), ("fwdStbd", 0.12, 1),
                          ("midPort", 0.5, -1), ("midStbd", 0.5, 1), ("aftPort", 0.88, -1), ("aftStbd", 0.88, 1)):
        fittings.append([name, side * half_deck(s) * 0.92, deck(s), zof(s)])

    # Water on deck (the browser's sim/deck-water.js): cells and gunwale points.
    def bulwark(s):
        return 1.0 if s <= PLATFORM_S else 0.0

    def gunwale(s):
        return deck(s) + (bulwark(s) - 0.05 if bulwark(s) > 0 else 0)

    cells, capacity = [], 0.0
    ns = max(16, min(48, round(L / 1.2)))
    for i in range(ns):
        s0, s1 = 0.01 + 0.98 * i / ns, 0.01 + 0.98 * (i + 1) / ns
        sc = (s0 + s1) / 2
        hw = half_deck(sc)
        if hw < 0.2:
            continue
        for j in range(8):
            xc = (-1 + (2 * j + 1) / 8) * hw
            if in_house(xc, zof(sc)):
                continue
            area = (s1 - s0) * L * 2 * hw / 8
            cells.append([xc, zof(sc), deck(sc), area, 5 if sc < PLATFORM_S else 0.6])
            capacity += area * max(gunwale(sc) - deck(sc), 0.05)
    edges = []
    ne = max(12, min(40, round(L / 2)))
    for side in (-1, 1):
        for i in range(ne):
            s = (i + 0.5) / ne
            hw = half_deck(s)
            if hw < 0.1 or in_house(side * hw * 0.97, zof(s)):
                continue
            length = L / ne
            edges.append([side * hw, gunwale(s), zof(s), length, deck(s), 0.07 * length if bulwark(s) > 0 else 0])
    hwt = half_deck(1.0)
    if hwt > 0.3:
        for k in range(6):
            x = -hwt + (k + 0.5) * 2 * hwt / 6
            edges.append([x, gunwale(1.0), L / 2, 2 * hwt / 6, deck(1.0), 0])

    every = np.array([sim(p) for tris in model.mats.values() for t in tris for p in t[0]])
    beam = round(2 * max(breadth(s, T) for s in np.linspace(0.3, 0.9, 13)), 1)

    # The flybridge, open to the sky, under the mast: the superyacht's helm
    # (her consoles and screens) is set down there.
    eye = sim([0, 13.65, -1.8])
    yacht_eye = np.array([0, 8.9, -4.85])  # Content/Data/cockpits.json
    shift = eye - yacht_eye

    boat = {
        "id": ID, "name": "Frickie's yacht",
        "blurb": "%.0f m motor yacht · twin screws · 18 kt" % (every[:, 2].max() - every[:, 2].min()),
        "L": round(L, 2), "B": beam, "T": T, "deckBow": MAIN_DECK,
        "physics": {
            "KG": kg, "kRoll": 0.4, "kPitch": 0.26, "kYaw": 0.26,
            "bilgeKeels": {"area": 8.0, "r": round(math.hypot(6.9, kg - 1.2), 2), "cd": 5},
            "fins": {"area": 3.5, "arm": 7.4, "maxAngle": 25, "rate": 35, "zeroSpeed": 2, "damping": 0.3, "hold": 0.4},
            "topSpeedKts": 18, "bollardPull": 850000, "steering": "rudder", "maxSteer": 30, "steerRate": 8,
            "rudderArea": 4.5, "engineLag": 4,
            "prop": [0, SCREW_Y + T, SCREW_Z - MID], "rudder": [0, -2.9 + T, 33.1 - MID],
        },
        "profile": {"top": float(every[:, 1].max()), "minZ": float(every[:, 2].min()), "maxZ": float(every[:, 2].max())},
        "pillars": pillars,
        "flare": flare,
        "waterline": points(max(8, round(L / 12))),
        "fenderPoints": points(n_fender),
        "fenderStep": L / n_fender,
        "fittings": fittings,
        "deck": {"capacity": capacity, "cells": cells, "edges": edges},
        "systems": {"engines": ["Port", "Stbd"], "engineSep": SCREW_X, "maxRpm": 1800, "idleRpm": 500, "startTime": 4,
                    "fuel": {"litres": 220000, "burnFull": 1600}, "control": "rudder",
                    "bowThruster": {"force": 75000, "at": 0.11}, "horn": {"f": 190, "name": "horn"},
                    "anchor": {"maxDepth": 90, "chain": 220}},
        "eye": [float(v) for v in eye],
        "chase": {"dist": 135, "height": 0.24, "target": 10},
        # Off Government Cut, a quarter mile south of the superyacht.
        "spawn": {"x": -1000, "z": 330, "heading": 95},
    }

    # The water against her sides (the browser's water/bowwave.js setup).
    NS, S_END, DY = 32, 0.94, 0.1

    def s_at(i):
        return 0.004 + (i / NS) ** 1.7 * (S_END - 0.004)

    skip = {"cj_black", "cj_bumper", "cj_pink_rope", "fr_lamp_blue"}  # fenders and their lines
    verts = np.array([sim(p) for key, tris in model.mats.items() if key not in skip for t in tris for p in t[0]])
    y0, nb = T - 2, round(5 / DY)
    stations = []
    for i in range(NS + 1):
        s = s_at(i)
        z = zof(s)
        reach = max(0.6 * max(s_at(min(i + 1, NS)) - s, s - s_at(max(i - 1, 0))) * L, 0.3)
        near = verts[np.abs(verts[:, 2] - z) < reach]
        prof = np.zeros(nb)
        bins = np.floor((near[:, 1] - y0) / DY + 0.5).astype(int)
        for b, ax in zip(bins, np.abs(near[:, 0])):
            if 0 <= b < nb and ax > prof[b]:
                prof[b] = ax
        prof = [max(prof[max(0, b - 3):min(nb - 1, b + 3) + 1]) for b in range(nb)]
        k, d = keel(s), deck(s)
        sec = [0.0, k]
        widest = 0.0
        for j in range(1, 31):
            y = k + (d - 0.05 - k) * (j / 30) ** 1.4
            widest = max(widest, breadth(s, y))
            sec += [round(widest, 4), round(y, 4)]
        ds = 0.01
        dhw = (half_deck(min(s + ds, 1)) - half_deck(max(s - ds, 0))) / (2 * ds * L)
        stations.append({"s": s, "z": z, "w": half_deck(s), "keel": k, "deck": d, "dhw": dhw, "sec": sec,
                         "profY0": y0, "prof": [round(float(v), 4) for v in prof]})
    s0 = 0.0
    while s0 < 0.5 and breadth(s0, T) <= 0.002 * L:
        s0 += 0.005
    entrance = math.atan2(max(breadth(s0 + 0.04, T) - breadth(s0, T), 0), 0.04 * L)

    extra = {
        "boat": boat,
        "bowwave": {"boats": [{"id": ID, "entrance": entrance,
                               "wake": {"width": 14, "life": 60, "spread": 0.08, "interval": 0.3}, "stations": stations}]},
        "lights": lamps,
        "cockpit": {"like": "yacht", "shift": [float(v) for v in shift]},
    }
    note = {"displacement_t": round(vol * 1.025), "KB": round(kb, 2), "BM": round(inertia / vol, 2), "KG": kg, "GM": gm,
            "L": boat["L"], "B": beam, "T": T}
    return extra, note


# --- The whole job --------------------------------------------------------------

def assemble(zip_path):
    src = unpack(zip_path)
    model, textures, plate = original(src)
    if len(plate) == 0:
        raise SystemExit("this is not the yacht the tool was written for: no flat bottom plate found")
    hull = Bottom(plate)
    hull.build(model)
    # The hull's own skin, for measuring: before anything hangs off it.
    skin = [t[0] for key in ("cj_blue", "fr_antifoul") for t in model.mats.get(key, [])]
    hull_rays = Rays(skin)
    side_rays = Rays(skin + [t[0] for t in model.mats["cj_boat_1"]])
    all_rays = Rays([t[0] for tris in model.mats.values() for t in tris])

    bulb(model)
    skeg(model, hull)
    bilge_keels(model, hull)
    screws(model, hull)
    fins(model, hull)
    thrusters(model, hull_rays)
    underwater_lamps(model, hull_rays)
    lamps = nav_lamps(model, all_rays)
    extra, note = figures(hull_rays, side_rays, model, lamps)
    bottom_paint(model)
    return model, textures, extra, note


def main():
    zip_path = sys.argv[1] if len(sys.argv) > 1 else ZIP
    model, textures, extra, note = assemble(zip_path)
    os.makedirs(WORK, exist_ok=True)
    glb = os.path.join(WORK, "boat_%s.glb" % ID)
    write_glb(glb, model, textures)
    out = os.path.join(PROJECT, "Content", "Data", "Extra", ID + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(extra, f, separators=(",", ":"))
    tris = sum(len(t) for t in model.mats.values())
    print("%s: %d triangles, %d materials, %.1f MB" % (glb, tris, len(model.mats), os.path.getsize(glb) / 1e6))
    print("%s: %.0f KB" % (out, os.path.getsize(out) / 1024))
    print(note)


if __name__ == "__main__":
    main()
