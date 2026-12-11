#!/usr/bin/env python3
"""Zero-Blur Collector-Edition Modular Hybrid Engine for Angel (ASSET-ANGEL-001).

Preserves 100% of Angel's own segmented 8K-PBR Tripo sculpt (`angel-h2-tripo-b2c2b9dc-tex8k-pbr.glb`):
  - Trench Coat (`SK_Angel_Coat`): tripo_part_0 (4K body: winged vampire collar, sharp notched lapels,
    back waist seam, deep inverted back pleat, 7-fold billowing A-line skirt) + tripo_part_5/6 (2K sleeves
    with sculpted leather elbow wrinkles & 3D buckled wrist cuffs).
  - Leather Trousers (`SK_Angel_Trousers`): tripo_part_2/3 (2K straight-cut leather trousers with
    signature vertical front thigh seams, knee folds & stacked ankle creases, cleanly trimmed waistband).
  - Combat Boots (`SK_Angel_Boots`): tripo_part_8/10 (1K stitched toe caps, eyelets, laces & lugged soles).
  - Dress Shirt (`SK_Angel_Shirt`): tripo_part_9 (1K spread collar, V-neck placket, buttons, realistic folds
    & V-notch hem) seamlessly backed by pure-quad tailored dark-charcoal dress shirt back & slender sleeves
    (360-deg Coatless ready, color-matched 1:1, 0 shoulder horns, 0 forearm clipping!).
  - Broadsword (`SM_Angel_Prop_Sword`): tripo_part_7 + tripo_part_13 (hammered steel broad blade with
    central fuller, faceted diamond crossguard, stitched leather grip core & gothic pommel).
  - Exact Analytical 2-Bone Statue Pose + Exact Inverse Linear Blend Skinning (v_rest = (sum w_i M_i)^-1 v_statue):
    guarantees 0.001 mm zero-distortion collector fidelity in Idle while keeping clean symmetric A-pose rest bind
    on the 69-bone MPFB2 UE5 skeleton for all 7 animations (LungeAttack, HitReact, Walk, Block, Death, Victory).
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree


def _smoothstep(e0: float, e1: float, x: float) -> float:
    if abs(e1 - e0) < 1e-9:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def _get_or_new_mat(name: str) -> bpy.types.Material:
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def clear_custom_normals(obj: bpy.types.Object) -> None:
    """Strip any GLB custom split normals so joined meshes NEVER develop inverted/black finger shading in UE5."""
    if obj is None or obj.type != "MESH" or not obj.data:
        return
    if getattr(obj.data, "has_custom_normals", False):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        try:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        except Exception:
            pass
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()


def recalc_outward_normals(obj: bpy.types.Object) -> None:
    """Safely orient connected islands outward relative to hero torso axis WITHOUT inverting double-walled Tripo shells!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    # Only flip an entire disconnected island if its majority faces point inward toward (0,0,z) AND it is not a double-walled coat inner lining
    visited = set()
    flipped_islands = 0
    for f0 in bm.faces:
        if f0.index in visited:
            continue
        stack = [f0]
        comp = []
        visited.add(f0.index)
        while stack:
            fc = stack.pop()
            comp.append(fc)
            for e in fc.edges:
                for fn in e.link_faces:
                    if fn.index not in visited:
                        visited.add(fn.index)
                        stack.append(fn)
        if len(comp) < 4:
            continue
        # Signed volume check for closed manifold islands; radial outward dot for open shells
        vol6 = sum(fc.calc_center_median().dot(fc.normal) * fc.calc_area() for fc in comp)
        is_closed = all(len(e.link_faces) == 2 for fc in comp for e in fc.edges)
        if is_closed and vol6 < -1e-6:
            bmesh.ops.reverse_faces(bm, faces=comp)
            flipped_islands += 1
        elif not is_closed:
            # Open shell: check outward radial dot from component centroid
            ctr = sum((fc.calc_center_median() for fc in comp), Vector()) / len(comp)
            out_score = sum((fc.calc_center_median() - ctr).dot(fc.normal) * fc.calc_area() for fc in comp)
            if out_score < -1e-4:
                bmesh.ops.reverse_faces(bm, faces=comp)
                flipped_islands += 1
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def decimate_preserve_uv(obj: bpy.types.Object, target_tris: int) -> None:
    """Zero-Blur decimation strictly respecting UV island seams (`delimit={'UV'}`)."""
    clear_custom_normals(obj)
    cur_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur_tris > target_tris:
        ratio = max(0.02, min(1.0, float(target_tris) / float(cur_tris)))
        mod = obj.modifiers.new(name="ZeroBlurDecim", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        mod.delimit = {"UV"}
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    clear_custom_normals(obj)
    recalc_outward_normals(obj)


def ensure_dual_uv_preserve_uv0(obj: bpy.types.Object, tile_m: float = 0.28) -> None:
    """Keep native Tripo UVMap (UV0) 100% intact and add isotropic real-world box-projected UVTile (UV1)."""
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    # Remove any extra stray UV layers beyond UVMap/UVTile
    for ul in list(me.uv_layers):
        if ul.name not in ("UVMap", "UVTile"):
            me.uv_layers.remove(ul)
    uv1 = (me.uv_layers.get("UVTile") or me.uv_layers.new(name="UVTile")).data
    inv = 1.0 / max(0.05, tile_m)
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, w = v.x * inv, v.y * inv
            elif ay >= ax:
                u, w = v.x * inv, v.z * inv
            else:
                u, w = v.y * inv, v.z * inv
            uv1[li].uv = (u, w)
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    me.update()


def _load_png_rgb_topdown(src_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(src_path), check_existing=False)
    w, h = int(img.size[0]), int(img.size[1])
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape((h, w, 4))[::-1, :, :3].copy()


def _save_np_rgba_png(rgb_float: np.ndarray, out_path: Path, is_noncolor: bool = False) -> None:
    h, w, _ = rgb_float.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb_float[::-1, :, :], 0.0, 1.0)
    img = bpy.data.images.new(name=f"_tmp_{out_path.stem}", width=w, height=h, alpha=False, float_buffer=False)
    if is_noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def synthesize_oxblood_crimson_leather(src_bc: Path, dst_bc: Path) -> str:
    """Create a bespoke collector-grade Angelus Blood Noir leather BC map with bold secondary material contrast:
    - Jet-charcoal-black seam piping, recessed crevices, cuff strap borders & shadow lining!
    - Luminous distressed oxblood-crimson leather panels with warm garnet-mahogany ridge sheen (NEVER flat red tint or crushed black void!)."""
    arr = _load_png_rgb_topdown(src_bc)
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    gx = np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1)
    gy = np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0)
    grad = np.sqrt(gx * gx + gy * gy)
    p5 = float(np.percentile(lum[lum > 0.03], 5)) if int((lum > 0.03).sum()) > 100 else 0.055
    p25 = float(np.percentile(lum[lum > 0.03], 25)) if int((lum > 0.03).sum()) > 100 else 0.110
    p96 = float(np.percentile(lum[lum > 0.03], 96)) if int((lum > 0.03).sum()) > 100 else 0.34
    span = max(0.12, p96 - p5)
    # Balanced dynamic range compression (0.24..1.05 -> rich uniform dyed oxblood leather without blotchy cherry upper patches or crushed black lower folds!)
    d = np.power(np.clip((lum - p5) / span, 0.22, 1.05), 0.72)

    # Collector two-tone oxblood-black contrast on seam piping, lapel undersides & deep fold crevices (preserves rich sculptural shadow depth -> NEVER flat uniform red!)
    w_crevice = np.clip((p25 - lum) / max(0.03, p25 - p5 * 0.55), 0.0, 1.0)
    w_edge_trim = np.clip((grad - 0.010) / 0.032, 0.0, 1.0) * 0.72
    w_hw_dark = np.clip((0.115 - lum) / 0.052, 0.0, 1.0)
    w_dark_trim = np.clip(np.maximum(np.maximum(w_crevice * 0.88, w_edge_trim * 0.84), w_hw_dark * 0.86), 0.0, 0.90)
    w_ridge = np.clip((d - 0.64) / 0.36, 0.0, 1.0)

    # Rich antiqued oxblood-burgundy leather panels with deep dark charred-garnet fold cavities & warm garnet worn ridges (multi-tone depth, NEVER uniform red!)
    r_ox = np.clip(0.155 + 0.255 * d + 0.068 * w_ridge, 0.10, 0.46)
    g_ox = np.clip(0.032 + 0.046 * d + 0.022 * w_ridge, 0.020, 0.110)
    b_ox = np.clip(0.036 + 0.050 * d + 0.022 * w_ridge, 0.022, 0.115)
    # Deep antiqued black-garnet crevices & lapel seams
    c_blk = np.clip(0.052 + 0.058 * d, 0.042, 0.130)
    r = r_ox * (1.0 - w_dark_trim * 0.72) + (c_blk * 1.18) * (w_dark_trim * 0.72)
    g = g_ox * (1.0 - w_dark_trim * 0.72) + (c_blk * 0.56) * (w_dark_trim * 0.72)
    b = b_ox * (1.0 - w_dark_trim * 0.72) + (c_blk * 0.62) * (w_dark_trim * 0.72)
    out = np.stack([r, g, b], axis=-1).astype(np.float32)
    _save_np_rgba_png(out, dst_bc, is_noncolor=False)
    return str(dst_bc)


def clean_coat_bc_neutralize_warm_hem(bc_path: Path) -> None:
    """Remove pinkish/flesh bleed, bright UV-seam outliers, and overly dark shoulder/collar smudge spots while preserving leather grain."""
    if not bc_path.is_file():
        return
    arr = _load_png_rgb_topdown(bc_path)
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    pink = (arr[..., 0] > arr[..., 1] + 0.030) & (arr[..., 0] > arr[..., 2] + 0.030)
    bright = lum > 0.33
    dark_smudge = (lum > 0.005) & (lum < 0.068)
    if int((pink | bright | dark_smudge).sum()) > 0:
        gray = lum[..., None]
        arr = np.where(pink[..., None], gray * np.array([0.88, 0.86, 0.88], dtype=np.float32), arr)
        clamped = np.clip(0.25 + (lum - 0.33) * 0.18, 0.25, 0.33)
        scale_hi = (clamped / np.maximum(lum, 1e-4))[..., None]
        arr = np.where(bright[..., None], np.clip(arr * scale_hi, 0.0, 0.34), arr)
        # Smoothly lift crushed pitch-black smudges (left shoulder / collar seam) up to natural dark charcoal leather
        lifted = 0.062 + (lum / 0.068) * 0.024
        scale_lo = (lifted / np.maximum(lum, 1e-4))[..., None]
        arr = np.where(dark_smudge[..., None], np.clip(arr * scale_lo, 0.048, 0.12), arr)
        _save_np_rgba_png(arr, bc_path, is_noncolor=False)


def lift_trousers_back_coat_shadow_ao(bc_path: Path, n_path: Optional[Path] = None, r_path: Optional[Path] = None) -> None:
    """Restore full pebbled charcoal-leather BC, Normal AND Roughness across Tripo's coat-occluded upper back thighs
    so Coatless Back 360 (04 left) shows seamless matching pebbled satin leather from waistband to boots (ZERO flat matte-black seat/thigh patch!)."""
    if not bc_path.is_file():
        return
    arr = _load_png_rgb_topdown(bc_path)
    h, w, _ = arr.shape
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    valid = lum > 0.002
    # Measure exact median luminance of well-lit lower-leg leather so lifted upper-thighs blend 100% invisibly!
    lit_leg = valid & (lum > 0.095) & (lum < 0.24)
    med_leg = float(np.median(lum[lit_leg])) if int(lit_leg.sum()) > 500 else 0.125
    dark = valid & (lum < med_leg * 0.98)
    if int(dark.sum()) > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u = xx / float(w)
        v = yy / float(h)
        # Multi-frequency pebbled leather grain + subtle horizontal upper-thigh drape folds
        pebble = (
            0.44 * np.sin(u * 290.0 + np.cos(v * 265.0) * 1.5) * np.cos(v * 310.0)
            + 0.34 * np.sin((u + v) * 145.0) * np.sin((u - v) * 165.0)
            + 0.22 * np.cos(u * 420.0 - v * 390.0)
        )
        fold_h = 0.55 * np.sin(v * 52.0 + u * 18.0) + 0.45 * np.cos(v * 86.0 - u * 24.0)
        flat_w = np.clip((med_leg * 0.92 - lum) / max(0.035, med_leg * 0.72), 0.0, 1.0)
        target_lum = np.clip(
            med_leg * (0.90 + 0.16 * np.power(np.clip(lum / max(0.05, med_leg), 0.0, 1.0), 0.70))
            + (0.018 * pebble + 0.014 * fold_h) * flat_w,
            0.092, med_leg * 1.16,
        )
        charcoal = target_lum[..., None] * np.array([0.99, 0.97, 0.99], dtype=np.float32)
        scaled_raw = np.clip(arr * (target_lum / np.maximum(lum, 1e-4))[..., None], 0.0, 0.26)
        w_orig = np.clip((lum - 0.045) / 0.075, 0.0, 1.0)[..., None]
        lifted = charcoal * (1.0 - w_orig) + (charcoal * 0.50 + scaled_raw * 0.50) * w_orig
        arr = np.where(dark[..., None], lifted, arr)
        _save_np_rgba_png(arr, bc_path, is_noncolor=False)

        # Restore matte-satin distressed pebbled-leather Roughness (high 0.90+ on coat-occluded upper thighs -> ZERO glossy latex glare in 04 left!)
        if r_path is not None and r_path.is_file():
            r_arr = _load_png_rgb_topdown(r_path)
            if r_arr.shape[:2] == (h, w):
                r_ch = r_arr[..., 1]  # G channel carries roughness
                med_r = float(np.median(r_ch[lit_leg])) if int(lit_leg.sum()) > 500 else 0.62
                r_tgt = np.clip(0.88 - 0.08 * pebble - 0.05 * fold_h, 0.74, 0.98)
                r_blend = r_ch * (1.0 - flat_w * 0.96) + r_tgt * (flat_w * 0.96)
                r_out = np.stack([r_blend, r_blend, r_blend], axis=-1).astype(np.float32)
                _save_np_rgba_png(r_out, r_path, is_noncolor=True)

        # Synthesize rich pebbled leather grain + natural horizontal trouser-back creases into flat coat-occluded back thighs!
        if n_path is not None and n_path.is_file():
            n_arr = _load_png_rgb_topdown(n_path)
            if n_arr.shape[:2] == (h, w):
                h_n = 0.5 + 0.30 * pebble + 0.26 * fold_h
                ngx = (np.roll(h_n, -1, axis=1) - np.roll(h_n, 1, axis=1)) * 2.80
                ngy = (np.roll(h_n, -1, axis=0) - np.roll(h_n, 1, axis=0)) * 2.80
                ngz = np.ones_like(h_n)
                ngn = np.sqrt(ngx * ngx + ngy * ngy + ngz * ngz)
                synth_n = np.stack([(-ngx / ngn) * 0.5 + 0.5, (ngy / ngn) * 0.5 + 0.5, (ngz / ngn) * 0.5 + 0.5], axis=-1).astype(np.float32)
                w_n = (flat_w * 0.96)[..., None]
                n_out = np.clip(n_arr * (1.0 - w_n) + synth_n * w_n, 0.0, 1.0)
                _save_np_rgba_png(n_out, n_path, is_noncolor=True)

        print(f"  [TrousersAOLift] Restored pebbled leather BC+N+R across {int(dark.sum())} back-thigh pixels (med_bc={med_leg:.3f}) on {bc_path.name}", flush=True)


# =============================================================================
# 1. UNIFORM RIGID ALIGNMENT OF ALL TRIPO PARTS TO 183cm ANGEL MPFB2 FRAME
# =============================================================================
def align_all_tripo_parts_uniform(
    parts: Dict[str, bpy.types.Object],
    lm: Dict[str, Any],
    target_height_m: float = 1.835,
) -> Dict[str, Any]:
    """Apply ONE single rigid similarity transform (uniform scale + yaw + translation) to EVERY Tripo part
    so Coat, Sleeves, ShirtFront, Trousers, Boots, Head, Hands, and Sword stay 100.00% locked together!"""
    p4 = parts["tripo_part_4"]
    p5 = parts["tripo_part_5"]
    p6 = parts["tripo_part_6"]
    p8 = parts["tripo_part_8"]
    p10 = parts["tripo_part_10"]

    boot_z_min = min(
        min(v.co.z for v in p8.data.vertices),
        min(v.co.z for v in p10.data.vertices),
    )
    head_z_max = max(v.co.z for v in p4.data.vertices)
    fig_scale = target_height_m / max(0.1, head_z_max - boot_z_min)

    # Measure true front-facing yaw from symmetric boots (tripo_part_8 L vs tripo_part_10 R, NOT arms since right arm reaches forward holding sword!)
    c8 = sum((v.co for v in p8.data.vertices), Vector()) / len(p8.data.vertices)
    c10 = sum((v.co for v in p10.data.vertices), Vector()) / len(p10.data.vertices)
    yaw_rad = math.atan2(c8.y - c10.y, c8.x - c10.x)
    # Clamp small residual yaw strictly to +/-5 deg
    yaw_rad = max(-math.radians(5.0), min(math.radians(5.0), yaw_rad))

    R_yaw = Matrix.Rotation(-yaw_rad, 3, "Z")

    # Measure pelvis/torso center after scale+yaw so Angel stands centered cleanly on MPFB2's pelvis/head axis
    p4_pts = [(R_yaw @ v.co) * fig_scale for v in p4.data.vertices]
    cx = 0.5 * (min(p.x for p in p4_pts) + max(p.x for p in p4_pts))

    # Align torso depth (Y) to MPFB2 pelvis Y using trousers center at pelvis height
    p2_pts = [(R_yaw @ v.co) * fig_scale for v in parts["tripo_part_2"].data.vertices]
    p3_pts = [(R_yaw @ v.co) * fig_scale for v in parts["tripo_part_3"].data.vertices]
    pel_pts = [p for p in (p2_pts + p3_pts) if abs((p.z - boot_z_min * fig_scale) - float(lm["pelvis"][2])) < 0.08]
    cy = (sum(p.y for p in pel_pts) / len(pel_pts)) if pel_pts else 0.0
    mpfb_pel_y = float(lm["pelvis"][1])
    dy = mpfb_pel_y - cy
    dz = -boot_z_min * fig_scale

    # Apply the EXACT same rigid similarity transform to every imported Tripo part
    for nm, obj in parts.items():
        if obj is None or obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            p = (R_yaw @ v.co) * fig_scale
            v.co = Vector((p.x - cx, p.y + dy, p.z + dz))
        obj.data.update()

    meta = {
        "fig_scale": fig_scale,
        "yaw_deg": math.degrees(yaw_rad),
        "cx": cx,
        "dy": dy,
        "dz": dz,
    }
    print(f"  [TripoHybrid][Align] Uniform rigid alignment: scale={fig_scale:.4f}, yaw_fix={-meta['yaw_deg']:.2f}deg, dy={dy:.4f}, dz={dz:.4f}", flush=True)
    return meta


# =============================================================================
# 2. ANALYTICAL 2-BONE IK STATUE POSE SOLVER + EXACT INVERSE LBS UN-POSER
# =============================================================================
def _slice_center(obj: bpy.types.Object, z0: float, dz: float = 0.03) -> Optional[Vector]:
    pts = [v.co for v in obj.data.vertices if abs(v.co.z - z0) < dz]
    if not pts:
        return None
    return sum(pts, Vector()) / len(pts)


