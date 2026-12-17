"""The Apache 47, #69, in Blender: model, livery, waxed clear coat, renders, glb.

  B="/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/apache/apache_blender.py --"
  $B --paint side ; $B --paint deck              # the two livery atlases (after a change to livery.py or hull.py)
  $B                                             # boat_apache.glb for the game, and apache.blend
  $B --render side top hero glint stern cockpit deck dusk [--quick]

Writes Saved/Apache/: T_Apache*.png (the paint and small textures), boat_apache.glb (for the game,
in the boats' frame: x forward, y up from the keel, port at -z), apache.blend, and
renders/<name>.png. hull.py holds the shape and its sources; livery.py the paint.

The paint is a base coat under a clear coat (KHR_materials_clearcoat in the glb):
the coat is near-mirror (roughness 0.02, a fresh wax), so the sun and sky slide over
it as on the real boat. Unreal's glTF import makes it a ClearCoat material, which
Lumen's ray-traced reflections pick up when Lighting is Realistic.
"""
import json
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hull as H  # noqa: E402
import livery  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(PROJECT, "Saved", "Apache")
SHOTS = os.path.join(WORK, "renders")
ATLAS = os.path.join(WORK, "T_ApacheLivery.png")
DECK_ATLAS = os.path.join(WORK, "T_ApacheDeck.png")
VINYL_N = os.path.join(WORK, "T_ApacheVinyl_N.png")
NONSLIP_N = os.path.join(WORK, "T_ApacheNonSlip_N.png")
GAUGE = os.path.join(WORK, "T_ApacheGauge.png")
GLB = os.path.join(WORK, "boat_apache.glb")
DRAUGHT = 0.55                   # at rest, about 6.3 t (sim figures check this)
REST_TRIM = 1.6                  # degrees bow up at rest: both photos show the bow riding higher

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGS

scene = bpy.context.scene
PARTS = []
SCREENS, MOVERS = [], []         # the live instruments, and the wheel and levers that move (see export())


# --- materials ------------------------------------------------------------------

def lin(c):
    return (*livery.srgb(c), 1.0)


