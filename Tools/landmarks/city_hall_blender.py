"""Models Miami Beach City Hall (city_hall.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with
their colours, soft shadow and weathering baked in (the game has no bounced light
to make the one and no wear atlas for the other).

  blender -b --factory-startup -P Tools/landmarks/city_hall_blender.py [-- --render day night street match]

Writes models/city_hall_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/city_hall/ (and city_hall.blend there, to look round it).
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import city_hall as DY  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "city_hall")
REF = os.path.join(SHOTS, "ref")
GROUND = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(1700)

W, D = DY.W, DY.D

# --- Colours (sRGB) -------------------------------------------------------------------------
CONCRETE = (226, 223, 214)      # the white-painted concrete
CONCRETE_DK = (206, 202, 192)   # the soffits and the recesses' walls
FRAME = (38, 36, 34)            # dark bronze window frames
GLASS = (46, 54, 60)            # bronze-grey tinted glass
STEEL = (96, 100, 102)          # handrails, equipment
NAVY = (22, 38, 78)             # the roundel
SAIL = (236, 234, 226)
PAVER = (255, 238, 234)         # the herringbone concrete pavers (a tint over the scan)
LAWN = (255, 255, 255)
HEDGE = (62, 96, 38)
LEAF = [(70, 104, 46), (86, 120, 52), (102, 132, 58), (60, 92, 42)]

PARTS = []      # (object, kind, colour, alpha, occludes)

def keep(obj, kind, colour, alpha, occludes=True):
    PARTS.append((obj, kind, colour, alpha, occludes))
    return obj


def new_object(name, verts, faces, smooth=False, recalc=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def bevelled(o, width, segments=2):
    for p in o.data.polygons:
        p.use_smooth = True
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)
    mod.harden_normals = True
    mod.use_clamp_overlap = True
    return o


def extrude(rings, d0, d1, place):
    """A flat shape (outline and holes, 2D) from depth d0 to d1; place(u, v, d) -> xyz."""
    if len(rings) > 1 and all(_is_rect(r) for r in rings):
        return _grid(rings, d0, d1, place)
    loops = [[Vector((p[0], p[1], 0)) for p in r] for r in rings]
    tris = geometry.tessellate_polygon(loops)
    flat = [p for r in rings for p in r]
    n = len(flat)
    verts = [place(u, v, d0) for u, v in flat] + [place(u, v, d1) for u, v in flat]
    faces = [tuple(t) for t in tris] + [tuple(i + n for i in reversed(t)) for t in tris]
    start = 0
    for r in rings:
        k = len(r)
        for i in range(k):
            a, b = start + i, start + (i + 1) % k
            faces.append((a, b, b + n, a + n))
        start += k
    return verts, faces


def _is_rect(r):
    return len(r) == 4 and len({p[0] for p in r}) == 2 and len({p[1] for p in r}) == 2


def _grid(rings, d0, d1, place):
    """A rectangle with rectangular holes as cells sharing their corners: the
    ear-clipped kind leaves slivers that the bevel turns inside out."""
    us = sorted({p[0] for r in rings for p in r})
    vs = sorted({p[1] for r in rings for p in r})

    def within(r, u, v):
        return min(p[0] for p in r) < u < max(p[0] for p in r) and min(p[1] for p in r) < v < max(p[1] for p in r)

    solid = {(i, j) for i in range(len(us) - 1) for j in range(len(vs) - 1)
             for u, v in [((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2)]
             if within(rings[0], u, v) and not any(within(h, u, v) for h in rings[1:])}
    verts, ids, faces = [], {}, []

    def at(i, j, k):
        if (i, j, k) not in ids:
            ids[i, j, k] = len(verts)
            verts.append(place(us[i], vs[j], d1 if k else d0))
        return ids[i, j, k]

    for i, j in solid:
        for k in (0, 1):
            f = (at(i, j, k), at(i + 1, j, k), at(i + 1, j + 1, k), at(i, j + 1, k))
            faces.append(f if k == 0 else f[::-1])
        for nb, a, b in (((i - 1, j), (i, j + 1), (i, j)), ((i + 1, j), (i + 1, j), (i + 1, j + 1)),
                         ((i, j - 1), (i, j), (i + 1, j)), ((i, j + 1), (i + 1, j + 1), (i, j + 1))):
            if nb not in solid:
                faces.append((at(*a, 0), at(*b, 0), at(*b, 1), at(*a, 1))[::-1])
    return verts, faces


def slab(rings, y0, y1, kind, colour, alpha, bevel=0.012, occludes=True):
    """A shape drawn on the front (x, z), from depth y0 (street side) to y1."""
    v, f = extrude(rings, y0, y1, lambda u, w, d: (u, d, w))
    o = new_object("slab", v, f, recalc=True)
    if bevel:
        bevelled(o, bevel)
    return keep(o, kind, colour, alpha, occludes)


def side_slab(rings, x0, x1, kind, colour, alpha, bevel=0.012):
    """A shape drawn on a side wall (y, z), from x0 to x1."""
    v, f = extrude(rings, x0, x1, lambda u, w, d: (d, u, w))
    o = new_object("side", v, f, recalc=True)
    if bevel:
        bevelled(o, bevel)
    return keep(o, kind, colour, alpha)


def plan(rings, z0, z1, kind, colour, alpha, bevel=0.012, occludes=True):
    """A shape drawn in plan (x, y), from z0 up to z1."""
    v, f = extrude(rings, z0, z1, lambda u, w, d: (u, w, d))
    o = new_object("plan", v, f, recalc=True)
    if bevel:
        bevelled(o, bevel)
    return keep(o, kind, colour, alpha, occludes)


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def box(lo, hi, kind, colour, alpha=0.1, bevel=0.012, occludes=True):
    return plan([rect(lo[0], lo[1], hi[0], hi[1])], lo[2], hi[2], kind, colour, alpha, bevel, occludes)


def tube(path, r, kind, colour, alpha=1.0, sides=8, closed=False, occludes=False):
    pts = [Vector(p) for p in path]
    n = len(pts)
    verts, faces, u = [], [], None
    for i in range(n):
        if closed:
            t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        else:
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up)
        u = u - t * u.dot(t)
        if u.length < 1e-6:
            u = t.orthogonal()
        u.normalize()
        v = t.cross(u)
        for s in range(sides):
            a = math.tau * s / sides
            verts.append(pts[i] + (u * math.cos(a) + v * math.sin(a)) * r)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for s in range(sides):
            s1 = (s + 1) % sides
            faces.append((i * sides + s, i * sides + s1, j * sides + s1, j * sides + s))
    if not closed:
        faces.append(tuple(range(sides - 1, -1, -1)))
        faces.append(tuple((n - 1) * sides + s for s in range(sides)))
    o = new_object("tube", verts, faces, smooth=True)
    for p in o.data.polygons:
        if len(p.vertices) > 4:
            p.use_smooth = False
    return keep(o, kind, colour, alpha, occludes)


def blob(centre, radii, kind, colour, alpha=0.1, detail=2, occludes=True):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
    for v in bm.verts:
        v.co = Vector(centre) + Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
    me = bpy.data.meshes.new("blob")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("blob", me)
    scene.collection.objects.link(o)
    return keep(o, kind, colour, alpha, occludes)


def arc2(cx, cz, rx, rz, a0, a1, steps=12):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cz + rz * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]


# --- Many small pieces as one object a material ------------------------------------
class Batch:
    def __init__(self):
        self.groups = {}

    def _group(self, kind, colour, alpha, bevel, occludes, smooth, recalc=False):
        return self.groups.setdefault((kind, tuple(colour), round(alpha, 4), bevel, occludes, smooth, recalc), ([], []))

    def box(self, lo, hi, kind, colour, alpha, bevel=0.0, occludes=True):
        v, f = self._group(kind, colour, alpha, bevel, occludes, False)
        n = len(v)
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        if x1 - x0 < 1e-5 or y1 - y0 < 1e-5 or z1 - z0 < 1e-5:
            return
        v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
              (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [(n, n + 3, n + 2, n + 1), (n + 4, n + 5, n + 6, n + 7), (n, n + 1, n + 5, n + 4),
              (n + 1, n + 2, n + 6, n + 5), (n + 2, n + 3, n + 7, n + 6), (n + 3, n, n + 4, n + 7)]

    def mesh(self, verts, faces, kind, colour, alpha, bevel=0.0, occludes=True, smooth=False, recalc=False):
        v, f = self._group(kind, colour, alpha, bevel, occludes, smooth, recalc)
        n = len(v)
        v += [tuple(p) for p in verts]
        f += [tuple(i + n for i in face) for face in faces]

    def flush(self):
        for (kind, colour, alpha, bevel, occ, smooth, recalc), (v, f) in self.groups.items():
            if not f:
                continue
            o = new_object(kind, v, f, smooth=smooth, recalc=recalc)
            if bevel:
                bevelled(o, bevel)
            keep(o, kind, colour, alpha, occ)
        self.groups = {}


BATCH = Batch()


# --- Frames: u along a wall, d out from it towards the street, z up ----------------
class Frame:
    def __init__(self, f):
        self.f = f

    def __call__(self, u, d, z):
        return self.f(u, d, z)

    def out(self):
        return Vector(self.f(0, 1, 0)) - Vector(self.f(0, 0, 0))


FRONT = Frame(lambda u, d, z: (u, -d, z))


def fbox(F, u0, u1, d0, d1, z0, z1, kind="Stucco", colour=CONCRETE, alpha=1.0, bevel=0.012, occludes=True):
    a, b = F(u0, d0, z0), F(u1, d1, z1)
    BATCH.box(tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b)), kind, colour, alpha,
              bevel, occludes)


def fslab(F, rings, d0, d1, kind="Stucco", colour=CONCRETE, alpha=1.0, bevel=0.015):
    """A wall drawn in (u, z), from d0 to d1 out of the wall plane."""
    v, f = extrude(rings, d0, d1, lambda u, w, d: F(u, d, w))
    o = new_object("wall", v, f, recalc=True)
    if bevel:
        bevelled(o, bevel)
    return keep(o, kind, colour, alpha)


def facing(verts, faces, out):
    """The faces turned to look along `out`."""
    fixed = []
    for face in faces:
        a, b, c = (Vector(verts[i]) for i in face[:3])
        fixed.append(face if (b - a).cross(c - a).dot(out) >= 0 else face[::-1])
    return fixed


def fpoly(F, pts, d, kind, colour, alpha, occludes=True):
    """A flat polygon (u, z) on a wall at d out, looking out."""
    verts = [F(u, d, z) for u, z in pts]
    tris = geometry.tessellate_polygon([[Vector((u, z, 0)) for u, z in pts]])
    BATCH.mesh(verts, facing(verts, [tuple(t) for t in tris], F.out()), kind, colour, alpha, occludes=occludes)


def tube_vf(path, r, sides=8, closed=False, radii=None):
    pts = [Vector(p) for p in path]
    n = len(pts)
    verts, faces, u = [], [], None
    for i in range(n):
        if closed:
            t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        else:
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if u is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(up)
        u = u - t * u.dot(t)
        if u.length < 1e-6:
            u = t.orthogonal()
        u.normalize()
        v = t.cross(u)
        rr = radii[i] if radii else r
        for s in range(sides):
            a = math.tau * s / sides
            verts.append(tuple(pts[i] + (u * math.cos(a) + v * math.sin(a)) * rr))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for s in range(sides):
            s1 = (s + 1) % sides
            faces.append((i * sides + s, i * sides + s1, j * sides + s1, j * sides + s))
    if not closed:
        faces.append(tuple(range(sides - 1, -1, -1)))
        faces.append(tuple((n - 1) * sides + s for s in range(sides)))
    return verts, faces


_SPHERES = {}


def blob_vf(centre, radii, detail=1):
    if detail not in _SPHERES:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
        _SPHERES[detail] = ([tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    v, f = _SPHERES[detail]
    return [(centre[0] + x * radii[0], centre[1] + y * radii[1], centre[2] + z * radii[2]) for x, y, z in v], f


def lathe(profile, cx, cy, segments=24, squash=1.0):
    """A profile [(r, z)] from the bottom up, turned about (cx, cy)."""
    verts, faces = [], []
    n = len(profile)
    for s in range(segments):
        a = math.tau * s / segments
        ca, sa = math.cos(a), math.sin(a)
        for r, z in profile:
            verts.append((cx + r * ca, cy + r * sa * squash, z))
    for s in range(segments):
        s1 = (s + 1) % segments
        for i in range(n - 1):
            a, b = s * n + i, s1 * n + i
            faces.append((a, b, b + 1, a + 1))
    verts += [(cx, cy, profile[0][1]), (cx, cy, profile[-1][1])]
    c0, c1 = len(verts) - 2, len(verts) - 1
    for s in range(segments):
        s1 = (s + 1) % segments
        faces.append((c0, s1 * n, s * n))
        faces.append((c1, s * n + n - 1, s1 * n + n - 1))
    return verts, faces


class Acc:
    """Pieces of one mesh, gathered."""

    def __init__(self):
        self.v, self.f = [], []

    def add(self, vf):
        v, f = vf
        n = len(self.v)
        self.v.extend(v)
        self.f.extend(tuple(i + n for i in face) for face in f)



def palm(x, y, height, crown, seed):
    """A queen palm: a ringed grey trunk, a crown of arching feathery fronds."""
    rnd = random.Random(seed)
    lean = Vector((rnd.uniform(-0.04, 0.04), rnd.uniform(-0.05, 0.02), 1.0))
    trunk = [Vector((x, y, 0.0)) + lean * (height * t) + Vector((0.12 * math.sin(t * 2.2 + seed), 0, 0))
             for t in np.linspace(0, 1, 18)]
    radii = [0.24 - 0.05 * t + 0.03 * (t < 0.06) for t in np.linspace(0, 1, 18)]
    v, f = tube_vf([tuple(p) for p in trunk], 0.2, 12, radii=radii)
    BATCH.mesh(v, f, "Enamel", (150, 146, 136), 0.85, smooth=True)
    for k in range(int(height / 0.35)):
        z = 0.3 + k * 0.35
        p = trunk[0].lerp(trunk[-1], z / height)
        v, f = lathe([(0.205, z - 0.02), (0.215, z), (0.205, z + 0.02)], p.x, p.y, 12)
        BATCH.mesh(v, f, "Enamel", (126, 122, 114), 0.85)
    top = trunk[-1]
    v, f = blob_vf(tuple(top + Vector((0, 0, 0.35))), (0.28, 0.28, 0.55), 2)
    BATCH.mesh(v, f, "Leaf", (96, 104, 58), 1.0, smooth=True, occludes=False)
    quads = []
    for i in range(crown):
        a = math.tau * i / crown + rnd.uniform(-0.15, 0.15)
        lift = rnd.uniform(0.5, 1.15) if i % 3 else rnd.uniform(-0.1, 0.4)
        L = rnd.uniform(3.0, 3.8)
        da = Vector((math.cos(a), math.sin(a), 0))
        path = [top + Vector((0, 0, 0.5)) + da * (L * s * 0.85) + Vector((0, 0, L * (lift * s - 0.75 * s * s)))
                for s in np.linspace(0, 1, 16)]
        v, f = tube_vf([tuple(p) for p in path], 0.02, 4)
        BATCH.mesh(v, f, "Leaf", (110, 118, 64), 1.0, occludes=False)
        for j in range(2, 15):
            p, q = path[j], path[j + 1]
            along = (q - p).normalized()
            side = along.cross(Vector((0, 0, 1))).normalized()
            for s in (-1, 1):
                for m in range(3):
                    base = p.lerp(q, m / 3)
                    ll = 0.62 * math.sin(math.pi * (j / 15) ** 0.8) + 0.12
                    droop = Vector((0, 0, -rnd.uniform(0.15, 0.45))) * ll
                    tip = base + (side * s * 0.85 + along * 0.35) * ll + droop + Vector((0, 0, rnd.uniform(-0.05, 0.12) * s))
                    w = along * 0.022
                    quads.append([base - w, base + w, tip + w * 0.2, tip - w * 0.2])
    for colour_i in range(len(LEAF)):
        part = quads[colour_i::len(LEAF)]
        verts, faces = [], []
        for q in part:
            n = len(verts)
            verts += [tuple(p) for p in q]
            faces += [(n, n + 1, n + 2, n + 3), (n + 3, n + 2, n + 1, n)]
        BATCH.mesh(verts, faces, "Leaf", LEAF[colour_i], 1.0, occludes=False)


def leaf_kite(c, t, b, sz, verts, faces, fold=0.28):
    """A pointed leaf centred on c, long axis t, folded along its midrib (two planar halves, both faces)."""
    n = t.cross(b).normalized()
    base, tip = c - t * sz, c + t * sz
    left, right = c - t * sz * 0.15 + b * sz * 0.5 + n * sz * fold, c - t * sz * 0.15 - b * sz * 0.5 + n * sz * fold
    k = len(verts)
    verts += [tuple(base), tuple(left), tuple(tip), tuple(right)]
    faces += [(k, k + 1, k + 2), (k, k + 2, k + 3), (k + 2, k + 1, k), (k + 3, k + 2, k)]


def leaf_group(cards, colours, size_lo, size_hi, rnd, fold=0.28):
    """cards: [(centre, outward normal)]. Scatter small folded leaves over them, a few colours."""
    groups = [([], []) for _ in colours]
    for c, nrm in cards:
        nrm = (nrm * 0.9 + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 1))) * 0.55).normalized()
        t = nrm.orthogonal().normalized()
        t = (t * math.cos(a := rnd.uniform(0, math.tau)) + nrm.cross(t) * math.sin(a)).normalized()
        b = nrm.cross(t).normalized()
        gi = rnd.randrange(len(colours))
        leaf_kite(c, t, b, rnd.uniform(size_lo, size_hi), groups[gi][0], groups[gi][1], fold)
    for (vv, ff), col in zip(groups, colours):
        if ff:
            BATCH.mesh(vv, ff, "Leaf", col, 1.0, smooth=False, occludes=False)


HEDGE_LEAF = [(52, 84, 36), (64, 98, 42), (78, 112, 48), (44, 72, 32), (92, 124, 56)]


def shrub(x, y, rx, ry, h, n, seed):
    rnd = random.Random(seed)
    cards = []
    for _ in range(n * 3):
        a, r = rnd.uniform(0, math.tau), math.sqrt(rnd.random())
        ex, ey = math.cos(a) * r, math.sin(a) * r
        ez = math.sqrt(max(0.0, 1 - r * r))
        # keep most leaves on the outer skin of the dome
        if rnd.random() < 0.8:
            r = rnd.uniform(0.0, 1.0) ** 0.5
            ex, ey, ez = math.cos(a) * r, math.sin(a) * r, math.sqrt(max(0.0, 1 - r * r))
        c = Vector((x + rx * ex, y + ry * ey, h * 0.85 * ez * rnd.uniform(0.92, 1.0)))
        cards.append((c, Vector((ex / max(rx, 0.1), ey / max(ry, 0.1), ez / max(h, 0.1))).normalized() if (ex or ey or ez) else Vector((0, 0, 1))))
    leaf_group(cards, HEDGE_LEAF, 0.045, 0.085, rnd)
    v, f = blob_vf((x, y, 0.0), (rx * 0.82, ry * 0.82, h * 0.78), 2)
    BATCH.mesh(v, f, "Leaf", (50, 78, 34), 1.0, smooth=True, occludes=False)


def new_object_from_mesh(name, me):
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def triangles(obj, dg):
    """(positions, normals, uvs), 3 corners a triangle, with the modifiers applied."""
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    P, N = np.zeros((n * 3, 3)), np.zeros((n * 3, 3))
    normals = me.corner_normals
    U = np.zeros((n * 3, 2))
    layer = me.uv_layers.active
    for i, t in enumerate(me.loop_triangles):
        for k in range(3):
            if layer:
                U[i * 3 + k] = layer.data[t.loops[k]].uv
            P[i * 3 + k] = me.vertices[t.vertices[k]].co
            N[i * 3 + k] = normals[t.loops[k]].vector
    ev.to_mesh_clear()
    # Where the bevel's hardened normals come out wrong (a face squeezed narrower
    # than the bevel), the face's own normal: otherwise the wall shades black.
    t = P.reshape(-1, 3, 3)
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flat = np.repeat(flat / (np.linalg.norm(flat, axis=1, keepdims=True) + 1e-12), 3, 0)
    bad = (N * flat).sum(1) < 0.35
    N[bad] = flat[bad]
    return P, N, U


def refine(P, N, shade, finest, coarsest):
    """Splits a triangle's longest edge where it is over `coarsest`, or over
    `finest` and the baked shadow at its middle is not the mean of its ends."""
    done_p, done_n = [], []
    P, N = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3)
    while len(P):
        edges = np.linalg.norm(P - np.roll(P, -1, 1), axis=2)
        i = edges.argmax(1)
        longest = edges.max(1)
        rows = np.arange(len(P))
        j, k = (i + 1) % 3, (i + 2) % 3
        mp = (P[rows, i] + P[rows, j]) / 2
        mn = N[rows, i] + N[rows, j]
        mn /= np.linalg.norm(mn, axis=1, keepdims=True) + 1e-12
        split = longest > coarsest
        test = ~split & (longest > finest)
        if test.any():
            ends = (shade(P[rows, i][test], N[rows, i][test]) + shade(P[rows, j][test], N[rows, j][test])) / 2
            middle = shade(mp[test], mn[test])
            apex = shade(P[rows, k][test], N[rows, k][test])
            split[test] = (np.abs(middle - ends) > 0.07) | ((np.abs(apex - ends) > 0.3) & (longest[test] > 2 * finest))
        done_p.append(P[~split])
        done_n.append(N[~split])
        if not split.any():
            break
        P, N, rows = P[split], N[split], np.arange(int(split.sum()))
        i, j, k, mp, mn = i[split], j[split], k[split], mp[split], mn[split]
        A = np.stack([P[rows, i], mp, P[rows, k]], 1)
        B = np.stack([mp, P[rows, j], P[rows, k]], 1)
        An = np.stack([N[rows, i], mn, N[rows, k]], 1)
        Bn = np.stack([mn, N[rows, j], N[rows, k]], 1)
        P, N = np.concatenate([A, B]), np.concatenate([An, Bn])
    return np.concatenate(done_p).reshape(-1, 3), np.concatenate(done_n).reshape(-1, 3)


def hemisphere(count):
    out = []
    for i in range(count):
        r = math.sqrt((i + 0.5) / count)
        a = i * 2.39996
        out.append((r * math.cos(a), r * math.sin(a), math.sqrt(1 - r * r)))
    return out


RAYS = hemisphere(40)
SEEN = {}
REACH = 0.9


def openness(P, N, bvh):
    """0..1 per corner: how much of the sky round each point is open within REACH."""
    keys = np.round(np.concatenate([P, N], 1), 3)
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    value = np.ones(len(unique))
    for n, row in enumerate(unique):
        key = row.tobytes()
        if key in SEEN:
            value[n] = SEEN[key]
            continue
        p, normal = Vector(row[:3]), Vector(row[3:]).normalized()
        t = normal.orthogonal().normalized()
        b = normal.cross(t)
        origin = p + normal * 0.006
        hit = 0.0
        for x, y, z in RAYS:
            direction = t * x + b * y + normal * z
            where = bvh.ray_cast(origin, direction, REACH)
            if where[0] is not None:
                weight = 1 - (where[3] / REACH) ** 2
                if where[1].dot(direction) > 0:   # from inside a solid: hidden there anyway
                    weight *= 0.35
                hit += weight
        value[n] = SEEN[key] = 1 - hit / len(RAYS)
    return value[index.reshape(-1)]


class Nodes:
    """A short way to wire a material's sums."""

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
        """A texture, `per` metres to a tile, on the UVs unless a vector is given."""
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

    def variation(self, path, per, amount, grey=True):
        """The texture about its own mean, `amount` of the way from 1."""
        n = self.image(path, per=per)
        pixels = np.empty(len(n.image.pixels), dtype=np.float32)
        n.image.pixels.foreach_get(pixels)
        rgb = pixels.reshape(-1, 4)[::97, :3]
        mean = (((rgb + 0.055) / 1.055) ** 2.4).mean(0)
        if grey:
            bw = self.new("ShaderNodeRGBToBW")
            self.link(n.outputs["Color"], bw.inputs[0])
            value = self.math("DIVIDE", bw.outputs[0], float(mean @ (0.2126, 0.7152, 0.0722)))
        else:
            value = self.new("ShaderNodeVectorMath", operation="MULTIPLY")
            self.link(n.outputs["Color"], value.inputs[0])
            value.inputs[1].default_value = tuple(1 / max(m, 0.01) for m in mean)
            value = value.outputs[0]
        return self.mix(amount, 1.0, value)

    def normal(self, path, per, strength):
        """A DirectX normal map (green down) on the UVs."""
        n = self.image(path, True, per)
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

    def channel(self, node, i):
        split = self.new("ShaderNodeSeparateColor")
        self.link(node.outputs["Color"], split.inputs[0])
        return split.outputs[i]





