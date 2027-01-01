"""Models The Webster (webster.py has its dimensions) in Blender and writes what
the game takes: triangles by landmark material with their colours, soft shadow
baked in (the game has no bounced light to make it).

  blender -b --factory-startup -P Tools/landmarks/webster_blender.py [-- --render day night match]

Writes models/webster_geo.npz and, with --render, pictures of exactly that data
to Saved/Landmarks/webster/ (and webster.blend there, to look around it).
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
import webster as WB
import webster_interiors as INTERIORS  # noqa: E402
from kit import lin, offset_polyline  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "webster")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(1220)

W, D, MID = WB.W, WB.D, WB.MID

# --- Colours (sRGB) --------------------------------------------------------------
WHITE = (236, 236, 231)          # the front's paint
TRIM = (242, 242, 238)
CARVED = (232, 231, 226)
ROSE = (204, 170, 170)           # the thin mouldings
SIDE = (228, 228, 222)
ROOFING = (190, 188, 180)
FRAME = (240, 240, 236)
DARK = (38, 40, 42)
PANE = (44, 54, 60)
STONE_FLOOR = (196, 182, 168)
PAVING = (198, 158, 146)
METAL = (150, 152, 150)
LEAF = [(62, 104, 44), (84, 126, 50), (104, 146, 62), (48, 86, 38)]
TUBE_DAY = (226, 232, 236)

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


# --- Windows ---------------------------------------------------------------------
def pane(corners, cell, spans, lit):
    """A pane showing part of a cell of the interiors' atlas. `corners` run bottom
    left, bottom right, top right, top left as seen from outside; `spans` is the
    part of the window it covers (s0, s1, t0, t1, from its bottom left); `lit` is
    how brightly its room glows at night."""
    px, py, pw, ph = INTERIORS.CELLS[cell][:4]
    s0, s1, t0, t1 = spans
    o = new_object("pane", corners, [(0, 1, 2, 3)])
    layer = o.data.uv_layers.new(name="uv")
    for loop, (s, t) in zip(o.data.loops, ((s0, t0), (s1, t0), (s1, t1), (s0, t1))):
        layer.data[loop.index].uv = ((px + s * pw) / 2048, 1 - (py + (1 - t) * ph) / 2048)
    keep(o, "Shop", (255, 255, 255), lit, False)


WINDOWS = [0]


def pane_alpha():
    """A lit room in the game's glass material (a dark room by day, warm at night)."""
    return random.choice((0.865, 0.88, 0.895, 0.91, 0.918))


def casement(x0, x1, z0, z1, y, cols, rows, alpha=None, facing="front", x_face=0.0):
    """A pair of steel-framed casements with their glazing bars, set back at depth y
    (on a side wall, facing = -1 or +1 and x_face is the glass's plane)."""
    def put(a0, a1, b0, b1, d0, d1, kind, colour, al, bevel):
        if facing == "front":
            box((a0, y + d0, b0), (a1, y + d1, b1), kind, colour, al, bevel)
        else:
            xa, xb = sorted((x_face - facing * d0, x_face - facing * d1))
            box((xa, a0, b0), (xb, a1, b1), kind, colour, al, bevel)

    mid = (x0 + x1) / 2
    WINDOWS[0] += 1
    lit = 0.12 if alpha == 0.8 else 1.0
    if z1 - z0 > 3:
        cell = "display0" if mid < MID else "display1"
    elif facing == "front":
        cell = "shop%d" % (WINDOWS[0] % 4)
    else:
        cell = "room%d" % (WINDOWS[0] % 4)
    for a, b in ((x0, mid), (mid, x1)):
        u0, u1, w0, w1 = a + 0.05, b - 0.05, z0 + 0.05, z1 - 0.05
        s0, s1 = (u0 - x0) / (x1 - x0), (u1 - x0) / (x1 - x0)
        if facing == "front":
            corners = [(u0, y + 0.045, w0), (u1, y + 0.045, w0), (u1, y + 0.045, w1), (u0, y + 0.045, w1)]
        else:
            x = x_face - facing * 0.045
            if facing < 0:      # seen from the south, right is towards the street
                u0, u1, s0, s1 = u1, u0, 1 - s1, 1 - s0
            corners = [(x, u0, w0), (x, u1, w0), (x, u1, w1), (x, u0, w1)]
        pane(corners, cell, (s0, s1, (w0 - z0) / (z1 - z0), (w1 - z0) / (z1 - z0)), lit)
        # the sash
        for bar in ((a, a + 0.07, z0, z1), (b - 0.07, b, z0, z1), (a + 0.07, b - 0.07, z0, z0 + 0.08),
                    (a + 0.07, b - 0.07, z1 - 0.07, z1)):
            put(*bar, -0.02, 0.05, "Enamel", FRAME, 0.38, 0.008)
        inner0, inner1 = a + 0.07, b - 0.07
        for i in range(1, cols):
            x = inner0 + (inner1 - inner0) * i / cols
            put(x - 0.013, x + 0.013, z0 + 0.08, z1 - 0.07, 0.008, 0.035, "Enamel", FRAME, 0.38, 0)
        for j in range(1, rows):
            z = z0 + 0.08 + (z1 - 0.07 - z0 - 0.08) * j / rows
            put(inner0, inner1, z - 0.013, z + 0.013, 0.006, 0.033, "Enamel", FRAME, 0.38, 0)
    put(mid - 0.035, mid + 0.035, z0, z1, -0.045, 0.02, "Enamel", FRAME, 0.38, 0.008)


def surround(x0, x1, z0, z1, y):
    """The window's raised sill and head on the wall face at depth y."""
    box((x0 - 0.07, y - 0.07, z0 - 0.09), (x1 + 0.07, y + 0.06, z0), "Stucco", TRIM, 0.08, 0.014)
    box((x0 - 0.05, y - 0.045, z1), (x1 + 0.05, y + 0.06, z1 + 0.075), "Stucco", TRIM, 0.08, 0.012)


# --- The front above the porch ------------------------------------------------------
WALL_T = 0.3


def upper_front():
    a, b = WB.SIDE_WINDOWS
    floors = (WB.FLOOR2, WB.FLOOR3)
    for x0, x1, wx0, wx1 in ((0.0, WB.CENTRE[0], a, b), (WB.CENTRE[1], W, W - b, W - a)):
        holes = [rect(wx0, z0, wx1, z1) for z0, z1 in floors]
        slab([rect(x0, WB.PORCH_TOP, x1, WB.WING_PARAPET)] + holes, 0.0, WALL_T, "Stucco", WHITE, 0.07, 0.02)
        for z0, z1 in floors:
            casement(wx0, wx1, z0, z1, 0.17, 2, 4)
            surround(wx0, wx1, z0, z1, 0.0)
        # the thin mouldings at the windows' heads, from the corner to the middle
        for z in (8.07, 11.45):
            for x2, x3 in ((x0, wx0 - 0.07), (wx1 + 0.07, x1)):
                box((x2, -0.022, z - 0.018), (x3, 0.02, z + 0.018), "Stucco", TRIM, 0.1, 0.006)
        # the coping
        box((x0 - 0.04, -0.07, WB.WING_PARAPET - 0.04), (x1 + 0.02, WALL_T + 0.04, WB.WING_PARAPET + 0.09),
            "Stucco", TRIM, 0.18, 0.025)
    centre_front()


