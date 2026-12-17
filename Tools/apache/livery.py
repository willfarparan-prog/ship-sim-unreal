"""The Apache's livery, painted in Blender: one atlas for the hull's sides, one for the deck.

Every shape is read off the user's two photos of #69: the sides through photo 1's camera
(hull.photo()), the deck off photo 2. The lightning blades are painted with numpy by
distance from their traced edges (yellow, white airbrush glow, light blue, blue, black
core) with barbs along them; words, numbers and badges are laid over that and the lot is
rendered flat.

Side atlas, 8192 x 2048: port on the top half, starboard on the bottom, u = s (stern 0, bow 1),
v = height above the keel over ZMAX. Port is seen with the bow to the left, so its words
are mirrored in the atlas. Deck atlas, 8192 x 2048: seen from above, bow right, port up.

Fonts: Superclarendon Black for APACHE (a heavy bracketed slab like the boat's), Arial Bold
Italic for the crew's names. They come from macOS; only the painted atlases leave this Mac.
The small words round the badges cannot be read in the photos, so theirs are my own.
"""
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hull as H  # noqa: E402

W_PX, H_PX = 8192, 2048
ZMAX = 2.2                       # metres of hull side each half covers
HALF = H.L / 8                   # world height of one half (the camera's units)
K = HALF / ZMAX
DECK_HALF = 1.30                 # the deck atlas covers y -1.3..1.3 (seen from above, bow right)
KD = (H.L / 4) / (2 * DECK_HALF)

SUPP = "/System/Library/Fonts/Supplemental"


def srgb(c):
    out = []
    for v in c[:3]:
        v = v / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return out


YELLOW = (250, 188, 8)
BOTTOM = (124, 48, 30)
RED = (198, 22, 22)
BLACK = (12, 12, 15)
WHITE = (246, 246, 242)
GOLD = (222, 168, 52)
MAROON = (98, 26, 20)
BLUE = (28, 52, 150)


def font(path, index, name):
    """A face of a system font, as a .ttf Blender can load."""
    out = os.path.join(H_WORK, name + ".ttf")
    if index is None:
        return bpy.data.fonts.load(path)
    if not os.path.exists(out):
        subprocess.check_call(["python3", os.path.join(HERE, "ttc.py"), path, str(index), out])
    return bpy.data.fonts.load(out)


H_WORK = ""


