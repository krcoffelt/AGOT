import sys; from PIL import Image
ims=[Image.open(f) for f in sys.argv[2:]]; h=min(i.height for i in ims); ims=[i.resize((i.width*h//i.height,h)) for i in ims]; c=2 if len(ims)>3 else len(ims); rows=[ims[i:i+c] for i in range(0,len(ims),c)]; W=max(sum(i.width for i in r) for r in rows); o=Image.new('RGB',(W,h*len(rows)))
for y,r in enumerate(rows):
    x=0
    for i in r: o.paste(i,(x,y*h)); x+=i.width
o.save(sys.argv[1],quality=92)