def centre_front():
    x0, x1 = WB.CENTRE
    rx0, rx1, head = WB.RECESS
    y = -0.12
    # The raised middle, stepped at its shoulders, with the splayed recess cut from it.
    outline = [(x0, WB.PORCH_TOP), (x1, WB.PORCH_TOP), (x1, 13.9), (x1 - 0.2, 13.9), (x1 - 0.2, WB.CENTRE_PARAPET),
               (x0 + 0.2, WB.CENTRE_PARAPET), (x0 + 0.2, 13.9), (x0, 13.9)]
    slab([outline, rect(rx0, 6.05, rx1, head)], y, 0.1, "Stucco", WHITE, 0.06, 0.02)
    box((x0 + 0.16, y - 0.05, WB.CENTRE_PARAPET - 0.05), (x1 - 0.16, WALL_T, WB.CENTRE_PARAPET + 0.1),
        "Stucco", TRIM, 0.18, 0.025)
    for xa, xb in ((x0 - 0.03, x0 + 0.24), (x1 - 0.24, x1 + 0.03)):
        box((xa, y - 0.04, 13.86), (xb, WALL_T, 13.98), "Stucco", TRIM, 0.18, 0.02)

    # The recess: splayed jambs and head back to the windows' wall.
    back = 0.24
    bx0, bx1 = WB.CENTRE_WINDOWS[0] - 0.08, WB.CENTRE_WINDOWS[1] + 0.08
    bhead = 12.72
    front = [(rx0, y + 0.001, 6.05), (rx0, y + 0.001, head), (rx1, y + 0.001, head), (rx1, y + 0.001, 6.05)]
    deep = [(bx0, back, 6.05), (bx0, back, bhead), (bx1, back, bhead), (bx1, back, 6.05)]
    for i in range(3):
        o = new_object("splay", [front[i], front[i + 1], deep[i + 1], deep[i]], [(0, 1, 2, 3)])
        o.data.flip_normals() if _faces_out(o) else None
        keep(o, "Stucco", WHITE, 0.05)
    holes = [rect(*WB.CENTRE_WINDOWS[:1], WB.FLOOR2[0], WB.CENTRE_WINDOWS[1], WB.FLOOR2[1]),
             rect(WB.CENTRE_WINDOWS[0], WB.FLOOR3[0], WB.CENTRE_WINDOWS[1], WB.FLOOR3[1])]
    slab([rect(bx0, 6.0, bx1, bhead + 0.02)] + holes, back, back + 0.14, "Stucco", WHITE, 0.05, 0.008)
    for z0, z1 in (WB.FLOOR2, WB.FLOOR3):
        casement(WB.CENTRE_WINDOWS[0], WB.CENTRE_WINDOWS[1], z0, z1, back + 0.09, 2, 4)
        surround(WB.CENTRE_WINDOWS[0], WB.CENTRE_WINDOWS[1], z0, z1, back)

    # The fluting either side of the recess, between the carved band and the jamb.
    for side in (1, -1):
        for i in range(4):
            x = MID - side * (MID - 4.62 - i * 0.14)
            box((x - 0.035, y - 0.035, 6.15), (x + 0.035, y + 0.02, 13.3 - i * 0.015), "Stucco", TRIM, 0.05, 0.022)

    zigzag(back)
    carved_panel(back)
    border(y)


def _faces_out(o):
    """Whether a recess face looks away from the recess (it should look into it)."""
    p = o.data.polygons[0]
    centre = Vector((MID, -0.6, 9.5))
    return p.normal.dot(centre - p.center) < 0


def zigzag(back):
    z0, z1 = WB.ZIGZAG
    x0, x1 = 5.55, 7.65
    n = 10
    path = []
    for i in range(n * 2 + 1):
        path.append((x0 + (x1 - x0) * i / (n * 2), back - 0.02, z0 + 0.03 if i % 2 == 0 else z1 - 0.03))
    tube(path, 0.022, "Stucco", CARVED, 0.1, sides=6, occludes=True)
    for z in (z0 - 0.03, z1 + 0.02):
        box((x0 - 0.05, back - 0.05, z - 0.02), (x1 + 0.05, back + 0.02, z + 0.02), "Stucco", TRIM, 0.1, 0.008)


def scroll(cx, cz, r0, r1, a0, turns, steps=26):
    """A spiral in the front plane: radius r0 to r1 from angle a0 (degrees) over `turns`."""
    out = []
    for i in range(steps + 1):
        t = i / steps
        a = math.radians(a0) + math.tau * turns * t
        r = r0 + (r1 - r0) * t
        out.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return out


def carved_panel(back):
    """The two leaves of carved flowers and scrolls between the centre windows,
    drawn after the real ones: a flower at the top, two lower down, paired
    scrolls, a fan of leaves at the foot."""
    z0, z1 = WB.PANEL
    H = z1 - z0
    y = back - 0.012
    box((WB.CENTRE_WINDOWS[0] - 0.02, back - 0.02, z0 - 0.04), (WB.CENTRE_WINDOWS[1] + 0.02, back + 0.02, z1 + 0.04),
        "Stucco", (206, 204, 200), 0.2, 0.006)
    mid = (WB.CENTRE_WINDOWS[0] + WB.CENTRE_WINDOWS[1]) / 2

    def rib(path, r=0.022):
        tube([(x, y - 0.025, z) for x, z in path], r, "Stucco", CARVED, 0.08, sides=7, occludes=True)

    def flower(cx, cz, r, petals=6):
        for k in range(petals):
            a = math.tau * k / petals + math.pi / 2
            blob((cx + r * 0.62 * math.cos(a), y - 0.02, cz + r * 0.62 * math.sin(a)), (r * 0.4, 0.035, r * 0.4),
                 "Stucco", CARVED)
        blob((cx, y - 0.045, cz), (r * 0.3, 0.045, r * 0.3), "Stucco", TRIM)

    for cx in (mid - 0.5, mid + 0.5):
        w = 0.45
        for bar in ((cx - w, z0, cx - w + 0.05, z1), (cx + w - 0.05, z0, cx + w, z1),
                    (cx - w, z0, cx + w, z0 + 0.05), (cx - w, z1 - 0.05, cx + w, z1)):
            box((bar[0], y - 0.05, bar[1]), (bar[2], y + 0.01, bar[3]), "Stucco", TRIM, 0.06, 0.012)
        flower(cx, z0 + H * 0.84, 0.15, 7)
        for s in (-1, 1):
            flower(cx + s * 0.25, z0 + H * 0.34, 0.12)
            rib(scroll(cx + s * 0.22, z0 + H * 0.62, 0.17, 0.04, 90 - s * 60, -s * 1.3))
            rib(scroll(cx + s * 0.27, z0 + H * 0.13, 0.13, 0.035, 90 + s * 90, s * 1.15))
            rib([(cx, z0 + H * 0.70), (cx + s * 0.14, z0 + H * 0.78), (cx + s * 0.34, z0 + H * 0.90)])
            rib([(cx, z0 + H * 0.42), (cx + s * 0.09, z0 + H * 0.55), (cx + s * 0.05, z0 + H * 0.66)], 0.018)
            rib([(cx, z0 + H * 0.24), (cx + s * 0.18, z0 + H * 0.19), (cx + s * 0.38, z0 + H * 0.28)])
            # the leaves fanned at the foot
            rib([(cx, z0 + 0.07), (cx + s * 0.16, z0 + 0.2), (cx + s * 0.36, z0 + 0.09)], 0.018)
            blob((cx + s * 0.17, y - 0.015, z0 + 0.12), (0.11, 0.03, 0.05), "Stucco", CARVED)
        rib([(cx, z0 + 0.05), (cx, z0 + H * 0.74)], 0.016)
        for k, zz in enumerate((0.20, 0.50)):
            rib([(cx - 0.1, z0 + H * zz), (cx, z0 + H * (zz + 0.09)), (cx + 0.1, z0 + H * zz)], 0.02)