class Painter:
    def __init__(self, scene, work):
        global H_WORK
        H_WORK = work
        self.scene = scene
        self.mats = {}
        self.vmat = self._vertex_material()
        self.slab = font(SUPP + "/SuperClarendon.ttc", 7, "SuperclarendonBlack")
        self.sans = font(SUPP + "/Arial Bold.ttf", None, "ArialBold")
        self.script = font(SUPP + "/Arial Bold Italic.ttf", None, "ArialBoldItalic")
        self.side = None

    # --- materials ---
    def _vertex_material(self):
        m = bpy.data.materials.new("livery_vertex")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "Col"
        em = nt.nodes.new("ShaderNodeEmission")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(attr.outputs["Color"], em.inputs["Color"])
        nt.links.new(attr.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        return m

    def flat(self, colour):
        if colour not in self.mats:
            m = bpy.data.materials.new("livery_%d_%d_%d" % colour)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*srgb(colour), 1)
            nt.links.new(em.outputs[0], out.inputs["Surface"])
            self.mats[colour] = m
        return self.mats[colour]

    # --- placing: hull (s, z) to the camera's world ---
    def at(self, s, z, layer):
        if self.side == "deck":                  # z is the deck's y here
            return (s * H.L, (z + DECK_HALF) * KD, layer * 0.001)
        y0 = HALF if self.side == "port" else 0.0
        return (s * H.L, y0 + z * K, layer * 0.001)

    def mesh(self, name, verts, faces, colours):
        """verts in hull (s, z, layer); colours per vertex (r, g, b, alpha) sRGB 0..255 / alpha 0..1."""
        me = bpy.data.meshes.new(name)
        me.from_pydata([self.at(*v) for v in verts], [], faces)
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, c in enumerate(colours):
            attr.data[i].color = (*srgb(c), c[3] if len(c) > 3 else 1.0)
        me.materials.append(self.vmat)
        o = bpy.data.objects.new(name, me)
        self.scene.collection.objects.link(o)
        return o

    def poly(self, name, pts, colour, layer):
        """A filled outline of (s, z) points (convex or a simple fan from the centre)."""
        cs = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)
        verts = [(cs, cz, layer)] + [(s, z, layer) for s, z in pts]
        n = len(pts)
        faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
        return self.mesh(name, verts, faces, [colour] * len(verts))

    def strip(self, name, lower, upper, rows, layer):
        """A band between two curves of (s, z), coloured across by rows [(fraction, colour+alpha)]."""
        verts, colours, faces = [], [], []
        n = len(lower)
        for i in range(n):
            (s0, z0), (s1, z1) = lower[i], upper[i]
            for f, c in rows:
                verts.append((s0 + (s1 - s0) * f, z0 + (z1 - z0) * f, layer))
                colours.append(c)
        m = len(rows)
        for i in range(n - 1):
            for j in range(m - 1):
                a = i * m + j
                faces.append((a, a + m, a + m + 1, a + 1))
        return self.mesh(name, verts, faces, colours)

    def vec(self, u, v):
        """A step of u (along the hull, + forward) and v (up, or to port on deck) metres, in the atlas's world."""
        return (u, v * (KD if self.side == "deck" else K))

    def frame(self, U, V):
        """A drawing's right and up as the viewer sees them; on port the hull runs the other way."""
        if self.side == "port":
            return (-U[0], U[1]), (-V[0], V[1])
        return U, V

    def text(self, body, face, size, s, z, colour, layer, outline=0.0, align="CENTER", stretch=1.0, U=(1, 0), V=(0, 1)):
        """Words from a baseline point (s, z), running along U with their tops toward V (metres)."""
        cu = bpy.data.curves.new("t_" + body, "FONT")
        cu.body = body
        cu.font = face
        cu.size = size
        cu.align_x = align
        cu.offset = outline
        cu.resolution_u = 24
        cu.materials.append(self.flat(colour))
        probe = bpy.data.objects.new("t_" + body, cu)
        self.scene.collection.objects.link(probe)
        dg = self.scene.view_layers[0].depsgraph
        dg.update()
        me = bpy.data.meshes.new_from_object(probe.evaluated_get(dg))
        bpy.data.objects.remove(probe)
        U, V = self.frame(U, V)
        ux, uy = self.vec(*U)
        vx, vy = self.vec(*V)
        x, y, h = self.at(s, z, layer)
        # into the mesh itself: an object's matrix cannot hold a slant
        me.transform(Matrix(((ux * stretch, vx, 0, x), (uy * stretch, vy, 0, y), (0, 0, 1, h), (0, 0, 0, 1))))
        o = bpy.data.objects.new("t_" + body, me)
        self.scene.collection.objects.link(o)
        return o

    def shape(self, name, s, z, pts, colour, layer, U=(1, 0), V=(0, 1)):
        """A filled outline of (u, v) metres from (s, z) in the frame U, V."""
        U, V = self.frame(U, V)
        return self.poly(name, [(s + (u * U[0] + v * V[0]) / H.L, z + u * U[1] + v * V[1]) for u, v in pts], colour, layer)

    def oval(self, name, s, z, rx, ry, colour, layer, U=(1, 0), V=(0, 1), n=128):
        return self.shape(name, s, z, [(rx * math.cos(2 * math.pi * k / n), ry * math.sin(2 * math.pi * k / n)) for k in range(n)],
                          colour, layer, U, V)

    def arc_text(self, body, face, size, s, z, rx, ry, a0, a1, colour, layer, U=(1, 0), V=(0, 1), inward=False):
        """Letters spaced round an oval from angle a0 to a1 (degrees)."""
        for k, ch in enumerate(body):
            if ch == " ":
                continue
            a = math.radians(a0 + (a1 - a0) * (k + 0.5) / len(body))
            n = Vector((math.cos(a) / rx, math.sin(a) / ry)).normalized()
            if inward:
                n = -n
            t = Vector((n.y, -n.x))
            c = Vector((rx * math.cos(a), ry * math.sin(a))) - n * size * 0.35
            self.text(ch, face, size, s + (c.x * U[0] + c.y * V[0]) / H.L, z + c.x * U[1] + c.y * V[1], colour, layer,
                      U=(t.x * U[0] + t.y * V[0], t.x * U[1] + t.y * V[1]), V=(n.x * U[0] + n.y * V[0], n.x * U[1] + n.y * V[1]))

    def fit(self, body, face, size, width):
        """The stretch that makes these words `width` metres long."""
        cu = bpy.data.curves.new("probe", "FONT")
        cu.body, cu.font, cu.size = body, face, size
        o = bpy.data.objects.new("probe", cu)
        self.scene.collection.objects.link(o)
        dg = self.scene.view_layers[0].depsgraph
        dg.update()
        bb = o.evaluated_get(dg).bound_box
        w = max(v[0] for v in bb) - min(v[0] for v in bb)
        bpy.data.objects.remove(o)
        return width / w


