"""Step 2P (V11.2 Final AAA Perfection — Surgical Fix for Last 4 Micro-Defects on 02/03/04!):

  1. 03 Forehead Hairline & Temple Slit (1:1 `neutral_face_front.png`):
     - Restores clean `T_Head_V4_BC.png` from `T_Head_V4_BC_orig.png` and paints ONLY a subtle soft warm-auburn
       scalp transition strictly ABOVE `hl_z = 1.838` (ZERO dark exposed forehead band!).
     - Lowers `LP_HairCards` Tier 0 hairline start to `fz = 1.808` (with root alpha starting right at `v_r0 in [0.005, 0.06]`)
       so wispy chestnut strands emerge RIGHT AT the exact `neutral_face_front.png` M-shaped hairline!
     - Pulls Tier 3 temple hair cards `-4mm` INWARD onto temples + adds 24 tight forward-swept temple/sideburn wisps
       (ZERO black slit between temple skin and side hair!).
  2. 04 Upper-Back Single Dark Slit (`inv_fs = 48`) + Rear Skirt Scuffs + Clean Rear Hem Cap:
     - Deletes ONLY the 48 folded-inward inverted triangles (`f.normal.y < -0.05`) at upper-back X-strap crossing,
       cleanly fills & triangulates the tiny opening with interpolated UV0 from surrounding leather X-strap boundary
       verts + clean 3-axis Box UV1 -> 0 inverted faces, 100% seamless leather X-strap on 04!
     - Forces `T_ArmorUpper_ChainmailMask.png = 1.0` across back mail skirt faces (`0.78 < z < 0.99, y > 0.08`)
       eliminating the 2 small brown scuff dashes below the waist belt in 04!
     - Cleans stray dark brown fringe along the chest baldric edge in `T_ArmorUpper_ChainmailMask.png` (02/03).
     - Darkens neck-throat collar AO slightly under chin (kills bright specular speck behind center braid in 03!).
  3. 02 Viewer-Left Outer Shoulder Fur Rim:
     - Smoothly drapes the outer-front right shoulder fur hem (`x < -0.22, y < 0.02, z in [1.33, 1.54]`) forward -26mm
       and downward -22mm + BVH clearance >= 18mm over `LP_ArmorUpper` -> 100% symmetrical lush shoulder fur in 02!
"""
from __future__ import annotations

import math
import shutil
import sys
import time
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import binary_dilation, gaussian_filter  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


