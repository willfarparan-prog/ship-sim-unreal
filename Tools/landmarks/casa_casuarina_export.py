"""Extract the evaluated Casa blend for the ShipSim landmark pipeline.

Run inside Blender with the saved, approved scene loaded. Export uses its
actual UVs, packed textures, bevels, glazing, and leaf geometry.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

project=Path(__file__).resolve().parents[2]
out=project/'Saved/Landmarks/casa_casuarina'
texture_dir=out/'unreal_textures'
texture_dir.mkdir(exist_ok=True)

# The review set includes an extra road and sidewalk beyond the actual lot.
# In game those belong to ShipRoads. Keep the house, steps and site landscaping.
context=('Ocean Drive red sidewalk','Asphalt street context','Concrete kerb',
         'Yellow curb paint','Sidewalk expansion joints')
images={}
slots={}
spec={}
pieces=defaultdict(list)


def texture(tex_node):
    im=tex_node.image
    if im.name not in images:
        base=Path(bpy.path.abspath(im.filepath)).stem or im.name
        name=re.sub(r'[^A-Za-z0-9_]','_',base)
        kind='N' if name.endswith('_N') else 'M' if name.endswith('_R') else 'C'
        target=texture_dir/(name+'.png')
        if im.packed_file:
            target.write_bytes(im.packed_file.data)
        else:
            raise RuntimeError('Unpacked Casa material image: '+im.name)
        images[im.name]={'name':name,'kind':kind,
                         'flip_green':kind=='N' and not name.startswith('T_'),
                         'clamp':tex_node.extension=='EXTEND'}
    return images[im.name]['name']


def follow(socket):
    return socket.links[0].from_node if socket and socket.is_linked else None


def slot(mat):
    if mat.name in slots:
        return slots[mat.name]
    name='Casa%02d'%len(slots)
    slots[mat.name]=name
    p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    base=p.inputs['Base Color']
    profile={'label':mat.name,'base':list(base.default_value[:3]),
             'roughness':p.inputs['Roughness'].default_value,
             'metallic':p.inputs['Metallic'].default_value}
    top=follow(base)
    if top and top.type=='MIX_RGB':
        tex=follow(top.inputs[1])
        if tex and tex.type=='MIX_RGB':
            profile['weather']=texture(follow(top.inputs[2]))
            top=tex
            tex=follow(top.inputs[1])
        profile['base']=list(top.inputs[2].default_value[:3])
        profile['color']=texture(tex)
    rn=follow(p.inputs['Roughness'])
    if rn and rn.type=='TEX_IMAGE':
        profile['rough_map']=texture(rn)
        profile['rough_channel']=p.inputs['Roughness'].links[0].from_socket.name
    nm=follow(p.inputs['Normal'])
    if nm:
        tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image.name.split('.')[0].endswith('_N'))
        profile['normal']=texture(tex)
        profile['normal_strength']=nm.inputs['Strength'].default_value
    if mat.name=='Warm fairy bulbs':
        profile['glow']=[v*9 for v in p.inputs['Emission Color'].default_value[:3]]
        profile['role']='Neon'
    elif mat.name=='Occupied rooms behind blue grey glazing':
        profile['glow']=[.6,.33,.105]
        profile['role']='Glass'
    if mat.name.startswith('Casa palm') or mat.name.startswith('Palm leaf'):
        profile['plant']=True
    spec[name]=profile
    return name


def get(sequence, prop, n=1, dtype=np.float32):
    a=np.empty(len(sequence)*n,dtype=dtype)
    sequence.foreach_get(prop,a)
    return a.reshape(-1,n) if n!=1 else a


scene=bpy.context.scene
deps=bpy.context.evaluated_depsgraph_get()
for obj in sorted(scene.objects,key=lambda a:a.name):
    if obj.type not in ('MESH','FONT','CURVE') or obj.hide_render or obj.name.startswith(context):
        continue
    ob=obj.evaluated_get(deps)
    m=ob.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
    try:
        if not m or not m.polygons:
            continue
        m.calc_loop_triangles()
        vi=get(m.loops,'vertex_index',dtype=np.int32)
        li=get(m.loop_triangles,'loops',n=3,dtype=np.int32)
        ids=get(m.loop_triangles,'material_index',dtype=np.int32)
        verts=get(m.vertices,'co',n=3)
        transform=np.array(ob.matrix_world,dtype=np.float32)
        verts=verts@transform[:3,:3].T+transform[:3,3]
        normals=get(m.corner_normals,'vector',n=3) @ np.linalg.inv(transform[:3,:3])
        coords=get(m.uv_layers.active.uv,'vector',n=2) if m.uv_layers.active else np.zeros((len(vi),2),np.float32)
        coords[:,1]=1-coords[:,1]
        for i in np.unique(ids):
            mat=m.materials[int(i)]
            if mat is None or not mat.use_nodes:
                raise RuntimeError('Missing material on '+obj.name)
            local=li[ids==i]
            xyz=verts[vi[local]]
            keep=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)>1.e-9
            ix=local[keep].reshape(-1)
            if len(ix):
                pieces[slot(mat)].append((verts[vi[ix]],normals[ix],coords[ix]))
    finally:
        ob.to_mesh_clear()

result={}
for name,buffers in pieces.items():
    for index,suffix in enumerate(('_P','_N','_U')):
        result[name+suffix]=np.concatenate([b[index] for b in buffers])
    if not all(np.isfinite(result[name+s]).all() for s in ('_P','_N','_U')):
        raise RuntimeError('Invalid coordinates in '+name)
np.savez_compressed(out/'casa_casuarina_geo.npz',**result)
(out/'unreal_materials.json').write_text(json.dumps({'slots':spec,'textures':list(images.values())},indent=2))
print('CASA EXPORT:',len(spec),'materials,',len(images),'packed maps,',
      sum(len(result[m+'_P'])//3 for m in pieces),'triangles',flush=True)
