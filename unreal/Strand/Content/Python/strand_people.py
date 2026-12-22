"""Imports the soldiers in Art/People into /Game/Strand/People, called by init_unreal.py when the editor opens the project.

Each SK_<name>_LOD0.fbx becomes one mesh with its lighter levels. All share the first one's skeleton, and the A_*.fbx in every Clips folder play on it.
Who uses them is set in Config/DefaultStrand.ini. A file is imported again when it has changed since the last time.
"""
import hashlib, json, os
import unreal

ROOT = '/Game/Strand/People'
ASSETS = unreal.EditorAssetLibrary


def console(line): unreal.SystemLibrary.execute_console_command(None, line)


def options(skeleton, clip):
    o = unreal.FbxImportUI(); o.automated_import_should_detect_type = False; o.create_physics_asset = False; o.import_as_skeletal = True; o.import_textures = False
    o.mesh_type_to_import = o.original_import_type = unreal.FBXImportType.FBXIT_ANIMATION if clip else unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.import_mesh, o.import_animations, o.import_materials, o.skeleton = not clip, clip, not clip, skeleton
    if clip: o.anim_sequence_import_data.set_editor_property('animation_length', unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    else:
        d = o.skeletal_mesh_import_data; d.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS); d.set_editor_property('use_t0_as_ref_pose', False); d.set_editor_property('import_morph_targets', False)
    return o


def bring(path, name, skeleton, clip=None):      # clip: the folder it belongs in
    t = unreal.AssetImportTask(); t.filename = path; t.destination_path = f'{ROOT}/{clip}' if clip else ROOT; t.destination_name = name; t.automated = True; t.replace_existing = True; t.save = True; t.options = options(skeleton, bool(clip))
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]); return unreal.load_asset(f'{t.destination_path}/{name}')


def build(force=False):
    project = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()); folder = os.path.join(project, 'Art', 'People'); note = os.path.join(project, 'Saved', 'strand_people.json')
    if not os.path.isdir(folder): return
    def mark(*files):
        h = hashlib.md5()
        for f in files: h.update(open(f, 'rb').read())
        return h.hexdigest()
    try: done = {} if force else json.load(open(note))
    except (OSError, ValueError): done = {}
    maker = os.path.join(project, 'Source', 'Strand', 'StrandPeopleBuild.cpp'); skeleton, failed = None, []
    console('Interchange.FeatureFlags.Import.FBX 0')      # the options above belong to the older importer
    try:
        for f in sorted(os.listdir(folder)):
            if not (f.startswith('SK_') and f.endswith('_LOD0.fbx')): continue
            name = f[:-len('_LOD0.fbx')]; levels = [os.path.join(folder, f)]; asset = f'{ROOT}/{name}'
            while os.path.exists(p := os.path.join(folder, f'{name}_LOD{len(levels)}.fbx')): levels.append(p)
            now = mark(maker, *levels); mesh = unreal.load_asset(asset) if ASSETS.does_asset_exist(asset) else None
            if mesh is None or done.get(name) != now:
                unreal.log(f'Gullmarch Strand: importing {name}.'); mesh = bring(levels[0], name, skeleton)
                if mesh is None: failed.append(f); continue
                tools = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
                for i, p in enumerate(levels[1:], 1):
                    if tools.import_lod(mesh, i, p) < 0: failed.append(os.path.basename(p))
                ASSETS.save_directory(ROOT);      # its skeleton and materials too
                console(f'Strand.BuildBody {asset}.{name}'); done[name] = now
            skeleton = skeleton or mesh.skeleton
        for kind in sorted(d for d in os.listdir(folder) if d.startswith('Clips')) if skeleton else []:      # one folder for each weapon
            for f in sorted(os.listdir(os.path.join(folder, kind))):
                if not f.endswith('.fbx'): continue
                path = os.path.join(folder, kind, f); name = f[:-4]; key = f'{kind}/{name}'; now = mark(path)
                if done.get(key) == now and ASSETS.does_asset_exist(f'{ROOT}/{key}'): continue
                if bring(path, name, skeleton, kind) is None: failed.append(f'{kind}/{f}')
                else: done[key] = now
    finally: console('Interchange.FeatureFlags.Import.FBX 1')
    os.makedirs(os.path.dirname(note), exist_ok=True)
    with open(note, 'w') as out: json.dump(done, out)
    if failed: unreal.log_error('Gullmarch Strand: these people did not import: ' + ', '.join(failed))
    else: unreal.log('Gullmarch Strand: people ready.')
