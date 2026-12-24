"""Pier masonry, trailing ivy and the dust kicked up by marching companies."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import unreal as E

P = E.MaterialProperty
S = E.MaterialSamplerType
ASSETS = E.EditorAssetLibrary
ISM = E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
NAMES = ['M_FieldBridge', 'M_FieldIvy', 'M_FieldDust', 'M_FieldArch']

# The arch meshes use a four-metre tile. Preserve the mortar lines and
# replace the noisy surface between them with the same scan as the piers.
ARCH = """
float2 p = float2(G.x+.68*G.y,H);
float blotch = F.Fbm(p*.84+G*.32);
float run = F.Fbm(float2((G.x+.41*G.y)*5,H*.53) + blotch*.7);
float edge = 1-smoothstep(.09,.26,Base.g);
float wet = saturate(.48*(1-smoothstep(1.2,4.3,H+blotch)) + .36*smoothstep(.45,.8,run)+.19*edge);
float luma = dot(Rock,float3(.32,.55,.13));
float3 stone = lerp(luma*float3(.86,.9,.98),Rock,.48);
stone *= .48 + .75*blotch;
stone += Base*.23;
stone *= 1-.57*wet;
float moss = smoothstep(.66,.86,blotch*.57+wet*.43+F.Value(p*15)*.17+.12*edge);
return Shade * lerp(stone,float3(.048,.063,.022),moss) * (1-.52*edge);
"""

# ST is randomised on each ashlar. Runoff and lichen cross the courses in
# world space. Style carries wetness and the profile from joint to face.
STONE = """
float2 wall = float2(G.x + .81*G.y,H);
float2 cut = float2(G.x - .73*G.y,H);
float2 p = abs(N.x)>.45 ? cut : wall;
float cloud = F.Fbm(p*.91+G*.28);
float seams = 1-smoothstep(.55,.99,Style.y);
float run = F.Fbm(float2((G.x+G.y*.41)*7,H*.48)+cloud*.63);
float pits = saturate(1-Pack.r + length(Map.xy)*.33);
float wash = saturate(.55*Style.x + smoothstep(.52,.85,run)*.46 + .31*seams);
float moss = smoothstep(.68,.86, cloud*.76 + F.Value(ST*31)*.22 + wash*.25 + pits*.41 + .15*seams);
float stain = smoothstep(.44,.78, F.Fbm(p*3+7) + .23*pits);
float luma = dot(Rock,float3(.32,.55,.13));
float3 limestone = lerp(luma*float3(.79,.88,.99),Rock*float3(.96,1.01,1.1),.2+.62*Tint.x);
limestone *= 1.25 + .37*Tint.y + .26*cloud;
limestone *= lerp(float3(1,1,1),float3(.76,.69,.57),stain);
limestone += .028*smoothstep(.67,.78,F.Fbm(p*5)+.14*Pack.r-.16*wash);
float3 mortar = float3(.19,.17,.13)*(.54+.68*Pack.r);
float3 stone = lerp(mortar,limestone,smoothstep(.52,.75,Style.y));
stone *= 1-.53*wash;
stone = lerp(stone,float3(.054,.074,.025)*(.35+luma*4),moss);
return stone * Shade * lerp(.36,1,Pack.r);
"""

IVY = """
float2 uv = ST*2-1;
float mid = abs(uv.x);
float veins = abs(frac((uv.y-mid*.65)*3.2+.5)-.5);
float rib = max(1-smoothstep(.009,.064,mid),.48*(1-smoothstep(.01,.08,veins)));
float3 leaf = lerp(float3(.017,.042,.013),float3(.154,.188,.043),Style.x*Style.x);
leaf *= .74 + .4*F.Value(G*51+H) + .26*mid;
leaf += float3(.047,.053,.012)*rib;
return Shade * lerp(leaf,float3(.065,.038,.014),Style.y);
"""

DUST = """
float2 q = ST*2-1;
float2 coord = float2(q.x*3.6,q.y*1.27) + Data.x*37;
float wisp = F.Fbm(coord + float2(-Now*.31,Now*.12));
float roll = F.Fbm(coord*1.93 + float2(-Now*.65,Now*.22)+wisp);
float shape = dot(q,q) + .45*(.5-wisp);
float alpha = (1-smoothstep(.06,.94,shape))*smoothstep(.15,.76,.6*wisp+.4*roll);
float fade = smoothstep(0,280,Behind-Depth)*smoothstep(800,2500,Depth);
return saturate(alpha*Data.y*fade);
"""


def build(context, force=False):
    a = SimpleNamespace(**context)
    stamp = sha256(Path(__file__).read_bytes() + (a.NOISE+a.BUMP).encode()).hexdigest()
    # Create missing surfaces first, even if an older package is still
    # in use by a running game during an editor refresh.
    for name in sorted(NAMES, key=lambda n: ASSETS.does_asset_exist(a.SURFACES + '/' + n)):
        path = a.SURFACES + '/' + name
        if ASSETS.does_asset_exist(path):
            if not force and ASSETS.get_metadata_tag(E.load_asset(path), 'StrandCrossing') == stamp:
                continue
            if not ASSETS.delete_asset(path):
                raise RuntimeError('Could not refresh ' + path + '. Is a game still using it?')
        if name == 'M_FieldDust':
            m = a.material(name, two_sided=True, compute_fog_per_pixel=True,
                           blend_mode=E.BlendMode.BLEND_TRANSLUCENT,
                           shading_model=E.MaterialShadingModel.MSM_UNLIT)
        elif name == 'M_FieldIvy':
            m = a.material(name, two_sided=True, shading_model=E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        else:
            m = a.material(name, tangent_space_normal=False)
        st = a.uv(m, 0, 0)
        pos = a.node(m, E.MaterialExpressionWorldPosition, -1250, 180)
        feed = {'ST':st, 'WorldPos':pos}
        if name == 'M_FieldDust':
            feed.update(Data=a.per_instance(m, 0, 280), Now=a.node(m,E.MaterialExpressionTime,-900,420),
                        Depth=a.node(m,E.MaterialExpressionPixelDepth,-900,560),
                        Behind=a.node(m,E.MaterialExpressionSceneDepth,-900,700))
            a.out(a.custom(m, a.NOISE+DUST, feed, a.FLOAT1),P.MP_OPACITY)
            a.out(a.custom(m, 'return float3(.42,.308,.185)*(.75+.5*Data.z);',
                           {'Data':feed['Data']},y=280),P.MP_EMISSIVE_COLOR)
        elif name == 'M_FieldArch':
            def blocks(suffix, sampler, y):
                tex = E.load_asset(a.ROOT + '/Textures/T_Masonry_' + suffix)
                return a.texture(m,suffix,tex,sampler,y),'RGB'
            detail = a.custom(m,'return ST*2.04;',{'ST':st},E.CustomMaterialOutputType.CMOT_FLOAT2,x=-1350,y=660)

            def stone(suffix, sampler, y):
                key = 'Quarry_' + suffix
                tex = E.load_asset(a.FIELD_MAPS + '/T_' + key)
                t = a.texture(m,key,tex,sampler,y)
                if not a.LIB.connect_material_expressions(detail,'',t,'UVs'):
                    raise RuntimeError('Missing UVs for ' + key)
                return t,'RGB'
            feed.update(Shade=(a.node(m,E.MaterialExpressionVertexColor,-1200,450),'R'),
                        Rock=stone('BaseColor',S.SAMPLERTYPE_COLOR,720),
                        Base=blocks('BaseColor',S.SAMPLERTYPE_COLOR,300))
            a.out(a.custom(m,a.NOISE+ARCH,feed),P.MP_BASE_COLOR)
            # Restrict the strong procedural bevel to the actual joints.
            blend = a.custom(m, """
                float edge = 1-smoothstep(.09,.26,Base.g);
                return normalize(float3(N.xy*(.15+edge*.49) + Cut.xy*.85,1));
                """,{'Base':feed['Base'],'N':blocks('Normal',S.SAMPLERTYPE_NORMAL,1000),
                     'Cut':stone('Normal',S.SAMPLERTYPE_NORMAL,1270)},x=-615,y=530)
            a.out(a.custom(m,a.BUMP,{'Map':blend,'UV':st,'WorldPos':pos,
                        'Smooth':a.node(m,E.MaterialExpressionVertexNormalWS,-1250,950)},y=500),P.MP_NORMAL)
            a.out(a.custom(m,'return .38+.52*Pack.g;',{'Pack':blocks('ORM',S.SAMPLERTYPE_MASKS,1480)},
                           a.FLOAT1,y=820),P.MP_ROUGHNESS)
        else:
            feed.update(Shade=(a.node(m,E.MaterialExpressionVertexColor,-1200,450),'R'), Style=a.uv(m,4,570))
            if name == 'M_FieldIvy':
                leaf = a.custom(m,a.NOISE+IVY,feed)
                a.out(leaf,P.MP_BASE_COLOR)
                a.out(a.custom(m,'return Leaf*.57;',{'Leaf':leaf},y=260),P.MP_SUBSURFACE_COLOR)
                a.out(a.custom(m,'return .43+Style.y*.32;',{'Style':feed['Style']},a.FLOAT1,y=460),P.MP_ROUGHNESS)
            else:
                def tile(suffix, sampler, y):
                    key = 'Quarry_' + suffix
                    tex = E.load_asset(a.FIELD_MAPS + '/T_' + key)
                    if not tex:
                        raise RuntimeError('Missing stone texture ' + key)
                    return a.texture(m,key,tex,sampler,y),'RGB'
                feed.update(Rock=tile('BaseColor',S.SAMPLERTYPE_COLOR,750),
                            Map=tile('Normal',S.SAMPLERTYPE_NORMAL,970),
                            Pack=tile('ORM',S.SAMPLERTYPE_MASKS,1190),
                            N=a.node(m,E.MaterialExpressionVertexNormalWS,-1300,720), Tint=a.uv(m,5,1400))
                a.out(a.custom(m,a.NOISE+STONE,feed),P.MP_BASE_COLOR)
                a.out(a.custom(m,'return clamp(.29+.63*Pack.g-.21*Style.x,.39,.95);',
                               {'Pack':feed['Pack'],'Style':feed['Style']},a.FLOAT1,y=330),P.MP_ROUGHNESS)
                a.out(a.custom(m,a.BUMP,{'Map':feed['Map'],'Smooth':feed['N'],'UV':st,'WorldPos':pos},y=550),P.MP_NORMAL)
                a.out(a.custom(m,'return saturate(Pack.r*Style.y);',
                               {'Pack':feed['Pack'],'Style':feed['Style']},a.FLOAT1,y=790),P.MP_AMBIENT_OCCLUSION)
        ASSETS.set_metadata_tag(m,'StrandCrossing',stamp)
        a.finish(m,ISM)
