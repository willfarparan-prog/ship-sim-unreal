"""Channel markers, beacons, sea buoys and a lighthouse, as small glb models.

  Tools/roads/.venv/bin/python -I Tools/navaids/models.py

(any Python 3 with numpy works; the PK25 part also needs Pillow.) Writes

  Tools/navaids/models/SM_Nav*.glb   the generated markers (kept in git), for
                                     Tools/unreal/setup.py (SHIPSIM_STEPS=navaids)
  Tools/navaids/pk25/build/          the PK25 buoy, if its FBX is in
                                     Tools/navaids/pk25/ (not kept in git: it
                                     is someone else's model): the mesh as glb
                                     and its textures, with a green twin of the
                                     red paint

Every model stands at real size with z = 0 at mean water level (the pivot),
z up; dayboards face +-x. The generated ones are painted by vertex colour
(sRGB below, written linear) so one material (M_NavPaint) draws them all; a
corner with alpha 0 is a lamp's lens, which M_NavPaint can light up.
"""
import io
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "models")
PK25 = os.path.join(HERE, "pk25")


# --- Colours ------------------------------------------------------------------

def lin(c):
    return [((x / 255 + 0.055) / 1.055) ** 2.4 if x > 10 else x / 255 / 12.92 for x in c]


RED = (180, 30, 26)
GREEN = (30, 110, 60)          # a US-chart buoy green (the PK25 twin too)
WHITE = (236, 236, 230)
BLACK = (22, 22, 22)
METAL = (70, 72, 76)
TIMBER = (108, 94, 78)
YELLOW = (236, 190, 22)
ANTIFOUL = (82, 26, 22)
SOLAR = (18, 28, 62)
CONCRETE = (170, 166, 156)
GLASS_RED = (255, 60, 50)       # lenses: what they glow
GLASS_GREEN = (60, 255, 110)
GLASS_WHITE = (255, 250, 225)
GLASS_YELLOW = (255, 210, 60)


# --- Triangles ------------------------------------------------------------------

