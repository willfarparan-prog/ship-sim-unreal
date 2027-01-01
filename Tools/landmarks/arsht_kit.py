"""What arsht_blender.py builds with: the triangle store, faces, tubes, type and node helpers, as
in courthouse_blender.py (which runs when it is imported, so it cannot be shared as it is)."""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

from kit import lin

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND_TEX = os.path.join(os.path.dirname(HERE), "textures", "ground")
scene = bpy.context.scene
RNG = random.Random(2006)
PI = math.pi
GRAIN = 5.0                        # the keystone scan laid this much finer reads as granite
GRIME = (92, 88, 80)
_LIN = {}
_TEXT = {}
BULK = {}
_H = np.random.RandomState(7).rand(4096)


def L(c):
    if c not in _LIN:
        _LIN[c] = np.array(lin(c), float)
    return _LIN[c]


class Geo:
    def __init__(self):
        self.d = {}

    def tri(self, kind, p, n, c, a, uv):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(n[k])
            e[2].append((c[k][0], c[k][1], c[k][2], a[k]))
            e[3].append(uv[k])

    def poly(self, kind, pts, colour, alpha=0.1, normals=None, want=None, uv=None, uvo=(0.0, 0.0), tris=None):
        """A polygon, counter-clockwise from outside (or turned to face `want`). colour: sRGB
        tuple, linear array, or one linear array a corner; alpha: one or one a corner."""
        p = [np.asarray(q, float) for q in pts]
        k = len(p)
        if tris is None:
            tris = [(0, i, i + 1) for i in range(1, k - 1)]
        nx = ny = nz = 0.0                                     # the area's normal (Newell)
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
        flip = want is not None and float(n @ np.asarray(want, float)) < 0
        if flip:
            n = -n
        if isinstance(colour, tuple):
            colour = L(colour)
        cs = colour if isinstance(colour, list) else [colour] * k
        al = alpha if isinstance(alpha, (list, np.ndarray)) else [alpha] * k
        ns = normals if normals is not None else [n] * k
        if uv is None:
            g = GRAIN if kind == "Stone" else 1.0
            if abs(n[2]) > 0.7:
                uv = [(q[0] * g + uvo[0], q[1] * g + uvo[1]) for q in p]
            else:
                h = math.hypot(n[0], n[1])
                t = (-n[1] / h, n[0] / h)
                uv = [((q[0] * t[0] + q[1] * t[1]) * g + uvo[0], q[2] * g + uvo[1]) for q in p]
        for t in tris:
            if flip:
                t = (t[0], t[2], t[1])
            self.tri(kind, [p[i] for i in t], [ns[i] for i in t], [cs[i] for i in t], [al[i] for i in t], [uv[i] for i in t])

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}

    def count(self):
        return {k: len(v[0]) // 3 for k, v in self.d.items()}


G = Geo()


def vn(x):
    """Value noise in one direction, 0..1."""
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return _H[i % 4096] * (1 - f) + _H[(i + 1) % 4096] * f


def streak(u):
    """Runs of dirty water down a ledge: 0..1, in narrow columns gathered in patches."""
    return min(1.0, max(0.0, (0.40 * vn(u * 0.9 + 11) + 0.35 * vn(u * 4.1 + 71) + 0.25 * vn(u * 11.0 + 401) - 0.40) * 2.6))


def dirty(c, f, to=GRIME):
    f = min(1.0, max(0.0, f))
    return c * (1 - f) + L(to) * f


def tone(c, spread=0.05, warm=0.02):
    """This stone's own shade of the colour."""
    c = L(c) if isinstance(c, tuple) else c
    f, w = 1 + RNG.uniform(-spread, spread), RNG.uniform(-warm, warm)
    return c * np.array([f * (1 + w), f, f * (1 - 1.6 * w)])


class Face:
    def __init__(self, origin, along, seed=0.0):
        self.o = np.array(origin, float)
        self.U = np.array([along[0], along[1], 0.0], float)
        self.n = np.cross(self.U, [0, 0, 1.0])
        self.seed = seed

    def p(self, u, v, d=0.0):
        o, U, n = self.o, self.U, self.n
        return np.array([o[0] + U[0] * u + n[0] * d, o[1] + U[1] * u + n[1] * d, o[2] + v])

    def dir(self, u, v, d):
        k = 1.0 / math.sqrt(u * u + v * v + d * d)
        U, n = self.U, self.n
        return np.array([(U[0] * u + n[0] * d) * k, (U[1] * u + n[1] * d) * k, v * k])

    def poly(self, kind, pts, colour, alpha=0.1, normals=None, want=None, **k):
        G.poly(kind, [self.p(*q) for q in pts], colour, alpha,
               None if normals is None else [self.dir(*q) for q in normals],
               None if want is None else self.dir(*want), **k)

    def flat(self, kind, u0, u1, v0, v1, d, colour, alpha=0.1, **k):
        self.poly(kind, [(u0, v0, d), (u1, v0, d), (u1, v1, d), (u0, v1, d)], colour, alpha, **k)

    def bar(self, kind, u0, u1, v0, v1, d0, d1, colour, alpha=0.1, faces="FLRTB"):
        """A box standing from d0 out to d1: Front, Left, Right, Top, Bottom, bacK."""
        q = {"F": [(u0, v0, d1), (u1, v0, d1), (u1, v1, d1), (u0, v1, d1)],
             "K": [(u1, v0, d0), (u0, v0, d0), (u0, v1, d0), (u1, v1, d0)],
             "L": [(u0, v0, d0), (u0, v0, d1), (u0, v1, d1), (u0, v1, d0)],
             "R": [(u1, v0, d1), (u1, v0, d0), (u1, v1, d0), (u1, v1, d1)],
             "T": [(u0, v1, d1), (u1, v1, d1), (u1, v1, d0), (u0, v1, d0)],
             "B": [(u0, v0, d0), (u1, v0, d0), (u1, v0, d1), (u0, v0, d1)]}
        for f in faces:
            self.poly(kind, q[f], colour, alpha)

    def shape(self, kind, loops, d, colour, alpha=0.1, **k):
        """A flat shape of an outline and its holes ([(u, v)]), facing out at depth d."""
        pts = [q for lp in loops for q in lp]
        tris = tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops])
        cs = [colour(*q) for q in pts] if callable(colour) else None
        for t in tris:
            q = [pts[i] for i in t]
            self.poly(kind, [(a[0], a[1], d) for a in q], colour if cs is None else [cs[i] for i in t], alpha, want=(0, 0, 1), **k)

    def tube(self, kind, path, r, colour, alpha=0.4, sides=6, closed=False):
        tube(kind, [self.p(*q) for q in path], r, colour, alpha, sides, closed)