# --- the painted ground: numpy -----------------------------------------------------

# The lightning on the side (photo 1's pixels): a wide V that dives from the stern to the chine and
# climbs to the sheer under the foredeck. OUTER are its lower edges, INNER its upper one.
SIDE_OUTER_AFT = [(186, 352), (190, 367), (202, 373), (221, 386), (244, 394), (262, 401), (290, 406), (330, 414), (350, 430)]
SIDE_OUTER_FWD = [(470, 430), (482, 410), (496, 403), (546, 390), (587, 376), (624, 355), (651, 342), (690, 326), (716, 306)]
SIDE_INNER = [(282, 340), (291, 357), (312, 369), (332, 378), (354, 391), (380, 402), (408, 406), (434, 403), (471, 387), (514, 364),
              (546, 342), (566, 320)]
# The same lightning carried over the foredeck (photo 2), as (s, metres off the centreline).
DECK_OUTER = [(0.842, -0.20), (0.826, 0.0), (0.765, 0.43), (0.700, 0.86), (0.655, 1.11), (0.620, 1.34)]
DECK_INNER = [(0.800, -0.20), (0.782, 0.0), (0.690, 0.42), (0.585, 0.84), (0.500, 1.16), (0.460, 1.34)]

# Colour by depth into the blade, metres.
RAMP_D = [-0.17, -0.085, -0.02, 0.03, 0.085, 0.14, 0.20, 0.27]
RAMP_C = [YELLOW, (255, 226, 130), (255, 255, 255), (150, 206, 248), (44, 124, 226), (20, 56, 160), (12, 18, 58), BLACK]


def smooth_line(pts, per=7):
    """Catmull-Rom through points."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = p[i], p[i + 1], p[i + 2], p[i + 3]
        for k in range(per):
            f = k / per
            out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * f + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * f * f
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * f ** 3) for c in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def distance(X, Y, line):
    """Metres from every pixel to a polyline, and how far along it the nearest point is."""
    best = np.full(X.shape, 1e9, np.float32)
    along = np.zeros(X.shape, np.float32)
    run = 0.0
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        dx, dy = x1 - x0, y1 - y0
        n2 = dx * dx + dy * dy
        if n2 < 1e-10:
            continue
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / n2, 0, 1)
        d = (X - x0 - t * dx) ** 2 + (Y - y0 - t * dy) ** 2
        hit = d < best
        best = np.where(hit, d, best)
        along = np.where(hit, run + t * math.sqrt(n2), along)
        run += math.sqrt(n2)
    return np.sqrt(best), along


def within(X, Y, ring):
    """Even-odd: which pixels are inside a closed outline."""
    c = np.zeros(X.shape, bool)
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if y0 == y1:
            continue
        c ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return c


def barbs(d, along, seed, jag):
    """Lightning: teeth cut obliquely along the edge, so each ends in a point (photo 2)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(d.shape, np.float32)
    for period, depth, lean in ((0.95, 0.15 * jag, 2.4), (0.43, 0.045 * jag, 1.6)):
        wander = 0.24 * np.sin(along * 1.25 + seed)     # no two teeth alike
        a = (along + wander + lean * d) / period + rng.random()
        n = np.floor(a).astype(np.int32)
        amp = rng.uniform(0.35, 1.0, 4096).astype(np.float32)[np.clip(n + 2048, 0, 4095)]
        out += (a - n - 0.5) * depth * amp
    return out


