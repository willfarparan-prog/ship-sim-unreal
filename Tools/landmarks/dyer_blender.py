"""Models the Old Federal Building (dyer.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with
their colours, soft shadow baked in (the game has no bounced light to make it).

  blender -b --factory-startup -P Tools/landmarks/dyer_blender.py [-- --render day night street match]

Writes models/dyer_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/dyer/ (and dyer.blend there, to look round it). The keystone,
its joints, the weathering and the roof tile are Tools/textures/dyer_maps.py's.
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
import dyer as DY  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "dyer")
TEX = os.path.join(HERE, "models", "dyer_tex")
GROUND = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(1933)

W, D, MID, B = DY.W, DY.D, DY.MID, DY.B

# --- Colours (sRGB; the keystone's own colour is in its texture) -----------------------
KEY = (236, 240, 240)           # coursed keystone walls
CARVE = (242, 245, 245)         # columns, mouldings, carving
BUFF = (246, 232, 208)          # the Floridene buff marble panels and door surrounds
STEP = (232, 229, 220)
FRAME = (58, 64, 62)            # dark bronze: door frames, rails
LIGHT = (206, 210, 206)         # the arched and attic windows' cast aluminium, painted pale
SASH = (118, 132, 124)          # the ground floor's, grey-green
GLASS = (40, 48, 52)
BRONZE = (150, 112, 74)
IRON = (34, 36, 36)
BAND = (52, 52, 48)             # the frieze's dark inscription band (blank today)
ROOFING = (224, 224, 218)
TILE = (196, 168, 160)          # over the tile texture: weathered, duller than new
CONCRETE = (255, 248, 240)
POLE = (214, 216, 216)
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


def A(lo, hi, colour=KEY, va=1.0, bevel=0.012):
    """A block of keystone (va: how much of the coursed joints it shows)."""
    BATCH.box(lo, hi, "Ashlar", colour, va, bevel)


# --- Frames: u along a wall, d out from it towards the street, z up ----------------
class Frame:
    def __init__(self, f):
        self.f = f

    def __call__(self, u, d, z):
        return self.f(u, d, z)

    def out(self):
        return Vector(self.f(0, 1, 0)) - Vector(self.f(0, 0, 0))


FRONT = Frame(lambda u, d, z: (u, -d, z))
SOUTH = Frame(lambda u, d, z: (-d, u, z))
BACK = Frame(lambda u, d, z: (u, D + d, z))


def fbox(F, u0, u1, d0, d1, z0, z1, kind="Ashlar", colour=KEY, alpha=1.0, bevel=0.012, occludes=True):
    a, b = F(u0, d0, z0), F(u1, d1, z1)
    BATCH.box(tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b)), kind, colour, alpha,
              bevel, occludes)


def fslab(F, rings, d0, d1, kind="Ashlar", colour=KEY, alpha=1.0, bevel=0.015):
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


# --- Relief carving: a height field laid on a wall ---------------------------------
def relief(F, u0, u1, z0, z1, d, depth, field, res=0.03, top=None, colour=CARVE, kind="Ashlar", alpha=0.0):
    """field(u, z) (arrays, metres) -> 0..1 raised `depth` out of the wall at d.
    `top(u)` bends the panel's upper edge to a silhouette."""
    nu, nv = max(2, int(round((u1 - u0) / res))), max(2, int(round((z1 - z0) / res)))
    us = np.linspace(u0, u1, nu + 1)
    tops = np.array([top(u) for u in us]) if top else np.full(nu + 1, z1)
    T = np.linspace(0, 1, nv + 1)[:, None]
    U = np.repeat(us[None, :], nv + 1, 0)
    Z = z0 + T * (tops[None, :] - z0)
    H = np.clip(field(U, Z), 0, 1.5)
    H[0, :] = H[:, 0] = H[:, -1] = 0
    if top is None:
        H[-1, :] = 0
    verts = [F(U[j, i], d + depth * H[j, i], Z[j, i]) for j in range(nv + 1) for i in range(nu + 1)]
    faces = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
             for j in range(nv) for i in range(nu)]
    BATCH.mesh(verts, _turned(verts, faces, F.out()), kind, colour, alpha, smooth=True)


def _turned(verts, faces, out):
    a, b, c = (Vector(verts[i]) for i in faces[0][:3])
    return faces if (b - a).cross(c - a).dot(out) >= 0 else [f[::-1] for f in faces]


def dome(u, z, cu, cz, ru, rz=None):
    rz = rz or ru
    d = ((u - cu) / ru) ** 2 + ((z - cz) / rz) ** 2
    return np.sqrt(np.clip(1 - d, 0, 1))


def ring(u, z, cu, cz, r, w):
    d = np.sqrt((u - cu) ** 2 + (z - cz) ** 2)
    return np.exp(-((d - r) / w) ** 2)


def ridge(u, z, pts, w):
    """A rounded rib along a polyline."""
    best = np.full(u.shape, 1e9)
    for (a, b), (c, e) in zip(pts[:-1], pts[1:]):
        du, dz = c - a, e - b
        L2 = du * du + dz * dz + 1e-12
        t = np.clip(((u - a) * du + (z - b) * dz) / L2, 0, 1)
        best = np.minimum(best, (u - a - t * du) ** 2 + (z - b - t * dz) ** 2)
    return np.sqrt(np.clip(1 - best / (w * w), 0, 1))


def leafy(u, z, cu, cz, length, width, angle):
    """A pointed leaf with a midrib."""
    ca, sa = math.cos(angle), math.sin(angle)
    a = (u - cu) * ca + (z - cz) * sa
    b = -(u - cu) * sa + (z - cz) * ca
    t = np.clip(a / length, 0, 1)
    half = width * np.sin(np.pi * t) ** 0.8
    inside = np.clip(1 - (b / (half + 1e-6)) ** 2, 0, 1) * (a > 0) * (a < length)
    return np.sqrt(inside) * (0.75 + 0.25 * np.exp(-(b / (0.15 * width)) ** 2))


def spiral_pts(cu, cz, r0, r1, a0, turns, steps=28):
    return [(cu + (r0 + (r1 - r0) * i / steps) * math.cos(a0 + math.tau * turns * i / steps),
             cz + (r0 + (r1 - r0) * i / steps) * math.sin(a0 + math.tau * turns * i / steps)) for i in range(steps + 1)]


def frame_band(u, z, u0, u1, z0, z1, w):
    """A raised fillet round a rectangle."""
    edge = np.minimum(np.minimum(u - u0, u1 - u), np.minimum(z - z0, z1 - z))
    return np.clip(1 - np.abs(edge - w) / w, 0, 1) ** 0.7


def spandrel_field(cu, cz, hw, hh):
    """The carved buff panel between the floors: a fillet, a rosette in a wreath,
    and a swag of leaves to each side."""
    def f(u, z):
        x, y = u - cu, z - cz
        h = frame_band(x, y, -hw, hw, -hh, hh, 0.04) * 0.55
        h = np.maximum(h, ring(x, y, 0, 0, 0.34, 0.035))
        h = np.maximum(h, ring(x, y, 0, 0, 0.27, 0.02) * 0.7)
        for k in range(12):                    # the wreath
            a = math.tau * k / 12
            h = np.maximum(h, leafy(x, y, 0.27 * math.cos(a), 0.27 * math.sin(a), 0.12, 0.035, a + 1.9) * 0.8)
        for k in range(8):                     # the rosette
            a = math.tau * k / 8 + 0.2
            h = np.maximum(h, leafy(x, y, 0, 0, 0.2, 0.06, a) * (0.9 - 0.3 * np.hypot(x, y) / 0.2))
        h = np.maximum(h, dome(x, y, 0, 0, 0.06) * 1.1)
        for s in (-1, 1):                      # swags hung from rosettes at the corners
            a0, a1 = s * (hw - 0.14), s * 0.42
            pts = [(a0 + (a1 - a0) * t, hh - 0.2 - 0.22 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)]
            h = np.maximum(h, ridge(x, y, pts, 0.05) * 0.7)
            for t in np.linspace(0.08, 0.92, 7):
                pu, pz = a0 + (a1 - a0) * t, hh - 0.2 - 0.22 * math.sin(math.pi * t)
                h = np.maximum(h, dome(x, y, pu, pz, 0.045, 0.06) * 0.85)
            h = np.maximum(h, dome(x, y, a0, hh - 0.2, 0.07) * 0.9)
            h = np.maximum(h, ridge(x, y, [(a0, hh - 0.27), (a0 + s * 0.02, -hh + 0.15)], 0.025) * 0.5)
        return h
    return f


def roundel_field(cu, cz, r, star=True):
    def f(u, z):
        x, y = u - cu, z - cz
        h = np.maximum(ring(x, y, 0, 0, r * 0.88, r * 0.07), dome(x, y, 0, 0, r * 0.72) * 0.45)
        if star:
            for k in range(16):
                a = math.tau * k / 16
                h = np.maximum(h, leafy(x, y, 0, 0, r * 0.66, r * 0.1, a) * 0.8)
        return np.maximum(h, dome(x, y, 0, 0, r * 0.16) * 1.0)
    return f


