"""Imports the town's surfaces, writes its materials and has the engine build its Nanite meshes. Called at the end of init_unreal.py.

Only what has changed is made again. To force everything, in the editor's Python console:
    import init_unreal, strand_town; strand_town.build(vars(init_unreal), force=True)
The meshes come from Art/Town/*.sprop, which tools/battlefield/siege_town.py writes. A vertex's colour is the tone of its stone or timber, with
the rain streaks and the damp foot already in it: 0.5 leaves a surface as it is.
"""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = '/Game/Strand/Town'
LAYERS = {'Stone': 2.0, 'Wood': 1.0, 'Plaster': 1.0, 'Thatch': 1.0}      # and how often its picture repeats in one step of the UVs
PLAIN = ('Iron', 'Cloth', 'Flag', 'Grass', 'Glow', 'Leaf')
MATERIALS = [f'M_Kit{n}' for n in (*LAYERS, *PLAIN, 'Sett')]

STONE = '''
float3 Q = WorldPos * 0.01; float Broad = F.Fbm(Q.xy * 0.07 + Q.z * 0.05), Fine = F.Fbm(Q.xy * 2.7 + Q.z * 2.1);
float3 C = Base * Tone * 2 * float3(1.02, 0.9, 0.74) * lerp(0.78, 1.16, Broad) * lerp(0.95, 1.05, Seed);
float Moss = smoothstep(0.55, 0.92, Up.z + (Fine - 0.5) * 0.7) * smoothstep(0.4, 0.62, F.Fbm(Q.xy * 0.6 + Q.z * 0.5));
C = lerp(C, float3(0.085, 0.092, 0.04) * (0.5 + Fine), Moss * 0.65);
float Lichen = smoothstep(0.63, 0.72, F.Fbm(Q.xy * 1.3 + Q.z * 1.9 + 9)) * smoothstep(0.45, 0.6, Broad); return lerp(C, C * float3(1.3, 1.22, 0.92) + 0.015, Lichen * 0.6);
'''
# Freestanding masonry can accumulate moss on a flat top. Foot traffic
# keeps most of the limestone clean, with deposits only at the recessed toes.
SETT = '''
float3 Q=WorldPos*.01;
float patch=F.Fbm(Q.xy*.84+Q.z*.17);
float face=saturate((Tone.g-.23)*3.9);
float warm=smoothstep(.20,.82,Seed*.72+patch*.28);
float3 lime=lerp(float3(.98,.96,.94),float3(1.18,1.025,.80),warm);
float fleck=F.Fbm(Q.xy*32.);
float3 C=(Base*.94+float3(.081,.072,.060))*lime*Tone*2.34;
C*=lerp(.84,1.12,patch)*lerp(.82,1.16,fleck);
float wet=smoothstep(.58,.81,patch+.28*(fleck-.5));
float stain=(1-face)*smoothstep(.44,.68,patch)*.69;
C=lerp(C,C*float3(.49,.55,.32),stain);
return C*(1-.24*wet)*(1-.21*(1-face));
'''
WOOD = 'float3 Q = WorldPos * 0.01; return Base * Tone * 2 * lerp(0.72, 1.12, F.Fbm(Q.xy * 0.9 + Q.z * 0.7)) * lerp(0.82, 1.1, Seed);'
# the limewash of each house has its own shade, dirtier low down and under the beams, where the tone says so
PLASTER = 'float3 Q = WorldPos * 0.01; float N = F.Fbm(Q.xy * 0.8 + Q.z * 0.6); float3 Wash = Seed < 0.3 ? float3(0.8, 0.72, 0.58) : Seed < 0.55 ? float3(0.86, 0.67, 0.46) : Seed < 0.75 ? float3(0.72, 0.68, 0.6) : float3(0.84, 0.6, 0.47); return Base * Tone * 2 * Wash * lerp(0.62, 1.05, N) * 0.86;'
THATCH = 'float3 Q = WorldPos * 0.01; float N = F.Fbm(Q.xy * 0.7 + Q.z * 0.4); return Base * Tone * 2 * lerp(float3(0.62, 0.6, 0.52), float3(1.0, 0.92, 0.78), N) * lerp(0.75, 1.08, Seed);'
IRON = 'float3 Q = WorldPos * 0.01; float Rust = smoothstep(0.44, 0.66, F.Fbm(Q.xy * 9 + Q.z * 7) * 0.7 + F.Fbm(Q.xy * 41 + Q.z * 37) * 0.3); '
CLOTH = '''
float3 Q=WorldPos*.01;
float2 warp=UV*1150;
float2 AA=1-smoothstep(.7,3.1,fwidth(warp));
float threads=dot(sin(warp)*AA,float2(.062,.047));
float nearWeave=1-smoothstep(400,1550,Depth);
float dye=F.Fbm(Q.xy*1.28+Q.z*2.9);
float folds=F.Fbm(Q.xy*8.4+Q.z*3.8);
float3 sun=Tone*2*(.38+.27*dye+.095*folds);
float chroma=max(sun.r,max(sun.g,sun.b))-min(sun.r,min(sun.g,sun.b));
sun=lerp(sun,dot(sun,float3(.23,.64,.13)).xxx,.26*smoothstep(.045,.29,chroma));
return sun*(.97+threads*nearWeave);
'''
FLAG = 'float T = saturate(UV.x), Ph = Time * 4.4 + dot(WorldPos.xy, float2(0.0031, 0.0047)); return float3(0.86, 0.5, 0.1) * (sin(T * 6 + UV.y * 1.7 - Ph) * 11 + sin(T * 11 - UV.y * 2 - Ph * 1.8) * 4) * T;'
GLOW = 'float Flick = 0.86 + 0.09 * sin(Time * 7.3 + Seed * 40) + 0.05 * sin(Time * 17.1 + Seed * 90); return Tone * Tone * float3(1.25, 0.72, 0.34) * Flick * Strength;'

