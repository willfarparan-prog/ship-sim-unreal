"""Unreal-side material bridge for the packed Casa Casuarina Blender scene.

Called by setup.py's landmarks step. This does not rebuild shared materials.
"""
import json
import os
import re

import unreal


def install(project, assets, library, mel, nav_import, nav_texture, node, link, wire, custom, log):
    folder='/Game/Landmarks/CasaCasuarina'
    work=os.path.join(project,'Saved','Landmarks','casa_casuarina')
    source=os.path.join(project,'Tools','landmarks','models','SM_CasaCasuarina.glb')
    with open(os.path.join(work,'unreal_materials.json')) as f:
        data=json.load(f)
    textures={}
    ctype=unreal.CustomMaterialOutputType
    mp=unreal.MaterialProperty

    def load_texture(name):
        if name in textures:
            return textures[name]
        item=next(q for q in data['textures'] if q['name']==name)
        path=os.path.join(work,'unreal_textures',name+'.png')
        tex=nav_texture(path,folder,item['kind'])
        if item['flip_green']:
            tex.set_editor_property('flip_green_channel',True)
        if item['clamp']:
            tex.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP)
            tex.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
        library.save_asset(folder+'/'+name)
        textures[name]=tex
        return tex

    samplers={'C':unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
              'M':unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
              'N':unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL}

    def make_material(slot,p):
        name='M_'+slot+p.get('role','')
        path=folder+'/'+name
        if library.does_asset_exist(path):
            m=library.load_asset(path)
            mel.delete_all_material_expressions(m)
        else:
            m=assets.create_asset(name,folder,unreal.Material,unreal.MaterialFactoryNew())
        if not m:
            raise RuntimeError('Could not create '+path)
        m.set_editor_property('two_sided',True)
        m.set_editor_property('used_with_nanite',True)
        if p.get('plant'):
            m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

        def sample(key,kind,y):
            return node(m,unreal.MaterialExpressionTextureSample,-1000,y,
                        texture=load_texture(key),sampler_type=samplers[kind])

        def scalar(value,y):
            return node(m,unreal.MaterialExpressionConstant,-700,y,r=value)

        def color(rgb,y):
            return node(m,unreal.MaterialExpressionConstant3Vector,-1000,y,constant=unreal.LinearColor(*rgb,1))

        def mul(a,b,y,ao='',bo=''):
            e=node(m,unreal.MaterialExpressionMultiply,-400,y)
            link(a,e,'A',ao)
            link(b,e,'B',bo)
            return e

        base=color(p['base'],0)
        base_out=''
        samples={}
        if p.get('color'):
            bc=samples[p['color']]=sample(p['color'],'C',120)
            base=mul(base,bc,0,'','RGB')
        if p.get('weather'):
            coords=node(m,unreal.MaterialExpressionTextureCoordinate,-1300,260)
            uv=custom(m,-1070,260,'Preserve Blender weather atlas UV',
                      'return float2(UV.x * %.9f, 1.0 - (1.0 - UV.y) * %.9f);'%
                      (2/(65.2*.3048),2/11.5),[('UV',coords)],ctype.CMOT_FLOAT2)
            weather=sample(p['weather'],'C',410)
            link(uv,weather,'UVs')
            base=mul(base,weather,300,base_out,'RGB')
            base_out=''
        wire(base,base_out,mp.MP_BASE_COLOR)

        if p.get('rough_map'):
            key=p['rough_map']
            channel='A' if p['rough_channel']=='Alpha' else 'R'
            rough=samples.get(key) or sample(key,'M',580)
            wire(rough,channel,mp.MP_ROUGHNESS)
        else:
            wire(scalar(p['roughness'],580),'',mp.MP_ROUGHNESS)
        wire(scalar(p['metallic'],680),'',mp.MP_METALLIC)
        if p.get('normal'):
            tex=sample(p['normal'],'N',760)
            normal=custom(m,-450,760,'Blender normal strength',
                          'return normalize(float3(N.xy * %.6f, N.z));'%p['normal_strength'],
                          [('N',(tex,'RGB'))],ctype.CMOT_FLOAT3)
            wire(normal,'',mp.MP_NORMAL)
        if p.get('plant'):
            translucency=mul(base,scalar(.52,890),890,base_out)
            wire(translucency,'',mp.MP_SUBSURFACE_COLOR)
        if p.get('glow'):
            glow=node(m,unreal.MaterialExpressionScalarParameter,-700,960,
                      parameter_name='Glow',default_value=0.)
            emitter=mul(color(p['glow'],960),glow,960)
            wire(emitter,'',mp.MP_EMISSIVE_COLOR)
        mel.recompile_material(m)
        library.save_asset(path)
        return m

    name='SM_CasaCasuarina'
    final='/Game/Landmarks/'+name
    mesh=nav_import(source,final,True)
    if not mesh:
        raise RuntimeError('Casa Casuarina static mesh import failed')
    settings=mesh.get_editor_property('nanite_settings')
    settings.set_editor_property('shape_preservation',unreal.NaniteShapePreservation.PRESERVE_AREA)
    mesh.set_editor_property('nanite_settings',settings)
    seen=set()
    for i,s in enumerate(mesh.get_editor_property('static_materials')):
        slot_name=str(s.get_editor_property('material_slot_name'))
        match=re.search(r'Casa[0-9]{2}',slot_name)
        if not match or match[0] not in data['slots']:
            raise RuntimeError('Unrecognized Casa Casuarina material slot: '+slot_name)
        key=match[0]
        mesh.set_material(i,make_material(key,data['slots'][key]))
        seen.add(key)
    if seen!=set(data['slots']):
        raise RuntimeError('Missing Casa Casuarina slots: '+str(set(data['slots'])-seen))
    library.save_asset(final)
    box=mesh.get_bounding_box()
    log('%s imported: %d triangles, %d materials, %d textures, bounds %s..%s'%
        (name,mesh.get_num_triangles(0),len(seen),len(textures),box.min,box.max))