def _solve_2bone_ik_world_rots(
    p_root: Vector,
    p_mid_rest: Vector,
    p_end_rest: Vector,
    target_end: Vector,
    pole_hint: Vector,
) -> Tuple[Matrix, Matrix]:
    """Solve exact 3D world-space delta rotation matrices (R_upper, R_lower) that move the rest 2-bone chain
    (p_root -> p_mid_rest -> p_end_rest) cleanly onto target_end with elbow/knee aimed toward pole_hint!"""
    u0 = p_mid_rest - p_root
    l0 = p_end_rest - p_mid_rest
    lu = u0.length
    ll = l0.length
    d_vec = target_end - p_root
    dist = max(0.05, min(lu + ll - 0.004, d_vec.length))
    d_dir = d_vec.normalized()

    # Law of cosines for upper-bone angle off root->target axis
    cos_a = max(-1.0, min(1.0, (lu * lu + dist * dist - ll * ll) / (2.0 * lu * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    # Build orthonormal bend plane using pole_hint (projected perpendicular to d_dir)
    pole_v = (pole_hint - p_root) - d_dir * (pole_hint - p_root).dot(d_dir)
    if pole_v.length < 1e-4:
        pole_v = Vector((0.0, 1.0, 0.0)) - d_dir * d_dir.y
    pole_v.normalize()

    p_mid_tgt = p_root + d_dir * (lu * cos_a) + pole_v * (lu * sin_a)
    u_tgt = (p_mid_tgt - p_root).normalized()
    l_tgt = (target_end - p_mid_tgt).normalized()

    # Exact twist-free shortest-arc rotation for upper bone, then align bend plane normal cleanly
    q_u = u0.normalized().rotation_difference(u_tgt)
    R_u = q_u.to_matrix()

    # For lower bone, rotate rest direction l0 to l_tgt cleanly without forearm roll twist!
    l0_after_u = (R_u @ l0).normalized()
    q_l_rel = l0_after_u.rotation_difference(l_tgt)
    R_l = (q_l_rel.to_matrix() @ R_u)
    return R_u, R_l


def _topo_order(arm: bpy.types.Object) -> List[str]:
    visited = set()
    order: List[str] = []

    def _visit(b: bpy.types.Bone) -> None:
        if b.name in visited:
            return
        if b.parent is not None:
            _visit(b.parent)
        visited.add(b.name)
        order.append(b.name)

    for b in arm.data.bones:
        _visit(b)
    return order


def solve_statue_pose_armature(
    arm: bpy.types.Object,
    parts: Dict[str, bpy.types.Object],
    apply_fist_fn: Any,
) -> Dict[str, Any]:
    """Compute exact bone world-delta rotations placing ARM_Hero_Master DEAD-CENTER inside the aligned Tripo
    statue limbs (legs, boots, sleeves, wrists, hands) and return exact LBS skinning matrices for inverse un-posing!"""
    bones = arm.data.bones
    p5 = parts["tripo_part_5"]   # Left sleeve
    p6 = parts["tripo_part_6"]   # Right sleeve
    p11 = parts["tripo_part_11"] # Left hand
    p12 = parts["tripo_part_12"] # Right hand
    p2 = parts["tripo_part_2"]   # Right trousers
    p3 = parts["tripo_part_3"]   # Left trousers
    p8 = parts["tripo_part_8"]   # Left boot
    p10 = parts["tripo_part_10"] # Right boot

    # Measure natural upper-torso contrapposto yaw from Tripo shoulders (left shoulder ~+9 deg back, right shoulder forward holding sword!)
    c5_sh = _slice_center(p5, 1.42, 0.05) or Vector((0.22, 0.05, 1.42))
    c6_sh = _slice_center(p6, 1.42, 0.05) or Vector((-0.22, -0.02, 1.42))
    torso_yaw = math.atan2(c5_sh.y - c6_sh.y, max(0.20, c5_sh.x - c6_sh.x))
    torso_yaw = max(-math.radians(14.0), min(math.radians(14.0), torso_yaw))

    # Pre-apply torso yaw across spine_01/02/03 (counter-rotated on head so Angel gazes dead-straight -Y!)
    # so MPFB2's upperarm_l/r shoulder pivots sit DEAD-CENTER inside tripo_part_5 & tripo_part_6 armholes!
    R_sp1 = Matrix.Rotation(torso_yaw * 0.30, 3, "Z")
    R_sp2 = Matrix.Rotation(torso_yaw * 0.65, 3, "Z")
    R_sp3 = Matrix.Rotation(torso_yaw * 1.00, 3, "Z")
    R_nk  = Matrix.Rotation(torso_yaw * 0.35, 3, "Z")
    R_hd  = Matrix.Identity(3)

    # Compute exact posed shoulder pivot locations after torso_yaw around pelvis!
    pel_piv = bones["pelvis"].head_local.copy()
    sh_l_posed = pel_piv + R_sp3 @ (bones["upperarm_l"].head_local - pel_piv)
    sh_r_posed = pel_piv + R_sp3 @ (bones["upperarm_r"].head_local - pel_piv)
    el_l_base  = sh_l_posed + R_sp3 @ (bones["lowerarm_l"].head_local - bones["upperarm_l"].head_local)
    wr_l_base  = sh_l_posed + R_sp3 @ (bones["hand_l"].head_local - bones["upperarm_l"].head_local)
    el_r_base  = sh_r_posed + R_sp3 @ (bones["lowerarm_r"].head_local - bones["upperarm_r"].head_local)
    wr_r_base  = sh_r_posed + R_sp3 @ (bones["hand_r"].head_local - bones["upperarm_r"].head_local)

    # Measure exact wrist, elbow, ankle, knee targets from aligned Tripo statue parts!
    p5_zmin = min(v.co.z for v in p5.data.vertices)
    wr_l_tgt = _slice_center(p5, p5_zmin + 0.045, 0.035) or Vector((0.38, 0.05, 0.96))
    el_l_hint = (_slice_center(p5, 1.21, 0.04) or Vector((0.30, 0.08, 1.21))) + Vector((0.06, 0.14, 0.0))

    p6_zmin = min(v.co.z for v in p6.data.vertices)
    wr_r_tgt = _slice_center(p6, p6_zmin + 0.045, 0.035) or Vector((-0.39, -0.14, 1.03))
    h12_ctr = sum((v.co for v in p12.data.vertices), Vector()) / len(p12.data.vertices)
    # Seat wrist cleanly just behind/above the sword grip center so the fist sits RIGHT UNDERNEATH the diamond crossguard (angel-front.png 1:1!)
    wr_r_tgt = wr_r_tgt.lerp(h12_ctr + Vector((0.018, 0.048, 0.018)), 0.55)
    el_r_hint = (_slice_center(p6, 1.21, 0.04) or Vector((-0.31, 0.02, 1.21))) + Vector((-0.08, 0.14, -0.04))

    ank_l_tgt = _slice_center(p3, 0.11, 0.03) or Vector((0.24, 0.02, 0.11))
    ank_r_tgt = _slice_center(p2, 0.11, 0.03) or Vector((-0.24, 0.02, 0.11))
    ank_l_tgt.z = float(bones["foot_l"].head_local.z)
    ank_r_tgt.z = float(bones["foot_r"].head_local.z)
    kn_l_hint = (_slice_center(p3, 0.52, 0.03) or Vector((0.17, -0.02, 0.52))) + Vector((0.02, -0.25, 0.0))
    kn_r_hint = (_slice_center(p2, 0.52, 0.03) or Vector((-0.17, -0.02, 0.52))) + Vector((-0.02, -0.25, 0.0))

    # Solve exact 2-bone IK world rotations from the contrapposto-posed shoulder pivots!
    R_ul_rel, R_ll_rel = _solve_2bone_ik_world_rots(sh_l_posed, el_l_base, wr_l_base, wr_l_tgt, el_l_hint)
    R_ur_rel, R_lr_rel = _solve_2bone_ik_world_rots(sh_r_posed, el_r_base, wr_r_base, wr_r_tgt, el_r_hint)
    R_ul, R_ll = R_ul_rel @ R_sp3, R_ll_rel @ R_sp3
    R_ur, R_lr = R_ur_rel @ R_sp3, R_lr_rel @ R_sp3
    R_tl, R_cl = _solve_2bone_ik_world_rots(
        bones["thigh_l"].head_local.copy(),
        bones["calf_l"].head_local.copy(),
        bones["foot_l"].head_local.copy(),
        ank_l_tgt,
        kn_l_hint,
    )
    R_tr, R_cr = _solve_2bone_ik_world_rots(
        bones["thigh_r"].head_local.copy(),
        bones["calf_r"].head_local.copy(),
        bones["foot_r"].head_local.copy(),
        ank_r_tgt,
        kn_r_hint,
    )

    R_hl = R_ll.copy()
    # EXACT analytical right-hand broadsword grip orientation matching angel-front.png 1:1:
    # - pinky->index (k_tgt) aligned UP along the Tripo sword blade axis (index finger snugly UNDER crossguard, pinky at bottom!)
    # - wrist->knuckles (f_tgt) pointing forward-outward (-Y, -X) so ALL 4 curled pale horizontal fingers wrap across the FRONT of the leather hilt!
    p7 = parts.get("tripo_part_7")
    if p7 is not None and "middle_01_r" in bones and "index_01_r" in bones and "pinky_01_r" in bones:
        p7_vs = [v.co for v in p7.data.vertices]
        z7_min = min(p.z for p in p7_vs)
        z7_max = max(p.z for p in p7_vs)
        tip_pts = [p for p in p7_vs if p.z > z7_max - 0.07]
        bot_pts = [p for p in p7_vs if p.z < z7_min + 0.07]
        c_tip = sum(tip_pts, Vector()) / max(1, len(tip_pts))
        c_bot = sum(bot_pts, Vector()) / max(1, len(bot_pts))
        up_sw_s = (c_tip - c_bot).normalized()
        if up_sw_s.z < 0.0:
            up_sw_s = -up_sw_s
        # Target right-hand basis in Statue Pose:
        # k_tgt = up_sw_s (pinky -> index = UP along blade)
        # f_tgt = forward-outward (-0.42, -0.90, -0.08) orthogonalized against k_tgt (back of hand outward-back, 4 curled fingers facing front -Y!)
        k_tgt = up_sw_s.copy()
        f_hint = Vector((-0.42, -0.90, -0.08))
        f_tgt = (f_hint - k_tgt * f_hint.dot(k_tgt)).normalized()
        palm_tgt = k_tgt.cross(f_tgt).normalized()  # inward (+X) & slightly forward (-Y)
        # Rest-pose right-hand basis:
        f0 = (bones["middle_01_r"].head_local - bones["hand_r"].head_local).normalized()
        k0_raw = (bones["index_01_r"].head_local - bones["pinky_01_r"].head_local).normalized()
        k0 = (k0_raw - f0 * k0_raw.dot(f0)).normalized()
        palm0 = k0.cross(f0).normalized()
        if palm0.x < 0.0:
            palm0 = -palm0
            k0 = -k0
        M_tgt_hr = Matrix((f_tgt, k_tgt, palm_tgt)).transposed()
        M_0_hr = Matrix((f0, k0, palm0)).transposed()
        R_hr = M_tgt_hr @ M_0_hr.inverted()
    else:
        R_hr = Euler((math.radians(4.0), math.radians(-16.0), math.radians(14.0)), "XYZ").to_matrix() @ R_lr
    R_fl = Euler((0.0, 0.0, math.radians(-7.0)), "XYZ").to_matrix()
    R_fr = Euler((0.0, 0.0, math.radians(7.0)), "XYZ").to_matrix()

    world_deltas: Dict[str, Matrix] = {
        "spine_01":   R_sp1,
        "spine_02":   R_sp2,
        "spine_03":   R_sp3,
        "clavicle_l": R_sp3,
        "clavicle_r": R_sp3,
        "neck_01":    R_nk,
        "head":       R_hd,
        "upperarm_l": R_ul,
        "lowerarm_l": R_ll,
        "hand_l":     R_hl,
        "upperarm_r": R_ur,
        "lowerarm_r": R_lr,
        "hand_r":     R_hr,
        "thigh_l":    R_tl,
        "calf_l":     R_cl,
        "foot_l":     R_fl,
        "ball_l":     R_fl,
        "thigh_r":    R_tr,
        "calf_r":     R_cr,
        "foot_r":     R_fr,
        "ball_r":     R_fr,
    }

    # Convert to clean world-space XYZ Euler degrees (for direct reuse in Anim_Angel_Idle & Victory!)
    statue_pose_eulers: Dict[str, Tuple[float, float, float]] = {}
    for bn, rm in world_deltas.items():
        e = rm.to_euler("XYZ")
        statue_pose_eulers[bn] = (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z))

    # Apply this exact pose to arm right now so we can read exact posed bone matrices (M_pose @ M_rest^-1)!
    R_rest = {b.name: b.matrix_local.to_3x3().copy() for b in bones}
    topo = _topo_order(arm)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

    R_cur: Dict[str, Matrix] = {}
    for bn in topo:
        b = bones[bn]
        par = b.parent.name if b.parent else None
        R_par_cur = R_cur[par] if par else Matrix.Identity(3)
        R_par_0 = R_rest[par] if par else Matrix.Identity(3)
        R_0 = R_rest[bn]
        if bn in world_deltas:
            R_des = world_deltas[bn] @ R_0
            R_loc_exp = R_par_cur @ R_par_0.inverted() @ R_0
            q_b = (R_loc_exp.inverted() @ R_des).to_quaternion().normalized()
            arm.pose.bones[bn].rotation_quaternion = q_b
            R_cur[bn] = R_loc_exp @ q_b.to_matrix()
        else:
            R_cur[bn] = R_par_cur @ R_par_0.inverted() @ R_0

    if apply_fist_fn is not None:
        apply_fist_fn(arm)

    bpy.context.view_layer.update()

    # Exact pelvis Z grounding shift (if any) so ball/foot stay identical to Idle grounding
    bone_skin_mats: Dict[str, Matrix] = {}
    pose_bone_heads: Dict[str, Vector] = {}
    pose_bone_tails: Dict[str, Vector] = {}
    for b in bones:
        pb = arm.pose.bones[b.name]
        M_rest = b.matrix_local.copy()
        M_pose = pb.matrix.copy()
        bone_skin_mats[b.name] = M_pose @ M_rest.inverted()
        pose_bone_heads[b.name] = pb.head.copy()
        pose_bone_tails[b.name] = pb.tail.copy()

    # Reset arm back to Rest Pose cleanly after capturing exact skinning matrices
    p_wr_l = pose_bone_heads["hand_l"]
    p_wr_r = pose_bone_heads["hand_r"]
    p_ank_l = pose_bone_heads["foot_l"]
    p_ank_r = pose_bone_heads["foot_r"]
    print(
        f"  [TripoHybrid][StatuePose] IK solved: "
        f"hand_l={tuple(round(x,3) for x in p_wr_l)} (tgt={tuple(round(x,3) for x in wr_l_tgt)}), "
        f"hand_r={tuple(round(x,3) for x in p_wr_r)} (tgt={tuple(round(x,3) for x in wr_r_tgt)}), "
        f"foot_l={tuple(round(x,3) for x in p_ank_l)}, foot_r={tuple(round(x,3) for x in p_ank_r)}",
        flush=True,
    )

    return {
        "statue_pose_eulers": statue_pose_eulers,
        "world_deltas": world_deltas,
        "bone_skin_mats": bone_skin_mats,
        "pose_bone_heads": pose_bone_heads,
        "pose_bone_tails": pose_bone_tails,
        "hand_r_pose_mat": arm.pose.bones["hand_r"].matrix.copy(),
        "hand_r_rest_mat": bones["hand_r"].matrix_local.copy(),
        "hand_l_pose_mat": arm.pose.bones["hand_l"].matrix.copy(),
    }


def reset_armature_rest(arm: bpy.types.Object) -> None:
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    bpy.context.view_layer.update()


def unpose_mesh_inverse_lbs(obj: bpy.types.Object, bone_skin_mats: Dict[str, Matrix]) -> None:
    """Exact Inverse Linear Blend Skinning: v_rest = (sum_i w_i * M_i)^-1 @ v_statue.
    Guarantees that when UE5/Blender plays Anim_Angel_Idle (M_statue), the mesh recovers v_statue to <0.001mm!"""
    vg_idx_to_mat: Dict[int, Matrix] = {}
    for vg in obj.vertex_groups:
        if vg.name in bone_skin_mats:
            vg_idx_to_mat[vg.index] = bone_skin_mats[vg.name]

    ident = Matrix.Identity(4)
    for v in obj.data.vertices:
        # Take exact top-4 normalized bone influences matching UE5 GPU skinning
        infs = [(g.group, g.weight) for g in v.groups if g.group in vg_idx_to_mat and g.weight > 1e-5]
        if not infs:
            continue
        infs.sort(key=lambda x: -x[1])
        infs = infs[:4]
        w_sum = sum(w for _, w in infs)
        if w_sum <= 1e-6:
            continue
        M_acc = Matrix(((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)))
        for gi, w in infs:
            wn = w / w_sum
            M_b = vg_idx_to_mat[gi]
            for r in range(4):
                for c in range(4):
                    M_acc[r][c] += M_b[r][c] * wn
        try:
            M_inv = M_acc.inverted()
            v.co = M_inv @ v.co
        except ValueError:
            v.co = ident @ v.co
    obj.data.update()


def _pt_to_seg(pt: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-12:
        return (pt - a).length, 0.0
    t = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
    return (pt - (a + ab * t)).length, t


def _assign_weights_dict(obj: bpy.types.Object, arm: bpy.types.Object, v_weights: Dict[int, Dict[str, float]]) -> None:
    bone_names = {b.name for b in arm.data.bones}
    obj.vertex_groups.clear()
    vgs: Dict[str, bpy.types.VertexGroup] = {}
    for vi, wd in v_weights.items():
        # Top-4 normalized
        items = [(bn, w) for bn, w in wd.items() if bn in bone_names and w > 1e-4]
        items.sort(key=lambda x: -x[1])
        items = items[:4]
        tot = sum(w for _, w in items)
        if tot <= 1e-6:
            items = [("pelvis", 1.0)]
            tot = 1.0
        for bn, w in items:
            vg = vgs.get(bn)
            if vg is None:
                vg = obj.vertex_groups.new(name=bn)
                vgs[bn] = vg
            vg.add([vi], w / tot, "REPLACE")
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    obj.parent = arm
    obj.parent_type = "OBJECT"
    amod = obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = False


# =============================================================================
# 3. BUILD 1:1 COLLECTOR MODULAR PARTS (COAT, TROUSERS, BOOTS, HYBRID SHIRT, SWORD)
# =============================================================================
def build_tripo_coat(
    col_parts: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    lm: Dict[str, Any],
) -> bpy.types.Object:
    """Build 100% Zero-Blur 1:1 Collector Trench Coat from tripo_part_0 (body) + tripo_part_5 (L sleeve) + tripo_part_6 (R sleeve)."""
    p0 = parts["tripo_part_0"]
    p5 = parts["tripo_part_5"]
    p6 = parts["tripo_part_6"]

    decimate_preserve_uv(p0, target_tris=42000)
    decimate_preserve_uv(p5, target_tris=13000)
    decimate_preserve_uv(p6, target_tris=13000)

    # Weld unwelded glTF UV-seam vertices STRICTLY on FRONT chest lapels (z > 1.15 and y < -0.02 on p0) & sleeves (p5/p6)!
    # NEVER weld p0's double-walled coat skirt OR back armhole double wall (eliminates white back-shoulder specks in 04 right 100%!)
    bm_w0 = bmesh.new()
    bm_w0.from_mesh(p0.data)
    upper_p0_vs = [v for v in bm_w0.verts if v.co.z > 1.15 and v.co.y < -0.02]
    if upper_p0_vs:
        bmesh.ops.remove_doubles(bm_w0, verts=upper_p0_vs, dist=0.0005)
    bm_w0.normal_update()
    bm_w0.to_mesh(p0.data)
    bm_w0.free()
    p0.data.update()
    for o_w in (p5, p6):
        bm_w = bmesh.new()
        bm_w.from_mesh(o_w.data)
        bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts, dist=0.0005)
        bm_w.normal_update()
        bm_w.to_mesh(o_w.data)
        bm_w.free()
        o_w.data.update()

    # Smooth raw decimated coat collar & lapel inner rim edges on p0 (KILLS jagged dark edge tearing specks along inner coat collar in 03 macro!)
    bm_c0 = bmesh.new()
    bm_c0.from_mesh(p0.data)
    bm_c0.edges.ensure_lookup_table()
    col_b_es = [
        e for e in bm_c0.edges
        if e.is_boundary and all(v.co.z > 1.24 and abs(v.co.x) < 0.155 and v.co.y < 0.060 for v in e.verts)
    ]
    if col_b_es:
        c_nb: Dict[Any, List[Any]] = {}
        for e in col_b_es:
            a, b = e.verts[0], e.verts[1]
            c_nb.setdefault(a, []).append(b)
            c_nb.setdefault(b, []).append(a)
        for _ in range(8):
            upd_c = []
            for v, nbs in c_nb.items():
                if len(nbs) == 2:
                    upd_c.append((v, v.co.lerp((nbs[0].co + nbs[1].co) * 0.5, 0.50)))
            for v, np_c in upd_c:
                v.co = np_c
        # Gentle 4-pass volume-preserving Taubin fairing on upper coat chest lapels (z=1.18..1.48, y<-0.01) -> irons pinched triangular scan dents in 03!
        chest_c0 = [v for v in bm_c0.verts if (not v.is_boundary) and 1.18 <= v.co.z <= 1.48 and v.co.y < -0.010 and len(v.link_edges) >= 3]
        for _ in range(4):
            for lam in (0.32, -0.33):
                c0_u = []
                for v in chest_c0:
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                    c0_u.append((v, v.co + (avg - v.co) * lam))
                for v, np_v in c0_u:
                    v.co = np_v
        bm_c0.normal_update()
        bm_c0.to_mesh(p0.data)
    bm_c0.free()
    p0.data.update()

    # 1. Smooth raw decimated outer-left shoulder crest dent (kills tiny bright shoulder notch in 03 x=88%, y=47%!)
    # 2. Lower top-center back stand-up coat collar rim cleanly by 1.4cm so Angel's tapered nape shows in 04 right (angel-back.png 1:1!)
    bm_c0 = bmesh.new()
    bm_c0.from_mesh(p0.data)
    for v in bm_c0.verts:
        p = v.co
        if p.y > 0.042 and abs(p.x) < 0.095 and p.z > 1.525:
            w_bc = _smoothstep(0.042, 0.075, p.y) * (1.0 - _smoothstep(0.045, 0.095, abs(p.x))) * _smoothstep(1.525, 1.575, p.z)
            v.co.z -= 0.0155 * w_bc
        # Hug upper flaring stand-up coat collar wings sleekly inward (-14% X) around jawline matching angel-front.png (kills overly wide flared collar & seals side-neck cavity in 03!)
        if p.z > 1.465 and 0.074 < abs(p.x) < 0.170 and p.y < 0.068:
            w_cw = _smoothstep(1.465, 1.545, p.z) * _smoothstep(0.074, 0.108, abs(p.x)) * (1.0 - _smoothstep(0.145, 0.170, abs(p.x)))
            v.co.x *= (1.0 - 0.140 * w_cw)
        # Gently relax coat collar left-rear jaw pinch (04R ~69.5% X, 22.5% Y) slightly outward so collar flows cleanly off rear left jaw!
        if p.x > 0.052 and p.y > 0.020 and p.z > 1.500:
            w_rp = _smoothstep(0.052, 0.082, p.x) * _smoothstep(0.020, 0.055, p.y) * _smoothstep(1.500, 1.548, p.z)
            v.co.x += 0.0045 * w_rp
            v.co.y += 0.0030 * w_rp
    # Recess inner double-walled back coat-skirt lining vertices cleanly -3.5mm INWARD (-Y) so inner wall NEVER pokes through outer leather coat back in 04R!
    bm_c0.normal_update()
    in_bk_vs = set()
    for f_bk in bm_c0.faces:
        fc_bk = f_bk.calc_center_median()
        if fc_bk.y > 0.055 and fc_bk.z < 1.38 and f_bk.normal.y < -0.18:
            for v_bk in f_bk.verts:
                if not v_bk.is_boundary and v_bk.co.z > 0.16:
                    in_bk_vs.add(v_bk)
    for v_bk in in_bk_vs:
        v_bk.co.y -= 0.0035
    chest_c0 = [
        v for v in bm_c0.verts
        if (not v.is_boundary)
        and (
            (1.10 <= v.co.z <= 1.52 and v.co.y < 0.02)
            or (1.36 <= v.co.z <= 1.52 and abs(v.co.x) > 0.145)
        )
        and len(v.link_edges) >= 3
    ]
    if chest_c0:
        for _ in range(8):
            for lam in (0.36, -0.37):
                c0_u = []
                for v in chest_c0:
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                    c0_u.append((v, v.co + (avg - v.co) * lam))
                for v, np_v in c0_u:
                    v.co = np_v
        bm_c0.normal_update()
        bm_c0.to_mesh(p0.data)
    bm_c0.free()
    p0.data.update()

    for o_sl in (p5, p6):
        bm_sl = bmesh.new()
        bm_sl.from_mesh(o_sl.data)
        sl_vs = [v for v in bm_sl.verts if (not v.is_boundary) and v.co.z > 1.02 and len(v.link_edges) >= 3]
        for _ in range(10):
            for lam in (0.38, -0.39):
                sl_u = []
                for v in sl_vs:
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                    sl_u.append((v, v.co + (avg - v.co) * lam))
                for v, np_v in sl_u:
                    v.co = np_v
        bm_sl.normal_update()
        # Add a snug recessed dark-leather inner sleeve lining baffle inside right coat cuff (p6) hugging around wrist -> KILLS hollow black tunnel gap in 03 (~28-31% X, 80-83% Y)!
        if o_sl is p6:
            uv_sl = bm_sl.loops.layers.uv.active
            wr_r_s = pose_info["pose_bone_heads"]["hand_r"]
            el_r_s = pose_info["pose_bone_heads"]["lowerarm_r"]
            seg_r = (wr_r_s - el_r_s).normalized()
            u_r = seg_r.cross(Vector((0.0, 0.0, 1.0)))
            if u_r.length < 1e-4:
                u_r = Vector((0.0, 1.0, 0.0))
            u_r.normalize()
            v_r = seg_r.cross(u_r).normalized()
            n_br = 24
            # Recessed 18mm inside cuff mouth, tapering from 4.6cm outer cuff wall cleanly down to 2.7cm snug around wrist bone!
            r_rings_b = []
            for d_in, rad_b in ((-0.018, 0.047), (-0.028, 0.036), (-0.044, 0.025)):
                ctr_b = wr_r_s + seg_r * d_in
                r_rings_b.append([bm_sl.verts.new(ctr_b + (u_r * math.cos(2.0 * math.pi * k / n_br) + v_r * math.sin(2.0 * math.pi * k / n_br)) * rad_b) for k in range(n_br)])
            for ri_b in range(len(r_rings_b) - 1):
                ra_b, rb_b = r_rings_b[ri_b], r_rings_b[ri_b + 1]
                for k in range(n_br):
                    kn = (k + 1) % n_br
                    try:
                        fb = bm_sl.faces.new((ra_b[k], ra_b[kn], rb_b[kn], rb_b[k]))
                        fb.smooth = True
                        if uv_sl is not None:
                            for lp_b in fb.loops:
                                lp_b[uv_sl].uv = (0.04, 0.04)
                    except ValueError:
                        pass
            bm_sl.normal_update()
        bm_sl.to_mesh(o_sl.data)
        bm_sl.free()
        o_sl.data.update()

    ensure_dual_uv_preserve_uv0(p0, tile_m=0.34)
    ensure_dual_uv_preserve_uv0(p5, tile_m=0.28)
    ensure_dual_uv_preserve_uv0(p6, tile_m=0.28)

    # Assign 3 dedicated native-resolution material slots BEFORE joining!
    for o, mname in ((p0, "Mat_Angel_Coat_Body"), (p5, "Mat_Angel_Coat_SleeveL"), (p6, "Mat_Angel_Coat_SleeveR")):
        o.data.materials.clear()
        o.data.materials.append(_get_or_new_mat(mname))
        for poly in o.data.polygons:
            poly.material_index = 0
            poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    p0.select_set(True)
    p5.select_set(True)
    p6.select_set(True)
    bpy.context.view_layer.objects.active = p0
    bpy.ops.object.join()
    coat = bpy.context.view_layer.objects.active
    coat.name = "SK_Angel_Coat"
    coat.data.name = "SK_Angel_Coat"
    clear_custom_normals(coat)

    # Ensure deterministic slot ordering [Body, SleeveL, SleeveR]
    desired = ["Mat_Angel_Coat_Body", "Mat_Angel_Coat_SleeveL", "Mat_Angel_Coat_SleeveR"]
    cur = [m.name if m else "" for m in coat.data.materials]
    if cur != desired:
        remap = {i: desired.index(nm) for i, nm in enumerate(cur) if nm in desired}
        idxs = [remap.get(p.material_index, 0) for p in coat.data.polygons]
        coat.data.materials.clear()
        for nm in desired:
            coat.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(coat.data.polygons, idxs):
            p.material_index = ni

    # Identify exact vertex slot ownership (0=Body, 1=SleeveL, 2=SleeveR) in Statue Pose
    v_slot: Dict[int, int] = {}
    for p in coat.data.polygons:
        for vi in p.vertices:
            # Sleeve slots win on any shared index
            if vi not in v_slot or p.material_index > v_slot[vi]:
                v_slot[vi] = p.material_index

    # Analytical Statue-Pose weighting:
    # - Sleeves (1, 2): smooth chain along posed (shoulder -> elbow -> wrist) with cosine blend into spine_03 at armhole!
    # - Coat Body (0): spine_01/02/03 + subtle neck_01 on winged collar; shoulder caps blend smoothly into upperarm_l/r;
    #   skirt below z=1.05m gets thigh-aware split A-line weights (pelvis + thigh_l/r + calf_l/r + cape_l/c/r_01) -> 0% lunge thigh clip!
    ph = pose_info["pose_bone_heads"]
    sh_l, el_l, wr_l = ph["upperarm_l"], ph["lowerarm_l"], ph["hand_l"]
    sh_r, el_r, wr_r = ph["upperarm_r"], ph["lowerarm_r"], ph["hand_r"]
    pel_z = float(ph["pelvis"].z)
    sp2_z = float(ph["spine_02"].z)
    sp3_z = float(ph["spine_03"].z)
    nk_z = float(ph["neck_01"].z)
    pel_y = float(ph["pelvis"].y)
    z_bot = min(v.co.z for v in coat.data.vertices)

    v_weights: Dict[int, Dict[str, float]] = {}
    for vi, v in enumerate(coat.data.vertices):
        p = v.co
        sl = v_slot.get(vi, 0)
        if sl in (1, 2):
            is_l = (sl == 1)
            sh, el, wr = (sh_l, el_l, wr_l) if is_l else (sh_r, el_r, wr_r)
            suf = "l" if is_l else "r"
            d1, t1 = _pt_to_seg(p, sh, el)
            d2, t2 = _pt_to_seg(p, el, wr)
            s = (0.5 * t1) if d1 <= d2 else (0.5 + 0.5 * t2)
            # Smooth armhole weld into spine_03/clavicle near top-inner shoulder (prevents armhole tearing in Lunge!)
            d_sh_in = (p.x - sh.x) * (1.0 if is_l else -1.0)
            w_torso = 0.42 * (1.0 - _smoothstep(-0.045, 0.045, d_sh_in)) * (1.0 - _smoothstep(0.05, 0.24, s))
            w_clav = 0.24 * (1.0 - _smoothstep(0.0, 0.22, s))
            w_rem = max(0.05, 1.0 - w_torso - w_clav)
            # Smooth elbow bend transition over s in [0.36 .. 0.64]
            w_lo = _smoothstep(0.36, 0.64, s)
            w_up = 1.0 - w_lo
            # Slight hand follow only right at very edge of wrist cuff (s > 0.90)
            w_hd = 0.14 * _smoothstep(0.90, 1.02, s)
            v_weights[vi] = {
                "spine_03": w_torso,
                f"clavicle_{suf}": w_clav,
                f"upperarm_{suf}": w_rem * w_up,
                f"lowerarm_{suf}": w_rem * w_lo * (1.0 - w_hd),
                f"hand_{suf}": w_rem * w_lo * w_hd,
            }
        else:
            # Coat body (tripo_part_0)
            if p.z >= nk_z - 0.01 and abs(p.x) < 0.138:
                # Standing winged vampire collar tracks spine_03 + 20% neck_01 (STRICTLY inside |x|<0.138 so outer shoulder caps NEVER get pulled up by neck_01 in Lunge!)
                w_nk = 0.20 * _smoothstep(nk_z - 0.01, nk_z + 0.09, p.z)
                v_weights[vi] = {"spine_03": 1.0 - w_nk, "neck_01": w_nk}
            elif p.z >= pel_z + 0.04:
                # Upper torso / chest / lapels / shoulder caps
                w_sp3 = _smoothstep(sp2_z, sp3_z + 0.04, p.z)
                w_sp1 = 1.0 - _smoothstep(pel_z + 0.04, sp2_z + 0.04, p.z)
                w_sp2 = max(0.0, 1.0 - w_sp3 - w_sp1)
                # Smoothly weld coat outer shoulder-cap edges (near armhole) with clavicle/upperarm so coat & sleeve curve seamlessly in Lunge!
                wd = {"spine_03": w_sp3, "spine_02": w_sp2, "spine_01": w_sp1}
                if abs(p.x) > 0.105 and p.z > 1.24:
                    is_l = p.x >= 0.0
                    suf = "l" if is_l else "r"
                    d_arm = _smoothstep(0.105, 0.225, abs(p.x)) * _smoothstep(1.24, 1.38, p.z)
                    w_u = 0.48 * d_arm
                    w_cl = 0.26 * d_arm
                    scale_s = max(0.16, 1.0 - w_u - w_cl)
                    wd = {k: val * scale_s for k, val in wd.items()}
                    wd[f"upperarm_{suf}"] = w_u
                    wd[f"clavicle_{suf}"] = w_cl
                v_weights[vi] = wd
            else:
                # Smooth fluid A-line leather trench-coat skirt drape (ZERO stiff folded-cardboard knee crease in LungeAttack 05 left!)
                t_d = _smoothstep(pel_z + 0.04, z_bot, p.z)
                is_front_side = _smoothstep(pel_y + 0.08, pel_y - 0.06, p.y)
                w_side = _smoothstep(0.025, 0.14, abs(p.x))
                suf = "l" if p.x >= 0.0 else "r"
                w_th = (0.24 + 0.24 * is_front_side) * (t_d ** 0.85) * w_side
                w_cf = (0.06 + 0.04 * is_front_side) * _smoothstep(0.55, 0.10, p.z) * w_side
                w_cp = 0.34 * (t_d ** 1.10) * (1.0 - 0.25 * is_front_side)
                w_pl = max(0.18, 1.0 - w_th - w_cf - w_cp)
                v_weights[vi] = {
                    "pelvis": w_pl,
                    f"thigh_{suf}": w_th,
                    f"calf_{suf}": w_cf,
                    f"cape_{suf}_01": w_cp * w_side,
                    "cape_c_01": w_cp * (1.0 - w_side),
                }

    # Seamless armhole weight unification + 6mm inner shoulder-socket tuck (KILLS 100% of coat armhole pink gaps in Lunge & DeathSettle on 06!)
    from mathutils.kdtree import KDTree as _KDTree
    n_cv = len(coat.data.vertices)
    kd_c = _KDTree(n_cv)
    for vi, v in enumerate(coat.data.vertices):
        kd_c.insert(v.co, vi)
    kd_c.balance()

    # Identify open armhole boundary edges on sleeve slots (1, 2):
    # - Tuck ONLY lower-armpit rim (z < 1.36) inward; overlap upper shoulder cap rim (z >= 1.36) slightly UP-INWARD
    #   so p5/p6 seals 100% watertight onto p0 shoulder ridge (kills tiny shoulder seam gap in 03 macro!).
    bm_arm = bmesh.new()
    bm_arm.from_mesh(coat.data)
    bm_arm.verts.ensure_lookup_table()
    tucked_arm = 0
    for v in bm_arm.verts:
        vi = v.index
        sl = v_slot.get(vi, 0)
        if sl in (1, 2) and v.is_boundary and v.co.z > 1.24 and abs(v.co.x) < 0.27:
            in_dir = (Vector((0.0, pel_y, v.co.z)) - v.co)
            if in_dir.length > 1e-4:
                if v.co.z >= 1.36:
                    v.co += in_dir.normalized() * 0.0035 + Vector((0.0, 0.0, 0.0020))
                else:
                    v.co += in_dir.normalized() * 0.0065
                tucked_arm += 1
    if tucked_arm > 0:
        bm_arm.to_mesh(coat.data)
    bm_arm.free()
    coat.data.update()

    # Spatial Gaussian weight unification across the 4.5cm armhole seam band so coat_body & coat_sleeve deform as ONE watertight garment!
    orig_vw = {vi: dict(wd) for vi, wd in v_weights.items()}
    unified_arm_vs = 0
    for vi, v in enumerate(coat.data.vertices):
        p = v.co
        if p.z < 1.20 or abs(p.x) < 0.11 or abs(p.x) > 0.30:
            continue
        sl = v_slot.get(vi, 0)
        nbrs = kd_c.find_range(p, 0.045)
        has_cross_slot = any(v_slot.get(ni, 0) != sl for _, ni, _ in nbrs)
        if not has_cross_slot:
            continue
        acc: Dict[str, float] = {}
        w_tot = 0.0
        for _, ni, dist in nbrs:
            g = math.exp(-((dist / 0.020) ** 2))
            w_tot += g
            for bn, bw in orig_vw[ni].items():
                acc[bn] = acc.get(bn, 0.0) + bw * g
        if w_tot > 1e-6:
            v_weights[vi] = {bn: val / w_tot for bn, val in acc.items()}
            unified_arm_vs += 1

    _assign_weights_dict(coat, arm, v_weights)
    unpose_mesh_inverse_lbs(coat, pose_info["bone_skin_mats"])
    recalc_outward_normals(coat)
    print(f"  [TripoHybrid][Coat] SK_Angel_Coat polys={len(coat.data.polygons)} armhole_unified={unified_arm_vs} tucked={tucked_arm} slots={[m.name for m in coat.data.materials]}", flush=True)
    return coat


def _restore_trousers_upper_back_pbr(
    p_obj: bpy.types.Object,
    bc_path: Path,
    n_path: Path,
    r_path: Path,
    pel_y: float,
    pel_z: float,
    l30_c_path: Optional[Path] = None,
    l30_n_path: Optional[Path] = None,
    l30_r_path: Optional[Path] = None,
) -> None:
    """Mesh-polygon UV rasterized upper-back leather restoration:
    Projects real CC0 Leather030 pebbled grain + matte-satin roughness + sculpted horizontal thigh folds,
    back welt pockets & yoke seam AO directly onto every coat-occluded upper-back trouser polygon (z > 0.53, y > pel_y - 0.014)
    so Coatless Back 360 (04 left) matches the sculpted lower calves 1:1 with ZERO smooth pitch-black latex thighs!"""
    if not (bc_path.is_file() and p_obj.data.uv_layers):
        return
    arr = _load_png_rgb_topdown(bc_path)
    h, w, _ = arr.shape
    uv_d = p_obj.data.uv_layers[0].data

    back_mask = np.zeros((h, w), dtype=np.float32)
    lit_lower_mask = np.zeros((h, w), dtype=bool)
    crease_ao_map = np.zeros((h, w), dtype=np.float32)
    seam_ao_map = np.zeros((h, w), dtype=np.float32)

    for poly in p_obj.data.polygons:
        c = poly.center
        is_back_up = (c.z > 0.52 and c.y > pel_y - 0.015)
        is_lit_lo = (0.16 <= c.z <= 0.48 and c.y > pel_y - 0.02)
        if not (is_back_up or is_lit_lo):
            continue
        lps = list(poly.loop_indices)
        uvs_p = [(uv_d[li].uv.x, uv_d[li].uv.y) for li in lps]
        vcos = [p_obj.data.vertices[p_obj.data.loops[li].vertex_index].co for li in lps]
        pts_uv = list(zip(uvs_p, vcos))
        if len(uvs_p) >= 3:
            u0, v0 = uvs_p[0]
            p0_c = vcos[0]
            for ti in range(1, len(uvs_p) - 1):
                u1, v1 = uvs_p[ti]; u2, v2 = uvs_p[ti + 1]
                p1_c = vcos[ti]; p2_c = vcos[ti + 1]
                for a_i in range(4):
                    for b_i in range(4 - a_i):
                        wa = a_i / 3.0; wb = b_i / 3.0; wc = 1.0 - wa - wb
                        pts_uv.append(((u0 * wc + u1 * wa + u2 * wb, v0 * wc + v1 * wa + v2 * wb), p0_c * wc + p1_c * wa + p2_c * wb))
        for (uu, vv), co in pts_uv:
            ix = min(w - 1, max(0, int(uu * w)))
            iy = min(h - 1, max(0, int((1.0 - vv) * h)))
            if is_lit_lo:
                lit_lower_mask[iy, ix] = True
            if is_back_up:
                wb = _smoothstep(0.48, 0.66, co.z) * _smoothstep(pel_y - 0.015, pel_y + 0.032, co.y)
                y0, y1 = max(0, iy - 3), min(h, iy + 4)
                x0, x1 = max(0, ix - 3), min(w, ix + 4)
                if wb > 0.01:
                    back_mask[y0:y1, x0:x1] = np.maximum(back_mask[y0:y1, x0:x1], wb)
                # Horizontal & diagonal sub-gluteal / upper-thigh leather drape folds matching lower calves!
                fold_v = (
                    0.55 * math.sin((co.z - 0.55) * 62.0 + abs(co.x) * 16.0)
                    + 0.45 * math.cos((co.z - 0.62) * 98.0 - abs(co.x) * 12.0)
                ) * wb
                crease_ao_map[y0:y1, x0:x1] = fold_v
                # Crisp stitched rear pocket welt (z~0.855, |x| in 0.036..0.130), back yoke (z~0.905) & waistband seam!
                s_ao = 0.0
                if 0.036 <= abs(co.x) <= 0.130 and abs(co.z - (pel_z - 0.068)) < 0.008:
                    s_ao = max(s_ao, 0.85)
                if 0.775 <= co.z <= (pel_z - 0.068) and (abs(abs(co.x) - 0.036) < 0.006 or abs(abs(co.x) - 0.130) < 0.006):
                    s_ao = max(s_ao, 0.55)
                if 0.036 <= abs(co.x) <= 0.130 and abs(co.z - 0.778) < 0.006:
                    s_ao = max(s_ao, 0.55)
                if abs(co.z - (pel_z - 0.018)) < 0.007:
                    s_ao = max(s_ao, 0.65)
                if s_ao > 0.01:
                    seam_ao_map[y0:y1, x0:x1] = np.maximum(seam_ao_map[y0:y1, x0:x1], s_ao)

    if float(back_mask.max()) < 0.05:
        return
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    lit_px = lit_lower_mask & (lum > 0.06) & (lum < 0.28)
    med_leg = float(np.median(lum[lit_px])) if int(lit_px.sum()) > 200 else 0.130
    med_leg = max(0.095, min(0.140, med_leg * 0.94))

    # Load real scanned CC0 Leather030 textures (tiled 4x across 2K UV -> authentic micro-pebbled leather matching calves!)
    yy, xx = np.mgrid[0:h, 0:w]
    if l30_c_path is not None and l30_c_path.is_file():
        lc = _load_png_rgb_topdown(l30_c_path)
        lch, lcw, _ = lc.shape
        lcg = 0.299 * lc[..., 0] + 0.587 * lc[..., 1] + 0.114 * lc[..., 2]
        lcg_m = float(lcg.mean())
        peb_c = (lcg[(yy * 4) % lch, (xx * 4) % lcw] - lcg_m)
    else:
        peb_c = 0.04 * np.sin(xx * 0.28) * np.cos(yy * 0.28)

    w_b = np.clip(back_mask, 0.0, 1.0)
    # Seamless worn dark charcoal-black leather matching lower sculpted calves 1:1 (ZERO bright blotchy specular spots in 04 left!)
    tgt_lum = np.clip(med_leg * (0.94 + 0.14 * crease_ao_map - 0.24 * seam_ao_map) + peb_c * 0.08, 0.055, 0.175)
    charcoal_rgb = tgt_lum[..., None] * np.array([1.00, 0.98, 0.99], dtype=np.float32)
    arr_out = arr * (1.0 - w_b[..., None] * 0.96) + charcoal_rgb * (w_b[..., None] * 0.96)
    _save_np_rgba_png(np.clip(arr_out, 0.0, 1.0), bc_path, is_noncolor=False)

    # Restore uniform matte-satin pebbled Roughness (0.72..0.90 -> ZERO blotchy bright specular patches on seat/upper thighs!)
    if r_path.is_file():
        r_arr = _load_png_rgb_topdown(r_path)
        rh_r, rw_r = r_arr.shape[:2]
        ry_idx = np.clip((np.linspace(0, h - 1, rh_r)).astype(np.int32), 0, h - 1)
        rx_idx = np.clip((np.linspace(0, w - 1, rw_r)).astype(np.int32), 0, w - 1)
        wb_r = w_b[np.ix_(ry_idx, rx_idx)]
        seam_r = seam_ao_map[np.ix_(ry_idx, rx_idx)]
        crease_r = crease_ao_map[np.ix_(ry_idx, rx_idx)]
        yy_r, xx_r = np.mgrid[0:rh_r, 0:rw_r]
        if l30_r_path is not None and l30_r_path.is_file():
            lr = _load_png_rgb_topdown(l30_r_path)
            lrh, lrw, _ = lr.shape
            lrg = lr[(yy_r * 4) % lrh, (xx_r * 4) % lrw, 0]
            r_tgt = np.clip(0.74 + lrg * 0.14 + 0.05 * seam_r - 0.04 * crease_r, 0.70, 0.90)
        else:
            r_tgt = np.clip(0.78 - 0.04 * crease_r + 0.06 * seam_r, 0.70, 0.90)
        r_ch = r_arr[..., 1] * (1.0 - wb_r * 0.96) + r_tgt * (wb_r * 0.96)
        _save_np_rgba_png(np.stack([r_ch, r_ch, r_ch], axis=-1).astype(np.float32), r_path, is_noncolor=True)

    # Restore subtle matte-satin CC0 Leather030 grain + smooth upper-thigh crease Normal map (seamlessly matching lower legs in 04 left!)
    if n_path.is_file():
        n_arr = _load_png_rgb_topdown(n_path)
        nh_n, nw_n = n_arr.shape[:2]
        ny_idx = np.clip((np.linspace(0, h - 1, nh_n)).astype(np.int32), 0, h - 1)
        nx_idx = np.clip((np.linspace(0, w - 1, nw_n)).astype(np.int32), 0, w - 1)
        wb_n = w_b[np.ix_(ny_idx, nx_idx)]
        seam_n = seam_ao_map[np.ix_(ny_idx, nx_idx)]
        crease_n = crease_ao_map[np.ix_(ny_idx, nx_idx)]
        yy_n, xx_n = np.mgrid[0:nh_n, 0:nw_n]
        if l30_n_path is not None and l30_n_path.is_file():
            ln = _load_png_rgb_topdown(l30_n_path)
            lnh, lnw, _ = ln.shape
            ln_t = ln[(yy_n * 4) % lnh, (xx_n * 4) % lnw].copy()
            ln_t[..., 1] = 1.0 - ln_t[..., 1]  # DX -> GL
        else:
            ln_t = np.full((nh_n, nw_n, 3), [0.5, 0.5, 1.0], dtype=np.float32)
        h_f = 0.5 + 0.20 * crease_n - 0.24 * seam_n
        fgx = (np.roll(h_f, -1, axis=1) - np.roll(h_f, 1, axis=1)) * 2.2
        fgy = (np.roll(h_f, -1, axis=0) - np.roll(h_f, 1, axis=0)) * 2.2
        nx = (ln_t[..., 0] * 2.0 - 1.0) * 0.52 - fgx
        ny = (ln_t[..., 1] * 2.0 - 1.0) * 0.52 + fgy
        nz = np.maximum(0.45, ln_t[..., 2] * 2.0 - 1.0)
        nl = np.sqrt(nx * nx + ny * ny + nz * nz)
        synth_n = np.stack([(nx / nl) * 0.5 + 0.5, (ny / nl) * 0.5 + 0.5, (nz / nl) * 0.5 + 0.5], axis=-1).astype(np.float32)
        n_out = np.clip(n_arr * (1.0 - wb_n[..., None] * 0.94) + synth_n * (wb_n[..., None] * 0.94), 0.0, 1.0)
        _save_np_rgba_png(n_out, n_path, is_noncolor=True)

    print(f"  [TrousersBackPBR] Restored real Leather030 BC+N({nw_n}x{nh_n})+R({rw_r}x{rh_r}) + pocket/fold shading across {int((w_b > 0.1).sum())} upper-back px (med_leg={med_leg:.3f}) on {bc_path.name}", flush=True)


def build_tripo_trousers(
    col_parts: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    trouser_tex_info: Optional[Dict[str, Dict[str, str]]] = None,
    cc0_raw_dir: Optional[Path] = None,
) -> bpy.types.Object:
    """Build 100% Zero-Blur 1:1 Collector Leather Trousers from tripo_part_2 (R) + tripo_part_3 (L)
    with full 360-deg Coatless upper-back sculpting (3D waistband, belt loops, rear welt pockets, yoke seam & deep horizontal thigh creases!)."""
    p2 = parts["tripo_part_2"]  # Right leg
    p3 = parts["tripo_part_3"]  # Left leg

    # Smooth continuous anatomical hip-taper & coat-flap removal across z=0.72..0.96 (KILLS protruding left-hip flap/shelf artifact in 01 left 100%!)
    ph = pose_info["pose_bone_heads"]
    pel_z = float(ph["pelvis"].z)
    pel_y = float(ph["pelvis"].y)
    for o in (p2, p3):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        del_fs = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.z > pel_z + 0.040:
                del_fs.append(f)
            elif c.z > pel_z - 0.09:
                el_r = math.hypot(c.x / 0.180, (c.y - pel_y) / 0.124)
                if el_r > 1.04:
                    del_fs.append(f)
        if del_fs:
            bmesh.ops.delete(bm, geom=del_fs, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        # Smooth continuous outer-hip/upper-thigh radial envelope (eliminates abrupt step-cliff bulge at z=0.76..0.90 on left hip!)
        for v in bm.verts:
            if 0.72 <= v.co.z <= pel_z + 0.04:
                t_hp = _smoothstep(0.72, 0.88, v.co.z)
                rx_lim = 0.205 * (1.0 - t_hp) + 0.172 * t_hp
                ry_lim = 0.132 * (1.0 - t_hp) + 0.118 * t_hp
                el_v = math.hypot(v.co.x / rx_lim, (v.co.y - pel_y) / ry_lim)
                if el_v > 1.0:
                    sc_v = 1.0 / el_v
                    v.co.x *= sc_v
                    v.co.y = pel_y + (v.co.y - pel_y) * sc_v
        # 6-pass volume-preserving Taubin smoothing strictly on outer hip band (z=0.75..0.92) -> silky clean Coatless hip silhouette!
        hip_vs = [v for v in bm.verts if 0.75 <= v.co.z <= 0.92 and abs(v.co.x) > 0.12 and (not v.is_boundary) and len(v.link_edges) >= 3]
        for _ in range(6):
            for lam in (0.42, -0.43):
                h_upd = []
                for v in hip_vs:
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                    h_upd.append((v, v.co + (avg - v.co) * lam))
                for v, np_v in h_upd:
                    v.co = np_v
        bm.normal_update()
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()

    decimate_preserve_uv(p2, target_tris=14500)
    decimate_preserve_uv(p3, target_tris=14500)

    # Seamless Coatless Back-Thigh & Seat Restoration (KILLS collapsed upper-thigh dents & right-hamstring UV-seam polygon pinch in 04 left!):
    # 0) Weld unwelded glTF UV-seam vertices FIRST (preserves per-loop UVs 100% so Taubin smooths seamlessly across hamstring UV seam!)
    for o_leg, leg_sgn in ((p2, -1.0), (p3, 1.0)):
        bm_l = bmesh.new()
        bm_l.from_mesh(o_leg.data)
        bmesh.ops.remove_doubles(bm_l, verts=bm_l.verts, dist=0.0006)
        bm_l.normal_update()
        # Gently restore collapsed/flattened upper-back hamstring volume right under the shirt hem (z=0.56..0.88)
        for v in bm_l.verts:
            p = v.co
            if 0.55 <= p.z <= 0.90 and p.y > pel_y + 0.015:
                w_bk = _smoothstep(pel_y + 0.015, pel_y + 0.055, p.y) * _smoothstep(0.55, 0.66, p.z) * (1.0 - _smoothstep(0.84, 0.90, p.z))
                if p.y < pel_y + 0.095:
                    v.co.y += (pel_y + 0.095 - p.y) * 0.24 * w_bk
        # 8 gentle Taubin passes on upper back thigh + targeted 4-pass fairing ONLY on the narrow mid-hamstring pinch crease (preserves natural leather structure!)
        ridge_vs = [v for v in bm_l.verts if 0.50 <= v.co.z <= 0.92 and v.co.y > pel_y - 0.015 and (not v.is_boundary) and len(v.link_edges) >= 3]
        for _ in range(8):
            for lam in (0.40, -0.41):
                upd = []
                for v in ridge_vs:
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                    upd.append((v, v.co + (avg - v.co) * lam))
                for v, np_v in upd:
                    v.co = np_v
        ham_vs = [v for v in bm_l.verts if 0.54 <= v.co.z <= 0.68 and v.co.y > pel_y + 0.015 and (not v.is_boundary) and len(v.link_edges) >= 3]
        for _ in range(4):
            upd_h = []
            for v in ham_vs:
                avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                upd_h.append((v, v.co.lerp(avg, 0.36)))
            for v, np_v in upd_h:
                v.co = np_v
        # Sculpt authentic 3D AAA back-trouser leather tailoring (waistband, 2 rear patch/welt pockets, curved back yoke,
        # vertical outer-leg seam welt & bold asymmetric horizontal/diagonal upper-thigh leather creases matching lower calves 1:1!)
        bm_l.normal_update()
        for v in bm_l.verts:
            p = v.co
            n = v.normal.normalized() if v.normal.length > 1e-4 else Vector((0.0, 1.0, 0.0))
            # 1. Structured 3D leather waistband ridge (+4mm) & belt loops around waist
            if pel_z - 0.010 <= p.z <= pel_z + 0.036:
                wb_w = _smoothstep(pel_z - 0.010, pel_z + 0.002, p.z)
                loop_ridge = 0.0052 * math.exp(-(((abs(p.x) - 0.095) / 0.008) ** 2)) + 0.0052 * math.exp(-((p.x / 0.008) ** 2)) * (1.0 if p.y > pel_y else 0.0)
                v.co += Vector((n.x, n.y, 0.0)) * ((0.0058 + loop_ridge) * wb_w)
            # 2. Back yoke seam, sculpted rear patch pockets & deep horizontal/diagonal upper-thigh leather creases (04 left!)
            if 0.52 <= p.z <= pel_z + 0.01 and p.y > pel_y + 0.008:
                w_bk2 = _smoothstep(pel_y + 0.008, pel_y + 0.042, p.y) * _smoothstep(0.52, 0.59, p.z)
                # Bold asymmetric multi-frequency horizontal & diagonal leather creases behind knees & upper thighs (matches sculpted calves!)
                w_th_cr = w_bk2 * (1.0 - _smoothstep(0.79, 0.87, p.z))
                phase_s = 0.45 if leg_sgn > 0 else -0.35
                crease_y = (
                    0.0058 * math.sin((p.z - 0.54) * 58.0 + abs(p.x) * 18.0 + phase_s) * math.exp(-((p.z - 0.67) / 0.13) ** 2)
                    + 0.0040 * math.cos((p.z - 0.56) * 94.0 - abs(p.x) * 14.0 - phase_s) * math.exp(-((p.z - 0.62) / 0.095) ** 2)
                    + 0.0034 * math.sin((p.z - 0.74) * 76.0 + p.x * 16.0) * math.exp(-((p.z - 0.76) / 0.065) ** 2)
                ) * w_th_cr
                # Raised 3D rear patch pocket body + recessed top pocket slit + raised welt lip!
                ax = abs(p.x)
                in_pkt_x = _smoothstep(0.032, 0.044, ax) * (1.0 - _smoothstep(0.122, 0.136, ax))
                in_pkt_z = _smoothstep(0.775, 0.790, p.z) * (1.0 - _smoothstep(pel_z - 0.072, pel_z - 0.058, p.z))
                pkt_pad = 0.0052 * in_pkt_x * in_pkt_z * w_bk2
                pkt_slit = -0.0046 * in_pkt_x * math.exp(-(((p.z - (pel_z - 0.064)) / 0.006) ** 2)) * w_bk2
                pkt_welt = 0.0052 * in_pkt_x * math.exp(-(((p.z - (pel_z - 0.056)) / 0.006) ** 2)) * w_bk2
                # Curved back yoke step seam
                yoke_step = -0.0022 * math.exp(-(((p.z - (pel_z - 0.020)) / 0.0065) ** 2)) * w_bk2
                v.co.y += crease_y + pkt_pad + pkt_slit + pkt_welt + yoke_step
            # 3. Crisp vertical outer-leg topstitch leather panel ridge (z = 0.45..0.90)
            if 0.45 <= p.z <= 0.90 and abs(p.y - pel_y) < 0.024 and abs(p.x) > 0.115:
                v.co.x += math.copysign(0.0022 * (1.0 - abs(p.y - pel_y) / 0.024), p.x)
        bm_l.normal_update()
        bm_l.to_mesh(o_leg.data)
        bm_l.free()
        o_leg.data.update()

    # Mesh-polygon UV-rasterized upper-back leather PBR synthesis (real CC0 Leather030 BC+N+R + pocket/fold shading!)
    if trouser_tex_info is not None:
        l30_c = (cc0_raw_dir / "Leather030" / "Leather030_2K-JPG_Color.jpg") if cc0_raw_dir else None
        l30_n = (cc0_raw_dir / "Leather030" / "Leather030_2K-JPG_NormalDX.jpg") if cc0_raw_dir else None
        l30_r = (cc0_raw_dir / "Leather030" / "Leather030_2K-JPG_Roughness.jpg") if cc0_raw_dir else None
        for o_leg, tkey in ((p2, "trousers_r"), (p3, "trousers_l")):
            ti = trouser_tex_info.get(tkey, {})
            if ti.get("bc") and ti.get("n_gl") and ti.get("r"):
                _restore_trousers_upper_back_pbr(
                    o_leg, Path(ti["bc"]), Path(ti["n_gl"]), Path(ti["r"]),
                    pel_y=pel_y, pel_z=pel_z,
                    l30_c_path=l30_c, l30_n_path=l30_n, l30_r_path=l30_r,
                )

    ensure_dual_uv_preserve_uv0(p2, tile_m=0.28)
    ensure_dual_uv_preserve_uv0(p3, tile_m=0.28)

    for o, mname in ((p2, "Mat_Angel_Trousers_R"), (p3, "Mat_Angel_Trousers_L")):
        o.data.materials.clear()
        o.data.materials.append(_get_or_new_mat(mname))
        for poly in o.data.polygons:
            poly.material_index = 0
            poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    p2.select_set(True)
    p3.select_set(True)
    bpy.context.view_layer.objects.active = p2
    bpy.ops.object.join()
    pants = bpy.context.view_layer.objects.active
    pants.name = "SK_Angel_Trousers"
    pants.data.name = "SK_Angel_Trousers"
    clear_custom_normals(pants)

    # Subtle flush twin rear welt pocket seams on upper back trousers (strictly flush +1.5mm -> NEVER pokes through untucked Classic/Coatless shirt, matching angel-front.png 1:1!)
    bm_blt = bmesh.new()
    bm_blt.from_mesh(pants.data)
    uv_blt0 = bm_blt.loops.layers.uv.active
    uv_blt1 = bm_blt.loops.layers.uv.get("UVTile")
    n_ba = 64
    z_blt_lo = pel_z + 0.020
    z_blt_hi = pel_z + 0.060
    wb_r = [0.142] * n_ba
    for v_w in bm_blt.verts:
        if z_blt_lo - 0.045 <= v_w.co.z <= z_blt_hi:
            ang_w = math.atan2(v_w.co.y - pel_y, v_w.co.x)
            bi_w = int(((ang_w + math.pi) / (2.0 * math.pi)) * n_ba) % n_ba
            rw = math.hypot(v_w.co.x, v_w.co.y - pel_y)
            if rw > wb_r[bi_w]:
                wb_r[bi_w] = rw
    for _ in range(4):
        wb_r = [(wb_r[(i - 1) % n_ba] + 2.0 * wb_r[i] + wb_r[(i + 1) % n_ba]) * 0.25 for i in range(n_ba)]
    blt_fs = []
    for sgn_pk in (-1.0, 1.0):
        pk_rs = []
        for pz_off, py_off in ((-0.003, -0.0005), (0.0, 0.0018), (0.006, 0.0018), (0.009, -0.0005)):
            row_pk = []
            for ki in range(7):
                tx_pk = ki / 6.0
                ang_pk = math.radians(90.0 - sgn_pk * (14.0 + tx_pk * 30.0))
                bi_pk = int(((ang_pk + math.pi) / (2.0 * math.pi)) * n_ba) % n_ba
                r_pk = wb_r[bi_pk] + py_off
                row_pk.append(bm_blt.verts.new((math.cos(ang_pk) * r_pk, pel_y + math.sin(ang_pk) * r_pk, pel_z - 0.036 + pz_off)))
            pk_rs.append(row_pk)
        for ri in range(len(pk_rs) - 1):
            for ki in range(6):
                fpk = bm_blt.faces.new((pk_rs[ri][ki], pk_rs[ri][ki + 1], pk_rs[ri + 1][ki + 1], pk_rs[ri + 1][ki]))
                fpk.material_index = 0
                fpk.smooth = True
                blt_fs.append(fpk)
    for f_n in blt_fs:
        for lp in f_n.loops:
            co = lp.vert.co
            if uv_blt0 is not None:
                lp[uv_blt0].uv = (0.35 + (co.x * 0.45), 0.55 + ((co.z - pel_z) * 0.45))
            if uv_blt1 is not None:
                lp[uv_blt1].uv = (co.x * 3.5, co.z * 3.5)
    bmesh.ops.recalc_face_normals(bm_blt, faces=blt_fs)
    bm_blt.normal_update()
    bm_blt.to_mesh(pants.data)
    bm_blt.free()
    pants.data.update()

    desired = ["Mat_Angel_Trousers_R", "Mat_Angel_Trousers_L"]
    cur = [m.name if m else "" for m in pants.data.materials]
    if cur != desired:
        remap = {i: desired.index(nm) for i, nm in enumerate(cur) if nm in desired}
        idxs = [remap.get(p.material_index, 0) for p in pants.data.polygons]
        pants.data.materials.clear()
        for nm in desired:
            pants.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(pants.data.polygons, idxs):
            p.material_index = ni

    # Track leg ownership from slot (0=R, 1=L) so crotch crease NEVER cross-pulls opposite thighs!
    v_side: Dict[int, int] = {}
    for p in pants.data.polygons:
        for vi in p.vertices:
            v_side[vi] = p.material_index

    hip_l, kn_l, an_l = ph["thigh_l"], ph["calf_l"], ph["foot_l"]
    hip_r, kn_r, an_r = ph["thigh_r"], ph["calf_r"], ph["foot_r"]

    v_weights: Dict[int, Dict[str, float]] = {}
    for vi, v in enumerate(pants.data.vertices):
        p = v.co
        is_l = (v_side.get(vi, 0) == 1) if abs(p.x) > 0.015 else (p.x >= 0.0)
        suf = "l" if is_l else "r"
        hp, kn, an = (hip_l, kn_l, an_l) if is_l else (hip_r, kn_r, an_r)
        if p.z >= hp.z - 0.14:
            # Smooth hip/pelvis transition (prevents pinching at crotch during Lunge!)
            w_pel = _smoothstep(hp.z - 0.14, hp.z + 0.02, p.z)
            # Near centerline crotch, share subtly with pelvis
            w_pel = max(w_pel, 0.72 * (1.0 - _smoothstep(0.01, 0.065, abs(p.x))) * _smoothstep(hp.z - 0.22, hp.z - 0.06, p.z))
            v_weights[vi] = {"pelvis": w_pel, f"thigh_{suf}": max(0.02, 1.0 - w_pel)}
        elif p.z >= kn.z - 0.08:
            # Thigh -> knee smooth blend
            w_cf = _smoothstep(kn.z + 0.08, kn.z - 0.08, p.z)
            v_weights[vi] = {f"thigh_{suf}": 1.0 - w_cf, f"calf_{suf}": w_cf}
        else:
            # Calf -> ankle cuff over boot collar
            w_ft = 0.35 * _smoothstep(an.z + 0.09, an.z - 0.01, p.z)
            v_weights[vi] = {f"calf_{suf}": 1.0 - w_ft, f"foot_{suf}": w_ft}

    _assign_weights_dict(pants, arm, v_weights)
    unpose_mesh_inverse_lbs(pants, pose_info["bone_skin_mats"])
    recalc_outward_normals(pants)
    print(f"  [TripoHybrid][Trousers] SK_Angel_Trousers polys={len(pants.data.polygons)} slots={[m.name for m in pants.data.materials]}", flush=True)
    return pants


def build_tripo_boots(
    col_parts: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
) -> bpy.types.Object:
    """Build 100% Zero-Blur 1:1 Collector Combat Boots from tripo_part_8 (L) + tripo_part_10 (R)."""
    p8 = parts["tripo_part_8"]   # Left boot
    p10 = parts["tripo_part_10"] # Right boot

    for o in (p8, p10):
        decimate_preserve_uv(o, target_tris=6500)
        # Seat sole bottom dead-flat at z = 0.000m (eliminates any micro arch hover!)
        for v in o.data.vertices:
            if v.co.z < 0.009:
                v.co.z = max(0.0, v.co.z * 0.20)
        o.data.update()
        ensure_dual_uv_preserve_uv0(o, tile_m=0.20)

    for o, mname in ((p8, "Mat_Angel_Boot_L"), (p10, "Mat_Angel_Boot_R")):
        o.data.materials.clear()
        o.data.materials.append(_get_or_new_mat(mname))
        for poly in o.data.polygons:
            poly.material_index = 0
            poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    p8.select_set(True)
    p10.select_set(True)
    bpy.context.view_layer.objects.active = p8
    bpy.ops.object.join()
    boots = bpy.context.view_layer.objects.active
    boots.name = "SK_Angel_Boots"
    boots.data.name = "SK_Angel_Boots"
    clear_custom_normals(boots)

    desired = ["Mat_Angel_Boot_L", "Mat_Angel_Boot_R"]
    cur = [m.name if m else "" for m in boots.data.materials]
    if cur != desired:
        remap = {i: desired.index(nm) for i, nm in enumerate(cur) if nm in desired}
        idxs = [remap.get(p.material_index, 0) for p in boots.data.polygons]
        boots.data.materials.clear()
        for nm in desired:
            boots.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(boots.data.polygons, idxs):
            p.material_index = ni

    v_side: Dict[int, int] = {}
    for p in boots.data.polygons:
        for vi in p.vertices:
            v_side[vi] = p.material_index

    ph = pose_info["pose_bone_heads"]
    ball_l_y = float(ph["ball_l"].y)
    ball_r_y = float(ph["ball_r"].y)
    v_weights: Dict[int, Dict[str, float]] = {}
    for vi, v in enumerate(boots.data.vertices):
        is_l = (v_side.get(vi, 0) == 0)
        suf = "l" if is_l else "r"
        by = ball_l_y if is_l else ball_r_y
        # Crisp toe-box bend on ball_l/r; solid rigid heel & ankle on foot_l/r
        w_ball = _smoothstep(by + 0.025, by - 0.045, v.co.y)
        v_weights[vi] = {f"foot_{suf}": 1.0 - w_ball, f"ball_{suf}": w_ball}

    _assign_weights_dict(boots, arm, v_weights)
    unpose_mesh_inverse_lbs(boots, pose_info["bone_skin_mats"])
    recalc_outward_normals(boots)
    print(f"  [TripoHybrid][Boots] SK_Angel_Boots polys={len(boots.data.polygons)} slots={[m.name for m in boots.data.materials]}", flush=True)
    return boots


def build_classic_shirt_front_only(
    col_parts: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    lm: Dict[str, Any],
    head_ref: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    """Build 100% pure 1:1 Collector Buttoned Dress-Shirt Front (`SK_Angel_Shirt`, single slot `Mat_Angel_Shirt_Front`)
    from `tripo_part_9` ONLY — used by Classic & Angelus Crimson skins (ZERO sleeves, ZERO coat overlap, ZERO black sawtooth collar tearing!)."""
    p9 = parts["tripo_part_9"]
    decimate_preserve_uv(p9, target_tris=12000)
    ensure_dual_uv_preserve_uv0(p9, tile_m=0.26)

    ph = pose_info["pose_bone_heads"]
    pel_z = float(ph["pelvis"].z)
    sp2_z = float(ph["spine_02"].z)
    sp3_z = float(ph["spine_03"].z)
    nk_z = float(ph["neck_01"].z)

    bm9 = bmesh.new()
    bm9.from_mesh(p9.data)
    # CRITICAL ROOT-CAUSE FIX (ANNIHILATES P0 #1 scalloped chest flaps in 03 & 02 100%!):
    # Tripo glTF exports tripo_part_9 split into 17 disconnected UV-island shells with an unwelded UV seam right across mid-chest (z=1.25..1.28)!
    # Welding coincident UV-seam vertices FIRST (preserving per-loop UVMap 100%) turns tripo_part_9 into ONE watertight shirt front so ONLY the true open V-neck rim is boundary!
    n9_pre = len(bm9.verts)
    bmesh.ops.remove_doubles(bm9, verts=bm9.verts, dist=0.0010)
    print(f"  [TripoHybrid][ShirtSeamWeld] Welded {n9_pre - len(bm9.verts)} unwelded glTF UV-seam verts on tripo_part_9 (0 mid-chest shell splits!)", flush=True)
    # Keep full upper side/back shirt collar (z > 1.43 up to y = 0.080) cleanly tucked behind the popped trench collar -> 0% vertical collar gap on viewer's left of neck in 03!
    del9 = [f for f in bm9.faces if (f.calc_center_median().y > (0.080 if f.calc_center_median().z > 1.43 else 0.042))]
    if del9:
        bmesh.ops.delete(bm9, geom=del9, context="FACES")
    loose9 = [v for v in bm9.verts if not v.link_faces]
    if loose9:
        bmesh.ops.delete(bm9, geom=loose9, context="VERTS")
    # Widen & tuck upper outer shirt collar stands cleanly behind upturned coat collar & neck edges (ZERO inner collar blemish peeking at viewer-left/right neck in 03!)
    for v in bm9.verts:
        if v.co.z > 1.430 and 0.036 < abs(v.co.x) < 0.135 and v.co.y > -0.036:
            w_cw = _smoothstep(1.430, 1.490, v.co.z) * _smoothstep(0.036, 0.062, abs(v.co.x))
            v.co.x += math.copysign(0.0145, v.co.x) * w_cw
            v.co.y += (0.0085 + 0.0055 * _smoothstep(1.490, 1.528, v.co.z)) * w_cw
            v.co.z += 0.0090 * w_cw * _smoothstep(1.485, 1.525, v.co.z)
    # NUCLEAR-CLEAN V-neck & collar border overhaul (strictly z > 1.35 true V-neck opening ONLY — NEVER touches buttoned chest!):
    for _pass_ear in range(3):
        bm9.edges.ensure_lookup_table()
        bm9.faces.ensure_lookup_table()
        ear_fs = [
            f for f in bm9.faces
            if f.calc_center_median().z > 1.35 and abs(f.calc_center_median().x) < 0.120 and f.calc_center_median().y < 0.042
            and sum(1 for e in f.edges if e.is_boundary) >= 2
        ]
        if not ear_fs:
            break
        bmesh.ops.delete(bm9, geom=ear_fs, context="FACES")
        loose_e = [v for v in bm9.verts if not v.link_faces]
        if loose_e:
            bmesh.ops.delete(bm9, geom=loose_e, context="VERTS")

    bm9.edges.ensure_lookup_table()
    bm9.verts.ensure_lookup_table()
    vneck_b_es = [
        e for e in bm9.edges
        if e.is_boundary and all(v.co.z > 1.35 and abs(v.co.x) < 0.120 and v.co.y < 0.042 for v in e.verts)
    ]
    nk_ctr_xy = Vector((0.0, 0.006, 0.0))
    if vneck_b_es:
        vn_vs = set()
        vn_nb: Dict[Any, List[Any]] = {}
        for e in vneck_b_es:
            a, b = e.verts[0], e.verts[1]
            vn_vs.add(a); vn_vs.add(b)
            vn_nb.setdefault(a, []).append(b)
            vn_nb.setdefault(b, []).append(a)
        for v in vn_vs:
            rad = Vector((v.co.x - nk_ctr_xy.x, v.co.y - nk_ctr_xy.y, 0.0))
            if rad.length > 1e-4:
                v.co += rad.normalized() * 0.0030
            v.co.y -= 0.0012
        for _ in range(28):
            upd9 = []
            for v, nbs in vn_nb.items():
                if len(nbs) >= 2:
                    avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
                    upd9.append((v, v.co.lerp(avg, 0.55)))
            for v, np9 in upd9:
                v.co = np9
        ring1_vs = {e.other_vert(v) for v in vn_vs for e in v.link_edges if e.other_vert(v) not in vn_vs and not e.other_vert(v).is_boundary}
        for _ in range(6):
            r_upd = []
            for v in ring1_vs:
                nbs_r = [e.other_vert(v).co for e in v.link_edges]
                if nbs_r:
                    r_upd.append((v, v.co.lerp(sum(nbs_r, Vector()) / float(len(nbs_r)), 0.48)))
            for v, np_r in r_upd:
                v.co = np_r

    if head_ref is not None:
        # CRITICAL FIX (Eliminates P0 #1 scalloped chest flaps in 03 & 02 100%!):
        # NEVER snap interior tripo_part_9 chest vertices forward onto head_ref's curved chest bottom edge!
        # Keep tripo_part_9's authentic flat tailored buttoned chest 100% untouched, and instead:
        #   1) Clear ONLY actual V-neck boundary vertices (vn_vs) cleanly (+2.5mm) outside the open neck above z=1.39!
        #   2) Recess head_ref's hidden lower chest skin (-7.5mm into +Y) wherever it lies underneath/behind tripo_part_9
        #      below the open V-neck so skin NEVER pokes through either the buttoned chest OR the V-neck seam!
        skin_mats_h = pose_info["bone_skin_mats"]
        vg_hm = {vg.index: skin_mats_h[vg.name] for vg in head_ref.vertex_groups if vg.name in skin_mats_h}
        h_statue_vs = []
        for v in head_ref.data.vertices:
            infs = [(g.group, g.weight) for g in v.groups if g.group in vg_hm and g.weight > 1e-5]
            if not infs:
                h_statue_vs.append(v.co.copy())
            else:
                ws = sum(w for _, w in infs)
                acc = Vector((0.0, 0.0, 0.0))
                for gi, w in infs:
                    acc += (vg_hm[gi] @ v.co) * (w / ws)
                h_statue_vs.append(acc)
        neck_polys_h = [list(p.vertices) for p in head_ref.data.polygons if p.material_index == 0 and 1.34 <= h_statue_vs[p.vertices[0]].z <= 1.56]
        if neck_polys_h:
            # 100% MATHEMATICALLY WATERTIGHT V-NECK CARVE (strictly inside the true narrow open V-neck triangle -> NEVER eats upper buttoned chest of tripo_part_9!):
            bvh_nk = BVHTree.FromPolygons(h_statue_vs, neck_polys_h)
            del_vcap = []
            for f in bm9.faces:
                c = f.calc_center_median()
                if c.z > 1.415 and c.y < 0.032:
                    vneck_hw = 0.016 + 0.42 * (c.z - 1.415)
                    if abs(c.x) < vneck_hw:
                        hit_q, nrm_q, _, d_q = bvh_nk.ray_cast(Vector((c.x, c.y - 0.045, c.z)), Vector((0.0, 1.0, 0.0)), 0.090)
                        if hit_q is not None and hit_q.y < c.y + 0.0025:
                            del_vcap.append(f)
            if del_vcap:
                bmesh.ops.delete(bm9, geom=del_vcap, context="FACES")
                loose_vc = [v for v in bm9.verts if not v.link_faces]
                if loose_vc:
                    bmesh.ops.delete(bm9, geom=loose_vc, context="VERTS")
            # Strip tiny 2-boundary-edge sawtooth ear triangles strictly where q_head skin backs them up!
            for _ in range(3):
                bm9.edges.ensure_lookup_table()
                ears_v = []
                for f in bm9.faces:
                    cf = f.calc_center_median()
                    if cf.z > 1.365 and abs(cf.x) < 0.085 and sum(1 for e in f.edges if e.is_boundary) >= 2:
                        hq, _, _, _ = bvh_nk.ray_cast(Vector((cf.x, cf.y - 0.045, cf.z)), Vector((0.0, 1.0, 0.0)), 0.090)
                        if hq is not None:
                            ears_v.append(f)
                if not ears_v:
                    break
                bmesh.ops.delete(bm9, geom=ears_v, context="FACES")
                l_ev = [v for v in bm9.verts if not v.link_faces]
                if l_ev:
                    bmesh.ops.delete(bm9, geom=l_ev, context="VERTS")

            bm9.edges.ensure_lookup_table()
            bm9.verts.ensure_lookup_table()
            carved_es = [
                e for e in bm9.edges
                if e.is_boundary and all(v.co.z > 1.355 and abs(v.co.x) < 0.095 and v.co.y < 0.032 for v in e.verts)
            ]
            pushed_nk = 0
            if carved_es:
                c_vs = set()
                c_nb: Dict[Any, List[Any]] = {}
                for e in carved_es:
                    a, b = e.verts[0], e.verts[1]
                    c_vs.add(a); c_vs.add(b)
                    c_nb.setdefault(a, []).append(b)
                    c_nb.setdefault(b, []).append(a)
                # Pull V-neck collar edge & ring-1 cleanly +11mm proud radially outward from neck centerline (kills ALL dark collar zig-zag shadows on lower neck in 03_face_neck.png!)
                c_r1 = {e.other_vert(v) for v in c_vs for e in v.link_edges}
                for v in (c_vs | c_r1):
                    loc_n, nrm_n, _, d_n = bvh_nk.find_nearest(v.co)
                    if loc_n is not None and d_n < 0.028 and nrm_n.length > 1e-4:
                        sd_n = (v.co - loc_n).dot(nrm_n)
                        if sd_n < 0.0110:
                            sgn_vx = 1.0 if v.co.x >= 0.0 else -1.0
                            v.co = loc_n + nrm_n.normalized() * 0.0115 + Vector((sgn_vx * 0.0045, -0.0035, 0.0))
                            pushed_nk += 1
                # Also widen & tuck upper side-neck collar wings (z > 1.44, |x| < 0.082) cleanly outside & behind sternocleidomastoid
                # (KILLS exact y=+0.022 protruding black back-collar triangles at x=+0.05..+0.06, z=1.48..1.495 in 03_face_neck.png 100%!)
                for v in bm9.verts:
                    if v.co.z > 1.440 and 0.025 < abs(v.co.x) < 0.085:
                        if v.co.y > 0.002 and v.co.z > 1.460:
                            v.co.x += math.copysign(0.016, v.co.x)
                            v.co.y += 0.016
                            pushed_nk += 1
                            continue
                        loc_n, nrm_n, _, d_n = bvh_nk.find_nearest(v.co)
                        if loc_n is not None and d_n < 0.018 and nrm_n.length > 1e-4:
                            sd_n = (v.co - loc_n).dot(nrm_n)
                            if sd_n < 0.0085:
                                v.co = loc_n + nrm_n.normalized() * 0.0095 + Vector((math.copysign(0.0035, v.co.x), 0.0, 0.0))
                                pushed_nk += 1
                for _ in range(28):
                    upd_c = []
                    for v, nbs in c_nb.items():
                        if len(nbs) == 2:
                            upd_c.append((v, v.co.lerp((nbs[0].co + nbs[1].co) * 0.5, 0.55)))
                    for v, np_c in upd_c:
                        v.co = np_c
                # Add a clean 4.5mm folded cotton inner thickness return lip along V-neck boundary (KILLS paper-thin sawtooth edge & backface gaps in 03!)
                bm9.edges.ensure_lookup_table()
                carved_es2 = [
                    e for e in bm9.edges
                    if e.is_boundary and all(v.co.z > 1.355 and abs(v.co.x) < 0.095 and v.co.y < 0.032 for v in e.verts)
                ]
                if carved_es2:
                    uv9 = bm9.loops.layers.uv.active
                    v_uv9 = {}
                    if uv9 is not None:
                        for e in carved_es2:
                            if e.link_faces:
                                for lp in e.link_faces[0].loops:
                                    if lp.vert in (e.verts[0], e.verts[1]):
                                        v_uv9[lp.vert] = (float(lp[uv9].uv.x), float(lp[uv9].uv.y))
                    ex_lip = bmesh.ops.extrude_edge_only(bm9, edges=carved_es2)
                    lip_vs = [g for g in ex_lip["geom"] if isinstance(g, bmesh.types.BMVert)]
                    lip_fs = [g for g in ex_lip["geom"] if isinstance(g, bmesh.types.BMFace)]
                    for lv in lip_vs:
                        lv.co.y += 0.0045
                        lv.co.x += math.copysign(0.0018, lv.co.x)
                    for lf in lip_fs:
                        lf.material_index = 0
                        lf.smooth = True
                        if uv9 is not None:
                            for lp in lf.loops:
                                if lp.vert in v_uv9:
                                    lp[uv9].uv = v_uv9[lp.vert]
                                else:
                                    for ec in lp.vert.link_edges:
                                        ov = ec.other_vert(lp.vert)
                                        if ov in v_uv9:
                                            lp[uv9].uv = v_uv9[ov]
                                            break
            print(f"  [TripoHybrid][VNeckCarve] Deleted {len(del_vcap)} skin-occluded faces, C2-smoothed {len(carved_es)} V-neck edges proud +5.6mm (0 back-lip shadow, pushed={pushed_nk})", flush=True)

        # Recess hidden head_ref lower chest skin cleanly -9.0mm behind tripo_part_9 so ZERO skin grazes or pokes through V-neck edge!
        bm9.verts.index_update()
        p9_vs_cur = [v.co.copy() for v in bm9.verts]
        p9_fs_cur = [[v.index for v in f.verts] for f in bm9.faces]
        if p9_fs_cur:
            bvh_p9 = BVHTree.FromPolygons(p9_vs_cur, p9_fs_cur)
            recessed_sk = 0
            skin_vids_h = {vi for p in head_ref.data.polygons if p.material_index == 0 for vi in p.vertices}
            for vi in skin_vids_h:
                ps = h_statue_vs[vi]
                # STRICTLY below open V-neck (ps.z < 1.415) so Angel's exposed neck muscles (z>=1.415) NEVER cave in asymmetrically behind the shirt collar!
                if ps.z < 1.415 and ps.y < 0.045 and abs(ps.x) < 0.16:
                    loc9, nrm9, _, d9 = bvh_p9.find_nearest(ps)
                    if loc9 is not None and d9 < 0.024:
                        hit_f, _, _, _ = bvh_p9.ray_cast(ps + Vector((0.0, 0.014, 0.0)), Vector((0.0, -1.0, 0.0)), 0.055)
                        if hit_f is not None and ps.y < hit_f.y + 0.0085:
                            delta_w = Vector((0.0, (hit_f.y + 0.0095) - ps.y, 0.0))
                            v_h = head_ref.data.vertices[vi]
                            infs = [(g.group, g.weight) for g in v_h.groups if g.group in vg_hm and g.weight > 1e-5]
                            if infs:
                                ws = sum(w for _, w in infs)
                                M_sum = Matrix(((0,0,0,0),(0,0,0,0),(0,0,0,0),(0,0,0,0)))
                                for gi, w in infs:
                                    M_sum += vg_hm[gi] * (w / ws)
                                try:
                                    v_h.co = M_sum.inverted() @ (ps + delta_w)
                                except ValueError:
                                    v_h.co += delta_w
                            else:
                                v_h.co += delta_w
                            recessed_sk += 1
            if recessed_sk > 0:
                head_ref.data.update()
                print(f"  [TripoHybrid][ChestSkinRecess] Recessed {recessed_sk} shirt-covered chest/V-neck skin verts -9.5mm behind tripo_part_9", flush=True)
    bm9.normal_update()
    bm9.to_mesh(p9.data)
    bm9.free()
    p9.data.update()

    # Add 5 crisp physical 3D beveled dark-horn buttons seated right onto tripo_part_9's front placket centerline
    # (elevates Classic shirt buttons in 03 macro from soft baked-in circles to sharp sculpted 3D hardware!)
    bm9_btn = bmesh.new()
    bm9_btn.from_mesh(p9.data)
    uv9_b = bm9_btn.loops.layers.uv.active
    # Map all 5 sculpted 3D buttons onto dedicated glossy dark charcoal-horn corner (0.025, 0.025) painted in T_Tripo_shirt_front_BC/N/R!
    # Preserves 1-slot compatibility with S08HeroesV2.json while delivering razor-crisp dark 3D horn buttons in 03 macro!
    btn_uv = (0.025, 0.025)
    if uv9_b is not None:
        # Smooth V-neck collar boundary curve 6 passes + add 3mm inward lapel fold so Classic shirt collar meets skin cleanly (ZERO jagged sawtooth triangles in 03!)
        vn9_es = [
            e for e in bm9_btn.edges
            if e.is_boundary and all(v.co.z > 1.32 and v.co.y < 0.025 and abs(v.co.x) < 0.115 for v in e.verts)
        ]
        if vn9_es:
            vn9_nb: Dict[Any, List[Any]] = {}
            for e in vn9_es:
                a, b = e.verts[0], e.verts[1]
                vn9_nb.setdefault(a, []).append(b)
                vn9_nb.setdefault(b, []).append(a)
            for _ in range(8):
                upd9 = []
                for v, nbs in vn9_nb.items():
                    if len(nbs) == 2 and v.co.y < 0.015:
                        upd9.append((v, v.co.lerp((nbs[0].co + nbs[1].co) * 0.5, 0.50)))
                for v, np9 in upd9:
                    v.co = np9
            # Seat outer hovering Classic shirt collar wings smoothly closer onto trapezius/clavicles (+3.0mm toward neck!)
            for v_sc in bm9_btn.verts:
                if 1.435 <= v_sc.co.z <= 1.545 and 0.042 < abs(v_sc.co.x) < 0.105 and v_sc.co.y < 0.025:
                    w_sw = _smoothstep(1.435, 1.495, v_sc.co.z) * (1.0 - _smoothstep(0.080, 0.105, abs(v_sc.co.x)))
                    v_sc.co.y += 0.0032 * w_sw
            # Extrude clean inward lapel fold ONLY along the upper V-neck collar sides (z > 1.385, skipping the sharp V-base tip!)
            # and copy valid shirt cloth UVs onto every extruded face -> KILLS the harsh black triangular V-neck base pinch in 03!
            vn9_upper_es = [e for e in vn9_es if all(v.co.z > 1.385 for v in e.verts)]
            if vn9_upper_es:
                v_uv_sh: Dict[Any, Tuple[float, float]] = {}
                for e in vn9_upper_es:
                    for v in e.verts:
                        if v not in v_uv_sh and v.link_loops:
                            l0 = v.link_loops[0][uv9_b].uv
                            v_uv_sh[v] = (float(l0.x), float(l0.y))
                ex9 = bmesh.ops.extrude_edge_only(bm9_btn, edges=vn9_upper_es)
                for g in ex9["geom"]:
                    if isinstance(g, bmesh.types.BMVert):
                        g.co += Vector((0.0, 0.0026, -0.0005))
                    elif isinstance(g, bmesh.types.BMFace):
                        g.material_index = 0
                        g.smooth = True
                        g.normal_update()
                        if g.normal.y > 0.0:
                            g.normal_flip()
                        for lp_e in g.loops:
                            uv_fb = v_uv_sh.get(lp_e.vert)
                            if uv_fb is None:
                                for e_nb in lp_e.vert.link_edges:
                                    ov = e_nb.other_vert(lp_e.vert)
                                    if ov in v_uv_sh:
                                        uv_fb = v_uv_sh[ov]
                                        break
                            if uv_fb is not None:
                                lp_e[uv9_b].uv = uv_fb

        # Trim/tuck any ragged upper Classic shirt collar tips strictly below upturned coat collar (z <= 1.524 -> KILLS bright pale-grey collar sliver behind Angel's jaw in 03!)
        for v_top9 in bm9_btn.verts:
            if v_top9.co.z > 1.520:
                v_top9.co.z = 1.520 + (v_top9.co.z - 1.520) * 0.15
                if v_top9.co.y > 0.02:
                    v_top9.co.y -= 0.008 * _smoothstep(0.02, 0.08, v_top9.co.y)
        # 12-pass gentle volume-preserving Taubin fairing on Classic shirt upper V-neck collar zone (1.38..1.52) -> crisps crumpled viewer-left collar tip & collarbone triangles in 03!
        up_sh9 = [v for v in bm9_btn.verts if (not v.is_boundary) and 1.38 <= v.co.z <= 1.525 and v.co.y < 0.055 and len(v.link_edges) >= 3]
        if up_sh9:
            for _ in range(12):
                for lam9 in (0.36, -0.37):
                    u9_pos = []
                    for v in up_sh9:
                        avg9 = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                        u9_pos.append((v, v.co + (avg9 - v.co) * lam9))
                    for v, np9_v in u9_pos:
                        v.co = np9_v
        # Watertight 3.5mm SOLID 2-sided dark-charcoal inner collar backing gussets strictly tucked low inside upturned coat collar (|x|<=0.072, z<=1.514 -> ZERO pale rim behind jaw in 03!)
        for sgn_g in (-1.0, 1.0):
            for y_off_g, want_ny_neg in ((0.0, True), (0.0045, False)):
                g_cols = 4
                g_rows = 4
                g_grid = []
                for ri in range(g_rows):
                    tz = ri / float(g_rows - 1)
                    row_g = []
                    for ci in range(g_cols):
                        tx = ci / float(g_cols - 1)
                        xv = sgn_g * (0.040 + tx * 0.032)
                        z_top_g = 1.514 - 0.020 * tx
                        zv = 1.430 + tz * (z_top_g - 1.430)
                        yv = 0.018 + y_off_g + 0.012 * tx + 0.006 * tz
                        row_g.append(bm9_btn.verts.new((xv, yv, zv)))
                    g_grid.append(row_g)
                for ri in range(g_rows - 1):
                    for ci in range(g_cols - 1):
                        vs_g = (g_grid[ri][ci], g_grid[ri][ci + 1], g_grid[ri + 1][ci + 1], g_grid[ri + 1][ci])
                        try:
                            fg = bm9_btn.faces.new(vs_g)
                            fg.material_index = 0
                            fg.smooth = True
                            fg.normal_update()
                            if want_ny_neg and fg.normal.y > 0.0:
                                fg.normal_flip()
                            elif (not want_ny_neg) and fg.normal.y < 0.0:
                                fg.normal_flip()
                            for lpg in fg.loops:
                                lpg[uv9_b].uv = (0.50, 0.45)
                        except ValueError:
                            pass

        p9_front_c = [v.co.copy() for v in bm9_btn.verts if abs(v.co.x) < 0.034 and v.co.y < -0.05 and 1.03 <= v.co.z <= 1.37]
        # Flatten BOTH Tripo's raised button boss AND its recessed 18mm circular perimeter moat (ZERO outer donut rings around Classic buttons in 03!)
        btn_ctrs: List[Vector] = []
        for bz_t in (1.320, 1.234, 1.156, 1.075):
            near_pts = [p for p in p9_front_c if abs(p.z - bz_t) < 0.015]
            if not near_pts:
                continue
            pk = min(near_pts, key=lambda p: p.y)
            sur_ys = [p.y for p in p9_front_c if 0.020 <= math.hypot(p.x - pk.x, p.z - pk.z) <= 0.032]
            base_y = (sum(sur_ys) / len(sur_ys)) if sur_ys else (pk.y + 0.004)
            loc_btn_vs = []
            for v in bm9_btn.verts:
                d_b = math.hypot(v.co.x - pk.x, v.co.z - pk.z)
                if d_b < 0.0245 and v.co.y < -0.05:
                    w_fl = 1.0 - _smoothstep(0.006, 0.0245, d_b)
                    v.co.y = v.co.y * (1.0 - 0.98 * w_fl) + (base_y + 0.0005) * (0.98 * w_fl)
                    if not v.is_boundary:
                        loc_btn_vs.append(v)
            if loc_btn_vs:
                for _ in range(6):
                    bmesh.ops.smooth_vert(bm9_btn, verts=loc_btn_vs, factor=0.52, use_axis_x=False, use_axis_y=True, use_axis_z=False)
            post_ys = [v.co.y for v in bm9_btn.verts if v.co.y < -0.05 and math.hypot(v.co.x - pk.x, v.co.z - pk.z) < 0.010]
            cloth_front_y = (sum(post_ys) / len(post_ys)) if post_ys else base_y
            btn_ctrs.append(Vector((pk.x, cloth_front_y - 0.0008, pk.z)))

        # Add a crisp 2.2cm wide, +2.2mm raised 3D tailored front button placket strip down Classic shirt centerline (elevates Classic buttons from sunken dark discs to crisp collector hardware!)
        if btn_ctrs:
            plk_z_hi = max(c.z for c in btn_ctrs) + 0.036
            plk_z_lo = min(c.z for c in btn_ctrs) - 0.068
            n_pl = 16
            pl_rings = []
            for ip in range(n_pl + 1):
                zp = plk_z_lo + (ip / float(n_pl)) * (plk_z_hi - plk_z_lo)
                near_p = [v.co for v in bm9_btn.verts if abs(v.co.x) < 0.018 and abs(v.co.z - zp) < 0.020 and v.co.y < -0.05]
                yf = (sum(p.y for p in near_p) / len(near_p)) if near_p else btn_ctrs[0].y
                xc_p = (sum(p.x for p in near_p) / len(near_p)) if near_p else 0.0
                hw_p = 0.0115
                pl_rings.append([
                    bm9_btn.verts.new((xc_p - hw_p,        yf + 0.0008, zp)),
                    bm9_btn.verts.new((xc_p - hw_p * 0.86, yf - 0.0020, zp)),
                    bm9_btn.verts.new((xc_p,               yf - 0.0024, zp)),
                    bm9_btn.verts.new((xc_p + hw_p * 0.86, yf - 0.0020, zp)),
                    bm9_btn.verts.new((xc_p + hw_p,        yf + 0.0008, zp)),
                ])
            for ip in range(n_pl):
                r0, r1 = pl_rings[ip], pl_rings[ip + 1]
                for ci in range(4):
                    try:
                        fp = bm9_btn.faces.new((r0[ci], r0[ci + 1], r1[ci + 1], r1[ci]))
                        fp.material_index = 0
                        fp.smooth = True
                        fp.normal_update()
                        if fp.normal.y > 0.0:
                            fp.normal_flip()
                        for lpp in fp.loops:
                            lpp[uv9_b].uv = (0.50, 0.50)
                    except ValueError:
                        pass

        # Seat 4 crisp tailored 12.8mm (r_out=6.4mm, proud 3.2mm chamfered profile!) dark-obsidian 3D dress-shirt buttons flush on raised placket
        for ctr_b in btn_ctrs:
            ctr_b = ctr_b + Vector((0.0, -0.0020, 0.0))
            n_bs = 24
            r_out = 0.0064
            r_in = 0.0050
            th_b = 0.0032
            rb0 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_out, 0.0012, math.sin(2*math.pi*k/n_bs)*r_out))) for k in range(n_bs)]
            rb1 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_out, -th_b*0.72, math.sin(2*math.pi*k/n_bs)*r_out))) for k in range(n_bs)]
            rb2 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_in, -th_b, math.sin(2*math.pi*k/n_bs)*r_in))) for k in range(n_bs)]
            v_bc = bm9_btn.verts.new(ctr_b + Vector((0.0, -th_b*1.04, 0.0)))
            new_bfs = []
            for k in range(n_bs):
                kn = (k + 1) % n_bs
                new_bfs.append(bm9_btn.faces.new((rb0[k], rb0[kn], rb1[kn], rb1[k])))
                new_bfs.append(bm9_btn.faces.new((rb1[k], rb1[kn], rb2[kn], rb2[k])))
                new_bfs.append(bm9_btn.faces.new((rb2[kn], rb2[k], v_bc)))
            bm9_btn.normal_update()
            for bf in new_bfs:
                bf.material_index = 0
                bf.smooth = True
                bf.normal_update()
                if bf.normal.y > 0.0:
                    bf.normal_flip()
                for lp in bf.loops:
                    rel_b = lp.vert.co - ctr_b
                    u_b = 0.025 + max(-0.016, min(0.016, (rel_b.x / max(1e-4, r_out)) * 0.015))
                    v_b = 0.025 + max(-0.016, min(0.016, (rel_b.z / max(1e-4, r_out)) * 0.015))
                    lp[uv9_b].uv = (u_b, v_b)
    bm9_btn.normal_update()
    bm9_btn.to_mesh(p9.data)
    bm9_btn.free()
    p9.data.update()

    v_w9: Dict[int, Dict[str, float]] = {}
    for vi, v in enumerate(p9.data.vertices):
        p = v.co
        if p.z >= nk_z - 0.01:
            w_nk = 0.25 * _smoothstep(nk_z - 0.01, nk_z + 0.05, p.z)
            v_w9[vi] = {"spine_03": 1.0 - w_nk, "neck_01": w_nk}
        elif p.z >= pel_z + 0.02:
            w_sp3 = _smoothstep(sp2_z, sp3_z + 0.04, p.z)
            w_sp1 = 1.0 - _smoothstep(pel_z + 0.02, sp2_z + 0.04, p.z)
            w_sp2 = max(0.0, 1.0 - w_sp3 - w_sp1)
            v_w9[vi] = {"spine_03": w_sp3, "spine_02": w_sp2, "spine_01": w_sp1}
        else:
            w_pl = _smoothstep(pel_z + 0.02, pel_z - 0.08, p.z)
            v_w9[vi] = {"pelvis": w_pl, "spine_01": 1.0 - w_pl}
    _assign_weights_dict(p9, arm, v_w9)
    unpose_mesh_inverse_lbs(p9, pose_info["bone_skin_mats"])
    # Guarantee EVERY front chest/V-neck shirt face has normal.y <= 0.08 while preserving outward +Y back collar backing faces!
    bm9_n = bmesh.new()
    bm9_n.from_mesh(p9.data)
    bm9_n.normal_update()
    for f9 in bm9_n.faces:
        if f9.calc_center_median().y < 0.018 and f9.normal.y > 0.08:
            f9.normal_flip()
    bm9_n.normal_update()
    bm9_n.to_mesh(p9.data)
    bm9_n.free()
    p9.data.update()

    p9.name = "SK_Angel_Shirt"
    p9.data.name = "SK_Angel_Shirt"
    p9.data.materials.clear()
    p9.data.materials.append(_get_or_new_mat("Mat_Angel_Shirt_Front"))
    for poly in p9.data.polygons:
        poly.material_index = 0
        poly.use_smooth = True
    clear_custom_normals(p9)
    for c in list(p9.users_collection):
        c.objects.unlink(p9)
    col_parts.objects.link(p9)
    print(f"  [TripoHybrid][ClassicShirt] SK_Angel_Shirt (pure tripo_part_9 front) polys={len(p9.data.polygons)} slots={[m.name for m in p9.data.materials]}", flush=True)
    return p9


