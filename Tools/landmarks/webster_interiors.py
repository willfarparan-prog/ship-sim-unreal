"""What is seen through The Webster's windows: the boutique, modelled and rendered
in Blender, one picture a window, packed into one atlas.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/webster_interiors.py

Writes Tools/landmarks/models/webster_tex/interiors.png (2048 x 2048). The cells
(CELLS, pixels from the top left) are read by webster_blender.py. All of it is our
own geometry: no photographs.
"""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "webster_tex")
# name: (x, y, width px, height px, window width m, height m)
CELLS = {}
for i in range(4):
    CELLS["shop%d" % i] = (i * 512, 0, 512, 424, 2.04, 1.68)
    CELLS["room%d" % i] = (i * 512, 424, 512, 424, 2.04, 1.68)
CELLS["display0"] = (0, 848, 512, 860, 2.0, 3.36)
CELLS["display1"] = (512, 848, 512, 860, 2.0, 3.36)
CELLS["door"] = (1024, 848, 512, 860, 2.0, 3.36)

CLOTH = [(214, 40, 44), (232, 112, 40), (238, 214, 190), (24, 24, 28), (246, 244, 238), (44, 92, 150),
         (232, 150, 160), (70, 120, 80), (196, 160, 110), (120, 30, 50)]


def lin(c):
    return tuple(((v / 255) / 12.92 if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4) for v in c)


MATS = {}


def mat(colour, rough=0.8, emit=0.0, metal=0.0):
    key = (colour, rough, emit, metal)
    if key not in MATS:
        m = bpy.data.materials.new("m")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*lin(colour), 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*lin(colour), 1)
            b.inputs["Emission Strength"].default_value = emit
        MATS[key] = m
    return MATS[key]


