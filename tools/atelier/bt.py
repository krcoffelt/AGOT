from armor2 import *; from head import FACE
reset(); pose(); k=Full(FACE); k.legs(); k.boots(); k.ground(); k.flush(); h,st,rt,L=LOOK['day']; world(h,st,rt); [area(*q) for q in L]; camera((.55,-1.15,.38),(.0,-.02,.17),62); shoot('anim/bt.jpg',760,560,20)