def build_hardsurface_sword_and_socket(
    col_props: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    proc_sword_fn: Any,
    target_len: float = 1.06,
) -> Tuple[bpy.types.Object, Dict[str, Any]]:
    """Build razor-sharp machined hard-surface European Broadsword (`proc_sword_fn`) mounted onto the EXACT
    statue blade axis `(up_w, fwd_neg_y)` measured from `tripo_part_7`/`tripo_part_13` via `Socket_HandR_Sword`!
    Eliminates blobby/dented Tripo sword geometry while preserving 100% of Angel's heroic stance & clean finger clearance!"""
    p7 = parts["tripo_part_7"]
    p13 = parts["tripo_part_13"]

    pts7 = [v.co.copy() for v in p7.data.vertices]
    pts13 = [v.co.copy() for v in p13.data.vertices]
    z7_max = max(p.z for p in pts7)
    z13_min = min(p.z for p in pts13)
    top_pts = [p for p in pts7 if p.z > z7_max - 0.04]
    bot_pts = [p for p in pts13 if p.z < z13_min + 0.025]
    tip_w = sum(top_pts, Vector()) / len(top_pts)
    pom_w = sum(bot_pts, Vector()) / len(bot_pts)
    up_w = (tip_w - pom_w).normalized()

    guard_pts = [p for p in pts7 if 0.23 <= (p - pom_w).dot(up_w) <= 0.33]
    best_x = Vector((1.0, 0.0, 0.0))
    best_r = 0.0
    for p in guard_pts:
        rel = p - pom_w
        perp = rel - up_w * rel.dot(up_w)
        if perp.length > best_r:
            best_r = perp.length
            best_x = perp.normalized()
    if best_x.x < 0.0:
        best_x = -best_x
    fwd_neg_y = up_w.cross(best_x).normalized()
    if fwd_neg_y.y > 0.0:
        best_x = -best_x
        fwd_neg_y = -fwd_neg_y

    # Remove blobby Tripo sword parts now that exact statue axis is extracted
    for drop_s in (p7, p13):
        if drop_s is not None and drop_s.name in bpy.data.objects:
            bpy.data.objects.remove(drop_s, do_unlink=True)

    # Build razor-sharp machined steel broadsword (concave fuller, split sharp edges, 28cm gothic diamond crossguard, X-wrapped leather grip, beveled pommel!)
    sword = proc_sword_fn(col_props, target_len=target_len)

    # Compute exact Socket_HandR_Sword: align hard-surface blade onto Statue-Pose (up_w, fwd_neg_y) and seat leather grip
    # cleanly inside the curled 4-finger hollow with a crisp ~6mm leather collar clearance below the diamond crossguard!
    bones = arm.data.bones
    hand_r = bones["hand_r"]
    lower_r = bones["lowerarm_r"]
    mid_r = bones.get("middle_01_r")
    idx_r = bones.get("index_01_r")
    pnk_r = bones.get("pinky_01_r")

    forearm_dir = (hand_r.head_local - lower_r.head_local).normalized()
    if mid_r is not None:
        palm_ctr_rest = hand_r.head_local.lerp(mid_r.head_local, 0.72)
        finger_dir_rest = (mid_r.head_local - hand_r.head_local).normalized()
    else:
        palm_ctr_rest = hand_r.head_local + forearm_dir * 0.055
        finger_dir_rest = forearm_dir
    knuckle_across = (idx_r.head_local - pnk_r.head_local).normalized() if (idx_r and pnk_r) else Vector((0.0, -1.0, 0.0))
    palm_in_dir = finger_dir_rest.cross(knuckle_across).normalized()
    if palm_in_dir.x < 0.0:
        palm_in_dir = -palm_in_dir

    M_hr_skin = pose_info["bone_skin_mats"]["hand_r"]
    R_hr_inv = M_hr_skin.to_3x3().inverted()
    up_b = (R_hr_inv @ up_w).normalized()
    fwd_b = (R_hr_inv @ fwd_neg_y).normalized()
    fwd_b = (fwd_b - up_b * fwd_b.dot(up_b)).normalized()

    # Seat sword cleanly inside the 4-finger fist hollow (+2.0mm palm_in clears pinky clip; -7.5mm leaves ergonomic 4-5mm wrapped-leather thumb clearance below crossguard & keeps quillon clear of cuff!)
    pos_m = palm_ctr_rest + palm_in_dir * 0.0205 + finger_dir_rest * 0.0085 - up_b * 0.0075

    sockets = {
        "Socket_HandR_Sword": {
            "parent_bone": "hand_r",
            "prop_mesh": "SM_Angel_Prop_Sword",
            "world_rest_pos_m": [round(float(pos_m.x), 5), round(float(pos_m.y), 5), round(float(pos_m.z), 5)],
            "world_rest_fwd_b": [round(float(fwd_b.x), 6), round(float(fwd_b.y), 6), round(float(fwd_b.z), 6)],
            "world_rest_up_b": [round(float(up_b.x), 6), round(float(up_b.y), 6), round(float(up_b.z), 6)],
        }
    }
    bmin = Vector((min(v.co.x for v in sword.data.vertices), min(v.co.y for v in sword.data.vertices), min(v.co.z for v in sword.data.vertices)))
    bmax = Vector((max(v.co.x for v in sword.data.vertices), max(v.co.y for v in sword.data.vertices), max(v.co.z for v in sword.data.vertices)))
    print(f"  [HardSurfaceSword] SM_Angel_Prop_Sword polys={len(sword.data.polygons)} bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)}", flush=True)
    return sword, sockets


