# The armoury

Arms, shields, bows, horns and banners for First Tumbleton. Everything is modelled, painted and drawn by these scripts. The houses'
arms are drawn from the words in `unreal/Strand/TEAM.md`, not from anybody's pictures. Item names that start with `warden_` are the
finer, matching set (use them for the greens) and `levy_` the rough, mended one (rivermen and northmen).

| File | What it does |
|---|---|
| `forge.py` | shape tools; the same description gives the full model and four game detail levels |
| `arms.py` | one function per item; `ITEMS` lists them with their number of versions |
| `houses.py` | the arms of every house on any shape, and the texture the game's shields pick from |
| `paint.py` | brush marks, cuts and arrow holes, banner stitching and tears |
| `finish.py`, `store.py` | surfaces, and which part of which item wears which |
| `show.py` | pictures of the full models |
| `bake.py` | game models: FBX per detail level, one shared texture set per group |
| `check.py` | pictures of the finished game models |
| `deliver.py` | tidies a finished group and puts it in `unreal/Strand/Art/Arms` |

Run with Python 3.13 and `pip install bpy scipy pillow`. `show.py` wants a sky picture at `/tmp/hdr/sunset.exr` (from the npm
package `@pmndrs/assets` 1.7.0, `hdri/sunset.exr.js`, decoded from base64).

    python bake.py WardenArms|LevyArms|WardenShields|LevyShields|HeroArms 4096 OUT
    python bake.py Banners 1024 OUT

    python houses.py --game

## Whose shield is it

Shields are baked with a pale ground. `T_<group>_Paint` says where paint survives, and the second UV channel says where on the face a
point lies: 0 to 1 across a round shield, 1 to 2 across a tall one. `M_Shields` multiplies the chosen house's arms over the ground, so
wear, dirt and cuts stay. To add or change a house, edit `ORDER` in `houses.py`, run `houses.py --game`, and keep `HOUSES` in
`strand_arms.py` in the same order. Banner cloths have a texture per house, `T_<house>_cloth_*`, from `bake.py Banners`.

## How things are held

Metres. The grip is at the origin; blades, shafts and shield tops point along +y, cutting edges and shield faces along +z. In
Unreal, after import, those are +Z and +Y. Hand weapons go on `weapon_r`; shields and bows on `shield_l`. A bow's string rests at
z = -0.17; `_rig` files hold the same bow with a shape named Draw that takes the nock to z = -0.70. A quiver's origin meets the belt at the right hip. A horn's origin is its mouthpiece and an arrow's is its nock.
