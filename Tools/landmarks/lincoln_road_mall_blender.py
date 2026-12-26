"""Models Lincoln Road Mall (lincoln_road_mall.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/lincoln_road_mall_blender.py [-- --render day night street ...]

Writes models/lincoln_road_mall_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/lincoln_road_mall/ (and lincoln_road_mall.blend there, to look round it).

What it builds: the terrazzo paving of eight blocks (rose and grey fields, sidewalk bands, zebra
centre walks, zebra crossings), 70 planting beds with curbs and shrubs, 14 pools, Lapidus's white
shelters, lamp posts and cafe terraces. The palms are the game's own mesh, placed from
lincoln_road_mall.palms(); the previews show stand-ins.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lincoln_road_mall as LN  # noqa: E402
import lincoln_road_mall_osm as OSM  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "lincoln_road_mall")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1960)
Z = np.array([0.0, 0.0, 1.0])
W, D = LN.W, LN.D


# --- Triangle store ---------------------------------------------------------------------
class Geo:
    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def _push(self, kind, p, nn, rgb, alpha, uvs):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(nn[k])
            e[2].append(rgb + [alpha])
            e[3].append(uvs[k])

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, ns=None, uv=None):
        """A quad facing `want`; ns = optional smooth normals per point."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        idx = [0, 1, 2, 3]
        if np.dot(n, want) < 0:
            idx = [3, 2, 1, 0]
            n = -n
        p = [p[k] for k in idx]
        nn = [np.asarray(ns[k], float) for k in idx] if ns is not None else [n] * 4
        if uv is not None:
            uvs = [uv[k] for k in idx]
        elif abs(n[2]) > 0.7:
            uvs = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uvs = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        self._push(kind, [p[0], p[1], p[2]], [nn[0], nn[1], nn[2]], rgb, alpha, [uvs[0], uvs[1], uvs[2]])
        self._push(kind, [p[0], p[2], p[3]], [nn[0], nn[2], nn[3]], rgb, alpha, [uvs[0], uvs[2], uvs[3]])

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
        if abs(n[2]) > 0.7:
            uvs = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uvs = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        self._push(kind, p, [n, n, n], rgb, alpha, uvs)

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.02):
    f = 1.0 + RNG.uniform(-amount, amount)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)))


def box(kind, lo, hi, colour, alpha, faces="xXyYzZ", shade=1.0):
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



# --- Helpers ---------------------------------------------------------------------------------
def tess(poly):
    return tessellate_polygon([[Vector((x, y, 0.0)) for x, y in poly]])


def fill(kind, poly, z, colour, alpha, up=True, shade=1.0):
    for a, b, c in tess(poly):
        G.tri(kind, [(poly[a][0], poly[a][1], z), (poly[b][0], poly[b][1], z), (poly[c][0], poly[c][1], z)],
              Z if up else -Z, colour, alpha, shade)


def inpoly(x, y, poly):
    r = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            r = not r
    return r


def shrink(poly, d):
    area, cx, cy = LN._poly_area_centroid(poly)
    rad = sum(math.hypot(x - cx, y - cy) for x, y in poly) / len(poly)
    s = max(0.45, 1.0 - d / max(rad, 0.3))
    return [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in poly], (area, cx, cy)


def rim(poly, h, coping=0.17, colour=None, alpha=0.3):
    """Vertical walls round a polygon, their top, and the inset polygon inside; returns (inner, (area, cx, cy))."""
    colour = colour or LN.CURB
    inner, info = shrink(poly, coping)
    _, cx, cy = info
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if math.hypot(x1 - x0, y1 - y0) < 1e-4:
            continue
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        G.quad("Stucco", [(x0, y0, 0.0), (x1, y0 * 0 + y1, 0.0), (x1, y1, h), (x0, y0, h)] if False else
               [(x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, h), (x0, y0, h)],
               np.array([mx - cx, my - cy, 0.0]), jitter(colour, 0.02), alpha)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        ring = [(poly[i][0], poly[i][1], h), (poly[j][0], poly[j][1], h), (inner[j][0], inner[j][1], h), (inner[i][0], inner[i][1], h)]
        G.quad("Stucco", ring, Z, jitter(colour, 0.02), alpha * 0.8)
    return inner, info


# --- Paving ---------------------------------------------------------------------------------
PAVE_FIELD, PAVE_BAND = 0.65, 0.65     # flagstone takes the tint; the pavers scan (0.25) rendered dark brown brick


