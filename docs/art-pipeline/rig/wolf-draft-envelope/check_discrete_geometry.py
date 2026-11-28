"""Repeat the original Wolf pilot's discrete geometry checks on the corrected FBX."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import bpy
import numpy as np

repo, scratch = [Path(value).resolve() for value in sys.argv[sys.argv.index("--") + 1:]]
probe_dir = repo / "art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe"
sys.path.insert(0, str(probe_dir))
import probe_actual_wolf as wolf

pilot = wolf.module("wolf_shared_contact", repo / wolf.REUSE)
motion = wolf.module("wolf_shared_motion", repo / wolf.PROXY)
pilot.CUT, pilot.SCALE = wolf.CUT, wolf.SCALE
pilot.CENTERS = {name: tuple(np.asarray(position) + wolf.OFFSET[:2]) for name, position in wolf.SOLES.items()}
envelope = json.loads((scratch / "motion-readback.json").read_bytes())
fbx = scratch / envelope["output_fbx"]
assert pilot.digest(fbx) == envelope["output_fbx_sha256"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx), use_anim=True, anim_offset=0.)
scene = bpy.context.scene
arm, = [item for item in scene.objects if item.type == "ARMATURE"]
body, base = [next(item for item in scene.objects if item.type == "MESH" and item.name.startswith("Wolf" + kind))
              for kind in ("Body", "Base")]
measure, _ = pilot.sample(arm, body, base, motion, collision=True)
checks = pilot.bool_checks(measure, len(arm.data.bones) == 18)
tail = wolf.tail_metrics(arm, body, base, pilot)
report = {"asset_id": "ASSET-WOLF-001", "fbx_sha256": pilot.digest(fbx),
          "draft_checks": checks, "contact_frames": 60,
          "selected_head_and_torso_bvh_pair_candidates": measure["selected_head_to_torso_overlap_candidates"],
          "tail": tail, "scope": "Original 1b five-pose region BVH/tail check. Remaining surfaces and subframe intersections are not certified."}
(scratch / "discrete-geometry-readback.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report), flush=True)