def ramp(d):
    return np.stack([np.interp(d, RAMP_D, [c[k] for c in RAMP_C]) for k in range(3)], axis=-1).astype(np.float32)


def blade(X, Y, edges, ring, seed, jag=1.0):
    """Depth into the blade: positive inside, with the barbs, from the nearest of its edges."""
    best, depth = None, None
    inside = within(X, Y, ring)
    for i, e in enumerate(edges):
        d, along = distance(X, Y, e)
        sd = np.where(inside, d, -d)
        sd = sd + barbs(sd, along, seed + i, jag) * np.clip(1.4 - np.abs(sd) / 0.35, 0, 1)
        if best is None:
            best, depth = d, sd
        else:
            depth = np.where(d < best, sd, depth)
            best = np.minimum(best, d)
    # where two edges are equally near, take the shallower of them: no seam down the middle
    return depth


def soft(d, px):
    return np.clip(d / px + 0.5, 0, 1)[..., None]


def save_rgb(path, rgb):
    """rgb: rows bottom to top, 0..255 sRGB."""
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    img.colorspace_settings.name = "sRGB"
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = np.clip(rgb, 0, 255) / 255
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def ground_side(path):
    hpx = H_PX // 2
    s = (np.arange(W_PX) + 0.5) / W_PX
    z = (np.arange(hpx) + 0.5) / hpx * ZMAX
    X, Z = np.meshgrid((s * H.L).astype(np.float32), z.astype(np.float32))

    def m(line):
        return [(a * H.L, b) for a, b in (H.photo(*q) for q in smooth_line(line))]
    aft, fwd, inner = m(SIDE_OUTER_AFT), m(SIDE_OUTER_FWD), m(SIDE_INNER)
    ring = aft + fwd + inner[::-1]
    rgb = ramp(blade(X, Z, [aft, fwd, inner], ring, 5, 0.55))
    zs = np.array([H.sheer(v) for v in s], np.float32)[None, :]
    zc = np.array([H.chine(v) for v in s], np.float32)[None, :]
    rgb = np.where((Z > zs + 0.03)[..., None], np.array(YELLOW, np.float32), rgb)
    # the brown bottom, a fine black line over it
    k = soft(zc + 0.016 - Z, 0.003)
    rgb = rgb * (1 - k) + np.array(BLACK, np.float32) * k
    k = soft(zc - Z, 0.003)
    rgb = rgb * (1 - k) + np.array(BOTTOM, np.float32) * k
    save_rgb(path, np.concatenate([rgb, rgb], axis=0))     # starboard below, port above: the same


def ground_deck(path):
    s = (np.arange(W_PX) + 0.5) / W_PX
    y = ((np.arange(H_PX) + 0.5) / H_PX - 0.5) * 2 * DECK_HALF
    X, Y = np.meshgrid((s * H.L).astype(np.float32), y.astype(np.float32))

    def m(line):
        return [(a * H.L, b) for a, b in smooth_line(line)]
    outer, inner = m(DECK_OUTER), m(DECK_INNER)
    ring = outer + inner[::-1]
    out = np.zeros((H_PX, W_PX, 3), np.float32)
    for half, seed in ((Y >= 0, 11), (Y < 0, 23)):           # each side barbed its own way
        rows = np.where(half[:, 0])[0]
        out[rows] = ramp(blade(X[rows], np.abs(Y[rows]), [outer, inner], ring, seed))
    save_rgb(path, out)