def paving():
    border = (96, 94, 90)
    for bi, (b0, b1) in enumerate(LN.BLOCKS):
        th = LN.THEMES[bi]
        for (ya, yb, col, al) in ((0.0, 5.4, th["band"], PAVE_BAND), (D - 5.4, D, th["band"], PAVE_BAND), (5.7, D - 5.7, th["field"], PAVE_FIELD)):
            G.quad("Ground", [(b0, ya, 0.03), (b1, ya, 0.03), (b1, yb, 0.03), (b0, yb, 0.03)], Z, jitter(col, 0.02), al)
        for (ya, yb) in ((5.4, 5.7), (D - 5.7, D - 5.4)):
            G.quad("Ground", [(b0, ya, 0.035), (b1, ya, 0.035), (b1, yb, 0.035), (b0, yb, 0.035)], Z, (92, 90, 86), 0.65)
        if th["zebra"]:
            x0, x1 = b0 + 5.0, b1 - 5.0
            y = 10.4
            k = 0
            while y < 20.0:
                col = LN.STRIPE_B if k % 2 else LN.STRIPE_W
                G.quad("Enamel", [(x0, y, 0.055), (x1, y, 0.055), (x1, y + 0.76, 0.055), (x0, y + 0.76, 0.055)], Z, col, 0.5)
                y += 0.76
                k += 1
    # the crossings: white zebra bars along the mall over each cross street's asphalt
    for c, name in LN.CROSS:
        if name == "Euclid":
            continue
        x0, x1 = c - LN.HALF, c + LN.HALF
        # the cross street's asphalt through the mall (the game's road stops at the building lines)
        G.quad("Enamel", [(x0, 0.0, 0.045), (x1, 0.0, 0.045), (x1, D, 0.045), (x0, D, 0.045)], Z, (58, 58, 60), 0.9)
        y = 0.7
        while y < D - 0.7:
            G.quad("Enamel", [(x0, y, 0.07), (x1, y, 0.07), (x1, y + 0.5, 0.07), (x0, y + 0.5, 0.07)], Z, LN.STRIPE_W, 0.5)
            y += 1.0
        # the kerbs at the crossing: a thin granite lip where the walk dips to the road
        for (xa, xb) in ((x0 - 0.3, x0), (x1, x1 + 0.3)):
            G.quad("Stone", [(xa, 0.0, 0.05), (xb, 0.0, 0.05), (xb, D, 0.05), (xa, D, 0.05)], Z, (120, 118, 114), 0.4)


# --- Planting beds -----------------------------------------------------------------------------
BUSH_GREENS = [(48, 92, 44), (62, 104, 48), (40, 76, 42), (74, 112, 52), (52, 96, 60)]
BUSH_FLOWER = [(150, 50, 40), (110, 60, 100), (206, 120, 140), (200, 150, 50)]


def bush(x, y, z, r, h, colour):
    n = 9
    prof = [(1.0, 0.0), (1.03, 0.22), (0.92, 0.55), (0.62, 0.85), (0.0, 1.0)]
    rot = RNG.uniform(0, 6.28)
    for k in range(len(prof) - 1):
        r0, h0 = prof[k]
        r1, h1 = prof[k + 1]
        for i in range(n):
            a0, a1 = rot + 2 * math.pi * i / n, rot + 2 * math.pi * (i + 1) / n
            f0, f1 = 1 + 0.13 * math.sin(a0 * 3 + x), 1 + 0.13 * math.sin(a1 * 3 + x)
            p = [(x + r * r0 * f0 * math.cos(a0), y + r * r0 * f0 * math.sin(a0), z + h * h0),
                 (x + r * r0 * f1 * math.cos(a1), y + r * r0 * f1 * math.sin(a1), z + h * h0),
                 (x + r * r1 * f1 * math.cos(a1), y + r * r1 * f1 * math.sin(a1), z + h * h1),
                 (x + r * r1 * f0 * math.cos(a0), y + r * r1 * f0 * math.sin(a0), z + h * h1)]
            am = (a0 + a1) / 2
            want = np.array([math.cos(am), math.sin(am), 0.6])
            c = jitter(colour, 0.06)
            if r1 == 0.0:
                G.tri("Enamel", [p[0], p[1], p[2]], want, c, 0.35)
            else:
                G.quad("Enamel", p, want, c, 0.35)


def beds():
    """Curbed beds with their soil or groundcover; the planting itself is the game's own meshes (LN.plants())."""
    for i, poly in enumerate(OSM.GARDENS):
        poly = [tuple(p) for p in poly]
        if len(poly) < 3 or LN._poly_area_centroid(poly)[0] < 1.4:
            continue
        h = 0.45
        inner, _ = rim(poly, h)
        if LN.bed_is_lawn(i):
            fill("Ground", inner, h - 0.04, LN.BED_LAWN, 0.05)
        else:
            fill("Ground", inner, h - 0.04, LN.BED_MULCH, 0.95)