def border(y):
    """The carved band round the recess: fans and crossing leaves, up both sides and
    across the top."""
    width = WB.BORDER[1] - WB.BORDER[0]
    top0, top1 = WB.BORDER_TOP

    def rib(pts, r=0.016):
        tube([(x, y - 0.026, z) for x, z in pts], r, "Stucco", CARVED, 0.1, sides=6, occludes=True)

    def motif(place, length):
        """One repeat along a band: place(s along, t across 0..1) -> (x, z)."""
        fan = [place(length * 0.30 - 0.19 * math.cos(math.radians(a)), 0.05 + 0.82 * math.sin(math.radians(a)))
               for a in range(0, 181, 15)]
        rib(fan, 0.02)
        for a in (40, 70, 90, 110, 140):
            rib([place(length * 0.30, 0.08),
                 place(length * 0.30 - 0.15 * math.cos(math.radians(a)), 0.05 + 0.66 * math.sin(math.radians(a)))], 0.011)
        rib([place(length * 0.56, 0.02), place(length * 0.72, 0.55), place(length * 0.98, 0.95)])
        rib([place(length * 0.62, 0.95), place(length * 0.80, 0.5), place(length * 0.96, 0.05)])
        for s, t in ((0.62, 0.3), (0.90, 0.35), (0.80, 0.84), (0.05, 0.75), (0.54, 0.78)):
            x, z = place(length * s, t)
            blob((x, y - 0.012, z), (0.045, 0.028, 0.045), "Stucco", CARVED, detail=1)

    zlo, zhi = 6.1, top0
    count = int(round((zhi - zlo) / 0.95))
    step = (zhi - zlo) / count
    for x0, flip in ((WB.BORDER[0], False), (W - WB.BORDER[1], True)):
        for x in (x0 - 0.03, x0 + width + 0.03):
            box((x - 0.018, y - 0.03, zlo), (x + 0.018, y + 0.01, top1 if (x < x0) != flip else top0),
                "Stucco", TRIM, 0.08, 0.008)
        for i in range(count):
            motif(lambda s, t, i=i, x0=x0, flip=flip: (x0 + width * ((1 - t) if flip else t), zlo + i * step + s), step)
    # across the top
    a, b = WB.BORDER[0], W - WB.BORDER[0]
    count = int(round((b - a) / 0.95))
    step = (b - a) / count
    for i in range(count):
        motif(lambda s, t, i=i: (a + i * step + s, top1 - (top1 - top0) * t), step)
    for z in (top1 + 0.03, top0 - 0.03):
        x2, x3 = (a - 0.05, b + 0.05) if z > top0 else (WB.BORDER[1] + 0.05, W - WB.BORDER[1] - 0.05)
        box((x2, y - 0.03, z - 0.018), (x3, y + 0.01, z + 0.018), "Stucco", TRIM, 0.08, 0.008)


# --- The neon rails at the corners ------------------------------------------------
def stripes():
    L = WB.STRIPE_LENGTH
    out = -0.085
    for zs in WB.STRIPES:
        for z in zs:
            for corner, sign in ((0.0, 1), (W, -1)):
                for dz in (-0.045, 0.045):
                    path = [(corner - sign * -out, 1.0, z + dz), (corner - sign * -out, 0.0, z + dz)]
                    path += [(corner + sign * (out + 0.085 - 0.085 * math.cos(math.radians(a))),
                              out * math.sin(math.radians(a)), z + dz) for a in range(0, 91, 15)]
                    path += [(corner + sign * L, out, z + dz)]
                    tube(path, 0.02, "Neon", WB.NEON_PINK, 1.0, sides=8)
                # end caps and the clips that hold the tubes off the wall
                tube([(corner + sign * L, out, z - 0.045), (corner + sign * (L + 0.04), out, z),
                      (corner + sign * L, out, z + 0.045)], 0.02, "Neon", WB.NEON_PINK, 1.0)
                for s in (0.22, 0.75, 1.2):
                    x = corner + sign * s
                    box((x - 0.012, out, z - 0.075), (x + 0.012, 0.0, z + 0.075), "Enamel", METAL, 0.5, 0.003,
                        occludes=False)
                # a shallow fin of wall behind each rail
                xa, xb = sorted((corner - sign * 0.02, corner + sign * (L - 0.06)))
                box((xa, -0.03, z - 0.075), (xb, 0.02, z - 0.055), "Stucco", TRIM, 0.1, 0.004)


# --- The bowed canopy and its sign ------------------------------------------------
def canopy_curve(grow=0.0, steps=64):
    """The marquee's plan: from its south root round to its north, [(x, y)]."""
    c = WB.CANOPY
    a, b, n = c["half"] + grow, c["depth"] + grow, c["n"]
    out = []
    for i in range(steps + 1):
        th = math.pi * (1 - i / steps)
        co, si = math.cos(th), math.sin(th)
        out.append((MID + a * math.copysign(abs(co) ** (2 / n), co), -b * abs(si) ** (2 / n)))
    return out


CURVE = canopy_curve(steps=240)
RUN = [0.0]
for p, q in zip(CURVE[:-1], CURVE[1:]):
    RUN.append(RUN[-1] + math.dist(p, q))


def on_canopy(u, v, d):
    """u along the sign from the middle of the bow, v up, d out from its face."""
    s = RUN[-1] / 2 + u
    i = max(0, min(len(RUN) - 2, next((k for k in range(len(RUN) - 1) if RUN[k + 1] >= s), len(RUN) - 2)))
    (ax, ay), (bx, by) = CURVE[i], CURVE[i + 1]
    t = (s - RUN[i]) / max(RUN[i + 1] - RUN[i], 1e-9)
    tx, ty = (bx - ax) / math.dist((ax, ay), (bx, by)), (by - ay) / math.dist((ax, ay), (bx, by))
    nx, ny = ty, -tx           # out from the face (the curve runs south to north)
    if ny > 0 and abs(ny) > abs(nx):
        nx, ny = -nx, -ny
    return (ax + (bx - ax) * t + nx * d, ay + (by - ay) * t + ny * d, v)


