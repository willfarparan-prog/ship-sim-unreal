"""Open the review blend in Blender, replace just its palms, and render checks."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from casa_casuarina_palms import OLD_GROUPS, replace_palms

out=Path(bpy.data.filepath).parent
s=bpy.context.scene
before={obj.name:obj.as_pointer() for obj in s.objects if not obj.name.startswith(OLD_GROUPS) and not any(
            c.name.startswith("Casa Casuarina • revised palms") for c in obj.users_collection)}
n=replace_palms()
unchanged=sum(obj.name in before and obj.as_pointer()==before[obj.name] for obj in s.objects)
assert len(before)==unchanged, (len(before),unchanged)
s['Review status']='Palms revised; Unreal import authorized'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print(f'CASA PALMS: {n} trees replaced; {unchanged} existing scene objects untouched',flush=True)

if '--render' in sys.argv:
    import addon_utils
    addon_utils.enable('cycles')
    cp=bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type='METAL'
    cp.get_devices()
    for device in cp.devices:
        device.use=device.type=='METAL'
    assert any(d.type=='METAL' for d in cp.devices),'No Metal render device'
    s.cycles.device='GPU'
    s.cycles.samples=28
    s.render.resolution_x=1320
    s.render.resolution_y=880
    for label,camera in [('day','DAY — Ocean Drive'),('street','STREET'),('night','NIGHT')]:
        s.camera=bpy.data.objects[camera]
        night=label=='night'
        for ob in s.objects:
            if ob.type=='LIGHT':
                ob.hide_render=not night
        w=s.world.node_tree
        bg=w.nodes.get('Background')
        for link in list(bg.inputs['Color'].links):
            w.links.remove(link)
        if night:
            bg.inputs['Color'].default_value=(.012,.026,.06,1)
            bg.inputs['Strength'].default_value=.16
        else:
            w.links.new(w.nodes[s['sky_node']].outputs[0],bg.inputs['Color'])
            bg.inputs['Strength'].default_value=.24
        s.view_settings.exposure=1.4 if night else -.25
        for name,intensity in [('Warm fairy bulbs',10),('Occupied rooms behind blue grey glazing',.7)]:
            p=bpy.data.materials[name].node_tree.nodes.get('Principled BSDF')
            p.inputs['Emission Strength'].default_value=intensity if night else 0
        s.render.filepath=str(out/f'palms_{label}.png')
        bpy.ops.render.render(write_still=True)
