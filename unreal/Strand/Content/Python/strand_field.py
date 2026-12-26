"""Build the materials of the open country independently of the character texture import."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import unreal as E
from strand_surfaces import RELIEF

P = E.MaterialProperty
S = E.MaterialSamplerType
ISM = E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
ASSETS = E.EditorAssetLibrary
NAMES = ['M_FieldPlanGround', 'M_FieldPlanGrass', 'M_FieldGorse', 'M_FieldMarram',
         'M_FieldHighland', 'M_FieldTown', 'M_FieldRiver', 'M_FieldHeather']

# The far air over the ridges and their woods, warmer towards the sun. In: C, Depth, WorldPos, Eye. The woods in strand_town.py share it.
HAZE = """
float3 Away = normalize(WorldPos - Eye); float Sunward = pow(saturate(dot(Away, float3(.728,-.632,.267))), 5);
float Dist = Depth * .01, Mist = .74 * (1 - exp(-pow(max(0, Dist - 700) / 2500, 1.25)));
return lerp(C, lerp(float3(.158,.202,.252), float3(.36,.30,.235), Sunward * .7), Mist);"""

WIND = """
float phase = dot(Pos.xy, float2(0.0018, 0.0031)) - Now * 2.2;
float gust = sin(phase) + 0.35*sin(2.7*phase + Now*1.3);
return float3(1.6, -4.7, -0.5)*gust*Mask.y;
"""

# How dry the turf is: greener in the hollows, bleached on the rises, with long drifts along the valley.
PASTURE = """
float2 drift = float2(.006*G.x+.002*G.y,.018*G.y-.004*G.x);
float dry = .29+.35*smoothstep(5.6,16,H)+.39*(F.Value(drift+39)-.5);
"""


def maps(folder, root):
    tasks = []
    textures = {}
    # Keep the imported scans when only material code changed.
    content = Path(E.Paths.convert_relative_path_to_full(E.Paths.project_content_dir()))
    for path in sorted([*folder.glob('*.png'), *folder.glob('*.jpg')]):
        asset = content / root.removeprefix('/Game/') / (path.stem + '.uasset')
        if asset.is_file() and asset.stat().st_mtime >= path.stat().st_mtime:
            existing = E.load_asset(root + '/' + path.stem)
            if existing:
                textures[path.stem] = existing
                continue
        job = E.AssetImportTask()
        job.filename = str(path)
        job.destination_path = root
        job.automated = job.replace_existing = True
        tasks.append(job)
    if tasks:
        E.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for job in tasks:
        name = Path(job.filename).stem
        t = E.load_asset(root + '/' + name)
        if not t:
            raise RuntimeError('Could not import ' + name)
        if name.endswith('_Normal'):
            t.set_editor_property('srgb', False)
            t.set_editor_property('compression_settings', E.TextureCompressionSettings.TC_NORMALMAP)
        elif name.endswith(('_ORM', '_Alpha')):
            t.set_editor_property('srgb', False)
            t.set_editor_property('compression_settings', E.TextureCompressionSettings.TC_MASKS)
        # Runtime-built meshes have no baked streaming density. Keep the handful
        # of near-field tiles sharp even at the first camera cut.
        if name.startswith(('T_Slate_', 'T_Moss_', 'T_Trail_', 'T_Loam_', 'T_Meadow_', 'T_Quarry_')):
            t.set_editor_property('never_stream', True)
        ASSETS.save_loaded_asset(t)
        textures[name] = t
    return textures


def build(context, force=False):
    # The startup script also runs as __main__ in the editor. Avoid re-importing it.
    a = SimpleNamespace(**context)
    folder = Path(E.Paths.convert_relative_path_to_full(E.Paths.project_dir())) / 'Art/Field'
    stamp = sha256(Path(__file__).read_bytes())
    for path in sorted([*folder.glob('*.png'), *folder.glob('*.jpg')]):
        stamp.update(path.read_bytes())
    stamp.update((a.GROUND_COLOUR + a.GROUND_ROUGH + a.WET + a.BUMP + RELIEF).encode())
    paths = [a.SURFACES + '/' + n for n in NAMES]
    if not force and all(map(ASSETS.does_asset_exist, paths)):
        if ASSETS.get_metadata_tag(E.load_asset(paths[-1]), 'StrandField') == stamp.hexdigest():
            return
    tex = maps(folder, a.FIELD_MAPS)
    def field_material(name, **properties):
        # Preserve package references when updating the procedural graphs.
        path = a.SURFACES + '/' + name
        if not ASSETS.does_asset_exist(path):
            return a.material(name, **properties)
        graph = E.load_asset(path)
        a.LIB.delete_all_material_expressions(graph)
        for key, value in properties.items():
            graph.set_editor_property(key, value)
        return graph

    def sample(name, y, coords=None):
        kind = S.SAMPLERTYPE_NORMAL if name.endswith('_Normal') else S.SAMPLERTYPE_COLOR
        if name.endswith(('_ORM', '_Alpha')):
            kind = S.SAMPLERTYPE_MASKS
        t = a.texture(m, name, tex['T_' + name], kind, y)
        if coords and not a.LIB.connect_material_expressions(coords, '', t, 'UVs'):
            raise RuntimeError('Missing UV connection on ' + name)
        return t

    def output(code, feed, prop=P.MP_BASE_COLOR, y=0, kind=a.FLOAT3):
        a.out(a.custom(m, code, feed, kind, y=y), prop)

    def pos():
        return a.node(m, E.MaterialExpressionWorldPosition, -1150, 280)

    def normal():
        return a.node(m, E.MaterialExpressionVertexNormalWS, -1150, 410)

    def wind():
        output(WIND, {'Pos': pos(), 'Now': a.node(m, E.MaterialExpressionTime, -1150, 570),
                      'Mask': a.uv(m, 4, 700)}, P.MP_WORLD_POSITION_OFFSET, 760)

    def bump(name):
        return a.custom(m, a.BUMP, {'Smooth': normal(), 'WorldPos': pos(), 'UV': a.uv(m, 0, 1000),
                                    'Map': (sample(name + '_Normal', 1160), 'RGB')}, y=1150)

    def tiled(repeats, y):
        return a.node(m, E.MaterialExpressionTextureCoordinate, -1350, y,
                      u_tiling=repeats, v_tiling=repeats)

    # Distances in metres from the roads of the town plan come on UV4, baked by Land() in StrandPlan.cpp.
    # The vertex colour is 1 on untouched turf and falls to 0 where the armies have trodden it to mud.
    m = a.material(NAMES[0], tangent_space_normal=False)
    def spread(repeats, y):
        return a.custom(m, f'return WorldPos.xy*.001*{repeats};', {'WorldPos':pos()}, E.CustomMaterialOutputType.CMOT_FLOAT2, x=-1350, y=y)
    fine, broad = spread(3.1,0), spread(.26,310)
    # UV0 is the distance from the middle of the way, signed by side. It crosses
    # zero in a straight line, so ruts stay parallel however coarse the mesh.
    side = a.uv(m,0,560)
    lanes = a.uv(m,4,490)
    # UV6 holds High Street and cart-way distances, UV7 the footways and
    # signed market boundary. Keep the paving continuous across junctions.
    surface_pos = pos()
    turf = (a.node(m,E.MaterialExpressionVertexColor,-1150,-60),'R')
    depth = a.node(m,E.MaterialExpressionPixelDepth,-1150,60)
    cover = a.custom(m,a.NOISE + """
        float edge = F.Value(.45*G)-.5+.54*(F.Value(2.2*G)-.5)+.31*(F.Value(G*9)-.5);
        float stone = min(Ways.x-1.92,Walk.y+2.4);
        float paving = (1-smoothstep(-.54,.46,stone+1.18*edge))*Path.y;
        float verge = min(min(Ways.x-2.96,Walk.y),min(Ways.y-1.91,Walk.x-.87));
        float wear = 1-smoothstep(-.58,.64,verge+1.22*edge);
        float lane = lerp(1-smoothstep(2.4,4.8,Path.x+1.8*edge),wear,Path.y);
        float dist = lerp(Path.x,Ways.y,Path.y);
        float rut = (1-smoothstep(.055,.29,abs(abs(Side.x)-.86+.18*edge)))*(1-smoothstep(3.,3.6,dist));
        float churn = .48*F.Value(.58*G)+.32*F.Value(G*2.3)+.20*F.Value(G*7.7);
        float damp = smoothstep(.48,.84,churn+.13*rut)*(1-smoothstep(1.5,2.52,dist));
        damp=max(damp,.57*smoothstep(.54,.74,churn)*(1-smoothstep(.48,1.4,Walk.x))*Path.y);
        // Boots, hooves and spades: bare earth in ragged patches, with rain standing in the prints.
        float worn = saturate(1-Turf)*(1-Path.y);
        float bare = .94*smoothstep(.2,.8,worn+.55*edge);
        damp = max(damp,.8*smoothstep(.70,.80,churn)*smoothstep(.55,.9,worn));
        lane = max(lane,bare);
        return float3(lane,paving,damp*(1-paving)*lane);
        """,{'WorldPos':surface_pos,'Turf':turf,'Path':lanes,'Ways':a.uv(m,6,720),'Walk':a.uv(m,7,810),'Side':side},x=-790,y=-380)
    # The defaults switch the ranks' shadows and the dragons' off, for the walk through the town and the preview.
    def scalar(name, y, value):
        return a.node(m,E.MaterialExpressionScalarParameter,-1220,y,parameter_name=name,default_value=value)
    def vector(name, y):
        return (a.node(m,E.MaterialExpressionVectorParameter,-1220,y,parameter_name=name,default_value=E.LinearColor(0,0,1,0)),'RGBA')
    ranks = {'Ranks':a.node(m,E.MaterialExpressionTextureObjectParameter,-1220,1250,parameter_name='RankShadow',
                            texture=tex['T_Trail_ORM'],sampler_type=S.SAMPLERTYPE_MASKS),
             'Span':scalar('RankSpan',1450,.001), 'Cutoff':scalar('ShadowStart',1570,60.),
             'Middle':vector('RankMiddle',1650),      # x and z of the picture's middle, in metres
             # the sky a dragon hides from the ground below it: x, z, radius in metres, strength. Set every frame
             'Under0':vector('Under0',1850), 'Under1':vector('Under1',2050)}
    detail = a.custom(m,a.NOISE + """
        // The limestone is instanced geometry. Keep a bed of worn fine
        // gravel underneath, also visible where a course has broken away.
        float grit=F.Value(G*22.)-.5;
        float rut=(1-smoothstep(.04,.29,abs(abs(Side.x)-.87+.18*(F.Value(G*.68)-.5))))*(1-smoothstep(3.,3.6,lerp(Path.x,Ways.y,Path.y)));
        return float3(grit,F.Value(G*4.7)-.5,rut*(1-Layer.y));
        """,{'WorldPos':surface_pos,'Layer':cover,'Path':lanes,'Ways':a.uv(m,6,880),'Side':side},x=-540,y=-170)
    output(a.NOISE + """
        float2 p=G;
        float edge = F.Value(p*.79)-.5;
        // UV5 carries the actual enclosed plot and its crop. The hedge meshes
        // follow the same edges. Outside those parcels keep rolling pasture.
        float2 compass = float2(.4,.92);
        float ragged = F.Value(p*.36)-.5;
        float seed = F.Fbm(.029*p+float2(.6,0));
        float grain = Crop.y;
        float rural = smoothstep(1.,1.17,length((p-float2(-20,825))/float2(240,192.5)));
        float crop = smoothstep(.03,.83,Crop.x+ragged*.16)*smoothstep(4.3,7.,Path.x)*smoothstep(6.,8.,H);
        float3 sod = lerp(float3(.025,.050,.015),float3(.102,.123,.034),smoothstep(.31,.75,seed));
        float3 harvest=lerp(float3(.046,.105,.025),float3(.286,.185,.057),smoothstep(.1,.69,grain));
        harvest=lerp(harvest,float3(.097,.058,.027),smoothstep(.80,.94,grain));
        float across=dot(p,compass)+4*sin(.043*p.x+.012*p.y);
        float rows=cos(5.55*across)*(1-smoothstep(.12,.54,fwidth(across)));
        sod=lerp(sod, harvest*(.73+.44*seed+.15*rows+.06*sin(1.15*across)),crop);
        sod *= clamp(dot(Meadow,float3(1.7,4,1.3)),.49,1.56)*(.73+.52*F.Value(p*.13));
        float apron=(1-smoothstep(3.4,8.8,Path.x+1.3*ragged))*(1-rural);
        float moss=smoothstep(.18,.76,F.Value(.69*p)+.29*ragged+.28*(F.Value(p*5)-.5));
        sod=lerp(sod,float3(.045,.093,.014)*(.56+1.1*F.Value(p*4.3)),.59*(1-rural)*moss);
        sod=lerp(sod,Loam*.29+.018*seed,.055*(1-rural)+.19*apron*(1-moss));
        sod=lerp(sod,Loam*.46,1-smoothstep(5.28+1.1*ragged,8.3+1.6*ragged,H));
        sod *= lerp(float3(1,1,1),float3(1.22,1.0,.74),saturate(1.6*(1-Turf))*rural);      // bruised grass turns yellow before it goes
        float dry = smoothstep(.19,.79,F.Fbm(p*.23)+.2*edge);
        float3 dirt = lerp(Loam*float3(.46,.37,.31),Mud*.55+float3(.093,.058,.027),dry);
        float gravel=smoothstep(.65,.90,F.Value(24.*p)+.23*Cut.y)*(1-smoothstep(.14,.63,length(fwidth(p))*22));
        dirt *= (.76+.49*F.Value(4.7*p)+.27*edge+.36*Cut.x)*(1-.34*Cut.z);
        dirt=lerp(dirt,float3(.29,.225,.166)*(.9+Cut.y),gravel*.58);
        dirt=lerp(dirt,dirt*.29+float3(.018,.012,.007),Layer.z);
        float3 bed=lerp(dirt,dirt*.53+float3(.056,.043,.025),.66+.28*Cut.y);
        bed*=.91+.35*Cut.x+.21*Cut.y;
        float3 albedo = lerp(sod,lerp(dirt,bed,Layer.y),Layer.x);
        // One drawn picture of the ranks' shadows stands in for thousands of far shadow casters.
        float2 spot = (G-Middle.xy)/Span;
        float shade = Texture2DSampleLevel(Ranks,RanksSampler,spot+.5,0).r*smoothstep(Cutoff-8,Cutoff+6,Depth*.01);
        shade *= 1-smoothstep(.46,.499,max(abs(spot.x),abs(spot.y)));
        albedo *= 1-shade*float3(.61,.55,.44);
        float2 away0 = (G-Under0.xy)/Under0.z, away1 = (G-Under1.xy)/Under1.z;
        return albedo*(1-Under0.w*exp(-dot(away0,away0)))*(1-Under1.w*exp(-dot(away1,away1)));""",
        {'WorldPos':surface_pos,'Turf':turf,'Depth':depth,**ranks,'Path':lanes,'Crop':a.uv(m,5,630),'Layer':cover,'Cut':detail,
         'Mud':(sample('Trail_BaseColor',50,fine),'RGB'),'Loam':(sample('Loam_BaseColor',220,fine),'RGB'),
         'Meadow':(sample('Meadow_BaseColor',390,broad),'RGB')})
    output('return lerp(.91-.17*Layer.y,.115,smoothstep(.12,.91,Layer.z));',
           {'Layer':cover},P.MP_ROUGHNESS,300,a.FLOAT1)
    soil = a.custom(m,"""float3 dirt=lerp(Turf,normalize(Clay+.72*Gravel),Layer.x);
        float3 local=normalize(N+float3(dirt.xy*(.79-.32*Layer.y),0));
        return normalize(lerp(local,float3(0,0,1),smoothstep(.57,.94,Layer.z)*.95));""",
        {'N':normal(),'Layer':cover,'Clay':(sample('Trail_Normal',560,fine),'RGB'),
         'Gravel':(sample('Loam_Normal',650,fine),'RGB'),'Turf':(sample('Meadow_Normal',740,fine),'RGB')},y=510)
    relief = a.custom(m,a.NOISE+"""
        float crown=Layer.y*(.62*Cut.y+.45*Cut.x);
        float clay=-4.1*Cut.z+1.41*(F.Value(G*6.2)-.5)+.35*Cut.x;
        float sod=3.25*F.Value(3.6*G)+.94*F.Value(12*G);
        return lerp(sod,clay+crown,Layer.x)*(1-smoothstep(.65,.91,Layer.z));
        """,{'WorldPos':surface_pos,'Layer':cover,'Cut':detail},a.FLOAT1)
    output(RELIEF,{'Pos':surface_pos,'N':soil,'Height':relief},P.MP_NORMAL,580)
    a.finish(m)

    for name in NAMES[1:]:
        if name == 'M_FieldRiver':
            # Shade the moving surface with the sky and sun. Use actual submerged
            # distance for extinction, and break the foam band with the current.
            m = field_material(name, tangent_space_normal=False, two_sided=True,
                           blend_mode=E.BlendMode.BLEND_TRANSLUCENT, compute_fog_per_pixel=True,
                           translucency_pass=E.MaterialTranslucencyPass.MTP_BEFORE_DOF,      # under the cloud, not over it
                           translucency_lighting_mode=E.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
                           screen_space_reflections=True)
            water = {'WorldPos':pos(), 'Depth':a.node(m,E.MaterialExpressionPixelDepth,-950,400),
                     'Behind':a.node(m,E.MaterialExpressionSceneDepth,-950,550),
                     'Now':a.node(m,E.MaterialExpressionTime,-950,700), 'Tile':a.material_grain(m)}
            flow = a.custom(m,a.NOISE + """
                float2 p = G - float2(Now*.46,0);
                float eddy = F.Value(p*.13);
                float2 uv = (p+eddy*.57)*float2(.042,.081);
                float3 a = Texture2DSample(Tile,TileSampler,uv).rgb;
                float3 b = Texture2DSample(Tile,TileSampler,float2(uv.y,-uv.x)*2.6+Now*.023).rgb;
                float d = max(0,Behind-Depth)*.01;
                float crests = smoothstep(.48,.72,a.r*.56+b.r*.44);
                float foam = (1-smoothstep(.035,.85,d))*crests;
                float chop = (a.r-.52)*.83+(b.r-.52)*.19;
                return float3(1-exp(-d*.65),foam,chop*(1-smoothstep(3200,22500,Depth)));
                """,water,x=-610)
            output("""float3 c = lerp(float3(.084,.106,.078),float3(.008,.042,.05),Flow.x);
                return lerp(c,float3(.62,.67,.62),Flow.y);""",{'Flow':flow})
            output('return .13+.82*Flow.x+.29*Flow.y;',{'Flow':flow},P.MP_OPACITY,200,a.FLOAT1)
            output('return .105+.53*Flow.y;',{'Flow':flow},P.MP_ROUGHNESS,320,a.FLOAT1)
            a.out(a.node(m,E.MaterialExpressionConstant,-400,480,r=.255),P.MP_SPECULAR)
            h = a.custom(m,'return Flow.z*6.4;',{'Flow':flow},a.FLOAT1)
            output(RELIEF,{'Pos':water['WorldPos'],'N':normal(),'Height':h},P.MP_NORMAL,650)
            a.finish(m)
            continue
        if name == 'M_FieldTown':
            m = field_material(name, two_sided=True, tangent_space_normal=False)
            style, uv = a.uv(m,4,200),a.uv(m,0,100)
            stone,roof = tiled(.31,-200),tiled(.39,450)
            tint = {'Style':style,'WorldPos':pos(),'Local':a.uv(m,1,400),
                    'Tone':(a.node(m,E.MaterialExpressionVertexColor,-950,550),'R'),
                    'Seed':a.node(m,E.MaterialExpressionPerInstanceRandom,-950,690)}
            def masonry(channel):
                return {'Style':style, 'Rock':(sample('Ashlar_'+channel,0,stone),'RGB'),
                        'Roof':(sample('Tile_'+channel,390,roof),'RGB')}
            output(a.NOISE + """
                float3 palette[12] = {
                    float3(.245,.216,.173),float3(.42,.366,.275),float3(.057,.031,.018),
                    float3(.225,.05,.018),float3(.064,.082,.102),float3(.006,.009,.013),
                    float3(.125,.074,.032),float3(.012,.088,.024),float3(.024,.086,.111),
                    float3(.67,.487,.213),float3(.123,.045,.021),float3(.28,.238,.167)};
                int id = clamp(int(Style.x+.5),0,11);
                float3 c = palette[id];
                float stain = F.Fbm(G*.42+H*.043);
                float wash = F.Fbm(G*1.7+H*.35);
                float soot = smoothstep(-.9,3.2,Local.y+1.75*stain);
                if(id==0) c = Rock*float3(.78,.79,.8)*(.76+wash*.43);
                if(id==3 || id==4 || id==10) c *= clamp(Roof*6.8,.15,2.0)*(.62+.51*Seed);
                if(id==1 || id==11) c *= clamp(Rock*1.84+.56,.55,1.23);
                if(id==2 || id==6) c *= .51+.85*F.Value(G*19+H*1.7);
                if(id==0 || id==1 || id==11)
                    c = lerp(c*float3(.32,.49,.22),c,soot*smoothstep(.12,.43,stain+.19*wash));
                return c*Tone*(.67+.49*wash)*(.81+.29*Seed);""", {**masonry('BaseColor'),**tint})
            pick = """float id=round(Style.x);
                return id==0 ? Rock : (id==3 || id==4 || id==10) ? Roof : """
            surface = a.custom(m,pick+'float3(0,0,1);',masonry('Normal'),x=-720,y=870)
            output(a.BUMP,{'Smooth':normal(),'WorldPos':pos(),'UV':uv,'Map':surface},P.MP_NORMAL,860)
            orm = a.custom(m,pick+'float3(1,.84,0);',masonry('ORM'),x=-730,y=1280)
            output('return clamp(Values.g,.42,.96);',{'Values':orm},P.MP_ROUGHNESS,1120,a.FLOAT1)
            output('return Values.r;',{'Values':orm},P.MP_AMBIENT_OCCLUSION,1440,a.FLOAT1)
            a.finish(m, ISM)
            continue
        if name == 'M_FieldHighland':
            m = a.material(name, shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True)
            # Ridge terrain uses .003 UV units per metre. Close to the rim the meadow is the one of M_FieldPlanGround,
            # stroke for stroke, so that no seam shows where the one mesh ends and the other begins.
            ridge_uv = tiled(3.75,980)
            meadow_uv = a.custom(m,'return WorldPos.xy*.001*.26;',{'WorldPos':pos()},E.CustomMaterialOutputType.CMOT_FLOAT2,x=-1350,y=1180)
            output(a.NOISE + """
                float3 n = normalize(Smooth);
                float3 light = float3(.714,-.620,.326);
                float slope = 1-saturate(n.z);
                // Fracture lines follow the face of the hill. Avoid the
                // horizontal highlight bands from a repeating height wave.
                float heath = F.Value(G*.0052);
                float veins = F.Value(G*.017+H*float2(.002,.009)+heath);
                float scree = clamp(dot(Turf,float3(.23,.68,.09))*7.7,.32,1.73);
                float ledges = smoothstep(.083,.41,slope+.00045*H+.11*(veins-.5));
                float seed = F.Fbm(.029*G+float2(.6,0));
                float3 grass = lerp(float3(.025,.050,.015),float3(.102,.123,.034),smoothstep(.31,.75,seed))
                             * clamp(dot(Meadow,float3(1.7,4,1.3)),.49,1.56)*(.73+.52*F.Value(G*.13));
                float3 stone = lerp(float3(.052,.052,.048),float3(.12,.111,.093),
                                    .28*heath+.72*veins);
                float3 rock = lerp(grass,stone,ledges)*(.71+.29*scree);
                // Fill the gaps between the trees with a broken understory, only where BuildRanges has set a wood.
                float canopy = F.Value(G*.092+H*.052);
                float lineHeight = 179 + 89*(heath-.5) + 47*(canopy-.5);
                float woods = (1-smoothstep(lineHeight-60,lineHeight,H))*(1-ledges)
                              *smoothstep(.25,.8,(1-Open)+.5*(canopy-.5));
                float3 needle = float3(.022,.039,.017)*(.57+canopy*.95);
                rock = lerp(rock,needle,woods*.84);
                float3 facet = normalize(n+float3(Grain.xy*(.22+.24*ledges),0));
                float sun = saturate(dot(light,facet)*.79+.1);
                float3 tint = float3(.010,.012,.013) + rock*float3(.62,.66,.68)
                            + rock*sun*float3(2.04,1.68,1.34);
                float3 C = tint;""" + HAZE,
                   {'WorldPos': pos(), 'Smooth': normal(), 'Open': (a.node(m,E.MaterialExpressionVertexColor,-960,520),'R'),
                    'Meadow':(sample('Meadow_BaseColor',1220,meadow_uv),'RGB'),
                    'Turf':(sample('Meadow_BaseColor',740,ridge_uv),'RGB'),
                    'Grain':(sample('Meadow_Normal',970,ridge_uv),'RGB'),
                    'Eye': a.node(m, E.MaterialExpressionCameraPositionWS, -960, 720),
                    'Depth': a.node(m, E.MaterialExpressionPixelDepth, -960, 610)}, P.MP_EMISSIVE_COLOR)
            a.finish(m,ISM)
            continue
        bush = name in ('M_FieldGorse', 'M_FieldHeather')      # the others are grass
        m = a.material(name, two_sided=True, tangent_space_normal=False,
                       blend_mode=E.BlendMode.BLEND_MASKED if bush else E.BlendMode.BLEND_OPAQUE)
        common = {'Shade': (a.node(m, E.MaterialExpressionVertexColor, -1150, -270), 'R'),
                  'Seed': a.node(m, E.MaterialExpressionPerInstanceRandom, -1150, -120)}
        m.set_editor_property('shading_model', E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        if bush:
            m.set_editor_property('opacity_mask_clip_value', .31)
            spray = sample('Gorse', 0)
            mask = a.uv(m, 4, 520)
            output('return lerp(1.0, Alpha, Mask.x);', {'Alpha': (spray, 'A'), 'Mask': mask},
                   P.MP_OPACITY_MASK, 380, a.FLOAT1)
            color = {**common, 'Spray': (spray, 'RGB')}
            output('return Spray * Mask.x * .27;', {'Spray': (spray, 'RGB'), 'Mask': mask},
                   P.MP_SUBSURFACE_COLOR, 620)
            base = 'Spray'
            if name == 'M_FieldHeather':
                base = 'lerp(Spray*float3(.55,.57,.74),float3(.32,.063,.21),smoothstep(.31,.75,Spray.r))'
            output('return ' + base + ' * Shade * lerp(float3(.26,.43,.33), float3(.71,.83,.62), Seed);', color)
            wind()
        else:
            output('return normalize(Smooth*.48+float3(0,0,.82));',{'Smooth':normal()},P.MP_NORMAL,920)
            # Meadow geometry keeps the same root-to-tip shade and wind weights as the
            # old sward. Negative V identifies grain, ray petals and flower centres.
            growth = PASTURE
            if name == 'M_FieldPlanGrass':
                growth += "dry = .021 + .23*F.Value(.081*G) + .26*(F.Value(G*.47)-.5);"
            blades = a.custom(m,a.NOISE + growth + """
                // Moist clumps hold their colour below a sun-bleached tip.
                // Derive the patch once per metre and vary individual stands.
                float clump = F.Value(G*1.32);
                dry = saturate(dry+.52*(Seed-.5)+.67*(clump-.5));
                float3 tip = lerp(float3(.046,.129,.033),float3(.298,.23,.093),dry);
                float3 lower = lerp(float3(.012,.031,.012),float3(.058,.046,.019),dry*dry);
                float bleach = smoothstep(.59,1,Shade)*dry;
                tip = lerp(tip,float3(.37,.303,.142),bleach*.57);
                float blade = abs(UV.x*2-1);
                float3 leaf = lerp(lower,tip,Shade*Shade)*
                              (1-.22*blade+.19*saturate(1-9*blade))*(.68+.48*clump);
                if (UV.y < -.5) leaf = lerp(float3(.18,.114,.027),float3(.44,.321,.12),Shade);
                if (UV.y < -1.5) leaf = lerp(float3(.43,.354,.21),float3(.78,.75,.62),Shade);
                if (UV.y < -2.5) leaf = float3(.58,.253,.017);
                return leaf;""", {**common, 'UV': a.uv(m, 0, 100), 'WorldPos': pos()})
            a.out(blades,P.MP_BASE_COLOR)
            output('return Blade*float3(.90,.96,.66)*(.27+.55*Shade);',
                   {'Blade':blades,'Shade':common['Shade']},P.MP_SUBSURFACE_COLOR,850)
            wind()
        a.out(a.node(m,E.MaterialExpressionConstant,-400,220,r=.84),P.MP_ROUGHNESS)
        a.out(a.node(m,E.MaterialExpressionConstant,-400,310,r=.28 if bush else .14),P.MP_SPECULAR)
        if name == NAMES[-1]:
            ASSETS.set_metadata_tag(m, 'StrandField', stamp.hexdigest())
        a.finish(m, ISM)
    E.log('Gullmarch Strand: coastal materials ready.')