def canopy():
    c = WB.CANOPY
    z0, z1 = c["z0"], c["z1"]
    body = canopy_curve()
    shell = body + [(MID + c["half"], 0.02), (MID - c["half"], 0.02)]
    plan([shell], z0, z1 - 0.09, "Stucco", WHITE, 0.07, 0.03)
    # the lip on top and the rose-lined mouldings at its foot
    for grow, a, b, colour in ((0.045, z1 - 0.09, z1, TRIM), (0.06, z0 - 0.02, z0 + 0.035, ROSE),
                               (0.035, z0 + 0.035, z0 + 0.09, TRIM), (0.055, z0 + 0.09, z0 + 0.125, ROSE)):
        ring = canopy_curve(grow) + [(MID + c["half"] + grow, 0.02), (MID - c["half"] - grow, 0.02)]
        inner = canopy_curve(-0.12)
        plan([ring] if colour == TRIM and a > 5 else [canopy_curve(grow) + inner[::-1]], a, b, "Stucco", colour, 0.1, 0.008)
    # the hatch and lamps under it
    box((MID - 0.45, -1.05, z0 - 0.015), (MID + 0.45, -0.55, z0 + 0.01), "Stucco", (214, 212, 208), 0.2, 0.004)
    sign()


GLYPHS = {  # thin Deco capitals, in a box `w` wide and 1 high
    "T": (0.62, [[(0, 1), (0.62, 1)], [(0.31, 1), (0.31, 0)]]),
    "H": (0.62, [[(0, 0), (0, 1)], [(0.62, 0), (0.62, 1)], [(0, 0.55), (0.62, 0.55)]]),
    "E": (0.52, [[(0.52, 1), (0, 1), (0, 0), (0.52, 0)], [(0, 0.55), (0.42, 0.55)]]),
    "W": (1.05, [[(0, 1), (0.25, 0), (0.525, 0.78), (0.8, 0), (1.05, 1)]]),
    "B": (0.56, [[(0, 0), (0, 1), (0.34, 1), (0.48, 0.92), (0.5, 0.74), (0.36, 0.56), (0, 0.55)],
                 [(0.36, 0.56), (0.54, 0.4), (0.56, 0.16), (0.4, 0), (0, 0)]]),
    "S": (0.56, [[(0.54, 0.86), (0.4, 1), (0.14, 1), (0.02, 0.86), (0.03, 0.66), (0.16, 0.57), (0.42, 0.48),
                  (0.55, 0.34), (0.54, 0.14), (0.4, 0), (0.14, 0), (0, 0.14)]]),
    "R": (0.56, [[(0, 0), (0, 1), (0.36, 1), (0.52, 0.88), (0.52, 0.66), (0.36, 0.52), (0, 0.52)],
                 [(0.26, 0.52), (0.56, 0)]]),
}