def mask_field(cu, cz, s=1.0):
    """A mascaron: a lion's mask in a ruff of leaves, `s` scales it (0.5 m high at 1)."""
    def f(u, z):
        x, y = (u - cu) / s, (z - cz) / s
        h = dome(x, y, 0, 0, 0.17, 0.22) * 0.85                       # the head
        for k in range(14):                                          # the mane
            a = math.tau * k / 14 + 0.1
            h = np.maximum(h, leafy(x, y, 0.13 * math.cos(a), 0.16 * math.sin(a), 0.12, 0.04, a) * 0.6)
        h = h - 0.35 * (dome(x, y, -0.065, 0.05, 0.035, 0.022) + dome(x, y, 0.065, 0.05, 0.035, 0.022))   # eyes
        h = np.maximum(h, ridge(x, y, [(0, 0.06), (0, -0.04)], 0.03) * 1.0)                              # nose
        h = np.maximum(h, ridge(x, y, [(-0.08, 0.085), (0.08, 0.085)], 0.018) * 0.95)                     # brow
        h = h - 0.3 * ridge(x, y, [(-0.06, -0.1), (0, -0.085), (0.06, -0.1)], 0.015)                      # mouth
        h = np.maximum(h, dome(x, y, 0, -0.2, 0.05, 0.035) * 0.6)                                         # ring
        return h
    return f


def shield_field(cu, cz, w, hgt):
    def f(u, z):
        x, y = (u - cu) / w, (z - cz) / hgt           # -0.5..0.5 across, -0.5..0.5 up
        top = y < 0.4
        side = np.abs(x) < 0.5 * np.where(y > -0.1, 1, np.sqrt(np.clip(1 - ((y + 0.1) / 0.4) ** 2, 0, 1)))
        inside = (top & side & (y > -0.5)).astype(float)
        stripes = 0.85 + 0.15 * (np.sin(x * 40) > 0) * (y < 0.15)
        chief = (y >= 0.15) * 0.05
        return inside * (stripes + chief) + frame_band(x, y, -0.5, 0.5, -0.5, 0.4, 0.04) * 0.3 * inside
    return f


def bird_field(cu, cz, s, look):
    """A pelican in profile (look = 1: facing +u), `s` its height."""
    def f(u, z):
        x, y = look * (u - cu) / s, (z - cz) / s
        h = dome(x, y, -0.05, -0.1, 0.42, 0.22) * 0.9                                  # body
        h = np.maximum(h, ridge(x, y, [(0.25, -0.05), (0.32, 0.2), (0.28, 0.36)], 0.07) * 0.8)   # neck
        h = np.maximum(h, dome(x, y, 0.3, 0.38, 0.09, 0.08))                           # head
        h = np.maximum(h, ridge(x, y, [(0.36, 0.38), (0.62, 0.22)], 0.04) * 0.75)     # bill
        h = np.maximum(h, dome(x, y, 0.55, 0.2, 0.07, 0.05) * 0.6)                     # pouch
        for k in range(4):                                                             # wing feathers
            h = np.maximum(h, leafy(x, y, 0.15 - 0.1 * k, 0.0, 0.42, 0.05, math.pi + 0.25) * (0.95 - 0.08 * k))
        h = np.maximum(h, ridge(x, y, [(-0.05, -0.3), (-0.08, -0.48)], 0.03) * 0.6)    # legs
        h = np.maximum(h, ridge(x, y, [(0.1, -0.3), (0.12, -0.48)], 0.03) * 0.6)
        return h
    return f


# --- Columns and capitals ------------------------------------------------------------
CAPS = Acc()      # all the capitals: one smooth mesh
SHAFTS = Acc()


