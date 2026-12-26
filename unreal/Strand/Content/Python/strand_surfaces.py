"""Near-field shading for the battle. Distances in world space are centimetres."""

# Project in the undeformed model's metre coordinates. The same scale works for
# the long spear, narrow helmet UVs and broad shield without stretching scores.
GRAIN = """
float3 p = float3(A, B.x)*2.35 + frac(float3(29.1, 7.9, 47.3)*Extra.y);
float3 w = abs(float3(B.y,C));
w *= w; w *= w;
w /= max(1.e-5, w.x+w.y+w.z);
float3 g = Texture2DSample(Grain,GrainSampler,p.zy).rgb*w.x
         + Texture2DSample(Grain,GrainSampler,p.xz).rgb*w.y
         + Texture2DSample(Grain,GrainSampler,p.xy).rgb*w.z;
// A slower, independent pass puts broad tarnish and hand wear beneath the cuts.
// The packed texture's means are .513, .104, .497, so low mips stay neutral.
float3 broad = Texture2DSample(Grain,GrainSampler,float2(p.x+.49*p.z,p.y-.62*p.z)*.192).rgb;
float3 micro = g-float3(.513,.104,.497);
micro.y = max(0,micro.y);
micro.x += (broad.r-.513)*.64;
micro.z += (broad.b-.497)*.42;
return micro*(1-smoothstep(240,870,Depth));
"""

# Derive slopes after deformation to keep relief attached even across mirrored
# UV islands. Limit the perturbation at silhouettes and degenerate triangles.
RELIEF = """
float3 px = ddx(Pos), py = ddy(Pos);
float3 tx = cross(py,N), ty = cross(N,px);
float det = dot(px,tx);
float3 slope = (tx*ddx(Height)+ty*ddy(Height))*sign(det)/max(abs(det),1.e-6);
return normalize(N - slope*rsqrt(1+dot(slope,slope)*5));
"""

# Shield axes match close_weapons.shield. Both armies use the same forearm.
# Compute metres in the plane of the shield, irrespective of its current pose
# or the UV offsets of the repaired planks in soldier_detail.board_sets.
SHIELD = """
float3 rest = float3(A,B.x);
float2 plank = float2((dot(rest,float3(.35362,-.55187,.09409))+.40329)*(.74/.49),
                     -(dot(rest,float3(.10256,-.16006,-1.32426))+.12399)*(.74/.99));
float bossDistance = length(plank);
float2 plane = plank*float2(1,1.09);
float band = 7.4*plane.x+1.56*plane.y+G.x*.12;
float streak = sin(6.2831853*band+.75*sin(14*plane.y));
float abrasion = smoothstep(.175,.42,G.x+.31*G.z+.53*G.y);
"""