def neon_word(word, z, height, gap, narrow=1.0):
    """Exposed tube letters: each stroke a pair of tubes, stood off the face."""
    widths = [GLYPHS[ch][0] * height * narrow for ch in word]
    total = sum(widths) + gap * (len(word) - 1)
    u = -total / 2
    for ch, width in zip(word, widths):
        for stroke in GLYPHS[ch][1]:
            pts = [(u + x * height * narrow, z + v * height) for x, v in stroke]
            fine = [pts[0]]
            for a, b in zip(pts[:-1], pts[1:]):
                k = max(1, int(math.dist(a, b) / 0.06))
                fine += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
            left, right = offset_polyline(fine, 0.03), offset_polyline(fine, -0.03)
            for side in (left, right):
                tube([on_canopy(p[0], p[1], 0.075) for p in side], 0.017, "Neon", WB.NEON_SIGN, 1.0, sides=6)
                # its grey housing behind, which is what reads against the white by day
                tube([on_canopy(p[0] + 0.012, p[1] - 0.014, 0.028) for p in side], 0.016, "Enamel", (112, 120, 128), 0.5,
                     sides=5)
            for end in (0, -1):
                tube([on_canopy(left[end][0], left[end][1], 0.075), on_canopy(right[end][0], right[end][1], 0.075)],
                     0.017, "Neon", WB.NEON_SIGN, 1.0, sides=6)
            for p in (fine[0], fine[len(fine) // 2], fine[-1]):
                tube([on_canopy(p[0], p[1], -0.005), on_canopy(p[0], p[1], 0.07)], 0.009, "Enamel", METAL, 0.5, sides=5)
        u += width + gap


def sign():
    neon_word("THE", 5.45, 0.5, 0.17)
    neon_word("WEBSTER", 4.83, 0.49, 0.175, narrow=1.02)


# --- The porch ------------------------------------------------------------------
def scalloped(a, b):
    """An opening's outline: its jambs up to the spring, then two scallops out to the head."""
    z, t = WB.PORCH_SPRING, WB.PORCH_TOP
    step = 0.30
    left = [(a, z - 0.25)]
    left += arc2(a, z, step * 0.55, 0.25, -90, 0)[1:]                      # out into the opening
    left = [(a, 0.0), (a, z - 0.22)]
    left += arc2(a, z, 0.22, 0.22, -90, 0)[1:]
    left += [(a + 0.10, z)]
    left += arc2(a + 0.10, z + 0.30, 0.24, 0.30, -90, 0)[1:]
    left += [(a + 0.42, z + 0.30)]
    left += arc2(a + 0.42, z + 0.30 + 0.001, 0.001, 0.001, 180, 90, 1)[1:]
    left += arc2(a + 0.66, z + 0.30, 0.24, t - z - 0.30, 180, 90)[1:]
    right = [(a + b - x, zz) for x, zz in reversed(left)]
    return left + right


def porch_front():
    """The front at street level: piers with scalloped brackets, a metre and more thick."""
    outline = [(0.0, 0.0)]
    for a, b in WB.OPENINGS:
        outline += scalloped(a, b)
    outline += [(W, 0.0), (W, WB.PORCH_TOP + 0.02), (0.0, WB.PORCH_TOP + 0.02)]
    slab([outline], 0.0, 0.5, "Stucco", WHITE, 0.09, 0.025)
    for z in (BELT_LOW, BELT_HIGH):
        for x0, x1 in ((-0.03, MID - WB.CANOPY["half"]), (MID + WB.CANOPY["half"], W + 0.03)):
            box((x0, -0.032, z), (x1, 0.01, z + 0.04), "Stucco", ROSE, 0.12, 0.007)
    for x in (0.55, W - 0.55):
        box((x - 0.56, -0.03, 0.0), (x + 0.56, 0.02, 0.55), "Stucco", TRIM, 0.3, 0.012)


BELT_LOW, BELT_HIGH = WB.BELT - 0.09, WB.BELT + 0.06


def porch_inside():
    y = WB.PORCH_DEPTH
    floor = 0.42
    box((0.0, 0.0, 0.0), (W, y, floor), "Stone", STONE_FLOOR, 0.2, 0.012)
    box((0.0, 0.0, WB.PORCH_TOP), (W, y + 0.3, WB.PORCH_TOP + 0.25), "Stucco", WHITE, 0.05, 0.0)
    windows = [(1.4, 3.4), (W - 3.4, W - 1.4)]
    door = (5.7, 7.7)
    holes = [rect(a, 0.9, b, 4.26) for a, b in windows] + [rect(door[0], floor + 0.001, door[1], 4.23)]
    slab([rect(0.0, 0.3, W, WB.PORCH_TOP + 0.1)] + holes, y, y + 0.3, "Stucco", WHITE, 0.08, 0.012)
    for a, b in windows:
        casement(a, b, 0.9, 4.26, y + 0.14, 3, 5)
        surround(a, b, 0.9, 4.26, y)
    # the door: two glazed leaves with their bars, the transom with the shop's name and number
    x0, x1 = door
    for a, b in ((x0 + 0.07, MID - 0.02), (MID + 0.02, x1 - 0.07)):
        u0, u1 = a + 0.1, b - 0.1
        s0, s1 = (u0 - x0) / (x1 - x0), (u1 - x0) / (x1 - x0)
        pane([(u0, y + 0.17, floor + 0.2), (u1, y + 0.17, floor + 0.2), (u1, y + 0.17, 3.08), (u0, y + 0.17, 3.08)],
             "door", (s0, s1, 0.06, 0.97), 1.0)
        for bar in ((a, a + 0.11, floor, 3.2), (b - 0.11, b, floor, 3.2), (a + 0.1, b - 0.1, floor, floor + 0.22),
                    (a + 0.1, b - 0.1, 3.06, 3.2)):
            box((bar[0], y + 0.11, bar[2]), (bar[1], y + 0.18, bar[3]), "Enamel", FRAME, 0.38, 0.008)
        for z in (1.28, 1.38, 1.48):
            tube([(a + 0.08, y + 0.075, z), (b - 0.08, y + 0.075, z)], 0.017, "Enamel", (190, 192, 190), 0.25)
    for bar in ((x0, x0 + 0.08, floor, 4.23), (x1 - 0.08, x1, floor, 4.23), (x0, x1, 3.19, 3.29), (x0, x1, 4.16, 4.23)):
        box((bar[0], y + 0.06, bar[2]), (bar[1], y + 0.18, bar[3]), "Enamel", FRAME, 0.38, 0.01)
    box((x0 + 0.08, y + 0.16, 3.29), (x1 - 0.08, y + 0.18, 4.16), "Enamel", DARK, 0.15, 0)
    wall_letters("THE WEBSTER", MID, 3.74, 0.17, y + 0.15)
    wall_letters("1220", MID, 3.42, 0.16, y + 0.15)
    for x in (4.7, W - 4.7):       # sconces
        box((x - 0.13, y - 0.07, 2.57), (x + 0.13, y + 0.02, 3.27), "Enamel", (120, 126, 124), 0.35, 0.03)
        box((x - 0.07, y - 0.1, 2.66), (x + 0.07, y - 0.06, 3.18), "Neon", (255, 214, 160), 0.5, 0.02, occludes=False)
    for a, b in WB.OPENINGS:       # ceiling fans
        x = (a + b) / 2
        tube([(x, 0.62, WB.PORCH_TOP), (x, 0.62, 4.14)], 0.025, "Enamel", DARK, 0.4, sides=8)
        blob((x, 0.62, 4.08), (0.15, 0.15, 0.08), "Enamel", DARK, 0.4)
        for k in range(4):
            t = math.tau * k / 4 + 0.5
            c, s = math.cos(t), math.sin(t)
            ring = [(x + c * r - s * w, 0.62 + s * r + c * w) for r, w in ((0.16, -0.05), (0.66, -0.075),
                                                                          (0.68, 0.07), (0.16, 0.045))]
            plan([ring], 4.07, 4.084, "Enamel", DARK, 0.4, 0.0, occludes=False)
    # steps down from the entrance
    for i in range(3):
        box((5.0 - i * 0.12, -0.3 * (i + 1), 0.0), (8.2 + i * 0.12, -0.3 * i + 0.01, floor - 0.14 * i - 0.001),
            "Stone", STONE_FLOOR, 0.3, 0.015)
    # the shop's long white banners on the entrance piers
    for x in (4.72, W - 4.62):
        tube([(x + 0.2, -0.06, 1.55), (x + 0.2, -0.06, 4.3)], 0.014, "Enamel", METAL, 0.4)
        box((x - 0.16, -0.075, 1.65), (x + 0.19, -0.065, 4.05), "Stucco", (228, 226, 220), 0.05, 0.002)
        wall_letters("THE", x + 0.015, 3.82, 0.085, -0.08, (90, 92, 90))
        for k in range(11):
            half = random.uniform(0.07, 0.13)
            box((x + 0.015 - half, -0.079, 3.45 - k * 0.14), (x + 0.015 + half, -0.074, 3.475 - k * 0.14), "Enamel",
                (150, 120, 112), 0.6, 0)
    # pots with palms by the door
    for x in (5.15, 8.05):
        for i in range(10):
            blob((x, y - 0.45, floor + 0.04 + i * 0.045), (0.14 + i * 0.008, 0.14 + i * 0.008, 0.035), "Enamel",
                 (70, 72, 74), 0.6, detail=2)
        fronds((x, y - 0.45, floor + 0.5), 0.75, 16)


def side_returns():
    """The porch turns both corners: an opening in each side wall, and the piers behind."""
    for x0, x1 in ((0.0, 0.45), (W - 0.45, W)):
        outline = [(0.0, 0.0), (0.45, 0.0)]
        outline += [(u, v) for u, v in scalloped(0.45, WB.PORCH_DEPTH - 0.1)]
        outline += [(WB.PORCH_DEPTH + 0.3, 0.0), (WB.PORCH_DEPTH + 0.3, WB.PORCH_TOP + 0.02), (0.0, WB.PORCH_TOP + 0.02)]
        side_slab([outline], x0, x1, "Stucco", SIDE, 0.12, 0.02)


def wall_letters(text, cx, z, height, y, colour=(232, 232, 226)):
    """Small flat capitals (the name over the door), thin strips standing just proud."""
    digits = {"1": (0.3, [[(0.04, 0.82), (0.2, 1), (0.2, 0)]]),
              "2": (0.55, [[(0.02, 0.8), (0.14, 1), (0.42, 1), (0.54, 0.8), (0.5, 0.6), (0, 0), (0.55, 0)]]),
              "0": (0.55, [[(0.14, 0), (0, 0.2), (0, 0.8), (0.14, 1), (0.41, 1), (0.55, 0.8), (0.55, 0.2), (0.41, 0),
                            (0.14, 0)]])}
    table = {**GLYPHS, **digits}
    widths = [(table[ch][0] if ch != " " else 0.4) * height for ch in text]
    gap = height * 0.2
    x = cx - (sum(widths) + gap * (len(text) - 1)) / 2
    for ch, w in zip(text, widths):
        if ch != " ":
            for stroke in table[ch][1]:
                tube([(x + u * height, y, z + v * height) for u, v in stroke], height * 0.055, "Stucco",
                     colour, 0.05, sides=5)
        x += w + gap


# --- Sides, back and roof --------------------------------------------------------
def sides():
    zs = [(WB.FLOOR2[0], WB.FLOOR2[1]), (WB.FLOOR3[0], WB.FLOOR3[1])]
    bays = [(1.2, 2.3)] + [(y, y + 1.1) for y in (5.2, 9.4, 13.6, 17.8, 22.0, 26.2, 30.4, 34.6)]
    for x0, x1, facing, face in ((0.0, 0.3, -1, 0.0), (W - 0.3, W, 1, W)):
        upper = [rect(a, z0, b, z1) for a, b in bays for z0, z1 in zs]
        side_slab([rect(0.3, WB.PORCH_TOP, D, WB.WING_PARAPET)] + upper, x0, x1, "Stucco", SIDE, 0.14, 0.012)
        low = [rect(a, 1.3, b, 3.2) for a, b in bays[1:]]
        side_slab([rect(WB.PORCH_DEPTH + 0.3, 0.0, D, WB.PORCH_TOP)] + low, x0, x1, "Stucco", SIDE, 0.2, 0.012)
        for a, b in bays:
            for z0, z1 in zs + ([(1.3, 3.2)] if a > 3 else []):
                alpha = pane_alpha() if random.random() < 0.3 else 0.8
                casement(a, b, z0, z1, 0, 2, 4, alpha=alpha, facing=facing, x_face=face - facing * 0.16)
                box((face - 0.05, a - 0.06, z0 - 0.08), (face + 0.05, b + 0.06, z0), "Stucco", TRIM, 0.15, 0.01)
        # the belt carried along, and the drain pipes
        for z in (BELT_LOW, BELT_HIGH):
            box((face - 0.03, 0.0, z), (face + 0.03, D, z + 0.04), "Stucco", ROSE, 0.2, 0.006)
        for y in (3.6, 19.5, 33.0):
            out = face + facing * 0.09
            tube([(out, y, 0.0), (out, y, WB.WING_PARAPET - 0.5), (face, y, WB.WING_PARAPET - 0.3)], 0.06,
                 "Stucco", (214, 214, 208), 0.3, sides=10, occludes=True)
        box((face - 0.16 if facing < 0 else face - 0.3, 0.3, WB.WING_PARAPET - 0.02),
            (face + 0.3 if facing < 0 else face + 0.16, D, WB.WING_PARAPET + 0.07), "Stucco", TRIM, 0.2, 0.02)
    slab([rect(0.0, 0.0, W, WB.WING_PARAPET)], D - 0.3, D, "Stucco", SIDE, 0.25, 0.012)


def roof():
    box((0.3, 0.3, WB.ROOF - 0.2), (W - 0.3, D - 0.3, WB.ROOF), "Stucco", ROOFING, 0.5, 0.0)
    box((3.2, 8.0, WB.ROOF), (10.0, 15.0, 16.7), "Stucco", SIDE, 0.2, 0.04)
    box((3.1, 7.9, 16.62), (10.1, 15.1, 16.78), "Stucco", TRIM, 0.2, 0.02)
    box((5.4, 7.96, WB.ROOF), (6.5, 8.02, 15.3), "Enamel", (150, 150, 146), 0.6, 0.004)
    for x, y in ((2.6, 20.0), (8.0, 23.0), (4.0, 30.0), (9.0, 33.5)):
        box((x, y, WB.ROOF), (x + 1.5, y + 1.2, WB.ROOF + 0.9), "Enamel", (170, 172, 168), 0.55, 0.05)
    # the flagstaff over the middle of the front, its white flag out to the north
    tube([(MID, 0.25, 13.6), (MID, 0.25, 19.3)], 0.045, "Enamel", (200, 202, 204), 0.3, sides=10)
    blob((MID, 0.25, 19.35), (0.08, 0.08, 0.08), "Enamel", (214, 190, 110), 0.3)
    nx, nz = 18, 10
    for face, offset in ((1, -0.004), (-1, 0.004)):
        verts, faces = [], []
        for j in range(nz + 1):
            for i in range(nx + 1):
                t = i / nx
                droop = 0.55 * t * t
                wave = 0.13 * math.sin(t * 9 + j * 0.25) * t
                verts.append((MID + 0.05 + 1.5 * t, 0.25 + wave + offset, 19.2 - 0.95 * j / nz - droop))
        for j in range(nz):
            for i in range(nx):
                a = j * (nx + 1) + i
                quad = (a, a + 1, a + nx + 2, a + nx + 1)
                faces.append(quad if face > 0 else quad[::-1])
        keep(new_object("flag", verts, faces, smooth=True), "Enamel", (240, 240, 238), 0.7, False)


# --- Planting and paving -----------------------------------------------------------
def leaf(centre, size, colour, up_bias=0.4):
    """One pointed leaf, both sides."""
    n = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.3, 1) + up_bias)).normalized()
    a = n.orthogonal().normalized()
    a.rotate(__import__("mathutils").Matrix.Rotation(random.uniform(0, math.tau), 3, n))
    b = n.cross(a)
    c = Vector(centre)
    pts = [c - a * size, c + b * size * 0.55, c + a * size, c - b * size * 0.55]
    LEAVES.setdefault(colour, []).extend([pts, pts[::-1]])


