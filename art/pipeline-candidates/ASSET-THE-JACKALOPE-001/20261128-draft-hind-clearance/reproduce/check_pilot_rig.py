"""Run the archived Jackalope rig pilot against the independently checked revised draft."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy

if not bpy.app.background:
    raise RuntimeError("This check requires a headless Blender process")

ASSET = Path("art/pipeline-candidates/ASSET-THE-JACKALOPE-001")
PILOT = ASSET / "20261128-draft-rig-probe/probe_actual_jackalope.py"
REPAIR = ASSET / "20261128-draft-hind-clearance"
SOURCE = REPAIR / "source/the-jackalope-draft-rear-clearance.glb"


def main():
    spec = importlib.util.spec_from_file_location("archived_jackalope_pilot", PILOT.resolve())
    pilot = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(pilot)
    args = pilot.parse()
    receipt = json.loads((args.repo / REPAIR / "reports/geometry.json").read_bytes())
    if not receipt["all_gates_pass"]:
        raise ValueError("The revised draft did not pass geometry read-back")
    pilot.SOURCE = SOURCE.as_posix()
    pilot.SOURCE_SHA256 = receipt["revised"]["sha256"]
    pilot.main()
    path = args.out / "rig-probe.json"
    data = json.loads(path.read_bytes())
    source = data["source"]
    source["derived_from_tripo_task_id"] = source.pop("task_id")
    source["geometry_validation"] = (REPAIR / "reports/geometry.json").as_posix()
    data["art_gate"] = ("Four physically separate plantar outlines and a preserved continuous pedestal "
                        "were verified on the revised draft GLB. This 1b repeat uses a decimated rig sample "
                        "and an artificial cut plane to attach a rigid pedestal. Production H2, animation, "
                        "and board release remain pending.")
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