EQUIPMENT = SHIELD + """
float wood = 1-step(.5,ST.x);
float blade = step(.5,ST.x)*(1-step(.75,ST.x));
float leather = step(.75,ST.x)*(1-step(.33,ST.y));
float brass = step(.75,ST.x)*step(.33,ST.y)*(1-step(.66,ST.y));
float iron = saturate(1-wood-blade-brass-leather);
float transverse = abs(ST.x-.625)*8;
float flat = 1-smoothstep(.798,.884,transverse);
float fuller = blade*(1-smoothstep(.12,.264,transverse));
float wire = fuller*smoothstep(.015,.17,Base.r-Base.b);
float cutting = blade*(1-flat);
float wear = frac(Extra.y*65.73);
float pits = smoothstep(.14,.38,-G.x);
float scoring = smoothstep(.018,.55,G.y)*lerp(.45,.93,wear);
float grain = G.z*wood;
float handPolish = smoothstep(-.15,.35,G.x+.55*G.z);
float verdigris = brass*smoothstep(.25,.61,1-Pack.b);
float exposed = saturate(iron+brass)*smoothstep(.37,.79,Pack.b);
float forge = frac(Extra.y*27.19+.22);
float outside = saturate(abs((ST.x-.875)/.12));
float strapEdge = leather*smoothstep(.77,.98,outside);
float thread = leather*smoothstep(.19,.34,Base.r)*smoothstep(.09,.18,Base.g);
// The back of the shield sits under a rolled leather rim. Infer which profile
// is fitted by comparing physical position to the two texture layouts.
float2 faceST = (ST-float2(.005,.005))/float2(.49,.99);
float2 roundBoard = (faceST-.5)*float2(.74,-.74);
float2 heater = float2((faceST.x-.5)*.54,.30-.82*faceST.y);
float roundError = length(roundBoard-plank);
float heaterError = length(heater-plank);
float board = wood*(1-smoothstep(.003,.009,min(roundError,heaterError)));
float isRound = step(roundError,heaterError);
float tapered = pow(max(.12,1+.9*min(0,plank.y/.52)),.45);
float2 shieldXY = lerp(plank/float2(.27*tapered,plank.y>0?.30:.52),plank/.37,isRound);
float rim = smoothstep(.755,.854,length(shieldXY));
float2 toe = abs(float2(plank.x-.121,abs(plank.y)-.111));
float brace = 1-smoothstep(.021,.054,length(toe));
float strap = 1-smoothstep(.024,.049,max(abs(plank.x+.13),abs(abs(plank.y)-.154)-.036));
float cavity = board*saturate(.72*rim+.84*brace+.73*strap);
float stave = 7*faceST.x;
float split = abs(frac(stave+.5)-.5);
float groove = board*(1-smoothstep(.005,.055,split));
float edge = board*smoothstep(.011,.042,split)*(1-smoothstep(.046,.09,split));
float oakTone = frac(floor(stave)*.618+wear*.39);
// Compressed fibres where the grip rubs the back of the shield. End grain
// away from the grip weathers silver and absorbs moisture at the seams.
float rubbed = board*(1-smoothstep(.044,.126,length(float2(plank.x-.106,plank.y*.49))));
float damp = board*smoothstep(.135,.354,-plank.y-.049*G.x+.035*groove);
float dry = wood*smoothstep(-.22,.35,G.x+.5*G.z+.27*oakTone)*(1-rubbed)*(1-damp);
// In the fittings atlas the loss of metalness measures actual oxidation.
float rust = iron*(1-smoothstep(.34,.82,Pack.b));
float burnished = exposed*handPolish*(1-pits);
float stain = smoothstep(.018,.295,-G.x+.31*G.z)*(1-handPolish);
"""

COLOUR = EQUIPMENT + """
float3 c = Base;
// Blue-blackened plate, bright planished iron, golden brass and cool silver
// cutting bevels. Keep the wire brighter than the floor of the fuller.
float3 plate = lerp(float3(.49,.57,.65),float3(1.68,1.67,1.58),forge);
c *= lerp(float3(1,1,1),plate,iron*exposed);
c += iron*burnished*float3(.081,.087,.095);
c = lerp(c,c*float3(.6,.67,.72)+float3(.008,.004,.001),rust);
c *= lerp(float3(1,1,1),float3(.68,.73,.78),blade*flat);
c *= 1-.37*fuller+.14*cutting;
c = lerp(c,Base*float3(1.35,1.16,.88),wire);
c *= lerp(float3(1,1,1),float3(.965,.93,.92),brass);
c = lerp(c,float3(.013,.051,.042),verdigris*.81);
c *= 1-stain*(.23*iron+.35*brass+.13*blade+.19*leather);
float3 hide = lerp(float3(.48,.44,.41),float3(.95,1.04,.96),wear);
c *= lerp(float3(1,1,1),hide,leather*(1-thread));
c += float3(.063,.036,.018)*(strapEdge*(.41+.48*handPolish)+leather*abrasion*.51);
c *= lerp(float3(1,1,1),float3(.71,.91,1.08),wood);
c *= 1+.66*grain+(.25+.39*leather)*G.x-.26*pits;
c *= lerp(1,lerp(.74,1.23,oakTone)+.029*streak,board);
c = lerp(c,dot(c,float3(.33,.55,.12))*float3(1.29,1.11,.91),dry*.67);
c *= 1-.38*damp-.16*rubbed;
c += (edge*.39+abrasion*wood*.6)*float3(.092,.068,.043);
c += scoring*lerp(float3(.031,.021,.012),float3(.108,.114,.12),Pack.b);
return saturate(c*lerp(.52,1,Pack.r)*(1-.57*groove)*(1-cavity)+Extra.z*float3(.08,.006,.002));
"""