def obox(a, b, t0, t1, o0, o1, z0, z1, kind, colour, alpha, inward, bevel=0.0, occludes=True):
    """A box along the plan edge a->b, from t0 to t1 along it and o0 to o1 inward of it."""
    ax, ay = a
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = inward
    def p(t, o, z):
        return (ax + ux * t + nx * o, ay + uy * t + ny * o, z)
    v = [p(t0, o0, z0), p(t1, o0, z0), p(t1, o1, z0), p(t0, o1, z0),
         p(t0, o0, z1), p(t1, o0, z1), p(t1, o1, z1), p(t0, o1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    BATCH.mesh(v, f, kind, colour, alpha, bevel, occludes, recalc=True)


def text_mesh(body, size, at, colour, kind="Bronze", alpha=0.4, bold=0.012):
    """Lettering standing proud of a wall that faces the street (-y), centred on `at`."""
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = bold
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    o = bpy.data.objects.new("txt", cu)
    scene.collection.objects.link(o)
    o.rotation_euler = (math.pi / 2, 0, 0)
    o.location = at
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.transform(o.matrix_world)
    bpy.data.objects.remove(o)
    keep(new_object_from_mesh("txt", me), kind, colour, alpha, False)



# --- Plan outlines ------------------------------------------------------------------------------
def outline(d, n=14):
    """The plan `d` inside the fascia's outline, counter-clockwise from the south-east
    corner: the east front, the north-east quarter ellipse, the step in the north wall,
    the north, west and south faces. (x along the front, y into the lot.)"""
    cx, cy = DY.CORNER
    a, b = DY.CORNER_A, DY.CORNER_B
    pts = [(d, d)]
    for i in range(n + 1):
        t = math.radians(90 * i / n)
        pts.append((cx + (a - d) * math.sin(t), cy - (b - d) * math.cos(t)))
    pts += [(DY.NX - d, cy), (DY.NX - d, D - d), (d, D - d)]
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    return out


def edges(inset, n=14):
    """[(a, b, t, inward n, length, name)] round the outline at `inset`."""
    pts = outline(inset, n)
    out = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-4:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm = (-t[1], t[0])
        name = "east" if i == 0 else "south" if i == len(pts) - 1 else "north" if i == len(pts) - 3 else \
            "west" if i == len(pts) - 2 else "jog" if i == len(pts) - 4 else "curve"
        out.append((a, b, t, nrm, L, name))
    return out


def edge_frame(e):
    a, b, t, nrm, L, name = e
    return Frame(lambda u, d, z, a=a, t=t, nrm=nrm: (a[0] + t[0] * u - nrm[0] * d, a[1] + t[1] * u - nrm[1] * d, z))


def fobox(F, u0, u1, d0, d1, z0, z1, kind="Stucco", colour=CONCRETE, alpha=0.15, bevel=0.0, occludes=True):
    """A box in a frame (any direction)."""
    if u1 - u0 < 1e-5 or d1 - d0 < 1e-5 or z1 - z0 < 1e-5:
        return
    c = [F(u, d, z) for z in (z0, z1) for d in (d0, d1) for u in (u0, u1)]
    # corner order: z, d, u -> index = z*4 + d*2 + u
    v = [c[0], c[1], c[3], c[2], c[4], c[5], c[7], c[6]]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    BATCH.mesh(v, f, kind, colour, alpha, bevel, occludes, recalc=True)


def ring_plan(outer, inner, z0, z1, kind="Stucco", colour=CONCRETE, alpha=0.15, bevel=0.05):
    plan([outer, inner], z0, z1, kind, colour, alpha, bevel)


# --- Windows ----------------------------------------------------------------------------------------
def pane_alpha(lit=0.1):
    """Which room is behind a pane (Glass: under 0.42 blinds, to 0.78 curtains, over it a dark
    room, 0.5 to 0.7 a lit one): offices, mostly dark by day."""
    if random.random() < lit:
        return random.choice((0.5, 0.6, 0.7))
    return random.choice((0.82, 0.85, 0.88, 0.9))


def window(F, u0, u1, z0, z1, d, cols, rows=1, frame=0.07, bar=0.04, lit=0.1, back=None):
    """A bronze-framed window with its glazing bars: glass at d (out from the wall plane), the
    frame just in front of it."""
    fpoly(F, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], d, "Glass", GLASS, pane_alpha(lit), occludes=False)
    e = lambda *a: fobox(F, *a, kind="Enamel", colour=FRAME, alpha=0.4)   # noqa: E731
    dp = 0.09
    e(u0, u0 + frame, d, d + dp, z0, z1)
    e(u1 - frame, u1, d, d + dp, z0, z1)
    e(u0, u1, d, d + dp, z0, z0 + frame)
    e(u0, u1, d, d + dp, z1 - frame, z1)
    for i in range(1, cols):
        u = u0 + frame + (u1 - u0 - 2 * frame) * i / cols
        e(u - bar / 2, u + bar / 2, d, d + dp * 0.7, z0 + frame, z1 - frame)
    for j in range(1, rows):
        z = z0 + frame + (z1 - z0 - 2 * frame) * j / rows
        e(u0 + frame, u1 - frame, d, d + dp * 0.7, z - bar / 2, z + bar / 2)


def pier_us(e, inset_x0):
    """Pier centres along an edge, as distances from its start."""
    a, b, t, nrm, L, name = e
    if name == "east":
        return [DY.PIER0 + k * DY.PITCH - a[0] for k in range(0, 8) if 0 < DY.PIER0 + k * DY.PITCH - a[0] < L]
    if name == "south":
        return [a[1] - (DY.PIER0 + k * DY.PITCH) for k in range(0, 8) if 0 < a[1] - (DY.PIER0 + k * DY.PITCH) < L]
    if name in ("curve", "jog"):
        return []
    n = max(1, int(round(L / DY.PITCH)))
    return [L * k / n for k in range(1, n)]


# --- The storeys ----------------------------------------------------------------------------------------
BANDS = [(3.15, DY.L2_SILL), (DY.L2_HEAD, DY.L3_SILL), (DY.L3_HEAD, DY.SOFFIT)]
LEVELS = [(DY.L2_SILL, DY.L2_HEAD, 0.3), (DY.L3_SILL, DY.L3_HEAD, 0.4)]
DRUM_X0 = 40.5            # where the solid drum begins along the front (x)
DRUM_Y1 = 20.0            # and where it ends along the north wall (y)
BALC = (3.9, 4.35)        # the portico's gallery floor


def in_drum(p):
    return p[0] >= DRUM_X0 - 1e-6 and p[1] <= DRUM_Y1 + 1e-6


def in_portico(p):
    return DY.SAIL_WALL[0] - 1e-6 <= p[0] <= DY.PORTICO[1] + 1e-6 and p[1] < 12.0


def runs(L, gone, step=0.1):
    """The stretches of 0..L where gone(u) is False."""
    out, cur = [], None
    for u in np.arange(0.0, L + step / 2, step):
        g = gone(min(u, L - 1e-3))
        if not g and cur is None:
            cur = float(u)
        if g and cur is not None:
            out.append((cur, float(u)))
            cur = None
    if cur is not None:
        out.append((cur, L))
    return out


def facades():
    """Floors 1 to 3 round the plan: bands, piers, windows."""
    P0, P1 = DY.SAIL_WALL[0] - 0.1, DY.PORTICO[1]
    for e in edges(DY.WALL_IN):
        a, b, t, nrm, L, name = e
        F = edge_frame(e)
        P = lambda u: (a[0] + t[0] * u, a[1] + t[1] * u)       # noqa: E731

        def gone(u, lvl):
            """lvl 0: ground floor; 1: below 7.5 m; 2: above."""
            p = P(u)
            if name == "east" and P0 <= p[0] <= P1:
                return True
            if lvl == 2 and ((name in ("east", "curve", "jog") and in_drum(p)) or (name == "north" and p[1] <= DRUM_Y1)):
                return True
            return False

        piers = pier_us(e, a[0])
        stops = [0.0] + piers + [L]
        # the spandrel beams
        for z0, z1, lvl in ((3.15, DY.L2_SILL, 1), (DY.L2_HEAD, 7.5, 1), (7.5, DY.L3_SILL, 2), (DY.L3_HEAD, DY.SOFFIT, 2)):
            for r0, r1 in runs(L, lambda u: gone(u, lvl)):
                fobox(F, r0, r1, -0.7, 0.4, z0, z1, bevel=0.03, alpha=0.2)
        # the backing wall, dark, behind the windows
        for r0, r1 in runs(L, lambda u: gone(u, 1)):
            fobox(F, r0, r1, -1.2, -0.7, 3.15, 7.5, kind="Stucco", colour=CONCRETE_DK, alpha=0.2)
        for r0, r1 in runs(L, lambda u: gone(u, 2)):
            fobox(F, r0, r1, -1.2, -0.7, 7.5, DY.SOFFIT, kind="Stucco", colour=CONCRETE_DK, alpha=0.2)
        gd = -(DY.GROUND_IN - DY.WALL_IN)
        for i in range(len(stops) - 1):
            ua = stops[i] + (DY.PIER_W / 2 if i > 0 else 0.0)
            ub = stops[i + 1] - (DY.PIER_W / 2 if i < len(stops) - 2 else 0.0)
            mid = (stops[i] + stops[i + 1]) / 2
            # piers from the ground to the soffit (the ground floor's columns on the same lines)
            if i > 0:
                u = stops[i]
                if not gone(u, 1):
                    fobox(F, u - DY.PIER_W / 2, u + DY.PIER_W / 2, -0.7, 0.4, DY.G0, 7.5, bevel=0.03, alpha=0.2)
                if not gone(u, 2):
                    fobox(F, u - DY.PIER_W / 2, u + DY.PIER_W / 2, -0.7, 0.4, 7.5, DY.SOFFIT, bevel=0.03, alpha=0.2)
            if ub - ua < 0.3:
                continue
            for sill, head, lit in LEVELS:
                lvl = 1 if sill < 7 else 2
                if gone(mid, lvl):
                    continue
                window(F, ua + 0.04, ub - 0.04, sill, head, -0.4, max(1, int(round((ub - ua) / 1.15))), 2, lit=lit)
            # the ground floor's glazed wall, set well back
            if not gone(mid, 0):
                window(F, ua, ub, 0.9, 3.0, gd, max(1, int(round((ub - ua) / 1.4))), 1, lit=0.12)
                fobox(F, ua, ub, gd - 0.3, gd - 0.05, DY.G0, 3.15, kind="Stucco", colour=CONCRETE_DK, alpha=0.3)
                fobox(F, ua, ub, gd - 0.05, gd + 0.2, DY.G0, 0.9, bevel=0.02, alpha=0.3)
                fobox(F, ua, ub, gd - 0.05, gd + 0.2, 3.0, 3.15, bevel=0.02, alpha=0.3)


def top_storey():
    """The recessed top row of windows between fins, under the fascia; the slab; the roof."""
    for e in edges(DY.TOPWIN_IN):
        a, b, t, nrm, L, name = e
        F = edge_frame(e)
        P = lambda u: (a[0] + t[0] * u, a[1] + t[1] * u)       # noqa: E731

        def gone(u):
            p = P(min(max(u, 0.0), L - 1e-3))
            return (in_drum(p) and name in ("east", "curve", "jog")) or (name == "north" and p[1] <= DRUM_Y1)

        piers = pier_us(e, a[0])
        stops = [0.0] + piers + [L]
        for i in range(len(stops) - 1):
            u0 = stops[i] + (0.3 if i > 0 else 0.0)
            u1 = stops[i + 1] - (0.3 if i < len(stops) - 2 else 0.0)
            if u1 - u0 < 0.3 or gone((u0 + u1) / 2):
                continue
            cols = max(1, int(round((u1 - u0) / 1.2)))
            window(F, u0 + 0.04, u1 - 0.04, DY.L4_SILL, DY.L4_HEAD, -0.3, cols, 1, lit=0.12)
            fobox(F, u0, u1, -0.55, -0.4, DY.SLAB_TOP, DY.FASCIA[0], kind="Stucco", colour=CONCRETE_DK, alpha=0.2)
            if i > 0 and not gone(stops[i]):
                fobox(F, stops[i] - 0.3, stops[i] + 0.3, -0.6, 0.7, DY.SLAB_TOP, DY.FASCIA[0], bevel=0.03, alpha=0.15)
        # sill and head beams
        ranges, cur = [], None
        for u in np.arange(0.0, L + 0.05, 0.1):
            g = gone(u)
            if not g and cur is None:
                cur = u
            if g and cur is not None:
                ranges.append((cur, u))
                cur = None
        if cur is not None:
            ranges.append((cur, L))
        for r0, r1 in ranges:
            fobox(F, r0, r1, -0.6, 0.15, DY.SLAB_TOP, DY.L4_SILL, bevel=0.02, alpha=0.2)
            fobox(F, r0, r1, -0.6, 0.15, DY.L4_HEAD, DY.FASCIA[0], bevel=0.02, alpha=0.2)


def slabs_and_roof():
    # the L4 floor slab (its soffit is the portico's ceiling), the fascia, the roof
    plan([outline(DY.SLAB_IN)], DY.SOFFIT, DY.SLAB_TOP, "Stucco", CONCRETE_DK, 0.25, 0.05)
    ring_plan(outline(0.0), outline(1.0), DY.FASCIA[0], DY.FASCIA[1], bevel=0.07)
    plan([outline(1.9)], DY.SLAB_TOP - 0.2, DY.ROOF, "Stucco", CONCRETE, 0.3, 0.03)
    plan([outline(1.0)], DY.FASCIA[0], DY.ROOF, "Stucco", CONCRETE, 0.3, 0.03)
    # the drum: a solid curved mass from the gallery floor up to the fascia, cantilevered
    cx, cy = DY.CORNER
    a, b = DY.CORNER_A, DY.CORNER_B
    pts = [(DRUM_X0, 0.0)]
    for i in range(0, 15):
        t = math.radians(90 * i / 14)
        pts.append((cx + a * math.sin(t), cy - b * math.cos(t)))
    pts += [(DY.NX, cy), (DY.NX, DRUM_Y1), (DRUM_X0, DRUM_Y1)]
    pts = [pts[0]] + [p for i, p in enumerate(pts[1:], 1) if math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 1e-4]
    plan([pts], 7.5, DY.FASCIA[0] + 0.05, "Stucco", CONCRETE, 0.2, 0.08)


def roof_top():
    """The circular skylight with its glass lattice, the penthouses."""
    x, y, r = DY.SKYLIGHT
    kerb_z = DY.ROOF
    v, f = lathe([(r + 0.45, kerb_z - 0.05), (r + 0.45, kerb_z + 0.55), (r + 0.05, kerb_z + 0.75), (r - 0.1, kerb_z + 0.75),
                  (r - 0.1, kerb_z + 0.4)], x, y, 48)
    BATCH.mesh(v, f, "Stucco", CONCRETE, 0.3, smooth=False, recalc=True)
    z = kerb_z + 0.62
    n = 48
    ring = [(x + (r - 0.05) * math.cos(math.tau * i / n), y + (r - 0.05) * math.sin(math.tau * i / n)) for i in range(n)]
    verts = [(x, y, z)] + [(p[0], p[1], z) for p in ring]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    BATCH.mesh(verts, faces, "Glass", GLASS, 0.86, occludes=False)
    for s in np.arange(-r + 0.9, r, 1.2):
        half = math.sqrt(max(0.0, (r - 0.05) ** 2 - s * s))
        BATCH.box((x + s - 0.04, y - half, z), (x + s + 0.04, y + half, z + 0.08), "Enamel", STEEL, 0.4)
        BATCH.box((x - half, y + s - 0.04, z), (x + half, y + s + 0.04, z + 0.08), "Enamel", STEEL, 0.4)
    # mechanical penthouses (estimated from the satellite view)
    BATCH.box((16.3, 23.6, DY.ROOF), (32.6, 34.2, DY.ROOF + 2.6), "Stucco", CONCRETE_DK, 0.35, 0.04)
    BATCH.box((16.1, 23.4, DY.ROOF + 2.6), (32.8, 34.4, DY.ROOF + 2.8), "Stucco", CONCRETE, 0.3, 0.03)
    v, f = lathe([(2.6, DY.ROOF), (2.6, DY.ROOF + 3.2), (2.8, DY.ROOF + 3.3)], 10.6, 23.0, 20)
    BATCH.mesh(v, f, "Stucco", CONCRETE_DK, 0.35, recalc=True)
    for ix in (0, 1, 2):
        BATCH.box((3.0 + ix * 3.6, 40.0, DY.ROOF), (5.2 + ix * 3.6, 42.2, DY.ROOF + 1.5), "Enamel", STEEL, 0.6, 0.0)


# --- The entrance ----------------------------------------------------------------------------------------
def entrance():
    E = edge_frame(edges(DY.WALL_IN)[0])        # the east front's frame: u = x - WALL_IN, d out, z
    ux = lambda x: x - DY.WALL_IN                # noqa: E731
    s0, s1 = DY.SAIL_WALL
    # the sailboat wall, solid up to the soffit, with the roundel
    fobox(E, ux(s0), ux(s1), -0.6, 0.35, 3.45, DY.SOFFIT, bevel=0.03, alpha=0.2)
    # beneath it the entrance lobby: a glazed wall set back under the slab, a slim post at each end of the wall
    fobox(E, ux(s0 - 8.0), ux(s1 + 0.2), -4.2, -3.9, DY.G0, 3.45, bevel=0.02, alpha=0.2)
    xx = s0 - 7.6
    while xx + 2.5 < s1:
        window(E, ux(xx), ux(xx + 2.5), 0.15, 3.35, -3.88, 3, 1, frame=0.1, bar=0.08, lit=0.3)
        xx += 2.65
    fobox(E, ux(s0), ux(s0 + 0.5), -0.5, 0.0, DY.G0, 3.45, bevel=0.03, alpha=0.2)
    fobox(E, ux(s1 - 0.5), ux(s1), -0.5, 0.0, DY.G0, 3.45, bevel=0.03, alpha=0.2)
    cx, cz = DY.SAIL_C
    r = DY.SAIL_R
    disc = [(ux(cx) + r * math.cos(math.tau * i / 48), cz + r * math.sin(math.tau * i / 48)) for i in range(48)]
    fpoly(E, disc, 0.37, "Enamel", NAVY, 0.3)
    # sails: a tall triangle and a short one, white, and two wave stripes
    fpoly(E, [(ux(cx) - 0.35, cz - 0.95), (ux(cx) - 0.35, cz + 1.65), (ux(cx) - 1.45, cz - 0.95)], 0.385, "Enamel", SAIL, 0.35)
    fpoly(E, [(ux(cx) - 0.2, cz - 0.95), (ux(cx) - 0.2, cz + 0.9), (ux(cx) + 0.85, cz - 0.95)], 0.385, "Enamel", SAIL, 0.35)
    for k, zz in enumerate((cz - 1.15, cz - 1.5, cz - 1.8)):
        hw = math.sqrt(max(0.05, r * r - (zz - cz) ** 2)) - 0.08
        fpoly(E, [(ux(cx) - hw, zz - 0.07), (ux(cx) + hw, zz - 0.07), (ux(cx) + hw, zz + 0.07), (ux(cx) - hw, zz + 0.07)], 0.385,
              "Enamel", SAIL, 0.35)
    # the big square column and the one behind it
    fobox(E, ux(DY.COL_BIG[0]), ux(DY.COL_BIG[1]), -1.4, 0.5, 0.0, DY.SOFFIT, bevel=0.04, alpha=0.2)
    # the portico: back wall glazed below, concrete with windows above, the gallery floor, its rail
    pa, pb = DY.PORTICO
    back = DY.PORTICO_BACK - DY.WALL_IN       # inset 11.5 -> d = -(back)
    d = -back
    fobox(E, ux(pa), ux(pb), d - 0.5, d, DY.G0, DY.SOFFIT, bevel=0.03, alpha=0.2)
    fobox(E, ux(pa), ux(pb), d, d + 0.3, 3.45, DY.SOFFIT, bevel=0.03, alpha=0.2)
    # the entrance doors: dark glass between mullions, floor to 3.4 m
    x = pa + 0.8
    while x + 2.6 < pb - 0.2:
        window(E, ux(x), ux(x + 2.6), 0.15, 3.4, d + 0.02, 3, 1, frame=0.1, bar=0.08, lit=0.35)
        x += 2.75
    # upper windows in the back wall
    for sill, head in ((DY.L2_SILL, DY.L2_HEAD), (DY.L3_SILL, DY.L3_HEAD)):
        window(E, ux(pa + 1.2), ux(pb - 1.2), sill, head, d + 0.05, 8, 2, lit=0.2)
    # the gallery floor and the second balcony, with their rails
    fobox(E, ux(pa), ux(pb), d, 0.0, BALC[0], BALC[1], bevel=0.03, alpha=0.2)
    fobox(E, ux(37.0), ux(pb), d, -0.3, 7.7, 8.15, bevel=0.03, alpha=0.2)
    for x0, x1, zz, dd in ((pa, pb, BALC[1], -0.1), (37.0, pb, 8.15, -0.4)):
        fobox(E, ux(x0), ux(x1), dd - 0.05, dd + 0.05, zz + 1.0, zz + 1.08, kind="Enamel", colour=STEEL, alpha=0.4)
        fpoly(E, [(ux(x0), zz), (ux(x1), zz), (ux(x1), zz + 1.0), (ux(x0), zz + 1.0)], dd, "Glass", (170, 190, 188), 0.3, False)
    # the drum's foot: the sloping retaining wall beside the stair, the stair's wall
    v = [(46.4, -3.0, 0.0), (47.6, -3.0, 0.0), (47.6, 3.4, 0.0), (46.4, 3.4, 0.0), (46.4, 3.4, 1.7), (47.6, 3.4, 1.7)]
    BATCH.mesh(v, [(0, 3, 2, 1), (0, 1, 5, 4)[::-1], (2, 3, 4, 5)[::-1], (0, 4, 3), (1, 2, 5)], "Stucco", CONCRETE, 0.25, recalc=True)
    # the mural on the drum (estimated drawing): a pale panel with the dark figure
    mural()


def mural():
    """The man in the top hat and bow tie on the drum (estimated drawing, after the photographs)."""
    E = edge_frame(edges(DY.WALL_IN)[0])
    ux = lambda x: x - DY.WALL_IN       # noqa: E731
    d = DY.WALL_IN + 0.03
    x0, x1, z0, z1 = 41.8, 47.2, 7.9, 13.6
    fpoly(E, [(ux(x0), z0), (ux(x1), z0), (ux(x1), z1), (ux(x0), z1)], d, "Stucco", (214, 212, 204), 0.25)
    m = ux((x0 + x1) / 2) + 0.15
    SKIN, DARK, SUIT = (52, 40, 36), (22, 20, 20), (30, 30, 34)
    def ell(cu, cz, ru, rz, colour, off, n=40):
        fpoly(E, [(cu + ru * math.cos(math.tau * i / n), cz + rz * math.sin(math.tau * i / n)) for i in range(n)], d + off, "Enamel", colour, 0.85)
    def poly(pts, colour, off):
        fpoly(E, pts, d + off, "Enamel", colour, 0.85)
    # coat and shoulders
    poly([(m - 2.45, z0), (m + 2.45, z0), (m + 2.3, z0 + 0.7), (m + 1.6, z0 + 1.15), (m + 0.7, z0 + 1.35), (m - 0.7, z0 + 1.35),
          (m - 1.6, z0 + 1.15), (m - 2.3, z0 + 0.7)], SUIT, 0.01)
    # shirt front and collar
    poly([(m - 0.55, z0 + 1.35), (m + 0.55, z0 + 1.35), (m + 0.12, z0 + 0.35), (m - 0.12, z0 + 0.35)], SAIL, 0.02)
    poly([(m - 0.75, z0 + 1.45), (m - 0.1, z0 + 1.25), (m - 0.35, z0 + 1.05)], (240, 238, 232), 0.025)
    poly([(m + 0.75, z0 + 1.45), (m + 0.1, z0 + 1.25), (m + 0.35, z0 + 1.05)], (240, 238, 232), 0.025)
    # bow tie
    poly([(m - 0.07, z0 + 1.2), (m - 0.62, z0 + 1.42), (m - 0.62, z0 + 1.0)], DARK, 0.03)
    poly([(m + 0.07, z0 + 1.2), (m + 0.62, z0 + 1.42), (m + 0.62, z0 + 1.0)], DARK, 0.03)
    ell(m, z0 + 1.2, 0.1, 0.1, DARK, 0.035, 12)
    # neck, face, eyes, mouth
    poly([(m - 0.32, z0 + 1.4), (m + 0.32, z0 + 1.4), (m + 0.34, z0 + 1.9), (m - 0.34, z0 + 1.9)], SKIN, 0.012)
    ell(m, z0 + 2.75, 0.95, 1.2, SKIN, 0.02)
    ell(m - 0.34, z0 + 2.85, 0.15, 0.08, (236, 232, 222), 0.03, 16)
    ell(m + 0.34, z0 + 2.85, 0.15, 0.08, (236, 232, 222), 0.03, 16)
    ell(m - 0.34, z0 + 2.85, 0.06, 0.06, DARK, 0.035, 12)
    ell(m + 0.34, z0 + 2.85, 0.06, 0.06, DARK, 0.035, 12)
    ell(m, z0 + 2.15, 0.34, 0.1, (150, 84, 80), 0.03, 20)
    ell(m - 0.95, z0 + 2.7, 0.17, 0.32, SKIN, 0.021, 14)
    ell(m + 0.95, z0 + 2.7, 0.17, 0.32, SKIN, 0.021, 14)
    # top hat: brim, crown, band
    ell(m, z0 + 3.62, 1.55, 0.2, DARK, 0.04)
    poly([(m - 0.98, z0 + 3.6), (m + 0.98, z0 + 3.6), (m + 0.88, z0 + 5.25), (m + 0.5, z0 + 5.45), (m - 0.5, z0 + 5.45),
          (m - 0.88, z0 + 5.25)], DARK, 0.05)
    poly([(m - 0.97, z0 + 3.72), (m + 0.97, z0 + 3.72), (m + 0.95, z0 + 4.08), (m - 0.95, z0 + 4.08)], (96, 42, 44), 0.055)


# --- Ground, planting, lamps --------------------------------------------------------------------------
def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def berm_z(x, y):
    """The lawn: level, except the berm that climbs to the wall along the east front (as far as the
    forecourt) and the south face."""
    cx, cy = DY.WALL_IN, DY.WALL_IN
    dy = cy - y              # in front of the east wall
    dx = cx - x              # in front of the south wall
    if dy <= 0 and dx <= 0:
        return DY.BERM_TOP * (1 - smooth((x - 22.0) / 4.5)) if x > 22.0 else DY.BERM_TOP
    dist = math.hypot(max(dx, 0.0), max(dy, 0.0))
    h = DY.BERM_TOP * smooth(1 - dist / 9.0) ** 1.15
    if x > 22.0:                                  # the forecourt takes over from x = 22 to 26
        h *= 1 - smooth((x - 22.0) / 4.5)
    if y > 44.0 and dx > 0:                      # the south berm dies out towards the west end
        h *= 1 - smooth((y - 44.0) / 8.0)
    return h * (1 - smooth((-8.0 - x) / 6.0)) if x < -8.0 else h


def lawn():
    x0, x1, y0, y1, step = -16.0, 74.0, -7.0, 58.0, 1.0
    nx, ny = int(round((x1 - x0) / step)), int(round((y1 - y0) / step))
    verts = [(x0 + i * step, y0 + j * step, berm_z(x0 + i * step, y0 + j * step) - 0.02) for j in range(ny + 1) for i in range(nx + 1)]
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
    BATCH.mesh(verts, faces, "Ground", LAWN, 0.05, smooth=True)


def paving():
    # the forecourt and the portico's floor: grey-pink herringbone concrete pavers
    BATCH.box((26.0, -7.0, -0.1), (50.5, 12.0, 0.04), "Ground", PAVER, 0.30, 0.0)
    BATCH.box((22.0, -7.0, -0.1), (26.0, -3.6, 0.04), "Ground", PAVER, 0.30, 0.0)
    BATCH.box((50.5, -7.0, -0.1), (53.5, 2.0, 0.04), "Ground", PAVER, 0.30, 0.0)
    # the concrete walks round the wall's foot at the drum
    BATCH.box((48.0, 3.0, -0.1), (62.0, 6.0, 0.02), "Ground", (236, 232, 232), 0.30, 0.0)
    # a walk along the street's edge of the lawn
    BATCH.box((-16.0, -7.4, -0.1), (74.0, -7.0, 0.03), "Ground", (236, 232, 232), 0.30, 0.0)
    # the sloping concrete wall beside the ramp, at the berm's end (x 25.2 to 26.6)
    v = [(25.2, -3.4, 0.0), (26.6, -3.4, 0.0), (26.6, 3.4, 0.0), (25.2, 3.4, 0.0), (25.2, 3.4, 3.2), (26.6, 3.4, 3.2)]
    BATCH.mesh(v, [(0, 3, 2, 1), (0, 1, 5, 4)[::-1], (2, 3, 4, 5)[::-1], (0, 4, 3), (1, 2, 5)], "Stucco", CONCRETE, 0.25, recalc=True)
    # the ramp's steel rail
    for y0, y1 in ((-3.2, 0.2),):
        BATCH.box((27.0, y0, 0.0), (27.06, y1, 1.05), "Enamel", STEEL, 0.4, 0.0)


def planter():
    cx, cy, r = 29.0, -3.8, 3.0
    v, f = lathe([(r - 0.32, 0.0), (r - 0.32, 0.62), (r, 0.62), (r, 0.0)], cx, cy, 48)
    BATCH.mesh(v, f, "Stucco", CONCRETE, 0.18, recalc=True)
    v, f = lathe([(0.0, 0.5), (r - 0.3, 0.5)], cx, cy, 48)
    BATCH.mesh(v, f, "Ground", (236, 234, 226), 0.82, recalc=True)
    rnd = random.Random(5)
    for k in range(6):
        a = math.tau * k / 6 + 0.3
        rr = rnd.uniform(0.0, 0.7) * (r - 0.6)
        agave(cx + rr * math.cos(a), cy + rr * math.sin(a), rnd.uniform(0.75, 1.1), k)
    text_mesh("MIAMI BEACH", 0.2, (cx, cy - r - 0.02, 0.42), NAVY, "Enamel", 0.4)
    text_mesh("CITY HALL", 0.2, (cx, cy - r - 0.02, 0.17), NAVY, "Enamel", 0.4)


def agave(x, y, s, seed):
    """Fleshy blades: wide near the base, tapering to a spine, curving out, with a creased (V) section."""
    rnd = random.Random(seed)
    cols = [(132, 166, 160), (150, 180, 168), (116, 150, 146)]
    ring = [(9, 0.10, 0.45), (8, 0.45, 0.8), (6, 0.8, 1.15)]     # (blades, lift lo, lift hi)
    for ci, (count, lo, hi) in enumerate(ring):
        verts, faces = [], []
        for k in range(count):
            a = math.tau * (k + rnd.uniform(-0.2, 0.2)) / count + ci * 0.35
            lift = rnd.uniform(lo, hi)
            L = s * rnd.uniform(0.9, 1.25) * (0.85 + 0.15 * ci)
            d = Vector((math.cos(a), math.sin(a), 0.0))
            side = d.cross(Vector((0, 0, 1)))
            base = Vector((x, y, 0.45))
            N = 9
            pts = []
            for i in range(N + 1):
                t = i / N
                pts.append(base + d * (L * 0.85 * t * (1.0 - 0.25 * lift)) + Vector((0, 0, L * (lift * 1.15 * t - 0.55 * t * t * (1.0 - lift * 0.55)))))
            rows = []
            for i, p in enumerate(pts):
                t = i / N
                tang = (pts[min(i + 1, N)] - pts[max(i - 1, 0)]).normalized()
                up = tang.cross(side).normalized()
                if up.z < 0:
                    up = -up
                w = 0.17 * s * ((1.0 - t) ** 0.75) * min(1.0, 0.45 + t * 5.0)
                crease = w * 0.55 * (1.0 - t)
                edge_l = p - side * w + up * crease * 0.55
                edge_r = p + side * w + up * crease * 0.55
                mid = p - up * crease * 0.25
                rows.append((edge_l, mid, edge_r))
            k0 = len(verts)
            for rw in rows:
                verts += [tuple(v) for v in rw]
            for i in range(N):
                for j in range(2):
                    a0 = k0 + i * 3 + j
                    faces += [(a0, a0 + 1, a0 + 4, a0 + 3), (a0 + 3, a0 + 4, a0 + 1, a0)]
        BATCH.mesh(verts, faces, "Leaf", cols[ci], 0.25, smooth=True, occludes=False)   # 0.25 = agave: the game's Leaf material keeps these blue-grey


def hedge_run(path, w, h, seed, base_z=0.0):
    """A clipped ficus hedge along a path [(x, y, z)]: a soft-cornered rounded-box section lofted along it,
    its surface wobbling a little, covered in leaf cards (the Leaf material)."""
    rnd = random.Random(seed)
    pts = []
    for (x0, y0, z0), (x1, y1, z1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        for i in range(max(1, int(L / 0.25))):
            t = i / max(1, int(L / 0.25))
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t))
    pts.append(path[-1])
    prof = [(-1.0, 0.0), (-1.0, 0.5), (-0.95, 0.72), (-0.82, 0.88), (-0.6, 0.97), (-0.3, 1.0),
            (0.3, 1.0), (0.6, 0.97), (0.82, 0.88), (0.95, 0.72), (1.0, 0.5), (1.0, 0.0)]
    verts, faces, cards = [], [], []
    m = len(prof)
    for i, (x, y, z) in enumerate(pts):
        j0, j1 = max(i - 1, 0), min(i + 1, len(pts) - 1)
        tx, ty = pts[j1][0] - pts[j0][0], pts[j1][1] - pts[j0][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        for k, (u, v) in enumerate(prof):
            wob = 1 + 0.07 * noise.noise(Vector((x * 1.3, y * 1.3, v * 1.5 + k * 0.2)))
            px, py, pz = x + nx * u * w / 2 * wob, y + ny * u * w / 2 * wob, z + v * h * wob
            verts.append((px, py, pz))
    for i in range(len(pts) - 1):
        for k in range(m - 1):
            a, b = i * m + k, (i + 1) * m + k
            faces.append((a, b, b + 1, a + 1))
    for end in (0, len(pts) - 1):
        faces.append(tuple(end * m + k for k in range(m)))
    BATCH.mesh(verts, faces, "Leaf", (50, 78, 34), 1.0, smooth=True, occludes=True, recalc=True)
    # small folded leaves over the skin, laid with the surface normal so they overlap like shingles
    for i in range(len(pts)):
        x, y, z = pts[i]
        j0, j1 = max(i - 1, 0), min(i + 1, len(pts) - 1)
        tx, ty = pts[j1][0] - pts[j0][0], pts[j1][1] - pts[j0][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        for _ in range(70):
            k = rnd.randrange(1, m - 1)
            u, v = prof[k]
            u += rnd.uniform(-0.04, 0.04)
            c = Vector((x + nx * u * w / 2 + rnd.uniform(-0.15, 0.15) * tx / tl,
                        y + ny * u * w / 2 + rnd.uniform(-0.15, 0.15) * ty / tl, z + v * h + rnd.uniform(0.0, 0.03)))
            out = Vector((nx * u, ny * u, 0.0)) + Vector((0, 0, max(0.0, (v - 0.55) * 2.2)))
            cards.append((c, out.normalized() if out.length > 1e-6 else Vector((0, 0, 1))))
    leaf_group(cards, HEDGE_LEAF, 0.05, 0.09, rnd)


def hedges():
    """Ficus hedges along the berm's crest (following its height), the low one by the ramp, beds round the drum."""
    def crest(pts):
        return [(x, y, berm_z(x, y) - 0.08) for x, y in pts]
    ys = DY.WALL_IN - 1.5
    hedge_run(crest([(x, ys) for x in np.arange(-3.0, 22.01, 2.0)]), 1.8, 1.45, 11)
    xs = DY.WALL_IN - 1.5
    hedge_run(crest([(xs, y) for y in np.arange(ys, 46.0, 2.0)]), 1.8, 1.45, 12)
    shrub(24.0, -2.2, 0.9, 2.2, 1.0, 320, 13)       # by the ramp
    for x, y, rx, ry in ((52.0, 1.0, 3.5, 1.6), (56.0, 6.0, 3.0, 2.0), (60.5, 12.0, 2.5, 3.5)):
        shrub(x, y, rx, ry, 1.0, 400, int(x))


def sign(x, y, z0, z1, w, h, colour, yaw_south=True, kind="Enamel"):
    """A post (x, y) with a plate on its street side."""
    BATCH.box((x - 0.035, y - 0.035, 0.0), (x + 0.035, y + 0.035, z1), "Enamel", STEEL, 0.4, 0.0)
    BATCH.box((x - w / 2, y - 0.06, z0), (x + w / 2, y - 0.03, z0 + h), kind, colour, 0.4, 0.01)


def furniture():
    # accessible-parking signs (blue plate on a steel post) along the walk
    for x in (13.5, 31.5, 49.0):
        sign(x, -7.1, 1.7, 2.4, 0.3, 0.45, (36, 84, 168))
    # the directional sign post by the planter: four blue plates
    px, py = 33.6, -2.6
    BATCH.box((px - 0.045, py - 0.045, 0.0), (px + 0.045, py + 0.045, 3.1), "Enamel", STEEL, 0.4, 0.0)
    for k, (z, w) in enumerate(((2.9, 0.9), (2.65, 0.8), (2.4, 0.9), (2.15, 0.7))):
        BATCH.box((px - 0.02 - w * (0.5 if k % 2 else 0.1), py - 0.075, z), (px + 0.02 + w * (0.1 if k % 2 else 0.5), py - 0.045, z + 0.2),
                  "Enamel", (30, 76, 160), 0.4, 0.01)
    # green wire bins and a pedestrian signal at the south corner
    for bx in (-6.2, -5.4):
        v, f = lathe([(0.0, 0.0), (0.27, 0.02), (0.30, 0.9), (0.31, 0.96), (0.0, 0.96)], bx, -7.7, 14)
        BATCH.mesh(v, f, "Enamel", (30, 62, 46), 0.5, smooth=True, recalc=True)
    BATCH.box((-6.9, -7.9, 0.0), (-6.8, -7.8, 3.2), "Enamel", STEEL, 0.4, 0.0)
    BATCH.box((-7.05, -8.0, 2.55), (-6.65, -7.7, 3.05), "Enamel", (28, 28, 30), 0.4, 0.02)
    BATCH.box((-6.97, -8.02, 2.78), (-6.73, -7.99, 2.98), "Neon", (255, 80, 40), 0.5, 0.0, False)
    # steel bollards along the forecourt's street edge, and the yellow tactile pad of the kerb ramp
    for x in (36.5, 39.5, 42.5, 45.5):
        v, f = lathe([(0.075, 0.0), (0.075, 0.95), (0.06, 1.0), (0.0, 1.0)], x, -7.2, 10)
        BATCH.mesh(v, f, "Enamel", STEEL, 0.4, smooth=True, recalc=True)
    BATCH.box((18.6, -7.6, 0.0), (21.0, -6.9, 0.03), "Enamel", (196, 150, 34), 0.9, 0.0)


def lamps():
    for x, y in DY.LAMPS:
        v, f = lathe([(0.14, 0.0), (0.14, 0.3), (0.08, 0.5), (0.07, 8.0), (0.09, 8.1)], x, y, 12)
        BATCH.mesh(v, f, "Enamel", STEEL, 0.4, smooth=True)
        v, f = tube_vf([(x, y, 8.0), (x, y + 0.2, 8.6), (x, y + 1.1, 9.0), (x, y + 1.9, 8.95)], 0.05, 6)
        BATCH.mesh(v, f, "Enamel", STEEL, 0.4)
        BATCH.box((x - 0.3, y + 1.6, 8.8), (x + 0.3, y + 2.4, 9.0), "Enamel", STEEL, 0.4, 0.03)
        BATCH.box((x - 0.2, y + 1.7, 8.75), (x + 0.2, y + 2.3, 8.8), "Neon", (255, 232, 200), 0.5, 0.0, False)


def planting():
    for x, y, h, seed in ((-9.0, -5.8, 12.5, 3), (36.0, -6.6, 12.0, 4),
                          (52.5, -4.5, 12.0, 5), (55.5, -1.0, 13.5, 6), (58.5, 3.0, 12.0, 7), (50.0, 8.0, 11.0, 8),
                          (62.0, -0.5, 12.5, 9), (66.0, 5.0, 11.5, 10), (63.0, 9.0, 12.0, 11), (47.5, -6.0, 10.5, 12),
                          (1.0, 11.0, 5.0, 13), (-3.0, 22.0, 5.5, 14), (-2.0, 36.0, 5.0, 15)):
        palm(x, y, h, 15, seed)
    for x, y, h, seed in ((16.5, 0.6, 3.4, 21), (20.5, 1.2, 3.0, 22)):        # the low fan palms on the berm
        palm(x, y, h, 12, seed)


def model():
    lawn()
    paving()
    planter()
    slabs_and_roof()
    facades()
    top_storey()
    entrance()
    roof_top()
    hedges()
    lamps()
    furniture()
    planting()
    BATCH.flush()


# --- The weathering and the shade, baked ----------------------------------------------------------
def weather(P, N, bvh, kind):
    """A colour multiplier at each corner: the paint's tone, stains, the streaks that run down under
    every ledge and sill, grime at the foot."""
    keys = np.round(np.concatenate([P, N], 1), 3)
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    out = np.ones((len(unique), 3))
    strong = 1.15
    up = Vector((0, 0, 1))
    for n, row in enumerate(unique):
        p, nrm = Vector(row[:3]), Vector(row[3:])
        x, y, z = p
        tone = 1 + strong * 0.07 * (noise.noise(Vector((x * 0.21, y * 0.21, z * 0.27))) * 0.7
                                     + noise.noise(Vector((x * 0.85 + 9, y * 0.85, z * 0.85))) * 0.35)
        rgb = np.array([tone, tone, tone])
        k = max(0.0, noise.noise(Vector((x * 0.33 + 11, y * 0.33 + 4, z * 0.41 + 5))) - 0.10) * 1.6 * strong
        rgb *= np.array([1.0, 1 - 0.03 * k, 1 - 0.07 * k])
        if abs(nrm.z) < 0.6:
            along = x * abs(nrm.y) + y * abs(nrm.x)
            streak = noise.noise(Vector((along * 2.3, 7.3, z * 0.09))) * 0.5 + 0.5
            hit = bvh.ray_cast(p + nrm * 0.012, up, 3.4)
            ledge = (1 - hit[3] / 3.4) if hit[0] is not None and hit[1].z < -0.3 else 0.0
            s = ledge * max(0.0, streak - 0.25) * 2.0 * strong
            rgb *= np.array([1 - 0.22 * s, 1 - 0.23 * s, 1 - 0.27 * s])
            grime = max(0.0, 1 - z / 0.9) * 0.18 + max(0.0, 1 - z / 2.4) * 0.05
            rgb *= 1 - grime
        out[n] = np.clip(rgb, 0.4, 1.1)
    return out[index.reshape(-1)]


def bake():
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [(triangles(o, dg), kind, colour, alpha, occ) for o, kind, colour, alpha, occ in PARTS]
    verts, faces = [], []
    for (P, N, _), kind, colour, alpha, occ in meshes:
        if not occ:
            continue
        start = len(verts)
        verts += [tuple(v) for v in P]
        faces += [(start + i, start + i + 1, start + i + 2) for i in range(0, len(P), 3)]
    s = len(verts)
    verts += [(-80, -90, -0.001), (160, -90, -0.001), (160, 130, -0.001), (-80, 130, -0.001)]
    faces += [(s, s + 1, s + 2), (s, s + 2, s + 3)]
    bvh = BVHTree.FromPolygons(verts, faces)
    print("BAKE", len(faces), "triangles occlude")

    out = {}
    for (P, N, U), kind, colour, alpha, occ in meshes:
        if not len(P):
            continue
        shade = kind in ("Stucco", "Ground", "Enamel", "Bronze")
        t = P.reshape(-1, 3, 3)
        longest = np.linalg.norm(t - np.roll(t, -1, 1), axis=2).max(1)
        if kind == "Stucco" and np.median(longest) > 0.3:
            n0 = len(P) // 3
            P, N = refine(P, N, lambda p, n: openness(p, n, bvh), 0.6, 2.0)
            print("REFINE", kind, n0, "->", len(P) // 3)
        elif kind == "Ground" and np.median(longest) > 1.0:
            n0 = len(P) // 3
            P, N = refine(P, N, lambda p, n: openness(p, n, bvh), 0.8, 3.0)
            print("REFINE", kind, n0, "->", len(P) // 3)
        U = np.zeros((len(P), 2))
        rgb = np.tile(lin(colour), (len(P), 1))
        a = np.full(len(P), float(alpha))
        if shade:
            open_ = openness(P, N, bvh)
            rgb = rgb * (1 - 0.62 * (1 - open_))[:, None]
        if kind == "Stucco":
            rgb = rgb * weather(P, N, bvh, kind)
        if kind == "Leaf":       # the inside of a crown or a shrub is darker
            rgb = rgb * (0.75 + 0.25 * np.array([noise.noise(Vector((p[0] * 1.7, p[1] * 1.7, p[2] * 1.7))) * 0.5 + 0.5
                                                  for p in P]))[:, None]
        C_ = np.concatenate([rgb, a[:, None]], 1)
        entry = out.setdefault(kind, [[], [], [], []])
        entry[0].append(P)
        entry[1].append(N)
        entry[2].append(C_)
        entry[3].append(U)
    return {kind: [np.concatenate(v) for v in parts] for kind, parts in out.items()}

# --- Pictures of the baked data -----------------------------------------------------
def world_uv(P):
    """World-metre UVs along each face's main axis, upright as Blender draws images."""
    t = P.reshape(-1, 3, 3)
    flat = np.repeat(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), 3, 0)
    ax = np.abs(flat)
    up = (ax[:, 2] >= ax[:, 0]) & (ax[:, 2] >= ax[:, 1])
    side = ~up & (ax[:, 0] >= ax[:, 1])
    front = ~up & ~side
    U = np.zeros((len(P), 2))
    U[up] = P[up][:, [0, 1]]
    U[side] = np.stack([P[side, 1] * np.where(flat[side, 0] > 0, 1, -1), P[side, 2]], 1)
    U[front] = np.stack([P[front, 0] * np.where(flat[front, 1] > 0, -1, 1), P[front, 2]], 1)
    return U


def scaled_uv(g, su, sv):
    coord = g.new("ShaderNodeUVMap", uv_map="uv")
    scale = g.new("ShaderNodeVectorMath", operation="MULTIPLY")
    g.link(coord.outputs["UV"], scale.inputs[0])
    scale.inputs[1].default_value = (1 / su, 1 / sv, 1)
    return scale.outputs[0]


def preview_material(kind, night):
    g = Nodes(kind)
    bsdf = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    bsdf.inputs["Roughness"].default_value = {"Ground": 0.9, "Leaf": 0.6, "Neon": 0.15}.get(kind, 0.6)
    if kind == "Stucco":
        base = g.times(colour, g.variation(os.path.join(GROUND, "T_Stucco_C.png"), 2.0, 0.55))
        g.link(g.normal(os.path.join(GROUND, "T_Stucco_N.png"), 2.0, 0.7), bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.85
    elif kind == "Ground":
        lawn = g.image(os.path.join(GROUND, "T_Lawn_C.png"), per=2.0)
        pave = g.image(os.path.join(GROUND, "T_Pavers_C.png"), per=2.0)
        walk = g.math("GREATER_THAN", alpha, 0.15)
        bw = g.new("ShaderNodeRGBToBW")
        g.link(pave.outputs["Color"], bw.inputs["Color"])
        pale = g.math("MULTIPLY", g.math("GREATER_THAN", alpha, 0.28), g.math("LESS_THAN", alpha, 0.35))
        pave_c = g.mix(pale, pave.outputs["Color"], g.times(g.mix(0.55, pave.outputs["Color"], bw.outputs["Val"]), 1.85))
        base = g.times(g.times(colour, g.mix(g.math("GREATER_THAN", alpha, 0.15), g.times(lawn.outputs["Color"], 1.7), 1.0)), g.mix(walk, 1.0, pave_c))
        g.link(g.normal(os.path.join(GROUND, "T_Pavers_N.png"), 2.0, 1.0), bsdf.inputs["Normal"])
    elif kind == "Enamel":
        g.link(alpha, bsdf.inputs["Roughness"])
    elif kind == "Bronze":
        bsdf.inputs["Metallic"].default_value = 0.35
        bsdf.inputs["Roughness"].default_value = 0.42
    elif kind == "Glass":     # as M_LandmarkGlass with a dark room behind
        dark = g.new("ShaderNodeRGB")
        dark.outputs[0].default_value = (0.05, 0.05, 0.055, 1)
        base = g.mix(0.55, g.times(colour, 0.12), dark.outputs[0])
        bsdf.inputs["Roughness"].default_value = 0.06
        if night:       # lit rooms (alpha under 0.78) glow warm, as the game's Glass does
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.68, 0.36, 1)
            g.link(g.math("MULTIPLY", g.math("LESS_THAN", alpha, 0.78), 1.3), bsdf.inputs["Emission Strength"])
    elif kind == "Neon":
        glass = g.new("ShaderNodeRGB")
        glass.outputs[0].default_value = (0.85, 0.88, 0.9, 1)
        base = g.mix(0.35, glass.outputs[0], colour)
        if night:
            g.link(colour, bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = DY.NEON_BRIGHTNESS
    g.link(base, bsdf.inputs["Base Color"])
    return g.m




def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C_, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C_.astype(np.float32).ravel())
        for p in me.polygons:
            p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(v) for v in N])
        U = world_uv(P)
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # the ground beyond the lot, and Convention Center Drive (its road is about y -26 to -9)
    for name, quad, c in (("ground", (-250, -250, 300, 300, -0.03), 0.2),
                          ("road", (-250, -25.5, 300, -9.5, -0.02), 0.045),
                          ("walk", (-250, -9.5, 300, -7.4, -0.015), 0.4)):
        x0, y0, x1, y1, z = quad
        o = new_object(name, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)])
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
    bg.inputs["Strength"].default_value = 1.0 if night else 0.85
    if not night:
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.6, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # morning sun from the east-south-east: the front faces east, so it is lit (the sun travels towards +y)
        o.rotation_euler = Vector((0.35, 0.85, -0.65)).to_track_quat("-Z", "Y").to_euler()
    else:
        for L in DY.lights():
            colour = L["colour"]
            if L["kind"] == "rect":
                area_light(L["at"], L["aim"], (L["width"], L["height"]), colour, L["lumens"] * 0.22)
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = L["lumens"] * 0.2, lin(colour)
                d.shadow_soft_size = 0.05
                o = bpy.data.objects.new("p", d)
                scene.collection.objects.link(o)
                o.location = L["at"]


