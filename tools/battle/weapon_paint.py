"""Bake the Tumbleton first-person equipment atlas (Python, Pillow, numpy).
Usage: python tools/battle/weapon_paint.py .shots/weaponpaint

Source wood_shutter and brown_leather scans are local Poly Haven CC0 textures,
see public/textures/LICENSE.txt. V increases down the image. Normals are DirectX.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / 'public/textures'
SIZE = 4096
rng = np.random.default_rng(121302)
rgb = lambda *c: np.array(c, np.float32)


def mix(a, b, t):
    if np.ndim(t) == 2:
        t = t[..., None]
    return a + (b - a)*t


def ramp(start, end, t):
    x = np.clip((t-start)/(end-start), 0, 1)
    return x*x*(3-2*x)


def sample(image, shape):
    return np.asarray(image.resize(shape[::-1], Image.Resampling.BICUBIC), np.float32)


def grain(shape, sx=1, sy=None):
    """Coherent unit-variance noise. Lengths are in texels."""
    sy = sy or sx
    a = rng.standard_normal((max(2, shape[0]//sy), max(2, shape[1]//sx)), dtype=np.float32)
    return a if a.shape == shape else sample(Image.fromarray(a), shape)


def scratches(shape, count, reach, aspect, burr=False):
    # Narrow cuts with ragged tapered ends, concentrated in short groups.
    h, w = shape
    im = Image.new('L', (w, h))
    draw = ImageDraw.Draw(im)
    for _ in range(count):
        x, y = rng.uniform(-.01, 1.01, 2)*(w, h)
        a = rng.normal(0, .72)
        for j in range(rng.integers(1, 5)):
            length = rng.uniform(.16, 1)*reach
            dx, dy = np.cos(a)*length, np.sin(a)*length*aspect
            q = float(rng.uniform(.55, 2.2) if not burr else rng.uniform(2.2, 6.7))
            draw.polygon([(x,y), (x+dx*.46,y+dy*.46-q), (x+dx,y+dy),
                          (x+dx*.49,y+dy*.49+q*.4)], fill=int(rng.integers(70, 255)))
            y += rng.normal()*11
            x += rng.normal()*16
            a += rng.normal()*.063
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.61)), np.float32)/255


def finish(base, height, ao, rough, metallic, strength=(1.,1.)):
    dy, dx = np.gradient(height)
    n = np.stack([-dx*strength[0], -dy*strength[1], np.ones_like(dx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    orm = np.stack(np.broadcast_arrays(ao, rough, metallic), axis=-1)
    return tuple(np.clip(a+.5, 0, 255).astype(np.uint8)
                 for a in (base, n*127.5+127.5, orm*255))


def steel(shape):
    h,w = shape
    x = ((np.arange(w,dtype=np.float32)+.5)/w-.5)[None,:]
    y = ((np.arange(h,dtype=np.float32)+.5)/h)[:,None]
    broad = grain(shape,74,184)
    hammered = grain(shape,14,8)
    fine = grain(shape)
    polish = grain(shape,2,111)
    d = abs(x)
    bevel = ramp(.397,.417,d)
    sharp = ramp(.442,.477,d)
    # Interrupted diagonal scars where the cutting edge has encountered mail.
    cut = scratches(shape,175,83,.39)
    nick = ramp(.396,.477,d)*scratches(shape,190,154,.27,True)
    pits = ramp(1.86,3.1,grain(shape,2,2)+.36*hammered)*(.26+.74*ramp(.72,1,y))
    # Folded steel. A sinuous layer stack is compressed through the blade.
    wave = x*91 + 3.6*np.sin(49*y + x*13) + 1.9*broad + .38*hammered
    lamella = (np.sin(wave)+.56*np.sin(2.38*wave)+.29*np.sin(5.5*wave))*(1-bevel)
    # Two gold wire strands in recessed channels terminate at a cut lozenge.
    span = ramp(.266,.277,y)*ramp(.914,.904,y)
    groove = ramp(.087,.063,d)*span
    t = (y-.277)*np.pi*22
    strand = abs(d-.041*abs(np.sin(t)))
    line = np.minimum(strand,abs(d-.065))
    diamond = abs(d+.047*abs(np.cos(t))-.046)
    line = np.minimum(line,np.where(abs(np.cos(t))>.86,diamond,np.float32(1)))
    channel = ramp(.013,.01,line)*span
    gilt = ramp(.008,.006,line)*span*(1-.72*cut)
    grey = 155 + 6*broad + 4*hammered + 3*fine + 3.1*polish + 5*lamella
    grey += 31*bevel + 23*sharp - 49*groove - 65*channel - 85*pits + 46*cut - 72*nick
    base = grey[...,None]*rgb(.94,.99,1.04)
    base = mix(base,rgb(238,173,76),gilt)
    height = (.046*hammered+.125*broad+.027*polish+.019*fine+.032*lamella
              -.21*cut-.62*nick-.42*pits-1.45*groove-.93*channel+.64*gilt)
    ao = 1-.5*pits-.43*channel+.31*gilt-.17*groove-.36*nick
    rough = .355+.019*polish+.03*fine+.027*broad-.10*bevel+.106*groove+.14*pits-.102*gilt+.13*nick
    return finish(base,height,ao,rough,.91-.22*groove-.48*pits+.2*gilt,(1.8,.79))

def oak(shape):
    h,w = shape
    wood = Image.open(TEXTURES/'wood_shutter/diff.jpg').convert('RGB')
    # Crop above or below the original shutter nails. Center each board on one
    # physical stave. Leave the seams and fasteners to the shield geometry.
    cuts = [0,152,302,451,569,720,870,1024]
    planks = np.empty((h,w,3), np.float32)
    u = ((np.arange(w,dtype=np.float32)+.5)/w-.01)/.98*7
    for i,k in enumerate([4,1,3,5,2,6,0]):
        start = 0 if not i else round((.01+.98*i/7)*w)
        end = w if i==6 else round((.01+.98*(i+1)/7)*w)
        top,bottom = (512,1003) if i in [1,3,6] else (5,453)
        tile = wood.crop((cuts[k]+8,top,cuts[k+1]-7,bottom))
        if i%2: tile = tile.transpose(Image.Transpose.ROTATE_180)
        planks[:,start:end] = sample(tile,(h,end-start))
    v = (np.arange(h,dtype=np.float32)/h)[:,None]
    edge = 1-ramp(.005,.075,abs(u-u.round()))[None,:]
    dirt = grain(shape,116,243)+.41*grain(shape,24,29)
    pore = grain(shape,2,26)
    fine = grain(shape)
    stain = ramp(.61,.975,v)*ramp(-1.,1.,dirt)
    # Split fibres follow warped growth rings rather than a perfectly regular stripe.
    fibre = u[None,:]*121 + 5*grain(shape,77,290) + grain(shape,17,105) + .125*pore
    band = np.sin(fibre) + .37*np.sin(3.64*fibre) + .17*np.cos(5.15*fibre)
    split = ramp(1.1,1.74,band+.21*pore)*ramp(.22,1.5,grain(shape,7,128))
    crease = scratches(shape,83,226,1.2,True)
    scuff = scratches(shape,416,91,1.3)
    worn = .31*ramp(.4,2.2,dirt)+.49*edge+.61*scuff
    woodtone = planks.mean(2)
    base = mix(planks,woodtone[...,None]*rgb(1.35,1.13,.92),worn)
    base *= rgb(.85,.86,.92)
    value = (5*band+3*pore+2.7*fine+4.1*dirt-20*split-13*edge-22*stain-63*crease+47*scuff)
    base += value[...,None]
    height = (.017*woodtone+.042*band+.071*pore+.052*fine
              -.91*split-.85*edge-1.41*crease-.51*scuff)
    ao = .99-.23*edge-.39*split-.36*crease-.09*scuff-.17*stain
    rough = .60+.033*dirt+.043*pore+.04*fine-.075*worn+.13*split-.145*stain
    return finish(base,height,ao,rough,0,(1.39,1.78))


def leather(shape):
    h,w = shape
    u = ((np.arange(w,dtype=np.float32)+.5)/w)[None,:]
    v = ((np.arange(h,dtype=np.float32)+.5)/h)[:,None]
    source = Image.open(TEXTURES/'brown_leather/diff.jpg')
    skin = sample(source,shape)
    fine = grain(shape)
    rub = grain(shape,48,105)+.47*grain(shape,14,11)
    d = abs(u-.5)
    edge = ramp(.344,.49,d)
    scuff = scratches(shape,114,51,.61)
    crease = ramp(.022,.004,abs(d-.372))
    # Holes and waxed linen thread, with the stitch sunk into its groove.
    seam = np.sqrt(((d-.37)*1.5)**2 + (((v*39+.41)%1-.5)*.094)**2)
    hole = 1-ramp(.008,.021,seam)
    stitch = (1-ramp(.006,.012,abs(d-.37+.006*np.sin(2*np.pi*v*39))))*(1-hole)
    wear = np.clip(.15*rub+.63*edge+.62*scuff,0,1)
    pigment = mix(skin*rgb(.75,.68,.74),rgb(152,94,57),wear)
    base = pigment*(1-.65*hole-.23*crease)[...,None]
    base = mix(base,rgb(180,140,97),stitch)
    height = .012*skin.mean(2)+.045*fine+.22*rub-.44*scuff-.69*crease-1.34*hole+1.16*stitch
    ao = .97-.64*hole-.23*crease+.17*stitch
    rough = .58+.033*rub+.055*fine-.24*wear+.15*hole
    return finish(base,height,ao,rough,0,(1.4,1.25))


def fitting(shape, gold):
    h,w = shape
    u = ((np.arange(w,dtype=np.float32)+.5)/w)[None,:]
    v = ((np.arange(h,dtype=np.float32)+.5)/h)[:,None]
    quench = grain(shape,38)+.48*grain(shape,9)
    hammered = grain(shape,5)
    fine = grain(shape)
    pits = ramp(1.74,3.23,grain(shape,2)+.77*hammered)
    cuts = scratches(shape,190,96,.91)
    marks = scratches(shape,23,172,1.21,True)
    oxide = ramp(.68,2.27,quench+.46*hammered+.16*fine)
    # Restrained copper patina, dark forge scale and unoxidised abrasion.
    tint = rgb(192,140,71) if gold else rgb(99,101,102)
    base = tint + (11*quench+6*hammered+4*fine+71*cuts-56*pits-40*marks)[...,None]
    base = mix(base,rgb(43,73,65) if gold else rgb(85,49,30),oxide*.79)
    height = .15*quench+.084*hammered+.045*fine-.41*cuts-.71*pits-.63*marks
    ao = 1-.39*pits-.18*oxide-.25*marks
    rough = (.34 if gold else .49)+.029*quench+.048*fine+.29*oxide-.15*cuts+.123*pits
    metallic = .87-.68*oxide-.4*pits
    if gold:
        line = 1-ramp(.003,.011,abs(abs(u-.5)-.363))
        turns = abs(abs(u-.5)-.415-.023*np.cos(2*np.pi*v*28))
        etch = np.maximum(line,1-ramp(.003,.009,turns))
        base *= (1-.49*etch)[...,None]
        height -= etch*.96
        ao -= .26*etch
    return finish(base,height,ao,rough,metallic,(1.32,1.32))


def main(out):
    atlas = [np.empty((SIZE,SIZE,3),np.uint8) for _ in range(3)]
    def paint(x0,y0,x1,y1,fn,*args):
        print(fn.__name__,flush=True)
        for target,a in zip(atlas,fn((y1-y0,x1-x0),*args)):
            target[y0:y1,x0:x1] = a
    a,b = SIZE//2,3*SIZE//4
    y1,y2 = round(.33*SIZE),round(.66*SIZE)
    paint(0,0,a,SIZE,oak)
    paint(a,0,b,SIZE,steel)
    paint(b,0,SIZE,y1,leather)
    paint(b,y1,SIZE,y2,fitting,True)
    paint(b,y2,SIZE,SIZE,fitting,False)
    out.mkdir(parents=True,exist_ok=True)
    for image,kind in zip(atlas,('BaseColor','Normal','ORM')):
        Image.fromarray(image).save(out/('T_Close_'+kind+'.jpg'),quality=95,subsampling=0)
        print(kind,flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))