ROUGHNESS = EQUIPMENT + """
float polish = iron*(.013+.085*forge)+.084*burnished;
float base = Pack.g - polish + .034*brass + blade*(.024*flat-.007);
base += .082*verdigris+.086*groove-.032*strapEdge-.051*leather*handPolish+.065*thread;
base += .077*dry-.15*rubbed-.092*damp+.077*stain*Pack.b;
float variation = .068*G.x+.07*G.z+.115*pits-.112*scoring;
// Spread the specular lobe where curved rivets or bevels approach pixel size.
float3 dx = ddx(N), dy = ddy(N);
float variance = min(.086,.21*(dot(dx,dx)+dot(dy,dy)));
float rough = clamp(base+variation,.292-.061*cutting-.026*wire,.94);
return sqrt(rough*rough+variance*Pack.b);
"""

# Warm reflected light on wood and leather. Leave specular metals to the sky.
BOUNCE = EQUIPMENT + """
float bounce = lerp(.104,.009,Pack.b);
float3 reflected = Base*bounce*float3(.9,.97,1.04)*Pack.r*(1+.57*grain+.32*G.x);
reflected *= (1-.51*groove)*(1-cavity);
return reflected;
"""

HEIGHT = EQUIPMENT + """
return (.018+.046*leather+.019*iron)*G.x + .072*grain - .024*G.y
    +.025*edge-.085*groove+.019*thread-.012*rust-.021*verdigris;
"""

# Stagger warp and weft at alternating crossings. Band limit before the
# thread period falls below two pixels to avoid swimming at grazing angles.
WEAVE = """
float2 st = float2(A.x + .72*B.x, A.y + .31*B.x)*370;
float visible = 1-smoothstep(.16,.5,max(fwidth(st.x),fwidth(st.y)));
float2 yarn = cos(st*6.2831853);
float over = sin(st.x*3.14159265)*sin(st.y*3.14159265);
return (lerp(yarn.x,yarn.y,.5+.5*over)*.48+.18*over)*visible;
"""

# T_HouseArms, drawn by tools/armoury/houses.py, holds four by four pictures: the banners of the Blacks' four houses, those of
# the Greens', the Blacks' heater shields and the Greens' round ones. House is the number in Core/StrandHouses.h; 0 has no arms.
# A shield's own coordinates say where its front is, near by and in the crowd alike, and also when it hangs on his back.
# The code before it gives house and front, the point in the texture coordinates of a near shield.
SHIELD_ARMS = """
float greens = step(4.5,house);
float2 fromBoss = (front-float2(.625,.6875))*float2(8./3,28./9);      // metres across and down
float2 board = lerp((fromBoss+float2(.27,.30))/float2(.54,.82),(fromBoss+.37)/.74,greens);
float2 arms = (float2(fmod(max(house,1)-1,4),2+greens)+clamp(board,.004,.996))*.25;
float2 armsX = ddx(arms), armsY = ddy(arms);
"""

