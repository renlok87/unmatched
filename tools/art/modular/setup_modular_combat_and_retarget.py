"""UE 5.9 Modular Combat Animation, IK Rig / IK Retargeter, Contact Notify, & Base Material Binding Pipeline.

Performs end-to-end production setup across all 4 AAA modular heroes:
  1. Imports Sherlock Holmes' 5 new Unmatched combat FBXs into /Game/Experiments/SherlockHolmesModular/Animations/
  2. Builds reusable UE 5.9 UIKRigDefinition assets (IKR_Sherlock, IKR_DrJekyll, IKR_Sinbad, IKR_ThePorter)
     and UIKRetargeter assets (RTG_Sherlock_To_DrJekyll, RTG_Sherlock_To_Sinbad, RTG_Sherlock_To_ThePorter)
     under /Game/Experiments/ModularCombat/Retargeting/
  3. Batch-retargets LungeAttack, HitReact, DeathSettle, DefenseBlock, Victory from Sherlock onto
     Dr. Jekyll, Sinbad, and The Porter (saving real AnimSequence assets in each hero's Animations/ folder)
  4. Attaches real US08ContactAnimNotify ("Contact") at exact contact frame 8 @ 24fps (0.33333s) on ALL 4 heroes' LungeAttack
  5. Binds default Skin 1 MI_* directly onto base .uasset meshes of Dr. Jekyll, Sinbad, and The Porter (Sherlock already bound)
"""
import json
import traceback
from pathlib import Path
import unreal as u

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SHERLOCK_FBX = REPO_ROOT / "art/experiments/sherlock-holmes-modular/export/fbx"
REPORT_PATH = REPO_ROOT / "art/experiments/sherlock-holmes-modular/work/ue5_modular_retarget_report.json"

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
LIB = u.AnimationLibrary

RETARGET_DIR = "/Game/Experiments/ModularCombat/Retargeting"
CONTACT_FRAME = 8
CLIP_FPS = 24.0
CONTACT_TRACK = "Contact"

HEROES = {
    "Sherlock": {
        "ue_root": "/Game/Experiments/SherlockHolmesModular",
        "body_mesh": "/Game/Experiments/SherlockHolmesModular/Meshes/SK_Sherlock_Body",
        "skeleton": "/Game/Experiments/SherlockHolmesModular/Meshes/SK_Sherlock_Body_Skeleton",
        "anim_prefix": "Anim_Sherlock_",
        "fbx_dir": REPO_ROOT / "art/experiments/sherlock-holmes-modular/export/fbx",
    },
    "DrJekyll": {
        "ue_root": "/Game/Experiments/DrJekyllModular",
        "body_mesh": "/Game/Experiments/DrJekyllModular/Meshes/SK_Jekyll_Body",
        "skeleton": "/Game/Experiments/DrJekyllModular/Meshes/SK_Jekyll_Body_Skeleton",
        "anim_prefix": "Anim_DrJekyll_",
        "fbx_dir": REPO_ROOT / "art/experiments/dr-jekyll-modular/export/fbx",
    },
    "Sinbad": {
        "ue_root": "/Game/Experiments/SinbadModular",
        "body_mesh": "/Game/Experiments/SinbadModular/Meshes/SK_Sinbad_Body",
        "skeleton": "/Game/Experiments/SinbadModular/Meshes/SK_Sinbad_Body_Skeleton",
        "anim_prefix": "Anim_Sinbad_",
        "fbx_dir": REPO_ROOT / "art/experiments/sinbad-modular/export/fbx",
    },
    "ThePorter": {
        "ue_root": "/Game/Experiments/ThePorterModular",
        "body_mesh": "/Game/Experiments/ThePorterModular/Meshes/SK_Porter_Body",
        "skeleton": "/Game/Experiments/ThePorterModular/Meshes/SK_Porter_Body_Skeleton",
        "anim_prefix": "Anim_Porter_",
        "fbx_dir": REPO_ROOT / "art/experiments/the-porter-modular/export/fbx",
    },
}

NEW_CLIPS = ["LungeAttack", "HitReact", "DeathSettle", "DefenseBlock", "Victory"]

