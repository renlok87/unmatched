"""Cold UE 5.9 readback of the persisted Huntsman assets and both render passes."""

import hashlib
import importlib
import json
from pathlib import Path
import re
import struct
import sys
import traceback

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from lookdev import BASE as EXP_ROOT, DATA

sync = importlib.import_module("06_sync_s08_heroes_v2")
REPO_ROOT = sync.REPO
SOCKETS_JSON_PATH = EXP_ROOT / "contract/sockets_ue5.json"
OUT_LIVE_PATH = EXP_ROOT / "work/ue5_live_verify.json"
OUT_QA_PATH = EXP_ROOT / "work/ue5_qa_audit.json"
ROOT = sync.ROOT
EXPECTED_RENDERS = {
    "01_turnaround_4views.png": (1920, 1080),
    "02_closeup_head_hands.png": (1920, 1920),
    "03_animations_strip.png": (2048, 620),
    "04_skins_strip.png": (1920, 1080),
    "05_combat_vfx_hittint_dissolve.png": (1920, 1080),
    "06_marmoreal_board_55deg.png": (1920, 1080),
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def asset(path, klass):
    assert path.startswith(ROOT + "/") and ".." not in path, path
    ob = u.load_asset(path)
    assert isinstance(ob, klass) and ob.get_path_name().split(".")[0] == path, path
    return ob


def _png_dimensions(p: Path):
    data = p.read_bytes()
    assert len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {p}"
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h), len(data)