FABRIC = SHIELD + """
// The high quadrant on the small soldier atlas is reserved for shield fronts.
// Paint loss follows scores in the wood and the edge of the central iron boss.
float shield = step(.5,ST.x)*step(.51,ST.y);
float painted = shield*(1-step(.75,ST.x));
float ironBoss = shield*(1-smoothstep(.087,.107,bossDistance));
float chips = smoothstep(.26,.48,G.y+.63*abs(G.x)+.38*abs(G.z));
// Blows and rain take it off the rim and the foot of the board first, and more from some men's than from others'.
float dye = frac(Extra.y*91.7);
float worn = smoothstep(.17,.46,length(plank*float2(1,.72)))*.30+smoothstep(.12,.42,-plank.y)*.16;
float stripped = painted*smoothstep(.27,.33,chips*.34+abrasion*.12+.42*G.z+worn*(.55+.9*dye));
float dirt = smoothstep(.16,.38,-plank.y-.15*G.x)*shield;
float fibre = (1-shield)*(1-smoothstep(.56,.85,Pack.b))*smoothstep(.32,.67,Pack.g);
float hem = (1-shield)*(1-smoothstep(.46,.85,A.y+G.x*.21));
"""

CLOTH = FABRIC + "float house = floor(.5-Clip.z); float2 front = ST;" + SHIELD_ARMS + """
float3 paint = Base;
[branch] if (painted > .5 && house > .5)
    paint = Texture2DSampleGrad(Arms,ArmsSampler,arms,armsX,armsY).rgb;
float3 c = paint*lerp(.71,1.18,dye);
c *= lerp(float3(.88,.99,1.13),float3(1.09,.97,.81),frac(Extra.y*37.3));
float3 oak = float3(.156,.085,.039)*(1+.61*G.z+.10*streak);
c = lerp(c,oak,stripped);
c *= 1+(.2*Weave+.47*G.x+.21*G.z)*fibre+(.59*G.x+.42*G.z+.044*streak)*shield;
c = lerp(c,c*float3(.48,.43,.37)+float3(.027,.016,.008),saturate(hem*.82+dirt*.91));
float grazing = pow(1-saturate(dot(View,N)),3);
c += fibre*(sqrt(max(c,0))*.054+.004)*grazing;
return c*(1-.58*ironBoss) + Extra.z*float3(.16,.016,.007);
"""

CLOTH_ROUGH = FABRIC + """
float rough = Pack.g+.085*G.x-.06*Pack.b;
rough = lerp(rough,.58+.16*G.z+.125*stripped+.12*dirt,shield);
return clamp(rough+.06*fibre,.32,.95);
"""

CLOTH_HEIGHT = FABRIC + """
float wool = (.033*G.x+.022*Weave)*(1-Pack.b);
float wood = .034*G.x+.073*G.z-.062*stripped-.043*G.y;
return lerp(wool,wood,shield);
"""

# Heads: see tools/faces/build.py for the layout of a face's texture. A is the rest position across and up,
# B.x the rest position forward, in metres, so features can be found by their place on the head.
HEAD = """
float side = step(.625,ST.x), low = step(.3125,ST.y);
float skin = 1-side, hair = side*low;
float eye = side*(1-low)*(1-step(.875,ST.x));
float teeth = side*(1-low)*step(.875,ST.x);
float2 face = float2(abs(A.x),1.668-A.y)*1000;
float front = smoothstep(.01,.062,B.x);
float brim = 1-smoothstep(-52,-22,face.y);
float2 mid = (face-float2(0,30))*float2(.06,.030);
float oil = skin*exp2(-dot(mid,mid))*front;
float2 orbit = (face-float2(31,0))*float2(.052,.089);
float socket = exp2(-dot(orbit,orbit))*front;
float roots = hair*smoothstep(.62,1.,ST.y);
// Portrait hair only. HeroLook is 1-based, default zero for troops.
float3 fibre = Base;
if (HeroLook == 3.) fibre *= float3(.38,.44,.52);
if (HeroLook == 6.) fibre = lerp(fibre, dot(fibre,float3(.2126,.7152,.0722))*float3(1.04,1.03,1.02),.85);
if (HeroLook == 7.) fibre *= float3(.72,.76,.83);
Base = lerp(Base,fibre,hair);
float variation = frac(Extra.y*43.9);
// Everyone wears a helmet: its shade falls over the brow and the eyes and thins out down the cheeks.
float shade = Helmet*skin*(.42*brim+.26*(1-smoothstep(-38,34,face.y)));
"""

