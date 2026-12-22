"""Copies a finished group into the Unreal project, textures as high-quality JPEG (cloth keeps PNG for its cut-out): deliver.py <folder> <group>"""
import glob, json, os, shutil, sys
from PIL import Image
folder, group = sys.argv[1:]; to = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../unreal/Strand/Art/Arms'); os.makedirs(to + '/Textures', exist_ok=True)
for name in json.load(open(f'{folder}/{group}.json'))['items']:
    for f in glob.glob(f'{folder}/{name}_lod?.fbx'): shutil.copy(f, to)
shutil.copy(f'{folder}/{group}.json', to)
for f in glob.glob(f'{folder}/Textures/T_{group}_*.png' if group != 'Banners' else f'{folder}/Textures/T_*_cloth_*.png'):
    n = os.path.basename(f)
    if n.endswith('_cloth_BaseColor.png'): shutil.copy(f, f'{to}/Textures/{n}')
    else: Image.open(f).convert('RGB').save(f'{to}/Textures/{n[:-4]}.jpg', quality=93, subsampling=0)
