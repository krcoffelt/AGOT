"""B01/B02 plumage revisions. Python + NumPy: python bird_details.py OUT_DIR.
Chest pivot, metres, +Y up and +Z flight. Keep the same six flock assets.
"""
import sys
from pathlib import Path
import numpy as np
from pieces import A, Piece, unit, GRASS
from town_birds import ANGLES, UP, FRONT, pose, loft, claw, verify

INK=A(.013,.016,.025)
BLUE=A(.037,.055,.093)
ASH=A(.348,.426,.538)
X=A(1,0,0)


def bead(s,o,size,c):
    """Small continuous ellipsoids for inset eyes, nostrils and ankle joints."""
    a,t=np.meshgrid(np.arange(8)*np.pi/4,np.linspace(-1.38,1.38,5))
    q=np.stack([np.sin(t),np.cos(a)*np.cos(t),np.sin(a)*np.cos(t)],2)
    loft(s,o+q*size,c)


def bill(s,pigeon):
    # Long keeled culmen and hooked terminal nail on the corvid. A shorter,
    # narrower rose bill with two pale cere lobes on the dove.
    if pigeon:
        z=A(.238,.258,.275,.298,.317,.332,.34,.343)
        edge=A(.075,.075,.073,.068,.06,.052,.043,.034)
        high=A(.018,.022,.021,.019,.017,.013,.008,.003)
        wide=A(.017,.022,.023,.019,.014,.01,.0055,.002)
        horn=A(.612,.193,.15)
    else:
        z=A(.205,.225,.245,.269,.302,.337,.362,.374,.376)
        edge=A(.062,.064,.063,.062,.06,.056,.049,.04,.034)
        high=A(.017,.026,.031,.032,.027,.021,.014,.008,.003)
        wide=A(.03,.036,.035,.032,.026,.019,.011,.005,.0023)
        horn=A(.024,.025,.032)
    # Flatten both contact planes at the gape, leave a dark commissure line.
    for top in (True,False):
        a=np.arange(14)*np.pi/7
        plane=np.maximum(np.sin(a),np.sin(a)*.065)
        n=len(z) if top else len(z)-2
        y=edge[:n,None]+(high[:n,None]*plane if top else -.003-.603*high[:n,None]*plane)
        xx=wide[:n,None]*np.cos(a)*(1 if top else .91)
        p=np.stack([xx,y,np.broadcast_to(z[:n,None],y.shape)],2)
        tint=horn*(1 if top else .67)*(.65+.77*plane)[None,:,None]
        col=tint*np.linspace(.81,1.32,n)[:,None,None]
        if pigeon: col[-3:]+=A(.229,.181,.052)
        loft(s,p,col)
    for side in (-1,1):
        if pigeon:
            bead(s,A(.01*side,.094,.285),A(.015,.012,.023),A(.77,.66,.657))
            bead(s,A(.021*side,.091,.294),A(.003,.0027,.008),A(.195,.076,.068))
        else:
            bead(s,A(.0295*side,.074,.275),A(.003,.004,.011),INK*.28)
            # Charcoal bristles tie the wedge back into the brow.
            claw(s,[A(side*.048,.084,.227),A(side*.035,.083,.258),
                    A(side*.025,.075,.298)],[.009,.006,.0014],INK)
        at=A(side*(.057 if pigeon else .054),.117 if pigeon else .092,
             .223 if pigeon else .211)
        bead(s,at,A(.009,.018,.018),A(.18,.156,.155) if pigeon else BLUE*.66)
        bead(s,at+side*.005*X,A(.007,.0138,.0141),
             A(.565,.306,.146) if pigeon else A(.069,.058,.054))
        bead(s,at+side*.009*X,A(.005,.01,.0105),A(.006,.006,.009))
        bead(s,at+A(side*.013,.004,.003),A(.0017,.0026,.0026),A(1.23,1.3,1.32))