PORTRAIT = HEAD + """
// Two soldiers with one face still differ in how brown, how dirty and how grey they are.
float3 tint = lerp(float3(.78,.77,.76),float3(1.07,1.06,1.05),variation);
float3 flesh = Base*tint*(1+.16*G.x-.20*G.y);
float grime = smoothstep(.085,.314,-G.x+.33*G.z)*(1-oil)*lerp(.45,1,Helmet);
flesh *= 1-(.35+.65*frac(Extra.y*71.3))*grime*float3(.27,.28,.31);
flesh *= 1-shade;

float3 locks = Base*lerp(.68,1.22,frac(Extra.y*21.7));
locks *= lerp(float3(.90,.97,1.06),float3(1.08,.98,.90),frac(Extra.y*16.03));
locks *= (1-.38*roots)*(1+.30*G.x+.20*G.z);

return flesh*skin + Base*(eye+teeth) + locks*hair + Extra.z*float3(.14,.006,.002)*skin;
"""

PORTRAIT_ROUGH = HEAD + """
float matte = Pack.g-.05*oil+.075*G.x+.05*G.y;
// Fine relief that no longer fits in a pixel broadens the highlight instead of sparkling.
float3 dx = ddx(N), dy = ddy(N);
float spread = min(.05,.2*(dot(dx,dx)+dot(dy,dy)));
matte = sqrt(matte*matte+spread);
return saturate(clamp(matte,.34,.85)*skin + clamp(Pack.g+.10*G.z+.06*roots,.34,.8)*hair + Pack.g*(eye+teeth));
"""

# Skin reflects a little less than the engine's default of .5, a wet eye a little more.
PORTRAIT_SPECULAR = HEAD + "return .40*skin*lerp(.55,1,Pack.r)+.30*hair+.62*eye+.5*teeth;"

# The engine adds this light on top of the base color, so it has to stay small or every face glows red.
PORTRAIT_SCATTER = HEAD + "return Base*(skin*(1-shade)*float3(.24,.13,.10)+(hair+eye)*float3(.20,.17,.15));"

# How much light the surface lets through: ears, nostrils and lids most, hair and eyes hardly any.
PORTRAIT_THICKNESS = HEAD + """
float ear = smoothstep(66,76,face.x)*(1-front);
return saturate(skin*(.34+.36*ear+.16*socket)+.12*(hair+eye));
"""

PORTRAIT_HEIGHT = HEAD + "return skin*(.017*G.x-.022*G.y)*(1-.5*socket);"

# Light from the ground and from other men under the helmet, so that no face goes black.
PORTRAIT_WRAP = HEAD + """
float3 fill = Base*float3(.024,.021,.019)*lerp(.5,1,Pack.r);
return fill*skin*(1-shade) + Base*float3(.022,.020,.019)*hair + Base*.035*eye;
"""

# Noise that changes every frame, which temporal anti-aliasing blends into a soft edge or a steady fade.
DITHER = """
float2 spot = Parameters.SvPosition.xy+float(View.StateFrameIndexMod8)*5.588238;
float dither = frac(52.9829189*frac(dot(spot,float2(.06711056,.00583715))));
"""

# Further off, the smaller copies of the texture average hair and gaps to a grey that would mostly be cut away and leave
# loose specks. Ask for less the smaller the copy, so that a beard keeps its mass.
STRANDS = """
float2 sx = ddx(ST)*float2(2048,1024), sy = ddy(ST)*float2(2048,1024);
float smaller = max(0,.5*log2(max(dot(sx,sx),dot(sy,sy))+1e-6));
return Pack.b > lerp(.20,.60,dither)/(1+.55*smaller) && Fade > dither ? 1 : 0;
"""
