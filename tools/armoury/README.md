# The armoury

Arms, shields, bows, horns and banners for First Tumbleton. Everything is modelled, painted and drawn by these scripts. The houses'
arms are drawn from written descriptions, not from anybody's pictures. Item names that start with `warden_` are the
finer, matching set (use them for the greens) and `levy_` the rough, mended one (rivermen and northmen).

| File | What it does |
|---|---|
| `forge.py` | shape tools; the same description gives the full model and four game detail levels |
| `arms.py` | one function per item; `ITEMS` lists them with their number of versions |
| `houses.py` | the arms of every house on any shape, and `T_HouseArms.jpg`, from which the game's banners and shields take theirs |
| `paint.py` | brush marks, cuts and arrow holes, banner stitching and tears |
| `finish.py`, `store.py` | surfaces, and which part of which item wears which |
| `show.py` | pictures of the full models |
| `bake.py` | game models: FBX per detail level, one shared texture set per group |
| `deliver.py` | tidies a finished group and puts it in `unreal/Strand/Art/Arms` |

Run with Python 3.13 and `pip install bpy scipy pillow`. `show.py` wants a sky picture at `/tmp/hdr/sunset.exr` (from the npm
package `@pmndrs/assets` 1.7.0, `hdri/sunset.exr.js`, decoded from base64).

    python bake.py WardenArms|LevyArms|WardenShields|LevyShields|HeroArms 4096 OUT
    python bake.py Banners 1024 OUT

    python houses.py --game

## What the game uses

The game takes its heraldry from here: `python houses.py --game` draws `unreal/Strand/Art/Textures/T_HouseArms.jpg`. It holds four by
four pictures: the banners of the Blacks' four houses, those of the Greens', the Blacks' heater shields and the Greens' round ones.
The order is `IN_GAME`, which must stay that of `Core/StrandHouses.h`; that file also decides which company bears which arms. Red
edges mean Blacks and green edges Greens, so that the sides can be told apart whatever the arms. Wear, mud and lost paint are added
by the materials, differently for each man.

The soldiers' weapons and the shapes of their shields come from `tools/battle`, not from here. The models of this folder are studies.
The Levy's stay in `Art/Arms` because `tools/atelier` reads them. The named heroes' weapons and the finer set can be baked again with
`bake.py` and `deliver.py` if the game gets a use for them.

## How things are held

Metres. The grip is at the origin; blades, shafts and shield tops point along +y, cutting edges and shield faces along +z. In
Unreal, after import, those are +Z and +Y. Hand weapons go on `weapon_r`; shields and bows on `shield_l`. A bow's string rests at
z = -0.17; `_rig` files hold the same bow with a shape named Draw that takes the nock to z = -0.70. A quiver's origin meets the belt at the right hip. A horn's origin is its mouthpiece and an arrow's is its nock.
