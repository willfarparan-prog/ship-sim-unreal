"""Export the approved Clevelander Blender scenes to the landmark build inputs."""

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clevelander as site

OUT = site.OUTPUT_DIR
TEXTURES = OUT / 'unreal_textures'
TEXTURES.mkdir(exist_ok=True)
slots, images, pieces = {}, {}, defaultdict(list)


def source(socket):
    return socket.links[0].from_node if socket.is_linked else None


def packed(tex, kind):
    image = tex.image
    name = Path(image.filepath).stem
    item = images.get(name)
    if item is None:
        if not image.packed_file:
            raise ValueError(f'Unpacked texture {image.name}')
        filename = name + Path(image.filepath).suffix.lower()
        (TEXTURES / filename).write_bytes(image.packed_file.data)
        item = images[name] = dict(file=filename, kind=kind,
                                   flip_green=kind == 'N' and '_dx_' not in name,
                                   clamp=tex.extension == 'EXTEND')
    if item['kind'] != kind:
        raise ValueError(f'Conflicting texture roles for {name}')
    return name


def profile(mat, night):
    number = int(mat.name.split(' · ', 1)[0])
    role = 'Neon' if 28 <= number <= 33 else 'Glass' if number in (9, 10, 23, 39) else ''
    # Four distinct room-backdrop materials share the numeric label.
    key = f'Clev{number:02d}' + (mat.name[-1] if number == 39 else '')
    if key in slots:
        return key, slots[key]
    p = mat.node_tree.nodes['Principled BSDF']
    q = dict(label=mat.name, base=list(p.inputs['Base Color'].default_value[:3]),
             roughness=p.inputs['Roughness'].default_value, metal=p.inputs['Metallic'].default_value,
             role=role, plant=number in (25, 26), uv='MetricUV', scale=1)
    sampled = []

    def add(field, tex, texture_kind):
        q[field] = packed(tex, texture_kind)
        if field != 'weather':
            sampled.append(tex)

    base = source(p.inputs['Base Color'])
    if base and base.type == 'MIX_RGB':
        if source(base.inputs[2]):
            add('weather', source(base.inputs[2]), 'M')
            base = source(base.inputs[1])
        add('color', source(base.inputs[1]), 'C')
        q['base'] = list(base.inputs[2].default_value[:3])
    elif base:
        add('color', base, 'C')
        q['base'] = [1, 1, 1]
    rough = source(p.inputs['Roughness'])
    if rough:
        add('rough_map', source(rough.inputs[0]) if rough.type == 'SEPARATE_COLOR' else rough, 'M')
        q['rough_channel'] = 'G' if rough.type == 'SEPARATE_COLOR' else 'R'
    norm = source(p.inputs['Normal'])
    if norm:
        add('normal', next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'
                           and ('normal' in n.image.name.lower() or '_nor_dx_' in n.image.name)), 'N')
        q['normal_strength'] = norm.inputs['Strength'].default_value
    schemes = set()
    for tex in sampled:
        coords = source(tex.inputs['Vector'])
        scale = 1
        if coords.type == 'VECT_MATH':
            scale = coords.inputs['Scale'].default_value
            coords = source(coords.inputs[0])
        schemes.add((coords.uv_map, scale))
    if len(schemes) > 1:
        raise ValueError(f'Incompatible texture coordinates on {mat.name}: {schemes}')
    if schemes:
        q['uv'], q['scale'] = schemes.pop()

    if number in (9, 10):
        # Nanite does not use the Cycles transmissive window volumes. Use
        # reflective tinted panes with a sparse, per-room warm light mask.
        q['glow'] = [.17, .093, .042]
        q['room_mask'] = True
        q['metal'] = .23 if number == 9 else .06
    elif night is not None:
        npbr = night.node_tree.nodes['Principled BSDF']
        strength = npbr.inputs['Emission Strength'].default_value
        if strength > 0:
            q['glow'] = [strength * v for v in npbr.inputs['Emission Color'].default_value[:3]]
    slots[key] = q
    return key, q


