"""Build the game's assets: boat meshes, materials and the Miami level.

Run from the project folder:
  UnrealEditor-Cmd ShipSim.uproject -run=pythonscript -script=Tools/unreal/setup.py
or inside the editor: Tools > Execute Python Script.
Pass the words boats, cockpits, frickie, apache, superyacht2, materials, ocean, foam, wakefield, beach, plants, roads, seasounds, navaids, marinas, props, rocks, rockmats, wakes, walker, jason or level in the SHIPSIM_STEPS
environment variable to redo only part of it (boats brings in the helms too;
foam makes only the foam map's material and wakefield the wake grids', without
the ocean's;
cockpits brings in only the helms: Tools/export/models/cockpit_*.glb; walker
makes the boats' decks walkable and sets up the on-foot character: run
Tools/walker/install.sh first; jason brings in your own character, made by
Tools/walker/rig.py; beach brings in the sand's scans, downloaded by
Tools/textures/fetch.sh, and makes the sand's material; plants brings in the
palms from your plants folder and the trees from Tools/plants/fetch.sh; roads
brings in the road scans packed by Tools/textures/ground.py and makes the
roads' material, the land's grass (M_Ground), the seawalls' (M_Seawall) and the
pier's concrete (M_Built); navaids brings in the channel marks, beacons, sea
buoys and lighthouse made by Tools/navaids/models.py, and the PK25 buoy if
its FBX is in Tools/navaids/pk25; marinas brings in the free Fab docks,
buildings, boats and props gathered by Tools/marinas/gather.py, one mesh each
in /Game/Marinas, SHIPSIM_MARINAS="Slug ..." for only some; props brings in the
street, beach and dock props made ready by Tools/props/prepare.py, in
/Game/Props, and writes Content/Data/props.json, SHIPSIM_PROPS="Slug ..." to
bring only some in again; rocks the same for the limestone, riprap and concrete
armour of Tools/rocks, in /Game/Rocks, writing Content/Data/rocks.json; rockmats
only puts their models on the tintable rock material again).
"""
import json
import os
import struct
import zlib

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MODELS = os.path.join(PROJECT, "Tools", "export", "models")
WORK = os.path.join(PROJECT, "Saved", "Import")
STEPS = os.environ.get("SHIPSIM_STEPS", "boats materials level").split()

assets = unreal.AssetToolsHelpers.get_asset_tools()
library = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(text):
    unreal.log("SHIPSIM " + text)


# --- Boats and buoys ---------------------------------------------------------

