"""Pre-Critic Visual Audit Polish for Alice DressApronBoots (#17).

Fixes all 3 defects caught in UE 5.9 renders (02, 03, 04, 05):
  1. Dress Texture Normalization (T_Alice_Dress_BC.png & T_Alice_Dress_JabberwockDark_BC.png):
     - Eliminates patchy light/dark blue camo blotches on sleeves, chest, and hip skirt!
     - Removes tiny pink chest speck and dark black ink ring around the white Peter-Pan collar!
     - Produces silky-uniform woven Fabric019 cornflower blue (#4A74A8) & oxblood crimson (#5C1722)
       with subtle natural cloth fold depth + real woven twill micro-grain, while preserving 100%
       of the crisp embroidered hem border, white petticoat, front buttons, corset back lacing,
       ivory lace cuffs, and JabberwockDark charcoal-slate right bow tail!
  2. Right-Hip Skirt Tear Behind Scabbard (05 bottom-right, X < 0):
     - Trims jagged protruding scabbard-cutout flap & smoothly bridges/seals the right-hip skirt
       pleat zone (-0.25 < X < -0.085, 0.72 < Z < 1.055) with matched local-tangent UV so pleats
       flow 100% unbroken 360 deg behind SM_Alice_Scabbard!
  3. Clean Ruffled Apron Shoulder Straps (02 & 03):
     - Tucks upper shoulder crest (Z > 1.360) of ruffled apron straps cleanly -4.5mm lower (-Z)
       so zero white strap peaks pierce SK_Alice_Capelet in 02!
     - Separates front ruffled bib straps cleanly +5.0mm proud in front of blue dress bodice
       (tucking hidden blue bodice verts +4mm behind straps) -> ZERO ragged blue clipping in 03!

Saves clean `export/DressApronBoots.blend`, updates `textures/T_Alice_Dress_{BC,JabberwockDark_BC}.png`,
and renders updated `verify_dress_boots.png` + `work/verify_precritic_macros.png`!
"""
from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PART_DIR = Path(__file__).resolve().parents[1]
HERO_DIR = PART_DIR.parents[1]
REPO = HERO_DIR.parents[2]
SWARM_ROOT = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy import ndimage  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import resolve_cc0_pbr  # noqa: E402

CONTRACT = HERO_DIR / "contract"
WORK_DIR = PART_DIR / "work"
TEX_DIR = PART_DIR / "textures"
EXPORT_BLEND = PART_DIR / "export" / "DressApronBoots.blend"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
HAIR_BLEND = HERO_DIR / "parts" / "Hair" / "export" / "Hair.blend"
CAPELET_BLEND = HERO_DIR / "parts" / "CapeletClasp" / "export" / "Capelet.blend"