def area_light(at, aim, size, colour, watts):
    d = bpy.data.lights.new("a", "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    d.energy, d.color = watts, lin(colour)
    o = bpy.data.objects.new("a", d)
    scene.collection.objects.link(o)
    o.location = at
    o.rotation_euler = Vector(aim).to_track_quat("-Z", "Y").to_euler()


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 1000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def match_camera(name):
    """The Street View camera: 2.5 m up at the panorama, the compass heading turned into the model's frame."""
    pano, heading, tilt, fov, _ = DY.MATCHES[name]
    px, py = DY.PANOS[pano]
    h = math.radians(heading - DY.BEARING)
    pitch = math.radians(tilt - 90.0)
    d = Vector((math.cos(h) * math.cos(pitch), -math.sin(h) * math.cos(pitch), math.sin(pitch)))
    eye = Vector((px, py, 2.5))
    camera(eye, eye + d, fov, (1491, 812))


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
    scene.cycles.transparent_max_bounces = 64
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


VIEWS = {
    "day": ((60.0, -52.0, 1.7), (28.0, 0.0, 7.0), 40, (1600, 1000)),
    "street": ((-26.0, -15.0, 1.7), (34.0, -2.0, 7.0), 50, (1600, 1000)),
    "close": ((34.0, -12.0, 1.7), (34.0, 0.0, 4.5), 55, (1500, 1000)),
    "drum": ((74.0, -14.0, 1.7), (50.0, 6.0, 8.0), 50, (1500, 1000)),
    "mural": ((52.0, -26.0, 1.7), (44.5, 0.0, 9.0), 46, (1500, 1000)),
    "side": ((-30.0, 20.0, 1.7), (30.0, 28.0, 7.0), 46, (1600, 1000)),
    "aerial": ((100.0, -70.0, 55.0), (32.0, 18.0, 4.0), 36, (1600, 1100)),
}


def main():
    model()
    print("PARTS", len(PARTS))
    data = bake()
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(DY.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {kind: len(v[0]) // 3 for kind, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))

    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 96
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            if view.startswith("match"):
                match_camera(view)
            else:
                camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "city_hall.blend"))


main()
