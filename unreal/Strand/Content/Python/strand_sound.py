"""Imports the sounds in Art/Sound into /Game/Strand/Sound, called by init_unreal.py when the editor opens the project.

A sound is imported again when its file has changed since the last time.
"""
import json, os
import unreal

ROOT = '/Game/Strand/Sound'
LOOPS = ('wind', 'meadow', 'river', 'ford', 'wading', 'town_fire', 'bells', 'crowd_far', 'fight_near_', 'march', 'breath_', 'burning', 'music_calm', 'music_battle', 'music_peak')


def build(force=False):
    project = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()); folder = os.path.join(project, 'Art', 'Sound'); note = os.path.join(project, 'Saved', 'StrandSounds.json')
    if not os.path.isdir(folder): return
    try:
        with open(note) as f: done = json.load(f)
    except (OSError, ValueError): done = {}
    assets = unreal.EditorAssetLibrary; jobs = []; sizes = {}
    for f in sorted(os.listdir(folder)):
        name, kind = os.path.splitext(f)
        if kind not in ('.flac', '.ogg', '.wav'): continue
        s = os.stat(os.path.join(folder, f)); sizes[f] = [s.st_size, int(s.st_mtime)]
        if not force and done.get(f) == sizes[f] and assets.does_asset_exist(f'{ROOT}/{name}'): continue
        t = unreal.AssetImportTask(); t.filename = os.path.join(folder, f); t.destination_path = ROOT; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    if not jobs: return
    unreal.log(f'Gullmarch Strand: importing {len(jobs)} sounds.'); unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(jobs); failed = []
    for t in jobs:
        f = os.path.basename(t.filename); name = os.path.splitext(f)[0]; wave = unreal.load_asset(f'{ROOT}/{name}')
        if wave is None: failed.append(f); continue
        if name.startswith(LOOPS): wave.set_editor_property('looping', True)
        assets.save_loaded_asset(wave); done[f] = sizes[f]
    os.makedirs(os.path.dirname(note), exist_ok=True)
    with open(note, 'w') as f: json.dump(done, f)
    if failed: unreal.log_error('Gullmarch Strand: these sounds did not import: ' + ', '.join(failed))
    else: unreal.log('Gullmarch Strand: sounds ready.')