def mesh(verts, faces, material, smooth=False):
    me = bpy.data.meshes.new("m")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(material)
    o = bpy.data.objects.new("m", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def box(lo, hi, material, bevel=0.008):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh(v, f, material)
    if bevel:
        md = o.modifiers.new("b", "BEVEL")
        md.width = min(bevel, 0.4 * min(x1 - x0, y1 - y0, z1 - z0))
        md.segments = 2
    return o


def lathe(cx, cy, profile, material, sides=20, flat=1.0, folds=0.0, seed=0):
    """A body of rings (z, radius); `flat` squashes it front to back, `folds` ripples it."""
    verts, faces = [], []
    for i, (z, r) in enumerate(profile):
        for k in range(sides):
            a = math.tau * k / sides
            rr = r * (1 + folds * math.sin(a * 7 + seed) * (1 - i / max(1, len(profile) - 1)))
            verts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * flat, z))
    for i in range(len(profile) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    faces.append(tuple((len(profile) - 1) * sides + k for k in range(sides)))
    return mesh(verts, faces, material, True)


def mannequin(x, y, floor, colour, scale=1.0, long=True):
    skin = mat((206, 188, 170), 0.45)
    cloth = mat(colour, 0.7)
    s = scale
    for side in (-0.07, 0.07):
        lathe(x + side * s, y, [(floor, 0.035 * s), (floor + 0.45 * s, 0.045 * s), (floor + 0.92 * s, 0.07 * s)], skin)
    hem = 0.42 if long else 0.72
    lathe(x, y, [(floor + hem * s, 0.24 * s if long else 0.17 * s), (floor + 0.75 * s, 0.17 * s),
                 (floor + 1.03 * s, 0.105 * s), (floor + 1.18 * s, 0.135 * s), (floor + 1.34 * s, 0.15 * s),
                 (floor + 1.45 * s, 0.11 * s), (floor + 1.5 * s, 0.045 * s)], cloth, 28, 0.6, 0.1, x * 9)
    lathe(x, y, [(floor + 1.49 * s, 0.035 * s), (floor + 1.58 * s, 0.038 * s), (floor + 1.62 * s, 0.075 * s),
                 (floor + 1.71 * s, 0.085 * s), (floor + 1.79 * s, 0.05 * s)], skin, 20, 0.95)
    for side in (-1, 1):
        lathe(x + side * 0.19 * s, y, [(floor + 0.82 * s, 0.022 * s), (floor + 1.15 * s, 0.03 * s),
                                       (floor + 1.4 * s, 0.042 * s)], skin, 10)


def rail(x0, x1, y, z, floor):
    """A clothes rail with garments on hangers, turned a little to the glass."""
    brass = mat((196, 162, 104), 0.25, metal=1.0)
    box((x0, y - 0.012, z), (x1, y + 0.012, z + 0.024), brass, 0.01)
    for x in (x0, x1 - 0.024):
        box((x, y - 0.012, floor), (x + 0.024, y + 0.012, z), brass, 0.01)
    x = x0 + 0.09
    while x < x1 - 0.09:
        colour = random.choice(CLOTH)
        turn = random.uniform(0.35, 0.8)
        length = random.uniform(0.65, 1.05)
        half, deep = 0.2, 0.035
        c, s = math.cos(turn), math.sin(turn)
        verts, faces, rows = [], [], 10
        for i in range(rows):
            t = i / (rows - 1)
            zz = z - 0.08 - t * length
            w = half * (0.55 + 0.45 * min(1, t * 4)) * (1 + 0.16 * t)
            for k in range(12):
                a = math.tau * k / 12
                u = math.cos(a) * w
                v = math.sin(a) * deep * (1 + 0.35 * math.sin(a * 4 + x * 11) * t)
                verts.append((x + u * c - v * s, y + u * s + v * c, zz))
        for i in range(rows - 1):
            for k in range(12):
                j = (k + 1) % 12
                faces.append((i * 12 + k, (i + 1) * 12 + k, (i + 1) * 12 + j, i * 12 + j))
        faces.append(tuple(range(12)))
        mesh(verts, faces, mat(colour, 0.75), True)
        box((x - 0.006, y - 0.006, z - 0.08), (x + 0.006, y + 0.006, z), brass, 0)
        x += random.uniform(0.1, 0.16)


def shelves(x0, x1, y, floor, levels):
    wood = mat((150, 108, 74), 0.45)
    for i in range(levels):
        z = floor + 0.35 + i * 0.38
        box((x0, y - 0.3, z), (x1, y, z + 0.035), wood)
        x = x0 + 0.05
        while x < x1 - 0.2:
            w = random.uniform(0.12, 0.24)
            colour = random.choice(CLOTH)
            kind = random.random()
            if kind < 0.5:     # a handbag with its handle
                h = random.uniform(0.13, 0.2)
                box((x, y - 0.22, z + 0.035), (x + w, y - 0.1, z + 0.035 + h), mat(colour, 0.35), 0.035)
                for k in range(9):
                    a = math.pi * k / 8
                    px, pz = x + w / 2 - math.cos(a) * w * 0.28, z + 0.03 + h + math.sin(a) * 0.07
                    box((px - 0.009, y - 0.17, pz - 0.009), (px + 0.009, y - 0.152, pz + 0.009), mat(colour, 0.35), 0)
            elif kind < 0.78:  # a pair of shoes
                for dy in (-0.21, -0.13):
                    box((x, y + dy, z + 0.035), (x + w * 0.9, y + dy + 0.06, z + 0.085), mat(colour, 0.3), 0.025)
                    box((x + w * 0.7, y + dy, z + 0.08), (x + w * 0.9, y + dy + 0.06, z + 0.13), mat(colour, 0.3), 0.02)
            else:              # folded clothes
                for k in range(random.randint(2, 4)):
                    box((x, y - 0.24, z + 0.035 + k * 0.035), (x + w, y - 0.04, z + 0.067 + k * 0.035),
                        mat(random.choice(CLOTH), 0.85), 0.012)
            x += w + random.uniform(0.06, 0.14)


def curtain(x0, x1, y, z0, z1, colour):
    verts, faces = [], []
    n = 48
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        yy = y + 0.035 * math.sin(i * 0.9) + 0.015 * math.sin(i * 2.3)
        verts += [(x, yy, z0), (x, yy, z1)]
    for i in range(n):
        faces.append((i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1))
    mesh(verts, faces, mat(colour, 0.9), True)


def lamp(at, power, colour=(255, 208, 150), size=0.25):
    d = bpy.data.lights.new("l", "AREA")
    d.size, d.energy, d.color = size, power, lin(colour)
    o = bpy.data.objects.new("l", d)
    bpy.context.scene.collection.objects.link(o)
    o.location = at


def pendant(x, y, top, drop):
    box((x - 0.004, y - 0.004, top - drop), (x + 0.004, y + 0.004, top), mat((60, 60, 60), 0.4), 0)
    lathe(x, y, [(top - drop - 0.2, 0.05), (top - drop - 0.14, 0.11), (top - drop - 0.06, 0.1), (top - drop, 0.04)],
          mat((255, 222, 170), 0.5, emit=6.0), 20)


def room(W, H, wall, floor_colour, depth=1.9):
    """The walls, floor and ceiling behind a window W x H; the floor just under it."""
    floor, top = -0.12, H + 0.45
    box((-1.7, depth, floor), (W + 1.7, depth + 0.1, top), mat(wall, 0.9), 0)
    box((-1.7, 0.02, floor - 0.1), (W + 1.7, depth, floor), mat(floor_colour, 0.35), 0)
    box((-1.7, 0.02, top), (W + 1.7, depth, top + 0.1), mat((236, 228, 214), 0.9), 0)
    for x in (-1.2, W + 1.1):
        box((x, 0.02, floor), (x + 0.1, depth, top), mat(wall, 0.9), 0)
    return floor, top, depth


def scene_for(name, W, H):
    random.seed(sum(map(ord, name)) * 31)
    kind = name.rstrip("0123456789")
    number = int(name[len(kind):] or 0)
    if kind == "shop":
        floor, top, depth = room(W, H, [(226, 208, 182), (190, 120, 100), (214, 204, 190), (96, 116, 110)][number],
                                 (132, 96, 68))
        if number == 0:
            rail(0.1, W - 0.1, 0.75, floor + 1.45, floor)
            shelves(0.2, W - 0.2, depth - 0.02, floor + 1.2, 1)
        elif number == 1:
            mannequin(0.55, 0.55, floor, (214, 40, 44))
            mannequin(1.35, 0.8, floor, (236, 122, 44), long=False)
            rail(0.2, W - 0.2, 1.45, floor + 1.45, floor)
        elif number == 2:
            shelves(0.05, W - 0.05, depth - 0.02, floor, 5)
            mannequin(1.5, 0.6, floor, (246, 244, 238))
        else:
            rail(0.05, 1.15, 0.9, floor + 1.4, floor)
            mannequin(1.55, 0.6, floor, (232, 150, 160))
            curtain(W - 0.3, W + 0.05, 0.12, floor, top, (228, 220, 204))
        for x in (W * 0.3, W * 0.74):
            pendant(x, 0.9, top, 0.22)
        lamp((W * 0.5, 0.4, top - 0.1), 22, size=1.2)
    elif kind == "room":
        floor, top, depth = room(W, H, [(214, 196, 164), (188, 176, 160), (226, 214, 190), (170, 146, 120)][number],
                                 (110, 84, 62))
        side = [(232, 224, 206), (176, 92, 74), (210, 214, 210), (198, 172, 130)][number]
        curtain(-0.05, 0.42 + 0.12 * number, 0.14, floor, top, side)
        curtain(W - 0.34, W + 0.05, 0.14, floor, top, side)
        if number % 2:        # a blind half down
            for i in range(14):
                z = H - i * 0.055
                box((0.0, 0.08, z - 0.04), (W, 0.1, z), mat((222, 214, 196), 0.7), 0.004)
        box((W * 0.56, depth - 0.45, floor), (W * 0.56 + 0.5, depth - 0.05, floor + 0.75), mat((120, 86, 60), 0.4))
        pendant(W * 0.56 + 0.25, depth - 0.25, floor + 1.55, 0.3)
        box((W * 0.14, depth - 0.02, 0.75), (W * 0.14 + 0.5, depth, 1.45), mat(CLOTH[number * 2], 0.6))
        lamp((W * 0.5, 0.7, top - 0.1), 8, size=0.8)
    elif kind == "display":
        floor, top, depth = room(W, H, [(238, 228, 208), (222, 180, 164)][number], (196, 178, 156))
        box((0.12, 0.25, floor), (W - 0.12, 0.95, floor + 0.55), mat((244, 242, 236), 0.35), 0.02)   # the plinth
        dresses = [((214, 40, 44), (24, 24, 28)), ((238, 214, 190), (44, 92, 150))][number]
        mannequin(0.62, 0.55, floor + 0.55, dresses[0], 1.02)
        mannequin(1.42, 0.68, floor + 0.55, dresses[1], 0.98, long=False)
        rail(0.15, W - 0.15, 1.55, floor + 1.65, floor)
        shelves(0.15, W - 0.15, depth - 0.02, floor + 1.55, 4)
        pendant(W * 0.5, 0.7, top, 0.5)
        lamp((W * 0.5, 0.25, top - 0.3), 26, size=0.7)
        lamp((W * 0.5, 1.4, top - 0.1), 18, size=1.2)
    else:                     # through the door: the hall, a table, the rails going back
        floor, top, depth = room(W, H, (228, 210, 180), (170, 150, 130), 3.4)
        for x in (0.05, W - 0.65):
            rail(x, x + 0.6, 1.4, floor + 1.45, floor)
        box((W * 0.3, 1.9, floor + 0.72), (W * 0.7, 2.4, floor + 0.78), mat((236, 232, 224), 0.15), 0.02)
        box((W * 0.46, 2.1, floor), (W * 0.54, 2.2, floor + 0.72), mat((196, 162, 104), 0.25, metal=1.0))
        lathe(W * 0.5, 2.15, [(floor + 0.78, 0.07), (floor + 0.95, 0.11), (floor + 1.08, 0.05)], mat((60, 90, 70), 0.2))
        shelves(W * 0.2, W * 0.8, depth - 0.02, floor + 0.2, 6)
        for k in range(10):
            a = math.tau * k / 10
            lathe(W * 0.5 + math.cos(a) * 0.24, 1.8 + math.sin(a) * 0.24,
                  [(H - 0.62, 0.012), (H - 0.55, 0.028), (H - 0.5, 0.008)], mat((255, 226, 178), 0.3, emit=12.0), 8)
        box((W * 0.5 - 0.004, 1.796, H - 0.55), (W * 0.5 + 0.004, 1.804, top), mat((196, 162, 104), 0.3, metal=1.0), 0)
        lamp((W * 0.5, 0.8, top - 0.2), 24, size=0.9)
        lamp((W * 0.5, 2.6, top - 0.2), 22, size=1.0)


def render(name, cell):
    _, _, pw, ph, W, H = cell
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    scene = bpy.context.scene
    scene_for(name, W, H)
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.25, 0.27, 1)
    scene.world = world
    cam = bpy.data.cameras.new("c")
    distance = 3.2
    cam.sensor_fit = "VERTICAL"
    cam.angle_y = 2 * math.atan(H / 2 / distance)
    o = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(o)
    o.location = (W / 2, -distance, H / 2)
    o.rotation_euler = (math.pi / 2, 0, 0)
    scene.camera = o
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = pw, ph
    scene.render.filepath = os.path.join(OUT, "cells", name + ".png")
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(os.path.join(OUT, "cells"), exist_ok=True)
    for name, cell in CELLS.items():
        render(name, cell)
    atlas = np.zeros((2048, 2048, 4), dtype=np.float32)
    atlas[..., 3] = 1
    for name, (x, y, pw, ph, _, _) in CELLS.items():
        im = bpy.data.images.load(os.path.join(OUT, "cells", name + ".png"))
        data = np.empty(pw * ph * 4, dtype=np.float32)
        im.pixels.foreach_get(data)
        # Blender's images start at the bottom left
        atlas[2048 - y - ph:2048 - y, x:x + pw] = data.reshape(ph, pw, 4)
    out = bpy.data.images.new("atlas", 2048, 2048, alpha=True)
    out.pixels.foreach_set(atlas.ravel())
    out.filepath_raw = os.path.join(OUT, "interiors.png")
    out.file_format = "PNG"
    out.save()
    print("ATLAS", out.filepath_raw)


if __name__ == "__main__":
    main()