def one_mesh(source, target):
    """Rewrite a GLB so every part belongs to one mesh (one Unreal asset)."""
    data = open(source, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    parts = [p for m in doc["meshes"] for p in m["primitives"]]
    name = os.path.splitext(os.path.basename(target))[0]
    doc["meshes"] = [{"name": name, "primitives": parts}]
    doc["nodes"] = [{"name": name, "mesh": 0}]
    doc["scenes"] = [{"nodes": [0]}]
    doc["scene"] = 0
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = data[20 + size:]
    with open(target, "wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)))
        out.write(struct.pack("<I4s", len(text), b"JSON") + text + rest)


def import_file(path, folder):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    assets.import_asset_tasks([task])


def sea_sounds():
    """The sea's recordings (Tools/seasounds/prepare.py) as looping sounds."""
    source = os.path.join(PROJECT, "Saved", "SeaSounds")
    for name in ("SW_SeaCalm", "SW_SeaRough"):
        path = os.path.join(source, name + ".wav")
        if not os.path.exists(path):
            log("no %s: run Tools/seasounds/prepare.py first" % path)
            continue
        import_file(path, "/Game/Sound/Sea")
        wave = unreal.load_asset("/Game/Sound/Sea/" + name)
        wave.set_editor_property("looping", True)
        unreal.EditorAssetLibrary.save_loaded_asset(wave)
        log("sea sound %s: %.1f s" % (name, wave.get_editor_property("duration")))


def import_boats(prefix="", source=MODELS):
    os.makedirs(WORK, exist_ok=True)
    for file in sorted(os.listdir(source)):
        if not file.endswith(".glb") or not file.startswith(prefix):
            continue
        name = os.path.splitext(file)[0]
        merged = os.path.join(WORK, file)
        one_mesh(os.path.join(source, file), merged)
        folder = "/Game/Boats/" + name
        final = "/Game/Boats/SM_" + name
        if library.does_asset_exist(final):
            library.delete_asset(final)
        if library.does_directory_exist(folder):
            library.delete_directory(folder)
        import_file(merged, folder)
        meshes = [a for a in library.list_assets(folder, recursive=True)
                  if isinstance(library.load_asset(a), unreal.StaticMesh)]
        if len(meshes) != 1:
            unreal.log_error("SHIPSIM %s: %d meshes imported" % (name, len(meshes)))
            continue
        library.rename_asset(meshes[0], final)
        mesh = library.load_asset(final)
        # Nanite can't draw the see-through glass; plain meshes are enough.
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        if name.startswith("boat_"):
            walkable(mesh)
        library.save_directory("/Game/Boats", only_if_is_dirty=True, recursive=True)
        box = mesh.get_bounding_box()
        log("%s X %.1f..%.1f Y %.1f..%.1f Z %.1f..%.1f m" % (
            name, box.min.x / 100, box.max.x / 100, box.min.y / 100, box.max.y / 100,
            box.min.z / 100, box.max.z / 100))


def walkable(mesh):
    """Collide as drawn: decks, rails and deckhouses to walk on and against."""
    body = mesh.get_editor_property("body_setup")
    if body is None:
        return
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    mesh.set_editor_property("body_setup", body)


# --- On foot -----------------------------------------------------------------

MANNEQUIN = "/Game/Characters/Mannequins"


def dump_mannequin():
    """The mannequin's skeleton for Tools/walker/rig.py: Saved/Walker/manny.json."""
    skeleton = library.load_asset(MANNEQUIN + "/Meshes/SK_Mannequin")
    pose = unreal.AnimPoseExtensions.get_reference_pose(skeleton)
    # The bones Manny's own mesh has (a subset of the skeleton's), with their parents.
    modifier = unreal.SkeletonModifier()
    modifier.set_skeletal_mesh(library.load_asset(MANNEQUIN + "/Meshes/SKM_Manny_Simple"))
    bones = []
    for name in modifier.get_all_bone_names():
        def tr(space):
            t = unreal.AnimPoseExtensions.get_ref_bone_pose(pose, name, space)
            return [t.translation.x, t.translation.y, t.translation.z, t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w]
        bones.append({"name": str(name), "parent": str(modifier.get_parent_name(name)),
                      "world": tr(unreal.AnimPoseSpaces.WORLD), "local": tr(unreal.AnimPoseSpaces.LOCAL)})
    folder = os.path.join(PROJECT, "Saved", "Walker")
    os.makedirs(folder, exist_ok=True)
    json.dump({"bones": bones}, open(os.path.join(folder, "manny.json"), "w"), indent=1)
    log("mannequin skeleton: %d bones -> Saved/Walker/manny.json" % len(bones))


def jason(name="Jason"):
    """Your own character, rigged by Tools/walker/rig.py, on the mannequin's skeleton."""
    source = os.path.join(PROJECT, "Saved", "Walker", "SKM_%s.glb" % name)
    if not os.path.exists(source):
        unreal.log_error("SHIPSIM no %s: run Tools/walker/rig.py first" % source)
        return
    folder = "/Game/Characters/" + name
    final = folder + "/SKM_" + name
    if library.does_directory_exist(folder):
        library.delete_directory(folder)
    skeleton = library.load_asset(MANNEQUIN + "/Meshes/SK_Mannequin")
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    common = pipeline.get_editor_property("common_skeletal_meshes_and_animations_properties")
    common.set_editor_property("skeleton", skeleton)
    common.set_editor_property("import_only_animations", False)
    meshes_ = pipeline.get_editor_property("mesh_pipeline")
    meshes_.set_editor_property("create_physics_asset", False)
    meshes_.set_editor_property("import_static_meshes", False)
    meshes_.set_editor_property("import_skeletal_meshes", True)
    meshes_.set_editor_property("update_skeleton_reference_pose", False)  # Manny's skeleton stays Manny's
    pipeline.get_editor_property("animation_pipeline").set_editor_property("import_animations", False)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = stack
    assets.import_asset_tasks([task])
    meshes = [a for a in library.list_assets(folder, recursive=True) if isinstance(library.load_asset(a), unreal.SkeletalMesh)]
    if len(meshes) != 1:
        unreal.log_error("SHIPSIM %s: %d skeletal meshes imported: %s" % (name, len(meshes), library.list_assets(folder, recursive=True)))
        return
    if meshes[0].split(".")[0] != final:
        library.rename_asset(meshes[0], final)
    mesh = library.load_asset(final)
    log("%s: skeleton %s, %s" % (final, mesh.get_editor_property("skeleton").get_path_name(), mesh.get_bounds()))
    # A material not marked for skinned meshes is swapped for the grey default in the game.
    for slot in mesh.get_editor_property("materials"):
        material = slot.material_interface
        base = material.get_base_material() if material else None
        if base and not base.get_editor_property("used_with_skeletal_mesh"):
            base.set_editor_property("used_with_skeletal_mesh", True)
            unreal.MaterialEditingLibrary.recompile_material(base)
            library.save_loaded_asset(base)
            log("  %s: used with skeletal meshes" % base.get_name())
    # Its bones as brought in, to check against what rig.py meant.
    pose = unreal.AnimPoseExtensions.get_reference_pose(mesh.get_editor_property("skeleton"))
    for bone in ("pelvis", "upperarm_l", "hand_l", "calf_l", "head"):
        t = unreal.AnimPoseExtensions.get_ref_bone_pose(pose, bone, unreal.AnimPoseSpaces.WORLD)
        log("  skeleton %s at %.1f %.1f %.1f" % (bone, t.translation.x, t.translation.y, t.translation.z))
    library.save_directory(folder, only_if_is_dirty=True, recursive=True)


def walker():
    """Walkable decks, and the mannequin's walk and run slowed to a person's pace."""
    dump_mannequin()
    for path in library.list_assets("/Game/Boats", recursive=False):
        mesh = library.load_asset(path)
        if isinstance(mesh, unreal.StaticMesh) and mesh.get_name().startswith("SM_boat_"):
            walkable(mesh)
            library.save_loaded_asset(mesh)
            log("walkable decks: " + mesh.get_name())
    space = library.load_asset(MANNEQUIN + "/Anims/Unarmed/BS_Idle_Walk_Run")
    if space is None:
        unreal.log_error("SHIPSIM no mannequin: run Tools/walker/install.sh")
        return
    # Epic's clips walk at 3 m/s and run at 6: a speed-walk and a sprint. Played
    # slower, at the speeds the game moves you, the feet still keep step.
    pace = {"Walk": (300.0, 180.0), "Jog": (600.0, 450.0)}
    samples = space.get_editor_property("sample_data")
    for i in range(len(samples)):
        sample = samples[i]  # a copy: changed, then put back
        clip = sample.get_editor_property("animation").get_name()
        value = sample.get_editor_property("sample_value")
        for gait, (was, now) in pace.items():
            if "_%s_" % gait in clip and abs(value.y - was) < 1:
                value = unreal.Vector(value.x, now, value.z)
                sample.set_editor_property("sample_value", value)
                sample.set_editor_property("rate_scale", now / was)
        samples[i] = sample
    space.set_editor_property("sample_data", samples)
    samples = space.get_editor_property("sample_data")
    library.save_loaded_asset(space)
    log("blend space: " + ", ".join("%s %.0f x%.2f" % (s.get_editor_property("animation").get_name(), s.get_editor_property("sample_value").y,
                                                       s.get_editor_property("rate_scale")) for s in samples[:12]))


# --- Materials ---------------------------------------------------------------

def linear_default():
    """A tiny white texture: the stand-in until the game supplies the data."""
    path = "/Game/Materials/T_Linear"
    if not library.does_asset_exist(path):
        os.makedirs(WORK, exist_ok=True)

        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress((b"\x00" + b"\xff" * 16) * 4)) + chunk(b"IEND", b"")
        file = os.path.join(WORK, "T_Linear.png")
        open(file, "wb").write(png)
        import_file(file, "/Game/Materials")
    texture = library.load_asset(path)
    texture.set_editor_property("srgb", False)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    library.save_asset(path)
    return texture


def new_material(name):
    path = "/Game/Materials/" + name
    if library.does_asset_exist(path):
        material = library.load_asset(path)
        mel.delete_all_material_expressions(material)
        return material
    return assets.create_asset(name, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())


def node(material, kind, x, y, **properties):
    expression = mel.create_material_expression(material, kind, x, y)
    for key, value in properties.items():
        expression.set_editor_property(key, value)
    return expression


def link(source, target, pin, output=""):
    if not mel.connect_material_expressions(source, output, target, pin):
        raise RuntimeError("could not connect %s %s -> %s" % (source.get_name(), output, pin))


def wire(source, output, material_property):
    """connect_material_property only returns False for an output the node does not
    have, and the material then renders without it (black, for a base colour)."""
    if not mel.connect_material_property(source, output, material_property):
        raise RuntimeError("could not connect %s '%s' -> %s" % (source.get_name(), output, material_property))


def custom(material, x, y, title, code, inputs, kind, extra=()):
    expression = node(material, unreal.MaterialExpressionCustom, x, y, description=title, code=code, output_type=kind)
    pins = []
    for name, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    expression.set_editor_property("inputs", pins)
    outputs = []
    for name, output_kind in extra:
        output = unreal.CustomOutput()
        output.set_editor_property("output_name", name)
        output.set_editor_property("output_type", output_kind)
        outputs.append(output)
    expression.set_editor_property("additional_outputs", outputs)
    for name, source in inputs:
        if isinstance(source, tuple):
            link(source[0], expression, name, source[1])
        else:
            link(source, expression, name)
    return expression


def land_material():
    """The land in its vertex colours; the colour's alpha is how wet the sand is
    (Game/ShipWorld's beaches): wet sand is smoother, and shines."""
    material = new_material("M_Land")
    colour = node(material, unreal.MaterialExpressionVertexColor, -400, 0)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    dry = node(material, unreal.MaterialExpressionConstant, -600, 150, r=0.95)
    wet = node(material, unreal.MaterialExpressionConstant, -600, 220, r=0.3)
    rough = node(material, unreal.MaterialExpressionLinearInterpolate, -400, 200)
    link(dry, rough, "A")
    link(wet, rough, "B")
    link(colour, rough, "Alpha", "A")
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    shine = node(material, unreal.MaterialExpressionConstant, -400, 300, r=0.2)
    mel.connect_material_property(shine, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Land")


# The sand's scans (Tools/textures/fetch.sh downloads them from Poly Haven).
BEACH_SCANS = {"Aer": "aerial_beach_03", "Sand": "sand_03", "Damp": "damp_beach_sand"}
BEACH_SOURCE = os.path.join(PROJECT, "Tools", "textures", "polyhaven")


def beach_textures():
    """Bring in the scans as /Game/Textures/Beach/T_<set><map>: C colour, N
    normal, M AO/roughness/metal, H height."""
    kinds = {"C": "diff", "N": "nor_dx", "M": "arm", "H": "disp"}
    for short, name in BEACH_SCANS.items():
        for letter, part in kinds.items():
            found = [f for f in os.listdir(BEACH_SOURCE) if f.startswith(name + "_" + part + "_")] if os.path.isdir(BEACH_SOURCE) else []
            if not found:
                log("no %s %s: run Tools/textures/fetch.sh" % (name, part))
                continue
            target = "T_%s%s" % (short, letter)
            # Once in, left alone (each import would put 28 MB more in git);
            # SHIPSIM_REIMPORT=1 brings them in again.
            if library.does_asset_exist("/Game/Textures/Beach/" + target) and not os.environ.get("SHIPSIM_REIMPORT"):
                continue
            task = unreal.AssetImportTask()
            task.filename = os.path.join(BEACH_SOURCE, sorted(found)[-1])
            task.destination_path = "/Game/Textures/Beach"
            task.destination_name = target
            task.automated = True
            task.replace_existing = True
            task.save = False
            assets.import_asset_tasks([task])
            path = "/Game/Textures/Beach/" + target
            texture = library.load_asset(path)
            texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
            if letter == "C":
                texture.set_editor_property("srgb", True)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            elif letter == "N":
                texture.set_editor_property("srgb", False)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                texture.set_editor_property("flip_green_channel", False)
            elif letter == "M":
                texture.set_editor_property("srgb", False)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            else:
                texture.set_editor_property("srgb", False)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
            library.save_asset(path)


def beach_material():
    """The shores' sand (Tools/unreal/beach.hlsl, on Game/ShipWorld's shore meshes)."""
    folder = os.path.join(PROJECT, "Tools", "unreal")
    code = open(os.path.join(folder, "surf.hlsl")).read() + "\n" + open(os.path.join(folder, "beach.hlsl")).read()
    material = new_material("M_Beach")
    material.set_editor_property("tangent_space_normal", False)
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    sampler = {"C": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "N": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
               "M": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, "H": unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE}
    inputs = []
    y = -600
    for short in BEACH_SCANS:
        for letter in "CNMH":
            y += 50
            texture = library.load_asset("/Game/Textures/Beach/T_%s%s" % (short, letter))
            expression = node(material, unreal.MaterialExpressionTextureObjectParameter, -1400, y, parameter_name=short + letter,
                              texture=texture, sampler_type=sampler[letter])
            expression.set_editor_property("sampler_source", wrap)
            inputs.append((short + letter, expression))

    def uv(index):
        return node(material, unreal.MaterialExpressionTextureCoordinate, -1100, -600 + index * 60, coordinate_index=index)

    def vector(name, value, at):
        source = node(material, unreal.MaterialExpressionVectorParameter, -1300, at, parameter_name=name,
                      default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -1100, at)
        link(source, four, "A")
        link(source, four, "B", "A")
        return four

    vertex_colour = node(material, unreal.MaterialExpressionVertexColor, -1100, -300)
    inputs += [
        ("VO", uv(0)), ("VA", uv(1)), ("VD", uv(2)), ("VT", uv(3)),
        ("VC", vertex_colour),
        ("VW", (vertex_colour, "A")),
        ("NG", node(material, unreal.MaterialExpressionVertexNormalWS, -1100, -240)),
        ("CV", node(material, unreal.MaterialExpressionCameraVectorWS, -1100, -180)),
        ("PD", node(material, unreal.MaterialExpressionPixelDepth, -1100, -120)),
        ("PA", node(material, unreal.MaterialExpressionWorldPosition, -1100, -60)),
        ("SunDirection", vector("SunDirection", (-0.469, -0.611, 0.637, 0.0), 0)),
        ("SimTime", node(material, unreal.MaterialExpressionScalarParameter, -1100, 80, parameter_name="SimTime", default_value=0.0)),
        ("SurfP", vector("SurfP", (0.7, 8.0, 0.0, 0.0), 140)),
        # Depth of the relief (m), contrast of the scans, the wet band's reach, debug.
        ("BeachTune", vector("BeachTune", (0.05, 1.0, 1.0, 0.0), 220)),
        # How much seaweed, how much dune scrub.
        ("BeachMore", vector("BeachMore", (1.0, 1.0, 0.0, 0.0), 300)),
    ]
    sand = custom(material, -600, 0, "Sand", code, inputs, f3, [("N", f3), ("Rough", f1), ("Spec", f1), ("AO", f1)])
    mel.connect_material_property(sand, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(sand, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(sand, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(sand, "Spec", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(sand, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Beach")


# --- Plants -------------------------------------------------------------------
# Palms from the user's own folder (SHIPSIM_PLANTS, by default
# $SHIPSIM_ASSETS/Plants); trees and bushes from Poly Haven
# (Tools/plants/fetch.sh). All of it goes in /Game/Plants, which git leaves out:
# see the README.
PLANTS = os.path.expanduser(os.environ.get("SHIPSIM_PLANTS", os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Plants")))
PLANT_TREES = os.path.join(PROJECT, "Tools", "plants", "polyhaven")
PALMS = {"CoconutPalm": "coconut-palm/source/coconut palm.zip", "DatePalm": "date-palm/source/Palm.zip"}
TREES = {"IslandTree01": "island_tree_01", "IslandTree02": "island_tree_02", "IslandTree03": "island_tree_03",
         "Searsia": "searsia_lucida"}


def linear_white():
    """A 4x4 white mask texture (linear), the plants' default roughness and cut-out."""
    target = "/Game/Materials/T_WhiteMask"
    if library.does_asset_exist(target):
        return library.load_asset(target)
    import struct, zlib
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + b"\xff" * 12 for _ in range(4))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, "WhiteMask.png")
    open(path, "wb").write(png)
    return plant_texture(path, "/Game/Materials", "M")


def plant_material(name, wind):
    """A plant's master: its colour (alpha cuts out a leaf), normal and roughness
    maps; light through the leaves (two-sided foliage); with wind, the plant
    sways more the higher up it is."""
    material = new_material(name)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if wind else unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    material.set_editor_property("opacity_mask_clip_value", 0.4)
    material.set_editor_property("used_with_instanced_static_meshes", True)
    material.set_editor_property("used_with_nanite", True)
    white = library.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    mask = linear_white()
    flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    base = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, -200, parameter_name="Base", texture=white,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, 100, parameter_name="Normal", texture=flat,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    rough = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, 400, parameter_name="Rough", texture=mask,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    tint = node(material, unreal.MaterialExpressionVectorParameter, -900, -400, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    channel = node(material, unreal.MaterialExpressionVectorParameter, -900, 650, parameter_name="RoughChannel",
                   default_value=unreal.LinearColor(1, 0, 0, 0))
    glow = node(material, unreal.MaterialExpressionScalarParameter, -900, 800, parameter_name="Transmission", default_value=0.0)
    cut = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -1200, -200, parameter_name="Alpha", texture=mask,
               sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    shade = custom(material, -450, 0, "Plant",
                   "Rough = saturate(dot(R, RC));\n"
                   "Sub = B.rgb * T.rgb * G * float3(0.75, 0.95, 0.45);\n"
                   "Mask = BA * A.r;\n"
                   "return B.rgb * T.rgb;",
                   [("B", base), ("BA", (base, "A")), ("R", rough), ("T", tint), ("RC", channel), ("G", glow), ("A", cut)], f3,
                   [("Rough", f1), ("Sub", f3), ("Mask", f1)])
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(shade, "Sub", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    if wind:
        mel.connect_material_property(shade, "Mask", unreal.MaterialProperty.MP_OPACITY_MASK)
        sway = node(material, unreal.MaterialExpressionScalarParameter, -900, 950, parameter_name="WindSway", default_value=1.0)
        local = node(material, unreal.MaterialExpressionLocalPosition, -900, 1050)
        clock = node(material, unreal.MaterialExpressionTime, -900, 1150)
        seed = node(material, unreal.MaterialExpressionPerInstanceRandom, -900, 1250)
        move = custom(material, -450, 900, "Wind",
                      "float h = saturate(LP.z / 700.0);\n"
                      "float k = h * h * S;\n"
                      "float p = R * 6.2831853;\n"
                      "float a = sin(T * 0.9 + p) * 0.6 + sin(T * 2.3 + p * 1.7) * 0.25;\n"
                      "float b = cos(T * 0.7 + p * 0.6) * 0.4;\n"
                      "return float3(a, b, 0) * 22.0 * k;",
                      [("LP", local), ("T", clock), ("R", seed), ("S", sway)], f3)
        mel.connect_material_property(move, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/" + name)


def plant_texture(path, folder, kind):
    """C colour (sRGB), N normal (flip: an OpenGL normal map), M a mask (linear)."""
    name = "T_" + os.path.splitext(os.path.basename(path))[0].replace(" ", "_").replace("-", "_")
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    target = folder + "/" + name
    texture = library.load_asset(target)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    if kind == "C":
        texture.set_editor_property("srgb", True)
    elif kind in ("N", "NGL"):
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property("flip_green_channel", kind == "NGL")
    else:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    library.save_asset(target)
    return texture


def plant_instance(folder, slot, parent, base, normal, rough, channel, glow, alpha=None, sway=None):
    path = folder + "/MI_" + slot
    if library.does_asset_exist(path):
        library.delete_asset(path)
    mi = assets.create_asset("MI_" + slot, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, library.load_asset("/Game/Materials/" + parent))
    if base:
        mel.set_material_instance_texture_parameter_value(mi, "Base", base)
    if normal:
        mel.set_material_instance_texture_parameter_value(mi, "Normal", normal)
    if rough:
        mel.set_material_instance_texture_parameter_value(mi, "Rough", rough)
    mel.set_material_instance_vector_parameter_value(mi, "RoughChannel", channel)
    mel.set_material_instance_scalar_parameter_value(mi, "Transmission", glow)
    if alpha:
        mel.set_material_instance_texture_parameter_value(mi, "Alpha", alpha)
    if sway is not None:
        mel.set_material_instance_scalar_parameter_value(mi, "WindSway", sway)
    library.save_asset(path)
    return mi


def import_into(source, folder, combine):
    """Import a model into folder/Import; its static meshes."""
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    if combine:
        pipeline.get_editor_property("mesh_pipeline").set_editor_property(
            "combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder + "/Import"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = stack
    assets.import_asset_tasks([task])
    return [library.load_asset(a) for a in library.list_assets(folder + "/Import", recursive=True)
            if isinstance(library.load_asset(a), unreal.StaticMesh)]


def keep_mesh(mesh, final, nanite):
    """Move a mesh out of the import folder; Nanite for the dense ones."""
    library.rename_asset(mesh.get_path_name().split(".")[0], final)
    mesh = library.load_asset(final)
    settings = mesh.get_editor_property("nanite_settings")
    settings.set_editor_property("enabled", nanite)
    # Leaves keep their area as Nanite simplifies them far off (or a tree goes bare).
    settings.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA if nanite
                                 else unreal.NaniteShapePreservation.NONE)
    mesh.set_editor_property("nanite_settings", settings)
    return mesh


def import_palms():
    import zipfile
    for name, archive in PALMS.items():
        zipped = os.path.join(PLANTS, archive)
        if not os.path.exists(zipped):
            log("no %s: put it in %s" % (archive, PLANTS))
            continue
        work = os.path.join(WORK, "plants", name)
        zipfile.ZipFile(zipped).extractall(work)
        fbx = [os.path.join(r, f) for r, _, fs in os.walk(work) for f in fs if f.lower().endswith(".fbx")]
        source = os.path.dirname(fbx[0])
        folder = "/Game/Plants/" + name
        if library.does_directory_exist(folder):
            library.delete_directory(folder)
        meshes = import_into(fbx[0], folder, True)
        if len(meshes) != 1:
            unreal.log_error("SHIPSIM %s: %d meshes imported" % (name, len(meshes)))
            continue
        # Which picture each part wears (the FBX names only its colour map).
        slots = []
        for m in meshes[0].get_editor_property("static_materials"):
            mi = m.get_editor_property("material_interface")
            picture = None
            for tp in mi.get_editor_property("texture_parameter_values") if isinstance(mi, unreal.MaterialInstance) else []:
                t = tp.get_editor_property("parameter_value")
                if t and not t.get_name().lower().endswith(("normal", "roughness", "transmission")):
                    picture = t.get_name()
            log("%s slot %d: %s wears %s" % (name, len(slots), mi.get_name() if mi else None, picture))
            slots.append(picture)
        mesh = keep_mesh(meshes[0], folder + "/SM_" + name, False)
        files = {os.path.splitext(f)[0].replace(" ", "_").lower(): os.path.join(source, f) for f in os.listdir(source) if f.lower().endswith(".png")}
        for i, picture in enumerate(slots):
            key = (picture or "").lower().replace(" ", "_")
            if key.startswith("t_"):
                key = key[2:]
            base = plant_texture(files[key], folder + "/Textures", "C") if key in files else None
            normal = plant_texture(files[key + "_normal"], folder + "/Textures", "N") if key + "_normal" in files else None
            rough = plant_texture(files[key + "_roughness"], folder + "/Textures", "M") if key + "_roughness" in files else None
            leafy = "leaf" in key or "frond" in key
            mi = plant_instance(folder, "%s_%d" % (name, i), "M_PlantSway", base, normal, rough,
                                unreal.LinearColor(1, 0, 0, 0), 0.6 if leafy else 0.0)
            mesh.set_material(i, mi)
        library.save_asset(folder + "/SM_" + name)
        library.delete_directory(folder + "/Import")
        log("%s: %d triangles, %s" % (name, mesh.get_num_triangles(0), mesh.get_bounding_box()))


def import_trees():
    for name, asset in TREES.items():
        gltf = os.path.join(PLANT_TREES, asset, asset + "_2k.gltf")
        if not os.path.exists(gltf):
            log("no %s: run Tools/plants/fetch.sh" % asset)
            continue
        folder = "/Game/Plants/" + name
        if library.does_directory_exist(folder):
            library.delete_directory(folder)
        doc = json.load(open(gltf))
        meshes = import_into(gltf, folder, False)
        # Each glTF material's colour, normal (OpenGL) and AO/roughness/metal maps.
        def uri(texture):
            return os.path.join(PLANT_TREES, asset, doc["images"][doc["textures"][texture["index"]]["source"]]["uri"]) if texture else None
        made = {}
        cuts = [os.path.join(PLANT_TREES, asset, "textures", f) for f in os.listdir(os.path.join(PLANT_TREES, asset, "textures"))
                if "alpha" in f.lower()]
        for m in doc["materials"]:
            pbr = m.get("pbrMetallicRoughness", {})
            files = (uri(pbr.get("baseColorTexture")), uri(m.get("normalTexture")), uri(pbr.get("metallicRoughnessTexture")))
            textures = [plant_texture(f, folder + "/Textures", k) if f else None for f, k in zip(files, ("C", "NGL", "M"))]
            # The leaves: cut out by their alpha map, stirring in the wind.
            leafy = m.get("alphaMode") in ("BLEND", "MASK") and cuts
            alpha = plant_texture(cuts[0], folder + "/Textures", "M") if leafy else None
            made[m["name"]] = plant_instance(folder, m["name"], "M_PlantSway" if leafy else "M_PlantSolid",
                                             textures[0], textures[1], textures[2], unreal.LinearColor(0, 1, 0, 0),
                                             0.5 if leafy else 0.0, alpha, 0.35 if leafy else None)
        for mesh in meshes:
            part = mesh.get_name().replace("_LOD0", "").replace("_2k", "")
            final = folder + "/SM_" + name + ("_" + part.split("_")[-1] if len(meshes) > 1 else "")
            mesh = keep_mesh(mesh, final, True)
            for i, slot in enumerate(mesh.get_editor_property("static_materials")):
                key = str(slot.get_editor_property("material_slot_name"))
                if key in made:
                    mesh.set_material(i, made[key])
                else:
                    unreal.log_error("SHIPSIM %s: no material for %s" % (final, key))
            library.save_asset(final)
            log("%s: %d triangles (Nanite), %s" % (final, mesh.get_num_triangles(0), mesh.get_bounding_box()))
        library.delete_directory(folder + "/Import")


def clear_material():
    """Nothing at all: stands in for the window glass in the helm view."""
    material = new_material("M_Clear")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    nothing = node(material, unreal.MaterialExpressionConstant, -300, 0, r=0.0)
    mel.connect_material_property(nothing, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Clear")


def screen_material():
    """A cockpit display or dial face: the picture the game paints (Face, a linear
    render target) at its own brightness (Brightness: dimmer at night, as the
    instruments' night modes are). Gain takes out the camera's night exposure, as
    for the lamps."""
    material = new_material("M_Screen")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    face = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -700, 0,
                parameter_name="Face", texture=linear_default())
    face.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    brightness = param(material, "scalar", "Brightness", 1.0, -700, 250)
    gain = param(material, "scalar", "Gain", 1.0, -700, 330)
    lit = node(material, unreal.MaterialExpressionMultiply, -400, 100)
    link(face, lit, "A", "RGB")
    link(brightness, lit, "B")
    out = node(material, unreal.MaterialExpressionMultiply, -200, 150)
    link(lit, out, "A")
    link(gain, out, "B")
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Screen")


def param(material, kind, name, value, x, y):
    if kind == "scalar":
        return node(material, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)
    return node(material, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name, default_value=unreal.LinearColor(*value))


def sky_layer(material):
    """A material drawn over the sky behind everything: no fog of its own (the fog is
    applied by the game, by weather)."""
    for key in ("use_translucency_vertex_fog", "apply_cloud_fogging"):
        try:
            material.set_editor_property(key, False)
        except Exception as error:
            log("could not set %s: %s" % (key, error))


def shaft_material():
    """The grey curtain of rain under a squall: thickest through its middle, soft at the edges
    and where it meets the cloud, in uneven streaks (the browser's shaftFS)."""
    material = new_material("M_Shaft")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    sky_layer(material)  # the game fades it by the air between; the level fog would wash it out
    normal = node(material, unreal.MaterialExpressionVertexNormalWS, -800, 0)
    view = node(material, unreal.MaterialExpressionCameraVectorWS, -800, 120)
    where = node(material, unreal.MaterialExpressionWorldPosition, -800, 240)
    opacity = param(material, "scalar", "Opacity", 0.5, -800, 360)
    cx = param(material, "scalar", "CentreX", 0.0, -800, 440)
    cy = param(material, "scalar", "CentreY", 0.0, -800, 520)
    colour = param(material, "vector", "Colour", (0.4, 0.44, 0.5, 1.0), -500, -150)
    code = ("float3 n = normalize(N); float3 v = normalize(V);"
            "float through = pow(abs(dot(n, v)), 0.6);"
            "float ang = atan2(P.y - Cy, P.x - Cx);"
            "float h = saturate((P.z + 200.0) / 140000.0);"
            "float streak = 0.72 + 0.16 * sin(ang * 23.0 + h * 2.0) + 0.12 * sin(ang * 57.0 - h * 5.0);"
            "return O * through * streak * (1.0 - smoothstep(0.6, 1.0, h));")
    shape = custom(material, -400, 150, "Shaft", code, [("N", normal), ("V", view), ("P", where), ("O", opacity), ("Cx", cx), ("Cy", cy)],
                   unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mel.connect_material_property(shape, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Shaft")


def rain_material():
    """Rain falling past the lens: streaks in three layers, slanted by the wind, drawn over
    everything on a quad in front of the camera."""
    material = new_material("M_Rain")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("disable_depth_test", True)
    uv = node(material, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    amount = param(material, "scalar", "Amount", 0.5, -900, 150)
    slant = param(material, "scalar", "Slant", 0.2, -900, 230)
    clock = param(material, "scalar", "Clock", 0.0, -900, 310)
    aspect = param(material, "scalar", "Aspect", 1.6, -900, 390)
    colour = param(material, "vector", "Colour", (0.7, 0.72, 0.76, 1.0), -500, -150)
    code = ("float2 p = float2((UV.x - 0.5) * Aspect, UV.y - 0.5);"
            "float total = 0.0;"
            "for (int L = 0; L < 3; L++) {"
            "  float scale = L == 0 ? 26.0 : (L == 1 ? 46.0 : 82.0);"
            "  float speed = L == 0 ? 2.6 : (L == 1 ? 1.9 : 1.4);"
            "  float len = L == 0 ? 2.6 : (L == 1 ? 2.2 : 1.8);"
            "  float w = L == 0 ? 0.05 : (L == 1 ? 0.06 : 0.08);"
            "  float2 q = p * scale;"
            "  q.x += q.y * Slant;"
            "  q.y -= Clock * speed * scale;"
            "  float cell = floor(q.x);"
            "  float fx = frac(q.x) - 0.5;"
            "  float h = frac(sin(cell * 12.9898 + L * 78.233) * 43758.5453);"
            "  float h2 = frac(sin(cell * 39.346 + L * 11.135) * 24634.6345);"
            "  float period = 6.0 + 7.0 * h2;"
            "  float yy = frac(q.y / period + h) * period;"
            "  float on = step(1.0 - Amount, frac(h * 7.31 + h2 * 3.17));"
            "  float along = saturate(1.0 - yy / len);"
            "  float edge = 1.0 - smoothstep(w * 0.5, w, abs(fx));"
            "  total += on * along * edge * (L == 0 ? 1.0 : (L == 1 ? 0.8 : 0.6));"
            "}"
            "return saturate(total) * (0.35 + 0.35 * Amount);")
    shape = custom(material, -400, 150, "Rain", code, [("UV", uv), ("Amount", amount), ("Slant", slant), ("Clock", clock), ("Aspect", aspect)],
                   unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mel.connect_material_property(shape, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Rain")


def cloud_inputs(material, x=-1100):
    """The cloud layer's map and settings (Tools/unreal/clouds.hlsl), as custom-node inputs."""
    clouds = node(material, unreal.MaterialExpressionTextureObjectParameter, x, 0, parameter_name="Clouds",
                  texture=linear_default(), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                  sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    p = param(material, "vector", "CloudP", (0.0, 0.0, 0.0, 1.0), x - 200, 100)
    p4 = node(material, unreal.MaterialExpressionAppendVector, x, 100)
    link(p, p4, "A")
    link(p, p4, "B", "A")
    light = param(material, "vector", "CloudL", (2.6, 2.55, 2.45, 0.0), x, 200)
    sun = param(material, "vector", "CloudSun", (-0.469, -0.611, 0.637, 0.0), x, 300)
    return [("Clouds", clouds), ("CloudP", p4), ("CloudL", light), ("CloudSun", sun)]


def clouds_material():
    """The sky with the cloud layer 2 km up in front of it (Tools/unreal/clouds.hlsl), on a dome
    round the camera. It is a sky material, so the real-time sky light captures it: an overcast
    lights the boats, the land and the water grey."""
    material = new_material("M_Clouds")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("is_sky", True)
    where = node(material, unreal.MaterialExpressionWorldPosition, -1100, -200)
    camera = node(material, unreal.MaterialExpressionCameraPositionWS, -1100, -100)
    eye = param(material, "vector", "Eye", (0.0, 0.0, 2500.0, 0.0), -1100, 400)  # the game's camera (the sky light looks from elsewhere)
    sky = node(material, unreal.MaterialExpressionSkyAtmosphereViewLuminance, -1100, 500)
    disc = node(material, unreal.MaterialExpressionSkyAtmosphereLightDiskLuminance, -1100, 600, light_index=0)
    moon = node(material, unreal.MaterialExpressionSkyAtmosphereLightDiskLuminance, -1100, 700, light_index=1)
    code = open(os.path.join(PROJECT, "Tools", "unreal", "clouds.hlsl")).read() + """
float3 d = normalize(P - C);
float2 uv = cloudLayer.Uv(Eye, d, CloudP.xy);
float mip = clamp(log2(max(max(length(ddx(uv)), length(ddy(uv))) * 512.0, 1.0)), 0.0, 8.0);
float4 c = cloudLayer.Seen(Clouds, CloudsSampler, Eye, d, CloudP, CloudL.rgb, normalize(CloudSun.xyz), mip);
return lerp(Atmosphere + Disc + Moon, c.rgb, c.a);
"""
    shape = custom(material, -600, 150, "Clouds", code,
                   [("P", where), ("C", camera), ("Eye", eye), ("Atmosphere", sky), ("Disc", disc), ("Moon", moon)] + cloud_inputs(material),
                   unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(shape, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Clouds")


def cloud_volume_material():
    """M_CloudVolume: the cloud layer in three dimensions, for High and Ultra water: the same map
    says where the clouds stand, each with a flat base and a top as high as it is wide, carved
    by the engine's repeating 3D noise."""
    material = new_material("M_CloudVolume")
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_VOLUME)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    where = node(material, unreal.MaterialExpressionWorldPosition, -1100, -200)
    height = node(material, unreal.MaterialExpressionCloudSampleAttribute, -1100, -100)
    material.set_editor_property("used_with_volumetric_cloud", True)
    noise = unreal.load_object(None, "/Engine/EngineSky/VolumetricClouds/VT_PerlinWorley_Balanced.VT_PerlinWorley_Balanced")
    log("cloud noise: %s srgb %s compression %s" % (noise.get_class().get_name(), noise.get_editor_property("srgb"), noise.get_editor_property("compression_settings")))
    kind = {unreal.TextureCompressionSettings.TC_MASKS: unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
            unreal.TextureCompressionSettings.TC_GRAYSCALE: unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
            unreal.TextureCompressionSettings.TC_ALPHA: unreal.MaterialSamplerType.SAMPLERTYPE_ALPHA}.get(
                noise.get_editor_property("compression_settings"), unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    if noise.get_editor_property("srgb"):
        kind = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    shape = node(material, unreal.MaterialExpressionTextureObjectParameter, -1100, 400, parameter_name="Shape", texture=noise,
                 sampler_type=kind, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    code = open(os.path.join(PROJECT, "Tools", "unreal", "cloud_volume.hlsl")).read()
    ext = custom(material, -600, 150, "Cloud volume", code, [("P", where), ("H", (height, "NormAltitudeInLayer")), ("Shape", shape)] + cloud_inputs(material),
                 unreal.CustomMaterialOutputType.CMOT_FLOAT3, [("Glow", unreal.CustomMaterialOutputType.CMOT_FLOAT3)])
    mel.connect_material_property(ext, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(ext, "Glow", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    white = node(material, unreal.MaterialExpressionConstant3Vector, -300, -100, constant=unreal.LinearColor(0.99, 0.99, 0.99, 1.0))
    mel.connect_material_property(white, "", unreal.MaterialProperty.MP_BASE_COLOR)
    out = node(material, unreal.MaterialExpressionVolumetricAdvancedMaterialOutput, 0, 300,
               const_phase_g=0.65, const_phase_g2=-0.15, const_phase_blend=0.35, multi_scattering_approximation_octave_count=2,
               const_multi_scattering_contribution=0.7, const_multi_scattering_occlusion=0.35, const_multi_scattering_eccentricity=0.5)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_CloudVolume")


def cloud_shadow_material():
    """M_CloudShadow: the sun's light function, so the cloud layer's shadows cross the land,
    the boats and the buildings (the water works out its own, in ocean_colour.hlsl)."""
    material = new_material("M_CloudShadow")
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    where = node(material, unreal.MaterialExpressionWorldPosition, -1100, -200)
    code = open(os.path.join(PROJECT, "Tools", "unreal", "clouds.hlsl")).read() + """
return cloudLayer.Shade(Clouds, CloudsSampler, P, normalize(CloudSun.xyz), CloudP).xxx;
"""
    shade = custom(material, -600, 150, "Cloud shadow", code, [("P", where)] + cloud_inputs(material),
                   unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_CloudShadow")


def glow_material():
    """A lamp seen at night: a white-hot dot with a coloured halo, added to what is behind.
    The vertex colour is the lamp's colour and brightness over 3; Gain takes out the
    camera's night exposure. The game fades it by range, so no fog of its own."""
    material = new_material("M_Glow")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    sky_layer(material)
    uv = node(material, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 150)
    gain = param(material, "scalar", "Gain", 1.0, -900, 300)
    strength = param(material, "scalar", "Strength", 3.0, -900, 380)
    code = ("float r = length(UV - 0.5) * 2.0;"
            "float a = r < 0.18 ? lerp(1.0, 0.85, r / 0.18)"
            " : (r < 0.45 ? lerp(0.85, 0.18, (r - 0.18) / 0.27) : lerp(0.18, 0.0, saturate((r - 0.45) / 0.55)));"
            "return C * (a * 3.0 * G * S);")
    shape = custom(material, -450, 100, "Glow", code, [("UV", uv), ("C", colour), ("G", gain), ("S", strength)],
                   unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(shape, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Glow")


def stars_material():
    """The night sky's stars, added to the sky behind everything else."""
    material = new_material("M_Stars")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    sky_layer(material)
    where = node(material, unreal.MaterialExpressionWorldPosition, -900, 0)
    camera = node(material, unreal.MaterialExpressionCameraPositionWS, -900, 120)
    bright = param(material, "scalar", "Bright", 1.0, -900, 240)
    clock = param(material, "scalar", "Clock", 0.0, -900, 320)
    code = ("float3 d = normalize(P - C);"
            "float3 g = d * 170.0;"
            "float3 c = floor(g);"
            "float3 f = frac(g) - 0.5;"
            "float h = frac(sin(dot(c, float3(12.9898, 78.233, 37.719))) * 43758.5453);"
            "float h2 = frac(sin(dot(c, float3(39.346, 11.135, 83.155))) * 24634.6345);"
            "float3 jit = float3(frac(h * 91.7), frac(h * 57.3), frac(h * 23.1)) - 0.5;"
            "float s = step(0.982, h) * smoothstep(0.34, 0.0, length(f - jit * 0.5)) * (0.35 + 0.65 * h2);"
            "float tw = 0.85 + 0.15 * sin(T * (1.0 + 3.0 * h2) + h * 50.0);"
            "return s * tw * B * smoothstep(0.0, 0.12, d.z);")
    shape = custom(material, -500, 150, "Stars", code, [("P", where), ("C", camera), ("B", bright), ("T", clock)],
                   unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    tint = node(material, unreal.MaterialExpressionConstant3Vector, -500, -100, constant=unreal.LinearColor(0.75, 0.88, 1.0, 1.0))
    product = node(material, unreal.MaterialExpressionMultiply, -200, 0)
    link(shape, product, "A")
    link(tint, product, "B")
    mel.connect_material_property(product, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Stars")


def spray_material():
    """The drops, mist and torn water thrown off the hulls (spray.hlsl): the game
    sets the vertex colour (R age, G a random number, B the kind, A how much shows)
    and the light."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "spray.hlsl")).read()
    material = new_material("M_Spray")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    uv = node(material, unreal.MaterialExpressionTextureCoordinate, -900, -200)
    vertex = node(material, unreal.MaterialExpressionVertexColor, -900, -100)
    normal = node(material, unreal.MaterialExpressionVertexNormalWS, -900, 0)
    view = node(material, unreal.MaterialExpressionCameraVectorWS, -900, 60)
    up = node(material, unreal.MaterialExpressionConstant3Vector, -1100, 150, constant=unreal.LinearColor(0, 0, 1, 0))
    full = node(material, unreal.MaterialExpressionConstant, -1100, 250, r=1.0)
    ambient = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -900, 150)
    link(up, ambient, "Direction")
    link(full, ambient, "Roughness")
    lights = []
    for name, value, y in (("SunDirection", (-0.469, -0.611, 0.637, 0.0), 300), ("SunColour", (2.5, 2.3, 2.05, 0.0), 380)):
        source = node(material, unreal.MaterialExpressionVectorParameter, -1100, y, parameter_name=name, default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -900, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        lights.append(four)
    detail = node(material, unreal.MaterialExpressionTextureObjectParameter, -900, 460, parameter_name="FoamDetail",
                  texture=linear_default(), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                  sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    # (Soft where it meets the water and the hull, not cut off along a line.)
    fade = node(material, unreal.MaterialExpressionDepthFade, -900, 560, fade_distance_default=35.0)
    colour = custom(material, -400, 0, "Spray", code, [
        ("UV", uv), ("Age", (vertex, "R")), ("Seed", (vertex, "G")), ("Kind", (vertex, "B")), ("A", (vertex, "A")), ("N", normal), ("V", view),
        ("Ambient", ambient), ("SunDirection", lights[0]), ("SunColour", lights[1]), ("FoamDetail", detail), ("Fade", fade)], f3, [("Opacity", f1)])
    wire(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    wire(colour, "Opacity", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Spray")


def spindrift_material():
    """M_Spindrift: spray blown off the breaking crests in a gale, placed entirely
    by its vertex shader (Tools/unreal/spindrift.hlsl). Game/ShipSpindrift copies
    M_Ocean's parameters onto it each frame, so the names here are M_Ocean's."""
    material = new_material("M_Spindrift")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    white = linear_default()
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    clamp = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
    f1, f2, f3 = (unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    row = [0]

    def texture(name, shared):
        row[0] += 1
        return node(material, unreal.MaterialExpressionTextureObjectParameter, -1600, -400 + row[0] * 60, parameter_name=name,
                    texture=white, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, sampler_source=shared)

    def scalar(name, value):
        row[0] += 1
        return node(material, unreal.MaterialExpressionScalarParameter, -1400, -400 + row[0] * 60, parameter_name=name, default_value=value)

    def vector(name, value):
        row[0] += 1
        y = -400 + row[0] * 60
        source = node(material, unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=name, default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -1250, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        return four

    inputs = [("Corner", node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -560, coordinate_index=0)),
              ("Id", node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -500, coordinate_index=1)),
              ("Cam", node(material, unreal.MaterialExpressionCameraPositionWS, -1400, -620)),
              ("Act", node(material, unreal.MaterialExpressionActorPositionWS, -1400, -680))]
    inputs += [("X%d%d" % (k, t), texture("X%d%d" % (k, t), wrap)) for k in range(2) for t in range(3)]
    inputs += [("ShelterCurve", texture("ShelterCurve", clamp)), ("FoamMap", texture("FoamMap", clamp))]
    for name, value in (("Grid", (128.0, 6.0, 0.0, 0.0)), ("Origin", (0.0, 0.0, 0.0, 0.0)), ("TileSize", (1134.0, 185.0, 29.4, 0.0)),
                        ("TileOff01", (0.0, 0.0, 0.0, 0.0)), ("TileOff2", (0.0, 0.0, 0.0, 0.0)), ("SeaBlend", (1.0, 0.0, 0.0, 0.0)),
                        ("FoamBox", (0.0, 0.0, 1024.0, 0.0)), ("WindDir", (0.64, 0.77, 0.0, 0.0))):
        inputs.append((name, vector(name, value)))
    for name, value in (("Shelter", 0.8), ("SimTime", 0.0), ("Wind", 18.0), ("Spume", 0.0)):
        inputs.append((name, scalar(name, value)))
    code = open(os.path.join(PROJECT, "Tools", "unreal", "spindrift.hlsl")).read()
    place = custom(material, -700, -300, "Spindrift", code, inputs, f3, [("Puff", f2)])
    mel.connect_material_property(place, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    carry = node(material, unreal.MaterialExpressionVertexInterpolator, -400, 0)
    link(place, carry, "", "Puff")
    up = node(material, unreal.MaterialExpressionConstant3Vector, -700, 300, constant=unreal.LinearColor(0, 0, 1, 0))
    full = node(material, unreal.MaterialExpressionConstant, -700, 380, r=1.0)
    ambient = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -500, 300)
    link(up, ambient, "Direction")
    link(full, ambient, "Roughness")
    sun = vector("SunDirection", (-0.469, -0.611, 0.637, 0.0))
    sun_colour = vector("SunColour", (2.5, 2.3, 2.05, 0.0))
    uv = node(material, unreal.MaterialExpressionTextureCoordinate, -500, 100, coordinate_index=0)
    look = custom(material, -200, 100, "Spindrift look",
                  # A torn wisp, not a disc: soft round the edge, broken up by three octaves of
                  # noise drawn out along the wind (the quad's x), different in each puff;
                  # white, lit by the sky and the sun.
                  "float2 c = UV * 2.0 - 1.0; float m = saturate(1.0 - dot(c, c)); m *= m;\n"
                  "float v = 0, amp = 0.62;\n"
                  "for (int o = 0; o < 3; o++) {\n"
                  "  float2 g = UV * float2(1.5, 10.0) * exp2(o) + Puff.y * (13.0 + o * 5.0);\n"
                  "  float2 i = floor(g), f = frac(g); f = f * f * (3 - 2 * f);\n"
                  "  float4 r = frac(sin(float4(dot(i, float2(12.9898, 78.233)), dot(i + float2(1, 0), float2(12.9898, 78.233)),\n"
                  "      dot(i + float2(0, 1), float2(12.9898, 78.233)), dot(i + 1, float2(12.9898, 78.233)))) * 43758.5453);\n"
                  "  v += amp * lerp(lerp(r.x, r.y, f.x), lerp(r.z, r.w, f.x), f.y); amp *= 0.5; }\n"
                  "Colour = (Ambient * 1.05 + SunColour.rgb * saturate(SunDirection.z) * 0.3) * float3(0.97, 0.99, 1.0);\n"
                  "return saturate(m * smoothstep(0.45, 1.0, v + 0.3 * m) * Puff.x * 0.3);",
                  [("UV", uv), ("Puff", carry), ("Ambient", ambient), ("SunDirection", sun), ("SunColour", sun_colour)], f1, [("Colour", f3)])
    mel.connect_material_property(look, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(look, "Colour", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Spindrift")


def wake_field_materials():
    """M_WakeSrc, M_WakeStep and M_WakeDraw: the wave simulation every boat near
    the camera makes its wake in, on the graphics card (Game/ShipWakeField,
    Tools/unreal/wake_*.hlsl). Each draws a render target, a cell a pixel."""
    white = linear_default()
    clamp = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

    def make(name, file, textures, vectors, scalars):
        material = new_material(name)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        # (The waves go below sea level: without this the engine clips them at zero.)
        material.set_editor_property("allow_negative_emissive_color", True)
        row = [0]
        inputs = [("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -500, coordinate_index=0))]
        for t in textures:
            row[0] += 1
            inputs.append((t, node(material, unreal.MaterialExpressionTextureObjectParameter, -1600, -400 + row[0] * 60, parameter_name=t,
                                   texture=white, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, sampler_source=clamp)))
        for v, value in vectors:
            row[0] += 1
            y = -400 + row[0] * 60
            source = node(material, unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=v, default_value=unreal.LinearColor(*value))
            four = node(material, unreal.MaterialExpressionAppendVector, -1250, y)
            link(source, four, "A")
            link(source, four, "B", "A")
            inputs.append((v, four))
        for sname, value in scalars:
            row[0] += 1
            inputs.append((sname, node(material, unreal.MaterialExpressionScalarParameter, -1400, -400 + row[0] * 60, parameter_name=sname, default_value=value)))
        code = open(os.path.join(PROJECT, "Tools", "unreal", file)).read()
        out = custom(material, -700, 0, name, code, inputs, f3)
        mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        mel.recompile_material(material)
        library.save_asset("/Game/Materials/" + name)

    boats = []
    for k in range(16):
        boats += [("BoatP%d" % k, (0.0, 0.0, 0.0, -1.0)), ("BoatD%d" % k, (1.0, 1.0, 0.0, 0.0)), ("BoatE%d" % k, (0.0, 0.0, 1.0, 0.0)),
                  ("BoatF%d" % k, (-1.0, 1.0, 0.0, 0.0))]
    make("M_WakeSrc", "wake_src.hlsl", ["State"], [("Grid", (1024.0, 0.7, 0.0, 0.0))] + boats, [])
    make("M_WakeStep", "wake_step.hlsl", ["State", "Src"], [("Grid", (1024.0, 0.7, 0.0, 0.0)), ("Step", (2.0, 1.0, 0.02, 1.0 / 30))], [("FoamFade", 0.997)])
    make("M_WakeDraw", "wake_draw.hlsl", ["State"], [("Grid", (1024.0, 0.7, 0.0, 0.0))], [])
    scars = []
    for k in range(16):
        scars += [("ScarA%d" % k, (0.0, 0.0, 0.0, 0.0)), ("ScarB%d" % k, (1.0, 0.0, 0.0, -1.0))]
    make("M_WakeScar", "wake_scar.hlsl", ["State"], [("Grid", (1024.0, 5.0, 0.0, 0.0)), ("Fade", (1.0, 1.0, 1.0, 0.0))] + scars, [])
    make("M_WakeScarDraw", "wake_scar_draw.hlsl", ["State"], [("Grid", (1024.0, 5.0, 0.0, 0.0))], [])


def ocean_material():
    shader = {}
    folder = os.path.join(PROJECT, "Tools", "unreal")
    # The beaches' sea bed and surf (surf.hlsl) go in front of each.
    shared = open(os.path.join(folder, "surf.hlsl")).read()
    for name in ("ocean_offset", "ocean_normal", "ocean_colour"):
        shader[name] = shared + "\n" + open(os.path.join(folder, name + ".hlsl")).read()
    shader["ocean_colour"] = open(os.path.join(folder, "clouds.hlsl")).read() + "\n" + shader["ocean_colour"]

    material = new_material("M_Ocean")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    # Full 32-bit floats in the pixel shader: the wake's pattern position runs
    # to thousands of metres, which half floats keep only to the nearest 2 to
    # 4 m, and the wake's foam came out in square blocks that size.
    material.set_editor_property("float_precision_mode", unreal.MaterialFloatPrecisionMode.MFPM_FULL)
    white = linear_default()
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    f2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    f4 = unreal.CustomMaterialOutputType.CMOT_FLOAT4
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    clamp = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
    row = [0]

    def texture(name, shared=None):
        # The game's own textures share two samplers (Metal allows sixteen).
        row[0] += 1
        expression = node(material, unreal.MaterialExpressionTextureObjectParameter, -1600, -400 + row[0] * 60,
                          parameter_name=name, texture=white, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        if shared is not None:
            expression.set_editor_property("sampler_source", shared)
        return expression

    def scalar(name, value):
        row[0] += 1
        return node(material, unreal.MaterialExpressionScalarParameter, -1400, -400 + row[0] * 60, parameter_name=name, default_value=value)

    def vector(name, value):
        row[0] += 1
        y = -400 + row[0] * 60
        source = node(material, unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=name,
                      default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -1250, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        return four

    metres = node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -500, coordinate_index=0)
    spacing = node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -440, coordinate_index=1)
    depth = texture("Depth")
    shore = texture("Shore")
    near = texture("Near", clamp)  # the shore map round the camera, fine (Game/ShipOcean)
    sea_x = {(s, t): texture("X%d%d" % (s, t), wrap) for s in range(2) for t in range(3)}
    sea_d = {(s, t): texture("D%d%d" % (s, t), wrap) for s in range(2) for t in range(3)}
    history = [texture("Hist%d" % h, wrap) for h in range(3)]
    wake = texture("Wake", clamp)
    under = texture("Under", clamp)  # the boats on their own (Game/ShipUnderwater)
    shelter_curve = texture("ShelterCurve", clamp)  # each tile's share of the waves against shelter
    foam_map = texture("FoamMap", clamp)  # the foam remembered round the camera (M_FoamAccum)
    foam_detail = texture("FoamDetail", wrap)  # bubbles, lumps, streaks, speckle (SimCore/FoamDetail)
    ripple = texture("Ripple", wrap)  # the small waves, 11 m across (M_Ripple, drawn each frame)
    ripple_fine = texture("RippleFine", wrap)  # and 3.1 m across
    ripple_gain = scalar("RippleGain", 1.3)
    foam_box = vector("FoamBox", (0.0, 0.0, 1024.0, 0.0))
    # Every boat's wake, on two grids round the camera (Game/ShipWakeField): height and foam,
    # and where each grid lies (centre, size, cells across; 0 off).
    wake_f = texture("WakeF", clamp)
    wake_c = texture("WakeC", clamp)
    wake_box_f = vector("WakeBoxF", (0.0, 0.0, 700.0, 0.0))
    scar = texture("Scar", clamp)  # the long wake: bubbles and slick for kilometres (Tools/unreal/wake_scar.hlsl)
    scar_box = vector("ScarBox", (0.0, 0.0, 5000.0, 0.0))
    wake_box_c = vector("WakeBoxC", (0.0, 0.0, 2800.0, 0.0))
    clouds = texture("Clouds", wrap)  # the cloud layer's map (SimCore/CloudField, Tools/unreal/clouds.hlsl)
    cloud_p = vector("CloudP", (0.0, 0.0, 0.0, 0.0))  # its drift (squares), cover, and how much shows
    cloud_l = vector("CloudL", (2.6, 2.55, 2.45, 0.0))  # the light on it
    world_pos = node(material, unreal.MaterialExpressionWorldPosition, -1400, -560)
    j_parts = vector("JParts", (0.01, 0.01, 0.14, 0.0))  # tiles 0 and 1's shares of sigmaJ squared, and sigmaJ
    depth_box = vector("DepthBox", (0.0, 0.0, 1.0, 1.0))
    shore_box = vector("ShoreBox", (1e9, 1e9, 12000.0, 12000.0))
    near_box = vector("NearBox", (1e9, 1e9, 2048.0, 0.0))  # its corner, size, and whether it is made yet
    surf_p = vector("SurfP", (0.7, 8.0, 0.0, 0.0))  # the surf's height (m) and period (s) (SimCore/Surf)
    origin = vector("Origin", (0.0, 0.0, 0.0, 0.0))
    wind_dir = vector("WindDir", (0.64, 0.77, 0.0, 0.0))
    tile_size = vector("TileSize", (1134.0, 185.0, 29.4, 0.0))
    tile_off01 = vector("TileOff01", (0.0, 0.0, 0.0, 0.0))
    tile_off2 = vector("TileOff2", (0.0, 0.0, 0.0, 0.0))
    blend = vector("SeaBlend", (1.0, 0.0, 0.0, 0.0))
    foam_p = vector("FoamP", (-1.0, 0.1, 4.0, 0.0))
    foam_tau = vector("FoamTau", (1.0, 2.0, 4.0, 0.0))
    wake_box = vector("WakeBox", (0.0, 0.0, 0.0, 1.0 / 512))
    wake_anchor = vector("WakeAnchor", (0.0, 0.0, 0.0, 0.0))
    boil = scalar("BoilScale", 2.0)
    shelter = scalar("Shelter", 0.8)
    time = scalar("SimTime", 0.0)
    wind = scalar("Wind", 18.0)
    sig_height = scalar("SigHeight", 1.5)
    chop_slope = scalar("ChopSlope", 1.0)  # the chop tiles drawn steeper (ShipOcean.cpp, ChopSlope)
    under_on = scalar("UnderOn", 0.0)
    under_gain = scalar("UnderGain", 1.0)
    water_debug = scalar("WaterDebug", 0.0)
    # Sky blur cap, lift of the reflection with roughness, water colour and reflection strength.
    water_tune = vector("WaterTune", (0.14, 0.0, 1.3, 1.4))
    # Matches the level's sun (setup of the level, below).
    sun = vector("SunDirection", (-0.469, -0.611, 0.637, 0.0))
    sun_colour = vector("SunColour", (2.5, 2.3, 2.05, 0.0))

    def tiles(kind):
        return [("%s%d%d" % (kind, s, t), (sea_x if kind == "X" else sea_d)[(s, t)]) for s in range(2) for t in range(3)]

    offset = custom(material, -700, -500, "Ocean waves", shader["ocean_offset"], [
        ("P", metres), ("Spacing", spacing), ("Shore", shore), ("ShoreBox", shore_box), ("Origin", origin), ("Shelter", shelter),
        ("TileSize", tile_size), ("TileOff01", tile_off01), ("TileOff2", tile_off2), ("ShelterCurve", shelter_curve),
        ("SeaBlend", blend), ("Wake", wake), ("WakeBox", wake_box), ("Near", near), ("NearBox", near_box),
        ("Depth", depth), ("DepthBox", depth_box), ("SurfP", surf_p), ("SimTime", time),
        ("WakeF", wake_f), ("WakeC", wake_c), ("WakeBoxF", wake_box_f), ("WakeBoxC", wake_box_c)] + tiles("X"), f3)
    mel.connect_material_property(offset, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    view = node(material, unreal.MaterialExpressionCameraVectorWS, -1000, -100)
    normal = custom(material, -700, 100, "Ocean normal", shader["ocean_normal"], [
        ("P", metres), ("V", view), ("Shore", shore), ("ShoreBox", shore_box), ("Origin", origin), ("Shelter", shelter),
        ("SimTime", time), ("Wind", wind), ("WindDir", wind_dir), ("TileSize", tile_size), ("TileOff01", tile_off01),
        ("TileOff2", tile_off2), ("ShelterCurve", shelter_curve), ("SeaBlend", blend), ("Wake", wake), ("WakeBox", wake_box),
        ("WakeAnchor", wake_anchor), ("BoilScale", boil), ("FoamP", foam_p), ("FoamBox", foam_box), ("SigHeight", sig_height), ("ChopSlope", chop_slope), ("JParts", j_parts), ("WaterTune", water_tune), ("Ripple", ripple), ("RippleFine", ripple_fine), ("RippleGain", ripple_gain),
        ("Hist0", history[0]), ("Hist1", history[1]), ("Hist2", history[2]), ("Near", near), ("NearBox", near_box),
        ("Depth", depth), ("DepthBox", depth_box), ("SurfP", surf_p),
        ("WakeF", wake_f), ("WakeC", wake_c), ("WakeBoxF", wake_box_f), ("WakeBoxC", wake_box_c),
        ("Scar", scar), ("ScarBox", scar_box)] + tiles("X") + tiles("D"),
        f3, [("Reflection", f3), ("Roughness", f1), ("SkyRough", f1), ("Squeeze", f4), ("WakeData", f4), ("WakePos", f2), ("Height", f1),
             ("SlopeVar", f1)])

    sky = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -300, 200)
    link(normal, sky, "Direction", "Reflection")
    link(normal, sky, "Roughness", "SkyRough")
    up = node(material, unreal.MaterialExpressionConstant3Vector, -500, 450, constant=unreal.LinearColor(0, 0, 1, 0))
    full = node(material, unreal.MaterialExpressionConstant, -500, 550, r=1.0)
    ambient = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -300, 450)
    link(up, ambient, "Direction")
    link(full, ambient, "Roughness")

    screen = node(material, unreal.MaterialExpressionScreenPosition, -300, 650)
    pixel_z = node(material, unreal.MaterialExpressionPixelDepth, -300, 750)
    colour = custom(material, 100, 100, "Ocean colour", shader["ocean_colour"], [
        ("P", metres), ("N", normal), ("V", view), ("Sky", sky), ("Ambient", ambient),
        ("Roughness", (normal, "Roughness")), ("Squeeze", (normal, "Squeeze")), ("WakeData", (normal, "WakeData")),
        ("WakePos", (normal, "WakePos")), ("Height", (normal, "Height")), ("SlopeVar", (normal, "SlopeVar")),
        ("Depth", depth), ("DepthBox", depth_box),
        ("Shore", shore), ("ShoreBox", shore_box), ("Origin", origin), ("SunDirection", sun), ("SunColour", sun_colour),
        ("FoamP", foam_p), ("FoamTau", foam_tau), ("WindDir", wind_dir), ("SigHeight", sig_height), ("SimTime", time), ("JParts", j_parts),
        ("Under", under), ("UnderOn", under_on), ("UnderGain", under_gain), ("ScreenUV", (screen, "ViewportUV")), ("PixelZ", pixel_z),
        ("FoamMap", foam_map), ("FoamDetail", foam_detail), ("FoamBox", foam_box), ("WaterDebug", water_debug), ("WaterTune", water_tune),
        ("Near", near), ("NearBox", near_box), ("SurfP", surf_p), ("R", (normal, "Reflection")), ("WPos", world_pos),
        ("Clouds", clouds), ("CloudP", cloud_p), ("CloudL", cloud_l)], f3)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Ocean")


def ripple_material():
    """M_Ripple: one frame of the small waves (Tools/unreal/ripple.hlsl), drawn by
    Game/ShipOcean into a render target for each size of them."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "ripple.hlsl")).read()
    material = new_material("M_Ripple")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    waves = node(material, unreal.MaterialExpressionTextureObjectParameter, -1600, -300, parameter_name="Waves",
                 texture=linear_default(), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                 sampler_source=unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    inputs = [("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -400, coordinate_index=0)),
              ("Waves", waves)]
    for k, (name, value) in enumerate((("Row", 1.0), ("WaveCount", 0.0))):
        inputs.append((name, node(material, unreal.MaterialExpressionScalarParameter, -1400, -100 + k * 60,
                                  parameter_name=name, default_value=value)))
    out = custom(material, -700, 0, "Ripples", code, inputs, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Ripple")


def foam_material():
    """M_FoamAccum: one frame of the foam map (Tools/unreal/foam_accum.hlsl), drawn
    by Game/ShipOcean from the last frame's render target into the other."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "foam_accum.hlsl")).read()
    material = new_material("M_FoamAccum")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    white = linear_default()
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    clamp = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
    row = [0]

    def texture(name, shared):
        row[0] += 1
        return node(material, unreal.MaterialExpressionTextureObjectParameter, -1600, -400 + row[0] * 60, parameter_name=name,
                    texture=white, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, sampler_source=shared)

    def vector(name, value):
        row[0] += 1
        y = -400 + row[0] * 60
        source = node(material, unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=name,
                      default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -1250, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        return four

    inputs = [("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -500, coordinate_index=0)),
              ("Prev", texture("Prev", clamp))]
    inputs += [("X%d%d" % (s, t), texture("X%d%d" % (s, t), wrap)) for s in range(2) for t in range(2)]
    inputs += [("D%d%d" % (s, t), texture("D%d%d" % (s, t), wrap)) for s in range(2) for t in range(2)]
    inputs += [("ShelterCurve", texture("ShelterCurve", clamp)), ("Shore", texture("Shore", clamp))]
    row[0] += 1
    inputs.append(("Shelter", node(material, unreal.MaterialExpressionScalarParameter, -1400, -400 + row[0] * 60,
                                   parameter_name="Shelter", default_value=0.8)))
    for name, value in (("SeaBlend", (1.0, 0.0, 0.0, 0.0)), ("TileSize", (1134.0, 185.0, 29.4, 0.0)), ("BoxOff", (0.0, 0.0, 0.0, 0.0)),
                        ("ShoreBox", (1e9, 1e9, 12000.0, 12000.0)), ("FoamP", (-1.0, 0.1, 4.0, 0.0)), ("Box", (0.0, 0.0, 1024.0, 0.0)),
                        ("BoxWrap", (0.0, 0.0, 0.0, 0.0)), ("Streak", (1.0, 0.0, 0.0, 2.5)),
                        ("JParts", (0.01, 0.01, 0.14, 0.0))):
        inputs.append((name, vector(name, value)))
    for k in range(8):
        inputs.append(("Hull%d" % k, vector("Hull%d" % k, (0.0, 0.0, 1.0, 0.0))))
        inputs.append(("HullDim%d" % k, vector("HullDim%d" % k, (1.0, 1.0, 0.0, 1.0))))
        for part in ("HullSA%d", "HullSB%d", "HullPA%d", "HullPB%d"):
            inputs.append((part % k, vector(part % k, (0.0, 0.0, 0.0, 0.0))))
    out = custom(material, -700, 0, "Foam map", code, inputs, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_FoamAccum")


def bowwave_material():
    """The water a bow throws up (bowwave_*.hlsl): the game sets the vertex colour
    (R how white, G how full of bubbles, A how much the water shows), UV0 (metres
    aft of the stem, metres out) and the parameters, one instance a boat."""
    folder = os.path.join(PROJECT, "Tools", "unreal")
    normal_code = open(os.path.join(folder, "bowwave_normal.hlsl")).read()
    colour_code = open(os.path.join(folder, "bowwave_colour.hlsl")).read()
    material = new_material("M_BowWave")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

    def scalar(name, value, y):
        return node(material, unreal.MaterialExpressionScalarParameter, -1400, y, parameter_name=name, default_value=value)

    def vector(name, value, y):
        source = node(material, unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=name,
                      default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -1250, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        return four

    flow = node(material, unreal.MaterialExpressionTextureCoordinate, -1400, -500, coordinate_index=0)
    vertex = node(material, unreal.MaterialExpressionVertexColor, -1400, -400)
    normal = node(material, unreal.MaterialExpressionVertexNormalWS, -1400, -300)
    sign = node(material, unreal.MaterialExpressionTwoSidedSign, -1400, -250)
    view = node(material, unreal.MaterialExpressionCameraVectorWS, -1400, -200)
    flow_past = scalar("FlowPast", 0.0, -100)
    time = scalar("Time", 0.0, -40)
    grain = scalar("Grain", 1.0, 20)
    murk = scalar("Murk", 0.0, 80)
    sun = vector("SunDirection", (-0.469, -0.611, 0.637, 0.0), 160)
    sun_colour = vector("SunColour", (2.5, 2.3, 2.05, 0.0), 240)
    detail = node(material, unreal.MaterialExpressionTextureObjectParameter, -1400, 320, parameter_name="FoamDetail",
                  texture=linear_default(), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                  sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)

    where = node(material, unreal.MaterialExpressionWorldPosition, -1400, 400,
                 world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
    n = custom(material, -900, -300, "Bow wave normal", normal_code, [
        ("N", normal), ("Sign", sign), ("V", view), ("Flow", flow), ("FlowPast", flow_past), ("Time", time), ("Grain", grain)],
        f3, [("Reflection", f3)])
    sky = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -600, -200)
    link(n, sky, "Direction", "Reflection")
    rough = node(material, unreal.MaterialExpressionConstant, -800, -100, r=0.25)
    link(rough, sky, "Roughness")
    up = node(material, unreal.MaterialExpressionConstant3Vector, -800, 0, constant=unreal.LinearColor(0, 0, 1, 0))
    full = node(material, unreal.MaterialExpressionConstant, -800, 80, r=1.0)
    ambient = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -600, 0)
    link(up, ambient, "Direction")
    link(full, ambient, "Roughness")
    colour = custom(material, -300, -200, "Bow wave colour", colour_code, [
        ("n", n), ("V", view), ("Sky", sky), ("Ambient", ambient), ("SunDirection", sun), ("SunColour", sun_colour),
        ("Murk", murk), ("Flow", flow), ("FlowPast", flow_past), ("Time", time), ("Grain", grain), ("WPos", where),
        ("Foam", (vertex, "R")), ("Churn", (vertex, "G")), ("Body", (vertex, "A")), ("FoamDetail", detail)], f3, [("Opacity", f1)])
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(colour, "Opacity", unreal.MaterialProperty.MP_OPACITY)
    # Drawn a little toward the camera, so the sea's coarser mesh doesn't ride over its foot.
    nearer = custom(material, -300, 300, "Toward the camera",
                    "float d = length(P); return -P / max(d, 1.0) * min(6.0 + d * 0.004, d * 0.3);", [("P", where)], f3)
    wire(nearer, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_BowWave")


def ribbon_material():
    """Foam trails behind the other boats and the traffic (ribbon_colour.hlsl):
    UV0 across and along, the vertex alpha their age, lit by the sky and the sun."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "ribbon_colour.hlsl")).read()
    material = new_material("M_Ribbon")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    uv = node(material, unreal.MaterialExpressionTextureCoordinate, -900, -100, coordinate_index=0)
    vertex = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    up = node(material, unreal.MaterialExpressionConstant3Vector, -1100, 150, constant=unreal.LinearColor(0, 0, 1, 0))
    full = node(material, unreal.MaterialExpressionConstant, -1100, 250, r=1.0)
    ambient = node(material, unreal.MaterialExpressionSkyLightEnvMapSample, -900, 150)
    link(up, ambient, "Direction")
    link(full, ambient, "Roughness")
    suns = []
    for name, value, y in (("SunDirection", (-0.469, -0.611, 0.637, 0.0), 300), ("SunColour", (2.5, 2.3, 2.05, 0.0), 380)):
        source = node(material, unreal.MaterialExpressionVectorParameter, -1100, y, parameter_name=name, default_value=unreal.LinearColor(*value))
        four = node(material, unreal.MaterialExpressionAppendVector, -900, y)
        link(source, four, "A")
        link(source, four, "B", "A")
        suns.append(four)
    colour = custom(material, -500, 0, "Ribbon", code, [("UV", uv), ("Alpha", (vertex, "A")), ("Ambient", ambient),
                                                        ("SunDirection", suns[0]), ("SunColour", suns[1])],
                    unreal.CustomMaterialOutputType.CMOT_FLOAT3, [("Opacity", unreal.CustomMaterialOutputType.CMOT_FLOAT1)])
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(colour, "Opacity", unreal.MaterialProperty.MP_OPACITY)
    # Drawn a little toward the camera, as the browser's polygon offset does: the sea's
    # mesh coarsens with distance and would otherwise ride over the trail's 6 cm lift.
    where = node(material, unreal.MaterialExpressionWorldPosition, -900, 500)
    camera = node(material, unreal.MaterialExpressionCameraPositionWS, -900, 600)
    nearer = custom(material, -500, 500, "Toward the camera",
                    "float3 v = C - P; float d = length(v); return v / max(d, 1.0) * min(40.0 + d * 0.012, d * 0.5);",
                    [("P", where), ("C", camera)], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(nearer, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Ribbon")


ROAD_SURFACES = ["AspMain", "AspStreet", "Walk", "Walk2", "Pavers", "Lawn", "Wild", "Concrete", "OldConcrete"]
ROAD_SOURCE = os.path.join(PROJECT, "Tools", "textures", "ground")


def road_textures(names=ROAD_SURFACES):
    """Bring in the road scans (Tools/textures/ground.py packs them) as
    /Game/Textures/Ground/T_<surface>_C (colour, roughness in alpha) and _N."""
    for name in names:
        for letter in "CN":
            target = "T_%s_%s" % (name, letter)
            source = os.path.join(ROAD_SOURCE, target + ".png")
            path = "/Game/Textures/Ground/" + target
            if not os.path.exists(source):
                log("no %s: run Tools/textures/ground.py" % source)
                continue
            if library.does_asset_exist(path) and not os.environ.get("SHIPSIM_REIMPORT"):
                continue
            task = unreal.AssetImportTask()
            task.filename = source
            task.destination_path = "/Game/Textures/Ground"
            task.destination_name = target
            task.automated = True
            task.replace_existing = True
            task.save = False
            assets.import_asset_tasks([task])
            texture = library.load_asset(path)
            texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
            if letter == "C":
                texture.set_editor_property("srgb", True)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            else:
                texture.set_editor_property("srgb", False)
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                texture.set_editor_property("flip_green_channel", False)
            library.save_asset(path)


def road_material():
    """The real roads (SimCore/Roads, road.hlsl): scanned asphalt with lane
    markings, sidewalks and grass verges, bridge concrete and causeway rock, from
    the mesh's UVs. Two-sided: the parapets and piers are single faces."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "road.hlsl")).read()
    material = new_material("M_Road")
    material.set_editor_property("two_sided", True)
    material.set_editor_property("tangent_space_normal", False)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    inputs = []
    y = -900
    for name in ROAD_SURFACES:
        for letter, kind in (("C", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), ("N", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)):
            texture = library.load_asset("/Game/Textures/Ground/T_%s_%s" % (name, letter))
            if texture is None:
                raise RuntimeError("no T_%s_%s: run Tools/textures/ground.py, then this step" % (name, letter))
            expression = node(material, unreal.MaterialExpressionTextureObjectParameter, -1300, y, parameter_name=name + letter,
                              texture=texture, sampler_type=kind)
            expression.set_editor_property("sampler_source", wrap)
            inputs.append((name + letter, expression))
            y += 60
    inputs += [("UV%d" % i, node(material, unreal.MaterialExpressionTextureCoordinate, -900, -200 + 80 * i, coordinate_index=i)) for i in range(4)]
    inputs += [
        ("WorldPos", node(material, unreal.MaterialExpressionWorldPosition, -900, 140)),
        ("NG", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 200)),
        ("PD", node(material, unreal.MaterialExpressionPixelDepth, -900, 260)),
    ]
    road = custom(material, -500, 0, "Road", code, inputs, f3, [("N", f3), ("Roughness", f1), ("AO", f1)])
    mel.connect_material_property(road, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(road, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(road, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(road, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Road")


def ground_material():
    """The islands' open land (Tools/unreal/ground.hlsl, on Game/ShipWorld's island
    tops): their vertex colour with the grain of the grass scans. Falls back to
    M_Land in the game when missing."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "ground.hlsl")).read()
    material = new_material("M_Ground")
    material.set_editor_property("tangent_space_normal", False)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    inputs = []
    y = -400
    for name in ("Lawn", "Wild"):
        for letter, kind in (("C", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), ("N", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)):
            texture = library.load_asset("/Game/Textures/Ground/T_%s_%s" % (name, letter))
            if texture is None:
                raise RuntimeError("no T_%s_%s: run Tools/textures/ground.py, then the roads step" % (name, letter))
            expression = node(material, unreal.MaterialExpressionTextureObjectParameter, -1100, y, parameter_name=name + letter,
                              texture=texture, sampler_type=kind)
            expression.set_editor_property("sampler_source", wrap)
            inputs.append((name + letter, expression))
            y += 60
    vertex_colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs += [
        ("VC", vertex_colour),
        ("VW", (vertex_colour, "A")),
        ("WorldPos", node(material, unreal.MaterialExpressionWorldPosition, -900, 80)),
        ("NG", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 140)),
        ("PD", node(material, unreal.MaterialExpressionPixelDepth, -900, 200)),
    ]
    ground = custom(material, -500, 0, "Ground", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    mel.connect_material_property(ground, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(ground, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(ground, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    shine = node(material, unreal.MaterialExpressionConstant, -400, 300, r=0.2)
    mel.connect_material_property(shine, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Ground")


def scan_inputs(material, names, x=-1300):
    """The road scans named (Tools/textures/ground.py), colour and normal each, as
    texture objects on the shared wrap sampler, for a Custom node."""
    wrap = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    inputs, y = [], -600
    for name in names:
        for letter, kind in (("C", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), ("N", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)):
            texture = library.load_asset("/Game/Textures/Ground/T_%s_%s" % (name, letter))
            if texture is None:
                raise RuntimeError("no T_%s_%s: run Tools/textures/ground.py, then the roads step" % (name, letter))
            expression = node(material, unreal.MaterialExpressionTextureObjectParameter, x, y, parameter_name=name + letter,
                              texture=texture, sampler_type=kind)
            expression.set_editor_property("sampler_source", wrap)
            inputs.append((name + letter, expression))
            y += 60
    return inputs


def seawall_material():
    """The town's seawalls (Tools/unreal/seawall.hlsl, on the shore meshes where an
    ordinary shore runs along a road)."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "seawall.hlsl")).read()
    material = new_material("M_Seawall")
    material.set_editor_property("tangent_space_normal", False)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    inputs = scan_inputs(material, ("OldConcrete", "Concrete"))
    inputs += [
        ("VA", node(material, unreal.MaterialExpressionTextureCoordinate, -900, -100, coordinate_index=1)),
        ("VD", node(material, unreal.MaterialExpressionTextureCoordinate, -900, -20, coordinate_index=2)),
        ("VT", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 60, coordinate_index=3)),
        ("VC", node(material, unreal.MaterialExpressionVertexColor, -900, 140)),
        ("WorldPos", node(material, unreal.MaterialExpressionWorldPosition, -900, 220)),
        ("NG", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 280)),
        ("PD", node(material, unreal.MaterialExpressionPixelDepth, -900, 340)),
    ]
    wall = custom(material, -500, 0, "Seawall", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    mel.connect_material_property(wall, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(wall, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(wall, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Seawall")


def built_material():
    """Concrete things in vertex colours (Tools/unreal/built.hlsl): the docking
    job's pier."""
    code = open(os.path.join(PROJECT, "Tools", "unreal", "built.hlsl")).read()
    material = new_material("M_Built")
    material.set_editor_property("tangent_space_normal", False)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    inputs = scan_inputs(material, ("Concrete", "OldConcrete"))
    inputs += [
        ("VC", node(material, unreal.MaterialExpressionVertexColor, -900, 0)),
        ("WorldPos", node(material, unreal.MaterialExpressionWorldPosition, -900, 80)),
        ("NG", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 140)),
    ]
    built = custom(material, -500, 0, "Built", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    mel.connect_material_property(built, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(built, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(built, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_Built")


# --- Channel marks, beacons and lighthouses -------------------------------------
# Tools/navaids/models.py writes the generated ones (kept in git) and, from the
# user's PK25 FBX in Tools/navaids/pk25 (not kept in git), the PK25 buoy, its
# textures and a green twin of its paint. All of it goes in /Game/Navaids; the
# PK25 parts in /Game/Navaids/PK25, which git leaves out.
NAVAIDS = os.path.join(PROJECT, "Tools", "navaids")
NAV = "/Game/Navaids"


def nav_material(name):
    path = NAV + "/" + name
    if library.does_asset_exist(path):
        material = library.load_asset(path)
        mel.delete_all_material_expressions(material)
    else:
        material = assets.create_asset(name, NAV, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("used_with_instanced_static_meshes", True)
    material.set_editor_property("used_with_nanite", True)
    return material


def nav_paint_material():
    """The generated marks' paint: their vertex colour, roughness 0.6. A corner
    with alpha 0 is a lamp's lens: it glows by LampGlow plus the instance's
    custom data 0 (both 0 unless the game sets them)."""
    material = nav_material("M_NavPaint")
    colour = node(material, unreal.MaterialExpressionVertexColor, -700, 0)
    glow = node(material, unreal.MaterialExpressionScalarParameter, -700, 200, parameter_name="LampGlow", default_value=0.0)
    data = node(material, unreal.MaterialExpressionPerInstanceCustomData, -700, 300, data_index=0)
    rough = node(material, unreal.MaterialExpressionScalarParameter, -400, 250, parameter_name="Roughness", default_value=0.6)
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    paint = custom(material, -350, 0, "NavPaint",
                   "Glow = C.rgb * (1 - A) * max(G + D, 0);\n"
                   "return C.rgb;",
                   [("C", colour), ("A", (colour, "A")), ("G", glow), ("D", data)], f3, [("Glow", f3)])
    mel.connect_material_property(paint, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(paint, "Glow", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(material)
    library.save_asset(NAV + "/M_NavPaint")
    return material


def nav_white():
    """A 4x4 white mask texture (linear): the textured material's default roughness and metal."""
    target = NAV + "/T_NavWhite"
    if library.does_asset_exist(target):
        return library.load_asset(target)
    import struct, zlib
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + b"\xff" * 12 for _ in range(4))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, "T_NavWhite.png")
    open(path, "wb").write(png)
    return nav_texture(path, NAV, "M")


def nav_textured_material():
    """For the PK25 buoy: colour, normal, roughness and metal maps."""
    material = nav_material("M_NavTextured")
    white = library.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    mask = nav_white()
    base = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -500, -200, parameter_name="Base", texture=white,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -500, 50, parameter_name="Normal", texture=flat,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    rough = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -500, 300, parameter_name="Rough", texture=mask,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    metal = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -500, 550, parameter_name="Metal", texture=mask,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_property(base, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(rough, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metal, "R", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(material)
    library.save_asset(NAV + "/M_NavTextured")
    return material


def nav_import(source, final, nanite, material=None):
    """Bring in one glb (its mesh named as the file) as the static mesh `final`,
    over the old one if it is there; no materials of its own."""
    name = final.split("/")[-1]
    folder = final.rsplit("/", 1)[0]
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.get_editor_property("mesh_pipeline").set_editor_property(
        "combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    # The paint is in the vertex colours.
    pipeline.get_editor_property("common_meshes_properties").set_editor_property(
        "vertex_color_import_option", unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE)
    try:
        pipeline.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    except Exception as error:
        log("navaids: the glb's own material comes in too (%s)" % error)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = stack
    assets.import_asset_tasks([task])
    mesh = library.load_asset(final) if library.does_asset_exist(final) else None
    if not isinstance(mesh, unreal.StaticMesh):
        unreal.log_error("SHIPSIM %s: no static mesh %s after importing %s" % (name, final, source))
        return None
    settings = mesh.get_editor_property("nanite_settings")
    settings.set_editor_property("enabled", nanite)
    mesh.set_editor_property("nanite_settings", settings)
    if material:
        for i in range(len(mesh.get_editor_property("static_materials"))):
            mesh.set_material(i, material)
    library.save_asset(final)
    return mesh


def nav_log(mesh):
    box = mesh.get_bounding_box()
    slots = [str(m.get_editor_property("material_interface").get_name()) if m.get_editor_property("material_interface") else "-"
             for m in mesh.get_editor_property("static_materials")]
    log("navaid %s: %d triangles%s, X %.1f..%.1f Y %.1f..%.1f Z %.1f..%.1f cm, %s" % (
        mesh.get_name(), mesh.get_num_triangles(0),
        " (Nanite)" if mesh.get_editor_property("nanite_settings").get_editor_property("enabled") else "",
        box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z, ", ".join(slots)))


def nav_texture(path, folder, kind):
    """C colour (sRGB), N normal (DirectX, as the PK25's), M a mask (linear)."""
    name = os.path.splitext(os.path.basename(path))[0]
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    target = folder + "/" + name
    texture = library.load_asset(target)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    if kind == "C":
        texture.set_editor_property("srgb", True)
    elif kind == "N":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    else:
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    library.save_asset(target)
    return texture


def import_navaids():
    paint = nav_paint_material()
    source = os.path.join(NAVAIDS, "models")
    for file in sorted(os.listdir(source)):
        if file.endswith(".glb"):
            mesh = nav_import(os.path.join(source, file), NAV + "/" + os.path.splitext(file)[0], False, paint)
            if mesh:
                nav_log(mesh)
    build = os.path.join(NAVAIDS, "pk25", "build")
    glb = os.path.join(build, "SM_NavBuoy_PK25.glb")
    if not os.path.exists(glb):
        if os.path.isdir(os.path.join(NAVAIDS, "pk25")):
            log("navaids: no %s: run Tools/navaids/models.py first" % glb)
        else:
            log("navaids: no PK25 buoy (Tools/navaids/pk25), the pillar buoys stand in")
        return
    folder = NAV + "/PK25"
    parent = nav_textured_material()
    tex = {k: nav_texture(os.path.join(build, "T_NavBuoy_PK25_%s.png" % k), folder, kind)
           for k, kind in (("BaseColor", "C"), ("Green_BaseColor", "C"), ("Normal", "N"), ("Roughness", "M"), ("Metallic", "M"))}
    made = {}
    for slot, base in (("Red", "BaseColor"), ("Green", "Green_BaseColor")):
        path = folder + "/MI_NavBuoy_" + slot
        if library.does_asset_exist(path):
            mi = library.load_asset(path)
        else:
            mi = assets.create_asset("MI_NavBuoy_" + slot, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, parent)
        mel.set_material_instance_texture_parameter_value(mi, "Base", tex[base])
        mel.set_material_instance_texture_parameter_value(mi, "Normal", tex["Normal"])
        mel.set_material_instance_texture_parameter_value(mi, "Rough", tex["Roughness"])
        mel.set_material_instance_texture_parameter_value(mi, "Metal", tex["Metallic"])
        library.save_asset(path)
        made[slot] = mi
    mesh = nav_import(glb, folder + "/SM_NavBuoy_PK25", True, made["Red"])
    if mesh:
        nav_log(mesh)


# --- Marinas -------------------------------------------------------------------
# The free Fab models of Tools/marinas/assets.json (docks, marina buildings,
# moored boats, dockside props), gathered by Tools/marinas/gather.py into
# $SHIPSIM_ASSETS/Fab/<slug>. Each comes in as one mesh, /Game/Marinas/<slug>/
# SM_<slug>, wearing its own materials; its size goes to
# Saved/Marinas/bounds.json for Tools/marinas/layout.py.
MARINAS = os.path.join(PROJECT, "Tools", "marinas")
FAB = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Fab", "Marinas")


def marina_source(slug):
    """The model file of one gathered asset: a .glb, else .gltf, else .fbx, else .obj."""
    folder = os.path.join(FAB, slug)
    found = {}
    for root, _, files in os.walk(folder):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in (".glb", ".gltf", ".fbx", ".obj"):
                found.setdefault(ext, os.path.join(root, f))
    for ext in (".glb", ".gltf", ".fbx", ".obj"):
        if ext in found:
            return found[ext]
    return None


def import_marinas():
    table = json.load(open(os.path.join(MARINAS, "assets.json")))
    only = os.environ.get("SHIPSIM_MARINAS", "").split()
    bounds_path = os.path.join(PROJECT, "Saved", "Marinas", "bounds.json")
    os.makedirs(os.path.dirname(bounds_path), exist_ok=True)
    bounds = json.load(open(bounds_path)) if os.path.exists(bounds_path) else {}
    for a in table["assets"]:
        slug = a["slug"]
        if (only and slug not in only) or a.get("skip"):
            continue
        source = marina_source(slug)
        if not source:
            log("marinas: no %s: run Tools/marinas/gather.py" % slug)
            continue
        folder = "/Game/Marinas/" + slug
        final = folder + "/SM_" + slug
        if library.does_asset_exist(final) and not os.environ.get("SHIPSIM_REIMPORT"):
            mesh = library.load_asset(final)
        else:
            if library.does_directory_exist(folder):
                library.delete_directory(folder)
            pipeline = unreal.InterchangeGenericAssetsPipeline()
            pipeline.get_editor_property("mesh_pipeline").set_editor_property(
                "combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
            stack = unreal.InterchangePipelineStackOverride()
            stack.add_pipeline(pipeline)
            task = unreal.AssetImportTask()
            task.filename = source
            task.destination_path = folder
            task.automated = True
            task.replace_existing = True
            task.save = False
            task.options = stack
            assets.import_asset_tasks([task])
            meshes = [library.load_asset(p) for p in library.list_assets(folder, recursive=True)]
            meshes = [m for m in meshes if isinstance(m, unreal.StaticMesh)]
            if len(meshes) != 1:
                unreal.log_error("SHIPSIM marinas %s: %d meshes from %s" % (slug, len(meshes), source))
                if not meshes:
                    continue
                meshes.sort(key=lambda m: -m.get_num_triangles(0))
            library.rename_asset(meshes[0].get_path_name().split(".")[0], final)
            mesh = library.load_asset(final)
            # The dense ones (scans, high-poly models) as Nanite; the rest as they are.
            settings = mesh.get_editor_property("nanite_settings")
            settings.set_editor_property("enabled", mesh.get_num_triangles(0) > 60000)
            mesh.set_editor_property("nanite_settings", settings)
            for p in library.list_assets(folder, recursive=True):
                library.save_asset(p)
        box = mesh.get_bounding_box()
        bounds[slug] = {"min": [box.min.x, box.min.y, box.min.z], "max": [box.max.x, box.max.y, box.max.z],
                        "triangles": mesh.get_num_triangles(0),
                        "nanite": mesh.get_editor_property("nanite_settings").get_editor_property("enabled"),
                        "source": os.path.basename(source)}
        log("marina %s: %d triangles%s, X %.0f..%.0f Y %.0f..%.0f Z %.0f..%.0f cm, from %s" % (
            slug, bounds[slug]["triangles"], " (Nanite)" if bounds[slug]["nanite"] else "",
            box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z, os.path.basename(source)))
    json.dump(bounds, open(bounds_path, "w"), indent=1, sort_keys=True)
    log("marinas: %d sizes in %s" % (len(bounds), bounds_path))


# --- Landmarks ----------------------------------------------------------------
# The real buildings modelled one by one (Tools/landmarks: kit.py, colony.py,
# ...; build.py writes Tools/landmarks/models/SM_<Name>.glb, kept in git). Each
# comes in as /Game/Landmarks/SM_<Name>, one material slot per kind of surface
# (kit.MATERIALS), each slot given its M_Landmark<Kind>: paint colours are in
# the vertex colour, and its alpha means something to each (kit.py).
LANDMARKS = os.path.join(PROJECT, "Tools", "landmarks")
LM = "/Game/Landmarks"
LM_KINDS = ["Stucco", "Paint", "Curtain", "Glass", "Neon", "Fabric", "Stone", "Ground",
            "Marble", "Coral", "Tile", "Bronze", "BlockDim", "Block", "Casement", "Leaf", "Enamel",
            "Shop", "Plaster", "Foliage", "Ashlar", "Terracotta", "Brick", "Coursed", "Quarry", "Clear", "Lobby", "Pane", "Sprig"]  # Curtain before Glass: its material is M_LandmarkCurtainGlass


def lm_material(name):
    path = LM + "/" + name
    if library.does_asset_exist(path):
        material = library.load_asset(path)
        mel.delete_all_material_expressions(material)
        return material
    return assets.create_asset(name, LM, unreal.Material, unreal.MaterialFactoryNew())


def lm_finish(material, name):
    material.set_editor_property("used_with_nanite", True)
    material.set_editor_property("used_with_static_lighting", True)
    mel.recompile_material(material)
    library.save_asset(LM + "/" + name)
    return material


def lm_inputs(material, scans=("Concrete", "OldConcrete")):
    f = scan_inputs(material, scans)
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    return f + [("VC", colour), ("VA", (colour, "A")),
                ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
                ("WorldPos", node(material, unreal.MaterialExpressionWorldPosition, -900, 200))]


LM_SCANS = ["Stucco", "Keystone", "Terrazzo"]  # Poly Haven's, packed by Tools/textures/ground.py


def lm_wall_material(kind):
    """Stucco: painted render (Poly Haven's white stucco, 2 m) with a little
    weathering where alpha says, more low down. Stone: the painted keystone's
    pitted grain on its upright faces, polished terrazzo on the floors (faces
    looking up). Both take their colour from the vertex colour and only the
    scans' variation about their mean."""
    name = "M_Landmark" + kind
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    common = (
        "float2 uv = UV.xy;\n"
        "float3 Y = float3(0.2126, 0.7152, 0.0722);\n"
        "float4 o = OldConcreteC.Sample(OldConcreteCSampler, uv / 2.1);\n"
        "float3 mo = OldConcreteC.SampleLevel(OldConcreteCSampler, 0.5, 12).rgb;\n"
        "float lo = dot(o.rgb / max(mo, 0.01), Y);\n"
        "float h = WorldPos.z / 100;\n"
        "float stain = saturate(VA * lerp(1.0, 0.6, saturate((h - 2.5) / 12)));\n"
        "float2 no = OldConcreteN.Sample(OldConcreteNSampler, uv / 2.1).rg * 2 - 1;\n")
    if kind == "Stone":
        scans = ("Keystone", "Terrazzo", "OldConcrete")
        code = common + (
            "float up = saturate((normalize(NW).z - 0.6) / 0.3);\n"
            "float4 k = KeystoneC.Sample(KeystoneCSampler, uv / 1.23);\n"
            "float3 mk = KeystoneC.SampleLevel(KeystoneCSampler, 0.5, 12).rgb;\n"
            "float4 t = TerrazzoC.Sample(TerrazzoCSampler, uv / 2.0);\n"
            "float3 mt = TerrazzoC.SampleLevel(TerrazzoCSampler, 0.5, 12).rgb;\n"
            "// Keystone: its pits and grain in grey; terrazzo: its chips in their own colours.\n"
            "float3 vk = lerp(1, dot(k.rgb / max(mk, 0.01), Y), 0.5);\n"
            "float3 vt = lerp(1, t.rgb / max(mt, 0.01), 0.7);\n"
            "float3 v = lerp(vk, vt, up);\n"
            "float3 colour = VC.rgb * lerp(v, lo, stain * 0.5);\n"
            "float2 nk = KeystoneN.Sample(KeystoneNSampler, uv / 1.23).rg * 2 - 1;\n"
            "float2 nt = TerrazzoN.Sample(TerrazzoNSampler, uv / 2.0).rg * 2 - 1;\n"
            "float2 n = lerp(lerp(nk * 1.1, nt * 0.4, up), no, stain * 0.5);\n"
            "N = normalize(float3(n, 1));\n"
            "Roughness = lerp(lerp(0.86, 0.38, up), 0.92, stain);\n"
            "return colour;\n")
    else:
        scans = ("Stucco", "OldConcrete")
        code = common + (
            "float4 c = StuccoC.Sample(StuccoCSampler, uv / 2.0);\n"
            "float3 mc = StuccoC.SampleLevel(StuccoCSampler, 0.5, 12).rgb;\n"
            "float lc = dot(c.rgb / max(mc, 0.01), Y);\n"
            "// Paint over render keeps its texture but evens its tone; weathering (alpha)\n"
            "// brings in the old concrete's stains.\n"
            "float g = lerp(1, lerp(lc, lo, stain), 0.32 + 0.25 * stain);\n"
            "float3 colour = VC.rgb * g;\n"
            "float2 nc = StuccoN.Sample(StuccoNSampler, uv / 2.0).rg * 2 - 1;\n"
            "N = normalize(float3(lerp(nc * 0.9, no, stain), 1));\n"
            "Roughness = lerp(lerp(0.82, c.a, 0.4), 0.92, stain);\n"
            "return colour;\n")
    inputs = lm_inputs(material, scans) + [("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 280))]
    shade = custom(material, -450, 0, kind, code, inputs, f3, [("N", f3), ("Roughness", f1)])
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


def lm_paint_material():
    """Smooth paint and enamel (frames, rails, channel letters): the vertex colour, alpha the roughness."""
    material = lm_material("M_LandmarkPaint")
    colour = node(material, unreal.MaterialExpressionVertexColor, -500, 0)
    spec = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.5)
    wire(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(colour, "A", unreal.MaterialProperty.MP_ROUGHNESS)
    wire(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkPaint")


def lm_glass_material():
    """Window glass with a room behind it: by day venetian blinds, curtains or a
    dark room behind a reflective pane (alpha picks which, per pane); at night
    about half the rooms are lit, warm, through what hangs in them. Glow (0..1,
    the game's night) lights them."""
    material = lm_material("M_LandmarkGlass")
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 260)),
              ("Lit", param(material, "scalar", "Lit", 0.55, -900, 340))]
    code = (
        "float r = VA;\n"
        "float2 uv = UV.xy;\n"
        "float3 behind; float open;\n"
        "if (r < 0.42) {            // venetian blinds, tan, slats 4.5 cm\n"
        "  float s = frac(uv.y / 0.045);\n"
        "  behind = float3(0.42, 0.30, 0.19) * (0.65 + 0.35 * smoothstep(0.05, 0.5, s) * smoothstep(1.0, 0.6, s));\n"
        "  open = 0.35;\n"
        "} else if (r < 0.78) {     // curtains, cream, in folds\n"
        "  float f = 0.5 + 0.5 * sin(uv.x * 38.0 + sin(uv.x * 7.0) * 2.0);\n"
        "  behind = float3(0.78, 0.74, 0.64) * (0.7 + 0.3 * f);\n"
        "  open = 0.6;\n"
        "} else {                   // a dark room\n"
        "  behind = float3(0.05, 0.05, 0.055);\n"
        "  open = 1.0;\n"
        "}\n"
        "float lit = step(1.0 - Lit, frac(r * 7.31 + 0.17));\n"
        "Emit = behind / max(max(behind.r, max(behind.g, behind.b)), 0.05) * float3(1.0, 0.72, 0.42) * lit * Glow * 2.2 * open;\n"
        "Roughness = 0.06;\n"
        "return lerp(VC.rgb * 0.12, behind, 0.55);\n")
    shade = custom(material, -450, 0, "Window", code, inputs, f3, [("Emit", f3), ("Roughness", f1)])
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.9)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkGlass")


def lm_pane_material():
    """A hotel's window with depth behind it (Tools/landmarks/delano.py): the curtains hang a hand
    behind the glass and the room goes on behind them, moving against the frame as one walks
    by; the sky lies over it by its angle. Alpha picks what hangs there and whether it is lit,
    as M_LandmarkGlass does. UV: u = metres from the window's middle; v = metres over its sill
    + 8 x (its half width in decimetres, + 32 for a tall public room)."""
    material = lm_material("M_LandmarkPaneGlass")
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
              ("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 200)),
              ("V", node(material, unreal.MaterialExpressionCameraVectorWS, -900, 280)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 360)),
              ("Day", param(material, "scalar", "Day", 0.0, -900, 440)),
              ("Lit", param(material, "scalar", "Lit", 0.55, -900, 520)),
              ("SkyK", param(material, "scalar", "Sky", 1.0, -900, 600)),
              ("RoomK", param(material, "scalar", "Rooms", 1.5, -900, 680))]
    code = (
        "float3 N = normalize(NW), Vv = normalize(V);\n"
        "float ndv = max(dot(N, Vv), 0.08);\n"
        "float r = VA;\n"
        "float h1 = frac(r * 57.31), h2 = frac(r * 91.7), h3 = frac(r * 23.9);\n"
        "float k = floor(UV.y / 8.0);\n"
        "bool tall = k > 31.5;\n"
        "float halfw = (tall ? k - 32.0 : k) * 0.1;\n"
        "float2 p = float2(UV.x, UV.y - k * 8.0);\n"
        "// the way the eye's ray runs, a metre into the room\n"
        "float3 T = normalize(cross(N, float3(0, 0, 1)));\n"
        "float2 slope = clamp(float2(dot(-Vv, T), -Vv.z) / ndv, -6.0, 6.0);\n"
        "// what hangs there\n"
        "float2 c = p + slope * 0.16;\n"
        "float soft = saturate(1.0 - fwidth(UV.x) / 0.05);       // the folds melt away far off\n"
        "float fold = 0.5 + 0.5 * sin(c.x * 44.0 + sin(c.x * 9.0 + r * 40.0) * 1.7 + 0.25 * sin(c.y * 2.1));\n"
        "fold = lerp(0.62, fold, soft);\n"
        "float cover = 0.0, sheer = 0.0; float3 cloth = float3(0.70, 0.69, 0.66);\n"
        "if (tall) { cover = step(halfw - 0.5, abs(c.x)); sheer = 0.35; }\n"
        "else if (r < 0.42) {                    // a roller shade, part way down\n"
        "  cover = step(lerp(0.05, 1.0, h1), c.y); cloth = float3(0.58, 0.60, 0.57); fold = 0.8;\n"
        "} else if (r < 0.78) {                  // drawn, or nearly\n"
        "  float gap = h1 < 0.55 ? -1.0 : halfw * 0.55 * h2;\n"
        "  cover = step(gap, abs(c.x - (h3 - 0.5) * halfw * 0.5)); sheer = 0.25 * h2;\n"
        "} else {                                // open: gathered at the ends, some behind a sheer\n"
        "  cover = step(halfw - lerp(0.14, 0.42, h1), abs(c.x + (h3 - 0.5) * 0.2)); sheer = h2 < 0.4 ? 0.45 : 0.0;\n"
        "}\n"
        "float3 hung = cloth * lerp(0.52, 1.0, fold);\n"
        "// the room: a box, the ray meets its nearest side\n"
        "float top = tall ? 5.6 : 1.85, low = tall ? -0.6 : -1.0, wide = halfw + (tall ? 5.0 : 0.8), deep = tall ? 9.0 : 4.6;\n"
        "float tz = slope.y > 0 ? (top - p.y) / max(slope.y, 1e-3) : (low - p.y) / min(slope.y, -1e-3);\n"
        "float tx = (slope.x > 0 ? wide - p.x : -wide - p.x) / (abs(slope.x) < 1e-3 ? 1e-3 : slope.x);\n"
        "float t = min(deep, min(tz, tx));\n"
        "float2 q = p + slope * t;\n"
        "float3 wall = lerp(float3(0.62, 0.60, 0.56), float3(0.50, 0.55, 0.58), step(0.6, h2));\n"
        "if (t >= deep - 1e-3) {\n"
        "  if (!tall && abs(q.x) < 0.95 && q.y < 0.35) wall = q.y < -0.35 ? float3(0.80, 0.79, 0.76) : float3(0.22, 0.17, 0.13);   // bed, headboard\n"
        "  else if (!tall && abs(q.x) < 0.45 && q.y > 0.62 && q.y < 1.25) wall = float3(0.20, 0.30, 0.36);                        // a picture\n"
        "} else if (tz < tx) wall = slope.y > 0 ? float3(0.74, 0.73, 0.70) : float3(0.26, 0.23, 0.20);\n"
        "float3 lampAt = float3((h1 < 0.5 ? -1.0 : 1.0) * min(1.25, wide - 0.2), tall ? 3.0 : 0.25, deep - 0.35);\n"
        "float3 off = float3(q, t) - lampAt;\n"
        "float lamp = 0.16 + 1.5 / (1.0 + 2.2 * dot(off, off) / (tall ? 9.0 : 1.0));\n"
        "float daylight = 0.30 / (1.0 + 0.55 * t * t);\n"
        "// put together\n"
        "float a = max(cover, sheer * (0.7 + 0.3 * fold));\n"
        "float lit = step(1.0 - Lit, frac(r * 7.31 + 0.17));\n"
        "float3 bulb = lerp(float3(1.0, 0.66, 0.36), float3(1.0, 0.80, 0.58), h3);\n"
        "float glowc = lerp(0.45, 1.0, saturate(1.2 - 0.5 * length(c - lampAt.xy))) * (cover > 0.5 ? 0.42 : 0.8);\n"
        "float3 night = lerp(wall * lamp, hung * glowc, a) * bulb * lit * Glow * RoomK;\n"
        "// the sky and the street in the glass\n"
        "float3 R = 2.0 * dot(N, Vv) * N - Vv;\n"
        "float3 sky = lerp(float3(0.58, 0.66, 0.76), float3(0.16, 0.30, 0.56), pow(saturate(R.z), 0.55));\n"
        "float skyline = 0.05 + 0.035 * sin(atan2(R.y, R.x) * 23.0) + 0.03 * sin(atan2(R.y, R.x) * 57.0);\n"
        "sky = lerp(sky, float3(0.15, 0.16, 0.14), smoothstep(0.012, -0.012, R.z - skyline));\n"
        "float F = 0.11 + 0.89 * pow(1.0 - saturate(dot(N, Vv)), 5.0);\n"
        "Emit = sky * F * Day * SkyK + (wall * daylight * (1.0 - a) * Day + night) * (1.0 - F);\n"
        "Roughness = 0.05;\n"
        "return lerp(wall * 0.04, hung * 0.72, a) * (1.0 - F) * lerp(float3(1, 1, 1), float3(0.86, 0.95, 0.93), 0.7);\n")
    shade = custom(material, -450, 0, "Hotel window", code, inputs, f3, [("Emit", f3), ("Roughness", f1)])
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.5)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkPaneGlass")


def lm_curtain_material():
    """A tower's curtain wall (Tools/landmarks/waldorf.py): dark blue coated glass
    that by day reflects the sky and the city below it (worked out here, from the
    reflected view and the Fresnel term, since there is no Lumen to give a
    reflection; each pane's normal is tipped a hair, so the reflection breaks up
    pane by pane as on a real tower), and by night shows rooms lit by chance as
    M_LandmarkGlass does (alpha picks), brighter toward the ceiling of each
    3.2 m storey, warm or cooler white. Alpha under 0.04 is opaque coloured
    glass (spandrel panels), its colour seen under the reflection. Its name holds "Glass" so the game
    lights it (Glow, Day: Game/ShipLandmarks.cpp)."""
    material = lm_material("M_LandmarkCurtainGlass")
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
              ("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 200)),
              ("V", node(material, unreal.MaterialExpressionCameraVectorWS, -900, 280)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 360)),
              ("Day", param(material, "scalar", "Day", 0.0, -900, 440)),
              ("Lit", param(material, "scalar", "Lit", 0.55, -900, 520)),
              ("SkyK", param(material, "scalar", "Sky", 1.6, -900, 600)),
              ("RoomK", param(material, "scalar", "Rooms", 1.3, -900, 680))]
    code = (
        "float3 N = normalize(NW);\n"
        "float3 Vv = normalize(V);\n"
        "float ndv = saturate(dot(N, Vv));\n"
        "float3 R = 2.0 * dot(N, Vv) * N - Vv;\n"
        "// what it reflects: the sky, paler to the horizon; the city and the bay below\n"
        "float3 sky = lerp(float3(0.50, 0.62, 0.76), float3(0.10, 0.23, 0.54), pow(saturate(R.z), 0.55));\n"
        "sky = lerp(sky, float3(0.07, 0.085, 0.08), saturate(-R.z * 5.0));\n"
        "float F = 0.16 + 0.84 * pow(1.0 - ndv, 5.0);\n"
        "// the room behind, lit or not (M_LandmarkGlass's rule)\n"
        "float r = VA;\n"
        "// alpha under 0.04: opaque coloured glass (a podium's spandrel panels): its own colour, no room\n"
        "if (r < 0.04) {\n"
        "  Emit = sky * F * Day * SkyK;\n"
        "  Roughness = 0.08;\n"
        "  return VC.rgb * 0.85;\n"
        "}\n"
        "float lit = step(1.0 - Lit, frac(r * 7.31 + 0.17));\n"
        "float fz = frac(abs(UV.y) / 3.2);\n"
        "float3 lamp = lerp(float3(1.0, 0.70, 0.40), float3(1.0, 0.86, 0.66), step(0.6, frac(r * 13.7)));\n"
        "float shape = lerp(0.45, 1.0, smoothstep(0.15, 0.95, fz)) * (fz > 0.9 ? 1.25 : 1.0) * (fz < 0.3 ? 0.55 : 1.0);\n"
        "float3 room = lamp * shape * lerp(0.55, 1.0, frac(r * 29.3));\n"
        "Emit = sky * F * Day * SkyK + room * lit * Glow * RoomK * (1.0 - F);\n"
        "Roughness = 0.04;\n"
        "return VC.rgb * 0.18;\n")
    shade = custom(material, -450, 0, "Curtain wall", code, inputs, f3, [("Emit", f3), ("Roughness", f1)])
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=1.0)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkCurtainGlass")


def lm_neon_material():
    """A neon tube or LED strip: pale tinted glass by day; lit (Glow 0..1) it
    glows its vertex colour, white-hot down the middle of the tube as you see
    it. Brightness is the lit tube's emissive strength (alpha 1 tubes, 0.5 the
    LED strips at a third of it)."""
    material = lm_material("M_LandmarkNeon")
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [("VC", colour), ("VA", (colour, "A")),
              ("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 120)),
              ("V", node(material, unreal.MaterialExpressionCameraVectorWS, -900, 200)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 280)),
              ("Bright", param(material, "scalar", "Brightness", 60.0, -900, 360))]
    code = (
        "float core = pow(saturate(dot(normalize(NW), normalize(V))), 3.0);\n"
        "float strip = VA < 0.75 ? 0.35 : 1.0;\n"
        "float3 hot = lerp(VC.rgb, float3(1, 1, 1), 0.65 * core * (VA < 0.75 ? 0.3 : 1.0));\n"
        "Emit = hot * Glow * Bright * strip * lerp(0.55, 1.0, core);\n"
        "return lerp(float3(0.85, 0.88, 0.9), VC.rgb, 0.35) * (1 - 0.8 * Glow);\n")
    shade = custom(material, -450, 0, "Neon", code, inputs, f3, [("Emit", f3)])
    rough = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.15)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, "M_LandmarkNeon")


def lm_fabric_material():
    """Canvas (awnings, umbrellas): the sun comes through it, so an umbrella's
    underside glows (two-sided foliage shading: what passes through is tinted
    by the subsurface colour). The mesh has both sides of the canvas."""
    material = lm_material("M_LandmarkFabric")
    material.set_editor_property("two_sided", False)  # each side is its own face (Tools/landmarks/kit.py)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    colour = node(material, unreal.MaterialExpressionVertexColor, -500, 0)
    rough = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.9)
    through = custom(material, -300, 100, "Through", "return VC.rgb * 0.95;", [("VC", colour)],
                     unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    # The sun through the cloth, which the shadow map can't give (the canvas's top
    # shades its own underside): the faces looking down glow with the daylight
    # (Day, set by Game/ShipLandmarks); the tops a little too, since white canvas
    # in the sun reads brighter than the shading gives it.
    glow = custom(material, -300, 400, "Sun through",
                  "return VC.rgb * Day * Bright * lerp(0.30, 1.0, saturate(-normalize(NW).z));",
                  [("VC", colour), ("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -600, 450)),
                   ("Day", param(material, "scalar", "Day", 0.0, -600, 520)),
                   ("Bright", param(material, "scalar", "Through", 1.7, -600, 600))],
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    wire(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(through, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    wire(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    wire(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, "M_LandmarkFabric")


def lm_ground_material():
    """The ground of a park or plaza, on the game's own ground scans: alpha picks
    the surface (Tools/landmarks/kit.py's GROUND), the vertex colour tints it
    (white: the scan as it is). Lawn and pavers as the streets have them;
    concrete slabs; coral flagstone (the keystone's grain, a stone per Voronoi
    cell with its own tone, grey mortar between); rough oolite on every face;
    mulch (the rough grass's grain, browned)."""
    name = "M_LandmarkGround"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    code = (
        "float2 uv = UV.xy;\n"
        "float3 Y = float3(0.2126, 0.7152, 0.0722);\n"
        "float3 colour; float2 n; float rough;\n"
        "if (VA < 0.15) {            // lawn, 1 m scan\n"
        "  float4 c = LawnC.Sample(LawnCSampler, uv / 1.0);\n"
        "  float4 c2 = LawnC.Sample(LawnCSampler, uv / 7.3 + 0.37);\n"
        "  colour = c.rgb * lerp(0.85, 1.12, dot(c2.rgb, Y) * 2.2) * VC.rgb;\n"
        "  n = LawnN.Sample(LawnNSampler, uv).rg * 2 - 1; rough = 0.95;\n"
        "} else if (VA < 0.35) {     // pavers, 2 m\n"
        "  float4 c = PaversC.Sample(PaversCSampler, uv / 2.0);\n"
        "  float3 pc = c.rgb;\n"
        "  if (VA > 0.28) pc = lerp(pc, dot(pc, Y).xxx, 0.55) * 1.85;   // pale pavers (0.3): Miami Beach's grey-pink\n"
        "  colour = pc * VC.rgb; n = PaversN.Sample(PaversNSampler, uv / 2.0).rg * 2 - 1; rough = c.a;\n"
        "} else if (VA < 0.55) {     // concrete slabs, 2 m\n"
        "  float4 c = WalkC.Sample(WalkCSampler, uv / 2.0);\n"
        "  colour = c.rgb * VC.rgb; n = WalkN.Sample(WalkNSampler, uv / 2.0).rg * 2 - 1; rough = c.a;\n"
        "} else if (VA < 0.9) {      // coral stone: flagstone, or rough\n"
        "  float4 k = KeystoneC.Sample(KeystoneCSampler, uv / 1.23);\n"
        "  float3 mk = KeystoneC.SampleLevel(KeystoneCSampler, 0.5, 12).rgb;\n"
        "  float v = lerp(1, dot(k.rgb / max(mk, 0.01), Y), 0.7);\n"
        "  n = KeystoneN.Sample(KeystoneNSampler, uv / 1.23).rg * 2 - 1;\n"
        "  rough = 0.9;\n"
        "  if (VA < 0.75) {\n"
        "    // Voronoi cells about 0.7 m: each a stone, mortar where two meet.\n"
        "    float2 p = uv / 0.7; float2 i0 = floor(p); float d1 = 9, d2 = 9; float id = 0;\n"
        "    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) {\n"
        "      float2 c = i0 + float2(a, b);\n"
        "      float2 h = frac(sin(float2(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)))) * 43758.5453);\n"
        "      float d = length(c + 0.15 + 0.7 * h - p);\n"
        "      if (d < d1) { d2 = d1; d1 = d; id = h.x; } else if (d < d2) d2 = d;\n"
        "    }\n"
        "    float joint = 1 - smoothstep(0.025, 0.06, d2 - d1);\n"
        "    v *= lerp(0.9, 1.06, id);\n"
        "    colour = lerp(VC.rgb * v, VC.rgb * 0.55 * float3(0.95, 0.95, 0.97), joint);\n"
        "    n = lerp(n * 0.8, float2(0, 0), joint);\n"
        "  } else {\n"
        "    colour = VC.rgb * v; n *= 1.6;\n"
        "  }\n"
        "} else {                    // mulch\n"
        "  float4 c = WildC.Sample(WildCSampler, uv / 0.8);\n"
        "  float3 mc = WildC.SampleLevel(WildCSampler, 0.5, 12).rgb;\n"
        "  colour = VC.rgb * lerp(1, dot(c.rgb / max(mc, 0.01), Y), 0.8);\n"
        "  n = WildN.Sample(WildNSampler, uv / 0.8).rg * 2 - 1; rough = 0.97;\n"
        "}\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = rough;\n"
        "return colour;\n")
    inputs = scan_inputs(material, ("Lawn", "Pavers", "Walk", "Keystone", "Wild"))
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs += [("VC", colour), ("VA", (colour, "A")), ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    shade = custom(material, -450, 0, "Ground", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


# Surfaces painted for one building (Tools/textures/postoffice.py): texture, metres a
# tile (along u, v), metallic, normal strength.
LM_SURFACES = {"Marble": ("PinkMarble", (2.0, 2.0), 0.0, 1.0), "Coral": ("Coral", (1.2, 1.2), 0.0, 1.0),
               "Tile": ("RoofTile", (1.2, 1.25), 0.0, 1.0), "Bronze": ("Bronze", (1.0, 1.0), 0.35, 0.8),
               "Brick": ("Brick", (1.26, 1.242), 0.0, 1.0),
               "Quarry": ("Quarry", (4.2672, 4.2672), 0.0, 1.0)}


def lm_surface_material(kind):
    """A painted surface: its texture tinted by the vertex colour (white: as it
    is), roughness from the colour's alpha."""
    name = "M_Landmark" + kind
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    texture, (u, v), metal, bump = LM_SURFACES[kind]
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = scan_inputs(material, (texture,)) + [("VC", colour),
                                                  ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    code = (
        "float2 uv = UV.xy / float2(%g, %g);\n"
        "float4 c = %sC.Sample(%sCSampler, uv);\n"
        "float2 n = (%sN.Sample(%sNSampler, uv).rg * 2 - 1) * %g;\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = c.a;\n"
        "return c.rgb * VC.rgb;\n" % (u, v, texture, texture, texture, texture, bump))
    shade = custom(material, -450, 0, kind, code, inputs, f3, [("N", f3), ("Roughness", f1)])
    metallic = node(material, unreal.MaterialExpressionConstant, -300, 300, r=metal)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metallic, "", unreal.MaterialProperty.MP_METALLIC)
    return lm_finish(material, name)


def lm_window_material(name, title, code):
    """A window the game lights at night (its name holds "Glass": Glow, Day)."""
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 260)),
              ("Day", param(material, "scalar", "Day", 0.0, -900, 340))]
    shade = custom(material, -450, 0, title, code, inputs, f3, [("N", f3), ("Emit", f3), ("Roughness", f1)])
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.9)
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, name)


def lm_block_material(dim=False):
    """Glass blocks: each its own tone (alpha), a pressed waffle that breaks up
    the sky's reflection, the lobby's warm light through them at night. `dim`
    (M_LandmarkBlockDimGlass, kind BlockDim): a shut store's windows, dark but
    for the odd lit room (the blocks whose frac(alpha * 7.7) is high)."""
    glow = "lerp(0.2, 1.1, frac(VA * 7.7))" if not dim else "(0.02 + 0.9 * pow(frac(VA * 7.7), 4))"
    return lm_window_material("M_LandmarkBlockDimGlass" if dim else "M_LandmarkBlockGlass", "Glass block", (
        "float2 uv = UV.xy;\n"
        "float fade = saturate(1 - max(fwidth(uv.x), fwidth(uv.y)) / 0.012);\n"
        "float2 w = sin(uv * 6.2832 / 0.028);\n"
        "N = normalize(float3(w * 0.28 * fade, 1));\n"
        "float tone = lerp(0.78, 1.12, VA);\n"
        "float waffle = 1 + 0.16 * (abs(w.x * w.y) - 0.4) * fade;\n"
        "float3 warm = float3(1.0, 0.64, 0.32) * " + glow + ";\n"
        "Emit = VC.rgb * waffle * Day * 0.05 + warm * waffle * waffle * Glow * 0.45;\n"
        "Roughness = 0.07;\n"
        "return VC.rgb * tone * waffle * 0.38;\n"))


def lm_casement_material():
    """A steel casement's glass with pale venetian blinds behind; some rooms lit
    at night (alpha picks, as M_LandmarkGlass does)."""
    return lm_window_material("M_LandmarkCasementGlass", "Casement", (
        "float s = frac(UV.y / 0.05);\n"
        "float fade = saturate(1 - fwidth(UV.y) / 0.03);\n"
        "float slat = lerp(0.84, 0.62 + 0.38 * smoothstep(0.05, 0.45, s) * smoothstep(1.0, 0.65, s), fade);\n"
        "float3 blind = float3(0.40, 0.42, 0.38) * slat;\n"
        "float lit = step(0.45, frac(VA * 7.31 + 0.17));\n"
        "Emit = float3(1.0, 0.72, 0.44) * slat * lit * Glow * 0.9;\n"
        "N = float3(0, 0, 1);\n"
        "Roughness = 0.06;\n"
        "return lerp(VC.rgb * 0.08, blind, 0.55);\n"))


def lm_leaf_material():
    """Palm fronds, grass and shrubs: the sun through them (two-sided foliage).
    The mesh has both sides of each leaf."""
    material = lm_material("M_LandmarkLeaf")
    material.set_editor_property("two_sided", False)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    colour = node(material, unreal.MaterialExpressionVertexColor, -500, 0)
    rough = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.75)
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.25)
    # Agaves (alpha 0.25: no other landmark uses 0.2 to 0.3 on Leaf, they use 1.0, 0.5 and 0.1) are
    # blue-grey: lifted a little, and their light through the blade is not the green of a leaf's.
    base = custom(material, -300, -100, "Base",
                  "float ag = step(abs(VA - 0.25), 0.05); return lerp(VC.rgb, saturate(VC.rgb * 1.5), ag);",
                  [("VC", colour), ("VA", (colour, "A"))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    through = custom(material, -300, 100, "Through",
                     "float ag = step(abs(VA - 0.25), 0.05); return VC.rgb * lerp(float3(0.5, 0.6, 0.25), float3(0.40, 0.42, 0.40), ag);",
                     [("VC", colour), ("VA", (colour, "A"))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(through, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkLeaf")


def lm_enamel_material():
    """Paint as M_LandmarkPaint means it: a vertex colour node's colour is its
    unnamed output, not "RGB", so M_LandmarkPaint's colour is not connected and
    it renders black."""
    material = lm_material("M_LandmarkEnamel")
    colour = node(material, unreal.MaterialExpressionVertexColor, -500, 0)
    spec = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.5)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(colour, "A", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, "M_LandmarkEnamel")


# The Webster's textures (Tools/landmarks/webster_interiors.py renders the rooms,
# Tools/textures/webster_maps.py paints the rest).
WEBSTER_TEX = os.path.join(LANDMARKS, "models", "webster_tex")


def webster_texture(name, srgb, clamp):
    """Bring in one of The Webster's textures as /Game/Textures/Landmarks/T_Webster_<name>."""
    target = "T_Webster_" + name
    source = os.path.join(WEBSTER_TEX, name + ".png")
    path = "/Game/Textures/Landmarks/" + target
    saved = os.path.join(PROJECT, "Content", "Textures", "Landmarks", target + ".uasset")
    if library.does_asset_exist(path) and os.path.exists(saved) and os.path.getmtime(saved) > os.path.getmtime(source):
        return library.load_asset(path)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = "/Game/Textures/Landmarks"
    task.destination_name = target
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    texture = library.load_asset(path)
    texture.set_editor_property("srgb", srgb)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    # (the streamer cannot tell how large a Custom node draws a texture: keep them whole)
    texture.set_editor_property("never_stream", True)
    if clamp:
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    library.save_asset(path)
    return texture


def texture_input(material, name, texture, y, linear=False):
    """A texture object for a Custom node, sampled as the texture itself says."""
    kind = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if linear else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    return (name, node(material, unreal.MaterialExpressionTextureObjectParameter, -1300, y, parameter_name=name,
                       texture=texture, sampler_type=kind))


def lm_shop_material():
    """A shop window: the room behind it, rendered in Blender, seen through glass
    that reflects the sky. Alpha is how brightly the room glows at night. Its
    name holds "Glass", so the game gives it Glow and Day."""
    name = "M_LandmarkShopGlass"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [texture_input(material, "Rooms", webster_texture("interiors", True, True), -300),
              ("VA", (colour, "A")), ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 260)),
              ("Day", param(material, "scalar", "Day", 0.0, -900, 340))]
    code = (
        "float3 room = Rooms.Sample(RoomsSampler, UV.xy).rgb;\n"
        "Emit = room * (Day * 0.35 * (1 - Glow) + Glow * VA * 1.7);\n"
        "Roughness = 0.04;\n"
        "return room * 0.06;\n")
    shade = custom(material, -450, 0, "Shop", code, inputs, f3, [("Emit", f3), ("Roughness", f1)])
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.9)
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "Emit", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    wire(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    wire(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, name)


def lm_plaster_material():
    """Painted stucco: the scan's grain under the vertex colour's paint, and the
    weathering painted for each wall by place. UV says where (metres): u as it is
    across the front, 100 + y along a side, 200 + x on a flat top."""
    name = "M_LandmarkPlaster"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = scan_inputs(material, ("Stucco",)) + [
        texture_input(material, "WearFront", webster_texture("wear_front", False, True), 100, True),
        texture_input(material, "WearSide", webster_texture("wear_side", False, True), 200, True),
        ("VC", colour), ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    code = (
        "float2 uv = UV.xy;\n"
        "float z = -uv.y;\n"
        "float4 c = StuccoC.Sample(StuccoCSampler, uv / 2.0);\n"
        "float3 mc = StuccoC.SampleLevel(StuccoCSampler, 0.5, 12).rgb;\n"
        "float grain = dot(c.rgb / max(mc, 0.01), float3(0.2126, 0.7152, 0.0722));\n"
        "float3 front = WearFront.Sample(WearFrontSampler, float2((uv.x + 0.5) / 14.2, 1 - z / 17)).rgb;\n"
        "float3 side = WearSide.Sample(WearSideSampler, float2((uv.x - 100) / 41, 1 - z / 17)).rgb;\n"
        "float3 wear = uv.x > 150 ? float3(1, 1, 1) : (uv.x > 60 ? side : front);\n"
        "float2 n = (StuccoN.Sample(StuccoNSampler, uv / 2.0).rg * 2 - 1) * 1.6;\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = lerp(0.82, c.a, 0.4);\n"
        "return VC.rgb * lerp(1, grain, 0.7) * wear;\n")
    shade = custom(material, -450, 0, "Plaster", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    wire(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


def lm_foliage_material():
    """Cards of scanned leaves (a hedge): cut out by the scan's alpha, the sun
    through them; the vertex colour gives each card its tone."""
    name = "M_LandmarkFoliage"
    material = lm_material(name)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("opacity_mask_clip_value", 0.4)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    leaf = node(material, unreal.MaterialExpressionTextureSample, -900, -200, texture=webster_texture("leaf", True, False))
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    shade = custom(material, -450, 0, "Foliage", "Through = Tex * VC * float3(0.6, 0.75, 0.3);\nreturn Tex * VC * float3(1.15, 1.3, 1.35);\n",
                   [("Tex", (leaf, "RGB")), ("VC", colour)], f3, [("Through", f3)])
    rough = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.55)
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.3)
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "Through", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    wire(leaf, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    wire(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    wire(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, name)


def lm_sprig_texture():
    """The twigs of South Beach's hedges and trees (Tools/textures/deco_sprigs.py), as T_Deco_sprigs."""
    path = "/Game/Textures/Landmarks/T_Deco_sprigs"
    source = os.path.join(LANDMARKS, "models", "deco_tex", "sprigs.png")
    saved = os.path.join(PROJECT, "Content", "Textures", "Landmarks", "T_Deco_sprigs.uasset")
    if library.does_asset_exist(path) and os.path.exists(saved) and os.path.getmtime(saved) > os.path.getmtime(source):
        return library.load_asset(path)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = "/Game/Textures/Landmarks"
    task.destination_name = "T_Deco_sprigs"
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    texture = library.load_asset(path)
    texture.set_editor_property("srgb", True)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("never_stream", True)
    # (small mips lose the leaves' thin edges: keep as much leaf in each, or crowns go bare far off)
    texture.set_editor_property("do_scale_mips_for_alpha_coverage", True)
    texture.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.4))
    library.save_asset(path)
    return texture


def lm_sprig_material():
    """Cards of leafy twigs (hedges, bushes, street trees; deco_kit.py's sprigs()): the vertex colour is
    the leaf's, times 1.45 (the texture's own mean is a half; Blender's preview takes 2.3, but the game's
    sun is stronger beside its walls and paler leaves went white); the sun comes through them."""
    name = "M_LandmarkSprig"
    material = lm_material(name)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("opacity_mask_clip_value", 0.4)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    twig = node(material, unreal.MaterialExpressionTextureSample, -900, -200, texture=lm_sprig_texture())
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    shade = custom(material, -450, 0, "Sprig", "Through = Tex * VC * float3(0.62, 0.78, 0.31);\nreturn saturate(Tex * VC * 1.45);\n",
                   [("Tex", (twig, "RGB")), ("VC", colour)], f3, [("Through", f3)])
    rough = node(material, unreal.MaterialExpressionConstant, -300, 200, r=0.5)
    spec = node(material, unreal.MaterialExpressionConstant, -300, 300, r=0.35)
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "Through", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    wire(twig, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    wire(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    wire(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    return lm_finish(material, name)


# The Dyer Federal Building's textures (Tools/textures/dyer_maps.py).
DYER_TEX = os.path.join(LANDMARKS, "models", "dyer_tex")


def dyer_texture(name, srgb, clamp):
    """Bring in one of the Dyer building's textures as /Game/Textures/Landmarks/T_Dyer_<name>."""
    target = "T_Dyer_" + name
    source = os.path.join(DYER_TEX, name + ".png")
    path = "/Game/Textures/Landmarks/" + target
    saved = os.path.join(PROJECT, "Content", "Textures", "Landmarks", target + ".uasset")
    if library.does_asset_exist(path) and os.path.exists(saved) and os.path.getmtime(saved) > os.path.getmtime(source):
        return library.load_asset(path)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = "/Game/Textures/Landmarks"
    task.destination_name = target
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    texture = library.load_asset(path)
    texture.set_editor_property("srgb", srgb)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("never_stream", True)
    if clamp:
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    library.save_asset(path)
    return texture


def lm_ashlar_material():
    """Cut keystone (the Dyer building): the stone, its joints where the vertex
    alpha says (1 on walls, 0 on carving and columns), weathering by place. UV
    in metres: u as it is across the east front, 100 + y along the north and
    south fronts, 200 + x on tops and 300 + x looking west (no weathering)."""
    name = "M_LandmarkAshlar"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [texture_input(material, "StoneC", dyer_texture("stone_c", True, False), -500),
              texture_input(material, "StoneN", dyer_texture("stone_n", False, False), -400, True),
              texture_input(material, "JointsC", dyer_texture("joints_c", True, False), -300),
              texture_input(material, "JointsN", dyer_texture("joints_n", False, False), -200, True),
              texture_input(material, "WearFront", dyer_texture("wear_front", False, True), 100, True),
              texture_input(material, "WearSide", dyer_texture("wear_side", False, True), 200, True),
              ("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    code = (
        "float2 uv = UV.xy;\n"
        "float z = -uv.y;\n"
        "float4 s = StoneC.Sample(StoneCSampler, uv / 2.44);\n"
        "float3 j = JointsC.Sample(JointsCSampler, uv / float2(4.88, 2.44)).rgb;\n"
        "float3 front = WearFront.Sample(WearFrontSampler, float2((uv.x + 0.5) / 78.66, 1 - z / 20)).rgb;\n"
        "float3 side = WearSide.Sample(WearSideSampler, float2((uv.x - 100) / 68, 1 - z / 20)).rgb;\n"
        "float3 wear = uv.x > 190 ? float3(1, 1, 1) : (uv.x > 83 ? side : front);\n"
        "float2 n = StoneN.Sample(StoneNSampler, uv / 2.44).rg * 2 - 1;\n"
        "n += (JointsN.Sample(JointsNSampler, uv / float2(4.88, 2.44)).rg * 2 - 1) * VA;\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = s.a;\n"
        "return VC.rgb * s.rgb * lerp(1, j, VA) * wear;\n")
    shade = custom(material, -450, 0, "Ashlar", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    wire(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


# The Bass Museum's textures (Tools/textures/bass_maps.py).
BASS_TEX = os.path.join(LANDMARKS, "models", "bass_tex")


def bass_texture(name, srgb, clamp):
    """Bring in one of the Bass Museum's textures as /Game/Textures/Landmarks/T_Bass_<name>."""
    target = "T_Bass_" + name
    source = os.path.join(BASS_TEX, name + ".png")
    path = "/Game/Textures/Landmarks/" + target
    saved = os.path.join(PROJECT, "Content", "Textures", "Landmarks", target + ".uasset")
    if library.does_asset_exist(path) and os.path.exists(saved) and os.path.getmtime(saved) > os.path.getmtime(source):
        return library.load_asset(path)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = "/Game/Textures/Landmarks"
    task.destination_name = target
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    texture = library.load_asset(path)
    texture.set_editor_property("srgb", srgb)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    texture.set_editor_property("never_stream", True)
    if clamp:
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    library.save_asset(path)
    return texture


def lm_coursed_material():
    """Coursed keystone (the Bass Museum): the stone on a 2 m tile, its 0.4 m courses
    (a 3.76 x 1.64 m tile) where the vertex alpha says (1 on walls, 0 on carving). The
    weathering is in the vertex colour. UV in metres."""
    name = "M_LandmarkCoursed"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [texture_input(material, "StoneC", bass_texture("stone_c", True, False), -500),
              texture_input(material, "StoneN", bass_texture("stone_n", False, False), -400, True),
              texture_input(material, "JointsC", bass_texture("joints_c", True, False), -300),
              texture_input(material, "JointsN", bass_texture("joints_n", False, False), -200, True),
              ("VC", colour), ("VA", (colour, "A")),
              ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    code = (
        "float2 uv = UV.xy;\n"
        "float4 s = StoneC.Sample(StoneCSampler, uv / 2.0);\n"
        "float3 j = JointsC.Sample(JointsCSampler, uv / float2(3.76, 1.64)).rgb;\n"
        "float2 n = StoneN.Sample(StoneNSampler, uv / 2.0).rg * 2 - 1;\n"
        "n += (JointsN.Sample(JointsNSampler, uv / float2(3.76, 1.64)).rg * 2 - 1) * VA;\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = s.a;\n"
        "return VC.rgb * s.rgb * lerp(1, j, VA);\n")
    shade = custom(material, -450, 0, "Coursed", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    wire(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


def lm_terracotta_material():
    """Barrel roof tile (the Dyer building), laid along the eave: UV in metres
    along it and down the slope; the vertex colour tints it."""
    name = "M_LandmarkTerracotta"
    material = lm_material(name)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    inputs = [texture_input(material, "TileC", dyer_texture("tile_c", True, False), -300),
              texture_input(material, "TileN", dyer_texture("tile_n", False, False), -200, True),
              ("VC", colour), ("UV", node(material, unreal.MaterialExpressionTextureCoordinate, -900, 120))]
    code = (
        "float2 uv = UV.xy / float2(1.2, 1.25);\n"
        "float4 c = TileC.Sample(TileCSampler, uv);\n"
        "float2 n = TileN.Sample(TileNSampler, uv).rg * 2 - 1;\n"
        "N = normalize(float3(n, 1));\n"
        "Roughness = c.a;\n"
        "return VC.rgb * c.rgb;\n")
    shade = custom(material, -450, 0, "Terracotta", code, inputs, f3, [("N", f3), ("Roughness", f1)])
    wire(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    wire(shade, "N", unreal.MaterialProperty.MP_NORMAL)
    wire(shade, "Roughness", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


def lm_clear_material():
    """Thin tinted glass you see through, into a modelled lobby (Tools/landmarks/arsht.py):
    by day the sky's reflection over a pale teal haze, by night nearly clear. Translucent, so
    its mesh is one of its own without Nanite (LM_SHEER)."""
    name = "M_LandmarkClearGlass"
    material = lm_material(name)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    f1, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    inputs = [("VC", node(material, unreal.MaterialExpressionVertexColor, -900, 0)),
              ("NW", node(material, unreal.MaterialExpressionVertexNormalWS, -900, 100)),
              ("V", node(material, unreal.MaterialExpressionCameraVectorWS, -900, 180)),
              ("Glow", param(material, "scalar", "Glow", 0.0, -900, 260)),
              ("Day", param(material, "scalar", "Day", 0.0, -900, 340)),
              ("SkyK", param(material, "scalar", "Sky", 1.15, -900, 420)),
              ("Haze", param(material, "scalar", "Haze", 0.24, -900, 500))]
    code = (
        "float3 N = normalize(NW), Vv = normalize(V);\n"
        "float ndv = saturate(dot(N, Vv));\n"
        "float3 R = 2.0 * dot(N, Vv) * N - Vv;\n"
        "float3 sky = lerp(float3(0.50, 0.62, 0.76), float3(0.10, 0.23, 0.54), pow(saturate(R.z), 0.55));\n"
        "sky = lerp(sky, float3(0.09, 0.10, 0.09), saturate(-R.z * 5.0));\n"
        "float F = 0.10 + 0.90 * pow(1.0 - ndv, 5.0);\n"
        "float h = Haze * saturate(Day) + 0.05;          // its fired dots and dust, lit by the sky\n"
        "Opacity = saturate(F + h * (1.0 - F));\n"
        "float3 body = VC.rgb * 0.42 * Day * SkyK;\n"
        "float3 night = float3(0.004, 0.006, 0.012);\n"
        "return (sky * F * Day * SkyK + body * h * (1.0 - F)) / Opacity + night;\n")
    shade = custom(material, -450, 0, "Clear glass", code, inputs, f3, [("Opacity", f1)])
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shade, "Opacity", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(material)
    library.save_asset(LM + "/" + name)
    return material


def lm_lobby_material():
    """A modelled interior behind M_LandmarkClearGlass: its own colour, with the light the game
    does not bounce into it (Day), and warm lamplight at night (Glow); alpha = how much.
    Alpha 1 is an LED screen, lit in its own colours by day and night."""
    name = "M_LandmarkLobbyGlass"          # ("Glass": the game gives those their Glow and Day)
    material = lm_material(name)
    colour = node(material, unreal.MaterialExpressionVertexColor, -900, 0)
    glow = custom(material, -450, 200, "Lobby",
                  "if (VA > 0.985) return VC.rgb * (1.4 * Glow + 0.95 * Day);   // a lit screen, its own colours\n"
                  "return VC.rgb * VA * (float3(1.0, 0.62, 0.33) * Glow * Lamps + float3(0.92, 1.0, 1.0) * Day * Sun);",
                  [("VC", colour), ("VA", (colour, "A")), ("Glow", param(material, "scalar", "Glow", 0.0, -900, 200)),
                   ("Day", param(material, "scalar", "Day", 0.0, -900, 280)), ("Lamps", param(material, "scalar", "Lamps", 0.62, -900, 360)),
                   ("Sun", param(material, "scalar", "Sun", 0.22, -900, 440))], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    rough = node(material, unreal.MaterialExpressionConstant, -300, 400, r=0.7)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    return lm_finish(material, name)


LM_SHEER = {"SM_ArshtGlass"}               # meshes of translucent glass: Nanite does not draw it


def lm_kept_materials():
    """The landmark materials as they are saved, not rebuilt (SHIPSIM_LANDMARKS_KEEP=1, with
    SHIPSIM_LANDMARKS naming the meshes): so one new building does not rewrite every material."""
    names = {k: "M_Landmark" + k for k in LM_KINDS if k not in ("Clear", "Lobby", "Pane")}
    names.update({k: "M_Landmark" + k + "Glass" for k in ("Curtain", "Block", "BlockDim", "Casement", "Shop")})
    return {k: library.load_asset(LM + "/" + n) for k, n in names.items() if library.does_asset_exist(LM + "/" + n)}


def import_landmarks():
    only = os.environ.get("SHIPSIM_LANDMARKS", "").split()
    casa = "SM_CasaCasuarina"
    clevelander = "SM_Clevelander"
    if (not only or casa in only) and os.path.exists(os.path.join(LANDMARKS, "models", casa + ".glb")):
        import runpy
        install = runpy.run_path(os.path.join(PROJECT, "Tools", "unreal", "casa_casuarina_import.py"))["install"]
        install(PROJECT, assets, library, mel, nav_import, nav_texture, node, link, wire, custom, log)
    if (not only or clevelander in only) and os.path.exists(os.path.join(LANDMARKS, "models", clevelander + ".glb")):
        import runpy
        install = runpy.run_path(os.path.join(PROJECT, "Tools", "unreal", "clevelander_import.py"))["install"]
        install(PROJECT, assets, library, mel, nav_import, nav_texture, node, link, wire, custom, log)
    if only and all(name in (casa, clevelander) for name in only):
        return
    if os.environ.get("SHIPSIM_LANDMARKS_REUSE_MATERIALS") == "1":
        if not only:
            raise RuntimeError("Mesh-only landmark import requires SHIPSIM_LANDMARKS")
        for name in only:
            if name in (casa, clevelander):
                continue
            final = LM + "/" + name
            prior = library.load_asset(final)
            if not isinstance(prior, unreal.StaticMesh):
                raise RuntimeError("No existing mesh or materials for " + final)
            slots = {str(s.get_editor_property("material_slot_name")): s.get_editor_property("material_interface")
                     for s in prior.get_editor_property("static_materials")}
            mesh = nav_import(os.path.join(LANDMARKS, "models", name + ".glb"), final, True)
            if not mesh:
                raise RuntimeError("Mesh-only landmark import failed: " + final)
            for i, s in enumerate(mesh.get_editor_property("static_materials")):
                slot = str(s.get_editor_property("material_slot_name"))
                if not slots.get(slot):
                    raise RuntimeError("No existing material for " + final + " / " + slot)
                mesh.set_material(i, slots[slot])
            library.save_asset(final)
            log("landmark %s: mesh refreshed with existing materials" % name)
        return
    keep = bool(only) and os.environ.get("SHIPSIM_LANDMARKS_KEEP") == "1"
    if not keep:
        road_textures(LM_SCANS + ["Lawn", "Pavers", "Walk", "Wild"] + [t for t, *_ in LM_SURFACES.values()])
    mats = lm_kept_materials() if keep else {"Stucco": lm_wall_material("Stucco"), "Stone": lm_wall_material("Stone"), "Paint": lm_paint_material(),
            "Glass": lm_glass_material(), "Neon": lm_neon_material(), "Fabric": lm_fabric_material(),
            "Ground": lm_ground_material(), "Curtain": lm_curtain_material(),
            "Block": lm_block_material(), "BlockDim": lm_block_material(True), "Casement": lm_casement_material(), "Leaf": lm_leaf_material(), "Enamel": lm_enamel_material()}
    if not keep:
        mats.update({kind: lm_surface_material(kind) for kind in LM_SURFACES})
        mats.update({"Shop": lm_shop_material(), "Plaster": lm_plaster_material(), "Foliage": lm_foliage_material()})
        mats.update({"Ashlar": lm_ashlar_material(), "Terracotta": lm_terracotta_material(), "Coursed": lm_coursed_material()})
    mats.update({"Clear": lm_clear_material(), "Lobby": lm_lobby_material()})
    if not only or "SM_Delano" in only:
        mats["Pane"] = lm_pane_material()
    if "Sprig" in os.environ.get("SHIPSIM_LANDMARKS_REDO", "").split():     # (make it again, though it is saved)
        mats.pop("Sprig", None)
    source = os.path.join(LANDMARKS, "models")
    for file in sorted(os.listdir(source)):
        if not file.endswith(".glb"):
            continue
        name = os.path.splitext(file)[0]
        if name in (casa, clevelander) or (only and name not in only):
            continue
        final = LM + "/" + name
        mesh = nav_import(os.path.join(source, file), final, name not in LM_SHEER)
        if not mesh:
            continue
        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            slot_name = str(slot.get_editor_property("material_slot_name"))
            kind = next((k for k in LM_KINDS if k.lower() in slot_name.lower()), None)
            if kind == "Sprig" and kind not in mats:                   # (made the first time a building wears it)
                mats[kind] = lm_sprig_material()
            if kind:
                mesh.set_material(i, mats[kind])
            else:
                log("landmark %s: slot %s matches no kind" % (name, slot_name))
        library.save_asset(final)
        box = mesh.get_bounding_box()
        log("landmark %s: %d triangles, X %.0f..%.0f Y %.0f..%.0f Z %.0f..%.0f cm, slots %s" % (
            name, mesh.get_num_triangles(0), box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z,
            ", ".join(str(s.get_editor_property("material_slot_name")) for s in slots)))


# --- Props --------------------------------------------------------------------
# The street, beach and dock props of Tools/props/assets.json (free Fab models
# gathered by Tools/props/gather.py, made ready by Tools/props/prepare.py: packs
# cut into their objects, each standing on its origin), and your own lifeguard
# tower. Each object comes in as one mesh, /Game/Props/<slug>/SM_<name>, wearing
# its own materials; Content/Data/props.json gets each one's role (where
# Game/ShipProps puts it), the scale that makes it its real size (assets.json's
# "fit": metres tall, or long with "axis": "long"; "shape": [long, across, up] m
# to stretch it to; "own_material": the game's own material on every slot, for a
# model Unreal's glTF import draws black; "picture": the picture (in the model's
# folder) for one whose material comes in without it), where its foot is and which
# way it reaches out from it (a lamp's arm).
PROPS = os.path.join(PROJECT, "Tools", "props")
ASSET_DIR = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Fab", "Props")
PIECES = os.path.join(PROJECT, "Saved", "Props", "pieces")
# How far off each role is drawn (m); the rest 250.
PROP_CULL = {"light_main": 900, "light_street": 700, "pole": 900, "signal": 700, "shelter": 500, "lifeguard": 1500,
             "sign": 400, "flag": 600, "umbrella": 600, "sandfence": 500, "plant": 600, "vine": 300,
             "decal": 120, "manhole": 150, "leaves": 150, "grass": 150, "towel": 200, "float": 200, "beachstuff": 150,
             "driftwood": 200, "neon": 300, "buoy_red": 900, "buoy_green": 900}


def glb_materials(source):
    """A .glb's materials: [(name, alpha mode, the texture its colour comes in as, or None)]."""
    import struct
    with open(source, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF":
            return []
        size, kind = struct.unpack("<I4s", head[12:20])
        doc = json.loads(f.read(size)) if kind == b"JSON" else {}
    out = []
    for m in doc.get("materials", []):
        tex = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        image = doc["textures"][tex["index"]].get("source") if tex and tex["index"] < len(doc.get("textures", [])) else None
        if image is not None:  # (Unreal names the texture after its image, or by its number)
            image = doc["images"][image].get("name") or "%s_texture_%d" % (os.path.splitext(os.path.basename(source))[0], image)
        out.append((m.get("name", ""), m.get("alphaMode", "OPAQUE"), image))
    return out


def cut_out(mesh, source, folder, sway, every=False):
    """Unreal's glTF import leaves a cut-out (masked or blended) material plain grey,
    and some double-sided ones black (every: all its slots): put the plants' masked
    master on those slots instead, with the model's own colour."""
    found = {name: image for name, mode, image in glb_materials(source) if every or mode != "OPAQUE"}
    solid = {name for name, mode, image in glb_materials(source) if mode == "OPAQUE"}
    if not found:
        return
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        name = str(slot.get_editor_property("material_slot_name"))
        if name not in found:
            continue
        if found[name] is None:  # see-through with no picture of its own (glass): left out
            mesh.set_material(i, library.load_asset("/Game/Materials/M_Clear"))
            continue
        mi = plant_instance(folder, "Cut_%d" % i, "M_PlantSolid" if name in solid else "M_PlantSway", None, None, None,
                            unreal.LinearColor(1, 0, 0, 0), 0.0, sway=sway)
        texture = folder + "/" + found[name]
        if library.does_asset_exist(texture):
            mel.set_material_instance_texture_parameter_value(mi, "Base", library.load_asset(texture))
            library.save_asset(mi.get_path_name().split(".")[0])
        else:
            unreal.log_warning("SHIPSIM props: no colour for %s in %s" % (name, source))
        mesh.set_material(i, mi)


def plain_obj(mesh, folder):
    """Unreal's .obj import gives a Phong material that draws the model plain grey:
    put the plants' solid master on it instead, with the model's own colour."""
    pictures = [library.load_asset(p) for p in library.list_assets(folder, recursive=True)]
    pictures = [t for t in pictures if isinstance(t, unreal.Texture2D)]
    slots = mesh.get_editor_property("static_materials")
    if len(pictures) != 1 or len(slots) != 1:  # (the props' .obj files have one of each)
        unreal.log_warning("SHIPSIM props: %d pictures for %d materials in %s, left as they are" % (len(pictures), len(slots), folder))
        return
    mesh.set_material(0, plant_instance(folder, "Obj", "M_PlantSolid", pictures[0], None, None,
                                        unreal.LinearColor(1, 0, 0, 0), 0.0, sway=0.0))


def cap_textures(folder):
    """Small things want small textures (the streaming pool is shared with everything else)."""
    for p in library.list_assets(folder, recursive=True):
        texture = library.load_asset(p)
        if isinstance(texture, unreal.Texture2D) and texture.get_editor_property("max_texture_size") != 1024:
            texture.set_editor_property("max_texture_size", 1024)
            library.save_asset(p.split(".")[0])


def own_picture(mesh, folder, path):
    """A model whose material comes in without its picture (an FBX on a palette):
    the plants' solid master on every slot, with that picture."""
    picture = plant_texture(path, folder, "C")
    instance = plant_instance(folder, "Picture", "M_PlantSolid", picture, None, None, unreal.LinearColor(1, 0, 0, 0), 0.0, sway=0.0)
    for i in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(i, instance)


def nanite_materials(mesh, folder):
    """The materials an import made (in folder) marked for Nanite: unmarked, the game
    draws the mesh the old way instead, at its full detail, every copy."""
    for slot in mesh.get_editor_property("static_materials"):
        material = slot.material_interface
        base = material.get_base_material() if material else None
        if base and base.get_path_name().startswith(folder + "/") and not base.get_editor_property("used_with_nanite"):
            base.set_editor_property("used_with_nanite", True)
            library.save_asset(base.get_path_name().split(".")[0])


def import_prop(source, folder, final, sway=0.0, every=False, picture=None):
    """One model as one mesh at final (its folder emptied first)."""
    if library.does_directory_exist(folder):
        library.delete_directory(folder)
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.get_editor_property("mesh_pipeline").set_editor_property(
        "combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    task = unreal.AssetImportTask()
    task.filename = source
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = stack
    assets.import_asset_tasks([task])
    meshes = [library.load_asset(p) for p in library.list_assets(folder, recursive=True)]
    meshes = [m for m in meshes if isinstance(m, unreal.StaticMesh)]
    if not meshes:
        unreal.log_error("SHIPSIM props: no mesh from %s" % source)
        return None
    if len(meshes) > 1:
        unreal.log_warning("SHIPSIM props: %d meshes from %s, keeping the biggest" % (len(meshes), source))
        meshes.sort(key=lambda m: -m.get_num_triangles(0))
    library.rename_asset(meshes[0].get_path_name().split(".")[0], final)
    mesh = library.load_asset(final)
    if source.lower().endswith(".glb"):
        cut_out(mesh, source, folder, sway, every)
    elif source.lower().endswith(".obj"):
        plain_obj(mesh, folder)
    if picture:
        own_picture(mesh, folder, picture)
    cap_textures(folder)
    for p in library.list_assets(folder, recursive=True):
        library.save_asset(p)
    return mesh


def import_props():
    import_table(os.path.join(PROPS, "assets.json"), ASSET_DIR, "/Game/Props", "props.json", "SHIPSIM_PROPS", PROP_CULL)


def import_table(table_path, asset_dir, content, out_name, only_name, culls):
    """The models of one table (the props', or the rocks'), one mesh each under
    content, with what the game needs of them in Content/Data/<out_name>."""
    table = json.load(open(table_path))
    pieces_path = os.path.join(PIECES, "pieces.json")
    if not os.path.exists(pieces_path):
        log("props: run Tools/props/prepare.py first")
        return
    pieces = json.load(open(pieces_path))
    only = os.environ.get(only_name, "").split()
    kinds, credits = [], []
    for a in table["assets"]:
        slug = a["slug"]
        if a.get("skip") or not a.get("role"):
            continue
        if "uid" in a:
            credits.append('"%s" by %s' % (a["title"], a["by"]))
        found = []  # (name, mesh, standing on its origin, a pole's crossarm)
        if a.get("existing"):
            mesh = library.load_asset(a["existing"]) if library.does_asset_exist(a["existing"]) else None
            if not mesh:
                log("props: no %s (run the marinas step)" % a["existing"])
                continue
            found.append((slug, mesh, False, None))
        else:
            if slug not in pieces:
                log("props: no %s (run Tools/props/gather.py and prepare.py)" % slug)
                continue
            for p in pieces[slug]:
                folder = "%s/%s/%s" % (content, slug, p["name"]) if len(pieces[slug]) > 1 else "%s/%s" % (content, slug)
                final = folder + "/SM_" + p["name"]
                redo = slug in only if only else os.environ.get("SHIPSIM_REIMPORT")  # SHIPSIM_PROPS (_ROCKS) narrows a reimport
                if library.does_asset_exist(final) and not redo:
                    mesh = library.load_asset(final)
                    cap_textures(folder)
                else:
                    picture = os.path.join(asset_dir, a["category"], slug, a["picture"]) if a.get("picture") else None
                    mesh = import_prop(p["file"], folder, final, 0.5 if a["role"] in ("plant", "grass", "vine") else 0.0,
                                       a.get("own_material", False), picture)
                if mesh:
                    # Nanite for all of them: thousands of copies in view, some of them dense scans.
                    settings = mesh.get_editor_property("nanite_settings")
                    if not settings.get_editor_property("enabled"):
                        settings.set_editor_property("enabled", True)
                        mesh.set_editor_property("nanite_settings", settings)
                        library.save_asset(final)
                    nanite_materials(mesh, folder)
                    found.append((p["name"], mesh, p["file"].lower().endswith(".glb") and "reach" in p, p.get("arm")))
        for name, mesh, footed, arm in found:
            box = mesh.get_bounding_box()
            lo, hi = box.min, box.max
            up = hi.z - lo.z
            long = max(hi.x - lo.x, hi.y - lo.y)
            fit = a.get("fit", 0)
            extent = long if a.get("axis") == "long" else up
            scale = fit * 100 / extent if fit and extent > 1e-3 else 1.0
            # Where it stands (cm, the mesh's own axes): its origin if prepare.py put
            # it there, else the middle of its underside.
            pivot = [0.0, 0.0, lo.z] if footed else [(lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z]
            reach = [((lo.x + hi.x) / 2 - pivot[0]) * scale / 100, ((lo.y + hi.y) / 2 - pivot[1]) * scale / 100]
            size = [(hi.x - lo.x) * scale / 100, (hi.y - lo.y) * scale / 100, up * scale / 100]
            stretch = round(scale, 6)
            if a.get("shape"):  # its real size, metres long, across and up (a scan too chunky for what it is)
                along_x = hi.x - lo.x >= hi.y - lo.y
                want = [a["shape"][0], a["shape"][1]] if along_x else [a["shape"][1], a["shape"][0]]
                size = [want[0], want[1], a["shape"][2]]
                stretch = [round(size[0] * 100 / max(hi.x - lo.x, 1e-3), 6), round(size[1] * 100 / max(hi.y - lo.y, 1e-3), 6),
                           round(size[2] * 100 / max(up, 1e-3), 6)]
            nanite = mesh.get_editor_property("nanite_settings").get_editor_property("enabled")
            role = a.get("piece_roles", {}).get(name, a["role"])
            kinds.append({"name": name, "role": role, "mesh": mesh.get_path_name(), "scale": stretch,
                          "pivot": [round(v, 2) for v in pivot], "size": [round(v, 3) for v in size],
                          "reach": [round(v, 3) for v in reach], "cull": culls.get(role.split("_")[0] if role.startswith("sign") else role, 250)})
            if arm:  # a pole's top crossarm (the way it runs in the mesh's x, y; its ends, height and the top, m)
                kinds[-1]["arm"] = [round(arm[0], 4), round(arm[1], 4)] + [round(v * scale, 3) for v in arm[2:]]
            log("prop %s (%s): %d triangles%s, %.2f x %.2f x %.2f m at scale %.4g, reach %.2f, %.2f m" % (
                name, role, mesh.get_num_triangles(0), " (Nanite)" if nanite else "", size[0], size[1], size[2],
                scale, reach[0], reach[1]))
    doc = {"credit": table["credit"] + ": " + "; ".join(credits) + ".", "kinds": kinds}
    path = os.path.join(PROJECT, "Content", "Data", out_name)
    with open(path, "w") as f:
        f.write('{"credit": %s,\n"kinds": [\n' % json.dumps(doc["credit"]))
        f.write(",\n".join(json.dumps(k) for k in kinds))
        f.write("\n]}\n")
    log("%s: %d models in %s" % (out_name, len(kinds), path))


# --- Rocks --------------------------------------------------------------------
# The limestone, riprap and concrete of Tools/rocks/assets.json (free Fab scans
# gathered into $SHIPSIM_ASSETS/Fab/Rocks by Tools/props/gather.py --table=..., and
# the tetrapod and dolos Tools/rocks/armour.py makes), made ready by Tools/props/
# prepare.py --table=Tools/rocks/assets.json, one mesh each in /Game/Rocks;
# Content/Data/rocks.json says what each is (Game/ShipRocks places them).
# SHIPSIM_ROCKS="Slug ..." brings only some in again.
ROCK_CULL = {"boulder": 900, "ledge": 900, "riprap": 900, "concrete": 900, "concrete_rubble": 700, "armour": 900}


def import_rocks():
    import_table(os.path.join(PROJECT, "Tools", "rocks", "assets.json"),
                 os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Fab", "Rocks"),
                 "/Game/Rocks", "rocks.json", "SHIPSIM_ROCKS", ROCK_CULL)
    rock_materials()


def rock_material():
    """The rocks' master: the scan's colour times Tint (the game turns a limestone shore's
    rock paler and the rock under the water olive with algae; the scans' own materials
    have nothing to set), its normal map, roughness from a mask's channel."""
    material = new_material("M_RockScan")
    material.set_editor_property("used_with_instanced_static_meshes", True)
    material.set_editor_property("used_with_nanite", True)
    white = library.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    mask = linear_white()
    flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    base = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, -200, parameter_name="Base", texture=white,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, 100, parameter_name="Normal", texture=flat,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    rough = node(material, unreal.MaterialExpressionTextureSampleParameter2D, -900, 400, parameter_name="Rough", texture=mask,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    tint = node(material, unreal.MaterialExpressionVectorParameter, -900, -400, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    # (RoughChannel: which channel of Rough is the roughness, RoughBias added: no map, 0.85.)
    channel = node(material, unreal.MaterialExpressionVectorParameter, -900, 650, parameter_name="RoughChannel",
                   default_value=unreal.LinearColor(0, 0, 0, 0))
    bias = node(material, unreal.MaterialExpressionScalarParameter, -900, 800, parameter_name="RoughBias", default_value=0.85)
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    shade = custom(material, -450, 0, "Rock",
                   "Rough = saturate(dot(R.rgb, RC.rgb) + RB);\n"
                   "return saturate(B.rgb * T.rgb);",
                   [("B", base), ("R", rough), ("T", tint), ("RC", channel), ("RB", bias)], f3, [("Rough", f1)])
    mel.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(shade, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(material)
    library.save_asset("/Game/Materials/M_RockScan")


def rock_source_material(folder, slot):
    """The material a rock model's slot came in with (once on M_RockScan, found again
    by the slot's name in the model's folder)."""
    current = slot.material_interface
    if current and current.get_base_material() and current.get_base_material().get_name() != "M_RockScan":
        return current
    if library.does_asset_exist(folder + "/MI_Picture"):  # (own_picture's: the model came without its picture)
        return library.load_asset(folder + "/MI_Picture")
    for name in (str(slot.get_editor_property("material_slot_name")), str(slot.get_editor_property("imported_material_slot_name"))):
        if name and name != "None" and library.does_asset_exist(folder + "/" + name):
            found = library.load_asset(folder + "/" + name)
            if isinstance(found, unreal.MaterialInterface):
                return found
    return None


def rock_textures(material):
    """The project's textures a material uses (by the asset registry's references)."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True,
                                                     include_searchable_names=False, include_soft_management_references=False,
                                                     include_hard_management_references=False)
    out = []
    for package in registry.get_dependencies(material.get_outermost().get_name(), options) or []:
        package = str(package)
        if not package.startswith("/Game/"):
            continue
        for asset in registry.get_assets_by_package_name(package):
            if str(asset.asset_class_path.asset_name) == "Texture2D":
                out.append(asset.get_asset())
    return out


def rock_materials():
    """Every rock model's slots on M_RockScan, with the textures its own material used:
    the colour (sRGB), the normal map, and a mask for the roughness (glTF's
    metallic-roughness map: roughness in green). Run alone as the "rockmats" step."""
    rock_material()
    kinds = json.load(open(os.path.join(PROJECT, "Content", "Data", "rocks.json")))["kinds"]
    done = 0
    for kind in kinds:
        path = kind["mesh"].split(".")[0]
        mesh = library.load_asset(path)
        if not mesh:
            continue
        folder = path.rsplit("/", 1)[0]
        changed = False
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            material = rock_source_material(folder, slot)
            if not material:
                log("rock material %s slot %d: none found" % (path, i))
                continue
            base = normal = rough = None
            for texture in rock_textures(material):
                settings = texture.get_editor_property("compression_settings")
                if settings == unreal.TextureCompressionSettings.TC_NORMALMAP:
                    normal = normal or texture
                elif texture.get_editor_property("srgb"):
                    base = base or texture
                else:
                    rough = rough or texture
            name = "MI_Rock_%d" % i
            if library.does_asset_exist(folder + "/" + name):
                library.delete_asset(folder + "/" + name)
            mi = assets.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(mi, library.load_asset("/Game/Materials/M_RockScan"))
            if base:
                mel.set_material_instance_texture_parameter_value(mi, "Base", base)
            if normal:
                mel.set_material_instance_texture_parameter_value(mi, "Normal", normal)
            if rough:
                mel.set_material_instance_texture_parameter_value(mi, "Rough", rough)
                mel.set_material_instance_vector_parameter_value(mi, "RoughChannel", unreal.LinearColor(0, 1, 0, 0))
                mel.set_material_instance_scalar_parameter_value(mi, "RoughBias", 0.0)
            library.save_asset(folder + "/" + name)
            mesh.set_material(i, mi)
            changed = True
            log("rock material %s slot %d: colour %s, normal %s, roughness %s" % (
                path, i, base.get_name() if base else "-", normal.get_name() if normal else "-", rough.get_name() if rough else "-"))
        if changed:
            library.save_asset(path)
            done += 1
    log("rock materials: %d models on M_RockScan" % done)


# --- The level ---------------------------------------------------------------

def level():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    path = "/Game/Maps/Miami"
    if library.does_asset_exist(path):
        levels.load_level(path)
        for actor in actors.get_all_level_actors():
            actors.destroy_actor(actor)
    elif not levels.new_level(path):
        raise RuntimeError("could not make the level")

    def spawn(kind, label, z=0.0):
        actor = actors.spawn_actor_from_class(kind, unreal.Vector(0, 0, z))
        actor.set_actor_label(label)
        return actor

    # Mid afternoon: the sun 40 degrees up in the south-west.
    sun = spawn(unreal.DirectionalLight, "Sun", 5000)
    sun.set_actor_rotation(unreal.Rotator(roll=0, pitch=-39.6, yaw=52.5), False)
    light = sun.get_component_by_class(unreal.DirectionalLightComponent)
    light.set_mobility(unreal.ComponentMobility.MOVABLE)
    light.set_intensity(8.0)
    light.set_light_color(unreal.LinearColor(1.0, 0.95, 0.89, 1.0))
    light.set_editor_property("atmosphere_sun_light", True)
    light.set_editor_property("dynamic_shadow_distance_movable_light", 60000.0)
    light.set_editor_property("dynamic_shadow_cascades", 3)

    spawn(unreal.SkyAtmosphere, "Sky")
    skylight = spawn(unreal.SkyLight, "Sky light", 5000).get_component_by_class(unreal.SkyLightComponent)
    skylight.set_mobility(unreal.ComponentMobility.MOVABLE)
    skylight.set_editor_property("real_time_capture", True)

    fog = spawn(unreal.ExponentialHeightFog, "Haze").get_component_by_class(unreal.ExponentialHeightFogComponent)
    fog.set_editor_property("fog_density", 0.0015)
    fog.set_editor_property("fog_height_falloff", 0.05)
    fog.set_editor_property("start_distance", 30000.0)
    fog.set_editor_property("fog_max_opacity", 0.85)

    volume = spawn(unreal.PostProcessVolume, "Exposure")
    volume.set_editor_property("unbound", True)
    settings = volume.get_editor_property("settings")
    for key, value in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                       ("auto_exposure_apply_physical_camera_exposure", False),
                       ("auto_exposure_bias", 0.0),
                       ("motion_blur_amount", 0.0)):
        settings.set_editor_property("override_" + key, True)
        settings.set_editor_property(key, value)
    volume.set_editor_property("settings", settings)

    spawn(unreal.load_class(None, "/Script/ShipSim.ShipOcean"), "Ocean")
    spawn(unreal.load_class(None, "/Script/ShipSim.ShipWorld"), "Coast")
    if not levels.save_current_level():
        raise RuntimeError("could not save the level")


if "boats" in STEPS:
    import_boats()
elif "cockpits" in STEPS:
    import_boats("cockpit_")
# Frickie's yacht, made by Tools/frickie/build.py (neither is kept in git).
FRICKIE = os.path.join(PROJECT, "Saved", "Frickie")
if os.path.exists(os.path.join(FRICKIE, "boat_frickie.glb")) and ("frickie" in STEPS or "boats" in STEPS):
    import_boats("boat_frickie", FRICKIE)
# The Apache 47 and her wheel and throttles, made by Tools/apache/apache_blender.py.
APACHE = os.path.join(PROJECT, "Saved", "Apache")
APACHE_COAT = 0.07
if os.path.exists(os.path.join(APACHE, "boat_apache.glb")) and ("apache" in STEPS or "boats" in STEPS):
    import_boats("boat_apache", APACHE)
    import_boats("cockpit_apache", APACHE)
    for path in library.list_assets("/Game/Boats/boat_apache", recursive=True):
        asset = library.load_asset(path)
        if isinstance(asset, unreal.Texture2D):
            # Her paint is one long picture: the streamer takes her for small on the screen
            # and leaves the lettering in blocks.
            asset.set_editor_property("never_stream", True)
            library.save_asset(path)
        elif isinstance(asset, unreal.MaterialInstanceConstant) and asset.get_name() in ("apache_paint", "apache_deck", "apache_gelcoat"):
            # In Blender the coat is at 0.025, where the sun's image is under a pixel and the
            # game never shows it. A touch wider, it flares as it runs along the bow.
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(asset, "ClearCoatRoughnessFactor", APACHE_COAT)
            library.save_asset(path)
# The sport superyacht, made by Tools/superyacht/build.py (neither is kept in git).
SUPERYACHT2 = os.path.join(PROJECT, "Saved", "Superyacht2")
if os.path.exists(os.path.join(SUPERYACHT2, "boat_superyacht2.glb")) and ("superyacht2" in STEPS or "boats" in STEPS):
    import_boats("boat_superyacht2", SUPERYACHT2)
if "cockpits" in STEPS:
    screen_material()
if "beach" in STEPS:
    beach_textures()
if "materials" in STEPS or "beach" in STEPS:
    if library.does_asset_exist("/Game/Textures/Beach/T_AerC"):
        beach_material()
    else:
        log("no sand textures: run Tools/textures/fetch.sh, then the beach step")
if "plants" in STEPS:
    plant_material("M_PlantSway", True)
    plant_material("M_PlantSolid", False)
    import_palms()
    import_trees()
if "materials" in STEPS:
    screen_material()
    land_material()
    clear_material()
    spray_material()
    shaft_material()
    rain_material()
    stars_material()
    glow_material()
    ocean_material()
if "materials" in STEPS or "clouds" in STEPS:
    clouds_material()
    cloud_shadow_material()
    cloud_volume_material()
if "materials" in STEPS or "spindrift" in STEPS:
    spindrift_material()
if "materials" in STEPS or "wakefield" in STEPS:
    wake_field_materials()
if "ocean" in STEPS and "materials" not in STEPS:
    ocean_material()
if "ocean" in STEPS or "materials" in STEPS or "foam" in STEPS:
    foam_material()
if "ocean" in STEPS or "materials" in STEPS:
    ripple_material()
if "wakes" in STEPS and "materials" not in STEPS:
    spray_material()
if "materials" in STEPS or "wakes" in STEPS:
    bowwave_material()
    ribbon_material()
if "materials" in STEPS or "roads" in STEPS:
    road_textures()
    road_material()
    ground_material()
    seawall_material()
    built_material()
if "navaids" in STEPS:
    import_navaids()
if "marinas" in STEPS:
    import_marinas()
if "props" in STEPS:
    import_props()
if "rocks" in STEPS:
    import_rocks()
if "rockmats" in STEPS and "rocks" not in STEPS:
    rock_materials()
if "landmarks" in STEPS:
    import_landmarks()
if "walker" in STEPS:
    walker()
if "jason" in STEPS:
    jason()
if "seasounds" in STEPS:
    sea_sounds()
if "level" in STEPS:
    level()
log("setup done")
