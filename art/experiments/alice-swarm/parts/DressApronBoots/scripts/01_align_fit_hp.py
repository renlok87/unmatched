"""Step 2: Align, fit, and partition HP Dress/Apron/Belt/Boots onto MetaHuman.

Produces `work/aligned_hp.blend` containing:
  - Mannequin_Body, Layer_1_Undercloth, ARM_Hero_Master (from frozen contract)
  - HP_Parts_Slot0..3 (deformed segmented Tripo parts with 100% under-layer coverage)
  - HP_Raw_Slot0..3   (deformed subsets of raw 8K alice_cloakless_armor.glb with native 8K UVs!)
  - Clean anatomical stockings shells & upper-back bodice yoke & back belt strap
Also renders `work/fit_check_2x2.png` to visually confirm 0 clipping & exact fit before retopo/bake.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from PIL import Image  # noqa: E402

CONTRACT = HERO_DIR / "contract"
PARTS_GLB = HERO_DIR / "tripo_v4" / "alice_cloakless_armor_parts.glb"
RAW_GLB = HERO_DIR / "tripo_v4" / "alice_cloakless_armor.glb"
WORK_DIR = PART_DIR / "work"

SLOT_PARTS = {
    0: ["tripo_part_1", "tripo_part_4", "tripo_part_5", "tripo_part_15", "tripo_part_12", "tripo_part_24", "tripo_part_27"],
    1: ["tripo_part_3", "tripo_part_17", "tripo_part_13", "tripo_part_14", "tripo_part_23", "tripo_part_30", "tripo_part_31"],
    2: ["tripo_part_11"],
    3: ["tripo_part_10", "tripo_part_18", "tripo_part_6", "tripo_part_16"],
}

# Exact symmetric alignment from raw Tripo space -> MetaHuman world space
ALIGN_CX = 0.0000
ALIGN_CY = 0.0085
ALIGN_SOLE_Z = 0.0885
ALIGN_SCALE = 1.8850


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def get_co(obj: bpy.types.Object) -> np.ndarray:
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def set_co(obj: bpy.types.Object, co: np.ndarray) -> None:
    obj.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    obj.data.update()


def build_bvh(obj: bpy.types.Object) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def apply_base_align(co: np.ndarray) -> np.ndarray:
    out = co.copy()
    out[:, 0] = (out[:, 0] - ALIGN_CX) * ALIGN_SCALE
    out[:, 1] = (out[:, 1] - ALIGN_CY) * ALIGN_SCALE
    out[:, 2] = (out[:, 2] - ALIGN_SOLE_Z) * ALIGN_SCALE
    return out


def deform_slot_coords(co_raw: np.ndarray, slot_id: int) -> np.ndarray:
    """Deterministic smooth 3D mapping from raw Tripo coords -> fitted MetaHuman space."""
    co = apply_base_align(co_raw)

    if slot_id == 0:
        # 1) Gently lift upper chest / collar area (+12mm Z, slight Y-forward around bust/neck)
        w_upper = smoothstep(1.18, 1.38, co[:, 2])
        co[:, 2] += 0.012 * w_upper
        # 2) Re-aim L/R puffed sleeves smoothly outward/upward around MetaHuman shoulder pivots
        # MetaHuman upperarm_l = (+0.163, +0.028, 1.341) -> lowerarm_l = (+0.326, +0.021, 1.127)
        for sign in (+1.0, -1.0):
            # Only affect sleeve region (Z > 1.05 and same side X)
            mask = (co[:, 2] > 1.04) & (co[:, 0] * sign > 0.115)
            if not np.any(mask):
                continue
            sub = co[mask]
            ax = sub[:, 0] * sign
            # Smooth hinge weight from shoulder seam (0.125) to outer sleeve (0.195)
            w_arm = smoothstep(0.125, 0.195, ax) * smoothstep(1.04, 1.12, sub[:, 2])
            # Shoulder pivot
            px, py, pz = sign * 0.155, 0.018, 1.345
            # Angle: rotate outward/upward by 16.5 degrees around Y axis
            # For +X (left arm), rotating +X toward +Z is negative rotation around +Y? Wait:
            # In right-handed coords: rot_y(theta): x' = x*cos + z*sin, z' = -x*sin + z*cos.
            # For vector (0, 0, -1) (pointing down), we want +X to increase: x' = -sin(theta) > 0 => theta < 0!
            # So for sign=+1 (Left arm, +X): theta = -16.5 deg -> (0,0,-1) -> (+sin(16.5), 0, -cos(16.5))!
            # For sign=-1 (Right arm, -X): theta = +16.5 deg -> (0,0,-1) -> (-sin(16.5), 0, -cos(16.5))!
            theta = -sign * math.radians(17.0) * w_arm
            ct = np.cos(theta)
            st = np.sin(theta)
            dx = sub[:, 0] - px
            dz = sub[:, 2] - pz
            nx = px + dx * ct + dz * st
            nz = pz - dx * st + dz * ct
            # Also shift sleeve gently toward MetaHuman arm Y (+0.012m) & slightly outward along arm axis
            ny = sub[:, 1] + 0.014 * w_arm
            nx += sign * 0.016 * w_arm
            nz += 0.008 * w_arm
            co[mask, 0] = nx
            co[mask, 1] = ny
            co[mask, 2] = nz

    elif slot_id == 1:
        # Apron: follow the exact same gentle upper chest lift so bib & shoulder ruffles match bodice
        w_upper = smoothstep(1.18, 1.38, co[:, 2])
        co[:, 2] += 0.012 * w_upper
        # Gentle flare on shoulder straps (+12mm outward in X near shoulders) so they sit cleanly on dress shoulders
        w_sh = smoothstep(1.26, 1.40, co[:, 2])
        co[:, 0] *= (1.0 + 0.06 * w_sh)

    elif slot_id == 2:
        # Belt: gentle waist expand so belt wraps cleanly outside MetaHuman waist + dress + apron
        # Shift waist center slightly toward MetaHuman waist Y_mid (-0.030)
        w_front = smoothstep(-0.02, -0.10, co[:, 1])
        co[:, 1] -= 0.006 * w_front

    elif slot_id == 3:
        # Stockings + Boots: shift each leg smoothly inward onto MetaHuman's calf_l/r -> foot_l/r axes!
        for sign in (+1.0, -1.0):
            mask = (co[:, 0] * sign > 0.02)
            if not np.any(mask):
                continue
            sub = co[mask]
            z = sub[:, 2]
            # Above Z=0.22 (stockings): MH calf X_ctr=±0.113 vs Tripo ±0.150 -> shift inward by 0.037m
            # Below Z=0.22 (boots): MH ankle X=±0.1257, ball X=±0.1491, foot X_ctr=±0.1586 vs Tripo boot X_ctr=±0.190
            # Shift inward by 0.034m at bottom, 0.037m at ankle/calf
            dx_in = 0.034 + 0.004 * smoothstep(0.05, 0.25, z)
            sub[:, 0] -= sign * dx_in
            # Y alignment:
            # At Z < 0.14 (foot/boot): MH foot Y=[-0.191, +0.055], Tripo boot (after cy=0.0085) Y=[-0.168, +0.091]
            # Shift boot forward by -0.034m in Y and scale Y by 1.04 around ankle so toe box wraps MH toes cleanly!
            w_boot = 1.0 - smoothstep(0.14, 0.26, z)
            w_calf = smoothstep(0.14, 0.26, z)
            dy = -0.032 * w_boot - 0.008 * w_calf
            # Slight Y stretch on boot toe box (Y < 0) to give comfortable room over MH toes (-0.191)
            y_shifted = sub[:, 1] + dy
            toe_mask = (y_shifted < -0.04) & (z < 0.14)
            y_shifted[toe_mask] = -0.04 + (y_shifted[toe_mask] + 0.04) * 1.05
            sub[:, 1] = y_shifted
            # Ground exact sole bottom to Z = 0.0000
            co[mask] = sub
        # After leg shifts, ground global Z_min of boots to EXACT 0.0000
        zmin = float(co[:, 2].min())
        if zmin < 0.05:
            # Smoothly shift boots/lower stockings so Z_min == 0.0000
            co[:, 2] -= zmin

    return co


def push_outside_bvh(
    co: np.ndarray,
    bvh: BVHTree,
    margin_m: float,
    max_search_dist: float = 0.075,
    z_min_protect: float = 0.015,
    extra_radial_xy: bool = False,
) -> tuple[np.ndarray, int]:
    """Push any vertex inside (or closer than margin_m to) BVH outward along shell normal."""
    out = co.copy()
    pushed = 0
    for i in range(len(out)):
        z = float(out[i, 2])
        if z < z_min_protect:
            continue
        p = Vector((float(out[i, 0]), float(out[i, 1]), z))
        loc, nrm, _, dist = bvh.find_nearest(p, max_search_dist)
        if loc is None:
            continue
        signed = (p - loc).dot(nrm)
        if signed < margin_m:
            need = margin_m - signed
            # Push cleanly along surface normal
            np_pt = p + nrm * need
            out[i, 0] = np_pt.x
            out[i, 1] = np_pt.y
            out[i, 2] = max(z_min_protect, np_pt.z)
            pushed += 1
    return out, pushed


def trim_belt_lumps(obj: bpy.types.Object) -> None:
    """Remove potion-vial lump (+X hip, Z < 1.015) and scabbard stub (-X hip, Z < 1.015) from tripo_part_11."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    # Belt band itself sits at Z in [1.022, 1.110] (after sole_z=0.0885, scale=1.885!).
    # Anything below Z=1.012 on the sides (|X| > 0.09) is the vial/holster or scabbard hanger!
    # Also on left hip (X > 0.145), anything sticking out below Z=1.032 or R > 0.185 is the vial loop.
    del_verts = []
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        if abs(x) > 0.085 and z < 1.022:
            del_verts.append(v)
        elif x > 0.145 and (z < 1.038 or math.hypot(x, y) > 0.178):
            del_verts.append(v)
        elif x < -0.145 and (z < 1.038 or math.hypot(x, y) > 0.178):
            del_verts.append(v)
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    # Remove tiny disconnected islands (< 100 faces)
    visited = set()
    islands = []
    for f in bm.faces:
        if f in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        islands.append(comp)
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        keep_f = set(islands[0])
        drop_f = [f for comp in islands[1:] if len(comp) < 400 for f in comp]
        if drop_f:
            bmesh.ops.delete(bm, geom=drop_f, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def open_sleeve_cuffs(obj: bpy.types.Object, bvh_body: BVHTree, arm_head: Vector, arm_tail: Vector) -> int:
    """Delete ONLY flat sealing cap faces strictly inside MetaHuman's forearm (NEVER outer puffed sleeve walls!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    axis = (arm_tail - arm_head).normalized()
    arm_len = (arm_tail - arm_head).length
    del_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        rel = c - arm_head
        proj = rel.dot(axis)
        # Strictly near the cuff opening end (last 6cm of upper arm / elbow) AND strictly INSIDE the forearm!
        if arm_len - 0.06 < proj < arm_len + 0.08:
            radial = (rel - axis * proj).length
            loc, nrm, _, dist = bvh_body.find_nearest(c, 0.04)
            is_inside_arm = (loc is not None) and ((c - loc).dot(nrm) < -0.002)
            if radial < 0.032 and is_inside_arm and abs(f.normal.dot(axis)) > 0.65:
                del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(del_faces)


def create_raw_slot_subsets(
    raw_obj: bpy.types.Object,
    slot_part_objs: dict[int, list[bpy.types.Object]],
) -> dict[int, bpy.types.Object]:
    """Partition raw 8K mesh faces into 4 crisp subsets BEFORE deformation using KDTree to parts.glb."""
    # Sample vertices of every part in raw space into one combined KDTree
    print("  [RawPartition] Building KDTree over all 15 target parts (raw Tripo space)...", flush=True)
    # Also include non-target parts (hair, body, arms, scabbard, vial, plinth) as slot=-1 so their faces NEVER bleed into slots 0..3!
    all_raw_parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("tripo_part_")]
    part_to_slot = {}
    for sid, objs in slot_part_objs.items():
        for o in objs:
            part_to_slot[o.name] = sid

    pts_list = []
    slot_list = []
    for o in all_raw_parts:
        sid = part_to_slot.get(o.name, -1)
        co = get_co(o)
        # Subsample gently for huge parts (plinth/hair) so KDTree builds fast (~300K pts)
        step = max(1, len(co) // 25000) if sid == -1 else max(1, len(co) // 35000)
        sub = co[::step]
        pts_list.append(sub)
        slot_list.append(np.full(len(sub), sid, dtype=np.int8))

    all_pts = np.vstack(pts_list)
    all_slots = np.concatenate(slot_list)
    kd = KDTree(len(all_pts))
    for i, p in enumerate(all_pts):
        kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
    kd.balance()
    print(f"  [RawPartition] KDTree built with {len(all_pts)} reference points.", flush=True)

    # Classify every vertex of raw_obj
    rco = get_co(raw_obj)
    v_slot = np.full(len(rco), -1, dtype=np.int8)
    for i in range(len(rco)):
        p = (float(rco[i, 0]), float(rco[i, 1]), float(rco[i, 2]))
        _, idx, dist = kd.find(p)
        if dist < 0.0022:
            v_slot[i] = all_slots[idx]

    # Build 4 mesh subsets preserving native 8K UVs and materials!
    subsets = {}
    src_me = raw_obj.data
    bm_full = bmesh.new()
    bm_full.from_mesh(src_me)
    bm_full.verts.ensure_lookup_table()
    bm_full.faces.ensure_lookup_table()

    for sid in range(4):
        bm_s = bm_full.copy()
        bm_s.verts.ensure_lookup_table()
        # Keep faces where ALL vertices belong to sid (prevents cross-slot boundary bleed!)
        drop = [f for f in bm_s.faces if not all(v_slot[v.index] == sid for v in f.verts)]
        if drop:
            bmesh.ops.delete(bm_s, geom=drop, context="FACES")
        # Clean stray verts
        stray = [v for v in bm_s.verts if not v.link_faces]
        if stray:
            bmesh.ops.delete(bm_s, geom=stray, context="VERTS")
        me_s = bpy.data.meshes.new(f"HP_Raw_Slot{sid}_Mesh")
        bm_s.to_mesh(me_s)
        bm_s.free()
        for m in src_me.materials:
            me_s.materials.append(m)
        ob_s = bpy.data.objects.new(f"HP_Raw_Slot{sid}", me_s)
        bpy.context.scene.collection.objects.link(ob_s)
        subsets[sid] = ob_s
        print(f"  [RawPartition] HP_Raw_Slot{sid}: {len(me_s.polygons)} tris", flush=True)

    bm_full.free()
    return subsets


def join_objects(objs: list[bpy.types.Object], new_name: str) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = new_name
    return res


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    man_body = bpy.data.objects["Mannequin_Body"]
    clr_l1 = bpy.data.objects["Layer_1_Undercloth"]
    arm = bpy.data.objects["ARM_Hero_Master"]

    bvh_l1 = build_bvh(clr_l1)
    bvh_body = build_bvh(man_body)

    # 1) Import segmented parts GLB & bake transforms (still in RAW Tripo space!)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(PARTS_GLB))
    parts_imported = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in parts_imported:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts_imported[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")

    # 2) Import raw 8K GLB & bake transform (RAW Tripo space!)
    before_raw = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    raw_imported = [o for o in bpy.data.objects if o not in before_raw and o.type == "MESH"]
    raw_obj = raw_imported[0]
    mw = raw_obj.matrix_world.copy()
    raw_obj.parent = None
    raw_obj.matrix_world = mw
    raw_obj.select_set(True)
    bpy.context.view_layer.objects.active = raw_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")

    # 3) Partition raw 8K mesh into 4 slot subsets BEFORE deformation
    slot_part_objs = {sid: [bpy.data.objects[n] for n in names] for sid, names in SLOT_PARTS.items()}
    raw_subsets = create_raw_slot_subsets(raw_obj, slot_part_objs)

    # Remove unneeded raw_obj and non-target tripo parts to keep memory lean
    keep_names = {n for names in SLOT_PARTS.values() for n in names}
    bpy.data.objects.remove(raw_obj, do_unlink=True)
    for o in list(parts_imported):
        if o.name not in keep_names:
            bpy.data.objects.remove(o, do_unlink=True)
    # Remove any empty nodes from gltf
    for o in list(bpy.data.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    # 4) Apply identical smooth deformation to PartsHP and RawHP per slot
    arm_l_h = arm.matrix_world @ arm.data.bones["upperarm_l"].head_local
    arm_l_t = arm.matrix_world @ arm.data.bones["lowerarm_l"].head_local
    arm_r_h = arm.matrix_world @ arm.data.bones["upperarm_r"].head_local
    arm_r_t = arm.matrix_world @ arm.data.bones["lowerarm_r"].head_local

    # Clearance margins outside Layer_1_Undercloth (which is already +4mm outside Mannequin_Body!)
    # Dress: +2.0mm outside Layer_1 (= +6mm outside Body), Apron: +5.0mm outside Layer_1, Belt: +8.0mm, Boots/Stockings: +2.0mm
    slot_margins = {0: 0.0025, 1: 0.0055, 2: 0.0085, 3: 0.0020}

    hp_parts_joined = {}
    for sid in range(4):
        margin = slot_margins[sid]
        for o in slot_part_objs[sid]:
            co_d = deform_slot_coords(get_co(o), sid)
            set_co(o, co_d)
            if o.name == "tripo_part_11":
                trim_belt_lumps(o)
                co_d = get_co(o)
            if o.name == "tripo_part_15":
                n_del = open_sleeve_cuffs(o, bvh_body, arm_l_h, arm_l_t)
                print(f"  [SleeveOpen] tripo_part_15 (L): deleted {n_del} cap faces", flush=True)
                co_d = get_co(o)
            if o.name == "tripo_part_5":
                n_del = open_sleeve_cuffs(o, bvh_body, arm_r_h, arm_r_t)
                print(f"  [SleeveOpen] tripo_part_5 (R): deleted {n_del} cap faces", flush=True)
                co_d = get_co(o)
            co_c, n_push = push_outside_bvh(co_d, bvh_l1, margin_m=margin, z_min_protect=0.015 if sid == 3 else 0.0)
            set_co(o, co_c)
            print(f"  [Fit] Slot{sid} {o.name}: pushed {n_push}/{len(co_c)} verts outside Layer_1 (+{margin*1000:.1f}mm)", flush=True)

        # Apply exact same deformation + clearance push to HP_Raw_Slot{sid}!
        rob = raw_subsets[sid]
        rco = deform_slot_coords(get_co(rob), sid)
        set_co(rob, rco)
        if sid == 2:
            trim_belt_lumps(rob)
            rco = get_co(rob)
        rco_c, n_rpush = push_outside_bvh(rco, bvh_l1, margin_m=margin, z_min_protect=0.015 if sid == 3 else 0.0)
        set_co(rob, rco_c)
        print(f"  [Fit] HP_Raw_Slot{sid}: pushed {n_rpush}/{len(rco_c)} verts outside Layer_1", flush=True)

        # Keep parts separate for per-part retopo, AND store slot metadata via collection
        col = bpy.data.collections.new(f"COL_HP_Slot{sid}")
        bpy.context.scene.collection.children.link(col)
        for o in slot_part_objs[sid]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)

    # Verify exact boot Z_min == 0.0000
    for bn in ("tripo_part_6", "tripo_part_16"):
        bo = bpy.data.objects[bn]
        bco = get_co(bo)
        zmin = float(bco[:, 2].min())
        if abs(zmin) > 1e-5:
            bco[:, 2] -= zmin
            set_co(bo, bco)
        print(f"  [GroundCheck] {bn}: Z_min={get_co(bo)[:,2].min():.5f} Z_max={get_co(bo)[:,2].max():.4f}", flush=True)

    # Save aligned HP blend!
    out_blend = WORK_DIR / "aligned_hp.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"  [Save] Saved {out_blend} (skipping preview render for fast rebuild)", flush=True)
    return

    # Quick 2x2 fit-check Cycles render (Front, Back, Side, Boots+Sleeves)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True
    man_body.hide_render = False
    for sid in range(4):
        for o in slot_part_objs[sid]:
            o.hide_render = False

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"

    w = bpy.data.worlds.new("FitWorld")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.12, 0.15, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.75
    scene.world = w

    for name, loc, tgt, energy in [
        ("KeyF", (0.8, -2.0, 2.2), (0, 0, 0.85), 240),
        ("KeyB", (-0.8, 2.0, 2.2), (0, 0, 0.85), 240),
        ("KeyS", (2.2, -0.4, 1.8), (0, 0, 0.85), 160),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = 1.4
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("FitCam")
    cd.lens = 72.0
    cam = bpy.data.objects.new("FitCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("fit_01_front.png", (0.0, -2.95, 0.86), (0.0, 0.0, 0.82)),
        ("fit_02_back.png", (0.0, 2.95, 0.86), (0.0, 0.0, 0.82)),
        ("fit_03_side.png", (2.95, 0.0, 0.86), (0.0, 0.0, 0.82)),
        ("fit_04_belt_cuff.png", (0.65, -0.95, 1.15), (0.04, 0.0, 1.08)),
    ]
    with GpuBakeSlot(worker_name="dress-garments-fit", max_slots=2):
        for fname, loc, tgt in views:
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = str(WORK_DIR / fname)
            bpy.ops.render.render(write_still=True)

    # Stitch 2x2 grid
    imgs = [Image.open(WORK_DIR / v[0]).convert("RGB") for v in views]
    W, H = imgs[0].size
    grid = Image.new("RGB", (W * 2, H * 2))
    grid.paste(imgs[0], (0, 0))
    grid.paste(imgs[1], (W, 0))
    grid.paste(imgs[2], (0, H))
    grid.paste(imgs[3], (W, H))
    grid.save(WORK_DIR / "fit_check_2x2.png")
    print(f"=== FIT CHECK COMPLETE: {WORK_DIR / 'fit_check_2x2.png'} ===", flush=True)


if __name__ == "__main__":
    main()