def principled(name, colour=None, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.03, alpha=1.0, image=None,
               glow=None, strength=3.0, extras=None, spec=0.5, normal=None, normal_strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if colour is not None:
        bsdf.inputs["Base Color"].default_value = lin(colour)
    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.interpolation = "Cubic"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_rough
    bsdf.inputs["Coat IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        bsdf.inputs["IOR"].default_value = 1.49
        try:
            m.surface_render_method = "BLENDED"
        except AttributeError:
            m.blend_method = "BLEND"
    if glow is not None:
        bsdf.inputs["Emission Color"].default_value = (*glow, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    if normal is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(normal, check_existing=True)
        tex.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    for k, v in (extras or {}).items():
        m[k] = v
    return m


def normal_map(path, kind, size=1024, seed=7):
    """A tiling tangent-space normal map (OpenGL, +Y up) from band-limited noise: vinyl's
    fine creased grain on a 25 cm tile, or a gelcoat non-slip's pebbles on a 30 cm tile."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(size)[:, None] * size
    fx = np.fft.fftfreq(size)[None, :] * size
    f = np.sqrt(fx * fx + fy * fy) + 1e-6
    noise = np.fft.fft2(rng.normal(size=(size, size)))
    if kind == "vinyl":
        band = np.exp(-((f - 120) / 45) ** 2) + 0.35 * np.exp(-((f - 28) / 12) ** 2)
        h = np.real(np.fft.ifft2(noise * band))
        h = np.sign(h) * np.abs(h) ** 0.8
        scale = 3.0
    else:
        band = np.exp(-((f - 95) / 22) ** 2)
        h = np.real(np.fft.ifft2(noise * band))
        h = np.clip(h / h.std(), -0.4, 2.2)
        scale = 2.2
    h = (h - h.mean()) / (h.std() + 1e-9)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * scale / size * 64
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * scale / size * 64
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rgba = np.dstack([(n + 1) / 2, np.ones_like(h)]).astype(np.float32)
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    print("NORMAL MAP", path)


def gauge_face(path, size=512):
    """A printed instrument face: white dial, black ticks, a red arc at the top of the scale, red needle."""
    c = (np.arange(size) + 0.5) / size * 2 - 1
    X, Y = np.meshgrid(c, c)
    r, a = np.hypot(X, Y), np.degrees(np.arctan2(X, Y))       # degrees clockwise from the top
    img = np.full((size, size, 3), (0.86, 0.86, 0.83), np.float32)

    def ink(mask, colour):
        img[mask] = colour
    ink(r > 0.93, (0.01, 0.01, 0.012))
    ink((r > 0.76) & (r < 0.86) & (a > 80) & (a < 135), (0.62, 0.02, 0.02))
    for k in range(31):
        t = -135 + 9 * k
        d = np.abs(X * math.cos(math.radians(t)) - Y * math.sin(math.radians(t)))
        f = X * math.sin(math.radians(t)) + Y * math.cos(math.radians(t))
        major = k % 5 == 0
        ink((d < (0.022 if major else 0.010)) & (f > (0.60 if major else 0.74)) & (r < 0.87), (0.01, 0.01, 0.012))
    t = math.radians(-112)
    d = np.abs(X * math.cos(t) - Y * math.sin(t))
    f = X * math.sin(t) + Y * math.cos(t)
    ink((d < 0.035 * (1 - np.clip(f, 0, 1) * 0.8)) & (f > -0.18) & (f < 0.74), (0.62, 0.02, 0.02))
    ink(r < 0.10, (0.01, 0.01, 0.012))
    a4 = np.ones((size, size, 4), np.float32)
    a4[..., :3] = img
    im = bpy.data.images.new("gauge", size, size, alpha=False)
    im.pixels.foreach_set(a4.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()


def materials(atlas):
    img = bpy.data.images.load(atlas)
    img.colorspace_settings.name = "sRGB"
    deck_img = bpy.data.images.load(DECK_ATLAS)
    Y = livery.YELLOW
    return {
        # Base coat under a waxed clear coat: the coat carries the mirror shine.
        "paint": principled("apache_paint", rough=0.35, coat=1.0, coat_rough=0.025, image=img, spec=0.04),
        "bottom": principled("apache_bottom", livery.BOTTOM, rough=0.42, spec=0.4),
        "deck": principled("apache_deck", rough=0.35, coat=1.0, coat_rough=0.025, spec=0.04, image=deck_img,
                           extras={"deck_uv": 1}),
        "red_vinyl": principled("apache_red_vinyl", (176, 14, 16), rough=0.40, coat=0.35, coat_rough=0.18, normal=VINYL_N,
                                normal_strength=0.6, extras={"box_uv": 0.25}),
        "yellow_vinyl": principled("apache_yellow_vinyl", (240, 182, 18), rough=0.40, coat=0.35, coat_rough=0.18,
                                   normal=VINYL_N, normal_strength=0.6, extras={"box_uv": 0.25}),
        "black_vinyl": principled("apache_black_vinyl", (16, 16, 18), rough=0.45, coat=0.3, coat_rough=0.22, normal=VINYL_N,
                                  normal_strength=0.6, extras={"box_uv": 0.25}),
        "black_gloss": principled("apache_black_gloss", (9, 9, 11), rough=0.14, coat=1.0, coat_rough=0.04),
        "black_matte": principled("apache_black_matte", (18, 18, 19), rough=0.78),
        "nonslip": principled("apache_nonslip", (34, 34, 36), rough=0.80, normal=NONSLIP_N, normal_strength=0.8,
                              extras={"box_uv": 0.30}),
        "gel": principled("apache_gelcoat", Y, rough=0.34, coat=0.8, coat_rough=0.07, spec=0.3),
        "stainless": principled("apache_stainless", (232, 232, 236), rough=0.07, metal=1.0),
        "alloy": principled("apache_alloy", (214, 216, 220), rough=0.28, metal=1.0),
        "rubber": principled("apache_rubber", (22, 20, 20), rough=0.55),
        "smoke": principled("apache_smoke", (6, 7, 8), rough=0.02, alpha=0.72),
        "smoke_dark": principled("apache_smoke_dark", (5, 5, 6), rough=0.02, alpha=0.96),
        "gauge": principled("apache_gauge", rough=0.25, coat=1.0, coat_rough=0.02, image=bpy.data.images.load(GAUGE)),
        # Lamps glow at strength 3: Game/ShipBoat finds them by that.
        "lamp_red": principled("apache_lamp_red", (30, 30, 30), rough=0.3, glow=(1, 0.023, 0.023)),
        "lamp_green": principled("apache_lamp_green", (30, 30, 30), rough=0.3, glow=(0.016, 1, 0.091)),
        "lamp_white": principled("apache_lamp_white", (30, 30, 30), rough=0.3, glow=(1, 1, 0.855),
                                 extras={"arc": "allround"}),
    }


# --- mesh helpers ---------------------------------------------------------------

def obj(name, verts, faces, mat, uvs=None, smooth=True, angle=32, mods=(), inside=None):
    """A mesh with identity transform. Faces turn outward: away from inside(centre) when
    given, else by Blender's own recalculation (closed shapes)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    if inside is None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    else:
        for f in bm.faces:
            c = f.calc_center_median()
            if f.normal.dot(c - Vector(inside(c))) < 0:
                f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    if uvs is None and mat.get("deck_uv"):
        uvs = [livery.deck_uv(v.co.x, v.co.y) for v in me.vertices]
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = uvs[me.loops[li].vertex_index]
    elif mat.get("box_uv"):
        # box projection at the texture's real size
        per = mat["box_uv"]
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            n = poly.normal
            axis = max(range(3), key=lambda i: abs(n[i]))
            a, b = [i for i in range(3) if i != axis]
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                layer.data[li].uv = (co[a] / per, co[b] / per)
    if smooth:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    for kind, values in mods:
        m = o.modifiers.new(kind, kind)
        for k, v in values.items():
            setattr(m, k, v)
    PARTS.append(o)
    return o


def grid(rows, mat, name, uvs=None, closed=False, **kw):
    """Quads between rows of points (each row the same length)."""
    verts, faces = [], []
    n = len(rows[0])
    for r in rows:
        verts.extend(r)
    for i in range(len(rows) - 1):
        for j in range(n - (0 if closed else 1)):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    if closed:
        for row, base in ((rows[0], 0), (rows[-1], (len(rows) - 1) * n)):
            c = len(verts)
            verts.append(tuple(sum((Vector(p) for p in row), Vector()) / n))
            faces.extend((c, base + j, base + (j + 1) % n) for j in range(n))
    return obj(name, verts, faces, mat, uvs=uvs, **kw)


def rounded_box(name, centre, size, mat, bevel=0.03, segments=4, matrix=None, soft=False):
    """A box with rounded edges, its corners baked into the mesh (no object transform)."""
    hx, hy, hz = (s / 2 for s in size)
    vs = [(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    M = Matrix.Translation(centre) @ (matrix or Matrix.Identity(4))
    vs = [tuple(M @ Vector(v)) for v in vs]
    mods = [("BEVEL", {"width": bevel, "segments": segments, "limit_method": "NONE"})]
    if soft:
        mods.append(("SUBSURF", {"levels": 2, "render_levels": 2}))
    return obj(name, vs, fs, mat, smooth=True, angle=60 if not soft else 89, mods=mods)


def tube(name, path, r, mat, sides=12, caps=True, smooth=True):
    """A round tube along a path of points."""
    rows = []
    path = [Vector(p) for p in path]
    up = Vector((0, 0, 1))
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        t = (b - a).normalized()
        ref = up if abs(t.dot(up)) < 0.9 else Vector((0, 1, 0))
        n1 = t.cross(ref).normalized()
        n2 = t.cross(n1).normalized()
        rows.append([tuple(p + r * (math.cos(2 * math.pi * k / sides) * n1 + math.sin(2 * math.pi * k / sides) * n2))
                     for k in range(sides)])
    verts, faces = [], []
    for row in rows:
        verts.extend(row)
    for i in range(len(rows) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    if caps:
        c0 = len(verts)
        verts.append(tuple(path[0]))
        verts.append(tuple(path[-1]))
        last = (len(rows) - 1) * sides
        for k in range(sides):
            faces.append((c0, (k + 1) % sides, k))
            faces.append((c0 + 1, last + k, last + (k + 1) % sides))
    return obj(name, verts, faces, mat, smooth=smooth, angle=70)


def cylinder(name, a, b, r, mat, sides=24):
    return tube(name, [a, b], r, mat, sides=sides)


# --- the hull -------------------------------------------------------------------

def stations(n=220):
    # denser toward the bow, where the shape turns fastest
    return [1 - (1 - k / n) ** 1.35 for k in range(n + 1)]


def section(s):
    """Port half of the section from the keel to the sheer: (y, z)."""
    b, c, zk, zc, zs = H.half_beam(s), H.chine_half(s), H.keel(s), H.chine(s), H.sheer(s)
    g = min(1.0, c / 0.5) * (1 - H.smooth(0.86, 0.97, s))
    w1 = 0.028 * g
    wch = min(0.05, max(b - c, 0.0) * 0.6)
    P0 = Vector((0.0, zk))
    Cp = Vector((max(c - 2 * w1, 0.0), zc))
    A1 = P0.lerp(Cp, 0.36)
    A2 = P0.lerp(Cp, 0.70) + Vector((w1, 0))
    C = Vector((c, zc))
    C2 = Vector((c + wch, zc - wch * 0.10))
    S = Vector((b, zs))
    mid = C2.lerp(S, 0.5)
    bulge = 0.012 * min(1.0, b / 0.6)
    pts = [P0, A1, A1 + Vector((w1, 0)), A2, A2 + Vector((w1, 0)), C, C2]
    for t in (0.25, 0.5, 0.75):
        q = C2.lerp(S, t)
        pts.append(q + Vector((bulge * 4 * t * (1 - t), 0)))
    pts.append(S)
    del mid
    return pts


def across(s, lo=None, hi=None):
    """Columns across the deck moulding from port to starboard, close together where the shoulder turns in."""
    b, w = H.half_beam(s), H.shoulder(s)
    half = [b - w * f for f in (0, 0.2, 0.4, 0.6, 0.75, 0.86, 0.93, 1.0, 1.07, 1.14)]
    inner = b - w * 1.14
    half += [inner * (1 - k / 9) for k in range(1, 10)]
    return half + [-y for y in reversed(half[:-1])]


def mould(name, ss, m, ys=across):
    rows = [[(H.x_of(s), y, H.moulding(s, y)) for y in ys(s)] for s in ss]
    return grid(rows, m["deck"], name, angle=24, inside=lambda c: (c.x, c.y * 0.8, c.z - 1))


def hull(m):
    ss = stations()
    for side in (1, -1):
        for part, lo, hi in (("bottom", 0, 6), ("topside", 5, 11)):     # they meet at the chine
            rows = []
            for s in ss:
                row = [(H.x_of(s), side * y, z) for y, z in section(s)[lo:hi]]
                rows.append(row if side > 0 else list(reversed(row)))
            uv = [livery.uv(v[0], v[2], side > 0) for r in rows for v in r] if part == "topside" else None
            grid(rows, m["paint" if part == "topside" else "bottom"], "%s_%s" % (part, "port" if side > 0 else "stbd"), uvs=uv, angle=28,
                 inside=lambda c: (c.x, 0.0, (H.keel(H.s_of(c.x)) + H.sheer(H.s_of(c.x))) / 2))
    # Transom: the section at s = 0 under the tail's straight edge.
    half = section(0.0)
    ring = [(y, z) for y, z in half] + [(-y, z) for y, z in reversed(half[1:])]
    x = H.X0
    verts = [(x, 0.0, 0.9)] + [(x, y, z) for y, z in ring]
    n = len(ring)
    faces = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    # yellow down to the water as in photo 2: one spot of plain yellow in the atlas
    uv = [(0.012, 0.5 + 1.95 / livery.ZMAX * 0.5)] * len(verts)
    obj("transom", verts, faces, m["paint"], uvs=uv, smooth=False, inside=lambda c: (c.x + 1, 0, c.z))


def decks(m):
    """The yellow deck moulding: sloped tail, shoulders beside hatch and cockpit, cowl and foredeck."""
    mould("tail", [H.TAIL * k / 8 for k in range(9)], m)
    inner = 1.16                                          # shoulder widths in from the sheer
    for side in (1, -1):
        def ys(s, side=side):
            b, w = H.half_beam(s), H.shoulder(s)
            row = [side * (b - w * f) for f in (0, 0.2, 0.4, 0.6, 0.75, 0.86, 0.93, 1.0, 1.07, inner)]
            return row if side > 0 else list(reversed(row))
        n = 48
        mould("shoulder", [H.TAIL + (H.COCKPIT_FRONT - H.TAIL) * k / n for k in range(n + 1)], m, ys)
    mould("bridge", [H.HATCH_FRONT - 0.004, H.HATCH_FRONT + 0.006, H.PAD_AFT + 0.004], m)
    a, b = H.COCKPIT_FRONT, H.COWL_END + 0.02
    ss = [a + (b - a) * k / 24 for k in range(25)] + [b + (1 - b) * (1 - (1 - k / 130) ** 1.25) for k in range(1, 131)]
    mould("foredeck", ss, m)
    # the black line along the sheer
    for side in (1, -1):
        path = [(H.x_of(k / 220 * 0.998), side * (H.half_beam(k / 220 * 0.998) + 0.004), H.sheer(k / 220 * 0.998) - 0.004)
                for k in range(221)]
        tube("sheer_line", path, 0.013, m["rubber"], sides=8)
    tube("tail_line", [(H.X0 - 0.003, y, H.sheer(0)) for y in (H.half_beam(0), 0, -H.half_beam(0))], 0.011, m["rubber"], sides=8)
    # long dark slots in the bridge ahead of the hatch
    s = (H.HATCH_FRONT + H.PAD_AFT) / 2 + 0.001
    for side in (1, -1):
        rounded_box("slot", (H.x_of(s), side * 0.46, H.moulding(s, 0.46) + 0.001), (0.035, 0.56, 0.008), m["black_matte"], bevel=0.003,
                    segments=1)
    # small black grilles along the shoulders and by the cowl
    for s in (0.050, 0.112, 0.180, 0.470):
        for side in (1, -1):
            b = H.half_beam(s)
            y = side * (b - (0.085 if s < 0.4 else 0.10))
            e = 0.02
            dy = (H.moulding(s, y + e) - H.moulding(s, y - e)) / (2 * e)
            dx = (H.moulding(s + e / H.L, y) - H.moulding(s - e / H.L, y)) / (2 * e)
            R = Vector((-dx, -dy, 1)).to_track_quat("Z", "X").to_matrix().to_4x4()
            rounded_box("grille", (H.x_of(s), y, H.moulding(s, y) + 0.002), (0.15, 0.075, 0.014), m["black_matte"], bevel=0.005, segments=2,
                        matrix=R)


def stadium(w, h, n=14):
    r = h / 2
    pts = [(w / 2 - r + r * math.cos(a), r * math.sin(a)) for a in [-math.pi / 2 + math.pi * k / n for k in range(n + 1)]]
    return pts + [(-u, -v) for u, v in pts]


def hatch(m):
    """Two raised lids either side of a sunken spine, inside the shoulders, with APACHE47 on the sides
    and two oval vents in each lid's aft face (photo 2)."""
    sa, sb = H.TAIL, H.HATCH_FRONT

    def foot(s):
        return H.half_beam(s) - 0.305

    def top(s):
        return H.half_beam(s) - 0.365
    ss = [sa + (sb - sa) * k / 24 for k in range(25)]
    for side in (1, -1):
        rows = []
        for s in ss:
            r = [(H.x_of(s), side * foot(s), H.moulding(s, foot(s)) - 0.01), (H.x_of(s), side * (top(s) + 0.006), H.lid_edge(s) - 0.028)]
            rows.append(r if side > 0 else list(reversed(r)))
        uv = [livery.uv(v[0], v[2], side > 0) for r in rows for v in r]
        grid(rows, m["paint"], "hatch_side", uvs=uv, angle=40, inside=lambda c: (c.x, 0, c.z))

    def lid(s, rim=0.0):
        """Half the lid's profile, outside to spine: (y, z)."""
        t, z = top(s), H.lid_edge(s) - rim
        pts = [(t + 0.006, z - 0.028), (t - 0.001, z - 0.010), (t - 0.014, z - 0.002), (t - 0.032, z)]
        a, b = t - 0.032, 0.125
        pts += [(a + (b - a) * k / 8, z + 0.028 * math.sin(math.pi / 2 * k / 8)) for k in range(1, 9)]
        pts += [(0.108, z + 0.024), (0.098, z + 0.012), (0.092, z - 0.055), (0.0, z - 0.058)]
        return pts

    def whole(s, rim=0.0):
        h = lid(s, rim)
        return [(H.x_of(s), y, z) for y, z in h] + [(H.x_of(s), -y, z) for y, z in reversed(h[:-1])]
    # rounded at both ends
    ends = [(0.0, 0.026), (0.0006, 0.012), (0.0016, 0.003), (0.003, 0.0)]
    rows = [whole(sa + d, r) for d, r in ends] + [whole(s) for s in ss[1:-1]] + [whole(sb - d, r) for d, r in reversed(ends)]
    grid(rows, m["deck"], "lids", angle=38, inside=lambda c: (c.x, c.y, c.z - 1))
    # aft and front faces
    for s, out in ((sa, -1), (sb, 1)):
        up = whole(s, 0.026)
        down = [(x - 0.0 * out, max(-foot(s), min(foot(s), y * foot(s) / top(s))), H.moulding(s, y) - 0.012) for x, y, _ in up]
        grid([up, down], m["deck"], "hatch_face", smooth=False, inside=lambda c, out=out: (c.x - out, c.y, c.z))
    # vents: black ovals with a rolled lip, louvres inside
    x, zt = H.x_of(sa), H.lid_edge(sa)
    for side in (1, -1):
        for yc in (0.255, 0.565):
            y0, z0 = side * yc, zt - 0.118
            ring = stadium(0.25, 0.098)
            obj("vent", [(x - 0.003, y0, z0)] + [(x - 0.003, y0 + u, z0 + v) for u, v in ring],
                [(0, 1 + i, 1 + (i + 1) % len(ring)) for i in range(len(ring))], m["black_matte"], smooth=False,
                inside=lambda c: (c.x + 1, c.y, c.z))
            tube("vent_lip", [(x - 0.004, y0 + u, z0 + v) for u, v in ring + ring[:1]], 0.007, m["gel"], sides=8, caps=False)
            for dz in (-0.018, 0.012):
                tube("vent_bar", [(x - 0.006, y0 - 0.10, z0 + dz), (x - 0.006, y0 + 0.10, z0 + dz)], 0.004, m["black_gloss"], sides=6)
    # chrome bolts down the tail's middle
    for s in (0.007, 0.014, 0.021, 0.027):
        z = H.moulding(s, 0)
        cylinder("bolt", (H.x_of(s), 0, z - 0.004), (H.x_of(s), 0, z + 0.007), 0.012, m["stainless"], sides=12)


def dash_point(y, t):
    """The dash: leans forward and up from the crew's knees to the cowl's edge under the screen."""
    bow = 0.10 * (1 - (y / 0.95) ** 2)
    x = H.x_of(0.330) + bow * 0.6 + (H.x_of(H.COCKPIT_FRONT) - H.x_of(0.330) - bow * 0.6) * t
    z0 = 1.34
    z1 = H.moulding(H.COCKPIT_FRONT, y) - 0.004
    return Vector((x, y, z0 + (z1 - z0) * (t ** 0.86)))


def dash_normal(y, t):
    e = 0.01
    a = dash_point(y, min(t + e, 1)) - dash_point(y, max(t - e, 0))
    b = dash_point(y + e, t) - dash_point(y - e, t)
    n = a.cross(b).normalized()
    return n if n.x < 0 else -n


def band_t(y):
    return 0.40 + 0.13 * (1 - (y / 0.9) ** 2)


def dash_panel(name, m, y0, y1, centre, half, mat, lift, n=24):
    """A thin panel lying on the dash between y0 and y1, half as tall as `half` each side of centre(y)."""
    ys = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    rows = []
    for off, out in ((-half, 0.0), (-half, lift), (half, lift), (half, 0.0)):
        rows.append([tuple(dash_point(y, centre(y) + off) + dash_normal(y, centre(y)) * out) for y in ys])
    return grid(rows, mat, name, smooth=False, inside=lambda c: (c.x + 1, c.y, c.z - 0.6))


def sim(v):
    """Blender's frame to the sim's: x to starboard, y up, z aft."""
    return [round(-v.y, 5), round(v.z, 5), round(-v.x, 5)]


def frame(at, right, up, out):
    """Sixteen numbers, column by column, as Content/Data/cockpits.json has them."""
    return sim(right) + [0] + sim(up) + [0] + sim(out) + [0] + sim(at) + [1]


def mover(first, at, right, up, out, axis, signal, gain):
    """Everything modelled since `first` turns about `axis` of this frame in the game."""
    MOVERS.append(dict(parts=PARTS[first:], at=at, right=right, up=up, out=out, axis=axis, signal=signal, gain=gain))


def gauge(m, p, n, r, white=False, face=None):
    """A round instrument: chrome bezel, printed face, domed glass edge. `face` is what the game draws
    on it live (ss::DrawFace); the printed one shows from outside the boat."""
    cylinder("bezel", p - n * 0.005, p + n * 0.014, r, m["stainless"] if not white else m["black_gloss"], sides=28)
    up = (Vector((0, 0, 1)) - n * n.z).normalized()
    rt = up.cross(n).normalized()
    c = p + n * 0.0155
    if face:
        big = r > 0.055
        SCREENS.append({"face": ["gauge", face], "w": round(r * 1.80, 4), "h": round(r * 1.80, 4), "px": 384 if white else 256,
                        "hz": 20 if big else 6, "lit": True, "glow": 1, "round": True, "m": frame(c + n * 0.0015, rt, up, n)})
    k = 28
    pts = [c] + [c + (rt * math.cos(2 * math.pi * i / k) + up * math.sin(2 * math.pi * i / k)) * r * 0.86 for i in range(k)]
    uv = [(0.5, 0.5)] + [(0.5 + 0.5 * math.cos(2 * math.pi * i / k), 0.5 + 0.5 * math.sin(2 * math.pi * i / k)) for i in range(k)]
    obj("gauge_face", [tuple(q) for q in pts], [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)], m["gauge"], uvs=uv, smooth=False,
        inside=lambda q: tuple(Vector(q) - n))


def cockpit(m):
    """The red pad across the boat with three hip rolls on it, the well the crew stand in, and the
    yellow dash with its curved gauge panel. (The red figures in the photos are the crew.)"""
    c = H.half_beam(0.3) - H.SHOULDER * 1.16
    xa, xp, xf = H.x_of(H.PAD_AFT), H.x_of(H.PAD_FRONT), H.x_of(0.334)
    # the well
    obj("sole", [(xp - 0.4, -c, H.FLOOR), (xf + 0.3, -c, H.FLOOR), (xf + 0.3, c, H.FLOOR), (xp - 0.4, c, H.FLOOR)], [(0, 1, 2, 3)],
        m["nonslip"], smooth=False, inside=lambda p: (p.x, p.y, p.z - 1))
    ss = [H.PAD_AFT + (H.COCKPIT_FRONT - H.PAD_AFT) * k / 24 for k in range(25)]
    for side in (1, -1):
        rows = []
        for s in ss:
            y = H.half_beam(s) - H.shoulder(s) * 1.15
            r = [(H.x_of(s), side * y, H.FLOOR), (H.x_of(s), side * y, H.moulding(s, y))]
            rows.append(r if side > 0 else list(reversed(r)))
        grid(rows, m["gel"], "well_side", smooth=False, inside=lambda p: (p.x, p.y * 3, p.z))
    ys = [c * (1 - 2 * k / 16) for k in range(17)]
    grid([[(xp - 0.03, y, H.FLOOR) for y in ys], [(xp - 0.03, y, 1.80) for y in ys]], m["gel"], "bulkhead", smooth=False,
         inside=lambda p: (p.x - 1, p.y, p.z))

    # the pad: level with the shoulders, rising forward with them
    s = (H.PAD_AFT + H.PAD_FRONT) / 2
    rise = math.atan2(H.moulding(H.PAD_FRONT, 0.8) - H.moulding(H.PAD_AFT, 0.8), xp - xa)
    R = Matrix.Rotation(-rise, 4, "Y")
    zp = H.moulding(s, 0.8)
    rounded_box("pad", ((xa + xp) / 2, 0, zp + 0.01), (xp - xa, 2 * c + 0.03, 0.15), m["red_vinyl"], bevel=0.035, segments=4, matrix=R)
    # padded red face down the front of it, in three, where the crew lean
    for y in (0.62, 0.0, -0.62):
        rounded_box("lean", (xp + 0.02, y, 1.50), (0.10, 0.56, 0.50), m["red_vinyl"], bevel=0.035, segments=4)
        for dz in (-0.12, 0.0, 0.12):
            tube("tuck", [(xp + 0.071, y - 0.25, 1.50 + dz), (xp + 0.071, y + 0.25, 1.50 + dz)], 0.004, m["black_vinyl"], sides=6)
    # hip rolls: yellow, red, yellow
    r = 0.115
    for y in (0.60, 0.0, -0.60):
        x = xa + (xp - xa) * 0.62
        z = zp + 0.085 + (x - (xa + xp) / 2) * math.tan(rise) + r - 0.012
        for y0, y1, mat in ((-0.205, -0.085, "yellow_vinyl"), (-0.085, 0.085, "red_vinyl"), (0.085, 0.205, "yellow_vinyl")):
            prof = [(0.0, 0.90), (0.006, 0.965), (0.018, 1.0), (0.5, 1.012), (1 - 0.018, 1.0), (1 - 0.006, 0.965), (1.0, 0.90)]
            rows = [[(x + r * f * math.cos(a), y + y0 + (y1 - y0) * t, z + r * f * math.sin(a)) for a in
                     [2 * math.pi * k / 36 for k in range(36)]] for t, f in prof]
            grid(rows, m[mat], "hip_roll", closed=True, angle=50)
        for e in (-1, 1):
            cylinder("roll_button", (x, y + e * 0.203, z), (x, y + e * 0.211, z), 0.028, m["red_vinyl"], sides=20)

    # the dash
    rows = [[tuple(dash_point(0.97 * c * (1 - 2 * j / 32), k / 16)) for j in range(33)] for k in range(17)]
    grid(rows, m["gel"], "dash", angle=40, inside=lambda p: (p.x + 1, p.y, p.z - 1))
    row = rows[0]
    grid([row, [(x - 0.02, y, 1.28) for x, y, _ in row], [(x + 0.16, y, 1.26) for x, y, _ in row], [(x + 0.16, y, H.FLOOR) for x, y, _ in row]],
         m["gel"], "dash_under", angle=40, inside=lambda p: (p.x + 1, p.y, p.z + 0.3))
    dash_panel("gauge_band", m, -0.80, 0.80, band_t, 0.115, m["black_gloss"], 0.008)
    live = ("fuel", "volts", "temp", "oil", "tach2", "tach1", "tach0", "oil", "temp", "volts", "fuel")     # starboard to port
    for k in range(11):
        y = -0.70 + 0.14 * k
        t = band_t(y)
        big = k in (4, 5, 6)
        gauge(m, dash_point(y, t) + dash_normal(y, t) * 0.008, dash_normal(y, t), 0.060 if big else 0.048, face=live[k])
    for y, live in ((0.18, "heading"), (-0.36, "mph")):     # two big dials high on the dash
        t = 0.83
        gauge(m, dash_point(y, t), dash_normal(y, t), 0.085, white=True, face=live)
    dash_panel("switch_panel", m, 0.42, 0.84, lambda y: 0.80, 0.10, m["black_gloss"], 0.008, n=8)
    for k in range(6):
        y = 0.47 + 0.064 * k
        p, n = dash_point(y, 0.80), dash_normal(y, 0.80)
        cylinder("switch_base", p + n * 0.006, p + n * 0.016, 0.013, m["stainless"], sides=12)
        tube("switch", [p + n * 0.014, p + n * 0.045 + Vector((0, 0, 0.012))], 0.005, m["stainless"], sides=8)
        cylinder("switch_lamp", p + n * 0.007 + Vector((0.035, 0, 0.032)), p + n * 0.013 + Vector((0.035, 0, 0.032)), 0.008,
                 m["red_vinyl"], sides=10)

    # wheel to starboard, throttles and shifters in the middle
    y = -0.56
    base = dash_point(y, 0.16)
    axis = (dash_normal(y, 0.16) + Vector((-0.25, 0, 0.05))).normalized()
    hub = base + axis * 0.24
    cylinder("column", base - axis * 0.03, hub, 0.028, m["black_gloss"])
    n1 = axis.cross(Vector((0, 1, 0))).normalized()
    n2 = axis.cross(n1).normalized()
    R0 = 0.175
    first = len(PARTS)
    tube("wheel", [tuple(hub + axis * 0.02 + R0 * (math.cos(2 * math.pi * k / 48) * n1 + math.sin(2 * math.pi * k / 48) * n2))
                   for k in range(49)], 0.016, m["black_vinyl"], sides=12, caps=False)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 3
        tube("spoke", [tuple(hub), tuple(hub + axis * 0.02 + (R0 - 0.008) * (math.cos(a) * n1 + math.sin(a) * n2))], 0.010, m["stainless"],
             sides=8)
    cylinder("wheel_boss", hub - axis * 0.01, hub + axis * 0.025, 0.04, m["black_gloss"], sides=24)
    up = (Vector((0, 0, 1)) - axis * axis.z).normalized()
    mover(first, hub, up.cross(axis).normalized(), up, axis, "z", "steer", -7.853982)
    for k in range(3):
        for row_t, knob in ((0.10, "red_vinyl"), (0.02, "black_gloss")):
            y = 0.085 - 0.085 * k + (0.28 if knob == "black_gloss" else 0.0)
            p, n = dash_point(y, 0.14), dash_normal(y, 0.14)
            if k == 0:
                mid = y - 0.085
                dash_panel("quadrant", m, mid - 0.13, mid + 0.13, lambda y: 0.14, 0.10, m["black_gloss"], 0.010, n=6)
            tip = p + n * 0.20 + Vector((0.03, 0, 0.07))
            first = len(PARTS)
            tube("lever", [tuple(p), tuple(p + n * 0.10 + Vector((0, 0, 0.01))), tuple(tip)], 0.009, m["stainless"], sides=10)
            rounded_box("knob", tuple(tip), (0.045, 0.034, 0.055), m[knob], bevel=0.016, segments=4)
            if knob == "red_vinyl":                       # the throttles; the shifters stay put
                mover(first, p, Vector((0, -1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)), "x", "throttle", -0.6)


def windscreen(m):
    """The low black-framed screen round the front of the cockpit: a raked front and side wings that
    taper down aft to the pad (both photos)."""
    foot = [(0.284, 0.965), (0.364, 0.925), (0.379, 0.56)]
    foot += [(s, -y) for s, y in reversed(foot)]
    bottom = [Vector((H.x_of(s), y, H.moulding(s, y) - 0.006)) for s, y in foot]
    half = [Vector((H.x_of(0.284) - 0.01, 0.955, bottom[0].z + 0.045)), Vector((H.x_of(0.350), 0.855, 2.325)),
            Vector((H.x_of(0.354), 0.50, 2.365))]
    top = half + [Vector((p.x, -p.y, p.z)) for p in reversed(half)]
    for i in range(5):
        wing = i in (0, 4)
        a0, a1, b0, b1 = bottom[i], bottom[i + 1], top[i], top[i + 1]
        n = 12
        rows = []
        for k in range(n + 1):                             # a touch of outward curve in every pane
            t = k / n
            p, q = a0.lerp(a1, t), b0.lerp(b1, t)
            row = []
            for j in range(7):
                v = p.lerp(q, j / 6)
                out = Vector((1.0 if i == 2 else 0.5, 0 if i == 2 else math.copysign(0.8, v.y), 0.2)).normalized()
                row.append(tuple(v + out * 0.014 * math.sin(math.pi * j / 6)))
            rows.append(row)
        grid(rows, m["smoke_dark" if wing else "smoke"], "screen", inside=lambda p: (p.x - 0.6, p.y * 0.6, p.z - 0.4),
             mods=(("SOLIDIFY", {"thickness": 0.006}),))
    tube("screen_top", [tuple(p) for p in top], 0.017, m["black_gloss"], sides=12)
    tube("screen_foot", [tuple(p) for p in bottom], 0.017, m["black_gloss"], sides=12)
    for i in (1, 2, 3, 4):
        tube("screen_post", [tuple(bottom[i]), tuple(top[i])], 0.014, m["black_gloss"], sides=10)


def foredeck_fittings(m):
    # the line run down the middle of the foredeck through small chrome eyes (both photos)
    for dy in (-0.022, 0.022):
        ss = [0.455 + (0.955 - 0.455) * k / 70 for k in range(71)]
        tube("deck_line", [(H.x_of(s), dy, H.moulding(s, dy) + 0.006) for s in ss], 0.0055, m["rubber"], sides=6)
    for s in (0.512, 0.593, 0.677, 0.770, 0.905):
        x, z = H.x_of(s), H.moulding(s, 0)
        rounded_box("eye_base", (x, 0, z + 0.006), (0.10, 0.075, 0.012), m["stainless"], bevel=0.004, segments=2)
        tube("eye", [(x, 0.034 * math.cos(a), z + 0.008 + 0.034 * math.sin(a)) for a in [math.pi * k / 10 for k in range(11)]], 0.007,
             m["stainless"], sides=8)
    for side in (1, -1):                                  # lifting eyes by the cowl
        s, y = 0.478, side * 0.34
        rounded_box("pad_eye", (H.x_of(s), y, H.moulding(s, y) + 0.008), (0.09, 0.035, 0.018), m["black_gloss"], bevel=0.007, segments=2)
    # bow cleat
    s = 0.958
    x, z = H.x_of(s), H.moulding(s, 0)
    rounded_box("cleat_base", (x, 0, z + 0.02), (0.10, 0.04, 0.04), m["stainless"], bevel=0.012, segments=2)
    tube("cleat", [(x - 0.10, 0, z + 0.05), (x, 0, z + 0.06), (x + 0.10, 0, z + 0.05)], 0.012, m["stainless"], sides=10)
    # bow light: red to port (+y), green to starboard
    s = 0.980
    x, z = H.x_of(s), H.moulding(s, 0)
    rounded_box("bowlight_base", (x, 0, z + 0.012), (0.09, 0.07, 0.03), m["stainless"], bevel=0.008, segments=2)
    rounded_box("bowlight_red", (x, 0.018, z + 0.042), (0.06, 0.034, 0.03), m["lamp_red"], bevel=0.006, segments=2)
    rounded_box("bowlight_green", (x, -0.018, z + 0.042), (0.06, 0.034, 0.03), m["lamp_green"], bevel=0.006, segments=2)
    # all-round white on a staff at the stern, in the spine between the lids
    s = 0.040
    x, z = H.x_of(s), H.lid_edge(s) - 0.058
    cylinder("staff_base", (x, 0, z - 0.01), (x, 0, z + 0.02), 0.03, m["stainless"])
    cylinder("staff", (x, 0, z), (x, 0, z + 0.66), 0.010, m["stainless"])
    cylinder("staff_lamp", (x, 0, z + 0.66), (x, 0, z + 0.72), 0.022, m["lamp_white"])
    cylinder("staff_cap", (x, 0, z + 0.72), (x, 0, z + 0.74), 0.026, m["black_gloss"])


DRIVE_Y = (0.47, 0.0, -0.47)                       # photo 2: close together about the middle


def drives(m):
    """Three stern drives with polished five-blade cleavers, trim tabs, three chrome exhausts."""
    x0 = H.X0
    t24 = math.tan(math.radians(24))
    for y in DRIVE_Y:
        zb = abs(y) * t24
        # gimbal housing on the transom
        rounded_box("gimbal", (x0 - 0.10, y, zb + 0.40), (0.22, 0.26, 0.42), m["black_gloss"], bevel=0.05, segments=4)
        # upper unit: elliptical sections lofted aft and down
        rows = []
        for k in range(9):
            t = k / 8
            x = x0 - 0.18 - 0.42 * t
            zc = zb + 0.48 - 0.10 * t
            ry, rz = 0.12 - 0.04 * t, 0.15 - 0.03 * t
            rows.append([(x, y + ry * math.cos(a), zc + rz * math.sin(a)) for a in [2 * math.pi * i / 20 for i in range(20)]])
        grid(rows, m["black_gloss"], "upper_unit", closed=True)
        # leg: foil sections down to the torpedo, raked aft
        zt = zb - 0.30 if y == 0 else zb - 0.30
        rows = []
        for k in range(11):
            t = k / 10
            z = zb + 0.40 - (zb + 0.40 - zt) * t
            xc = x0 - 0.50 - 0.10 * t
            chord, th = 0.40 - 0.12 * t, 0.075 - 0.02 * t
            sec = []
            for i in range(24):
                a = 2 * math.pi * i / 24
                u = (math.cos(a) + 1) / 2         # 0 leading edge .. 1 trailing
                half = th * (1.4845 * math.sqrt(max(u, 0)) - 0.63 * u - 1.758 * u * u + 1.4215 * u ** 3 - 0.5075 * u ** 4) * 1.2
                sec.append((xc + chord / 2 - chord * u, y + half * (1 if math.sin(a) >= 0 else -1), z))
            rows.append(sec)
        grid(rows, m["black_gloss"], "leg", closed=True)
        # torpedo and skeg
        rows = []
        xt = x0 - 0.56
        for k in range(13):
            t = k / 12
            r = 0.085 * math.sin(math.pi * min(0.08 + t * 0.92, 0.999)) ** 0.6
            x = xt + 0.32 - 0.62 * t
            rows.append([(x, y + r * math.cos(a), zt + r * math.sin(a)) for a in [2 * math.pi * i / 20 for i in range(20)]])
        grid(rows, m["black_gloss"], "torpedo", closed=True)
        obj("skeg", [(xt + 0.12, y, zt - 0.06), (xt - 0.16, y, zt - 0.06), (xt - 0.10, y, zt - 0.26), (xt + 0.02, y, zt - 0.24)],
            [(0, 1, 2, 3)], m["black_gloss"], smooth=False, mods=(("SOLIDIFY", {"thickness": 0.02, "offset": 0}),),
            inside=lambda p: (p.x, p.y - 1, p.z))
        # prop: hub and five cleaver blades
        xp = xt - 0.32
        cylinder("hub", (xp + 0.04, y, zt), (xp - 0.16, y, zt), 0.055, m["stainless"])
        for k in range(5):
            a0 = 2 * math.pi * k / 5
            rows = []
            for j in range(7):
                rr = 0.055 + (0.22 - 0.055) * j / 6
                sweep = 0.35 * j / 6
                pitch = math.radians(28 + 18 * j / 6)
                row = []
                for i in range(5):
                    cpos = (i / 4 - 0.5) * (0.11 + 0.05 * math.sin(math.pi * j / 6))
                    ang = a0 + sweep + cpos * math.cos(pitch) / rr
                    row.append((xp - 0.06 - cpos * math.sin(pitch), y + rr * math.cos(ang), zt + rr * math.sin(ang)))
                rows.append(row)
            grid(rows, m["stainless"], "blade", mods=(("SOLIDIFY", {"thickness": 0.006, "offset": 0}),),
                 inside=lambda p, y=y, zt=zt: (p.x + 1, y, zt))
    # trim tabs at the transom's outer corners
    for side in (1, -1):
        y = side * 0.88
        z = abs(y) * t24 + 0.02
        obj("trim_tab", [(x0, y - 0.18, z), (x0, y + 0.18, z), (x0 - 0.30, y + 0.18, z - 0.02), (x0 - 0.30, y - 0.18, z - 0.02)],
            [(0, 1, 2, 3)], m["stainless"], smooth=False, mods=(("SOLIDIFY", {"thickness": 0.012}),),
            inside=lambda p: (p.x, p.y, p.z + 1))
    # the drives' big black upper housings, standing up behind the transom under its edge (photo 2),
    # with their round top caps, hoses, steering rams and the tie bar between them
    for y in DRIVE_Y:
        rows = []
        for z, xf, xa, w in ((0.46, -0.10, -0.52, 0.105), (0.52, -0.07, -0.58, 0.135), (0.70, -0.06, -0.62, 0.150), (0.84, -0.07, -0.60, 0.145),
                             (0.93, -0.10, -0.54, 0.125), (0.965, -0.14, -0.48, 0.095)):
            xc, hx = (xf + xa) / 2, (xf - xa) / 2
            ring = []
            for k in range(36):                            # a rounded rectangle, tapering aft
                a = 2 * math.pi * k / 36
                cx, sy = math.cos(a), math.sin(a)
                q = (abs(cx) ** 3.2 + abs(sy) ** 3.2) ** (-1 / 3.2)
                taper = 1 - 0.22 * max(0.0, -cx * q)
                ring.append((x0 + xc + hx * cx * q, y + w * sy * q * taper, z))
            rows.append(ring)
        grid(rows, m["black_gloss"], "drive_housing", closed=True, angle=50)
        cylinder("top_cap", (x0 - 0.27, y, 0.96), (x0 - 0.27, y, 1.005), 0.085, m["black_gloss"], sides=32)
        for k in range(6):
            a = 2 * math.pi * k / 6
            cylinder("cap_bolt", (x0 - 0.27 + 0.066 * math.cos(a), y + 0.066 * math.sin(a), 1.004),
                     (x0 - 0.27 + 0.066 * math.cos(a), y + 0.066 * math.sin(a), 1.012), 0.008, m["stainless"], sides=8)
        for dz in (0.62, 0.74):                            # cooling ribs round the aft end
            tube("rib", [(x0 - 0.34 - 0.285 * math.cos(a), y + 0.152 * math.sin(a), dz) for a in [math.pi * (k / 16 - 0.5) for k in range(17)]],
                 0.006, m["black_matte"], sides=6)
        for e in (-1, 1):                                  # hoses down from the transom
            tube("hose", [(x0 + 0.01, y + e * 0.17, 0.98), (x0 - 0.05, y + e * 0.18, 0.99), (x0 - 0.11, y + e * 0.18, 0.93),
                          (x0 - 0.16, y + e * 0.165, 0.84), (x0 - 0.20, y + e * 0.14, 0.76)], 0.016, m["rubber"], sides=12)
            cylinder("hose_end", (x0 + 0.002, y + e * 0.17, 0.98), (x0 - 0.014, y + e * 0.17, 0.98), 0.026, m["stainless"], sides=16)
    for a, b in zip(DRIVE_Y, DRIVE_Y[1:]):
        tube("tie_bar", [(x0 - 0.50, a, 0.66), (x0 - 0.50, b, 0.66)], 0.016, m["stainless"], sides=14)
    for e in (-1, 1):
        y = e * 0.47
        tube("ram", [(x0 + 0.005, y + e * 0.36, 0.80), (x0 - 0.20, y + e * 0.25, 0.74)], 0.026, m["black_gloss"], sides=14)
        tube("ram_rod", [(x0 - 0.20, y + e * 0.25, 0.74), (x0 - 0.36, y + e * 0.14, 0.70)], 0.013, m["stainless"], sides=12)
    # exhausts: the outer two lie out over the sloped tail through black flanges, the middle one leaves
    # the transom under its edge (photo 2)
    def pipe(a, b, n, r=0.070):
        a, b, n = Vector(a), Vector(b), Vector(n).normalized()
        d = (b - a).normalized()
        tube("exhaust", [a, b], r, m["stainless"], sides=28)
        tube("exhaust_lip", [b - d * 0.012, b], r + 0.004, m["stainless"], sides=28)
        cylinder("exhaust_bore", b - d * 0.002, b + d * 0.0012, r - 0.008, m["black_matte"], sides=28)
        return d, n
    s = 0.019
    for y in (0.53, -0.53):
        slope = (H.moulding(s + 0.002, y) - H.moulding(s - 0.002, y)) / (0.004 * H.L)
        n = Vector((-slope, 0, 1)).normalized()
        p = Vector((H.x_of(s), y, H.moulding(s, y)))
        along = Vector((-1, 0, -slope)).normalized()
        rows = []
        for h, f in ((-0.01, 1.0), (0.010, 1.0), (0.016, 0.93)):
            rows.append([tuple(p + n * h + along * (0.170 * f * math.cos(a)) + Vector((0, 0.108 * f * math.sin(a), 0)))
                         for a in [2 * math.pi * k / 40 for k in range(40)]])
        grid(rows, m["rubber"], "exhaust_flange", closed=True, angle=40)
        pipe((H.x_of(s) + 0.20, y, p.z + 0.015), (x0 - 0.13, y, H.sheer(0) + 0.070), n)
    cylinder("exhaust_ring", (x0 + 0.01, 0, 1.15), (x0 - 0.018, 0, 1.15), 0.115, m["rubber"], sides=32)
    pipe((x0 + 0.05, 0, 1.15), (x0 - 0.25, 0, 1.135), (-1, 0, 0))


def model(m):
    hull(m)
    hatch(m)
    decks(m)
    cockpit(m)
    windscreen(m)
    foredeck_fittings(m)
    drives(m)


# --- export ---------------------------------------------------------------------

def write(path, objects):
    for o in scene.objects:
        o.select_set(o in objects)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_extras=True, export_image_format="AUTO")
    print("GLB", path, os.path.getsize(path) // 1024, "KB")


def export():
    """The boat, then each moving part in its own frame (cockpit_apache_p0.glb the wheel, p1-p3 the
    throttles), and cockpit.json: where they and the live instruments sit (Tools/apache/build.py)."""
    moving = [o for v in MOVERS for o in v["parts"]]
    write(GLB, [o for o in PARTS if o not in moving])
    parts = []
    for i, v in enumerate(MOVERS):
        name = "cockpit_apache_p%d" % i
        # the frame's own axes: out of it aft (-X), right to starboard (-Y), up Z
        R = Matrix((-v["out"], -v["right"], v["up"])).to_4x4() @ Matrix.Translation(-v["at"])
        for o in v["parts"]:
            o.data.transform(R)
            o.data.update()
        write(os.path.join(WORK, name + ".glb"), v["parts"])
        for o in v["parts"]:
            o.data.transform(R.inverted())
            o.data.update()
        parts.append({"mesh": name, "parent": -1, "m": frame(v["at"], v["right"], v["up"], v["out"]), "axis": v["axis"],
                      "signal": v["signal"], "gain": v["gain"]})
    with open(os.path.join(WORK, "cockpit.json"), "w") as f:
        json.dump({"screens": SCREENS, "parts": parts}, f, indent=1)


# --- pictures -------------------------------------------------------------------

def sky(elevation, rotation, strength=0.16, sun_energy=5.0):
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    sk = nt.nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        try:
            sk.sky_type = kind
            break
        except TypeError:
            continue
    for k, v in (("sun_elevation", math.radians(elevation)), ("sun_rotation", math.radians(rotation)),
                 ("air_density", 1.0), ("dust_density", 1.6), ("ozone_density", 1.0), ("sun_disc", False),
                 ("sun_intensity", 1.0), ("altitude", 2.0)):
        if hasattr(sk, k):
            setattr(sk, k, v)
    nt.links.new(sk.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    print("SKY", sk.sky_type)
    # The sun itself is a lamp (its mirror image in the coat is the glint); the
    # direction toward it, from its rotation about Z (0 = from +Y) and elevation.
    e, r = math.radians(elevation), math.radians(rotation)
    toward = Vector((math.sin(r) * math.cos(e), math.cos(r) * math.cos(e), math.sin(e))).normalized()
    for o in [o for o in scene.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    d = bpy.data.lights.new("sun", "SUN")
    d.energy = sun_energy
    d.angle = math.radians(0.53)
    warm = max(0.0, min(1.0, (20 - elevation) / 20))
    d.color = (1.0, 0.95 - 0.22 * warm, 0.88 - 0.42 * warm)
    o = bpy.data.objects.new("sun", d)
    scene.collection.objects.link(o)
    o.rotation_euler = (-toward).to_track_quat("-Z", "Y").to_euler()
    return toward


def sea():
    me = bpy.data.meshes.new("sea")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("sea", me)
    scene.collection.objects.link(o)
    oc = o.modifiers.new("ocean", "OCEAN")
    oc.geometry_mode = "GENERATE"
    oc.resolution = 10 if QUICK else 16
    oc.spatial_size = 60
    oc.repeat_x = oc.repeat_y = 8
    oc.wave_scale = 0.55
    oc.choppiness = 1.1
    oc.wind_velocity = 7.0
    oc.wave_alignment = 0.4
    oc.random_seed = 4
    o.location = (-240, -240, 0)
    mat = bpy.data.materials.new("sea")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.003, 0.018, 0.026, 1)
    b.inputs["Roughness"].default_value = 0.07
    b.inputs["IOR"].default_value = 1.333
    me.materials.append(mat)
    me.shade_smooth()
    return o


def pose(height, pitch_deg):
    rig = bpy.data.objects.get("boat_rig") or bpy.data.objects.new("boat_rig", None)
    if rig.name not in scene.collection.objects:
        scene.collection.objects.link(rig)
    for o in PARTS:
        o.parent = rig
    rig.location = (0, 0, height)
    rig.rotation_euler = (0, -math.radians(pitch_deg), 0)
    bpy.context.view_layer.update()


def camera(eye, at, lens, size):
    d = bpy.data.cameras.new("cam")
    d.lens = lens
    d.sensor_width = 36
    d.clip_end = 3000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 50 if QUICK else 100


def render(name, samples):
    livery._gpu(scene)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24 if QUICK else samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    # AgX washes saturated paint toward cream; this keeps the yellow the yellow it is
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True, scene=scene.name)
    print("RENDERED", scene.render.filepath)


def shoot(names):
    os.makedirs(SHOTS, exist_ok=True)
    sea()
    for name in names:
        for o in [o for o in scene.objects if o.type == "CAMERA"]:
            bpy.data.objects.remove(o)
        if name == "side":
            # as the photo: port side, bow right, a little above, in the air off a wave
            sky(52, 200)
            pose(0.15, 2.5)
            camera((0.6, -42.0, 8.3), (0.3, 0, 1.0), 84, (1800, 1000))
            scene.view_settings.exposure = -0.3
        elif name == "hero":
            # low three-quarter on the starboard bow, the late sun behind the camera on the bow
            sky(24, 168)
            pose(-DRAUGHT, REST_TRIM)
            camera((17.0, -9.5, 1.2), (1.0, 0, 1.1), 50, (1800, 1000))
            scene.view_settings.exposure = -0.4
        elif name == "glint":
            # the low sun mirrored in the waxed foredeck, seen from aft over the starboard quarter
            sun = sky(30, 50)
            pose(-DRAUGHT, REST_TRIM)
            s, y = 0.665, -0.28
            x, z = H.x_of(s), H.moulding(s, y)
            e = 0.01
            dzdx = (H.moulding(s + e / H.L, y) - H.moulding(s - e / H.L, y)) / (2 * e)
            dzdy = (H.moulding(s, y + e) - H.moulding(s, y - e)) / (2 * e)
            rig = bpy.data.objects["boat_rig"].matrix_world       # the rest trim tips the mirror too
            n = (rig.to_3x3() @ Vector((-dzdx, -dzdy, 1))).normalized()
            p = rig @ Vector((x, y, z))
            refl = (2 * sun.dot(n) * n - sun).normalized()
            eye = p + refl * 11.0
            camera(tuple(eye), tuple(p + Vector((0.6, 0.0, -0.3))), 50, (1800, 1000))
            scene.view_settings.exposure = -0.5
        elif name == "top":
            # as the second photo: from above, aft and to port
            sky(48, 230)
            pose(-DRAUGHT, REST_TRIM)
            camera((-30.6, 17.0, 20.2), (0.1, 0.1, 0.7), 112, (1600, 1216))
            scene.view_settings.exposure = -0.2
        elif name == "cockpit":
            sky(50, 235)
            pose(-DRAUGHT, REST_TRIM)
            camera((-5.1, 1.7, 3.3), (-2.0, -0.1, 1.35), 32, (1800, 1100))
            scene.view_settings.exposure = 0.0
        elif name == "stern":
            sky(42, 250)
            pose(-DRAUGHT, REST_TRIM)
            camera((-13.2, 3.6, 2.9), (-6.2, 0, 0.7), 48, (1800, 1100))
            scene.view_settings.exposure = 0.0
        elif name == "deck":
            sky(38, 300)
            pose(-DRAUGHT, REST_TRIM)
            camera((-11.5, 5.2, 4.9), (-3.4, -0.1, 1.2), 50, (1800, 1100))
            scene.view_settings.exposure = 0.0
        elif name == "dusk":
            sky(1.5, 250, strength=0.22)
            pose(-DRAUGHT, REST_TRIM)
            camera((14.0, 8.5, 2.2), (0.5, 0, 1.2), 50, (1800, 1000))
            scene.view_settings.exposure = 1.2
        render(name, 160)


def main():
    os.makedirs(WORK, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    if "--paint" in ARGS:                    # one atlas on its own, so the two can run side by side
        for a in ARGS:
            if a in ("side", "deck"):
                livery.paint(WORK, a, ATLAS if a == "side" else DECK_ATLAS)
        return
    for what, path in (("side", ATLAS), ("deck", DECK_ATLAS)):
        if not os.path.exists(path):
            livery.paint(WORK, what, path)
    if not os.path.exists(NONSLIP_N):
        normal_map(VINYL_N, "vinyl")
        normal_map(NONSLIP_N, "nonslip", seed=11)
    if not os.path.exists(GAUGE):
        gauge_face(GAUGE)
    m = materials(ATLAS)
    model(m)
    if "--render" not in ARGS:
        export()
    if "--render" in ARGS:
        names = [a for a in ARGS if not a.startswith("--")]
        shoot(names)
    if "--render" in ARGS:
        return
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "apache.blend"))
    print("BLEND", os.path.join(WORK, "apache.blend"))


main()