LEAVES = {}


# searsia lucida's leaves in Tools/textures/webster_maps.py's leaf.png: u0, u1, top, bottom
LEAF_CUTS = [(0.055, 0.187, 0.075, 0.208), (0.225, 0.330, 0.075, 0.163), (0.278, 0.442, 0.137, 0.237),
             (0.503, 0.583, 0.030, 0.197), (0.033, 0.170, 0.208, 0.387), (0.183, 0.322, 0.233, 0.395),
             (0.363, 0.495, 0.230, 0.375)]
CARDS = []      # (corners, cut, tone)


def card(centre, long, up_bias=0.5):
    """One scanned leaf on a card, lying mostly face up and outward."""
    n = Vector((random.uniform(-1, 1), random.uniform(-1.3, 0.7), random.uniform(-0.2, 1) + up_bias)).normalized()
    a = n.orthogonal().normalized()
    a.rotate(__import__("mathutils").Matrix.Rotation(random.uniform(0, math.tau), 3, n))
    b = n.cross(a)
    cut = random.choice(LEAF_CUTS)
    w, h = cut[1] - cut[0], cut[3] - cut[2]
    half_w, half_h = long * w / max(w, h) / 2, long * h / max(w, h) / 2
    c = Vector(centre)
    CARDS.append(([c - a * half_w - b * half_h, c + a * half_w - b * half_h, c + a * half_w + b * half_h,
                   c - a * half_w + b * half_h], cut, random.uniform(0.6, 1.0)))


