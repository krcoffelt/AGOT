"""Generate and verify the four civilian bodies from tools/faces/townsfolk.py.

From the AGOT-live root with Python 3 and NumPy installed, run
    python -B tools/battlefield/village_walkers.py

The default destination is unreal/Strand/Saved/Scenery/WalkerDelivery.
Use --output DIR to stage elsewhere or --check to compare existing files
without writing anything. Leave assertions enabled for validation.

Requires CastH03_cloth.smesh, CastH03_hide.smesh and wardens_archer.sanim
under unreal/Strand/Content/StrandData.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "faces"))
import townsfolk
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=townsfolk.OUT)
    parser.add_argument("--check", action="store_true", help="Compare staged bodies in memory only")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O so all mesh validation checks execute.")
    townsfolk.OUT = args.output.resolve()
    if not args.check:
        townsfolk.main()
        return
    for index, look in enumerate(townsfolk.LOOKS):
        vertices, faces = townsfolk.build(index)
        count = townsfolk.verify(vertices, faces)
        path = townsfolk.OUT / f"walker_{index}"
        staged_v, staged_f = townsfolk.read(str(path))
        if not (np.array_equal(vertices, staged_v) and np.array_equal(faces, staged_f)):
            raise SystemExit(f"{path}.smesh differs from the generated mesh")
        print(path.name, look[0], len(faces), "triangles", count, "poses matched")


if __name__ == "__main__":
    main()
