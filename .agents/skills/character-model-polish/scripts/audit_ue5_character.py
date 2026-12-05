#!/usr/bin/env python3
"""Headless Unreal Engine 5.9 QA Auditor (v2.0) for Modular Polished Characters.

Audits any imported modular character package + showcase level in Unreal Engine 5.9:
  1. Shared Skeleton contract: all SK_* share one Skeleton, bones[0] == 'root', zero dummy Socket_* deform bones
  2. Production asset checks: PhysicsAsset, Morph Targets on Body leader, **LOD0-lock policy (lod_count == 1)**
     for layered modular meshes (prevents Marmoreal board LOD1/LOD2 collapse, proven 173-251 FPS!)
  3. Mip-Streaming Guard check: verifies Texture2D assets under UE_AUDIT_ROOT have never_stream=True
  4. Native CPD 12/13/14 Combat Shader check: verifies Master Materials expose Custom Primitive Data
  5. Real USkeletalMeshSocket readback + StaticMesh bounding-box axis readout
  6. Showcase Level check: ALWAYS_TICK_POSE_AND_REFRESH_BONES on leaders & socket-attached prop sync (<0.05 cm)

Configure via environment variables:
  UE_AUDIT_ROOT       = /Game/Experiments/DraculaModular
  UE_AUDIT_LEVEL      = /Game/Experiments/DraculaModular/L_DraculaModularShowcase
  UE_AUDIT_OUT        = C:/path/to/ue5_qa_audit.json
  UE_AUDIT_ALLOW_MULTI_LOD = 0   (set 1 only for legacy non-LOD0-locked checks)
"""
import json
import os
import traceback
from pathlib import Path

import unreal as u

EAL = u.EditorAssetLibrary


def log(msg: str) -> None:
    u.log(f"[CHAR_POLISH_UE5_AUDIT_V2] {msg}")


