"""Import the local modular wardrobe and capture the five studio plates in a private UE 5.9 level."""

from pathlib import Path
import os
import sys
import time
import traceback

import unreal as u

S = Path(__file__).resolve().parent
sys.path[:0] = [str(S), str(S.parents[3] / ".agents/skills/character-model-polish/scripts")]
import modular_common_ue5 as mcu
import ue_content as content


def main():
    start = time.monotonic()
    mode = os.environ.get("HUNTSMAN_UE", "full")
    if not u.SystemLibrary.get_engine_version().startswith("5.9."):
        raise RuntimeError("UE 5.9 required")
    assets = content.load_assets() if mode == "render" else content.import_assets()
    if mode == "import":
        mcu.log("HUNTSMAN", "Completed isolated content import")
        return
    from ue_studio import capture

    capture(assets, start)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        raise
