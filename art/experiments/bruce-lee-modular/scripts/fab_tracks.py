"""Read articulated motion from the local copies of the two original Fab distributions."""

import os
from pathlib import Path
from zipfile import ZipFile
import bpy
import numpy as np
from mathutils import Matrix, Vector
from studio import SPEC, WORK, check, digest, write_json

LIB = SPEC["animation_library"]
PAIRS = {
    "clavicle": "Shoulder",
    "upperarm": "Arm",
    "lowerarm": "ForeArm",
    "hand": "Hand",
    "thigh": "Leg",
    "calf": "Shin",
    "foot": "Foot",
    "ball": "ToeBase",
}
BONES = {k + "_" + s: p + v for s, p in (("l", "Left"), ("r", "Right")) for k, v in PAIRS.items()}
BONES.update(
    {"spine_01": "Spine1", "spine_03": "Spine2", "spine_05": "Chest", "neck_01": "Neck1", "head": "Head"}
)


def read_source(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True)
    (arm,) = [o for o in scene.objects if o.type == "ARMATURE"]
    action = arm.animation_data.action
    start, end = action.frame_range
    names = {key: key if key in arm.pose.bones else value for key, value in BONES.items()}
    check(all(v in arm.pose.bones for v in names.values()), "Unknown Fab skeleton")
    tracks = {k: [] for k in names}
    times = np.linspace(start, end, round(end - start) + 1)
    scene.frame_set(round(start))

    def measure():
        ev = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return {k: ev.matrix_world @ ev.pose.bones[n].head for k, n in names.items()}

    # The two archives have different rest orientations. Measure lateral in the first actual frame.
    first = measure()
    x = first["upperarm_l"] - first["upperarm_r"]
    x.z = 0
    x.normalize()
    z = Vector((0, 0, 1))
    reference = Matrix((x, z.cross(x), z))
    length = (first["upperarm_l"] - first["lowerarm_l"]).length
    for t in times:
        scene.frame_set(int(t), subframe=float(t - int(t)))
        pose = measure()
        for k, p in pose.items():
            tracks[k].append(tuple((reference @ (p - first["spine_01"])) / length))
    points = {k: np.asarray(v, np.float64) for k, v in tracks.items()}
    check(np.isfinite(np.stack(list(points.values()))).all(), "Invalid source transforms")
    check(np.ptp(points["hand_r"], axis=0).max() > 0.012, "Static Fab source")
    print("Track", path.name, len(times), flush=True)
    return points, {
        "action": action.name,
        "source_frames": [float(start), float(end)],
        "sample_fps": scene.render.fps,
        "mapped": names,
    }


def sources():
    downloads = Path(os.environ.get("BRUCE_FAB_DIR", Path.home() / "Downloads"))
    tmp = WORK / "fab"
    tmp.mkdir(exist_ok=True)
    raw = {}
    for name in LIB["archives"]:
        path = downloads / name
        with ZipFile(path) as z:
            for member in z.namelist():
                short = Path(member).name
                if short not in [v["source"] for v in LIB["clips"].values()]:
                    continue
                target = tmp / short
                target.write_bytes(z.read(member))
                raw[short] = (target, name, digest(path))
    tracks, record = {}, {}
    for key, spec in LIB["clips"].items():
        path, archive, sha = raw[spec["source"]]
        data, meta = read_source(path)
        tracks[key] = data
        record[key] = {
            **meta,
            "archive": archive,
            "archive_sha256": sha,
            "source": path.name,
            "fbx_sha256": digest(path),
            "target_frames": spec["frames"],
        }
    write_json(WORK / "fab_sources.json", record)
    return tracks
