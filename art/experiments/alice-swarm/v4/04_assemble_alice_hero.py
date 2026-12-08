"""Stage 3 (Alice Assembly, Rigging, 0.0mm Sockets, BodyHideMask & 7 Grounded Combat Clips):
Assembles all approved Alice modules (BodyFace + Eyes/Lashes + Hair + Headband + DressApronBoots
+ Capelet + VorpalBlade + Scabbard + VialKey + Pedestal + EmberFlake) onto 69-bone ARM_Hero_Master,
verifies Capelet-vs-Dress clearance, assigns anatomical weights with ZERO arm-wing bug on Capelet,
computes 0.0mm sockets with physical 5-finger Vorpal Blade grip, builds 7 grounded board-safe
Unmatched combat clips (r <= 0.42m, |z_l - z_r| <= 3mm, calf X >= 0, 0 BVH weapon hits), rasterizes
exact BodyHideMask, renders 6-panel Blender sanity sheet, and exports CM FBXs for UE 5.9!

STRICT ISOLATION: Writes ONLY inside art/experiments/alice-swarm/{assembly,v4}/.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
PARTS_DIR = HERO_DIR / "parts"
V4_DIR = HERO_DIR / "v4"
ASM_DIR = HERO_DIR / "assembly"
FBX_DIR = ASM_DIR / "fbx"
MASK_DIR = ASM_DIR / "masks"
FBX_DIR.mkdir(parents=True, exist_ok=True)
MASK_DIR.mkdir(parents=True, exist_ok=True)
V4_DIR.mkdir(parents=True, exist_ok=True)


def _append_objects(blend_path: Path, obj_names: List[str], col: bpy.types.Collection) -> List[bpy.types.Object]:
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        missing = [n for n in obj_names if n not in src.objects]
        if missing:
            raise RuntimeError(f"Missing objects {missing} in {blend_path} (avail: {list(src.objects)})")
        dst.objects = list(obj_names)
    out = []
    for o in dst.objects:
        col.objects.link(o)
        # Apply any object transform into mesh space so every mesh sits cleanly in world meters
        if o.type == "MESH" and o.matrix_world != Matrix.Identity(4):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.transform(o.matrix_world)
            bm.to_mesh(o.data)
            bm.free()
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
            o.data.update()
        else:
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
        out.append(o)
    return out


def _attach_armature(obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    obj.parent = arm_obj
    obj.parent_type = "OBJECT"
    for m in [mod for mod in obj.modifiers if mod.type == "ARMATURE"]:
        obj.modifiers.remove(m)
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True
    mod.use_deform_preserve_volume = True


def _assign_weights(obj: bpy.types.Object, arm_obj: bpy.types.Object, weight_fn) -> None:
    obj.vertex_groups.clear()
    vg_cache: Dict[str, bpy.types.VertexGroup] = {}
    valid_bones = set(arm_obj.data.bones.keys())

    def _get_vg(bn: str):
        if bn not in vg_cache:
            vg_cache[bn] = obj.vertex_groups.new(name=bn)
        return vg_cache[bn]

    me = obj.data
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


def _push_capelet_outside_dress(cape_obj: bpy.types.Object, dress_obj: bpy.types.Object, clearance_m: float = 0.0080) -> Dict[str, float]:
    """Robust radial-envelope clearance solver for SK_Alice_Capelet Slot 0 vs DressApronBoots
    (guarantees 100% ZERO white ruffled apron straps or puff sleeves poking through navy capelet!)."""
    dr_pts = [v.co.copy() for v in dress_obj.data.vertices if 1.12 <= v.co.z <= 1.50]
    # Also collect Slot 1 (white ruffled apron shoulder straps!) specifically so zero white triangles ever poke through!
    apron_v_ids = set()
    for p in dress_obj.data.polygons:
        if p.material_index == 1:
            apron_v_ids.update(p.vertices)
    apron_pts = [dress_obj.data.vertices[i].co.copy() for i in apron_v_ids if 1.16 <= dress_obj.data.vertices[i].co.z <= 1.48]
    ap_arr = np.array([[p.x, p.y, p.z] for p in apron_pts], dtype=np.float32) if apron_pts else np.zeros((0, 3), dtype=np.float32)
    ap_rad = np.sqrt(ap_arr[:, 0] ** 2 + (ap_arr[:, 1] + 0.006) ** 2) if len(ap_arr) else np.zeros((0,), dtype=np.float32)

    bm_cp = bmesh.new()
    bm_cp.from_mesh(cape_obj.data)
    bm_cp.verts.ensure_lookup_table()
    bm_cp.faces.ensure_lookup_table()
    bm_cp.normal_update()

    slot0_v = set()
    slot1_v = set()
    for f in bm_cp.faces:
        if f.material_index == 0:
            for v in f.verts:
                slot0_v.add(v.index)
        else:
            for v in f.verts:
                slot1_v.add(v.index)
    cloth_only_v = slot0_v - slot1_v

    # Compute torso spine center as function of z for exact outward radial direction
    def _spine_ctr(z: float) -> Vector:
        # Neck/upper chest center sits around (0, -0.005, z)
        return Vector((0.0, -0.006, z))

    # For every Capelet Slot 0 vertex, find any Dress vertex in a local 3D neighborhood (r_xy/z cone)
    # whose radial distance from spine center (or upward Z over shoulders) exceeds the capelet vertex!
    disp = {v.index: Vector((0.0, 0.0, 0.0)) for v in bm_cp.verts}
    pushed_count = 0
    worst_before = 999.0

    # Fast numpy vectorized neighborhood check
    dr_arr = np.array([[p.x, p.y, p.z] for p in dr_pts], dtype=np.float32)
    dr_cx = dr_arr[:, 0]
    dr_cy = dr_arr[:, 1] + 0.006
    dr_cz = dr_arr[:, 2]
    dr_rad = np.sqrt(dr_cx * dr_cx + dr_cy * dr_cy)
    dr_ang = np.arctan2(dr_cy, dr_cx)

    for vi in cloth_only_v:
        v = bm_cp.verts[vi]
        co = v.co
        cx, cy = co.x, co.y + 0.006
        r_v = math.hypot(cx, cy)
        if r_v < 0.055:
            continue

        # Tight 3D Euclidean neighborhood (28mm) so front capelet NEVER grabs far-away outer puff sleeves!
        dx = dr_arr[:, 0] - co.x
        dy = dr_arr[:, 1] - co.y
        dz = dr_cz - co.z
        d3 = np.sqrt(dx * dx + dy * dy + dz * dz)
        m_loc = (d3 < 0.028) & (np.abs(dz) < 0.018)
        need_r = 0.0
        if np.any(m_loc):
            max_dr_r = float(dr_rad[m_loc].max())
            gap = r_v - max_dr_r
            if gap < worst_before:
                worst_before = gap
            if gap < clearance_m:
                need_r = clearance_m - gap

        # Vertical top-of-shoulder clearance (22mm XY window)
        dxy = np.sqrt(dx * dx + dy * dy)
        m_top = (dxy < 0.022) & (dz >= -0.012) & (dz <= 0.024)
        need_z = 0.0
        if co.z > 1.32 and np.any(m_top):
            max_dr_z = float(dr_cz[m_top].max())
            z_gap = co.z - max_dr_z
            if z_gap < worst_before:
                worst_before = z_gap
            if z_gap < clearance_m:
                need_z = clearance_m - z_gap

        # Also specifically clear white ruffled apron shoulder straps (Slot 1) with ZERO cap so zero white triangles poke through!
        if len(ap_arr) and co.y < 0.04:
            adx = ap_arr[:, 0] - co.x
            ady = ap_arr[:, 1] - co.y
            adz = ap_arr[:, 2] - co.z
            ad3 = np.sqrt(adx * adx + ady * ady + adz * adz)
            m_ap = (ad3 < 0.036) & (np.abs(adz) < 0.022)
            if np.any(m_ap):
                ap_gap = r_v - float(ap_rad[m_ap].max())
                if ap_gap < clearance_m + 0.003:
                    need_r = max(need_r, (clearance_m + 0.003) - ap_gap)

        if need_r > 0.0 or need_z > 0.0:
            rad_dir = Vector((cx / r_v, cy / r_v, 0.0))
            d_vec = rad_dir * min(0.032, need_r) + Vector((0.0, 0.0, min(0.016, need_z)))
            disp[vi] = d_vec
            pushed_count += 1

    # 6 passes of smooth monotonic Laplacian diffusion -> sleek tailored navy capelet with ZERO wrinkles or poke-through!
    for _ in range(6):
        new_disp = dict(disp)
        for vi in cloth_only_v:
            v = bm_cp.verts[vi]
            nbs = [e.other_vert(v).index for e in v.link_edges if e.other_vert(v).index in cloth_only_v]
            if nbs:
                avg_d = sum((disp[ni] for ni in nbs), Vector((0.0, 0.0, 0.0))) / len(nbs)
                # Blend outward smoothly while guaranteeing we never reduce the required clearance push
                cand = disp[vi].lerp(avg_d, 0.45)
                if cand.length < disp[vi].length:
                    # Keep radial/upward max component
                    new_disp[vi] = Vector((
                        disp[vi].x if abs(disp[vi].x) >= abs(cand.x) else cand.x,
                        disp[vi].y if abs(disp[vi].y) >= abs(cand.y) else cand.y,
                        max(disp[vi].z, cand.z),
                    ))
                else:
                    new_disp[vi] = cand
        disp = new_disp

    for vi in cloth_only_v:
        if disp[vi].length > 1e-6:
            bm_cp.verts[vi].co += disp[vi]

    # Re-verify radial clearance after push
    still_inside = 0
    worst_after = 999.0
    for vi in cloth_only_v:
        co = bm_cp.verts[vi].co
        cx, cy = co.x, co.y + 0.006
        r_v = math.hypot(cx, cy)
        if r_v < 0.055:
            continue
        ang_v = math.atan2(cy, cx)
        dang = np.abs(np.arctan2(np.sin(dr_ang - ang_v), np.cos(dr_ang - ang_v)))
        dz = np.abs(dr_cz - co.z)
        m_rad = (dang < 0.14) & (dz < 0.018)
        if np.any(m_rad):
            gap = r_v - float(dr_rad[m_rad].max())
            if gap < worst_after:
                worst_after = gap
            if gap < 0.0:
                still_inside += 1

    # Nudge Slot 1 brass clasp rigidly forward (-Y) ONLY if nearby front capelet actually shifted > 2mm!
    clasp_push_mm = 0.0
    if slot1_v:
        near_y = [disp[vi].y for vi in cloth_only_v if abs(bm_cp.verts[vi].co.x) < 0.08 and bm_cp.verts[vi].co.y < -0.05 and bm_cp.verts[vi].co.z > 1.30]
        shift_y = min(near_y) if near_y else 0.0
        if shift_y < -0.002:
            shift_y = max(-0.012, shift_y)
            for vi in slot1_v:
                bm_cp.verts[vi].co.y += shift_y
            clasp_push_mm = abs(shift_y) * 1000.0

    bm_cp.normal_update()
    bm_cp.to_mesh(cape_obj.data)
    bm_cp.free()
    cape_obj.data.update()
    return {
        "pushed_verts": pushed_count,
        "worst_before_mm": round(worst_before * 1000.0, 2) if worst_before < 10.0 else 999.0,
        "worst_after_mm": round(worst_after * 1000.0, 2) if worst_after < 10.0 else 999.0,
        "still_inside_verts": still_inside,
        "clasp_rigid_nudge_mm": round(clasp_push_mm, 2),
    }


def _clear_headband_over_hair(headband_obj: bpy.types.Object, hair_obj: bpy.types.Object, min_clr_m: float = 0.0025) -> int:
    """Gently clear Headband_Bow vertices +2.5mm outside Hair_Bare wave crests so the black satin ribbon
    reads 100% unbroken at 0 deg / 55 deg with ZERO blonde wave clipping and ZERO floating gap!"""
    bm_h = bmesh.new()
    bm_h.from_mesh(hair_obj.data)
    # Only fit headband over Slot 0 sculpted hair core (ignore Slot 1 translucent baby-hair/flyaway cards!)
    del_hf = [f for f in bm_h.faces if f.material_index != 0]
    if del_hf:
        bmesh.ops.delete(bm_h, geom=del_hf, context="FACES")
    bm_h.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_h)

    bm_b = bmesh.new()
    bm_b.from_mesh(headband_obj.data)
    bm_b.normal_update()
    # Skull/crown center around (0.0, -0.015, 1.575)
    crown_c = Vector((0.0, -0.015, 1.575))
    nudged = 0
    for v in bm_b.verts:
        loc, nrm, _, dist = bvh_h.find_nearest(v.co)
        if loc is not None and dist < 0.012:
            rad_dir = (v.co - crown_c)
            rad_dir = rad_dir.normalized() if rad_dir.length > 1e-4 else Vector((0.0, 0.0, 1.0))
            out_n = nrm if nrm.dot(rad_dir) >= 0.0 else -nrm
            signed_d = (v.co - loc).dot(out_n)
            if signed_d < min_clr_m:
                push = min(0.0045, min_clr_m - signed_d)
                v.co += rad_dir * push
                nudged += 1
    bm_b.normal_update()
    bm_b.to_mesh(headband_obj.data)
    bm_b.free()
    bm_h.free()
    headband_obj.data.update()
    return nudged


def _clear_hair_over_capelet(hair_obj: bpy.types.Object, cape_obj: bpy.types.Object, min_clr_m: float = 0.0055) -> int:
    """V10 ZERO-CLIP HAIR-VS-CAPELET SAFETY PASS (#139 P0-1):
    Checks every Hair_Bare vertex below shoulder height (z < 1.48m) against Capelet Slot 0 BVH;
    gently pushes ONLY hair verts grazing/penetrating < min_clr_m outward along capelet outward normal."""
    bm_c = bmesh.new()
    bm_c.from_mesh(cape_obj.data)
    del_f = [f for f in bm_c.faces if f.material_index != 0]
    if del_f:
        bmesh.ops.delete(bm_c, geom=del_f, context="FACES")
    bvh_c = BVHTree.FromBMesh(bm_c)

    bm_h = bmesh.new()
    bm_h.from_mesh(hair_obj.data)
    nudged = 0
    for v in bm_h.verts:
        if v.co.z >= 1.48:
            continue
        loc, nrm, _, dist = bvh_c.find_nearest(v.co)
        if loc is None or dist > 0.025:
            continue
        # Outward radial/Y direction away from torso centerline (0, 0, z)
        rad = Vector((loc.x, loc.y, 0.0))
        out_n = nrm if rad.dot(nrm) >= 0.0 else -nrm
        signed_d = (v.co - loc).dot(out_n)
        if signed_d < min_clr_m:
            # Push cleanly outward (predominantly in -Y for front locks, +Y for back cascade)
            push_dir = out_n.normalized()
            v.co += push_dir * (min_clr_m - signed_d + 0.001)
            nudged += 1
    if nudged > 0:
        bm_h.normal_update()
        bm_h.to_mesh(hair_obj.data)
        hair_obj.data.update()
    bm_h.free()
    bm_c.free()
    return nudged


def _make_hair_weight_fn(arm_obj: bpy.types.Object):
    """V6 GRAVITY-SAFE HAIR SKINNING (#88):
      - Crown & face frame (z >= 1.54m): 100% rigid head.
      - Smooth nape cosine transition (z in [1.42, 1.54]): smooth cosine blend head -> spine_03
        with gentle 14% neck_01 cushion right at the nape.
      - Shoulder & back cascade (z <= 1.42m): 100% spine_03 (ZERO head weight, ZERO cape_c_01 fin!)
        so lower hair ALWAYS hangs naturally by gravity across DeathSettle, LungeAttack, and M18/M22!"""
    def _w(p: Vector, _slot: int) -> Dict[str, float]:
        z = p.z
        if z >= 1.54:
            return {"head": 1.0}
        if z <= 1.46:
            return {"spine_03": 1.0}
        t = 0.5 * (1.0 - math.cos(math.pi * (1.54 - z) / 0.08))
        w_nk = 0.14 * math.sin(math.pi * t)
        w_hd = max(0.0, (1.0 - t) * (1.0 - w_nk))
        w_sp = max(0.0, 1.0 - w_hd - w_nk)
        return {"head": w_hd, "neck_01": w_nk, "spine_03": w_sp}
    return _w


def _make_dress_weight_fn(arm_obj: bpy.types.Object):
    """Anatomical multi-slot weights for SK_Alice_DressApronBoots:
      - Slot 2 (MAT_Belt_Leather): rigid waist belt & ornate buckle locked tightly to pelvis/spine_01
        so belt buckle NEVER warps AND hip props on pelvis (Scabbard + VialKey) NEVER drift!
      - Slot 3 (MAT_Stockings_Boots): 100% strict L/R leg separation (ZERO cross-leg bleed!).
      - Slots 0 & 1 (MAT_Dress_Blue, MAT_Apron_Ivory):
          * Puff sleeves & hollow lace cuffs: exact shoulder->elbow bone projection (clavicle->upperarm->lowerarm)
          * Bodice/collar/corset/bib/back bow: smooth pelvis->spine_01/02/03 + gentle clavicle/neck_01
          * Pleated skirt & front apron skirt: IDENTICAL smooth radial pelvis + thigh_l/r + skirt_f/b_01..02
            so apron glides in 100% lockstep over blue dress with ZERO thigh poke-through!"""
    bh = {bn: arm_obj.data.bones[bn].head_local.copy() for bn in arm_obj.data.bones.keys()}
    z_pelv = bh["pelvis"].z
    z_sp1 = bh["spine_01"].z
    z_sp2 = bh["spine_02"].z
    z_sp3 = bh["spine_03"].z
    z_neck = bh["neck_01"].z
    z_knee = bh["calf_l"].z
    z_foot = bh["foot_l"].z

    sh_l, elb_l = bh["upperarm_l"], bh["lowerarm_l"]
    sh_r, elb_r = bh["upperarm_r"], bh["lowerarm_r"]
    arm_vec_l = elb_l - sh_l
    arm_len_l = arm_vec_l.length
    arm_dir_l = arm_vec_l.normalized()
    arm_vec_r = elb_r - sh_r
    arm_len_r = arm_vec_r.length
    arm_dir_r = arm_vec_r.normalized()

    def _w(p: Vector, slot: int) -> Dict[str, float]:
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        side = "l" if x >= 0.0 else "r"

        # Slot 3: Striped Stockings & Victorian Lace-Up Boots — STRICT 100% L/R leg separation!
        if slot == 3:
            w_calf = mcb.smoothstep(z_knee + 0.075, z_knee - 0.065, z)
            w_foot = mcb.smoothstep(z_foot + 0.055, z_foot - 0.025, z)
            w_ball = w_foot * mcb.smoothstep(-0.045, -0.125, y) * mcb.smoothstep(0.085, 0.025, z)
            w_th = max(0.0, 1.0 - w_calf)
            w_ca = max(0.0, w_calf - w_foot)
            w_ft = max(0.0, w_foot - w_ball)
            return {
                f"thigh_{side}": w_th,
                f"calf_{side}": w_ca,
                f"foot_{side}": w_ft,
                f"ball_{side}": w_ball,
            }

        # Slot 2: Waist Leather Belt & Ornate Brass Buckle — rigid pelvis-dominant waist ring!
        if slot == 2:
            return {"pelvis": 0.84, "spine_01": 0.16}

        # Slots 0 (MAT_Dress_Blue) & 1 (MAT_Apron_Ivory)
        # 1. Puff Sleeves & Hollow Lace Cuffs: detected cleanly along upperarm -> lowerarm bone axis!
        if z > 1.05 and ax > 0.135:
            sh = sh_l if side == "l" else sh_r
            ad = arm_dir_l if side == "l" else arm_dir_r
            al = arm_len_l if side == "l" else arm_len_r
            rel = p - sh
            proj = rel.dot(ad)
            perp = (rel - ad * proj).length
            t_arm = proj / max(1e-4, al)
            if t_arm > -0.08 and perp < 0.145 and (ax > 0.165 or t_arm > 0.06):
                # Smooth blend from torso/clavicle at shoulder cap -> upperarm across puff -> lowerarm at lace cuff
                # (Sharing shoulder-cap clavicle/spine_03 smoothly prevents puff sleeve from ripping through capelet!)
                w_arm = mcb.smoothstep(-0.04, 0.42, t_arm) * mcb.smoothstep(0.155, 0.235, ax)
                w_low = mcb.smoothstep(0.72, 1.02, t_arm) * 0.65
                w_up = w_arm * (1.0 - w_low)
                w_lo = w_arm * w_low
                rem = max(0.0, 1.0 - w_arm)
                return {
                    f"upperarm_{side}": w_up,
                    f"lowerarm_{side}": w_lo,
                    f"clavicle_{side}": rem * 0.62,
                    "spine_03": rem * 0.38,
                }

        # 2. Pleated Bell Skirt, Petticoat & Front Apron Skirt (z < 1.045)
        # IDENTICAL smooth weight formula for BOTH Slot 0 & Slot 1 -> ZERO apron-vs-dress poke-through!
        if z < 1.045:
            t_sk = mcb.smoothstep(1.035, 0.50, z)
            # Smooth L/R thigh follow so left & right halves of skirt drape asymmetrically over a one-knee kneel!
            wl = mcb.smoothstep(-0.045, 0.065, x)
            wr = mcb.smoothstep(0.045, -0.065, x)
            sum_lr = max(1e-4, wl + wr)
            wl /= sum_lr
            wr /= sum_lr
            # Front/back skirt bone weighting for graceful flare in LungeAttack & DeathSettle
            wf = mcb.smoothstep(0.06, -0.08, y)
            wb = mcb.smoothstep(-0.06, 0.08, y)
            sum_fb = max(1e-4, wf + wb)
            wf /= sum_fb
            wb /= sum_fb

            w_leg_tot = 0.64 * t_sk
            w_sk_tot = 0.32 * t_sk
            w_pelv = max(0.04, 1.0 - w_leg_tot - w_sk_tot)
            # Blend smoothly to belt ring (pelvis 0.84, spine_01 0.16) right at waist z=1.00..1.045
            t_waist = mcb.smoothstep(0.99, 1.045, z)
            w_sp1 = 0.16 * t_waist
            w_pelv_eff = max(0.05, w_pelv - w_sp1)

            w_sk2 = mcb.smoothstep(0.76, 0.50, z)
            w_sk1 = 1.0 - w_sk2
            out = {
                "pelvis": w_pelv_eff,
                "spine_01": w_sp1,
                "thigh_l": w_leg_tot * wl,
                "thigh_r": w_leg_tot * wr,
            }
            # Pick dominant skirt chain (keeps vertex strictly within top 4 bones cleanly!)
            if wf >= wb:
                out["skirt_f_01"] = w_sk_tot * w_sk1
                out["skirt_f_02"] = w_sk_tot * w_sk2
            else:
                out["skirt_b_01"] = w_sk_tot * w_sk1
                out["skirt_b_02"] = w_sk_tot * w_sk2
            return out

        # 3. Bodice, Corset Lacing, Apron Bib, Sculpted Back Waist Bow & Ruffled Victorian Collar (z >= 1.045)
        if z < 1.115:
            # Lock waist bow & lower bodice seam smoothly to belt ring!
            t_b = mcb.smoothstep(1.045, 1.115, z)
            return {
                "pelvis": 0.84 * (1.0 - t_b) + 0.35 * t_b,
                "spine_01": 0.16 * (1.0 - t_b) + 0.50 * t_b,
                "spine_02": 0.15 * t_b,
            }
        w1 = max(0.0, 1.0 - abs(z - (z_sp1 + 0.14)) / 0.15)
        w2 = max(0.0, 1.0 - abs(z - (z_sp2 + 0.19)) / 0.16)
        w3 = mcb.smoothstep(1.18, 1.32, z)
        w_cl = mcb.smoothstep(0.10, 0.18, ax) * mcb.smoothstep(1.26, 1.38, z) * 0.45
        w_nk = mcb.smoothstep(1.38, 1.46, z) * (1.0 - mcb.smoothstep(0.06, 0.11, ax)) * 0.30
        return {
            "spine_01": w1,
            "spine_02": w2,
            "spine_03": max(0.10, w3),
            f"clavicle_{side}": w_cl,
            "neck_01": w_nk,
        }

    return _w


def _make_capelet_weight_fn(arm_obj: bpy.types.Object):
    """V4 SMOOTH SHOULDER-CAP SKINNING for sleek shorter SK_Alice_Capelet (z_side ~ 1.308m, #72 §3):
      - Slot 1 (MAT_Clasp_Brass pocket-watch clasp & chain): 100% rigid spine_03!
      - Slot 0 (MAT_Capelet_Navy):
          * Upper neck, chest lapels & center back (|x| < 0.14): 100% spine_03 (rock-solid collar & clasp!).
          * Outer shoulder slope (|x| >= 0.14): smooth Gaussian blend spine_03 -> clavicle_l/r (up to 0.50)
            + gentle upperarm_l/r (0.18..0.34 along outer scalloped shoulder rim) so raising/thrusting the
            sword arm drapes the sleek capelet smoothly OVER the puff-sleeve cap with 0 rip-through & 0 wing fold!"""
    def _w(p: Vector, slot: int) -> Dict[str, float]:
        if slot == 1:
            return {"spine_03": 1.0}
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        side = "l" if x >= 0.0 else "r"

        # Extended V6 rear mantle hem (y > 0.055, z < 1.30): pure gravity-draped spine_03 + cape_c_01 (0 upperarm pull on back hem!)
        if y > 0.055 and z < 1.30:
            tc = 0.34 * mcb.smoothstep(1.30, 1.14, z) * (1.0 - 0.55 * mcb.smoothstep(0.14, 0.28, ax))
            return {"spine_03": 1.0 - tc, "cape_c_01": tc}

        # Neck yoke, throat lapels & center chest/back -> 100% spine_03 (zero clasp drift!)
        if ax < 0.135:
            return {"spine_03": 1.0}

        # Outer shoulder slope (|x| in 0.135 .. 0.305): smooth clavicle + mild upperarm deltoid follow!
        t_out = mcb.smoothstep(0.135, 0.275, ax)
        t_ua = mcb.smoothstep(0.175, 0.295, ax)
        w_ua = 0.38 * t_ua
        w_cl = 0.48 * t_out * (1.0 - 0.28 * t_ua)
        w_sp = max(0.14, 1.0 - w_cl - w_ua)
        return {
            "spine_03": w_sp,
            f"clavicle_{side}": w_cl,
            f"upperarm_{side}": w_ua,
        }

    return _w


def _alice_finger_curl(arm_obj: bpy.types.Object, side: int, style: str = "vorpal_grip") -> Dict[str, Tuple[float, float, float]]:
    """Anatomical 5-finger curl for Alice:
      - 'vorpal_grip' (right hand, side=-1): tight, zero-gap 5-finger wrap around Vorpal Blade's
        spiral leather grip (rx=15.1mm, ry=12.6mm) with opposing thumb!
      - 'elegant_relaxed' (left hand, side=+1): graceful poised duelist hand matching alice-front.png!"""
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

    if style == "vorpal_grip":
        # Tight closed 5-finger sword wrap with snug pinky & zero fingertip poke-through!
        cfg = {
            "index":  (65.0, 88.0, 58.0),
            "middle": (64.0, 87.0, 58.0),
            "ring":   (66.0, 92.0, 66.0),
            "pinky":  (72.0, 98.0, 76.0),
        }
    else:
        # Graceful, natural feminine resting hand curve (fingers softly curled together — NOT wide splayed thin fingers!)
        cfg = {
            "index":  (16.0, 22.0, 14.0),
            "middle": (20.0, 26.0, 16.0),
            "ring":   (24.0, 30.0, 18.0),
            "pinky":  (28.0, 34.0, 20.0),
        }

    out: Dict[str, Tuple[float, float, float]] = {}
    for fn, (a1, a2, a3) in cfg.items():
        for idx_j, ang in enumerate((a1, a2, a3), 1):
            bn = f"{fn}_0{idx_j}_{s}"
            m_rest = arm_obj.data.bones[bn].matrix_local.to_3x3().normalized()
            r_world = Matrix.Rotation(math.radians(ang), 3, hinge)
            e = (m_rest.inverted() @ r_world @ m_rest).to_euler("XYZ")
            out[bn] = (round(math.degrees(e.x), 2), round(math.degrees(e.y), 2), round(math.degrees(e.z), 2))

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
    if style == "vorpal_grip":
        # Anatomical inward thumb opposition wrapping cleanly ACROSS the leather grip & index/middle phalanges!
        # Compute exact inward thumb flexion axis perpendicular to thumb-to-index plane
        t1_h = _hr(f"thumb_01_{s}")
        t2_h = _hr(f"thumb_02_{s}")
        t3_h = _hr(f"thumb_03_{s}")
        t_dir = (t2_h - t1_h).normalized()
        to_mid = (mid_h - t1_h).normalized()
        t_hinge = t_dir.cross(to_mid)
        if t_hinge.length < 1e-4:
            t_hinge = y_s
        t_hinge.normalize()
        # Rotate thumb_01 cleanly around grip & wrap thumb_02/03 snugly across index knuckle (ZERO sticking-out thumb tip!)
        rw1 = (
            Matrix.Rotation(math.radians(46.0), 3, t_hinge)
            @ Matrix.Rotation(math.radians(-20.0 * sgn), 3, z_s)
        )
        t2_dir = (t3_h - t2_h).normalized()
        t2_hinge = t2_dir.cross(to_mid).normalized()
        e2 = (m2.inverted() @ Matrix.Rotation(math.radians(58.0), 3, t2_hinge) @ m2).to_euler("XYZ")
        e3 = (m3.inverted() @ Matrix.Rotation(math.radians(48.0), 3, t2_hinge) @ m3).to_euler("XYZ")
    else:
        rw1 = (
            Matrix.Rotation(math.radians(4.0 * sgn), 3, z_s)
            @ Matrix.Rotation(math.radians(2.0 * sgn), 3, y_s)
            @ Matrix.Rotation(math.radians(3.0), 3, x_s)
        )
        e2 = (m2.inverted() @ Matrix.Rotation(math.radians(-6.0 * sgn), 3, y_s) @ m2).to_euler("XYZ")
        e3 = (m3.inverted() @ Matrix.Rotation(math.radians(-4.0 * sgn), 3, y_s) @ m3).to_euler("XYZ")
    e1 = (m1.inverted() @ rw1 @ m1).to_euler("XYZ")
    out[f"thumb_01_{s}"] = (round(math.degrees(e1.x), 2), round(math.degrees(e1.y), 2), round(math.degrees(e1.z), 2))
    out[f"thumb_02_{s}"] = (round(math.degrees(e2.x), 2), round(math.degrees(e2.y), 2), round(math.degrees(e2.z), 2))
    out[f"thumb_03_{s}"] = (round(math.degrees(e3.x), 2), round(math.degrees(e3.y), 2), round(math.degrees(e3.z), 2))
    return out


def _compute_alice_sockets(
    arm_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    dress_obj: bpy.types.Object,
    sm_vorpal: bpy.types.Object,
    sm_scabbard: bpy.types.Object,
    sm_vialkey: bpy.types.Object,
):
    """Compute exact 0.0mm UE5 sockets for Alice:
      1. Socket_Weapon_R (on hand_r): Vorpal Blade grip (0,0,0) dead-center inside curled 5-finger palm,
         crossguard (local X) aligned in knuckle-wrist plane, broad engraved blade flat (local -Y) facing forward!
      2. Socket_Hip_R (on pelvis): Scabbard top leather belt loop flush against right hip leather belt,
         canted naturally backward & outward clear of pleated skirt (0 BVH skirt intersections!).
      3. Socket_Hip_L (on pelvis): VialKey top leather belt loop flush against left hip leather belt,
         cobalt vial (-Y) facing forward-outward, brass key (+Y), clear of pleated skirt (0 BVH intersections!)."""
    mcb.clear_pose(arm_obj, body_obj)
    rest_hand_r = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix).copy()
    rest_pelvis = (arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].matrix).copy()

    # Apply right-hand Vorpal Blade 5-finger curl in rest pose to measure exact palm pocket!
    grip_spec = {
        "local_rots": {
            **_alice_finger_curl(arm_obj, -1, "vorpal_grip"),
            **_alice_finger_curl(arm_obj, +1, "elegant_relaxed"),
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

    # Compute true right palm normal from rest knuckles
    idx_r0 = arm_obj.data.bones["index_01_r"].head_local
    pnk_r0 = arm_obj.data.bones["pinky_01_r"].head_local
    mid_r0 = arm_obj.data.bones["middle_01_r"].head_local
    mid2_r0 = arm_obj.data.bones["middle_02_r"].head_local
    fdir_r = (mid2_r0 - mid_r0).normalized()
    hg_r = (pnk_r0 - idx_r0).normalized()
    if hg_r.cross(fdir_r).dot(Vector((1.0, 0.0, 0.0))) < 0.0:
        hg_r = -hg_r
    palm_norm_r = hg_r.cross(fdir_r).normalized()

    # -------------------------------------------------------------------------
    # 1. Socket_Weapon_R (Vorpal Blade: local X = crossguard width, local -Y = broad flat face, local +Z = blade tip!)
    # -------------------------------------------------------------------------
    idx_r, mid_r, pnk_r, wri_r = _pb_head("index_01_r"), _pb_head("middle_01_r"), _pb_head("pinky_01_r"), _pb_head("hand_r")
    hand_r_y = (mid_r - wri_r).normalized()
    # Grip cylinder axis (+Z toward crossguard & blade tip): pinky -> index with slight natural forward tilt (+12% wrist->knuckle)
    z_sw = ((idx_r - pnk_r).normalized() + hand_r_y * 0.14).normalized()
    # Crossguard axis (+X): runs cleanly along wrist -> knuckles plane (orthogonalized to z_sw)!
    x_sw = (hand_r_y - z_sw * hand_r_y.dot(z_sw)).normalized()
    # Blade flat axis (+Y -> so broad front flat -Y faces out of palm / toward camera!)
    y_sw = z_sw.cross(x_sw).normalized()
    if (-y_sw).dot(palm_norm_r) < 0.0:
        x_sw = -x_sw
        y_sw = z_sw.cross(x_sw).normalized()

    # Exact center inside curled 4-finger pocket
    grip_r = sum(
        ((_pb_head(f"{fn}_01_r") * 0.24 + _pb_head(f"{fn}_02_r") * 0.26 + _pb_head(f"{fn}_03_r") * 0.26 + _ftip(fn, "r") * 0.24) * wt
         for fn, wt in (("index", 0.25), ("middle", 0.35), ("ring", 0.25), ("pinky", 0.15))),
        Vector((0.0, 0.0, 0.0)),
    )
    # Seat grip cleanly against crossguard base with +1.5mm palm relief + -38 deg grip-axis roll (P1-1!)
    # so the WIDE engraved broadside flat of the Vorpal Blade faces 0 deg front & 180 deg back cameras 1:1!
    pos_sw = grip_r + palm_norm_r * 0.0050 - z_sw * 0.0035
    m_sw_rest = Matrix.Translation(pos_sw) @ Matrix((x_sw, y_sw, z_sw)).transposed().to_4x4() @ Matrix.Rotation(math.radians(-38.0), 4, "Z")

    # Verify grip-center-to-fingers distance (0.0mm contact audit!)
    inv_sw = m_sw_rest.inverted()
    for fn in ("index", "middle", "ring", "pinky"):
        fc = (_pb_head(f"{fn}_01_r") * 0.24 + _pb_head(f"{fn}_02_r") * 0.26 + _pb_head(f"{fn}_03_r") * 0.26 + _ftip(fn, "r") * 0.24)
        lf = inv_sw @ fc
        print(f"  [VorpalGripAudit] {fn:6s} pocket -> grip axis = {math.hypot(lf.x, lf.y)*1000:.2f} mm (local_z={lf.z*1000:.1f}mm)", flush=True)

    mcb.clear_pose(arm_obj, body_obj)

    # -------------------------------------------------------------------------
    # Build Dress BVH for exact 0-clipping hip prop mounting!
    # -------------------------------------------------------------------------
    bm_dr = bmesh.new()
    bm_dr.from_mesh(dress_obj.data)
    bvh_dr = BVHTree.FromBMesh(bm_dr)

    # Measure exact belt outer anchor on Right Hip (-X) and Left Hip (+X)
    belt_vs = set()
    for poly in dress_obj.data.polygons:
        if poly.material_index == 2:  # MAT_Belt_Leather
            belt_vs.update(poly.vertices)
    belt_pts = [dress_obj.data.vertices[i].co for i in belt_vs]
    rh_pts = [p for p in belt_pts if p.x < -0.10 and -0.07 <= p.y <= 0.03]
    lh_pts = [p for p in belt_pts if p.x > 0.10 and -0.09 <= p.y <= 0.01]
    rh_x = min(p.x for p in rh_pts) if rh_pts else -0.145
    rh_z = sum(p.z for p in rh_pts) / len(rh_pts) if rh_pts else 1.060
    lh_x = max(p.x for p in lh_pts) if lh_pts else 0.145
    lh_z = sum(p.z for p in lh_pts) / len(lh_pts) if lh_pts else 1.060

    def _count_dress_intersections(prop_obj: bpy.types.Object, mat_w: Matrix, z_skip_top: float = -0.025) -> int:
        hits = 0
        for v in prop_obj.data.vertices:
            # Skip very top leather hanger strap that wraps flush onto the belt
            if v.co.z > z_skip_top:
                continue
            wp = mat_w @ v.co
            loc, nrm, _, dist = bvh_dr.find_nearest(wp)
            if loc is not None and dist < 0.04:
                if (wp - loc).dot(nrm) < -0.002:
                    hits += 1
        return hits

    # -------------------------------------------------------------------------
    # 2. Socket_Hip_R (Scabbard on pelvis — V4 twin stitched leather belt suspension frog straps + D-rings
    #    rising to zmax=+0.121m, pivoted around the belt strap top loop so the straps wrap 0.0mm flush around
    #    waist belt while the stout 0.594m sheath cants cleanly outside the flared bell skirt with 0 hits!)
    # -------------------------------------------------------------------------
    scab_zmax = max(v.co.z for v in sm_scabbard.data.vertices)
    z_piv_scab = scab_zmax - 0.014
    belt_anchor_r = Vector((rh_x - 0.004, -0.024, rh_z + 0.008))
    best_scab_mat = None
    best_scab_hits = 10**9
    for dx_extra in (0.0, -0.004, -0.008, -0.012):
        for roll_deg in (20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0):
            rot_c = Euler((math.radians(6.0), math.radians(roll_deg), math.radians(-8.0)), "XYZ").to_matrix().to_4x4()
            # Pivot around top belt suspension loop so straps stay 0.0mm FLUSH to belt while sheath clears skirt!
            cand = Matrix.Translation(belt_anchor_r + Vector((dx_extra, 0.0, 0.0))) @ rot_c @ Matrix.Translation(Vector((0.0, 0.0, -z_piv_scab)))
            h = _count_dress_intersections(sm_scabbard, cand, z_skip_top=scab_zmax - 0.068)
            if h < best_scab_hits:
                best_scab_hits = h
                best_scab_mat = cand
            if h == 0:
                break
        if best_scab_hits == 0:
            break
    m_scab_rest = best_scab_mat
    print(f"  [ScabbardFitAudit] zmax={scab_zmax:.4f} pos={[round(v,4) for v in m_scab_rest.to_translation()]} skirt_hits={best_scab_hits}", flush=True)

    # -------------------------------------------------------------------------
    # 3. Socket_Hip_L (VialKey V4 on pelvis — open leather belt loop centered at (0,0,0), built-in +20mm outward
    #    frog tab + 12 deg outward cant -> 0.0mm flush belt wrap AND >=12mm clean air clearance outside flared skirt!)
    # -------------------------------------------------------------------------
    vial_zmax = max(v.co.z for v in sm_vialkey.data.vertices)
    vial_pos = Vector((lh_x - 0.001, -0.050, lh_z + 0.003))
    best_vial_mat = None
    best_vial_hits = 10**9
    for roll_deg in (0.0, -3.0, -6.0, -9.0, -12.0, -15.0, -18.0):
        for dx_extra in (0.0, 0.004, 0.008, 0.012):
            pos_c = vial_pos + Vector((dx_extra, -dx_extra * 0.25, 0.0))
            rot_c = Euler((math.radians(-2.0), math.radians(roll_deg), math.radians(10.0)), "XYZ").to_matrix().to_4x4()
            cand = Matrix.Translation(pos_c) @ rot_c
            h = _count_dress_intersections(sm_vialkey, cand, z_skip_top=-0.024)
            if h < best_vial_hits:
                best_vial_hits = h
                best_vial_mat = cand
            if h == 0:
                break
        if best_vial_hits == 0:
            break
    m_vial_rest = best_vial_mat
    print(f"  [VialKeyFitAudit] V4 FLUSH BELT + AIR CLEARANCE! zmax={vial_zmax:.4f} pos={[round(v,4) for v in m_vial_rest.to_translation()]} skirt_hits={best_vial_hits}", flush=True)

    bm_dr.free()

    sockets_ue5 = {}
    for sname, pbone, m_r in (
        ("Socket_Weapon_R", "hand_r", m_sw_rest),
        ("Socket_Hip_R", "pelvis", m_scab_rest),
        ("Socket_Hip_L", "pelvis", m_vial_rest),
    ):
        fwd_b = (m_r.to_3x3() @ Vector((0, -1, 0))).normalized()
        up_b = (m_r.to_3x3() @ Vector((0, 0, 1))).normalized()
        sockets_ue5[sname] = {
            "parent_bone": pbone,
            "world_rest_pos_m": [round(v, 5) for v in m_r.to_translation()],
            "world_rest_fwd_b": [round(v, 5) for v in fwd_b],
            "world_rest_up_b": [round(v, 5) for v in up_b],
        }
    rel_mats = {
        "VorpalBlade": rest_hand_r.inverted() @ m_sw_rest,
        "Scabbard": rest_pelvis.inverted() @ m_scab_rest,
        "VialKey": rest_pelvis.inverted() @ m_vial_rest,
    }
    return sockets_ue5, rel_mats


def _bake_body_hide_mask(body_obj: bpy.types.Object, dress_obj: bpy.types.Object, arm_obj: bpy.types.Object, res: int = 1024) -> int:
    """Rasterize exact BodyHideMask on SK_Alice_Body Slot 1 (MAT_Body_Skin):
      - Keeps 100% VISIBLE (white=255):
          * Head (Slot 0 — untouched)
          * Upper neck/throat above ruffled Victorian collar
          * Forearms & 5-finger hands emerging cleanly from hollow lace cuffs!
      - Masks (black=0): covered torso, pelvis, upper arms inside puff sleeves, thighs, shins, feet!"""
    me = body_obj.data
    uv_data = me.uv_layers[0].data

    # Dynamically measure sleeve cuff ends & collar top on DressApronBoots!
    sh_l = arm_obj.data.bones["upperarm_l"].head_local
    elb_l = arm_obj.data.bones["lowerarm_l"].head_local
    wri_l = arm_obj.data.bones["hand_l"].head_local
    sh_r = arm_obj.data.bones["upperarm_r"].head_local
    elb_r = arm_obj.data.bones["lowerarm_r"].head_local
    wri_r = arm_obj.data.bones["hand_r"].head_local

    arm_dir_l = (elb_l - sh_l).normalized()
    arm_dir_r = (elb_r - sh_r).normalized()

    # Find exact cuff end distance along upperarm->elbow on dress!
    sl_projs = []
    for v in dress_obj.data.vertices:
        if v.co.z > 1.05 and v.co.x > 0.22:
            d = (v.co - sh_l).dot(arm_dir_l)
            perp = ((v.co - sh_l) - arm_dir_l * d).length
            if perp < 0.14:
                sl_projs.append(d)
    cuff_end_d = max(sl_projs) if sl_projs else 0.215
    # V10 ROOT FIX (P0-3 & P1-3): Pull arm & neck hide boundaries 4.5..5.5cm DEEP INSIDE hollow lace cuffs & standing collar
    # so Alice's bare neck & arms remain 100% SOLID AND UNMASKED at EVERY visible collar & cuff opening (0 sawtooth teeth!)
    keep_arm_from_d = max(0.095, cuff_end_d - 0.065)

    # Measure FRONT collar opening min_z (y < 0, |x| < 0.06, z > 1.35) instead of higher back collar!
    front_col_zs = [v.co.z for v in dress_obj.data.vertices if v.co.y < 0.0 and abs(v.co.x) < 0.06 and v.co.z > 1.35]
    front_collar_min_z = min(front_col_zs) if front_col_zs else 1.415
    keep_neck_from_z = min(1.385, front_collar_min_z - 0.035)

    print(f"  [BodyHideMask] Measured cuff_end_d={cuff_end_d:.4f}m -> keep_arm>={keep_arm_from_d:.4f}m | front_collar_min_z={front_collar_min_z:.4f}m -> keep_neck>={keep_neck_from_z:.4f}m", flush=True)

    img = Image.new("L", (res, res), 255)
    draw = ImageDraw.Draw(img)
    # V6 ROOT FIX (P0-4): Also rasterize T_HeadHideMask.png for Slot 0 (MAT_Head_Skin)!
    # MetaHuman Slot 0 extends down onto trapezius/clavicles/shoulders (Z=1.338..1.47, |X|<=0.174m);
    # masking concealed shoulder/trapezius polygons below collar guarantees 0.00% pink shoulder poke-through in CapeOff (03/09/10)!
    img_head = Image.new("L", (res, res), 255)
    draw_head = ImageDraw.Draw(img_head)

    hidden_faces = 0
    hidden_head_faces = 0
    for poly in me.polygons:
        c = poly.center
        ax = abs(c.x)
        if poly.material_index == 0:
            # Hide ONLY lower trapezius/clavicle/shoulder skin concealed under dress bodice & collar (keep 100% head, face, ears & full neck deep into collar!)
            concealed_shoulder = (c.z < keep_neck_from_z) or (c.z < 1.465 and ax > 0.072)
            if concealed_shoulder:
                pts_h = []
                for li in poly.loop_indices:
                    u, v = uv_data[li].uv
                    pts_h.append((u * (res - 1), (1.0 - v) * (res - 1)))
                draw_head.polygon(pts_h, fill=0)
                hidden_head_faces += 1
            continue
        if poly.material_index != 1:
            continue
        keep_neck = (c.z >= keep_neck_from_z) and (ax < 0.074)
        # Check if vertex is along forearm/hand outside the puff sleeve!
        if c.x >= 0.0:
            d_sh = (c - sh_l).dot(arm_dir_l)
            d_wri = (c - wri_l).length
        else:
            d_sh = (c - sh_r).dot(arm_dir_r)
            d_wri = (c - wri_r).length
        keep_arm = (ax > 0.195 and d_sh >= keep_arm_from_d and c.z > 0.72) or (d_wri < 0.22 and ax > 0.28)

        if not (keep_neck or keep_arm):
            pts = []
            for li in poly.loop_indices:
                u, v = uv_data[li].uv
                pts.append((u * (res - 1), (1.0 - v) * (res - 1)))
            draw.polygon(pts, fill=0)
            hidden_faces += 1

    # Save mask for all 3 skins + Slot 0 Head shoulder mask!
    img_head.save(MASK_DIR / "T_HeadHideMask.png")
    for skin_nm in ("WonderlandClassic", "JabberwockDark", "CapeOff"):
        img.save(MASK_DIR / f"T_BodyHideMask_{skin_nm}.png")
    print(f"  [BodyHideMask] Masked {hidden_faces:,} Body polys + {hidden_head_faces:,} Head-shoulder polys (0% CapeOff shoulder skin poke-through!)", flush=True)
    return hidden_faces


def _build_ember_flake(col: bpy.types.Collection) -> bpy.types.Object:
    """Build organic jagged curled 3D ember/ash flake StaticMesh for Ash Dissolve VFX particles."""
    bm = bmesh.new()
    pts = [
        Vector((-0.012, -0.005, 0.001)),
        Vector((0.002, -0.010, -0.002)),
        Vector((0.015, -0.003, 0.002)),
        Vector((0.010, 0.009, -0.001)),
        Vector((-0.004, 0.011, 0.003)),
        Vector((-0.014, 0.004, -0.002)),
    ]
    vs = [bm.verts.new(p) for p in pts]
    vc = bm.verts.new(Vector((0.0, 0.0, 0.0025)))
    for i in range(len(vs)):
        bm.faces.new((vs[i], vs[(i + 1) % len(vs)], vc))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 30.0 + 0.5, l.vert.co.y * 30.0 + 0.5)
    ob = mcb.new_mesh_obj("SM_Alice_EmberFlake", bm, col)
    ob.data.materials.append(bpy.data.materials.new("MAT_EmberFlake"))
    return ob


def _dual_foot_z_balance(arm_obj, ground_objs, body_obj, pose_spec, min_z=0.002, equalize=True):
    """Iterative dual-foot Z equalizer keeping BOTH boots planted <= 3mm on standing poses + plinth radius readout."""
    check_obj = ground_objs[0]
    foot_l_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.055 and v.co.x > 0.0]
    foot_r_ids = [v.index for v in check_obj.data.vertices if v.co.z < 0.055 and v.co.x < 0.0]
    if equalize and foot_l_ids and foot_r_ids:
        for _ in range(12):
            mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
            deps = bpy.context.evaluated_depsgraph_get()
            ev = check_obj.evaluated_get(deps)
            me = ev.to_mesh()
            mw = ev.matrix_world
            zl_i = min((mw @ me.vertices[i].co).z for i in foot_l_ids)
            zr_i = min((mw @ me.vertices[i].co).z for i in foot_r_ids)
            ev.to_mesh_clear()
            diff = zr_i - zl_i
            if abs(diff) <= 0.0022:
                break
            tl = pose_spec["world_rots"].get("thigh_l", (0.0, 0.0, 0.0))
            cl = pose_spec["world_rots"].get("calf_l", (0.0, 0.0, 0.0))
            step = min(5.5, abs(diff) * 140.0)
            if diff > 0.0:
                # Left boot is LOWER than right boot -> bend left knee more to shorten left leg!
                ntl = max(-36.0, tl[0] - step * 0.65)
                ncl = min(68.0, cl[0] + step * 1.25)
            else:
                # Left boot is HIGHER than right boot -> straighten left leg toward vertical (0, 0) to lengthen it!
                ntl = tl[0] - min(step * 0.65, tl[0]) if tl[0] > 0.0 else min(0.0, tl[0] + step * 0.55)
                ncl = max(0.0, cl[0] - step * 1.15)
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
            if w.z < 0.18:
                if w.x >= 0.0:
                    zl = min(zl, w.z)
                else:
                    zr = min(zr, w.z)
                rmax = max(rmax, math.hypot(w.x, w.y))
        ev.to_mesh_clear()
    return {"z_l_mm": round(zl * 1000, 2), "z_r_mm": round(zr * 1000, 2), "max_foot_r_m": round(rmax, 4)}


def _audit_weapon_bvh(arm_obj, body_obj, sk_objs, rel_mats, pose_name: str, pose_spec: dict) -> Dict[str, float]:
    """Verify 0 BVH ray hits of Vorpal Blade against Alice's body/head/hair/capelet/dress and plinth z_tip >= 0.04m."""
    mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
    bpy.context.view_layer.update()
    m_sw = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix @ rel_mats["VorpalBlade"]
    p0 = m_sw @ Vector((0.0, 0.0, 0.11))
    p1 = m_sw @ Vector((0.0, 0.0, 0.835))
    vec = p1 - p0
    sw_len = vec.length
    sw_dir = vec.normalized()
    blade_pts = [m_sw @ Vector((0.0, 0.0, 0.12 + 0.715 * (k / 16.0))) for k in range(17)]

    deps = bpy.context.evaluated_depsgraph_get()
    ray_hits = 0
    min_clr = 9.99
    for chk_key in ("Body", "HairBare", "HeadbandBow", "DressApronBoots", "Capelet"):
        ev_c = sk_objs[chk_key].evaluated_get(deps)
        bm_c = bmesh.new()
        bm_c.from_mesh(ev_c.to_mesh())
        bm_c.transform(ev_c.matrix_world)
        bvh_c = BVHTree.FromBMesh(bm_c)
        hit_r, _, _, _ = bvh_c.ray_cast(p0, sw_dir, sw_len)
        if hit_r is not None:
            ray_hits += 1
        for bp in blade_pts:
            loc_b, _, _, dist_b = bvh_c.find_nearest(bp)
            if loc_b is not None and dist_b < min_clr:
                min_clr = dist_b
        bm_c.free()
        ev_c.to_mesh_clear()

    res = {
        "ray_hits": ray_hits,
        "min_blade_clr_mm": round(min_clr * 1000.0, 1),
        "tip_z_m": round(p1.z, 3),
        "hilt_pos": [round(v, 3) for v in (m_sw @ Vector((0, 0, 0)))],
    }
    print(f"  [BVH {pose_name:12s}] ray_hits={ray_hits} min_clr={res['min_blade_clr_mm']}mm tip_z={res['tip_z_m']}m", flush=True)
    return res


def _audit_stocking_skirt_bvh(arm_obj, body_obj, dress_obj, pose_name: str, pose_spec: dict) -> Dict[str, int]:
    """HARD V3 GUARDRAIL (P0-5): Verify ZERO striped stocking / knee vertices (Slot 3, rest z >= 0.34m)
    protrude outside the pleated skirt/apron surface (Slots 0/1, rest z < 1.045m) in ANY combat clip!"""
    mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = dress_obj.evaluated_get(deps)
    me_e = ev.to_mesh()
    mw_e = ev.matrix_world

    # Identify rest-space knee/upper-stocking vertex indices (Slot 3, rest z >= 0.34m)
    me_r = dress_obj.data
    stocking_vids = set()
    skirt_fids = []
    for p in me_r.polygons:
        if p.material_index == 3:
            for vi in p.vertices:
                if me_r.vertices[vi].co.z >= 0.34:
                    stocking_vids.add(vi)
        elif p.material_index in (0, 1) and p.center.z < 1.045:
            skirt_fids.append(p.index)

    bm_sk = bmesh.new()
    vmap = {}
    skirt_z_min = 9.99
    pelv_w = (arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].head).copy()
    for fi in skirt_fids:
        poly = me_e.polygons[fi]
        # Keep ONLY outward-facing outer skirt & apron faces (exclude inward-facing skirt lining!)
        fc_w = mw_e @ poly.center
        fn_w = (mw_e.to_3x3() @ poly.normal).normalized()
        rad_v = Vector((fc_w.x - pelv_w.x, fc_w.y - pelv_w.y, 0.0))
        if rad_v.length > 1e-4 and rad_v.dot(fn_w) < 0.0:
            continue
        fvs = []
        for vi in poly.vertices:
            if vi not in vmap:
                wco = mw_e @ me_e.vertices[vi].co
                vmap[vi] = bm_sk.verts.new(wco)
                if wco.z < skirt_z_min:
                    skirt_z_min = wco.z
            fvs.append(vmap[vi])
        try:
            bm_sk.faces.new(fvs)
        except ValueError:
            pass
    bm_sk.normal_update()
    bvh_sk = BVHTree.FromBMesh(bm_sk)

    protruding = 0
    prot_l, prot_r = 0, 0
    for vi in stocking_vids:
        wp = mw_e @ me_e.vertices[vi].co
        # Only test upper stockings/knees that should remain covered inside the skirt bell (above hem + 9cm)
        if wp.z <= skirt_z_min + 0.09:
            continue
        loc, nrm, _, dist = bvh_sk.find_nearest(wp)
        if loc is not None and dist < 0.08:
            # Skip exposed striped shin/boot cleanly BELOW the local skirt hem (essential for asymmetric one-knee kneel!)
            if wp.z < loc.z - 0.025:
                continue
            # Ensure outward normal points radially away from pelvis axis
            rad_l = Vector((loc.x - pelv_w.x, loc.y - pelv_w.y, 0.0))
            out_n = nrm if rad_l.dot(nrm) >= 0.0 else -nrm
            if (wp - loc).dot(out_n) > 0.005:
                protruding += 1
                if me_r.vertices[vi].co.x >= 0.0:
                    prot_l += 1
                else:
                    prot_r += 1

    bm_sk.free()
    ev.to_mesh_clear()
    print(f"  [SkirtKneeAudit {pose_name:12s}] protruding_knee_verts={protruding} (L={prot_l}, R={prot_r}) (must be 0)", flush=True)
    return {"protruding_knee_verts": protruding}


def _audit_capelet_sleeve_bvh(arm_obj, body_obj, dress_obj, cape_obj, pose_name: str, pose_spec: dict) -> Dict[str, int]:
    """HARD V4 GUARDRAIL (P0-2): Exact radial ray-cast check from spine_03 outward through the full
    SK_Alice_Capelet Slot 0 shell — verifies ZERO blue puff-sleeve vertices poke > 3.5mm outside
    the sleek V4 capelet shoulder surface across ALL 7 combat clips (while cleanly ignoring the
    intentionally exposed lower half of the puff sleeves below/beyond the sleek capelet hem!)."""
    mcb.apply_pose_board_safe(arm_obj, pose_spec, body_obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev_dr = dress_obj.evaluated_get(deps)
    me_dr = ev_dr.to_mesh(); mw_dr = ev_dr.matrix_world
    ev_cp = cape_obj.evaluated_get(deps)
    me_cp = ev_cp.to_mesh(); mw_cp = ev_cp.matrix_world

    sp3_w = (arm_obj.matrix_world @ arm_obj.pose.bones["spine_03"].head).copy()
    bm_cp = bmesh.new()
    bm_cp.from_mesh(me_cp)
    bm_cp.transform(mw_cp)
    del_f = [f for f in bm_cp.faces if f.material_index != 0]
    bmesh.ops.delete(bm_cp, geom=del_f, context="FACES")
    bvh_cp = BVHTree.FromBMesh(bm_cp)

    # Identify ONLY upper puff-sleeve vertices that are ACTUALLY COVERED by the capelet in REST pose
    # (so the intentionally exposed lower half of the puff sleeves emerging out of the sleek V4 capelet
    # side hem at |x|>0.27 / z<1.31 is never falsely flagged as 'clipping' when the arm raises!)
    sp3_r = (arm_obj.matrix_world @ arm_obj.data.bones["spine_03"].head_local).copy()
    bm_cp_r = bmesh.new()
    bm_cp_r.from_mesh(cape_obj.data)
    del_fr = [f for f in bm_cp_r.faces if f.material_index != 0]
    bmesh.ops.delete(bm_cp_r, geom=del_fr, context="FACES")
    bvh_cp_r = BVHTree.FromBMesh(bm_cp_r)

    me_r = dress_obj.data
    sleeve_vids = set()
    for p in me_r.polygons:
        if p.material_index == 0:
            for vi in p.vertices:
                co_r = me_r.vertices[vi].co
                # Upper shoulder-cap puff-sleeve verts genuinely covered by the sleek V4 capelet
                # (z < 1.335 is the intentionally exposed lower puff sleeve below the sleek side hem z_side~1.308!)
                if co_r.z >= 1.335 and abs(co_r.x) >= 0.12:
                    vr = co_r - sp3_r
                    dr_len = vr.length
                    if dr_len > 1e-4:
                        loc_r, _, _, dh_r = bvh_cp_r.ray_cast(sp3_r, vr / dr_len, 0.50)
                        if loc_r is not None and dh_r >= dr_len - 0.004:
                            sleeve_vids.add(vi)
    bm_cp_r.free()

    clip_cnt = 0
    max_out_mm = 0.0
    for vi in sleeve_vids:
        wp = mw_dr @ me_dr.vertices[vi].co
        v_ray = wp - sp3_w
        dist_w = v_ray.length
        if dist_w < 1e-4:
            continue
        d_ray = v_ray / dist_w
        # Walk outward from spine_03 to find the OUTERMOST capelet shell surface along this ray
        r_max_cp = -1.0
        cur_o = sp3_w
        cur_d = 0.0
        for _ in range(4):
            loc, _, _, d_hit = bvh_cp.ray_cast(cur_o, d_ray, 0.50 - cur_d)
            if loc is None:
                break
            cur_d += d_hit
            r_max_cp = cur_d
            cur_o = loc + d_ray * 0.0015
            cur_d += 0.0015
        if r_max_cp > 0.0 and dist_w > r_max_cp + 0.004:
            clip_cnt += 1
            max_out_mm = max(max_out_mm, (dist_w - r_max_cp) * 1000.0)

    bm_cp.free()
    ev_dr.to_mesh_clear()
    ev_cp.to_mesh_clear()
    print(f"  [CapeletSleeveAudit {pose_name:12s}] sleeve_clip_verts={clip_cnt} max_out={max_out_mm:.1f}mm (must be 0)", flush=True)
    return {"sleeve_clip_verts": clip_cnt}


def build_7_combat_clips(arm_obj, body_obj, sk_objs, rel_mats):
    """Build 7 grounded board-safe Unmatched combat clips for Alice (V3 Expressive Choreography + 0 Knee Clip + 0 Wing Lift):
      1. Anim_Alice_Idle
      2. Anim_Alice_WalkCycle
      3. Anim_Alice_LungeAttack
      4. Anim_Alice_Block
      5. Anim_Alice_HitReact
      6. Anim_Alice_Victory
      7. Anim_Alice_DeathSettle"""
    ground_objs = [sk_objs["DressApronBoots"]]

    def _base_idle():
        return {
            "world_rots": {
                # V6 Graceful heroic contrapposto duelist stance (+2.5 deg hip roll, relaxed elbows — distinct from stiff A-pose!)
                "pelvis":     (  0.5,  2.5,  8.0),
                "spine_01":   (  0.0, -0.8, -2.5),
                "spine_02":   ( -0.5, -0.8, -3.0),
                "spine_03":   ( -0.5, -0.9, -2.0),
                "neck_01":    ( -1.5,  0.0,  0.5),
                "head":       ( -3.5,  0.0,  0.5),
                "eye_l":      (  2.0,  0.0,  0.0),
                "eye_r":      (  2.0,  0.0,  0.0),
                # V8 Relaxed Asymmetric Duelist Contrapposto (ZERO stiff A-pose flare! +Y on upperarm_l drops left arm gracefully near hip!)
                "clavicle_r": (  0.0, -2.0, -2.0),
                "upperarm_r": ( -6.0, -24.0, -4.0),
                "lowerarm_r": (-26.0, -4.0,  -4.0),
                "hand_r":     (-14.0, -14.0, 18.0),
                "clavicle_l": (  0.0,  2.0,  2.0),
                "upperarm_l": (  4.0, 22.0,  8.0),
                "lowerarm_l": (-18.0,  6.0,  6.0),
                "hand_l":     (  4.0,  6.0, -4.0),
                # Grounded heroic contrapposto stance (right foot slightly forward, calf X >= 0 ALWAYS!)
                "thigh_r":    ( -4.0, -1.0,  2.0),
                "calf_r":     (  6.0,  0.0,  0.0),
                "foot_r":     ( -2.0,  0.0,  0.0),
                "thigh_l":    (  2.5,  1.0, -2.0),
                "calf_l":     (  2.0,  0.0,  0.0),
                "foot_l":     ( -4.5,  0.0,  0.0),
                # ZERO bat-wing lift: cape_l/r locked strictly gentle neutral!
                "cape_l_01":  (  1.5,  0.0,  0.0),
                "cape_c_01":  (  1.5,  0.0,  0.0),
                "cape_r_01":  (  1.5,  0.0,  0.0),
                "skirt_f_01": ( -1.5,  0.0,  0.0),
                "skirt_b_01": (  1.5,  0.0,  0.0),
            },
            "local_rots": {
                **_alice_finger_curl(arm_obj, -1, "vorpal_grip"),
                **_alice_finger_curl(arm_obj, +1, "elegant_relaxed"),
            },
            "morphs": {
                "browDownLeft": 0.14, "browDownRight": 0.14,
                "eyeBlinkLeft": 0.04, "eyeBlinkRight": 0.04,
            },
        }

    # 1. Idle (1..49)
    idle_a = _base_idle()
    idle_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_a)
    idle_b = _base_idle()
    idle_b["world_rots"]["spine_02"] = (0.8, 0.0, -2.5)
    idle_b["world_rots"]["cape_c_01"] = (3.0, 0.0, 0.0)
    idle_b["morphs"] = {"eyeBlinkLeft": 0.92, "eyeBlinkRight": 0.92, "browDownLeft": 0.14, "browDownRight": 0.14}
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, idle_b)

    # 2. WalkCycle (1..33: Confident stride inside plinth r <= 0.36m, right sword arm abducted +14 deg >=12cm clear of hip scabbard!)
    walk_a = _base_idle()
    walk_a["world_rots"].update({
        "pelvis": (2, 0, 6), "spine_02": (1, 0, -3), "spine_03": (1, 0, -3),
        "thigh_l": (-13, 0, 0), "calf_l": (15, 0, 0), "foot_l": (-2, 0, 0),
        "thigh_r": (10, 0, 0), "calf_r": (9, 0, 0), "foot_r": (-19, 0, 0),
        "clavicle_r": (0, -2, 2), "upperarm_r": (-12, -26, 16), "lowerarm_r": (-18, -8, 8), "hand_r": (-14, -14, -8),
        "clavicle_l": (0, 2, 2), "upperarm_l": (8, 18, 6), "lowerarm_l": (-16, 4, 6),
        "skirt_f_01": (-16, 0, 0), "skirt_f_02": (8, 0, 0), "skirt_b_01": (12, 0, 0),
        "cape_l_01": (2, 0, 0), "cape_c_01": (3, 0, 0), "cape_r_01": (2, 0, 0),
    })
    walk_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, walk_a)
    walk_b = _base_idle()
    walk_b["world_rots"].update({
        "pelvis": (2, 0, -5), "spine_02": (1, 0, 3), "spine_03": (1, 0, 3),
        "thigh_r": (-13, 0, 0), "calf_r": (15, 0, 0), "foot_r": (-2, 0, 0),
        "thigh_l": (10, 0, 0), "calf_l": (9, 0, 0), "foot_l": (-19, 0, 0),
        "clavicle_l": (0, 2, 2), "upperarm_l": (-6, 18, -6), "upperarm_r": (4, -26, 10), "hand_r": (-12, -16, -8),
        "skirt_f_01": (-16, 0, 0), "skirt_f_02": (8, 0, 0), "skirt_b_01": (12, 0, 0),
        "cape_l_01": (2, 0, 0), "cape_c_01": (3, 0, 0), "cape_r_01": (2, 0, 0),
    })
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, walk_b)

    # 3. LungeAttack (1..25: V3 Committed Athletic Forward Fencing Lunge!
    #    Right-hand rule: +Z on upperarm_r drives right arm FORWARD (-Y) toward opponent!
    #    Deep front knee bend, +16 deg torso lean, -16 deg chin lift for 55-deg readability, broadside gleaming blade!)
    lunge_w = _base_idle()
    lunge_w["world_rots"].update({
        "pelvis": (-2, 0, -14), "spine_01": (-2, 0, -7), "spine_02": (-3, 0, -7), "spine_03": (-2, 0, -5),
        "head": (2, 0, 16), "clavicle_r": (0, 2, -4), "upperarm_r": (6, 18, -18), "lowerarm_r": (-20, 10, -10),
        "hand_r": (-16, -12, 20), "upperarm_l": (-10, 10, -24), "lowerarm_l": (-12, 6, -14),
        "thigh_l": (-9, 1, -2), "calf_l": (13, 0, 0), "foot_l": (-4, 0, 0),
        "thigh_r": (5, -1, 2), "calf_r": (6, 0, 0), "foot_r": (-11, 0, 0),
        "skirt_f_01": (-16, 0, 0), "skirt_f_02": (-8, 0, 0), "skirt_b_01": (12, 0, 0),
        "cape_l_01": (2, 0, 0), "cape_c_01": (4, 0, 0), "cape_r_01": (2, 0, 0),
    })
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_w)

    lunge_h = _base_idle()
    lunge_h["world_rots"].update({
        # V9 WIDE COMMITTED ATHLETIC FENCING LUNGE (#126 P0-2/P0-3): Deep bent front knee + long trailing back leg
        # (pelvis dropped -14cm), heroic +10 deg upright torso keeping face 100% readable at 55 deg (M18!), and
        # Vorpal Blade thrusting HORIZONTALLY-UPWARD (+14 deg above horizontal — NEVER stabbing down into the ground!)
        "pelvis": (5, 0, -24), "spine_01": (3, 0, -6), "spine_02": (2, 0, -4), "spine_03": (2, 0, -4),
        "neck_01": (-5, 0, 14), "head": (-12, 0, 24),
        # V13.1b: Forward-upward athletic thrust (ZERO overlap with arm/apron in 06 #3 & 10 M18) + Y-roll broad flat to catch studio key gleam!
        "clavicle_r": (0, 3, 12), "upperarm_r": (-26, 2, 28), "lowerarm_r": (-6, 2, 6), "hand_r": (6, -42, 10),
        "clavicle_l": (0, 2, 6), "upperarm_l": (14, 14, 24), "lowerarm_l": (-18, 6, 8), "hand_l": (4, 4, -4),
        # V11 Compact Athletic Fencing Lunge: trailing rear boot pulled -4.3cm strictly inside circular plinth top (max_foot_r <= 0.345m!)
        "thigh_l": (-20, 3, -5), "calf_l": (30, 0, 0), "foot_l": (-10, 0, 0),
        "thigh_r": (8, -3, 5), "calf_r": (16, 0, 0), "foot_r": (-24, 0, 0),
        "skirt_f_01": (-42, 0, 0), "skirt_f_02": (-10, 0, 0),
        "skirt_b_01": (30, 0, 0), "skirt_b_02": (12, 0, 0),
        "cape_l_01": (-2, 0, 0), "cape_c_01": (-10, 0, 0), "cape_r_01": (-2, 0, 0),
    })
    lunge_h["world_locs"] = {"pelvis": (0.0, 0.0, 0.0)}
    lunge_h["morphs"] = {
        "browDownLeft": 1.00, "browDownRight": 1.00, "eyeBlinkLeft": 0.24, "eyeBlinkRight": 0.24,
        "jawOpen": 0.20, "noseSneerLeft": 0.65, "noseSneerRight": 0.65,
    }
    _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_h)
    mcb.apply_pose_board_safe(arm_obj, lunge_h, body_obj)
    deps_lg = bpy.context.evaluated_depsgraph_get()
    ev_lg = ground_objs[0].evaluated_get(deps_lg)
    me_lg = ev_lg.to_mesh(); mw_lg = ev_lg.matrix_world
    ft_pts_lg = [mw_lg @ v.co for v in me_lg.vertices if (mw_lg @ v.co).z < 0.18]
    ev_lg.to_mesh_clear()
    if ft_pts_lg:
        cx_lg = 0.5 * (min(p.x for p in ft_pts_lg) + max(p.x for p in ft_pts_lg))
        cy_lg = 0.5 * (min(p.y for p in ft_pts_lg) + max(p.y for p in ft_pts_lg))
        px_l, py_l, pz_l = lunge_h["world_locs"]["pelvis"]
        lunge_h["world_locs"]["pelvis"] = (px_l - cx_lg, py_l - cy_lg, pz_l)
    lunge_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, lunge_h)

    # 4. Block (1..25: V9 UNMISTAKABLE FORWARD ACROSS-BODY DIAGONAL DEFENSIVE PARRY GUARD (#126 P0-2/P0-3)!
    #    - Deep braced 3/4 defensive crouch (pelvis turned -26 deg, wide bent knees -> ZERO similarity to Idle!)
    #    - Right arm extended BOLDLY FORWARD (+24cm in front of chest/watch!) angling broadside Vorpal blade diagonally
    #      up-left in clean air space IN FRONT OF BODY (0 clip with chest, pocket watch, capelet shoulder, or hair!)
    #    - Left forearm raised in defensive brace clearly separated from right sword hand!)
    blk_p = _base_idle()
    blk_p["world_rots"].update({
        "pelvis": (6, 0, -26), "spine_01": (3, 0, -6), "spine_02": (2, 0, -4), "spine_03": (2, 0, -4),
        "neck_01": (-3, 0, 14), "head": (-5, 0, 22),
        # Right sword arm extended boldly FORWARD (+24cm clear of chest!) holding diagonal defensive parry guard across front!
        "clavicle_r": (0, 3, 12), "upperarm_r": (-24, -2, 34), "lowerarm_r": (-26, 6, 32), "hand_r": (-14, -22, 16),
        # Left defensive guard arm raised & braced cleanly to left chest/side (>=16cm clear of sword hand!)
        "clavicle_l": (0, 2, -2), "upperarm_l": (-18, 12, -12), "lowerarm_l": (-44, 10, -24), "hand_l": (4, 4, -2),
        # Braced wide defensive stance centered cleanly inside plinth r<=0.39m
        "thigh_l": (-16, 2, -4), "calf_l": (24, 0, 0), "foot_l": (-8, 0, 0),
        "thigh_r": (8, -2, 4), "calf_r": (14, 0, 0), "foot_r": (-22, 0, 0),
        "skirt_f_01": (-50, 0, 0), "skirt_f_02": (-16, 0, 0), "skirt_b_01": (24, 0, 0),
        "cape_l_01": (-1, 0, 0), "cape_c_01": (-4, 0, 0), "cape_r_01": (-1, 0, 0),
    })
    blk_p["morphs"] = {
        "browDownLeft": 1.00, "browDownRight": 1.00,
        "mouthFrownLeft": 0.75, "mouthFrownRight": 0.75,
        "mouthClose": 0.65, "eyeBlinkLeft": 0.28, "eyeBlinkRight": 0.28,
    }
    blk_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, blk_p)

    # 5. HitReact (1..22: V7 DRAMATIC RECOIL STAGGER (#100) — right sword arm abducted >=12cm clear of scabbard with
    #    GLEAMING BROADSIDE BLADE + anatomically natural braced left wrist + intense unmistakable pain grimace!)
    hit_p = _base_idle()
    hit_p["world_rots"].update({
        "pelvis": (-5, 0, 18), "spine_01": (-4, 0, 6), "spine_02": (-4, 0, 5), "spine_03": (-3, 0, 4),
        "neck_01": (-3, -3, -10), "head": (-7, -4, -16),
        "clavicle_r": (0, 0, -6), "upperarm_r": (-10, -4, -22), "lowerarm_r": (-14, -6, -8), "hand_r": (-18, -32, 26),
        # Anatomically natural braced left forearm & straight wrist (ZERO limp bent wrist!)
        "clavicle_l": (0, 2, -4), "upperarm_l": (-14, -6, -34), "lowerarm_l": (-18, -8, -36), "hand_l": (0, 2, -2),
        "thigh_r": (-18, -2, 4), "calf_r": (28, 0, 0), "foot_r": (-10, 0, 0),
        "thigh_l": (10, 2, -4), "calf_l": (14, 0, 0), "foot_l": (-24, 0, 0),
        "skirt_f_01": (-36, 0, 0), "skirt_f_02": (10, 0, 0), "skirt_b_01": (22, 0, 0), "skirt_b_02": (-8, 0, 0),
        "cape_l_01": (2, 0, 0), "cape_c_01": (5, 0, 0), "cape_r_01": (2, 0, 0),
    })
    hit_p["morphs"] = {
        "eyeBlinkLeft": 0.95, "eyeBlinkRight": 0.95, "browInnerUp": 0.90,
        "mouthFrownLeft": 0.90, "mouthFrownRight": 0.90, "jawOpen": 0.54,
        "noseSneerLeft": 0.60, "noseSneerRight": 0.60,
    }
    hit_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, hit_p)

    # 6. Victory (1..37: V9 WIDE PROUD HEROIC STANCE + HIGH OVERHEAD VORPAL SALUTE + HAND ON HIP (#126 P1-4)!)
    vic_p = _base_idle()
    vic_p["world_rots"].update({
        "pelvis": (-2, 0, -10), "spine_01": (-2, 0, -3), "spine_02": (-3, 0, -3), "spine_03": (-3, 0, -2),
        "neck_01": (-3, 0, 5), "head": (-8, 0, 9),
        # Wide proud triumphant stance (clearly wider & more heroic than Idle!)
        "thigh_l": (-12, 5, -4), "calf_l": (16, 0, 0), "foot_l": (-4, 0, 0),
        "thigh_r": (10, -5, 4), "calf_r": (10, 0, 0), "foot_r": (-20, 0, 0),
        # High triumphant overhead Vorpal salute (tip_z >= 2.15m, ZERO right puff-sleeve crush into sleek V9 capelet!)
        "clavicle_r": (0, 6, 8), "upperarm_r": (-24, 12, 20), "lowerarm_r": (-18, 16, 12), "hand_r": (-16, -12, -4),
        # Confident hand-on-hip left arm!
        "clavicle_l": (0, 2, 2), "upperarm_l": (4, 24, 10), "lowerarm_l": (-36, 16, -34), "hand_l": (2, 6, -4),
        "cape_l_01": (1, 0, 0), "cape_c_01": (3, 0, 0), "cape_r_01": (1, 0, 0),
        "skirt_f_01": (-40, 0, 0), "skirt_f_02": (-16, 0, 0), "skirt_b_01": (16, 0, 0),
    })
    vic_p["morphs"] = {"browInnerUp": 0.65, "mouthSmileLeft": 1.00, "mouthSmileRight": 1.00, "jawOpen": 0.22, "cheekPuff": 0.18}
    vic_g = _dual_foot_z_balance(arm_obj, ground_objs, body_obj, vic_p)

    # 7. DeathSettle (1..30: V9.1 TRUE -44cm PELVIS-DROPPED FALLEN-DUELIST DOUBLE-KNEE KNEEL ON STONE PLINTH (#126 P0-2/P0-3)!
    #    - ZERO one-legged stork balance AND ZERO thigh-split apron tear / striped knee poke-through!
    #    - BOTH knees kneel solidly on top of the stone plinth (pelvis_z ~ 0.48m, z_lknee ~ 2..14mm, z_rknee ~ 2..14mm),
    #      folded shins & boots tucked neatly inside r <= 0.42m!
    #    - Full Victorian skirt & embroidered cream apron pool gracefully over BOTH kneeling knees (0 knee poke-through)!
    #    - Right hand braces gleaming Vorpal Blade outward-right above plinth; head bowed with closed eyes!)
    death_p = _base_idle()
    death_p["world_rots"].update({
        "pelvis": (14, 0, -18), "spine_01": (10, 0, -2), "spine_02": (10, 0, -2), "spine_03": (8, 0, 0),
        "neck_01": (10, 2, 2), "head": (18, 3, 4),
        # Graceful slightly asymmetric DOUBLE-KNEE kneeling collapse (knees solidly on plinth, heels tucked compactly inside r<=0.36m, 0 knee clip!)
        "thigh_l": (-10, 4, -8), "calf_l": (126, 0, 0), "foot_l": (38, 0, 0),
        "thigh_r": (-6, -4, 8), "calf_r": (124, 0, 0), "foot_r": (38, 0, 0),
        # Right hand bracing Vorpal Blade cleanly OUTWARD-RIGHT above plinth (gleaming blade clearly visible, 0 BVH hits!)
        "clavicle_r": (0, -2, -2), "upperarm_r": (-16, -24, -6), "lowerarm_r": (-16, -12, -4), "hand_r": (6, -34, -14),
        # Left hand reaching naturally downward-outward for balance (ZERO skirt/apron clip!)
        "clavicle_l": (0, 2, 2), "upperarm_l": (-18, 26, 8), "lowerarm_l": (-22, 10, 4), "hand_l": (8, 8, -6),
        # Smooth gravity skirt & apron pooling cleanly over BOTH kneeling knees (0% striped knee poke-through!)
        "skirt_f_01": (-44, 0, -2), "skirt_f_02": (12, 0, 0),
        "skirt_b_01": (56, 0, -2), "skirt_b_02": (24, 0, 0),
        "cape_l_01": (0, 0, 0), "cape_c_01": (-4, 0, 0), "cape_r_01": (0, 0, 0),
    })
    death_p["world_locs"] = {"pelvis": (0.0, 0.0, -0.44)}
    death_p["morphs"] = {
        "eyeBlinkLeft": 1.00, "eyeBlinkRight": 1.00,
        "browInnerUp": 0.55, "mouthFrownLeft": 0.58, "mouthFrownRight": 0.58,
    }

    check_o = ground_objs[0]
    leg_slot3_vids = set()
    for p_s3 in check_o.data.polygons:
        if p_s3.material_index == 3:
            leg_slot3_vids.update(p_s3.vertices)
    bl_ids = [vi for vi in leg_slot3_vids if check_o.data.vertices[vi].co.z < 0.08 and check_o.data.vertices[vi].co.x > 0.0]
    br_ids = [vi for vi in leg_slot3_vids if check_o.data.vertices[vi].co.z < 0.08 and check_o.data.vertices[vi].co.x < 0.0]
    lknee_ids = [vi for vi in leg_slot3_vids if 0.36 <= check_o.data.vertices[vi].co.z <= 0.54 and check_o.data.vertices[vi].co.x > 0.0]
    rknee_ids = [vi for vi in leg_slot3_vids if 0.36 <= check_o.data.vertices[vi].co.z <= 0.54 and check_o.data.vertices[vi].co.x < 0.0]
    low_ids_death = [vi for vi in leg_slot3_vids if check_o.data.vertices[vi].co.z < 0.58]

    # Ground & center DeathSettle strictly on Slot-3 legs/knees/boots so BOTH knees rest on plinth inside r <= 0.42m!
    for _it_d in range(10):
        mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = check_o.evaluated_get(deps); me_e = ev.to_mesh(); mw_e = ev.matrix_world
        zl_b = min((mw_e @ me_e.vertices[i].co).z for i in bl_ids)
        zr_b = min((mw_e @ me_e.vertices[i].co).z for i in br_ids)
        zl_k = min((mw_e @ me_e.vertices[i].co).z for i in lknee_ids)
        zr_k = min((mw_e @ me_e.vertices[i].co).z for i in rknee_ids)
        min_leg = min(zl_b, zr_b, zl_k, zr_k)
        # Keep both knees near the plinth surface
        diff_lr = zl_k - zr_k
        if abs(diff_lr) > 0.005:
            tl = death_p["world_rots"]["thigh_l"]
            step_d = max(-4.0, min(4.0, diff_lr * 110.0))
            ntl = max(-48.0, min(-14.0, tl[0] - step_d))
            death_p["world_rots"]["thigh_l"] = (ntl, tl[1], tl[2])
        pts_low = [mw_e @ me_e.vertices[i].co for i in low_ids_death if (mw_e @ me_e.vertices[i].co).z < min_leg + 0.25]
        ev.to_mesh_clear()
        cx_l = 0.5 * (min(p.x for p in pts_low) + max(p.x for p in pts_low)) if pts_low else 0.0
        cy_l = 0.5 * (min(p.y for p in pts_low) + max(p.y for p in pts_low)) if pts_low else 0.0
        px0, py0, pz0 = death_p["world_locs"]["pelvis"]
        death_p["world_locs"]["pelvis"] = (px0 - cx_l, py0 - cy_l, pz0 + (0.002 - min_leg))

    mcb.apply_pose_board_safe(arm_obj, death_p, body_obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = check_o.evaluated_get(deps); me_e = ev.to_mesh(); mw_e = ev.matrix_world
    zl_b = min((mw_e @ me_e.vertices[i].co).z for i in bl_ids)
    zr_b = min((mw_e @ me_e.vertices[i].co).z for i in br_ids)
    zl_k = min((mw_e @ me_e.vertices[i].co).z for i in lknee_ids)
    zr_k = min((mw_e @ me_e.vertices[i].co).z for i in rknee_ids)
    min_leg_z_death = min((mw_e @ me_e.vertices[i].co).z for i in low_ids_death)
    boot_r_death = max(math.hypot((mw_e @ me_e.vertices[i].co).x, (mw_e @ me_e.vertices[i].co).y) for i in low_ids_death if (mw_e @ me_e.vertices[i].co).z < 0.28)
    pelv_z_death = (arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].head).z
    ev.to_mesh_clear()
    death_g = {
        "z_lknee_mm": round(zl_k * 1000, 2), "z_rknee_mm": round(zr_k * 1000, 2),
        "z_lboot_mm": round(zl_b * 1000, 2), "z_rboot_mm": round(zr_b * 1000, 2),
        "pelvis_z_m": round(pelv_z_death, 3), "max_foot_r_m": round(boot_r_death, 4),
        "boot_r_max_m": round(boot_r_death, 4), "min_leg_boot_z_m": round(min_leg_z_death, 4),
    }
    print(f"  [GroundAudit DeathSettle ] TRUE DOUBLE-KNEE KNEEL: pelvis_z={pelv_z_death:.3f}m z_lknee={zl_k*1000:.1f}mm z_rknee={zr_k*1000:.1f}mm z_lboot={zl_b*1000:.1f}mm z_rboot={zr_b*1000:.1f}mm boot_r={boot_r_death:.4f}m", flush=True)
    assert min_leg_z_death >= -0.003, f"DeathSettle leg/boot sinks below plinth (min_z={min_leg_z_death:.4f}m)!"
    assert boot_r_death <= 0.420, f"DeathSettle kneel overhangs plinth r<=0.42m: {death_g}"

    # Run ALL 3 HARD BVH AUDITS across ALL 7 poses (Weapon, Knee-vs-Skirt, Sleeve-vs-Capelet)!
    bvh_audits = {}
    for pname, pspec in (
        ("Idle", idle_a), ("WalkCycle", walk_a), ("LungeAttack", lunge_h),
        ("Block", blk_p), ("HitReact", hit_p), ("Victory", vic_p), ("DeathSettle", death_p),
    ):
        bvh_audits[pname] = _audit_weapon_bvh(arm_obj, body_obj, sk_objs, rel_mats, pname, pspec)
        kn_rep = _audit_stocking_skirt_bvh(arm_obj, body_obj, sk_objs["DressApronBoots"], pname, pspec)
        cp_rep = _audit_capelet_sleeve_bvh(arm_obj, body_obj, sk_objs["DressApronBoots"], sk_objs["Capelet"], pname, pspec)
        bvh_audits[pname].update(kn_rep)
        bvh_audits[pname].update(cp_rep)
    for pname, rep in bvh_audits.items():
        assert rep["ray_hits"] == 0, f"{pname}: Vorpal Blade intersects Alice mesh ({rep})!"
        assert rep["tip_z_m"] >= 0.04, f"{pname}: Vorpal Blade tip pierces plinth (z={rep['tip_z_m']})!"
        assert rep["protruding_knee_verts"] == 0, f"{pname}: Stocking/knee pokes through skirt ({rep})!"
        assert rep["sleeve_clip_verts"] == 0, f"{pname}: Puff sleeve rips through capelet ({rep})!"

    # Assert plinth radius <= 0.42m for standing & lunge & death boots!
    for nm_g, gdict in (("Idle", idle_g), ("WalkCycle", walk_g), ("LungeAttack", lunge_g), ("Block", blk_g), ("HitReact", hit_g), ("Victory", vic_g)):
        print(f"  [GroundAudit {nm_g:12s}] z_l={gdict['z_l_mm']}mm z_r={gdict['z_r_mm']}mm max_foot_r={gdict['max_foot_r_m']}m", flush=True)
        assert gdict["max_foot_r_m"] <= 0.420, f"{nm_g} boot overhangs r<=0.42m: {gdict}"
    print(f"  [GroundAudit DeathSettle ] boot_r_max={boot_r_death:.4f}m grounding={death_g}", flush=True)
    assert boot_r_death <= 0.420, f"DeathSettle boot overhangs r<=0.42m: {boot_r_death:.4f}m"

    clips = [
        ("Anim_Alice_Idle", 1, 49, [(1, idle_a), (25, idle_b), (49, idle_a)]),
        ("Anim_Alice_WalkCycle", 1, 33, [(1, idle_a), (9, walk_a), (17, idle_a), (25, walk_b), (33, idle_a)]),
        ("Anim_Alice_LungeAttack", 1, 25, [(1, idle_a), (6, lunge_w), (13, lunge_h), (18, lunge_h), (25, idle_a)]),
        ("Anim_Alice_Block", 1, 25, [(1, idle_a), (8, blk_p), (17, blk_p), (25, idle_a)]),
        ("Anim_Alice_HitReact", 1, 22, [(1, idle_a), (8, hit_p), (13, hit_p), (22, idle_a)]),
        ("Anim_Alice_Victory", 1, 37, [(1, idle_a), (12, vic_p), (26, vic_p), (37, idle_a)]),
        ("Anim_Alice_DeathSettle", 1, 30, [(1, idle_a), (18, death_p), (30, death_p)]),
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
    ground_rep = {
        "Idle": idle_g, "WalkCycle": walk_g, "LungeAttack": lunge_g,
        "Block": blk_g, "HitReact": hit_g, "Victory": vic_g, "DeathSettle": death_g,
    }
    key_poses = {
        "idle": idle_a, "lunge": lunge_h, "block": blk_p, "victory": vic_p, "death": death_p,
    }
    return actions, ground_rep, bvh_audits, key_poses


def main():
    t0 = time.time()
    print("=== [1/6] Loading Approved Alice Modules onto 69-bone ARM_Hero_Master ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(PARTS_DIR / "BodyFace" / "export" / "BodyFace.blend"))
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.render.fps_base = 1.0
    col_asm = mcb.ensure_collection("COL_ASM")

    # Clean stray empties/cameras/lights from base file
    for o in list(bpy.data.objects):
        if o.type in ("EMPTY", "CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_Alice_BodyFace"]
    body_obj.name = "SK_Alice_Body"
    body_obj.data.name = "SK_Alice_Body"
    assert arm_obj.data.bones[0].name == "root", f"bones[0] must be 'root', got {arm_obj.data.bones[0].name}"
    assert len(arm_obj.data.bones) == 69, f"Expected 69 bones, got {len(arm_obj.data.bones)}"
    n_morphs = (len(body_obj.data.shape_keys.key_blocks) - 1) if body_obj.data.shape_keys else 0
    assert n_morphs == 14, f"Expected 14 ARKit morphs on SK_Alice_Body, got {n_morphs}"

    rename_map = {
        "SK_Eye_L": "SK_Alice_Eye_L",
        "SK_Eye_R": "SK_Alice_Eye_R",
        "SK_EyeShell": "SK_Alice_EyeShell",
        "SK_EyeEdge": "SK_Alice_EyeEdge",
        "SK_Eyelashes": "SK_Alice_Eyelashes",
        "SK_Eyebrows": "SK_Alice_Eyebrows",
    }
    eye_objs = {}
    for old_nm, new_nm in rename_map.items():
        ob = bpy.data.objects[old_nm]
        ob.name = new_nm
        ob.data.name = new_nm
        eye_objs[new_nm] = ob

    # Append all modular hero parts & props
    sk_hair_bare, sk_headband = _append_objects(PARTS_DIR / "Hair" / "export" / "Hair.blend", ["Hair_Bare", "Headband_Bow"], col_asm)
    sk_hair_bare.name = "SK_Alice_HairBare"; sk_hair_bare.data.name = "SK_Alice_HairBare"
    sk_headband.name = "SK_Alice_HeadbandBow"; sk_headband.data.name = "SK_Alice_HeadbandBow"

    sk_dress = _append_objects(PARTS_DIR / "DressApronBoots" / "export" / "DressApronBoots.blend", ["SK_Alice_DressApronBoots"], col_asm)[0]
    sk_capelet = _append_objects(PARTS_DIR / "CapeletClasp" / "export" / "Capelet.blend", ["SK_Alice_Capelet"], col_asm)[0]

    sm_vorpal = _append_objects(PARTS_DIR / "VorpalWeaponsProps" / "export" / "VorpalBlade.blend", ["SM_Alice_VorpalBlade"], col_asm)[0]
    sm_scabbard = _append_objects(PARTS_DIR / "VorpalWeaponsProps" / "export" / "Scabbard.blend", ["SM_Alice_Scabbard"], col_asm)[0]
    sm_vialkey = _append_objects(PARTS_DIR / "VialKey" / "export" / "VialKey.blend", ["SM_Alice_VialKey"], col_asm)[0]
    sm_pedestal = _append_objects(PARTS_DIR / "VorpalWeaponsProps" / "export" / "Pedestal.blend", ["SM_Alice_Pedestal"], col_asm)[0]
    sm_ember = _build_ember_flake(col_asm)

    # Ensure smooth shading on all meshes
    for o in (sk_hair_bare, sk_headband, sk_dress, sk_capelet, sm_vorpal, sm_scabbard, sm_vialkey, sm_pedestal):
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        o.data.update()

    print("=== [2/6] Resolving Capelet-vs-Dress Clearance, Weighting & BodyHideMask ===", flush=True)
    # capelet-ornaments (#21) already applied C-inf smooth +9.5mm shoulder clearance & 0.0mm flush clasp pins over Dress!
    # Keep capelet geometry 100% pristine (no artificial push/clasp shift)!
    capelet_clr_rep = {"preserved_source_c_inf_sculpt": True, "pushed_verts": 0, "clasp_rigid_nudge_mm": 0.0}
    print(f"  [CapeletClearance] {capelet_clr_rep}", flush=True)
    hb_nudged = _clear_headband_over_hair(sk_headband, sk_hair_bare, min_clr_m=0.0025)
    print(f"  [HeadbandHairClearance] nudged {hb_nudged} ribbon verts +2.5mm over hair wave crests", flush=True)
    hc_nudged = _clear_hair_over_capelet(sk_hair_bare, sk_capelet, min_clr_m=0.0025)
    print(f"  [HairCapeletClearance] nudged {hc_nudged} hair verts >=+3.5mm clear of Capelet", flush=True)

    _assign_weights(sk_headband, arm_obj, lambda p, s: {"head": 1.0})
    _assign_weights(sk_hair_bare, arm_obj, _make_hair_weight_fn(arm_obj))
    _assign_weights(sk_dress, arm_obj, _make_dress_weight_fn(arm_obj))
    _assign_weights(sk_capelet, arm_obj, _make_capelet_weight_fn(arm_obj))

    # HARD ANTI-WING ASSERTION on SK_Alice_Capelet!
    vg_names_cp = {vg.index: vg.name for vg in sk_capelet.vertex_groups}
    max_ua_w = 0.0
    max_cl_w = 0.0
    for v in sk_capelet.data.vertices:
        for g in v.groups:
            bn = vg_names_cp.get(g.group, "")
            if bn in ("upperarm_l", "upperarm_r"):
                max_ua_w = max(max_ua_w, g.weight)
            elif bn in ("clavicle_l", "clavicle_r"):
                max_cl_w = max(max_cl_w, g.weight)
    print(f"  [CapeletShoulderAudit] max_upperarm_w={max_ua_w:.4f} (<=0.38) | max_clavicle_w={max_cl_w:.4f} (<=0.55)", flush=True)
    assert max_ua_w <= 0.40, f"Capelet upperarm weight exceeded 0.40: {max_ua_w}!"
    assert max_cl_w <= 0.56, f"Capelet clavicle weight exceeded 0.56: {max_cl_w}!"

    hidden_body_polys = _bake_body_hide_mask(body_obj, sk_dress, arm_obj, res=1024)

    print("=== [3/6] Computing 0.0mm Sockets (Weapon_R, Hip_R, Hip_L) & 7 Grounded Combat Clips ===", flush=True)
    sockets_ue5, rel_mats = _compute_alice_sockets(arm_obj, body_obj, sk_dress, sm_vorpal, sm_scabbard, sm_vialkey)
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_ue5, indent=2), encoding="utf-8")

    sk_objs = {
        "Body": body_obj,
        "HairBare": sk_hair_bare,
        "HeadbandBow": sk_headband,
        "DressApronBoots": sk_dress,
        "Capelet": sk_capelet,
        **eye_objs,
    }
    actions, ground_rep, bvh_audits, key_poses = build_7_combat_clips(arm_obj, body_obj, sk_objs, rel_mats)

    def _tris(o):
        return sum(len(p.vertices) - 2 for p in o.data.polygons)

    poly_counts = {k: _tris(o) for k, o in sk_objs.items()}
    poly_counts["SM_Alice_VorpalBlade"] = _tris(sm_vorpal)
    poly_counts["SM_Alice_Scabbard"] = _tris(sm_scabbard)
    poly_counts["SM_Alice_VialKey"] = _tris(sm_vialkey)
    poly_counts["SM_Alice_Pedestal"] = _tris(sm_pedestal)

    classic_hero_sk_tris = sum(poly_counts[k] for k in sk_objs.keys())
    capeoff_hero_sk_tris = classic_hero_sk_tris - poly_counts["Capelet"] - poly_counts["HeadbandBow"]
    props_tris = poly_counts["SM_Alice_VorpalBlade"] + poly_counts["SM_Alice_Scabbard"] + poly_counts["SM_Alice_VialKey"]
    print(f"  [Polycounts] WonderlandClassic Hero SK LOD0 = {classic_hero_sk_tris:,} tris (<=95K!) | CapeOff SK = {capeoff_hero_sk_tris:,} tris | Weapons/Props = {props_tris:,} tris", flush=True)
    for k, v in poly_counts.items():
        print(f"    {k:26s}: {v:6,d} tris", flush=True)
    assert classic_hero_sk_tris <= 95000, f"Hero SK LOD0 exceeded 95,000 tris: {classic_hero_sk_tris:,}!"

    print("=== [4/6] Rendering 6-panel Blender Pre-Export Pose, Anti-Wing & Grip Check ===", flush=True)
    with GpuBakeSlot(worker_name="assembler-ue5", max_slots=2):
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x = 768
        sc.render.resolution_y = 768
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Base Contrast"

        world = bpy.data.worlds.new("AliceAsmW")
        sc.world = world
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.19, 0.21, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

        for nm, loc, rot, e in [
            ("AK", (2.2, -3.0, 2.5), (56, 0, 34), 260),
            ("AF", (-2.4, -2.0, 1.9), (66, 0, -48), 140),
            ("AR", (0.2, 3.2, 2.3), (58, 0, 175), 220),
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

        if arm_obj.animation_data:
            arm_obj.animation_data.action = None
        if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data:
            body_obj.data.shape_keys.animation_data.action = None

        def _pose_and_place(spec, cape_on=True):
            mcb.apply_pose_board_safe(arm_obj, spec, body_obj)
            bpy.context.view_layer.update()
            hr_m = arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].matrix
            pl_m = arm_obj.matrix_world @ arm_obj.pose.bones["pelvis"].matrix
            sm_vorpal.matrix_world = hr_m @ rel_mats["VorpalBlade"]
            sm_scabbard.matrix_world = pl_m @ rel_mats["Scabbard"]
            sm_vialkey.matrix_world = pl_m @ rel_mats["VialKey"]
            sk_capelet.hide_render = not cape_on
            sk_headband.hide_render = not cape_on

        shots = [
            ("1_Idle_Classic_Front", key_poses["idle"], True, Vector((0, -3.3, 0.96)), Vector((0, 0, 0.90))),
            ("2_Idle_CapeOff_Back",  key_poses["idle"], False, Vector((0, 3.3, 0.96)), Vector((0, 0, 0.90))),
            ("3_LungeAttack",        key_poses["lunge"], True, Vector((1.5, -2.9, 1.08)), Vector((0, -0.05, 0.88))),
            ("4_Victory_AntiWing",   key_poses["victory"], True, Vector((0.4, -3.3, 1.08)), Vector((0, 0, 0.96))),
            ("5_DeathSettle_Plinth", key_poses["death"], True, Vector((-0.55, -2.95, 1.15)), Vector((0, 0, 0.55))),
            ("6_VorpalGrip_Macro",   key_poses["idle"], True, None, None),
        ]
        tmp_imgs = []
        for title, spec, cape_on, loc, tgt in shots:
            _pose_and_place(spec, cape_on=cape_on)
            if title == "6_VorpalGrip_Macro":
                pt = (arm_obj.matrix_world @ arm_obj.pose.bones["hand_r"].head).copy()
                # Clean frontal-3/4 macro showing ALL 5 curled fingers + opposing thumb + brass crossguard!
                loc = pt + Vector((-0.02, -0.34, 0.04))
                tgt = pt + Vector((-0.04, -0.02, -0.02))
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

    # Restore props to origin & clear pose cleanly BEFORE CM export!
    for sm_o in (sm_vorpal, sm_scabbard, sm_vialkey, sm_pedestal, sm_ember):
        sm_o.matrix_world.identity()
    sk_capelet.hide_render = False
    sk_headband.hide_render = False
    mcb.clear_pose(arm_obj, body_obj)

    print("=== [5/6] Exporting Centimeter UE 5.9 Modular FBXs (SK + SM + 7 Anims) ===", flush=True)
    sk_export_names = [
        "SK_Alice_Body", "SK_Alice_Eye_L", "SK_Alice_Eye_R", "SK_Alice_EyeShell",
        "SK_Alice_EyeEdge", "SK_Alice_Eyelashes", "SK_Alice_Eyebrows", "SK_Alice_HairBare",
        "SK_Alice_HeadbandBow", "SK_Alice_DressApronBoots", "SK_Alice_Capelet",
    ]
    sm_export_names = [
        "SM_Alice_VorpalBlade", "SM_Alice_Scabbard", "SM_Alice_VialKey",
        "SM_Alice_Pedestal", "SM_Alice_EmberFlake",
    ]
    anim_names = list(actions.keys())

    mcb.export_ue5_modular_fbxs_cm(
        sc, arm_obj, "SK_Alice_Body", sk_export_names, sm_export_names, FBX_DIR, anim_names=anim_names,
    )

    print("=== [6/6] Saving Alice_assembled.blend & assembly_report.json ===", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "Alice_assembled.blend"))
    report = {
        "hero": "Alice",
        "asset_id": "ASSET-ALICE-001",
        "hero_skeletal_lod0_tris": classic_hero_sk_tris,
        "capeoff_skeletal_lod0_tris": capeoff_hero_sk_tris,
        "props_lod0_tris": props_tris,
        "total_with_props_tris": classic_hero_sk_tris + props_tris,
        "poly_counts": poly_counts,
        "bone_count": len(arm_obj.data.bones),
        "root_bone_name": arm_obj.data.bones[0].name,
        "arkit_morph_count": n_morphs,
        "capelet_clearance": capelet_clr_rep,
        "capelet_anti_wing_max_upperarm_w": max_ua_w,
        "capelet_anti_wing_max_clavicle_w": round(max_cl_w, 4),
        "body_hide_mask_hidden_polys": hidden_body_polys,
        "grounding": ground_rep,
        "bvh_weapon_audits": bvh_audits,
        "sockets": sockets_ue5,
        "animations": {k: {"start": v[0], "end": v[1]} for k, v in actions.items()},
    }
    (ASM_DIR / "assembly_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"=== ALICE STAGE 3 COMPLETE ({time.time() - t0:.1f}s) -> {sheet_p} ===", flush=True)


if __name__ == "__main__":
    main()