def breast(s,pigeon):
    # Independent crown, throat and chest profiles break up the spherical
    # head-to-body transition, with a modest blue sheen across the mantle.
    if pigeon:
        shape=[
            (-.243,-.023,.029,.029),(-.173,-.069,.059,.084),
            (-.105,-.105,.077,.12),(-.036,-.132,.093,.14),
            (.038,-.142,.102,.143),(.089,-.126,.115,.122),
            (.125,-.09,.133,.101),(.149,-.046,.148,.083),
            (.169,.008,.16,.071),(.188,.041,.167,.066),
            (.212,.061,.168,.063),(.235,.072,.162,.057),
            (.252,.076,.151,.045),(.266,.083,.134,.033),(.269,.088,.11,.016)]
        palette=[ASH*.64,ASH*.78,ASH*.76,ASH*.93,ASH*.96,A(.524,.345,.391),
                 A(.303,.234,.328),A(.131,.297,.266),A(.198,.285,.337),
                 ASH*.76,ASH*.82,ASH*.9,ASH*.9,ASH*.74,ASH*.61]
    else:
        shape=[
            (-.244,-.016,.024,.023),(-.18,-.043,.05,.062),
            (-.113,-.075,.077,.092),(-.043,-.101,.091,.109),
            (.042,-.109,.094,.112),(.095,-.093,.093,.095),
            (.123,-.067,.101,.08),(.148,-.025,.116,.068),
            (.171,.022,.13,.061),(.193,.041,.139,.061),
            (.213,.047,.141,.058),(.233,.049,.136,.049),
            (.247,.051,.124,.039),(.255,.059,.102,.025),(.259,.065,.083,.016)]
        palette=[INK*2,BLUE*.81,BLUE*.91,BLUE*.85,BLUE*.87,BLUE*.69,BLUE*.64,
                 BLUE*.92,BLUE,BLUE*1.12,BLUE*1.19,BLUE*.89,BLUE*.58,INK,INK]
    z,low,high,w=np.array(shape).T
    a=np.arange(24)*np.pi/12
    p=np.stack([w[:,None]*np.cos(a),((low+high)[:,None]+(high-low)[:,None]*np.sin(a))*.5,
                np.broadcast_to(z[:,None],(len(z),len(a)))],2)
    c=np.array(palette)[:,None]*(.867+.214*np.sin(a))[None,:,None]
    c*=s.r.uniform(.874,1.132,(*p.shape[:2],1))
    if pigeon:
        # Broken ivory shoulder crescent on each side of the neck.
        mask=(np.abs(np.cos(a))>.67)&(np.sin(a)>-.48)
        c[7,mask]=A(.859,.845,.78)
        c[8,mask]*=1.34
        c[6,np.sin(a)>.36]*=A(.64,1.28,1.17)
    loft(s,p,c)
    bill(s,pigeon)


def toes(s,pigeon):
    for sign in (-1,1):
        skin=A(.541,.153,.132) if pigeon else A(.066,.061,.063)
        leg=A(sign*.049,-.082 if pigeon else -.055,-.068)
        heel=A(sign*.058,-.136 if pigeon else -.102,-.168 if pigeon else -.14)
        joint=A(sign*.057,-.145 if pigeon else -.114,-.128 if pigeon else -.043)
        claw(s,[leg,heel+UP*.013,heel,joint],[.022,.012,.01,.008],skin*.83)
        bead(s,joint,A(.009,.009,.013),skin)
        for j in (-1,0,1):
            spread=X*(j*.018)
            tip=joint+spread+FRONT*((.032 if pigeon else .066)-.009*abs(j))
            tip-=UP*(.002 if pigeon else .005)
            claw(s,[joint,joint+spread*.63+FRONT*.019-UP*.003,tip],
                 [.0058,.005,.0034],skin)
            claw(s,[tip,tip+FRONT*.006-UP*.004,tip+FRONT*.007-UP*.012],
                 [.0039,.0027,.0012],INK)
        claw(s,[joint,joint-.031*FRONT-.004*UP,joint-.038*FRONT-.013*UP],
             [.0054,.0045,.0013],skin*.59)


def vane(s,start,end,width,tone,kind='cover',lift=.01,bar=False):
    # Emarginated primaries are broad at the base and narrow before the tips.
    # A raised quill separates the two vanes without separate filament geometry.
    if kind=='primary':
        t=A(0,.21,.43,.61,.715,.835,.94,1)
        spread=A(.41,.96,1,.91,.616,.53,.347,.082)
    elif kind=='cover':
        t=A(0,.29,.6,.815,.955,1)
        spread=A(.29,.872,1,.93,.57,.12)
    else:
        t=A(0,.18,.45,.64,.807,.944,1)
        spread=A(.37,.853,1,.981,.931,.693,.18)
    d=end-start
    side=unit(np.cross(UP,d))
    bend=UP*lift+side*(.015 if kind=='primary' else .007)
    q=start+t[:,None]*d+(4*t*(1-t))[:,None]*bend
    prof=A(-1,-.5,-.08,.032,.54,.906,.167,-.43)
    arch=A(0,.118,.173,.247,.109,0,-.125,-.1)
    p=q[:,None]+(width*spread)[:,None,None]*(prof[:,None]*side+arch[:,None]*UP)
    c=tone*s.r.uniform(.85,1.12)*A(.49,.94,1.08,1.58,.91,.64,.82,.69)[:,None]
    color=c[None]*np.linspace(.63,1.12,len(t))[:,None,None]
    if kind=='primary':
        color[-3:]*=A(1.12,1,.956)
    if bar:
        color[3:5]*=.363
    if kind=='tail' and bar:
        color[4]=ASH*1.2
        color[-2:]*=.273
    loft(s,p,color)


