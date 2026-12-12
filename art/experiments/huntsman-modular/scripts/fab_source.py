"""Read the original downloaded Fab FBX files and sample their motion in world space."""

import hashlib
import json
import math
import os
from pathlib import Path
import zipfile

import bpy
import numpy as np

BASE = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((BASE / "contract/character_breakdown.json").read_text())
WORK = BASE / "work"
PACKS = {
    "motifect_combat_complete_v1_0_fbx.zip": "2160676be6019010adccf864562b0695ef29259db7001cbfa5736ca2e57101da",
    "free_animation_pack_fbx.zip": "a25901bb56189911fd2cf86cb6da373b3e9284ea729a22f9ba17803c80805a8d",
}


def extract():
    downloads = Path(os.environ.get("HUNTSMAN_FAB_DIR", Path.home() / "Downloads"))
    folder = WORK / "fab"
    folder.mkdir(parents=True, exist_ok=True)
    selected = {v["source"] for v in CONTRACT["animation_library"]["clips"].values()}
    paths = {}
    for filename, digest in PACKS.items():
        path = downloads / filename
        with path.open("rb") as src:
            if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected archive revision {filename}")
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                key = Path(member).name
                if key in selected:
                    buf = z.read(member)
                    (folder / key).write_bytes(buf)
                    paths[key] = dict(archive=filename, member=member, sha256=hashlib.sha256(buf).hexdigest())
    if paths.keys() != selected:
        raise FileNotFoundError(str(selected - paths.keys()))
    return paths


def sample_source(scene, filename):
    before = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    try:
        bpy.ops.import_scene.fbx(filepath=str(WORK / "fab" / filename), use_anim=True)
        (arm,) = [o for o in bpy.data.objects if o not in before and o.type == "ARMATURE"]
        action = arm.animation_data.action
        start, end = action.frame_range
        if end - start < 2:
            raise RuntimeError(f"No motion in {filename}")
        scene.frame_set(round(start))
        bpy.context.view_layer.update()
        names = [b.name for b in arm.data.bones]
        rest = np.array([tuple(arm.matrix_world @ b.head_local) for b in arm.data.bones])
        rot = np.array([tuple((arm.matrix_world @ b.matrix_local).to_quaternion()) for b in arm.data.bones])
        frames = np.linspace(start, end, round(end - start) + 1)
        pp, qq = [], []
        for frame in frames:
            scene.frame_set(math.floor(frame), subframe=frame - math.floor(frame))
            pp.append([tuple(arm.matrix_world @ arm.pose.bones[k].head) for k in names])
            qq.append([tuple((arm.matrix_world @ arm.pose.bones[k].matrix).to_quaternion()) for k in names])
        return dict(
            rest=rest,
            rotation=rot,
            frames=frames,
            names=np.array(names),
            positions=np.array(pp),
            quats=np.array(qq),
        )
    finally:
        for obj in set(bpy.data.objects) - before:
            bpy.data.objects.remove(obj, do_unlink=True)
        for action in set(bpy.data.actions) - actions:
            bpy.data.actions.remove(action)
        scene.render.fps = 24
        scene.render.fps_base = 1.0


def capture():
    source = extract()
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    clips = {}
    for filename, doc in source.items():
        file = WORK / "fab" / (filename + ".npz")
        if not file.is_file():
            data = sample_source(scene, filename)
            np.savez_compressed(file, **data, sha256=doc["sha256"])
        with np.load(file, allow_pickle=False) as buf:
            if str(buf["sha256"]) != doc["sha256"]:
                raise ValueError("Stale FBX sample cache")
            clips[filename] = {k: buf[k] for k in buf.files}
            doc.update(source_frames=[float(buf["frames"][0]), float(buf["frames"][-1])], bones=len(buf["names"]))
    return source, clips


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(capture()[0])
