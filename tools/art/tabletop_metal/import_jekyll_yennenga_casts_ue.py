"""Import the roster clips and stings with the existing team materials."""

from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    importer = runpy.run_path(str(Path(__file__).with_name("import_cobble_and_fog_casts_ue.py")))
    importer["run"](Path(sys.argv[1]), sys.argv[2],
                    ("DrJekyll", "MrHyde", "Yennenga", "YennengaArcher"), ("YennengaArcher",))
