"""Freestanding washing. Run python -B washing.py OUT_DIR. Metres, Y up, +Z front."""
import sys
from pathlib import Path
import numpy as np
from pieces import A, Piece, WOOD, CLOTH, IRON, turn, heading

X,Y,Z=np.eye(3)
TAU=2*np.pi
BOTH=(-1,1)
ROPE=A(.638,.441,.213)
PALE=A(1.075,.936,.667)
BLUE=A(.063,.171,.284)
RED=A(.502,.093,.043)
SAGE=A(.151,.254,.158)
YELLOW=A(.78,.406,.087)


def twine(s,p,d=.011,tone=ROPE,up=Y,seg=.034):
    s.bar(p,d,d,CLOTH,up=up,square=2,rough=d*.024,tone=tone,sides=6,seg=seg)


def tool(s,a,b,w,h,tone,up=Z):
    s.bar([a,b],w,h,WOOD,up=up,sides=8,tone=tone,square=4,rough=w*.042,seg=.16)


def panel(s,p,c,reverse=False):
    # The town cloth material is single sided. Reverse the winding on the back.
    n,m=p.shape[:2]
    i=(np.arange(n-1)[:,None]*m+np.arange(m-1)).ravel()
    f=np.r_[np.c_[i,i+m,i+1],np.c_[i+1,i+m,i+m+1]]
    if reverse: f=f[:,::-1]
    uv=np.stack([np.cumsum(np.linalg.norm(np.diff(p,prepend=p[:,:1],axis=1),axis=2),axis=1),
                 np.cumsum(np.linalg.norm(np.diff(p,prepend=p[:1],axis=0),axis=2),axis=0)],2)
    s.add(p.reshape(-1,3),uv.reshape(-1,2),f,CLOTH,np.broadcast_to(c,p.shape).reshape(-1,3))