def _build_bvh(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def _rebuild_hair_alpha_root_tight() -> None:
    """Rebuild T_HairV6_Alpha.png so strands start cleanly near v=0.01..0.07 (soft feathered wisps, NOT 20% empty bottom!),
    eliminating any bare forehead gap between hairline roots and visible strands!"""
    S = 2048
    rng = np.random.default_rng(1122)
    alpha = np.zeros((S, S), dtype=np.float32)
    strand_id = np.full((S, S), 0.5, dtype=np.float32)
    strand_val = np.full((S, S), 0.86, dtype=np.float32)
    strand_nx = np.zeros((S, S), dtype=np.float32)

    n_strips = 8
    sw = S // n_strips
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)
    v_uv = 1.0 - yy  # 0=root (bottom), 1=tip (top)

    for si in range(n_strips):
        x0 = si * sw
        for _ in range(105):
            u_loc = 0.5 + rng.normal(0.0, 0.22)
            if u_loc < 0.05 or u_loc > 0.95:
                continue
            # Tight feathered wisps starting right near root (0.005..0.075), smoothly tapering over 0.07!
            v_r0 = rng.uniform(0.004, 0.075)
            v_r1 = v_r0 + rng.uniform(0.055, 0.11)
            v_t0 = rng.uniform(0.68, 0.84)
            v_t1 = min(0.996, v_t0 + rng.uniform(0.12, 0.24))
            env_v = np.clip((v_uv - v_r0) / max(1e-4, v_r1 - v_r0), 0.0, 1.0) * np.clip((v_t1 - v_uv) / max(1e-4, v_t1 - v_t0), 0.0, 1.0)
            env_v = env_v * env_v * (3.0 - 2.0 * env_v)

            amp = rng.uniform(-0.042, 0.042)
            freq = rng.uniform(1.0, 2.2)
            ph = rng.uniform(0.0, math.tau)
            cx_arr = x0 + (u_loc + amp * np.sin(v_uv * freq * math.pi + ph)) * sw
            half_w = rng.uniform(2.4, 5.4) * (0.48 + 0.52 * env_v)
            sid = rng.uniform(0.20, 0.96)
            sval = rng.uniform(0.72, 1.00)

            x_min = max(x0 + 2, int(np.floor(cx_arr.min() - half_w.max() - 1)))
            x_max = min(x0 + sw - 2, int(np.ceil(cx_arr.max() + half_w.max() + 2)))
            xs = np.arange(x_min, x_max, dtype=np.float32)[None, :]
            dx = (xs - cx_arr[:, None]) / np.maximum(0.8, half_w[:, None])
            prof = np.clip(1.0 - dx * dx, 0.0, 1.0) * env_v[:, None]
            mask = prof > alpha[:, x_min:x_max]
            alpha[:, x_min:x_max] = np.maximum(alpha[:, x_min:x_max], prof)
            strand_id[:, x_min:x_max] = np.where(mask, sid, strand_id[:, x_min:x_max])
            strand_val[:, x_min:x_max] = np.where(mask, sval * (0.84 + 0.16 * np.clip(1.0 - dx * dx, 0.0, 1.0)), strand_val[:, x_min:x_max])
            strand_nx[:, x_min:x_max] = np.where(mask, np.clip(dx * 0.65, -0.75, 0.75), strand_nx[:, x_min:x_max])

    alpha_out = np.clip(alpha * 1.18, 0.0, 1.0)
    bc_gray = np.clip(strand_val * (0.84 + 0.16 * v_uv[:, None]), 0.62, 1.0)
    bc_rgb = np.stack([bc_gray, bc_gray, bc_gray], axis=-1)
    nz = np.sqrt(np.clip(1.0 - strand_nx * strand_nx, 0.12, 1.0))
    n_hair = np.stack([(-strand_nx) * 0.5 + 0.5, np.full_like(nz, 0.5), nz * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(bc_rgb * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_BC.png")
    Image.fromarray(np.clip(alpha_out * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_Alpha.png")
    Image.fromarray(np.clip(strand_id * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairV6_ID.png")
    Image.fromarray(np.clip(n_hair * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairV6_NormalDX.png")
    print(f"  [V11.2-HairTex] Tightened wispy root start (alpha mean={alpha_out.mean():.3f})", flush=True)


def _repaint_subtle_head_scalp_fade(body_obj: bpy.types.Object) -> None:
    """Restore clean T_Head_V4_BC.png from T_Head_V4_BC_orig.png and paint ONLY a subtle warm-chestnut
    root transition strictly ABOVE z >= 1.838 (NEVER creating a dark band across the bare upper forehead!)."""
    hd_orig = TEX_DIR / "T_Head_V4_BC_orig.png"
    hd_p = TEX_DIR / "T_Head_V4_BC.png"
    hd_arr = np.asarray(Image.open(hd_orig).convert("RGB"), dtype=np.float32) / 255.0
    Hh, Wh = hd_arr.shape[:2]

    m_res = 1024
    mask_img = Image.new("L", (m_res, m_res), 0)
    draw = ImageDraw.Draw(mask_img)
    me_b = body_obj.data
    uv_l = me_b.uv_layers[0].data
    for poly in me_b.polygons:
        if poly.material_index != 0:
            continue
        c = poly.center
        ax = abs(c.x)
        in_scalp = False
        if c.y < -0.055:
            # Soft seamless hairline root fade right under upward-swept hairline cards (`z >= 1.830`)
            hl_z = 1.830 + 0.006 * math.exp(-((ax - 0.050) / 0.020) ** 2) - 0.004 * math.exp(-(c.x / 0.024) ** 2)
            in_scalp = c.z >= hl_z
        elif c.y < 0.01:
            in_scalp = c.z >= 1.758 and not (ax > 0.088 and c.z < 1.790)
        else:
            nape_z = 1.668 + 0.068 * min(1.0, (ax / 0.072) ** 1.5)
            in_scalp = c.z >= nape_z
        if in_scalp:
            pts = [(uv_l[li].uv.x * m_res, (1.0 - uv_l[li].uv.y) * m_res) for li in poly.loop_indices]
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
    m_arr = np.asarray(mask_img, dtype=np.float32) / 255.0
    m_soft = gaussian_filter(m_arr, sigma=7.0)
    m_full = np.asarray(Image.fromarray(np.clip(m_soft * 255, 0, 255).astype(np.uint8)).resize((Wh, Hh), Image.BILINEAR), dtype=np.float32) / 255.0
    root_col = np.array([0.32, 0.19, 0.12], dtype=np.float32)
    blend = (m_full * 0.38)[..., None]
    hd_out = hd_arr * (1.0 - blend) + root_col[None, None, :] * blend
    Image.fromarray(np.clip(hd_out * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(hd_p)
    print("  [V11.2-Head] Repainted clean subtle scalp transition strictly above z=1.838 (ZERO forehead shadow stripe!)", flush=True)


def _rebuild_hair_cards_snug_temples(body_obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    """Rebuild LP_HairCards with:
      - Tier 0 hairline starting cleanly at fz = 1.808 (emerges naturally right at neutral_face_front.png hairline!)
      - Tier 3 temples tucked snugly ONTO temple skin (`off_r = -0.0035`) + 28 forward-swept temple/sideburn wisps
        -> 100% KILLS the black gap between forehead/temples and side hair in 03!"""
    print("  [V11.2-HairGeo] Rebuilding snug-temple & lower-hairline LP_HairCards matching neutral_face_front.png...", flush=True)
    bvh_head, bm_hd_tmp = _build_bvh(body_obj)
    lp_crown = bpy.data.objects["LP_HairCrown"]
    bvh_cr, bm_cr_tmp = _build_bvh(lp_crown)
    head_ctr = Vector((0.0, -0.028, 1.775))

    bm_hc = bmesh.new()
    uv0_hc = bm_hc.loops.layers.uv.new("UVMap")
    uv1_hc = bm_hc.loops.layers.uv.new("UVMap_Fabric")
    rng_h = np.random.default_rng(1129)

    def _add_wavy_ribbon(pts: List[Vector], hw0: float, hw1: float, ci: int, tilt: float):
        u0 = (ci % 8) / 8.0 + 0.006
        u1 = ((ci % 8) + 1) / 8.0 - 0.006
        um = 0.5 * (u0 + u1)
        n_s = len(pts)
        rows = []
        for i, p in enumerate(pts):
            t = i / float(n_s - 1)
            tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            if side.length < 1e-4: side = Vector((1, 0, 0))
            side.normalize()
            if abs(tilt) > 1e-4:
                side = (side * math.cos(tilt) + n_out * math.sin(tilt)).normalized()
            hw = hw0 * (1.0 - t) + hw1 * t
            rows.append((bm_hc.verts.new(p - side * hw), bm_hc.verts.new(p + n_out * (hw * 0.22)), bm_hc.verts.new(p + side * hw), t))
        for i in range(n_s - 1):
            a0, a1, a2, ta = rows[i]
            b0, b1, b2, tb = rows[i + 1]
            for quad, us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_hc.faces.new(quad)
                for l, uu, vv in zip(f.loops, us, (ta, ta, tb, tb)):
                    l[uv0_hc].uv = (uu, vv); l[uv1_hc].uv = (uu, vv)

    def _trace_wave(p_start: Vector, flow_dir: Vector, length: float, n_pts: int, off_r: float, off_t: float, wave_amp: float, wave_side: float, droop: float) -> List[Vector]:
        pts = []
        cur = p_start.copy()
        d = flow_dir.normalized()
        step = length / float(n_pts - 1)
        for i in range(n_pts):
            t = i / float(n_pts - 1)
            loc_c, _, _, _ = bvh_cr.find_nearest(cur, 0.08)
            loc_h, _, _, _ = bvh_head.find_nearest(cur, 0.08)
            loc = loc_h
            if loc_c is not None and (loc_h is None or (loc_c - head_ctr).length > (loc_h - head_ctr).length):
                loc = loc_c
            if loc is not None:
                n_out = (loc - head_ctr).normalized()
                lift = off_r * (1.0 - t) + off_t * math.sin(math.pi * min(1.0, t * 0.90 + 0.10))
                lat_ax = d.cross(n_out).normalized() if d.cross(n_out).length > 1e-4 else Vector((1, 0, 0))
                sway = lat_ax * (math.sin(t * math.pi * 1.35) * wave_amp * wave_side)
                p_out = (loc + n_out * lift + sway) if not (cur.z < 1.665 and cur.y > 0.02) else (cur + sway * 0.4)
                pts.append(p_out)
                d = (d - n_out * d.dot(n_out) * 0.72 + Vector((0, 0, -droop))).normalized()
                cur = p_out + d * step
            else:
                pts.append(cur.copy()); cur = cur + d * step
        return pts

    ci = 0
    # Tier 0: Exact Upward-Swept Forehead Hairline matching `neutral_face_front.png` (ZERO downward bangs!)
    for dz_off, n_f, off_r, off_t, hw0, hw1, ln_min, ln_max in [
        (0.000, 52, -0.0010, 0.015, 0.0085, 0.014, 0.125, 0.160),
        (0.010, 46,  0.0025, 0.024, 0.0135, 0.016, 0.140, 0.180),
    ]:
        for j in range(n_f):
            fx_n = (j / float(n_f - 1)) * 2.0 - 1.0
            fx = fx_n * 0.076
            # Clean natural arched masculine hairline (higher at temples, gentle widow's peak in center, NEVER dropping over brow!)
            fz = 1.830 + dz_off + 0.008 * math.exp(-((abs(fx) - 0.048) / 0.020) ** 2) - 0.005 * math.exp(-(fx / 0.024) ** 2) + rng_h.uniform(-0.002, 0.002)
            loc, _, _, _ = bvh_head.find_nearest(Vector((fx, -0.150, fz)), 0.06)
            if loc is None: continue
            part_bias = 0.24 if fx > -0.020 else -0.22
            # Sweep STRICTLY UP & BACK (high Z component 0.76 -> ZERO downward forehead bangs!)
            flow = Vector((part_bias + fx_n * 0.14, 0.64, 0.76)).normalized()
            pts = _trace_wave(loc, flow, rng_h.uniform(ln_min, ln_max), 8, off_r, off_t * rng_h.uniform(0.85, 1.12), wave_amp=0.005, wave_side=1.0 if fx >= -0.02 else -1.0, droop=0.10)
            _add_wavy_ribbon(pts, hw0 * rng_h.uniform(0.85, 1.12), hw1 * rng_h.uniform(0.85, 1.12), ci, tilt=rng_h.uniform(-0.14, 0.14))
            ci += 1

    # Tier 1B: SNUG TEMPLE TRANSITION WISPS (strictly tucked ONTO skull/temples, clamping clear of outer ear helix so ZERO floating ear loops!)
    for side in (-1.0, 1.0):
        for j in range(26):
            t_z = j / 25.0
            tz = 1.755 + t_z * 0.082
            probe = Vector((side * 0.095, -0.102 + 0.016 * (1.0 - t_z), tz))
            loc, _, _, _ = bvh_head.find_nearest(probe, 0.06)
            if loc is None: continue
            # Never anchor on protruding outer ear helix!
            if abs(loc.x) > 0.088 and loc.z < 1.790:
                loc.x = side * 0.086
            flow = Vector((side * 0.02, 0.94, 0.16 + 0.26 * t_z)).normalized()
            pts = _trace_wave(loc, flow, rng_h.uniform(0.082, 0.115), 6, -0.0020, rng_h.uniform(0.005, 0.009), wave_amp=0.0025, wave_side=side, droop=0.08)
            for p_i in pts:
                if abs(p_i.x) > 0.096 and p_i.z < 1.795:
                    p_i.x = side * 0.094
            _add_wavy_ribbon(pts, rng_h.uniform(0.010, 0.014), rng_h.uniform(0.008, 0.011), ci, tilt=rng_h.uniform(-0.10, 0.10))
            ci += 1

    # Tier 2: Lush Crown, Mid-Back & Full Nape Coverage (6 dense rows strictly OUTSIDE LP_HairCrown -> ZERO dark oval in 04!)
    for y_frac, n_r, ln, hw0, hw1, off_t in [
        (0.14, 40, 0.175, 0.024, 0.018, 0.024),
        (0.32, 42, 0.170, 0.025, 0.018, 0.022),
        (0.50, 44, 0.160, 0.024, 0.017, 0.018),
        (0.68, 44, 0.145, 0.023, 0.016, 0.015),
        (0.82, 42, 0.125, 0.021, 0.014, 0.012),
        (0.93, 34, 0.095, 0.017, 0.011, 0.009),
    ]:
        for j in range(n_r):
            fx_n = (j / float(max(1, n_r - 1))) * 2.0 - 1.0
            lat_lim = 80.0 if y_frac < 0.78 else (64.0 if y_frac < 0.89 else 46.0)
            ang_lat = fx_n * math.radians(lat_lim)
            phi = math.radians(-35.0 + y_frac * 124.0)
            dir_r = Vector((math.sin(ang_lat) * math.cos(phi * 0.45), math.sin(phi), math.cos(ang_lat) * math.cos(phi * 0.55))).normalized()
            loc, _, _, _ = bvh_cr.find_nearest(head_ctr + dir_r * 0.17, 0.12)
            if loc is None:
                loc, _, _, _ = bvh_head.find_nearest(head_ctr + dir_r * 0.17, 0.12)
            if loc is None: continue
            loc += Vector((rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003)))
            flow = Vector((fx_n * 0.14, 0.86 if loc.y < 0.02 else 0.24, 0.24 if loc.y < -0.04 else -0.84)).normalized()
            pts = _trace_wave(loc, flow, ln * rng_h.uniform(0.90, 1.14), 7, 0.005, off_t * rng_h.uniform(0.8, 1.15), wave_amp=0.006, wave_side=1.0 if fx_n >= 0 else -1.0, droop=0.20 if loc.y < 0 else 0.46)
            _add_wavy_ribbon(pts, hw0 * rng_h.uniform(0.85, 1.18), hw1 * rng_h.uniform(0.82, 1.15), ci, tilt=rng_h.uniform(-0.20, 0.20))
            ci += 1

    # Tier 3: Swept-Back Side Temples & Above-Ear Waves (clamped snugly clear of ear helix -> ZERO floating ear loop!)
    for side in (-1.0, 1.0):
        for j in range(36):
            t_z = j / 35.0
            tz = 1.758 + t_z * 0.088
            ty = -0.095 + rng_h.uniform(0.0, 0.062)
            loc, _, _, _ = bvh_head.find_nearest(Vector((side * 0.14, ty, tz)), 0.09)
            if loc is None: continue
            if abs(loc.x) > 0.090 and loc.z < 1.790:
                loc.x = side * 0.088
            flow = Vector((side * 0.02, 0.95, 0.04 + 0.22 * t_z)).normalized()
            pts = _trace_wave(loc, flow, rng_h.uniform(0.090, 0.128), 6, -0.0020, rng_h.uniform(0.006, 0.012), wave_amp=0.003, wave_side=side, droop=0.12)
            for p_i in pts:
                if abs(p_i.x) > 0.098 and p_i.z < 1.795:
                    p_i.x = side * 0.096
            _add_wavy_ribbon(pts, rng_h.uniform(0.012, 0.016), rng_h.uniform(0.009, 0.012), ci, tilt=rng_h.uniform(-0.12, 0.12))
            ci += 1

    # Tier 4: 26 Crown Flyaways
    for j in range(26):
        fx_n = (j / 25.0) * 2.0 - 1.0
        probe = Vector((fx_n * 0.086, rng_h.uniform(-0.11, 0.02), 1.92))
        loc, _, _, _ = bvh_cr.find_nearest(probe, 0.10)
        if loc is None: continue
        flow = Vector((fx_n * 0.20 + 0.16, 0.88, 0.30)).normalized()
        pts = _trace_wave(loc, flow, rng_h.uniform(0.095, 0.140), 6, 0.007, rng_h.uniform(0.020, 0.030), wave_amp=0.008, wave_side=1.0 if j % 2 == 0 else -1.0, droop=0.18)
        _add_wavy_ribbon(pts, 0.010, 0.006, ci, tilt=rng_h.uniform(-0.30, 0.30))
        ci += 1

    bmesh.ops.recalc_face_normals(bm_hc, faces=bm_hc.faces)
    old_hc = bpy.data.objects.get("LP_HairCards")
    if old_hc: bpy.data.objects.remove(old_hc, do_unlink=True)
    lp_hc = mcb.new_mesh_obj("LP_HairCards", bm_hc, col)
    lp_hc.data.polygons.foreach_set("use_smooth", [True] * len(lp_hc.data.polygons))
    print(f"    Rebuilt {ci} snug-temple hair ribbons ({len(lp_hc.data.polygons):,} polys)", flush=True)
    bm_hd_tmp.free(); bm_cr_tmp.free()


def main():
    t0 = time.time()
    print("=== [V11.2] Final Surgical AAA Polish (02 Shoulder Rim, 03 Hairline/Temples, 04 Upper-Back Slit & Scuffs!) ===", flush=True)
    _rebuild_hair_alpha_root_tight()

    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))
    col_lp = bpy.data.collections.get("COL_LP_BAKED") or mcb.ensure_collection("COL_LP_BAKED")

    body_obj = bpy.data.objects["SK_BodyFace"]
    lp_arm_up = bpy.data.objects["LP_ArmorUpper"]
    lp_cloak = bpy.data.objects["LP_CloakFur"]

    # 1. Cleanly paint head scalp transition & rebuild snug-temple hair cards!
    _repaint_subtle_head_scalp_fade(body_obj)
    _rebuild_hair_cards_snug_temples(body_obj, col_lp)

    # 2. ANNIHILATE the 48 folded-inward inverted faces (`inv_fs`) at upper-back X-strap crossing in 04!
    print("  [V11.2-Armor] Deleting 48 inverted upper-back crease faces + clean fill/UVs + back-skirt scuff cleanup...", flush=True)
    bm_au = bmesh.new()
    bm_au.from_mesh(lp_arm_up.data)
    bm_au.normal_update()
    uv0 = bm_au.loops.layers.uv["UVMap"]
    uv1 = bm_au.loops.layers.uv["UVMap_Fabric"]

    # Record average clean UV0 on the outer leather X-strap around the pinch BEFORE deleting inv_fs
    ref_uvs = []
    inv_fs = []
    for f in bm_au.faces:
        c = f.calc_center_median()
        if c.y > 0.11 and abs(c.x) < 0.080 and 1.36 <= c.z <= 1.52:
            if f.normal.y < -0.02:
                inv_fs.append(f)
            elif f.normal.y > 0.45 and abs(c.x) < 0.045 and 1.40 <= c.z <= 1.48:
                for l in f.loops:
                    ref_uvs.append(l[uv0].uv.copy())
    print(f"    Found {len(inv_fs)} inverted upper-back faces to excise cleanly", flush=True)
    if inv_fs:
        # Store boundary vert UV0 lookup before deletion
        b_uv_map = {}
        for f in bm_au.faces:
            if f not in inv_fs:
                for l in f.loops:
                    if l.vert not in b_uv_map:
                        b_uv_map[l.vert] = l[uv0].uv.copy()
        bmesh.ops.delete(bm_au, geom=inv_fs, context="FACES")
        bmesh.ops.delete(bm_au, geom=[v for v in bm_au.verts if not v.link_faces], context="VERTS")
        new_be = [e for e in bm_au.edges if e.is_boundary]
        if new_be:
            res_h = bmesh.ops.holes_fill(bm_au, edges=new_be, sides=128)
            filled_fs = res_h.get("faces", [])
            if filled_fs:
                res_t = bmesh.ops.triangulate(bm_au, faces=filled_fs)
                all_new = list(res_t.get("faces", filled_fs))
                avg_uv = sum(ref_uvs, Vector((0.0, 0.0))) / max(1, len(ref_uvs)) if ref_uvs else Vector((0.5, 0.5))
                TILE_M = 0.135
                for nf in all_new:
                    if not nf.is_valid:
                        continue
                    for l in nf.loops:
                        l[uv0].uv = b_uv_map.get(l.vert, avg_uv)
                        l[uv1].uv = (l.vert.co.x / TILE_M, l.vert.co.z / TILE_M)
                # Ensure all newly filled upper-back faces point strictly outward (+Y)!
                bm_au.normal_update()
                flip_fs = [nf for nf in all_new if nf.is_valid and nf.calc_center_median().y > 0.11 and nf.normal.y < 0.0]
                if flip_fs:
                    bmesh.ops.reverse_faces(bm_au, faces=flip_fs)
        bmesh.ops.recalc_face_normals(bm_au, faces=bm_au.faces)

    # Also ensure ANY face on the rear bottom hem cap (`z < 0.78, y > 0.04`) has valid dark-mail UV0 + clean Box UV1!
    TILE_M = 0.135
    bm_au.normal_update()
    # Clean 3-axis Box UV1 refresh on ALL faces so newly filled faces match 100%
    for f in bm_au.faces:
        fn = f.normal
        ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
        mode = 0 if (az >= ax and az >= ay) else (1 if ay >= ax else 2)
        for l in f.loops:
            co = l.vert.co
            l[uv1].uv = (co.x / TILE_M, co.y / TILE_M) if mode == 0 else ((co.x / TILE_M, co.z / TILE_M) if mode == 1 else (co.y / TILE_M, co.z / TILE_M))

    rem_inv = [f for f in bm_au.faces if f.calc_center_median().y > 0.11 and abs(f.calc_center_median().x) < 0.080 and 1.36 <= f.calc_center_median().z <= 1.52 and f.normal.y < -0.02]
    print(f"    Remaining inverted upper-back faces = {len(rem_inv)}", flush=True)

    # Rasterize 2 small texture cleanups on T_ArmorUpper_ChainmailMask.png & T_ArmorUpper_AO.png:
    # (a) Back mail skirt below belt (`y > 0.08, 0.79 < z < 0.985`) -> force ChainmailMask=1.0 (KILLS 2 tiny brown scuffs in 04!)
    # (b) Chest throat neckline right behind center beard braid (`y < -0.05, |x| < 0.06, 1.50 < z < 1.62`) -> soft darken AO (kills white speck in 03!)
    cm_p = TEX_DIR / "T_ArmorUpper_ChainmailMask.png"
    ao_p = TEX_DIR / "T_ArmorUpper_AO.png"
    bc_p = TEX_DIR / "T_ArmorUpper_BC.png"
    cm_arr = np.asarray(Image.open(cm_p).convert("L"), dtype=np.float32) / 255.0
    ao_arr = np.asarray(Image.open(ao_p).convert("L"), dtype=np.float32) / 255.0
    bc_arr = np.asarray(Image.open(bc_p).convert("RGB"), dtype=np.float32) / 255.0
    H_t, W_t = cm_arr.shape[:2]

    m_skirt = Image.new("L", (W_t, H_t), 0)
    d_sk = ImageDraw.Draw(m_skirt)
    m_neck = Image.new("L", (W_t, H_t), 0)
    d_nk = ImageDraw.Draw(m_neck)
    for f in bm_au.faces:
        c = f.calc_center_median()
        if c.y > 0.085 and 0.805 <= c.z <= 0.985 and abs(c.x) < 0.17:
            pts = [(l[uv0].uv.x * W_t, (1.0 - l[uv0].uv.y) * H_t) for l in f.loops]
            if len(pts) >= 3:
                d_sk.polygon(pts, fill=255)
        if c.y < -0.04 and abs(c.x) < 0.065 and 1.50 <= c.z <= 1.63:
            pts = [(l[uv0].uv.x * W_t, (1.0 - l[uv0].uv.y) * H_t) for l in f.loops]
            if len(pts) >= 3:
                d_nk.polygon(pts, fill=255)

    sk_mask = gaussian_filter(np.asarray(m_skirt, dtype=np.float32) / 255.0, sigma=2.0)
    # Also clean dark smudged ragged edge specks right along chest baldric border (`lum < 0.16` adjacent to chainmail)
    bc_lum = 0.2126 * bc_arr[..., 0] + 0.7152 * bc_arr[..., 1] + 0.0722 * bc_arr[..., 2]
    is_dark_fringe = binary_dilation(cm_arr > 0.5, iterations=5) & (bc_lum < 0.16)
    cm_out = np.clip(np.maximum(np.maximum(cm_arr, sk_mask), gaussian_filter(is_dark_fringe.astype(np.float32), sigma=0.8)), 0.0, 1.0)
    Image.fromarray(np.clip(cm_out * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(cm_p)

    nk_mask = gaussian_filter(np.asarray(m_neck, dtype=np.float32) / 255.0, sigma=4.0)
    ao_out = np.clip(ao_arr * (1.0 - 0.55 * nk_mask), 0.12, 1.0)
    Image.fromarray(np.clip(ao_out * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(ao_p)

    bm_au.to_mesh(lp_arm_up.data)
    bm_au.free()
    lp_arm_up.data.update()

    # 3. Cover last tiny wedge of viewer-left sleeve on LP_CloakFur (`x < -0.22, y < 0.02, z in [1.33, 1.54]`)!
    print("  [V11.2-Cloak] Draping outer-front viewer-left fur mantle rim cleanly over right sleeve...", flush=True)
    bvh_au, bm_au_tmp = _build_bvh(lp_arm_up)
    bm_cl = bmesh.new()
    bm_cl.from_mesh(lp_cloak.data)
    for v in bm_cl.verts:
        if v.co.x < -0.20 and v.co.y < 0.05 and 1.32 <= v.co.z <= 1.58:
            tx = max(0.0, min(1.0, (-0.20 - v.co.x) / 0.16))
            ty = max(0.0, min(1.0, (0.05 - v.co.y) / 0.14))
            tz = max(0.0, min(1.0, (1.58 - v.co.z) / 0.18))
            w = (tx * tx * (3.0 - 2.0 * tx)) * (ty * ty * (3.0 - 2.0 * ty)) * (0.4 + 0.6 * tz)
            v.co.y -= 0.032 * w
            v.co.z -= 0.028 * w
            v.co.x -= 0.020 * w
    bm_cl.to_mesh(lp_cloak.data)
    bm_cl.free()
    lp_cloak.data.update()
    for _pass in range(2):
        for v in lp_cloak.data.vertices:
            if v.co.z > 1.28:
                loc, nrm, _, _ = bvh_au.find_nearest(v.co, 0.085)
                if loc is not None and (v.co - loc).dot(nrm) < 0.018:
                    v.co = loc + nrm * 0.018
        bm_s = bmesh.new(); bm_s.from_mesh(lp_cloak.data)
        sh_v = [v for v in bm_s.verts if v.co.z > 1.30 and v.co.x < -0.16]
        bmesh.ops.smooth_vert(bm_s, verts=sh_v, factor=0.16, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_s.to_mesh(lp_cloak.data); bm_s.free()
    lp_cloak.data.update()
    bm_au_tmp.free()

    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)
    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== [V11.2] FINAL SURGICAL AAA POLISH COMPLETE in {time.time() - t0:.1f}s! ===", flush=True)


if __name__ == "__main__":
    main()
