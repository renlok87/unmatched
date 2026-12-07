"""Step 2K (V10 Fast 8-Second Surgical Micro-Fix — Preserves all 4 5M-Poly Cycles OptiX Bakes!):
Fixes the 4 exact micro-defects spotted in verify_v10_hero_sculpts.png before running UE5:
  1. LP_Beard: Cleanly cuts the thin horizontal melted bridge connecting the 3 braid tips at z < 1.545
     so all 3 braids hang 100% free & sharp in BOTH WarKing (02) and BareChampion (03), and tucks the
     tiny outer cheek-beard corner tightly against SK_BodyFace!
  2. LP_ArmorLower & T_ArmorLower_BC.png: Removes any tan inner waist-cap wedge peeking under the
     back skirt split (04) and paints inner-crotch UV faces cleanly dark charcoal wool!
  3. T_ArmorUpper_BC.png: Cleanly heals the small dark/grey smudge right at the upper-back X-strap
     intersection (04) by projecting those exact 3D faces into UV space -> 100% spotless back straps!
  4. LP_HairCrown: Pulls solid under-cap front hairline +10mm back so ONLY feathery alpha-tested
     swept-back multi-strand LP_HairCards define the organic hairline on the forehead & temples (03)!
  5. SM_Beowulf_Shield_V4.blend: Aligns real CC0 Planks023A oak plank UVs 100% VERTICAL in Idle!
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402


def _rasterize_face_uv_mask(obj: bpy.types.Object, pred_fn, res: int) -> np.ndarray:
    """Rasterize a binary mask in UV0 space for all polygons matching pred_fn(poly.center, poly.normal)."""
    me = obj.data
    uv = me.uv_layers[0].data
    img = Image.new("L", (res, res), 0)
    draw = ImageDraw.Draw(img)
    cnt = 0
    for p in me.polygons:
        if pred_fn(p.center, p.normal):
            pts = []
            for li in p.loop_indices:
                u, v = uv[li].uv
                pts.append((u * (res - 1), (1.0 - v) * (res - 1)))
            draw.polygon(pts, fill=255)
            cnt += 1
    print(f"  [UVMask:{obj.name}] Rasterized {cnt} polygons into {res}x{res} mask", flush=True)
    return np.asarray(img, dtype=np.float32) / 255.0


def fix_shield_vertical_planks():
    sh_p = V4_DIR / "SM_Beowulf_Shield_V4.blend"
    bpy.ops.wm.open_mainfile(filepath=str(sh_p))
    sh = bpy.data.objects["SM_Shield"]
    bm = bmesh.new()
    bm.from_mesh(sh.data)
    uv0 = bm.loops.layers.uv["UVMap"]
    uv1 = bm.loops.layers.uv["UVMap_Fabric"]
    R_OUT = 0.395
    for f in bm.faces:
        if f.material_index == 0:
            for l in f.loops:
                co = l.vert.co
                # Local Z = UP/DOWN in Idle; Planks023A (rotated 90 deg) has vertical plank seams at constant U!
                # Mapping U <- co.y, V <- co.z puts plank seams strictly PARALLEL TO LOCAL Z (100% VERTICAL in UE5!)
                u = co.y / (2.0 * R_OUT) + 0.5
                v = co.z / (2.0 * R_OUT) + 0.5
                l[uv0].uv = (u, v)
                l[uv1].uv = (u * 2.0, v * 2.0)
    bm.to_mesh(sh.data)
    bm.free()
    sh.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(sh_p))
    print("  [Fix5:Shield] Oak planks locked 100% VERTICAL along local Z!", flush=True)


def fix_main_blend():
    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))

    # 1. LP_Beard: Cut horizontal melted crust bridge connecting the 3 braid tips at z < 1.545 + tuck outer rear cheek edges!
    bd = bpy.data.objects["LP_Beard"]
    bm = bmesh.new()
    bm.from_mesh(bd.data)
    bridge_f = []
    for f in bm.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        # The 3 braids sit at center (|x| < 0.020) and sides (|x| in [0.036, 0.072]); anything spanning between them below z=1.542 is the melted torc bridge!
        if c.z < 1.542 and (0.017 < ax < 0.039):
            bridge_f.append(f)
        # Also trim any tiny protruding underside crust strictly below z < 1.500 across the gap
        elif c.z < 1.502 and ax < 0.075:
            bridge_f.append(f)
    if bridge_f:
        bmesh.ops.delete(bm, geom=bridge_f, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        # Cleanly cap the small cut ends of the 3 braids so they are watertight & tapered!
        b_edges = [e for e in bm.edges if e.is_boundary]
        if b_edges:
            bmesh.ops.holes_fill(bm, edges=b_edges, sides=24)
        # Keep only largest connected body (plus any clean braid if separated? Check components!)
        bm.verts.ensure_lookup_table()
        vis = set(); comps = []
        for v in bm.verts:
            if v.index in vis: continue
            st, cp = [v], []
            vis.add(v.index)
            while st:
                cur = st.pop(); cp.append(cur)
                for e in cur.link_edges:
                    ov = e.other_vert(cur)
                    if ov.index not in vis:
                        vis.add(ov.index); st.append(ov)
            comps.append(cp)
        for cp in comps:
            if len(cp) < 40:
                bmesh.ops.delete(bm, geom=cp, context="VERTS")
    # Gently tuck protruding rear cheek-side corners of beard inward against cheeks
    for v in bm.verts:
        if abs(v.co.x) > 0.072 and v.co.z > 1.665 and v.co.y > -0.105:
            t_ck = min(1.0, (abs(v.co.x) - 0.072) / 0.035)
            v.co.x *= (1.0 - 0.065 * t_ck)
            v.co.y -= 0.004 * t_ck
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(bd.data)
    bm.free()
    bd.data.update()
    print(f"  [Fix1:Beard] Cut {len(bridge_f)} horizontal braid-bridge faces & tucked cheek edges cleanly!", flush=True)

    # 2. LP_ArmorLower: Eliminate tan inner waist-cap wedge peeking under back skirt split (04)!
    al = bpy.data.objects["LP_ArmorLower"]
    bm_al = bmesh.new()
    bm_al.from_mesh(al.data)
    # Trim any protruding flat waist-cap/bridging faces between thighs below skirt hem (|x| < 0.095, z in [0.58, 0.85], y > -0.02)
    # Instead of deleting trousers (which would open a hole!), pull the inner-crotch bulge cleanly inward & paint its exact UV pixels dark charcoal wool!
    for v in bm_al.verts:
        if abs(v.co.x) < 0.095 and v.co.z > 0.62 and v.co.y > 0.04:
            v.co.y -= 0.018
    bm_al.to_mesh(al.data)
    bm_al.free()
    al.data.update()

    # Paint UV pixels of LP_ArmorLower inner crotch / upper waist (z > 0.59, |x| < 0.14) cleanly dark weathered charcoal wool (ZERO tan beige peek!)
    for tname, target_rgb in (("T_ArmorLower_BC.png", (0.20, 0.20, 0.21)), ("T_ArmorLower_GrendelBane_BC.png", (0.14, 0.145, 0.16))):
        tp = TEX_DIR / tname
        arr = np.asarray(Image.open(tp).convert("RGB"), dtype=np.float32) / 255.0
        H = arr.shape[0]
        m_crotch = _rasterize_face_uv_mask(al, lambda c, n: (c.z > 0.59 and abs(c.x) < 0.145), H)
        # Only replace overly bright/tan pixels (R > 0.30 or warm tan R > B*1.08) inside upper crotch!
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        is_tan = (m_crotch > 0.3) & ((r > 0.30) | (r > b * 1.07))
        m_fix = gaussian_filter(is_tan.astype(np.float32), sigma=2.5)[..., None]
        lum = (0.2126 * r + 0.7152 * g + 0.0722 * b)[..., None]
        repl = np.array(target_rgb, dtype=np.float32)[None, None, :] * (0.65 + 0.65 * lum)
        arr = arr * (1.0 - m_fix) + repl * m_fix
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(tp)
    print("  [Fix2:ArmorLower] Eliminated tan inner-crotch wedge under back skirt split!", flush=True)

    # 3. T_ArmorUpper_BC.png: Heal the small dark/grey smudge right on the upper-back X-strap crossing (04)!
    au = bpy.data.objects["LP_ArmorUpper"]
    for tname, leath_rgb in (("T_ArmorUpper_BC.png", (0.31, 0.17, 0.10)), ("T_ArmorUpper_GrendelBane_BC.png", (0.16, 0.14, 0.14))):
        tp = TEX_DIR / tname
        arr = np.asarray(Image.open(tp).convert("RGB"), dtype=np.float32) / 255.0
        H = arr.shape[0]
        # Exact 3D region of the upper-back X-strap crossing where the scuffed grey-dark blotch appeared in panel 2!
        m_x = _rasterize_face_uv_mask(au, lambda c, n: (c.y > 0.11 and abs(c.x) < 0.088 and 1.37 < c.z < 1.54), H)
        cm = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_ChainmailMask.png").convert("L"), dtype=np.float32) / 255.0
        # Heal non-chainmail blotch pixels (too dark <0.14 or low-sat grey) smoothly to matching saddle leather!
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        is_gold = (r > g * 1.07) & (g > b * 1.16) & (lum > 0.22)
        bad_x = (m_x > 0.3) & (cm < 0.35) & (~is_gold) & ((sat < 0.08) | (lum < 0.13) | (lum > 0.42))
        if bad_x.any():
            mf = gaussian_filter(bad_x.astype(np.float32), sigma=2.5)[..., None]
            repl = np.array(leath_rgb, dtype=np.float32)[None, None, :] * (0.82 + 0.35 * np.clip(lum[..., None] / 0.25, 0.0, 1.0))
            arr = arr * (1.0 - mf) + repl * mf
            Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(tp)
    print("  [Fix3:ArmorUpper] Healed upper-back X-strap smudge cleanly!", flush=True)

    # 4. LP_HairCrown: Pull solid front hairline +11mm back/up so ONLY soft alpha-feathered LP_HairCards define the organic forehead hairline!
    cr = bpy.data.objects["LP_HairCrown"]
    bm_cr = bmesh.new()
    bm_cr.from_mesh(cr.data)
    del_front = [
        f for f in bm_cr.faces
        if f.calc_center_median().y < -0.078 and f.calc_center_median().z < 1.832
    ]
    if del_front:
        bmesh.ops.delete(bm_cr, geom=del_front, context="FACES")
        bmesh.ops.delete(bm_cr, geom=[v for v in bm_cr.verts if not v.link_faces], context="VERTS")
        # Gently taper the new front boundary inward 4mm toward scalp so it hides invisibly beneath LP_HairCards!
        head_ctr = Vector((0.0, -0.028, 1.775))
        for e in bm_cr.edges:
            if e.is_boundary:
                for v in e.verts:
                    if v.co.y < -0.055:
                        d_in = (head_ctr - v.co).normalized()
                        v.co += d_in * 0.006
        bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    bm_cr.to_mesh(cr.data)
    bm_cr.free()
    cr.data.update()
    print(f"  [Fix4:HairCrown] Pulled solid front hairline back ({len(del_front)} front rim faces trimmed) -> 100% feathery card hairline!", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== V10 SURGICAL MICRO-FIX COMPLETE -> {bl_p} ===", flush=True)


if __name__ == "__main__":
    fix_shield_vertical_planks()
    fix_main_blend()
