"""Lighter copies of the townspeople, for more than a few metres away. The originals have 26,000 triangles each.

  python walkers.py            half a minute; run it again whenever walker_N.smesh changes

walker_N.smesh gives walker_N_mid.smesh, from 9 m on, and walker_N_far.smesh, from 28 m on. Their heads
keep the soldiers' head_NN_mid.smesh at every distance: its few thousand triangles hold hair that falls apart with fewer.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'battle')]
import bpy
import lighter as LT
from crowd import welded
from smesh import read, write


def copy(name, to, budget, smallest, joints):
    LT.SMALLEST, LT.LINKS, LT.LEAST = smallest, 0, 4
    v, f = read(name)
    v, f = welded(*LT.lighter(v, f, budget), joints)
    write(to, v, f)
    print(to, len(f), 'triangles', len(v), 'vertices', flush=True)


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for i in range(4):
        copy(f'walker_{i}', f'walker_{i}_mid', 4200, .02, 4)
        copy(f'walker_{i}', f'walker_{i}_far', 700, .07, 2)