class Mesh:
    """Triangles with a normal and a colour at each corner (z up, metres)."""

    def __init__(self):
        self.p, self.n, self.c = [], [], []

    def tri(self, a, b, c, colour, na=None, nb=None, nc=None, lamp=False):
        a, b, c = (np.asarray(v, float) for v in (a, b, c))
        flat = np.cross(b - a, c - a)
        length = np.linalg.norm(flat)
        if length < 1e-12:
            return
        flat /= length
        rgba = lin(colour) + [0.0 if lamp else 1.0]
        for v, n in ((a, na), (b, nb), (c, nc)):
            self.p.append(v)
            self.n.append(flat if n is None else np.asarray(n, float) / np.linalg.norm(n))
            self.c.append(rgba)

    def quad(self, a, b, c, d, colour, **kw):
        self.tri(a, b, c, colour, **kw)
        self.tri(a, c, d, colour, **kw)

    def frustum(self, z0, z1, r0, r1, colour, sides=16, caps=(True, True), at=(0, 0), lamp=False,
                stripes=None, phase=0.0):
        """A round section from z0 (radius r0) to z1 (r1); stripes: colours by side."""
        x, y = at
        slope = (r0 - r1) / max(z1 - z0, 1e-9)
        for i in range(sides):
            a0 = 2 * math.pi * i / sides + phase
            a1 = 2 * math.pi * (i + 1) / sides + phase
            c = stripes[i % len(stripes)] if stripes else colour
            p00 = (x + r0 * math.cos(a0), y + r0 * math.sin(a0), z0)
            p01 = (x + r0 * math.cos(a1), y + r0 * math.sin(a1), z0)
            p10 = (x + r1 * math.cos(a0), y + r1 * math.sin(a0), z1)
            p11 = (x + r1 * math.cos(a1), y + r1 * math.sin(a1), z1)
            n0 = (math.cos(a0), math.sin(a0), slope)
            n1 = (math.cos(a1), math.sin(a1), slope)
            if r0 > 1e-6:
                self.tri(p00, p01, p11, c, n0, n1, n1, lamp=lamp)
            if r1 > 1e-6:
                self.tri(p00, p11, p10, c, n0, n1, n0, lamp=lamp)
            if caps[0] and r0 > 1e-6:
                self.tri((x, y, z0), p01, p00, c if stripes else colour, lamp=lamp)
            if caps[1] and r1 > 1e-6:
                self.tri((x, y, z1), p10, p11, c if stripes else colour, lamp=lamp)

    def sphere(self, centre, r, colour, rings=8, sides=12):
        cx, cy, cz = centre

        def at(i, j):
            t = math.pi * i / rings
            f = 2 * math.pi * j / sides
            n = (math.sin(t) * math.cos(f), math.sin(t) * math.sin(f), math.cos(t))
            return (cx + r * n[0], cy + r * n[1], cz + r * n[2]), n

        for i in range(rings):
            for j in range(sides):
                (a, na), (b, nb), (c, nc), (d, nd) = at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)
                self.tri(a, b, c, colour, na, nb, nc)
                self.tri(a, c, d, colour, na, nc, nd)

    def box(self, centre, size, colour, axes=None, lamp=False):
        """A box; axes are its own x, y, z directions (unit vectors)."""
        ex, ey, ez = (np.eye(3) if axes is None else np.asarray(axes, float))
        c = np.asarray(centre, float)
        hx, hy, hz = (s / 2 for s in size)
        corner = lambda i, j, k: c + ex * hx * i + ey * hy * j + ez * hz * k
        for axis, (u, v) in ((0, (1, 2)), (1, (2, 0)), (2, (0, 1))):
            for s in (-1, 1):
                def pt(a, b):
                    ijk = [0, 0, 0]
                    ijk[axis], ijk[u], ijk[v] = s, a, b
                    return corner(*ijk)
                if s > 0:
                    self.quad(pt(-1, -1), pt(1, -1), pt(1, 1), pt(-1, 1), colour, lamp=lamp)
                else:
                    self.quad(pt(-1, -1), pt(-1, 1), pt(1, 1), pt(1, -1), colour, lamp=lamp)

    def slab(self, outline, x0, x1, colour, rim=True):
        """A flat convex shape in the y-z plane (outline anticlockwise seen from
        +x) between x = x0 and x1: faces toward -x and +x, and its edge."""
        k = len(outline)
        cy = sum(p[0] for p in outline) / k
        cz = sum(p[1] for p in outline) / k
        for i in range(k):
            (y0, z0), (y1, z1) = outline[i], outline[(i + 1) % k]
            self.tri((x1, cy, cz), (x1, y0, z0), (x1, y1, z1), colour)
            self.tri((x0, cy, cz), (x0, y1, z1), (x0, y0, z0), colour)
            if rim:
                self.quad((x0, y0, z0), (x0, y1, z1), (x1, y1, z1), (x1, y0, z0), colour)

    def count(self):
        return len(self.p) // 3


def inset(outline, d):
    """A convex outline (anticlockwise) moved in by d along every edge."""
    k = len(outline)
    lines = []
    for i in range(k):
        a, b = np.array(outline[i], float), np.array(outline[(i + 1) % k], float)
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([-t[1], t[0]])          # inward, for anticlockwise
        lines.append((a + n * d, t))
    out = []
    for i in range(k):
        (p, t), (q, s) = lines[i - 1], lines[i]
        m = np.array([t, -s]).T
        u = np.linalg.solve(m, q - p)
        out.append(tuple(p + t * u[0]))
    return out


# --- Parts ------------------------------------------------------------------------

PILE_R = 0.18          # a 0.35 m timber pile


def pile(m, top, colour=TIMBER, bottom=-1.0):
    m.frustum(bottom, top, PILE_R, PILE_R * 0.97, colour, sides=8, phase=math.pi / 8)
    # Two bolted bands where the board's frame is lagged on.
    for z in (top - 1.15, top - 0.15):
        m.frustum(z - 0.04, z + 0.04, PILE_R + 0.012, PILE_R + 0.012, METAL, sides=8, phase=math.pi / 8)


