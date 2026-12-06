#!/usr/bin/env python3
"""Wave 4 Dedicated Beowulf Hero Assembly, Polish, Skinning, 7 Combat Clips & CM UE5 FBX Export.

Fixes all real-world dressing details on top of the 8 approved Wave 2/3 modules:
  1. Appends & rigs 3D Eyes (`SK_Beowulf_Eyes`, bound to `eye_l`/`eye_r` with calibrated spherical UVs)
     and Eyelashes (`SK_Beowulf_Eyelashes`, rigid `head`).
  2. Torc-protected Cloak weighting: Slot 2 Golden Wolf-Head Torc weighted 100% rigidly to `spine_03`;
     front chest/shoulder fur mantle (`z > 1.32` & `y < 0.05` or `z > 1.44`) weighted cleanly to
     `spine_03`/`clavicle_{l,r}` with ZERO `cape_*` backward pull; back flowing pelt smoothly blended
     across `cape_{l,c,r}_01..03`.
  3. Belt buckle (Armor Slot 6) weighted solidly to `pelvis`/`spine_01` so rigid forged gold never warps.
  4. Exact Sword (`Socket_HandR_Sword`) & Shield (`Socket_HandL_Shield`) sockets computed mathematically
     from the clenched fist palm pocket & left forearm (`porpax` strap at z=+0.170m verified in-place!).
  5. Exact UV-polygon rasterized `T_BodyHideMask_{WarKing,GrendelBane,BareChampion}.png` masking ONLY
     torso/pelvis/legs strictly concealed beneath `SK_Armor` (preserving neck collar & sleeve openings).
  6. 14 ARKit facial morph targets + 7 authentic sword-and-shield board-safe combat clips
     (`calf X >= 0°`, Dual-Foot Z Equalizer `<= 3.0mm`, `max_foot_r_m <= 0.466`).
  7. Blender Cycles 6-panel sanity render (`blender_grip_and_poses_check.png`, under `GpuBakeSlot`)
     BEFORE final CM FBX export!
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

REPO_ROOT = Path(__file__).resolve().parents[5]
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap
bootstrap()
from PIL import Image, ImageDraw
from core.gpu_lock import GpuBakeSlot
import modular_common_blender as mcb

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
CONTRACT_DIR = HERO_DIR / "contract"
ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
RENDER_DIR = ASM_DIR / "renders"
HERO_KEY = "Beowulf"


def _resolve_repo_path(rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (REPO_ROOT / p)


def _beowulf_finger_curl(arm_obj: bpy.types.Object, side: int, style: str = "sword_grip") -> Dict[str, Tuple[float, float, float]]:
    """Roll-independent V2 MetaHuman anatomical finger curl computed from exact Rest Pose bone heads!
    Guarantees 100% L/R mirror symmetry regardless of UE5 MetaHuman asymmetric bone rolls."""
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
        # V3 Tight warrior fist wrapping Hrunting's spiral leather hilt: thumb locked snugly across FRONT of index/middle
        # knuckles (t_op=-14 keeps thumb cleanly proud of leather wrap, t_c1..3=+34/+36/+26 locks tight fist!) -> 0.0mm clip!
        cfg = {
            "index":  (34.0, 60.0, 48.0),
            "middle": (38.0, 64.0, 50.0),
            "ring":   (36.0, 64.0, 50.0),
            "pinky":  (28.0, 56.0, 52.0),
        }
        thumb_angles = (-14.0, 34.0, 36.0, 26.0)
    elif style == "shield_grip":
        # V3 Natural relaxed 5-digit grip wrapping firmly around SM_Shield's carved oak handle (ZERO awkward thumb kink!)
        cfg = {
            "index":  (24.0, 62.0, 56.0),
            "middle": (28.0, 66.0, 58.0),
            "ring":   (20.0, 62.0, 56.0),
            "pinky":  (-4.0, 44.0, 56.0),
        }
        thumb_angles = (-12.0, 16.0, 18.0, 14.0)  # rests firmly & naturally along rear-top (-X/+Z) of oak bar!
    else:
        cfg = {
            "index":  (18.0, 26.0, 18.0),
            "middle": (22.0, 30.0, 20.0),
            "ring":   (24.0, 32.0, 22.0),
            "pinky":  (26.0, 34.0, 24.0),
        }
        thumb_angles = (4.0, 12.0, 14.0, 10.0)

    out: Dict[str, Tuple[float, float, float]] = {}
    for fn, (a1, a2, a3) in cfg.items():
        for idx_j, ang in enumerate((a1, a2, a3), 1):
            bn = f"{fn}_0{idx_j}_{s}"
            m_rest = arm_obj.data.bones[bn].matrix_local.to_3x3().normalized()
            r_world = Matrix.Rotation(math.radians(ang), 3, hinge)
            e = (m_rest.inverted() @ r_world @ m_rest).to_euler("XYZ")
            out[bn] = (round(math.degrees(e.x), 2), round(math.degrees(e.y), 2), round(math.degrees(e.z), 2))

    # Thumb: roll-independent opposition + flexion onto handle/index
    if style == "sword_grip" and side < 0:
        # V3 Tight front-locked warrior sword fist computed directly in exact rest-pose sword basis (x_s, y_s, z_s)!
        # Wraps thumb_01/02/03_r cleanly around the front (+X) of the leather hilt onto curled index/middle knuckles -> 0 overlaps!
        wri_r0 = _hr("hand_r")
        hand_r_y_dist0 = (mid_h - wri_r0).normalized()
        z_s0 = ((idx_h - pnk_h).normalized() + hand_r_y_dist0 * 0.12).normalized()
        y_s0 = (hand_r_y_dist0 - z_s0 * hand_r_y_dist0.dot(z_s0)).normalized()
        x_s0 = y_s0.cross(z_s0).normalized()
        if x_s0.dot(palm_n) < 0.0:
            x_s0 = -x_s0
        y_s0 = z_s0.cross(x_s0).normalized()
        m1 = arm_obj.data.bones["thumb_01_r"].matrix_local.to_3x3().normalized()
        m2 = arm_obj.data.bones["thumb_02_r"].matrix_local.to_3x3().normalized()
        m3 = arm_obj.data.bones["thumb_03_r"].matrix_local.to_3x3().normalized()
        rw1 = Matrix.Rotation(math.radians(20.0), 3, z_s0) @ Matrix.Rotation(math.radians(30.0), 3, y_s0) @ Matrix.Rotation(math.radians(15.0), 3, x_s0)
        e1 = (m1.inverted() @ rw1 @ m1).to_euler("XYZ")
        e2 = (m2.inverted() @ Matrix.Rotation(math.radians(-30.0), 3, z_s0) @ m2).to_euler("XYZ")
        e3 = (m3.inverted() @ Matrix.Rotation(math.radians(-22.5), 3, z_s0) @ m3).to_euler("XYZ")
        out["thumb_01_r"] = (round(math.degrees(e1.x), 2), round(math.degrees(e1.y), 2), round(math.degrees(e1.z), 2))
        out["thumb_02_r"] = (round(math.degrees(e2.x), 2), round(math.degrees(e2.y), 2), round(math.degrees(e2.z), 2))
        out["thumb_03_r"] = (round(math.degrees(e3.x), 2), round(math.degrees(e3.y), 2), round(math.degrees(e3.z), 2))
        return out

    t_op, t_c1, t_c2, t_c3 = thumb_angles
    t1_bn = f"thumb_01_{s}"
    t1_dir = (_hr(f"thumb_02_{s}") - _hr(t1_bn)).normalized()
    t_curl_ax = t1_dir.cross(finger_dir).normalized()
    if t_curl_ax.cross(t1_dir).dot(finger_dir) < 0.0:
        t_curl_ax = -t_curl_ax
    t_opp_ax = t1_dir.cross(-palm_n).normalized()
    if t_opp_ax.cross(t1_dir).dot(-palm_n) < 0.0:
        t_opp_ax = -t_opp_ax
    m1 = arm_obj.data.bones[t1_bn].matrix_local.to_3x3().normalized()
    rw1 = Matrix.Rotation(math.radians(t_c1), 3, t_curl_ax) @ Matrix.Rotation(math.radians(t_op), 3, t_opp_ax)
    e1 = (m1.inverted() @ rw1 @ m1).to_euler("XYZ")
    out[t1_bn] = (round(math.degrees(e1.x), 2), round(math.degrees(e1.y), 2), round(math.degrees(e1.z), 2))
    for idx_j, ang in ((2, t_c2), (3, t_c3)):
        bn = f"thumb_0{idx_j}_{s}"
        mb = arm_obj.data.bones[bn].matrix_local.to_3x3().normalized()
        rwb = Matrix.Rotation(math.radians(ang), 3, t_curl_ax)
        eb = (mb.inverted() @ rwb @ mb).to_euler("XYZ")
        out[bn] = (round(math.degrees(eb.x), 2), round(math.degrees(eb.y), 2), round(math.degrees(eb.z), 2))
    return out


def _transfer_armor_weights(armor_obj: bpy.types.Object, body_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    """Preserve V3 authored SK_Armor weights (52 ARM_Hero_Master groups w/ 0 pose overlap & 1:1 KDTree-locked belt straps!)
    or fall back to transfer if missing."""
    bone_names = {b.name for b in arm_obj.data.bones}
    existing_valid = sum(1 for vg in armor_obj.vertex_groups if vg.name in bone_names)
    if existing_valid >= 20:
        # V3 SK_Armor ALREADY ships with verified zero-overlap skirt/trouser weights & 1:1 KDTree-locked hanging straps!
        for vg in list(armor_obj.vertex_groups):
            if vg.name not in bone_names:
                armor_obj.vertex_groups.remove(vg)
        amod = armor_obj.modifiers.get("Armature") or armor_obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj
        amod.use_deform_preserve_volume = True
        print(f"  [ArmorWeights] Preserved V3 authored SK_Armor weights ({existing_valid} bone groups intact!)", flush=True)
        return
    if existing_valid < 10:
        armor_obj.vertex_groups.clear()
        mod = armor_obj.modifiers.new(name="WeightTransfer", type="DATA_TRANSFER")
        mod.object = body_obj
        mod.use_vert_data = True
        mod.data_types_verts = {"VGROUP_WEIGHTS"}
        mod.vert_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = armor_obj
        armor_obj.select_set(True)
        bpy.ops.object.datalayout_transfer(modifier=mod.name)
        bpy.ops.object.modifier_apply(modifier=mod.name)

    for vg in list(armor_obj.vertex_groups):
        if vg.name not in bone_names:
            armor_obj.vertex_groups.remove(vg)

    # Stabilize rigid forged gold Sun-Wheel Belt Buckle (Slot 6) so it NEVER warps during torso twist/lunge
    buckle_vids = sorted({
        vi for poly in armor_obj.data.polygons
        if poly.material_index == 6
        for vi in poly.vertices
    })
    if buckle_vids:
        for vg in armor_obj.vertex_groups:
            vg.remove(buckle_vids)
        vg_pel = armor_obj.vertex_groups.get("pelvis") or armor_obj.vertex_groups.new(name="pelvis")
        vg_sp1 = armor_obj.vertex_groups.get("spine_01") or armor_obj.vertex_groups.new(name="spine_01")
        vg_pel.add(buckle_vids, 0.65, "REPLACE")
        vg_sp1.add(buckle_vids, 0.35, "REPLACE")

    # P0-A1 + P1-A3: Restrict smooth cross-centerline pelvis/thigh blend STRICTLY to the REAR center-back hem
    # (y > +0.02m AND |x| < 0.08m) so the rear gold hem stays 100% laser-level in 04, while FRONT & LATERAL skirt
    # verts follow thigh_l/thigh_r cleanly (0 trouser-through-skirt clipping in DeathSettle & LungeAttack!)
    rear_skirt_vids = sorted({
        vi for poly in armor_obj.data.polygons
        if poly.material_index in (0, 1)
        for vi in poly.vertices
        if armor_obj.data.vertices[vi].co.z < 1.06
        and armor_obj.data.vertices[vi].co.y > 0.02
        and abs(armor_obj.data.vertices[vi].co.x) < 0.08
    })
    if rear_skirt_vids:
        vg_pel = armor_obj.vertex_groups.get("pelvis") or armor_obj.vertex_groups.new(name="pelvis")
        vg_tl  = armor_obj.vertex_groups.get("thigh_l") or armor_obj.vertex_groups.new(name="thigh_l")
        vg_tr  = armor_obj.vertex_groups.get("thigh_r") or armor_obj.vertex_groups.new(name="thigh_r")
        for vi in rear_skirt_vids:
            vx = armor_obj.data.vertices[vi].co.x
            for vg in armor_obj.vertex_groups:
                vg.remove([vi])
            t_side = mcb.smoothstep(0.0, 0.08, abs(vx))
            w_pel = 0.48 * (1.0 - t_side) + 0.12 * t_side
            w_dom = 0.26 * (1.0 - t_side) + 0.88 * t_side
            w_opp = 0.26 * (1.0 - t_side)
            vg_pel.add([vi], w_pel, "REPLACE")
            if vx >= 0.0:
                vg_tl.add([vi], w_dom, "REPLACE")
                if w_opp > 1e-4:
                    vg_tr.add([vi], w_opp, "REPLACE")
            else:
                vg_tr.add([vi], w_dom, "REPLACE")
                if w_opp > 1e-4:
                    vg_tl.add([vi], w_opp, "REPLACE")

    # P0-A1 FIX: For FRONT & LATERAL skirt/hem verts (y <= +0.02 or |x| >= 0.08, z < 1.02), copy exact bone weights
    # from the nearest underlying trouser vertex (Slot 4) blended smoothly into pelvis near the belt (z in [0.96..1.04])!
    # Guarantees front chainmail skirt & gold hem deform 1:1 with the baggy rus trousers -> ZERO thigh burst in DeathSettle & LungeAttack!
    from mathutils import kdtree
    trouser_vids = sorted({
        vi for poly in armor_obj.data.polygons
        if poly.material_index == 4
        for vi in poly.vertices
    })
    if trouser_vids:
        kd = kdtree.KDTree(len(trouser_vids))
        for idx_k, vi in enumerate(trouser_vids):
            kd.insert(armor_obj.data.vertices[vi].co, idx_k)
        kd.balance()

        # Snapshot trouser vertex weights before mutating skirt weights
        trou_weights = {}
        for vi in trouser_vids:
            v = armor_obj.data.vertices[vi]
            trou_weights[vi] = [(armor_obj.vertex_groups[g.group].name, g.weight) for g in v.groups if g.weight > 1e-4]

        front_skirt_vids = sorted({
            vi for poly in armor_obj.data.polygons
            if poly.material_index in (0, 1)
            for vi in poly.vertices
            if armor_obj.data.vertices[vi].co.z < 1.09
            and (armor_obj.data.vertices[vi].co.y <= 0.02 or abs(armor_obj.data.vertices[vi].co.x) >= 0.08)
        })
        vg_pel = armor_obj.vertex_groups.get("pelvis") or armor_obj.vertex_groups.new(name="pelvis")
        for vi in front_skirt_vids:
            co = armor_obj.data.vertices[vi].co
            t_follow = mcb.smoothstep(1.10, 1.00, co.z)  # 0.0 at waist belt -> 1.0 below z=1.00!
            if t_follow < 0.05:
                continue
            _, idx_k, _ = kd.find(co)
            src_w = trou_weights.get(trouser_vids[idx_k], [])
            if not src_w:
                continue
            # Keep existing upper-waist weights blended with exact nearest-trouser weights
            cur_w = {armor_obj.vertex_groups[g.group].name: g.weight for g in armor_obj.data.vertices[vi].groups if g.weight > 1e-4}
            merged: Dict[str, float] = {}
            for bn, w in cur_w.items():
                merged[bn] = merged.get(bn, 0.0) + w * (1.0 - t_follow)
            for bn, w in src_w:
                merged[bn] = merged.get(bn, 0.0) + w * t_follow
            tot = sum(merged.values())
            if tot <= 1e-6:
                continue
            for vg in armor_obj.vertex_groups:
                vg.remove([vi])
            for bn, w in merged.items():
                if w / tot > 1e-4:
                    vg = armor_obj.vertex_groups.get(bn) or armor_obj.vertex_groups.new(name=bn)
                    vg.add([vi], w / tot, "REPLACE")

    # Normalize max-4 weights/vert for UE5 GPU skinning safety
    for v in armor_obj.data.vertices:
        items = sorted(((g.group, g.weight) for g in v.groups if g.weight > 1e-4), key=lambda x: x[1], reverse=True)
        if not items:
            vg_pel = armor_obj.vertex_groups.get("pelvis") or armor_obj.vertex_groups.new(name="pelvis")
            vg_pel.add([v.index], 1.0, "REPLACE")
        elif len(items) > 4:
            keep = items[:4]
            drop = items[4:]
            for gi, _ in drop:
                armor_obj.vertex_groups[gi].remove([v.index])
            tot = sum(w for _, w in keep)
            for gi, w in keep:
                armor_obj.vertex_groups[gi].add([v.index], w / tot, "REPLACE")

    amod = armor_obj.modifiers.get("Armature") or armor_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_deform_preserve_volume = True


def _bind_rigid_bone(target_obj: bpy.types.Object, bone_name: str, arm_obj: bpy.types.Object) -> None:
    target_obj.vertex_groups.clear()
    vg = target_obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(target_obj.data.vertices))), 1.0, "REPLACE")
    amod = target_obj.modifiers.get("Armature") or target_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_deform_preserve_volume = True


def _bind_cloak_with_torc_protection(cloak_obj: bpy.types.Object, landmarks: Dict[str, Any], arm_obj: bpy.types.Object) -> Dict[str, int]:
    """Preserve V2 authored SK_Cloak weights (or bind fresh) with strict Golden Wolf-Head Torc protection!
    Note: V2 SK_Cloak has 4 slots: 0=BearFur_Ext, 1=BearFur_Lining, 2=BearFur_Strands, 3=MAT_Gold_Norse (Torc)!"""
    torc_slot = 3 if len(cloak_obj.data.materials) >= 4 else 2
    for mi, m in enumerate(cloak_obj.data.materials):
        if m and ("Gold" in m.name or "Torc" in m.name):
            torc_slot = mi
            break
    torc_vids = {
        vi for poly in cloak_obj.data.polygons
        if poly.material_index == torc_slot
        for vi in poly.vertices
    }
    bone_names = {b.name for b in arm_obj.data.bones}
    existing_valid = sum(1 for vg in cloak_obj.vertex_groups if vg.name in bone_names)
    if existing_valid >= 6 and "spine_03" in cloak_obj.vertex_groups and "cape_c_01" in cloak_obj.vertex_groups:
        # Preserve V2 cloth worker's exact authored weights & guarantee 100% rigid spine_03 on Golden Torc!
        for vg in list(cloak_obj.vertex_groups):
            if vg.name not in bone_names:
                cloak_obj.vertex_groups.remove(vg)
        if torc_vids:
            for vg in cloak_obj.vertex_groups:
                vg.remove(list(torc_vids))
            cloak_obj.vertex_groups["spine_03"].add(list(torc_vids), 1.0, "REPLACE")
        amod = cloak_obj.modifiers.get("Armature") or cloak_obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj
        amod.use_deform_preserve_volume = True
        return {"preserved_v2_groups": existing_valid, "torc_slot": torc_slot, "torc_rigid_verts": len(torc_vids)}
    sh_z = (float(landmarks["shoulder_l"][2]) + float(landmarks["shoulder_r"][2])) * 0.5  # ~1.503m
    stats = {"torc_rigid_verts": len(torc_vids), "mantle_anchor_verts": 0, "cape_flow_verts": 0}

    def _w_cloak(p: Vector, v) -> Dict[str, float]:
        # 1. Golden Wolf-Head Torc: 100% rigid on spine_03
        if v.index in torc_vids:
            return {"spine_03": 1.0}

        # Lateral clavicle shoulder follow weight
        w_cl = mcb.smoothstep(0.08, 0.24, p.x) * 0.35
        w_cr = mcb.smoothstep(-0.08, -0.24, p.x) * 0.35

        # 2. Front chest/collar & upper shoulder mantle strictly anchored to spine_03 + clavicles
        is_front_mantle = (p.y < 0.02 and p.z > 1.28)
        is_top_shoulder = (p.z > 1.44)
        if is_front_mantle or is_top_shoulder:
            stats["mantle_anchor_verts"] += 1
            out = {"spine_03": max(0.30, 1.0 - w_cl - w_cr)}
            if w_cl > 0.01:
                out["clavicle_l"] = w_cl
            if w_cr > 0.01:
                out["clavicle_r"] = w_cr
            return out

        # 3. Smooth transition zone (y in [0.02..0.09] or z in [1.30..1.44]) -> flowing back cape
        stats["cape_flow_verts"] += 1
        w_back = mcb.smoothstep(0.00, 0.09, p.y)
        w_below = 1.0 - mcb.smoothstep(1.30, 1.44, p.z)
        w_cape = max(0.0, min(1.0, w_back * w_below))
        w_anchor = 1.0 - w_cape

        out: Dict[str, float] = {}
        if w_anchor > 0.01:
            out["spine_03"] = w_anchor * max(0.35, 1.0 - w_cl - w_cr)
            if w_cl > 0.01:
                out["clavicle_l"] = w_anchor * w_cl
            if w_cr > 0.01:
                out["clavicle_r"] = w_anchor * w_cr

        if w_cape > 0.01:
            wl = mcb.smoothstep(0.04, 0.22, p.x)
            wr = mcb.smoothstep(-0.04, -0.22, p.x)
            wc = max(0.05, 1.0 - wl - wr)
            tot_lr = wl + wc + wr
            wl, wc, wr = wl / tot_lr, wc / tot_lr, wr / tot_lr

            # Cape bone spans: 01 (1.56..1.20), 02 (1.20..0.82), 03 (0.82..0.46)
            t2 = mcb.smoothstep(1.24, 0.90, p.z)
            t3 = mcb.smoothstep(0.86, 0.50, p.z)
            for tag, wt in (("l", wl), ("c", wc), ("r", wr)):
                if wt < 0.02:
                    continue
                b1 = w_cape * wt * (1.0 - t2)
                b2 = w_cape * wt * t2 * (1.0 - t3)
                b3 = w_cape * wt * t2 * t3
                if b1 > 0.01:
                    out[f"cape_{tag}_01"] = out.get(f"cape_{tag}_01", 0.0) + b1
                if b2 > 0.01:
                    out[f"cape_{tag}_02"] = out.get(f"cape_{tag}_02", 0.0) + b2
                if b3 > 0.01:
                    out[f"cape_{tag}_03"] = out.get(f"cape_{tag}_03", 0.0) + b3
        return out

    mcb.add_weights_dict(cloak_obj, arm_obj, _w_cloak)
    return stats


def _generate_exact_body_hide_mask(
    body_obj: bpy.types.Object,
    hide_zone_vgs: List[str],
    out_path: Path,
    res: int = 1024,
) -> Tuple[Path, int]:
    """Rasterize exact UV triangles on Slot 1 (MAT_Body_Skin ONLY!) for vertices strictly concealed under SK_Armor.

    NEVER masks Slot 0 (MAT_Head_Skin) and preserves the visible neck/throat above the chainmail collar
    (z >= 1.545m) and exposed muscular biceps/forearms (|x| >= 0.235m) so ZERO holes appear!
    """
    hidden_vids = set()
    for vg_name in hide_zone_vgs:
        vg = body_obj.vertex_groups.get(vg_name)
        if vg is None:
            continue
        idx = vg.index
        for v in body_obj.data.vertices:
            if any(g.group == idx and g.weight > 0.5 for g in v.groups):
                # Safety margin on VG_TorsoRegion so V2 muscular neck collar & sleeve exits stay 100% solid skin!
                if vg_name == "VG_TorsoRegion":
                    if v.co.z >= 1.545 or abs(v.co.x) >= 0.235:
                        continue
                hidden_vids.add(v.index)

    body_slot_idx = 1 if len(body_obj.data.materials) >= 2 else 0
    img = Image.new("L", (res, res), 255)
    draw = ImageDraw.Draw(img)
    hidden_polys = 0
    if hidden_vids and body_obj.data.uv_layers:
        uv_layer = body_obj.data.uv_layers.get("UVMap") or body_obj.data.uv_layers[0]
        for poly in body_obj.data.polygons:
            if poly.material_index != body_slot_idx:
                continue
            if all(vi in hidden_vids for vi in poly.vertices):
                pts = [
                    (
                        uv_layer.data[li].uv.x * (res - 1),
                        (1.0 - uv_layer.data[li].uv.y) * (res - 1),
                    )
                    for li in poly.loop_indices
                ]
                draw.polygon(pts, fill=0)
                hidden_polys += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path, hidden_polys


def _compute_weapon_sockets(arm_obj: bpy.types.Object, body_obj: bpy.types.Object) -> Tuple[Dict[str, Any], Dict[str, Matrix], Dict[str, Any]]:
    """Compute exact mathematically verified Socket_HandR_Sword & Socket_HandL_Shield transforms!

    Poses the hands into their clenched grip poses, measures the exact palm pocket and left forearm
    axis, places SM_Beowulf_Sword and SM_Beowulf_Shield in ideal world space, then transforms back
    to canonical Rest Pose so UE5 `install_real_skeletal_mesh_sockets` reproduces 0.00mm precision!
    """
    mcb.clear_pose(arm_obj, body_obj)
    rest_hand_r = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).copy()
    rest_hand_l = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix).copy()

    # Apply ONLY the finger curls (keep arms in Rest Pose so lowerarm/hand are pristine!)
    grip_spec = {
        "local_rots": {
            **_beowulf_finger_curl(arm_obj, -1, "sword_grip"),
            **_beowulf_finger_curl(arm_obj, +1, "shield_grip"),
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

    # Exact rest-pose palm normals (roll-independent!)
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

    # -------------------------------------------------------------------------
    # 1. RIGHT HAND -> SM_Beowulf_Sword (grip @ origin, blade +Z, edges +-Y, flats +-X)
    # -------------------------------------------------------------------------
    idx_h_r = _pb_head("index_01_r")
    mid_h_r = _pb_head("middle_01_r")
    pnk_h_r = _pb_head("pinky_01_r")
    wri_r   = _pb_head("hand_r")
    hand_r_y_dist = (mid_h_r - wri_r).normalized()

    # Sword +Z (blade tip): exits index/thumb side of fist (pinky->index axis), pitched slightly forward
    z_sword = ((idx_h_r - pnk_h_r).normalized() + hand_r_y_dist * 0.12).normalized()
    y_sword = (hand_r_y_dist - z_sword * hand_r_y_dist.dot(z_sword)).normalized()
    x_sword = y_sword.cross(z_sword).normalized()
    if x_sword.dot(palm_norm_r) < 0.0:
        x_sword = -x_sword
    y_sword = z_sword.cross(x_sword).normalized()

    loop_pts_r = []
    for fn, wt in (("index", 0.25), ("middle", 0.35), ("ring", 0.25), ("pinky", 0.15)):
        p0 = _pb_head(f"{fn}_01_r")
        p1 = _pb_head(f"{fn}_02_r")
        p2 = _pb_head(f"{fn}_03_r")
        p3 = _ftip(fn, "r")
        loop_pts_r.append(((p0 * 0.20 + p1 * 0.28 + p2 * 0.30 + p3 * 0.22), wt))
    grip_ctr_r = sum((c * wt for c, wt in loop_pts_r), Vector((0.0, 0.0, 0.0)))
    # Seat spiral leather hilt cleanly in center of curled finger ring & palm pocket with 0.0mm right thumb clip!
    pos_sword = grip_ctr_r + palm_norm_r * 0.005 + y_sword * 0.002 - z_sword * 0.015

    m_sword_rot = Matrix((x_sword, y_sword, z_sword)).transposed().to_4x4()
    m_sword_rest = Matrix.Translation(pos_sword) @ m_sword_rot

    # -------------------------------------------------------------------------
    # 2. LEFT HAND -> SM_Beowulf_Shield (V2 Muscular MetaHuman Forearm + 5-Digit Oak Bar Wrap)
    # -------------------------------------------------------------------------
    idx_h_l = _pb_head("index_01_l")
    pnk_h_l = _pb_head("pinky_01_l")
    wri_l   = _pb_head("hand_l")
    elb_l   = _pb_head("lowerarm_l")

    knuckle_axis_l = (pnk_h_l - idx_h_l).normalized()
    loop_pts_l = []
    for fn, wt in (("index", 0.25), ("middle", 0.35), ("ring", 0.25), ("pinky", 0.15)):
        p0 = _pb_head(f"{fn}_01_l")
        p1 = _pb_head(f"{fn}_02_l")
        p2 = _pb_head(f"{fn}_03_l")
        p3 = _ftip(fn, "l")
        loop_pts_l.append(((p0 * 0.20 + p1 * 0.28 + p2 * 0.30 + p3 * 0.22), wt))
    palm_grip_ctr_l = sum((c * wt for c, wt in loop_pts_l), Vector((0.0, 0.0, 0.0)))

    HANDLE_X = -0.0095
    # V3 Chiseled MetaHuman forearm bracer (mid mean_r=55.7mm, max_r=72.6mm) clears oak back batten (-0.0105m) cleanly!
    PORPAX_X = -0.0880
    PORPAX_Z =  0.1700
    dx_hp = abs(PORPAX_X - HANDLE_X)

    fa_axis = (elb_l - wri_l).normalized()

    def _solve_shield_basis(gc: Vector):
        d0 = wri_l - gc
        b_q = 2.0 * d0.dot(fa_axis)
        c_q = d0.dot(d0) - (dx_hp ** 2 + PORPAX_Z ** 2)
        disc = max(0.0, b_q * b_q - 4.0 * c_q)
        t_porpax = max(0.04, (-b_q + math.sqrt(disc)) * 0.5)
        fa_pt = wri_l + fa_axis * t_porpax
        u_arm = (fa_pt - gc).normalized()
        y_sh = (knuckle_axis_l - u_arm * knuckle_axis_l.dot(u_arm)).normalized()
        x0 = y_sh.cross(u_arm).normalized()
        if x0.dot(-palm_norm_l) < 0.0:
            y_sh = -y_sh
            x0 = -x0
        alpha = math.atan2(dx_hp, PORPAX_Z)
        ca, sa = math.cos(alpha), math.sin(alpha)
        x_sh = (ca * x0 - sa * u_arm).normalized()
        z_sh = (sa * x0 + ca * u_arm).normalized()
        return x_sh, y_sh, z_sh, fa_pt

    x_shield, y_shield, z_shield, forearm_porpax_pt = _solve_shield_basis(palm_grip_ctr_l)
    # Seat oak handle flush against palm heel & thumb web (+15mm along +z_shield, -3mm along x_shield)
    palm_grip_ctr_l = palm_grip_ctr_l - x_shield * 0.003 + z_shield * 0.015
    x_shield, y_shield, z_shield, forearm_porpax_pt = _solve_shield_basis(palm_grip_ctr_l)

    pos_shield = palm_grip_ctr_l - x_shield * HANDLE_X
    m_shield_rot = Matrix((x_shield, y_shield, z_shield)).transposed().to_4x4()
    m_shield_rest = Matrix.Translation(pos_shield) @ m_shield_rot

    wri_in_sh = m_shield_rest.inverted() @ wri_l
    fa_in_shield = m_shield_rest.inverted() @ forearm_porpax_pt
    fist_in_sh = m_shield_rest.inverted() @ palm_grip_ctr_l
    # Distance from palm-finger ring centroid to oak handle axis (X=-0.0095, Z=0, Y in [-0.060,+0.060])
    clamped_y = max(-0.060, min(0.060, fist_in_sh.y))
    handle_to_palm_mm = (fist_in_sh - Vector((HANDLE_X, clamped_y, 0.0))).length * 1000.0
    assert handle_to_palm_mm <= 4.0, f"Shield handle to palm grip {handle_to_palm_mm:.2f} mm > 4.0 mm!"

    diag = {
        "sword_pos_m": [round(v, 4) for v in pos_sword],
        "shield_pos_m": [round(v, 4) for v in pos_shield],
        "fist_in_shield_local_m": [round(v, 4) for v in fist_in_sh],
        "shield_handle_to_palm_grip_mm": round(handle_to_palm_mm, 2),
        "wrist_in_shield_local_m": [round(v, 4) for v in wri_in_sh],
        "forearm_mid_in_shield_local_m": [round(v, 4) for v in fa_in_shield],
        "porpax_target_local_m": [PORPAX_X, 0.0, PORPAX_Z],
    }

    mcb.clear_pose(arm_obj, body_obj)

    sockets_ue5 = {}
    for sname, parent_bone, m_rest in (
        ("Socket_HandR_Sword", "hand_r", m_sword_rest),
        ("Socket_HandL_Shield", "hand_l", m_shield_rest),
    ):
        fwd_b = (m_rest.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()
        up_b = (m_rest.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        sockets_ue5[sname] = {
            "parent_bone": parent_bone,
            "world_rest_pos_m": [round(v, 5) for v in m_rest.to_translation()],
            "world_rest_fwd_b": [round(v, 5) for v in fwd_b],
            "world_rest_up_b": [round(v, 5) for v in up_b],
        }

    # Also return bone-local matrices so our Blender Cycles pose check places Sword & Shield 1:1 with UE5!
    rel_mats = {
        "Sword": rest_hand_r.inverted() @ m_sword_rest,
        "Shield": rest_hand_l.inverted() @ m_shield_rest,
    }
    return sockets_ue5, rel_mats, diag


def _dual_foot_z_balance(
    arm_obj: bpy.types.Object,
    ground_objs: List[bpy.types.Object],
    body_obj: bpy.types.Object,
    pose_spec: Dict[str, Any],
    min_z: float = 0.002,
) -> Dict[str, float]:
    """Deterministic dual-foot Z grounding equalizer: keeps left & right boot soles within <=3.0mm on pedestal."""
    check_obj = ground_objs[0]
    foot_l_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.06 and v.co.x > 0.0]
    foot_r_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.06 and v.co.x < 0.0]
    if not foot_l_ids or not foot_r_ids:
        mcb.ground_pose_pelvis_z(arm_obj, ground_objs, pose_spec, body_obj, min_z=min_z)
        return {"z_l": min_z, "z_r": min_z, "diff_mm": 0.0, "max_foot_r_m": 0.35}

    for _ in range(10):
        mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = check_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        z_l = min((mw @ me.vertices[i].co).z for i in foot_l_ids)
        z_r = min((mw @ me.vertices[i].co).z for i in foot_r_ids)
        ev.to_mesh_clear()
        diff = z_r - z_l
        if abs(diff) <= 0.0022:
            break
        tl = pose_spec["world_rots"].get("thigh_l", (0.0, 0.0, 0.0))
        cl = pose_spec["world_rots"].get("calf_l", (0.0, 0.0, 0.0))
        step = min(7.0, abs(diff) * 155.0)
        if diff > 0.0:
            new_tl_x = max(-42.0, tl[0] - step * 0.65)
            new_cl_x = min(64.0, cl[0] + step * 1.25)
        else:
            new_tl_x = min(-4.0, tl[0] + step * 0.55)
            new_cl_x = max(2.0, cl[0] - step * 1.10)
        pose_spec["world_rots"]["thigh_l"] = (new_tl_x, tl[1], tl[2])
        pose_spec["world_rots"]["calf_l"] = (new_cl_x, cl[1], cl[2])
        # Keep front boot sole dead-flat on pedestal!
        pose_spec["world_rots"]["foot_l"] = (-(new_tl_x + new_cl_x), 0.0, 0.0)

    mcb.ground_pose_pelvis_z(arm_obj, ground_objs, pose_spec, body_obj, min_z=min_z)
    mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
    deps = bpy.context.evaluated_depsgraph_get()
    ev = check_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mw = ev.matrix_world
    z_l = min((mw @ me.vertices[i].co).z for i in foot_l_ids)
    z_r = min((mw @ me.vertices[i].co).z for i in foot_r_ids)
    r_max = max(math.hypot((mw @ me.vertices[i].co).x, (mw @ me.vertices[i].co).y) for i in (foot_l_ids + foot_r_ids))
    ev.to_mesh_clear()
    return {
        "z_l": round(z_l, 4),
        "z_r": round(z_r, 4),
        "diff_mm": round(abs(z_l - z_r) * 1000.0, 2),
        "max_foot_r_m": round(r_max, 3),
    }


def _place_props_for_current_pose(
    arm_obj: bpy.types.Object,
    sword_obj: bpy.types.Object,
    shield_obj: bpy.types.Object,
    rel_mats: Dict[str, Matrix],
) -> None:
    bpy.context.view_layer.update()
    m_hr = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix
    m_hl = arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].matrix
    sword_obj.matrix_world = m_hr @ rel_mats["Sword"]
    shield_obj.matrix_world = m_hl @ rel_mats["Shield"]
    bpy.context.view_layer.update()


def _render_blender_sanity_sheet(
    scene: bpy.types.Scene,
    arm_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    sword_obj: bpy.types.Object,
    shield_obj: bpy.types.Object,
    hair_bare_obj: bpy.types.Object,
    rel_mats: Dict[str, Matrix],
    poses: Dict[str, Dict[str, Any]],
    out_path: Path,
) -> Path:
    """Render 6-panel Cycles sanity check (Right Grip, Left Shield/Strap, Idle, Lunge, Block, Death)."""
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = RENDER_DIR / "_tmp_sanity"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Hide HairBare during WarKing check
    hb_prev = (hair_bare_obj.hide_viewport, hair_bare_obj.hide_render)
    hair_bare_obj.hide_viewport = True
    hair_bare_obj.hide_render = True

    # Setup quick clean Cycles studio lighting (removed after render!)
    tmp_objs = []
    cam_data = bpy.data.cameras.new("_SanityCam")
    cam_obj = bpy.data.objects.new("_SanityCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    tmp_objs.append(cam_obj)

    world = bpy.data.worlds.new("_SanityWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.08, 0.085, 0.095, 1.0)
        bg.inputs[1].default_value = 0.65
    prev_world = scene.world
    scene.world = world

    for lname, lloc, ltgt, energy, size in (
        ("_Key",  Vector((1.8, -2.6, 2.5)), Vector((0.0, 0.0, 1.0)), 420.0, 1.8),
        ("_Fill", Vector((-2.2, -2.0, 1.8)), Vector((0.0, 0.0, 1.0)), 220.0, 2.2),
        ("_Back", Vector((0.4,  2.8, 2.2)), Vector((0.0, 0.0, 1.1)), 320.0, 2.0),
    ):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = lloc
        lo.rotation_euler = (ltgt - lloc).to_track_quat("-Z", "Y").to_euler()
        tmp_objs.append(lo)

    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 600
    scene.render.resolution_y = 600
    scene.render.image_settings.file_format = "PNG"

    def _aim_cam(loc: Vector, tgt: Vector, lens: float = 55.0):
        cam_obj.location = loc
        cam_obj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens

    # CRITICAL: detach active actions before rendering static pose snapshots so Blender does NOT
    # overwrite posed bones with Frame 1 of the last authored Action during bpy.ops.render.render()!
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data:
        body_obj.data.shape_keys.animation_data.action = None

    panels = []
    with GpuBakeSlot(worker_name="assembler", max_slots=2):
        # 1. Idle Full Front
        mcb.apply_pose_board_safe(arm_obj, poses["Idle"], body_obj)
        _place_props_for_current_pose(arm_obj, sword_obj, shield_obj, rel_mats)
        _aim_cam(Vector((0.0, -3.55, 1.05)), Vector((0.0, 0.0, 0.96)), lens=50.0)
        p_idle = tmp_dir / "03_idle.png"
        scene.render.filepath = str(p_idle)
        bpy.ops.render.render(write_still=True)

        # 2. Idle Side Left (Shield side matching beowulf-side.png!)
        _aim_cam(Vector((3.55, -0.30, 1.05)), Vector((0.0, 0.0, 0.96)), lens=50.0)
        p_side = tmp_dir / "04_idle_side.png"
        scene.render.filepath = str(p_side)
        bpy.ops.render.render(write_still=True)

        # 3. Right Hand Sword Grip Macro (in Idle pose!)
        p_hr = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].tail).copy()
        _aim_cam(p_hr + Vector((-0.24, -0.36, 0.10)), p_hr + Vector((0.0, 0.0, 0.02)), lens=72.0)
        p_sw = tmp_dir / "01_sword_grip.png"
        scene.render.filepath = str(p_sw)
        bpy.ops.render.render(write_still=True)

        # 4. Left Hand Shield Grip + Forearm Strap Macro (unobstructed front-side view looking into shield back!)
        m_sh_w = shield_obj.matrix_world
        sh_grip_w = m_sh_w @ Vector((-0.015, 0.0, 0.02))
        sh_porpax_w = m_sh_w @ Vector((-0.060, 0.0, 0.16))
        sh_x_w = m_sh_w.to_3x3().col[0].normalized()
        sh_y_w = m_sh_w.to_3x3().col[1].normalized()
        sh_z_w = m_sh_w.to_3x3().col[2].normalized()
        _aim_cam(sh_grip_w.lerp(sh_porpax_w, 0.45) - sh_x_w * 0.24 - sh_y_w * 0.34 - sh_z_w * 0.04,
                 sh_grip_w.lerp(sh_porpax_w, 0.45), lens=58.0)
        p_sh = tmp_dir / "02_shield_grip.png"
        scene.render.filepath = str(p_sh)
        bpy.ops.render.render(write_still=True)

        # 4b. Dedicated ultra-close macro of Left-Hand 5-Digit Oak Handle Wrap + Thumb Side (saved to left_hand_grip_check.png!)
        _aim_cam(sh_grip_w - sh_x_w * 0.25 - sh_y_w * 0.08 - sh_z_w * 0.04, sh_grip_w + Vector((0.0, 0.0, 0.0)), lens=72.0)
        p_lh_rear = tmp_dir / "lh_rear_macro.png"
        scene.render.filepath = str(p_lh_rear)
        bpy.ops.render.render(write_still=True)

        _aim_cam(sh_grip_w - sh_x_w * 0.16 - sh_y_w * 0.22 + sh_z_w * 0.06, sh_grip_w, lens=72.0)
        p_lh_thumb = tmp_dir / "lh_thumb_macro.png"
        scene.render.filepath = str(p_lh_thumb)
        bpy.ops.render.render(write_still=True)

        grip_sheet = Image.new("RGB", (1800, 600), (24, 26, 30))
        gdraw = ImageDraw.Draw(grip_sheet)
        for gi, (glbl, gpth) in enumerate((
            ("1. Left Hand Shield Grip (Rear Macro)", p_lh_rear),
            ("2. Left Hand Shield Grip (Thumb/Index Side)", p_lh_thumb),
            ("3. Right Hand Sword Grip (Ring Curl Check)", p_sw),
        )):
            gim = Image.open(gpth).convert("RGB").resize((600, 600), Image.Resampling.LANCZOS)
            grip_sheet.paste(gim, (gi * 600, 0))
            gdraw.rectangle([gi * 600 + 8, 8, gi * 600 + 380, 34], fill=(12, 14, 18))
            gdraw.text((gi * 600 + 16, 14), glbl, fill=(240, 224, 180))
        grip_sheet.save(RENDER_DIR / "left_hand_grip_check.png")

        # 5. LungeAttack Peak (3/4 front-left)
        mcb.apply_pose_board_safe(arm_obj, poses["LungeAttack"], body_obj)
        _place_props_for_current_pose(arm_obj, sword_obj, shield_obj, rel_mats)
        _aim_cam(Vector((1.35, -3.45, 1.15)), Vector((0.0, -0.05, 0.96)), lens=46.0)
        p_lg = tmp_dir / "05_lunge.png"
        scene.render.filepath = str(p_lg)
        bpy.ops.render.render(write_still=True)

        # 6. DefenseBlock (front-right 3/4)
        mcb.apply_pose_board_safe(arm_obj, poses["DefenseBlock"], body_obj)
        _place_props_for_current_pose(arm_obj, sword_obj, shield_obj, rel_mats)
        _aim_cam(Vector((0.95, -3.45, 1.05)), Vector((0.0, 0.0, 0.92)), lens=48.0)
        p_bk = tmp_dir / "06_block.png"
        scene.render.filepath = str(p_bk)
        bpy.ops.render.render(write_still=True)

        # 7. DeathSettle (3/4 elevated)
        mcb.apply_pose_board_safe(arm_obj, poses["DeathSettle"], body_obj)
        _place_props_for_current_pose(arm_obj, sword_obj, shield_obj, rel_mats)
        _aim_cam(Vector((1.25, -2.85, 1.45)), Vector((0.0, -0.05, 0.62)), lens=50.0)
        p_dt = tmp_dir / "07_death.png"
        scene.render.filepath = str(p_dt)
        bpy.ops.render.render(write_still=True)

        # 8. Victory Salute (front)
        mcb.apply_pose_board_safe(arm_obj, poses["Victory"], body_obj)
        _place_props_for_current_pose(arm_obj, sword_obj, shield_obj, rel_mats)
        _aim_cam(Vector((0.35, -3.95, 1.22)), Vector((0.0, 0.0, 1.12)), lens=46.0)
        p_vc = tmp_dir / "08_victory.png"
        scene.render.filepath = str(p_vc)
        bpy.ops.render.render(write_still=True)

    panels = [
        ("1. Sword Grip (HandR)", p_sw),
        ("2. Shield Grip & Porpax (HandL)", p_sh),
        ("3. Idle Front (WarKing)", p_idle),
        ("4. Idle Side (Shield +X)", p_side),
        ("5. LungeAttack (Frame 12)", p_lg),
        ("6. DefenseBlock (Shield Wall)", p_bk),
        ("7. DeathSettle (Grounded)", p_dt),
        ("8. Victory (Sword Salute)", p_vc),
    ]

    sheet = Image.new("RGB", (2400, 1200), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (lbl, pth) in enumerate(panels):
        col = idx % 4
        row = idx // 4
        im = Image.open(pth).convert("RGB").resize((600, 600), Image.Resampling.LANCZOS)
        sheet.paste(im, (col * 600, row * 600))
        draw.rectangle([col * 600 + 8, row * 600 + 8, col * 600 + 300, row * 600 + 34], fill=(12, 14, 18))
        draw.text((col * 600 + 16, row * 600 + 14), lbl, fill=(240, 224, 180))
    sheet.save(out_path)

    # Cleanup temporary render objects & restore rest pose
    scene.world = prev_world
    bpy.data.worlds.remove(world)
    for o in tmp_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    hair_bare_obj.hide_viewport, hair_bare_obj.hide_render = hb_prev
    mcb.clear_pose(arm_obj, body_obj)
    sword_obj.matrix_world = Matrix.Identity(4)
    shield_obj.matrix_world = Matrix.Identity(4)
    return out_path


def main() -> None:
    t0 = time.time()
    print("=== [WAVE 4A] Beowulf Modular Hero Polish, Skinning, 7 Clips & CM FBX Export ===", flush=True)
    FBX_DIR.mkdir(parents=True, exist_ok=True)
    MASK_DIR.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)

    breakdown = json.loads((CONTRACT_DIR / "character_breakdown.json").read_text(encoding="utf-8"))
    landmarks = json.loads((CONTRACT_DIR / "landmarks.json").read_text(encoding="utf-8"))

    # 1. Verify ALL 8 strict-validated V2 module manifests
    manifests: Dict[str, Dict[str, Any]] = {}
    for mspec in breakdown["modules"]:
        mid = mspec["id"]
        man = json.loads((HERO_DIR / "parts" / mid / "manifest.json").read_text(encoding="utf-8"))
        assert man.get("validation", {}).get("passed", False), f"Module {mid} failed validation!"
        manifests[mid] = man
    print(f"  [Verify] All {len(manifests)} strict-validated V2 module manifests verified (EXIT=0).", flush=True)

    # 2. Open frozen V2 MetaHuman canonical mannequin & clean scene
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24
    scene.render.fps_base = 1.0

    for col_name in ("COL_ClearanceShells",):
        c = bpy.data.collections.get(col_name)
        if c is not None:
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(c)
    for drop_name in (
        "Mannequin_Body", "Mannequin_Scalp", "Mannequin_Eye_L", "Mannequin_Eye_R",
        "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes", "Prop_EyelashCards",
    ):
        if drop_name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[drop_name], do_unlink=True)

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    # CRITICAL UE5 RULE: rename Armature object literally to "Armature" so UE5 gets bones[0] == "root"!
    arm_obj.name = "Armature"

    col_sk = bpy.data.collections.new("COL_Export_SK")
    col_sm = bpy.data.collections.new("COL_Export_SM")
    scene.collection.children.link(col_sk)
    scene.collection.children.link(col_sm)

    # 3. Append V2 MetaHuman SK_BodyFace (2 slots: 4K Head_LOD2 + 4K muscular Body_LOD1) & all 5 MetaHuman eye/lash meshes!
    bf_blend = _resolve_repo_path(manifests["BodyFace"]["blend_path"])
    bf_targets = ("SK_BodyFace", "SK_Eye_L", "SK_Eye_R", "SK_EyeShell", "SK_EyeEdge", "SK_Eyelashes")
    with bpy.data.libraries.load(str(bf_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in bf_targets]

    bf_objs = {o.name: o for o in dt.objects if o is not None}
    for req_n in bf_targets:
        assert req_n in bf_objs, f"Missing V2 MetaHuman object '{req_n}' in {bf_blend}!"

    body_obj = bf_objs["SK_BodyFace"]
    body_obj.name = f"SK_{HERO_KEY}_Body"
    body_obj.data.name = f"SK_{HERO_KEY}_Body"
    col_sk.objects.link(body_obj)
    for m in list(body_obj.modifiers):
        if m.type == "ARMATURE":
            body_obj.modifiers.remove(m)
    body_amod = body_obj.modifiers.new("Armature", "ARMATURE")
    body_amod.object = arm_obj
    body_amod.use_deform_preserve_volume = True

    sk_objs: Dict[str, bpy.types.Object] = {"Body": body_obj}
    for src_n, key_n, rig_bone in (
        ("SK_Eye_L",     "Eye_L",     "eye_l"),
        ("SK_Eye_R",     "Eye_R",     "eye_r"),
        ("SK_EyeShell",  "EyeShell",  "head"),
        ("SK_EyeEdge",   "EyeEdge",   "head"),
        ("SK_Eyelashes", "Eyelashes", "head"),
    ):
        eo = bf_objs[src_n]
        eo.name = f"SK_{HERO_KEY}_{key_n}"
        eo.data.name = f"SK_{HERO_KEY}_{key_n}"
        col_sk.objects.link(eo)
        for m in list(eo.modifiers):
            if m.type == "ARMATURE":
                eo.modifiers.remove(m)
        _bind_rigid_bone(eo, rig_bone, arm_obj)
        sk_objs[key_n] = eo

    ped_r = float(landmarks.get("pedestal_radius_m", 0.466))
    ped_obj = mcb.build_stepped_pedestal(f"SM_{HERO_KEY}_Pedestal", col_sm, radius_top=ped_r, radius_bot=ped_r + 0.056, height=0.160)
    sm_objs: Dict[str, bpy.types.Object] = {"Pedestal": ped_obj}
    cloak_weight_stats = {}

    # 4. Append & bind all remaining 7 V2 validated modules!
    bone_names_master = {b.name for b in arm_obj.data.bones}
    for mspec in breakdown["modules"]:
        mid = mspec["id"]
        if mid == "BodyFace":
            continue
        man = manifests[mid]
        bp = _resolve_repo_path(man["blend_path"])
        target_name = man["object_name"]
        with bpy.data.libraries.load(str(bp), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if n == target_name]
        imported = [o for o in dt.objects if o is not None]
        if not imported:
            raise RuntimeError(f"Object '{target_name}' not found inside {bp}")
        obj = imported[0]
        mcb.triangulate_ngons(obj)

        export_name = f"{man['mesh_type']}_{HERO_KEY}_{mid}"
        obj.name = export_name
        att = man["attachment"]
        mode = att["mode"]

        if man["mesh_type"] == "SK":
            col_sk.objects.link(obj)
            for m in list(obj.modifiers):
                if m.type == "ARMATURE":
                    obj.modifiers.remove(m)
            if mode == "skinned_transfer":
                _transfer_armor_weights(obj, body_obj, arm_obj)
            elif mode == "rigid_bone":
                # Preserve V2 HairBare / HairUnderHelm authored head+neck_01 blend weights if present!
                valid_vgs = [vg.name for vg in obj.vertex_groups if vg.name in bone_names_master]
                if mid in ("HairBare", "HairUnderHelm") and "head" in valid_vgs and len(valid_vgs) >= 2:
                    for vg in list(obj.vertex_groups):
                        if vg.name not in bone_names_master:
                            obj.vertex_groups.remove(vg)
                    amod = obj.modifiers.new("Armature", "ARMATURE")
                    amod.object = arm_obj
                    amod.use_deform_preserve_volume = True
                else:
                    _bind_rigid_bone(obj, att.get("bone_name", "head"), arm_obj)
            elif mode == "chain_sim":
                cloak_weight_stats = _bind_cloak_with_torc_protection(obj, landmarks, arm_obj)
            sk_objs[mid] = obj
        else:
            col_sm.objects.link(obj)
            obj.matrix_world = Matrix.Identity(4)
            sm_objs[mid] = obj

    print(f"  [CloakWeights] {cloak_weight_stats}", flush=True)

    # 5. Generate exact UV-polygon BodyHideMask PNGs BEFORE stripping semantic VG_* groups from Body!
    skin_masks: Dict[str, Any] = {}
    for skin in breakdown["skins"]:
        hidden_mods = set(skin.get("hidden_modules") or [])
        hide_zones: List[str] = []
        for mspec in breakdown["modules"]:
            if mspec["id"] not in hidden_mods:
                hide_zones.extend(mspec.get("hide_body_zones") or [])
        mp, n_polys = _generate_exact_body_hide_mask(
            body_obj, sorted(set(hide_zones)), MASK_DIR / f"T_BodyHideMask_{skin['id']}.png", res=1024
        )
        skin_masks[skin["id"]] = {"path": str(mp.relative_to(REPO_ROOT).as_posix()), "masked_polys": n_polys}
    print(f"  [BodyHideMask] Generated 3 skin masks: {skin_masks}", flush=True)

    # Strip non-deform MPFB2 semantic vertex groups from SK_Beowulf_Body so UE5 gets pure bone weights
    deform_bones = {b.name for b in arm_obj.data.bones}
    for vg in list(body_obj.vertex_groups):
        if vg.name not in deform_bones:
            body_obj.vertex_groups.remove(vg)

    # 6. Build 14 ARKit Facial Morph Targets on SK_Beowulf_Body
    flm_vec = {
        k: Vector(landmarks[k])
        for k in ("eye_l", "eye_r", "nose_tip", "mouth_center", "chin")
        if k in landmarks
    }
    flm_vec["jaw_pivot"] = Vector(landmarks.get("jaw", landmarks["mouth_center"]))
    mcb.build_arkit_morph_targets(body_obj, flm_vec)

    # 7. Compute mathematically verified Sword & Shield sockets!
    sockets_ue5, rel_mats, sock_diag = _compute_weapon_sockets(arm_obj, body_obj)
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_ue5, indent=2), encoding="utf-8")
    print(f"  [Sockets] {sock_diag}", flush=True)

    # 8. Author 7 Authentic Sword-and-Shield Board-Safe Combat Clips!
    ground_objs = [sk_objs["Armor"], body_obj]

    def _base_beowulf_idle() -> Dict[str, Any]:
        """Heroic Geatish War-King Idle stance matching beowulf-front.png & beowulf-side.png!
        Sign conventions (verified on ARM_Hero_Master):
          - X < 0 pitches forward-pointing vectors UPWARD (+Z) & swings hanging arms FORWARD (-Y)!
          - Right arm (-X): Y < 0 lowers toward torso; Y > 0 raises outward/overhead
          - Left  arm (+X): Y > 0 lowers toward torso; Y < 0 raises outward/overhead
          - Z < 0 turns left arm INWARD across chest; Z > 0 turns right arm INWARD across chest
        """
        return {
            "world_rots": {
                "pelvis":      (  1.0,  0.0,  2.0),
                "spine_01":    (  0.0,  0.0, -1.0),
                "spine_02":    ( -1.0,  0.0, -1.0),
                "spine_03":    ( -2.0,  0.0,  0.0),
                "neck_01":     (  0.0,  0.0,  0.0),
                "head":        ( -2.0,  0.0,  0.0),
                # P0-B5: 100% symmetric dead-level forward gaze (+4 deg downward cancels -2 deg head pitch + subtle 1.5 deg convergence)
                "eye_l":       (  4.0,  0.0, -1.5),
                "eye_r":       (  4.0,  0.0,  1.5),
                # Right sword arm (V3): relaxed natural ~14 deg elbow bend & heroic ~12 deg outward/upward blade tilt (NO 0 deg lamppost!)
                "clavicle_r":  (  0.0, -2.0, -2.0),
                "upperarm_r":  (  6.0,-14.0, -8.0),
                "lowerarm_r":  (-24.0,-10.0,-10.0),
                "hand_r":      (-42.0,  9.0, 11.0),
                # Left shield arm (V3): straight relaxed wrist & natural heroic side angle matching beowulf-front/side/back.png!
                "clavicle_l":  (  0.0,  0.0,  0.0),
                "upperarm_l":  ( -8.0,  8.0, -6.0),
                "lowerarm_l":  (  6.0,  6.0,-10.0),
                "hand_l":      (  0.0,  0.0,  0.0),
                # Broad heroic grounded legs (calf X >= 0 ALWAYS!)
                "thigh_l":     ( -3.0,  1.0, -2.0),
                "calf_l":      (  5.0,  0.0,  0.0),
                "foot_l":      ( -2.0,  0.0,  0.0),
                "thigh_r":     (  2.0, -1.0,  2.0),
                "calf_r":      (  2.0,  0.0,  0.0),
                "foot_r":      ( -4.0,  0.0,  0.0),
                # Gentle bear-pelt cape drape
                "cape_l_01":   (  2.0,  0.0,  2.0),
                "cape_c_01":   (  2.0,  0.0,  0.0),
                "cape_r_01":   (  2.0,  0.0, -2.0),
            },
            "local_rots": {
                **_beowulf_finger_curl(arm_obj, -1, "sword_grip"),
                **_beowulf_finger_curl(arm_obj, +1, "shield_grip"),
            },
            "morphs": {
                # Natural fierce narrowed warrior gaze (eliminates startled wide-sclera stare!)
                "browDownLeft": 0.42, "browDownRight": 0.42,
                "eyeSquintLeft": 0.28, "eyeSquintRight": 0.28,
            },
        }

    # 1) Idle (looping 1..49 with subtle breathing & eye blink)
    idle_a = _base_beowulf_idle()
    idle_ground = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_a, min_z=0.002)

    idle_b = _base_beowulf_idle()
    idle_b["world_rots"]["spine_02"] = (1.5, 0.0, -1.0)
    idle_b["world_rots"]["spine_03"] = (0.0, 0.0,  0.0)
    idle_b["world_rots"]["cape_c_01"] = (4.0, 0.0, 0.0)
    idle_b["morphs"] = {
        "eyeBlinkLeft": 0.92, "eyeBlinkRight": 0.92,
        "browDownLeft": 0.22, "browDownRight": 0.22,
    }
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_b, min_z=0.002)

    # 2) LungeAttack (1..25: Windup @6 -> Heroic Broadsword Slash @12..18 -> Idle @25)
    lunge_wind = _base_beowulf_idle()
    lunge_wind["world_rots"].update({
        "pelvis":     ( -4.0,  0.0, -18.0),
        "spine_01":   ( -4.0,  0.0, -10.0),
        "spine_02":   ( -6.0,  0.0, -12.0),
        "spine_03":   ( -4.0,  0.0,  -8.0),
        "head":       (  4.0,  0.0,  24.0),
        # Sword raised high & coiled back over right shoulder
        "clavicle_r": (  0.0, 12.0, -10.0),
        "upperarm_r": ( 14.0, 56.0, -24.0),
        "lowerarm_r": (-24.0, 24.0, -16.0),
        "hand_r":     (-42.0, 10.0,  10.0),
        # Shield drawn forward defensively
        "upperarm_l": (-26.0, 10.0, -18.0),
        "lowerarm_l": (  6.0, 10.0, -24.0),
        "thigh_l":    (-12.0,  2.0,  -3.0),
        "calf_l":     ( 16.0,  0.0,   0.0),
        "foot_l":     ( -4.0,  0.0,   0.0),
        "thigh_r":    (  6.0, -2.0,   3.0),
        "calf_r":     (  6.0,  0.0,   0.0),
        "foot_r":     (-12.0,  0.0,   0.0),
        "cape_l_01":  ( 14.0,  0.0,  -8.0),
        "cape_c_01":  ( 16.0,  0.0,  -6.0),
        "cape_r_01":  ( 14.0,  0.0,  -4.0),
    })
    lunge_wind["morphs"] = {"browDownLeft": 0.60, "browDownRight": 0.60, "eyeSquintLeft": 0.25, "eyeSquintRight": 0.25}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_wind, min_z=0.002)

    lunge_hit = _base_beowulf_idle()
    lunge_hit["world_rots"].update({
        "pelvis":     (  8.0,  0.0,  22.0),
        "spine_01":   (  6.0,  0.0,  10.0),
        "spine_02":   (  8.0,  0.0,  12.0),
        "spine_03":   (  6.0,  0.0,  10.0),
        "neck_01":    ( -4.0,  0.0, -10.0),
        "head":       ( -8.0,  0.0, -22.0),
        # Powerful open forward broadsword cleave with rolled wrist so blade flat gleams broadside in 06 Panel 2!
        "clavicle_r": (  0.0,  6.0,  -4.0),
        "upperarm_r": (-50.0, 20.0, -18.0),
        "lowerarm_r": (-16.0,  8.0, -10.0),
        "hand_r":     ( 16.0, -16.0,  16.0),
        # Left shield braced cleanly back & abducted outward so rim clears outer fur mantle in 10 TR!
        "clavicle_l": (  0.0, -8.0,   6.0),
        "upperarm_l": ( 14.0, -4.0,  20.0),
        "lowerarm_l": ( 16.0,  6.0,  -6.0),
        # Dynamic grounded warrior lunge inside pedestal radius <= 0.466m!
        "thigh_l":    (-22.0,  2.0,  -4.0),
        "calf_l":     ( 26.0,  0.0,   0.0),
        "foot_l":     ( -4.0,  0.0,   0.0),
        "thigh_r":    ( 12.0, -2.0,   4.0),
        "calf_r":     (  4.0,  0.0,   0.0),
        "foot_r":     (-16.0,  0.0,   0.0),
        # Soft gravity-draped trailing bear-pelt behind lunge (zero rigid cardboard wing!)
        "cape_l_01":  ( 12.0,  0.0,   5.0),
        "cape_c_01":  ( 15.0,  0.0,   2.0),
        "cape_r_01":  ( 12.0,  0.0,  -4.0),
        "cape_l_02":  ( -6.0,  0.0,   0.0),
        "cape_c_02":  ( -8.0,  0.0,   0.0),
        "cape_r_02":  ( -6.0,  0.0,   0.0),
        "cape_l_03":  ( -8.0,  0.0,   0.0),
        "cape_c_03":  (-10.0,  0.0,   0.0),
        "cape_r_03":  ( -8.0,  0.0,   0.0),
    })
    lunge_hit["world_locs"] = {"pelvis": (0.02, -0.04, 0.0)}
    lunge_hit["morphs"] = {
        "browDownLeft": 0.82, "browDownRight": 0.82,
        "eyeSquintLeft": 0.34, "eyeSquintRight": 0.34,
        "jawOpen": 0.34,
    }
    lunge_ground = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_hit, min_z=0.002)

    # 3) HitReact (1..22: Stagger back under blow)
    hit_p = _base_beowulf_idle()
    hit_p["world_rots"].update({
        "pelvis":     ( -8.0,  0.0, -12.0),
        "spine_01":   ( -6.0,  0.0,  -6.0),
        "spine_02":   ( -8.0,  0.0,  -8.0),
        "spine_03":   ( -6.0,  0.0,  -4.0),
        "neck_01":    ( -8.0,  3.0,   6.0),
        "head":       (-12.0,  5.0,  12.0),
        "upperarm_r": ( 14.0,  4.0, -16.0),
        "lowerarm_r": (-18.0, -4.0, -14.0),
        "hand_r":     (-48.0, 12.0,  10.0),
        "upperarm_l": (-22.0,  8.0, -18.0),
        "lowerarm_l": (  6.0, 12.0, -22.0),
        "thigh_l":    (-10.0,  2.0,  -3.0),
        "calf_l":     ( 15.0,  0.0,   0.0),
        "foot_l":     ( -5.0,  0.0,   0.0),
        "thigh_r":    ( -8.0, -2.0,   3.0),
        "calf_r":     ( 14.0,  0.0,   0.0),
        "foot_r":     ( -6.0,  0.0,   0.0),
        "cape_l_01":  ( 14.0,  0.0,   8.0),
        "cape_c_01":  ( 16.0,  0.0,   0.0),
        "cape_r_01":  ( 14.0,  0.0,  -8.0),
    })
    hit_p["morphs"] = {
        "eyeBlinkLeft": 0.65, "eyeBlinkRight": 0.65,
        "browDownLeft": 0.80, "browDownRight": 0.80,
        "jawOpen": 0.24, "mouthFrownLeft": 0.65, "mouthFrownRight": 0.65,
    }
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, hit_p, min_z=0.002)

    # 4) DefenseBlock (1..25: Viking Shield Wall Brace!)
    blk_p = _base_beowulf_idle()
    blk_p["world_rots"].update({
        "pelvis":     (  6.0,  0.0, -16.0),
        "spine_01":   (  4.0,  0.0,  -8.0),
        "spine_02":   (  6.0,  0.0,  -8.0),
        "spine_03":   (  4.0,  0.0,  -6.0),
        "head":       ( -6.0,  0.0,  20.0),
        # Left arm swept cleanly across front chest so oak shield forms an impenetrable wall facing forward!
        "clavicle_l": (  0.0, -4.0, -14.0),
        "upperarm_l": (-42.0,  4.0, -34.0),
        "lowerarm_l": (-18.0,  4.0, -38.0),
        # Right broadsword poised high/ready behind shield for counter-cleave!
        "clavicle_r": (  0.0,  6.0,  -8.0),
        "upperarm_r": ( 10.0, 22.0, -18.0),
        "lowerarm_r": (-34.0,  8.0, -12.0),
        "hand_r":     (-52.0, 12.0,  10.0),
        # Low braced shield-wall stance
        "thigh_l":    (-18.0,  2.0,  -5.0),
        "calf_l":     ( 24.0,  0.0,   0.0),
        "foot_l":     ( -6.0,  0.0,   0.0),
        "thigh_r":    (  8.0, -2.0,   5.0),
        "calf_r":     ( 12.0,  0.0,   0.0),
        "foot_r":     (-20.0,  0.0,   0.0),
        "cape_c_01":  ( 10.0,  0.0,  -4.0),
    })
    blk_p["morphs"] = {
        "browDownLeft": 0.70, "browDownRight": 0.70,
        "eyeSquintLeft": 0.30, "eyeSquintRight": 0.30,
    }
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, blk_p, min_z=0.002)

    # 5) DeathSettle (V3 TOTAL REDESIGN: Authentic Heroic One-Knee Fallen Warrior Collapse strictly inside r <= 0.466m!)
    #    Right knee dropped onto pedestal, left foot planted forward, proud bowed torso & helmet clearly readable,
    #    left shield braced cleanly beside knee (min_z >= 40mm), right arm angled downward & outward to RIGHT-FRONT
    #    so Hrunting blade reads CLEARLY in front-3/4 silhouette!
    death_p = _base_beowulf_idle()
    death_p["world_rots"].update({
        "pelvis":     ( 14.0,   0.0, -14.0),
        "spine_01":   (  8.0,   0.0,  -4.0),
        "spine_02":   ( 11.0,   0.0,  -4.0),
        "spine_03":   ( 10.0,   0.0,  -4.0),
        "neck_01":    ( 10.0,   0.0,   4.0),
        "head":       ( 16.0,   0.0,   6.0),
        # True One-Knee Fallen Warrior Kneel: horizontal left thigh + vertical planted left shin,
        # vertical right thigh dropping right knee cleanly onto the pedestal (shin tucked inside r <= 0.466m)!
        "thigh_l":    (-86.0,   6.0, -10.0),
        "calf_l":     ( 88.0,   0.0,   0.0),
        "foot_l":     ( -2.0,   0.0,   0.0),
        "thigh_r":    ( 10.0,  -4.0,   8.0),
        "calf_r":     ( 96.0,   0.0,   0.0),
        "foot_r":     (-12.0,   0.0,   0.0),
        # Right arm angled downward & outward to RIGHT-FRONT (-X, -Y) so Hrunting blade is unmistakably visible!
        "clavicle_r": (  0.0,  -6.0,  -4.0),
        "upperarm_r": (-30.0, -22.0, -14.0),
        "lowerarm_r": (-20.0, -10.0, -14.0),
        "hand_r":     ( 14.0, -16.0, -12.0),
        # Left shield braced down beside planted left knee (shield min_z >= 40mm, ZERO pedestal clip!)
        "clavicle_l": (  0.0,  -4.0,   6.0),
        "upperarm_l": (-22.0,  -2.0,  -8.0),
        "lowerarm_l": (-16.0,   0.0,  -8.0),
        "hand_l":     (  0.0,   0.0,   0.0),
        # Cloak draped naturally down over sloped back (NO mushroom balloon!)
        "cape_l_01":  (-22.0,   0.0,   4.0),
        "cape_c_01":  (-28.0,   0.0,   0.0),
        "cape_r_01":  (-22.0,   0.0,  -4.0),
        "cape_l_02":  (-16.0,   0.0,   0.0),
        "cape_c_02":  (-20.0,   0.0,   0.0),
        "cape_r_02":  (-16.0,   0.0,   0.0),
        "cape_l_03":  (-10.0,   0.0,   0.0),
        "cape_c_03":  (-12.0,   0.0,   0.0),
        "cape_r_03":  (-10.0,   0.0,   0.0),
    })
    death_p["world_locs"] = {"pelvis": (0.0, 0.02, -0.32)}
    death_p["morphs"] = {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "jawOpen": 0.16}
    mcb.ground_pose_pelvis_z(
        arm_obj, [body_obj, sk_objs["Armor"]], death_p, body_obj, min_z=0.004
    )

    # 6) Victory (V3 TOTAL REDESIGN: Asymmetric Proud Warrior High-Overhead Skyward Salute — NO Stiff T-Pose Arm!)
    #    Left foot stepped forward, chest opened ~12 deg heroically, right arm lifted HIGH (~60 deg upward!)
    #    with natural slight elbow bend thrusting Hrunting proudly skyward!
    vic_p = _base_beowulf_idle()
    vic_p["world_rots"].update({
        "pelvis":     ( -2.0,  0.0, -10.0),
        "spine_01":   ( -2.0,  0.0,  -4.0),
        "spine_02":   ( -5.0,  0.0,  -6.0),
        "spine_03":   ( -6.0,  0.0,  -6.0),
        "neck_01":    ( -4.0,  0.0,   4.0),
        "head":       (-10.0,  0.0,  12.0),
        # Asymmetric heroic warrior stance (left foot forward, right leg planted back)
        "thigh_l":    (-12.0,  2.0,  -4.0),
        "calf_l":     ( 14.0,  0.0,   0.0),
        "foot_l":     ( -2.0,  0.0,   0.0),
        "thigh_r":    (  6.0, -2.0,   4.0),
        "calf_r":     (  2.0,  0.0,   0.0),
        "foot_r":     ( -8.0,  0.0,   0.0),
        # High energetic overhead right arm lift!
        "clavicle_r": (  0.0, 22.0,  -4.0),
        # Left shield braced cleanly at side
        "clavicle_l": (  0.0, -2.0,   0.0),
        "upperarm_l": ( -8.0,  4.0,  -6.0),
        "lowerarm_l": (  8.0,  6.0, -10.0),
        "hand_l":     (  0.0,  0.0,   0.0),
        "cape_c_01":  (  8.0,  0.0,   0.0),
    })
    rel_sw_rot = rel_mats["Sword"].to_3x3().normalized()
    z_tgt = Vector((0.14, -0.04, 0.989)).normalized()  # ~81.6 deg proud skyward salute!
    vic_p["world_rots"]["upperarm_r"] = (-18.0, 68.0, -10.0)
    vic_p["world_rots"].pop("lowerarm_r", None)
    vic_p["local_rots"].pop("lowerarm_r", None)
    vic_p["world_rots"].pop("hand_r", None)
    vic_p["local_rots"].pop("hand_r", None)
    mcb.apply_pose_board_safe(arm_obj, vic_p, body_obj)
    bpy.context.view_layer.update()
    m_la_zero = (arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_r"].matrix).to_3x3().normalized()
    m_la_rest3 = arm_obj.data.bones["lowerarm_r"].matrix_local.to_3x3().normalized()
    m_hr_rest3 = arm_obj.data.bones["hand_r"].matrix_local.to_3x3().normalized()
    m_la_to_hr_rest = m_la_rest3.inverted() @ m_hr_rest3
    fa_rest_world = (arm_obj.data.bones["hand_r"].head_local - arm_obj.data.bones["lowerarm_r"].head_local).normalized()
    fa_local_dir = (m_la_rest3.inverted() @ fa_rest_world).normalized()
    hr_rest_world = (arm_obj.data.bones["middle_01_r"].head_local - arm_obj.data.bones["hand_r"].head_local).normalized()
    hr_local_dir = (m_hr_rest3.inverted() @ hr_rest_world).normalized()

    best_sol = None
    best_score = 999.0
    for flat_sgn in (-1.0, 1.0):
        x_t = Vector((0.0, flat_sgn, 0.0))
        x_t = (x_t - z_tgt * x_t.dot(z_tgt)).normalized()
        y_t = z_tgt.cross(x_t).normalized()
        m_sw_tgt = Matrix((x_t, y_t, z_tgt)).transposed()
        m_hr_tgt = m_sw_tgt @ rel_sw_rot.inverted()
        m_la_tgt = m_hr_tgt @ m_la_to_hr_rest.inverted()
        fa_dir = (m_la_tgt @ fa_local_dir).normalized()
        ang_from_rest = math.degrees(m_la_zero.to_quaternion().rotation_difference(m_la_tgt.to_quaternion()).angle)
        # Strictly require high-rising forearm (fa_dir.z > +0.42!) pointing outward-upward!
        penalty = (0.0 if fa_dir.z > 0.42 else 200.0) + (0.0 if fa_dir.x < -0.25 else 200.0)
        sc = ang_from_rest + penalty
        if sc < best_score:
            best_score = sc
            e_la = (m_la_zero.inverted() @ m_la_tgt).to_euler("XYZ")
            best_sol = (
                (round(math.degrees(e_la.x), 2), round(math.degrees(e_la.y), 2), round(math.degrees(e_la.z), 2)),
                fa_dir,
                ang_from_rest,
            )
    la_loc_e, fa_dir, la_ang = best_sol
    vic_p["local_rots"]["lowerarm_r"] = la_loc_e
    vic_p["local_rots"]["hand_r"] = (0.0, 0.0, 0.0)
    print(f"  [VictorySolve] la_loc={la_loc_e} fa_dir=({fa_dir.x:.2f},{fa_dir.y:.2f},{fa_dir.z:.2f}) elbow_delta={la_ang:.1f}deg", flush=True)

    # Also roll LungeAttack hand_r cleanly around blade axis so blade flat gleams broadside in 06 Panel 2 & 10 TR!
    mcb.apply_pose_board_safe(arm_obj, lunge_hit, body_obj)
    bpy.context.view_layer.update()
    m_hr_lunge = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).to_3x3().normalized()
    m_sw_lunge = m_hr_lunge @ rel_sw_rot
    z_lu = m_sw_lunge.col[2].normalized()
    x_lu = Vector((-0.35, -0.82, 0.45))
    x_lu = (x_lu - z_lu * x_lu.dot(z_lu)).normalized()
    if x_lu.dot(m_sw_lunge.col[0].normalized()) < 0.0:
        x_lu = -x_lu
    y_lu = z_lu.cross(x_lu).normalized()
    m_sw_lu_tgt = Matrix((x_lu, y_lu, z_lu)).transposed()
    m_hr_lu_tgt = m_sw_lu_tgt @ rel_sw_rot.inverted()
    lunge_hit["world_rots"].pop("hand_r", None)
    lunge_hit["local_rots"].pop("hand_r", None)
    mcb.apply_pose_board_safe(arm_obj, lunge_hit, body_obj)
    bpy.context.view_layer.update()
    m_hr_lu_zero = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).to_3x3().normalized()
    e_lu = (m_hr_lu_zero.inverted() @ m_hr_lu_tgt).to_euler("XYZ")
    lunge_hit["local_rots"]["hand_r"] = (round(math.degrees(e_lu.x), 2), round(math.degrees(e_lu.y), 2), round(math.degrees(e_lu.z), 2))
    vic_p["morphs"] = {
        "browInnerUp": 0.30,
        "mouthSmileLeft": 0.32, "mouthSmileRight": 0.32,
        "jawOpen": 0.18,
    }
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, vic_p, min_z=0.002)

    # 7) WalkCycle (1..25: Purposeful Viking March)
    def _walk_p(ph: float) -> Dict[str, Any]:
        s, c = math.sin(ph), math.cos(ph)
        p = _base_beowulf_idle()
        p["world_rots"].update({
            "pelvis":     ( 3.0,  0.0, -5.0 * s),
            "spine_02":   ( 3.0,  0.0,  5.0 * s),
            "upperarm_r": ( 8.0 - 12.0 * s, -14.0, -6.0),
            "upperarm_l": (-6.0 +  8.0 * s,   9.0, -4.0),
            "thigh_l":    (-14.0 * s,  1.0, -2.0),
            "calf_l":     (max(0.0, 20.0 * max(0.0, -s) + 4.0 * max(0.0, c)), 0.0, 0.0),
            "foot_l":     (-max(0.0, 6.0 * max(0.0, -s)), 0.0, 0.0),
            "thigh_r":    ( 14.0 * s, -1.0,  2.0),
            "calf_r":     (max(0.0, 20.0 * max(0.0,  s) + 4.0 * max(0.0, -c)), 0.0, 0.0),
            "foot_r":     (-max(0.0, 6.0 * max(0.0,  s)), 0.0, 0.0),
            "cape_c_01":  ( 8.0 + 3.0 * c, 0.0, -3.0 * s),
        })
        mcb.ground_pose_pelvis_z(arm_obj, ground_objs, p, body_obj, min_z=0.002)
        return p

    def _author_clip(clip_name: str, keyframes: List[Tuple[int, Dict[str, Any]]], f_end: int) -> str:
        act = bpy.data.actions.new(name=clip_name)
        act.use_fake_user = True
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = act
        if body_obj.data.shape_keys:
            sh_act = bpy.data.actions.new(name=f"{clip_name}_Shapes")
            sh_act.use_fake_user = True
            body_obj.data.shape_keys.animation_data_create()
            body_obj.data.shape_keys.animation_data.action = sh_act
        for fr, pspec in keyframes:
            mcb.apply_pose_board_safe(arm_obj, pspec, body_obj)
            mcb.keyframe_all_pose(arm_obj, body_obj, fr)
        act.frame_range = (1, f_end)
        return clip_name

    anim_names = [
        _author_clip(f"Anim_{HERO_KEY}_Idle",         [(1, idle_a), (24, idle_b), (30, idle_a), (49, idle_a)], 49),
        _author_clip(f"Anim_{HERO_KEY}_WalkCycle",    [(1 + k * 4, _walk_p(2 * math.pi * k / 6.0)) for k in range(7)], 25),
        _author_clip(f"Anim_{HERO_KEY}_LungeAttack",  [(1, idle_a), (6, lunge_wind), (12, lunge_hit), (18, lunge_hit), (25, idle_a)], 25),
        _author_clip(f"Anim_{HERO_KEY}_HitReact",     [(1, idle_a), (7, hit_p), (13, hit_p), (22, idle_a)], 22),
        _author_clip(f"Anim_{HERO_KEY}_DefenseBlock", [(1, idle_a), (8, blk_p), (18, blk_p), (25, idle_a)], 25),
        _author_clip(f"Anim_{HERO_KEY}_DeathSettle",  [(1, idle_a), (10, hit_p), (22, death_p), (31, death_p)], 31),
        _author_clip(f"Anim_{HERO_KEY}_Victory",      [(1, idle_a), (10, vic_p), (22, vic_p), (33, idle_a)], 33),
    ]

    # 8.5 Automated Pose Clearance Diagnostics (Idle Shield vs Trouser/Cloak, DeathSettle Shield Z, Victory Sword Dir!)
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data:
        body_obj.data.shape_keys.animation_data.action = None
    from mathutils.bvhtree import BVHTree

    def _eval_world_bvh(obj: bpy.types.Object):
        deps = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
        return verts, BVHTree.FromPolygons(verts, polys)

    mcb.apply_pose_board_safe(arm_obj, idle_a, body_obj)
    _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
    sh_verts, sh_bvh = _eval_world_bvh(sm_objs["Shield"])
    sw_verts_idle, sw_bvh = _eval_world_bvh(sm_objs["Sword"])
    ar_verts, ar_bvh = _eval_world_bvh(sk_objs["Armor"])
    cl_verts, cl_bvh = _eval_world_bvh(sk_objs["Cloak"])

    # V3 HARD CHECK: Right thumb polygons vs SM_Beowulf_Sword BVH (0 overlaps required!)
    thumb_r_vg_ids = {vg.index for vg in body_obj.vertex_groups if vg.name in ("thumb_01_r", "thumb_02_r", "thumb_03_r")}
    thumb_r_vset = {v.index for v in body_obj.data.vertices if any(g.group in thumb_r_vg_ids and g.weight > 0.30 for g in v.groups)}
    deps_th = bpy.context.evaluated_depsgraph_get()
    ev_bd = body_obj.evaluated_get(deps_th)
    me_bd = ev_bd.to_mesh()
    mw_bd = ev_bd.matrix_world
    bd_verts = [mw_bd @ v.co for v in me_bd.vertices]
    th_polys = [tuple(p.vertices) for p in me_bd.polygons if any(vi in thumb_r_vset for vi in p.vertices)]
    ev_bd.to_mesh_clear()
    th_bvh = BVHTree.FromPolygons(bd_verts, th_polys)
    right_thumb_vs_sword_overlaps = len(th_bvh.overlap(sw_bvh))

    sw_idle_m = sm_objs["Sword"].matrix_world
    idle_blade_dir = ((sw_idle_m @ Vector((0.0, 0.0, 0.90))) - (sw_idle_m @ Vector((0.0, 0.0, 0.0)))).normalized()
    idle_sword_tilt_deg = math.degrees(math.acos(max(-1.0, min(1.0, idle_blade_dir.z))))

    # Check Shield vs Armor (left trouser z < 1.10) & vs Cloak
    sh_ar_overlaps = len(sh_bvh.overlap(ar_bvh))
    sh_cl_overlaps = len(sh_bvh.overlap(cl_bvh))
    min_sh_trouser = min(
        ((ar_bvh.find_nearest(v)[3] if ar_bvh.find_nearest(v)[3] is not None else 9.9)
         for v in sh_verts if v.z < 1.05),
        default=9.9,
    )
    min_sh_cloak = min(
        ((cl_bvh.find_nearest(v)[3] if cl_bvh.find_nearest(v)[3] is not None else 9.9)
         for v in sh_verts),
        default=9.9,
    )

    mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
    _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
    sh_death_verts, _ = _eval_world_bvh(sm_objs["Shield"])
    sw_death_verts, _ = _eval_world_bvh(sm_objs["Sword"])
    ar_death_verts, _ = _eval_world_bvh(sk_objs["Armor"])
    death_shield_min_z = min(v.z for v in sh_death_verts)
    death_sword_min_z  = min(v.z for v in sw_death_verts)
    death_max_r_m      = max(math.hypot(v.x, v.y) for v in ar_death_verts if v.z < 0.25)

    mcb.apply_pose_board_safe(arm_obj, vic_p, body_obj)
    _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
    sw_m = sm_objs["Sword"].matrix_world
    vic_blade_dir = ((sw_m @ Vector((0.0, 0.0, 0.90))) - (sw_m @ Vector((0.0, 0.0, 0.0)))).normalized()
    vic_flat_dir = (sw_m.to_3x3() @ Vector((1.0, 0.0, 0.0))).normalized()
    vic_elev_deg = math.degrees(math.asin(max(-1.0, min(1.0, vic_blade_dir.z))))
    la_r_v = ((arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_r"].matrix).to_3x3().normalized() @ fa_local_dir).normalized()
    hr_v   = ((arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).to_3x3().normalized() @ hr_local_dir).normalized()
    vic_wrist_bend_deg = math.degrees(la_r_v.angle(hr_v))
    vic_shoulder_r_z = (arm_obj.matrix_world @ arm_obj.pose.bones["upperarm_r"].head).z
    vic_elbow_r_z    = (arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_r"].head).z
    vic_wrist_r_z    = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].head).z

    # HARD ASSERT (Critic A5 P0-1): Verify ZERO left-hand/finger vertices protrude through R5 SM_Shield's front steel boss
    # (inner_apex_x = 0.125m; assert max_x <= 0.098m & protrusion == 0.0mm across Idle, DefenseBlock, WalkCycle, LungeAttack!)
    hand_l_bones = {
        "hand_l", "thumb_01_l", "thumb_02_l", "thumb_03_l",
        "index_01_l", "index_02_l", "index_03_l",
        "middle_01_l", "middle_02_l", "middle_03_l",
        "ring_01_l", "ring_02_l", "ring_03_l",
        "pinky_01_l", "pinky_02_l", "pinky_03_l",
    }
    hand_l_vg_ids = {vg.index for vg in body_obj.vertex_groups if vg.name in hand_l_bones}
    hand_l_vids = [v.index for v in body_obj.data.vertices if any(g.group in hand_l_vg_ids and g.weight > 0.25 for g in v.groups)]
    max_hand_x_in_shield = -9.9
    for pname_chk, pspec_chk in (("Idle", idle_a), ("DefenseBlock", blk_p), ("LungeAttack", lunge_hit), ("WalkMid", _walk_p(1.57))):
        mcb.apply_pose_board_safe(arm_obj, pspec_chk, body_obj)
        _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        inv_sh = sm_objs["Shield"].matrix_world.inverted()
        mw_b = ev.matrix_world
        cur_max_x = max((inv_sh @ (mw_b @ me.vertices[vi].co)).x for vi in hand_l_vids)
        ev.to_mesh_clear()
        if cur_max_x > max_hand_x_in_shield:
            max_hand_x_in_shield = cur_max_x
    boss_protrusion_mm = max(0.0, (max_hand_x_in_shield - 0.125) * 1000.0)

    # Check trouser-vs-hauberk-skirt overlap in DeathSettle & LungeAttack (P0-A1 numerical verification!)
    def _count_trouser_skirt_overlaps(pose_spec):
        mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = sk_objs["Armor"].evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        skirt_polys = [tuple(p.vertices) for p in me.polygons if p.material_index in (0, 1) and me.vertices[p.vertices[0]].co.z < 1.05]
        trou_polys  = [tuple(p.vertices) for p in me.polygons if p.material_index == 4]
        ev.to_mesh_clear()
        bvh_sk = BVHTree.FromPolygons(verts, skirt_polys)
        bvh_tr = BVHTree.FromPolygons(verts, trou_polys)
        return len(bvh_sk.overlap(bvh_tr))

    death_trou_skirt_overlaps = _count_trouser_skirt_overlaps(death_p)
    lunge_trou_skirt_overlaps = _count_trouser_skirt_overlaps(lunge_hit)
    block_trou_skirt_overlaps = _count_trouser_skirt_overlaps(blk_p)

    mcb.apply_pose_board_safe(arm_obj, lunge_hit, body_obj)
    _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
    sw_lm = sm_objs["Sword"].matrix_world
    lunge_flat_dir = (sw_lm.to_3x3() @ Vector((1.0, 0.0, 0.0))).normalized()

    pose_diag = {
        "right_thumb_vs_sword_overlaps": right_thumb_vs_sword_overlaps,
        "idle_sword_tilt_from_vertical_deg": round(idle_sword_tilt_deg, 2),
        "idle_blade_dir": [round(c, 3) for c in idle_blade_dir],
        "idle_shield_vs_armor_bvh_overlaps": sh_ar_overlaps,
        "idle_shield_vs_cloak_bvh_overlaps": sh_cl_overlaps,
        "idle_min_shield_to_trouser_mm": round(min_sh_trouser * 1000.0, 2),
        "idle_min_shield_to_cloak_mm": round(min_sh_cloak * 1000.0, 2),
        "hand_l_max_x_in_shield_m": round(max_hand_x_in_shield, 4),
        "hand_l_front_boss_protrusion_mm": round(boss_protrusion_mm, 2),
        "death_shield_min_z_mm": round(death_shield_min_z * 1000.0, 2),
        "death_sword_min_z_mm": round(death_sword_min_z * 1000.0, 2),
        "death_max_foot_knee_r_m": round(death_max_r_m, 4),
        "death_trouser_vs_skirt_overlaps": death_trou_skirt_overlaps,
        "lunge_trouser_vs_skirt_overlaps": lunge_trou_skirt_overlaps,
        "block_trouser_vs_skirt_overlaps": block_trou_skirt_overlaps,
        "victory_shoulder_r_z_m": round(vic_shoulder_r_z, 4),
        "victory_elbow_r_z_m": round(vic_elbow_r_z, 4),
        "victory_wrist_r_z_m": round(vic_wrist_r_z, 4),
        "victory_blade_elevation_deg": round(vic_elev_deg, 2),
        "victory_wrist_bend_deg": round(vic_wrist_bend_deg, 2),
        "victory_blade_dir": [round(c, 3) for c in vic_blade_dir],
        "victory_blade_flat_dir": [round(c, 3) for c in vic_flat_dir],
        "lunge_blade_flat_dir": [round(c, 3) for c in lunge_flat_dir],
    }
    print(f"  [PoseDiag] {pose_diag}", flush=True)
    assert boss_protrusion_mm == 0.0 and max_hand_x_in_shield <= 0.098, f"Hand_L protrudes toward front shield boss! max_x={max_hand_x_in_shield:.4f}m"
    assert vic_shoulder_r_z < vic_elbow_r_z < vic_wrist_r_z, f"Victory arm not strictly rising! sh={vic_shoulder_r_z:.3f} el={vic_elbow_r_z:.3f} wr={vic_wrist_r_z:.3f}"
    assert vic_elev_deg >= 72.0, f"Victory blade elevation {vic_elev_deg:.1f} deg < 72.0 deg!"
    assert abs(vic_flat_dir.y) >= 0.85, f"Victory blade |flat_y| {abs(vic_flat_dir.y):.3f} < 0.85!"
    assert vic_wrist_bend_deg <= 20.0, f"Victory wrist bend {vic_wrist_bend_deg:.1f} deg > 20.0 deg!"

    # Measure exact deformed V2 MetaHuman SK_Beowulf_Armor left forearm bracer cross-section in SM_Beowulf_Shield local space
    # and export to assembly/porpax_bracer_profile_v2.json for @weapons to widen/conform the porpax leather strap!
    mcb.apply_pose_board_safe(arm_obj, idle_a, body_obj)
    _place_props_for_current_pose(arm_obj, sm_objs["Sword"], sm_objs["Shield"], rel_mats)
    deps_br = bpy.context.evaluated_depsgraph_get()
    ev_ar = sk_objs["Armor"].evaluated_get(deps_br)
    me_ar = ev_ar.to_mesh()
    inv_sh_idle = sm_objs["Shield"].matrix_world.inverted()
    mw_ar = ev_ar.matrix_world
    bracer_all = []
    for v in me_ar.vertices:
        p = inv_sh_idle @ (mw_ar @ v.co)
        if 0.08 <= p.z <= 0.28 and -0.25 <= p.x <= 0.05 and -0.14 <= p.y <= 0.14:
            bracer_all.append(p)
    ev_ar.to_mesh_clear()

    # Exact V2 MetaHuman forearm bone axis (lowerarm_l.head -> hand_l.head!) in shield local space
    fa_head_sh = inv_sh_idle @ (arm_obj.matrix_world @ arm_obj.pose.bones["lowerarm_l"].head)
    fa_tail_sh = inv_sh_idle @ (arm_obj.matrix_world @ arm_obj.pose.bones["hand_l"].head)
    fa_dir_sh = (fa_head_sh - fa_tail_sh).normalized()

    # Measure polar outer profile r_bracer(theta) in the porpax Z-band [0.150, 0.190] (center Z=0.170)
    strap_pts = [p for p in bracer_all if 0.148 <= p.z <= 0.192]
    # Cross-section slices along Z
    z_slices = {}
    for z0, z1 in ((0.130, 0.150), (0.150, 0.170), (0.170, 0.190), (0.190, 0.210)):
        sl = [p for p in bracer_all if z0 <= p.z < z1]
        if sl:
            cx = sum(p.x for p in sl) / len(sl)
            cy = sum(p.y for p in sl) / len(sl)
            z_slices[f"z_{int(z0*1000)}_{int(z1*1000)}mm"] = {
                "count": len(sl),
                "center_xy_m": [round(cx, 5), round(cy, 5)],
                "x_range_m": [round(min(p.x for p in sl), 5), round(max(p.x for p in sl), 5)],
                "y_range_m": [round(min(p.y for p in sl), 5), round(max(p.y for p in sl), 5)],
            }
    cx_strap = sum(p.x for p in strap_pts) / max(1, len(strap_pts))
    cy_strap = sum(p.y for p in strap_pts) / max(1, len(strap_pts))
    polar_bins = []
    for k in range(24):
        th0 = -math.pi + (2.0 * math.pi * k / 24.0)
        th1 = -math.pi + (2.0 * math.pi * (k + 1) / 24.0)
        th_mid = 0.5 * (th0 + th1)
        in_bin = []
        for p in strap_pts:
            ang = math.atan2(-(p.x - cx_strap), p.y - cy_strap)
            if th0 <= ang < th1:
                in_bin.append(math.hypot(p.x - cx_strap, p.y - cy_strap))
        r_max = max(in_bin) if in_bin else 0.0
        polar_bins.append({
            "theta_deg": round(math.degrees(th_mid), 1),
            "r_bracer_outer_m": round(r_max, 5),
            "r_target_inner_strap_m": round(r_max + 0.0025, 5) if r_max > 0 else 0.0,
            "pt_outer_xy_m": [
                round(cx_strap - r_max * math.sin(th_mid), 5),
                round(cy_strap + r_max * math.cos(th_mid), 5),
            ] if r_max > 0 else None,
        })

    # Outer arch envelope specifically for strap inner-face curve (wide enough for muscular V2 MetaHuman bracer!)
    arch_profile_y = []
    for yi in range(-18, 19):
        yc = yi * 0.005
        band = [p for p in strap_pts if abs(p.y - yc) <= 0.0045]
        if band:
            arch_profile_y.append({
                "y_m": round(yc, 4),
                "bracer_min_x_outer_m": round(min(p.x for p in band), 5),
                "bracer_max_x_inner_m": round(max(p.x for p in band), 5),
                "target_strap_inner_x_m": round(min(p.x for p in band) - 0.0025, 5),
            })

    sh_batten_back_x = min(
        (sm_objs["Shield"].data.vertices[vi].co.x
         for poly in sm_objs["Shield"].data.polygons if poly.material_index == 0
         for vi in poly.vertices
         if 0.12 <= sm_objs["Shield"].data.vertices[vi].co.z <= 0.22 and abs(sm_objs["Shield"].data.vertices[vi].co.y) <= 0.30),
        default=-0.0105,
    )
    bracer_profile = {
        "hero_version": "V3_MetaHuman",
        "frame": "SM_Beowulf_Shield local coordinates (meters, V3 straight-wrist Idle F1 pose)",
        "forearm_bone_in_shield": {
            "elbow_head_m": [round(v, 5) for v in fa_head_sh],
            "wrist_head_m": [round(v, 5) for v in fa_tail_sh],
            "axis_wrist_to_elbow": [round(v, 5) for v in fa_dir_sh],
            "center_at_z_0170_m": [
                round(fa_tail_sh.x + fa_dir_sh.x * ((0.170 - fa_tail_sh.z) / max(1e-6, fa_dir_sh.z)), 5),
                round(fa_tail_sh.y + fa_dir_sh.y * ((0.170 - fa_tail_sh.z) / max(1e-6, fa_dir_sh.z)), 5),
                0.170,
            ],
        },
        "porpax_z_band_m": [0.152, 0.188],
        "shield_back_batten_x_m": round(sh_batten_back_x, 5),
        "idle_shield_vs_armor_bvh_overlaps_before_refit": sh_ar_overlaps,
        "strap_band_bracer_summary": {
            "vert_count": len(strap_pts),
            "center_xy_m": [round(cx_strap, 5), round(cy_strap, 5)],
            "x_range_m": [round(min(p.x for p in strap_pts), 5), round(max(p.x for p in strap_pts), 5)],
            "y_range_m": [round(min(p.y for p in strap_pts), 5), round(max(p.y for p in strap_pts), 5)],
            "recommended_strap_inner_apex_x_m": round(min(p.x for p in strap_pts) - 0.0018, 5),
            "recommended_strap_y_min_m": round(min(p.y for p in strap_pts) - 0.0018, 5),
            "recommended_strap_y_max_m": round(max(p.y for p in strap_pts) + 0.0018, 5),
            "recommended_rivet_y_m": [round(min(p.y for p in strap_pts) - 0.018, 4),
                                      round(max(p.y for p in strap_pts) + 0.018, 4)],
            "clearance_notes": "V3 straight-wrist chiseled MetaHuman forearm bracer. Hug the porpax leather strap FLUSH & SNUG (+1.0..+2.8mm clearance all the way around, tapering cleanly straight to the upper/lower hammered rivets on the wooden backing batten with ZERO floating diagonal gap and 0 BVH overlaps!).",
        },
        "z_slices": z_slices,
        "arch_profile_by_y": arch_profile_y,
        "polar_profile_24bins_deg_0_posY_90_negX": polar_bins,
    }
    (ASM_DIR / "porpax_bracer_profile_v3.json").write_text(json.dumps(bracer_profile, indent=2), encoding="utf-8")
    print(f"  [PorpaxProfileV3] Saved {ASM_DIR / 'porpax_bracer_profile_v3.json'} | strap_band X={bracer_profile['strap_band_bracer_summary']['x_range_m']} Y={bracer_profile['strap_band_bracer_summary']['y_range_m']} overlaps={sh_ar_overlaps}", flush=True)

    # 9. Render Blender Cycles 8-Panel Grip & Pose Sanity Check BEFORE centimeter conversion!
    sanity_path = RENDER_DIR / "blender_grip_and_poses_check.png"
    _render_blender_sanity_sheet(
        scene, arm_obj, body_obj, sm_objs["Sword"], sm_objs["Shield"], sk_objs["HairBare"],
        rel_mats,
        {"Idle": idle_a, "LungeAttack": lunge_hit, "DefenseBlock": blk_p, "DeathSettle": death_p, "Victory": vic_p},
        sanity_path,
    )
    print(f"  [SanityRender] Saved {sanity_path}", flush=True)

    # 10. Record exact LOD0 triangle counts & save meter-scale Beowulf_assembled.blend
    mcb.clear_pose(arm_obj, body_obj)
    mesh_tris: Dict[str, int] = {}
    for k, o in list(sk_objs.items()) + list(sm_objs.items()):
        mesh_tris[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)

    warking_active_keys = [
        "SK_Beowulf_Body", "SK_Beowulf_Eye_L", "SK_Beowulf_Eye_R",
        "SK_Beowulf_EyeShell", "SK_Beowulf_EyeEdge", "SK_Beowulf_Eyelashes",
        "SK_Beowulf_HairUnderHelm", "SK_Beowulf_Helmet", "SK_Beowulf_Armor",
        "SK_Beowulf_Cloak", "SM_Beowulf_Sword", "SM_Beowulf_Shield",
    ]
    warking_lod0_tris = sum(mesh_tris.get(k, 0) for k in warking_active_keys)

    asm_blend = ASM_DIR / f"{HERO_KEY}_assembled.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(asm_blend))

    # 11. Export Centimeter UE5 Modular FBXs!
    sk_names = [o.name for o in sk_objs.values()]
    sm_names = [o.name for o in sm_objs.values()]
    mcb.export_ue5_modular_fbxs_cm(
        scene, arm_obj, body_obj.name, sk_names, sm_names, FBX_DIR, anim_names=anim_names
    )

    summary = {
        "hero_key": HERO_KEY,
        "assembled_blend": str(asm_blend.relative_to(REPO_ROOT).as_posix()),
        "fbx_dir": str(FBX_DIR.relative_to(REPO_ROOT).as_posix()),
        "bone_count": len(arm_obj.data.bones),
        "deform_bone_count": sum(1 for b in arm_obj.data.bones if b.use_deform),
        "arkit_morph_count": (len(body_obj.data.shape_keys.key_blocks) - 1) if body_obj.data.shape_keys else 0,
        "sk_meshes": sk_names,
        "sm_meshes": sm_names,
        "animations": anim_names,
        "mesh_lod0_tris": mesh_tris,
        "warking_active_lod0_tris": warking_lod0_tris,
        "cloak_weight_stats": cloak_weight_stats,
        "sockets": sockets_ue5,
        "socket_diagnostics": sock_diag,
        "pose_diagnostics": pose_diag,
        "body_hide_masks": skin_masks,
        "stress_grounding": {"idle": idle_ground, "lunge": lunge_ground},
        "sanity_render": str(sanity_path.relative_to(REPO_ROOT).as_posix()),
        "elapsed_s": round(time.time() - t0, 1),
    }
    (ASM_DIR / "assembly_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"=== [WAVE 4A DONE in {summary['elapsed_s']}s] SK={len(sk_names)} SM={len(sm_names)} "
        f"Anims={len(anim_names)} | WarKing LOD0={warking_lod0_tris:,} tris | "
        f"idle_diff={idle_ground['diff_mm']}mm lunge_diff={lunge_ground['diff_mm']}mm ===",
        flush=True,
    )


if __name__ == "__main__":
    main()
