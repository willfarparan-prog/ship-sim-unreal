"""Pictures of Panorama Tower's exported data, drawn in Blender (Cycles, Metal):
see panorama_blender.py. Called with the triangles by landmark material."""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import panorama as PT
from kit import lin
from panorama_blender import SHOTS, triangulate, area

scene = bpy.context.scene
OWN = {676817045, 918579004, 13333747}


def srgb_lin(c):
    return tuple(lin(c))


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
    b.inputs["Roughness"].default_value = {"Stone": 0.5, "Stucco": 0.85, "Ground": 0.9}.get(kind, 0.5)
    base = colour
    if kind in ("Stone", "Stucco"):
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 6.0
        mixn = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mixn.inputs[0].default_value = 0.25
        g.link(colour, mixn.inputs[6])
        g.link(noise.outputs["Color"], mixn.inputs[7])
        base = mixn.outputs[2]
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Curtain":
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = 0.05
        b.inputs["Specular IOR Level"].default_value = 0.18
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.16, 0.20, 0.34, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            on = g.math("MULTIPLY", on, g.math("GREATER_THAN", alpha, 0.04))
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.62, 0.30, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.82, 0.58, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mix = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mix.inputs[0])
            g.link(warm.outputs[0], mix.inputs[6])
            g.link(cool.outputs[0], mix.inputs[7])
            g.link(mix.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.4), b.inputs["Emission Strength"])
    elif kind == "Enamel":
        b.inputs["Metallic"].default_value = 0.2
        b.inputs["Roughness"].default_value = 0.4
    elif kind == "Neon":
        if night:
            g.link(colour, b.inputs["Emission Color"])
            strength = g.math("ADD", g.math("MULTIPLY", g.math("GREATER_THAN", alpha, 0.75), 7.0), 3.0)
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


def neighbours():
    path = os.path.join(SHOTS, "site_osm.json")
    if not os.path.exists(path):
        return
    data = json.load(open(path))
    mat = plain("context", (0.34, 0.34, 0.33), 0.85)
    glass = plain("contextglass", (0.10, 0.14, 0.20), 0.1)
    for b in data["buildings"]:
        if b["id"] in OWN or "building:part" in b["tags"] and not b["tags"].get("height"):
            continue
        xy = np.array(b["xy"])
        if len(xy) < 3:
            continue
        if area(xy) < 0:
            xy = xy[::-1]
        t = b["tags"]
        h = None
        try:
            h = float((str(t.get("height", "")).split() or ["x"])[0])
        except ValueError:
            pass
        if h is None:
            lv = t.get("building:levels")
            h = float(lv) * 3.3 if lv else 24.0
        # keep the context away from the tower's own footprint
        if any(abs(p[0] - 30) < 60 and abs(p[1] - 15) < 40 for p in xy) and h > 60:
            continue
        verts, faces = [], []
        n = len(xy)
        for p in xy:
            verts.append((p[0], p[1], 0.0))
        for p in xy:
            verts.append((p[0], p[1], h))
        for a, bb, c in triangulate(xy):
            faces.append((n + a, n + bb, n + c))
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
        mesh_object("b%d" % b["id"], verts, faces, glass if h > 70 else mat)


def picture_scene(data, night, enu):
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
    # ground, the bay to the east (-y), roads
    mesh_object("ground", [(-1500, -1500, -0.05), (1500, -1500, -0.05), (1500, 1500, -0.05), (-1500, 1500, -0.05)],
                [(0, 1, 2, 3)], plain("ground", (0.12, 0.12, 0.115)))
    mesh_object("water", [(-1500, -1500, -0.02), (1500, -1500, -0.02), (1500, -230, -0.02), (-1500, -230, -0.02)],
                [(0, 1, 2, 3)], plain("water", (0.02, 0.07, 0.10), 0.12))
    mesh_object("road", [(-1500, -62, -0.03), (1500, -62, -0.03), (1500, -48, -0.03), (-1500, -48, -0.03)],
                [(0, 1, 2, 3)], plain("road", (0.04, 0.04, 0.042)))
    neighbours()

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
        # the sun in the south-east in the morning, 42 degrees up
        sd = enu(0.55, -0.62, 0.0)
        sd /= np.linalg.norm(sd)
        up = 0.67
        look = Vector((sd[0], sd[1], 0.0)).normalized() * math.cos(math.radians(42)) + Vector((0, 0, math.sin(math.radians(42))))
        sky.sun_elevation = math.radians(42)
        # Blender's sky: rotation 0 puts the sun on -y?  take it from the vector
        sky.sun_rotation = math.atan2(-look.x, -look.y) + math.pi
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.0, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = (-look).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.012, 0.016, 0.045, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in PT.lights():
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
    scene.view_settings.exposure = -1.0
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


VIEWS = {
    "day": ((30.0, -520.0, 230.0), (28.0, 0.0, 120.0), 34, (1200, 1500)),
    "street": ((-30.0, -57.0, 8.0), (30.0, 10.0, 110.0), 70, (1200, 1500)),
    "street2": ((100.0, -56.0, 2.0), (30.0, 10.0, 110.0), 70, (1200, 1500)),
    "south": ((-110.0, -150.0, 2.0), (28.0, 10.0, 105.0), 62, (1200, 1500)),
    "aerial": ((-230.0, 260.0, 250.0), (30.0, 10.0, 105.0), 36, (1500, 1200)),
    "crown": ((-70.0, -110.0, 262.0), (30.0, 10.0, 238.0), 44, (1500, 1000)),
    "base": ((-30.0, -140.0, 4.0), (22.0, -20.0, 28.0), 66, (1500, 1000)),
    "north": ((240.0, -60.0, 3.0), (30.0, 12.0, 110.0), 64, (1200, 1500)),
    "mid": ((30.0, -150.0, 150.0), (30.0, 0.0, 142.0), 40, (1500, 1000)),
}


def run(data, wanted, enu):
    c = np.array([30.0, 16.0])
    for k, (e, n) in {"matchSW": (-0.72, -0.69), "matchE": (0.95, 0.1), "matchNW": (-0.7, 0.7)}.items():
        v = enu(e, n)
        VIEWS[k] = ((c[0] + 470 * v[0], c[1] + 470 * v[1], 175.0), (30.0, 16.0, 128.0), 19, (735, 1340))
    os.makedirs(SHOTS, exist_ok=True)
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    samples = 48
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, enu)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False, enu)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "panorama.blend"))
