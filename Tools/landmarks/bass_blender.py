"""Models the Bass Museum of Art (bass.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with
their colours, soft shadow and weathering baked in (the game has no bounced light
to make the one and no wear atlas for the other).

  blender -b --factory-startup -P Tools/landmarks/bass_blender.py [-- --render day night street match]

Writes models/bass_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/bass/ (and bass.blend there, to look round it). The coursed
keystone and its joints are Tools/textures/bass_maps.py's.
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
import bass as DY  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "bass")
TEX = os.path.join(HERE, "models", "bass_tex")
GROUND = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(2100)

W, D, MID = DY.W, DY.D, DY.MID

# --- Colours (sRGB; the stone's own colour is in its texture) --------------------------
STONE = (222, 224, 224)         # the coursed keystone, a tint over its texture
CARVE = (228, 229, 228)         # relief, finials, stair
WHITE = (240, 238, 232)         # the white stucco additions
COPE = (248, 247, 243)          # roof copings, white
SASH = (74, 82, 80)             # the pylon windows' steel sash, dark grey-green
GLASS = (40, 50, 56)
CLERE = (66, 108, 112)          # the clerestory's blue-green glass
TERRA = (172, 82, 58)           # the wall lanterns
BRONZE = (150, 112, 74)
DKBRONZE = (86, 68, 50)         # the lettering and the plaque
STEEL = (96, 100, 102)          # handrails, equipment
BANNER = (58, 68, 76)
CONCRETE = (255, 248, 240)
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


def fbox(F, u0, u1, d0, d1, z0, z1, kind="Coursed", colour=STONE, alpha=1.0, bevel=0.012, occludes=True):
    a, b = F(u0, d0, z0), F(u1, d1, z1)
    BATCH.box(tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b)), kind, colour, alpha,
              bevel, occludes)


def fslab(F, rings, d0, d1, kind="Coursed", colour=STONE, alpha=1.0, bevel=0.015):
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



def relief(F, u0, u1, z0, z1, d, depth, field, res=0.03, top=None, colour=CARVE, kind="Coursed", alpha=0.0):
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





# --- Windows -----------------------------------------------------------------------------
def pane_alpha(lit=False):
    """Which room is behind a pane (kit's Glass: under 0.42 blinds, to 0.78 curtains, over it a
    dark room): galleries and offices behind tall glass, mostly dark by day."""
    return random.choice((0.82, 0.85, 0.88, 0.9)) if not lit else random.choice((0.5, 0.6, 0.7))


def window(F, u0, u1, z0, z1, d, cols, rows, frame=0.06, bar=0.028, colour=SASH, alpha=None, depth=0.07):
    """A steel window with its glazing bars, the glass at d (out from the wall's plane), the
    sash just in front."""
    al = pane_alpha() if alpha is None else alpha
    fpoly(F, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], d, "Glass", GLASS, al, occludes=False)
    e = lambda *a: fbox(F, *a, kind="Enamel", colour=colour, alpha=0.45, bevel=0.0)   # noqa: E731
    e(u0, u0 + frame, d, d + depth, z0, z1)
    e(u1 - frame, u1, d, d + depth, z0, z1)
    e(u0, u1, d, d + depth, z0, z0 + frame)
    e(u0, u1, d, d + depth, z1 - frame, z1)
    for i in range(1, cols):
        u = u0 + frame + (u1 - u0 - 2 * frame) * i / cols
        e(u - bar / 2, u + bar / 2, d, d + depth * 0.65, z0 + frame, z1 - frame)
    for j in range(1, rows):
        z = z0 + frame + (z1 - z0 - 2 * frame) * j / rows
        e(u0 + frame, u1 - frame, d, d + depth * 0.65, z - bar / 2, z + bar / 2)


FRONT = Frame(lambda u, d, z: (u, -d, z))


# --- Small helpers ---------------------------------------------------------------------------
def C(lo, hi, va=1.0, colour=STONE, bevel=0.012):
    """A block of the coursed keystone (va: how much of the joints it shows; 0 = carving)."""
    BATCH.box(lo, hi, "Coursed", colour, va, bevel)


def S(lo, hi, colour=WHITE, stain=0.2, bevel=0.01):
    """A block of white stucco (stain: more is dirtier)."""
    BATCH.box(lo, hi, "Stucco", colour, stain, bevel)


def cope(x0, x1, y0, y1, z, h=0.16, over=0.07):
    """A white roof coping round the top of a block."""
    S((x0 - over, y0 - over, z), (x1 + over, y1 + over, z + h), COPE, 0.12, 0.01)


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


# --- Fields for the relief carving ---------------------------------------------------------------
def panel_field(cu, cz, hw, hh, n):
    """A relief panel: a fillet and a row of stylised feathers rising in it."""
    def f(u, z):
        x, y = u - cu, z - cz
        h = frame_band(x, y, -hw, hw, -hh, hh, 0.035) * 0.55
        step = (2 * hw - 0.5) / max(n - 1, 1)
        for i in range(n):
            c = -hw + 0.25 + i * step
            h = np.maximum(h, leafy(x, y, c, -hh * 0.78, hh * 1.5, 0.13, math.pi / 2) * 0.9)
            h = np.maximum(h, ring(x, y, c, hh * 0.55, 0.07, 0.025) * 0.7)
        return h
    return f


def finial(cx, cy, z0):
    """A carved stack of birds and feathers: swelling tiers on a plinth."""
    acc = Acc()
    z = z0
    for r, hz in ((0.30, 0.16), (0.24, 0.30), (0.30, 0.26), (0.22, 0.30), (0.16, 0.30), (0.08, 0.24)):
        acc.add(blob_vf((cx, cy, z + hz / 2), (r, r, hz * 0.62), 2))
        z += hz * 0.8
    BATCH.mesh(acc.v, acc.f, "Coursed", CARVE, 0.0, smooth=True)


# --- The front ------------------------------------------------------------------------------------
def pylon(x0, x1):
    y0 = DY.PYL_Y
    C((x0, y0 + 0.3, 0.0), (x1, DY.BACK_Y, DY.PYLON_TOP))
    # the front skin, the window set in a reveal
    um = (x0 + x1) / 2
    z0, z1 = DY.WIN_PYLON
    hw = DY.WIN_W / 2
    slab([rect(x0, 0.0, x1, DY.PYLON_TOP), rect(um - hw, z0, um + hw, z1)], y0, y0 + 0.3, "Coursed", STONE, 1.0)
    window(FRONT, um - hw, um + hw, z0, z1, -(y0 + 0.3), 2, 6)
    C((um - hw - 0.1, y0 - 0.12, z0 - 0.12), (um + hw + 0.1, y0 + 0.3, z0), 0.4, CARVE, 0.01)   # the sill
    cope(x0, x1, y0, DY.BACK_Y, DY.PYLON_TOP)
    # the corner finials
    for fx in (x0 + 0.36, x1 - 0.36):
        finial(fx, y0 + 0.4, DY.PYLON_TOP + 0.16)


def entrance():
    x0, x1 = DY.ENT
    PY, TOP = DY.PORCH, DY.PORCH_TOP
    ey, by, dy = DY.ENT_Y, DY.BAY_Y, DY.DOOR_Y
    holes = [rect(a, PY, b, DY.RECESS_TOP) for a, b in DY.BAYS] + [rect(DY.DOOR[0], PY, DY.DOOR[1], DY.RECESS_TOP)]
    slab([rect(x0, 0.0, x1, TOP)] + holes, ey, by, "Coursed", STONE, 1.0)
    # behind the bays; behind the door the recess goes on to its own back wall
    slab([rect(x0, 0.0, x1, TOP), rect(DY.DOOR[0], PY, DY.DOOR[1], DY.RECESS_TOP)], by, dy, "Coursed", STONE, 1.0)
    C((x0, dy, 0.0), (x1, DY.BACK_Y, TOP))
    # the upper mass, set back, with its three small high windows
    ux = [(x0 + x1) / 2 - 4.05, (x0 + x1) / 2, (x0 + x1) / 2 + 4.05]
    zc0, zc1 = DY.CLERE
    slab([rect(x0, TOP, x1, DY.MASS_TOP)] + [rect(u - 0.45, zc0, u + 0.45, zc1) for u in ux], 4.0, 4.3, "Coursed", STONE, 1.0)
    C((x0, 4.3, TOP), (x1, DY.BACK_Y, DY.MASS_TOP))
    for u in ux:
        window(FRONT, u - 0.45, u + 0.45, zc0, zc1, -4.3, 2, 1, frame=0.05)
        C((u - 0.55, 3.9, zc0 - 0.1), (u + 0.55, 4.3, zc0), 0.4, CARVE, 0.008)
    cope(x0, x1, ey, 4.3, TOP)
    cope(x0, x1, 4.0, DY.BACK_Y, DY.MASS_TOP)
    # the relief panels over the bays and the door
    z0, z1 = DY.PANEL
    for a, b in DY.BAYS + [DY.DOOR]:
        cu = (a + b) / 2
        hw = (b - a) / 2 + 0.2
        relief(FRONT, cu - hw, cu + hw, z0, z1, -ey, 0.07, panel_field(cu, (z0 + z1) / 2, hw, (z1 - z0) / 2, 5),
               res=0.03, colour=CARVE)
    # the banners hung in the bays (exhibition posters change; these are the photographed pair, simplified)
    for (a, b), (c1, c2) in zip(DY.BAYS, (((196, 194, 188), (54, 60, 68)), ((190, 52, 66), (238, 138, 160)))):
        cu = (a + b) / 2
        BATCH.box((cu - 0.8, by - 0.05, 0.9), (cu + 0.8, by - 0.01, 5.1), "Enamel", c1, 0.7, 0.0)
        BATCH.box((cu - 0.6, by - 0.06, 1.1), (cu + 0.6, by - 0.01, 3.2), "Enamel", c2, 0.7, 0.0)
        BATCH.box((cu - 0.7, by - 0.06, 3.5), (cu + 0.7, by - 0.01, 3.8), "Enamel", (236, 234, 228), 0.7, 0.0)
        BATCH.box((cu - 0.7, by - 0.06, 4.1), (cu + 0.7, by - 0.01, 4.3), "Enamel", (236, 234, 228), 0.7, 0.0)
    door()
    lettering()
    stair()


def door():
    """Double glass doors with sidelights and a transom, in the deep recess."""
    a, b = DY.DOOR
    y = DY.DOOR_Y
    d = -y
    pz = DY.PORCH
    # the glazing: sidelights, two door leaves, and the transom over them
    window(FRONT, a + 0.04, a + 0.38, pz, 3.1, d, 1, 4, frame=0.05, colour=STEEL, alpha=0.84)
    window(FRONT, b - 0.38, b - 0.04, pz, 3.1, d, 1, 4, frame=0.05, colour=STEEL, alpha=0.84)
    mid = (a + b) / 2
    window(FRONT, a + 0.38, mid, pz + 0.05, 3.1, d, 1, 2, frame=0.08, colour=STEEL, alpha=0.84, depth=0.09)
    window(FRONT, mid, b - 0.38, pz + 0.05, 3.1, d, 1, 2, frame=0.08, colour=STEEL, alpha=0.84, depth=0.09)
    window(FRONT, a + 0.04, b - 0.04, 3.1, 3.45, d, 6, 1, frame=0.05, colour=STEEL, alpha=0.85)
    for s in (-1, 1):   # the long pull handles
        BATCH.box((mid + s * 0.1 - 0.015, y - 0.16, 1.0), (mid + s * 0.1 + 0.015, y - 0.1, 1.9), "Bronze", (190, 190, 186), 0.5, 0.0, False)
    # the stone threshold
    C((a, y - 0.4, pz - 0.02), (b, y, pz + 0.02), 0.2, CARVE, 0.006)


def lettering():
    """BASS / MVSEVM / OF ART on the left pier by the door, the plaque on the right one,
    the terracotta lanterns above."""
    ey = DY.ENT_Y
    cx = (DY.BAYS[0][1] + DY.DOOR[0]) / 2
    face = ey - 0.02
    text_mesh("BASS", 0.40, (cx, face, 3.05), DKBRONZE)
    text_mesh("MVSEVM", 0.20, (cx, face, 2.68), DKBRONZE)
    text_mesh("OF ART", 0.20, (cx, face, 2.42), DKBRONZE)
    px = (DY.DOOR[1] + DY.BAYS[1][0]) / 2
    BATCH.box((px - 0.28, face - 0.025, 2.35), (px + 0.28, face, 3.0), "Bronze", BRONZE, 0.4, 0.006)
    for xx in (cx, px):
        z = 4.1
        BATCH.box((xx - 0.03, face - 0.16, z + 0.12), (xx + 0.03, face, z + 0.2), "Bronze", DKBRONZE, 0.4, 0.0)
        BATCH.box((xx - 0.14, face - 0.42, z - 0.28), (xx + 0.14, face - 0.16, z - 0.24), "Enamel", TERRA, 0.5, 0.0)
        BATCH.box((xx - 0.14, face - 0.42, z + 0.2), (xx + 0.14, face - 0.16, z + 0.24), "Enamel", TERRA, 0.5, 0.0)
        for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            BATCH.box((xx + sx * 0.12 - 0.015, face - 0.29 + sy * 0.12 - 0.015, z - 0.24),
                      (xx + sx * 0.12 + 0.015, face - 0.29 + sy * 0.12 + 0.015, z + 0.2), "Enamel", TERRA, 0.5, 0.0)
        BATCH.box((xx - 0.1, face - 0.39, z - 0.24), (xx + 0.1, face - 0.19, z + 0.2), "Neon", (255, 196, 140), 0.5, 0.0, False)
        v, f = [(xx - 0.17, face - 0.45, z + 0.24), (xx + 0.17, face - 0.45, z + 0.24), (xx + 0.17, face - 0.13, z + 0.24),
                (xx - 0.17, face - 0.13, z + 0.24), (xx, face - 0.29, z + 0.42)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]
        BATCH.mesh(v, f, "Enamel", TERRA, 0.5, recalc=True)


def stair():
    """The broad shallow stair up to the porch, with its steel handrails."""
    x0, x1 = DY.STAIR
    ey = DY.ENT_Y
    for i in range(DY.RISERS):
        y0 = ey - (DY.RISERS - i) * DY.TREAD
        C((x0, y0, 0.0), (x1, ey, (i + 1) * DY.RISER), 0.35, CARVE, 0.008)
    yb = ey - DY.RISERS * DY.TREAD
    for x in (DY.DOOR[0] - 0.25, DY.DOOR[1] + 0.25):
        tube([(x, yb, 0.9), (x, ey, DY.PORCH + 0.9), (x, ey + 0.6, DY.PORCH + 0.9)], 0.022, "Enamel", STEEL, 0.3, 8)
        for t in (0.0, 0.5, 1.0):
            y = yb + (ey - yb) * t
            tube([(x, y, DY.PORCH * t), (x, y, 0.9 + DY.PORCH * t)], 0.017, "Enamel", STEEL, 0.3, 6)


def wings():
    sx0, sx1 = DY.SW_WING
    nx0, nx1 = DY.NE_WING
    for (x0, x1), y, xs in ((DY.SW_WING, DY.WING_Y["sw"], (6.0, 12.2)), (DY.NE_WING, DY.WING_Y["ne"], (46.5, 52.6))):
        C((x0, y + 0.25, 0.0), (x1, DY.BACK_Y, DY.WING_TOP))
        # the front skin, with the tall small windows set in it (two on each wing, as photographed)
        slab([rect(x0, 0.0, x1, DY.WING_TOP)] + [rect(xc - 0.55, 1.5, xc + 0.55, 3.6) for xc in xs], y, y + 0.25, "Coursed", STONE, 1.0)
        for xc in xs:
            window(FRONT, xc - 0.55, xc + 0.55, 1.5, 3.6, -(y + 0.25), 2, 5, frame=0.05)
            C((xc - 0.65, y - 0.1, 1.38), (xc + 0.65, y + 0.25, 1.5), 0.4, CARVE, 0.008)
        C((x0 - 0.05, y - 0.07, 0.0), (x1 + 0.0, y, 0.38), 1.0, STONE, 0.01)      # the plinth course
        cope(x0, x1, y, DY.BACK_Y, DY.WING_TOP, 0.18, 0.08)
    # the glazed monitor on the north-east wing's roof
    BATCH.box((nx0 + 3.0, 5.6, DY.WING_TOP), (nx1 - 2.4, 11.4, DY.WING_TOP + 1.7), "Glass", GLASS, 0.88, 0.0, False)
    n = 12
    for i in range(n + 1):
        x = nx0 + 3.0 + (nx1 - 2.4 - nx0 - 3.0) * i / n
        S((x - 0.05, 5.5, DY.WING_TOP), (x + 0.05, 5.62, DY.WING_TOP + 1.72), COPE, 0.1, 0.0)
    S((nx0 + 2.9, 5.5, DY.WING_TOP + 1.6), (nx1 - 2.3, 11.5, DY.WING_TOP + 1.78), COPE, 0.1, 0.008)
    S((nx0 + 2.9, 5.5, DY.WING_TOP), (nx1 - 2.3, 5.62, DY.WING_TOP + 0.12), COPE, 0.1, 0.0)
    # the south-west wing's loggia on its back: square piers under a deep roof (estimated)
    for i in range(6):
        x = 1.0 + i * 3.4
        C((x, DY.BACK_Y, 0.0), (x + 0.75, DY.BACK_Y + 2.7, DY.WING_TOP - 0.5))
    S((0.0, DY.BACK_Y, DY.WING_TOP - 0.5), (sx1, DY.BACK_Y + 2.8, DY.WING_TOP), WHITE, 0.2, 0.008)
    BATCH.box((0.1, DY.BACK_Y + 0.05, 0.0), (sx1 - 0.1, DY.BACK_Y + 0.12, DY.WING_TOP - 0.5), "Glass", GLASS, 0.85, 0.0, False)


def white_blocks():
    """The stem, the gallery band, the north-east arm, the west arm and the tall north block."""
    x0, y0, x1, y1, h = DY.STEM
    C((x0, y0, 0.0), (x1, y1, h))
    cope(x0, x1, y0, y1, h)
    x0, y0, x1, y1, h = DY.BAND
    S((x0, y0, 0.0), (x1, y1, h), WHITE, 0.25)
    cope(x0, x1, y0, y1, h, 0.2)
    x0, y0, x1, y1, h = DY.NE_ARM
    S((x0, y0, 0.0), (x1, y1, h), WHITE, 0.25)
    cope(x0, x1, y0, y1, h, 0.2)
    x0, y0, x1, y1, h = DY.WEST
    S((x0, y0, 0.0), (x1, y1, h), WHITE, 0.25)
    cope(x0, x1, y0, y1, h, 0.2)
    north_block()


def north_block():
    ring = DY.NORTH
    # the walls, white, to the glass band
    plan([ring], 0.0, DY.NORTH_WALL, "Stucco", WHITE, 0.25, 0.012)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        inward = (dy / L, -dx / L)       # the ring runs clockwise from above
        count = max(2, int(round(L / 1.45)))
        z0, z1 = DY.NORTH_WALL, DY.NORTH_TOP
        for k in range(count):
            t0, t1 = L * k / count + 0.04, L * (k + 1) / count - 0.04
            obox(a, b, t0, t1, 0.30, 0.34, z0 + 0.2, z1 - 0.18, "Glass", CLERE, random.choice((0.8, 0.84, 0.88, 0.92)), inward,
                 0.0, False)
        for k in range(count + 1):
            t = L * k / count
            obox(a, b, max(t - 0.05, 0), min(t + 0.05, L), 0.12, 0.40, z0, z1, "Stucco", COPE, 0.1, inward, 0.0)
        obox(a, b, 0, L, 0.0, 0.6, z1 - 0.2, z1, "Stucco", COPE, 0.1, inward, 0.0)
        obox(a, b, 0, L, 0.0, 0.5, z0, z0 + 0.2, "Stucco", COPE, 0.1, inward, 0.0)
    # the roof, a deck over the whole, and its plant
    cx = sum(p[0] for p in ring) / n
    cy = sum(p[1] for p in ring) / n
    roof = [((p[0] - cx) * 1.012 + cx, (p[1] - cy) * 1.012 + cy) for p in ring]
    plan([roof], DY.NORTH_TOP, DY.NORTH_TOP + 0.35, "Stucco", COPE, 0.12, 0.01)
    for x, y, w, d, h in ((50.0, 44.0, 4.0, 3.0, 1.6), (58.0, 46.5, 5.5, 2.5, 1.2), (66.0, 44.0, 2.5, 2.5, 2.2)):
        BATCH.box((x, y, DY.NORTH_TOP + 0.35), (x + w, y + d, DY.NORTH_TOP + 0.35 + h), "Enamel", (156, 158, 156), 0.5, 0.01)


def park_avenue():
    """The low stone wall along Park Avenue, and its sidewalk."""
    C((-6.0, D + 0.3, 0.0), (86.0, D + 0.7, 0.85), 1.0, STONE, 0.01)
    C((-6.1, D + 0.25, 0.85), (86.1, D + 0.75, 1.0), 0.6, CARVE, 0.008)
    BATCH.box((-6.0, D + 0.7, -0.1), (86.0, D + 4.5, 0.02), "Ground", CONCRETE, 0.45, 0.0)


def paving():
    BATCH.box((-6.0, -52.0, -0.1), (90.0, D + 0.3, 0.0), "Ground", (255, 255, 255), 0.05, 0.0)       # lawn
    BATCH.box((9.0, -28.0, -0.05), (50.5, 0.2, 0.014), "Ground", (240, 242, 244), 0.65, 0.0)          # the plaza
    BATCH.box((27.4, -52.0, -0.05), (31.9, -27.9, 0.012), "Ground", (240, 242, 244), 0.65, 0.0)       # its walk to Collins Avenue
    BATCH.box((18.3, 0.0, -0.05), (41.0, 0.7, 0.014), "Ground", (240, 242, 244), 0.65, 0.0)


def lamps():
    for x, y in DY.LAMPS:
        v, f = lathe([(0.11, 0.0), (0.11, 0.16), (0.055, 0.28), (0.04, 3.2), (0.07, 3.3)], x, y, 12)
        BATCH.mesh(v, f, "Enamel", (78, 82, 82), 0.4, smooth=True)
        v, f = blob_vf((x, y, 3.46), (0.19, 0.19, 0.2), 2)
        BATCH.mesh(v, f, "Neon", (230, 236, 255), 0.5, smooth=True, occludes=False)


def planting():
    """Collins Park's palms (queen palms for coconuts: estimated), clipped hedges, lawn trees."""
    for i, (x, y, h, seed) in enumerate(DY.PALMS):
        palm(x, y, h, 15, seed)
    for x, y, rx, ry, h, seed in DY.SHRUBS:
        shrub(x, y, rx, ry, h, 450, seed)


def model():
    paving()
    wings()
    pylon(*DY.PYL_L)
    pylon(*DY.PYL_R)
    entrance()
    white_blocks()
    park_avenue()
    lamps()
    planting()
    BATCH.flush()


# --- The weathering and the shade, baked ----------------------------------------------------------
def weather(P, N, bvh, kind):
    """A colour multiplier at each corner: the stone's own tone and stains, the streaks that run
    down under every ledge and sill, grime at the foot."""
    keys = np.round(np.concatenate([P, N], 1), 3)
    unique, index = np.unique(keys, axis=0, return_inverse=True)
    out = np.ones((len(unique), 3))
    strong = 1.0 if kind == "Coursed" else 0.45
    up = Vector((0, 0, 1))
    for n, row in enumerate(unique):
        p, nrm = Vector(row[:3]), Vector(row[3:])
        x, y, z = p
        tone = 1 + strong * 0.07 * (noise.noise(Vector((x * 0.21, y * 0.21, z * 0.27))) * 0.7
                                     + noise.noise(Vector((x * 0.85 + 9, y * 0.85, z * 0.85))) * 0.35)
        rgb = np.array([tone, tone, tone])
        k = max(0.0, noise.noise(Vector((x * 0.33 + 11, y * 0.33 + 4, z * 0.41 + 5))) - 0.10) * 1.6 * strong
        rgb *= np.array([1.0, 1 - 0.035 * k, 1 - 0.09 * k])
        if abs(nrm.z) < 0.6:
            along = x * abs(nrm.y) + y * abs(nrm.x)
            streak = noise.noise(Vector((along * 2.1, 7.3, z * 0.09))) * 0.5 + 0.5
            hit = bvh.ray_cast(p + nrm * 0.012, up, 3.2)
            ledge = (1 - hit[3] / 3.2) if hit[0] is not None and hit[1].z < -0.3 else 0.0
            s = ledge * max(0.0, streak - 0.25) * 2.0 * strong
            rgb *= np.array([1 - 0.22 * s, 1 - 0.24 * s, 1 - 0.28 * s])
            grime = max(0.0, 1 - z / 0.9) * 0.20 + max(0.0, 1 - z / 2.4) * 0.05
            rgb *= np.array([1 - 0.7 * grime, 1 - 0.8 * grime, 1 - 0.95 * grime]) if kind == "Coursed" else (1 - grime)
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
        shade = kind in ("Coursed", "Stucco", "Ground", "Enamel", "Bronze")
        t = P.reshape(-1, 3, 3)
        longest = np.linalg.norm(t - np.roll(t, -1, 1), axis=2).max(1)
        if kind in ("Coursed", "Stucco") and np.median(longest) > 0.3:      # carving is fine enough
            n0 = len(P) // 3
            P, N = refine(P, N, lambda p, n: openness(p, n, bvh), 0.3, 0.6 if kind == 'Coursed' else 1.6)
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
        if kind in ("Coursed", "Stucco") and alpha > 0.0 or kind == "Stucco":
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
    if kind == "Coursed":      # as M_LandmarkCoursed: keystone, its joints (alpha) on the coursing
        stone = g.image(os.path.join(TEX, "stone_c.png"), per=2.0)
        joints = g.image(os.path.join(TEX, "joints_c.png"), vector=scaled_uv(g, 3.76, 1.64))
        base = g.times(g.times(colour, stone.outputs["Color"]), g.mix(alpha, 1.0, joints.outputs["Color"]))
        g.link(g.normal(os.path.join(TEX, "stone_n.png"), 2.0, 1.6), bsdf.inputs["Normal"])
        g.link(stone.outputs["Alpha"], bsdf.inputs["Roughness"])
    elif kind == "Stucco":
        base = g.times(colour, g.variation(os.path.join(GROUND, "T_Stucco_C.png"), 2.0, 0.55))
        g.link(g.normal(os.path.join(GROUND, "T_Stucco_N.png"), 2.0, 0.7), bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.85
    elif kind == "Ground":
        lawn = g.image(os.path.join(GROUND, "T_Lawn_C.png"), per=2.0)
        pave = g.image(os.path.join(GROUND, "T_Pavers_C.png"), per=2.0)
        walk = g.math("GREATER_THAN", alpha, 0.15)
        slab_ = g.image(os.path.join(GROUND, "T_Keystone_C.png"), per=1.23)
        base = g.times(colour, g.mix(walk, lawn.outputs["Color"], slab_.outputs["Color"]))
        white = g.new("ShaderNodeRGB")
        white.outputs[0].default_value = (0.9, 0.9, 0.88, 1)
        base = g.mix(g.math("MULTIPLY", walk, 0.6), base, white.outputs[0])     # the plaza's pale pavers
        g.link(g.normal(os.path.join(GROUND, "T_Keystone_N.png"), 1.23, 1.0), bsdf.inputs["Normal"])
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
    # the ground beyond the lot, and Park Avenue
    for name, quad, c in (("ground", (-200, -200, 300, 300, -0.03), 0.2),
                          ("avenue", (-200, D + 4.5, 300, D + 17.0, -0.02), 0.045),
                          ("collins", (-200, -80.0, 300, -64.0, -0.02), 0.045)):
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
        # late on a December morning: the sun in the south-east (x is north-north-east, -y east-south-east)
        o.rotation_euler = Vector((0.30, 0.90, -0.72)).to_track_quat("-Z", "Y").to_euler()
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


# The match: square on, level, from the plaza
MATCH_EYE = (MID, -42.0, 1.7)

VIEWS = {
    "day": ((MID + 13.0, -36.0, 1.7), (MID + 2.0, 0.0, 5.5), 38, (1600, 1000)),
    "street": ((-9.0, -15.0, 1.7), (MID - 2.0, 1.0, 5.0), 56, (1400, 1000)),
    "close": ((MID + 5.0, -11.0, 1.7), (MID, 1.6, 4.0), 40, (1400, 1000)),
    "pylon": ((19.0, -9.0, 3.0), (20.8, 0.6, 8.0), 34, (1200, 1000)),
    "side": ((75.0, -22.0, 1.7), (40.0, 15.0, 6.0), 50, (1600, 1000)),
    "north": ((95.0, 20.0, 1.7), (62.0, 45.0, 8.0), 50, (1600, 1000)),
    "aerial": ((W + 55.0, -62.0, 55.0), (38.0, 20.0, 4.0), 36, (1600, 1100)),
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
                camera(eye, (eye[0], eye[1] + 1.0, eye[2]), 50, (1600, 1000))
            else:
                camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "bass.blend"))


main()
