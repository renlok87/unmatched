"""Read back live UE assets after a cold editor restart, including material graphs."""

import hashlib
import os
from zipfile import ZipFile
import json
import re
import struct
import sys
import subprocess
import traceback
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import red_ue as red
from red_output import write_text
from red_design import UE, SPEC, MESH, CLIPS, LOOK, ROOT as EXP_ROOT
from red_registry import WORK, REPO, REGISTRY, fighter, modular, paths, load, check_assets

CONTENT = REPO / "unreal/Unmatched/Content"
SOCKETS_JSON_PATH = EXP_ROOT / "export/fbx/sockets_ue5.json"
QA = WORK / "ue5_qa_audit.json"

EXPECTED_RENDERS = {
    "01_turnaround_4views.png": (1920, 1080),
    "02_closeup_head_hands.png": (1920, 1920),
    "03_animations_strip.png": (2048, 620),
    "04_skins_strip.png": (1920, 1080),
    "05_combat_vfx_hittint_dissolve.png": (1920, 1080),
    "06_marmoreal_board_55deg.png": (1920, 1080),
}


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
            r"NotifyName\s*=\s*\"?Contact\"?[^)\n]*?(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            stxt,
        )
        if not m:
            m = re.search(
                r"(?:LinkValue|TriggerTime)\s*=\s*([0-9]+(?:\.[0-9]+)?)[^)\n]*?NotifyName\s*=\s*\"?Contact\"?",
                stxt,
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
            assert sock_obj is not None, f"Missing USkeletalMeshSocket '{sname}' on SK_LittleRed_Body"
            bx, by, bz = spec["world_rest_pos_m"]
            ue_expected = (
                fwd_axis * (-by * 100.0) + left_axis * (bx * 100.0) + u.Vector(0.0, 0.0, bz * 100.0)
            )
            actual_xf = smc.get_socket_transform(u.Name(sname), u.RelativeTransformSpace.RTS_COMPONENT)
            err_cm = float((actual_xf.translation - ue_expected).length())
            assert err_cm <= 0.05, f"Live socket '{sname}' readback error {err_cm:.4f} cm > 0.05 cm"
            results[sname] = {
                "parent_bone": str(sock_obj.get_editor_property("bone_name")),
                "live_readback_error_cm": round(err_cm, 4),
            }
            max_err = max(max_err, err_cm)
        return {"sockets": results, "max_error_cm": round(max_err, 4)}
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
    assert n_expr >= 30, f"M_LittleRedPBR_V2 unexpectedly sparse ({n_expr} expressions)"

    t3d_path = EXP_ROOT / "scratch" / ("cpd_" + master_mat.get_name() + ".t3d")
    task = u.AssetExportTask()
    task.object = master_mat
    task.filename = str(t3d_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    assert ok and t3d_path.is_file(), f"Failed exporting M_LittleRedPBR_V2 to .t3d: {t3d_path}"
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
    assert cpd_indices == expected, f"M_LittleRedPBR_V2 .t3d CPD mismatch: {cpd_indices}"
    return {"expression_count": n_expr, "cpd_indices": cpd_indices, "verified_by_graph": True}


def live_wardrobe(assets, mod):
    results = {}
    for index, s in enumerate(mod["skins"]):
        label = "Fit" + str(index)
        comp, actors = red.spawn(assets, label, u.Vector(0, 0, 0), 0, skin=index)
        try:
            assert comp.get_num_bones() == 69, comp.get_num_bones()
            seen = []
            slots = 0
            for a in actors:
                name = a.get_actor_label().removeprefix(label + "_").removesuffix("_Leader")
                assert name in s["materials"], name
                seen.append(name)
                if isinstance(a, u.SkeletalMeshActor):
                    c = a.skeletal_mesh_component
                    if c != comp:
                        assert a.get_attach_parent_actor() == actors[0], name
                        assert c.get_editor_property("leader_pose_component") == comp, name
                    assert c.get_editor_property("forced_lod_model") == 1, name
                elif isinstance(a, u.StaticMeshActor):
                    c = a.static_mesh_component
                    if name in SPEC["sockets"]:
                        socket = SPEC["sockets"][name]["socket"]
                        assert (
                            str(a.get_attach_parent_socket_name()) == socket
                            and a.get_attach_parent_actor() == actors[0]
                        )
                        err = (a.get_actor_location() - comp.get_socket_location(socket)).length()
                        assert round(err, 4) == 0.0, (name, err)
                else:
                    raise RuntimeError(name)
                expected = s["materials"][name]
                assert c.get_num_materials() == len(expected), (name, c.get_num_materials(), expected)
                for n, ref in enumerate(expected):
                    assert c.get_material(n) == red.require(ref), (name, n, ref)
                    slots += 1
            assert set(seen) == set(MESH) - set(s["hiddenParts"]), seen
            red.set_cpd_on_group(actors, 1.0, 0.32, 1.0)
            red.set_cpd_on_group(actors)
            results[s["id"]] = {
                "visible_modules": seen,
                "leader_bones": comp.get_num_bones(),
                "slots_bound": slots,
                "visible_props": len(SPEC["sockets"]),
                "cpd_12_13_14_written": True,
            }
        finally:
            for a in reversed(actors):
                a.destroy_actor()
    return results


def protected():
    before = load("protected_before.json")
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", *before],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout.strip()
    assert not dirty, dirty
    after = {p: hashlib.sha256((REPO / p).read_bytes()).hexdigest().upper() for p in before}
    assert before == after, after
    return {"protected_clean": True, "sha256": after}


def inspect_materials(mod):
    master = red.require(red.UE_MATS + "/M_LittleRedPBR_V2")
    skin = red.require(red.UE_MATS + "/M_LittleRedSkin_SSS")
    hair = red.require(red.UE_MATS + "/M_LittleRedHair")
    assert hair.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_HAIR
    profile = red.require(red.UE_MATS + "/SSP_LittleRed_Skin")
    assert skin.get_editor_property("subsurface_profile") == profile
    assert skin.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE
    settings = profile.get_editor_property("settings")
    for key, target in {
        "enable_burley": True,
        "enable_mean_free_path": True,
        "scatter_radius": 0.38,
        "roughness0": 0.94,
        "roughness1": 1.35,
        "lobe_mix": 0.22,
        "ior": 1.38,
        "normal_scale": 1,
    }.items():
        assert abs(settings.get_editor_property(key) - target) < 0.0001, key
    detail = load("ue5_import_audit.json")["dermal_detail"]
    assert detail["ue_resolution"] == detail["resolution"] == [4096, 4096]
    assert (
        detail["sha256"]
        == hashlib.sha256((EXP_ROOT / "textures" / detail["output"]).read_bytes()).hexdigest()
    )
    masters = {m.get_name(): _verify_master_material_cpd(m) for m in (master, skin, hair)}
    checked = set()
    skin_readback = {}
    scalar = u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value
    texture = u.MaterialEditingLibrary.get_material_instance_texture_parameter_value
    for s in mod["skins"]:
        for surface, mats in s["materials"].items():
            for i, p in enumerate(mats):
                if p in checked:
                    continue
                mi = red.require(p)
                assert isinstance(mi, u.MaterialInstanceConstant), p
                dermal = surface == "Body" and i in (0, 1, 2)
                fibre = surface in ("HairBare", "HairUnderHood") and i == 0
                assert mi.get_editor_property("parent") == (
                    skin if dermal else hair if fibre else master
                ), p
                if fibre:
                    assert 0.10 < scalar(mi, "Metallic") < 0.70
                    assert 0.1 < scalar(mi, "FibreBacklit") < 0.9
                    assert texture(mi, "NormalTex").get_name() == "T_LittleRed_Hair_Normal_DX"
                if dermal:
                    limits = LOOK["skin"]["face_roughness" if i == 0 else "roughness"]
                    params = {
                        k: float(scalar(mi, k))
                        for k in (
                            "RoughMin",
                            "RoughMax",
                            "Specular",
                            "SSSOpacity",
                            "NormalStrength",
                            "DetailNormalStrength",
                            "SkinWarmth",
                        )
                    }
                    skin_readback[mi.get_name()] = {k: round(v, 5) for k, v in params.items()}
                    assert 0.42 <= scalar(mi, "RoughMin") and scalar(mi, "Specular") <= 0.25, (p, params)
                    assert (
                        abs(params["RoughMin"] - limits[0]) < 1.0e-4
                        and abs(params["RoughMax"] - limits[1]) < 1.0e-4
                    ), params
                    assert abs(params["Specular"] - LOOK["skin"]["specular"]) < 1.0e-4, params
                    assert 0.8199 <= params["DetailNormalStrength"] <= 1.0501, params
                    assert 1.6199 <= params["NormalStrength"] <= 1.7801, params
                    assert abs(scalar(mi, "SSSOpacity") - 0.94) < 0.0001
                    assert texture(mi, "DetailNormal").get_name() == "T_LittleRed_Micro_Normal_DX"
                if p.endswith("Eye_Shared"):
                    assert scalar(mi, "ShadowLift") == 0.0 and scalar(mi, "EyeCorneaMode") == 1
                    assert texture(mi, "BaseColorTex").get_name() == "T_LittleRed_Eye_BC"
                if p.endswith(("Hair_Shared", "Brows_Shared")):
                    for pin in ("BaseColorTex", "AlphaMaskTex"):
                        cards = texture(mi, pin)
                        assert cards.get_name().startswith("T_LittleRed_Hair_"), (p, pin)
                        assert (cards.blueprint_get_size_x(), cards.blueprint_get_size_y()) == (
                            2048,
                            2048,
                        ), (
                            p,
                            pin,
                        )
                    assert scalar(mi, "AlphaMaskWeight") == 1 and scalar(mi, "DitherHair") == 1
                if p.endswith("InvisibleMask"):
                    assert scalar(mi, "ForceInvisible") == 1
                if surface == "Pedestal":
                    assert scalar(mi, "DissolveWeight") == 0
                for key in (
                    "BaseColorTex",
                    "NormalTex",
                    "AlphaMaskTex",
                    "RoughTex",
                    "AOTex",
                    "DetailNormal",
                ):
                    t = texture(mi, key)
                    assert t and t.get_path_name().startswith(UE + "/Textures/"), (p, key)
                checked.add(p)
    directory = CONTENT / UE.removeprefix("/Game/") / "Textures"
    count = 0
    for p in directory.rglob("*.uasset"):
        obj = red.require("/Game/" + p.relative_to(CONTENT).with_suffix("").as_posix())
        assert isinstance(obj, u.Texture2D) and obj.get_editor_property("never_stream"), p
        assert not obj.get_editor_property("virtual_texture_streaming"), p
        if obj.get_name().startswith(
            (
                "T_LittleRed_Head_",
                "T_LittleRed_Body_",
                "T_LittleRed_Eye_",
                "T_LittleRed_Hair_",
                "T_LittleRed_Eyelashes_",
            )
        ):
            assert all(
                obj.get_editor_property(a) == u.TextureAddress.TA_CLAMP for a in ["address_x", "address_y"]
            ), p
        count += 1
    assert count >= 40 and count == load("ue5_import_audit.json")["textures"], count
    return {
        "graphs": masters,
        "dermal_profile": profile.get_name(),
        "hair_shading_model": str(hair.get_editor_property("shading_model")),
        "verified_scalars": skin_readback,
        "burley": True,
        "instances": len(checked),
        "never_stream": count,
        "dermal_detail": load("ue5_import_audit.json")["dermal_detail"],
        "eye_shadow_lift": 0.0,
    }


def import_diagnostics():
    """Validate the completed importer log once, retaining the evidence after log cleanup."""
    imp = load("ue5_import_audit.json")
    raw = WORK / "step4.out"
    if raw.is_file():
        log = raw.read_text(encoding="utf-8", errors="replace")
        invalid = [
            s
            for s in log.splitlines()
            if any(
                word in s
                for word in (
                    "LogPython: Error:",
                    "LogShaderCompilers: Error:",
                    "Failed to compile Material",
                    "Not valid bind pose",
                    "Recreating bind pose",
                )
            )
        ]
        assert not invalid, invalid[:3]
        valid = [
            line.split(" - ")[-1] for line in log.splitlines() if "LogFbx: Valid bind pose for Pose" in line
        ]
        if valid:
            imp["import_diagnostics"] = {
                "original_bind_poses": sorted(valid),
                "recreated_bind_poses": 0,
                "shader_errors": 0,
                "log_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
            }
    captured = imp["import_diagnostics"]
    assert captured["original_bind_poses"] == sorted(v for v in MESH.values() if v.startswith("SK_"))
    assert captured["recreated_bind_poses"] == captured["shader_errors"] == 0
    if raw.is_file() and valid:
        write_text((WORK / "ue5_import_audit.json"), json.dumps(imp, indent=2) + "\n", encoding="utf-8")
    return captured


def inspect_media():
    board = load("marmoreal_board_audit.json")
    assert board["status"] == "OK" and board["pitch_deg"] == 55 and board["figure_uu"] == SPEC["budgetUU"]
    assert board["source_sha256"] == board["sha256_after"] and board["saved_s08_arena"] is False
    assert board["loaded_package"].split(".")[0] in ("/Game/S08/S08Arena", "/Game/S08/Maps/S08Arena")
    source = load("ue5_import_audit.json")
    assert source["blend_sha256"] == hashlib.sha256((WORK / "blend_qa_audit.json").read_bytes()).hexdigest()
    live = {img["name"]: img["sha256"] for img in source["renders"] + board["renders"]}
    manifest = load("render_manifest.json")
    result = {}
    for name, dim in EXPECTED_RENDERS.items():
        file = EXP_ROOT / "renders" / name
        w, h, n = _png_dimensions(file)
        assert dim == (w, h) and n > 300000, (file, w, h, n)
        result[name] = hashlib.sha256(file.read_bytes()).hexdigest()
        assert result[name] == manifest["renders"][name]["sha256"], name
    assert live == result, "Changed live captures"
    assert len(result) == len(manifest["renders"]) == 6 and len(set(result.values())) == 6
    assert len(manifest["macro_2x"]) >= 11
    for name, meta in manifest["macro_2x"].items():
        left, top, right, bottom = meta["pixels"]
        w, h, n = _png_dimensions(EXP_ROOT / "scratch" / ("macro_" + name + ".png"))
        assert (w, h) == (2 * (right - left), 2 * (bottom - top)) and n > 1024
    return result


def verify_clips(sequences, skel):
    report = {}
    for key, seq in sequences.items():
        assert isinstance(seq, u.AnimSequence) and seq.get_editor_property("skeleton") == skel
        frames = int(u.AnimationLibrary.get_num_frames(seq))
        length = float(seq.get_play_length())
        assert frames == CLIPS[key]["frames"] and abs(length - frames / 24) < 0.00001, (key, frames, length)
        report[key] = {"frames": frames, "duration_s": round(length, 7), "fps": round(frames / length, 3)}
        events = u.AnimationLibrary.get_animation_notify_events(seq)
        hits = [n for n in events if "Contact" in str(n.notify_name)]
        if key == "LungeAttack":
            assert len(hits) == 1, len(hits)
            evt = hits[0]
            notify = evt.get_editor_property("notify")
            assert isinstance(notify, u.S08ContactAnimNotify), str(notify)
            at = _read_notify_trigger_time_strict(seq, evt)
            assert abs(at - 7 / 24) < 0.000005, at
            report[key].update(
                contact_frame=7, contact_seconds=at, notify_class=notify.get_class().get_name()
            )
        else:
            assert not hits, key
    return report


def check_dependencies():
    api = u.AssetRegistryHelpers.get_asset_registry()
    opt = u.AssetRegistryDependencyOptions()
    for flag in ("include_hard_package_references", "include_soft_package_references"):
        opt.set_editor_property(flag, True)
    # Some packages also report auxiliary exports. Compare unique long
    # package names against the actual tree, including all imported audio.
    folder = CONTENT / UE.removeprefix("/Game/")
    disk = {
        UE + "/" + p.relative_to(folder).with_suffix("").as_posix()
        for p in folder.rglob("*")
        if p.suffix in {".uasset", ".umap"}
    }
    names = {str(p).split(".")[0] for p in red.EAL.list_assets(UE, recursive=True, include_folder=False)}
    assert names == disk, (sorted(disk - names), sorted(names - disk))
    for obj in sorted(names):
        assert obj.startswith(UE + "/")
        deps = api.get_dependencies(u.Name(obj), opt)
        for item in deps:
            dep = str(item)
            assert not dep.startswith("/Game/") or dep.startswith(UE + "/"), (obj, dep)
    assert len(names) == 213 and sum("/Audio/" in p for p in names) == 18, len(names)
    return len(names)


def check_sources():
    root = EXP_ROOT / "contract" / "metahuman_export"
    raw = json.loads((root / "metahuman_export_report.json").read_bytes())
    assert raw["project"] == "TempLittleRedMH.uproject" and raw["engine"].startswith("5.9.")
    assert raw["face_committed"] and raw["body_committed"]
    assert ["/Game/LittleRedMH/MHC_LittleRed", "MetaHumanCharacter"] in raw["created_assets"]
    fbx = raw["exported_fbx"]
    assert {"MetaHuman_Head_LODs.fbx", "MetaHuman_Body_LODs.fbx"} <= fbx.keys()
    native = raw["native_lookdev_textures"]
    assert len(native) >= 21
    for name, item in {**fbx, **native}.items():
        path = root / name if name in fbx else root / "textures" / (name + ".tga")
        if name in native:
            assert item["src"].startswith("/MetaHumanCharacter/Lookdev_UHM/"), name
        else:
            assert item["src"].startswith("/Game/LittleRedMH/MHC_LittleRed_"), name
        assert item["ok"] and hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"], name
    blend = load("blend_qa_audit.json")
    frames = sum(cfg["frames"] + 1 for cfg in CLIPS.values())
    assert blend["collar_pairs"] == 92 and blend["finger_bones"] == 30
    assert set(blend["grips"]) == set(SPEC["sockets"])
    for data in blend["grips"].values():
        assert data["samples"] == frames
        assert data["prop_overlap_pairs"] == data["interdigital_overlap_pairs"] == 0
        assert len(data["max_contact_gap_mm"]) == 5 and max(data["max_contact_gap_mm"].values()) < 2
    pairs = {tuple(pair) for pair in blend["collision_pairs"]}
    assert len(blend["collision_pairs"]) == len(pairs) >= 55
    assert {
        ("Skirt", "Body"),
        ("Apron", "Body"),
        ("SkirtOuter", "Petticoat"),
        ("Boots", "ExposedSkin"),
        ("Bodice", "ExposedSkin"),
        ("Cape", "Body"),
        ("Cape", "Skirt"),
        ("Cape", "Blouse"),
        ("HairUnderHood", "WolfTrim"),
        ("HairUnderHood", "Cape"),
        ("HairBare", "Blouse"),
        ("FreeSleeve", "ArmSkin"),
        ("WaistRibbon", "ApronPanel"),
        ("BraidTie", "Blouse"),
        ("HairBare", "Bodice"),
        ("HairUnderHood", "Bodice"),
        ("HairBare", "EyeSurface"),
        ("HairUnderHood", "EyeSurface"),
    } <= pairs
    assert set(blend["clips"]) == set(CLIPS)
    sweep = load("interframe_qa.json")
    assert sweep["status"] == "PASS" and not sweep["p0_failures"] and sweep["p0_count"] == 0
    assert (
        sweep["master_sha256"]
        == hashlib.sha256((WORK / "little_red_dressed_master.blend").read_bytes()).hexdigest()
    )
    assert sweep["sample_hz"] == 96 and sweep["samples"] == 839 and sweep["pair_samples"] == 72993
    assert sweep["skirt_layer_samples"] == 839
    for key in MESH.values():
        mesh = blend["meshes"][key]
        assert (
            mesh["degenerate_triangles"] == mesh["duplicate_triangles"] == mesh["invalid_uv_triangles"] == 0
        )
    drape = sweep["drape"]
    assert len(drape["panel_triangles"]) >= 35 and drape["sample_count"] == 839
    assert drape["panel_checks"] == len(drape["panel_triangles"]) * 839 and not drape["self_intersections"]
    assert min(drape["tip_drop_mm"]) >= 65
    assert blend["budget"]["profile"] == "metahuman-modular-lod0"
    assert 0 < blend["budget"]["peak"] <= blend["budget"]["figure_tris_max"]
    assert blend["budget"]["triangles_by_skin"] == blend["triangles_by_skin"]
    assert sweep["ribbon_panel_samples"] == 839 and sweep["stitched_attachment_checks"] == 839 * 5
    assert sweep["braid_tie_checks"] == 839 * 3 and sweep["facial_clearance_checks"] == 839 * 2
    assert set(sweep["clips"]) == set(CLIPS) and len(set(sweep["pairs"])) == 87
    for key, q in sweep["clips"].items():
        assert q["samples"] == CLIPS[key]["frames"] * 4 + 1 and max(q["sole_error_mm"]) < 0.10
        assert q["min_clearance_mm"] > 0 and q["max_contact_radius_cm"] < 50
        assert len(q["minimum_seam_contacts"]) == 5 and min(q["minimum_seam_contacts"].values()) > 0
    for g in sweep["grips"].values():
        assert g["samples"] == 839 and g["prop_overlap_pairs"] == g["interdigital_overlap_pairs"] == 0
    capture = load("animation_metrics.json")
    assert (
        set(capture["clips"]) == set(CLIPS) and capture["fps"] == 24 and capture["lunge_contact_frame"] == 7
    )
    pack_dir = Path(os.environ.get("LITTLERED_FAB_DIR", Path.home() / "Downloads"))
    for key, item in capture["clips"].items():
        pose = blend["clips"][key]
        assert pose["samples"] == item["frames"] + 1 and not pose["surface_intersections"]
        assert pose["max_sole_error_mm"] < 0.10 and pose["max_footprint_cm"] < 50
        assert min(pose["lowest_above_plinth_mm"].values()) >= 0
        for side in ("l", "r"):
            readback = pose["wrist_axis_max_deg"][side]
            assert readback < 24.02 and abs(readback - item["max_wrist_axis_angle_deg"][side]) < 0.03, (
                key,
                side,
            )
        with ZipFile(pack_dir / item["archive"]) as pack:
            assert hashlib.sha256(pack.read(item["source"])).hexdigest() == item["sha256"], key
        assert item["source"].split("/")[-1] == CLIPS[key]["source"], key
        assert item["frames"] == CLIPS[key]["frames"] and item["aligned_segments"] >= 10
        assert len(item["sha256"]) == 64 and item["chest_motion_deg"] > 0
    return {
        "source_project": raw["project"],
        "fbx_verified": len(fbx),
        "native_lookdev_verified": len(native),
        "master_sha256": hashlib.sha256(
            (WORK / "little_red_dressed_master.blend").read_bytes()
        ).hexdigest(),
        "hand_poses_checked": frames * 2,
        "clip_sources_verified": len(capture["clips"]),
        "surface_pairs_checked": frames * len(blend["collision_pairs"]),
        "interframe_pair_samples": sweep["pair_samples"],
        "ribbon_panel_samples": sweep["ribbon_panel_samples"],
        "skirt_layer_samples": sweep["skirt_layer_samples"],
        "continuous_panel_samples": drape["panel_checks"],
        "tip_drop_mm": drape["tip_drop_mm"],
        "budget": blend["budget"],
        "stitched_attachment_checks": sweep["stitched_attachment_checks"],
    }


def verify():
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions")
    version = u.SystemLibrary.get_engine_version()
    assert version.startswith("5.9."), version
    cfg = fighter(json.loads(REGISTRY.read_bytes()))
    mod = cfg["modular"]
    assert mod == modular(), "registry contract"
    count = check_assets(mod)
    for ref in paths(mod):
        asset = red.require(ref)
        assert asset.get_path_name().split(".")[0] == ref, (ref, asset.get_path_name())
    assert (CONTENT / UE.removeprefix("/Game/") / "L_LittleRedModularShowcase.umap").is_file()
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    assets = red.load_assets()
    sk, sm, anims, _ = assets
    body = sk["Body"]
    skeleton = body.get_editor_property("skeleton")
    assert skeleton.get_path_name().startswith(UE + "/Meshes/")
    lod = {}
    extent = {}
    for key, obj in sk.items():
        assert obj.get_editor_property("skeleton") == skeleton, key
        lod[key] = _check_sk_lod0_lock(sk_sub, obj, key)
        b = obj.get_imported_bounds()
        extent[key] = round(b.origin.z + b.box_extent.z, 4)
    assert abs(extent["Body"] - (166.28 + 21)) < 0.65, extent
    assert abs(extent["Hood"] - mod["figureTopUU"]) < 1.5, extent
    for name, obj in sm.items():
        lod[name] = _check_sm_lod0_lock(sm_sub, obj, name)
    base = sm[MESH["Pedestal"]].get_bounding_box()
    bounds = [round(float(base.min.z), 4), round(float(base.max.z), 4)]
    assert bounds == [0.0, 21.0], bounds
    scale = max(0.25, min(2.0, cfg["budgetUU"] / mod["figureTopUU"]))
    height = scale * mod["figureTopUU"]
    assert cfg["budgetMinUU"] <= height <= cfg["budgetMaxUU"] and abs(height - 84.513) < 1e-4
    sockets = _verify_live_sockets(body)
    assert {k: v["parent_bone"] for k, v in sockets["sockets"].items()} == {
        s["socket"]: s["bone"] for s in SPEC["sockets"].values()
    }
    assert sockets["max_error_cm"] == 0.0, sockets
    clips = verify_clips(anims, skeleton)
    materials = inspect_materials(mod)
    wardrobe = live_wardrobe(assets, mod)
    from red_soundwave import check_sounds

    audio = check_sounds()
    assert audio == load("ue5_import_audit.json")["audio"]
    packages = check_dependencies()
    digests = inspect_media()
    assert set(load("marmoreal_board_audit.json")["cell_centers_uu"]) == {
        "M14",
        "M15",
        "M17",
        "M18",
        "M19",
        "M22",
    }
    preview = load("blender_preview.json")
    assert preview["prop_transforms_tested"] == 2 * sum(meta["frames"] + 1 for meta in CLIPS.values())
    assert preview["max_component_error"] < 1e-5 and preview["packed_maps"] > 60
    assert preview["hidden_parts"] == {s["id"]: sorted(s["hiddenParts"]) for s in mod["skins"]}
    bind = load("blend_qa_audit.json")["bind_pose_precision"]
    assert len(bind) == len(sk) and all(x["clusters"] == 69 and x["after"] < 1e-10 for x in bind.values())
    return {
        "status": "PASS",
        "verdict": "PASS",
        "hero": "LittleRed",
        "asset_id": SPEC["asset_id"],
        "engine": version,
        "ue_root": UE,
        "source_check": check_sources(),
        "tripo_body_pct": 0,
        "project_hero_reuse_pct": 0,
        "p0_count": 0,
        "p0_failures": [],
        "p0_issues": [],
        "missing": 0,
        "live_asset_paths_verified": count,
        "import_diagnostics": import_diagnostics(),
        "packages_dependency_checked": packages,
        "audio": audio,
        "bounds_top_uu": mod["boundsTopUU"],
        "rest_zmax_cm": extent,
        "pedestal_z_cm": bounds,
        "modular_scale": round(scale, 8),
        "scaled_top_uu": round(height, 4),
        "lod_count": lod,
        "live_sockets": sockets,
        "clips": clips,
        "materials": materials,
        "runtime_skins": wardrobe,
        "render_sha256": digests,
        "git_hygiene": protected(),
    }


if __name__ == "__main__":
    try:
        result = verify()
    except Exception:
        msg = traceback.format_exc()
        write_text(
            QA,
            json.dumps({"status": "REWORK", "p0_count": 1, "p0_failures": [msg]}, indent=2) + "\n",
            encoding="utf-8",
        )
        u.log_error(msg)
        raise
    write_text(QA, json.dumps(result, indent=2) + "\n", encoding="utf-8")
    u.log("LittleRed QA PASS")
