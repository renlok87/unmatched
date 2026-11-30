"""Author compact animations for the remaining rigid, playable tabletop casts."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_cobble_and_fog_casts import IDENTITY, ROOT, build, smoothstep

CASTS = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"
# Chest and neck heights, then each forearm's elbow, wrist and blend radius.
FIGURES = {
    "SherlockHolmes": (3, 29, 47, ((-8, -1, 37), (-9, -9, 41), 4), ((9, 0, 36), (11, -3, 30), 4)),
    "ThePorter": (3, 22, 38, ((-7, -2, 32), (-9, -6, 27), 3.7), ((7, 0, 30), (9, -4, 24), 3.5)),
    "Patroclus": (3, 24, 35, ((-6, -1, 27), (-9, -3, 22), 3.2), ((5, -1, 28), (7, -4, 26), 3.5)),
    "Huntsman": (4, 22, 38, ((-7, -2, 31), (-10, -4, 29), 3.7), ((8, 0, 30), (10, -3, 25), 3.5)),
    "RobinHood": (5, 28, 47, ((-10, -1, 37), (-12, -3, 30), 4), ((9, -2, 38), (14, -5, 34), 4)),
    "BloodyMary": (5, 27, 47, ((-7, 0, 34), (-10, -2, 25), 3.4), ((7, -1, 35), (5, -5, 29), 3.4)),
    "LittleRed": (6, 27, 46, ((-8, -2, 37), (-12, -6, 34), 3.5), ((7, 0, 34), (9, -4, 29), 3.5)),
    "LittleJohn": (10, 23, 38, ((-8, -2, 33), (-11, -6, 32), 3.8), ((8, 0, 31), (10, -4, 25), 3.4)),
    "Wiglaf": (10, 23, 37, ((-7, -1, 29), (-10, -4, 25), 3.6), ((7, 0, 31), (10, -4, 30), 3.6)),
    "Alice": (4, 29, 46.5, ((-8.0, -0.2, 36.5), (-11.0, -2.8, 26.5), 4.4), ((7.5, -0.5, 36.5), (12.0, -3.0, 29.0), 3.8)),
    "Bigfoot": (5, 26, 43.5, ((-11.5, 1.0, 34.0), (-14.5, -1.0, 23.0), 5.0), ((11.5, 1.0, 34.0), (14.5, -1.0, 23.0), 5.0)),
    "Faith": (17, 22, 35.5, ((-8.0, 0.0, 29.5), (-7.2, -3.5, 23.5), 3.6), ((6.8, 0.5, 29.5), (6.0, -1.0, 23.5), 3.3)),
}

# Each pose is chest pitch, yaw, roll, head pitch, head yaw, right and left forearm pitch.
# In a grounded cast the weapons seated in the base retain their supports.
POSES = {
    "SherlockHolmes": ((1, 0, 1, 1, 7, 1, 0), (6, 8, -2, 1, -5, 11, 3),
                       (-7, -4, 2, -5, 4, -5, -7), (10, 4, 3, 13, -7, -8, -6)),
    "ThePorter": ((1, 1, -1, -3, 4, 2, 0), (8, 7, 1, -1, -6, 14, -3),
                  (-6, -3, -2, -4, 6, -8, 5), (10, -6, 4, 12, 3, -10, -5)),
    "Patroclus": ((1, 2, 0, 0, 5, 2, -2), (7, 8, -2, 0, -7, 11, 2),
                  (-7, -5, 4, -4, 5, -7, -3), (10, -4, -4, 12, -5, -7, 4)),
    "Huntsman": ((1, -1, 0, 1, 5, 0, -3), (9, -7, 3, -1, 7, 0, 15),
                 (-9, 4, 2, -6, -5, 0, -9), (12, -4, 5, 13, -2, 0, -8)),
    "RobinHood": ((1, 1, 1, 2, -5, 2, 1), (5, -8, 2, -2, 6, 13, 6),
                  (-7, 3, 4, -5, -6, -9, -4), (9, 6, -4, 12, -4, -8, -4)),
    "BloodyMary": ((1, 1, -1, 2, 6, 0, -1), (6, -7, 4, -2, 5, 2, 10),
                   (-6, 4, -3, -7, -6, -9, -6), (9, -5, 3, 15, 3, -8, -6)),
    "LittleRed": ((0, 0, 0, 3, 7, 0, 0), (-5, -7, -2, -1, 8, -12, 2),
                  (-8, -4, 3, -5, 3, -7, 3), (-3, -6, 1, 16, -5, -8, -3)),
    "LittleJohn": ((0, 1, -1, -1, -6, 0, -2), (9, -7, 3, 1, 6, 0, 14),
                    (-9, 5, -3, -7, 4, 0, -9), (11, 5, -4, 14, -4, 0, -7)),
    "Wiglaf": ((2, 1, 0, -1, 6, -2, 1), (8, 8, -2, 0, -5, 13, 4),
                (-8, -4, 3, -6, 4, -10, 5), (11, -4, 4, 13, -4, -9, 4)),
    # Alice: tier2 cues — crisp gaze/sword accent, chin tuck toward collar on HitReact & DeathSettle.
    "Alice": ((1, 1, 0, -1, 5, 2, -1), (7, 7, -2, 1, -5, 11, -4),
              (-6, -4, 2, 7, 4, -6, 4), (10, -3, 2, 14, -4, -7, -4)),
    # Bigfoot: tier2 cues — shallow chest/shoulder lift in Idle, inward fold windup -> short near-side
    # shoulder/forearm advance in LungeAttack, compact chest recoil in HitReact, heavy descent in DeathSettle.
    "Bigfoot": ((-2, 0, 0, -1, 3, 1, 1), (8, 7, -2, 1, -5, 11, 2),
                (-7, -5, 2, -4, 4, -7, -4), (11, -3, 3, 13, -3, -6, -5)),
    # Faith (Angel's sidekick): agile Slayer stance, right-hand wooden stake lunge, crisp guard recoil.
    "Faith": ((1, 1, 0, -1, 5, 2, -1), (9, 9, -2, 0, -6, 14, -4),
              (-7, -5, 3, -5, 5, -8, 5), (11, -4, 3, 13, -4, -9, -5)),
}


def lock_anchors(key, point):
    # Axe and staff are welded to the base. Feather the lock into the cast hand.
    x, y, z = point
    sole_lock = 1 - smoothstep(6, 11, z)
    if key == "Huntsman":
        shaft = (-9.7 - .030 * (z - 5), -2.4 - .061 * (z - 5))
    elif key == "LittleJohn":
        shaft = (-10.0 - .035 * (z - 5), -3.1 - .105 * (z - 5))
    else:
        return sole_lock
    radius = ((x - shaft[0]) ** 2 + (y - shaft[1]) ** 2) ** .5
    return max(sole_lock, 1 - smoothstep(1.9, 4.7, radius))


def scaled(pose, scale):
    return tuple(value * scale for value in pose)


def clips_for(key, scale):
    poses = POSES[key]
    idle, attack, hit, defeat = (scaled(pose, scale) for pose in poses)
    # Red's axe tip touches the cell envelope at rest. Anticipation turns her gaze
    # toward the target before drawing the axe inward.
    windup = scaled((0, 0, 0, -4, -6, 0, 0), scale) if key == "LittleRed" else scaled(attack, -.43)
    return {
        "Idle": {15: idle, 36: scaled(idle, -.7), 56: IDENTITY},
        "LungeAttack": {3: windup, 7: attack, 10: scaled(attack, .6), 14: IDENTITY},
        "HitReact": {2: hit, 5: scaled(hit, .38), 10: IDENTITY},
        "DeathSettle": {3: scaled(hit, .5), 13: scaled(defeat, .68), 18: defeat, 21: defeat},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", choices=FIGURES, action="append")
    parser.add_argument("--scale", type=float, default=1)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not 0 < args.scale <= 1:
        parser.error("--scale must be positive and no greater than 1")
    registry = json.loads((ROOT / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json").read_text())
    cast_scale = {row["key"]: row["budgetUU"] / row["figureTopUU"] for row in registry["fighters"]}
    for key in args.only or FIGURES:
        batch, *landmarks = FIGURES[key]
        out = args.output / key
        out.mkdir(parents=True, exist_ok=True)
        build(key, out, args.render, CASTS / f"batch-{batch:02}" / "exports" / key,
              landmarks, clips_for(key, args.scale), lambda point: lock_anchors(key, point),
              radius_limit=33.6 / cast_scale.get(key, 72.0 / 45.0), samples_per_frame=2)


if __name__ == "__main__":
    main()
