# The armoury

Arms, shields, bows, horns and banners for the Merrow Wardens, the Harrow Levy and the eight playable characters. Everything is
original and made by these scripts.

| File | What it does |
|---|---|
| `forge.py` | shape tools; the same description gives the full model and four game detail levels |
| `arms.py` | one function per item; `ITEMS` lists them with their number of versions |
| `paint.py` | emblems, painted shield faces, cuts and arrow holes, banner cloth and tears |
| `finish.py`, `store.py` | surfaces, and which part of which item wears which |
| `show.py` | pictures of the full models |
| `bake.py` | game models: FBX per detail level, one shared texture set per group |
| `check.py` | pictures of the finished game models |

Run with Python 3.13 and `pip install bpy scipy pillow`. `show.py` wants a sky picture at `/tmp/hdr/sunset.exr` (from the npm
package `@pmndrs/assets` 1.7.0, `hdri/sunset.exr.js`, decoded from base64).

    python bake.py WardenArms|LevyArms|WardenShields|LevyShields|HeroArms 4096 OUT
    python bake.py Banners 1024 OUT

## How things are held

Metres. The grip is at the origin; blades, shafts and shield tops point along +y, cutting edges and shield faces along +z. In
Unreal, after import, those are +Z and +Y. Hand weapons go on `weapon_r`; shields and bows on `shield_l`. A bow's string rests at
z = -0.17. A quiver's origin meets the belt at the right hip. A horn's origin is its mouthpiece and an arrow's is its nock.