class Laundry:
    def __init__(self,variant):
        self.s=Piece(2651+variant)
        self.v=variant
        self.wind=1 if variant else -1
        self.h=(3.016,2.872)[variant]
        self.sag=(.291,.214)[variant]
        self.frames()

    def line(self,x):
        t=np.asarray(x)/2.73
        return np.stack([np.asarray(x),self.h-.074*t*self.wind-self.sag*(1-t*t),
                         t*.081*self.wind+.044*np.sin(t*np.pi)],axis=-1)

    def frames(self):
        s=self.s
        for q in BOTH:
            tie=self.line(q*2.73)
            base=A(2.70*q,0,q*.073*self.wind)
            # Pole centre passes exactly through the lashing station.
            s.bar([base,base+Y*1.12+Z*q*.031,tie,tie+.148*Y],
                  .131,.124,WOOD,up=Z,rough=.006,sides=11,seg=.19,tone=.818,
                  taper=(1.19,.78),jag=(0,.018))
            for d in BOTH:
                foot=base+A(-.235*q,.045,.363*d)
                tool(s,foot,base+Y*.726+Z*q*.019,.085,.094,.69,up=X)
                tool(s,foot-Y*.043,foot+.245*Y,.077,.081,.77)
                twine(s,[foot+Y*.06-Z*.047,foot+Y*.058+.055*X,
                         foot+Y*.062+Z*.047,foot+Y*.066-.055*X,foot+Y*.065-Z*.047],
                      .019,up=Y,seg=.012)
            for y in (.18,.72):
                s.lathe([(.087,-.028),(.089,0),(.086,.026)],IRON,.43,14,
                        base+Y*y+Z*q*.018*y)
            # Hemp hitch, tucked through the horizontal toggle with frayed tails.
            angle=np.linspace(0,TAU*5,105)
            twine(s,tie+np.stack([.068*np.cos(angle),.021*(angle/TAU-2.5),
                                  .068*np.sin(angle)],1),.021,up=Y,seg=.018)
            tool(s,tie-.078*Y-.123*Z,tie-.078*Y+.144*Z,.04,.044,1.05,up=X)
            twine(s,[tie+.06*Z,tie+Z*.118-.038*Y,tie+Z*.091-.139*Y,
                     tie+Z*.046-.011*Y,tie+.093*Z-.224*Y-q*.088*X],.018,up=X,seg=.012)
            for i in range(3):
                p=tie+.093*Z-.224*Y-q*.088*X
                twine(s,[p,p-Y*(.041+i*.009)+X*(i-1)*.014],.005,up=Z)
        x=np.linspace(-2.73,2.73,185)
        p=self.line(x)
        twine(s,p,.016,seg=.046)
        # The three rope plies follow the catenary instead of a straight span.
        for k in range(3):
            a=x*74+k*TAU/3
            twine(s,p+.006*(np.outer(np.cos(a),Y)+np.outer(np.sin(a),Z)),
                  .008,ROPE*(.81+.1*k),up=Y,seg=.014)

    def peg(self,x):
        s=self.s
        p=self.line(x)
        for q in BOTH:
            tool(s,p+.041*Y+q*.007*Z,p-.076*Y+q*.023*Z,.022,.016,1.29)
        tool(s,p+.043*Y,p+.067*Y,.024,.031,1.04)
        s.lathe([(.018,-.011),(.018,0)],CLOTH,ROPE*.63,10,p+.033*Y)

    def hang(self,x,w,h,tone,kind='linen',stripe=None):
        s=self.s
        phase=s.r.uniform(0,TAU)
        shirt=kind=='shirt'
        hose=kind=='hose'
        nx=42 if w>1 else 28 if shirt else 18
        u=np.linspace(-1,1,nx+1)[None,:]
        t=np.unique(np.r_[np.linspace(0,1,25),.024,.048,.091,.879,.908,.938,.959,.987])[:,None]
        width=t*0+1
        if shirt: width=np.interp(t,[0,.08,.294,.586,1],[1,1.047,.932,.901,1.207])
        if hose: width=np.interp(t,[0,.1,.54,.68,.853,.94,1],[1,.969,.617,.692,.462,.571,.498])
        wave=np.sin(u*np.pi*(2.6 if shirt else 3.41)+phase+t*1.21+.63*np.sin(6*u+t*3))
        fine=np.cos(u*36-t*3.2+phase)
        half=w*.5
        def fabric(u,t,width,wave,fine):
            anchor=self.line(x+half*u)
            shift=.047*np.sin(phase+t*1.95)*t+self.wind*.02*t
            px=x+shift+half*width*u
            py=anchor[...,1]+.011-t*h+(.018*wave+.006*fine)*t*t
            pz=anchor[...,2]+self.wind*(.116*np.sin(t*1.93)+.062*t*t)
            pz=pz+np.sqrt(t)*(.047*wave+.013*fine)*min(w*1.72,1)
            if hose:
                pz+=.119*np.clip((t-.89)/.11,0,1)**1.7
                py+=.034*np.clip((t-.928)/.072,0,1)
            return np.stack([px,py,pz],2)
        p=fabric(u,t,width,wave,fine)
        # Open neck and a split front placket over a darker inset.
        fullness=(.016+.038*np.sin(np.minimum(1,t*2.31)*1.71)) if shirt else .019 if hose else .0024
        thick=(.002+fullness*(1-u**4))*np.minimum(1,.68+5*t)
        front=p+thick[...,None]*Z
        back=p-thick[...,None]*Z
        c=tone*(.904+.113*wave+.04*fine-.086*t)[...,None]
        if stripe is not None:
            for a,b in ((.88,.907),(.937,.96)):
                c=np.where(((t>=a)&(t<=b))[...,None],stripe,c)
            c=np.where((abs(u)>.944)[...,None],stripe*.78,c)
        if shirt:
            neck=np.exp(-((u/.309)**4))
            front[:,:,1]-=.115*neck*np.maximum(0,1-t/.32)
            back[:,:,1]-=.022*neck*np.maximum(0,1-t/.25)
        panel(s,front,c)
        panel(s,back,c*.866,True)
        # Closed upper fold over the line. Linen has a free return flap on the back.
        ridge=np.stack([front[0],.5*(front[0]+back[0])+Y*.008,back[0]])
        panel(s,ridge,tone*.93,True)
        if not shirt and not hose:
            fold=back[:7].copy()
            fold[:,:,2]-=np.linspace(.001,.025,len(fold))[:,None]
            panel(s,fold,tone*.83,True)
            twine(s,fold[-1],.009,tone*.61,up=Y)
        for i in (0,-1):
            panel(s,np.stack([front[:,i],back[:,i]],axis=1),tone*.69,i==0)
        twine(s,front[-1],.011,tone*.63,up=Y)
        if shirt:
            twine(s,front[0],.016,tone*.615,up=Y,seg=.018)
            mid=nx//2
            for k in range(3):
                a=front[k+4,mid]
                twine(s,[a-X*.038+Z*.006,a+X*.034-Y*.025+Z*.006],.006,PALE*.72,up=Z)
                twine(s,[a+X*.038+Z*.006,a-X*.034-Y*.025+Z*.006],.006,PALE*.72,up=Z)
            # Sew fluted sleeves into each shoulder, ending in contrasting turnbacks.
            for q in BOTH:
                shoulder=front[0,0 if q<0 else -1]
                tt=np.linspace(0,1,23)[:,None]
                a=np.linspace(0,TAU,19)
                rad=.118-.049*tt+.011*np.sin(19*tt)+.008*np.sin(6*a+2*tt)
                xx=q*(-.051+.312*tt**.61)+rad*np.sin(a)
                yy=-.093-.616*tt+.021*np.cos(a)*tt+0*xx
                zz=.027*self.wind+tt*.139*self.wind+.037*np.sin(tt*5+q)+rad*.82*np.cos(a)
                sleeve=shoulder+np.stack([xx,yy,zz],2)
                sleeve[0]=shoulder+A(-q*.036,-.054,0)+.44*(sleeve[0]-shoulder)
                panel(s,sleeve,tone*.96)
                panel(s,sleeve[-3:]+.003*np.stack([np.sin(a)+0*tt[-3:],0*xx[-3:],
                      np.cos(a)+0*tt[-3:]],2),tone*.62)
                twine(s,sleeve[-1],.013,tone*.69,up=Y,seg=.02)
        for a in ([-.84,0,.85] if w>1 else [-.77,.74] if not hose else [-.32,.36]):
            self.peg(x+half*a)


