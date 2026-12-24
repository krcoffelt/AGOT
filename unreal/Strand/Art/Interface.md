# Tumbleton interface

The Unreal HUD in `Source/Strand/StrandScreens.cpp` renders the interface on the game canvas. Keep the four files in `Content/Interface` together. The game loads them locally, and `Config/DefaultGame.ini` stages this directory as UFS for packaging.

## Portraits

The built-in ImageGen tool produced two 1024 × 1536 PNG files. Each contains four 512 × 768 portraits, ordered like the roster in `Core/StrandHeroes.cpp`. The HUD samples each quadrant for the selection screen, pause menu and Stone Bridge introduction.

| File | Top left | Top right | Bottom left | Bottom right |
| --- | --- | --- | --- | --- |
| [Blacks.png](../Content/Interface/Blacks.png) | Jeyne Flowers | Pate of Longtable | Ellyn Rivers | Gaemon Waters |
| [Greens.png](../Content/Interface/Greens.png) | Alys of Oldtown | Wat the Pike | Meg of Ashford | Aethan Flowers |

### Shared prompt

Create a single vertical 2:3 ratio high resolution game portrait texture atlas. Precisely TWO columns by TWO rows, four equally sized rectangular edge-to-edge panels meeting at the exact center. No lines or gutters, no borders, no lettering, no symbols or interface. Four separate cinematic oil-painted portraits for original playable adult medieval soldiers, premium gritty realistic historical RPG key art. Each quadrant is a self-contained waist-up portrait. Head fully inside frame, hair top at 12%, eyes at 33% of each panel, face close enough for distinct readable features. They turn slightly toward our left, stern determined gazes, windblown hair. Gorgeous cool silver skylight from upper left on sweaty textured skin, warm fire rim light, tiny flying sparks, painterly atmospheric smoke fading to near-black charcoal around ALL outer edges and bottom in each panel. Fine grain and expressive textured brushwork, burnished armor and period materials. Muted palette, high contrast luminous features, natural believable anatomy. Original distinct faces only. No celebrities or existing characters.

### Blacks.png prompt continuation

All four wear accents of oxblood red on blackened steel. TOP LEFT: young adult female longsword knight with dark brown plaited hair, a small cheek scar, red scarf, shining battered steel pauldrons, chainmail, sword hilt, edge of shield. TOP RIGHT: middle aged sturdy bearded male spearman, a weathered face, open kettle helm, mail coif and upright long ash spear tied with a white strip of linen. BOTTOM LEFT: adult auburn haired woman archer with freckles and a dark hood pushed back, longbow, fletched arrows over shoulder. BOTTOM RIGHT: handsome young adult male dragon rider, shoulder length ash-blond windblown hair, black scaled leather armor, rich crimson cloak, a huge pale scaled dragon's fierce eye and horns barely visible in the smoke behind him.

### Greens.png prompt continuation

All four wear accents of rich forest green with silver and dark bronze. TOP LEFT: female city guard in her thirties with olive skin, raven-black hair pulled back tight, fierce brown eyes, polished silver plate over green cloth, edge of a round shield. TOP RIGHT: stocky bald grizzled male pikeman, deep furrows, cropped grey beard, quilted dark moss gambeson with a mail collar, upright boar spear. BOTTOM LEFT: adult female archer with sandy blonde braided hair, sharp green eyes, supple dark leather armor and green shawl, longbow and quiver. BOTTOM RIGHT: tall imposing adult male dragon rider, sea-tanned skin with curly dark hair and a short beard, dark embossed bronze scale armor with a heavy anchor chain, a great copper dragon's eye and horns barely visible in the smoke behind him.

## Typography

[Marcellus Regular](https://github.com/google/fonts/tree/main/ofl/marcellus) by Brian J. Bonislawsky, DBA Astigmatic, is distributed unmodified with its [SIL Open Font License](../Content/Interface/OFL.txt). Body copy uses the engine font.

## Visual checks

Run the editor with the project file and `-game -RenderOffscreen -unattended -nosound -windowed -ForceRes -ResX=1920 -ResY=1080 -StrandThirdPerson -StrandMelee=3 -StrandSeed=948 -StrandUITest -benchmark -fps=30 -benchmarkseconds=8`. Set `-StrandMelee=4` for the on-foot view. The captures appear under `Saved/Screenshots/WindowsEditor/UI-*.png`. The combat capture previews the HUD over the frozen entry camera. The results capture previews a victory with the current simulation counters. Run `Tests/CheckDualSense.ps1` separately for simulated controller input.