def bulk(seq, attr, width=1, dtype=np.float32):
    out = np.empty(len(seq) * width, dtype=dtype)
    seq.foreach_get(attr, out)
    return out if width == 1 else out.reshape(-1, width)


def uv(mesh, name, scale=1):
    layer = mesh.uv_layers.get(name)
    if layer is None and mesh.uv_layers.active:
        layer = mesh.uv_layers.active
    coords = bulk(layer.uv, 'vector', 2) * scale if layer else np.zeros((len(mesh.loops), 2), np.float32)
    coords[:, 1] = 1 - coords[:, 1]
    return coords


def room_light(p):
    x, y, z = p.reshape(-1, 3, 3).mean(1).T
    mask = np.full(len(x), .015, dtype=np.float32)
    floors = [((lo + hi) / 2) for lo, hi in site.WINDOW_ROWS]
    centres = lambda pairs: [(lo + hi) / 2 for lo, hi in pairs]
    nearest = lambda v, values: np.argmin(np.abs(v[:, None] - np.array(values)), axis=1)
    # The boundaries between nearest bay centres lie in the solid masonry.
    # Keep whole windows lit instead of splitting panes at a random UV grid.
    sides = (
        ((x > 0.5) & (x < site.W) & (np.abs(y - .154) < .021),
         x, centres(site.FRONT_BAYS), floors, 0),
        ((np.abs(x - .154) < .021) & (y > .5),
         y, centres(site.SIDE_BAYS), floors, 3),
        ((np.abs(x - (site.W - .154)) < .021) & (y > .5),
         y, np.arange(9.75, 34, 6), floors, 6),
        ((x < 0) & (np.abs(y - (site.REAR_FRONT + .154)) < .021),
         x, np.arange(-27.65, 1, 2.6), [1.9, 5.18, 8.25], 9),
    )
    for g, across, bays, levels, seed in sides:
        u = nearest(across[g], bays)
        v = nearest(z[g], levels)
        mask[g] = np.where((u * 7 + v * 11 + seed) % 13 < 3, .85, .015)
    return np.repeat(mask, 3)


def add_piece(key, q, p, n, u, weather=None, windows=False):
    c = np.ones((len(p), 4), dtype=np.float32)
    if q.get('room_mask'):
        c[:, 3] = room_light(p) if windows else 0
    pieces[key].append((p, n, u, c, weather))


day = bpy.data.scenes['Clevelander · DAY']
night = bpy.data.scenes['Clevelander · NIGHT']
bpy.context.window.scene = day
deps = bpy.context.evaluated_depsgraph_get()
night_mats = {slot.material.name.rsplit('.', 1)[0]: slot.material
              for ob in night.objects for slot in ob.material_slots if slot.material}
concrete = bpy.data.materials['19 · sidewalk concrete']
for obj in sorted(day.objects, key=lambda v: v.name):
    if obj.type not in {'MESH', 'FONT', 'CURVE'} or obj.hide_render:
        continue
    groups = [group.name for group in obj.users_collection]
    if any(group.startswith('13 ·') for group in groups):
        continue
    pavement = any(group.startswith('12 ·') for group in groups)
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
    try:
        if not mesh or not mesh.polygons:
            continue
        mesh.calc_loop_triangles()
        vi = bulk(mesh.loops, 'vertex_index', dtype=np.int32)
        li = bulk(mesh.loop_triangles, 'loops', 3, np.int32)
        ids = bulk(mesh.loop_triangles, 'material_index', dtype=np.int32)
        mat4 = np.array(evaluated.matrix_world, np.float32)
        pos = bulk(mesh.vertices, 'co', 3) @ mat4[:3, :3].T + mat4[:3, 3]
        normal = bulk(mesh.corner_normals, 'vector', 3) @ np.linalg.inv(mat4[:3, :3])
        for i in np.unique(ids):
            mat = mesh.materials[int(i)]
            # Only preserve the courtyard paving and the pool/patio coping from
            # the review context. ShipRoads provides the live carriageway.
            if pavement and not mat.name.startswith(('17 ·', '18 ·', '20 ·')):
                continue
            local = li[ids == i]
            xyz = pos[vi[local]]
            keep = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1) > 1e-9
            ix = local[keep].reshape(-1)
            if not len(ix):
                continue
            key, q = profile(mat, night_mats.get(mat.name))
            add_piece(key, q, pos[vi[ix]], normal[ix], uv(mesh, q['uv'], q['scale'])[ix],
                      uv(mesh, 'WeatherUV')[ix] if 'weather' in q else None,
                      windows=any(group.startswith('02 ·') for group in groups))
    finally:
        evaluated.to_mesh_clear()