# The woods on the ridges, lit by hand like the hills they stand on (M_FieldHighland): shadows and the fog do not reach that far. The colours in the files are 5 times a leaf's own.
LEAF = '''
float3 Q = WorldPos * 0.01; float Stand = F.Fbm(Q.xy * 0.011 + 7); float3 Leaf = Tone * 0.4 * lerp(float3(0.72, 0.86, 0.95), float3(1.22, 1.08, 0.8), saturate(Seed * 0.6 + Stand * 0.7 - 0.15));
float3 C = float3(0.004, 0.009, 0.011) + Leaf * (float3(0.6, 0.72, 0.86) * (0.62 + 0.38 * Up.z) + float3(2.04, 1.68, 1.34) * saturate(dot(Up, float3(0.714, -0.62, 0.326)) * 0.8 + 0.12));
'''


def build(context, force=False):
    import unreal as E
    a = SimpleNamespace(**context); P = E.MaterialProperty; S = E.MaterialSamplerType; ISM = (E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, E.MaterialUsage.MATUSAGE_NANITE)
    project = Path(E.Paths.convert_relative_path_to_full(E.Paths.project_dir())); art = project / 'Art/Town'; note = project / 'Saved/strand_town.json'
    def mark(*files):
        h = hashlib.md5()
        for f in files: h.update(f.read_bytes())
        return h.hexdigest()
    maker = project / 'Source/Strand/StrandPieces.cpp'; pieces = sorted(art.glob('*.sprop')); pictures = sorted(art.glob('*.jpg'))
    now = {'materials': mark(Path(__file__), Path(__file__).with_name('strand_field.py'), *pictures), 'maker': mark(maker), **{f.stem: mark(f) for f in pieces}}
    try: was = json.loads(note.read_text()) if not force else {}
    except (OSError, ValueError): was = {}
    fresh = was.get('materials') == now['materials'] and all(a.ASSETS.does_asset_exist(f'{ROOT}/{n}') for n in MATERIALS)
    if was.get('maker') != now['maker']: was = {}
    # Graphs are updated on the same UMaterial objects. Only changes to the
    # mesh maker, baked source or a missing package require rebuilding Nanite.
    due = [f.stem for f in pieces if was.get(f.stem) != now[f.stem] or not a.ASSETS.does_asset_exist(f'{ROOT}/SM_{f.stem}')]
    if not fresh: _materials(E, a, P, S, ISM, pictures)
    if due:
        E.log(f'Tumbleton: building {len(due)} pieces of the town. The first time takes several minutes.')
        E.SystemLibrary.execute_console_command(None, 'Strand.BuildTown ' + ' '.join(due))
    lost = [f.stem for f in pieces if not a.ASSETS.does_asset_exist(f'{ROOT}/SM_{f.stem}')]
    if lost: raise RuntimeError('These pieces of the town were not made: ' + ', '.join(lost))
    if due or not fresh: note.parent.mkdir(exist_ok=True); note.write_text(json.dumps(now)); E.log('Tumbleton: the town is ready.')


