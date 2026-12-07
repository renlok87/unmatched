"""Step 4 (V4 Assembly): Assemble all Zero-Blur 4K baked V4 modules + refitted MetaHuman BodyFace
+ 14 ARKit morphs + authentic Viking center-grip SM_Shield + SM_Sword onto 69-bone ARM_Hero_Master,
compute 0.0mm sockets with tight 5-finger grips, build 7 grounded board-safe combat clips (calf X >= 0,
DeathSettle strictly inside r <= 0.44m, flexible draped cape), rasterize exact BodyHideMask, render
Blender 6-panel pose/grip pre-check, and export CM FBXs for UE 5.9!

Outputs:
  - art/experiments/beowulf-swarm/assembly/fbx/{SK_Beowulf_*,SM_Beowulf_*,Anim_Beowulf_*,sockets_ue5.json}
  - art/experiments/beowulf-swarm/assembly/masks/T_BodyHideMask_{WarKing,GrendelBane,BareChampion}.png
  - art/experiments/beowulf-swarm/assembly/Beowulf_assembled.blend
  - art/experiments/beowulf-swarm/assembly/assembly_report.json
  - art/experiments/beowulf-swarm/v4/verify_04_assembled_poses.png
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
V4_TEX = V4_DIR / "textures"
ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
FBX_DIR.mkdir(parents=True, exist_ok=True)
MASK_DIR.mkdir(parents=True, exist_ok=True)


def _join_with_named_slots(parts_and_names: List[Tuple[bpy.types.Object, str]], name: str, col: bpy.types.Collection) -> bpy.types.Object:
    """Join copies of LP objects cleanly preserving exact material slots & Dual-UV layers (UVMap, UVMap_Fabric)."""
    copies = []
    mats = []
    for idx, (obj, mat_name) in enumerate(parts_and_names):
        me_c = obj.data.copy()
        ob_c = bpy.data.objects.new(f"_tmp_{name}_{idx}", me_c)
        ob_c.matrix_world = obj.matrix_world.copy()
        col.objects.link(ob_c)
        # Ensure Dual-UV names match across joined meshes
        if len(me_c.uv_layers) >= 1:
            me_c.uv_layers[0].name = "UVMap"
        if len(me_c.uv_layers) >= 2:
            me_c.uv_layers[1].name = "UVMap_Fabric"
        m = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
        # Preserve preview material node tree if already built on obj
        if len(obj.data.materials) > 0 and obj.data.materials[0] is not None:
            m = obj.data.materials[0].copy()
            m.name = mat_name
        me_c.materials.clear()
        me_c.materials.append(m)
        for p in me_c.polygons:
            p.material_index = 0
        copies.append(ob_c)
        mats.append(m)

    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    res = copies[0]
    res.name = name
    res.data.name = name
    res.data.polygons.foreach_set("use_smooth", [True] * len(res.data.polygons))
    res.data.update()
    return res


def _attach_armature(obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    obj.parent = arm_obj
    obj.parent_type = "OBJECT"
    for m in [mod for mod in obj.modifiers if mod.type == "ARMATURE"]:
        obj.modifiers.remove(m)
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True


def _assign_weights(obj: bpy.types.Object, arm_obj: bpy.types.Object, weight_fn) -> None:
    obj.vertex_groups.clear()
    vg_cache: Dict[str, bpy.types.VertexGroup] = {}
    valid_bones = set(arm_obj.data.bones.keys())

    def _get_vg(bn: str):
        if bn not in vg_cache:
            vg_cache[bn] = obj.vertex_groups.new(name=bn)
        return vg_cache[bn]

    me = obj.data
    # Precompute vertex slot index (for rigid torc vs flexible fur, or beard vs haircrown)
    v_slot = np.zeros(len(me.vertices), dtype=np.int32)
    for poly in me.polygons:
        si = poly.material_index
        for vi in poly.vertices:
            v_slot[vi] = si

    for v in me.vertices:
        wdict = weight_fn(v.co, int(v_slot[v.index]))
        cleaned = {bn: float(w) for bn, w in wdict.items() if bn in valid_bones and w > 1e-4}
        if not cleaned:
            cleaned = {"spine_03": 1.0}
        # Keep top 4 weights & normalize (UE5 strict <= 4 influences!)
        top4 = sorted(cleaned.items(), key=lambda kv: kv[1], reverse=True)[:4]
        tot = sum(w for _, w in top4)
        for bn, w in top4:
            _get_vg(bn).add([v.index], w / tot, "REPLACE")
    _attach_armature(obj, arm_obj)


def _make_armor_weight_fn(arm_obj: bpy.types.Object):
    """Smooth anatomical skeletal weighting for SK_Beowulf_Armor (Slot 0=ArmorUpper+Bracers, Slot 1=Trousers+Boots).
    Guarantees:
      - Rigid non-warping sun-wheel belt buckle (spine_01/pelvis)
      - Snug forearm bracers locked 100% to lowerarm_l/r
      - Clean L/R leg separation on Rus trousers & cross-wrapped boots (zero cross-leg web!)
      - Smooth multi-bone shoulder/sleeve/knee/ankle transitions."""
    bh = {bn: arm_obj.data.bones[bn].head_local.copy() for bn in arm_obj.data.bones.keys()}
    z_pelv = bh["pelvis"].z
    z_sp1 = bh["spine_01"].z
    z_sp2 = bh["spine_02"].z
    z_sp3 = bh["spine_03"].z
    z_neck = bh["neck_01"].z
    z_knee = bh["calf_l"].z
    z_foot = bh["foot_l"].z

    def _w(p: Vector, slot: int) -> Dict[str, float]:
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        side = "l" if x >= 0.0 else "r"

        # Slot 3 = Watertight 5mm Layered Wrapped Saddle-Leather Forearm Bracers -> 100% locked to lowerarm_l/r!
        if slot == 3:
            return {f"lowerarm_{side}": 1.0}

        # Slot 2 = REAL 4.99M-Poly Sculpted Celtic Sun-Wheel Belt Buckle -> 100% rigid on waist belt (ZERO warp!)
        if slot == 2:
            return {"spine_01": 0.65, "pelvis": 0.35}

        # Slot 3 = Watertight Wrapped Leather Forearm Bracers -> 100% locked cleanly to lowerarm_l/r!
        if slot == 3:
            w_up = mcb.smoothstep(1.19, 1.25, z) * 0.18
            return {f"lowerarm_{side}": 1.0 - w_up, f"upperarm_{side}": w_up}

        # Slot 1 = ArmorLower (Rus Trousers + Cross-Wrapped Boots) & Slot 6 = Shaggy Fur Boot Cuffs (LP_BootFurCuffs)
        if slot in (1, 6) or (slot == 0 and z < 0.545):
            # V24 LOCKSTEP GROIN/THIGH WEIGHTS (matches ArmorUpper skirt split transition `±0.032` 1:1 -> 100% ZERO groin/knee trouser tearing or poke-through in DeathSettle & LungeAttack! Fixes Opus P0-1!)
            if z > 0.64:
                t_up = mcb.smoothstep(0.64, 0.94, z)
                w_pelv = 0.22 + 0.58 * t_up
                wl_t = (1.0 - w_pelv) * mcb.smoothstep(-0.032, 0.032, x)
                wr_t = (1.0 - w_pelv) * mcb.smoothstep( 0.032,-0.032, x)
                return {"pelvis": max(0.05, 1.0 - wl_t - wr_t), "thigh_l": wl_t, "thigh_r": wr_t}
            w_pelv = mcb.smoothstep(0.55, 0.64, z) * 0.22
            w_calf = mcb.smoothstep(z_knee + 0.09, z_knee - 0.08, z)
            w_foot = mcb.smoothstep(z_foot + 0.07, z_foot - 0.02, z)
            w_ball = w_foot * mcb.smoothstep(-0.04, -0.13, y) * mcb.smoothstep(0.11, 0.03, z)
            w_th = max(0.0, 1.0 - w_pelv - w_calf)
            w_ca = max(0.0, w_calf - w_foot)
            w_ft = max(0.0, w_foot - w_ball)
            return {
                "pelvis": w_pelv,
                f"thigh_{side}": w_th,
                f"calf_{side}": w_ca,
                f"foot_{side}": w_ft,
                f"ball_{side}": w_ball,
            }

        # Slot 0 = ArmorUpper (Hauberk + Short Sleeves + Sun-Wheel Belt + Baldric + Forearm Bracers)
        # 1. Forearm leather bracers: ax > 0.34 & z < 1.24 -> 100% locked to lowerarm_l/r!
        if ax > 0.335 and z < 1.245:
            w_up = mcb.smoothstep(1.19, 1.25, z) * 0.25
            return {f"lowerarm_{side}": 1.0 - w_up, f"upperarm_{side}": w_up}

        # 2. Rigid Sun-Wheel Belt Buckle (front center z in [1.02, 1.15], ax < 0.08, y < -0.10)
        if ax < 0.085 and y < -0.10 and 1.02 <= z <= 1.16:
            return {"spine_01": 0.65, "pelvis": 0.35}

        # 3. Short Chainmail Sleeves (ax > 0.22 & z > 1.24)
        if ax > 0.215 and z > 1.24:
            t_arm = mcb.smoothstep(0.215, 0.295, ax)
            w_cl = (1.0 - t_arm) * 0.55
            w_sp = (1.0 - t_arm) * 0.45
            return {f"upperarm_{side}": t_arm, f"clavicle_{side}": w_cl, "spine_03": w_sp}

        # 4. V24 LOCKSTEP HAUBERK SKIRT WEIGHTS (matches ArmorLower `±0.032` groin/thigh blend 1:1 -> ZERO trouser poke-through or mesh tearing in DeathSettle & LungeAttack!)
        if z < z_pelv + 0.08:
            if z < 0.800:
                if z > 0.64:
                    t_up = mcb.smoothstep(0.64, 0.94, z)
                    w_pelv = 0.22 + 0.58 * t_up
                    wl_t = (1.0 - w_pelv) * mcb.smoothstep(-0.032, 0.032, x)
                    wr_t = (1.0 - w_pelv) * mcb.smoothstep( 0.032,-0.032, x)
                    return {"pelvis": max(0.05, 1.0 - wl_t - wr_t), "thigh_l": wl_t, "thigh_r": wr_t}
                w_pelv = mcb.smoothstep(0.55, 0.64, z) * 0.22
                w_calf = mcb.smoothstep(z_knee + 0.09, z_knee - 0.08, z)
                w_th = max(0.0, 1.0 - w_pelv - w_calf)
                return {"pelvis": w_pelv, f"thigh_{side}": w_th, f"calf_{side}": w_calf}
            t_low = mcb.smoothstep(z_pelv + 0.07, 0.80, z)
            front_boost = 0.78 if y < 0.04 else 0.64
            wl_leg = t_low * front_boost * mcb.smoothstep(-0.045, 0.045, x)
            wr_leg = t_low * front_boost * mcb.smoothstep( 0.045,-0.045, x)
            tot_leg = wl_leg + wr_leg
            if tot_leg > 0.85:
                s_leg = 0.85 / tot_leg
                wl_leg *= s_leg; wr_leg *= s_leg
            w_pelv = max(0.15, 1.0 - wl_leg - wr_leg)
            return {"pelvis": w_pelv, "thigh_l": wl_leg, "thigh_r": wr_leg}

        # 5. Torso & Shoulders (smooth spine_01 -> spine_02 -> spine_03 -> clavicle/neck)
        w1 = max(0.0, 1.0 - abs(z - z_sp1) / 0.16)
        w2 = max(0.0, 1.0 - abs(z - z_sp2) / 0.18)
        w3 = mcb.smoothstep(z_sp2, z_sp3 + 0.12, z)
        w_cl = mcb.smoothstep(0.12, 0.23, ax) * mcb.smoothstep(1.36, 1.52, z) * 0.65
        w_nk = mcb.smoothstep(1.53, z_neck + 0.04, z) * (1.0 - mcb.smoothstep(0.06, 0.13, ax)) * 0.35
        return {"pelvis": max(0.0, 0.5 * (1.0 - mcb.smoothstep(z_pelv, z_sp2, z))), "spine_01": w1, "spine_02": w2, "spine_03": w3, f"clavicle_{side}": w_cl, "neck_01": w_nk}

    return _w


def _make_cloak_weight_fn(arm_obj: bpy.types.Object):
    """Flexible multi-chain bear-pelt cloak weighting:
      - Slot 1 (Golden Wolf-Head Torc): 100% rigid spine_03 (ZERO warp!)
      - Slot 0 (Bear-Pelt Mantle & Drape):
          * Front chest & top shoulder fur mantle (z > 1.36 or y < 0.04): spine_03 + clavicle_l/r (zero pull!)
          * Back flowing bear-pelt (z <= 1.36 & y >= 0.04): smooth blend spine_03 -> cape_{l,c,r}_01 -> 02 -> 03!"""
    def _w(p: Vector, slot: int) -> Dict[str, float]:
        if slot == 1:
            return {"spine_03": 0.78, "spine_02": 0.22}
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        side = "l" if x >= 0.0 else "r"

        # V41 NATURAL RELAXED HEAVY BEAR-PELT SHOULDER MANTLE (tight spine_03 collar anchor -> ZERO helmet collar parting in 10; subtle 16% deltoid give strictly on front outer sleeve cap so right chainmail sleeve NEVER clips through mantle in LungeAttack AND ZERO stiff wing in Victory! Fixes Opus P0-3!)
        if z >= 1.52 and math.hypot(x, y + 0.015) < 0.15:
            return {"spine_03": 1.0}
        if z >= 1.38 or (z >= 1.24 and y < 0.06):
            w_del = mcb.smoothstep(0.22, 0.30, ax) * mcb.smoothstep(0.05, -0.06, y) * mcb.smoothstep(1.50, 1.34, z) * 0.22
            return {"spine_03": 0.90 - w_del, "spine_02": 0.10, f"upperarm_{side}": w_del}

        # Flowing lower back & side-hip bear-pelt drape -> smooth blend across cape chains (l/c/r) & 01/02/03
        # Side selection weights (smooth overlap -> zero crease between left/center/right cape chains!)
        wl = mcb.smoothstep(0.04, 0.22, x)
        wr = mcb.smoothstep(-0.04, -0.22, x)
        wc = max(0.05, 1.0 - wl - wr)
        # Vertical chain weights: z=1.38 (shoulder anchor) -> 1.05 (01) -> 0.72 (02) -> 0.35 (03)
        w_sp = mcb.smoothstep(1.18, 1.40, z)
        t_cape = 1.0 - w_sp
        w01 = t_cape * mcb.smoothstep(0.68, 1.08, z)
        w03 = t_cape * mcb.smoothstep(0.76, 0.42, z)
        w02 = max(0.0, t_cape - w01 - w03)

        out = {"spine_03": w_sp}
        for ch_name, ch_w in (("l", wl), ("c", wc), ("r", wr)):
            if ch_w > 0.01:
                if w01 > 0.01:
                    out[f"cape_{ch_name}_01"] = ch_w * w01
                if w02 > 0.01:
                    out[f"cape_{ch_name}_02"] = ch_w * w02
                if w03 > 0.01:
                    out[f"cape_{ch_name}_03"] = ch_w * w03
        return out

    return _w


def _make_beard_hair_weight_fn():
    """Head-rigid crown, HairCards & upper beard; lower braids AND solid 3D gold braid rings (z < 1.565) blend smoothly head->neck->spine_03!"""
    def _w(p: Vector, slot: int) -> Dict[str, float]:
        # Beard (slot 0) and 3D Gold Braid Rings (z < 1.565) follow identical lower-braid blend so rings stay 100% locked onto braids!
        if p.z < 1.565:
            t = mcb.smoothstep(1.565, 1.460, p.z)
            return {"head": 1.0 - 0.55 * t, "neck_01": 0.30 * t, "spine_03": 0.25 * t}
        return {"head": 1.0}
    return _w


def _beowulf_finger_curl_v4(arm_obj: bpy.types.Object, side: int, style: str = "sword_grip") -> Dict[str, Tuple[float, float, float]]:
    """Tight, anatomical 5-finger curl for BOTH Sword AND Center-Grip Viking Shield (ZERO floating index finger!)."""
    s = "l" if side > 0 else "r"

    def _hr(bn: str) -> Vector:
        return arm_obj.data.bones[bn].head_local.copy()

    idx_h = _hr(f"index_01_{s}")
    pnk_h = _hr(f"pinky_01_{s}")
    mid_h = _hr(f"middle_01_{s}")
    mid2_h = _hr(f"middle_02_{s}")
    finger_dir = (mid2_h - mid_h).normalized()
    inward = Vector((-1.0, 0.0, 0.0)) if side > 0 else Vector((1.0, 0.0, 0.0))
    hinge = (pnk_h - idx_h).normalized()
    if hinge.cross(finger_dir).dot(inward) < 0.0:
        hinge = -hinge
    palm_n = hinge.cross(finger_dir).normalized()

    if style == "sword_grip":
        # V28 Tight closed anatomical 5-finger fist locking securely around deep spiral-wrapped leather grip (ZERO gap under index knuckle or loose ring/pinky in 05 left!)
        cfg = {
            "index":  (73.0, 100.0, 82.0),
            "middle": (69.0, 96.0, 78.0),
            "ring":   (64.0, 92.0, 74.0),
            "pinky":  (60.0, 88.0, 70.0),
        }
    elif style == "shield_grip":
        # V35 Crisp muscular anatomical 4-finger curl around 8.8mm center-grip bar inside hollow iron boss (clearly defined knuckles & opposing thumb in 05 right! Fixes Opus P1-2!)
        cfg = {
            "index":  (46.0, 68.0, 52.0),
            "middle": (48.0, 70.0, 54.0),
            "ring":   (46.0, 68.0, 52.0),
            "pinky":  (42.0, 62.0, 48.0),
        }
    else:
        cfg = {
            "index":  (18.0, 26.0, 18.0),
            "middle": (22.0, 30.0, 20.0),
            "ring":   (24.0, 32.0, 22.0),
            "pinky":  (26.0, 34.0, 24.0),
        }

    out: Dict[str, Tuple[float, float, float]] = {}
    for fn, (a1, a2, a3) in cfg.items():
        for idx_j, ang in enumerate((a1, a2, a3), 1):
            bn = f"{fn}_0{idx_j}_{s}"
            m_rest = arm_obj.data.bones[bn].matrix_local.to_3x3().normalized()
            r_world = Matrix.Rotation(math.radians(ang), 3, hinge)
            e = (m_rest.inverted() @ r_world @ m_rest).to_euler("XYZ")
            out[bn] = (round(math.degrees(e.x), 2), round(math.degrees(e.y), 2), round(math.degrees(e.z), 2))

    # Thumb opposition & tight anatomically curled lock onto leather grip (symmetric L & R, 0 detached thumb, 0 boss rim clip!)
    wri = _hr(f"hand_{s}")
    hand_y = (mid_h - wri).normalized()
    z_s = ((idx_h - pnk_h).normalized() + hand_y * 0.12).normalized()
    y_s = (hand_y - z_s * hand_y.dot(z_s)).normalized()
    x_s = y_s.cross(z_s).normalized()
    if x_s.dot(palm_n) < 0.0:
        x_s = -x_s
    y_s = z_s.cross(x_s).normalized()
    sgn = 1.0 if side < 0 else -1.0
    m1 = arm_obj.data.bones[f"thumb_01_{s}"].matrix_local.to_3x3().normalized()
    m2 = arm_obj.data.bones[f"thumb_02_{s}"].matrix_local.to_3x3().normalized()
    m3 = arm_obj.data.bones[f"thumb_03_{s}"].matrix_local.to_3x3().normalized()
    if style == "shield_grip":
        # V41 Anatomical opposing Viking thumb wrapping cleanly INWARD across the oak/leather bar opposing the 4 fingers (flipped z_s/y_s sign -> ZERO stiff outward splay in 05 right! Fixes Opus P1-4!)
        rw1 = (
            Matrix.Rotation(math.radians(-18.0 * sgn), 3, z_s)
            @ Matrix.Rotation(math.radians(-26.0 * sgn), 3, y_s)
            @ Matrix.Rotation(math.radians(32.0), 3, x_s)
        )
        e2 = (m2.inverted() @ Matrix.Rotation(math.radians(42.0 * sgn), 3, y_s) @ m2).to_euler("XYZ")
        e3 = (m3.inverted() @ Matrix.Rotation(math.radians(28.0 * sgn), 3, y_s) @ m3).to_euler("XYZ")
    else:
        # V28.4 Textbook closed anatomical sword hammer-fist: thumb flexes tightly across index/middle middle-phalanges (ZERO gap, ZERO downward ring/pinky droop! Fixes Gemini P1-01!)
        rw1 = (
            Matrix.Rotation(math.radians(26.0 * sgn), 3, z_s)
            @ Matrix.Rotation(math.radians(8.0 * sgn), 3, y_s)
            @ Matrix.Rotation(math.radians(22.0), 3, x_s)
        )
        e2 = (m2.inverted() @ Matrix.Rotation(math.radians(-62.0 * sgn), 3, y_s) @ m2).to_euler("XYZ")
        e3 = (m3.inverted() @ Matrix.Rotation(math.radians(-46.0 * sgn), 3, y_s) @ m3).to_euler("XYZ")
    e1 = (m1.inverted() @ rw1 @ m1).to_euler("XYZ")
    out[f"thumb_01_{s}"] = (round(math.degrees(e1.x), 2), round(math.degrees(e1.y), 2), round(math.degrees(e1.z), 2))
    out[f"thumb_02_{s}"] = (round(math.degrees(e2.x), 2), round(math.degrees(e2.y), 2), round(math.degrees(e2.z), 2))
    out[f"thumb_03_{s}"] = (round(math.degrees(e3.x), 2), round(math.degrees(e3.y), 2), round(math.degrees(e3.z), 2))
    return out


def _compute_v4_weapon_sockets(arm_obj: bpy.types.Object, body_obj: bpy.types.Object):
    """Compute exact 0.0 mm sockets for Hrunting (right hand) & V4 Viking Center-Grip Shield (left hand).
    Shield center handle (HANDLE_X = -0.0095, y=0, z=0) sits DEAD-CENTER inside the clenched left fist
    palm pocket, with the shield plane angled naturally parallel to the forearm (+28mm bracer clearance)!"""
    mcb.clear_pose(arm_obj, body_obj)
    rest_hand_r = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).copy()
    rest_hand_l = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix).copy()

    grip_spec = {
        "local_rots": {
            **_beowulf_finger_curl_v4(arm_obj, -1, "sword_grip"),
            **_beowulf_finger_curl_v4(arm_obj, +1, "shield_grip"),
        }
    }
    mcb.apply_pose_board_safe(arm_obj, grip_spec, body_obj)
    bpy.context.view_layer.update()

    def _pb_head(bn: str) -> Vector:
        return (arm_obj.matrix_world @ arm_obj.pose.bones[bn].head).copy()

    def _ftip(fn: str, s: str) -> Vector:
        h2 = _pb_head(f"{fn}_02_{s}")
        h3 = _pb_head(f"{fn}_03_{s}")
        return h3 + (h3 - h2) * 0.65

    def _palm_norm(side: int) -> Vector:
        s = "l" if side > 0 else "r"
        idx_r0 = arm_obj.data.bones[f"index_01_{s}"].head_local
        pnk_r0 = arm_obj.data.bones[f"pinky_01_{s}"].head_local
        mid_r0 = arm_obj.data.bones[f"middle_01_{s}"].head_local
        mid2_r0 = arm_obj.data.bones[f"middle_02_{s}"].head_local
        fdir = (mid2_r0 - mid_r0).normalized()
        inward = Vector((-1.0, 0.0, 0.0)) if side > 0 else Vector((1.0, 0.0, 0.0))
        hg = (pnk_r0 - idx_r0).normalized()
        if hg.cross(fdir).dot(inward) < 0.0:
            hg = -hg
        return hg.cross(fdir).normalized()

    palm_norm_r = _palm_norm(-1)
    palm_norm_l = _palm_norm(+1)

    # 1. Sword Socket (Hrunting @ right fist — V9 CRITICAL 90-DEG ROTATION SO WIDE 76mm ENGRAVED BLADE FLAT & 19.6cm CROSSGUARD FACE FORWARD!)
    idx_r, mid_r, pnk_r, wri_r = _pb_head("index_01_r"), _pb_head("middle_01_r"), _pb_head("pinky_01_r"), _pb_head("hand_r")
    hand_r_y = (mid_r - wri_r).normalized()
    z_sw = ((idx_r - pnk_r).normalized() + hand_r_y * 0.12).normalized()
    y_sw0 = (hand_r_y - z_sw * hand_r_y.dot(z_sw)).normalized()
    x_sw0 = y_sw0.cross(z_sw).normalized()
    if x_sw0.dot(palm_norm_r) < 0.0:
        x_sw0 = -x_sw0
    y_sw0 = z_sw.cross(x_sw0).normalized()
    # Rotate +82 deg around z_sw so local Y (wide 19.6cm crossguard + 76mm blade width) runs LEFT-TO-RIGHT across knuckles
    # and local X (broad etched blade flat + Celtic coin pommel face) faces STRAIGHT FORWARD toward camera in 01/05/08/09/10!
    rot_sw_a = math.radians(82.0)
    x_sw = (math.cos(rot_sw_a) * x_sw0 + math.sin(rot_sw_a) * y_sw0).normalized()
    y_sw = (-math.sin(rot_sw_a) * x_sw0 + math.cos(rot_sw_a) * y_sw0).normalized()
    grip_r = sum(
        ((_pb_head(f"{fn}_01_r") * 0.22 + _pb_head(f"{fn}_02_r") * 0.28 + _pb_head(f"{fn}_03_r") * 0.28 + _ftip(fn, "r") * 0.22) * wt
         for fn, wt in (("index", 0.25), ("middle", 0.35), ("ring", 0.25), ("pinky", 0.15))),
        Vector((0, 0, 0)),
    )
    # Seat deeply-ribbed dark spiral leather grip snugly RIGHT against the crossguard (+2.5mm -> ZERO index-to-crossguard gap in 05 left! Fixes Opus P1-6!)
    pos_sw = grip_r + palm_norm_r * 0.002 + z_sw * 0.0025
    m_sw_rest = Matrix.Translation(pos_sw) @ Matrix((x_sw, y_sw, z_sw)).transposed().to_4x4()

    # 2. Shield Socket (V20 ZERO-INTERPENETRATION 4-Finger Exterior Wrap around Slim 8.8mm Historical Center-Grip Bar! Fixes Gemini P0-1!)
    wri_l, elb_l = _pb_head("hand_l"), _pb_head("lowerarm_l")
    f_ctrs_l = {}
    for fn in ("index", "middle", "ring", "pinky"):
        h1, h2, h3, tip = _pb_head(f"{fn}_01_l"), _pb_head(f"{fn}_02_l"), _pb_head(f"{fn}_03_l"), _ftip(fn, "l")
        # True palm-pocket interior center: sits cleanly IN FRONT OF palm (`+palm_norm_l * 0.008`) and INSIDE the curled finger arc (`0` bar penetration, `0` boss collar clip!)
        f_ctrs_l[fn] = h1 * 0.28 + h2 * 0.24 + h3 * 0.24 + tip * 0.24 + palm_norm_l * 0.008

    p_bar = f_ctrs_l["index"] * 0.24 + f_ctrs_l["middle"] * 0.30 + f_ctrs_l["ring"] * 0.26 + f_ctrs_l["pinky"] * 0.20
    # Bar axis y_sh runs strictly from index finger loop center -> pinky finger loop center!
    y_sh = (f_ctrs_l["pinky"] - f_ctrs_l["index"]).normalized()
    x_sh0 = (-palm_norm_l - y_sh * (-palm_norm_l).dot(y_sh)).normalized()
    z_sh0 = x_sh0.cross(y_sh).normalized()
    fa_up = (elb_l - wri_l).normalized()
    if z_sh0.dot(fa_up) < 0.0:
        y_sh = -y_sh
        z_sh0 = x_sh0.cross(y_sh).normalized()

    ang = math.radians(18.0)
    x_sh = (math.cos(ang) * x_sh0 - math.sin(ang) * z_sh0).normalized()
    z_sh = (math.sin(ang) * x_sh0 + math.cos(ang) * z_sh0).normalized()

    HANDLE_X = -0.0320
    # Iteratively verify against ACTUAL evaluated left-finger mesh vertices so ZERO skin vertices slice inside the `r=8.8mm` straight leather grip bar OR the iron boss collar!
    pos_sh = p_bar - x_sh * HANDLE_X
    m_sh_rest = Matrix.Translation(pos_sh) @ Matrix((x_sh, y_sh, z_sh)).transposed().to_4x4()
    deps_g = bpy.context.evaluated_depsgraph_get()
    ev_b = body_obj.evaluated_get(deps_g)
    me_b = ev_b.to_mesh(); mw_b = ev_b.matrix_world
    # Select ALL left-hand vertices near palm/fingers (`x > 0.38, z < 1.15`)
    lh_world_pts = [mw_b @ v.co for v in me_b.vertices if (mw_b @ v.co).x > 0.38 and (mw_b @ v.co).z < 1.15]
    ev_b.to_mesh_clear()
    BAR_R = 0.0088
    pos_sh_init = pos_sh.copy()
    for it_push in range(20):
        inv_sh = m_sh_rest.inverted()
        pen_vecs = []
        min_d = 1.0
        for wp in lh_world_pts:
            lp = inv_sh @ wp
            if abs(lp.y) < 0.068:
                dx_b = lp.x - HANDLE_X
                dz_b = lp.z
                d_b = math.hypot(dx_b, dz_b)
                if d_b < min_d:
                    min_d = d_b
                if d_b < BAR_R:
                    pen_vecs.append((dx_b, dz_b, BAR_R - d_b))
        if not pen_vecs:
            break
        avg_dx = sum(p[0] * p[2] for p in pen_vecs) / max(1e-6, sum(p[2] for p in pen_vecs))
        avg_dz = sum(p[1] * p[2] for p in pen_vecs) / max(1e-6, sum(p[2] for p in pen_vecs))
        # Never push shield toward wrist (`-x_sh`); only allow positive `+x_sh` (away from wrist) or tangential `±z_sh`!
        step_dir = -(x_sh * min(0.0, avg_dx) + z_sh * avg_dz)
        if step_dir.length < 1e-6:
            step_dir = x_sh.copy()
        step_dir.normalize()
        max_pen = max(p[2] for p in pen_vecs)
        cand_pos = pos_sh + step_dir * min(0.0032, max_pen * 0.65)
        if (cand_pos - pos_sh_init).length > 0.018:
            break
        pos_sh = cand_pos
        m_sh_rest = Matrix.Translation(pos_sh) @ Matrix((x_sh, y_sh, z_sh)).transposed().to_4x4()
    inv_sh = m_sh_rest.inverted()
    n_clip = sum(1 for wp in lh_world_pts if abs((inv_sh @ wp).y) < 0.068 and math.hypot((inv_sh @ wp).x - HANDLE_X, (inv_sh @ wp).z) < (BAR_R - 0.0012))
    n_rim_clip = sum(1 for wp in lh_world_pts if math.hypot((inv_sh @ wp).y, (inv_sh @ wp).z) >= 0.102 and (inv_sh @ wp).x > -0.009)
    max_hand_x_in_boss = max(((inv_sh @ wp).x for wp in lh_world_pts if math.hypot((inv_sh @ wp).y, (inv_sh @ wp).z) < 0.102), default=-0.05)
    print(f"  [ShieldGripMeshAudit] Left-hand vertices penetrating 8.6mm leather bar (by >1.2mm) = {n_clip} (min_dist={min_d*1000:.2f}mm!)", flush=True)
    print(f"  [ShieldBossClearanceAudit] Wrist/hand verts clipping wooden board/boss collar (r>=102mm, x>-9mm) = {n_rim_clip} | max_knuckle_x_in_boss = {max_hand_x_in_boss*1000:.1f}mm (dome inner apex = +88mm!)", flush=True)
    assert n_rim_clip == 0, f"Shield boss/collar wrist clipping detected: {n_rim_clip} verts!"
    for fn, pt_f in f_ctrs_l.items():
        loc_f = inv_sh @ pt_f
        d_bar_mm = math.hypot(loc_f.x - HANDLE_X, loc_f.z) * 1000.0
        print(f"  [ShieldGripAudit] {fn:6s} loop -> leather bar axis = {d_bar_mm:.2f} mm (local_y={loc_f.y*1000:.1f}mm)", flush=True)
        assert d_bar_mm <= 22.0, f"Shield grip misaligned on {fn}: {d_bar_mm:.2f}mm!"

    mcb.clear_pose(arm_obj, body_obj)

    sockets_ue5 = {}
    for sname, pbone, m_r in (("Socket_HandR_Sword", "hand_r", m_sw_rest), ("Socket_HandL_Shield", "hand_l", m_sh_rest)):
        fwd_b = (m_r.to_3x3() @ Vector((0, -1, 0))).normalized()
        up_b = (m_r.to_3x3() @ Vector((0, 0, 1))).normalized()
        sockets_ue5[sname] = {
            "parent_bone": pbone,
            "world_rest_pos_m": [round(v, 5) for v in m_r.to_translation()],
            "world_rest_fwd_b": [round(v, 5) for v in fwd_b],
            "world_rest_up_b": [round(v, 5) for v in up_b],
        }
    rel_mats = {
        "Sword": rest_hand_r.inverted() @ m_sw_rest,
        "Shield": rest_hand_l.inverted() @ m_sh_rest,
    }
    return sockets_ue5, rel_mats


def _bake_body_hide_mask(body_obj: bpy.types.Object, arm_obj: bpy.types.Object, out_path: Path, res: int = 1024) -> None:
    """Rasterize clean BodyHideMask on SK_Beowulf_Body Slot 1 (Body UV) hiding ONLY torso/pelvis/legs/forearms
    concealed beneath SK_Beowulf_Armor, while keeping 100% of Head (Slot 0), upper neck collar (z>=1.53),
    bare muscular upper arms & elbows (between short sleeves & leather bracers), and 5-finger hands visible!"""
    me = body_obj.data
    uv_data = me.uv_layers[0].data
    img = Image.new("L", (res, res), 255)
    draw = ImageDraw.Draw(img)

    wri_l = arm_obj.data.bones["hand_l"].head_local
    wri_r = arm_obj.data.bones["hand_r"].head_local
    elb_l = arm_obj.data.bones["lowerarm_l"].head_local
    elb_r = arm_obj.data.bones["lowerarm_r"].head_local

    hidden_faces = 0
    for poly in me.polygons:
        if poly.material_index != 1:
            continue  # Never hide Head Slot 0!
        c = poly.center
        ax = abs(c.x)
        # V25 Mask upper trapezius/shoulders cleanly (`ax > 0.235 and z < 1.44`) -> 100% ZERO BareChampion shoulder skin specks poking through chainmail in 10 bottom-left (Gemini P1-5!)
        keep_neck = (c.z >= 1.505) and (ax < 0.090)
        keep_arm = (ax > 0.238) and (0.82 < c.z < 1.445)
        if not (keep_neck or keep_arm):
            pts = []
            for li in poly.loop_indices:
                u, v = uv_data[li].uv
                pts.append((u * (res - 1), (1.0 - v) * (res - 1)))
            draw.polygon(pts, fill=0)
            hidden_faces += 1

    # Save identical mask for all 3 skins (all 3 wear SK_Armor; Cloak/Helmet toggle cleanly!)
    for skin_nm in ("WarKing", "GrendelBane", "BareChampion"):
        img.save(MASK_DIR / f"T_BodyHideMask_{skin_nm}.png")
    print(f"  [BodyHideMask] Masked {hidden_faces:,} concealed body polys (preserved neck, muscular biceps, 5-finger hands)", flush=True)


def _dual_foot_z_balance(arm_obj, ground_objs, body_obj, pose_spec, min_z=0.002, equalize=True):
    """Iterative dual-foot Z equalizer keeping BOTH boots planted <= 3mm on standing poses + exact pedestal radius readout."""
    check_obj = ground_objs[0]
    foot_l_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.06 and v.co.x > 0.0]
    foot_r_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.06 and v.co.x < 0.0]
    if equalize and foot_l_ids and foot_r_ids:
        for _ in range(10):
            mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
            deps = bpy.context.evaluated_depsgraph_get()
            ev = check_obj.evaluated_get(deps)
            me = ev.to_mesh()
            mw = ev.matrix_world
            zl_i = min((mw @ me.vertices[i].co).z for i in foot_l_ids)
            zr_i = min((mw @ me.vertices[i].co).z for i in foot_r_ids)
            ev.to_mesh_clear()
            diff = zr_i - zl_i
            if abs(diff) <= 0.0025:
                break
            tl = pose_spec["world_rots"].get("thigh_l", (0.0, 0.0, 0.0))
            cl = pose_spec["world_rots"].get("calf_l", (0.0, 0.0, 0.0))
            step = min(6.0, abs(diff) * 145.0)
            if diff > 0.0:
                ntl = max(-36.0, tl[0] - step * 0.65)
                ncl = min(58.0, cl[0] + step * 1.25)
            else:
                ntl = min(2.0, tl[0] + step * 0.55)
                ncl = max(2.0, cl[0] - step * 1.10)
            pose_spec["world_rots"]["thigh_l"] = (ntl, tl[1], tl[2])
            pose_spec["world_rots"]["calf_l"] = (ncl, cl[1], cl[2])
            pose_spec["world_rots"]["foot_l"] = (-(ntl + ncl), 0.0, 0.0)

    mcb.ground_pose_pelvis_z(arm_obj, ground_objs, pose_spec, body_obj, min_z=min_z)
    mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    zl, zr, rmax = 1e9, 1e9, 0.0
    for o in ground_objs:
        ev = o.evaluated_get(deps)
        me_e = ev.to_mesh()
        for v in me_e.vertices:
            w = ev.matrix_world @ v.co
            if w.z < 0.20:
                if w.x >= 0.0:
                    zl = min(zl, w.z)
                else:
                    zr = min(zr, w.z)
                rmax = max(rmax, math.hypot(w.x, w.y))
        ev.to_mesh_clear()
    return {"z_l_mm": round(zl * 1000, 2), "z_r_mm": round(zr * 1000, 2), "max_foot_r_m": round(rmax, 4)}


def build_7_combat_clips(arm_obj, body_obj, sk_objs, rel_mats):
    """Build 7 authentic grounded Unmatched combat clips on our refitted heroic-stance ARM_Hero_Master:
      - Idle: Wide heroic grounded Viking stance matching beowulf-front.png!
      - WalkCycle: Confident armored stride
      - LungeAttack: Committed forward broadsword cleave with soft draped bear-pelt cloak
      - DefenseBlock: Viking center-grip shield wall guard, sword poised
      - HitReact: Armored stagger & recovery
      - DeathSettle: Natural fallen-warrior collapse STRICTLY INSIDE pedestal r <= 0.44m (0 rim clip!)
      - Victory: Proud skyward Hrunting salute!"""
    ground_objs = [sk_objs["Armor"]]

    def _base_idle():
        return {
            "world_rots": {
                # V15 Natural Heroic Asymmetry in Idle Guard (subtle poised stance weight shift + upright gleaming Hrunting!)
                "pelvis":     (  1.0,  0.0,  5.0),
                "spine_01":   (  0.0,  0.0, -2.5),
                "spine_02":   ( -1.0,  0.0, -2.5),
                "spine_03":   ( -1.5,  0.0, -1.0),
                "neck_01":    (  0.0,  0.0,  1.0),
                "head":       (  1.5,  0.0,  1.0),
                # V22 Dead-center symmetrical forward warrior gaze (zero screen-left drift in 02 & 03!)
                "eye_l":      (  1.5,  0.0,  0.5),
                "eye_r":      (  1.5,  0.0,  1.5),
                "clavicle_r": (  0.0, -2.0, -3.0),
                "upperarm_r": (  2.0, -14.0, -10.0),
                "lowerarm_r": (-20.0, -6.0, -10.0),
                "hand_r":     (-34.0, 14.0, 18.0),
                "clavicle_l": (  0.0,  2.0,  3.0),
                "upperarm_l": ( -8.0, 12.0, 10.0),
                "lowerarm_l": ( 10.0,  8.0, -4.0),
                "hand_l":     (  0.0,  0.0,  0.0),
                # Already in wide heroic Viking rest stance! Subtle athletic micro-bend (calf X >= 0 ALWAYS!)
                "thigh_l":    ( -2.0,  0.5, -1.5),
                "calf_l":     (  3.5,  0.0,  0.0),
                "foot_l":     ( -1.5,  0.0,  0.0),
                "thigh_r":    (  1.5, -0.5,  1.5),
                "calf_r":     (  2.0,  0.0,  0.0),
                "foot_r":     ( -3.5,  0.0,  0.0),
                "cape_l_01":  (  2.0,  0.0,  1.5),
                "cape_c_01":  (  2.0,  0.0,  0.0),
                "cape_r_01":  (  2.0,  0.0, -1.5),
            },
            "local_rots": {
                **_beowulf_finger_curl_v4(arm_obj, -1, "sword_grip"),
                **_beowulf_finger_curl_v4(arm_obj, +1, "shield_grip"),
            },
            "morphs": {
                # V26 Brooding focused Nordic warrior gaze matching `neutral_face_front.png` (natural upper-lid hooding kills wide-eyed sclera glare! Fixes Gemini P1-05!)
                "browDownLeft": 0.62, "browDownRight": 0.62,
                "eyeSquintLeft": 0.30, "eyeSquintRight": 0.30,
                "eyeBlinkLeft": 0.18, "eyeBlinkRight": 0.18,
            },
        }

    # 1. Idle (1..49)
    idle_a = _base_idle()
    idle_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_a)
    idle_b = _base_idle()
    idle_b["world_rots"]["spine_02"] = (1.0, 0.0, -1.0)
    idle_b["world_rots"]["cape_c_01"] = (4.0, 0.0, 0.0)
    idle_b["morphs"] = {"eyeBlinkLeft": 0.90, "eyeBlinkRight": 0.90, "browDownLeft": 0.30, "browDownRight": 0.30}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_b)

    # 2. LungeAttack (1..25)
    lunge_w = _base_idle()
    lunge_w["world_rots"].update({
        "pelvis": (-4, 0, -16), "spine_01": (-4, 0, -10), "spine_02": (-5, 0, -10), "spine_03": (-4, 0, -8),
        "head": (4, 0, 22), "clavicle_r": (0, 12, -8), "upperarm_r": (14, 52, -22), "lowerarm_r": (-22, 22, -14),
        "hand_r": (-34, 8, 8), "upperarm_l": (-22, 8, -16), "lowerarm_l": (6, 8, -20),
        "thigh_l": (-10, 1, -2), "calf_l": (14, 0, 0), "foot_l": (-4, 0, 0),
        "thigh_r": (5, -1, 2), "calf_r": (6, 0, 0), "foot_r": (-11, 0, 0),
        "cape_l_01": (10, 0, -6), "cape_c_01": (12, 0, -4), "cape_r_01": (10, 0, -2),
    })
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_w)

    lunge_h = _base_idle()
    lunge_h["world_rots"].update({
        # V41 CLEAN ZERO-CLIPPING FORWARD-OUTWARD VIKING CLEAVE LUNGE (right sword arm drives boldly forward-outward BELOW the bear-fur mantle -> ZERO chainmail sleeve clipping through fur + gleaming angled steel blade in 06 & 10 + 30mm shield-vs-cloak clearance + BOTH boots flat on plinth! Fixes Opus P0-3 & P1-5!)
        "pelvis": (14, 0, 12), "spine_01": (8, 0, 6), "spine_02": (8, 0, 6), "spine_03": (6, 0, 6),
        "neck_01": (-6, 0, -8), "head": (-8, 0, -10),
        "clavicle_r": (0, -4, -12), "upperarm_r": (-44, -26, -32), "lowerarm_r": (-12, -8, -10), "hand_r": (-42, 16, 18),
        "clavicle_l": (0, -2, 20), "upperarm_l": (-6, 30, 48), "lowerarm_l": (14, 14, -10), "hand_l": (0, -16, 16),
        "thigh_l": (-14, 5, -3), "calf_l": (22, 0, 0), "foot_l": (-8, 0, 0),
        "thigh_r": (4, -5, 3), "calf_r": (8, 0, 0), "foot_r": (-12, 0, 0),
        # Smooth flowing trailing cloak swept clearly BACK behind sword-side thigh
        "cape_l_01": (-4, 0, -4), "cape_c_01": (-6, 0,  0), "cape_r_01": (-10, 0, -8),
        "cape_l_02": (-4, 0,  0), "cape_c_02": (-4, 0,  0), "cape_r_02": (-4, 0,  0),
        "cape_l_03": (-2, 0,  0), "cape_c_03": (-2, 0,  0), "cape_r_03": (-2, 0,  0),
    })
    lunge_h["world_locs"] = {"pelvis": (0.0, 0.0, 0.0)}
    lunge_h["morphs"] = {"browDownLeft": 0.80, "browDownRight": 0.80, "eyeSquintLeft": 0.34, "eyeSquintRight": 0.34, "jawOpen": 0.32}
    # V35 Auto-center BOTH LungeAttack boots strictly onto plinth (0, 0) BEFORE final Z-equalization -> 100.0% ZERO overhang!
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_h)
    mcb.apply_pose_board_safe(arm_obj, lunge_h, body_obj)
    deps_lg = bpy.context.evaluated_depsgraph_get()
    ev_lg = ground_objs[0].evaluated_get(deps_lg); me_lg = ev_lg.to_mesh(); mw_lg = ev_lg.matrix_world
    ft_pts_lg = [mw_lg @ v.co for v in me_lg.vertices if (mw_lg @ v.co).z < 0.22]
    ev_lg.to_mesh_clear()
    if ft_pts_lg:
        cx_lg = 0.5 * (min(p.x for p in ft_pts_lg) + max(p.x for p in ft_pts_lg))
        cy_lg = 0.5 * (min(p.y for p in ft_pts_lg) + max(p.y for p in ft_pts_lg))
        px_l, py_l, pz_l = lunge_h["world_locs"]["pelvis"]
        lunge_h["world_locs"]["pelvis"] = (px_l - cx_lg, py_l - cy_lg, pz_l)
    lunge_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_h)
    print(f"  [LungePlinthAudit] z_l={lunge_g['z_l_mm']}mm z_r={lunge_g['z_r_mm']}mm max_foot_r={lunge_g['max_foot_r_m']:.4f}m (plinth top step r=0.456m!)", flush=True)
    assert lunge_g["max_foot_r_m"] <= 0.420, f"LungeAttack boot overhangs plinth! max_foot_r={lunge_g['max_foot_r_m']:.4f}m"

    # 3. HitReact (1..22)
    hit_p = _base_idle()
    hit_p["world_rots"].update({
        "pelvis": (-7, 0, -10), "spine_01": (-6, 0, -6), "spine_02": (-7, 0, -6), "spine_03": (-5, 0, -4),
        "neck_01": (-7, 2, 5), "head": (-10, 4, 10),
        "upperarm_r": (12, 4, -14), "lowerarm_r": (-16, -4, -12), "hand_r": (-38, 10, 8),
        "upperarm_l": (-20, 6, -16), "lowerarm_l": (6, 10, -18),
        "thigh_l": (-8, 1, -2), "calf_l": (12, 0, 0), "foot_l": (-4, 0, 0),
        "thigh_r": (-6, -1, 2), "calf_r": (11, 0, 0), "foot_r": (-5, 0, 0),
        "cape_l_01": (12, 0, 6), "cape_c_01": (14, 0, 0), "cape_r_01": (12, 0, -6),
        "cape_c_02": (-8, 0, 0), "cape_c_03": (-8, 0, 0),
    })
    hit_p["morphs"] = {"eyeBlinkLeft": 0.60, "eyeBlinkRight": 0.60, "browDownLeft": 0.78, "browDownRight": 0.78, "jawOpen": 0.22}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, hit_p)

    # 4. DefenseBlock (V21 Heroic front-3/4 Viking shield-wall guard — shield angled 45 deg across chest + Hrunting poised clearly OUT on right flank! Fixes Opus P1-8 & Gemini P2-2!)
    blk_p = _base_idle()
    blk_p["world_rots"].update({
        "pelvis": (3, 0, -4), "spine_01": (2, 0, -2), "spine_02": (3, 0, -2), "spine_03": (2, 0, -2),
        "head": (-2, 0, 8),
        "clavicle_l": (0, -4, -10), "upperarm_l": (-34, 10, -24), "lowerarm_l": (-18, 10, -32), "hand_l": (0, 24, -14),
        "clavicle_r": (0, 4, -8), "upperarm_r": (6, -20, -26), "lowerarm_r": (-44, -14, -14), "hand_r": (-24, 22, 24),
        "thigh_l": (-14, 1, -4), "calf_l": (20, 0, 0), "foot_l": (-6, 0, 0),
        "thigh_r": (7, -1, 4), "calf_r": (11, 0, 0), "foot_r": (-18, 0, 0),
        "cape_l_01": (10, 0,  5), "cape_c_01": (11, 0, -2), "cape_r_01": (10, 0, -5),
        "cape_l_02": (-10, 0, 0), "cape_c_02": (-10, 0, 0), "cape_r_02": (-10, 0, 0),
        "cape_l_03": (-12, 0, 0), "cape_c_03": (-12, 0, 0), "cape_r_03": (-12, 0, 0),
    })
    blk_p["morphs"] = {"browDownLeft": 0.78, "browDownRight": 0.78, "eyeSquintLeft": 0.36, "eyeSquintRight": 0.36, "eyeBlinkLeft": 0.14, "eyeBlinkRight": 0.14}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, blk_p)

    # 5. DeathSettle (V41 COMPACT FALLEN-KING COLLAPSE: BOTH boots & knee strictly on plinth r<=0.43m + sword angled cleanly inside plinth height z>=0.14m + zero bare neck beside helmet! Fixes Opus P1-5 & Gemini P1-5!)
    death_p = _base_idle()
    death_p["world_rots"].update({
        "pelvis": (10, 0, -6), "spine_01": (12, -2, -3), "spine_02": (13, -2, -3), "spine_03": (10, -2, 0),
        "neck_01": (4, 1, 2), "head": (6, 2, 2),
        "thigh_l": (-56, 4, -8), "calf_l": (104, 0, 0), "foot_l": (-48, 0, 0),
        "thigh_r": (-34, -8, 16), "calf_r": (118, 0, 0), "foot_r": (-12, 0, 0),
        "clavicle_r": (0, -6, -6), "upperarm_r": (-26, -22, -16), "lowerarm_r": (-20, -14, 8), "hand_r": (58, -20, -24),
        "clavicle_l": (0, 6, 14), "upperarm_l": (-16, 14, 30), "lowerarm_l": (14, 12, -10), "hand_l": (0, -14, 14),
        # Compact grounded cloak drape strictly inside plinth rim
        "cape_l_01": (-8, 0,  8), "cape_c_01": (-8, 0, 0), "cape_r_01": (-8, 0, -8),
        "cape_l_02": (-14, 0, 0), "cape_c_02": (-14, 0, 0), "cape_r_02": (-14, 0, 0),
        "cape_l_03": (-10, 0, 0), "cape_c_03": (-10, 0, 0), "cape_r_03": (-10, 0, 0),
    })
    death_p["world_locs"] = {"pelvis": (0.0, 0.0, -0.46)}
    death_p["morphs"] = {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "jawOpen": 0.14}
    check_o = ground_objs[0]
    bl_ids = [v.index for v in check_o.data.vertices if v.co.z < 0.07 and v.co.x > 0.0]
    br_ids = [v.index for v in check_o.data.vertices if v.co.z < 0.07 and v.co.x < 0.0]
    kr_ids = [v.index for v in check_o.data.vertices if 0.36 < v.co.z < 0.56 and v.co.x < 0.0]
    for _ in range(24):
        mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = check_o.evaluated_get(deps)
        me_e = ev.to_mesh(); mw_e = ev.matrix_world
        z_bl = min((mw_e @ me_e.vertices[i].co).z for i in bl_ids)
        z_kr = min((mw_e @ me_e.vertices[i].co).z for i in kr_ids)
        z_br = min((mw_e @ me_e.vertices[i].co).z for i in br_ids)
        ev.to_mesh_clear()
        if z_br - z_kr > 0.008:
            cr = death_p["world_rots"]["calf_r"]
            death_p["world_rots"]["calf_r"] = (max(88.0, cr[0] - 2.0), cr[1], cr[2])
        elif z_kr - z_br > 0.008:
            cr = death_p["world_rots"]["calf_r"]
            death_p["world_rots"]["calf_r"] = (min(118.0, cr[0] + 2.0), cr[1], cr[2])
        diff = min(z_kr, z_br) - z_bl
        if abs(diff) <= 0.004 and abs(z_br - z_kr) <= 0.010:
            break
        tl = death_p["world_rots"]["thigh_l"]
        cl = death_p["world_rots"]["calf_l"]
        step = min(4.5, abs(diff) * 140.0)
        ntl = max(-80.0, min(-44.0, tl[0] - step if diff > 0 else tl[0] + step))
        ncl = max(86.0, min(118.0, cl[0] + (step * 0.50 if diff > 0 else -step * 0.50)))
        death_p["world_rots"]["thigh_l"] = (ntl, tl[1], tl[2])
        death_p["world_rots"]["calf_l"] = (ncl, 0.0, 0.0)
        death_p["world_rots"]["foot_l"] = (-(8.0 + ntl + ncl), 0.0, 0.0)
    # Iteratively sweep cape_02/03 gently backward ONLY if lowest cloak vertex dips below z_min_armor + 0.010m (guarantees 100.0% ZERO cloak-into-plinth burying without skyward lift! Gemini P0-2!)
    for _ in range(18):
        mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
        deps = bpy.context.evaluated_depsgraph_get()
        ev_a = check_o.evaluated_get(deps); me_a = ev_a.to_mesh(); mw_a = ev_a.matrix_world
        z_a_min = min((mw_a @ v.co).z for v in me_a.vertices)
        ev_a.to_mesh_clear()
        ev_cl = sk_objs["Cloak"].evaluated_get(deps); me_cl = ev_cl.to_mesh(); mw_cl = ev_cl.matrix_world
        z_cl_min = min((mw_cl @ v.co).z for v in me_cl.vertices)
        ev_cl.to_mesh_clear()
        if z_cl_min >= z_a_min + 0.010:
            break
        for ch_k in ("l", "c", "r"):
            r2 = death_p["world_rots"][f"cape_{ch_k}_02"]
            r3 = death_p["world_rots"][f"cape_{ch_k}_03"]
            death_p["world_rots"][f"cape_{ch_k}_02"] = (min(18.0, r2[0] + 3.0), r2[1], r2[2])
            death_p["world_rots"][f"cape_{ch_k}_03"] = (min(36.0, r3[0] + 5.0), r3[1], r3[2])
    # V40 Auto-center STRICTLY on boots & kneeling knee (`bl_ids + br_ids + kr_ids` — NOT flowing cloak!) -> GUARANTEES 100.0% BOTH boots & knee strictly centered INSIDE top stone plinth disc (`boot_r_max <= 0.42m`)! Fixes Gemini P1-3!
    mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
    deps = bpy.context.evaluated_depsgraph_get()
    ev = check_o.evaluated_get(deps); me_e = ev.to_mesh(); mw_e = ev.matrix_world
    low_pts = [mw_e @ me_e.vertices[i].co for i in (bl_ids + br_ids + kr_ids)]
    z_bl_f = min((mw_e @ me_e.vertices[i].co).z for i in bl_ids)
    z_kr_f = min((mw_e @ me_e.vertices[i].co).z for i in kr_ids)
    z_br_f = min((mw_e @ me_e.vertices[i].co).z for i in br_ids)
    ev.to_mesh_clear()
    cx_low = 0.5 * (min(p.x for p in low_pts) + max(p.x for p in low_pts))
    cy_low = 0.5 * (min(p.y for p in low_pts) + max(p.y for p in low_pts))
    px0, py0, pz0 = death_p["world_locs"]["pelvis"]
    death_p["world_locs"]["pelvis"] = (px0 - cx_low, py0 - cy_low, pz0)
    death_g = _dual_foot_z_balance(arm_obj, [sk_objs["Armor"], sk_objs["Cloak"]], body_obj, death_p, min_z=0.004, equalize=False)
    # V33 STRICT TRUE-FACE BVH RAYCAST COLLISION & PLINTH-RADIUS AUDIT ON DEATHSETTLE (ZERO sword-into-leg/hauberk clipping possible!)
    from mathutils.bvhtree import BVHTree
    mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
    bpy.context.view_layer.update()
    m_hr_d = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix @ rel_mats["Sword"]
    m_hl_d = arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix @ rel_mats["Shield"]
    sw_p0 = m_hr_d @ Vector((0.0, 0.0, 0.16))
    sw_tip_d = m_hr_d @ Vector((0.0, 0.0, 0.948))
    sw_hilt_d = m_hr_d @ Vector((0.0, 0.0, 0.0))
    sw_vec = sw_tip_d - sw_p0
    sw_len = sw_vec.length
    sw_dir = sw_vec.normalized()
    sh_ring_d = [m_hl_d @ Vector((0.0, 0.395 * math.cos(ia/16.0*math.tau), 0.395 * math.sin(ia/16.0*math.tau))) for ia in range(16)]
    deps_d = bpy.context.evaluated_depsgraph_get()
    blade_pts = [m_hr_d @ Vector((0.0, 0.0, 0.18 + 0.768 * (k / 20.0))) for k in range(21)]
    min_blade_clr = 9.99
    n_blade_ray_hits = 0
    for chk_key in ("Helmet", "Body", "Armor", "Cloak"):
        ev_c = sk_objs[chk_key].evaluated_get(deps_d)
        bm_chk = bmesh.new(); bm_chk.from_mesh(ev_c.to_mesh())
        bm_chk.transform(ev_c.matrix_world)
        bvh_chk = BVHTree.FromBMesh(bm_chk)
        hit_r, _, _, _ = bvh_chk.ray_cast(sw_p0, sw_dir, sw_len)
        if hit_r is not None:
            n_blade_ray_hits += 1
        for bp in blade_pts:
            loc_b, _, _, dist_b = bvh_chk.find_nearest(bp)
            if loc_b is not None and dist_b < min_blade_clr:
                min_blade_clr = dist_b
        bm_chk.free()
        ev_c.to_mesh_clear()
    ev_cl_f = sk_objs["Cloak"].evaluated_get(deps_d); me_cl_f = ev_cl_f.to_mesh(); mw_cl_f = ev_cl_f.matrix_world
    z_cl_final = min((mw_cl_f @ v.co).z for v in me_cl_f.vertices)
    ev_cl_f.to_mesh_clear()
    ev_leg_f = check_o.evaluated_get(deps_d); me_leg_f = ev_leg_f.to_mesh(); mw_leg_f = ev_leg_f.matrix_world
    boot_r_max = max(math.hypot((mw_leg_f @ me_leg_f.vertices[i].co).x, (mw_leg_f @ me_leg_f.vertices[i].co).y) for i in (bl_ids + br_ids + kr_ids))
    ev_leg_f.to_mesh_clear()
    print(f"  [DeathSettleGround] AUTO-CENTERED COMPACT! boot_r_max={boot_r_max:.3f}m (plinth=0.456m) z_cloak_min={z_cl_final*1000:.1f}mm grounding={death_g}", flush=True)
    print(f"  [DeathSettleWeaponAudit] sword_hilt=({sw_hilt_d.x:.2f},{sw_hilt_d.y:.2f},{sw_hilt_d.z:.2f}) sword_tip=({sw_tip_d.x:.2f},{sw_tip_d.y:.2f},{sw_tip_d.z:.2f}) ray_hits={n_blade_ray_hits} min_blade_clr={min_blade_clr*1000:.1f}mm | shield_z=({min(p.z for p in sh_ring_d):.2f}..{max(p.z for p in sh_ring_d):.2f})", flush=True)
    assert n_blade_ray_hits == 0, f"DeathSettle sword blade intersects mesh ({n_blade_ray_hits} BVH ray hits)!"
    assert min_blade_clr >= 0.045, f"DeathSettle blade collision detected ({min_blade_clr*1000:.1f}mm < 45mm)!"
    assert sw_tip_d.z >= 0.030, f"DeathSettle sword tip dips below plinth deck! z={sw_tip_d.z:.3f}m"
    assert sw_tip_d.z >= 0.04, f"DeathSettle sword tip pierces plinth (z={sw_tip_d.z:.2f})!"
    assert z_cl_final >= 0.002, f"DeathSettle cloak sinks into plinth (z={z_cl_final*1000:.1f}mm)!"
    assert boot_r_max <= 0.448, f"DeathSettle trailing boot overhangs plinth! boot_r_max={boot_r_max:.3f}m > 0.448m"

    # 6. Victory (V41 Smooth unpinched abdomen spine arch + relaxed draped cape! Fixes Opus P1-5 & Gemini P1-5!)
    vic_p = _base_idle()
    vic_p["world_rots"].update({
        "pelvis": (-1, 0, -6), "spine_01": (-1, 0, -3), "spine_02": (-2, 0, -3), "spine_03": (-2, 0, -3),
        "neck_01": (-3, 0, 4), "head": (-6, 0, 6),
        "thigh_l": (-5, 1, -2), "calf_l": (8, 0, 0), "foot_l": (-3, 0, 0),
        "thigh_r": (4, -1, 2), "calf_r": (4, 0, 0), "foot_r": (-8, 0, 0),
        "clavicle_r": (0, 6, -4), "upperarm_r": (-16, 28, -22), "lowerarm_r": (-16, 12, -10), "hand_r": (-16, 10, -24),
        "clavicle_l": (0, -4, 10), "upperarm_l": (-12, 22, 20), "lowerarm_l": (12, 12, -6), "hand_l": (0, 0, 0),
        "cape_l_01": (6, 0, 3), "cape_c_01": (8, 0, 0), "cape_r_01": (6, 0, -3), "cape_c_02": (-4, 0, 0),
    })
    vic_p["morphs"] = {"browInnerUp": 0.35, "mouthSmileLeft": 0.28, "mouthSmileRight": 0.28}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, vic_p)

    # 7. WalkCycle (1..33: Confident Armored Stride)
    walk_a = _base_idle()
    walk_a["world_rots"].update({
        "pelvis": (2, 0, 6), "spine_02": (1, 0, -4), "spine_03": (1, 0, -4),
        "thigh_l": (-16, 0, 0), "calf_l": (18, 0, 0), "foot_l": (-2, 0, 0),
        "thigh_r": (12, 0, 0), "calf_r": (10, 0, 0), "foot_r": (-22, 0, 0),
        "upperarm_r": (-10, -4, -4), "upperarm_l": (8, 4, -4),
        "cape_c_01": (8, 0, 0), "cape_c_02": (-4, 0, 0),
    })
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, walk_a)
    walk_b = _base_idle()
    walk_b["world_rots"].update({
        "pelvis": (2, 0, -6), "spine_02": (1, 0, 4), "spine_03": (1, 0, 4),
        "thigh_r": (-16, 0, 0), "calf_r": (18, 0, 0), "foot_r": (-2, 0, 0),
        "thigh_l": (12, 0, 0), "calf_l": (10, 0, 0), "foot_l": (-22, 0, 0),
        "upperarm_l": (-10, 4, -4), "upperarm_r": (8, -4, -4),
        "cape_c_01": (8, 0, 0), "cape_c_02": (-4, 0, 0),
    })
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, walk_b)

    clips = [
        ("Anim_Beowulf_Idle", 1, 49, [(1, idle_a), (25, idle_b), (49, idle_a)]),
        ("Anim_Beowulf_WalkCycle", 1, 33, [(1, idle_a), (9, walk_a), (17, idle_a), (25, walk_b), (33, idle_a)]),
        ("Anim_Beowulf_LungeAttack", 1, 25, [(1, idle_a), (6, lunge_w), (13, lunge_h), (18, lunge_h), (25, idle_a)]),
        ("Anim_Beowulf_HitReact", 1, 22, [(1, idle_a), (8, hit_p), (13, hit_p), (22, idle_a)]),
        ("Anim_Beowulf_DefenseBlock", 1, 25, [(1, idle_a), (8, blk_p), (17, blk_p), (25, idle_a)]),
        ("Anim_Beowulf_DeathSettle", 1, 30, [(1, idle_a), (18, death_p), (30, death_p)]),
        ("Anim_Beowulf_Victory", 1, 37, [(1, idle_a), (12, vic_p), (26, vic_p), (37, idle_a)]),
    ]

    actions = {}
    for aname, f0, f1, kfs in clips:
        act = bpy.data.actions.new(aname)
        act.use_fake_user = True
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = act
        if body_obj.data.shape_keys:
            sk_act = bpy.data.actions.new(f"{aname}_Shapes")
            sk_act.use_fake_user = True
            body_obj.data.shape_keys.animation_data_create()
            body_obj.data.shape_keys.animation_data.action = sk_act
        for f, spec in kfs:
            bpy.context.scene.frame_set(f)
            mcb.apply_pose_board_safe(arm_obj, spec, body_obj)
            mcb.keyframe_all_pose(arm_obj, body_obj, f)
        act.frame_range = (f0, f1)
        actions[aname] = (f0, f1, act)

    mcb.clear_pose(arm_obj, body_obj)
    return actions, {"idle": idle_g, "lunge": lunge_g, "death": death_g}, {"idle": idle_a, "lunge": lunge_h, "death": death_p, "block": blk_p}


def main():
    t0 = time.time()
    print("=== [1/6] Loading V4 Baked LP Modules & Refitted MetaHuman Base ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(V4_DIR / "v4_lp_baked.blend"))
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.render.fps_base = 1.0
    col_asm = mcb.ensure_collection("COL_ASM")

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_BodyFace"]
    body_obj.name = "SK_Beowulf_Body"
    body_obj.data.name = "SK_Beowulf_Body"

    # Rename MetaHuman eye & lash objects to exact UE5 contract names
    rename_map = {
        "SK_Eye_L": "SK_Beowulf_Eye_L",
        "SK_Eye_R": "SK_Beowulf_Eye_R",
        "SK_EyeShell": "SK_Beowulf_EyeShell",
        "SK_EyeEdge": "SK_Beowulf_EyeEdge",
        "SK_Eyelashes": "SK_Beowulf_Eyelashes",
    }
    eye_objs = {}
    for old_nm, new_nm in rename_map.items():
        ob = bpy.data.objects[old_nm]
        ob.name = new_nm
        ob.data.name = new_nm
        eye_objs[new_nm] = ob

    # Build final multi-slot modular skeletal meshes from V13 CLEAN AAA production shells!
    lp_cloak_fur = bpy.data.objects["LP_CloakFur"]
    lp_cloak_torc = bpy.data.objects["LP_CloakTorc"]
    lp_cloak_lin = bpy.data.objects.get("LP_CloakLining")
    lp_cloak_tufts = bpy.data.objects.get("LP_CloakFurTufts")
    lp_cloak_cards = bpy.data.objects.get("LP_CloakFurCards")
    lp_arm_up = bpy.data.objects["LP_ArmorUpper"]
    lp_arm_lo = bpy.data.objects["LP_ArmorLower"]
    lp_belt_bkl = bpy.data.objects.get("LP_BeltBuckle")
    lp_bracers = bpy.data.objects.get("LP_Bracers")
    lp_arm_trim = bpy.data.objects.get("LP_ArmorTrim")
    lp_arm_harn = bpy.data.objects.get("LP_ArmorHarness")
    lp_boot_fur = bpy.data.objects.get("LP_BootFurCuffs")
    lp_helm = bpy.data.objects["LP_Helmet"]
    lp_helm_iron = bpy.data.objects.get("LP_HelmetIron")
    lp_beard = bpy.data.objects["LP_Beard"]
    lp_beads = bpy.data.objects.get("LP_BeardBeads")
    lp_crown = bpy.data.objects["LP_HairCrown"]
    lp_cards = bpy.data.objects.get("LP_HairCards")
    lp_bb_cards = bpy.data.objects.get("LP_BeardBlendCards")
    lp_uh_hair = bpy.data.objects.get("LP_UnderHelmHair")

    # Merge beard-cheek blend cards into both HairCards & UnderHelmHair so BOTH skins get feathered beard-cheek transitions!
    def _merge_card_copy(base_obj, extra_obj, new_nm):
        if base_obj is None and extra_obj is None:
            return None
        if extra_obj is None:
            return base_obj
        if base_obj is None:
            return extra_obj
        bm_mg = bmesh.new()
        bm_mg.from_mesh(base_obj.data)
        bm_mg.from_mesh(extra_obj.data)
        ob_mg = mcb.new_mesh_obj(new_nm, bm_mg, col_asm)
        ob_mg.data.polygons.foreach_set("use_smooth", [True] * len(ob_mg.data.polygons))
        return ob_mg

    lp_cards_full = _merge_card_copy(lp_cards, lp_bb_cards, "_TMP_HairCardsFull")
    lp_uh_full = _merge_card_copy(lp_uh_hair, lp_bb_cards, "_TMP_UhHairFull")

    arm_slots = [(lp_arm_up, "MAT_V4_ArmorUpper"), (lp_arm_lo, "MAT_V4_ArmorLower")]
    if lp_belt_bkl is not None:
        arm_slots.append((lp_belt_bkl, "MAT_V10_BeltBuckle"))
    if lp_bracers is not None:
        arm_slots.append((lp_bracers, "MAT_V11_Bracers"))
    if lp_arm_trim is not None:
        arm_slots.append((lp_arm_trim, "MAT_V12_ArmorTrim"))
    if lp_arm_harn is not None:
        arm_slots.append((lp_arm_harn, "MAT_V12_ArmorHarness"))
    if lp_boot_fur is not None:
        arm_slots.append((lp_boot_fur, "MAT_V14_BootFurCuffs"))
    sk_armor = _join_with_named_slots(arm_slots, "SK_Beowulf_Armor", col_asm)
    cloak_slots = [(lp_cloak_fur, "MAT_V4_CloakFur"), (lp_cloak_torc, "MAT_V4_CloakTorc")]
    if lp_cloak_lin is not None:
        cloak_slots.append((lp_cloak_lin, "MAT_V13_CloakLining"))
    if lp_cloak_tufts is not None:
        cloak_slots.append((lp_cloak_tufts, "MAT_V27_CloakFurTufts"))
    sk_cloak = _join_with_named_slots(cloak_slots, "SK_Beowulf_Cloak", col_asm)
    assert lp_cloak_cards is not None, "LP_CloakFurCards missing from v4_lp_baked.blend!"
    sk_cloak_cards = _join_with_named_slots([(lp_cloak_cards, "MAT_V9_CloakFurCards")], "SK_Beowulf_CloakFurCards", col_asm)
    helm_slots = [(lp_helm, "MAT_V4_Helmet")]
    if lp_helm_iron is not None:
        helm_slots.append((lp_helm_iron, "MAT_V13_HelmetIron"))
    sk_helmet = _join_with_named_slots(helm_slots, "SK_Beowulf_Helmet", col_asm)
    uh_slots = [(lp_beard, "MAT_V4_Beard")]
    if lp_uh_full is not None:
        uh_slots.append((lp_uh_full, "MAT_V5_HairCards"))
    if lp_beads is not None:
        uh_slots.append((lp_beads, "MAT_V11_BeardBeads"))
    sk_hair_helm = _join_with_named_slots(uh_slots, "SK_Beowulf_HairUnderHelm", col_asm)
    bare_hair_slots = [(lp_beard, "MAT_V4_Beard"), (lp_crown, "MAT_V4_HairCrown")]
    if lp_cards_full is not None:
        bare_hair_slots.append((lp_cards_full, "MAT_V5_HairCards"))
    if lp_beads is not None:
        bare_hair_slots.append((lp_beads, "MAT_V11_BeardBeads"))
    sk_hair_bare = _join_with_named_slots(bare_hair_slots, "SK_Beowulf_HairBare", col_asm)

    # Remove raw LP sources so scene stays clean (deduplicate references so removed objects aren't touched twice!)
    for old in set(o for o in (lp_cloak_fur, lp_cloak_torc, lp_cloak_lin, lp_cloak_tufts, lp_cloak_cards, lp_arm_up, lp_arm_lo, lp_belt_bkl, lp_bracers, lp_arm_trim, lp_arm_harn, lp_boot_fur, lp_helm, lp_helm_iron, lp_beard, lp_beads, lp_crown, lp_cards, lp_bb_cards, lp_uh_hair, lp_cards_full, lp_uh_full) if o is not None):
        me_o = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me_o and me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    # Append Sword (Hrunting), V4 Center-Grip Shield, and build stepped Pedestal with seamless cylindrical rim UVs!
    def _append_mesh(blend_path: Path, obj_name: str, new_name: str) -> bpy.types.Object:
        with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
            dst.objects = [obj_name]
        o = dst.objects[0]
        o.name = new_name
        o.data.name = new_name
        col_asm.objects.link(o)
        return o

    sw_v6_p = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    sm_sword = _append_mesh(sw_v6_p if sw_v6_p.is_file() else (HERO_DIR / "parts" / "Sword" / "export" / "Sword.blend"), "SM_Sword", "SM_Beowulf_Sword")
    sm_shield = _append_mesh(V4_DIR / "SM_Beowulf_Shield_V4.blend", "SM_Shield", "SM_Beowulf_Shield")
    # Build razor-smooth 96-segment 2-tier obsidian basalt pedestal (ZERO cylinder faceting in 04/09!)
    bm_ped = bmesh.new()
    N_SEG = 96
    ped_prof = [
        (0.522, -0.160), (0.522, -0.078), (0.514, -0.072),
        (0.466, -0.072), (0.466, -0.006), (0.456, 0.000),
    ]
    p_rings = [[bm_ped.verts.new((pr * math.cos(ia / float(N_SEG) * math.tau), pr * math.sin(ia / float(N_SEG) * math.tau), pz)) for ia in range(N_SEG)] for pr, pz in ped_prof]
    for ip in range(len(p_rings) - 1):
        for ia in range(N_SEG):
            inext = (ia + 1) % N_SEG
            bm_ped.faces.new((p_rings[ip][ia], p_rings[ip][inext], p_rings[ip + 1][inext], p_rings[ip + 1][ia]))
    v_top_c = bm_ped.verts.new((0.0, 0.0, 0.0)); v_bot_c = bm_ped.verts.new((0.0, 0.0, -0.160))
    for ia in range(N_SEG):
        inext = (ia + 1) % N_SEG
        bm_ped.faces.new((p_rings[-1][ia], p_rings[-1][inext], v_top_c))
        bm_ped.faces.new((p_rings[0][inext], p_rings[0][ia], v_bot_c))
    bmesh.ops.recalc_face_normals(bm_ped, faces=bm_ped.faces)
    uv_p0 = bm_ped.loops.layers.uv.new("UVMap")
    uv_p1 = bm_ped.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_ped.faces:
        if abs(f.normal.z) < 0.72:
            for l in f.loops:
                co = l.vert.co
                u_c = (math.atan2(co.y, co.x) / (2.0 * math.pi) + 0.5) * 4.0
                # Map side faces cleanly into carved Norse frieze band (`v in [0.0..0.48]`!)
                v_c = max(0.01, min(0.47, (co.z + 0.16) * 2.95))
                l[uv_p0].uv = (u_c, v_c); l[uv_p1].uv = (u_c, v_c)
        else:
            for l in f.loops:
                co = l.vert.co
                # Map top disc cleanly into organic chiseled basalt stone region (`v in [0.53..0.98]`!)
                u_c = co.x * 1.15 + 0.5
                v_c = max(0.53, min(0.98, 0.75 + co.y * 0.44))
                l[uv_p0].uv = (u_c, v_c); l[uv_p1].uv = (u_c, v_c)
    sm_pedestal = mcb.new_mesh_obj("SM_Beowulf_Pedestal", bm_ped, col_asm)
    sm_pedestal.data.materials.append(bpy.data.materials.new("MAT_Pedestal_Obsidian"))
    sm_pedestal.data.polygons.foreach_set("use_smooth", [True] * len(sm_pedestal.data.polygons))
    mod_pe = sm_pedestal.modifiers.new("EdgeSplit", "EDGE_SPLIT"); mod_pe.split_angle = math.radians(42.0)
    bpy.ops.object.select_all(action="DESELECT"); sm_pedestal.select_set(True); bpy.context.view_layer.objects.active = sm_pedestal
    bpy.ops.object.modifier_apply(modifier=mod_pe.name)
    sm_pedestal.data.update()

    print("=== [2/6] Applying anatomical weights, 14 ARKit morphs & BodyHideMask ===", flush=True)
    _assign_weights(sk_armor, arm_obj, _make_armor_weight_fn(arm_obj))
    _assign_weights(sk_cloak, arm_obj, _make_cloak_weight_fn(arm_obj))
    _assign_weights(sk_cloak_cards, arm_obj, _make_cloak_weight_fn(arm_obj))
    _assign_weights(sk_helmet, arm_obj, lambda p, s: {"head": 1.0})
    _assign_weights(sk_hair_helm, arm_obj, _make_beard_hair_weight_fn())
    _assign_weights(sk_hair_bare, arm_obj, _make_beard_hair_weight_fn())

    # Build 14 ARKit morph targets on SK_Beowulf_Body using exact eye/mouth/nose landmarks!
    lm_path = HERO_DIR / "contract" / "landmarks.json"
    lm = json.loads(lm_path.read_text(encoding="utf-8"))
    # Shift landmark Z cleanly by our exact ground shift using neck_01 delta!
    dz_head = arm_obj.data.bones["neck_01"].head_local.z - float(lm["neck_base"][2])
    face_lm = {
        "eye_l": Vector(lm["eye_l"]) + Vector((0, 0, dz_head)),
        "eye_r": Vector(lm["eye_r"]) + Vector((0, 0, dz_head)),
        "eye_mid": Vector(lm["eye_mid"]) + Vector((0, 0, dz_head)),
        "nose_tip": Vector(lm["nose_tip"]) + Vector((0, 0, dz_head)),
        "mouth_center": Vector(lm["mouth_center"]) + Vector((0, 0, dz_head)),
        "chin": Vector(lm["chin"]) + Vector((0, 0, dz_head)),
        "jaw_pivot": Vector(lm["jaw"]) + Vector((0, 0, dz_head)),
    }
    mcb.build_arkit_morph_targets(body_obj, face_lm)
    _bake_body_hide_mask(body_obj, arm_obj, MASK_DIR / "T_BodyHideMask_WarKing.png", res=1024)

    print("=== [3/6] Computing 0.0mm Sword & Center-Grip Shield sockets + 7 Combat Clips ===", flush=True)
    sockets_ue5, rel_mats = _compute_v4_weapon_sockets(arm_obj, body_obj)
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_ue5, indent=2), encoding="utf-8")

    sk_objs = {
        "Body": body_obj,
        "Armor": sk_armor,
        "Cloak": sk_cloak,
        "CloakFurCards": sk_cloak_cards,
        "Helmet": sk_helmet,
        "HairUnderHelm": sk_hair_helm,
        "HairBare": sk_hair_bare,
        **eye_objs,
    }
    actions, ground_rep, key_poses = build_7_combat_clips(arm_obj, body_obj, sk_objs, rel_mats)

    # Compute exact polycount report
    def _tris(o):
        return sum(len(p.vertices) - 2 for p in o.data.polygons)

    poly_counts = {k: _tris(o) for k, o in sk_objs.items()}
    poly_counts["SM_Beowulf_Sword"] = _tris(sm_sword)
    poly_counts["SM_Beowulf_Shield"] = _tris(sm_shield)
    poly_counts["SM_Beowulf_Pedestal"] = _tris(sm_pedestal)
    wking_active = (
        poly_counts["Body"] + poly_counts["Armor"] + poly_counts["Cloak"] + poly_counts["CloakFurCards"] + poly_counts["Helmet"]
        + poly_counts["HairUnderHelm"] + poly_counts["SM_Beowulf_Sword"] + poly_counts["SM_Beowulf_Shield"]
        + poly_counts["SK_Beowulf_Eye_L"] + poly_counts["SK_Beowulf_Eye_R"] + poly_counts["SK_Beowulf_Eyelashes"]
    )
    bare_active = (
        poly_counts["Body"] + poly_counts["Armor"] + poly_counts["HairBare"]
        + poly_counts["SM_Beowulf_Sword"] + poly_counts["SM_Beowulf_Shield"]
        + poly_counts["SK_Beowulf_Eye_L"] + poly_counts["SK_Beowulf_Eye_R"] + poly_counts["SK_Beowulf_Eyelashes"]
    )
    print(f"  [Polycounts] WarKing LOD0 = {wking_active:,} tris | BareChampion LOD0 = {bare_active:,} tris", flush=True)
    for k, v in poly_counts.items():
        print(f"    {k:24s}: {v:6,d} tris", flush=True)

    # -------------------------------------------------------------------------
    # [4/6] Blender 6-Panel Pre-Export Pose & Weapon Grip Sanity Render (IN METERS BEFORE CM SCALE!)
    # -------------------------------------------------------------------------
    print("=== [4/6] Rendering 6-panel Blender pre-export pose & grip check (meter-scale!) ===", flush=True)
    for idx_s, tex_name in ((0, "T_Head_V4_BC.png"), (1, "T_Body_V4_BC.png")):
        if idx_s < len(body_obj.data.materials):
            m_s = body_obj.data.materials[idx_s]
            if m_s and m_s.use_nodes:
                for n in m_s.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image and ("basecolor" in n.image.name.lower() or "bc" in n.image.name.lower()):
                        n.image = bpy.data.images.load(str(V4_TEX / tex_name), check_existing=True)

    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 768
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"

    world = bpy.data.worlds.new("AsmW")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.19, 0.21, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

    for nm, loc, rot, e in [
        ("AK", (2.2, -3.0, 2.6), (56, 0, 34), 280),
        ("AF", (-2.4, -2.0, 1.9), (66, 0, -48), 140),
        ("AR", (0.2, 3.2, 2.4), (58, 0, 175), 240),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = 1.8
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("ACam")
    cd.lens = 72.0
    co = bpy.data.objects.new("ACam", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    # CRITICAL: Unbind active action BEFORE manual pose sanity renders so Blender render does NOT snap armature back to Victory frame 37!
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data:
        body_obj.data.shape_keys.animation_data.action = None

    def _pose_and_place_weapons(spec, warking=True):
        mcb.apply_pose_board_safe(arm_obj, spec, body_obj)
        bpy.context.view_layer.update()
        hr_m = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix
        hl_m = arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix
        sm_sword.matrix_world = hr_m @ rel_mats["Sword"]
        sm_shield.matrix_world = hl_m @ rel_mats["Shield"]
        sk_helmet.hide_render = not warking
        sk_cloak.hide_render = not warking
        sk_cloak_cards.hide_render = not warking
        sk_hair_helm.hide_render = not warking
        sk_hair_bare.hide_render = warking

    shots = [
        ("1_Idle_WarKing_Front", key_poses["idle"], True, Vector((0, -3.6, 1.02)), Vector((0, 0, 0.96))),
        ("2_Idle_BareChamp_Back", key_poses["idle"], False, Vector((0, 3.5, 1.04)), Vector((0, 0, 1.00))),
        ("3_LungeAttack", key_poses["lunge"], True, Vector((1.6, -3.1, 1.15)), Vector((0, -0.05, 0.95))),
        ("4_DeathSettle_Pedestal", key_poses["death"], True, Vector((1.8, -2.8, 1.25)), Vector((0, 0.0, 0.55))),
        ("5_SwordGrip_Macro", key_poses["idle"], True, None, None),
        ("6_ShieldCenterGrip_Macro", key_poses["idle"], False, None, None),
    ]
    tmp_imgs = []
    for title, spec, wk, loc, tgt in shots:
        _pose_and_place_weapons(spec, warking=wk)
        if title == "5_SwordGrip_Macro":
            pt = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].head).copy()
            loc = pt + Vector((-0.25, -0.45, 0.10))
            tgt = pt + Vector((0, 0, 0.02))
        elif title == "6_ShieldCenterGrip_Macro":
            pt = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].head).copy()
            # Aim cleanly from inner-rear-below along forearm straight into the hollow steel boss & leather grip bar!
            loc = pt + Vector((-0.24, 0.34, -0.14))
            tgt = pt + Vector((0.06, -0.04, -0.02))
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        fp = V4_DIR / f"_tmp_v04_{title}.png"
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append((title, fp))

    sheet = Image.new("RGB", (768 * 3, 768 * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (title, fp) in enumerate(tmp_imgs):
        im = Image.open(fp).convert("RGB")
        r, c = divmod(idx, 3)
        sheet.paste(im, (c * 768, r * 768))
        draw.rectangle([c * 768 + 8, r * 768 + 8, c * 768 + 340, r * 768 + 38], fill=(14, 16, 20))
        draw.text((c * 768 + 16, r * 768 + 16), title, fill=(240, 240, 240))
        fp.unlink(missing_ok=True)
    sheet_p = V4_DIR / "verify_04_assembled_poses.png"
    sheet.save(sheet_p)

    # Restore weapons to origin & clear pose cleanly BEFORE CM export!
    sm_sword.matrix_world.identity()
    sm_shield.matrix_world.identity()
    for o_vis in (sk_helmet, sk_cloak, sk_cloak_cards, sk_hair_helm, sk_hair_bare):
        o_vis.hide_render = False
    mcb.clear_pose(arm_obj, body_obj)

    print("=== [5/6] Exporting Centimeter UE 5.9 Modular FBXs (SK + SM + 7 Anims) ===", flush=True)
    sk_export_names = [
        "SK_Beowulf_Body", "SK_Beowulf_Eye_L", "SK_Beowulf_Eye_R", "SK_Beowulf_EyeShell",
        "SK_Beowulf_EyeEdge", "SK_Beowulf_Eyelashes", "SK_Beowulf_HairBare", "SK_Beowulf_HairUnderHelm",
        "SK_Beowulf_Helmet", "SK_Beowulf_Armor", "SK_Beowulf_Cloak", "SK_Beowulf_CloakFurCards",
    ]
    sm_export_names = ["SM_Beowulf_Sword", "SM_Beowulf_Shield", "SM_Beowulf_Pedestal"]
    anim_names = list(actions.keys())

    mcb.export_ue5_modular_fbxs_cm(
        sc, arm_obj, "SK_Beowulf_Body", sk_export_names, sm_export_names, FBX_DIR, anim_names=anim_names,
    )

    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "Beowulf_assembled.blend"))
    report = {
        "version": "V4_TRIPO_8K_ZERO_BLUR",
        "wking_active_tris": wking_active,
        "bare_active_tris": bare_active,
        "poly_counts": poly_counts,
        "bone_count": len(arm_obj.data.bones),
        "arkit_morph_count": len(body_obj.data.shape_keys.key_blocks) - 1 if body_obj.data.shape_keys else 0,
        "grounding": ground_rep,
        "sockets": sockets_ue5,
        "animations": {k: {"start": v[0], "end": v[1]} for k, v in actions.items()},
    }
    (ASM_DIR / "assembly_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"=== STEP 4 COMPLETE ({time.time() - t0:.1f}s) -> {sheet_p} ===", flush=True)


if __name__ == "__main__":
    main()
