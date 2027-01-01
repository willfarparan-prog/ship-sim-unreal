"""Install the Clevelander's own Unreal materials without rebuilding shared assets."""

import json
import os
import re

import unreal


def install(project, assets, library, mel, nav_import, nav_texture, node, link, wire, custom, log):
    work = os.path.join(project, 'Saved', 'Landmarks', 'clevelander')
    folder = '/Game/Landmarks/Clevelander'
    final = '/Game/Landmarks/SM_Clevelander'
    source = os.path.join(project, 'Tools', 'landmarks', 'models', 'SM_Clevelander.glb')
    with open(os.path.join(work, 'unreal_materials.json')) as f:
        data = json.load(f)
    textures = {}
    prop = unreal.MaterialProperty
    samplers = {'C': unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
                'M': unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
                'N': unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL}

    def tex(key):
        if key not in textures:
            info = data['textures'][key]
            texture = nav_texture(os.path.join(work, 'unreal_textures', info['file']), folder, info['kind'])
            if info['flip_green']:
                texture.set_editor_property('flip_green_channel', True)
            if info['clamp']:
                texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
                texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
            library.save_asset(folder + '/' + key)
            textures[key] = texture
        return textures[key]

    def material(slot, spec):
        name = 'M_' + slot + spec['role']
        path = folder + '/' + name
        if library.does_asset_exist(path):
            mat = library.load_asset(path)
            mel.delete_all_material_expressions(mat)
        else:
            mat = assets.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        if not mat:
            raise RuntimeError('Could not create ' + path)
        mat.set_editor_property('two_sided', True)
        mat.set_editor_property('used_with_nanite', True)
        if spec['plant']:
            mat.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

        def color(values, y):
            return node(mat, unreal.MaterialExpressionConstant3Vector, -950, y,
                        constant=unreal.LinearColor(*values, 1.))

        def scalar(value, y):
            return node(mat, unreal.MaterialExpressionConstant, -650, y, r=value)

        def sample(key, y, index=0):
            expression = node(mat, unreal.MaterialExpressionTextureSample, -950, y, texture=tex(key),
                              sampler_type=samplers[data['textures'][key]['kind']])
            if index:
                coords = node(mat, unreal.MaterialExpressionTextureCoordinate, -1200, y, coordinate_index=index)
                link(coords, expression, 'UVs')
            return expression

        def mul(a, b, y, ao='', bo=''):
            result = node(mat, unreal.MaterialExpressionMultiply, -400, y)
            link(a, result, 'A', ao)
            link(b, result, 'B', bo)
            return result

        base = color(spec['base'], 0)
        if 'color' in spec:
            base = mul(base, sample(spec['color'], 100), 100, bo='RGB')
        if 'weather' in spec:
            base = mul(base, sample(spec['weather'], 300, 1), 300, bo='R')
        wire(base, '', prop.MP_BASE_COLOR)
        if 'rough_map' in spec:
            wire(sample(spec['rough_map'], 450), spec['rough_channel'], prop.MP_ROUGHNESS)
        else:
            wire(scalar(spec['roughness'], 450), '', prop.MP_ROUGHNESS)
        wire(scalar(spec['metal'], 570), '', prop.MP_METALLIC)
        if 'normal' in spec:
            nmap = sample(spec['normal'], 700)
            nrm = custom(mat, -430, 700, 'Match Blender tangent normal strength',
                         'return normalize(lerp(float3(0,0,1), N, %.6f));' % spec['normal_strength'],
                         [('N', (nmap, 'RGB'))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            wire(nrm, '', prop.MP_NORMAL)
        if spec['plant']:
            wire(mul(base, scalar(.55, 900), 900), '', prop.MP_SUBSURFACE_COLOR)
        if 'glow' in spec:
            gain = node(mat, unreal.MaterialExpressionScalarParameter, -700, 1010,
                        parameter_name='Glow', default_value=0.)
            emit = mul(color(spec['glow'], 1010), gain, 1010)
            if spec.get('room_mask'):
                vc = node(mat, unreal.MaterialExpressionVertexColor, -950, 1180)
                emit = mul(emit, vc, 1160, bo='A')
            wire(emit, '', prop.MP_EMISSIVE_COLOR)
        mel.recompile_material(mat)
        library.save_asset(path)
        return mat

    mesh = nav_import(source, final, True)
    if not mesh:
        raise RuntimeError('Clevelander static mesh import failed')
    seen = set()
    for index, slot in enumerate(mesh.get_editor_property('static_materials')):
        name = str(slot.get_editor_property('material_slot_name'))
        match = re.search(r'Clev(?:39[0-3]|[0-9]{2})', name)
        if not match or match[0] not in data['slots']:
            raise RuntimeError('Unrecognized Clevelander material slot: ' + name)
        key = match[0]
        mesh.set_material(index, material(key, data['slots'][key]))
        seen.add(key)
    missing = set(data['slots']) - seen
    if missing:
        raise RuntimeError('Missing Clevelander material slots: ' + ', '.join(sorted(missing)))
    library.save_asset(final)
    bounds = mesh.get_bounding_box()
    log('landmark SM_Clevelander: %d triangles, %d material slots, %d packed maps; bounds %s to %s' %
        (mesh.get_num_triangles(0), len(seen), len(textures), bounds.min, bounds.max))
