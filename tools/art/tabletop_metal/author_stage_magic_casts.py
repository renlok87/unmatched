"""Author gameplay clips for the existing Wukong, Houdini and Bess cast meshes."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_cobble_and_fog_casts import IDENTITY, ROOT, build, smoothstep


CASTS = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"
SOURCES = {
    "SunWukong": ("batch-06", (29, 44.5, ((-9, -2, 34), (-11, -5, 36), 3.2),
                                       ((9, 0, 35), (11, -2, 30), 3.7))),
    "HarryHoudini": ("batch-08", (27, 47, ((-9, -6, 36), (-12, -13, 39), 4),
                                         ((7, 2, 36), (11, 1, 26), 3.7))),
    "BessHoudini": ("batch-08", (22, 35.5, ((-6, -3, 27), (-9, -6, 31), 3.7),
                                         ((5, 0, 30), (8, -1, 23), 3.2))),
}

MOTIONS = {
    "SunWukong": {
        "Idle": {16: (-1, 1, 0, 2, -5, 0, 4), 37: (1, -1, 1, -2, 5, 0, -3), 56: IDENTITY},
        "LungeAttack": {3: (-4, -6, 2, 1, 4, 0, -8), 7: (11, 9, -3, -3, -7, 0, 21),
                        10: (6, 6, -2, 0, -5, 0, 13), 14: IDENTITY},
        "HitReact": {2: (-10, 5, 3, -6, -6, 0, -10), 5: (-4, 3, 1, -3, -2, 0, -4),
                     10: IDENTITY},
        "DeathSettle": {3: (-5, 4, 3, -6, 4, 0, -4), 13: (11, -4, 5, 13, -2, 0, -8),
                        18: (16, -5, 5, 16, -2, 0, -9), 21: (16, -5, 5, 16, -2, 0, -9)},
    },
    "HarryHoudini": {
        "Idle": {16: (-2, 3, 1, 2, -5, 5, -1), 35: (2, -2, -1, -1, 6, -4, 2), 56: IDENTITY},
        "LungeAttack": {3: (-6, -9, 2, 1, 4, -6, -4), 7: (6, 12, -2, -3, -6, 7, 8),
                        10: (4, 8, -2, 0, -3, 4, 4), 14: IDENTITY},
        "HitReact": {2: (-10, -5, 4, -8, 4, -10, -8), 5: (-4, -3, 2, -3, 2, -4, -5),
                     10: IDENTITY},
        "DeathSettle": {3: (-5, 4, 3, -7, -3, -4, 1), 13: (9, -4, 4, 11, 2, -9, -4),
                        18: (12, -5, 4, 15, 2, -10, -6), 21: (12, -5, 4, 15, 2, -10, -6)},
    },
    "BessHoudini": {
        "Idle": {15: (1, 3, -1, 3, -7, 3, 0), 38: (-1, -2, 0, -1, 6, -3, 3), 56: IDENTITY},
        "LungeAttack": {3: (-5, -7, 1, 2, 6, -5, 3), 7: (9, 10, -3, -1, -7, 13, 5),
                        10: (5, 6, -2, 1, -3, 7, 3), 14: IDENTITY},
        "HitReact": {2: (-9, 4, 5, -5, -4, -8, -6), 5: (-4, 2, 2, -2, -2, -3, -3),
                     10: IDENTITY},
        "DeathSettle": {3: (-5, 4, 3, -4, -4, -3, -3), 13: (10, -5, 4, 12, 3, -6, -6),
                        18: (16, -5, 4, 14, 3, -7, -8), 21: (16, -5, 4, 14, 3, -7, -8)},
    },
}


def wukong_staff_lock(point):
    # The staff is cast into the pedestal. Keep it rigid along its full
    # height, and taper the lock over the fingers and wrist.
    x, y, z = point
    shaft_x = -10.8 - .026 * (z - 6)
    shaft_y = -5.8 + .045 * (z - 6)
    distance = ((x - shaft_x) ** 2 + (y - shaft_y) ** 2) ** .5
    return 1 - smoothstep(2.85, 5.2, distance)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--only", choices=SOURCES, action="append")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for key in args.only or SOURCES:
        batch, landmarks = SOURCES[key]
        destination = args.output / key
        destination.mkdir(parents=True, exist_ok=True)
        lock = wukong_staff_lock if key == "SunWukong" else None
        build(key, destination, args.render, CASTS / batch / "exports" / key, landmarks, MOTIONS[key],
              root_lock=lock)
