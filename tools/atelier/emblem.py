"""House emblems as white-on-black masks, our own drawing: emblem.py -> emblem/<name>.png. Swap the picture, bake the colour pass, and a coat belongs to another house."""
import math
from PIL import Image,ImageDraw
def tower(S=1024):
    q=2; W=S*q; im=Image.new('L',(W,W)); d=ImageDraw.Draw(im); P=lambda pts,f=255:d.polygon([(W*(.5+x),W*(1-y)) for x,y in pts],fill=f)
    P([(-.215,.04),(.215,.04),(.195,.09),(-.195,.09)]); P([(-.165,.09),(.165,.09),(.135,.185),(-.135,.185)])                        # stepped foot
    P([(-.120,.185),(.120,.185),(.088,.560),(-.088,.560)]); P([(-.088,.560),(.088,.560),(.135,.605),(-.135,.605)]); P([(-.135,.605),(.135,.605),(.135,.645),(-.135,.645)])
    for i in range(4): x=-.135+i*.0767; P([(x,.645),(x+.040,.645),(x+.040,.690),(x,.690)])
    for y,h in((.30,.055),(.44,.045)): P([(-.013,y),(.013,y),(.013,y+h),(0,y+h+.018),(-.013,y+h)],0)
    P([(-.034,.09),(.034,.09),(.034,.150),(.020,.172),(0,.180),(-.020,.172),(-.034,.150)],0); P([(-.112,.235),(.112,.235),(.111,.243),(-.111,.243)],0)
    def flame(cx,b,h,w,lean):                                                                                                       # tongues of the beacon
        L,R=[],[]
        for i in range(41): t=i/40; c=cx+lean*t*t+.018*math.sin(t*5.2)*t; r=w*math.sin(math.pi*min(1,t*1.0+.16))**.9*(1-t)**.55; L.append((c-r,b+h*t)); R.append((c+r,b+h*t))
        P(L+R[::-1])
    flame(0,.690,.275,.062,.012); flame(-.078,.690,.165,.036,-.030); flame(.080,.690,.180,.036,.034); im=im.resize((S,S),Image.LANCZOS); im.save('/tmp/w/at/emblem/tower.png')
if __name__=='__main__': tower()