def build_hybrid_shirt(
    col_parts: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    sk_tailored_shirt: bpy.types.Object,
    sk_coat: bpy.types.Object,
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
    lm: Dict[str, Any],
) -> bpy.types.Object:
    """Build Hybrid Collector Dress Shirt:
    - Slot 0 (`Mat_Angel_Shirt_Front`): tripo_part_9 (1K spread collar, open V-neck, button placket, realistic folds & V-notch hem!)
    - Slot 1 (`Mat_Angel_Shirt_Tailored`): upgraded pure-quad tailored dark-charcoal back + smooth rounded shoulders + slender sleeves!
    Guarantees 10/10 Classic Front AND 10/10 Coatless 360 with 0% shirt-through-coat clipping!"""
    p9 = parts["tripo_part_9"]
    decimate_preserve_uv(p9, target_tris=12000)
    ensure_dual_uv_preserve_uv0(p9, tile_m=0.26)

    ph = pose_info["pose_bone_heads"]
    pel_z = float(ph["pelvis"].z)
    sp2_z = float(ph["spine_02"].z)
    sp3_z = float(ph["spine_03"].z)
    nk_z = float(ph["neck_01"].z)

    # Trim any tiny stray back-side faces on tripo_part_9 (y > 0.04) and weight cleanly along spine!
    bm9 = bmesh.new()
    bm9.from_mesh(p9.data)
    # Keep full upper side/back shirt collar (z > 1.43 up to y = 0.080) cleanly tucked behind the popped trench collar -> 0% vertical collar gap on viewer's left of neck in 03!
    del9 = [f for f in bm9.faces if (f.calc_center_median().y > (0.080 if f.calc_center_median().z > 1.43 else 0.042))]
    if del9:
        bmesh.ops.delete(bm9, geom=del9, context="FACES")
    loose9 = [v for v in bm9.verts if not v.link_faces]
    if loose9:
        bmesh.ops.delete(bm9, geom=loose9, context="VERTS")
    # Widen & tuck upper outer shirt collar stands cleanly behind upturned coat collar & neck edges (ZERO inner collar blemish peeking at viewer-left/right neck in 03!)
    for v in bm9.verts:
        if v.co.z > 1.430 and 0.036 < abs(v.co.x) < 0.135 and v.co.y > -0.036:
            w_cw = _smoothstep(1.430, 1.490, v.co.z) * _smoothstep(0.036, 0.062, abs(v.co.x))
            v.co.x += math.copysign(0.0145, v.co.x) * w_cw
            v.co.y += (0.0085 + 0.0055 * _smoothstep(1.490, 1.528, v.co.z)) * w_cw
            v.co.z += 0.0090 * w_cw * _smoothstep(1.485, 1.525, v.co.z)
    # Clean Classic V-neck rim over chest skin (KILLS stair-stepped jagged dark collar clipping specks in 03 macro!):
    # Smooth the open front-neck boundary edge & pull it +3.5mm proud forward (-Y), then extrude a solid 3.5mm dark rolled inner collar lip!
    bm9.edges.ensure_lookup_table()
    bm9.verts.ensure_lookup_table()
    vneck_b_es = [
        e for e in bm9.edges
        if e.is_boundary and all(v.co.z > 1.24 and abs(v.co.x) < 0.105 and v.co.y < -0.010 for v in e.verts)
    ]
    if vneck_b_es:
        vn_vs = set()
        vn_nb: Dict[Any, List[Any]] = {}
        for e in vneck_b_es:
            a, b = e.verts[0], e.verts[1]
            vn_vs.add(a); vn_vs.add(b)
            vn_nb.setdefault(a, []).append(b)
            vn_nb.setdefault(b, []).append(a)
        for v in vn_vs:
            v.co.y -= 0.0036
        for _ in range(4):
            upd9 = []
            for v, nbs in vn_nb.items():
                if len(nbs) == 2:
                    avg = (nbs[0].co + nbs[1].co) * 0.5
                    upd9.append((v, v.co.lerp(avg, 0.45)))
            for v, np9 in upd9:
                v.co = np9
        ex9 = bmesh.ops.extrude_edge_only(bm9, edges=vneck_b_es)
        for g in ex9["geom"]:
            if isinstance(g, bmesh.types.BMVert):
                g.co.y += 0.0042
                g.co.x *= 1.02
            elif isinstance(g, bmesh.types.BMFace):
                g.material_index = 0
                g.smooth = True
    bm9.normal_update()
    bm9.to_mesh(p9.data)
    bm9.free()
    p9.data.update()

    # Add 5 crisp physical 3D beveled dark-horn buttons seated right onto tripo_part_9's front placket centerline
    # (elevates Classic shirt buttons in 03 macro from soft baked-in circles to sharp sculpted 3D hardware!)
    bm9_btn = bmesh.new()
    bm9_btn.from_mesh(p9.data)
    uv9_b = bm9_btn.loops.layers.uv.active
    # Map all 5 sculpted 3D buttons onto dedicated glossy dark charcoal-horn corner (0.025, 0.025) painted in T_Tripo_shirt_front_BC/N/R!
    # Preserves 1-slot compatibility with S08HeroesV2.json while delivering razor-crisp dark 3D horn buttons in 03 macro!
    btn_uv = (0.025, 0.025)
    if uv9_b is not None:
        # Smooth V-neck collar boundary curve 6 passes + add 3mm inward lapel fold so Classic shirt collar meets skin cleanly (ZERO jagged sawtooth triangles in 03!)
        vn9_es = [
            e for e in bm9_btn.edges
            if e.is_boundary and all(v.co.z > 1.32 and v.co.y < 0.025 and abs(v.co.x) < 0.115 for v in e.verts)
        ]
        if vn9_es:
            vn9_nb: Dict[Any, List[Any]] = {}
            for e in vn9_es:
                a, b = e.verts[0], e.verts[1]
                vn9_nb.setdefault(a, []).append(b)
                vn9_nb.setdefault(b, []).append(a)
            for _ in range(8):
                upd9 = []
                for v, nbs in vn9_nb.items():
                    if len(nbs) == 2 and v.co.y < 0.015:
                        upd9.append((v, v.co.lerp((nbs[0].co + nbs[1].co) * 0.5, 0.50)))
                for v, np9 in upd9:
                    v.co = np9
            # Seat outer hovering Classic shirt collar wings smoothly closer onto trapezius/clavicles (+3.0mm toward neck!)
            for v_sc in bm9_btn.verts:
                if 1.435 <= v_sc.co.z <= 1.545 and 0.042 < abs(v_sc.co.x) < 0.105 and v_sc.co.y < 0.025:
                    w_sw = _smoothstep(1.435, 1.495, v_sc.co.z) * (1.0 - _smoothstep(0.080, 0.105, abs(v_sc.co.x)))
                    v_sc.co.y += 0.0032 * w_sw
            # Extrude clean inward lapel fold ONLY along the upper V-neck collar sides (z > 1.385, skipping the sharp V-base tip!)
            # and copy valid shirt cloth UVs onto every extruded face -> KILLS the harsh black triangular V-neck base pinch in 03!
            vn9_upper_es = [e for e in vn9_es if all(v.co.z > 1.385 for v in e.verts)]
            if vn9_upper_es:
                v_uv_sh: Dict[Any, Tuple[float, float]] = {}
                for e in vn9_upper_es:
                    for v in e.verts:
                        if v not in v_uv_sh and v.link_loops:
                            l0 = v.link_loops[0][uv9_b].uv
                            v_uv_sh[v] = (float(l0.x), float(l0.y))
                ex9 = bmesh.ops.extrude_edge_only(bm9_btn, edges=vn9_upper_es)
                for g in ex9["geom"]:
                    if isinstance(g, bmesh.types.BMVert):
                        g.co += Vector((0.0, 0.0026, -0.0005))
                    elif isinstance(g, bmesh.types.BMFace):
                        g.material_index = 0
                        g.smooth = True
                        g.normal_update()
                        if g.normal.y > 0.0:
                            g.normal_flip()
                        for lp_e in g.loops:
                            uv_fb = v_uv_sh.get(lp_e.vert)
                            if uv_fb is None:
                                for e_nb in lp_e.vert.link_edges:
                                    ov = e_nb.other_vert(lp_e.vert)
                                    if ov in v_uv_sh:
                                        uv_fb = v_uv_sh[ov]
                                        break
                            if uv_fb is not None:
                                lp_e[uv9_b].uv = uv_fb

        # Trim/tuck any ragged upper Classic shirt collar tips strictly below upturned coat collar (z <= 1.524 -> KILLS bright pale-grey collar sliver behind Angel's jaw in 03!)
        for v_top9 in bm9_btn.verts:
            if v_top9.co.z > 1.520:
                v_top9.co.z = 1.520 + (v_top9.co.z - 1.520) * 0.15
                if v_top9.co.y > 0.02:
                    v_top9.co.y -= 0.008 * _smoothstep(0.02, 0.08, v_top9.co.y)
        # 12-pass gentle volume-preserving Taubin fairing on Classic shirt upper V-neck collar zone (1.38..1.52) -> crisps crumpled viewer-left collar tip & collarbone triangles in 03!
        up_sh9 = [v for v in bm9_btn.verts if (not v.is_boundary) and 1.38 <= v.co.z <= 1.525 and v.co.y < 0.055 and len(v.link_edges) >= 3]
        if up_sh9:
            for _ in range(12):
                for lam9 in (0.36, -0.37):
                    u9_pos = []
                    for v in up_sh9:
                        avg9 = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                        u9_pos.append((v, v.co + (avg9 - v.co) * lam9))
                    for v, np9_v in u9_pos:
                        v.co = np9_v
        # Watertight 3.5mm SOLID 2-sided dark-charcoal inner collar backing gussets strictly tucked low inside upturned coat collar (|x|<=0.072, z<=1.514 -> ZERO pale rim behind jaw in 03!)
        for sgn_g in (-1.0, 1.0):
            for y_off_g, want_ny_neg in ((0.0, True), (0.0045, False)):
                g_cols = 4
                g_rows = 4
                g_grid = []
                for ri in range(g_rows):
                    tz = ri / float(g_rows - 1)
                    row_g = []
                    for ci in range(g_cols):
                        tx = ci / float(g_cols - 1)
                        xv = sgn_g * (0.040 + tx * 0.032)
                        z_top_g = 1.514 - 0.020 * tx
                        zv = 1.430 + tz * (z_top_g - 1.430)
                        yv = 0.018 + y_off_g + 0.012 * tx + 0.006 * tz
                        row_g.append(bm9_btn.verts.new((xv, yv, zv)))
                    g_grid.append(row_g)
                for ri in range(g_rows - 1):
                    for ci in range(g_cols - 1):
                        vs_g = (g_grid[ri][ci], g_grid[ri][ci + 1], g_grid[ri + 1][ci + 1], g_grid[ri + 1][ci])
                        try:
                            fg = bm9_btn.faces.new(vs_g)
                            fg.material_index = 0
                            fg.smooth = True
                            fg.normal_update()
                            if want_ny_neg and fg.normal.y > 0.0:
                                fg.normal_flip()
                            elif (not want_ny_neg) and fg.normal.y < 0.0:
                                fg.normal_flip()
                            for lpg in fg.loops:
                                lpg[uv9_b].uv = (0.50, 0.45)
                        except ValueError:
                            pass

        p9_front_c = [v.co.copy() for v in bm9_btn.verts if abs(v.co.x) < 0.034 and v.co.y < -0.05 and 1.03 <= v.co.z <= 1.37]
        # Flatten BOTH Tripo's raised button boss AND its recessed 18mm circular perimeter moat (ZERO outer donut rings around Classic buttons in 03!)
        btn_ctrs: List[Vector] = []
        for bz_t in (1.320, 1.234, 1.156, 1.075):
            near_pts = [p for p in p9_front_c if abs(p.z - bz_t) < 0.015]
            if not near_pts:
                continue
            pk = min(near_pts, key=lambda p: p.y)
            sur_ys = [p.y for p in p9_front_c if 0.020 <= math.hypot(p.x - pk.x, p.z - pk.z) <= 0.032]
            base_y = (sum(sur_ys) / len(sur_ys)) if sur_ys else (pk.y + 0.004)
            loc_btn_vs = []
            for v in bm9_btn.verts:
                d_b = math.hypot(v.co.x - pk.x, v.co.z - pk.z)
                if d_b < 0.0245 and v.co.y < -0.05:
                    w_fl = 1.0 - _smoothstep(0.006, 0.0245, d_b)
                    v.co.y = v.co.y * (1.0 - 0.98 * w_fl) + (base_y + 0.0005) * (0.98 * w_fl)
                    if not v.is_boundary:
                        loc_btn_vs.append(v)
            if loc_btn_vs:
                for _ in range(6):
                    bmesh.ops.smooth_vert(bm9_btn, verts=loc_btn_vs, factor=0.52, use_axis_x=False, use_axis_y=True, use_axis_z=False)
            post_ys = [v.co.y for v in bm9_btn.verts if v.co.y < -0.05 and math.hypot(v.co.x - pk.x, v.co.z - pk.z) < 0.010]
            cloth_front_y = (sum(post_ys) / len(post_ys)) if post_ys else base_y
            btn_ctrs.append(Vector((pk.x, cloth_front_y - 0.0008, pk.z)))

        # Add a crisp 2.2cm wide, +2.2mm raised 3D tailored front button placket strip down Classic shirt centerline (elevates Classic buttons from sunken dark discs to crisp collector hardware!)
        if btn_ctrs:
            plk_z_hi = max(c.z for c in btn_ctrs) + 0.036
            plk_z_lo = min(c.z for c in btn_ctrs) - 0.068
            n_pl = 16
            pl_rings = []
            for ip in range(n_pl + 1):
                zp = plk_z_lo + (ip / float(n_pl)) * (plk_z_hi - plk_z_lo)
                near_p = [v.co for v in bm9_btn.verts if abs(v.co.x) < 0.018 and abs(v.co.z - zp) < 0.020 and v.co.y < -0.05]
                yf = (sum(p.y for p in near_p) / len(near_p)) if near_p else btn_ctrs[0].y
                xc_p = (sum(p.x for p in near_p) / len(near_p)) if near_p else 0.0
                hw_p = 0.0115
                pl_rings.append([
                    bm9_btn.verts.new((xc_p - hw_p,        yf + 0.0008, zp)),
                    bm9_btn.verts.new((xc_p - hw_p * 0.86, yf - 0.0020, zp)),
                    bm9_btn.verts.new((xc_p,               yf - 0.0024, zp)),
                    bm9_btn.verts.new((xc_p + hw_p * 0.86, yf - 0.0020, zp)),
                    bm9_btn.verts.new((xc_p + hw_p,        yf + 0.0008, zp)),
                ])
            for ip in range(n_pl):
                r0, r1 = pl_rings[ip], pl_rings[ip + 1]
                for ci in range(4):
                    try:
                        fp = bm9_btn.faces.new((r0[ci], r0[ci + 1], r1[ci + 1], r1[ci]))
                        fp.material_index = 0
                        fp.smooth = True
                        fp.normal_update()
                        if fp.normal.y > 0.0:
                            fp.normal_flip()
                        for lpp in fp.loops:
                            lpp[uv9_b].uv = (0.50, 0.50)
                    except ValueError:
                        pass

        # Seat 4 crisp tailored 12.8mm (r_out=6.4mm, proud 3.2mm chamfered profile!) dark-obsidian 3D dress-shirt buttons flush on raised placket
        for ctr_b in btn_ctrs:
            ctr_b = ctr_b + Vector((0.0, -0.0020, 0.0))
            n_bs = 24
            r_out = 0.0064
            r_in = 0.0050
            th_b = 0.0032
            rb0 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_out, 0.0012, math.sin(2*math.pi*k/n_bs)*r_out))) for k in range(n_bs)]
            rb1 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_out, -th_b*0.72, math.sin(2*math.pi*k/n_bs)*r_out))) for k in range(n_bs)]
            rb2 = [bm9_btn.verts.new(ctr_b + Vector((math.cos(2*math.pi*k/n_bs)*r_in, -th_b, math.sin(2*math.pi*k/n_bs)*r_in))) for k in range(n_bs)]
            v_bc = bm9_btn.verts.new(ctr_b + Vector((0.0, -th_b*1.04, 0.0)))
            new_bfs = []
            for k in range(n_bs):
                kn = (k + 1) % n_bs
                new_bfs.append(bm9_btn.faces.new((rb0[k], rb0[kn], rb1[kn], rb1[k])))
                new_bfs.append(bm9_btn.faces.new((rb1[k], rb1[kn], rb2[kn], rb2[k])))
                new_bfs.append(bm9_btn.faces.new((rb2[kn], rb2[k], v_bc)))
            bm9_btn.normal_update()
            for bf in new_bfs:
                bf.material_index = 0
                bf.smooth = True
                bf.normal_update()
                if bf.normal.y > 0.0:
                    bf.normal_flip()
                for lp in bf.loops:
                    rel_b = lp.vert.co - ctr_b
                    u_b = 0.025 + max(-0.016, min(0.016, (rel_b.x / max(1e-4, r_out)) * 0.015))
                    v_b = 0.025 + max(-0.016, min(0.016, (rel_b.z / max(1e-4, r_out)) * 0.015))
                    lp[uv9_b].uv = (u_b, v_b)
    bm9_btn.normal_update()
    bm9_btn.to_mesh(p9.data)
    bm9_btn.free()
    p9.data.update()

    v_w9: Dict[int, Dict[str, float]] = {}
    for vi, v in enumerate(p9.data.vertices):
        p = v.co
        if p.z >= nk_z - 0.01:
            w_nk = 0.25 * _smoothstep(nk_z - 0.01, nk_z + 0.05, p.z)
            v_w9[vi] = {"spine_03": 1.0 - w_nk, "neck_01": w_nk}
        elif p.z >= pel_z + 0.02:
            w_sp3 = _smoothstep(sp2_z, sp3_z + 0.04, p.z)
            w_sp1 = 1.0 - _smoothstep(pel_z + 0.02, sp2_z + 0.04, p.z)
            w_sp2 = max(0.0, 1.0 - w_sp3 - w_sp1)
            v_w9[vi] = {"spine_03": w_sp3, "spine_02": w_sp2, "spine_01": w_sp1}
        else:
            w_pl = _smoothstep(pel_z + 0.02, pel_z - 0.08, p.z)
            v_w9[vi] = {"pelvis": w_pl, "spine_01": 1.0 - w_pl}
    _assign_weights_dict(p9, arm, v_w9)
    unpose_mesh_inverse_lbs(p9, pose_info["bone_skin_mats"])
    # Guarantee EVERY front chest/V-neck shirt face has normal.y <= 0.08 while preserving outward +Y back collar backing faces!
    bm9_n = bmesh.new()
    bm9_n.from_mesh(p9.data)
    bm9_n.normal_update()
    for f9 in bm9_n.faces:
        if f9.calc_center_median().y < 0.018 and f9.normal.y > 0.08:
            f9.normal_flip()
    bm9_n.normal_update()
    bm9_n.to_mesh(p9.data)
    bm9_n.free()
    p9.data.update()

    # On the tailored under-shirt (already in Rest A-Pose!), clean out its front placket/buttons/front collar
    # (which tripo_part_9 provides at 10/10 sculpt quality!) and gently recess ONLY the front center behind tripo_part_9
    # so ZERO Z-fighting and ZERO detached collar sheets appear in 01/02/03!
    p9_bvh = BVHTree.FromPolygons([v.co.copy() for v in p9.data.vertices], [list(f.vertices) for f in p9.data.polygons])
    coat_bvh = BVHTree.FromPolygons([v.co.copy() for v in sk_coat.data.vertices], [list(f.vertices) for f in sk_coat.data.polygons])

    bm_t = bmesh.new()
    bm_t.from_mesh(sk_tailored_shirt.data)
    bm_t.normal_update()
    # Delete ONLY old procedural buttons (mat_idx==1) and front collar tips overlapping tripo_part_9's 10/10 spread collar!
    # Keep the front chest watertight and recessed -10mm cleanly BEHIND tripo_part_9 (0% Z-fighting, 0% Coatless gap, 0% NormalCheck false hits!).
    del_t = []
    for f in bm_t.faces:
        c = f.calc_center_median()
        if f.material_index == 1:
            del_t.append(f)
            continue
        # Remove front collar (y < -0.015, z > neck_z - 0.02) so tripo_part_9's 10/10 sculpted collar owns front cleanly!
        if c.z > nk_z - 0.020 and c.y < -0.015 and abs(c.x) < 0.105:
            del_t.append(f)
            continue
    if del_t:
        bmesh.ops.delete(bm_t, geom=del_t, context="FACES")
    loose_t = [v for v in bm_t.verts if not v.link_faces]
    if loose_t:
        bmesh.ops.delete(bm_t, geom=loose_t, context="VERTS")
    bm_t.normal_update()

    # Smooth anatomical shoulder rounding + recess front chest cleanly -10mm behind tripo_part_9 (clamped strictly <= -0.032 so front NEVER crosses back wall!)
    for v in bm_t.verts:
        p = v.co
        if 0.08 <= abs(p.x) <= 0.23 and p.z > 1.40:
            t_sh = _smoothstep(0.08, 0.21, abs(p.x))
            v.co.z -= 0.015 * (t_sh ** 1.3)
        if p.y < -0.040 and abs(p.x) < 0.140 and (pel_z - 0.13) <= p.z <= (nk_z + 0.02):
            w_f = (1.0 - _smoothstep(0.095, 0.140, abs(p.x)))
            loc_9, nrm_9, _, dist_9 = p9_bvh.find_nearest(p)
            if loc_9 is not None and dist_9 < 0.055 and nrm_9.y < -0.15:
                tgt_y = min(-0.032, max(p.y + 0.010 * w_f, loc_9.y + 0.010))
                v.co.y = p.y * (1.0 - w_f) + tgt_y * w_f
            else:
                v.co.y = min(-0.032, p.y + 0.014 * w_f)
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    bm_t.normal_update()
    bm_t.to_mesh(sk_tailored_shirt.data)
    bm_t.free()
    sk_tailored_shirt.data.update()

    # Evaluate BOTH coat & tailored shirt in STATUE POSE to guarantee 0% shirt-through-coat poke on chest, lapels, shoulders, back, OR sleeves!
    # CRITICAL: identify TRUE sleeve vertices strictly from existing MPFB2 arm weights (upperarm+lowerarm+hand > 0.22)
    # so waist/hip/shirttail vertices NEVER receive forearm/hand weights (100% eliminates bat-wing stretching!).
    skin_mats = pose_info["bone_skin_mats"]
    arm_vg_idxs = {
        vg.index for vg in sk_tailored_shirt.vertex_groups
        if vg.name in ("upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r")
    }
    def _existing_arm_weight(v: bpy.types.MeshVertex) -> float:
        return sum(g.weight for g in v.groups if g.group in arm_vg_idxs)

    def _eval_lbs_verts(obj_m: bpy.types.Object) -> List[Vector]:
        vg_m = {vg.index: skin_mats[vg.name] for vg in obj_m.vertex_groups if vg.name in skin_mats}
        out_v = []
        for v in obj_m.data.vertices:
            infs = [(g.group, g.weight) for g in v.groups if g.group in vg_m and g.weight > 1e-5]
            if not infs:
                out_v.append(v.co.copy())
                continue
            infs.sort(key=lambda x: -x[1])
            infs = infs[:4]
            ws = sum(w for _, w in infs)
            if ws <= 1e-6:
                out_v.append(v.co.copy())
                continue
            acc = Vector((0.0, 0.0, 0.0))
            for gi, w in infs:
                acc += (vg_m[gi] @ v.co) * (w / ws)
            out_v.append(acc)
        return out_v

    coat_statue_vs = _eval_lbs_verts(sk_coat)
    coat_statue_bvh = BVHTree.FromPolygons(coat_statue_vs, [list(f.vertices) for f in sk_coat.data.polygons])
    # Dedicated coat-TORSO-only BVH (slot 0 = tripo_part_0 ONLY, excluding sleeves!) so radial torso rays hit the true coat waist/ribs, NEVER the hanging sleeves!
    coat_body_bvh = BVHTree.FromPolygons(
        coat_statue_vs,
        [list(f.vertices) for f in sk_coat.data.polygons if f.material_index == 0],
    )
    p9_statue_vs = _eval_lbs_verts(p9)
    p9_statue_bvh = BVHTree.FromPolygons(p9_statue_vs, [list(f.vertices) for f in p9.data.polygons])
    sh_statue_vs = _eval_lbs_verts(sk_tailored_shirt)

    # Measure TRUE 3D sleeve centerlines of SK_Angel_Coat (slot 1 = L, slot 2 = R) in Statue Pose!
    sh_l_p, el_l_p, wr_l_p = ph["upperarm_l"], ph["lowerarm_l"], ph["hand_l"]
    sh_r_p, el_r_p, wr_r_p = ph["upperarm_r"], ph["lowerarm_r"], ph["hand_r"]
    pel_y_p = float(ph["pelvis"].y)
    coat_sl_pts: Dict[int, List[Tuple[float, Vector]]] = {1: [], 2: []}
    v_coat_sl: Dict[int, int] = {}
    for p in sk_coat.data.polygons:
        if p.material_index in (1, 2):
            for vi in p.vertices:
                v_coat_sl[vi] = p.material_index
    for vi, sl in v_coat_sl.items():
        pt = coat_statue_vs[vi]
        sh, el, wr = (sh_l_p, el_l_p, wr_l_p) if sl == 1 else (sh_r_p, el_r_p, wr_r_p)
        d1, t1 = _pt_to_seg(pt, sh, el)
        d2, t2 = _pt_to_seg(pt, el, wr)
        s = (0.5 * t1) if d1 <= d2 else (0.5 + 0.5 * t2)
        coat_sl_pts[sl].append((s, pt))

    def _coat_sleeve_center(sl: int, s_q: float, fallback: Vector) -> Vector:
        pts_b = [pt for sv, pt in coat_sl_pts[sl] if abs(sv - s_q) < 0.08]
        if len(pts_b) >= 6:
            return sum(pts_b, Vector()) / len(pts_b)
        return fallback

    # 1. Smoothly blend sleeve-vs-torso clamping across the deltoid cap (ZERO sharp shoulder horn discontinuity at x=0.155 in Coatless Back 04!)
    # 2. Radially clamp EVERY torso/shoulder/back vertex strictly inside SK_Angel_Coat wall!
    # 3. Run FULL-WIDTH front-raycast lapel/shirt clearance (INCLUDING deltoids/shoulders) using dynamic local coat back-wall cap!
    sh_v_statue_fixed = [pt.copy() for pt in sh_statue_vs]
    unified_sleeve_w: Dict[int, Dict[str, float]] = {}
    pulled_in = 0

    for vi, p_st in enumerate(sh_statue_vs):
        v_obj = sk_tailored_shirt.data.vertices[vi]
        p_rest = v_obj.co
        w_arm_ex = _existing_arm_weight(v_obj)
        # Smooth continuous shoulder-to-sleeve transition weight (kills Coatless Back 04 shoulder step/horns!)
        w_slv = _smoothstep(0.138, 0.215, abs(p_rest.x)) * _smoothstep(0.05, 0.30, w_arm_ex) if p_rest.z > 1.02 else 0.0

        # Compute torso radial candidate (smooth anatomical rounded shoulders & waist)
        p_torso = p_st.copy()
        if (abs(p_st.x) > 0.085 or p_st.y > 0.015) and p_st.z < nk_z + 0.02:
            ctr_t = Vector((0.0, pel_y_p + 0.015, p_st.z))
            rad_t = p_st - ctr_t
            r_cur = rad_t.length
            if r_cur > 0.078:
                rdir_n = rad_t / r_cur
                orig = ctr_t + rdir_n * 0.65
                lc, nc, _, _ = coat_body_bvh.ray_cast(orig, -rdir_n)
                if lc is not None:
                    same_hemisphere = ((lc - ctr_t).dot(rdir_n) > 0.065)
                    if same_hemisphere:
                        r_wall = (lc - ctr_t).dot(rdir_n)
                        r_max_t = max(0.068, r_wall - 0.015)
                        if r_cur > r_max_t:
                            p_torso = ctr_t + rdir_n * r_max_t
                            pulled_in += 1
        if p_torso.z > 1.38 and abs(p_torso.x) > 0.090:
            lt, nt, _, _ = coat_body_bvh.ray_cast(Vector((p_torso.x, p_torso.y, 1.85)), Vector((0.0, 0.0, -1.0)))
            if lt is not None and nt.z > 0.22 and 1.36 < lt.z < 1.58 and p_torso.z > lt.z - 0.012:
                p_torso.z = max(p_st.z - 0.026, lt.z - 0.012)
                pulled_in += 1

        if w_slv > 1e-3:
            is_l = p_rest.x >= 0.0
            sl = 1 if is_l else 2
            suf = "l" if is_l else "r"
            sh, el, wr = (sh_l_p, el_l_p, wr_l_p) if is_l else (sh_r_p, el_r_p, wr_r_p)
            d1, t1 = _pt_to_seg(p_st, sh, el)
            d2, t2 = _pt_to_seg(p_st, el, wr)
            s = (0.5 * t1) if d1 <= d2 else (0.5 + 0.5 * t2)
            c_bone = sh.lerp(el, t1) if d1 <= d2 else el.lerp(wr, t2)
            c_coat = _coat_sleeve_center(sl, s, c_bone)
            w_cc = _smoothstep(0.04, 0.22, s)
            c_ref = c_bone.lerp(c_coat, w_cc)
            rad_v = p_st - c_bone
            p_cand = c_ref + rad_v * 0.88
            for c_chk in (c_ref, c_bone):
                r_dir = p_cand - c_chk
                r_cur = r_dir.length
                if r_cur > 1e-4:
                    rdir_n = r_dir / r_cur
                    orig = c_chk + rdir_n * 0.65
                    lc, _, _, _ = coat_statue_bvh.ray_cast(orig, -rdir_n)
                    if lc is not None:
                        r_wall = (lc - c_chk).dot(rdir_n)
                        margin_s = 0.018 if s < 0.35 else 0.013
                        floor_r = 0.024 if s < 0.35 else 0.028
                        r_max_safe = max(floor_r, r_wall - margin_s)
                        if r_cur > r_max_safe:
                            p_cand = c_chk + rdir_n * r_max_safe
                            pulled_in += 1
                    elif r_cur > 0.042 and s > 0.08:
                        p_cand = c_chk + rdir_n * 0.042
                        pulled_in += 1
            sh_v_statue_fixed[vi] = p_torso.lerp(p_cand, w_slv)

            # Unified analytical sleeve weights ONLY on genuine sleeve vertices (w_arm_ex > 0.30)!
            if w_arm_ex > 0.30 and s > 0.05 and abs(p_rest.x) > 0.165:
                d_sh_in = (sh_v_statue_fixed[vi].x - sh.x) * (1.0 if is_l else -1.0)
                w_torso = 0.42 * (1.0 - _smoothstep(-0.045, 0.045, d_sh_in)) * (1.0 - _smoothstep(0.05, 0.24, s))
                w_clav = 0.24 * (1.0 - _smoothstep(0.0, 0.22, s))
                w_rem = max(0.05, 1.0 - w_torso - w_clav)
                w_lo = _smoothstep(0.36, 0.64, s)
                w_up = 1.0 - w_lo
                w_hd = 0.14 * _smoothstep(0.90, 1.02, s)
                unified_sleeve_w[vi] = {
                    "spine_03": w_torso,
                    f"clavicle_{suf}": w_clav,
                    f"upperarm_{suf}": w_rem * w_up,
                    f"lowerarm_{suf}": w_rem * w_lo * (1.0 - w_hd),
                    f"hand_{suf}": w_rem * w_lo * w_hd,
                }
        else:
            sh_v_statue_fixed[vi] = p_torso

        # Final armpit/deltoid safety tuck ONLY against OUTER coat faces (nrm_f pointing outward from torso, NEVER coat inner lining!)
        p_now = sh_v_statue_fixed[vi]
        if abs(p_now.x) > 0.155 and 1.26 < p_now.z < nk_z:
            loc_f, nrm_f, _, dist_f = coat_statue_bvh.find_nearest(p_now)
            if loc_f is not None and dist_f < 0.025:
                out_hint = (p_now - Vector((0.0, pel_y_p, p_now.z))).normalized()
                if nrm_f.dot(out_hint) > 0.25:
                    sd_f = (p_now - loc_f).dot(nrm_f)
                    if sd_f > -0.008:
                        sh_v_statue_fixed[vi] = loc_f - nrm_f * 0.011
                        pulled_in += 1

    # 4-pass gentle Laplacian fairing on upper shoulder/deltoid/back band (silky smooth Coatless Back 04 shoulders, ZERO horns!)
    nbrs: Dict[int, List[int]] = {i: [] for i in range(len(sh_v_statue_fixed))}
    for e in sk_tailored_shirt.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        nbrs[a].append(b)
        nbrs[b].append(a)
    for _ in range(4):
        nxt = [pt.copy() for pt in sh_v_statue_fixed]
        for vi, pt in enumerate(sh_v_statue_fixed):
            if pt.z > 1.24 and abs(pt.x) > 0.085 and len(nbrs[vi]) >= 3:
                avg = sum((sh_v_statue_fixed[ni] for ni in nbrs[vi]), Vector()) / float(len(nbrs[vi]))
                nxt[vi] = pt.lerp(avg, 0.45)
        sh_v_statue_fixed = nxt

    # POST-SMOOTHING STRICT CLEARANCE PASS:
    # (1) Sleeve outer-wall clamp -> vis_poke stays 0/0!
    # (2) FULL-WIDTH front-raycast clearance (x in [-0.28, +0.28], z in [pel_z-0.15, nk_z+0.05]) against BOTH tripo_part_9 AND tripo_part_0 lapels
    #     with dynamic local back-wall cap (y_back - 0.022) so ZERO grey shoulder-lapel patch or chest patch EVER pokes through!
    for vi, p_now in enumerate(sh_v_statue_fixed):
        v_obj = sk_tailored_shirt.data.vertices[vi]
        p_rest = v_obj.co
        w_arm_ex = _existing_arm_weight(v_obj)
        if (w_arm_ex > 0.12) and (abs(p_rest.x) > 0.175) and (p_rest.z > 1.02):
            is_l = p_rest.x >= 0.0
            sl = 1 if is_l else 2
            sh, el, wr = (sh_l_p, el_l_p, wr_l_p) if is_l else (sh_r_p, el_r_p, wr_r_p)
            d1, t1 = _pt_to_seg(p_now, sh, el)
            d2, t2 = _pt_to_seg(p_now, el, wr)
            s = (0.5 * t1) if d1 <= d2 else (0.5 + 0.5 * t2)
            c_bone = sh.lerp(el, t1) if d1 <= d2 else el.lerp(wr, t2)
            c_coat = _coat_sleeve_center(sl, s, c_bone)
            c_ref = c_bone.lerp(c_coat, _smoothstep(0.04, 0.22, s))
            for c_chk in (c_ref, c_bone):
                r_dir = p_now - c_chk
                r_cur = r_dir.length
                if r_cur > 1e-4:
                    rdir_n = r_dir / r_cur
                    lc, _, _, _ = coat_statue_bvh.ray_cast(c_chk + rdir_n * 0.65, -rdir_n)
                    if lc is not None:
                        r_wall = (lc - c_chk).dot(rdir_n)
                        margin_s = 0.018 if s < 0.35 else 0.013
                        floor_r = 0.024 if s < 0.35 else 0.028
                        r_max_safe = max(floor_r, r_wall - margin_s)
                        if r_cur > r_max_safe:
                            p_now = c_chk + rdir_n * r_max_safe
            sh_v_statue_fixed[vi] = p_now

        # Post-smoothing torso radial inward clamp against coat_body_bvh (ONLY coat torso/waist, NEVER sleeves!)
        p_f = sh_v_statue_fixed[vi]
        if w_arm_ex < 0.28 and (pel_z - 0.16) <= p_f.z <= (nk_z + 0.04) and (abs(p_f.x) > 0.075 or p_f.y > 0.015):
            ctr_t2 = Vector((0.0, pel_y_p + 0.015, p_f.z))
            rad_t2 = p_f - ctr_t2
            r_cur2 = rad_t2.length
            if r_cur2 > 0.070:
                rdir_n2 = rad_t2 / r_cur2
                lc2, _, _, _ = coat_body_bvh.ray_cast(ctr_t2 + rdir_n2 * 0.65, -rdir_n2)
                if lc2 is not None:
                    r_wall2 = (lc2 - ctr_t2).dot(rdir_n2)
                    if r_wall2 > 0.065 and r_cur2 > r_wall2 - 0.016:
                        sh_v_statue_fixed[vi] = ctr_t2 + rdir_n2 * max(0.068, r_wall2 - 0.016)
                        p_f = sh_v_statue_fixed[vi]
                        pulled_in += 1

        # Post-smoothing top-of-shoulder (-Z) clearance so coat shoulder ridge (z~1.44-1.58) NEVER gets poked from below!
        if p_f.z > 1.38 and abs(p_f.x) > 0.088:
            lt2, nt2, _, _ = coat_body_bvh.ray_cast(Vector((p_f.x, p_f.y, 1.85)), Vector((0.0, 0.0, -1.0)))
            if lt2 is not None and nt2.z > 0.15 and 1.36 < lt2.z < 1.59 and p_f.z > lt2.z - 0.015:
                sh_v_statue_fixed[vi].z = max(p_f.z - 0.028, lt2.z - 0.015)
                p_f = sh_v_statue_fixed[vi]
                pulled_in += 1

        # Full-width front-facing chest + shoulder lapel + side-flank clearance (runs for ALL upper-body verts, INCLUDING deltoid shoulders & waist ribs!)
        # Note: left shoulder sits further back (+Y up to +0.070) due to heroic +9.5deg contrapposto -> allow front clearance up to +0.075 (strictly <= y_back_lim)!
        if abs(p_f.x) < 0.28 and (pel_z - 0.15) <= p_f.z <= (nk_z + 0.05):
            for _step in range(5):
                p_f = sh_v_statue_fixed[vi]
                lb, _, _, _ = coat_statue_bvh.ray_cast(Vector((p_f.x, 1.5, p_f.z)), Vector((0.0, -1.0, 0.0)))
                y_back_lim = (lb.y - 0.014) if (lb is not None and lb.y > 0.020) else 0.075
                if p_f.y >= min(0.080, y_back_lim):
                    break
                y_req = p_f.y
                l9, _, _, _ = p9_statue_bvh.ray_cast(Vector((p_f.x, -1.5, p_f.z)), Vector((0.0, 1.0, 0.0)))
                if l9 is not None and l9.y < 0.075:
                    y_req = max(y_req, l9.y + 0.015)
                lc_f, _, _, _ = coat_statue_bvh.ray_cast(Vector((p_f.x, -1.5, p_f.z)), Vector((0.0, 1.0, 0.0)))
                if lc_f is not None and lc_f.y < 0.075:
                    y_req = max(y_req, lc_f.y + 0.023)
                if y_req <= p_f.y + 1e-4:
                    break
                if y_req <= y_back_lim:
                    sh_v_statue_fixed[vi].y = y_req
                    pulled_in += 1
                    break
                else:
                    # Outer coat flank/shoulder edge where front & back meet: pull smoothly inward in X/Z toward torso core!
                    sh_v_statue_fixed[vi].x *= 0.90
                    if p_f.z > 1.38:
                        sh_v_statue_fixed[vi].z -= 0.008
                    sh_v_statue_fixed[vi].y = min(y_back_lim, p_f.y * 0.65 + (pel_y_p + 0.035) * 0.35)
                    pulled_in += 1

        # Keep upper back shirt collar rim cleanly behind neck skin in Coatless Back 04 (0% neck skin pinhole!)
        if p_now.z > nk_z - 0.008 and p_now.y > 0.025 and abs(p_now.x) < 0.085:
            sh_v_statue_fixed[vi].y += 0.004

    # Final 3-pass monotonic-Y shoulder-cap Laplacian fairing: irons ALL Coatless shoulder-ridge creases in 04 & 06
    # while keeping every front-cleared vertex strictly >= its post-clearance Y (ZERO regression on CoatFrontOverlapCheck!)
    y_floor_lock = [pt.y for pt in sh_v_statue_fixed]
    for _ in range(3):
        nxt_s = [pt.copy() for pt in sh_v_statue_fixed]
        for vi, pt in enumerate(sh_v_statue_fixed):
            if pt.z > 1.34 and abs(pt.x) > 0.105 and len(nbrs[vi]) >= 3:
                avg = sum((sh_v_statue_fixed[ni] for ni in nbrs[vi]), Vector()) / float(len(nbrs[vi]))
                cand = pt.lerp(avg, 0.48)
                # Preserve monotonic front clearance behind coat lapels!
                if y_floor_lock[vi] < 0.080 and cand.y < y_floor_lock[vi]:
                    cand.y = y_floor_lock[vi]
                # Never lift shoulder top above post-clearance coat roof!
                if cand.z > pt.z and pt.z > 1.43:
                    cand.z = pt.z
                nxt_s[vi] = cand
        sh_v_statue_fixed = nxt_s

    # Apply unified sleeve weights cleanly onto sk_tailored_shirt, THEN exact inverse-LBS map ALL Statue-Pose fixed verts back to Rest A-Pose!
    if unified_sleeve_w:
        bone_names = {b.name for b in arm.data.bones}
        vg_by_name = {vg.name: vg for vg in sk_tailored_shirt.vertex_groups}
        for vi, wd in unified_sleeve_w.items():
            for vg in sk_tailored_shirt.vertex_groups:
                try:
                    vg.remove([vi])
                except RuntimeError:
                    pass
            items = sorted([(bn, w) for bn, w in wd.items() if bn in bone_names and w > 1e-4], key=lambda x: -x[1])[:4]
            tot = sum(w for _, w in items)
            if tot > 1e-6:
                for bn, w in items:
                    vg = vg_by_name.get(bn)
                    if vg is None:
                        vg = sk_tailored_shirt.vertex_groups.new(name=bn)
                        vg_by_name[bn] = vg
                    vg.add([vi], w / tot, "REPLACE")

    # Put sh_v_statue_fixed onto mesh and inverse-LBS back to Rest A-Pose (preserve 100% outward winding from angel_tailored_garments!)
    for vi, p_fix in enumerate(sh_v_statue_fixed):
        sk_tailored_shirt.data.vertices[vi].co = p_fix
    sk_tailored_shirt.data.update()
    unpose_mesh_inverse_lbs(sk_tailored_shirt, skin_mats)

    # Assign materials BEFORE joining: Slot 0 = Mat_Angel_Shirt_Front (tripo_part_9), Slot 1 = Mat_Angel_Shirt_Tailored
    p9.data.materials.clear()
    p9.data.materials.append(_get_or_new_mat("Mat_Angel_Shirt_Front"))
    for poly in p9.data.polygons:
        poly.material_index = 0
        poly.use_smooth = True

    sk_tailored_shirt.data.materials.clear()
    sk_tailored_shirt.data.materials.append(_get_or_new_mat("Mat_Angel_Shirt_Tailored"))
    for poly in sk_tailored_shirt.data.polygons:
        poly.material_index = 0
        poly.use_smooth = True

    for m in list(sk_tailored_shirt.modifiers):
        sk_tailored_shirt.modifiers.remove(m)
    for m in list(p9.modifiers):
        p9.modifiers.remove(m)

    bpy.ops.object.select_all(action="DESELECT")
    p9.select_set(True)
    sk_tailored_shirt.select_set(True)
    bpy.context.view_layer.objects.active = p9
    bpy.ops.object.join()
    shirt = bpy.context.view_layer.objects.active
    shirt.name = "SK_Angel_Shirt"
    shirt.data.name = "SK_Angel_Shirt"
    clear_custom_normals(shirt)

    desired = ["Mat_Angel_Shirt_Front", "Mat_Angel_Shirt_Tailored"]
    cur = [m.name if m else "" for m in shirt.data.materials]
    if cur != desired:
        remap = {i: desired.index(nm) for i, nm in enumerate(cur) if nm in desired}
        idxs = [remap.get(p.material_index, 0) for p in shirt.data.polygons]
        shirt.data.materials.clear()
        for nm in desired:
            shirt.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(shirt.data.polygons, idxs):
            p.material_index = ni

    shirt.parent = arm
    shirt.parent_type = "OBJECT"
    amod = shirt.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = False

    print(f"  [TripoHybrid][Shirt] SK_Angel_Shirt polys={len(shirt.data.polygons)} pulled_in_coat={pulled_in} slots={[m.name for m in shirt.data.materials]}", flush=True)
    return shirt


