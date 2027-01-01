"""Unreal Python commandlet. Install just the Cayo meshes and their glTF PBR materials."""
import os
from pathlib import Path
import runpy
import unreal

root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
os.environ['SHIPSIM_STEPS'] = 'car'
setup = runpy.run_path(str(root/'Tools'/'unreal'/'setup.py'))
lib = unreal.EditorAssetLibrary
for name in ['SM_Cayo', 'SM_CayoWheel', 'SM_CayoSteering']:
    folder = '/Game/Cars/' + name[3:]
    source = str(root/'Saved'/'Car'/(name+'.glb'))
    setup['import_file'](source, folder)
    meshes = [lib.load_asset(a) for a in lib.list_assets(folder) if isinstance(lib.load_asset(a), unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError('Expected a single mesh in '+folder)
    mesh = meshes[0]
    setup['nav_log'](mesh)
    unreal.log('SHIPSIM car asset '+mesh.get_path_name())
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.set_editor_property('enabled', False)
    mesh.set_editor_property('nanite_settings', nanite)
    lib.save_loaded_asset(mesh)
