"""Run in Blender on CayoGT.blend to shoot the front and rear without changing the source."""
import bpy
from pathlib import Path
from mathutils import Vector

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 1680
scene.render.resolution_y = 945
scene.render.resolution_percentage = 100
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.world = bpy.data.worlds.new('Cove')
if scene.world.node_tree is None:
    scene.world.use_nodes = True
world = scene.world.node_tree
env = world.nodes.new('ShaderNodeTexEnvironment')
env.image = bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES'))/'studiolights'/'world'/'studio.exr'))
world.links.new(env.outputs['Color'],world.nodes['Background'].inputs['Color'])
world.nodes['Background'].inputs['Strength'].default_value = .46

bpy.ops.mesh.primitive_plane_add(size=250)
floor = bpy.data.materials.new('Graphite floor')
if floor.node_tree is None:
    floor.use_nodes = True
surface = floor.node_tree.nodes['Principled BSDF']
surface.inputs['Base Color'].default_value = (.048,.061,.082,1)
surface.inputs['Roughness'].default_value = .31
bpy.context.object.data.materials.append(floor)


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


def softbox(pos, size, width, power, colour, target=(0,0,.62)):
    bpy.ops.object.light_add(type='AREA',location=pos)
    light = bpy.context.object
    aim(light,target)
    light.data.shape = 'RECTANGLE'
    light.data.energy = power
    light.data.size = size
    light.data.size_y = width
    light.data.color = colour


softbox((.3,-3.2,4.4),6,.94,530,(.72,.85,1))
softbox((-.8,1.2,5.7),5,2,370,(1,.93,.86))
softbox((-3,-3,2.7),3,.6,150,(1,.65,.4))
softbox((4,-1.8,1.6),3,.44,125,(1,.87,.75))
softbox((-4.7,1,2),2.8,.4,115,(.91,.94,1))
softbox((1.4,5.7,2.2),4,1.2,185,(.78,.9,1))
softbox((-5,-5,4),6,2,560,(.45,.7,1),(-6,-6,0))
bpy.ops.object.camera_add()
scene.camera = bpy.context.object
scene.camera.data.lens = 65
out = Path(__file__).resolve().parents[2]/'Saved'/'Car'
for name, pos in [('Cayo-GT',(7.61,6.17,2.57)),('Cayo-rear',(-7.05,6.95,2.25))]:
    scene.camera.location = pos
    aim(scene.camera,(0,0,.688))
    scene.render.filepath = str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
