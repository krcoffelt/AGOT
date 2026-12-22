"""Copies a finished group into the Unreal project, textures as high-quality JPEG (cloth keeps PNG for its cut-out): deliver.py <folder> <group>"""
import glob, json, os, shutil, sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, maximum_filter


def mend(name, a):
    """spread the nearest baked colour over the texels no ray reached, inside the islands and all round them"""
    a = a.astype(int); empty = np.abs(a - a[0, -1]).max(2) <= 1 if name != 'Normal' else (np.abs(a - [128, 127, 255]).max(2) <= 1)
    if name == 'ORM': empty = (np.abs(a[..., 1] - 179) <= 1) & (a[..., 2] == 0)
    if empty.all() or not empty.any(): return a.astype(np.uint8)
    i, j = distance_transform_edt(empty, return_distances=False, return_indices=True); b = a[i, j]
    if name == 'ORM': b[..., 0] = a[..., 0]                              # shade is right everywhere
    return b.astype(np.uint8)
def upright(px):
    """thin feathers were sometimes hit from behind: turn those normals round and give them open shade. No crevice goes fully black, since light levels reuse it out in the open"""
    if 'Normal' not in px or 'ORM' not in px: return
    n, o = px['Normal'], px['ORM']; back = n[..., 2] < 118; n[back] = 255 - n[back]; o[back[::2, ::2], 0] = 215; o[..., 0] = np.maximum(o[..., 0], 70)
folder, group = sys.argv[1:]; to = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../unreal/Strand/Art/Arms'); os.makedirs(to + '/Textures', exist_ok=True)
for name in json.load(open(f'{folder}/{group}.json'))['items']:
    for f in glob.glob(f'{folder}/{name}_lod?.fbx') + glob.glob(f'{folder}/{name}_rig_lod?.fbx'): shutil.copy(f, to)
shutil.copy(f'{folder}/{group}.json', to)
px = {}
for f in glob.glob(f'{folder}/Textures/T_{group}_*.png' if group != 'Banners' else f'{folder}/Textures/T_*_cloth_*.png'):
    n = os.path.basename(f)[:-4]
    if n.endswith('_cloth_BaseColor'): shutil.copy(f, to + '/Textures'); continue
    a = np.asarray(Image.open(f).convert('RGB')).copy(); kind = n.split('_')[-1]; px[kind if group != 'Banners' else n] = a if group == 'Banners' or kind == 'Paint' else mend(kind, a)
upright(px)
if 'Paint' in px:                                                       # the mask is baked at half size: sharpen it from the pale ground itself, or a white line shows round every flake
    c = px['BaseColor'].astype(np.float32) / 255; soft = np.asarray(Image.fromarray(px['Paint'][..., 0]).resize(c.shape[1::-1], Image.BILINEAR), np.float32) / 255; near = maximum_filter(soft, 7); pale = np.clip((c.min(2) - .52) / .16, 0, 1); px['Paint'] = (np.maximum(soft, near * pale) * 255 + .5).astype(np.uint8)
for n, a in px.items(): Image.fromarray(a).save(f'{to}/Textures/{n if group == "Banners" else f"T_{group}_{n}"}.jpg', quality=93, subsampling=0)