def lay_ground(p, path):
    """The numpy ground on a plane behind everything else."""
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(0, 0, 0), (H.L, 0, 0), (H.L, H.L / 4, 0), (0, H.L / 4, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(m)
    p.scene.collection.objects.link(bpy.data.objects.new("ground", me))


# --- badges and numbers --------------------------------------------------------------

def octagon(x0, y0, x1, y1, c):
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def block_69(p, s, z, h, U, V, layer=14):
    """The boat's block numerals: bevelled corners, square counters, set on a slant. (s, z) is the
    middle of the pair's foot."""
    w, t, gap = h * 0.60, h * 0.19, h * 0.17

    def draw(u0, flip):
        def q(pts):
            return [((u0 + w - u) if flip else (u0 + u), (h - v) if flip else v) for u, v in pts]
        mid = h * 0.60
        p.shape("digit", s, z, q(octagon(0, 0, w, h, h * 0.11)), BLACK + (1,), layer, U, V)
        p.shape("counter", s, z, q(octagon(t, t, w - t, mid - t, h * 0.03)), WHITE + (1,), layer + 1, U, V)
        p.shape("gape", s, z, q([(t, mid), (w - t, mid), (w - t, h - t), (t, h - t)]), WHITE + (1,), layer + 1, U, V)
        p.shape("gape", s, z, q([(w - t - 0.002, mid), (w + 0.01, mid), (w + 0.01, h * 0.76), (w - t - 0.002, h * 0.76)]),
                WHITE + (1,), layer + 1, U, V)
        p.shape("nick", s, z, q([(w - h * 0.11, mid), (w + 0.01, mid), (w + 0.01, mid - h * 0.11)]), WHITE + (1,), layer + 1, U, V)
    draw(-gap / 2 - w, False)
    draw(gap / 2, True)


def flags_badge(p, s, z, rx, ry, rim, words, U=(1, 0), V=(0, 1)):
    """The offshore badge: a lettered ring, a white field, a chequered and a black flag crossed."""
    p.oval("f0", s, z, rx, ry, rim + (1,), 6, U, V)
    p.oval("f1", s, z, rx * 0.965, ry * 0.955, WHITE + (1,), 7, U, V)
    p.oval("f2", s, z, rx * 0.95, ry * 0.935, rim + (1,), 8, U, V)
    p.oval("f3", s, z, rx * 0.70, ry * 0.66, WHITE + (1,), 9, U, V)
    size = min(rx, ry) * 0.23
    mx, my = rx * 0.825, ry * 0.80
    p.arc_text(words[0], p.sans, size, s, z, mx, my, 196, -16, WHITE, 10, U, V)
    p.arc_text(words[1], p.sans, size, s, z, mx, my, 222, 318, (232, 92, 60), 10, U, V, inward=True)
    k = min(rx / 0.50, ry / 0.38)
    for side, fill in ((-1, None), (1, BLACK)):
        a = math.radians(90 - side * 30)
        d = Vector((math.cos(a), math.sin(a)))
        n = Vector((-d.y, d.x))
        foot = Vector((-side * 0.085 * k, -0.225 * k))
        tip = foot + d * 0.43 * k
        w = 0.007 * k
        p.shape("pole", s, z, [tuple(foot + n * w), tuple(foot - n * w), tuple(tip - n * w), tuple(tip + n * w)], BLACK + (1,), 11, U, V)
        out = Vector((side * 0.94, 0.0)) + Vector((0, 0.16))
        out.normalize()
        fl, fh = 0.165 * k, 0.19 * k
        nx, ny = 5, 4

        def at(i, j):
            q = tip - d * (fh * j / ny) + out * (fl * i / nx)
            return (q.x, q.y + 0.010 * k * math.sin(2.6 * math.pi * i / nx))
        cell = [at(i, 0) for i in range(nx + 1)] + [at(i, ny) for i in range(nx, -1, -1)]
        p.shape("flag", s, z, cell, (fill or (236, 236, 232)) + (1,), 12, U, V)
        for i in range(nx):
            for j in range(ny):
                if fill is None and (i + j) % 2 == 0:
                    p.shape("check", s, z, [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)], BLACK + (1,), 13, U, V)
        if fill is None:
            p.shape("flag_edge", s, z, [at(nx, 0), at(nx, ny), (at(nx, ny)[0] - 0.004 * k, at(nx, ny)[1]), (at(nx, 0)[0] - 0.004 * k, at(nx, 0)[1])],
                    BLACK + (1,), 13, U, V)