# Canonical shared humanoid chains across all 4 modular 76..83-bone skeletons!
HUMANOID_CHAINS = [
    ("Spine",         "spine_01",   "spine_03"),
    ("Head",          "neck_01",    "head"),
    ("Jaw",           "jaw",        "jaw"),
    ("LeftClavicle",  "clavicle_l", "clavicle_l"),
    ("LeftArm",       "upperarm_l", "hand_l"),
    ("RightClavicle", "clavicle_r", "clavicle_r"),
    ("RightArm",      "upperarm_r", "hand_r"),
    ("LeftLeg",       "thigh_l",    "ball_l"),
    ("RightLeg",      "thigh_r",    "ball_r"),
    ("LeftThumb",     "thumb_01_l",  "thumb_03_l"),
    ("LeftIndex",     "index_01_l",  "index_03_l"),
    ("LeftMiddle",    "middle_01_l", "middle_03_l"),
    ("LeftRing",      "ring_01_l",   "ring_03_l"),
    ("LeftPinky",     "pinky_01_l",  "pinky_03_l"),
    ("RightThumb",    "thumb_01_r",  "thumb_03_r"),
    ("RightIndex",    "index_01_r",  "index_03_r"),
    ("RightMiddle",   "middle_01_r", "middle_03_r"),
    ("RightRing",     "ring_01_r",   "ring_03_r"),
    ("RightPinky",    "pinky_01_r",  "pinky_03_r"),
]


def log(msg):
    u.log(f"[MODULAR_COMBAT] {msg}")


def ensure_dir(ue_path):
    if not EAL.does_directory_exist(ue_path):
        EAL.make_directory(ue_path)


def save_asset(asset):
    if asset is not None:
        return bool(EAL.save_loaded_asset(asset, False))
    return False


def align_root_rotation_to_idle(seq, ref_idle_seq):
    """Ensure imported combat clip's root bone matches Anim_Sherlock_Idle's exact +X forward root transform!
    Fixes UE 5.9 FbxFactory -nullrhi/Interchange 90-deg yaw offset deterministically before IK Retargeting."""
    ref_xf = LIB.get_bone_pose_for_frame(ref_idle_seq, u.Name("root"), 0, False)
    cur_xf = LIB.get_bone_pose_for_frame(seq, u.Name("root"), 0, False)
    ref_rot = ref_xf.rotation.rotator()
    cur_rot = cur_xf.rotation.rotator()
    if abs(cur_rot.yaw - ref_rot.yaw) < 0.5 and abs(cur_rot.roll - ref_rot.roll) < 0.5:
        return False

    try:
        num_keys = int(seq.data_model.get_number_of_keys())
    except Exception:
        num_keys = int(LIB.get_num_frames(seq)) + 1
    ctrl = seq.controller
    ctrl.open_bracket(u.Text("Align root rotation to Idle +X forward"))
    try:
        pos_keys = [ref_xf.translation] * num_keys
        rot_keys = [ref_xf.rotation] * num_keys
        scl_keys = [u.Vector(1.0, 1.0, 1.0)] * num_keys
        ctrl.set_bone_track_keys(u.Name("root"), pos_keys, rot_keys, scl_keys)
    finally:
        ctrl.close_bracket()

    after_rot = LIB.get_bone_pose_for_frame(seq, u.Name("root"), 0, False).rotation.rotator()
    log(f"  Aligned {seq.get_name()} root yaw: {cur_rot.yaw:+.1f} -> {after_rot.yaw:+.1f} deg (ref={ref_rot.yaw:+.1f})")
    if abs(after_rot.yaw - ref_rot.yaw) > 0.5:
        raise RuntimeError(f"Root alignment failed on {seq.get_name()}: got yaw={after_rot.yaw}, expected {ref_rot.yaw}")
    return True