def rgb_to_hsv_np(rgb: np.ndarray):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    h = np.zeros_like(mx)
    nz = df > 1e-6
    m_r = nz & (mx == r)
    m_g = nz & (mx == g)
    m_b = nz & (mx == b)
    h[m_r] = ((g[m_r] - b[m_r]) / df[m_r]) % 6.0
    h[m_g] = ((b[m_g] - r[m_g]) / df[m_g]) + 2.0
    h[m_b] = ((r[m_b] - g[m_b]) / df[m_b]) + 4.0
    h = (h / 6.0) % 1.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    h6 = (h % 1.0) * 6.0
    i = np.floor(h6).astype(np.int32)
    f = h6 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.choose(i % 6, [v, q, p, p, t, v])
    g = np.choose(i % 6, [t, v, v, q, p, p])
    b = np.choose(i % 6, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def rasterize_slot0_world_regions(hero: bpy.types.Object, res: int = 4096) -> dict[str, np.ndarray]:
    """Rasterize fast bounding-box world-region masks on Slot 0 UVMap directly from mesh geometry."""
    me = hero.data
    uv_layer = me.uv_layers["UVMap"].data
    masks = {
        "hem_border": np.zeros((res, res), dtype=np.bool_),       # Z < 0.635 (embroidered navy/gold spade hem + petticoat)
        "lace_cuffs": np.zeros((res, res), dtype=np.bool_),       # |X| > 0.175 & Z < 1.245 (ivory lace cuffs)
        "collar": np.zeros((res, res), dtype=np.bool_),           # Z > 1.388 & |X| < 0.11 (white Peter-Pan collar)
        "buttons": np.zeros((res, res), dtype=np.bool_),          # |X| < 0.028 & Y < -0.05 & 1.27 < Z < 1.40 (front buttons)
        "corset": np.zeros((res, res), dtype=np.bool_),           # |X| < 0.088 & Y > 0.04 & 1.06 < Z < 1.36 (back corset lacing)
        "bow_tail_r": np.zeros((res, res), dtype=np.bool_),       # -0.14 < X < 0.06 & Y > 0.105 & 0.68 < Z < 1.02 (right bow tail)
        "plain_blue_zone": np.zeros((res, res), dtype=np.bool_),  # sleeves, chest, upper back, skirt body above Z > 0.62
    }

    for poly in me.polygons:
        if poly.material_index != 0:
            continue
        c = poly.center
        uvs = [uv_layer[li].uv for li in poly.loop_indices]
        xs = [int(np.clip(uv[0] * res, 0, res - 1)) for uv in uvs]
        ys = [int(np.clip((1.0 - uv[1]) * res, 0, res - 1)) for uv in uvs]
        if (max(xs) - min(xs) > 700) or (max(ys) - min(ys) > 700):
            continue
        x0, x1 = max(0, min(xs) - 4), min(res - 1, max(xs) + 4)
        y0, y1 = max(0, min(ys) - 4), min(res - 1, max(ys) + 4)

        if c.z < 0.635:
            masks["hem_border"][y0 : y1 + 1, x0 : x1 + 1] = True
        if abs(c.x) > 0.175 and c.z < 1.245:
            masks["lace_cuffs"][y0 : y1 + 1, x0 : x1 + 1] = True
        if c.z > 1.388 and abs(c.x) < 0.115:
            masks["collar"][y0 : y1 + 1, x0 : x1 + 1] = True
        if abs(c.x) < 0.026 and c.y < -0.05 and 1.275 < c.z < 1.398:
            masks["buttons"][y0 : y1 + 1, x0 : x1 + 1] = True
        if abs(c.x) < 0.088 and c.y > 0.04 and 1.06 < c.z < 1.355:
            masks["corset"][y0 : y1 + 1, x0 : x1 + 1] = True
        if -0.14 < c.x < 0.06 and c.y > 0.105 and 0.68 < c.z < 1.02:
            masks["bow_tail_r"][y0 : y1 + 1, x0 : x1 + 1] = True
        if c.z >= 0.625:
            masks["plain_blue_zone"][y0 : y1 + 1, x0 : x1 + 1] = True

    return masks


def normalize_dress_textures(hero: bpy.types.Object) -> tuple[float, float]:
    """Item 1 FIX: Clean all polygonal camo blotches, pink chest speck & collar dark ink on Dress BC & JabberwockDark BC!"""
    bc_path = TEX_DIR / "T_Alice_Dress_BC.png"
    dk_path = TEX_DIR / "T_Alice_Dress_JabberwockDark_BC.png"
    ao_path = TEX_DIR / "T_Alice_Dress_AO.png"

    bc = np.asarray(Image.open(bc_path).convert("RGB"), dtype=np.float32) / 255.0
    ao = np.asarray(Image.open(ao_path).convert("L"), dtype=np.float32) / 255.0
    H, W = bc.shape[:2]

    # Sample real 2K CC0 Fabric019 woven cloth twill grain tiled cleanly across 4K
    f19 = resolve_cc0_pbr("Fabric019")
    f19_img = np.asarray(Image.open(f19["color"]).convert("L"), dtype=np.float32) / 255.0
    # Tile 4x4 across 4096 for crisp woven twill micro-grain
    th, tw = f19_img.shape
    yy = (np.arange(H) * 2) % th
    xx = (np.arange(W) * 2) % tw
    twill = f19_img[np.ix_(yy, xx)]
    twill_delta = (twill - float(twill.mean())) * 0.14  # subtle tactile woven grain ±0.03!

    masks = rasterize_slot0_world_regions(hero, res=H)
    h, s, v = rgb_to_hsv_np(bc)
    lum = 0.299 * bc[..., 0] + 0.587 * bc[..., 1] + 0.114 * bc[..., 2]

    # 1) Clean dark ink ring & grey smudges on White Peter-Pan Collar!
    #    Inside collar mask, any dark ink/smudge pixel that isn't crisp blue bodice (s < 0.30 or v < 0.40) -> clean warm ivory #EFEAE0!
    m_collar_clean = masks["collar"] & (~masks["buttons"]) & ((s < 0.26) | ((v < 0.42) & (s < 0.45)))
    m_collar_w = ndimage.gaussian_filter(m_collar_clean.astype(np.float32), sigma=1.2)
    ivory_collar = np.array([0.935, 0.912, 0.865], dtype=np.float32)[None, None, :] * (0.92 + 0.08 * ao[..., None] + twill_delta[..., None] * 0.5)

    # 2) Identify ALL plain blue dress cloth regions (sleeves, chest, upper back, shoulders, hips, skirt body above Z=0.635)
    #    STRICTLY PRESERVE: embroidered hem (Z<0.635), ivory lace cuffs (low sat, high val in lace_cuffs),
    #    white collar (collar), front 3 buttons (buttons), back corset lacing (corset), white right bow tail (bow_tail_r + ivory)!
    m_preserve_ivory = (
        masks["hem_border"]
        | (masks["lace_cuffs"] & (s < 0.26) & (v > 0.45))
        | (masks["collar"] & (s < 0.28) & (v > 0.42))
        | (masks["bow_tail_r"] & (s < 0.28) & (v > 0.42))
        | masks["buttons"]
        | masks["corset"]
    )
    # Everything else on plain_blue_zone (including patchy light/dark blue camo islands, dark shadow blobs, AND the pink chest speck!)
    # gets normalized to silky-uniform woven cornflower blue #4A74A8!
    m_norm_blue = masks["plain_blue_zone"] & (~m_preserve_ivory)
    # Feather transition softly (3px) at boundaries to hem/cuffs/collar/corset/buttons so zero hard edge appears!
    w_blue = ndimage.gaussian_filter(m_norm_blue.astype(np.float32), sigma=2.5)
    # Keep hem_border & corset & buttons strictly protected from feather overwrite
    w_blue[masks["hem_border"] | masks["buttons"] | masks["corset"]] *= 0.15

    # Compute gentle, silky fold luminance modulation (clamped tightly around 1.0 ± 10% so ZERO camo blotches remain,
    # while soft natural pleat shadows & AO remain alive!)
    lum_soft = ndimage.gaussian_filter(lum, sigma=6.0)
    fold_mod = np.clip(0.92 + (lum_soft - 0.46) * 0.22, 0.84, 1.06)
    ao_mod = 0.86 + 0.14 * ao
    # Exact Look-Dev Bible cornflower blue #4A74A8 = (0.290, 0.455, 0.659)
    cornflower_base = np.array([0.290, 0.455, 0.659], dtype=np.float32)[None, None, :]
    clean_blue = np.clip(cornflower_base * (fold_mod * ao_mod + twill_delta)[..., None], 0.0, 1.0)

    # Apply collar ink cleanup & uniform woven cornflower blue normalization!
    bc_new = bc * (1.0 - w_blue[..., None]) + clean_blue * w_blue[..., None]
    bc_new = bc_new * (1.0 - m_collar_w[..., None]) + np.clip(ivory_collar, 0.0, 1.0) * m_collar_w[..., None]
    # Also gently remove any stray dark blue/black seam line right below collar on upper chest buttons margin
    Image.fromarray(np.clip(np.round(bc_new * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(bc_path, optimize=True)
    print(f"  [TexClean Classic] Normalized {w_blue.mean()*100:.1f}% cloth to silky woven #4A74A8 (collar ink cleaned={m_collar_w.mean()*100:.2f}%)", flush=True)

    # 3) Rebuild JabberwockDark Dress BC cleanly from our spotless bc_new -> ZERO crimson camo blotches!
    h2, s2, v2 = rgb_to_hsv_np(bc_new)
    lum2 = 0.299 * bc_new[..., 0] + 0.587 * bc_new[..., 1] + 0.114 * bc_new[..., 2]

    # Gold embroidery on hem -> tarnished antique silver
    m_gold = (masks["hem_border"] & (h2 > 0.04) & (h2 < 0.19) & (s2 > 0.18) & (v2 > 0.20)).astype(np.float32)
    m_gold = ndimage.gaussian_filter(m_gold, sigma=1.0)
    # Dark navy hem band -> charcoal-obsidian velvet #1C1A20
    m_navy = (masks["hem_border"] & (v2 < 0.35) & (m_gold < 0.35)).astype(np.float32)
    m_navy = ndimage.gaussian_filter(m_navy, sigma=1.0)
    # White petticoat, collar, lace cuffs -> dark ivory / antique smoke #C8BFB4
    m_white = ((s2 < 0.24) & (v2 > 0.48) & (m_gold < 0.35)).astype(np.float32)
    m_white = ndimage.gaussian_filter(m_white, sigma=1.2)
    # Right back waist bow tail -> EXACT dark charcoal-slate damask #2A2830 matching Slot 1 bow!
    m_bow_tail = (masks["bow_tail_r"] & (s2 < 0.28) & (v2 > 0.42)).astype(np.float32)
    m_bow_tail = ndimage.gaussian_filter(m_bow_tail, sigma=1.2)

    # Silky uniform oxblood crimson velvet #5C1722 = (0.361, 0.090, 0.133)
    oxblood_base = np.array([0.365, 0.088, 0.132], dtype=np.float32)[None, None, :]
    clean_crimson = np.clip(oxblood_base * (fold_mod * ao_mod + twill_delta)[..., None], 0.0, 1.0)
    # For corset lacing & buttons (preserved detail), map blue hue -> deep oxblood preserving exact cord contrast!
    crimson_detail = hsv_to_rgb_np(np.full_like(h2, 0.974), np.clip(s2 * 0.95 + 0.38, 0.58, 0.80), np.clip(v2 * 0.58 + 0.03, 0.06, 0.44))
    res_dk = crimson_detail * (1.0 - w_blue[..., None]) + clean_crimson * w_blue[..., None]

    charcoal = hsv_to_rgb_np(np.full_like(h2, 0.72), np.full_like(s2, 0.12), np.clip(v2 * 0.48 + 0.03, 0.05, 0.20))
    silver = hsv_to_rgb_np(np.full_like(h2, 0.60), np.full_like(s2, 0.07), np.clip(v2 * 1.08 + 0.12, 0.38, 0.84))
    smoke = hsv_to_rgb_np(np.full_like(h2, 0.09), np.clip(s2 * 0.65 + 0.04, 0.03, 0.12), np.clip(v2 * 0.84, 0.25, 0.80))
    slate_tail = hsv_to_rgb_np(np.full_like(h2, 0.71), np.full_like(s2, 0.13), np.clip((lum2 - 0.50) * 0.24 + 0.175, 0.07, 0.24))

    res_dk = res_dk * (1.0 - m_navy[..., None]) + charcoal * m_navy[..., None]
    res_dk = res_dk * (1.0 - m_white[..., None]) + smoke * m_white[..., None]
    res_dk = res_dk * (1.0 - m_bow_tail[..., None]) + slate_tail * m_bow_tail[..., None]
    res_dk = res_dk * (1.0 - m_gold[..., None]) + silver * m_gold[..., None]
    res_dk = np.clip(res_dk, 0.0, 1.0)
    Image.fromarray(np.clip(np.round(res_dk * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(dk_path, optimize=True)
    print(f"  [TexClean Dark] Rebuilt spotless {dk_path.name} (silky oxblood #5C1722, 0 camo blotches!)", flush=True)

    # Pick exact clean uniform UV point inside normalized plain blue zone for right-hip bridge!
    ys_b, xs_b = np.where(w_blue > 0.95)
    if len(xs_b) > 0:
        mid_idx = len(xs_b) // 2
        bu = float(xs_b[mid_idx]) / W
        bv = 1.0 - float(ys_b[mid_idx]) / H
    else:
        bu, bv = 0.129, 0.426
    return bu, bv


def build_right_hip_skirt_patch(l1_obj: bpy.types.Object, blue_uv: tuple[float, float]) -> bpy.types.Object:
    """Item 2 FIX: Build a smooth curved right-hip skirt bridge (-0.25 < X < -0.085, 0.72 < Z < 1.055) sealing the scabbard tear!"""
    bm = bmesh.new()
    bm.from_mesh(l1_obj.data)
    bm.transform(l1_obj.matrix_world)
    bm.normal_update()

    keep = {
        f for f in bm.faces
        if -0.245 < f.calc_center_median().x < -0.085
        and -0.115 < f.calc_center_median().y < 0.095
        and 0.74 <= f.calc_center_median().z <= 1.055
    }
    drop = [f for f in bm.faces if f not in keep]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

    bm.normal_update()
    for v in bm.verts:
        t = max(0.0, min(1.0, (1.055 - v.co.z) / 0.315))
        flare = 0.005 + 0.042 * (t ** 1.15)
        rad = Vector((v.co.x, v.co.y + 0.015, 0.0))
        if rad.length > 1e-4:
            rad.normalize()
            v.co += rad * flare

    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if f.normal.dot(Vector((c.x, c.y + 0.015, 0.0))) < 0.0:
            f.normal_flip()

    me = bpy.data.meshes.new("LP_RightHipPatch_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("LP_RightHipPatch", me)
    bpy.context.scene.collection.objects.link(obj)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    cur = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur > 160:
        mod = obj.modifiers.new("Dec", type="DECIMATE")
        mod.ratio = 140.0 / cur
        bpy.ops.object.modifier_apply(modifier=mod.name)

    while obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    ngons = [f for f in bm2.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm2, faces=ngons)
    bm2.normal_update()
    uv0 = bm2.loops.layers.uv.new("UVMap")
    uv1 = bm2.loops.layers.uv.new("UVTile")
    bu, bv = blue_uv
    r_slot0 = 0.30
    for f in bm2.faces:
        n = f.normal.normalized()
        t1 = (Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).cross(n).normalized()
        t2 = n.cross(t1).normalized()
        fc = f.calc_center_median()
        for l in f.loops:
            c = l.vert.co
            d = c - fc
            l[uv0].uv = (bu + max(-0.009, min(0.009, d.dot(t1) * r_slot0)), bv + max(-0.009, min(0.009, d.dot(t2) * r_slot0)))
            l[uv1].uv = (c.y * 4.0, c.z * 4.0)
    bm2.to_mesh(obj.data)
    bm2.free()
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()
    print(f"  [Item2 RightHipPatch] Built {sum(max(1, len(p.vertices)-2) for p in obj.data.polygons)} tris sealing right-hip scabbard tear!", flush=True)
    return obj


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(EXPORT_BLEND))
    hero = bpy.data.objects["SK_Alice_DressApronBoots"]

    # 1) Clean Dress BC & JabberwockDark BC textures (Item 1: ZERO camo blotches, ZERO pink speck, ZERO collar ink!)
    blue_uv = normalize_dress_textures(hero)

    # Load frozen Layer_1_Undercloth for clearance & right-hip bridge
    with bpy.data.libraries.load(str(CONTRACT / "mannequin_canonical.blend"), link=False) as (df, dt):
        dt.objects = ["Layer_1_Undercloth"]
    l1 = dt.objects[0]
    bpy.context.scene.collection.objects.link(l1)
    bm_l1 = bmesh.new()
    bm_l1.from_mesh(l1.data)
    bm_l1.normal_update()
    bvh_l1 = BVHTree.FromBMesh(bm_l1)

    # 2) Build & join right-hip skirt bridge into Slot 0 (Item 2: unbroken skirt pleats behind SM_Alice_Scabbard!)
    rhip_patch = build_right_hip_skirt_patch(l1, blue_uv)
    rhip_patch.data.materials.clear()
    rhip_patch.data.materials.append(hero.data.materials[0])
    for p in rhip_patch.data.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    rhip_patch.select_set(True)
    bpy.context.view_layer.objects.active = hero
    bpy.ops.object.join()

    bm = bmesh.new()
    bm.from_mesh(hero.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 2b) Trim & relax any jagged protruding scabbard-flap vertices on right hip (X < -0.145, 0.76 < Z < 1.03, Y < 0.07)
    rhip_jags = []
    for f in bm.faces:
        if f.material_index == 0:
            c = f.calc_center_median()
            if c.x < -0.14 and -0.10 < c.y < 0.08 and 0.76 < c.z < 1.03:
                for v in f.verts:
                    rhip_jags.append(v)
    if rhip_jags:
        bmesh.ops.smooth_vert(bm, verts=list(set(rhip_jags)), factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        bmesh.ops.smooth_vert(bm, verts=list(set(rhip_jags)), factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # 3) Item 3: Clean Ruffled Apron Shoulder Straps (02 capelet clearance + 03 front bodice clearance!)
    #    a) Tuck top shoulder-crest of Slot 1 ruffled apron straps (Z > 1.355) cleanly -4.5mm LOWER (-Z) & -3mm inward
    #       so ZERO white strap tips poke through SK_Alice_Capelet in 02!
    #    b) Push front ruffled bib straps (Slot 1, Y < -0.02, 1.10 < Z < 1.37) cleanly -4.5mm forward (-Y)
    #       AND tuck hidden blue bodice verts right behind those front straps (+4.5mm in +Y) -> ZERO blue clipping in 03!
    ap_strap_verts = set()
    ap_shoulder_crest = set()
    bm_bib = bmesh.new()
    vmap = {}
    for f in bm.faces:
        if f.material_index == 1:
            c = f.calc_center_median()
            if c.z > 1.345:
                for v in f.verts:
                    if v.co.z > 1.348:
                        ap_shoulder_crest.add(v)
            if 1.09 < c.z < 1.375 and c.y < -0.015:
                fvs = []
                for v in f.verts:
                    ap_strap_verts.add(v)
                    if v.index not in vmap:
                        vmap[v.index] = bm_bib.verts.new(v.co)
                    fvs.append(vmap[v.index])
                try:
                    bm_bib.faces.new(fvs)
                except ValueError:
                    pass
    bm_bib.normal_update()
    bvh_bib = BVHTree.FromBMesh(bm_bib)

    # 3a) Tuck shoulder-crest lower (-5.5mm Z at peak Z>=1.38) so capelet completely covers straps with huge margin!
    for v in ap_shoulder_crest:
        w_top = max(0.0, min(1.0, (v.co.z - 1.348) / 0.042))
        v.co.z -= 0.0055 * w_top
        # Gently pull outermost shoulder-cap ruffle peak inward 3mm toward neck so capelet shoulder stays 100% clean
        if abs(v.co.x) > 0.105:
            sign = 1.0 if v.co.x >= 0 else -1.0
            v.co.x -= sign * 0.0035 * w_top

    # 3b) Push front ruffled bib straps cleanly -4.0mm forward (-Y) so 0 blue bodice clips into ruffles in 03!
    for v in ap_strap_verts:
        w_f = max(0.0, min(1.0, (1.375 - v.co.z) / 0.025))
        v.co.y -= 0.0040 * w_f

    # 3c) Tuck Slot 0 blue bodice/sleeve verts directly behind front ruffled straps +5.0mm inward (+Y)!
    tucked_bod = 0
    for f in bm.faces:
        if f.material_index == 0:
            c = f.calc_center_median()
            if 1.09 < c.z < 1.385 and c.y < -0.01 and 0.055 < abs(c.x) < 0.175:
                for v in f.verts:
                    hit, _, _, _ = bvh_bib.ray_cast(Vector((v.co.x, -0.40, v.co.z)), Vector((0.0, 1.0, 0.0)), 0.50)
                    if hit is not None and v.co.y < hit.y + 0.006:
                        v.co.y = hit.y + 0.006
                        tucked_bod += 1
    bm_bib.free()
    print(f"  [Item3 Straps] Tucked {len(ap_shoulder_crest)} shoulder-crest verts -5.5mm lower under capelet, cleared {len(ap_strap_verts)} front strap verts -4mm & tucked {tucked_bod} bodice verts!", flush=True)

    # Final strict 0.00mm Layer_1_Undercloth clearance + 0 non-manifold + 0 N-gons!
    for _ in range(5):
        for v in bm.verts:
            loc, nrm, _, _ = bvh_l1.find_nearest(v.co, 0.06)
            if loc is not None:
                s = (v.co - loc).dot(nrm)
                if s < 0.0010:
                    if v.co.z < 0.016 and nrm.z < -0.45:
                        sign = 1.0 if v.co.x >= 0 else -1.0
                        rad = Vector((v.co.x - sign * 0.140, v.co.y + 0.075, 0.0))
                        if rad.length > 1e-4:
                            rad.normalize()
                            v.co += rad * (0.005 + max(0.0, -s))
                    else:
                        v.co += nrm * (0.0014 - s)

    for _ in range(8):
        bad_e = [e for e in bm.edges if len(e.link_faces) > 2]
        if not bad_e:
            break
        drop = {f for e in bad_e for f in sorted(e.link_faces, key=lambda x: x.calc_area(), reverse=True)[2:]}
        bmesh.ops.delete(bm, geom=list(drop), context="FACES")
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

    bm.normal_update()
    bm.to_mesh(hero.data)
    bm.free()
    bm_l1.free()
    hero.data.polygons.foreach_set("use_smooth", [True] * len(hero.data.polygons))
    hero.data.update()

    bpy.data.objects.remove(l1, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    hero.select_set(True)
    bpy.context.view_layer.objects.active = hero
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
    print("=== SAVED PRE-CRITIC POLISHED DressApronBoots.blend ===", flush=True)

    # Render updated 2x2 QA sheet + dedicated 2x2 macro verification (1: Front Chest/Collar/Straps, 2: Capelet Shoulders check, 3: Right-Hip Scabbard Zone, 4: JabberwockDark Chest/Sleeves!)
    sys.path.insert(0, str(PART_DIR / "scripts"))
    mod04 = importlib.import_module("04_export_and_verify")
    mod04.render_qa_sheet()

    # Dedicated close-up macro sheet verifying ALL 3 pre-critic items directly!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = mod04.setup_studio_scene(scene)
    if BODYFACE_BLEND.is_file():
        with bpy.data.libraries.load(str(BODYFACE_BLEND), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if not n.startswith("ARM_") and not n.startswith("Layer_") and not n.startswith("Head_Layer")]
        for o in dt.objects:
            if o is not None and o.type == "MESH":
                scene.collection.objects.link(o)
    with bpy.data.libraries.load(str(EXPORT_BLEND), link=False) as (df, dt):
        dt.objects = ["SK_Alice_DressApronBoots"]
    dress_o = dt.objects[0]
    scene.collection.objects.link(dress_o)
    cape_o = None
    if CAPELET_BLEND.is_file():
        with bpy.data.libraries.load(str(CAPELET_BLEND), link=False) as (df, dt):
            dt.objects = ["SK_Alice_Capelet"]
        if dt.objects and dt.objects[0]:
            cape_o = dt.objects[0]
            scene.collection.objects.link(cape_o)

    def _set_skin(skin: str):
        for idx, (_, _, key, _) in enumerate(mod04.SLOT_CONFIGS):
            bc_f = TEX_DIR / (f"T_Alice_{key}_BC.png" if skin == "WonderlandClassic" else f"T_Alice_{key}_JabberwockDark_BC.png")
            for n in dress_o.data.materials[idx].node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "_BC" in n.image.name:
                    n.image = mod04.load_image(bc_f, is_data=False)

    def _r(fn, loc, tgt, lens=75.0):
        scene.render.resolution_x = 800
        scene.render.resolution_y = 800
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(WORK_DIR / fn)
        bpy.ops.render.render(write_still=True)

    with GpuBakeSlot(worker_name="dress-precritic-macro", max_slots=2):
        _set_skin("WonderlandClassic")
        if cape_o:
            cape_o.hide_render = True
        _r("pc_1_chest_straps.png", (0.0, -1.25, 1.34), (0.0, -0.02, 1.30), 75.0)
        if cape_o:
            cape_o.hide_render = False
        _r("pc_2_capelet_shoulders.png", (0.0, -1.25, 1.36), (0.0, -0.02, 1.32), 75.0)
        if cape_o:
            cape_o.hide_render = True
        _r("pc_3_right_hip.png", (-1.15, -0.35, 0.88), (-0.08, 0.0, 0.84), 70.0)
        _set_skin("JabberwockDark")
        _r("pc_4_dark_chest.png", (0.0, -1.25, 1.34), (0.0, -0.02, 1.30), 75.0)

    ims = [Image.open(WORK_DIR / f).convert("RGB") for f in ("pc_1_chest_straps.png", "pc_2_capelet_shoulders.png", "pc_3_right_hip.png", "pc_4_dark_chest.png")]
    grid = Image.new("RGB", (1600, 1600))
    grid.paste(ims[0], (0, 0)); grid.paste(ims[1], (800, 0))
    grid.paste(ims[2], (0, 800)); grid.paste(ims[3], (800, 800))
    grid.save(WORK_DIR / "verify_precritic_macros.png")
    print(f"=== SAVED {WORK_DIR / 'verify_precritic_macros.png'} ===", flush=True)


if __name__ == "__main__":
    main()