def dayboard(m, outline, colour, border=0.08):
    """A board facing +-x, on the pile's +x side: white reflective border, the
    colour on both faces."""
    x0 = PILE_R + 0.02
    x1 = x0 + 0.04
    m.slab(outline, x0, x1, WHITE)
    face = inset(outline, border)
    m.slab(face, x1, x1 + 0.006, colour, rim=False)
    m.slab(face, x0 - 0.006, x0, colour, rim=False)
    # The frame that holds it to the pile.
    zs = [p[1] for p in outline]
    back = x0 - 0.007
    m.box(((PILE_R - 0.01 + back) / 2, 0, (min(zs) + max(zs)) / 2), (back - PILE_R + 0.01, 0.08, max(zs) - min(zs) - 0.1), METAL)


def triangle(centre_z, side=1.2):
    h = side * math.sqrt(3) / 2
    base = centre_z - h / 3
    return [(side / 2, base), (0, base + h), (-side / 2, base)][::-1]


def square(centre_z, side=1.2):
    s = side / 2
    return [(s, centre_z - s), (s, centre_z + s), (-s, centre_z + s), (-s, centre_z - s)][::-1]


def diamond(centre_z, diagonal=1.27):
    d = diagonal / 2
    return [(d, centre_z), (0, centre_z + d), (-d, centre_z), (0, centre_z - d)][::-1]