def chief_badge(p, s, z, r, rim, field, words=None, U=(1, 0), V=(0, 1), feather=WHITE, tip=BLUE):
    """The round Apache badge: a chief's head in a feather bonnet, facing left."""
    p.oval("c0", s, z, r, r, BLACK + (1,), 6, U, V)
    p.oval("c1", s, z, r * 0.96, r * 0.96, rim + (1,), 7, U, V)
    inner = 0.66 if words else 0.90
    if words:
        p.oval("c2", s, z, r * (inner + 0.03), r * (inner + 0.03), GOLD + (1,), 8, U, V)
        p.arc_text(words[0], p.sans, r * 0.21, s, z, r * 0.82, r * 0.82, 200, -20, GOLD, 10, U, V)
        p.arc_text(words[1], p.sans, r * 0.21, s, z, r * 0.82, r * 0.82, 222, 318, GOLD, 10, U, V, inward=True)
    p.oval("c3", s, z, r * inner, r * inner, field + (1,), 9, U, V)
    k = r * inner
    hub = Vector((-0.02, 0.10))
    for i in range(11):                                  # the bonnet: feathers from the brow round to the nape
        a = math.radians(112 - 17.5 * i)
        d = Vector((math.cos(a), math.sin(a)))
        n = Vector((-d.y, d.x))
        l0, l1 = 0.26, 0.82 - 0.012 * i
        w = 0.085
        def q(l, side, f=1.0):
            c = (hub + d * l + n * side * w * f) * k
            return (c.x, c.y)
        p.shape("feather", s, z, [q(l0, 1, 0.6), q(l0, -1, 0.6), q(l1 - 0.10, -1), q(l1, 0), q(l1 - 0.10, 1)], feather + (1,), 11, U, V)
        p.shape("feather_tip", s, z, [q(l1 - 0.20, 1), q(l1 - 0.20, -1), q(l1 - 0.10, -1), q(l1, 0), q(l1 - 0.10, 1)], tip + (1,), 12, U, V)
    skin = (196, 112, 62)
    face = [(-0.26, 0.26), (-0.30, 0.10), (-0.42, -0.06), (-0.33, -0.12), (-0.35, -0.22), (-0.28, -0.36), (-0.10, -0.42), (0.06, -0.60),
            (0.20, -0.52), (0.20, 0.00), (0.14, 0.28)]
    p.shape("face", s, z, [(u * k, v * k) for u, v in face], skin + (1,), 13, U, V)
    p.shape("hair", s, z, [(u * k, v * k) for u, v in ((0.02, 0.22), (0.22, 0.26), (0.30, -0.10), (0.26, -0.62), (0.12, -0.66), (0.08, -0.2))],
            BLACK + (1,), 14, U, V)
    p.shape("band", s, z, [(u * k, v * k) for u, v in ((-0.29, 0.20), (0.22, 0.24), (0.21, 0.40), (-0.24, 0.36))], RED + (1,), 15, U, V)
    p.shape("eye", s, z, [(u * k, v * k) for u, v in ((-0.23, 0.04), (-0.12, 0.05), (-0.13, 0.01))], BLACK + (1,), 15, U, V)


# --- the sides -----------------------------------------------------------------------