# --- Pools -----------------------------------------------------------------------------------
def ponds():
    for poly in OSM.PONDS:
        poly = [tuple(p) for p in poly]
        if len(poly) < 3 or LN._poly_area_centroid(poly)[0] < 2.0:
            continue
        h = 0.5
        inner, (area, cx, cy) = rim(poly, h, coping=0.26, colour=(222, 218, 210))
        fill("Curtain", inner, h - 0.14, LN.WATER, 0.02)
        # the pool's inside wall, so its depth reads
        for (x0, y0), (x1, y1) in zip(inner, inner[1:] + inner[:1]):
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            G.quad("Stucco", [(x0, y0, h - 0.14), (x1, y1, h - 0.14), (x1, y1, h), (x0, y0, h)], np.array([cx - mx, cy - my, 0.0]), (150, 190, 192), 0.3)


# --- Lapidus's shelters --------------------------------------------------------------------------
def shelters():
    for poly in OSM.KIOSKS:
        pts = [tuple(p) for p in poly[0]]
        if len(pts) < 3:
            continue
        area, cx, cy = LN._poly_area_centroid(pts)
        big = area > 120
        z1 = 3.9 if big else 3.2
        t = 0.34 if big else 0.22
        fill("Stucco", pts, z1, LN.WALL, 0.18)
        fill("Fabric", pts, z1 - t, (226, 224, 218), 0.15, up=False)   # Fabric glows on its underside by day: Stucco soffits render black without GI
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            G.quad("Stucco", [(x0, y0, z1 - t), (x1, y1, z1 - t), (x1, y1, z1), (x0, y0, z1)], np.array([mx - cx, my - cy, 0.0]), LN.WALL, 0.18)
        # slender columns: at the corners of a small canopy, every ~6 m round a long one
        cols = []
        if len(pts) <= 8:
            cols = [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.82) for x, y in pts]
        else:
            per = sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
            n = max(6, int(per / 6.0))
            acc, step, tgt = 0.0, per / n, 0.0
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                ln = math.hypot(x1 - x0, y1 - y0)
                while tgt <= acc + ln and len(cols) < n:
                    f = (tgt - acc) / ln if ln else 0
                    x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
                    cols.append((cx + (x - cx) * 0.9, cy + (y - cy) * 0.9))
                    tgt += step
                acc += ln
        w = 0.32 if big else 0.18
        for (x, y) in cols:
            box("Stucco", (x - w / 2, y - w / 2, 0.0), (x + w / 2, y + w / 2, z1 - t), LN.WALL, 0.2, faces="xXyYz")
        if big:   # a low bench along the canopy's long side
            for (x0, y0), (x1, y1) in list(zip(pts, pts[1:] + pts[:1]))[::3]:
                pass


# --- Lamps, cafes ----------------------------------------------------------------------------------
def lamps():
    for x, y in LN.lamps():
        box("Bronze", (x - 0.06, y - 0.06, 0.0), (x + 0.06, y + 0.06, 4.5), LN.STEEL, 1.0, faces="xXyYZ")
        box("Bronze", (x - 0.16, y - 0.16, 0.0), (x + 0.16, y + 0.16, 0.5), LN.STEEL, 1.0, faces="xXyYZ")
        box("Bronze", (x - 0.2, y - 0.2, 4.45), (x + 0.2, y + 0.2, 4.55), LN.STEEL, 1.0, faces="xXyYzZ")
        box("Neon", (x - 0.16, y - 0.16, 4.55), (x + 0.16, y + 0.16, 4.95), (255, 214, 160), 0.5, faces="xXyYZ")


UMBRELLA = [(236, 232, 222), (30, 44, 82), (150, 32, 40), (96, 104, 58), (236, 232, 222), (60, 60, 64)]


def cafes():
    for cx, yc in LN.umbrella_spots():
        col = RNG.choice(UMBRELLA)
        box("Bronze", (cx - 0.025, yc - 0.025, 0.0), (cx + 0.025, yc + 0.025, 2.5), LN.STEEL, 1.0, faces="xXyYZ")
        r = 1.5
        apex = (cx, yc, 3.15)
        ring = [(cx - r, yc - r, 2.55), (cx + r, yc - r, 2.55), (cx + r, yc + r, 2.55), (cx - r, yc + r, 2.55)]
        for k in range(4):
            a, b2 = ring[k], ring[(k + 1) % 4]
            G.tri("Enamel", [a, b2, apex], np.array([(a[0] + b2[0]) / 2 - cx, (a[1] + b2[1]) / 2 - yc, 0.6]), col, 0.12)
            G.tri("Enamel", [a, b2, (cx, yc, 2.55)], -Z, col, 0.12)