# Tie the entrance slabs to the existing outer sidewalk edge. In the hotel's
# frame the encoded Ocean Drive centreline is y ≈ -11.575 + .0763 * x.
# 2.25 m kerb, 0.60 m verge and 3 m walk leave this narrow tapered apron.
first, last = -32.0, site.W + .14
edge = lambda x: -5.84 + .0763 * x
p = np.array([(first,edge(first),.032),(last,edge(last),.032),(last,0,.05),
              (first,edge(first),.032),(last,0,.05),(first,0,.05)], np.float32)
key, q = profile(concrete, None)
u = p[:, :2].copy() * q['scale']
u[:, 1] = 1 - u[:, 1]
add_piece(key, q, p, np.tile([0., 0., 1.], (6, 1)), u)

result = {}
for key, buffers in pieces.items():
    for i, suffix in enumerate(('_P', '_N', '_U', '_C', '_V')):
        if buffers[0][i] is not None:
            value = np.concatenate([b[i] for b in buffers])
            if not np.isfinite(value).all():
                raise ValueError(f'Invalid corner data on {key}')
            result[key + suffix] = value

# Blender's area powers are radiometric; UE's practical lights are in lumens.
# Retune by fixture type, not a global multiplier. Exclude backdrop fill lights.
fixtures = (
    ('South purple', 5.5, 10), ('Front rose', 4.5, 9),
    ('Canopy warm', 10, 6), ('Sign spill', 9, 4),
    ('Pool submerged', 8, 7), ('Patio soft', 6, 16),
    ('Palm crowns', 2, 17), ('High facade', 1.3, 18),
    ('High front', 1.15, 16), ('Saucer warm', 5.8, 7),
    ('Saucer violet', 10, 6), ('Palm uplight', 6, 8),
)
lights = []
for obj in sorted(night.objects, key=lambda v: v.name):
    if obj.type != 'LIGHT' or obj.data.type != 'AREA':
        continue
    row = next((f for f in fixtures if obj.name.startswith(f[0])), None)
    if not row or obj.data.energy <= 0:
        continue
    _, factor, reach = row
    light = obj.data
    # Review lamps are unparented; read their saved local rotation rather
    # than matrix_world, which is stale in the inactive Night scene.
    direction = -obj.rotation_euler.to_matrix().col[2].normalized()
    to_srgb = lambda v: round(255 * (12.92*v if v < .0031308 else 1.055*v**(1/2.4)-.055))
    lights.append(dict(kind='rect', at=list(obj.location), aim=list(direction),
                       width=light.size, height=light.size_y, lumens=round(light.energy * factor),
                       colour=[to_srgb(v) for v in light.color], reach=reach))
np.savez_compressed(OUT / 'clevelander_geo.npz', **result)
(OUT / 'unreal_materials.json').write_text(json.dumps(dict(slots=slots, textures=images, lights=lights), indent=2))
print(f'CLEVELANDER EXPORT: {sum(len(result[m+"_P"])//3 for m in slots):,} triangles, '
      f'{len(slots)} materials, {len(images)} maps, {len(lights)} lights')