def foliage():
    """All the cards as one mesh a tone, with their UVs."""
    groups = {}
    for corners, cut, tone in CARDS:
        groups.setdefault(int(tone * 5), []).append((corners, cut))
    for tone, cards in groups.items():
        verts = [p for corners, _ in cards for p in corners]
        o = new_object("foliage", verts, [(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3) for i in range(len(cards))])
        layer = o.data.uv_layers.new(name="uv")
        for i, (_, (u0, u1, top, bottom)) in enumerate(cards):
            for k, (u, v) in enumerate(((u0, 1 - bottom), (u1, 1 - bottom), (u1, 1 - top), (u0, 1 - top))):
                layer.data[i * 4 + k].uv = (u, v)
        level = int(150 + 21 * tone)
        keep(o, "Foliage", (level, level, level), 1.0, False)


def hedge(x0, x1, y0, y1, h):
    """A clipped hedge: a dark heart and thousands of leaves over its rounded top and faces."""
    box((x0 + 0.1, y0 + 0.14, 0.0), (x1 - 0.1, y1 - 0.14, h - 0.16), "Leaf", (30, 52, 26), 1.0, 0.1)
    area = (x1 - x0) * h * 2 + (x1 - x0) * (y1 - y0) + (y1 - y0) * h * 2
    for _ in range(int(area * 230)):
        face = random.random()
        x, y, z = random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(0.05, h)
        if face < 0.36:
            y = y0 + random.uniform(-0.02, 0.1)
        elif face < 0.66:
            z = h + 0.07 * noise.noise(Vector((x * 2.3, y * 2.3, 0))) - random.uniform(0, 0.08)
        elif face < 0.82:
            y = y1 - random.uniform(-0.02, 0.1)
        else:
            x = (x0 if random.random() < 0.5 else x1) + random.uniform(-0.05, 0.05)
        card((x, y, z), random.uniform(0.1, 0.165))


def fronds(base, reach, count):
    """A small potted palm."""
    bx, by, bz = base
    for k in range(count):
        t = math.tau * k / count + random.uniform(-0.2, 0.2)
        lift = random.uniform(0.35, 1.0)
        path = []
        for i in range(9):
            s = i / 8
            path.append((bx + math.cos(t) * reach * s * 0.75, by + math.sin(t) * reach * s * 0.45,
                         bz + reach * (lift * s * 1.5 - s * s * 1.1)))
        tube(path, 0.006, "Leaf", (88, 124, 52), 1.0, sides=4)
        for i in range(1, 9):
            p, q = Vector(path[i - 1]), Vector(path[i])
            side = (q - p).cross(Vector((0, 0, 1))).normalized()
            for s in (-1, 1):
                tip = q + side * s * 0.19 * (1 - i / 11) + (q - p) * 0.9 - Vector((0, 0, 0.05))
                mid = p.lerp(q, 0.5)
                LEAVES.setdefault((96, 136, 56), []).extend([[mid, q, tip, tip], [tip, tip, q, mid]])


def planting():
    for x0, x1 in ((-0.1, 4.55), (8.65, W + 0.1)):
        hedge(x0, x1, -1.35, -0.3, 1.28)
    foliage()
    for colour, quads in LEAVES.items():
        verts, faces = [], []
        for q in quads:
            n = len(verts)
            unique = []
            for p in q:
                if not unique or (p - unique[-1]).length > 1e-6:
                    unique.append(p)
            if len(unique) < 3:
                continue
            verts += unique
            faces.append(tuple(range(n, n + len(unique))))
        keep(new_object("leaves", verts, faces), "Leaf", colour, 1.0, False)


def paving():
    box((-0.25, -4.3, -0.12), (W + 0.25, 0.0, 0.012), "Ground", (255, 246, 240), 0.45, 0.0)
    box((-0.1, -1.5, 0.0), (4.55, -0.22, 0.16), "Stucco", (210, 204, 194), 0.5, 0.015)
    box((8.65, -1.5, 0.0), (W + 0.1, -0.22, 0.16), "Stucco", (210, 204, 194), 0.5, 0.015)


def model():
    upper_front()
    stripes()
    canopy()
    porch_front()
    porch_inside()
    side_returns()
    sides()
    roof()
    paving()
    planting()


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
    # the ground, so the foot of everything darkens
    s = len(verts)
    verts += [(-30, -30, -0.001), (40, -30, -0.001), (40, 60, -0.001), (-30, 60, -0.001)]
    faces += [(s, s + 1, s + 2), (s, s + 2, s + 3)]
    bvh = BVHTree.FromPolygons(verts, faces)

    out = {}
    for (P, N, U), kind, colour, alpha, occ in meshes:
        if not len(P):
            continue
        shade = kind in ("Stucco", "Stone", "Ground", "Enamel")
        if shade:
            front = P[:, 1].mean() < 2.6
            finest, coarsest = (0.14, 0.9) if front else (0.6, 2.5)
            P, N = refine(P, N, lambda p, n: openness(p, n, bvh), finest, coarsest)
            U = np.zeros((len(P), 2))     # these take world-metre UVs (webster.py)
        rgb = np.tile(lin(colour), (len(P), 1))
        a = np.full(len(P), float(alpha))
        if shade:
            open_ = openness(P, N, bvh)
            rgb = rgb * (1 - 0.62 * (1 - open_))[:, None]
        if kind == "Stucco":
            # weathering: rain streaks under the copings and ledges, grime at the foot
            grime = np.array([noise.noise(Vector((p[0] * 3.1 + p[1], p[2] * 0.35, p[1] * 3.1))) for p in P])
            foot = np.clip((1.1 - P[:, 2]) / 1.1, 0, 1)
            top = np.clip((P[:, 2] - 12.6) / 1.2, 0, 1)
            a = np.clip(a + 0.10 * np.clip(grime, 0, 1) + 0.18 * foot + 0.10 * top * np.clip(grime + 0.4, 0, 1), 0, 1)
        C = np.concatenate([rgb, a[:, None]], 1)
        entry = out.setdefault(kind, [[], [], [], []])
        entry[0].append(P)
        entry[1].append(N)
        entry[2].append(C)
        entry[3].append(U)
    return {kind: [np.concatenate(v) for v in parts] for kind, parts in out.items()}


# --- Pictures of the baked data -----------------------------------------------------
TEX = os.path.join(HERE, "models", "webster_tex")
PH = os.path.join(PROJECT, "Tools", "textures", "polyhaven")
GROUND = os.path.join(PROJECT, "Tools", "textures", "ground")


def world_uv(P):
    """World-metre UVs along each face's main axis, as webster.py's build() makes them."""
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

    def wear(self):
        """The weathering atlases by place: the front's across x, the sides' along y."""
        geo = self.new("ShaderNodeNewGeometry")
        p = self.new("ShaderNodeSeparateXYZ")
        self.link(geo.outputs["Position"], p.inputs[0])
        n = self.new("ShaderNodeSeparateXYZ")
        self.link(geo.outputs["Normal"], n.inputs[0])
        v = self.math("DIVIDE", p.outputs["Z"], 17.0)
        maps = []
        for name, u in (("wear_front.png", self.math("DIVIDE", self.math("ADD", p.outputs["X"], 0.5), 14.2)),
                        ("wear_side.png", self.math("DIVIDE", p.outputs["Y"], 41.0))):
            vec = self.new("ShaderNodeCombineXYZ")
            self.link(u, vec.inputs[0])
            self.link(v, vec.inputs[1])
            node = self.image(os.path.join(TEX, name), True, vector=vec.outputs[0])
            node.extension = "EXTEND"
            maps.append(node.outputs["Color"])
        side = self.math("GREATER_THAN", self.math("ABSOLUTE", n.outputs["X"]), 0.7)
        return self.mix(side, maps[0], maps[1])