def ccw(outline):
    """Anticlockwise in (y, z) seen from +x."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    return outline if area > 0 else outline[::-1]


def lantern(m, centre, lens, lens_h=0.30, r=0.15, at=(0, 0)):
    """A small marine lantern whose lens is centred at `centre`."""
    z0 = centre - lens_h / 2
    z1 = centre + lens_h / 2
    m.frustum(z0 - 0.10, z0, r, r, BLACK, sides=12, at=at)
    m.frustum(z0, z1, r * 0.86, r * 0.86, lens, sides=12, at=at, lamp=True, caps=(False, False))
    m.frustum(z1, z1 + 0.05, r, r * 0.6, BLACK, sides=12, at=at)
    m.frustum(z1 + 0.05, z1 + 0.16, 0.008, 0.004, METAL, sides=4, at=at, caps=(False, False))  # bird spike
    return z1 + 0.16


def light_on_pile(m, top, lens):
    """Post on the pile top, the lantern at 6.0 m and a solar panel."""
    m.frustum(top, top + 0.02, PILE_R + 0.02, PILE_R + 0.02, METAL, sides=8, phase=math.pi / 8)  # cap plate
    m.frustum(top + 0.02, 5.75, 0.05, 0.05, METAL, sides=8)
    peak = lantern(m, 6.0, lens)
    # The panel on an arm, tilted 30 degrees to the -x side (away from the board).
    m.box((-0.14, 0, 5.45), (0.22, 0.04, 0.04), METAL)
    tilt = math.radians(30)
    ex = (math.cos(tilt), 0, math.sin(tilt))
    ez = (-math.sin(tilt), 0, math.cos(tilt))
    m.box((-0.36, 0, 5.52), (0.42, 0.36, 0.03), SOLAR, axes=(ex, (0, 1, 0), ez))
    m.box((-0.36 - 0.02 * ez[0], 0, 5.52 - 0.02 * ez[2]), (0.44, 0.38, 0.012), METAL, axes=(ex, (0, 1, 0), ez))
    return peak


def hull(m, r, deck, stripes=None):
    """The float of a pillar buoy: antifouled below the water, a fender at the
    waterline, painted above, its deck at `deck`."""
    m.frustum(-1.0, -0.55, r * 0.55, r * 0.95, ANTIFOUL, sides=16, caps=(True, False))
    m.frustum(-0.55, -0.05, r * 0.95, r, ANTIFOUL, sides=16, caps=(False, False))
    m.frustum(-0.05, 0.12, r * 1.08, r * 1.08, BLACK, sides=16)      # rubber fender
    m.frustum(0.12, deck - 0.12, r, r, None, sides=16, caps=(False, False), stripes=stripes)
    m.frustum(deck - 0.12, deck, r, r * 0.8, None, sides=16, stripes=stripes)
    # Lifting eyes on the deck.
    for a in (0, math.pi):
        m.box((r * 0.7 * math.cos(a), r * 0.7 * math.sin(a), deck + 0.07), (0.05, 0.16, 0.14), METAL)


def pillar(m, z0, z1, r0, r1, stripes):
    m.frustum(z0, z1, r0, r1, None, sides=16, stripes=stripes)
    # A ring of white reflective tape near the top (US buoys carry it).
    m.frustum(z1 - 0.32, z1 - 0.22, r1 + 0.02 + (r0 - r1) * 0.32 / (z1 - z0),
              r1 + 0.02 + (r0 - r1) * 0.22 / (z1 - z0), WHITE, sides=16, caps=(False, False))
    m.frustum(z1, z1 + 0.06, r1 + 0.06, r1 + 0.06, BLACK, sides=16)      # lamp platform


# --- The models ----------------------------------------------------------------------

def daybeacon(colour, shape, light=None):
    m = Mesh()
    top = 5.0
    pile(m, top)
    dayboard(m, ccw(shape(4.4)), colour)
    lamp = None
    if light:
        light_on_pile(m, top, light)
        lamp = 6.0
    else:
        m.frustum(top, top + 0.02, PILE_R + 0.02, PILE_R + 0.02, METAL, sides=8, phase=math.pi / 8)
    return m, lamp


def yellow_beacon():
    m = Mesh()
    top = 5.0
    pile(m, top)
    dayboard(m, ccw(diamond(4.35)), YELLOW)
    light_on_pile(m, top, GLASS_YELLOW)
    return m, 6.0


def pillar_buoy(colour, topmark, lens):
    """A lateral pillar buoy about 3.5 m above the water."""
    m = Mesh()
    hull(m, 1.0, 0.65, stripes=[colour])
    pillar(m, 0.65, 2.6, 0.45, 0.28, [colour])
    lamp = 2.66 + 0.10 + 0.11
    lantern(m, lamp, lens, lens_h=0.22, r=0.13)
    m.frustum(lamp + 0.16, 3.2, 0.025, 0.025, METAL, sides=6, caps=(False, False))
    if topmark == "cone":
        m.frustum(3.15, 3.55, 0.25, 0.0, colour, sides=16)
    else:
        m.frustum(3.15, 3.5, 0.2, 0.2, colour, sides=16)
    return m, lamp


def safe_water():
    """A safe-water sea buoy: red and white vertical stripes, red ball."""
    m = Mesh()
    stripes = [RED, RED, WHITE, WHITE]
    hull(m, 1.2, 0.7, stripes=stripes)
    pillar(m, 0.7, 3.3, 0.6, 0.36, stripes)
    lamp = 3.6
    lantern(m, lamp, GLASS_WHITE, lens_h=0.24, r=0.14)
    m.frustum(lamp + 0.17, 3.98, 0.03, 0.03, METAL, sides=6, caps=(False, False))
    m.sphere((0, 0, 4.22), 0.28, RED)
    return m, lamp


def yellow_buoy():
    """A yellow special-mark pillar buoy, about 3 m, with an X topmark."""
    m = Mesh()
    hull(m, 0.9, 0.6, stripes=[YELLOW])
    pillar(m, 0.6, 2.15, 0.4, 0.25, [YELLOW])
    lamp = 2.21 + 0.10 + 0.10
    lantern(m, lamp, GLASS_YELLOW, lens_h=0.20, r=0.12)
    m.frustum(lamp + 0.15, 2.82, 0.025, 0.025, METAL, sides=6, caps=(False, False))
    for s in (1, -1):
        a = math.radians(45) * s
        ey = (0, math.cos(a), math.sin(a))
        ez = (0, -math.sin(a), math.cos(a))
        m.box((0, 0, 2.78), (0.05, 0.56, 0.08), YELLOW, axes=((1, 0, 0), ey, ez))
    return m, lamp


def lighthouse():
    """A white conical masonry tower (in the manner of Cape Florida's), black
    lantern room and gallery; the lamp at 30 m."""
    m = Mesh()
    # The footing: an octagonal plinth, down into the rock or the water.
    m.frustum(-2.0, 0.6, 4.6, 4.4, CONCRETE, sides=8, phase=math.pi / 8)
    m.frustum(0.6, 1.2, 4.0, 3.7, WHITE, sides=8, phase=math.pi / 8)
    m.frustum(1.2, 27.6, 3.45, 2.15, WHITE, sides=20, caps=(False, False))
    # The door and a staircase of windows up the tower, both sides.
    m.box((3.48, 0, 2.3), (0.12, 1.0, 2.0), BLACK)
    for i, z in enumerate((7.5, 12.5, 17.5, 22.5)):
        r = 3.45 - (3.45 - 2.15) * (z - 1.2) / 26.4
        a = math.pi * (0.5 + i)
        m.box((r * math.cos(a), r * math.sin(a), z), (0.6, 0.6, 1.0), BLACK,
              axes=((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))
    # The gallery: corbelled deck, railing of posts and a top rail.
    m.frustum(27.0, 27.6, 2.2, 2.9, BLACK, sides=20, caps=(False, False))
    m.frustum(27.6, 27.85, 2.9, 2.9, BLACK, sides=20)
    rail_r, posts = 2.8, 16
    for i in range(posts):
        a = 2 * math.pi * i / posts
        b = 2 * math.pi * (i + 1) / posts
        m.box((rail_r * math.cos(a), rail_r * math.sin(a), 28.4), (0.05, 0.05, 1.1), BLACK)
        mid = (a + b) / 2
        chord = 2 * rail_r * math.sin(math.pi / posts)
        axes = ((-math.sin(mid), math.cos(mid), 0), (math.cos(mid), math.sin(mid), 0), (0, 0, 1))
        rc = rail_r * math.cos(math.pi / posts)
        m.box((rc * math.cos(mid), rc * math.sin(mid), 28.95), (chord, 0.06, 0.05), BLACK, axes=axes)
        m.box((rc * math.cos(mid), rc * math.sin(mid), 28.4), (chord, 0.03, 0.03), BLACK, axes=axes)
    # The watch room, the lantern's glazing (it glows: the lamp is at 30.0 m)
    # behind black astragals, the roof, ventilator ball and lightning rod.
    m.frustum(27.85, 28.9, 1.75, 1.75, BLACK, sides=12)
    m.frustum(28.9, 31.1, 1.55, 1.55, GLASS_WHITE, sides=12, lamp=True, caps=(False, False))
    for i in range(12):
        a = 2 * math.pi * i / 12
        m.box((1.58 * math.cos(a), 1.58 * math.sin(a), 30.0), (0.07, 0.07, 2.2), BLACK)
    m.frustum(28.9, 28.96, 1.62, 1.62, BLACK, sides=12, caps=(False, False))
    m.frustum(31.04, 31.1, 1.62, 1.62, BLACK, sides=12, caps=(False, False))
    m.frustum(31.1, 31.2, 1.85, 1.85, BLACK, sides=12)
    m.frustum(31.2, 32.3, 1.85, 0.2, BLACK, sides=12, caps=(False, False))
    m.sphere((0, 0, 32.55), 0.3, BLACK, rings=6, sides=10)
    m.frustum(32.8, 33.6, 0.03, 0.01, METAL, sides=4, caps=(False, False))
    return m, 30.0


MODELS = {
    "SM_NavDaybeacon_Red": lambda: daybeacon(RED, triangle),
    "SM_NavDaybeacon_Green": lambda: daybeacon(GREEN, square),
    "SM_NavLightBeacon_Red": lambda: daybeacon(RED, triangle, GLASS_RED),
    "SM_NavLightBeacon_Green": lambda: daybeacon(GREEN, square, GLASS_GREEN),
    "SM_NavBeacon_Yellow": yellow_beacon,
    "SM_NavBuoy_Safe": safe_water,
    "SM_NavBuoy_Yellow": yellow_buoy,
    "SM_NavBuoy_RedPillar": lambda: pillar_buoy(RED, "cone", GLASS_RED),
    "SM_NavBuoy_GreenPillar": lambda: pillar_buoy(GREEN, "can", GLASS_GREEN),
    "SM_NavLighthouse": lighthouse,
}


# --- Writing glb ---------------------------------------------------------------------

def gltf(v):
    """z up (x, y, z) to glTF's y up, both right-handed."""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def write_glb(path, name, pos, nrm, uv=None, colour=None, material=None, images=()):
    """One mesh, one primitive, one material. pos/nrm in glTF axes."""
    blob = bytearray()
    views, accessors = [], []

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

    # Share corners that agree in everything.
    cols = [pos, nrm] + ([uv] if uv is not None else []) + ([colour] if colour is not None else [])
    corners = np.round(np.concatenate(cols, 1), 5)
    unique, index = np.unique(corners, axis=0, return_inverse=True)
    index = index.reshape(-1)
    attributes = {"POSITION": accessor(unique[:, 0:3].astype("<f4"), "VEC3", 5126, 34962, True)}
    n = unique[:, 3:6]
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    attributes["NORMAL"] = accessor(n.astype("<f4"), "VEC3", 5126, 34962)
    k = 6
    if uv is not None:
        attributes["TEXCOORD_0"] = accessor(unique[:, k:k + 2].astype("<f4"), "VEC2", 5126, 34962)
        k += 2
    if colour is not None:
        attributes["COLOR_0"] = accessor(unique[:, k:k + 4].astype("<f4"), "VEC4", 5126, 34962)
    prim = {"attributes": attributes, "indices": accessor(index.astype("<u4"), "SCALAR", 5125, 34963), "material": 0}
    doc = {"asset": {"version": "2.0", "generator": "Tools/navaids/models.py"}, "scene": 0,
           "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
           "meshes": [{"name": name, "primitives": [prim]}],
           "materials": [material or {"name": "M_NavPaint", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.6}}],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": 0}]}
    doc["buffers"][0]["byteLength"] = len(blob) + (-len(blob) % 4)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(blob)))
        out.write(struct.pack("<I4s", len(text), b"JSON") + text)
        out.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    return len(unique), len(index) // 3


