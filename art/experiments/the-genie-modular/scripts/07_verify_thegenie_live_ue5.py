"""Cold UE 5.9 -NullRHI validation. No rendering or package writes here."""

import hashlib
import json
import re
import struct
import sys
import traceback
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thegenie_contract as pc

EXP_ROOT = pc.BASE
CONTENT_ROOT = pc.ROOT / "unreal/Unmatched/Content"
JSON_PATH = pc.REGISTRY
SOCKETS_JSON_PATH = pc.BASE / "export/fbx/sockets_ue5.json"
OUT_QA_PATH = pc.WORK / "ue5_qa_audit.json"
RENDER_DIR = pc.BASE / "renders"
EXPECTED_RENDERS = pc.RENDERS


def _assert_zero_cross_hero(path):
    assert path.startswith(pc.UE + "/") and ".." not in path, path


def _uasset_on_disk(obj_path: str) -> bool:
    rel = obj_path.split(".")[0]
    if not rel.startswith("/Game/"):
        return False
    return (CONTENT_ROOT / (rel[len("/Game/") :] + ".uasset")).is_file()


def _check_sk_lod0_lock(sk_sub, sk: u.SkeletalMesh, label: str) -> int:
    assert sk_sub is not None and hasattr(sk_sub, "get_lod_count")
    lod_count = int(sk_sub.get_lod_count(sk))
    assert lod_count == 1, f"LOD0-lock violated on SK {label}: expected 1 LOD, found {lod_count}"
    return lod_count


def _check_sm_lod0_lock(sm_sub, sm: u.StaticMesh, label: str) -> int:
    assert sm_sub is not None and hasattr(sm_sub, "get_lod_count")
    lod_count = int(sm_sub.get_lod_count(sm))
    assert lod_count == 1, f"LOD0-lock violated on SM {label}: expected 1 LOD, found {lod_count}"
    return lod_count


def _png_dimensions(p: Path):
    data = p.read_bytes()
    assert len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {p}"
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h), len(data)


def _read_notify_trigger_time_strict(seq: u.AnimSequenceBase, n: u.AnimNotifyEvent) -> float:
    if hasattr(u.AnimationLibrary, "get_animation_notify_event_trigger_time"):
        return round(float(u.AnimationLibrary.get_animation_notify_event_trigger_time(n)), 4)
    if hasattr(n, "export_text"):
        txt = str(n.export_text())
        for pat in (
            r"LinkValue\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"TriggerTime\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"SegmentBeginTime\s*=\s*([0-9]+(?:\.[0-9]+)?)",
        ):
            m = re.search(pat, txt)
            if m:
                return round(float(m.group(1)), 4)
    for attr in ("trigger_time", "link_value", "time"):
        try:
            val = n.get_editor_property(attr)
            if val is not None:
                return round(float(val), 4)
        except Exception:
            pass
    if hasattr(seq, "export_text"):
        stxt = str(seq.export_text())
        m = re.search(
            r"NotifyName\s*=\s*\"?Contact\"?[^)\n]*?(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            stxt,
        )
        if not m:
            m = re.search(
                r"(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)[^)\n]*?NotifyName\s*=\s*\"?Contact\"?",
                stxt,
            )
        if m:
            return round(float(m.group(1)), 4)
    raise AssertionError(f"Could not read real trigger time for Contact notify on {seq.get_name()}")