def tube(kind, path, r, colour, alpha=0.4, sides=6, closed=False):
    path = [np.array(p, float) for p in path]
    path = [p for i, p in enumerate(path) if i == 0 or np.linalg.norm(p - path[i - 1]) > 1e-5]
    m = len(path)
    if m < 2:
        return
    rad = r if isinstance(r, (list, tuple)) else [r] * m
    rings, norms = [], []
    a = None
    for i, p in enumerate(path):
        q0, q1 = (path[(i - 1) % m], path[(i + 1) % m]) if closed else (path[max(i - 1, 0)], path[min(i + 1, m - 1)])
        t = q1 - q0
        t /= max(np.linalg.norm(t), 1e-9)
        if a is None:
            a = np.cross(t, [0, 0, 1.0])
            if np.linalg.norm(a) < 1e-3:
                a = np.cross(t, [1.0, 0, 0])
        a = a - t * (a @ t)
        a /= max(np.linalg.norm(a), 1e-9)
        b = np.cross(t, a)
        ds = [math.cos(2 * PI * k / sides) * a + math.sin(2 * PI * k / sides) * b for k in range(sides)]
        rings.append([p + rad[i] * v for v in ds])
        norms.append(ds)
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        for k in range(sides):
            k2 = (k + 1) % sides
            G.poly(kind, [rings[i][k], rings[i][k2], rings[j][k2], rings[j][k]], colour, alpha,
                   normals=[norms[i][k], norms[i][k2], norms[j][k2], norms[j][k]], want=norms[i][k] + norms[i][k2])


def lathe(kind, c, prof, colour, alpha=0.1, seg=12, a0=0.0, a1=2 * PI, squash=1.0):
    """A turned shape about the upright axis at c = (x, y): prof [(r, z)] from the bottom up."""
    pn = profile_normals([(r, z) for r, z in prof])
    for j in range(len(prof) - 1):
        for i in range(seg):
            t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
            q, ns = [], []
            for t, k, e in ((t0, j, 0), (t1, j, 0), (t1, j + 1, 1), (t0, j + 1, 1)):
                r, z = prof[k]
                q.append((c[0] + r * math.cos(t), c[1] + r * math.sin(t), z))
                nr, nz = pn[j][e]
                ns.append(np.array([nr * math.cos(t), nr * math.sin(t), nz]))
            m = sum(ns)
            if np.linalg.norm(np.array(q[0]) - q[1]) < 1e-6:
                q, ns = [q[0], q[2], q[3]], [ns[0], ns[2], ns[3]]
            elif np.linalg.norm(np.array(q[2]) - q[3]) < 1e-6:
                q, ns = q[:3], ns[:3]
            G.poly(kind, q, colour, alpha, normals=ns, want=m)