def generated():
    os.makedirs(OUT, exist_ok=True)
    report = {}
    for name, make in MODELS.items():
        m, lamp = make()
        P = np.array(m.p)
        verts, tris = write_glb(os.path.join(OUT, name + ".glb"), name, gltf(P), gltf(np.array(m.n)),
                                colour=np.array(m.c))
        lo, hi = P.min(0), P.max(0)
        report[name] = dict(tris=tris, lamp=lamp, top=float(hi[2]))
        print("%-26s %5d tris %5d verts  x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f m  lamp %s  %5.1f kB" % (
            name, tris, verts, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2],
            "%.2f m" % lamp if lamp else "-", os.path.getsize(os.path.join(OUT, name + ".glb")) / 1e3))
    return report


# --- The PK25 buoy (not kept in git) -----------------------------------------------------

def recolour_green(base):
    """The red paint of a base-colour picture made buoy green; whites, greys,
    the black fender, metal and lamp left alone (masked by hue and saturation)."""
    rgb = base.astype(np.float32) / 255
    mx, mn = rgb.max(2), rgb.min(2)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # Hue distance from red (0 deg), in degrees.
    hue = np.degrees(np.arctan2(math.sqrt(3) * (g - b), 2 * r - g - b)) % 360
    off = np.minimum(hue, 360 - hue)
    weight = np.clip((sat - 0.25) / 0.2, 0, 1) * np.clip((40 - off) / 15, 0, 1) * np.clip((mx - 0.08) / 0.1, 0, 1)
    # Keep the paint's shading: brightness relative to the typical red.
    linear = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    lum = linear @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    paint = lum[weight > 0.9]
    typical = float(np.median(paint)) if paint.size else 0.15
    target = np.array(lin(GREEN), np.float32)
    green = target[None, None, :] * (lum / max(typical, 1e-4))[..., None]
    out = linear * (1 - weight[..., None]) + green * weight[..., None]
    out = np.clip(out, 0, 1)
    srgb = np.where(out > 0.0031308, 1.055 * out ** (1 / 2.4) - 0.055, out * 12.92)
    return (srgb * 255 + 0.5).astype(np.uint8), float((weight > 0.5).mean()), typical


