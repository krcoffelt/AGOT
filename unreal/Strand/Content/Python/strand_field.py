"""Build the coastal materials independently of the character texture import."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import unreal as E
from strand_surfaces import RELIEF

P = E.MaterialProperty
S = E.MaterialSamplerType
ISM = E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
ASSETS = E.EditorAssetLibrary
NAMES = ['M_FieldSand', 'M_FieldSlate', 'M_FieldPine', 'M_FieldGorse', 'M_FieldMarram',
         'M_FieldHighland', 'M_FieldTown', 'M_FieldRiver', 'M_FieldFern', 'M_FieldBramble', 'M_FieldHeather']

# The far air over the ridges and their woods, warmer towards the sun. In: C, Depth, WorldPos, Eye. The woods in strand_town.py share it.
HAZE = """
float3 Away = normalize(WorldPos - Eye); float Sunward = pow(saturate(dot(Away, float3(.728,-.632,.267))), 5);
float Dist = Depth * .01, Mist = .74 * (1 - exp(-pow(max(0, Dist - 260) / 2100, 1.25)));
return lerp(C, lerp(float3(.158,.202,.252), float3(.36,.30,.235), Sunward * .7), Mist);"""

WIND = """
float phase = dot(Pos.xy, float2(0.0018, 0.0031)) - Now * 2.2;
float gust = sin(phase) + 0.35*sin(2.7*phase + Now*1.3);
return float3(1.6, -4.7, -0.5)*gust*Mask.y;
"""

# Ground::Pasture already displaces the surface through the folds and
# hollows. Sample that height directly, with longer drift along the valley.
PASTURE = """
float2 drift = float2(.006*G.x+.002*G.y,.018*G.y-.004*G.x);
float dry = .29+.35*smoothstep(.6,11,H)+.39*(F.Value(drift+39)-.5);
"""

# Where feet and wheels have worn the meadow away and where the river still stands.
# Word for word Trodden, Flooded and Standing in Core/StrandGround.h, which thin the
# grass and plant the reeds. Change both together.
TRODDEN = """
struct FWear
{
    float Road(float2 G)
    {
        float T = smoothstep(470,570,G.y);
        return abs(G.x-(27+9*sin(.017*G.y)+4*sin(.041*G.y))*(1-T));
    }
    float LadderWay(float2 G)
    {
        float bend = (6*sin(.023*G.y+1)+2*sin(.057*G.y))*(1-smoothstep(470,600,G.y));
        return min(abs(G.x+38+bend),abs(G.x-38+.8*bend));
    }
    float PosternWay(float2 G) { return abs(G.x-179-1.2*sin(.03*G.y)); }
    // Branch for the ram and a lateral supply track between the tent rows.
    float Lane(float2 G)
    {
        float crossRoad = abs(G.y-414-1.8*sin(.062*G.x)-.7*sin(.19*G.x))
                         + max(abs(G.x)-178,0);
        float ramRoad = abs(G.x-179-2.6*sin(.034*G.y)) + max(max(410-G.y,G.y-733),0);
        return min(min(crossRoad,ramRoad),Road(G)+max(0,G.y-620));
    }
    float Trod(float2 G)
    {
        float fray = 1.5*sin(.31*G.x+.23*G.y)+.8*sin(.83*G.y-.57*G.x);
        float road = (1-smoothstep(2.4,7.5,Road(G)+fray))*smoothstep(-16,-6,G.y)*(1-smoothstep(618,630,G.y));
        float ways = max((1-smoothstep(1.1,4.2,LadderWay(G)+.7*fray))*(1-smoothstep(626,634,G.y)),(1-smoothstep(1.8,4.6,PosternWay(G)+.7*fray))*(1-smoothstep(730,742,G.y)))*smoothstep(300,350,G.y);
        float brink = .85*(1-smoothstep(1,4.2,abs(G.y-563+2*sin(.05*G.x))+.7*fray))*(1-smoothstep(70,104,abs(G.x)));
        float cut = (1-smoothstep(6,11,abs(G.y-574)+.5*fray))*(1-smoothstep(62,70,abs(G.x)));
        float tuft = sin(.061*G.x+1.3*sin(.047*G.y))*sin(.067*G.y+1.1*sin(.053*G.x+2))+.3*sin(.19*G.x+.13*G.y);
        float gate = (1-.85*smoothstep(.02,.5,tuft))*(1-smoothstep(34,98,length(float2(G.x,(G.y-600)*.9))+9*sin(.09*G.x+.05*G.y)+5*sin(.21*G.y-.13*G.x)));
        road = max(road,(1-smoothstep(1.55,4.9,Lane(G)+fray*.48))*smoothstep(332,362,G.y));
        float worn = sin(.043*G.x+1.7*sin(.031*G.y))*sin(.05*G.y+1.3*sin(.037*G.x))+.25*sin(.29*G.x-.17*G.y)+.12*sin(.71*G.x+.63*G.y);
        float field = .6*smoothstep(.12,.62,worn)*(1-smoothstep(220,340,abs(G.x)))*smoothstep(-470,-330,G.y)*(1-smoothstep(560,600,G.y));
        return max(max(max(road,gate),field),max(ways,max(brink,cut)));
    }
    float Flood(float2 G)
    {
        float off = abs(G.x+10*sin(.019*G.y))+12*sin(.047*G.y+.6)*sin(.039*G.x)+5*sin(.13*G.x+.1*G.y);
        return (1-smoothstep(18,64,off))*smoothstep(-330,-140,G.y)*(1-smoothstep(560,590,G.y));
    }
    // wheel ruts, wandering a little, on the road to the gate and the ways to the wall
    float Ruts(float2 G, float Wander)
    {
        float road = (1-smoothstep(.07,.3,abs(Road(G)+Wander-.86)))*smoothstep(-14,-4,G.y)*(1-smoothstep(600,622,G.y));
        float ways = max((1-smoothstep(.07,.28,abs(LadderWay(G)+Wander-.8)))*(1-smoothstep(560,572,G.y)),(1-smoothstep(.07,.32,abs(PosternWay(G)+Wander-1.5)))*(1-smoothstep(726,740,G.y)))*smoothstep(330,370,G.y);
        return max(road,ways);
    }
    float Pool(float2 G) { return Flood(G)*sin(.11*G.x+1.2*sin(.07*G.y))*sin(.083*G.y+1.1*sin(.09*G.x)); }
    // the mud of the town: the market square, the streets and the way up to the castle
    float Street(float2 G)
    {
        float near = min(min(abs(G.y-657),abs(G.x)-19),min(min(abs(G.y-688),abs(G.y-720)),min(abs(G.y-752),abs(abs(G.x)-77))));
        float2 a = G-float2(16,704), b = float2(74,24);
        near = min(near,length(a-b*saturate(dot(a,b)/dot(b,b)))-3);
        return near;
    }
};
FWear Wear;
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
    paths = [a.SURFACES + '/' + n for n in ['M_FieldPlanGround', 'M_FieldPlanGrass', *NAMES]]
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

    # A narrow footpath through the mound and a wider worn apron at the gate.
    # The same mask drives all three surface responses.
    m = field_material(NAMES[0], tangent_space_normal=False)
    wet = {'WorldPos': pos(), 'Tide': a.node(m, E.MaterialExpressionScalarParameter, -900, 750,
                                           parameter_name='Tide', default_value=-1.5)}
    feed = {**wet, 'Depth': a.node(m, E.MaterialExpressionPixelDepth, -950, 620)}
    # Same centre line as Ground::CartTrack, with two narrow wet wheel ruts.
    cart = """
        float dist = abs(G.y+12-.104*G.x-13*sin(G.x*.020)-2.6*sin(G.x*.049));
        float span = 1-smoothstep(380,430,abs(G.x));
        float wear = dist + (F.Value(G*.78)-.5)*.14;
        float rut = (1-smoothstep(.055,.232,abs(wear-.84)))*span;
    """
    # R is straw versus pasture, G is deposited silt, B traces wet hollows.
    # Mirror the four creek centres in StrandSim::RawHeight. Their courses
    # persist as alluvial ribbons when the water falls below the bed.
    habitat = a.custom(m, a.NOISE + TRODDEN + PASTURE + """
        float4 delta = abs(G.x - float4(-175,190,-560,610) - 9*sin(G.y*.031)
                          -float4(38,46,60,52)*sin(.011*G.y+float4(.4,2.1,1.2,3.3)));
        float channel = min(min(delta.x,delta.y),min(delta.z,delta.w));
        float grit = F.Value(G*float2(.21,.094));
        float floodplain = smoothstep(-205,65,G.y)*(1-smoothstep(420,578,G.y));
        float bank = channel + 7*(grit-.5);
        float runnel = (1-smoothstep(2,12,bank))*floodplain;
        float sedge = (1-smoothstep(7,49,bank))*floodplain;
        float margin = H-Tide + .72*(grit-.5);
        float silt = 1-smoothstep(.25,1.73,margin);
        float pool = (1-smoothstep(.04,.81,margin))*smoothstep(.31,.53,grit);
        float seep = runnel*(1-smoothstep(1.5,4.6,margin)) * smoothstep(.38,.57,grit);
        // Under the bridge the river comes and goes: drying silt between sheets of standing water.
        // In the siege the town side of it is a dry terrace (Town::Shape), and nothing stands there.
        float land = 1-Siege*smoothstep(236,268,G.y);
        float wetland = Wear.Flood(G)*land, sheet = Wear.Pool(G)*land+.14*(grit-.5);
        silt = max(silt,wetland*smoothstep(-.12,.2,sheet)*.93);
        pool = max(pool,smoothstep(.27,.36,sheet));
        // Hoofprints and ruts hold rain where the ground is trampled bare.
        float print = smoothstep(.70,.80,F.Value(G*1.15)*.7+F.Value(G*3.3)*.3)*smoothstep(.55,.9,Wear.Trod(G));
        // Water gathers in the deeper wheel grooves and broken puddles beside them.
        float lane = Wear.Lane(G);
        float lateral = lane + .16*(F.Value(G*1.23)-.5);
        float groove = 1-smoothstep(.06,.29,abs(lateral-.86));
        float churn = .7*F.Value(G*.57)+.3*F.Value(G*2.63);
        float rain = max(groove*smoothstep(.26,.56,churn),smoothstep(.54,.69,churn));
        rain *= (1-smoothstep(1.7,3.4,lane))*smoothstep(305,360,G.y);
        pool = max(pool,rain);
        return float3(dry*(1-.57*max(sedge,wetland)),max(silt,runnel*.79),max(max(pool,seep),.8*print));
        """,{**wet,'Siege':a.node(m,E.MaterialExpressionScalarParameter,-1320,-400,parameter_name='Siege',default_value=0.)},x=-1120,y=-540)
    gravel = a.custom(m, a.NOISE + """
        float margin = H-Tide+1.1*(F.Value(G*float2(.09,.05))-.5);
        return float3((1-smoothstep(.5,1.9,margin))*smoothstep(.34,.6,F.Value(G*float2(.035,.075)+11)+.2*(F.Value(G*.9)-.5)),0,0);""",wet,x=-1120,y=-700)
    masks = a.custom(m, a.NOISE + TRODDEN + cart + """
        float verge = F.Value(G*.53);
        float bend = G.y+242-(G.x+57)*.58-1.08*sin((G.x+57)*.36)+3.7*exp(-pow(abs((G.x+74)*.19),2));
        float track = (1-smoothstep(.56,1.86,abs(bend)+verge-.5))*
                       (1-smoothstep(26,58,length(G-float2(-63,-247))));
        float within = smoothstep(634,646,G.y)*(1-smoothstep(156,167,abs(G.x)))*(1-smoothstep(772,792,G.y));
        float road = (1-smoothstep(2.6,8,Wear.Street(G)+verge*3.4))*within;
        float bare = smoothstep(.2,.8,Wear.Trod(G)+.55*(verge-.5));
        road = max(road,.94*bare);
        float path = (1-smoothstep(1.2,3.6,dist+verge*1.4-.7))*span;
        float h = H+(verge-.5)*.57;
        // Broken clods of exposed earth among the roots. Keep the field
        // legible when the viewport footprint is wider than a clump.
        float closeup = 1-smoothstep(1800,8500,Depth);
        float clods = smoothstep(.09,.46,verge+.09*smoothstep(1.,4.,h));
        float cover = lerp(.93,.22+.78*clods,closeup);
        float forest = cover*(1-Habitat.y)*(1-max(max(road,track),path));
        float moisture = max(Habitat.z,1-smoothstep(.12,2.76,h-Tide));
        return float3(forest,closeup,1-moisture);""",
        {**feed,'Habitat':habitat},x=-710,y=-560)
    # Keep stones visible at the edge of the path and break up straight UV repeats.
    micro = a.custom(m, """
        float2 p = WorldPos.xy*.013;
        float3 grit = Texture2DSample(Tile,TileSampler,p).rgb;
        float3 patch = Texture2DSample(Tile,TileSampler,float2(p.x-p.y,p.y+p.x)*.076).rgb;
        return float3(grit.r-.52,patch.r-.52,patch.b-.5)*Layer.y;
        """, {'Tile':a.material_grain(m),'WorldPos':wet['WorldPos'],'Layer':masks},x=-650,y=170)
    output('return lerp(.41,.24,Layer.z);',{'Layer':masks},P.MP_SPECULAR,165,a.FLOAT1)
    dirt, litter, hill = tiled(5.7,0), tiled(4.25,330), tiled(.52,680)
    # Rotate and warp the larger 95 m meadow tile so its rocks do not
    # line up across the valley.
    swath = a.custom(m, """
        float2 p = ST + float2(.72*sin(.36*ST.y+.11*ST.x),.64*sin(.29*ST.x-.16*ST.y));
        return float3(dot(p,float2(.083,.061)),dot(p,float2(-.061,.083)),0);
        """,{'ST':a.uv(m,0,-270)},x=-1210,y=-170)
    sweep = a.node(m,E.MaterialExpressionComponentMask,-1020,-170,r=True,g=True,b=False,a=False)
    a.LIB.connect_material_expressions(swath,'',sweep,'')
    # One linear ground projection replaces thousands of distant dynamic
    # casters. The scalar defaults disable it in the material preview.
    ranks = a.node(m,E.MaterialExpressionTextureObjectParameter,-1220,1250,
                   parameter_name='RankShadow', texture=tex['T_Trail_ORM'], sampler_type=S.SAMPLERTYPE_MASKS)
    span = a.node(m,E.MaterialExpressionScalarParameter,-1220,1450,parameter_name='RankSpan',default_value=1.)
    cutoff = a.node(m,E.MaterialExpressionScalarParameter,-1220,1570,parameter_name='ShadowStart',default_value=60.)
    # The sky a dragon hides from the ground below it: x, y, radius in metres, strength. Set every frame.
    under = [a.node(m,E.MaterialExpressionVectorParameter,-1220,1690+200*i,parameter_name=f'Under{i}',
                    default_value=E.LinearColor(0,0,1,0)) for i in (0,1)]
    layers = {'Under0':(under[0],'RGBA'), 'Under1':(under[1],'RGBA'), 'Ranks':ranks, 'Span':span, 'Cutoff':cutoff, 'Depth':feed['Depth'],
              'Layer': masks, 'Mud': (sample('Trail_BaseColor',0,dirt),'RGB'),
              'Swath': (sample('Meadow_BaseColor',-190,sweep),'RGB'),
              'Leaves': (sample('Loam_BaseColor',210,litter),'RGB'),
              'Pasture': (sample('Meadow_BaseColor',430,hill),'RGB'),
              'Earth': (sample('Trail_ORM',650,dirt),'RGB'),
              'Cover': (sample('Loam_ORM',870,litter),'RGB')}
    output(a.NOISE + TRODDEN + cart + """
        // Luminance is centred on the mean linear reflectance of the scan.
        // Keep the golden pigment in the straw, away from the green shoots.
        float3 luma = float3(.23,.68,.09);
        float broad = clamp(dot(Swath,luma)*7.7,.39,1.91);
        float patch = clamp(dot(Pasture,luma)*7.7,.32,2.);
        float field = F.Value(G*float2(.05,.12)+float2(.018,-.031)*G.yx);
        // Remnants of ploughed strips curve round the drier shoulders.
        // Dampen the furrows before their spacing falls below a few pixels.
        float along = .92*G.x+.38*G.y;
        float crossway = .92*G.y-.38*G.x + 11*sin(along*.013) + 2.7*field;
        float strips = F.Value(float2(along*.008,crossway*.074));
        float rows = 1.58*crossway;
        float plough = cos(rows)*(1-smoothstep(.7,2.4,fwidth(rows)));
        float plots = smoothstep(22,105,abs(G.x))*(1-smoothstep(138,256,G.y))
                    * smoothstep(.23,.69,strips+.21*(broad-1));
        float dry = saturate(Habitat.x+.22*(field-.5)+plots*(.09+.038*plough));
        float3 grass = lerp(float3(.043,.087,.039),float3(.179,.144,.065),dry);
        // Harvest plots separated by narrow green verges beyond both siege flanks.
        float2 parcel = float2((G.x+.17*G.y+3*sin(.039*G.y))/78,(G.y-.08*G.x+2*sin(.052*G.x))/55);
        float2 margin = abs(frac(parcel)-.5);
        float cultivated = smoothstep(102,248,abs(G.x))*smoothstep(270,412,G.y)
                         *(1-smoothstep(.43,.496,max(margin.x,margin.y)))*(1-Habitat.y);
        float crop = smoothstep(.26,.74,F.Value(floor(parcel)*5.4));
        float drills = cos(5.2*(G.x+.17*G.y))*(1-smoothstep(.22,.65,fwidth(G.x)+fwidth(G.y)));
        grass = lerp(grass,lerp(float3(.057,.134,.029),float3(.372,.237,.066),crop)*(1+.115*drills),cultivated);
        float3 soil = lerp(float3(.124,.089,.056),float3(.079,.066,.054),Habitat.y);
        float3 base = lerp(soil,grass,Layer.x);
        base *= lerp(1.,broad,.42)*lerp(1.,patch,.53)*(.92+.16*field);
        base *= 1+plots*(.048*plough-.025);
        float3 damp = lerp(Mud*float3(.84,.91,.98),Mud*float3(.65,.77,.94),Habitat.y);
        // Preserve the local hue of the loam scan. Its blue channel is
        // weaker, so balance all three around their measured linear means.
        float3 stems = clamp(Leaves*float3(3.32,3.92,8.17),.12,2.62);
        float straw = saturate(.13+dry*.37+1.5*(Leaves.r-Leaves.g)+.61*Detail.y);
        float3 roots = lerp(grass*float3(.57,.87,.72),float3(.171,.132,.069),straw);
        float3 turf = lerp(damp,roots*stems,Layer.x);
        float ao = lerp(Earth.r,Cover.r,Layer.x);
        turf *= (.42+.64*ao)*(.90+.20*field)*(.67+.33*patch);
        float3 albedo = lerp(base,turf,.94*Layer.y);
        albedo *= 1+.69*Detail.x+.35*Detail.y+.41*Detail.z;
        // Tussocks: past the reach of the real tufts, their light and shade go on in the paint.
        float reach = Depth*.01, coarse = fwidth(G.x)+fwidth(G.y);
        float tuft = F.Fbm(G*float2(.62,.51));
        float mid = smoothstep(28,85,reach)*(1-smoothstep(.5,2.6,coarse))*Layer.x;
        albedo *= lerp(1,.38+1.24*tuft,.8*mid);
        albedo = lerp(albedo,albedo*float3(1.16,1.05,.8),mid*smoothstep(.55,.75,tuft)*.7);
        // the baggage road to the ford
        rut = max(rut,.9*Wear.Ruts(G,(F.Value(G*.78)-.5)*.2));
        // The river's edge: wet gravel in bars, each stone with its own shade.
        float gravel = Gravel.x*(1-smoothstep(2500,9000,Depth)*.75);
        float stone = F.Value(G*7.3), chips = F.Value(G*19+3);
        albedo = lerp(albedo,lerp(float3(.052,.05,.045),float3(.19,.178,.15),smoothstep(.2,.85,stone*.68+chips*.32))*(.62+.76*Earth.r),gravel);
        albedo *= 1-.2*smoothstep(.4,.9,Wear.Trod(G))*F.Value(G*.37);
        float lane = Wear.Lane(G);
        float scar = 1-smoothstep(.09,.32,abs(lane-.86+.21*(F.Value(G*1.5)-.5)));
        float approach = smoothstep(315,365,G.y);
        rut = max(rut,scar*approach);
        float churn = approach*(1-smoothstep(1.8,3.5,lane+.9*(field-.5)));
        albedo = lerp(albedo,lerp(float3(.118,.069,.033),Mud*float3(.88,.68,.50),.7*Layer.y)
                *(.72+.56*field+.23*Detail.x),.89*churn);
        // Sun-bleached limestone in the market square with irregular mortar seams.
        float square = smoothstep(631,642,G.y)*(1-smoothstep(755,769,G.y))
                       *(1-smoothstep(1.9,5.1,Wear.Street(G)+field));
        float2 cobble = G*float2(1.7,2.85)+.085*(F.Value(G*3.2)-.5);
        cobble.x += .5*fmod(floor(cobble.y),2);
        float2 edge = abs(frac(cobble)-.5);
        float joint = smoothstep(.423,.496,max(edge.x,edge.y))*(1-smoothstep(.08,.36,fwidth(cobble.y)));
        float block = F.Value(floor(cobble)*3.72);
        albedo = lerp(albedo,float3(.246,.188,.124)*(.62+.47*block+.31*field-.29*joint+.34*Detail.x),square);
        float2 projection = G/Span;
        float shade = Texture2DSampleLevel(Ranks,RanksSampler,projection+.5,0).r;
        float blend = smoothstep(Cutoff-8,Cutoff+6,Depth*.01);
        blend *= 1-smoothstep(.46,.499,max(abs(projection.x),abs(projection.y)));
        albedo *= 1-shade*blend*float3(.61,.55,.44);
        float2 away0 = (G-Under0.xy)/Under0.z, away1 = (G-Under1.xy)/Under1.z;
        albedo *= (1-Under0.w*exp(-dot(away0,away0)))*(1-Under1.w*exp(-dot(away1,away1)));
        return albedo*(1-.42*rut)*lerp(.42,1.,Layer.z);""",
        {**layers,'Detail':micro,'WorldPos':wet['WorldPos'],'Habitat':habitat,'Gravel':gravel})
    output(a.NOISE + TRODDEN + cart + """rut = max(rut,.9*Wear.Ruts(G,(F.Value(G*.78)-.5)*.2));
        float grain = lerp(Earth.g,Cover.g,Layer.x);
        float rough = lerp(lerp(.71,.88,Layer.x),clamp(grain,.43,.96),Layer.y);
        rough = lerp(.41,rough,Layer.z);
        rough = lerp(rough,.105,Habitat.z);
        return lerp(rough,.23,rut*.84);""",
        {k:layers[k] for k in ('Layer','Earth','Cover')} | {'WorldPos':wet['WorldPos'],'Habitat':habitat},
        P.MP_ROUGHNESS,220,a.FLOAT1)
    soil = a.custom(m,a.NOISE + TRODDEN + cart + """float3 grain = lerp(MudN,LeafN,Layer.x);
        float2 n = grain.xy*Layer.y*1.13 + HillN.xy*(.28+.25*Layer.x);
        n.y -= sign(G.y+12-.104*G.x-13*sin(G.x*.020)-2.6*sin(G.x*.049))*rut*(wear-.84)*3*Layer.y;
        float offset = Wear.Lane(G)-.86 + .08*(F.Value(G*1.4)-.5);
        float2 gradient = float2(Wear.Lane(G+float2(.04,0)),Wear.Lane(G+float2(0,.04)))-Wear.Lane(G);
        n -= gradient*offset*64*(1-smoothstep(.13,.38,abs(offset)))*Layer.y*smoothstep(316,360,G.y);
        float3 bed = normalize(Smooth + float3(n*(.22+.78*Layer.z),0));
        return normalize(lerp(bed,float3(0,0,1),Habitat.z*.92));""",
        {'Smooth':normal(), 'Layer':masks,'WorldPos':wet['WorldPos'],'MudN':(sample('Trail_Normal',1080,dirt),'RGB'),
         'LeafN':(sample('Loam_Normal',1290,litter),'RGB'),'Habitat':habitat,
         'HillN':(sample('Meadow_Normal',1500,hill),'RGB')},y=510)
    # Low sun needs the tussocks to stand up as well, until they shrink to a few pixels.
    height = a.custom(m, a.NOISE + """float coarse = fwidth(G.x)+fwidth(G.y);
        float mid = smoothstep(28,85,Depth*.01)*(1-smoothstep(.35,1.7,coarse))*Layer.x;
        return Detail.x*.16*Layer.z + .42*mid*F.Fbm(G*float2(.62,.51));""",
        {'Detail':micro,'Layer':masks,'WorldPos':wet['WorldPos'],'Depth':feed['Depth']},a.FLOAT1)
    output(RELIEF,{'Pos':wet['WorldPos'],'N':soil,'Height':height},P.MP_NORMAL,600)
    output('return lerp(1,lerp(Earth.r,Cover.r,Layer.x),Layer.y);',
           {k:layers[k] for k in ('Layer','Earth','Cover')},P.MP_AMBIENT_OCCLUSION,720,a.FLOAT1)
    a.finish(m)

    # The layout survey supplies distances in metres from real mapped roads on UV4.
    # It shares the scanned surfaces, without projecting the siege's old road mask.
    m = field_material('M_FieldPlanGround', tangent_space_normal=False)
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
        // Signed wheel offset is in U. V is foot traffic sampled from the
        // same encampment footprints as the tents, wagons and fire rings.
        float boot=smoothstep(.17,.80,Side.y+.51*edge)*smoothstep(.0,.24,Side.y);
        lane=max(lane,boot);
        float pools=smoothstep(.50,.76,churn+.18*rut+.10*edge);
        damp=max(damp,pools*max(boot*.93,rut));
        return float3(lane,paving,damp*(1-paving)*lane);
        """,{'WorldPos':surface_pos,'Path':lanes,'Ways':a.uv(m,6,720),'Walk':a.uv(m,7,810),'Side':side},x=-790,y=-380)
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
        float rural = smoothstep(1.,1.17,length(p/float2(240,192.5)));
        float crop = smoothstep(.03,.83,Crop.x+ragged*.16)*smoothstep(4.3,7.,Path.x)*smoothstep(1.,3.,H);
        float3 sod = lerp(float3(.031,.068,.014),float3(.115,.158,.039),smoothstep(.31,.75,seed));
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
        sod=lerp(sod,Loam*.46,1-smoothstep(.28,3.3,H));
        float dry = smoothstep(.19,.79,F.Fbm(p*.23)+.2*edge);
        float3 dirt = lerp(Loam*float3(.46,.37,.31),Mud*.55+float3(.093,.058,.027),dry);
        float gravel=smoothstep(.65,.90,F.Value(24.*p)+.23*Cut.y)*(1-smoothstep(.14,.63,length(fwidth(p))*22));
        dirt *= (.76+.49*F.Value(4.7*p)+.27*edge+.36*Cut.x)*(1-.34*Cut.z);
        dirt=lerp(dirt,float3(.29,.225,.166)*(.9+Cut.y),gravel*.58);
        dirt=lerp(dirt,dirt*.29+float3(.018,.012,.007),Layer.z);
        float3 bed=lerp(dirt,dirt*.53+float3(.056,.043,.025),.66+.28*Cut.y);
        bed*=.91+.35*Cut.x+.21*Cut.y;
        return lerp(sod,lerp(dirt,bed,Layer.y),Layer.x);""",
        {'WorldPos':surface_pos,'Path':lanes,'Crop':a.uv(m,5,630),'Layer':cover,'Cut':detail,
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

    for name in ['M_FieldPlanGrass', *NAMES[1:]]:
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
        if name in ('M_FieldFern','M_FieldBramble'):
            label = name[7:]
            m = field_material(name,two_sided=True,tangent_space_normal=False,
                           shading_model=E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
                           blend_mode=E.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.37)
            output('return Mask;',{'Mask':(sample(label+'_Alpha',250),'R')},P.MP_OPACITY_MASK,260,a.FLOAT1)
            leaf = {'Leaf':(sample(label+'_BaseColor',0),'RGB'),
                    'Shade':(a.node(m,E.MaterialExpressionVertexColor,-1080,170),'R'),
                    'Tint':a.node(m,E.MaterialExpressionPerInstanceRandom,-1120,260)}
            output('return Leaf*Shade*lerp(float3(.51,.68,.56),float3(1.04,.96,.66),Tint);',leaf)
            output('return Leaf*.32;',{'Leaf':leaf['Leaf']},P.MP_SUBSURFACE_COLOR,380)
            a.out(bump(label),P.MP_NORMAL)
            a.out(a.node(m,E.MaterialExpressionConstant,-480,520,r=.64),P.MP_ROUGHNESS)
            wind()
            a.finish(m,ISM)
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
            m = field_material(name, shading_model=E.MaterialShadingModel.MSM_UNLIT, two_sided=True)
            # Ridge terrain uses .003 UV units per metre.
            ridge_uv = tiled(3.75,980)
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
                float3 grass = lerp(float3(.026,.053,.03),float3(.087,.092,.054),heath);
                float3 stone = lerp(float3(.046,.054,.063),float3(.12,.111,.097),
                                    .28*heath+.72*veins);
                float3 rock = lerp(grass,stone,ledges)*(.71+.29*scree);
                // Fill gaps between ridge tree instances with a broken understory.
                float canopy = F.Value(G*.092+H*.052);
                float lineHeight = 179 + 89*(heath-.5) + 47*(canopy-.5);
                float woods = (1-smoothstep(lineHeight-112,lineHeight,H))*(1-ledges)
                              *smoothstep(.09,.61,heath+.39*(canopy-.5));
                float3 needle = float3(.018,.041,.026)*(.57+canopy*.95);
                rock = lerp(rock,needle,woods*.84);
                float3 facet = normalize(n+float3(Grain.xy*(.22+.24*ledges),0));
                float sun = saturate(dot(light,facet)*.79+.1);
                float3 tint = float3(.007,.014,.021) + rock*float3(.57,.69,.82)
                            + rock*sun*float3(2.04,1.68,1.34);
                // Sunlit field strips continue beyond the playable terrace.
                float2 plot = float2(G.x+.19*G.y,G.y-.06*G.x)/float2(97,68);
                float crop = F.Value(floor(plot)*3.7);
                float seam = smoothstep(.432,.495,max(abs(frac(plot.x)-.5),abs(frac(plot.y)-.5)));
                float patch = (1-seam)*smoothstep(780,965,G.y)*(1-smoothstep(48,116,H))*(1-ledges);
                tint = lerp(tint,lerp(float3(.055,.116,.031),float3(.256,.173,.056),crop)
                              *(.58+.36*scree)*(.56+sun),.7*patch);
                float3 C = tint;""" + HAZE,
                   {'WorldPos': pos(), 'Smooth': normal(),
                    'Turf':(sample('Meadow_BaseColor',740,ridge_uv),'RGB'),
                    'Grain':(sample('Meadow_Normal',970,ridge_uv),'RGB'),
                    'Eye': a.node(m, E.MaterialExpressionCameraPositionWS, -960, 720),
                    'Depth': a.node(m, E.MaterialExpressionPixelDepth, -960, 610)}, P.MP_EMISSIVE_COLOR)
            a.finish(m,ISM)
            continue
        tree, bush, grass = name == NAMES[2], name in (NAMES[3], 'M_FieldHeather'), name in (NAMES[4], 'M_FieldPlanGrass')
        masked = tree or bush
        m = field_material(name, two_sided=masked or grass, tangent_space_normal=False,
                       blend_mode=E.BlendMode.BLEND_MASKED if masked else E.BlendMode.BLEND_OPAQUE)
        common = {'Shade': (a.node(m, E.MaterialExpressionVertexColor, -1150, -270), 'R'),
                  'Seed': a.node(m, E.MaterialExpressionPerInstanceRandom, -1150, -120)}
        if tree or bush:
            m.set_editor_property('shading_model', E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            m.set_editor_property('opacity_mask_clip_value', .31)
            spray = sample('Pine' if tree else 'Gorse', 0)
            mask = a.uv(m, 4, 520)
            output('return lerp(1.0, Alpha, Mask.x);', {'Alpha': (spray, 'A'), 'Mask': mask},
                   P.MP_OPACITY_MASK, 380, a.FLOAT1)
            color = {**common, 'Spray': (spray, 'RGB')}
            output('return Spray * Mask.x * .27;', {'Spray': (spray, 'RGB'), 'Mask': mask},
                   P.MP_SUBSURFACE_COLOR, 620)
            if tree:
                color.update(Mask=mask, Bark=(sample('Rind_BaseColor', -530), 'RGB'))
                output('return normalize(lerp(Bark, Smooth, Mask.x));',
                       {'Bark': bump('Rind'), 'Smooth': normal(), 'Mask': mask}, P.MP_NORMAL, 1000)
            base = 'lerp(Bark, Spray, Mask.x)' if tree else 'Spray'
            if name == 'M_FieldHeather':
                base = 'lerp(Spray*float3(.55,.57,.74),float3(.32,.063,.21),smoothstep(.31,.75,Spray.r))'
            output('return ' + base + ' * Shade * lerp(float3(.26,.43,.33), float3(.71,.83,.62), Seed);', color)
            wind()
        elif grass:
            m.set_editor_property('shading_model', E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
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
        else:
            scan = a.uv(m,4,350)
            # Moss scans use their own UVs. Project a second, fine layer of
            # chipped slate across block faces, independent of the first layer.
            grain = a.custom(m,"""
                float2 q = ST*3.4;
                float3 grit = Texture2DSample(Tile,TileSampler,q).rgb;
                float2 p = float2(Pos.x+Pos.y,Pos.z)*.0024;
                float3 drip = Texture2DSample(Tile,TileSampler,p*float2(.57,.19)).rgb;
                return float3(grit.r-.52,drip.r-.52,drip.b-.5);
                """,{'ST':a.uv(m,0,550),'Pos':pos(),'Tile':a.material_grain(m)},x=-760,y=660)
            rock = a.custom(m,'return normalize(lerp(FarN,NearN,Scan.x));',
                            {'FarN':bump('Slate'),'NearN':bump('Moss'),'Scan':scan},y=1000)
            height = a.custom(m,'return .16*Grain.x;',{'Grain':grain},a.FLOAT1)
            output(RELIEF,{'Pos':pos(),'N':rock,'Height':height},P.MP_NORMAL,1130)
            output("""
                float3 c = lerp(Rock*float3(.71,.83,1.03),Moss,Scan.x);
                float stain = smoothstep(.01,.37,Grain.y+.46*Grain.z);
                c *= lerp(float3(1,1,1),float3(.58,.66,.53),stain);
                return c*Shade*lerp(.52,.93,Seed)*(1+.92*Grain.x+.44*Grain.y);""",
                   {**common,'Rock':(sample('Slate_BaseColor',0),'RGB'),'Grain':grain,
                    'Moss':(sample('Moss_BaseColor',250),'RGB'),'Scan':scan})
            output('return clamp(.79+.34*Grain.x-.22*Grain.y-.17*Scan.x,.41,.95);',
                   {'Grain':grain,'Scan':scan},P.MP_ROUGHNESS,220,a.FLOAT1)
            output('return saturate(.62+.45*Shade+.39*Grain.x);',
                   {'Grain':grain,'Shade':common['Shade']},P.MP_AMBIENT_OCCLUSION,420,a.FLOAT1)
        if tree or bush or grass:
            a.out(a.node(m,E.MaterialExpressionConstant,-400,220,r=.84),P.MP_ROUGHNESS)
        a.out(a.node(m,E.MaterialExpressionConstant,-400,310,r=.14 if tree or grass else .28),P.MP_SPECULAR)
        if name == NAMES[-1]:
            ASSETS.set_metadata_tag(m, 'StrandField', stamp.hexdigest())
        a.finish(m, ISM)
    E.log('Gullmarch Strand: coastal materials ready.')