def paint_side(p, side):
    p.side = side
    # Lines climb toward the bow on both sides: read from port, that is downhill.
    climb = -1 if side == "port" else 1
    chief_badge(p, *H.photo(180, 390), 0.33, MAROON, (150, 40, 30), ("APACHE POWERBOATS", "MIAMI"))
    flags_badge(p, *H.photo(408.5, 373.5), 0.50, 0.385, BLACK, ("OFFSHORE POWERBOAT RACING", "APACHE"))

    # APACHE, slanted, its foot climbing from (592, 377) to (777, 367): dark red edge, red face.
    a, b = H.photo(592, 377), H.photo(780, 367)
    dx, dz = (b[0] - a[0]) * H.L, b[1] - a[1]
    n = math.hypot(dx, dz)
    U, V = (dx / n, climb * dz / n), (0.26, 1.0)
    size = 0.62
    st = p.fit("APACHE", p.slab, size, n)
    for colour, layer, grow in (((70, 6, 10), 12, 0.020), (RED, 13, 0.0)):
        p.text("APACHE", p.slab, size, a[0] + dx / 2 / H.L, (a[1] + b[1]) / 2, colour, layer, outline=grow, stretch=st, U=U, V=V)

    # The number panel: a white slanted band from sheer to chine, black lines at its ends (photo corners).
    corners = [H.photo(*q) for q in ((833, 318), (910, 316), (874.6, 369.5), (787, 385))]
    corners[0] = (corners[0][0], H.sheer(corners[0][0]))
    corners[1] = (corners[1][0], H.sheer(corners[1][0]))
    corners[2] = (corners[2][0], H.chine(corners[2][0]) + 0.016)
    corners[3] = (corners[3][0], H.chine(corners[3][0]) + 0.016)
    (a1, a2, a3, a4) = corners

    def between(q0, q1, n=24):
        return [(q0[0] + (q1[0] - q0[0]) * k / n, q0[1] + (q1[1] - q0[1]) * k / n) for k in range(n + 1)]
    lo = [(q[0], max(q[1], H.chine(q[0]) + 0.016)) for q in between(a4, a3)]
    lo = [(q[0], H.chine(min(q[0], 1)) + 0.016) for q in lo]
    hi = [(q[0], H.sheer(q[0])) for q in between(a1, a2)]
    p.strip("panel", lo, hi, [(0, WHITE + (1,)), (1, WHITE + (1,))], 11)
    for q0, q1 in ((a4, a1), (a3, a2)):
        w = 0.016 / H.L
        p.poly("panel_line", [(q0[0] - w, q0[1]), (q0[0] + w, q0[1]), (q1[0] + w, q1[1]), (q1[0] - w, q1[1])], BLACK + (1,), 12)
    foot = H.photo(844, 366)
    slant = ((a1[0] - a4[0]) * H.L) / (a1[1] - a4[1])
    block_69(p, foot[0], foot[1] - 0.01, 0.60, (1, climb * 0.10), (climb * slant * 0.62, 1.0))

    # APACHE47 along the hatch's side, over the shoulder.
    s0, s1 = 0.045, 0.156
    z0, z1 = (H.moulding(s, H.half_beam(s) - 0.31) + 0.026 for s in (s0, s1))
    dx, dz = (s1 - s0) * H.L, z1 - z0
    n = math.hypot(dx, dz)
    st = p.fit("APACHE47", p.slab, 0.285, n)
    for colour, layer, grow in (((70, 6, 10), 12, 0.006), (RED, 13, 0.0)):
        p.text("APACHE47", p.slab, 0.285, (s0 + s1) / 2, (z0 + z1) / 2, colour, layer, outline=grow, stretch=st, U=(dx / n, climb * dz / n))


# --- the deck --------------------------------------------------------------------------