def pk25():
    files = [f for f in os.listdir(PK25) if f.lower().endswith(".fbx")] if os.path.isdir(PK25) else []
    if not files:
        print("no PK25 FBX in %s: skipping it" % PK25)
        return None
    sys.path.insert(0, os.path.join(PROJECT, "Tools", "frickie"))
    import fbx
    from PIL import Image
    source = os.path.join(PK25, files[0])
    build = os.path.join(PK25, "build")
    os.makedirs(build, exist_ok=True)
    ver, root = fbx.load(source)
    pictures = {}
    for o in root.first("Objects").kids:
        if o.name == "Video" and o.first("Content") is not None:
            name = o.props[1].split("\x00")[0]
            for kind in ("BaseColor", "Normal", "Roughness", "Metallic"):
                if name.endswith("_" + kind):
                    pictures[kind] = o.first("Content").props[0]
    for kind, data in pictures.items():
        Image.open(io.BytesIO(data)).convert("RGB").save(os.path.join(build, "T_NavBuoy_PK25_%s.png" % kind))
    base = np.asarray(Image.open(io.BytesIO(pictures["BaseColor"])).convert("RGB"))
    green, share, typical = recolour_green(base)
    Image.fromarray(green).save(os.path.join(build, "T_NavBuoy_PK25_Green_BaseColor.png"))
    print("PK25 green: %.0f%% of the picture repainted (typical red luminance %.3f)" % (share * 100, typical))

    # The mesh: FBX y up (metres, its origin at the waterline) is glTF's frame already.
    _, settings, meshes = fbx.scene(source)
    unit = settings.get("UnitScaleFactor", [100.0])[0] / 100.0
    pos, nrm, uv = [], [], []
    for mesh in meshes:
        V = mesh["V"] * unit
        for verts, corners in mesh["faces"]:
            for k in range(1, len(verts) - 1):
                for v, c in ((verts[0], corners[0]), (verts[k], corners[k]), (verts[k + 1], corners[k + 1])):
                    pos.append(V[v])
                    nrm.append(mesh["nrm"][c])
                    u = mesh["uv"][c]
                    uv.append((u[0], 1 - u[1]))
    pos, nrm, uv = np.array(pos), np.array(nrm), np.array(uv)
    verts, tris = write_glb(os.path.join(build, "SM_NavBuoy_PK25.glb"), "SM_NavBuoy_PK25", pos, nrm, uv=uv,
                            material={"name": "M_NavBuoy_PK25", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.6}})
    # The lantern: the white lens at the top of the picture.
    cols = base[((uv[:, 1] % 1) * (base.shape[0] - 1)).astype(int),
                ((uv[:, 0] % 1) * (base.shape[1] - 1)).astype(int)]
    lens = (pos[:, 1] > pos[:, 1].max() - 0.4) & (cols.min(1) > 170)
    lamp = float((pos[lens, 1].min() + pos[lens, 1].max()) / 2) if lens.any() else None
    print("SM_NavBuoy_PK25: %d tris %d verts, y %.2f..%.2f m, lamp %s" % (
        tris, verts, pos[:, 1].min(), pos[:, 1].max(), "%.3f m" % lamp if lamp else "not found"))
    return dict(tris=tris, lamp=lamp, top=float(pos[:, 1].max()))


if __name__ == "__main__":
    generated()
    pk25()