def _read_notify_trigger_time_strict(seq: u.AnimSequenceBase, n: u.AnimNotifyEvent) -> float:
    if hasattr(u.AnimationLibrary, "get_animation_notify_event_trigger_time"):
        return round(float(u.AnimationLibrary.get_animation_notify_event_trigger_time(n)), 7)
    if hasattr(n, "export_text"):
        txt = str(n.export_text())
        for pat in (
            r"LinkValue\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"TriggerTime\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"SegmentBeginTime\s*=\s*([0-9]+(?:\.[0-9]+)?)",
        ):
            m = re.search(pat, txt)
            if m:
                return round(float(m.group(1)), 7)
    for attr in ("trigger_time", "link_value", "time"):
        try:
            val = n.get_editor_property(attr)
            if val is not None:
                return round(float(val), 7)
        except Exception:
            pass
    if hasattr(seq, "export_text"):
        stxt = str(seq.export_text())
        m = re.search(
            r"NotifyName\s*=\s*\"?Contact\"?[^)\n]*?(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)", stxt
        )
        if not m:
            m = re.search(
                r"(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)[^)\n]*?NotifyName\s*=\s*\"?Contact\"?", stxt
            )
        if m:
            return round(float(m.group(1)), 7)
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
        count = smc.get_num_bones()
        assert count == 69 and str(smc.get_bone_name(0)) == "root", count
        assert smc.get_bone_index("eye_l") > 0 and smc.get_bone_index("eye_r") > 0
        p_head = smc.get_socket_location(u.Name("head"))
        p_eye_l = smc.get_socket_location(u.Name("eye_l"))
        p_eye_r = smc.get_socket_location(u.Name("eye_r"))
        p_eye_mid = (p_eye_l + p_eye_r) * 0.5
        fwd_axis = u.Vector(p_eye_mid.x - p_head.x, p_eye_mid.y - p_head.y, 0.0).normal()
        left_axis = u.Vector(p_eye_l.x - p_eye_r.x, p_eye_l.y - p_eye_r.y, 0.0).normal()

        results = {}
        max_err = 0.0
        for sname, spec in sock_specs.items():
            sock_obj = body_sk.find_socket(sname)
            assert sock_obj is not None, f"Missing USkeletalMeshSocket '{sname}' on SK_Huntsman_Body"
            assert str(sock_obj.get_editor_property("bone_name")) == spec["parent_bone"] == "hand_r"
            bx, by, bz = spec["world_rest_pos_m"]
            ue_expected = fwd_axis * (-by * 100.0) + left_axis * (bx * 100.0) + u.Vector(0.0, 0.0, bz * 100.0)
            actual_xf = smc.get_socket_transform(u.Name(sname), u.RelativeTransformSpace.RTS_COMPONENT)
            err_cm = float((actual_xf.translation - ue_expected).length())
            assert err_cm <= 0.0001, f"Live socket '{sname}' readback error {err_cm:.4f} cm > 0.0001 cm"
            results[sname] = {
                "parent_bone": str(sock_obj.get_editor_property("bone_name")),
                "live_readback_error_cm": round(err_cm, 7),
            }
            max_err = max(max_err, err_cm)
        return {"bones_count": count, "sockets": results, "max_error_cm": round(max_err, 7)}
    finally:
        probe.destroy_actor()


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
    assert n_expr >= 30, f"{master_mat.get_name()} unexpectedly sparse ({n_expr} expressions)"

    t3d_path = EXP_ROOT / "scratch" / (master_mat.get_name() + ".t3d")
    task = u.AssetExportTask()
    task.object = master_mat
    task.filename = str(t3d_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    assert ok and t3d_path.is_file(), f"Failed exporting {master_mat.get_name()} to .t3d: {t3d_path}"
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
    assert cpd_indices == expected, f"{master_mat.get_name()} .t3d CPD mismatch: {cpd_indices}"
    return {"expression_count": n_expr, "cpd_indices": cpd_indices, "verified_by_graph": True}


def runtime_skin_test(meshes, mod):
    actors = []
    comp = {}
    result = {}
    try:
        for key, ob in meshes.items():
            skeletal = isinstance(ob, u.SkeletalMesh)
            kind = u.SkeletalMeshActor if skeletal else u.StaticMeshActor
            actor = u.EditorLevelLibrary.spawn_actor_from_class(kind, u.Vector(0, 0, 0), u.Rotator())
            actors.append(actor)
            if skeletal:
                c = actor.skeletal_mesh_component
                c.set_skeletal_mesh_asset(ob)
                c.set_forced_lod(1)
                if key != "Body":
                    c.set_leader_pose_component(comp["Body"], True)
            else:
                c = actor.static_mesh_component
                c.set_mobility(u.ComponentMobility.MOVABLE)
                c.set_static_mesh(ob)
                if key == "Axe":
                    socket = u.Name(mod["props"][0]["socketName"])
                    snap = u.AttachmentRule.SNAP_TO_TARGET
                    actor.attach_to_component(comp["Body"], socket, snap, snap, u.AttachmentRule.KEEP_WORLD, False)
                    assert str(c.get_attach_socket_name()) == str(socket) and c.get_attach_parent() == comp["Body"]
                    offset_error_cm = (
                        actor.get_actor_location() - comp["Body"].get_socket_location(socket)
                    ).length()
                    assert offset_error_cm < 0.0001, offset_error_cm
            comp[key] = c
        for cfg in mod["skins"]:
            hidden = set(cfg["hiddenParts"])
            assert hidden < set(comp) and not cfg["hiddenProps"]
            assert set(cfg["materials"]) == set(comp)
            n = 0
            for key, c in comp.items():
                slots = cfg["materials"][key]
                assert c.get_num_materials() == len(slots), key
                for i, path in enumerate(slots):
                    mat = asset(path, u.MaterialInstanceConstant)
                    c.set_material(i, mat)
                    assert c.get_material(i) == mat
                    n += 1
                c.set_visibility(key not in hidden)
                assert c.is_visible() == (key not in hidden), key
                for values in [(1.0, 0.27, 1.0), (0.0, 0.0, 0.0)]:
                    for index, value in enumerate(values, 12):
                        c.set_custom_primitive_data_float(index, value)
            result[cfg["id"]] = dict(slots_bound=n, hidden=sorted(hidden), visible=sorted(set(comp) - hidden))
        assert len({tuple(s["visible"]) for s in result.values()}) == 3
        return dict(
            skins_tested=result,
            cpd_12_13_14_written=True,
            axe_attached=True,
            offset_err_cm=round(offset_error_cm, 7),
        )
    finally:
        for actor in reversed(actors):
            actor.destroy_actor()


def protected():
    baseline = sync.read_json("contract/protected_sha256.json")
    actual = {name: sha256(REPO_ROOT / name) for name in baseline}
    assert actual == baseline and len(actual) == 3, actual
    return dict(protected_clean=True, sha256=actual)


def verify_captures():
    studio = sync.read_json("work/ue5_import_audit.json")
    board = sync.read_json("work/marmoreal_board_audit.json")
    assert studio["status"] == board["status"] == "OK"
    assert studio["hero"] == board["hero"] == "Huntsman"
    assert board["level"] == "/Game/S08/S08Arena.S08Arena" and board["board"] == "Marmoreal"
    assert not board["saved_s08_arena"] and abs(board["elevation_deg"] - 55.0) < 1.0e-5
    assert (
        board["map_sha256_before"] == board["map_sha256_after"] == sha256(sync.GAME / "Content/S08/S08Arena.umap")
    )
    assert abs(board["board_height_uu"] - DATA["budgetUU"]) < 0.001
    marks = {**sync.read_json("work/studio_capture_files.json"), **sync.read_json("work/board_capture_files.json")}
    seals = {}
    for name, size in EXPECTED_RENDERS.items():
        path = EXP_ROOT / "renders" / name
        width, height, byte_count = _png_dimensions(path)
        assert (width, height) == size and byte_count > 95000, name
        mark = marks[path.stem]
        assert tuple(mark["size"]) == size
        assert sha256(path) == mark["sha256"], name
        seals[name] = mark["sha256"]
    return seals


def verify_dependencies(include_board=True):
    ar = u.AssetRegistryHelpers.get_asset_registry()
    opts = u.AssetRegistryDependencyOptions()
    opts.set_editor_property("include_hard_package_references", True)
    opts.set_editor_property("include_soft_package_references", True)
    foreign = set()
    packages = set()
    folder = sync.GAME / "Content" / ROOT.removeprefix("/Game/")
    for file in folder.rglob("*"):
        if file.suffix in (".uasset", ".umap"):
            if not include_board and file.relative_to(folder).parts[0] == "Board":
                continue
            path = ROOT + "/" + file.relative_to(folder).with_suffix("").as_posix()
            packages.add(path)
            deps = ar.get_dependencies(u.Name(path), opts)
            assert deps is not None, path
            for dep in map(str, deps):
                if dep.startswith("/Game/") and not dep.startswith(ROOT + "/"):
                    foreign.add(dep)
    assert packages and not foreign, sorted(foreign)
    return dict(packages=len(packages), foreign_game_references=sorted(foreign))


def foot_support(seq, mesh, anchors, keys, mode):
    """Verify UE's contact patch and articulated heel from its imported bones.
    Each ball joint carries a flat patch of tread. Each heel may rise, but
    never go below the deck. The full vertex envelope is checked in Blender.
    """
    pe = u.AnimPoseExtensions
    opts = u.AnimPoseEvaluationOptions()
    opts.set_editor_property("optional_skeletal_mesh", mesh)
    opts.set_editor_property("evaluation_type", mode)
    opts.set_editor_property("extract_root_motion", False)
    peak = 0.0
    raised = 0.0
    first = None
    reach = 0.0
    # UE interpolates the 24 fps keys in local bone space. Check the midpoint
    # of each interval independently of the Blender half-frame bake.
    mid_peak = 0.0
    for step in range(2 * keys - 1):
        between = step % 2
        pose = (
            pe.get_anim_pose_at_time(seq, step / 48.0, opts)
            if between
            else pe.get_anim_pose_at_frame(seq, step // 2, opts)
        )
        sample_error = 0.0
        for foot, points in anchors.items():
            bone = pe.get_bone_pose(pose, foot, u.AnimPoseSpaces.WORLD)
            for pt in points:
                pos = u.MathLibrary.transform_location(bone, pt)
                if foot.startswith("ball_"):
                    sample_error = max(sample_error, abs(pos.z - 21.0))
                else:
                    raised = max(raised, pos.z - 21.0)
                    sample_error = max(sample_error, 21.0 - pos.z)
        if between:
            mid_peak = max(mid_peak, sample_error)
        else:
            peak = max(peak, sample_error)
        wrist = pe.get_bone_pose(pose, "hand_r", u.AnimPoseSpaces.WORLD).translation
        if first is None:
            first = wrist
        reach = max(reach, (wrist - first).length())
    # Different tolerances for original keys and UE's compressed animation.
    # This is a plane test in centimetres, not the socket or root tolerance.
    limit = 0.02 if mode == u.AnimDataEvalType.COMPRESSED else 0.001
    assert peak < limit, (seq.get_name(), str(mode), peak)
    assert reach > 0.02, (seq.get_name(), str(mode), reach)
    u.log(f"{seq.get_name()} {mode}: midpoint sole drift {mid_peak:.6f} cm")
    assert mid_peak < 0.10, (seq.get_name(), str(mode), mid_peak)
    return dict(
        keys=keys,
        half_frames=keys - 1,
        interpolated_sole_error_cm=round(mid_peak, 6),
        sole_plane_error_cm=round(peak, 6),
        max_heel_lift_cm=round(raised, 5),
        right_wrist_excursion_cm=round(reach, 4),
    )


def clips(doc, skeleton):
    result = {}
    mesh = asset(doc["meshes"]["Body"], u.SkeletalMesh)
    ref = u.AnimPoseExtensions.get_reference_pose(skeleton)
    anchors = {}
    for foot in ("foot_l", "foot_r", "ball_l", "ball_r"):
        t = u.AnimPoseExtensions.get_ref_bone_pose(ref, foot, u.AnimPoseSpaces.WORLD)
        points = (
            ((-2.0, 3.0), (2.0, 3.0), (0.0, 8.0))
            if foot.startswith("ball_")
            else ((0.0, -4.0), (4.0, -2.0), (-4.0, -2.0))
        )
        anchors[foot] = [
            u.MathLibrary.inverse_transform_location(t, u.Vector(t.translation.x + x, t.translation.y + y, 21.0))
            for x, y in points
        ]

    for name, path in doc["clips"].items():
        seq = asset(path, u.AnimSequence)
        assert seq.get_editor_property("skeleton") == skeleton
        frames = DATA["animation_library"]["clips"][name]["frames"]
        seconds = seq.get_play_length()
        assert abs(seconds - frames / 24) < 1.0e-4, (name, seconds, frames)
        intervals = u.AnimationLibrary.get_num_frames(seq)
        keys = u.AnimationLibrary.get_num_keys(seq)
        assert intervals == frames and keys == frames + 1, (name, frames, intervals, keys)
        record = dict(frames=intervals, keys=keys, fps=round(intervals / seconds, 4), seconds=round(seconds, 7))
        if name == "LungeAttack":
            events = [
                n for n in u.AnimationLibrary.get_animation_notify_events(seq) if "Contact" in str(n.notify_name)
            ]
            assert len(events) == 1, len(events)
            notify = events[0].get_editor_property("notify")
            assert isinstance(notify, u.S08ContactAnimNotify), notify
            t = _read_notify_trigger_time_strict(seq, events[0])
            assert abs(t - 7.0 / 24.0) < 0.00001, t
            record.update(notify_class=notify.get_class().get_name(), contact_time_s=t, contact_frame=round(24 * t))
        for label, mode in (("raw", u.AnimDataEvalType.RAW), ("compressed", u.AnimDataEvalType.COMPRESSED)):
            record[label] = foot_support(seq, mesh, anchors, keys, mode)
            rise = record[label]["max_heel_lift_cm"]
            assert rise > 2.0 if name in ("LungeAttack", "WalkCycle", "DeathSettle") else rise < 0.025, (name, rise)
            u.log(f"Huntsman motion {name} {label} {record[label]}")
        result[name] = record
    assert set(result) == set(DATA["animation_library"]["clips"]) and len(result) == 7
    return result


def shaders(doc):
    masters = [asset(p, u.Material) for p in doc["masters"]]
    graphs = {m.get_name(): _verify_master_material_cpd(m) for m in masters}
    skin = masters[1]
    assert skin.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE
    ssp = asset(doc["profile"], u.SubsurfaceProfile)
    assert skin.get_editor_property("subsurface_profile") == ssp
    settings = ssp.get_editor_property("settings")
    assert settings.get_editor_property("enable_burley")
    mi_paths = set(sync.paths_in(doc["materials"]))
    for path in sorted(mi_paths):
        mat = asset(path, u.MaterialInstanceConstant)
        assert mat.get_editor_property("parent") in masters, path
    mel = u.MaterialEditingLibrary
    check_mats = {}
    for key in ("Head", "Body", "Eye"):
        path = ROOT + "/Materials/Skins/MI_Huntsman_" + key + "_Shared"
        mat = asset(path, u.MaterialInstanceConstant)
        assert path in mi_paths
        lift = mel.get_material_instance_scalar_parameter_value(mat, "ShadowLift")
        assert lift == 0.0, lift
        check_mats[key] = dict(shadow_lift=lift)
        if key == "Eye":
            flag = mel.get_material_instance_scalar_parameter_value(mat, "EyeCorneaMode")
            assert flag == 1.0
            check_mats[key]["eye_cornea_mode"] = flag
        else:
            assert mat.get_editor_property("parent") == skin
            detail = mel.get_material_instance_texture_parameter_value(mat, "DetailNormal")
            strength = mel.get_material_instance_scalar_parameter_value(mat, "DetailNormalStrength")
            assert detail == asset(doc["textures"]["SkinDetail_Normal_DX"], u.Texture2D) and strength > 0.0
            check_mats[key]["detail_normal_strength"] = strength
    fibres = {}
    for label, weight in (
        ("Hair_Shared", 2.0),
        ("Beard_Shared", 2.0),
        ("Brow_Shared", 1.0),
        ("Lash_Shared", 1.0),
        *((k + "_Fur", 1.0) for k in DATA["skins"]),
    ):
        path = ROOT + "/Materials/Skins/MI_Huntsman_" + label
        assert path in mi_paths
        mat = asset(path, u.MaterialInstanceConstant)
        fibres[label] = mel.get_material_instance_scalar_parameter_value(mat, "FibreColour")
        assert fibres[label] == weight, (label, fibres[label])
        for parameter, key in (("AlphaMaskTex", "Strand_Alpha"), ("BaseColorTex", "Strand_BC")):
            bound = mel.get_material_instance_texture_parameter_value(mat, parameter)
            assert bound == asset(doc["textures"][key], u.Texture2D), label
    clamp = []
    sizes = {}
    for key, path in doc["textures"].items():
        tex = asset(path, u.Texture2D)
        assert tex.get_editor_property("never_stream"), key
        sizes[key] = [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()]
        if key.startswith(("Head_", "Body_", "Strand_", "Eye_", "Eyelashes_")):
            for prop in ("address_x", "address_y"):
                assert tex.get_editor_property(prop) == u.TextureAddress.TA_CLAMP, (key, prop)
            clamp.append(key)
    assert sizes["SkinDetail_Normal_DX"] == [4096, 4096]
    assert sizes["Strand_Alpha"] == [2048, 2048]
    assert len(sizes) == len(list((sync.GAME / "Content/Experiments/HuntsmanModular/Textures").glob("*.uasset")))
    return dict(
        master_graphs=graphs,
        material_instances=len(mi_paths),
        burley_profile=ssp.get_name(),
        shading_model="MSM_SUBSURFACE_PROFILE",
        surface_parameters=check_mats,
        fibre_variation=fibres,
        clamp=clamp,
        texture_size=sizes,
        textures_never_stream_verified=len(sizes),
    )


def verify():
    version = u.SystemLibrary.get_engine_version()
    assert version.startswith("5.9."), version
    doc = sync.read_json("contract/ue_manifest.json")
    sync.verify_content(doc)
    registry = sync.REGISTRY.read_text(encoding="utf-8-sig")
    assert sync.registered(registry, doc) == registry, "Registration mismatch"
    row = next(x for x in json.loads(registry)["fighters"] if x["key"] == "Huntsman")
    master = sync.read_json("work/master_readback.json")
    assert master["status"] == "PASS" and master["bones"] == 69 and master["fps"] == 24
    assert master["packed_images"] > 0 and set(master["scenes"]) == set(DATA["skins"])
    skeleton = asset(doc["skeleton"], u.Skeleton)
    sksub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    smsub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    lods = {}
    meshes = {}
    for name, path in doc["meshes"].items():
        is_sk = name not in ("Axe", "Pedestal")
        ob = asset(path, u.SkeletalMesh if is_sk else u.StaticMesh)
        count = (sksub if is_sk else smsub).get_lod_count(ob)
        assert count == 1, (path, count)
        if is_sk:
            assert ob.get_editor_property("skeleton") == skeleton, path
        meshes[name] = ob
        lods[name] = count
    assert set(meshes) == {item["id"] for item in DATA["modules"]}
    from ue_grip import check_axes

    live = _verify_live_sockets(meshes["Body"])
    spec = sync.read_json("contract/sockets_ue5.json")["Socket_HandR_Axe"]
    live["orientation"] = check_axes(meshes["Body"], meshes["Axe"], spec)
    assert live["max_error_cm"] == 0.0 and list(live["sockets"]) == ["Socket_HandR_Axe"]
    u.log("[HUNTSMAN_QA] Mesh, rig and socket checks complete")
    anim = clips(doc, skeleton)
    u.log("[HUNTSMAN_QA] Seven clips and frame 7 Contact verified")
    looks = shaders(doc)
    u.log("[HUNTSMAN_QA] Shaders, texture settings and graph exports verified")
    wardrobe = runtime_skin_test(meshes, sync.runtime(doc, board=False))
    for key, scene in master["scenes"].items():
        assert scene["visible"] == wardrobe["skins_tested"][key]["visible"], key
    deps = verify_dependencies(include_board=False)
    seals = verify_captures()
    delivery = sync.delivery_checksums()
    assert delivery["ue"]["count"] == deps["packages"]
    assert delivery["fbx"]["count"] == len(doc["clips"]) + len(doc["meshes"])
    assert delivery["textures"]["count"] >= len(doc["textures"])
    sk_info = {
        key: dict(socket_count=mesh.num_sockets())
        for key, mesh in meshes.items()
        if isinstance(mesh, u.SkeletalMesh)
    }
    level_audit = dict(
        attached_props=[dict(id="Axe", socket="Socket_HandR_Axe", offset_err_cm=wardrobe["offset_err_cm"])]
    )
    return dict(
        status="PASS",
        p0=0,
        missing=0,
        blockers=[],
        p0_failures=[],
        hero="Huntsman",
        assetId=DATA["asset_id"],
        bone_count=live["bones_count"],
        root_bone="root",
        skeletal_meshes=sk_info,
        level_audit=level_audit,
        engine=version,
        root=ROOT,
        level=doc["level"],
        skeleton=doc["skeleton"],
        lod0_locks=lods,
        socket_readback=live,
        clips=anim,
        materials=looks,
        dependencies=deps,
        sha256=seals,
        delivery=delivery,
        live_skin_and_cpd_runtime_verified=wardrobe,
        git_hygiene=protected(),
        budgetUU=row["budgetUU"],
        renders_verified=len(seals),
        board=sync.read_json("work/marmoreal_board_audit.json"),
    )


def save(path, report):
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    try:
        result = verify()
    except Exception:
        failure = traceback.format_exc()
        save(OUT_QA_PATH, dict(status="FAIL", p0=1, blockers=[failure]))
        u.log_error(failure)
        raise
    save(OUT_LIVE_PATH, result)
    save(OUT_QA_PATH, result)
    u.log("[HUNTSMAN_QA] PASS: no missing content, zero P0")