def paint_deck(p):
    p.side = "deck"
    fromaft = {"U": (0, -1), "V": (1, 0)}                  # read looking forward: right is starboard
    # 69 ahead of the lightning's point, split by the centreline as on the boat
    s0, s1, hw = 0.834, 0.893, 0.37
    p.poly("dp0", [(s0 - 0.0012, -hw - 0.016), (s1 + 0.0012, -hw - 0.016), (s1 + 0.0012, hw + 0.016), (s0 - 0.0012, hw + 0.016)], BLACK + (1,), 10)
    p.poly("dp1", [(s0, -hw), (s1, -hw), (s1, hw), (s0, hw)], WHITE + (1,), 11)
    block_69(p, s0 + 0.0135, 0.0, 0.50, **fromaft)
    for y in (0.185, -0.185):                             # the bars under the numerals
        p.poly("bar", [(s0 + 0.0055, y - 0.14), (s0 + 0.0080, y - 0.14), (s0 + 0.0080, y + 0.14), (s0 + 0.0055, y + 0.14)], BLACK + (1,), 14)
    flags_badge(p, 0.545, 0.0, 0.50, 0.46, BLUE, ("OFFSHORE POWERBOAT RACING", "APACHE"), **fromaft)
    # hatch lids: a round badge each, the maker's name, the black A plate to starboard
    for y in (0.46, -0.46):
        chief_badge(p, 0.072, y, 0.19, (236, 214, 170), (238, 160, 62), None, feather=(250, 236, 210), tip=(190, 70, 30), **fromaft)
        for colour, layer, grow in (((96, 40, 14), 9, 0.0),):
            p.text("Apache", p.script, 0.15, 0.104, y, colour, layer, outline=grow, stretch=1.15, **fromaft)
        p.poly("rule", [(0.1015, y - 0.26), (0.1022, y - 0.26), (0.1022, y + 0.26), (0.1015, y + 0.26)], (96, 40, 14, 1), 9)
    s, y = 0.150, -0.46
    p.shape("plate", s, y, [(-0.22, -0.11), (0.22, -0.11), (0.22, 0.11), (-0.22, 0.11)], (58, 60, 64, 1), 9, **fromaft)
    p.text("A", p.slab, 0.20, s - 0.0050, y, WHITE, 10, stretch=1.35, **fromaft)
    # the crew's names along the shoulders, read from outboard
    for side in (1, -1):
        for s, title, name in ((0.052, "Rigging", "Bobby Moore"), (0.124, "Design", "Mark McManus")):
            y = side * (H.half_beam(s) - 0.175)
            U, V = ((-1, 0), (0, -1)) if side > 0 else ((1, 0), (0, 1))
            for text, off, colour in ((title, -0.36, (196, 70, 20)), (name, 0.14, BLACK)):
                p.text(text, p.script, 0.085, s + U[0] * off / H.L, y, colour, 9, U=U, V=V)


def _scene(name, out_png):
    scene = bpy.data.scenes.new(name)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.filter_width = 1.2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.resolution_x, scene.render.resolution_y = W_PX, H_PX
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    world = bpy.data.worlds.new("black")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
    scene.world = world
    cam = bpy.data.cameras.new(name + "_cam")
    cam.type = "ORTHO"
    cam.ortho_scale = H.L
    co = bpy.data.objects.new(name + "_cam", cam)
    scene.collection.objects.link(co)
    co.location = (H.L / 2, H.L / 8, 10)
    scene.camera = co
    scene.render.filepath = out_png
    _gpu(scene)
    return scene


def paint(work, what, out_png):
    """Paint one atlas ("side" or "deck") to out_png."""
    scene = _scene("livery_" + what, out_png)
    p = Painter(scene, work)
    base = os.path.join(work, "ground_%s.png" % what)
    (ground_side if what == "side" else ground_deck)(base)
    lay_ground(p, base)
    if what == "side":
        paint_side(p, "port")
        paint_side(p, "starboard")
    else:
        paint_deck(p)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    print("LIVERY", out_png)


def _gpu(scene):
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"


def deck_uv(x, y):
    """The deck atlas coordinates of a point on the deck (seen from above)."""
    return (min(max(H.s_of(x), 0.0005), 0.9995), 0.5 + y / (2 * DECK_HALF))


def uv(x, z, port):
    """The atlas coordinates of a point on the hull's side."""
    s = H.s_of(x)
    v = z / ZMAX * 0.5
    return (min(max(s, 0.0005), 0.9995), (0.5 + v) if port else v)
