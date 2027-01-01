"""The South Beach planting's leaf cards: an atlas of sprigs, modelled and rendered here in Blender.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/textures/deco_sprigs.py

Writes Tools/landmarks/models/deco_tex/sprigs.png: 2048 px, 4 x 4 cells of 512, cut out by alpha, no
colour of its own (a light grey with each leaf's shading, so that the card's vertex colour tints it).
Rows from the top (deco_kit.py's SPRIGS):
    small   oval leaves, many: ficus, ixora, privet, cocoplum hedges
    broad   paddle leaves, few: clusia, seagrape, pitch apple
    lance   narrow leaves in rosettes: silver buttonwood, oleander
    bloom   two cells of papery bracts (bougainvillea, geranium), two of feather fronds (areca, fern)
Everything is made here from numbers: no picture is copied.
"""
import math
import os
import random

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "landmarks", "models", "deco_tex")
CELL, GRID = 512, 4
random.seed(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, base, rough, thru):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeAttribute")
    col.attribute_name = "col"
    k = nt.nodes.new("ShaderNodeMix")
    k.data_type, k.blend_type = "RGBA", "MULTIPLY"
    k.inputs[0].default_value = 1.0
    k.inputs[6].default_value = (base, base, base, 1)
    nt.links.new(col.outputs["Color"], k.inputs[7])
    nt.links.new(k.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.25
    t, mx = nt.nodes.new("ShaderNodeBsdfTranslucent"), nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(k.outputs[2], t.inputs[0])
    mx.inputs[0].default_value = thru
    nt.links.new(b.outputs[0], mx.inputs[1])
    nt.links.new(t.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs[0])
    return m


LEAF, BARK = material("leaf", 0.62, 0.45, 0.25), material("bark", 0.30, 0.9, 0.0)
V, F, C, MI = [], [], [], []


def grid(rows, tone, mat):
    """Rows of points as a sheet, each vertex with its tone."""
    at = len(V)
    n = len(rows[0])
    for r, ts in zip(rows, tone):
        V.extend([tuple(p) for p in r])
        C.extend(ts)
    for i in range(len(rows) - 1):
        for j in range(n - 1):
            a = at + i * n + j
            F.append((a, a + 1, a + n + 1, a + n))
            MI.append(mat)


def leaf(base, along, up, length, width, tip=0.55, fold=0.25, curl=0.25, tone=1.0, wave=0.0):
    """One leaf from its base, along its midrib, with a fold and a curl. tip: where it is widest."""
    a = np.array(along, float)
    a /= np.linalg.norm(a)
    u = np.array(up, float) - a * float(np.dot(up, a))
    u /= max(np.linalg.norm(u), 1e-6)
    s = np.cross(a, u)
    rows, tones = [], []
    m, n = 11, 7
    for i in range(m):
        t = i / (m - 1)
        w = width / 2 * (math.sin(math.pi * t ** (math.log(0.5) / math.log(tip))) ** 0.72 if 0 < t < 1 else 0.02)
        p = np.array(base, float) + a * length * t + u * length * curl * (t - t * t * 1.6)
        row, tr = [], []
        for j in range(n):
            v = -1 + 2 * j / (n - 1)
            row.append(p + s * w * v + u * (abs(v) * w * fold + wave * w * math.sin(9 * t + 3 * v)))
            vein = 1.16 if j == n // 2 else (0.94 if (i + j) % 2 else 1.0)       # a pale midrib, faint side veins
            tr.append(tone * vein * (0.90 + 0.16 * t))
        rows.append(row)
        tones.append(tr)
    grid(rows, tones, 0)


def twig(points, r0, r1):
    points = [np.array(p, float) for p in points]
    rows = []
    for i, p in enumerate(points):
        t = i / (len(points) - 1)
        d = points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        a = np.cross(d, [0.0, 0, 1])
        a /= max(np.linalg.norm(a), 1e-6)
        b = np.cross(d, a)
        r = r0 + (r1 - r0) * t
        rows.append([p + r * (math.cos(q) * a + math.sin(q) * b) for q in np.linspace(0, 2 * math.pi, 7)])
    grid(rows, [[1.0] * 7 for _ in rows], 1)


U = random.uniform


def branchlet(cx, cy, count, length, width, tip, angle, spread=0.40, curl=0.25, wave=0.0, forks=3):
    """A spray seen from outside the bush: twigs fan from the middle, their leaves overlap, outer
    ones flat to us, inner ones standing up. The cell is 1 x 1 about (cx, cy); z is toward us."""
    start = U(0, 6.28)
    for k in range(forks):
        th = start + 2 * math.pi * k / forks + U(-0.35, 0.35)
        reach = spread * U(0.72, 0.95)
        bend = U(-0.5, 0.5)
        pts = [(cx + reach * t * math.cos(th + bend * t), cy + reach * t * math.sin(th + bend * t), 0.10 * math.sin(2.2 * t) + U(-0.004, 0.004)) for t in np.linspace(0, 1, 7)]
        twig(pts, 0.007, 0.003)
        n = count // forks
        for i in range(n):
            t = (i + 0.6) / n
            q = np.array(pts[min(int(t * 6), 5)]) * (1 - (t * 6) % 1) + np.array(pts[min(int(t * 6) + 1, 6)]) * ((t * 6) % 1)
            side = 1 if i % 2 else -1
            a = th + bend * t + (side * angle * U(0.7, 1.2) if i < n - 1 else U(-0.2, 0.2))
            lift = U(0.0, 0.55) * (1.15 - t)
            ln = length * U(0.72, 1.12)
            end = q[:2] - np.array([cx, cy]) + ln * np.array([math.cos(a), math.sin(a)])
            if max(abs(end)) > 0.485:                                        # keep inside the cell
                ln *= max(0.3, (0.485 - max(abs(q[:2] - np.array([cx, cy])))) / max(max(abs(ln * np.array([math.cos(a), math.sin(a)]))), 1e-6))
            leaf(q + np.array([0, 0, 0.004]), (math.cos(a), math.sin(a), lift), (U(-0.3, 0.3), U(-0.3, 0.3), 1), ln, ln * width / length * U(0.85, 1.1),
                 tip, U(0.12, 0.38), curl * U(0.4, 1.2), U(0.72, 1.12), wave)


def tuft(cx, cy, count, length, width, tip, curl=0.25, wave=0.0):
    """What shows between the twigs: a ragged disc of leaves lying deeper, darker, every way round."""
    lobes = [(U(0.28, 0.44), U(0, 6.28)) for _ in range(3)]
    for i in range(count):
        th = U(0, 6.28)
        edge = 0.31 + 0.09 * math.sin(3 * th + lobes[0][1]) + 0.05 * math.sin(5 * th + lobes[1][1])
        d = edge * math.sqrt((i + 0.5) / count)
        a = th + U(-1.1, 1.1)
        c = np.array([cx + d * math.cos(th), cy + d * math.sin(th)])
        ln = length * U(0.70, 1.10)
        end = c - np.array([cx, cy]) + ln * np.array([math.cos(a), math.sin(a)])
        if max(abs(end)) > 0.485:
            ln *= 0.6
        deep = U(0, 1)
        leaf((*c, -0.03 - 0.10 * deep), (math.cos(a), math.sin(a), U(0.0, 0.45)), (U(-0.45, 0.45), U(-0.45, 0.45), 1), ln, ln * width / length * U(0.85, 1.1),
             tip, U(0.12, 0.38), curl * U(0.4, 1.2), U(0.72, 1.0) * (1 - 0.35 * deep), wave)


def bracts(cx, cy, heads):
    """Bougainvillea: threes of papery bracts round a tiny flower."""
    for _ in range(heads):
        r, th = 0.36 * math.sqrt(U(0, 1)), U(0, 6.28)
        c = np.array([cx + r * math.cos(th), cy + r * math.sin(th), 0.16 * (1 - (r / 0.40) ** 2) + U(0, 0.05)])
        out = np.array([math.cos(th) * r * 1.6 + U(-0.4, 0.4), math.sin(th) * r * 1.6 + U(-0.4, 0.4), 1.0])
        out /= np.linalg.norm(out)
        e = np.cross(out, [U(-1, 1), U(-1, 1), 0.1])
        e /= np.linalg.norm(e)
        g = np.cross(out, e)
        tone = U(0.8, 1.15)
        for k in range(3):
            a = 2 * math.pi * k / 3 + U(-0.15, 0.15)
            leaf(c, e * math.cos(a) + g * math.sin(a) + out * 0.45, out, U(0.095, 0.125), U(0.08, 0.10), 0.45, 0.30, 0.10, tone * U(0.92, 1.05), 0.10)


def frond(cx, cy, n=17):
    """A feather leaf up the cell: an arching rib, leaflets on both sides."""
    lean = U(-0.06, 0.06)
    pts = [(cx + lean * (2 * t - 1) + 0.05 * math.sin(3 * t), cy - 0.47 + 0.90 * t, 0.12 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 12)]
    twig(pts, 0.008, 0.002)
    for i in range(n):
        t = 0.10 + 0.88 * i / (n - 1)
        q = np.array(pts[min(int(t * 11), 10)]) * (1 - (t * 11) % 1) + np.array(pts[min(int(t * 11) + 1, 11)]) * ((t * 11) % 1)
        ln = 0.42 * math.sin(math.pi * (0.16 + 0.78 * t)) ** 0.8
        for side in (-1, 1):
            a = math.pi / 2 - side * (1.15 - 0.55 * t) * U(0.92, 1.08)
            l2 = min(ln, 0.47 / max(abs(math.cos(a)), 0.2)) * U(0.88, 1.0)
            leaf(q, (math.cos(a), math.sin(a), U(-0.05, 0.25)), (0, 0, 1), l2, 0.030, 0.40, 0.55, 0.05, U(0.78, 1.1))


for col in range(4):
    x = col + 0.5
    tuft(x, 3.5, 78, 0.120, 0.062, 0.52)
    branchlet(x, 3.5, 60, 0.120, 0.064, 0.52, 0.95, 0.40, 0.22, forks=6)
    tuft(x, 2.5, 34, 0.185, 0.130, 0.60, 0.18)
    branchlet(x, 2.5, 26, 0.190, 0.135, 0.60, 0.95, 0.36, 0.18, forks=5)
    tuft(x, 1.5, 84, 0.150, 0.044, 0.55, 0.30)
    branchlet(x, 1.5, 72, 0.150, 0.044, 0.55, 0.70, 0.38, 0.30, forks=6)
    (bracts(x, 0.5, 74) if col < 2 else frond(x, 0.5))

me = bpy.data.meshes.new("sprigs")
me.from_pydata(V, [], F)
for m in (LEAF, BARK):
    me.materials.append(m)
me.polygons.foreach_set("material_index", MI)
me.polygons.foreach_set("use_smooth", [True] * len(F))
at = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
at.data.foreach_set("color", np.array([[c, c, c, 1.0] for c in C], np.float32).ravel())
scene.collection.objects.link(bpy.data.objects.new("sprigs", me))

cam = bpy.data.cameras.new("cam")
cam.type, cam.ortho_scale = "ORTHO", float(GRID)
co = bpy.data.objects.new("cam", cam)
co.location = (GRID / 2, GRID / 2, 5)
scene.collection.objects.link(co)
scene.camera = co
sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 1.5, 0.9
so = bpy.data.objects.new("sun", sun)
so.rotation_euler = (math.radians(-28), math.radians(12), 0)                 # light from the top of the card, a little left
scene.collection.objects.link(so)
w = bpy.data.worlds.new("w")
scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.75

r = scene.render
r.engine = "CYCLES"
r.film_transparent = True
r.resolution_x = r.resolution_y = CELL * GRID
r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
scene.cycles.samples = 32
scene.cycles.use_denoising = False
scene.view_settings.view_transform = "Standard"
scene.cycles.device = "CPU"                                                # (small, and it leaves the graphics card to the buildings)
r.threads_mode, r.threads = "FIXED", 5
os.makedirs(OUT, exist_ok=True)
raw = os.path.join(OUT, "sprigs.png")
r.filepath = raw
bpy.ops.render.render(write_still=True)

# Even the brightness (mean 0.5 linear where solid), and run the leaves' colour out under the cut edge,
# so no dark rim shows when the texture is made smaller.
im = bpy.data.images.load(raw)
n = CELL * GRID
px = np.empty(n * n * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(n, n, 4)
a, c = px[..., 3], px[..., :3]
lin = np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean(-1)
solid = a > 0.9
for gy in range(GRID):                                                       # (each row on its own)
    s = np.s_[gy * CELL:(gy + 1) * CELL, :]
    lin[s] *= 0.5 / lin[s][solid[s]].mean()
lin = np.clip(lin, 0.02, 1.0)
fill, wt = np.where(solid, lin, 0.0), solid.astype(np.float32)
out = np.where(solid, lin, 0.0)
have = solid.copy()
for step in (1, 2, 4, 8, 16, 32):
    f, k = fill.copy(), wt.copy()
    for ax in (0, 1):
        for sh in (-step, step):
            f = f + np.roll(fill, sh, ax)
            k = k + np.roll(wt, sh, ax)
    new = (k > 0) & ~have
    out[new] = (f / np.maximum(k, 1e-6))[new]
    have |= new
    fill, wt = np.where(k > 0, f / np.maximum(k, 1e-6), 0.0), (k > 0).astype(np.float32)
out[~have] = 0.5
srgb = np.where(out < 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055)
px[..., :3] = srgb[..., None]
res = bpy.data.images.new("out", n, n, alpha=True)
res.alpha_mode = "CHANNEL_PACKED"
res.pixels.foreach_set(px.ravel())
res.filepath_raw, res.file_format = raw, "PNG"
res.save()
print("SPRIGS", raw, "cover by row (top first)", [round(float((a[(3 - k) * CELL:(4 - k) * CELL] > 0.4).mean()), 2) for k in range(4)])