def profile_normals(prof):
    """For each segment of [(d, v)] (going up, solid behind), the normals (nd, nv) at its two ends,
    smoothed where the turn is gentle."""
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
                m = n + seg[j]
                m = m / np.linalg.norm(m)
            ends.append(m)
        out.append(ends)
    return out


def text_shape(s, font):
    """[(triangle of (x, y))], and the size: a line of type set by Blender, cap height 1."""
    if (s, font) not in _TEXT:
        cu = bpy.data.curves.new("t", "FONT")
        for root in ("/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/"):
            if os.path.exists(root + font):
                cu.font = bpy.data.fonts.load(root + font, check_existing=True)
        cu.body = s
        cu.resolution_u = 3
        cu.space_character = 1.12
        o = bpy.data.objects.new("t", cu)
        scene.collection.objects.link(o)
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = [(q.co.x, q.co.y) for q in me.vertices]
        tris = [[v[i] for i in t.vertices] for t in me.loop_triangles]
        xs, ys = [q[0] for q in v], [q[1] for q in v]
        x0, y0, h = min(xs), 0.0, max(ys)
        tris = [[((x - x0) / h, (y - y0) / h) for x, y in t] for t in tris]
        _TEXT[(s, font)] = tris, (max(xs) - x0) / h
        bpy.data.objects.remove(o)
    return _TEXT[(s, font)]


def letters(F, s, uc, v, cap, d, colour, kind="Enamel", alpha=0.4, font="Times New Roman.ttf", wide=1.0):
    tris, w = text_shape(s, font)
    for t in tris:
        q = [(uc + (x - w / 2) * cap * wide, v + y * cap) for x, y in t]
        F.poly(kind, [(a, b, d(a, b) if callable(d) else d) for a, b in q], colour, alpha, want=(0, 0, 1))


def part(make, *a, **k):
    """What make(F, ...) builds on a face at the origin: {kind: arrays}, for put()."""
    global G
    keep, G = G, Geo()
    make(Face((0, 0, 0), (1, 0)), *a, **k)
    out, G = G.arrays(), keep
    return out


def put(what, F, u, v, d=0.0, s=1.0, tint=1.0, mirror=False):
    """Sets a part on face F with its origin at (u, v, d). Its panes get rooms of their own."""
    M = np.array([[F.U[0], -F.n[0], 0], [F.U[1], -F.n[1], 0], [0, 0, 1.0]])
    o = F.p(u, v, d)
    for kind, (P, N, C, U) in what.items():
        P, N, C = P * s, N, C.copy()
        if mirror:
            P = P * [-1, 1, 1]
            N = N * [-1, 1, 1]
            q = np.arange(len(P)).reshape(-1, 3)[:, [0, 2, 1]].ravel()
            P, N, C, U = P[q], N[q], C[q], U[q]
        C[:, :3] *= tint
        shift = np.array([o[0] * (1 if abs(F.U[0]) > 0.5 else 0) + o[1], o[2]]) * (GRAIN if kind == "Stone" else 1.0)
        BULK.setdefault(kind, []).append((P @ M.T + o, N @ M.T, C, U + shift % 7.0))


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

    def image(self, path, data=False, per=1.0, vector=None):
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

    def normal(self, path, per, strength, vector=None):
        n = self.image(path, True, per, vector)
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


def scaled_uv(g, su, sv):
    coord = g.new("ShaderNodeUVMap", uv_map="uv")
    scale = g.new("ShaderNodeVectorMath", operation="MULTIPLY")
    g.link(coord.outputs["UV"], scale.inputs[0])
    scale.inputs[1].default_value = (1 / su, 1 / sv, 1)
    return scale.outputs[0]


def grey(g, image):
    """A scan as a tone about its own mean (what the game's Stone and Stucco do with it)."""
    bw = g.new("ShaderNodeRGBToBW")
    g.link(image.outputs["Color"], bw.inputs[0])
    px = np.empty(len(image.image.pixels), np.float32)
    image.image.pixels.foreach_get(px)
    m = float((px.reshape(-1, 4)[::7, :3] @ np.array([0.2126, 0.7152, 0.0722])).mean())
    if image.image.colorspace_settings.name == "sRGB":
        rgb = px.reshape(-1, 4)[::7, :3]
        m = float((np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])).mean())
    return g.math("DIVIDE", bw.outputs[0], max(m, 0.01))


def scan(name):
    return os.path.join(GROUND_TEX, "T_%s_C.png" % name), os.path.join(GROUND_TEX, "T_%s_N.png" % name)


def import_prop(path, height):
    """A glb or gltf as one parent, its foot at the origin, `height` tall."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    s = height / (hi.z - lo.z) if height else 1.0
    M = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) if height else Vector((0, 0, 0)))
    out = []
    for o in new:
        if o.type == "MESH":
            o.data.name = o.name
            out.append((o.data, M @ o.matrix_world))
    for o in new:
        bpy.data.objects.remove(o)
    return out