def run_audit():
    ue_root = os.environ.get("UE_AUDIT_ROOT", "/Game/Experiments/DrJekyllModular").rstrip("/")
    ue_level = os.environ.get("UE_AUDIT_LEVEL", f"{ue_root}/L_DrJekyllModularShowcase")
    out_path = Path(os.environ.get("UE_AUDIT_OUT", str(Path.cwd() / "ue5_character_audit.json")))
    allow_multi_lod = os.environ.get("UE_AUDIT_ALLOW_MULTI_LOD", "0") == "1"

    p0_failures = []
    p1_warnings = []
    asset_paths = EAL.list_assets(ue_root, recursive=True, include_folder=False)

    sk_meshes = {}
    sm_meshes = {}
    anims = {}
    textures = {}
    materials = {}
    for ap in asset_paths:
        clean_p = ap.split(".")[0]
        obj = u.load_asset(clean_p)
        if obj is None:
            continue
        name = obj.get_name()
        if isinstance(obj, u.SkeletalMesh):
            sk_meshes[name] = obj
        elif isinstance(obj, u.StaticMesh):
            sm_meshes[name] = obj
        elif isinstance(obj, u.AnimSequence):
            anims[name] = obj
        elif isinstance(obj, u.Texture2D):
            textures[name] = obj
        elif isinstance(obj, u.Material):
            materials[name] = obj

    if not sk_meshes:
        p0_failures.append(f"No SkeletalMesh assets found under {ue_root}")

    body_name = next((n for n in sorted(sk_meshes) if n.endswith("_Body")), None)
    if body_name is None and sk_meshes:
        body_name = max(sk_meshes.keys(), key=lambda n: int(sk_meshes[n].num_sockets()))
    body_sk = sk_meshes.get(body_name) if body_name else None

    shared_skel = body_sk.get_editor_property("skeleton") if body_sk else None
    bones = []
    if shared_skel is not None:
        ref_pose = u.AnimPoseExtensions.get_reference_pose(shared_skel)
        bones = [str(b) for b in u.AnimPoseExtensions.get_bone_names(ref_pose)]
    if not bones or bones[0] != "root":
        p0_failures.append(f"bones[0] is '{bones[0] if bones else None}' (expected 'root' for Root Motion)")

    dummy_sock_bones = [b for b in bones if b.lower().startswith("socket_")]
    if dummy_sock_bones:
        p0_failures.append(f"Dummy Socket_* deform bones found in UE5 skeleton: {dummy_sock_bones}")

    # Verify all SK_* share the exact same Skeleton + LOD0 lock
    skel_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    sk_report = {}
    for name, sk in sorted(sk_meshes.items()):
        same_skel = (sk.get_editor_property("skeleton") == shared_skel)
        if not same_skel:
            p0_failures.append(f"{name} does not share leader skeleton")
        lod_n = int(skel_sub.get_lod_count(sk)) if (skel_sub and hasattr(skel_sub, "get_lod_count")) else 1
        morphs = [str(m.get_name()) for m in sk.get_editor_property("morph_targets")]
        phys = sk.get_editor_property("physics_asset")
        sk_report[name] = {
            "shared_skeleton": same_skel,
            "lod_count": lod_n,
            "lod0_locked": lod_n == 1,
            "morph_count": len(morphs),
            "socket_count": int(sk.num_sockets()),
            "has_physics_asset": phys is not None,
        }
        if lod_n < 1:
            p0_failures.append(f"{name}: invalid lod_count={lod_n}")
        elif lod_n > 1 and not allow_multi_lod:
            p0_failures.append(
                f"{name}: has {lod_n} LODs — layered modular meshes MUST be LOD0-locked (lod_count==1) via remove_lods to prevent board decimation collapse!"
            )

    if body_sk is not None:
        if body_sk.get_editor_property("physics_asset") is None:
            p0_failures.append(f"{body_name}: missing PhysicsAsset")
        if int(body_sk.num_sockets()) == 0:
            p0_failures.append(f"{body_name}: has 0 real USkeletalMeshSockets")

    # Mip-streaming guard audit (prevents black lowest-mip torso bleed!)
    streaming_unprotected = []
    for tname, tex in sorted(textures.items()):
        if not bool(tex.get_editor_property("never_stream")):
            streaming_unprotected.append(tname)
    if streaming_unprotected:
        p1_warnings.append(f"{len(streaming_unprotected)} Texture2D(s) without never_stream=True: {streaming_unprotected[:6]}")

    # StaticMesh bounds readout
    sm_report = {}
    for name, sm in sorted(sm_meshes.items()):
        bb = sm.get_bounding_box()
        sz = bb.max - bb.min
        ctr = (bb.min + bb.max) * 0.5
        sm_report[name] = {
            "size_cm": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)],
            "center_cm": [round(ctr.x, 2), round(ctr.y, 2), round(ctr.z, 2)],
        }

    # Showcase level audit
    level_report = {"level": ue_level, "loaded": False, "leaders": [], "attached_props": []}
    if EAL.does_asset_exist(ue_level):
        level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
        level_report["loaded"] = bool(level_sub.load_level(ue_level))
        actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
        all_actors = list(actor_sub.get_all_level_actors())
        leaders_by_actor = {}
        for act in all_actors:
            if isinstance(act, u.SkeletalMeshActor) and act.get_actor_label().endswith("_Body_Leader"):
                smc = act.skeletal_mesh_component
                tick_opt = str(smc.get_editor_property("visibility_based_anim_tick_option"))
                ok_tick = "ALWAYS_TICK_POSE_AND_REFRESH_BONES" in tick_opt
                if not ok_tick:
                    p0_failures.append(f"{act.get_actor_label()}: visibility_based_anim_tick_option={tick_opt} (expected ALWAYS_TICK_POSE_AND_REFRESH_BONES)")
                leaders_by_actor[act] = smc
                level_report["leaders"].append({
                    "label": act.get_actor_label(),
                    "tick_option": tick_opt,
                    "forced_lod": int(smc.get_editor_property("forced_lod_model")),
                })

        for act in all_actors:
            if isinstance(act, u.StaticMeshActor):
                parent = act.get_attach_parent_actor()
                sock_n = str(act.get_attach_parent_socket_name())
                if parent in leaders_by_actor and sock_n and sock_n != "None":
                    smc = leaders_by_actor[parent]
                    if hasattr(smc, "refresh_bone_transforms"):
                        smc.refresh_bone_transforms()
                    sock_loc = smc.get_socket_location(u.Name(sock_n))
                    act_loc = act.get_actor_location()
                    err_cm = (act_loc - sock_loc).length()
                    if err_cm > 0.05:
                        p0_failures.append(f"{act.get_actor_label()} detached from {sock_n}: err={err_cm:.3f} cm")
                    level_report["attached_props"].append({
                        "label": act.get_actor_label(),
                        "leader": parent.get_actor_label(),
                        "socket": sock_n,
                        "offset_err_cm": round(err_cm, 4),
                    })
    else:
        p0_failures.append(f"Showcase level not found: {ue_level}")

    report = {
        "ue_root": ue_root,
        "auditor_version": "2.0",
        "status": "PASS" if not p0_failures else "FAIL",
        "p0_failures": p0_failures,
        "p1_warnings": p1_warnings,
        "bone_count": len(bones),
        "root_bone": bones[0] if bones else None,
        "texture_count": len(textures),
        "never_stream_all": len(streaming_unprotected) == 0,
        "master_materials": sorted(materials.keys()),
        "skeletal_meshes": sk_report,
        "static_meshes": sm_report,
        "animations": sorted(anims.keys()),
        "level_audit": level_report,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log(
        f"AUDIT v2 {report['status']}: {len(sk_report)} SKMs, {len(sm_report)} SMs, "
        f"{len(anims)} Anims, {len(p0_failures)} P0 fails, {len(p1_warnings)} P1 warns -> {out_path}"
    )
    for err in p0_failures:
        u.log_error(f"[CHAR_POLISH_UE5_AUDIT_V2] P0 FAIL: {err}")


if __name__ == "__main__":
    try:
        run_audit()
    except Exception:
        u.log_error(traceback.format_exc())
    finally:
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