def model():
    paving()
    beds()
    ponds()
    shelters()
    lamps()
    cafes()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(LN.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data ---------------------------------------------------------------------------
def palm_mesh():
    """One preview palm (not exported: the game's own palm mesh stands in the game)."""
    verts, faces = [], []
    n = 8
    for ri, (z, r) in enumerate(((0, 0.30), (3.5, 0.24), (7.2, 0.2))):
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for ri in range(2):
        for i in range(n):
            j = (i + 1) % n
            faces.append((ri * n + i, ri * n + j, (ri + 1) * n + j, (ri + 1) * n + i))
    top = 7.2
    for f in range(11):
        a = 2 * math.pi * f / 11
        ca, sa = math.cos(a), math.sin(a)
        droop = 1.7 if f % 2 else 2.4
        pts = [(0.0, 0.0, top), (ca * 1.6, sa * 1.6, top + 0.9), (ca * 3.4, sa * 3.4, top + 0.1 - droop * 0.2)]
        side = (-sa * 0.55, ca * 0.55, 0.0)
        base = len(verts)
        verts += [(pts[0][0], pts[0][1], pts[0][2]), (pts[1][0] + side[0], pts[1][1] + side[1], pts[1][2]),
                  (pts[2][0], pts[2][1], pts[2][2] - 0.5), (pts[1][0] - side[0], pts[1][1] - side[1], pts[1][2])]
        faces.append((base, base + 1, base + 2, base + 3))
    return verts, faces


NIGHT = [False]


def picture_scene(data, night):
    NIGHT[0] = night
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C_, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C_.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)

    def matte(name, c, rough=0.9):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1)
        b.inputs["Roughness"].default_value = rough
        return m

    def plane(name, x0, y0, x1, y1, z, m):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        me.materials.append(m)

    def blk(name, x0, y0, x1, y1, h, m):
        me = bpy.data.meshes.new(name)
        v = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), (x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        me.materials.append(m)

    ground_m, asphalt, wall = matte("ground", (0.26, 0.26, 0.25)), matte("asphalt", (0.05, 0.05, 0.055)), matte("ctx", (0.62, 0.6, 0.56), 0.8)
    plane("ground", -300, -300, W + 300, D + 300, -0.06, ground_m)
    for c, nm in LN.CROSS:
        plane("x" + nm, c - 5.8, -300, c + 5.8, D + 300, -0.04, asphalt)
    plane("alton", -42, -300, -9, D + 300, -0.04, asphalt)
    plane("wash", W + 8, -300, W + 34, D + 300, -0.04, asphalt)
    for i, (x0, x1, y0, y1, h) in enumerate(OSM.CONTEXT):
        x0, x1 = max(x0, -9), min(x1, W + 8)
        if x1 > x0:
            blk("ctx%d" % i, x0, y0 if y0 < 0 else y0, x1, y1, max(h, 5), wall)
    blk("n1111", 0, 33.0, 52, 80, 37.5, wall)
    # plants, trees (preview only: the game's own meshes stand there)
    pverts, pfaces = [], []
    for f in range(11):
        a = 2 * math.pi * f / 11
        ca, sa = math.cos(a), math.sin(a)
        L, H = 1.4, 1.0 + 0.4 * (f % 3)
        w = 0.28
        base = len(pverts)
        pverts += [(-sa * w * 0.3, ca * w * 0.3, 0.0), (sa * w * 0.3, -ca * w * 0.3, 0.0),
                   (ca * L * 0.5 + sa * w, sa * L * 0.5 - ca * w, H * 0.8), (ca * L * 0.5 - sa * w, sa * L * 0.5 + ca * w, H * 0.8),
                   (ca * L, sa * L, H * 0.45)]
        pfaces += [(base, base + 1, base + 3, base + 2), (base + 2, base + 3, base + 4)]
    pm = bpy.data.meshes.new("plant")
    pm.from_pydata(pverts, [], pfaces)
    pm.materials.append(matte("plant", (0.07, 0.2, 0.05), 0.6))
    for q in LN.plants():
        o = bpy.data.objects.new("plant", pm)
        o.location = (q["at"][0], q["at"][1], q["at"][2])
        o.rotation_euler = (0, 0, math.radians(q["yaw"]))
        s = q["scale"] * 1.15
        o.scale = (s, s, s)
        scene.collection.objects.link(o)
    tm = bpy.data.meshes.new("tree")
    tv, tf = [], []
    for ri, (z, r) in enumerate(((0, 0.35), (4.5, 0.25))):
        for i in range(8):
            a = 2 * math.pi * i / 8
            tv.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(8):
        j = (i + 1) % 8
        tf.append((i, j, 8 + j, 8 + i))
    sb = len(tv)
    for ring_z, ring_r in ((4.2, 4.2), (6.2, 3.6), (8.0, 2.0)):
        for i in range(10):
            a = 2 * math.pi * i / 10
            tv.append((ring_r * math.cos(a), ring_r * math.sin(a), ring_z))
    for k2 in range(2):
        for i in range(10):
            j = (i + 1) % 10
            tf.append((sb + k2 * 10 + i, sb + k2 * 10 + j, sb + (k2 + 1) * 10 + j, sb + (k2 + 1) * 10 + i))
    tm.from_pydata(tv, [], tf)
    tm.materials.append(matte("tree", (0.09, 0.22, 0.06), 0.7))
    for t in LN.trees():
        o = bpy.data.objects.new("tree", tm)
        o.location = (t["at"][0], t["at"][1], 0.0)
        scene.collection.objects.link(o)
    # palms (preview only)
    verts, faces = palm_mesh()
    me = bpy.data.meshes.new("palm")
    me.from_pydata(verts, [], faces)
    me.materials.append(matte("palm", (0.12, 0.28, 0.08), 0.7))
    for p in LN.palms():
        o = bpy.data.objects.new("palm", me)
        o.location = (p["at"][0], p["at"][1], 0.0)
        o.rotation_euler = (0, 0, math.radians(p["yaw"]))
        s = p["scale"] / 1.8
        o.scale = (s, s, s)
        scene.collection.objects.link(o)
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
        sky.sun_elevation = math.radians(58)
        sky.sun_rotation = math.radians(200)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.2, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        e, n = LN.enu_vec(0.3, -0.5)
        o.rotation_euler = (-Vector((e, n, 0.9))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        for L in LN.lights():
            d = bpy.data.lights.new("p", "POINT")
            d.energy, d.color = L["lumens"] * 0.28, lin(L["colour"])
            d.shadow_soft_size = 0.2
            o = bpy.data.objects.new("p", d)
            scene.collection.objects.link(o)
            o.location = L["at"]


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
    b.inputs["Roughness"].default_value = {"Stucco": 0.85, "Ground": 0.9, "Bronze": 0.5, "Enamel": 0.3}.get(kind, 0.5)
    base = colour
    if kind == "Curtain":
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Specular IOR Level"].default_value = 0.5
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.5, 0.55, 0.7, 1)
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
        b.inputs["Emission Color"].default_value = (0.8, 0.5, 0.3, 1)
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 5.0 if night else 0.0
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.3
    g.link(base, b.inputs["Base Color"])
    return g.m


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


def street_view(lat, lon, heading, pitch, fov, h=2.6, size=(1547, 784)):
    """A Street View panorama's camera: position, compass heading, pitch up, vertical fov."""
    x, y = LN.to_frame(lat, lon)
    hd, pt = math.radians(heading), math.radians(pitch)
    fx, fy = LN.enu_vec(math.sin(hd) * math.cos(pt), math.cos(hd) * math.cos(pt))
    eye = (x, y, h)
    return eye, (x + fx * 100, y + fy * 100, h + math.sin(pt) * 100), fov, size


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
    scene.view_settings.exposure = 0.9 if NIGHT[0] else -1.1
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)



VIEWS = {
    "aerial_w": ((-70, -90, 90), (150, 15, 0), 45, (1600, 1000)),
    "aerial_m": ((455, -150, 130), (455, 15, 0), 40, (1600, 1000)),
    "long": ((-4, 15, 12), (400, 15, 6), 50, (1600, 900)),
    "street_w": ((120, 10, 1.7), (240, 15, 3.5), 70, (1500, 950)),
    "street_m": ((500, 12, 1.7), (620, 15, 3.5), 70, (1500, 950)),
    "street_e": ((880, 17, 1.7), (760, 15, 3.5), 70, (1500, 950)),
    "pool": ((268, 5.5, 1.7), (298, 13, 0.5), 60, (1500, 950)),
    "shelter": ((92, 8, 1.7), (150, 15, 2.5), 60, (1500, 950)),
    "match": street_view(25.7906715, -80.1366661, 270, 2, 80),
    "match2": street_view(25.7906715, -80.1366661, 90, 2, 80),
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
    samples = 48
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("aerial_w" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "lincoln_road_mall.blend"))


main()
