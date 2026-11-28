"""Round-trip the existing Jabberwock motion probe with stock UM_FBX_v1."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Matrix
import numpy as np

RIG = Path("docs/art-pipeline/rig")
PROXY = RIG / "jabberwock-proxy"
EXPORT = RIG / "tabletop-creature-export-probe-2026-11-28"
MOTION = RIG / "tabletop-creature-contract-r3-review/animated-draft/export-motion.py"
PRESET = Path("blender/_tools/presets/UM_FBX_v1.json")
NAME = "SKEL_UM_TabletopWingedQuadruped"
FAMILY = "UM_TABLETOP_WINGED_QUADRUPED_24_DRAFT_v1"
CLIPS = {
    "Idle": (1, 24, "idle"),
    "LungeAttack": (25, 64, "oneshot"),
    "HitReact": (65, 88, "oneshot"),
    "DeathSettle": (89, 120, "terminal"),
}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load(path, animated):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=animated, anim_offset=0.0)
    scene = bpy.context.scene
    arm, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    mesh, = [obj for obj in scene.objects if obj.type == "MESH"]
    bones = {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}
    return scene, arm, mesh, bones


def capture(scene, arm, mesh, first, frames, transform, points, save_motion=False):
    coordinate = np.asarray(transform, dtype=np.float64)
    backs = {bone.name: (arm.matrix_world @ bone.matrix_local).inverted() for bone in arm.data.bones}
    shapes, motions, roots = [], [], []
    for offset in range(4 * (frames - 1) + 1):
        whole, quarter = divmod(offset, 4)
        scene.frame_set(first + whole, subframe=quarter / 4)
        shapes.append(points([mesh]) @ coordinate[:3, :3].T + coordinate[:3, 3])
        roots.append(tuple(transform @ (arm.matrix_world @ arm.pose.bones["root"].head)))
        if save_motion and quarter == 0:
            motions.append({bone.name: arm.matrix_world @ bone.matrix @ backs[bone.name]
                            for bone in arm.pose.bones})
    return np.asarray(shapes), np.asarray(roots), motions


def vertex_drift(shapes, indices):
    return float(np.linalg.norm(shapes[:, indices] - shapes[0, indices], axis=2).max())


def clear_pose(arm):
    arm.animation_data_clear()
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def world_bind(arm):
    return {bone.name: np.asarray(arm.matrix_world @ bone.matrix_local, dtype=np.float64)
            for bone in arm.data.bones}


def support_vertices(mesh):
    result = {}
    for side in ("L", "R"):
        group = mesh.vertex_groups[f"hind_paw.{side}"].index
        paw = [v.index for v in mesh.data.vertices if any(w.group == group for w in v.groups)]
        assert len(paw) == 8
        result[side] = paw
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(repo/p) for p in ("tools/tripo-pipeline/blender",
                                          "tools/tripo-pipeline/anim", EXPORT)]
    from candidate_build import core
    import clip_author
    import export_probe

    source = repo / PROXY / "weighted-proxy.fbx"
    if digest(source) != "316bdd07f6b231c4bf2fa547a8db8ddcf94f58fc6262bb56c593eb33f5b7f774":
        raise ValueError("The checked-in source proxy changed.")
    proxy_report = read(repo / PROXY / "probe-results.json")
    expected = proxy_report["hierarchy"]
    assert len(expected) == 24
    preset = core.load_preset(repo / PRESET)
    rotate = Matrix.Rotation(math.radians(preset["export_space_rotation_z_degrees"]), 4, "Z")
    motion = runpy.run_path(str(repo / MOTION))
    points, rekey = motion["points"], motion["rekey"]
    scene, arm, mesh, hierarchy = load(source, animated=True)
    assert hierarchy == expected
    source_first, source_last = map(round, arm.animation_data.action.frame_range)
    assert source_last - source_first == 119, arm.animation_data.action.frame_range
    assert scene.render.fps == 30
    capt = {name: capture(scene, arm, mesh, source_first + first - 1, last - first + 1,
                          rotate, points, save_motion=True)
            for name, (first, last, _) in CLIPS.items()}
    clear_pose(arm)
    scene.frame_set(source_first)
    motion["uncouple_edit_bone_endpoints"](arm)
    export_probe.move_to_export_frame(scene, arm, [mesh], rotate)
    arm.name = NAME
    body = out / "SK_TheJabberwock_DraftProxy.fbx"
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, body, [arm, mesh], arm, {"ARMATURE", "MESH"}, preset)
    finally:
        restore()
    paths = {}
    for name, (_, _, _) in CLIPS.items():
        path = out / f"AM_TheJabberwock_{name}_DraftProxy.fbx"
        rekey(scene, arm, capt[name][2], rotate)
        clip_author.export_clip(arm, [mesh], path, preset)
        paths[name] = path
    clear_pose(arm)
    motion["uncouple_edit_bone_endpoints"](arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["wing_upper.L"].parent = arm.data.edit_bones["fore_upper.L"]
    bpy.ops.object.mode_set(mode="OBJECT")
    wrong = out / "SK_TheJabberwock_WrongWingParent.fbx"
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, wrong, [arm, mesh], arm, {"ARMATURE", "MESH"}, preset)
    finally:
        restore()

    new_family = {
        "status": "draft compatibility proposal; proxy only",
        "revision": "winged-quadruped-proxy-2026-11-28",
        "strict_bones": True,
        "armature_object": {"name": NAME},
        "bones": [{"name": name, "parent": parent} for name, parent in expected.items()],
        "characters": {"TheJabberwock": {"asset_id": "ASSET-THE-JABBERWOCK-001", "weapon_bone": None}},
        "ref_pose": {"expected_facing_yaw_deg": 0, "facing_tolerance_deg": 10,
                     "root_bone_x_axis_yaw_deg": 90,
                     "facing_joint_pairs": [["fore_upper.L", "fore_upper.R"], ["hind_upper.L", "hind_upper.R"]]},
        "clip_boundaries": {"tolerance_of_height": 0.005},
    }
    write(out / "family.json", new_family)
    _, rest_arm, rest_mesh, rest_bones = load(body, animated=False)
    assert rest_arm.name == NAME and rest_bones == expected
    bind_reference = world_bind(rest_arm)
    weights = [[group.weight for group in vertex.groups if group.weight > 1e-6]
               for vertex in rest_mesh.data.vertices]
    max_weight_error = max(abs(sum(row) - 1) for row in weights)
    max_influences = max(map(len, weights))
    rest_error = float(np.linalg.norm(100 * points([rest_mesh]) - capt["Idle"][0][0], axis=1).max())
    assert weights and all(weights) and max_weight_error < 1e-5 and max_influences <= 4
    assert rest_error < 0.05
    results = {}
    for name, path in paths.items():
        scene, arm, mesh, hierarchy = load(path, animated=True)
        assert hierarchy == expected
        clip_bind = world_bind(arm)
        bind_error = max(float(np.max(np.abs(clip_bind[key] - reference)))
                         for key, reference in bind_reference.items())
        assert bind_error < 1e-5, (name, bind_error)
        first, last = map(round, arm.animation_data.action.frame_range)
        expect_first, expect_last, role = CLIPS[name]
        assert last - first == expect_last - expect_first and scene.render.fps == 30
        shapes, roots, _ = capture(scene, arm, mesh, first, last - first + 1, Matrix.Scale(100.0, 4), points)
        original = capt[name][0]
        radius = float(np.linalg.norm(shapes[:,:,:2],axis=2).max())
        root_delta = float(np.linalg.norm(roots - roots[0],axis=1).max())
        support = support_vertices(mesh)
        soles = {side: [index for index in indices if shapes[0,index,2] <= shapes[0,indices,2].min() + 1e-3]
                 for side,indices in support.items()}
        assert all(len(indices)==4 for indices in soles.values())
        support_drift = {side: vertex_drift(shapes, indices) for side,indices in soles.items()}
        max_vertex_delta = float(np.linalg.norm(shapes - original, axis=2).max())
        tail_hold = float(np.linalg.norm(shapes[-53:] - shapes[-53],axis=2).max()) if role=="terminal" else None
        assert radius <= 33.6 and root_delta < 0.001 and max(support_drift.values()) < 0.05
        assert max_vertex_delta < 0.05 and (tail_hold is None or tail_hold < 0.05), (name, max_vertex_delta, tail_hold)
        results[name] = {"file":path.name, "sha256":digest(path), "frames":last-first+1, "fps":30, "role":role,
                         "duration":(last-first)/30, "subframeSamples":len(shapes), "radiusUU":radius,
                         "maxRootDriftUU":root_delta, "maxHindSoleDriftUU":support_drift,
                         "maxVertexDeltaVersusSourceUU":max_vertex_delta,"terminalHoldDriftUU":tail_hold,
                         "maxBindMatrixElementDelta":bind_error}
        print(name, results[name], flush=True)
    result = {"schema":"unmatched.jabberwock-proxy-um-fbx/1", "productionEligible":False,
              "family":FAMILY,"source":source.relative_to(repo).as_posix(),"sourceSha256":digest(source),
              "preset":PRESET.as_posix(),"presetSha256":digest(repo/PRESET),"blender":bpy.app.version_string,
              "mesh":{"file":body.name,"sha256":digest(body),"vertices":len(weights),"maxBoneInfluences":max_influences,
                      "maxWeightSumError":max_weight_error,"maxRestVertexDeltaUU":rest_error},
              "negative":{"file":wrong.name,"sha256":digest(wrong)},
              "clips":results}
    write(out/"export-readback.json",result)


if __name__ == "__main__":
    main()