def build(which):
    line=Laundry(which)
    if which==0:
        line.hang(-1.835,.604,1.02,RED,'shirt')
        line.hang(-.237,1.579,1.408,PALE,stripe=BLUE*.78)
        line.hang(.911,.235,1.047,BLUE,'hose')
        line.hang(1.279,.244,1.01,BLUE*.87,'hose')
        line.hang(2.05,.889,.74,YELLOW*.88,stripe=RED*.87)
    else:
        line.hang(-2.11,.8,1.091,SAGE,stripe=PALE*.91)
        line.hang(-.855,.553,.914,BLUE,'shirt')
        line.hang(.179,.521,.64,YELLOW,stripe=RED)
        line.hang(1.038,.816,1.274,PALE*.81,stripe=SAGE*.63)
        line.hang(2.072,.713,.923,RED*.78,stripe=PALE*.71)
    for p,*_ in line.s.parts:
        p[:,1]=np.maximum(0,p[:,1])
    return line.s


if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.mkdir(parents=True,exist_ok=True)
    for i,name in enumerate(['clothes_a','clothes_b']):
        mesh=build(i)
        p=np.concatenate([part[0] for part in mesh.parts])
        print(name,p.min(0),p.max(0))
        assert np.isfinite(p).all() and np.all(abs(p[:,0])<=3) and np.all(abs(p[:,2])<=.52)
        assert 0<=p[:,1].min()<.01 and p[:,1].max()<=3.3
        mesh.save(str(dest),name)