def _materials(E, a, P, S, ISM, pictures):
    tools = E.AssetToolsHelpers.get_asset_tools(); jobs, tex = [], {}
    for f in pictures:
        t = E.AssetImportTask(); t.filename = str(f); t.destination_path = f'{ROOT}/Textures'; t.automated = True; t.replace_existing = True; t.save = False; jobs.append(t)
    tools.import_asset_tasks(jobs)
    for f in pictures:
        t = E.load_asset(f'{ROOT}/Textures/{f.stem}')
        if t is None: raise RuntimeError(f'{f.name} did not import')
        C = E.TextureCompressionSettings; kind = f.stem.rsplit('_', 1)[1]
        t.set_editor_property('srgb', kind == 'BaseColor'); t.set_editor_property('compression_settings', {'Normal': C.TC_NORMALMAP, 'ORH': C.TC_MASKS}.get(kind, C.TC_DEFAULT)); a.ASSETS.save_loaded_asset(t); tex[f.stem] = t

    def begin(name, **props):      # kept when it is there already, so that the meshes stay joined to it
        path = f'{ROOT}/{name}'
        if a.ASSETS.does_asset_exist(path): m = E.load_asset(path); a.LIB.delete_all_material_expressions(m)
        else: m = tools.create_asset(name, ROOT, E.Material, E.MaterialFactoryNew())
        for k, v in props.items(): m.set_editor_property(k, v)
        return m
    def number(m, value, y): return a.node(m, E.MaterialExpressionConstant, -400, y, r=value)
    def common(m): return {'WorldPos': a.node(m, E.MaterialExpressionWorldPosition, -1200, 0), 'Tone': a.node(m, E.MaterialExpressionVertexColor, -1200, 120), 'Seed': a.node(m, E.MaterialExpressionPerInstanceRandom, -1200, 260)}
    # init_unreal's noise also declares G and H, which stay unused here
    N = a.NOISE

    for layer, code in (('Stone', STONE), ('Stone', SETT), ('Wood', WOOD), ('Plaster', PLASTER), ('Thatch', THATCH)):
        paving = code == SETT
        m = begin('M_KitSett' if paving else f'M_Kit{layer}'); at = a.node(m, E.MaterialExpressionTextureCoordinate, -1300, 500, u_tiling=LAYERS[layer], v_tiling=LAYERS[layer]); got = {}
        for i, (k, kind) in enumerate((('BaseColor', S.SAMPLERTYPE_COLOR), ('Normal', S.SAMPLERTYPE_NORMAL), ('ORH', S.SAMPLERTYPE_MASKS))):
            got[k] = a.texture(m, k, tex[f'T_Kit_{layer}_{k}'], kind, 420 + i * 260)
            if not a.LIB.connect_material_expressions(at, '', got[k], 'UVs'): raise RuntimeError(f'{layer}: no UVs')
        feed = {'Base': (got['BaseColor'], 'RGB'), **common(m)}
        if layer == 'Stone' and not paving: feed['Up'] = a.node(m, E.MaterialExpressionVertexNormalWS, -1200, 380)
        a.out(a.custom(m, N + code, feed), P.MP_BASE_COLOR); a.out(got['Normal'], P.MP_NORMAL, 'RGB'); a.out(got['ORH'], P.MP_AMBIENT_OCCLUSION, 'R')
        if paving:
            a.out(a.custom(m,N + 'float Wet=smoothstep(.58,.81,F.Fbm(WorldPos.xy*.0084+WorldPos.z*.0017)); return clamp(Rough*.86+.13-.33*Wet,.30,.97);',
                           {'WorldPos':feed['WorldPos'],'Rough':(got['ORH'],'G')},a.FLOAT1,y=320),P.MP_ROUGHNESS)
        else:
            a.out(got['ORH'], P.MP_ROUGHNESS, 'G')
        a.finish(m, *ISM)

    m = begin('M_KitIron'); feed = common(m)
    a.out(a.custom(m, N + IRON + 'return lerp(float3(0.36, 0.35, 0.33) * Tone * 2, float3(0.13, 0.055, 0.025), Rust) * lerp(0.95, 1.05, Seed);', feed), P.MP_BASE_COLOR)
    a.out(a.custom(m, N + IRON + 'return lerp(0.5, 0.88, Rust);', {'WorldPos': feed['WorldPos']}, a.FLOAT1, y=200), P.MP_ROUGHNESS); a.out(a.custom(m, N + IRON + 'return 1 - Rust;', {'WorldPos': feed['WorldPos']}, a.FLOAT1, y=400), P.MP_METALLIC); a.finish(m, *ISM)

    for name in ('Cloth', 'Flag'):
        m = begin(f'M_Kit{name}'); feed = common(m); feed.pop('Seed'); t = a.uv(m, 0, 500)
        a.out(a.custom(m, N + CLOTH, {**feed, 'UV': t, 'Depth': a.node(m, E.MaterialExpressionPixelDepth, -1200, 620)}), P.MP_BASE_COLOR); a.out(number(m, 0.92, 300), P.MP_ROUGHNESS); a.out(number(m, 0.2, 360), P.MP_SPECULAR)
        if name == 'Flag': a.out(a.custom(m, FLAG, {'UV': t, 'WorldPos': a.node(m, E.MaterialExpressionWorldPosition, -1200, 700, world_position_shader_offset=E.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), 'Time': a.node(m, E.MaterialExpressionTime, -1200, 800)}, y=600), P.MP_WORLD_POSITION_OFFSET)
        a.finish(m, *ISM)

    m = begin('M_KitGrass', two_sided=True); a.out(a.custom(m, 'return Tone * 1.1 * lerp(0.75, 1.1, Seed);', {k: v for k, v in common(m).items() if k != 'WorldPos'}), P.MP_BASE_COLOR); a.out(number(m, 0.85, 300), P.MP_ROUGHNESS); a.finish(m, *ISM)
    from strand_field import HAZE
    m = begin('M_KitLeaf', two_sided=True, shading_model=E.MaterialShadingModel.MSM_UNLIT)
    a.out(a.custom(m, N + LEAF + HAZE, {**common(m), 'Up': a.node(m, E.MaterialExpressionVertexNormalWS, -1200, 380), 'Eye': a.node(m, E.MaterialExpressionCameraPositionWS, -1200, 500), 'Depth': a.node(m, E.MaterialExpressionPixelDepth, -1200, 620)}), P.MP_EMISSIVE_COLOR); a.finish(m, *ISM)
    m = begin('M_KitGlow'); feed = common(m); feed.pop('WorldPos'); a.out(number(m, 0.02, 200), P.MP_BASE_COLOR); a.out(a.custom(m, GLOW, {**feed, 'Time': a.node(m, E.MaterialExpressionTime, -1200, 400), 'Strength': a.node(m, E.MaterialExpressionScalarParameter, -1200, 480, parameter_name='Strength', default_value=1.6)}, y=100), P.MP_EMISSIVE_COLOR); a.finish(m, *ISM)
