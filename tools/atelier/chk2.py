from armor2 import *
from head import FACE,build
reset(); pose(); build(2,.02,collar=1.50); from PIL import Image,ImageDraw
im=Image.new('RGB',(900,900)); d=ImageDraw.Draw(im)
for o in bpy.data.objects: print(o.name,o.type,len(o.data.vertices) if o.type=='MESH' else '')
me=bpy.data.objects['head'].data; uv=np.array([u.uv[:] for u in me.uv_layers[0].data]); print(uv.min(0),uv.max(0))
for p in me.polygons: d.polygon([tuple((uv[l]*[900,-900]+[0,900]).tolist()) for l in p.loop_indices],outline=(120,200,120))
im.save('anim/uv.png')