def preview_material(kind, night):
    g = Nodes(kind)
    bsdf = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    rough = {"Ground": 0.9, "Leaf": 0.5, "Neon": 0.15, "Glass": 0.05}.get(kind, 0.6)
    bsdf.inputs["Roughness"].default_value = rough
    if kind == "Stucco":
        f = lambda m: os.path.join(PH, "white_stucco_%s_2k.jpg" % m)
        base = g.times(g.times(colour, g.variation(f("diff"), 2.0, 0.8)), g.wear())
        g.link(g.normal(f("nor_dx"), 2.0, 1.7), bsdf.inputs["Normal"])
        arm = g.image(f("arm"), True, 2.0)
        g.link(g.math("ADD", g.math("MULTIPLY", g.channel(arm, 1), 0.4), 0.49), bsdf.inputs["Roughness"])
    elif kind == "Stone":     # terrazzo underfoot, the painted keystone's grain upright
        geo = g.new("ShaderNodeNewGeometry")
        n = g.new("ShaderNodeSeparateXYZ")
        g.link(geo.outputs["Normal"], n.inputs[0])
        up = g.math("GREATER_THAN", n.outputs["Z"], 0.75)
        keystone = os.path.join(PH, "rough_concrete_diff_2k.jpg")
        terrazzo = os.path.join(PH, "terrazzo_tiles_diff_2k.jpg")
        base = g.times(colour, g.mix(up, g.variation(keystone, 1.23, 0.5), g.variation(terrazzo, 2.0, 0.75, False)))
        g.link(g.normal(os.path.join(PH, "rough_concrete_nor_dx_2k.jpg"), 1.23, 0.7), bsdf.inputs["Normal"])
        g.link(g.math("SUBTRACT", 0.86, g.math("MULTIPLY", up, 0.56)), bsdf.inputs["Roughness"])
    elif kind == "Ground":    # the game's concrete slabs
        c = g.image(os.path.join(GROUND, "T_Walk_C.png"), per=2.0)
        base = g.times(colour, c.outputs["Color"])
        g.link(g.normal(os.path.join(GROUND, "T_Walk_N.png"), 2.0, 1.0), bsdf.inputs["Normal"])
        g.link(c.outputs["Alpha"], bsdf.inputs["Roughness"])
    elif kind == "Enamel":
        g.link(alpha, bsdf.inputs["Roughness"])
    elif kind == "Foliage":
        leaf = g.image(os.path.join(TEX, "leaf.png"), per=1.0)
        scale = g.new("ShaderNodeVectorMath", operation="SCALE")     # the card's own tone
        g.link(colour, scale.inputs[0])
        scale.inputs["Scale"].default_value = 2.6
        base = g.times(leaf.outputs["Color"], scale.outputs[0])
        g.link(leaf.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Roughness"].default_value = 0.42
    elif kind == "Shop":      # the room behind, seen through reflecting glass
        room = g.image(os.path.join(TEX, "interiors.png"), per=1.0)
        base = g.times(room.outputs["Color"], 0.06)
        g.link(room.outputs["Color"], bsdf.inputs["Emission Color"])
        if night:
            g.link(g.math("MULTIPLY", alpha, 2.6), bsdf.inputs["Emission Strength"])
        else:
            bsdf.inputs["Emission Strength"].default_value = 0.22
        bsdf.inputs["Roughness"].default_value = 0.02
        bsdf.inputs["IOR"].default_value = 2.1
    elif kind == "Neon":      # as M_LandmarkNeon: pale glass by day, dark body behind the glow at night
        glass = g.new("ShaderNodeRGB")
        glass.outputs[0].default_value = (0.85, 0.88, 0.9, 1)
        base = g.mix(0.35, glass.outputs[0], colour)
        if night:
            g.link(colour, bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 9.0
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
        if kind not in ("Shop", "Foliage"):
            U = world_uv(P)
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # the street
    road = new_object("road", [(-60, -30, -0.14), (60, -30, -0.14), (60, -4.3, -0.14), (-60, -4.3, -0.14)], [(0, 1, 2, 3)])
    ground = new_object("lot", [(-60, -4.3, -0.02), (60, -4.3, -0.02), (60, 90, -0.02), (-60, 90, -0.02)], [(0, 1, 2, 3)])
    for o, c in ((road, 0.05), (ground, 0.22)):
        m = bpy.data.materials.new("flat")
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
        d.energy, d.color, d.angle = 4.6, (1.0, 0.94, 0.84), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = Vector((-0.55, 0.62, -0.62)).to_track_quat("-Z", "Y").to_euler()
    else:
        # a street lamp's fill from over Collins, then the building's own lights
        area_light((-3, -12, 9), (0.35, 1, -0.35), (3, 3), (214, 222, 236), 420)     # as photographs show it
        area_light((17, -11, 8), (-0.35, 1, -0.3), (2, 2), (255, 214, 170), 180)
        for L in WB.lights():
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
    scene.cycles.transparent_max_bounces = 64      # leaves behind leaves
    scene.cycles.use_denoising = True
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def match_camera():
    """The Street View camera the front was measured from (heading 279, pitch 25, 90 degrees)."""
    eye = (9.187, -8.74, 2.45)
    yaw, pitch = math.radians(1.435), math.radians(24.931)
    at = (eye[0] + math.sin(yaw) * math.cos(pitch), eye[1] + math.cos(yaw) * math.cos(pitch), eye[2] + math.sin(pitch))
    camera(eye, at, math.degrees(2 * math.atan(433.5 / 436.272)), (1387, 867))


def main():
    model()
    data = bake()
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(WB.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {kind: len(v[0]) // 3 for kind, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))

    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 96
    for night in (False, True):
        names = [w for w in wanted if (w.startswith("night")) == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            if name.startswith("match"):
                match_camera()
            elif name in ("day", "night"):
                camera((MID + 6.5, -19.0, 2.6), (MID - 0.4, 0, 8.3), 52, (1200, 1350))
            elif name in ("street", "night_street"):
                camera((-9.0, -11.0, 1.8), (MID, 0.5, 7.0), 62, (1350, 1200))
            elif name in ("close", "night_close"):
                camera((MID + 2.8, -8.5, 2.2), (MID - 0.3, 0.5, 4.4), 46, (1350, 1100))
            elif name == "carving":
                camera((MID + 1.6, -5.0, 8.4), (MID - 0.6, 0.2, 10.0), 48, (1100, 1100))
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "webster.blend"))


main()
