"""Pictures of the New World Center's exported data, drawn in Blender (Cycles, Metal):
see newworld_blender.py. Called with the triangles by landmark material."""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector

import newworld as NW
from kit import lin
from newworld_blender import SHOTS

scene = bpy.context.scene
W, D = NW.W, NW.D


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
    b.inputs["Roughness"].default_value = {"Stone": 0.5, "Stucco": 0.82, "Ground": 0.9}.get(kind, 0.5)
    base = colour
    if kind == "Ground":
        grass = g.new("ShaderNodeRGB")
        grass.outputs[0].default_value = (0.045, 0.16, 0.03, 1)
        isg = g.math("LESS_THAN", alpha, 0.1)
        mixg = g.new("ShaderNodeMix", data_type="RGBA")
        g.link(isg, mixg.inputs[0])
        g.link(colour, mixg.inputs[6])
        g.link(grass.outputs[0], mixg.inputs[7])
        colour = mixg.outputs[2]
        base = colour
    if kind in ("Stone", "Stucco", "Ground"):
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 7.0
        noise.inputs["Detail"].default_value = 6.0
        mixn = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mixn.inputs[0].default_value = 0.14
        g.link(colour, mixn.inputs[6])
        g.link(noise.outputs["Color"], mixn.inputs[7])
        base = mixn.outputs[2]
    elif kind == "Curtain":
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Specular IOR Level"].default_value = 0.35
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.42, 0.50, 0.58, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            on = g.math("MULTIPLY", on, g.math("GREATER_THAN", alpha, 0.04))
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.66, 0.34, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.82, 0.58, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mix = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mix.inputs[0])
            g.link(warm.outputs[0], mix.inputs[6])
            g.link(cool.outputs[0], mix.inputs[7])
            g.link(mix.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 1.7), b.inputs["Emission Strength"])
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.06
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.70, 0.40, 1)
            g.link(warm.outputs[0], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 3.0), b.inputs["Emission Strength"])
    elif kind == "Enamel":
        b.inputs["Metallic"].default_value = 0.35
        b.inputs["Roughness"].default_value = 0.4
    elif kind == "Neon":
        if night:
            g.link(colour, b.inputs["Emission Color"])
            strength = g.math("ADD", g.math("MULTIPLY", g.math("GREATER_THAN", alpha, 0.75), 6.0), 2.2)
            g.link(strength, b.inputs["Emission Strength"])
        b.inputs["Roughness"].default_value = 0.2
    g.link(base, b.inputs["Base Color"])
    return g.m


