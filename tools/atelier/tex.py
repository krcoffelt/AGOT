"""pack baked maps for Unreal: BaseColor, Normal (DirectX), ORM. tex.py <outdir> group..."""
import sys,os; import numpy as np; from PIL import Image
def pack(g,out):
    f=lambda n:f'/tmp/w/at/game/T_{g}_{n}.png'; bc=Image.open(f('BC')).convert('RGB'); n=np.array(Image.open(f('N')).convert('RGB')); n[...,1]=255-n[...,1]; o=[Image.open(f(k)).convert('L') for k in('AO','R','M')]; w=max(i.width for i in o); Image.merge('RGB',[i.resize((w,w)) if i.width!=w else i for i in o]).save(f'{out}/T_{g}_ORM.png'); bc.save(f'{out}/T_{g}_BaseColor.png'); Image.fromarray(n).save(f'{out}/T_{g}_Normal.png')
if __name__=='__main__': [pack(g,sys.argv[1]) for g in sys.argv[2:]]