def acanthus(a, bell_r, z0, h, top, bulge, width, res):
    nu, nv = res
    k = h / 0.95
    verts, faces = [], []
    for side in (0, 1):
        for j in range(nv + 1):
            t = j / nv
            zt = z0 + h * top * t
            base = bell_r(min((zt - z0) / (0.84 * h), 1.0))
            out = base + 0.012 * k + bulge * k * math.sin(math.pi * t * 0.9) + 0.11 * k * max(0.0, t - 0.7) ** 2 / 0.09
            z = zt - 0.07 * k * max(0.0, (t - 0.8) / 0.2) ** 2
            w = width * (0.45 + 0.55 * math.sin(math.pi * (0.2 + 0.75 * t))) * (1 - 0.6 * max(0.0, (t - 0.75) / 0.25))
            w *= 1 + 0.12 * math.cos(t * nv * math.pi)
            for i in range(nu + 1):
                s = -1 + 2 * i / nu
                o = out + 0.035 * k * s * s - (0.016 * k if side else 0.0)
                da = s * w / 2 / max(o, 0.05)
                verts.append((o * math.cos(a + da), o * math.sin(a + da), z + 0.03 * k * s * s * t))
    m = (nu + 1) * (nv + 1)
    for j in range(nv):
        for i in range(nu):
            q = (j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
            faces.append(q)
            faces.append(tuple(m + x for x in q[::-1]))
    return verts, faces


def capital(cx, cy, z0, r=0.47, h=0.95, squash=1.0, segs=20, res=(4, 5)):
    """A Corinthian capital: the bell, two rows of eight acanthus leaves, stalks
    rising to volutes under the abacus's horns, the concave abacus and its flowers."""
    acc = Acc()
    k = r / 0.47
    bell_r = lambda t: r * (1.0 + 0.2 * t ** 1.5)   # noqa: E731
    acc.add(lathe([(bell_r(t), z0 + t * 0.84 * h) for t in np.linspace(0, 1, 6)], 0, 0, segs))
    for row, (top, off, bulge, wf) in enumerate(((0.38, math.pi / 8, 0.05, 1.05), (0.66, 0.0, 0.07, 1.12))):
        for i in range(8):
            acc.add(acanthus(off + math.tau * i / 8, bell_r, z0, h, top, bulge, math.tau * r / 8 * wf, res))
    A_ = r * 1.55
    zc = z0 + 0.84 * h
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        ca, sa = math.cos(a), math.sin(a)
        rc, zv, R0 = A_ * math.sqrt(2) - 0.13 * k, zc - 0.1 * k, 0.1 * k
        path = [(r * 1.12, z0 + 0.6 * h), (r * 1.22, z0 + 0.72 * h), (rc - 0.06 * k, zv + R0 * 0.95)]
        path += [(rc + R * math.cos(th), zv + R * math.sin(th))
                 for th, R in zip(np.linspace(math.pi / 2, math.pi / 2 - 1.7 * math.tau, 26), np.linspace(R0, 0.025 * k, 26))]
        acc.add(tube_vf([(rr * ca, rr * sa, zz) for rr, zz in path], 0.024 * k, 6))
        # the pair of helices meeting under each flower
        b = a + math.pi / 4
        cb, sb = math.cos(b), math.sin(b)
        for s in (-1, 1):
            tb, tc = -sb * s, cb * s
            pts = [(r * 1.2, 0.02 * k, z0 + 0.66 * h), (r * 1.3, 0.1 * k, zc - 0.08 * k), (r * 1.35, 0.14 * k, zc - 0.03 * k)]
            acc.add(tube_vf([(p * cb + q * tb, p * sb + q * tc, zz) for p, q, zz in pts], 0.018 * k, 5))
        acc.add(blob_vf((A_ * 1.02 * cb, A_ * 1.02 * sb, zc + 0.07 * h), (0.07 * k, 0.07 * k, 0.07 * k)))
    V = [(cx + x, cy + y * squash, z) for x, y, z in acc.v]
    CAPS.add((V, acc.f))
    # the abacus, its sides hollowed
    out = []
    for i in range(4):
        phi = i * math.pi / 2
        n_, t_ = (math.cos(phi), math.sin(phi)), (-math.sin(phi), math.cos(phi))
        for u in np.linspace(-1, 1, 9):
            nn, tt = A_ - 0.07 * k * (1 - u * u), u * (A_ - 0.06 * k)
            out.append((nn * n_[0] + tt * t_[0], nn * n_[1] + tt * t_[1]))
    for z_a, z_b, grow in ((zc, zc + 0.08 * h, 0.0), (zc + 0.08 * h, zc + 0.16 * h, 0.03 * k)):
        ring_ = [(x * (1 + grow / A_), y * (1 + grow / A_)) for x, y in out]
        v, f = extrude([ring_], z_a, z_b, lambda u, w, d: (cx + u, cy + w * squash, d))
        BATCH.mesh(v, f, "Ashlar", CARVE, 0.0, 0.01, recalc=True)


def column(cx, cy, z0, z_cap, r0=0.55, r1=0.47, segs=24, plinth=True):
    """An Attic base on a square plinth and a smooth shaft with its swell."""
    k = r0 / 0.55
    if plinth:
        A((cx - 0.68 * k, cy - 0.68 * k, z0), (cx + 0.68 * k, cy + 0.68 * k, z0 + 0.32 * k), CARVE, 0.0, 0.015)
        p = z0 + 0.32 * k
    else:
        p = z0
    prof = [(0.0, p), (0.61 * k, p), (0.667 * k, p + 0.023 * k), (0.69 * k, p + 0.08 * k), (0.667 * k, p + 0.137 * k),
            (0.61 * k, p + 0.16 * k), (0.585 * k, p + 0.17 * k), (0.572 * k, p + 0.2 * k), (0.59 * k, p + 0.23 * k),
            (0.618 * k, p + 0.255 * k), (0.618 * k, p + 0.285 * k), (0.585 * k, p + 0.305 * k), (r0, p + 0.33 * k)]
    zs, zt = p + 0.33 * k, z_cap - 0.11
    for t in np.linspace(0, 1, 11)[1:]:
        swell = 0.0 if t < 0.33 else ((t - 0.33) / 0.67) ** 1.3
        prof.append((r0 + (r1 - r0) * swell, zs + (zt - zs) * t))
    prof += [(r1 + 0.045, zt + 0.015), (r1 + 0.05, zt + 0.045), (r1 + 0.045, zt + 0.075), (r1, zt + 0.09),
             (r1, z_cap), (0.0, z_cap)]
    v, f = lathe(prof[1:-1], cx, cy, segs)
    SHAFTS.add((v, f))


# --- Windows ---------------------------------------------------------------------------
def pane_alpha():
    """Dark empty rooms (the building has been empty since 2008)."""
    return random.choice((0.8, 0.82, 0.84))


def window(F, u0, u1, z0, z1, d, cols, rows, arch=False, frame=0.075, bar=0.032, fan=4, colour=LIGHT):
    """A cast aluminium window with its glazing bars, the glass at d (out from
    the wall's plane), the bars just in front."""
    al = pane_alpha()
    um, half = (u0 + u1) / 2, (u1 - u0) / 2
    zs = z1 - half if arch else z1
    if arch:
        pts = [(u0, z0), (u1, z0)] + arc2(um, zs, half, half, 0, 180, 16)
    else:
        pts = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
    fpoly(F, pts, d, "Glass", GLASS, al, occludes=False)
    e = lambda *a: fbox(F, *a, kind="Enamel", colour=colour, alpha=0.45, bevel=0.0)   # noqa: E731
    e(u0, u0 + frame, d, d + 0.07, z0, zs)
    e(u1 - frame, u1, d, d + 0.07, z0, zs)
    e(u0, u1, d, d + 0.07, z0, z0 + frame)
    if not arch:
        e(u0, u1, d, d + 0.07, z1 - frame, z1)
    for i in range(1, cols):
        u = u0 + frame + (u1 - u0 - 2 * frame) * i / cols
        e(u - bar / 2, u + bar / 2, d, d + 0.045, z0 + frame, zs)
    for j in range(1, rows):
        z = z0 + frame + (zs - z0 - frame) * j / rows
        e(u0 + frame, u1 - frame, d, d + 0.045, z - bar / 2, z + bar / 2)
    if arch:
        e(u0 + frame, u1 - frame, d, d + 0.07, zs - frame / 2, zs + frame / 2)
        acc = Acc()
        acc.add(tube_vf([F(u, d + 0.035, z) for u, z in arc2(um, zs, half - frame / 2, half - frame / 2, 0, 180, 20)],
                        frame * 0.6, 4))
        acc.add(tube_vf([F(u, d + 0.025, z) for u, z in arc2(um, zs, half * 0.45, half * 0.45, 0, 180, 12)], bar * 0.6, 4))
        for i in range(1, fan):
            a = math.pi * i / fan
            acc.add(tube_vf([F(um + half * 0.45 * math.cos(a), d + 0.025, zs + half * 0.45 * math.sin(a)),
                             F(um + (half - frame) * math.cos(a), d + 0.025, zs + (half - frame) * math.sin(a))],
                            bar * 0.6, 4))
        BATCH.mesh(acc.v, acc.f, "Enamel", colour, 0.45)


# --- The podium ------------------------------------------------------------------------
def podium():
    x0, x1 = DY.BLOCK[0], W - DY.BLOCK[0]
    holes = [rect(c - 0.5, 0.75, c + 0.5, 1.45) for c in DY.bay_centres()]
    holes += [rect((a + b) / 2 - 0.5, 0.75, (a + b) / 2 + 0.5, 1.45) for a, b in DY.block_spans()]
    fslab(FRONT, [rect(x0, 0.45, x1, B - 0.22)] + holes, 1.2, 1.5)
    A((x0, -1.2, 0.0), (x1, 0.7, B), KEY, 1.0, 0.0)
    fbox(FRONT, x0, x1, 1.45, 1.62, 0.0, 0.45, colour=KEY, alpha=0.0, bevel=0.03)
    fbox(FRONT, x0, x1, 1.45, 1.6, B - 0.22, B - 0.1, colour=CARVE, alpha=0.0, bevel=0.03)
    fbox(FRONT, x0, x1, 1.45, 1.66, B - 0.1, B, colour=CARVE, alpha=0.0, bevel=0.03)
    for h in holes:
        a, b = h[0][0], h[1][0]
        fbox(FRONT, a, b, 1.25, 1.27, 0.75, 1.45, "Glass", GLASS, 0.82, 0.0, False)
        for u in np.arange(a + 0.1, b - 0.05, 0.11):
            fbox(FRONT, u - 0.011, u + 0.011, 1.3, 1.33, 0.75, 1.45, "Enamel", IRON, 0.5, 0.0)
        for z in (0.95, 1.25):
            fbox(FRONT, a, b, 1.3, 1.34, z - 0.015, z + 0.015, "Enamel", IRON, 0.5, 0.0)


# --- The colonnade ---------------------------------------------------------------------
def arch_wall(F, c, r, zs, ztop, d0, d1, colour=KEY, va=1.0):
    """The spandrel over an arch as quads between the arch and its square: a
    fan from the curve to the rectangle's sides and top."""
    steps = 16
    verts, faces = [], []
    for d in (d0, d1):
        for i in range(steps + 1):
            a = math.radians(180 - 180 * i / steps)
            u, w = math.cos(a), math.sin(a)
            verts.append(F(c + r * u, d, zs + r * w))
            # the matching point on the square: up the side, then across the top
            t = i / steps
            if t < 0.25:
                verts.append(F(c - r, d, zs + (ztop - zs) * t / 0.25))
            elif t > 0.75:
                verts.append(F(c + r, d, zs + (ztop - zs) * (1 - t) / 0.25))
            else:
                verts.append(F(c - r + 2 * r * (t - 0.25) / 0.5, d, ztop))
    n = 2 * (steps + 1)
    for i in range(steps):
        a, b = 2 * i, 2 * (i + 1)
        faces.append((a, b, b + 1, a + 1))
        faces.append((n + a + 1, n + b + 1, n + b, n + a))
        faces.append((n + a, n + b, b, a))                    # the soffit
    # the top corners above the springing
    o = new_object("arch", verts, faces, recalc=True)
    bevelled(o, 0.01)
    keep(o, "Ashlar", colour, va)


def annulus(F, c, zs, r0, r1, d0, d1, a0=0, a1=180, colour=CARVE, va=0.0, bevel=0.012, steps=20):
    outer = arc2(c, zs, r1, r1, a0, a1, steps)
    inner = arc2(c, zs, r0, r0, a1, a0, steps)
    fslab(F, [outer + inner], d0, d1, colour=colour, alpha=va, bevel=bevel)


def colonnade():
    ow = DY.OPENING_W / 2
    zs = B + DY.ARCH_SPRING
    ztop = B + DY.ARCHITRAVE[0]
    cs = DY.bay_centres()
    edges = [DY.COLONNADE[0]] + [x for c in cs for x in (c - ow, c + ow)] + [DY.COLONNADE[1]]
    for a, b in zip(edges[0::2], edges[1::2]):
        A((a, 0.0, B), (b, DY.WALL_T, ztop), KEY, 1.0, 0.012)
    for x in DY.column_xs():
        column(x, DY.COLUMN_Y, B, B + DY.CAPITAL[0])
        capital(x, DY.COLUMN_Y, B + DY.CAPITAL[0], 0.47, DY.CAPITAL[1] - DY.CAPITAL[0])
    aw = DY.ARCH_W / 2
    for c in cs:
        arch_wall(FRONT, c, ow, zs, ztop, 0.0, -DY.WALL_T)
        # the archivolt and its keystone, the imposts
        annulus(FRONT, c, zs, ow, ow + 0.2, -0.02, 0.05, colour=CARVE)
        annulus(FRONT, c, zs, ow + 0.2, ow + 0.26, -0.02, 0.08, colour=CARVE)
        fbox(FRONT, c - 0.16, c + 0.16, -0.02, 0.14, zs + ow - 0.08, zs + ow + 0.42, colour=CARVE, alpha=0.0, bevel=0.02)
        for s in (-1, 1):
            fbox(FRONT, c + s * ow - 0.08 if s > 0 else c - ow - 0.26, c + ow + 0.26 if s > 0 else c - ow + 0.08,
                 -0.02, 0.06, zs - 0.2, zs, colour=CARVE, alpha=0.0, bevel=0.015)
        # the infill set back in the opening: jambs, the sill under the lower window,
        # the carved panel, the ring round the arched window
        y0, y1 = -0.3, -0.45
        for s in (-1, 1):
            fbox(FRONT, min(c + s * aw, c + s * ow), max(c + s * aw, c + s * ow), y1, y0, B, zs, colour=BUFF, alpha=0.0)
        fbox(FRONT, c - aw, c + aw, y1, y0, B, B + DY.LOWER_WIN[0], colour=BUFF, alpha=0.0)
        fbox(FRONT, c - aw, c + aw, y1, y0, B + DY.LOWER_WIN[1], B + DY.ARCH_SILL, colour=BUFF, alpha=0.0)
        annulus(FRONT, c, zs, aw, ow + 0.01, y1, y0, colour=BUFF)
        relief(FRONT, c - aw + 0.02, c + aw - 0.02, B + DY.SPANDREL[0], B + DY.SPANDREL[1], y0, 0.055,
               spandrel_field(c, B + sum(DY.SPANDREL) / 2, aw - 0.03, (DY.SPANDREL[1] - DY.SPANDREL[0]) / 2 - 0.01),
               0.034, colour=BUFF)
        # sills
        fbox(FRONT, c - aw - 0.02, c + aw + 0.02, y0, y0 + 0.1, B + DY.LOWER_WIN[0] - 0.08, B + DY.LOWER_WIN[0],
             colour=BUFF, alpha=0.0, bevel=0.01)
        fbox(FRONT, c - aw - 0.02, c + aw + 0.02, y0, y0 + 0.08, B + DY.ARCH_SILL - 0.07, B + DY.ARCH_SILL,
             colour=BUFF, alpha=0.0, bevel=0.01)
        window(FRONT, c - aw, c + aw, B + DY.LOWER_WIN[0], B + DY.LOWER_WIN[1], -0.38, 4, 6, colour=SASH)
        window(FRONT, c - aw, c + aw, B + DY.ARCH_SILL, B + DY.ARCH_TOP, -0.38, 4, 3, arch=True)


# --- The entablature ---------------------------------------------------------------------
def entablature(F, u0, u1, d0, mods=True, back=0.7):
    """Architrave, frieze and cornice (heights as on the east front), the frieze's
    face at d0 out from the wall plane. The cornice is a plain heavy corona over
    a small bed moulding, as Street View shows it; modillions in its soffit's shade."""
    (a0, a1), (f0, f1), (c0, c1) = ((B + p, B + q) for p, q in (DY.ARCHITRAVE, DY.FRIEZE, DY.CORNICE))
    c, k = CARVE, 0.0
    fbox(F, u0, u1, -back, d0, a0, a0 + 0.45 * (a1 - a0), colour=c, alpha=k)
    fbox(F, u0, u1, -back, d0 + 0.05, a0 + 0.45 * (a1 - a0), a1 - 0.09, colour=c, alpha=k)
    fbox(F, u0, u1, -back, d0 + 0.1, a1 - 0.09, a1, colour=c, alpha=k, bevel=0.03)
    fbox(F, u0, u1, -back, d0, f0, f1, colour=KEY, alpha=0.6)
    fbox(F, u0, u1, -back, d0 + 0.08, c0, c0 + 0.07, colour=c, alpha=k, bevel=0.02)
    fbox(F, u0, u1, -back, d0 + 0.14, c0 + 0.07, c0 + 0.15, colour=c, alpha=k, bevel=0.03)
    fbox(F, u0, u1, -back, d0 + 0.42, c0 + 0.15, c1 - 0.12, colour=KEY, alpha=0.3, bevel=0.02)
    fbox(F, u0, u1, -back, d0 + 0.48, c1 - 0.12, c1, colour=c, alpha=k, bevel=0.05)
    if not mods:
        return
    n = int((u1 - u0) / 0.6)
    for i in range(n):
        u = u0 + (i + 0.5) * (u1 - u0) / n
        fbox(F, u - 0.06, u + 0.06, d0 + 0.14, d0 + 0.4, c0 + 0.05, c0 + 0.15, colour=c, alpha=k, bevel=0.01)


def east_entablature():
    x0, x1 = DY.BLOCK[0], W - DY.BLOCK[0]
    entablature(FRONT, x0, x1, 1.0)
    # the dark band of the inscription over the middle bays (its letters gone)
    fbox(FRONT, MID - 5.8, MID + 5.8, 0.98, 1.025, B + DY.FRIEZE[0] + 0.12, B + DY.FRIEZE[1] - 0.12, "Enamel", BAND, 0.55,
         0.004)


# --- The attic over the colonnade, and its crest ------------------------------------------
ATTIC_D = 1.0       # the attic's face, over the frieze's


def attic_strip(F, u, w, z0, z1, d):
    """A pilaster strip with a small console for a capital."""
    fbox(F, u - w / 2, u + w / 2, d - 0.05, d + 0.1, z0, z1 - 0.32, colour=KEY, alpha=0.4)
    fbox(F, u - w / 2 - 0.03, u + w / 2 + 0.03, d - 0.05, d + 0.16, z1 - 0.32, z1 - 0.24, colour=CARVE, alpha=0.0,
         bevel=0.015)
    relief(F, u - w / 2, u + w / 2, z1 - 0.24, z1, d + 0.1, 0.1,
           lambda uu, zz: np.maximum(dome(uu, zz, u, z1 - 0.1, w * 0.42, 0.13),
                                     ridge(uu, zz, spiral_pts(u, z1 - 0.12, 0.08, 0.02, 0, 1.2), 0.025) * 0.9), 0.02)


def attic():
    a, b = DY.BLOCK[1], W - DY.BLOCK[1]
    z0, z1 = B + DY.CORNICE[1], B + DY.ATTIC_EAVE - 1.05
    d = ATTIC_D
    wins = [(p, q) for p, q in DY.attic_windows()]
    holes = [rect(p, B + DY.ATTIC_WIN[0], q, B + DY.ATTIC_WIN[1]) for p, q in wins]
    fslab(FRONT, [rect(a, z0, b, z1)] + holes, -0.5, d)
    for p, q in wins:
        window(FRONT, p, q, B + DY.ATTIC_WIN[0], B + DY.ATTIC_WIN[1], d - 0.28, 2, 2, frame=0.06, colour=LIGHT)
        fbox(FRONT, p - 0.05, q + 0.05, d, d + 0.08, B + DY.ATTIC_WIN[0] - 0.08, B + DY.ATTIC_WIN[0], colour=CARVE,
             alpha=0.0, bevel=0.01)
    # strips over the columns and between each pair of windows
    for x in DY.column_xs():
        attic_strip(FRONT, x, 0.5, z0, z1, d)
    for k, c in enumerate(DY.bay_centres()):
        if not 5 <= k <= 7:
            attic_strip(FRONT, c, 0.3, z0, z1, d)
    # its top band and the eave cornice under the tile
    for x in np.arange(a + 0.15, b, 0.32):             # the corbel table under it
        fbox(FRONT, x - 0.06, x + 0.06, d, d + 0.11, z1 - 0.13, z1, colour=CARVE, alpha=0.0, bevel=0.015)
    fbox(FRONT, a, b, -0.5, d + 0.12, z1, z1 + 0.32, colour=CARVE, alpha=0.0, bevel=0.02)
    fbox(FRONT, a, b, -0.5, d + 0.3, z1 + 0.32, z1 + 0.5, colour=CARVE, alpha=0.0, bevel=0.03)
    fbox(FRONT, a, b, -0.5, d + 0.55, z1 + 0.5, B + DY.ATTIC_EAVE, colour=CARVE, alpha=0.0, bevel=0.04)
    crest(MID - 5.75, MID + 5.75)


def crest(c0, c1):
    """The carved crest standing on the attic over the middle bays: a broad panel,
    its top lifting gently to the middle, with the eagle spread at its centre,
    shields, pelicans and scrolls either side."""
    z0 = B + DY.CREST[0]
    hb, hc = 1.0, DY.CREST[1] - DY.CREST[0]
    y_face = -(ATTIC_D + 0.9)

    def top(u):
        x = abs(u - MID) / (c1 - MID)
        bump = 0.06 * math.sin(u * 5.3) * (x < 0.92)
        return z0 + hb + (hc - hb) * (1 - x * x) + bump

    us = np.linspace(c0, c1, 140)
    outline = [(c0, z0)] + [(u, top(u)) for u in us] + [(c1, z0)]
    fslab(FRONT, [outline[::-1]], -0.4, -y_face, colour=CARVE, alpha=0.0, bevel=0.0)

    def field(u, z):
        zb = z - z0
        h = ridge(u, z, [(c0 + 0.05, z0 + 0.07), (c1 - 0.05, z0 + 0.07)], 0.06) * 0.6
        # the eagle, wings spread
        h = np.maximum(h, dome(u, z, MID, z0 + 0.72, 0.2, 0.36))
        h = np.maximum(h, dome(u, z, MID, z0 + 1.15, 0.12, 0.13) * 1.05)
        h = np.maximum(h, ridge(u, z, [(MID + 0.06, z0 + 1.18), (MID + 0.22, z0 + 1.1)], 0.04) * 0.9)
        for s in (-1, 1):
            for k in range(8):        # wings spread level, primaries longest at the tips
                a = math.radians(-8 + k * 7)
                ln = 1.25 - 0.07 * k
                h = np.maximum(h, leafy(u, z, MID + s * 0.14, z0 + 0.82, ln, 0.075, a if s > 0 else math.pi - a)
                               * (0.95 - 0.03 * k))
            for k in range(5):        # coverts over them
                a = math.radians(-2 + k * 9)
                h = np.maximum(h, leafy(u, z, MID + s * 0.14, z0 + 0.84, 0.55, 0.09, a if s > 0 else math.pi - a) * 1.05)
            for k in range(14):       # acanthus scrolls filling the ground of the panel
                x = MID + s * (0.95 + 0.3 * k)
                h = np.maximum(h, leafy(u, z, x, z0 + 0.1, 0.42, 0.07, math.pi / 2 + s * (0.5 + 0.25 * (k % 3))) * 0.45)
            for k in range(5):
                h = np.maximum(h, leafy(u, z, MID + s * 0.05, z0 + 0.45, 0.4, 0.06, -math.pi / 2 + s * (0.1 + 0.12 * k)) * 0.7)
            # shields held by pelicans, scrolls at the ends
            h = np.maximum(h, shield_field(MID + s * 2.6, z0 + 0.55, 0.6, 0.7)(u, z))
            h = np.maximum(h, bird_field(MID + s * 1.65, z0 + 0.5, 0.62, s)(u, z))
            h = np.maximum(h, bird_field(MID + s * 3.55, z0 + 0.5, 0.62, -s)(u, z))
            h = np.maximum(h, ridge(u, z, spiral_pts(MID + s * 4.9, z0 + 0.55, 0.38, 0.05, math.pi / 2, 1.4 * s), 0.05))
            for k in range(6):
                h = np.maximum(h, leafy(u, z, MID + s * (4.2 + 0.12 * k), z0 + 0.12, 0.5, 0.08,
                                        math.pi / 2 + s * (0.2 + 0.18 * k)) * 0.75)
        return h * np.clip(zb / 0.05, 0, 1)

    relief(FRONT, c0, c1, z0, z0 + hc, -y_face, 0.16, field, 0.03, top=top)


# --- The pilastered blocks either side of the colonnade (the south one; mirrored) -------------
def block():
    a, b = DY.BLOCK
    c = (a + b) / 2
    z_att = B + DY.CORNICE[1]
    wins = [w for w in DY.block_windows() if abs(w[0] - c) < 0.1]
    holes = [rect(c - w / 2, z0, c + w / 2, z1) for _, (z0, z1), w in wins[:2]]
    fslab(FRONT, [rect(a, B, b, B + DY.ARCHITRAVE[0])] + holes, -0.5, 0.45)
    A((a, -0.45, 0.0), (a + 0.7, 5.9, B + DY.BLOCK_EAVE), KEY, 1.0, 0.0)    # its side, back to the wing
    pils = [p + s * 0.35 for p in (a + 1.05, b - 1.05) for s in (-1, 1)]
    for x in pils:
        A((x - 0.32, -0.82, B), (x + 0.32, -0.45, B + 0.38), CARVE, 0.0, 0.015)
        A((x - 0.275, -0.75, B + 0.38), (x + 0.275, -0.45, B + DY.CAPITAL[0]), KEY, 1.0, 0.01)
        capital(x, -0.6, B + DY.CAPITAL[0], 0.27, DY.CAPITAL[1] - DY.CAPITAL[0], squash=0.42, segs=14, res=(3, 4))
    for _, (z0, z1), w in wins[:2]:
        window(FRONT, c - w / 2, c + w / 2, z0, z1, 0.25, 3 if w > 1.5 else 2, 6 if z1 - z0 > 3 else 4,
               colour=SASH if z1 - z0 > 3 else LIGHT)
        # a buff marble architrave round it, a sill and a cornice over it
        for p, q, r_, s_ in ((c - w / 2 - 0.2, c - w / 2, z0 - 0.05, z1), (c + w / 2, c + w / 2 + 0.2, z0 - 0.05, z1),
                             (c - w / 2 - 0.2, c + w / 2 + 0.2, z1, z1 + 0.2)):
            fbox(FRONT, p, q, 0.45, 0.55, r_, s_, colour=BUFF, alpha=0.0, bevel=0.012)
        fbox(FRONT, c - w / 2 - 0.25, c + w / 2 + 0.25, 0.45, 0.62, z0 - 0.14, z0 - 0.04, colour=BUFF, alpha=0.0)
        fbox(FRONT, c - w / 2 - 0.32, c + w / 2 + 0.32, 0.45, 0.72, z1 + 0.2, z1 + 0.36, colour=BUFF, alpha=0.0, bevel=0.03)
    zc = B + sum(DY.CAPITAL) / 2
    relief(FRONT, c - 0.5, c + 0.5, zc - 0.5, zc + 0.5, 0.45, 0.07, roundel_field(c, zc, 0.48), 0.022)
    # the raised attic: four strips with masks, a window, its own cornice
    w = wins[2]
    hole = rect(c - w[2] / 2, w[1][0], c + w[2] / 2, w[1][1])
    zt = B + DY.BLOCK_EAVE - 0.6
    fslab(FRONT, [rect(a, z_att, b, zt), hole], -0.5, 1.1)
    window(FRONT, c - w[2] / 2, c + w[2] / 2, w[1][0], w[1][1], 0.82, 2, 2, frame=0.06)
    for x in pils:
        fbox(FRONT, x - 0.26, x + 0.26, 1.1, 1.24, z_att, zt, colour=KEY, alpha=0.4)
        relief(FRONT, x - 0.24, x + 0.24, zt - 0.9, zt - 0.05, 1.24, 0.09, mask_field(x, zt - 0.5, 0.9), 0.02)
    fbox(FRONT, a, b, -0.5, 1.36, zt, zt + 0.25, colour=CARVE, alpha=0.0, bevel=0.02)
    fbox(FRONT, a - 0.05, b + 0.05, -0.5, 1.62, zt + 0.25, B + DY.BLOCK_EAVE, colour=CARVE, alpha=0.0, bevel=0.05)


# --- The entrance pavilion (the south one; mirrored) -------------------------------------
PAVD = 5.6       # how deep the pavilion runs before the wing rises behind it


def pavilion():
    c = DY.PAV / 2
    y = DY.PAV_Y
    zd, ze = B + 4.2, B + DY.PAV_EAVE
    door = rect(c - 1.15, B, c + 1.15, zd)
    win = rect(c - 0.575, B + 5.3, c + 0.575, B + 7.3)
    atts = [rect(c + s * 1.55 - 0.525, B + 10.75, c + s * 1.55 + 0.525, B + 11.85) for s in (-1, 1)]
    fslab(FRONT, [rect(0.0, B, DY.PAV, ze - 0.5), door, win] + atts, -y - 0.7, -y)
    A((0.0, -0.6, 0.0), (DY.PAV, y + 0.7, B), KEY, 1.0, 0.012)               # the landing's podium
    fbox(FRONT, 0.0, DY.PAV, 0.6, 0.72, 0.0, 0.45, colour=KEY, alpha=0.0, bevel=0.03)
    fbox(FRONT, 0.0, DY.PAV, 0.6, 0.76, B - 0.12, B, colour=CARVE, alpha=0.0, bevel=0.03)
    # steps between cheek walls, lanterns on posts at their head
    rise, tread = B / 12, 0.3
    for j in range(1, 12):
        A((c - 2.1, -0.6 - (12 - j) * tread, 0.0), (c + 2.1, -0.6, j * rise), STEP, 0.0, 0.008)
    for s in (-1, 1):
        x0, x1 = sorted((c + s * 2.1, c + s * 2.8))
        prof = [(-0.6, 0.0), (-0.6, B + 0.3), (-1.75, B + 0.3), (-4.0, 0.6), (-4.0, 0.0)]
        fslab(SOUTH, [[(yy, zz) for yy, zz in prof]], -x1, -x0, colour=KEY, alpha=0.6, bevel=0.02)
        px = c + s * 2.45
        A((px - 0.27, -1.42, B + 0.3), (px + 0.27, -0.88, B + 0.98), KEY, 0.0, 0.02)
        A((px - 0.31, -1.46, B + 0.98), (px + 0.31, -0.84, B + 1.06), CARVE, 0.0, 0.02)
        lantern(px, -1.15, B + 1.06)
    # the door: a buff marble surround with a cornice, bronze leaves behind an iron gate
    for p, q in ((c - 1.5, c - 1.15), (c + 1.15, c + 1.5)):
        fbox(FRONT, p, q, -y, -y + 0.12, B, zd + 0.35, colour=BUFF, alpha=0.0, bevel=0.015)
    fbox(FRONT, c - 1.5, c + 1.5, -y, -y + 0.12, zd, zd + 0.35, colour=BUFF, alpha=0.0, bevel=0.015)
    fbox(FRONT, c - 1.75, c + 1.75, -y, -y + 0.35, zd + 0.35, zd + 0.62, colour=BUFF, alpha=0.0, bevel=0.04)
    relief(FRONT, c - 1.1, c + 1.1, zd + 0.62, zd + 1.25, -y, 0.06,
           lambda u, z: np.maximum(frame_band(u, z, c - 1.08, c + 1.08, zd + 0.64, zd + 1.23, 0.03) * 0.6,
                                   np.maximum(shield_field(c, zd + 0.93, 0.36, 0.46)(u, z),
                                              np.maximum(ridge(u, z, spiral_pts(c - 0.55, zd + 0.93, 0.2, 0.03, 0, 1.3), 0.03),
                                                         ridge(u, z, spiral_pts(c + 0.55, zd + 0.93, 0.2, 0.03, math.pi, -1.3),
                                                               0.03)))), 0.022, colour=BUFF)
    fbox(FRONT, c - 1.15, c + 1.15, -y - 0.5, -y - 0.42, B, zd, "Bronze", BRONZE, 0.5, 0.0)
    for p in (c - 1.1, c + 0.02):
        for z0, z1 in ((B + 0.2, B + 1.6), (B + 1.8, B + 3.0), (B + 3.2, B + 4.0)):
            fbox(FRONT, p + 0.1, p + 0.98, -y - 0.42, -y - 0.38, z0, z1, "Bronze", BRONZE, 0.45, 0.01)
    fbox(FRONT, c - 0.02, c + 0.02, -y - 0.42, -y - 0.36, B, zd, "Bronze", BRONZE, 0.4, 0.0)
    for u in np.arange(c - 1.08, c + 1.1, 0.13):
        fbox(FRONT, u - 0.012, u + 0.012, -y - 0.12, -y - 0.09, B, zd - 0.1, "Enamel", IRON, 0.5, 0.0)
    for z in (B + 0.12, B + 1.1, B + 3.1, zd - 0.12):
        fbox(FRONT, c - 1.15, c + 1.15, -y - 0.13, -y - 0.08, z - 0.025, z + 0.025, "Enamel", IRON, 0.5, 0.0)
    acc = Acc()
    for k in range(8):
        u = c - 1.0 + k * 2.0 / 7
        acc.add(tube_vf([(px_, y + 0.105, z_) for px_, z_ in spiral_pts(u, B + 3.6, 0.11, 0.02, 0, 1.3)], 0.012, 5))
    BATCH.mesh(acc.v, acc.f, "Enamel", IRON, 0.5)
    window(FRONT, c - 0.575, c + 0.575, B + 5.3, B + 7.3, -y - 0.25, 2, 4)
    for p, q, r_, s_ in ((c - 0.8, c - 0.575, B + 5.2, B + 7.3), (c + 0.575, c + 0.8, B + 5.2, B + 7.3),
                         (c - 0.8, c + 0.8, B + 7.3, B + 7.55)):
        fbox(FRONT, p, q, -y, -y + 0.1, r_, s_, colour=BUFF, alpha=0.0, bevel=0.012)
    fbox(FRONT, c - 0.9, c + 0.9, -y, -y + 0.16, B + 5.12, B + 5.22, colour=BUFF, alpha=0.0)
    for r_ in atts:
        window(FRONT, r_[0][0], r_[1][0], r_[0][1], r_[2][1], -y - 0.25, 2, 2, frame=0.06)
        fbox(FRONT, r_[0][0] - 0.06, r_[1][0] + 0.06, -y, -y + 0.1, r_[0][1] - 0.08, r_[0][1], colour=CARVE, alpha=0.0)
    # bronze seals either side of the door
    for s in (-1, 1):
        relief(FRONT, c + s * 1.95 - 0.36, c + s * 1.95 + 0.36, B + 2.3, B + 3.02, -y, 0.06,
               roundel_field(c + s * 1.95, B + 2.66, 0.34, star=False), 0.02, kind="Bronze", colour=BRONZE, alpha=0.4)
    # the belt and the eave, carried round the corner
    for z0, z1, out in ((B + DY.PAV_BELT[0], B + DY.PAV_BELT[1], 0.25), (ze - 0.5, ze - 0.2, 0.3), (ze - 0.2, ze, 0.55)):
        fbox(FRONT, -out, DY.PAV, -y - 0.7, -y + out, z0, z1, colour=CARVE, alpha=0.0, bevel=0.03)
        fbox(SOUTH, y, PAVD, -0.7, out, z0, z1, colour=CARVE, alpha=0.0, bevel=0.03)
    # its south side, and the wall up to the wing's eave behind its roof
    fslab(SOUTH, [rect(y, 0.0, PAVD, ze - 0.5), rect(3.95, B + 5.3, 5.25, B + 7.5)], -0.7, 0.0)
    window(SOUTH, 3.95, 5.25, B + 5.3, B + 7.5, -0.25, 2, 4)
    A((0.0, PAVD - 0.4, ze - 0.5), (DY.BLOCK[0] + 0.7, PAVD + 0.3, B + DY.ATTIC_EAVE), KEY, 1.0, 0.0)
    hip_roof(-0.55, y - 0.55, DY.PAV, PAVD + 0.1, ze)


def lantern(x, y, z):
    """A bronze lantern on its post: four glazed sides, a cap and finial."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            BATCH.box((x + sx * 0.2 - 0.025, y + sy * 0.2 - 0.025, z), (x + sx * 0.2 + 0.025, y + sy * 0.2 + 0.025, z + 0.85),
                      "Bronze", BRONZE, 0.45, 0.006)
    BATCH.box((x - 0.24, y - 0.24, z), (x + 0.24, y + 0.24, z + 0.08), "Bronze", BRONZE, 0.45, 0.01)
    BATCH.box((x - 0.19, y - 0.19, z + 0.08), (x + 0.19, y + 0.19, z + 0.8), "Neon", DY.WARM, 0.5, 0.0, False)
    v, f = lathe([(0.3, z + 0.85), (0.3, z + 0.9), (0.12, z + 1.05), (0.04, z + 1.12), (0.06, z + 1.18), (0.0, z + 1.24)][:-1],
                 x, y, 4)
    BATCH.mesh(v, f, "Bronze", BRONZE, 0.45)


# --- Roofs -------------------------------------------------------------------------------------
def hip_roof(x0, y0, x1, y1, z, pitch=DY.ROOF_PITCH):
    """A hipped roof of tile over a rectangle, its eave at z; a soffit under it."""
    t = math.tan(math.radians(pitch))
    if x1 - x0 >= y1 - y0:
        h = (y1 - y0) / 2
        r0, r1 = (x0 + h, (y0 + y1) / 2, z + h * t), (x1 - h, (y0 + y1) / 2, z + h * t)
    else:
        h = (x1 - x0) / 2
        r0, r1 = ((x0 + x1) / 2, y0 + h, z + h * t), ((x0 + x1) / 2, y1 - h, z + h * t)
    c = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    if x1 - x0 >= y1 - y0:
        faces = [(c[0], c[1], r1, r0), (c[1], c[2], r1), (c[2], c[3], r0, r1), (c[3], c[0], r0)]
    else:
        faces = [(c[0], c[1], r0), (c[1], c[2], r1, r0), (c[2], c[3], r1), (c[3], c[0], r0, r1)]
    verts, fs = [], []
    for face in faces:
        n = len(verts)
        verts += list(face)
        fs.append(tuple(range(n, n + len(face))))
    BATCH.mesh(verts, facing(verts, fs, Vector((0, 0, 1))), "Terracotta", TILE, 1.0)
    BATCH.mesh([c[3], c[2], c[1], c[0]], [(0, 1, 2, 3)], "Ashlar", CARVE, 0.0)
    # barrel ridges and hips, and the eave's lip
    acc = Acc()
    hips = [(p, r0 if (Vector(p) - Vector(r0)).length < (Vector(p) - Vector(r1)).length else r1) for p in c]
    for a, b in [(r0, r1)] + hips:
        if (Vector(a) - Vector(b)).length > 0.05:
            acc.add(tube_vf([(p[0], p[1], p[2] + 0.05) for p in (a, b)], 0.13, 8))
    for a, b in zip(c, c[1:] + c[:1]):
        acc.add(tube_vf([(a[0], a[1], a[2] - 0.05), (b[0], b[1], b[2] - 0.05)], 0.06, 6))
    BATCH.mesh(acc.v, acc.f, "Terracotta", (226, 214, 204), 1.0, smooth=True)


def roofs_south():
    hip_roof(-0.75, PAVD - 0.6, 19.4 + 0.6, DY.WING_BACK + 0.6, B + DY.ATTIC_EAVE)
    A((19.4, 19.4, B + 10.6), (20.0, DY.WING_BACK, B + DY.ATTIC_EAVE), KEY, 0.5, 0.0)   # the wing's courtyard wall
    A((0.0, DY.WING_BACK - 0.6, B + 11.9), (20.0, DY.WING_BACK, B + DY.ATTIC_EAVE), KEY, 0.5, 0.0)


# --- The south front (mirrored to the north) -------------------------------------------------
def side_front():
    S = SOUTH
    cen0, cen1 = DY.SIDE_CENTRE[0] - 1.6, DY.SIDE_CENTRE[1] + 1.6
    bays = DY.side_bays()
    z0w, z1w = B + DY.SIDE_WIN1[0], B + DY.SIDE_WIN1[1]
    z0u, z1u = B + DY.SIDE_WIN2[0], B + DY.SIDE_WIN2[1]
    mid_bay = DY.SIDE_CENTRE[0] + 5.5 * DY.SIDE_PITCH
    for u0, u1, out in ((PAVD, cen0, 0.0), (cen0, cen1, 0.5), (cen1, D, 0.0)):
        holes = []
        for y, w in bays:
            if u0 < y < u1:
                holes.append(rect(y - w / 2, z0w, y + w / 2, z1w))
                top = z1u + (0.75 if abs(y - mid_bay) < 0.1 else 0.0)
                holes.append(rect(y - w / 2, z0u, y + w / 2, top))
        fslab(S, [rect(u0, 0.0, u1, B + DY.ARCHITRAVE[0])] + holes, -0.7, out)
        fbox(S, u0, u1, out - 0.02, out + 0.12, 0.0, 0.45, colour=KEY, alpha=0.0, bevel=0.03)
        fbox(S, u0, u1, out - 0.02, out + 0.14, B - 0.12, B, colour=CARVE, alpha=0.0, bevel=0.03)
        d_ent = 1.15 if out else 0.35
        entablature(S, u0, u1, d_ent, mods=bool(out), back=0.7)
        for y, w in bays:
            if not u0 < y < u1:
                continue
            centre = abs(y - mid_bay) < 0.1
            window(S, y - w / 2, y + w / 2, z0w, z1w, out - 0.25, 3, 5, colour=SASH)
            window(S, y - w / 2, y + w / 2, z0u, z1u + (0.75 if centre else 0.0), out - 0.25, 2, 3, arch=centre)
            for zz in (z0w, z0u):
                fbox(S, y - w / 2 - 0.08, y + w / 2 + 0.08, out, out + 0.1, zz - 0.1, zz, colour=CARVE, alpha=0.0,
                     bevel=0.01)
            if centre:     # the balcony under the middle window
                fbox(S, y - 1.3, y + 1.3, out, out + 0.7, z0u - 0.22, z0u - 0.06, colour=CARVE, alpha=0.0, bevel=0.03)
                for k in range(3):
                    fbox(S, y - 0.9 + k * 0.9 - 0.1, y - 0.9 + k * 0.9 + 0.1, out, out + 0.6, z0u - 0.6, z0u - 0.22,
                         colour=CARVE, alpha=0.0, bevel=0.03)
                for k in range(13):
                    yy = y - 1.2 + k * 0.2
                    v, f = lathe([(0.05, z0u - 0.06), (0.07, z0u + 0.1), (0.04, z0u + 0.35), (0.05, z0u + 0.6)],
                                 -(out + 0.6), yy, 8)
                    BATCH.mesh(v, f, "Ashlar", CARVE, 0.0, smooth=True)
                fbox(S, y - 1.3, y + 1.3, out + 0.5, out + 0.72, z0u + 0.6, z0u + 0.72, colour=CARVE, alpha=0.0,
                     bevel=0.02)
            else:
                fbox(S, y - w / 2 - 0.12, y + w / 2 + 0.12, out, out + 0.18, z1u + 0.05, z1u + 0.2, colour=CARVE,
                     alpha=0.0, bevel=0.02)
        if out:      # the engaged columns, paired at the ends
            ys = [DY.SIDE_CENTRE[0] + k * DY.SIDE_PITCH for k in range(12)] + [DY.SIDE_CENTRE[0] - 0.95,
                                                                               DY.SIDE_CENTRE[1] + 0.95]
            for yy in ys:
                column(-0.75, yy, B, B + DY.CAPITAL[0], 0.5, 0.43, 18)
                capital(-0.75, yy, B + DY.CAPITAL[0], 0.43, DY.CAPITAL[1] - DY.CAPITAL[0], segs=16, res=(3, 4))
    # the attic: windows over the bays, its cornice; lower over the flat-roofed back
    holes = [rect(y - 0.45, B + DY.ATTIC_WIN[0], y + 0.45, B + DY.ATTIC_WIN[1]) for y, w in bays
             if PAVD + 0.6 < y < DY.WING_BACK - 0.6]
    za = B + DY.ATTIC_EAVE - 0.6
    fslab(S, [rect(PAVD, B + DY.CORNICE[1], DY.WING_BACK, za)] + holes, -0.7, 0.0)
    for r_ in holes:
        window(S, r_[0][0], r_[1][0], r_[0][1], r_[2][1], -0.2, 2, 2, frame=0.06)
    fbox(S, PAVD, DY.WING_BACK, -0.7, 0.42, za, za + 0.3, colour=CARVE, alpha=0.0)
    fbox(S, PAVD, DY.WING_BACK, -0.7, 0.65, za + 0.3, B + DY.ATTIC_EAVE, colour=CARVE, alpha=0.0, bevel=0.05)
    fslab(S, [rect(DY.WING_BACK, B + DY.CORNICE[1], D, B + 12.3)], -0.7, 0.0)
    fbox(S, DY.WING_BACK, D, -0.7, 0.12, B + 12.3, B + 12.45, colour=CARVE, alpha=0.0, bevel=0.02)


# --- The back, the courts' roofs, the flat roofs ------------------------------------------------
def back():
    holes = []
    us = [2.4 + k * 3.9 for k in range(20) if 2.4 + k * 3.9 < W - 1.5]
    for u in us:
        for z0, z1 in ((B + 0.6, B + 3.5), (B + 5.0, B + 7.4), (B + 8.6, B + 10.6)):
            holes.append(rect(u - 0.65, z0, u + 0.65, z1))
    fslab(BACK, [rect(0.0, 0.0, W, B + 12.3)] + holes, -0.7, 0.0)
    for r_ in holes:
        window(BACK, r_[0][0], r_[1][0], r_[0][1], r_[2][1], -0.22, 2, 3)
        fbox(BACK, r_[0][0] - 0.06, r_[1][0] + 0.06, 0.0, 0.08, r_[0][1] - 0.08, r_[0][1], colour=CARVE, alpha=0.0)
    fbox(BACK, 0.0, W, -0.7, 0.12, B + 12.3, B + 12.45, colour=CARVE, alpha=0.0, bevel=0.02)
    fbox(BACK, 0.0, W, -0.02, 0.1, 0.0, 0.45, colour=KEY, alpha=0.0, bevel=0.03)
    # flat roofs: the back range, the courtroom block between the wings
    A((0.6, DY.WING_BACK, B + 11.75), (W - 0.6, D - 0.6, B + 11.9), ROOFING, 0.0, 0.0)
    A((20.0, 20.0, B + 10.45), (W - 20.0, DY.WING_BACK, B + 10.6), ROOFING, 0.0, 0.0)
    A((19.4, 19.4, B + 10.6), (W - 19.4, 20.0, B + DY.ATTIC_EAVE), KEY, 0.5, 0.0)
    for x, y, w, d, h in ((26, 30, 3.2, 2.2, 1.6), (48, 33, 4.0, 2.6, 1.8), (32, 63, 5.0, 2.4, 2.0), (58, 64, 3.0, 2.0, 1.4)):
        BATCH.box((x, y, B + 10.6 if y < DY.WING_BACK else B + 11.9),
                  (x + w, y + d, (B + 10.6 if y < DY.WING_BACK else B + 11.9) + h), "Enamel", (176, 178, 176), 0.55, 0.03)
    for x in (31.0, 36.8, 42.6):
        for y in (26.0, 40.0):
            BATCH.box((x, y, B + 10.6), (x + 4.0, y + 9.0, B + 10.9), "Ashlar", CARVE, 0.0, 0.02)
            fpoly(Frame(lambda u, d, z: (u, z, B + 10.9 + d)), [(x + 0.2, y + 0.2), (x + 3.8, y + 0.2), (x + 3.8, y + 8.8),
                                                             (x + 0.2, y + 8.8)], 0.42, "Glass", GLASS, 0.82, False)
            for k in range(1, 9):
                BATCH.box((x + 0.15, y + k, B + 10.9), (x + 3.85, y + k + 0.06, B + 11.33), "Enamel", FRAME, 0.45, 0.0)


# --- Flagpoles, palms, paving -----------------------------------------------------------------
def flagpoles():
    for x in (MID - 7.5, MID + 7.5):
        y = -5.0
        A((x - 0.45, y - 0.45, 0.0), (x + 0.45, y + 0.45, 0.6), CARVE, 0.0, 0.03)
        v, f = lathe([(0.3, 0.6), (0.3, 0.9), (0.2, 1.1), (0.16, 1.6)], x, y, 16)
        BATCH.mesh(v, f, "Bronze", BRONZE, 0.45, smooth=True)
        v, f = lathe([(0.12, 1.6), (0.055, 21.0)], x, y, 12)
        BATCH.mesh(v, f, "Enamel", POLE, 0.3, smooth=True)
        v, f = blob_vf((x, y, 21.15), (0.15, 0.15, 0.15), 2)
        BATCH.mesh(v, f, "Bronze", (196, 160, 88), 0.3, smooth=True)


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


def shrub(x, y, rx, ry, h, n, seed):
    rnd = random.Random(seed)
    verts, faces = [], []
    for _ in range(n):
        a, r = rnd.uniform(0, math.tau), math.sqrt(rnd.random())
        cx, cy = x + rx * r * math.cos(a), y + ry * r * math.sin(a)
        cz = h * math.sqrt(max(0.0, 1 - r * r)) * rnd.uniform(0.7, 1.0)
        nrm = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.2, 1.2))).normalized()
        t = nrm.orthogonal().normalized()
        b = nrm.cross(t)
        s = rnd.uniform(0.07, 0.12)
        c = Vector((cx, cy, cz))
        k = len(verts)
        verts += [tuple(c - t * s), tuple(c + b * s * 0.5), tuple(c + t * s), tuple(c - b * s * 0.5)]
        faces += [(k, k + 1, k + 2, k + 3), (k + 3, k + 2, k + 1, k)]
    BATCH.mesh(verts, faces, "Leaf", LEAF[seed % len(LEAF)], 1.0, occludes=False)
    BATCH.box((x - rx * 0.7, y - ry * 0.7, 0.0), (x + rx * 0.7, y + ry * 0.7, h * 0.75), "Leaf", (40, 58, 30), 1.0, 0.0, False)


def paving():
    BATCH.box((-11.0, -12.7, -0.1), (W + 10.5, D + 1.0, 0.012), "Ground", CONCRETE, 0.45, 0.0)
    for x in (DY.COLONNADE[0], DY.COLONNADE[1]):
        BATCH.box((x - 0.9, -4.1, 0.0), (x + 0.9, -2.3, 0.05), "Ground", (255, 255, 255), 0.95, 0.0)


def planting():
    palm(DY.COLONNADE[0] + 0.1, -3.2, 9.2, 15, 3)
    palm(DY.COLONNADE[1] - 0.1, -3.3, 8.6, 15, 8)
    for x in (0.5, W - 0.5):
        shrub(x, -1.25, 0.45, 0.55, 1.0, 500, int(x))


# --- The whole --------------------------------------------------------------------------------
def mirror(start):
    """Copies the parts made since `start` to the north, x -> W - x."""
    for obj, kind, colour, alpha, occ in list(PARTS[start:]):
        me = obj.data.copy()
        for v in me.vertices:
            v.co.x = W - v.co.x
        me.flip_normals()
        o = bpy.data.objects.new(obj.name + "_n", me)
        scene.collection.objects.link(o)
        for m in obj.modifiers:
            if m.type == "BEVEL":
                bevelled(o, m.width, m.segments)
        keep(o, kind, colour, alpha, occ)


def plaque(c):
    """The bronze plaque with the building's number by the door."""
    x = c + 1.95
    y = -DY.PAV_Y
    BATCH.box((x - 0.32, -y - 0.05, B + 1.15), (x + 0.32, -y + 0.0, B + 1.65), "Bronze", BRONZE, 0.4, 0.008)
    cu = bpy.data.curves.new("num", "FONT")
    cu.body = "300"
    cu.size = 0.36
    cu.extrude = 0.012
    cu.align_x = "CENTER"
    o = bpy.data.objects.new("num", cu)
    scene.collection.objects.link(o)
    o.rotation_euler = (math.pi / 2, 0, 0)
    o.location = (x, -y - 0.065, B + 1.27)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.transform(o.matrix_world)
    bpy.data.objects.remove(o)
    keep(new_object_from_mesh("num", me), "Bronze", (196, 160, 96), 0.3, False)


def new_object_from_mesh(name, me):
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def flush_columns():
    for acc in (CAPS, SHAFTS):
        BATCH.mesh(acc.v, acc.f, "Ashlar", CARVE, 0.0, smooth=True)
        acc.v, acc.f = [], []
    BATCH.flush()


def model():
    podium()
    colonnade()
    east_entablature()
    attic()
    flush_columns()
    start = len(PARTS)
    block()
    pavilion()
    side_front()
    roofs_south()
    flush_columns()
    mirror(start)
    hip_roof(DY.BLOCK[0], -1.6, W - DY.BLOCK[0], 19.4 + 0.6, B + DY.ATTIC_EAVE)
    back()
    flagpoles()
    paving()
    planting()
    for c in (DY.PAV / 2, W - DY.PAV / 2):
        plaque(c)
    flush_columns()


# --- From Blender's objects to the game's triangles -----------------------------------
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


RAYS = hemisphere(28)
REACH = 1.3


def tile_uv(P):
    """Metres along each roof slope's eave (u) and up it (v), as the tile is laid."""
    t = P.reshape(-1, 3, 3)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    h = n[:, :2].copy()
    hl = np.linalg.norm(h, axis=1, keepdims=True)
    h = np.where(hl > 0.1, h / (hl + 1e-12), np.array([[0.0, -1.0]]))
    e = np.stack([-h[:, 1], h[:, 0]], 1)
    h, e = np.repeat(h, 3, 0), np.repeat(e, 3, 0)
    cos = math.cos(math.radians(DY.ROOF_PITCH))
    return np.stack([(P[:, :2] * e).sum(1), -(P[:, :2] * h).sum(1) / cos], 1)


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
    verts += [(-60, -60, -0.001), (140, -60, -0.001), (140, 130, -0.001), (-60, 130, -0.001)]
    faces += [(s, s + 1, s + 2), (s, s + 2, s + 3)]
    bvh = BVHTree.FromPolygons(verts, faces)
    print("BAKE", len(faces), "triangles occlude")

    out = {}
    for (P, N, U), kind, colour, alpha, occ in meshes:
        if not len(P):
            continue
        shade = kind in ("Ashlar", "Ground", "Enamel", "Bronze", "Terracotta")
        t = P.reshape(-1, 3, 3)
        longest = np.linalg.norm(t - np.roll(t, -1, 1), axis=2).max(1)
        if kind in ("Ashlar", "Ground", "Terracotta") and np.median(longest) > 0.3:   # carving is fine enough
            n0 = len(P) // 3
            near = P[:, 1].mean() < 3.0 and P[:, 2].mean() < B + 16
            finest, coarsest = (0.3, 1.2) if near else (0.8, 3.0)
            if kind == "Terracotta":
                finest, coarsest = 1.5, 4.0
            P, N = refine(P, N, lambda p, n: openness(p, n, bvh), finest, coarsest)
            print("REFINE", kind, n0, "->", len(P) // 3)
        U = tile_uv(P) if kind == "Terracotta" else np.zeros((len(P), 2))
        rgb = np.tile(lin(colour), (len(P), 1))
        a = np.full(len(P), float(alpha))
        if shade:
            open_ = openness(P, N, bvh)
            rgb = rgb * (1 - 0.62 * (1 - open_))[:, None]
        if kind == "Leaf":       # the inside of a crown or a shrub is darker
            rgb = rgb * (0.75 + 0.25 * np.array([noise.noise(Vector((p[0] * 1.7, p[1] * 1.7, p[2] * 1.7))) * 0.5 + 0.5
                                                  for p in P]))[:, None]
        C = np.concatenate([rgb, a[:, None]], 1)
        entry = out.setdefault(kind, [[], [], [], []])
        entry[0].append(P)
        entry[1].append(N)
        entry[2].append(C)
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


def wear(g):
    """The weathering atlases by place: the east front's across x, the sides' along y;
    none on tops and on faces looking west."""
    geo = g.new("ShaderNodeNewGeometry")
    p = g.new("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["Position"], p.inputs[0])
    n = g.new("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["Normal"], n.inputs[0])
    v = g.math("DIVIDE", p.outputs["Z"], 20.0)
    maps = []
    for name, u in (("wear_front.png", g.math("DIVIDE", g.math("ADD", p.outputs["X"], 0.5), W + 1.0)),
                    ("wear_side.png", g.math("DIVIDE", p.outputs["Y"], D))):
        vec = g.new("ShaderNodeCombineXYZ")
        g.link(u, vec.inputs[0])
        g.link(v, vec.inputs[1])
        node = g.image(os.path.join(TEX, name), True, vector=vec.outputs[0])
        node.extension = "EXTEND"
        maps.append(node.outputs["Color"])
    side = g.math("GREATER_THAN", g.math("ABSOLUTE", n.outputs["X"]), 0.7)
    none = g.math("MAXIMUM", g.math("GREATER_THAN", n.outputs["Z"], 0.7), g.math("GREATER_THAN", n.outputs["Y"], 0.7))
    return g.mix(none, g.mix(side, maps[0], maps[1]), 1.0)


def preview_material(kind, night):
    g = Nodes(kind)
    bsdf = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    bsdf.inputs["Roughness"].default_value = {"Ground": 0.9, "Leaf": 0.6, "Neon": 0.15}.get(kind, 0.6)
    if kind == "Ashlar":      # as M_LandmarkAshlar: keystone, its joints (alpha), the weathering by place
        stone = g.image(os.path.join(TEX, "stone_c.png"), per=2.44)
        joints = g.image(os.path.join(TEX, "joints_c.png"), vector=scaled_uv(g, 4.88, 2.44))
        base = g.times(g.times(colour, stone.outputs["Color"]), g.mix(alpha, 1.0, joints.outputs["Color"]))
        base = g.times(base, wear(g))
        g.link(g.normal(os.path.join(TEX, "stone_n.png"), 2.44, 1.0), bsdf.inputs["Normal"])
        g.link(stone.outputs["Alpha"], bsdf.inputs["Roughness"])
    elif kind == "Terracotta":
        tile = g.image(os.path.join(TEX, "tile_c.png"), vector=scaled_uv(g, 1.2, 1.25))
        base = g.times(colour, tile.outputs["Color"])
        n = g.image(os.path.join(TEX, "tile_n.png"), True, vector=scaled_uv(g, 1.2, 1.25))
        split = g.new("ShaderNodeSeparateColor")
        g.link(n.outputs["Color"], split.inputs[0])
        join = g.new("ShaderNodeCombineColor")
        g.link(split.outputs[0], join.inputs[0])
        g.link(g.math("SUBTRACT", 1.0, split.outputs[1]), join.inputs[1])
        g.link(split.outputs[2], join.inputs[2])
        nm = g.new("ShaderNodeNormalMap", uv_map="uv")
        g.link(join.outputs[0], nm.inputs["Color"])
        g.link(nm.outputs[0], bsdf.inputs["Normal"])
        g.link(tile.outputs["Alpha"], bsdf.inputs["Roughness"])
    elif kind == "Ground":
        c = g.image(os.path.join(GROUND, "T_Walk_C.png"), per=2.0)
        base = g.times(colour, c.outputs["Color"])
        g.link(g.normal(os.path.join(GROUND, "T_Walk_N.png"), 2.0, 1.0), bsdf.inputs["Normal"])
        g.link(c.outputs["Alpha"], bsdf.inputs["Roughness"])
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
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        for p in me.polygons:
            p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(v) for v in N])
        if kind != "Terracotta":
            U = world_uv(P)
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # the streets round it: NE 1st Avenue, NE 3rd and 4th Streets, and the far sidewalks
    for name, quad, c in (("ground", (-120, -120, 220, 220, -0.03), 0.2),
                          ("avenue", (-120, -23.6, 220, -12.7, -0.02), 0.045),
                          ("third", (-18.5, -23.6, -11.0, 200, -0.02), 0.045),
                          ("fourth", (W + 10.5, -23.6, W + 18.0, 200, -0.02), 0.045)):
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
        # a December morning: the sun in the south-east, about 30 degrees up (x is north, -y east)
        o.rotation_euler = Vector((0.5, 0.7, -0.5)).to_track_quat("-Z", "Y").to_euler()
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


# Street View, October 2026, square on to the colonnade (heading 269.1, level, 90 degrees high)
MATCH_EYE = (36.3, -17.84, 1.7)

VIEWS = {
    "day": ((MID - 30.0, -27.0, 1.7), (MID + 3.0, 0.0, 9.5), 46, (1600, 1000)),
    "street": ((-7.0, -8.5, 1.7), (MID - 6.0, -1.0, 8.5), 56, (1400, 1000)),
    "close": ((DY.PAV / 2 + 7.0, -10.5, 1.7), (DY.PAV / 2 + 0.5, 0.5, 4.8), 44, (1400, 1000)),
    "capital": ((MID + 3.4, -7.0, 4.5), (MID - 0.2, -0.6, 10.3), 34, (1200, 1000)),
    "crest": ((MID + 4.0, -16.0, 10.0), (MID, 0.0, 16.6), 30, (1400, 900)),
    "side": ((-34.0, -18.0, 1.7), (2.0, 30.0, 9.0), 46, (1600, 1000)),
    "aerial": ((W + 60.0, -70.0, 75.0), (MID, D / 2, 5.0), 36, (1600, 1100)),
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
            if view == "match":
                eye = MATCH_EYE
                camera(eye, (eye[0], eye[1] + 1.0, eye[2]), 90, (1547, 784))
            else:
                camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "dyer.blend"))


main()