def plain(name, c, rough=0.9, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    return m


def mesh_object(name, verts, faces, material):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(material)
    return o


def box_object(name, lo, hi, material):
    v = [(lo[0], lo[1], lo[2]), (hi[0], lo[1], lo[2]), (hi[0], hi[1], lo[2]), (lo[0], hi[1], lo[2]),
         (lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh_object(name, v, f, material)


def palm(x, y, s, yaw, mats, z0=0.0):
    """A coconut-palm stand-in: a leaning trunk and a crown of drooping fronds."""
    rng = random.Random(int(x * 13 + y * 7))
    h = 8.5 * s * 0.55
    lean = rng.uniform(-0.8, 0.8) * s
    ang = math.radians(yaw)
    top = (x + math.cos(ang) * lean, y + math.sin(ang) * lean, z0 + h)
    # trunk: a tapered 5-sided prism
    verts, faces = [], []
    for k in range(5):
        a = 2 * math.pi * k / 5
        verts.append((x + math.cos(a) * 0.16 * s, y + math.sin(a) * 0.16 * s, z0))
    for k in range(5):
        a = 2 * math.pi * k / 5
        verts.append((top[0] + math.cos(a) * 0.09 * s, top[1] + math.sin(a) * 0.09 * s, top[2]))
    for k in range(5):
        j = (k + 1) % 5
        faces.append((k, j, 5 + j, 5 + k))
    mesh_object("trunk", verts, faces, mats["trunk"])
    # fronds: long thin curved quads
    verts, faces = [], []
    n = 11
    for k in range(n):
        a = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
        L = rng.uniform(2.6, 3.4) * s * 0.62
        prev = None
        base = len(verts)
        for t in range(5):
            f = t / 4
            r = L * f
            zz = top[2] + 0.5 * s * math.sin(f * 2.2) - 1.6 * s * f * f
            cx, cy = top[0] + math.cos(a) * r, top[1] + math.sin(a) * r
            wd = 0.5 * s * math.sin(math.pi * (0.15 + 0.85 * f)) * 0.7
            nx, ny = -math.sin(a), math.cos(a)
            verts.append((cx + nx * wd, cy + ny * wd, zz))
            verts.append((cx - nx * wd, cy - ny * wd, zz))
        for t in range(4):
            i0 = base + t * 2
            faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
    mesh_object("fronds", verts, faces, mats["leaf"])


def picture_scene(data, night, sun_dir):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # ground, the streets (south x < -9, north x > 98, east y < -52 is Washington Avenue), the garage behind
    gmat = plain("ground", (0.36, 0.36, 0.35))
    mesh_object("ground", [(-600, -600, -0.06), (600, -600, -0.06), (600, 600, -0.06), (-600, 600, -0.06)], [(0, 1, 2, 3)], gmat)
    road = plain("road", (0.05, 0.05, 0.052))
    for (x0, x1, y0, y1) in ((-600, -9.0, -600, 600), (99.0, 112.0, -600, 600)):
        mesh_object("road", [(x0, y0, -0.02), (x1, y0, -0.02), (x1, y1, -0.02), (x0, y1, -0.02)], [(0, 1, 2, 3)], road)
    garage = plain("garage", (0.62, 0.61, 0.58), 0.8)
    box_object("garage", (0.0, D + 13.0, 0.0), (W, D + 40.0, 17.0), garage)
    for i, (x0, x1, h) in enumerate(((-120, -26, 14), (-26, -12, 9), (112, 200, 22))):
        box_object("ctx%d" % i, (x0, -20.0, 0.0), (x1, 60.0, h), plain("ctx", (0.7, 0.68, 0.64), 0.85))
    mats = {"trunk": plain("trunk", (0.30, 0.25, 0.20), 0.9), "leaf": plain("leaf", (0.07, 0.20, 0.06), 0.7)}
    for x, y, s, yaw in NW.palms():
        palm(x, y, s, yaw, mats)
    rng = random.Random(9)
    for _ in range(7):
        palm(rng.uniform(52.0, 72.0), rng.uniform(19.0, 38.0), rng.uniform(1.2, 1.7), rng.uniform(0, 360), mats, NW.NORTH_ROOF)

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
        sd = Vector(sun_dir).normalized()
        elev = math.asin(sd.z)
        sky.sun_elevation = elev
        sky.sun_rotation = math.atan2(-sd.x, -sd.y) + math.pi
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.2, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = (-sd).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in NW.lights():
            colour = L["colour"]
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.22, lin(colour)
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = L["lumens"] * 0.12, lin(colour)
                d.shadow_soft_size = 0.3
                o = bpy.data.objects.new("p", d)
                scene.collection.objects.link(o)
                o.location = L["at"]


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
    scene.view_settings.exposure = -1.0 if scene.world.node_tree.nodes.get("Sky Texture") else 0.0
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


# The frame: x north, y west (east = -y). Morning sun from the east-south-east, 38 degrees up.
SUN = (-0.45, -0.80, 0.62)
VIEWS = {
    "day": ((W / 2 + 4, -105.0, 11.0), (W / 2 - 4, 0.0, 12.5), 40, (1600, 1000)),
    "street": ((-14.0, -27.0, 1.8), (46.0, 0.0, 12.0), 70, (1500, 1000)),
    "street2": ((98.0, -24.0, 1.8), (44.0, 0.0, 10.0), 70, (1500, 1000)),
    "threequarter": ((-70.0, -85.0, 30.0), (34.0, 6.0, 11.0), 40, (1500, 1000)),
    "aerial": ((60.0, -70.0, 90.0), (44.0, 10.0, 12.0), 46, (1500, 1000)),
    "close": ((40.0, -20.0, 1.8), (40.0, 0.0, 9.0), 66, (1500, 1000)),
    "wall": ((74.0, -38.0, 2.0), (74.0, 0.0, 10.0), 54, (1500, 1000)),
    "back": ((50.0, 110.0, 30.0), (46.0, 20.0, 14.0), 40, (1500, 1000)),
    # the Commons panorama "Miami New World Center", from the south-east of the front
    "match": ((-8.0, -70.0, 1.7), (46.0, 0.0, 12.5), 36, (1772, 719)),
}


def run(data, wanted):
    os.makedirs(SHOTS, exist_ok=True)
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    samples = 48
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, SUN)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False, SUN)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "newworld.blend"))