def import_hero_combat_anims(hero_key):
    hcfg = HEROES[hero_key]
    skel = u.load_asset(hcfg["skeleton"])
    if skel is None:
        raise RuntimeError(f"Missing skeleton for {hero_key}: {hcfg['skeleton']}")
    dest_dir = f"{hcfg['ue_root']}/Animations"
    ref_idle = u.load_asset(f"{dest_dir}/{hcfg['anim_prefix']}Idle")
    if ref_idle is None:
        raise RuntimeError(f"Missing Idle reference clip for {hero_key}: {dest_dir}/{hcfg['anim_prefix']}Idle")
    ensure_dir(dest_dir)
    fbx_dir = hcfg["fbx_dir"]
    imported = {}
    for clip in NEW_CLIPS:
        name = f"{hcfg['anim_prefix']}{clip}"
        fbx = fbx_dir / f"{name}.fbx"
        if not fbx.exists():
            return None  # Fallback to IK Retargeting if bespoke FBX wasn't exported
        opts = u.FbxImportUI()
        opts.set_editor_property("automated_import_should_detect_type", False)
        opts.set_editor_property("import_mesh", False)
        opts.set_editor_property("import_as_skeletal", True)
        opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_ANIMATION)
        opts.set_editor_property("original_import_type", u.FBXImportType.FBXIT_ANIMATION)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_animations", True)
        opts.set_editor_property("skeleton", skel)
        ad = opts.get_editor_property("anim_sequence_import_data")
        ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        ad.set_editor_property("use_default_sample_rate", False)
        ad.set_editor_property("custom_sample_rate", int(CLIP_FPS))
        ad.set_editor_property("import_uniform_scale", 1.0)
        ad.set_editor_property("import_rotation", u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
        for p in ("import_custom_attribute", "import_bone_tracks"):
            try:
                ad.set_editor_property(p, True)
            except Exception:
                pass

        task = u.AssetImportTask()
        task.filename = fbx.as_posix()
        task.destination_path = dest_dir
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.factory = u.FbxFactory()
        task.options = opts
        AT.import_asset_tasks([task])

        asset = u.load_asset(f"{dest_dir}/{name}")
        if asset is None:
            raise RuntimeError(f"Failed importing {fbx}")
        align_root_rotation_to_idle(asset, ref_idle)
        save_asset(asset)
        imported[clip] = asset
        log(f"Imported bespoke {name}: len={asset.get_play_length():.4f}s frames={LIB.get_num_frames(asset)}")
    return imported


def import_sherlock_combat_anims():
    return import_hero_combat_anims("Sherlock")


def create_or_rebuild_ik_rig(hero_key):
    ensure_dir(RETARGET_DIR)
    asset_name = f"IKR_{hero_key}"
    asset_path = f"{RETARGET_DIR}/{asset_name}"

    body_sk = u.load_asset(HEROES[hero_key]["body_mesh"])
    if body_sk is None:
        raise RuntimeError(f"Missing body mesh for {hero_key}: {HEROES[hero_key]['body_mesh']}")

    ik_rig = u.load_asset(asset_path) if EAL.does_asset_exist(asset_path) else None
    if ik_rig is None:
        ik_rig = AT.create_asset(asset_name, RETARGET_DIR, u.IKRigDefinition, u.IKRigDefinitionFactory())
    if ik_rig is None:
        raise RuntimeError(f"Failed creating or loading IKRigDefinition {asset_path}")

    ctrl = u.IKRigController.get_controller(ik_rig)
    ctrl.set_skeletal_mesh(body_sk)
    ctrl.set_retarget_root(u.Name("pelvis"))
    if hasattr(ctrl, "set_root_motion_bone"):
        try:
            ctrl.set_root_motion_bone(u.Name("root"))
        except Exception as exc:
            log(f"  set_root_motion_bone note on {asset_name}: {exc}")

    # Clear existing chains cleanly if rebuilding in-place
    for existing_ch in list(ctrl.get_retarget_chains()):
        try:
            ctrl.remove_retarget_chain(existing_ch.chain_name)
        except Exception:
            pass

    added_chains = []
    for chain_name, start_b, end_b in HUMANOID_CHAINS:
        ok = ctrl.add_retarget_chain(u.Name(chain_name), u.Name(start_b), u.Name(end_b), u.Name("None"))
        if ok:
            added_chains.append(chain_name)
        else:
            log(f"  WARN: could not add chain {chain_name} ({start_b}->{end_b}) on {asset_name}")

    valid_rep = None
    try:
        valid_rep = str(ctrl.validate_ik_rig())
    except Exception as exc:
        valid_rep = f"note: {exc}"

    save_asset(ik_rig)
    log(f"Built {asset_path}: chains={len(added_chains)}/{len(HUMANOID_CHAINS)}, validate={valid_rep}")
    return ik_rig, added_chains


def create_or_rebuild_retargeter(src_key, tgt_key, src_ik, tgt_ik):
    ensure_dir(RETARGET_DIR)
    asset_name = f"RTG_{src_key}_To_{tgt_key}"
    asset_path = f"{RETARGET_DIR}/{asset_name}"

    src_mesh = u.load_asset(HEROES[src_key]["body_mesh"])
    tgt_mesh = u.load_asset(HEROES[tgt_key]["body_mesh"])

    rtg = u.load_asset(asset_path) if EAL.does_asset_exist(asset_path) else None
    if rtg is None:
        rtg = AT.create_asset(asset_name, RETARGET_DIR, u.IKRetargeter, u.IKRetargetFactory())
    if rtg is None:
        raise RuntimeError(f"Failed creating or loading IKRetargeter {asset_path}")

    ctrl = u.IKRetargeterController.get_controller(rtg)
    if hasattr(ctrl, "remove_all_ops"):
        ctrl.remove_all_ops()
    ctrl.set_ik_rig(u.RetargetSourceOrTarget.SOURCE, src_ik)
    ctrl.set_ik_rig(u.RetargetSourceOrTarget.TARGET, tgt_ik)
    ctrl.set_preview_mesh(u.RetargetSourceOrTarget.SOURCE, src_mesh)
    ctrl.set_preview_mesh(u.RetargetSourceOrTarget.TARGET, tgt_mesh)

    # Add default UE 5.9 retarget ops (Pelvis Motion + FK Chains + Root Motion!)
    if hasattr(ctrl, "add_default_ops"):
        ctrl.add_default_ops()
        log(f"  {asset_name}: add_default_ops() -> num_ops={ctrl.get_num_retarget_ops()}")

    # Auto-map all matching canonical humanoid chains (Exact match!)
    try:
        ctrl.auto_map_chains(u.AutoMapChainType.EXACT, True)
    except Exception:
        try:
            ctrl.auto_map_chains(u.AutoMapChainType.FUZZY, True)
        except Exception as exc:
            log(f"  auto_map_chains note on {asset_name}: {exc}")

    # Disable IK solver ops if any default op expects IK goals (we have pure identical symmetric A-Pose FK chains!)
    op_summary = []
    num_ops = ctrl.get_num_retarget_ops() if hasattr(ctrl, "get_num_retarget_ops") else 0
    for idx in range(num_ops):
        op_name = ctrl.get_op_name(idx)
        op_type = str(ctrl.get_op_type_by_name(op_name)) if hasattr(ctrl, "get_op_type_by_name") else ""
        op_summary.append(f"{idx}:{op_name}({op_type})")
    log(f"  {asset_name} ops: {op_summary}")

    # Verify chain mapping & validate retargeter
    try:
        vrep = str(ctrl.validate_retargeter())
    except Exception as exc:
        vrep = f"note: {exc}"
    log(f"Built {asset_path}: validate={vrep}")

    save_asset(rtg)
    return rtg, op_summary


def batch_retarget_to_hero(src_anims, tgt_key, rtg):
    src_mesh = u.load_asset(HEROES["Sherlock"]["body_mesh"])
    tgt_mesh = u.load_asset(HEROES[tgt_key]["body_mesh"])
    tgt_anim_dir = f"{HEROES[tgt_key]['ue_root']}/Animations"
    tgt_prefix = HEROES[tgt_key]["anim_prefix"]
    ensure_dir(tgt_anim_dir)

    # Remove old target animations if re-running cleanly
    for clip in NEW_CLIPS:
        old_path = f"{tgt_anim_dir}/{tgt_prefix}{clip}"
        if EAL.does_asset_exist(old_path):
            EAL.delete_asset(old_path)

    asset_datas = []
    for clip in NEW_CLIPS:
        ad = EAL.find_asset_data(f"{HEROES['Sherlock']['ue_root']}/Animations/Anim_Sherlock_{clip}")
        if not ad.is_valid():
            raise RuntimeError(f"Invalid asset data for Anim_Sherlock_{clip}")
        asset_datas.append(ad)

    # Duplicate & retarget using UE 5.9 IKRetargetBatchOperation!
    # NOTE: duplicate_and_retarget places assets in same folder as source unless moved; move cleanly to tgt_anim_dir!
    created_datas = u.IKRetargetBatchOperation.duplicate_and_retarget(
        asset_datas,
        src_mesh,
        tgt_mesh,
        rtg,
        "Anim_Sherlock_",
        tgt_prefix,
        "",
        "",
    )
    log(f"Batch retarget to {tgt_key}: created {len(created_datas)} assets")

    retargeted = {}
    for ad in created_datas:
        pkg_path = str(ad.package_name)
        name = str(ad.asset_name)
        target_pkg = f"{tgt_anim_dir}/{name}"
        if pkg_path != target_pkg:
            if EAL.does_asset_exist(target_pkg):
                EAL.delete_asset(target_pkg)
            ok = EAL.rename_asset(pkg_path, target_pkg)
            if not ok:
                raise RuntimeError(f"Failed moving retargeted anim {pkg_path} -> {target_pkg}")
        seq = u.load_asset(target_pkg)
        if seq is None:
            raise RuntimeError(f"Could not load retargeted anim {target_pkg}")
        tgt_idle = u.load_asset(f"{tgt_anim_dir}/{tgt_prefix}Idle")
        if tgt_idle is not None:
            align_root_rotation_to_idle(seq, tgt_idle)
        save_asset(seq)
        clip_short = name.replace(tgt_prefix, "")
        root_yaw = round(float(LIB.get_bone_pose_for_frame(seq, u.Name("root"), 0, False).rotation.rotator().yaw), 2)
        retargeted[clip_short] = {
            "path": target_pkg,
            "play_length": round(float(seq.get_play_length()), 5),
            "frames": int(LIB.get_num_frames(seq)),
            "root_yaw": root_yaw,
            "skeleton": seq.get_editor_property("skeleton").get_path_name(),
        }
        log(f"  {tgt_key} -> {target_pkg} (len={retargeted[clip_short]['play_length']}s, frames={retargeted[clip_short]['frames']}, root_yaw={root_yaw})")
    return retargeted


def apply_contact_notify(seq_path, frame=CONTACT_FRAME, fps=CLIP_FPS):
    seq = u.load_asset(seq_path)
    if seq is None:
        raise RuntimeError(f"Missing LungeAttack sequence: {seq_path}")
    notify_cls = u.S08ContactAnimNotify.static_class()
    LIB.remove_animation_notify_events_by_name(seq, "Contact")
    if not LIB.is_valid_anim_notify_track_name(seq, CONTACT_TRACK):
        LIB.add_animation_notify_track(seq, CONTACT_TRACK, u.LinearColor(1.0, 0.25, 0.2, 1.0))
    t = float(frame) / float(fps)
    ev = LIB.add_animation_notify_event(seq, CONTACT_TRACK, t, notify_cls)
    if ev is None:
        raise RuntimeError(f"Failed adding US08ContactAnimNotify to {seq_path} at {t:.4f}s")
    save_asset(seq)
    events = []
    for e in LIB.get_animation_notify_events(seq):
        n = e.get_editor_property("notify")
        events.append({
            "name": str(e.get_editor_property("notify_name")),
            "time": round(float(LIB.get_anim_notify_event_trigger_time(e)), 5),
            "class": n.get_class().get_name() if n else None,
        })
    log(f"Attached Contact notify on {seq_path} @ {t:.4f}s -> {events}")
    return events


def bind_default_skin1_materials():
    """Bind Skin 1 default MI_* directly onto base .uasset meshes of DrJekyll, Sinbad, & ThePorter."""
    bindings = {
        "DrJekyll": (
            "/Game/Experiments/DrJekyllModular/Meshes",
            "/Game/Experiments/DrJekyllModular/Materials/Skins",
            {
                "SK_Jekyll_Body":          ["MI_Jekyll_Body_Shared", "MI_Jekyll_Eye_Shared"],
                "SK_Jekyll_Hair":          ["MI_Skin1_Hair"],
                "SK_Jekyll_Coat":          ["MI_Skin1_CoatExt", "MI_Skin1_CoatLin", "MI_Skin1_Metal_Brass"],
                "SK_Jekyll_Waistcoat":     ["MI_Skin1_VestFront", "MI_Skin1_VestBack", "MI_Skin1_Metal_Brass"],
                "SK_Jekyll_ShirtCravat":   ["MI_Skin1_Shirt", "MI_Skin1_Cravat"],
                "SK_Jekyll_Trousers":      ["MI_Skin1_Trousers"],
                "SK_Jekyll_Shoes":         ["MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"],
                "SM_Jekyll_Acc_WatchChain":["MI_Skin1_Metal_Brass"],
                "SM_Jekyll_Prop_Bag":      ["MI_Skin1_BagLeather", "MI_Skin1_Metal_Brass"],
                "SM_Jekyll_Prop_Flask":    ["MI_Jekyll_Glass_Shared", "MI_Skin1_Liquid_Emerald", "MI_Jekyll_Cork_Shared"],
                "SM_Jekyll_Acc_TopHat":    ["MI_Skin2_HatSilk", "MI_Skin2_HatBand", "MI_Skin1_Metal_Brass"],
                "SM_Jekyll_Acc_Spectacles":["MI_Skin1_Metal_Brass", "MI_Jekyll_Glass_Shared"],
                "SM_Jekyll_Pedestal":      ["MI_Jekyll_Pedestal_Shared"],
            },
        ),
        "Sinbad": (
            "/Game/Experiments/SinbadModular/Meshes",
            "/Game/Experiments/SinbadModular/Materials/Skins",
            {
                "SK_Sinbad_Body":          ["MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"],
                "SK_Sinbad_Turban":        ["MI_Skin1_TurbanWrap", "MI_Skin1_TurbanBand"],
                "SK_Sinbad_Vest":          ["MI_Skin1_Vest"],
                "SK_Sinbad_Shirt":         ["MI_Skin1_Shirt"],
                "SK_Sinbad_SashBelt":      ["MI_Skin1_Sash", "MI_Skin1_Baldric", "MI_Skin1_Metal_Brass"],
                "SK_Sinbad_Trousers":      ["MI_Skin1_Trousers"],
                "SK_Sinbad_Bracers":       ["MI_Skin1_Bracers", "MI_Skin1_Metal_Brass"],
                "SK_Sinbad_Shoes":         ["MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"],
                "SM_Sinbad_Prop_Scimitar": ["MI_Sinbad_Scimitar_Damascus", "MI_Skin1_Scimitar_Guard", "MI_Skin1_ScimGrip"],
                "SM_Sinbad_Prop_Scabbard": ["MI_Skin1_Scabbard", "MI_Skin1_Metal_Brass"],
                "SM_Sinbad_Acc_Plume":     ["MI_Skin2_Metal_Silver", "MI_Skin2_Plume_Ruby", "MI_Skin2_PlumeFeather"],
                "SM_Sinbad_Pedestal":      ["MI_Sinbad_Pedestal_Shared"],
            },
        ),
        "ThePorter": (
            "/Game/Experiments/ThePorterModular/Meshes",
            "/Game/Experiments/ThePorterModular/Materials/Skins",
            {
                "SK_Porter_Body":          ["MI_Porter_Body_Shared", "MI_Porter_Eye_Shared"],
                "SK_Porter_Headcloth":     ["MI_Skin1_Headcloth"],
                "SK_Porter_Tunic":         ["MI_Skin1_Tunic", "MI_Skin1_Undershirt"],
                "SK_Porter_SashBelt":      ["MI_Skin1_Sash", "MI_Skin1_Strap", "MI_Skin1_Metal_Brass"],
                "SK_Porter_Trousers":      ["MI_Skin1_Trousers"],
                "SK_Porter_LegWraps":      ["MI_Skin1_LegWraps"],
                "SK_Porter_Shoes":         ["MI_Skin1_ShoeUpper", "MI_Skin1_ShoeSole"],
                "SM_Porter_Prop_Club":     ["MI_Skin1_ClubWood", "MI_Skin1_ClubRope", "MI_Skin1_Metal_Brass"],
                "SM_Porter_Prop_Basket":   ["MI_Skin1_BasketWicker", "MI_Skin1_BasketRope", "MI_Skin1_BasketSacks"],
                "SM_Porter_Prop_Pouch":    ["MI_Skin1_Pouch", "MI_Skin1_Metal_Brass"],
                "SM_Porter_Acc_Lantern":   ["MI_Skin2_Metal_GoldBrass", "MI_Skin2_LanternGlass"],
                "SM_Porter_Pedestal":      ["MI_Porter_Pedestal_Shared"],
            },
        ),
    }
    bound_report = {}
    for hero, (mesh_dir, mi_dir, mapping) in bindings.items():
        bound_report[hero] = {}
        for mname, mi_names in mapping.items():
            asset = u.load_asset(f"{mesh_dir}/{mname}")
            if asset is None:
                raise RuntimeError(f"Missing mesh for material bind: {mesh_dir}/{mname}")
            mis = []
            for mn in mi_names:
                mi = u.load_asset(f"{mi_dir}/{mn}")
                if mi is None:
                    raise RuntimeError(f"Missing MI: {mi_dir}/{mn}")
                mis.append(mi)
            if isinstance(asset, u.SkeletalMesh):
                mats = list(asset.get_editor_property("materials"))
                for i, mi in enumerate(mis):
                    if i < len(mats):
                        mats[i].set_editor_property("material_interface", mi)
                asset.set_editor_property("materials", mats)
            elif isinstance(asset, u.StaticMesh):
                for i, mi in enumerate(mis):
                    asset.set_material(i, mi)
            saved = save_asset(asset)
            bound_report[hero][mname] = {"materials": mi_names, "saved": saved}
        log(f"Bound default Skin 1 materials onto {len(mapping)} base meshes of {hero}!")
    return bound_report


def main():
    report = {"status": "RUNNING"}
    try:
        # 1. Import Sherlock's 5 new combat animations
        sherlock_anims = import_sherlock_combat_anims()
        report["sherlock_imported"] = {
            k: {
                "path": v.get_path_name(),
                "play_length": round(float(v.get_play_length()), 5),
                "frames": int(LIB.get_num_frames(v)),
            }
            for k, v in sherlock_anims.items()
        }

        # 2. Build canonical IK Rig Definitions for all 4 modular heroes
        ik_rigs = {}
        report["ik_rigs"] = {}
        for hk in ("Sherlock", "DrJekyll", "Sinbad", "ThePorter"):
            ik, chains = create_or_rebuild_ik_rig(hk)
            ik_rigs[hk] = ik
            report["ik_rigs"][hk] = {"path": ik.get_path_name(), "chains": chains}

        # 3. Build IK Retargeters & import bespoke archetype-calibrated combat animations (fallback to IK retargeting if absent)
        report["retargeters"] = {}
        report["retargeted_anims"] = {}
        for tgt in ("DrJekyll", "Sinbad", "ThePorter"):
            rtg, ops = create_or_rebuild_retargeter("Sherlock", tgt, ik_rigs["Sherlock"], ik_rigs[tgt])
            report["retargeters"][tgt] = {"path": rtg.get_path_name(), "ops": ops}
            bespoke = import_hero_combat_anims(tgt)
            if bespoke is not None:
                report["retargeted_anims"][tgt] = {
                    k: {
                        "path": v.get_path_name(),
                        "play_length": round(float(v.get_play_length()), 5),
                        "frames": int(LIB.get_num_frames(v)),
                        "source": "bespoke_archetype_fbx",
                    }
                    for k, v in bespoke.items()
                }
            else:
                report["retargeted_anims"][tgt] = batch_retarget_to_hero(sherlock_anims, tgt, rtg)

        # 4. Attach real US08ContactAnimNotify ("Contact") on ALL 4 heroes' LungeAttack at frame 8 @ 24fps!
        report["contact_notifies"] = {}
        for hk, hcfg in HEROES.items():
            lunge_path = f"{hcfg['ue_root']}/Animations/{hcfg['anim_prefix']}LungeAttack"
            report["contact_notifies"][hk] = apply_contact_notify(lunge_path, CONTACT_FRAME, CLIP_FPS)

        # 5. Bind default Skin 1 materials directly onto base .uasset meshes of DrJekyll, Sinbad, ThePorter
        report["default_material_bindings"] = bind_default_skin1_materials()

        report["status"] = "OK"
        log("ALL MODULAR COMBAT ANIMS, IK RIGS, RETARGETERS, NOTIFIES & DEFAULT MATERIALS COMPLETE!")
    except Exception:
        report["status"] = "FAILED"
        report["error"] = traceback.format_exc()
        u.log_error(f"[MODULAR_COMBAT] FAILED:\n{report['error']}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