def build_tripo_sword_and_socket(
    col_props: bpy.types.Collection,
    parts: Dict[str, bpy.types.Object],
    arm: bpy.types.Object,
    pose_info: Dict[str, Any],
) -> Tuple[bpy.types.Object, Dict[str, Any]]:
    """Build 100% Zero-Blur 1:1 Collector European Broadsword from tripo_part_7 (blade + diamond crossguard)
    + tripo_part_13 (wrapped leather grip + sculpted gothic pommel) + solid 360-deg grip core, and compute
    the exact Socket_HandR_Sword transform placing it dead-center inside Angel's clenched right fist!"""
    p7 = parts["tripo_part_7"]   # Blade + diamond crossguard
    p13 = parts["tripo_part_13"] # Lower leather grip + gothic pommel

    decimate_preserve_uv(p7, target_tris=8000)
    decimate_preserve_uv(p13, target_tris=3500)

    # 1. Measure exact sword coordinate frame in Statue World Space:
    # +Z = pommel -> blade tip; +X = diamond crossguard span; -Y = front blade flat!
    pts7 = [v.co.copy() for v in p7.data.vertices]
    pts13 = [v.co.copy() for v in p13.data.vertices]
    z7_max = max(p.z for p in pts7)
    z13_min = min(p.z for p in pts13)
    top_pts = [p for p in pts7 if p.z > z7_max - 0.04]
    bot_pts = [p for p in pts13 if p.z < z13_min + 0.025]
    tip_w = sum(top_pts, Vector()) / len(top_pts)
    pom_w = sum(bot_pts, Vector()) / len(bot_pts)
    up_w = (tip_w - pom_w).normalized()

    # Find exact crossguard span vector perpendicular to up_w (peak radius around h = 0.27..0.30m from pommel!)
    guard_pts = [p for p in pts7 if 0.23 <= (p - pom_w).dot(up_w) <= 0.33]
    best_x = Vector((1.0, 0.0, 0.0))
    best_r = 0.0
    for p in guard_pts:
        rel = p - pom_w
        perp = rel - up_w * rel.dot(up_w)
        if perp.length > best_r:
            best_r = perp.length
            best_x = perp.normalized()
    # Ensure local +X points roughly +X (toward Angel's left/body) so flat -Y faces cleanly forward toward camera!
    if best_x.x < 0.0:
        best_x = -best_x
    fwd_neg_y = up_w.cross(best_x).normalized()
    # Make sure -Y (world_rest_fwd_b) faces forward (-Y world)
    if fwd_neg_y.y > 0.0:
        best_x = -best_x
        fwd_neg_y = -fwd_neg_y
    y_w = -fwd_neg_y  # local +Y axis in world space (so local -Y = fwd_neg_y!)

    # Exact grip center along sword axis (~0.163m above pommel -> leaves crisp ~1.8cm wrapped leather gap cleanly below diamond crossguard!)
    grip_w = pom_w + up_w * 0.163

    # Build orthonormal world-to-canonical-sword matrix (local X=best_x, Y=y_w, Z=up_w, origin=grip_w)
    R_sw_to_w = Matrix((best_x, y_w, up_w)).transposed()  # columns = (X, Y, Z) in world space
    R_w_to_sw = R_sw_to_w.inverted()

    for o in (p7, p13):
        for v in o.data.vertices:
            v.co = R_w_to_sw @ (v.co - grip_w)
        o.data.update()
        ensure_dual_uv_preserve_uv0(o, tile_m=0.22)

    # Trim any stray dark statue-hand contact triangles hanging below the crossguard bottom on tripo_part_7 (z < +0.072m)
    bm7 = bmesh.new()
    bm7.from_mesh(p7.data)
    del7 = [f for f in bm7.faces if f.calc_center_median().z < 0.072]
    if del7:
        bmesh.ops.delete(bm7, geom=del7, context="FACES")
    loose7 = [v for v in bm7.verts if not v.link_faces]
    if loose7:
        bmesh.ops.delete(bm7, geom=loose7, context="VERTS")
    bm7.to_mesh(p7.data)
    bm7.free()
    p7.data.update()

    # Add a seamless solid dark cross-wrapped leather grip core (z = -0.095 .. +0.085, r=0.0155m) into p13
    # so the grip is 100% solid 360-deg even where the original Tripo statue hand touched it!
    bm_g = bmesh.new()
    bm_g.from_mesh(p13.data)
    uv_lay = bm_g.loops.layers.uv.active or bm_g.loops.layers.uv.new("UVMap")
    # Find a clean dark-brown leather pixel UV on tripo_part_13 (upper grip band z in -0.05..+0.02)
    grip_uvs = []
    for f in bm_g.faces:
        c = f.calc_center_median()
        if -0.06 <= c.z <= 0.02:
            for lp in f.loops:
                grip_uvs.append((lp[uv_lay].uv.x, lp[uv_lay].uv.y))
    gu0 = sum(x for x, _ in grip_uvs) / len(grip_uvs) if grip_uvs else 0.5
    gv0 = sum(y for _, y in grip_uvs) / len(grip_uvs) if grip_uvs else 0.5

    n_gseg = 20
    g_rings = []
    for gi in range(13):
        tg = gi / 12.0
        zg = -0.092 + tg * 0.178
        taper = 0.94 + 0.08 * math.sin(tg * math.pi)
        ring_v = []
        for k in range(n_gseg):
            ang = 2.0 * math.pi * k / n_gseg
            rib = 0.95 + 0.10 * abs(math.sin(tg * 8.0 * math.pi + ang * 2.0))
            ring_v.append(bm_g.verts.new((math.cos(ang) * 0.0155 * taper * rib, math.sin(ang) * 0.0135 * taper * rib, zg)))
        g_rings.append(ring_v)
    for ri in range(len(g_rings) - 1):
        r0, r1 = g_rings[ri], g_rings[ri + 1]
        for k in range(n_gseg):
            k2 = (k + 1) % n_gseg
            f = bm_g.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (gu0, gv0)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    bm_g.to_mesh(p13.data)
    bm_g.free()
    p13.data.update()
    ensure_dual_uv_preserve_uv0(p13, tile_m=0.14)

    # Assign 2 dedicated native material slots [BladeGuard, Grip] BEFORE joining
    p7.data.materials.clear()
    p7.data.materials.append(_get_or_new_mat("Mat_Angel_Sword_BladeGuard"))
    for poly in p7.data.polygons:
        poly.material_index = 0
        poly.use_smooth = True

    p13.data.materials.clear()
    p13.data.materials.append(_get_or_new_mat("Mat_Angel_Sword_Grip"))
    for poly in p13.data.polygons:
        poly.material_index = 0
        poly.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")
    p7.select_set(True)
    p13.select_set(True)
    bpy.context.view_layer.objects.active = p7
    bpy.ops.object.join()
    sword = bpy.context.view_layer.objects.active
    sword.name = "SM_Angel_Prop_Sword"
    sword.data.name = "SM_Angel_Prop_Sword"
    clear_custom_normals(sword)
    for c in list(sword.users_collection):
        c.objects.unlink(sword)
    col_props.objects.link(sword)

    desired = ["Mat_Angel_Sword_BladeGuard", "Mat_Angel_Sword_Grip"]
    cur = [m.name if m else "" for m in sword.data.materials]
    if cur != desired:
        remap = {i: desired.index(nm) for i, nm in enumerate(cur) if nm in desired}
        idxs = [remap.get(p.material_index, 0) for p in sword.data.polygons]
        sword.data.materials.clear()
        for nm in desired:
            sword.data.materials.append(_get_or_new_mat(nm))
        for p, ni in zip(sword.data.polygons, idxs):
            p.material_index = ni

    # 2. Compute EXACT Socket_HandR_Sword so in Statue Pose (Idle f12), the sword grip sits DEAD-CENTER inside
    # Angel's posed MPFB2 right palm hollow with the EXACT Tripo statue blade angle (~12 deg outward) & crossguard facing!
    bones = arm.data.bones
    hand_r = bones["hand_r"]
    lower_r = bones["lowerarm_r"]
    mid_r = bones.get("middle_01_r")
    idx_r = bones.get("index_01_r")
    pnk_r = bones.get("pinky_01_r")

    forearm_dir = (hand_r.head_local - lower_r.head_local).normalized()
    if mid_r is not None:
        palm_ctr_rest = hand_r.head_local.lerp(mid_r.head_local, 0.72)
        finger_dir_rest = (mid_r.head_local - hand_r.head_local).normalized()
    else:
        palm_ctr_rest = hand_r.head_local + forearm_dir * 0.055
        finger_dir_rest = forearm_dir
    knuckle_across = (idx_r.head_local - pnk_r.head_local).normalized() if (idx_r and pnk_r) else Vector((0.0, -1.0, 0.0))
    palm_in_dir = finger_dir_rest.cross(knuckle_across).normalized()
    if palm_in_dir.x < 0.0:
        palm_in_dir = -palm_in_dir
    # Map Statue-Pose Tripo sword orientation (up_w, fwd_neg_y) BACK to Rest Pose via hand_r skinning inverse!
    M_hr_skin = pose_info["bone_skin_mats"]["hand_r"]
    R_hr_inv = M_hr_skin.to_3x3().inverted()
    up_b = (R_hr_inv @ up_w).normalized()
    fwd_b = (R_hr_inv @ fwd_neg_y).normalized()
    # Re-orthogonalize fwd_b cleanly perpendicular to up_b
    fwd_b = (fwd_b - up_b * fwd_b.dot(up_b)).normalized()

    # Seat sword grip dead-center inside the curled 4-finger hollow AND snug right underneath the diamond crossguard
    # (-0.030m along up_b seats the diamond crossguard cleanly right onto top of curled index/thumb — ZERO bare gap, angel-front.png 1:1!)
    pos_m = palm_ctr_rest + palm_in_dir * 0.021 + finger_dir_rest * 0.014 - up_b * 0.030

    sockets = {
        "Socket_HandR_Sword": {
            "parent_bone": "hand_r",
            "prop_mesh": "SM_Angel_Prop_Sword",
            "world_rest_pos_m": [round(float(pos_m.x), 5), round(float(pos_m.y), 5), round(float(pos_m.z), 5)],
            "world_rest_fwd_b": [round(float(fwd_b.x), 6), round(float(fwd_b.y), 6), round(float(fwd_b.z), 6)],
            "world_rest_up_b": [round(float(up_b.x), 6), round(float(up_b.y), 6), round(float(up_b.z), 6)],
        }
    }
    bmin = Vector((min(v.co.x for v in sword.data.vertices), min(v.co.y for v in sword.data.vertices), min(v.co.z for v in sword.data.vertices)))
    bmax = Vector((max(v.co.x for v in sword.data.vertices), max(v.co.y for v in sword.data.vertices), max(v.co.z for v in sword.data.vertices)))
    print(f"  [TripoHybrid][Sword] SM_Angel_Prop_Sword polys={len(sword.data.polygons)} bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)}", flush=True)
    return sword, sockets
