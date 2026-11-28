"""Render the Slings and Arrows melodies and companion cues."""

import argparse
from pathlib import Path

from stage_magic_stings import main

SCORES = {
    "HAMLET": {"notes": ("D4", "F4", "A4", "Bb4", "E5"), "bass": "D2",
               "harmonics": [1, .35, .08, .16, .05], "attack": .02, "decay": 1.28},
    "WILLIAMSHAKESPEARE": {"notes": ("G3", "B3", "D4", "G4", "A4"), "bass": "G2",
                           "harmonics": [1, .17, .25, .09, .08], "attack": .014, "decay": 1.36},
    "WAYWARDSISTER": {"notes": ("C4", "Eb4", "Gb4", "Bb4", "Db5"), "bass": "C2",
                      "harmonics": [1, .32, .06, .22, .13], "attack": .043, "decay": 1.23},
    "TITANIA": {"notes": ("A4", "C#5", "E5", "B5", "F#5"), "bass": "A2",
                "harmonics": [1, .1, .32, .12, .04], "attack": .028, "decay": 1.57},
}
SIDEKICKS = {
    "HAMLET": (("A4", "F4", "D4"), [1, .38, .11, .08]),
    "WILLIAMSHAKESPEARE": (("G4", "D4", "G3"), [1, .19, .25, .12]),
    "TITANIA": (("E5", "C#5", "A4"), [1, .15, .28, .08]),
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output, SCORES, SIDEKICKS)