def _verify_live_sockets(body_sk: u.SkeletalMesh) -> dict:
    assert SOCKETS_JSON_PATH.is_file(), f"Missing sockets spec: {SOCKETS_JSON_PATH}"
    sock_specs = json.loads(SOCKETS_JSON_PATH.read_text(encoding="utf-8"))
    probe = u.EditorLevelLibrary.spawn_actor_from_class(
        u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    assert probe is not None
    try:
        smc = probe.skeletal_mesh_component
        smc.set_skeletal_mesh_asset(body_sk)
        p_head = smc.get_socket_location(u.Name("head"))
        p_eye_l = smc.get_socket_location(u.Name("eye_l"))
        p_eye_r = smc.get_socket_location(u.Name("eye_r"))
        p_eye_mid = (p_eye_l + p_eye_r) * 0.5
        fwd_axis = u.Vector(p_eye_mid.x - p_head.x, p_eye_mid.y - p_head.y, 0.0).normal()
        left_axis = u.Vector(p_eye_l.x - p_eye_r.x, p_eye_l.y - p_eye_r.y, 0.0).normal()

        assert fwd_axis.x > 0.9999 and abs(fwd_axis.y) < 0.005, fwd_axis
        results = {}
        max_err = 0.0
        for sname, spec in sock_specs.items():
            sock_obj = body_sk.find_socket(sname)
            assert sock_obj is not None, f"Missing USkeletalMeshSocket '{sname}' on SK_TheGenie_Body"
            bx, by, bz = spec["world_rest_pos_m"]
            ue_expected = fwd_axis * (-by * 100.0) + left_axis * (bx * 100.0) + u.Vector(0.0, 0.0, bz * 100.0)
            actual_xf = smc.get_socket_transform(u.Name(sname), u.RelativeTransformSpace.RTS_COMPONENT)
            err_cm = float((actual_xf.translation - ue_expected).length())
            assert err_cm <= 0.05, f"Live socket '{sname}' readback error {err_cm:.4f} cm > 0.05 cm"
            results[sname] = {
                "parent_bone": str(sock_obj.get_editor_property("bone_name")),
                "live_readback_error_cm": round(err_cm, 4),
            }
            max_err = max(max_err, err_cm)
        assert all(data["parent_bone"] == sock_specs[name]["parent_bone"] for name, data in results.items())
        return {"sockets": results, "max_error_cm": round(max_err, 4)}
    finally:
        probe.destroy_actor()


def _verify_animation_samples(mesh, mod, frame_counts):
    """Check the actual UE animation curves against the grounded Blender poses."""
    import math

    source = (pc.WORK / "pose_reference_cm.dat").read_bytes()
    trace = json.loads(source)
    names = trace["joints"]
    assert len(set(names)) == len(names) == 69
    pose_lib = u.AnimPoseExtensions
    ws = u.AnimPoseSpaces.WORLD
    options = u.AnimPoseEvaluationOptions()
    options.set_editor_property("optional_skeletal_mesh", mesh)
    options.set_editor_property("should_retarget", False)
    options.set_editor_property("extract_root_motion", False)
    options.set_editor_property("incorporate_root_motion_into_pose", True)
    rest = pose_lib.get_reference_pose(mesh.get_editor_property("skeleton"))
    left_y = pose_lib.get_ref_bone_pose(rest, "eye_l", ws).translation.y
    right_y = pose_lib.get_ref_bone_pose(rest, "eye_r", ws).translation.y
    assert abs(left_y - right_y) > 5.0
    # The import is +X forward. Use the rest skeleton to distinguish handedness.
    sign = 1 if left_y > right_y else -1
    results = {}
    for clip, path in mod["clips"].items():
        sequence = u.load_asset(path)
        samples = trace["clips"]["WalkCycle" if clip == "Walk" else clip]
        assert len(samples) == frame_counts[clip] + 1
        worst = (-1.0, None, None)
        hands, feet, forward, start = 0.0, 0.0, [], {}
        loop_delta = 0.0
        for frame, expected in enumerate(samples):
            assert len(expected) == len(names)
            pose = pose_lib.get_anim_pose_at_frame(sequence, frame, options)
            assert set(map(str, pose_lib.get_bone_names(pose))) == set(names)
            for joint, (bx, by, bz) in zip(names, expected):
                point = pose_lib.get_bone_pose(pose, joint, ws).translation
                distance = math.dist((point.x, point.y, point.z), (-by, sign * bx, bz))
                assert math.isfinite(distance), (clip, joint, frame)
                if distance > worst[0]:
                    worst = (distance, joint, frame)
                if joint in ("hand_l", "hand_r"):
                    hands = max(hands, distance)
                if joint in ("foot_l", "foot_r", "ball_l", "ball_r"):
                    feet = max(feet, distance)
                if joint == "hand_l":
                    forward.append(point.x)
                if frame == 0:
                    start[joint] = point
                elif frame == len(samples) - 1:
                    loop_delta = max(loop_delta, (point - start[joint]).length())
        peak = max(range(len(forward)), key=forward.__getitem__)
        if clip == "LungeAttack":
            assert peak == mod["lungeContactFrame"] == 7, (clip, peak)
        row = dict(
            samples=len(samples),
            joint_count=len(names),
            max_error_cm=round(worst[0], 6),
            joint=worst[1],
            frame=worst[2],
            max_wrist_error_cm=round(hands, 6),
            max_foot_error_cm=round(feet, 6),
        )
        if clip == "LungeAttack":
            row["peak_forward_frame"] = peak
        if clip in ("Idle", "Walk"):
            row["loop_max_position_error_cm"] = round(loop_delta, 6)
            assert loop_delta < 0.05, (clip, loop_delta)
        u.log(f"[THEGENIE_MOTION] {clip} {row}")
        assert worst[0] < 0.12 and feet < 0.05 and hands < 0.05, (clip, row)
        results[clip] = row
    return dict(
        sha256=hashlib.sha256(source).hexdigest(),
        clips=results,
        samples=sum(c["samples"] for c in results.values()),
        axis_left_y=sign,
    )


def _verify_master_material_cpd(master_mat: u.Material) -> dict:
    scalar_names = {str(n) for n in u.MaterialEditingLibrary.get_scalar_parameter_names(master_mat)}
    for req in (
        "CPD_HitTint",
        "CPD_Dissolve",
        "CPD_DissolveStyle",
        "AlphaMaskWeight",
        "ForceInvisible",
        "EyeCorneaMode",
        "HitTintWeight",
        "DissolveWeight",
    ):
        assert req in scalar_names, f"Missing required scalar parameter '{req}' on {master_mat.get_name()}"
    n_expr = int(u.MaterialEditingLibrary.get_num_material_expressions(master_mat))
    assert n_expr >= 30, f"M_TheGeniePBR_V2 unexpectedly sparse ({n_expr} expressions)"

    t3d_path = EXP_ROOT / "work" / "_tmp_verify_M_TheGeniePBR_V2.t3d"
    task = u.AssetExportTask()
    task.object = master_mat
    task.filename = str(t3d_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    assert ok and t3d_path.is_file(), f"Failed exporting M_TheGeniePBR_V2 to .t3d: {t3d_path}"
    try:
        raw_t3d = t3d_path.read_bytes()
        t3d = (
            raw_t3d.decode("utf-16")
            if raw_t3d.startswith((b"\xff\xfe", b"\xfe\xff"))
            else raw_t3d.decode("utf-8", errors="replace")
        )
    finally:
        t3d_path.unlink(missing_ok=True)

    assert "UM_Modular_CombatCPD" in t3d and "MaterialExpressionCustom" in t3d
    cpd_indices = {}
    for blk in re.split(r"(?m)^\s*Begin Object\b", t3d):
        if "MaterialExpressionScalarParameter" not in blk[:220]:
            continue
        pm = re.search(r'ParameterName="(CPD_(?:HitTint|DissolveStyle|Dissolve))"', blk)
        if not pm:
            continue
        end_i = blk.find("End Object")
        body = blk[:end_i] if end_i != -1 else blk
        assert "bUseCustomPrimitiveData=True" in body
        im = re.search(r"PrimitiveDataIndex=(\d+)", body)
        assert im is not None
        cpd_indices[pm.group(1)] = int(im.group(1))

    expected = {"CPD_HitTint": 12, "CPD_Dissolve": 13, "CPD_DissolveStyle": 14}
    assert cpd_indices == expected, f"M_TheGeniePBR_V2 .t3d CPD mismatch: {cpd_indices}"
    return {"expression_count": n_expr, "cpd_indices": cpd_indices, "verified_by_graph": True}


def _verify_live_skin_and_cpd_runtime(body_sk, parts_map, ped_sm, mod: dict) -> dict:
    spawned = []
    try:
        a_body = u.EditorLevelLibrary.spawn_actor_from_class(
            u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        a_body.skeletal_mesh_component.set_skeletal_mesh_asset(body_sk)
        spawned.append(a_body)
        comp_by_key = {"Body": a_body.skeletal_mesh_component}
        for pid, psk in parts_map.items():
            pa = u.EditorLevelLibrary.spawn_actor_from_class(
                u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
            )
            pa.skeletal_mesh_component.set_skeletal_mesh_asset(psk)
            spawned.append(pa)
            comp_by_key[pid] = pa.skeletal_mesh_component
        a_ped = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        a_ped.static_mesh_component.set_static_mesh(ped_sm)
        spawned.append(a_ped)
        comp_by_key["Pedestal"] = a_ped.static_mesh_component

        smc = comp_by_key["Body"]
        count = smc.get_num_bones()
        assert count == 69 and str(smc.get_bone_name(0)) == "root", count
        for item in mod["props"]:
            actor = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), u.Rotator())
            spawned.append(actor)
            comp = actor.static_mesh_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_static_mesh(u.load_asset(item["meshPath"]))
            actor.attach_to_component(
                smc,
                u.Name(item["socketName"]),
                u.AttachmentRule.SNAP_TO_TARGET,
                u.AttachmentRule.SNAP_TO_TARGET,
                u.AttachmentRule.KEEP_WORLD,
                False,
            )
            assert (
                actor.get_actor_location() - smc.get_socket_location(u.Name(item["socketName"]))
            ).length() <= 0.05
            comp_by_key[item["id"]] = comp
        skin_results = {}
        for sk_cfg in mod["skins"]:
            hidden_parts = set(sk_cfg.get("hiddenParts", []))
            applied_slots = 0
            for owner_k, mi_paths in sk_cfg["materials"].items():
                comp = comp_by_key.get(owner_k)
                assert comp is not None, f"Unknown component '{owner_k}' in skin {sk_cfg['id']}"
                expected_slots = int(comp.get_num_materials())
                assert (
                    len(mi_paths) == expected_slots
                ), f"Skin {sk_cfg['id']} {owner_k}: {len(mi_paths)} != {expected_slots}"
                for idx, mp in enumerate(mi_paths):
                    mi = u.load_asset(mp)
                    assert mi is not None
                    comp.set_material(idx, mi)
                    assert comp.get_material(idx) == mi
                    applied_slots += 1
            for pid in parts_map:
                comp_by_key[pid].set_visibility(pid not in hidden_parts)
                assert bool(comp_by_key[pid].get_editor_property("visible")) == (pid not in hidden_parts)
            for comp in comp_by_key.values():
                comp.set_custom_primitive_data_float(12, 1.0)
                comp.set_custom_primitive_data_float(13, 0.27)
                comp.set_custom_primitive_data_float(14, 1.0)
                comp.set_custom_primitive_data_float(12, 0.0)
                comp.set_custom_primitive_data_float(13, 0.0)
                comp.set_custom_primitive_data_float(14, 0.0)
            skin_results[sk_cfg["id"]] = {
                "slots_bound": applied_slots,
                "visible_parts": len(parts_map) - len(hidden_parts),
                "visible_props": len(mod["props"]),
            }
        return {"bone_count": count, "skins_tested": skin_results, "cpd_12_13_14_written": True}
    finally:
        for a in spawned:
            if a is not None:
                a.destroy_actor()


def _verify_git_protected_files():
    original = json.loads((pc.WORK / "protected_before.json").read_text())
    assert len(original) >= 3
    actual = {p: hashlib.sha256((pc.ROOT / p).read_bytes()).hexdigest() for p in original}
    assert original == actual, (original, actual)
    return {"protected_clean": True, "checked": actual}


def main():
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    unit = next(f for f in data["fighters"] if f["key"] == "TheGenie")
    mod = unit["modular"]
    assert mod["enabled"] is True

    fig_top = float(mod["figureTopUU"])
    bnd_top = float(mod["boundsTopUU"])
    budget_uu = float(unit["budgetUU"])
    mod_scale = budget_uu / fig_top
    assert 221.0 <= fig_top <= 252.0, f"figureTopUU out of range: {fig_top}"
    assert abs(fig_top - bnd_top) <= 0.1, f"figureTopUU vs boundsTopUU mismatch: {fig_top} vs {bnd_top}"
    assert 0.34 <= mod_scale <= 0.4, f"ModularScale out of range: {mod_scale}"
    assert int(mod["lungeContactFrame"]) == 7

    # Stage 07 certifies the original studio. Registration is separate and
    # stage 10 validates every mesh in the actual gameplay block.
    assert mod in (pc.block(), pc.board_block())
    mod = pc.block()
    assert abs(mod_scale * fig_top - 87.999) < 0.001
    board = json.loads((pc.WORK / "marmoreal_board_audit.json").read_text())
    assert board["status"] == "OK" and board["camera_deg"] == 55 and not board["saved_s08_arena"]
    assert board["map_sha256_before"] == board["map_sha256_after"]
    assert abs(board["board_scale"] - mod_scale) < 0.00001
    assert board["level"] in ("/Game/S08/S08Arena", "/Game/S08/Maps/S08Arena")
    assert board["world"].split(".")[0] == board["level"]
    import_report = json.loads((pc.WORK / "ue5_import_audit.json").read_text())
    assert abs(import_report["fwd_yaw"]) <= 0.25
    assert import_report["status"] == "OK" and import_report["engine"].startswith("5.9.")
    assert import_report["hero"] == "TheGenie" and import_report["max_socket_readback_error_cm"] <= 0.05
    all_refs = []

    def _track(p: str):
        all_refs.append(p)
        _assert_zero_cross_hero(p)
        assert _uasset_on_disk(p), f"Missing .uasset on disk: {p}"

    _track(mod["bodyMeshPath"])
    body_sk = u.load_asset(mod["bodyMeshPath"])
    assert isinstance(body_sk, u.SkeletalMesh)
    skel = body_sk.get_editor_property("skeleton")
    assert skel is not None
    lod_audit = {"SK_Body": _check_sk_lod0_lock(sk_sub, body_sk, "SK_TheGenie_Body")}

    assert body_sk.find_socket("Socket_Lamp") is not None
    live_sockets = _verify_live_sockets(body_sk)

    _track(mod["pedestalMeshPath"])
    ped_sm = u.load_asset(mod["pedestalMeshPath"])
    assert isinstance(ped_sm, u.StaticMesh)
    lod_audit["SM_Pedestal"] = _check_sm_lod0_lock(sm_sub, ped_sm, "SM_TheGenie_Pedestal")
    ped_bb = ped_sm.get_bounding_box()
    ped_min_z, ped_max_z = round(float(ped_bb.min.z), 3), round(float(ped_bb.max.z), 3)
    assert ped_min_z >= -0.05 and ped_max_z >= 20.5, f"Pedestal Z invalid: [{ped_min_z}, {ped_max_z}] cm"

    assert abs(ped_max_z - 21) < 0.05 and abs(ped_min_z) < 0.05
    prop_uv_counts = {}
    for item in mod["props"]:
        _track(item["meshPath"])
        mesh = u.load_asset(item["meshPath"])
        assert isinstance(mesh, u.StaticMesh)
        lod_audit["SM_" + item["id"]] = _check_sm_lod0_lock(sm_sub, mesh, item["id"])
        prop_uv_counts[item["id"]] = int(sm_sub.get_num_uv_channels(mesh, 0))
        assert prop_uv_counts[item["id"]] >= 3 and mesh.get_name() in pc.BLEND["relief"]
        assert body_sk.find_socket(item["socketName"]) is not None
        for idx, slot in enumerate(mesh.get_editor_property("static_materials")):
            assert str(slot.get_editor_property("material_slot_name")) == pc.slot_ids(item["id"], 0)[idx]
    fx_slots = {}
    for suffix in ("Pulse", "Ash"):
        path = pc.MESHES + "/SM_TheGenie_" + suffix
        _track(path)
        mesh = u.load_asset(path)
        lod_audit["SM_" + suffix] = _check_sm_lod0_lock(sm_sub, mesh, suffix)
        slots = sorted(
            str(slot.get_editor_property("material_slot_name"))
            for slot in mesh.get_editor_property("static_materials")
        )
        assert slots == (["Aura", "Pulse"] if suffix == "Pulse" else ["Ash"]), slots
        for slot_name in slots:
            material = pc.UE + "/Materials/M_TheGenie_" + slot_name
            _track(material)
            shader = u.load_asset(material)
            assert shader.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_UNLIT
            if slot_name == "Aura":
                assert shader.get_editor_property("blend_mode") == u.BlendMode.BLEND_ADDITIVE
        fx_slots[suffix] = slots
    parts_ok, parts_map = [], {}
    knot_max_z = None
    for p in mod["parts"]:
        _track(p["meshPath"])
        sk = u.load_asset(p["meshPath"])
        assert isinstance(sk, u.SkeletalMesh) and sk.get_editor_property("skeleton") == skel
        lod_audit[f"SK_{p['id']}"] = _check_sk_lod0_lock(sk_sub, sk, p["id"])
        if p["id"] == "Topknot":
            bsb = sk.get_imported_bounds()
            knot_max_z = round(float(bsb.origin.z + bsb.box_extent.z), 2)
            assert (
                abs(knot_max_z - bnd_top) <= 3.5
            ), f"Live Topknot max_z={knot_max_z} vs boundsTopUU={bnd_top}"
        parts_map[p["id"]] = sk
        parts_ok.append(p["id"])

    # Measure the actual LOD0 assets referenced by the fighter. The FBX importer
    # can drop subpixel triangles at the very ends of individual strands.
    sys.path.insert(0, str(pc.ROOT / "tools/art/acceptance"))
    import metahuman_budget

    game_meshes = {"Body": mod["bodyMeshPath"], "Pedestal": mod["pedestalMeshPath"]}
    for item in mod["parts"] + mod["props"]:
        assert item["id"] not in game_meshes
        game_meshes[item["id"]] = item["meshPath"]
    counts = {}
    for module in pc.SPEC["modules"]:
        key = module["id"]
        path = game_meshes[key]
        assert path == pc.MESHES + "/" + module["mesh"]
        obj = u.load_asset(path)
        if isinstance(obj, u.SkeletalMesh):
            data = u.EditorAssetLibrary.find_asset_data(path)
            assert data.is_valid()
            tag = data.get_tag_value("Triangles")
            assert tag is not None and str(tag).isnumeric(), (path, tag)
            count = int(tag)
        else:
            assert isinstance(obj, u.StaticMesh)
            count = int(obj.get_num_triangles(0))
        counts[key] = dict(triangles=count, path=path)
    assert set(counts) == set(game_meshes)
    measured = metahuman_budget.evaluate({**pc.SPEC, "skins": mod["skins"]}, counts)
    u.log(f"[THEGENIE_BUDGET] {measured}")
    clips_ok, frame_counts = {}, {}
    for cname, cpath in mod["clips"].items():
        _track(cpath)
        seq = u.load_asset(cpath)
        assert isinstance(seq, u.AnimSequenceBase) and seq.get_editor_property("skeleton") == skel
        clips_ok[cname] = round(float(seq.get_play_length()), 4)

        spec = pc.SPEC["animation_library"]["clips"]["WalkCycle" if cname == "Walk" else cname]
        frames = int(u.AnimationLibrary.get_num_frames(seq))
        assert frames == spec["frames"], (cname, frames, spec)
        assert abs(float(seq.get_play_length()) * 24 - frames) < 0.001, (cname, clips_ok[cname])
        frame_counts[cname] = frames
    assert (
        abs(clips_ok["Idle"] - (60 / 24)) <= 0.005
    ), f"Idle play length off from (60/24)s: {clips_ok['Idle']}"

    motion = _verify_animation_samples(body_sk, mod, frame_counts)
    lunge_seq = u.load_asset(mod["clips"]["LungeAttack"])
    notifies = u.AnimationLibrary.get_animation_notify_events(lunge_seq)
    contact_times = [
        _read_notify_trigger_time_strict(lunge_seq, n) for n in notifies if "Contact" in str(n.notify_name)
    ]
    assert len(contact_times) == 1, "Missing Contact notify on Anim_TheGenie_LungeAttack"
    assert abs(contact_times[0] - 7 / 24) < 0.0001, contact_times
    (notify,) = [n for n in notifies if str(n.notify_name) == "Contact"]
    notify_object = notify.get_editor_property("notify")
    assert isinstance(notify_object, u.S08ContactAnimNotify), notify_object
    notify_class = notify_object.get_class().get_name()

    master_path = "/Game/Experiments/TheGenieModular/Materials/M_TheGeniePBR_V2"
    skin_master_path = "/Game/Experiments/TheGenieModular/Materials/M_TheGenieSkin_SSS"
    assert _uasset_on_disk(master_path) and _uasset_on_disk(skin_master_path)
    master_mat = u.load_asset(master_path)
    skin_master_mat = u.load_asset(skin_master_path)
    cpd_audit = _verify_master_material_cpd(master_mat)

    assert (
        skin_master_mat.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE
    )
    profile = skin_master_mat.get_editor_property("subsurface_profile")
    assert profile.get_path_name().split(".")[0] == pc.UE + "/Materials/SSP_TheGenie_Skin"
    assert profile.get_editor_property("settings").get_editor_property("enable_burley")
    eye = u.load_asset(pc.MIS + "/MI_TheGenie_Eye_Shared")
    assert u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(eye, "ShadowLift") == 0
    cpd_audit_skin = _verify_master_material_cpd(skin_master_mat)
    allowed_masters = {master_mat, skin_master_mat}
    source = pc.BASE / "contract/metahuman_export"
    mh = json.loads((source / "metahuman_export_report.json").read_bytes())
    assert mh["project"] == "TempTheGenieMH.uproject" and mh["engine"].startswith("5.9.")
    pores = mh["native_dermis_4k"]
    assert set(pores) == {"MF_Skin_ScalableNormals", "MF_skin_microSkinDetails"}
    for label, entry in pores.items():
        assert entry["src"].startswith("/MetaHumanCharacter/Lookdev_UHM/Skin/Material_Functions/")
        path = source / "textures" / (label + "_4K.png")
        assert _png_dimensions(path)[:2] == (4096, 4096)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
    skin_maps = {}
    for slot in ("Head", "Body"):
        mi = u.load_asset(pc.MIS + "/MI_TheGenie_" + slot + "_Shared")
        assert mi.get_editor_property("parent") == skin_master_mat
        t = u.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mi, "NormalTex")
        assert t.get_name() == f"T_TheGenie_{slot}_Normal_DX"
        assert (t.blueprint_get_size_x(), t.blueprint_get_size_y()) == (4096, 4096)
        assert t.get_editor_property("never_stream")
        skin_maps[slot] = t.get_path_name()
    for slot in ("Hair", "Brows"):
        mi = u.load_asset(pc.MIS + "/MI_TheGenie_" + slot + "_Shared")
        t = u.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mi, "AlphaMaskTex")
        assert t.get_name() == "T_TheGenie_Hair_Mask"
        if slot == "Hair":
            assert (
                u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, "DitherHair") == 2.0
            )
        assert (t.blueprint_get_size_x(), t.blueprint_get_size_y()) == (2048, 2048)

    skins_ok = []
    finish_bindings = {}
    for s in mod["skins"]:
        mi_cnt = 0
        for slot_owner, mi_paths in s["materials"].items():
            for mp in mi_paths:
                _track(mp)
                mi = u.load_asset(mp)
                assert isinstance(mi, u.MaterialInterface)
                if isinstance(mi, u.MaterialInstanceConstant):
                    assert mi.get_editor_property("parent") in allowed_masters, f"Unexpected parent on {mp}"
                if mi.get_name().split("_")[2] in ("Bronze", "Gold", "Gem", "Mist"):
                    expected = 0.73 if mi.get_name().split("_")[2] == "Mist" else 0.93
                    weight = u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(
                        mi, "ReliefStrength"
                    )
                    assert abs(weight - expected) < 1e-5, (mp, weight)
                    finish_bindings[mp] = round(weight, 2)
                mi_cnt += 1
        skins_ok.append(
            {
                "id": s["id"],
                "displayName": s["displayName"],
                "hiddenParts": s.get("hiddenParts", []),
                "materials_verified": mi_cnt,
            }
        )

    assert len(finish_bindings) == 12, sorted(finish_bindings)
    tex_disk_dir = CONTENT_ROOT / "Experiments" / "TheGenieModular" / "Textures"
    tex_uassets = sorted(tex_disk_dir.rglob("*.uasset"))
    assert len(tex_uassets) >= 40, f"Too few imported textures: {len(tex_uassets)}"
    never_stream_ok = 0
    for tp in tex_uassets:
        upath = f"/Game/{tp.relative_to(CONTENT_ROOT).with_suffix('').as_posix()}"
        _assert_zero_cross_hero(upath)
        ta = u.load_asset(upath)
        assert (
            isinstance(ta, u.Texture2D) and bool(ta.get_editor_property("never_stream")) is True
        ), f"never_stream=False on {upath}"

        never_stream_ok += 1
        if ta.get_name().startswith(("T_TheGenie_Head_", "T_TheGenie_Body_")):
            for axis in ("address_x", "address_y"):
                assert ta.get_editor_property(axis) == u.TextureAddress.TA_CLAMP
        if ta.get_name() in ("T_TheGenie_Head_Normal_DX", "T_TheGenie_Body_Normal_DX"):
            assert ta.blueprint_get_size_x() == 4096 and ta.blueprint_get_size_y() == 4096
    assert set(pc.refs(mod)).issubset(all_refs)
    assert u.EditorAssetLibrary.does_asset_exist(pc.UE_LEVEL)
    assert (CONTENT_ROOT / (pc.UE_LEVEL[len("/Game/") :] + ".umap")).is_file()
    registry = u.AssetRegistryHelpers.get_asset_registry()
    opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True, include_hard_package_references=True
    )
    visited = set()
    queue = list(all_refs) + [pc.UE_LEVEL]
    while queue:
        asset = queue.pop()
        if asset in visited:
            continue
        visited.add(asset)
        for dep in registry.get_dependencies(asset, opts) or []:
            path = str(dep)
            if path.startswith("/Game/"):
                _assert_zero_cross_hero(path)
                assert _uasset_on_disk(path) or path == pc.UE_LEVEL, path
                queue.append(path)
    renders_ok = {}
    for fname, (ew, eh) in EXPECTED_RENDERS.items():
        rp = RENDER_DIR / fname
        assert rp.is_file(), f"Missing render sheet: {rp}"
        w, h, nb = _png_dimensions(rp)
        assert (w, h) == (ew, eh) and nb >= 300_000, f"Invalid render {fname}: {(w, h, nb)}"
        renders_ok[fname] = {"width": w, "height": h, "bytes": nb}

        renders_ok[fname]["sha256"] = hashlib.sha256(rp.read_bytes()).hexdigest()
    assert len({v["sha256"] for v in renders_ok.values()}) == 6
    cover = RENDER_DIR / "ue5/05_ue5_classic_full_hero.png"
    assert _png_dimensions(cover)[:2] == (1200, 1600)
    assert {r["name"] for r in import_report["renders"]} == (
        set(pc.RENDERS) - {"02_closeup_head_hands.png", "06_marmoreal_board_55deg.png"}
    ) | {"_portrait.png", "_three_quarter.png", "_casting.png", "_lamp.png", "_cover.png", "_collar.png"}
    skin_runtime_audit = _verify_live_skin_and_cpd_runtime(body_sk, parts_map, ped_sm, mod)
    git_hygiene = _verify_git_protected_files()

    unique_refs = sorted(set(all_refs))
    fingerprint = pc.studio_packages()
    assert fingerprint["files"] >= len(visited)
    report = {
        "status": "PASS",
        "verdict": "PASS",
        "p0_issues": [],
        "hero": "TheGenie",
        "asset_id": "ASSET-THE-GENIE-001",
        "tripo_body_pct": 0,
        "project_hero_reuse_pct": 0,
        "body": mod["bodyMeshPath"],
        "skeleton": str(skel.get_path_name()),
        "master_material": str(master_mat.get_path_name()),
        "cpd_bindings": cpd_audit,
        "figure_top_uu": fig_top,
        "bounds_top_uu": bnd_top,
        "live_knot_max_z_cm": knot_max_z,
        "pedestal_bounds_z_cm": [ped_min_z, ped_max_z],
        "modular_scale": mod_scale,
        "lamp_socket_verified": True,
        "live_socket_readback": live_sockets,
        "max_socket_readback_error_cm": live_sockets["max_error_cm"],
        "lod0_locked_meshes": lod_audit,
        "lod0_mesh_counts": counts,
        "runtime_budget": measured,
        "combat_fx_slots": fx_slots,
        "textures_never_stream_verified": never_stream_ok,
        "relief_finish_instances": len(finish_bindings),
        "prop_uv_channels": prop_uv_counts,
        "parts_verified": parts_ok,
        "props_verified": [p["id"] for p in mod["props"]],
        "clips_verified": clips_ok,
        "frames_at_24fps": frame_counts,
        "motion_readback": motion,
        "lunge_contact_notify_sec": contact_times,
        "lunge_contact_notify_class": notify_class,
        "scaled_height_uu": round(mod_scale * fig_top, 3),
        "engine": u.SystemLibrary.get_engine_version(),
        "skins_verified": skins_ok,
        "live_skin_and_cpd_runtime_verified": skin_runtime_audit,
        "renders_verified": renders_ok,
        "art_hub_cover": {
            "path": cover.relative_to(pc.BASE).as_posix(),
            "sha256": hashlib.sha256(cover.read_bytes()).hexdigest(),
        },
        "git_hygiene": git_hygiene,
        "uasset_refs_total": len(all_refs),
        "uasset_refs_unique": len(unique_refs),
        "uasset_refs_missing": 0,
    }
    report.update(
        p0_failures=[],
        p0_count=0,
        cpd_skin=cpd_audit_skin,
        packages=fingerprint,
        dependencies_inspected=len(visited),
        sss_profile=profile.get_path_name(),
        burley_enabled=True,
        lookdev_uhm_4k={k: v["sha256"] for k, v in pores.items()},
        skin_4k_bindings=skin_maps,
        bone_count=skin_runtime_audit["bone_count"],
        root_bone="root",
        skeletal_meshes={"Body": {"socket_count": body_sk.num_sockets()}},
        level_audit={
            "level": pc.UE_LEVEL,
            "attached_props": [
                {"socket": k, "offset_err_cm": v["live_readback_error_cm"]}
                for k, v in live_sockets["sockets"].items()
            ],
        },
    )
    OUT_QA_PATH.write_text(json.dumps(report, indent=2), encoding="utf8")
    u.log(f"[THEGENIE_VERIFY] PASS 0 P0, checked {len(visited)} dependencies, {never_stream_ok} textures")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        details = traceback.format_exc()
        OUT_QA_PATH.write_text(
            json.dumps({"status": "FAIL", "p0_failures": [details]}, indent=2), encoding="utf8"
        )
        u.log_error(details)
        raise
