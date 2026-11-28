"""Render the Sun's Origin melodies and the Honor Guard cue."""

import argparse
from pathlib import Path

from stage_magic_stings import main

SCORES = {
    "ODANOBUNAGA": {"notes": ("A3", "C4", "D4", "E4", "G4"), "bass": "A2",
                    "harmonics": [1, .23, .19, .07, .09], "attack": .022, "decay": 1.36},
    "TOMOEGOZEN": {"notes": ("E4", "F4", "A4", "B4", "D5"), "bass": "E2",
                  "harmonics": [1, .33, .04, .16, .05], "attack": .03, "decay": 1.01},
}
SIDEKICKS = {"ODANOBUNAGA": (("E4", "D4", "A3"), [1, .3, .11, .13])}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output, SCORES, SIDEKICKS)