def body(s,pigeon):
    breast(s,pigeon)
    toes(s,pigeon)
    for j in range(-5,6):
        t=j/5
        end=A(.152*t,-.041-.019*abs(t),(-.4496 if pigeon else -.469)+.059*t*t)
        vane(s,A(.008*j,.005,-.129),end,.032,
             ASH*.69 if pigeon else BLUE*.82,'tail',.013,pigeon)


def wing(s,pigeon):
    tint=ASH if pigeon else BLUE
    x,y,z,w,h=np.array([[.037,.029,.024,.104,.043],[.124,.035,.019,.132,.047],
        [.25,.039,.026,.117,.04],[.379,.047,.051,.105,.034],
        [.481,.046,.079,.089,.026],[.585,.037,.092,.07,.021],
        [.679,.022,.097,.042,.011],[.737,.013,.093,.013,.004]]).T
    a=np.arange(14)*np.pi/7
    q=np.stack([np.broadcast_to(x[:,None],(len(x),len(a))),
                y[:,None]+h[:,None]*np.cos(a),z[:,None]+w[:,None]*np.sin(a)],2)
    loft(s,q,tint*(.856+.237*np.cos(a))[None,:,None])
    # Flight feathers splay both vertically and fore-aft. The reference corvid
    # has separated fingers, the pigeon a tighter and more pointed leading edge.
    if pigeon:
        tips=[(.884,.012,.127),(.945,-.014,.079),(.932,-.019,.021),
              (.903,-.031,-.038),(.85,-.042,-.088),(.799,-.048,-.127),
              (.745,-.044,-.159),(.695,-.038,-.185),(.654,-.034,-.208),(.602,-.03,-.222)]
    else:
        tips=[(.859,.037,.263),(.978,.003,.19),(1.012,-.014,.089),
              (.973,-.03,-.011),(.922,-.05,-.103),(.865,-.055,-.163),
              (.813,-.048,-.2),(.751,-.032,-.224),(.692,-.028,-.235),(.625,-.023,-.238)]
    for i,p in enumerate(tips):
        t=i/9
        start=A(.54-.132*t,.036+.004*t,.129-.139*t)
        vane(s,start,A(*p),.048 if pigeon else .044,
             ASH*.615 if pigeon else A(.059,.061,.087),'primary',.018-.011*t)
    for j in range(11):
        t=j/10
        start=A(.465-.416*t,.037,.068-.048*t)
        tip=A(.581-.501*t,-.024-.015*np.sin(t*3),-.232+.081*t**2)
        vane(s,start,tip,.041,tint*.764,'secondary',.015,pigeon)
    for row in range(2):
        for j in range(13):
            t=j/12
            start=A(.074+.529*t,.057,.081+.063*t)
            end=A(.092+.673*t,.018,-.136+.158*t**3)
            if row:
                end=.69*end+.31*start+.022*UP
                start+=.011*UP
            vane(s,start,end,.044,tint*(.92+.18*row),lift=.014,bar=pigeon and not row)


def export(folder):
    folder.mkdir(exist_ok=True,parents=True)
    for pigeon,species in enumerate(('blackbird','pigeon')):
        torso=Piece(5011+pigeon)
        body(torso,pigeon)
        wings=Piece(5150+pigeon)
        wing(wings,pigeon)
        count=sum(len(part[0]) for part in torso.parts)
        reference=None
        for key in ANGLES:
            mesh=pose(torso,wings,pigeon,key)
            name=species+'_'+key
            p,n,uv,c,f,slots=mesh.save(str(folder),name)
            assert all(np.isfinite(q).all() for q in (p,n,uv,c))
            v,t,size=verify(folder/(name+'.sprop'))
            assert t<19000 and t==len(f) and v==len(p)
            if reference is None: reference=p[:count],f,c
            for x,y in zip((p[:count],f,c),reference):assert np.array_equal(x,y)
            for sign in (-1,1):
                root=p[count:][p[count:,0]*sign>0]
                assert np.linalg.norm(root,axis=1).min()<(.034 if pigeon else .057)
            print(name,v,t,size.round(4),p.min(0).round(4),p.max(0).round(4))


if __name__=='__main__':
    export(Path(sys.argv[1]))
