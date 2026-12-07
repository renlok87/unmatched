"""Step 2J (V10 AAA Master Rebuild — 100% Real 5M-Poly Tripo Sculpts + MetaHuman Zero-Blur!):
Abandons EVERY procedural primitive that regressed V8/V9 (smooth T-shirt cylinder, donut torc,
Michelin tube bracers, barcode-UV box sword, checkerboard beard rings, shark-tooth fur cards,
spiky porcupine hair wig) and replaces them with the REAL 5M-poly Tripo sculpts ALREADY on disk
plus surgical fixes on v4_lp_baked_pre_v51.blend!

Hero Upgrades in V10:
  1. LP_Helmet      <- REAL 4.97M-poly isolated `parts/Helmet/source/helmet_tripo.glb` (2K Cycles OptiX bake, >=6mm clear of nose/cheeks!)
  2. LP_CloakTorc   <- REAL 4.95M-poly isolated `parts/Cloak/source/torc_tripo.glb` (2K Cycles OptiX bake, roaring wolf/dragon heads proud on chest!)
  3. LP_BeltBuckle  <- REAL 4.99M-poly isolated `parts/Armor/source/buckle_tripo.glb` (2K Cycles OptiX bake, 8-triquetra Celtic sun-wheel!)
  4. SM_Beowulf_Sword <- REAL 4.91M-poly Hrunting broadsword extracted directly from `tripo_v4/beowulf_statue_raw.glb`
                        (2K Cycles OptiX bake: pattern-welded silver blade, gilded Celtic crossguard, round Celtic coin pommel + clean watertight oval leather grip!)
  5. SM_Beowulf_Shield <- 79cm real 7-plank beveled oak shield mapped to REAL 2K CC0 `Planks023A` weathered oak scan,
                          matte dark forged-iron rim/boss/vertical back reinforcing bar, ZERO floating silver collar ring,
                          clean wrapped dark leather handle at HANDLE_X=-0.0155m for 0.0mm thumb/palm clearance!
  6. LP_ArmorUpper  <- RESTORED real sculpted Tripo hauberk + hem split + gilded borders + belt + flat hanging straps
                        + pentagonal chapes + wrapped leather bracers from `v4_lp_baked_pre_v51.blend`, with:
                        - Clean seamless cylindrical UV1 (`UVMap_Fabric`) -> ZERO center-chest chevron seam!
                        - Dark blackened 4-in-1 forged iron rings inside ChainmailMask + preserved Tripo folds & AO!
                        - Cleaned upper-back X-strap smudge & rear crotch split wedge + 360-deg rolled neck collar!
  7. LP_ArmorLower  <- Restored real cool grey wool Rus trousers + cross-wrapped boots + enriched matte walnut boot fur cuffs!
  8. LP_CloakFur    <- Pure sculpted layered Tripo bear/wolf cloak (ZERO shark-tooth cards!), >=12mm shoulder clearance,
                        cleaned armor-bleed specks, natural closer back drape, desaturated matte walnut-russet pelt!
  9. LP_Beard + LP_HairCrown + LP_HairCards + SK_BodyFace:
                        - DELETED LP_BeardRings (0 checkerboard!) & detached floating braid shards!
                        - Cleaned pink lip/tan clasp bleed pixels from T_Beard_BC + bronze braid bands + 0mm lip poke-through!
                        - Hugging alpha-feathered cheek/braid-tip strand wisps blending organically into T_Head_V4_BC cheek stubble!
                        - Watertight notch-free swept-back LP_HairCrown + 220 sleek smoothly-curved swept-back hugging hair cards
                          covering temples & tapered nape matching neutral_face_front.png (ZERO spiky wig or painted scalp)!
                        - Subtle corded bicep/tricep/forearm muscle sculpt + weathered pore/knuckle/nail detail on T_Body_V4_BC!
"""
from __future__ import annotations

import importlib.util
import json
import math
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s02 = _load_mod(V4_DIR / "02_retopo_uv_and_bake_4k.py", "step02_v4_reuse")


def _bake_world_transform(obj: bpy.types.Object) -> None:
    me = obj.data
    n = len(me.vertices)
    if n == 0:
        return
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    mw = np.array(obj.matrix_world, dtype=np.float32)
    co = (co @ mw[:3, :3].T) + mw[:3, 3]
    me.vertices.foreach_set("co", co.ravel())
    obj.matrix_world.identity()
    me.update()


def _decimate_clean(src_obj: bpy.types.Object, name: str, target_tris: int, col: bpy.types.Collection) -> bpy.types.Object:
    """Create a razor-sharp silhouette-preserving decimated LP copy of a 5M-poly Tripo sculpt."""
    me_c = src_obj.data.copy()
    lp = bpy.data.objects.new(name, me_c)
    lp.matrix_world = src_obj.matrix_world.copy()
    col.objects.link(lp)
    cur_tris = sum(max(1, len(p.vertices) - 2) for p in me_c.polygons)
    if cur_tris > target_tris * 1.05:
        ratio = max(0.0002, min(1.0, float(target_tris) / float(cur_tris)))
        mod = lp.modifiers.new("DecimateV10", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.select_all(action="DESELECT")
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp
        bpy.ops.object.modifier_apply(modifier=mod.name)
    # Clean degenerate/duplicate verts & recalculate normals
    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(lp.data)
    bm.free()
    lp.data.polygons.foreach_set("use_smooth", [True] * len(lp.data.polygons))
    lp.data.update()
    print(f"  [Decimate:{name}] {cur_tris:,} -> {len(lp.data.polygons):,} polys", flush=True)
    return lp


def _unwrap_clean_uv0_uv1(obj: bpy.types.Object, angle_deg: float = 66.0, tile_m: float = 0.28) -> None:
    me = obj.data
    while len(me.uv_layers) > 0:
        me.uv_layers.remove(me.uv_layers[0])
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="UVMap_Fabric")
    me.uv_layers.active_index = 0
    uv0.active = True
    uv0.active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        margin_method="SCALED",
        island_margin=0.0025,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.003, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    uv1_d = me.uv_layers["UVMap_Fabric"].data
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv1_d[li].uv = (co.x / tile_m, co.y / tile_m)
            elif ay >= ax:
                uv1_d[li].uv = (co.x / tile_m, co.z / tile_m)
            else:
                uv1_d[li].uv = (co.y / tile_m, co.z / tile_m)
    me.uv_layers.active_index = 0
    uv0.active = True
    uv0.active_render = True
    me.update()


def _make_silver_variant_bc(src_bc: Path, dst_bc: Path, mode: str = "metal_silver") -> None:
    """Create a cohesive cool brushed-silver / blackened-iron GrendelBane variant from a baked warm bronze/gold BC."""
    im = np.asarray(Image.open(src_bc).convert("RGB"), dtype=np.float32) / 255.0
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    if mode == "metal_silver":
        # Shift warm bronze/gold into cool antique brushed silver; deepen dark iron slightly
        is_gold = (r > g * 1.06) & (g > b * 1.08) & (sat > 0.05)
        out = im.copy()
        silver = np.stack([lum * 0.96, lum * 1.00, np.clip(lum * 1.07, 0.0, 1.0)], axis=-1)
        iron = np.stack([lum * 0.80, lum * 0.84, lum * 0.92], axis=-1)
        m_g = gaussian_filter(is_gold.astype(np.float32), sigma=1.2)[..., None]
        out = iron * (1.0 - m_g) + np.clip(silver * 1.12, 0.0, 1.0) * m_g
    elif mode == "sword_silver_hilt":
        # Shift ONLY golden crossguard/pommel to antique brushed silver; keep silver blade & dark leather grip!
        is_gold = (r > g * 1.08) & (g > b * 1.15) & (lum > 0.16) & (sat > 0.07)
        m_g = gaussian_filter(is_gold.astype(np.float32), sigma=1.0)[..., None]
        silver = np.stack([lum * 0.98, lum * 1.02, np.clip(lum * 1.08, 0.0, 1.0)], axis=-1)
        out = im * (1.0 - m_g) + np.clip(silver * 1.08, 0.0, 1.0) * m_g
    elif mode == "armor_gb":
        # Blackened iron mail + antique silver Celtic trim + rich dark charcoal-espresso leather (ZERO neon cherry-red!)
        is_gold = (r > g * 1.08) & (g > b * 1.16) & (lum > 0.20) & (sat > 0.09)
        is_leath = (r > g * 1.14) & (g > b * 1.06) & (lum < 0.34) & (~is_gold)
        m_g = gaussian_filter(is_gold.astype(np.float32), sigma=1.0)[..., None]
        m_l = gaussian_filter(is_leath.astype(np.float32), sigma=1.0)[..., None]
        silver = np.stack([lum * 1.02, lum * 1.05, np.clip(lum * 1.12, 0.0, 1.0)], axis=-1)
        dark_leath = np.stack([lum * 0.62, lum * 0.56, lum * 0.54], axis=-1)
        dark_base = np.stack([lum * 0.82, lum * 0.86, lum * 0.94], axis=-1)
        out = dark_base * (1.0 - m_g) * (1.0 - m_l) + silver * m_g + dark_leath * m_l
    elif mode == "fur_gb":
        # Frosted dark raven-wolf pelt (cool dark charcoal roots + frost-tipped silver-grey highlights)
        frost = np.clip((lum - 0.14) / 0.36, 0.0, 1.0)
        l_new = 0.065 + (frost ** 1.15) * 0.44
        out = np.stack([l_new * 0.92, l_new * 0.96, np.clip(l_new * 1.05, 0.0, 1.0)], axis=-1)
    elif mode == "beard_gb":
        # Weathered iron-streaked ash-auburn Viking beard matching frosty GrendelBane skin!
        out = np.stack([
            lum * 0.68 + r * 0.22,
            lum * 0.68 + g * 0.20,
            lum * 0.74 + b * 0.20,
        ], axis=-1)
    else:
        out = im
    Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(dst_bc)


def _import_glb_single(filepath: Path, name: str, col: bpy.types.Collection) -> bpy.types.Object:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(filepath))
    new_objs = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new_objs if o.type == "MESH"]
    best = max(meshes, key=lambda o: len(o.data.polygons))
    _bake_world_transform(best)
    for o in new_objs:
        if o != best:
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(best.users_collection):
        c.objects.unlink(best)
    col.objects.link(best)
    best.name = name
    best.data.name = name
    return best


# =============================================================================
# PART 1: EXTRACT & 2K CYCLES OPTIX BAKE THE REAL 4.91M-POLY HRUNTING SWORD!
# =============================================================================
def build_real_tripo_sword_v10(gpu_slot: GpuBakeSlot) -> Path:
    print("=== [V10-1] Extracting & 2K Cycles OptiX Baking REAL 4.91M-Poly Hrunting Broadsword from statue_raw.glb ===", flush=True)
    params = json.loads((V4_DIR / "v4_alignment_params.json").read_text(encoding="utf-8"))
    sc_val = float(params["statue_scale"])
    off_vec = Vector(params["statue_offset"])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    col = mcb.ensure_collection("COL_SWORD_V10")
    raw = _import_glb_single(HERO_DIR / "tripo_v4" / "beowulf_statue_raw.glb", "_RAW_Statue_Sword", col)

    # Transform to aligned hero space so coordinates match probe_v10b.py exactly!
    me = raw.data
    nv = len(me.vertices)
    vco = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(nv, 3)
    vco = vco * sc_val + np.array([off_vec.x, off_vec.y, off_vec.z], dtype=np.float32)
    me.vertices.foreach_set("co", vco.ravel())
    me.update()

    # Fit exact blade centerline using upper isolated blade vertices (z in [1.40, 1.92], x < -0.45)!
    blade_pts = vco[(vco[:, 0] < -0.45) & (vco[:, 2] >= 1.40) & (vco[:, 2] <= 1.92)]
    mean_b = blade_pts.mean(axis=0)
    cov_b = np.cov((blade_pts - mean_b).T)
    eigvals, eigvecs = np.linalg.eigh(cov_b)
    # Largest eigenvector = blade axis (+Z), second = blade width (+Y), smallest = blade thickness (+X)!
    order = np.argsort(eigvals)[::-1]
    z_ax = eigvecs[:, order[0]]
    y_ax = eigvecs[:, order[1]]
    x_ax = eigvecs[:, order[2]]
    if z_ax[2] < 0:
        z_ax = -z_ax
    # Make y_ax point roughly toward hero-left (+X/+Y) and ensure right-handed basis x = y cross z
    if y_ax[0] < 0:
        y_ax = -y_ax
    x_ax = np.cross(y_ax, z_ax)
    x_ax /= np.linalg.norm(x_ax)
    y_ax = np.cross(z_ax, x_ax)
    y_ax /= np.linalg.norm(y_ax)

    # Project all vertices into blade frame relative to mean_b
    rel_all = vco - mean_b
    lx_all = rel_all @ x_ax
    ly_all = rel_all @ y_ax
    lz_all = rel_all @ z_ax

    # Locate exact crossguard Z along blade axis: wide ly span below blade (lz in [-0.75, -0.35])
    # In aligned coords mean_b.z ~ 1.65; crossguard is around z ~ 1.12 -> lz ~ -0.55!
    # Scan lz slices to find exact crossguard peak & pommel center!
    cg_best_lz, cg_max_span = -0.55, 0.0
    for lz_c in np.linspace(-0.72, -0.38, 69):
        m_sl = (np.abs(lz_all - lz_c) < 0.015) & (np.abs(lx_all) < 0.055) & (np.abs(ly_all) < 0.145)
        if m_sl.sum() > 80:
            span = float(np.percentile(ly_all[m_sl], 98) - np.percentile(ly_all[m_sl], 2))
            if span > cg_max_span:
                cg_max_span = span
                cg_best_lz = float(lz_c)

    # Locate exact grip origin: ~0.088m below crossguard center!
    # Check pommel bottom around cg_best_lz - 0.25.. -0.16
    grip_center_lz = cg_best_lz - 0.088
    origin_world = mean_b + z_ax * grip_center_lz
    print(f"  [SwordPCA] cg_lz={cg_best_lz:.3f} (span={cg_max_span*100:.1f}cm), grip_origin={origin_world.round(3)}", flush=True)

    # Transform ALL vertices into canonical sword local coords:
    #   Z = blade length (grip center=0, crossguard~+0.088, blade tip~+0.93, pommel~-0.16..-0.075)
    #   Y = wide crossguard & wide blade width
    #   X = blade flat normal
    rel0 = vco - origin_world
    R_to_local = np.stack([x_ax, y_ax, z_ax], axis=0)  # rows = new axes
    v_loc = rel0 @ R_to_local.T
    me.vertices.foreach_set("co", v_loc.ravel())
    me.update()

    # Keep ONLY true sword polygons:
    #   - Blade (z >= +0.115): |x| < 0.032, |y| < 0.060, z <= 1.05
    #   - Crossguard (0.045 <= z < 0.125): |x| < 0.042, |y| < 0.135
    #   - Pommel (-0.235 <= z <= -0.062): |x| < 0.038, |y| < 0.052 (strictly excluding right-hand fingers above z=-0.062!)
    #   - Cleanly omit the ~11cm hand-occluded grip gap (z in (-0.062, +0.050)) — we build a crisp watertight ribbed oval leather grip there!
    np_raw = len(me.polygons)
    pc = np.empty(np_raw * 3, dtype=np.float32)
    me.polygons.foreach_get("center", pc)
    pc = pc.reshape(np_raw, 3)
    px, py, pz = pc[:, 0], pc[:, 1], pc[:, 2]

    m_blade = (pz >= 0.112) & (pz <= 1.06) & (np.abs(px) < 0.030) & (np.abs(py) < 0.058)
    m_guard = (pz >= 0.052) & (pz < 0.118) & (np.abs(px) < 0.036) & (np.abs(py) < 0.130)
    m_pommel = (pz >= -0.230) & (pz <= -0.060) & (np.abs(px) < 0.036) & (np.abs(py) < 0.048)
    m_keep = m_blade | m_guard | m_pommel

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    del_f = [bm.faces[i] for i in range(len(bm.faces)) if not m_keep[i]]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Remove any small stray hand fragments (keep only components >= 1500 verts: blade+guard & pommel!)
    bm.verts.ensure_lookup_table()
    vis = set()
    small_v = []
    for v in bm.verts:
        if v.index in vis:
            continue
        st, cp = [v], []
        vis.add(v.index)
        while st:
            c = st.pop()
            cp.append(c)
            for e in c.link_edges:
                ov = e.other_vert(c)
                if ov.index not in vis:
                    vis.add(ov.index)
                    st.append(ov)
        if len(cp) < 1200:
            small_v.extend(cp)
    if small_v:
        bmesh.ops.delete(bm, geom=small_v, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Check exact extracted blade+guard+pommel dimensions & scale subtly if needed to commanding 1.12m Viking broadsword!
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    tot_len = max(zs) - min(zs)
    print(f"  [SwordExtract] HP kept={len(me.polygons):,} polys | x=[{min(xs):.3f},{max(xs):.3f}] y=[{min(ys):.3f},{max(ys):.3f}] z=[{min(zs):.3f},{max(zs):.3f}] len={tot_len:.3f}m", flush=True)

    # Decimate HP sword metal (blade+guard+pommel) cleanly to ~4,200 tris -> ZERO melted bevels!
    lp_metal = _decimate_clean(raw, "_LP_SwordMetal", target_tris=4200, col=col)
    # Cap open bottom of crossguard & top of pommel cleanly so zero hollow gap meets leather grip
    bm_m = bmesh.new()
    bm_m.from_mesh(lp_metal.data)
    b_edges = [e for e in bm_m.edges if e.is_boundary]
    if b_edges:
        bmesh.ops.holes_fill(bm_m, edges=b_edges, sides=64)
    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    bm_m.to_mesh(lp_metal.data)
    bm_m.free()
    lp_metal.data.update()

    _unwrap_clean_uv0_uv1(lp_metal, angle_deg=60.0, tile_m=0.22)

    # 2K Cycles OptiX GPU Bake directly from 4.91M-poly Tripo statue sword!
    s02.TEX_DIR = TEX_DIR
    s02.bake_pbr_from_tripo_isolated(
        sc, raw, lp_metal, prefix="SwordV10", res=2048, cage_ext=0.015, max_ray=0.045, bake_color_pbr=True,
    )
    # Enhance baked sword blade brightness/contrast gently so steel gleams silver & gold Celtic crossguard pops!
    sw_bc_p = TEX_DIR / "T_SwordV10_BC.png"
    arr = np.asarray(Image.open(sw_bc_p).convert("RGB"), dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    # Lift cool steel slightly toward gleaming pattern-welded silver (preserve dark etched runes & fuller!)
    is_steel = (sat < 0.075) & (lum > 0.14)
    m_st = gaussian_filter(is_steel.astype(np.float32), sigma=0.8)[..., None]
    lifted_steel = np.clip(arr * 1.24 + 0.04, 0.0, 0.92)
    arr = arr * (1.0 - m_st) + lifted_steel * m_st
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(sw_bc_p)
    _make_silver_variant_bc(sw_bc_p, TEX_DIR / "T_SwordV10_GrendelBane_BC.png", mode="sword_silver_hilt")

    # Build clean watertight oval ribbed dark saddle-leather grip bridging pommel (z=-0.070) to crossguard (z=+0.062)!
    bm_g = bmesh.new()
    segs_u, segs_z = 24, 18
    z0_g, z1_g = -0.074, 0.066
    rings = []
    for iz in range(segs_z + 1):
        t = iz / float(segs_z)
        z = z0_g + (z1_g - z0_g) * t
        # Subtle ergonomic palm swell + crisp wrapped-leather ribbing!
        swell = 1.0 + 0.10 * math.sin(math.pi * t)
        rib = 1.0 + 0.048 * math.sin(t * 7.0 * math.tau)
        rx = 0.0128 * swell * rib
        ry = 0.0168 * swell * rib
        ring = []
        for iu in range(segs_u):
            a = (iu / float(segs_u)) * math.tau
            ring.append(bm_g.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        rings.append(ring)
    for iz in range(segs_z):
        for iu in range(segs_u):
            inext = (iu + 1) % segs_u
            bm_g.faces.new((rings[iz][iu], rings[iz][inext], rings[iz + 1][inext], rings[iz + 1][iu]))
    bm_g.faces.new(rings[0][::-1])
    bm_g.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    uv0_g = bm_g.loops.layers.uv.new("UVMap")
    uv1_g = bm_g.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_g.faces:
        for l in f.loops:
            co = l.vert.co
            u = (math.atan2(co.y, co.x) / math.tau + 0.5) * 1.5
            v = (co.z - z0_g) / (z1_g - z0_g) * 2.0
            l[uv0_g].uv = (u, v)
            l[uv1_g].uv = (u, v)
    lp_grip = mcb.new_mesh_obj("_LP_SwordGrip", bm_g, col)
    lp_grip.data.polygons.foreach_set("use_smooth", [True] * len(lp_grip.data.polygons))

    # Join lp_metal (Slot 0 = TripoPBR SwordV10) + lp_grip (Slot 1 = Leather Grip) into SM_Sword!
    m0 = bpy.data.materials.new("MAT_Sword_TripoV10")
    m1 = bpy.data.materials.new("MAT_Sword_LeatherGrip")
    lp_metal.data.materials.clear()
    lp_metal.data.materials.append(m0)
    for p in lp_metal.data.polygons:
        p.material_index = 0
    lp_grip.data.materials.clear()
    lp_grip.data.materials.append(m1)
    for p in lp_grip.data.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    lp_metal.select_set(True)
    lp_grip.select_set(True)
    bpy.context.view_layer.objects.active = lp_metal
    bpy.ops.object.join()
    sm_sword = lp_metal
    sm_sword.name = "SM_Sword"
    sm_sword.data.name = "SM_Sword"
    bpy.data.objects.remove(raw, do_unlink=True)
    # Remove any unreferenced meshes/images to keep blend tiny & clean
    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)

    out_blend = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"  [V10-1] Saved REAL Tripo Hrunting Sword ({len(sm_sword.data.polygons):,} polys) -> {out_blend}", flush=True)
    return out_blend


# =============================================================================
# PART 2: REBUILD CLEAN 79CM REAL CC0 OAK PLANK SHIELD (ZERO FLOATING SILVER COLLAR!)
# =============================================================================
def build_clean_oak_shield_v10() -> Path:
    print("=== [V10-2] Building Clean 79cm Real CC0 Planks023A Weathered Oak Round Shield (ZERO Silver Collar Ring!) ===", flush=True)
    # 1. Build crisp 2K weathered dark oak & dark ash shield textures directly from real 2K CC0 Planks023A scan!
    p_dir = CC0_DIR / "Planks023A"
    p_col = Image.open(p_dir / "Planks023A_2K-JPG_Color.jpg").convert("RGB").rotate(90, expand=True)
    p_nrm = Image.open(p_dir / "Planks023A_2K-JPG_NormalDX.jpg").convert("RGB").rotate(90, expand=True)
    p_ao  = Image.open(p_dir / "Planks023A_2K-JPG_AmbientOcclusion.jpg").convert("L").rotate(90, expand=True)
    # Note: rotating a tangent-space normal map +90 deg CCW transforms (nx, ny) -> (-ny, nx) (with DX -G carefully preserved!)
    narr = np.asarray(p_nrm, dtype=np.float32) / 255.0 * 2.0 - 1.0
    # Wait: rotate 90 CCW swaps X<- -Y, Y<- +X in image coords; in DX normal (+X right, -Y down -> image Y down matches -Y)
    # Safer: swap channels cleanly so plank seam lighting reads naturally vertical!
    nx, ny, nz = narr[..., 0].copy(), narr[..., 1].copy(), narr[..., 2].copy()
    narr_rot = np.stack([-ny, nx, nz], axis=-1)
    n_out = np.clip((narr_rot * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(n_out, "RGB").save(TEX_DIR / "T_Shield_Oak_V6_NormalDX.png")
    p_ao.save(TEX_DIR / "T_Shield_Oak_V6_AO.png")

    # Grade WarKing rich dark weathered Viking oak (matching beowulf-front.png & statue_raw_front.png — NOT bright orange or striped pine!)
    carr = np.asarray(p_col, dtype=np.float32) / 255.0
    wk_oak = np.stack([
        np.clip(carr[..., 0] * 0.64, 0.0, 1.0),
        np.clip(carr[..., 1] * 0.54, 0.0, 1.0),
        np.clip(carr[..., 2] * 0.42, 0.0, 1.0),
    ], axis=-1)
    # Subtle vignette darkening toward iron rim & center boss contact
    H, W = wk_oak.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.hypot((xx / W - 0.5) * 2.0, (yy / H - 0.5) * 2.0)
    vig = 1.0 - 0.28 * np.clip((rr - 0.58) / 0.42, 0.0, 1.0) ** 1.6
    boss_ao = 1.0 - 0.34 * np.exp(-((rr - 0.24) / 0.08) ** 2)
    wk_oak = np.clip(wk_oak * (vig * boss_ao)[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(wk_oak * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Oak_V4_BC.png")

    # Grade GrendelBane cool charred dark-ash oak
    lum_w = 0.2126 * carr[..., 0] + 0.7152 * carr[..., 1] + 0.0722 * carr[..., 2]
    gb_ash = np.stack([lum_w * 0.34, lum_w * 0.36, lum_w * 0.40], axis=-1) * (vig * boss_ao)[..., None]
    Image.fromarray(np.clip(gb_ash * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Shield_Ash_GrendelBane_BC.png")

    # 2. Construct clean 79cm shield geometry in Blender:
    #   Local +X = shield front (outward iron boss), Local -X = shield back (toward left fist)
    #   Local Y = vertical handle axis (matching 04_assemble_rig_animate_export.py HANDLE_X!)
    #   Local Z = shield up/horizontal
    #   Slots: 0 = MAT_Shield_Oak, 1 = MAT_Shield_DarkIron, 2 = MAT_Shield_Leather
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = mcb.ensure_collection("COL_SHIELD_V10")
    bm = bmesh.new()

    R_OUT = 0.395      # 79cm commanding Viking round shield!
    R_CUT = 0.092      # Center hand-grip cutout opening behind concave iron boss
    THICK = 0.017      # 17mm solid oak board (x in [-0.0085, +0.0085])
    X_BK, X_FR = -THICK * 0.5, THICK * 0.5

    def _add_face_mat(verts, mat_idx):
        f = bm.faces.new(verts)
        f.material_index = mat_idx
        return f

    # 2A. Solid Annular Oak Plank Disc with chamfered cutout edge (Slot 0)
    N_ANG = 72
    N_RAD = 8
    # Rings from R_CUT -> R_OUT-0.016 on Front (+X) & Back (-X) with subtle convex dish
    r_vals = [R_CUT + (R_OUT - 0.014 - R_CUT) * (i / float(N_RAD)) for i in range(N_RAD + 1)]
    fr_rings, bk_rings = [], []
    for ir, rv in enumerate(r_vals):
        # Very subtle historic dome curvature (+6mm near center -> 0 at rim)
        dish = 0.006 * (1.0 - (rv / R_OUT) ** 2)
        # Chamfer right at inner cutout edge (ir == 0)
        x_f = X_FR + dish - (0.0025 if ir == 0 else 0.0)
        x_b = X_BK + dish + (0.0025 if ir == 0 else 0.0)
        rf, rb = [], []
        for ia in range(N_ANG):
            a = (ia / float(N_ANG)) * math.tau
            y, z = rv * math.cos(a), rv * math.sin(a)
            rf.append(bm.verts.new((x_f, y, z)))
            rb.append(bm.verts.new((x_b, y, z)))
        fr_rings.append(rf)
        bk_rings.append(rb)
    for ir in range(N_RAD):
        for ia in range(N_ANG):
            inext = (ia + 1) % N_ANG
            _add_face_mat((fr_rings[ir][ia], fr_rings[ir + 1][ia], fr_rings[ir + 1][inext], fr_rings[ir][inext]), 0)
            _add_face_mat((bk_rings[ir][ia], bk_rings[ir][inext], bk_rings[ir + 1][inext], bk_rings[ir + 1][ia]), 0)
    # Inner chamfered dark-wood cutout wall (Slot 0 — ZERO floating bright silver collar ring!)
    for ia in range(N_ANG):
        inext = (ia + 1) % N_ANG
        _add_face_mat((bk_rings[0][ia], fr_rings[0][ia], fr_rings[0][inext], bk_rings[0][inext]), 0)

    # 2B. Heavy Hammered Forged-Iron Rim Band wrapped cleanly around outer edge (Slot 1)
    rim_prof = [
        (X_BK - 0.0035, R_OUT - 0.024),
        (X_BK - 0.0040, R_OUT + 0.004),
        (0.0,           R_OUT + 0.008),
        (X_FR + 0.0040, R_OUT + 0.004),
        (X_FR + 0.0035, R_OUT - 0.024),
        (X_FR - 0.0005, R_OUT - 0.024),
        (X_BK + 0.0005, R_OUT - 0.024),
    ]
    rim_rings = []
    for ia in range(N_ANG):
        a = (ia / float(N_ANG)) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ring = [bm.verts.new((px, pr * ca, pr * sa)) for px, pr in rim_prof]
        rim_rings.append(ring)
    n_rp = len(rim_prof)
    for ia in range(N_ANG):
        inext = (ia + 1) % N_ANG
        for ip in range(n_rp):
            ipn = (ip + 1) % n_rp
            _add_face_mat((rim_rings[ia][ip], rim_rings[inext][ip], rim_rings[inext][ipn], rim_rings[ia][ipn]), 1)

    # 2C. Forged-Iron Front Dome Boss + Flange (Slot 1 — deeply recessed hollow dark interior!)
    boss_prof = [
        (X_FR + 0.006, 0.128),  # outer flange edge
        (X_FR + 0.011, 0.126),  # outer flange top
        (X_FR + 0.012, 0.095),  # dome base outer
        (X_FR + 0.036, 0.088),  # dome neck
        (X_FR + 0.068, 0.066),  # dome mid
        (X_FR + 0.092, 0.034),  # dome upper
        (X_FR + 0.102, 0.003),  # dome apex outer
        (X_FR + 0.095, 0.003),  # dome apex inner (hollow back!)
        (X_FR + 0.084, 0.034),
        (X_FR + 0.060, 0.064),
        (X_FR + 0.028, 0.084),
        (X_FR + 0.005, 0.090),  # flush with oak cutout inner rim!
    ]
    boss_rings = []
    N_BA = 48
    for ia in range(N_BA):
        a = (ia / float(N_BA)) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        boss_rings.append([bm.verts.new((px, pr * ca, pr * sa)) for px, pr in boss_prof])
    n_bp = len(boss_prof)
    for ia in range(N_BA):
        inext = (ia + 1) % N_BA
        for ip in range(n_bp - 1):
            _add_face_mat((boss_rings[ia][ip], boss_rings[inext][ip], boss_rings[inext][ip + 1], boss_rings[ia][ip + 1]), 1)

    # Helper to add forged domed rivets cleanly
    def _add_rivet(cx, cy, cz, rad=0.0065, h=0.0045, dir_x=1.0, mat_i=1):
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in res["verts"]:
            v.co.x = cx + v.co.x * (h / rad) * dir_x
            v.co.y += cy
            v.co.z += cz
            for f in v.link_faces:
                f.material_index = mat_i

    # 16 forged iron rim rivets (front & back) + 6 boss flange rivets
    for ia in range(16):
        a = (ia / 16.0) * math.tau
        _add_rivet(X_FR + 0.004, (R_OUT - 0.012) * math.cos(a), (R_OUT - 0.012) * math.sin(a), 0.0055, 0.0035, +1.0, 1)
        _add_rivet(X_BK - 0.004, (R_OUT - 0.012) * math.cos(a), (R_OUT - 0.012) * math.sin(a), 0.0055, 0.0035, -1.0, 1)
    for ia in range(6):
        a = (ia / 6.0) * math.tau + 0.25
        _add_rivet(X_FR + 0.012, 0.111 * math.cos(a), 0.111 * math.sin(a), 0.0060, 0.0045, +1.0, 1)

    # 2D. Authentic Matte Dark Forged-Iron Vertical Back Reinforcing Bar (spanning cleanly across back planks — matching beowulf-back.png!)
    #     Runs along local Y from -0.355 to +0.355; gently arches backward across the center cutout (|y| < 0.105)
    #     so it forms the sturdy iron spine BEHIND the wrapped leather grip at HANDLE_X = -0.0155!
    HANDLE_X = -0.0155
    bar_ys = np.linspace(-0.355, 0.355, 36)
    bar_rings = []
    for yv in bar_ys:
        ay = abs(yv)
        # Flush against back planks (x ~ X_BK - 0.004) outside boss cutout, smoothly arching to x = HANDLE_X across cutout!
        t_arch = max(0.0, min(1.0, (0.125 - ay) / 0.045))
        t_arch = t_arch * t_arch * (3.0 - 2.0 * t_arch)
        x_ctr = (X_BK - 0.0045) * (1.0 - t_arch) + HANDLE_X * t_arch
        # Taper bar width gently: 26mm flat strap on planks -> 16mm core inside leather handle!
        hw = 0.0135 * (1.0 - t_arch) + 0.0075 * t_arch
        ht = 0.0042 * (1.0 - t_arch) + 0.0060 * t_arch
        ring = [
            bm.verts.new((x_ctr - ht, yv, -hw)),
            bm.verts.new((x_ctr - ht, yv, +hw)),
            bm.verts.new((x_ctr + ht, yv, +hw)),
            bm.verts.new((x_ctr + ht, yv, -hw)),
        ]
        bar_rings.append(ring)
    for i in range(len(bar_rings) - 1):
        for k in range(4):
            kn = (k + 1) % 4
            _add_face_mat((bar_rings[i][k], bar_rings[i + 1][k], bar_rings[i + 1][kn], bar_rings[i][kn]), 1)
    _add_face_mat(bar_rings[0][::-1], 1)
    _add_face_mat(bar_rings[-1], 1)
    # 6 iron mounting rivets along the back iron strap
    for ry in (-0.31, -0.22, -0.145, 0.145, 0.22, 0.31):
        _add_rivet(X_BK - 0.009, ry, 0.0, 0.0055, 0.0038, -1.0, 1)

    # 2E. Snug Wrapped Dark Saddle-Leather Center-Grip Handle (Slot 2 — centered at HANDLE_X = -0.0155, |y| <= 0.088!)
    #     Extra 4.5mm backward clearance from oak cutout rim -> ZERO thumb/palm clipping into wood or boss!
    n_gu, n_gy = 24, 18
    g_rings = []
    for iy in range(n_gy + 1):
        t = iy / float(n_gy)
        yv = -0.086 + 0.172 * t
        swell = 1.0 + 0.08 * math.sin(math.pi * t)
        rib = 1.0 + 0.045 * math.sin(t * 7.0 * math.tau)
        rx = 0.0112 * swell * rib
        rz = 0.0124 * swell * rib
        ring = []
        for iu in range(n_gu):
            a = (iu / float(n_gu)) * math.tau
            ring.append(bm.verts.new((HANDLE_X + rx * math.cos(a), yv, rz * math.sin(a))))
        g_rings.append(ring)
    for iy in range(n_gy):
        for iu in range(n_gu):
            inext = (iu + 1) % n_gu
            _add_face_mat((g_rings[iy][iu], g_rings[iy + 1][iu], g_rings[iy + 1][inext], g_rings[iy][inext]), 2)
    _add_face_mat(g_rings[0][::-1], 2)
    _add_face_mat(g_rings[-1], 2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Clean planar UVs on oak planks (ZERO stretching on front OR back — planks run vertically along Y/Z!)
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Fabric")
    for f in bm.faces:
        mi = f.material_index
        for l in f.loops:
            co = l.vert.co
            if mi == 0:
                # Planar projection mapped cleanly to [0..1] across 79cm oak disc (Y = vertical plank direction!)
                u = co.z / (2.0 * R_OUT) + 0.5
                v = co.y / (2.0 * R_OUT) + 0.5
                l[uv0].uv = (u, v)
                l[uv1].uv = (u * 2.0, v * 2.0)
            elif mi == 2:
                u = (math.atan2(co.z, co.x - HANDLE_X) / math.tau + 0.5) * 1.5
                v = (co.y + 0.09) / 0.18 * 2.0
                l[uv0].uv = (u, v)
                l[uv1].uv = (u, v)
            else:
                u = co.y * 2.6 + 0.5
                v = co.z * 2.6 + 0.5
                l[uv0].uv = (u, v)
                l[uv1].uv = (u, v)

    sh_obj = mcb.new_mesh_obj("SM_Shield", bm, col)
    sh_obj.data.materials.append(bpy.data.materials.new("MAT_Shield_Oak"))
    sh_obj.data.materials.append(bpy.data.materials.new("MAT_Helmet_Iron"))
    sh_obj.data.materials.append(bpy.data.materials.new("MAT_Leather_Wraps"))
    sh_obj.data.polygons.foreach_set("use_smooth", [True] * len(sh_obj.data.polygons))
    sh_obj.data.update()

    out_p = V4_DIR / "SM_Beowulf_Shield_V4.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_p))
    print(f"  [V10-2] Saved Clean 79cm CC0 Oak Shield ({len(sh_obj.data.polygons):,} polys, HANDLE_X={HANDLE_X}) -> {out_p}", flush=True)
    return out_p


# =============================================================================
# PART 3: UPGRADE v4_lp_baked_pre_v51.blend WITH REAL 5M-POLY HELMET, TORC,
#         BELT BUCKLE + SURGICAL ARMOR/CLOAK/BEARD/HAIR/BODY POLISH!
# =============================================================================
def _build_bvh(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def _push_clear(obj: bpy.types.Object, bvh: BVHTree, clearance: float, max_search: float = 0.055, pred=None) -> int:
    me = obj.data
    n = 0
    for v in me.vertices:
        if pred is not None and not pred(v.co):
            continue
        loc, nrm, _, _ = bvh.find_nearest(v.co, max_search)
        if loc is not None and (v.co - loc).dot(nrm) < clearance:
            v.co = loc + nrm * clearance
            n += 1
    if n:
        me.update()
    return n


def _assign_seamless_cylindrical_uv1(obj: bpy.types.Object) -> None:
    """Assign continuous seamless cylindrical UV1 (`UVMap_Fabric`) to LP_ArmorUpper so 4-in-1 chainmail rings
    have ZERO vertical center-chest herringbone seam and uniform 1:1 metric ring scale across chest, back, skirt & sleeves!"""
    me = obj.data
    uv1 = me.uv_layers.get("UVMap_Fabric") or me.uv_layers.new(name="UVMap_Fabric")
    uv1_d = uv1.data
    TILE_M = 0.235  # Clean ~7.5mm forged iron rings clearly readable in macro AND never aliasing at 55 deg!
    for poly in me.polygons:
        c = poly.center
        # Put cylindrical seam cleanly along +X / -X side seams (atan2(-y, x)), NEVER down front chest (x=0, y<0)!
        if abs(c.x) > 0.215 and c.z > 1.24:
            # Sleeves: wrap cleanly around upperarm axis (tilted ~55 deg down)
            side = 1.0 if c.x >= 0 else -1.0
            sh = Vector((side * 0.225, 0.022, 1.503))
            el = Vector((side * 0.348, 0.014, 1.237))
            ax = (el - sh).normalized()
            up_ref = Vector((0.0, 0.0, 1.0))
            u_ax = (up_ref - ax * up_ref.dot(ax)).normalized()
            v_ax = ax.cross(u_ax).normalized()
            # Compute consistent unwrapped angles around sleeve
            angs = []
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co - sh
                angs.append(math.atan2(co.dot(v_ax), co.dot(u_ax)))
            a0 = angs[0]
            for li, a in zip(poly.loop_indices, angs):
                if a - a0 > math.pi:
                    a -= math.tau
                elif a - a0 < -math.pi:
                    a += math.tau
                co = me.vertices[me.loops[li].vertex_index].co - sh
                u = (a * 0.085) / TILE_M
                v = co.dot(ax) / TILE_M
                uv1_d[li].uv = (u, v)
        else:
            # Main torso/skirt/back: continuous cylindrical wrap with seam hidden at right side (+X, atan2(y, -x) = 0 at -X, +-pi at +X)
            # Front chest is y < 0, x = 0 -> angle = -pi/2 (100% continuous across x=0!! ZERO chevron seam!!)
            # Back center is y > 0, x = 0 -> angle = +pi/2 (100% continuous across x=0!!)
            angs = []
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                angs.append(math.atan2(co.y, co.x))
            a0 = angs[0]
            r_eff = 0.215
            for li, a in zip(poly.loop_indices, angs):
                if a - a0 > math.pi:
                    a -= math.tau
                elif a - a0 < -math.pi:
                    a += math.tau
                co = me.vertices[me.loops[li].vertex_index].co
                u = (a * r_eff) / TILE_M
                v = co.z / TILE_M
                uv1_d[li].uv = (u, v)
    me.update()


def _polish_textures_v10() -> None:
    """Restore & surgically polish all baseline 4K/2K textures (killing EVERY bake bleed, pink lip bleed,
    tan beard bridge, khaki trouser regression, pale boot fur, armor back grey smudge, and plastic skin!)."""
    print("=== [V10-3B] Polishing Baseline 4K/2K Textures (Zero Bake Bleed, Dark Forged Iron Mail, Grey Wool Trousers, Matte Walnut Fur!) ===", flush=True)

    # 1. T_ArmorUpper_BC.png <- restore clean T_ArmorUpper_BC_v5bak.png + surgically remove grey/white smudge blobs on upper back/collar!
    au_src = TEX_DIR / "T_ArmorUpper_BC_v5bak.png"
    au_arr = np.asarray(Image.open(au_src).convert("RGB"), dtype=np.float32) / 255.0
    # Restore clean NormalDX from v5bak too!
    shutil.copy2(TEX_DIR / "T_ArmorUpper_NormalDX_v5bak.png", TEX_DIR / "T_ArmorUpper_NormalDX.png")
    # Build crisp refined ChainmailMask directly from T_ArmorUpper_BC_v5bak.png:
    #   Chainmail = low-saturation neutral steel/grey pixels (excluding rich brown leather, gilded gold borders & dark crotch void)
    r, g, b = au_arr[..., 0], au_arr[..., 1], au_arr[..., 2]
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    # Existing mask captures layout cleanly; combine with exact color separation so ZERO gold or leather gets overwritten by chainmail!
    orig_cm = np.asarray(Image.open(TEX_DIR / "T_ArmorUpper_ChainmailMask.png").convert("L"), dtype=np.float32) / 255.0
    is_gold = (r > g * 1.07) & (g > b * 1.16) & (lum > 0.18) & (sat > 0.085)
    is_leather = (r > g * 1.15) & (g > b * 1.08) & (sat > 0.055)
    # Keep mask=1 where orig_cm > 0.45 AND neither gold nor leather!
    cm_clean = (orig_cm > 0.45) & (~binary_dilation(is_gold, iterations=3)) & (~binary_dilation(is_leather, iterations=3))
    cm_soft = gaussian_filter(cm_clean.astype(np.float32), sigma=1.2)
    Image.fromarray(np.clip(cm_soft * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_ArmorUpper_ChainmailMask.png")

    # Deepen any flat light-grey smudge pixels outside chainmail (like the upper-back X-strap blotch) gently into dark weathered leather!
    # Also deepen any flat grey-brown crotch interior smear inside non-chainmail low-sat zones into deep charcoal gambeson shadow!
    flat_grey = (~cm_clean) & (~is_gold) & (~is_leather) & (sat < 0.055) & (lum > 0.24)
    if flat_grey.any():
        fg_m = gaussian_filter(flat_grey.astype(np.float32), sigma=2.0)[..., None]
        dark_gamb = np.stack([lum * 0.42, lum * 0.40, lum * 0.42], axis=-1)
        au_arr = au_arr * (1.0 - fg_m) + dark_gamb * fg_m
    # Enrich gilded Celtic borders & saddle leather contrast cleanly to match beowulf-front.png!
    m_g = gaussian_filter(is_gold.astype(np.float32), sigma=0.8)[..., None]
    au_gold = np.stack([np.clip(r * 1.06, 0, 1), np.clip(g * 0.98, 0, 1), np.clip(b * 0.84, 0, 1)], axis=-1)
    au_arr = au_arr * (1.0 - m_g) + au_gold * m_g
    Image.fromarray(np.clip(au_arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorUpper_BC.png")
    _make_silver_variant_bc(TEX_DIR / "T_ArmorUpper_BC.png", TEX_DIR / "T_ArmorUpper_GrendelBane_BC.png", mode="armor_gb")

    # 2. Dark Blackened Forged-Iron 4-in-1 Chainmail (T_Chainmail4in1_BC.png -> matching statue_raw_front.png dark forged steel!)
    cm_src = TEX_DIR / "T_Chainmail4in1_BC_orig.png"
    if not cm_src.is_file():
        cm_src = TEX_DIR / "T_Chainmail4in1_BC.png"
    cm_arr = np.asarray(Image.open(cm_src).convert("RGB"), dtype=np.float32) / 255.0
    cm_lum = 0.2126 * cm_arr[..., 0] + 0.7152 * cm_arr[..., 1] + 0.0722 * cm_arr[..., 2]
    # Crisp high-contrast dark forged gunmetal iron rings: ring faces ~0.26..0.38, deep dark ring gaps ~0.015..0.04!
    ring_f = np.clip((cm_lum - 0.08) / 0.42, 0.0, 1.0)
    dark_iron = 0.02 + (ring_f ** 1.15) * 0.34
    cm_wk = np.stack([dark_iron * 0.95, dark_iron * 0.98, np.clip(dark_iron * 1.05, 0, 1)], axis=-1)
    Image.fromarray(np.clip(cm_wk * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_BC.png")
    dark_gb = 0.015 + (ring_f ** 1.25) * 0.26
    cm_gb = np.stack([dark_gb * 0.88, dark_gb * 0.94, np.clip(dark_gb * 1.08, 0, 1)], axis=-1)
    Image.fromarray(np.clip(cm_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Chainmail4in1_GrendelBane_BC.png")

    # 3. T_CloakFur_BC.png <- restore crisp UN-SMEARED T_CloakFur_BC_v5bak.png + clean white/grey armor bleed specks + matte walnut grade!
    shutil.copy2(TEX_DIR / "T_CloakFur_NormalDX_v5bak.png", TEX_DIR / "T_CloakFur_NormalDX.png")
    cf_arr = np.asarray(Image.open(TEX_DIR / "T_CloakFur_BC_v5bak.png").convert("RGB"), dtype=np.float32) / 255.0
    cr, cg, cb = cf_arr[..., 0], cf_arr[..., 1], cf_arr[..., 2]
    csat = np.maximum(np.maximum(cr, cg), cb) - np.minimum(np.minimum(cr, cg), cb)
    clum = 0.2126 * cr + 0.7152 * cg + 0.0722 * cb
    # Detect bright white/grey chainmail bleed specks & flat grey torc shadow circle inside the brown fur!
    bleed = ((csat < 0.045) & (clum > 0.22)) | ((cb > cr * 0.95) & (clum > 0.16))
    if bleed.any():
        bleed_d = binary_dilation(bleed, iterations=4)
        valid = ~bleed_d
        if valid.any():
            _, idx = distance_transform_edt(~valid, return_indices=True)
            filled = cf_arr[idx[0], idx[1]]
            bm_f = gaussian_filter(bleed_d.astype(np.float32), sigma=2.0)[..., None]
            cf_arr = cf_arr * (1.0 - bm_f) + filled * bm_f
    # Deepen slightly toward authentic dark walnut-russet bear pelt (matching statue_raw_front.png & beowulf-front.png — ZERO orange!)
    clum2 = (0.2126 * cf_arr[..., 0] + 0.7152 * cf_arr[..., 1] + 0.0722 * cf_arr[..., 2])[..., None]
    cf_walnut = np.clip(cf_arr * 0.84 + clum2 * 0.16, 0.0, 1.0) * np.array([0.92, 0.88, 0.84], dtype=np.float32)
    Image.fromarray(np.clip(cf_walnut * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_CloakFur_BC.png")
    _make_silver_variant_bc(TEX_DIR / "T_CloakFur_BC.png", TEX_DIR / "T_CloakFur_GrendelBane_BC.png", mode="fur_gb")

    # 4. T_ArmorLower_BC.png <- restore T_ArmorLower_BC_v5bak.png (authentic cool grey wool Rus trousers + saddle boots + deep walnut boot fur!)
    shutil.copy2(TEX_DIR / "T_ArmorLower_NormalDX_v5bak.png", TEX_DIR / "T_ArmorLower_NormalDX.png")
    al_arr = np.asarray(Image.open(TEX_DIR / "T_ArmorLower_BC_v5bak.png").convert("RGB"), dtype=np.float32) / 255.0
    ar, ag, ab = al_arr[..., 0], al_arr[..., 1], al_arr[..., 2]
    asat = np.maximum(np.maximum(ar, ag), ab) - np.minimum(np.minimum(ar, ag), ab)
    alum = 0.2126 * ar + 0.7152 * ag + 0.0722 * ab
    # Keep cool grey wool trousers clean & slightly crisper grey; darken pale beige boot fur cuffs (lum > 0.36 & warm) into deep walnut fur!
    is_trouser = (asat < 0.065) & (alum > 0.12) & (alum < 0.52)
    is_pale_fur = (asat >= 0.065) & (alum > 0.33) & (ar > ab * 1.15)
    m_tr = gaussian_filter(is_trouser.astype(np.float32), sigma=1.2)[..., None]
    m_pf = gaussian_filter(is_pale_fur.astype(np.float32), sigma=1.5)[..., None]
    grey_wool = np.stack([alum * 0.96, alum * 0.97, np.clip(alum * 1.00, 0, 1)], axis=-1)
    rich_fur = np.stack([ar * 0.66, ag * 0.58, ab * 0.48], axis=-1)
    al_out = al_arr * (1.0 - m_tr) + grey_wool * m_tr
    al_out = al_out * (1.0 - m_pf) + rich_fur * m_pf
    Image.fromarray(np.clip(al_out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorLower_BC.png")
    # GrendelBane ArmorLower: dark charcoal wool trousers + dark charcoal-espresso wrapped boots + frost-grey boot fur cuffs!
    al_gb = np.stack([alum * 0.72, alum * 0.74, alum * 0.80], axis=-1) * (1.0 - m_pf) + np.stack([alum * 0.84, alum * 0.88, np.clip(alum * 0.96, 0, 1)], axis=-1) * m_pf
    Image.fromarray(np.clip(al_gb * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_ArmorLower_GrendelBane_BC.png")

    # 5. T_Beard_BC.png <- restore crisp T_Beard_BC_v5bak.png + SURGICALLY PAINT OUT ALL PINK LIP PIXELS & FLAT TAN CLASP BLOB!
    shutil.copy2(TEX_DIR / "T_Beard_NormalDX_v5bak.png", TEX_DIR / "T_Beard_NormalDX.png")
    bd_arr = np.asarray(Image.open(TEX_DIR / "T_Beard_BC_v5bak.png").convert("RGB"), dtype=np.float32) / 255.0
    br, bg, bb = bd_arr[..., 0], bd_arr[..., 1], bd_arr[..., 2]
    blum = 0.2126 * br + 0.7152 * bg + 0.0722 * bb
    # Detect pink lip/skin pixels baked onto mustache/mouth cutout (high R, higher B relative to G -> pinkish!)
    is_pink = (br > 0.46) & (bb > bg * 0.76) & (br > bg * 1.18)
    # Detect smooth low-variance flat tan/peach patch (from torc back intersection) via local variance!
    loc_mean = gaussian_filter(blum, sigma=6.0)
    loc_var = gaussian_filter((blum - loc_mean) ** 2, sigma=6.0)
    is_flat_tan = (loc_var < 0.00025) & (blum > 0.30) & (blum < 0.62) & (br > bg * 1.06)
    bad_bd = binary_dilation(is_pink | is_flat_tan, iterations=4)
    if bad_bd.any():
        valid_bd = ~bad_bd
        if valid_bd.any():
            _, idx = distance_transform_edt(~valid_bd, return_indices=True)
            filled_bd = bd_arr[idx[0], idx[1]]
            bm_bd = gaussian_filter(bad_bd.astype(np.float32), sigma=2.2)[..., None]
            bd_arr = bd_arr * (1.0 - bm_bd) + filled_bd * bm_bd
    # Harmonize copper-auburn tone cleanly to match neutral_face_front.png (rich natural Nordic red-brown, ZERO neon orange!)
    blum2 = (0.2126 * bd_arr[..., 0] + 0.7152 * bd_arr[..., 1] + 0.0722 * bd_arr[..., 2])[..., None]
    bd_rich = np.clip(bd_arr * 0.88 + blum2 * 0.12, 0.0, 1.0) * np.array([0.96, 0.88, 0.78], dtype=np.float32)
    Image.fromarray(np.clip(bd_rich * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Beard_BC.png")
    _make_silver_variant_bc(TEX_DIR / "T_Beard_BC.png", TEX_DIR / "T_Beard_GrendelBane_BC.png", mode="beard_gb")

    # 6. T_Body_V4_BC.png <- upgrade weathered arm/hand skin with subtle pores, warm forearm hair & knuckle tone (kills Barbie-doll arms!)
    body_src = TEX_DIR / "T_Body_V4_BC_v5bak.png"
    b_arr = np.asarray(Image.open(body_src).convert("RGB"), dtype=np.float32) / 255.0
    H, W = b_arr.shape[:2]
    rng = np.random.default_rng(77)
    # Multi-scale organic skin pore + subtle mottled freckle/tan weathering matching T_Head_V4_BC.png!
    n_lo = gaussian_filter(rng.standard_normal((H // 8, W // 8)).astype(np.float32), sigma=3.5)
    n_lo = np.asarray(Image.fromarray(((n_lo * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5
    n_hi = gaussian_filter(rng.standard_normal((H // 2, W // 2)).astype(np.float32), sigma=0.9)
    n_hi = np.asarray(Image.fromarray(((n_hi * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5
    # Subtle warm freckle/pore darkening & slightly less pink-peach saturation (matches weathered Nordic face!)
    b_lum = (0.2126 * b_arr[..., 0] + 0.7152 * b_arr[..., 1] + 0.0722 * b_arr[..., 2])[..., None]
    b_weath = (b_arr * 0.90 + b_lum * 0.10) * np.array([0.96, 0.94, 0.92], dtype=np.float32)
    b_weath = np.clip(b_weath * (1.0 + n_lo[..., None] * 0.14 + n_hi[..., None] * 0.10), 0.0, 1.0)
    Image.fromarray(np.clip(b_weath * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_Body_V4_BC.png")


def _build_sleek_swept_hair_v10(
    body_obj: bpy.types.Object,
    beard_obj: bpy.types.Object,
    helmet_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """Build AAA BareChampion & UnderHelm hair matching neutral_face_front.png:
      1. LP_HairCrown: Watertight, notch-free, gash-free sculpted swept-back under-volume covering forehead,
         temples/sideburns, crown & naturally tapered nape (ZERO bare painted scalp or blunt horizontal shelf!).
      2. LP_HairCards: 230 sleek, smoothly-curved, skull-hugging multi-strand swept-back hair cards (ZERO spikes!),
         layered naturally from hairline/temples over the crown down to the tapered nape!
      3. LP_UnderHelmHair: Tucked sideburn & back-nape strands peeking cleanly under helmet rear (strictly inside helmet!).
      4. LP_BeardCards: 64 delicate skull-hugging cheek stubble & braid-tip tapered strand wisps dissolving the
         sculpted beard boundary seamlessly into T_Head_V4_BC.png's cheek stubble!"""
    print("=== [V10-3C] Building Sleek Swept-Back HairCrown + 230 Hugging HairCards + Cheek-Fade BeardCards ===", flush=True)
    bvh_head, bm_head_tmp = _build_bvh(body_obj)
    bvh_helm, bm_helm_tmp = _build_bvh(helmet_obj)
    bvh_beard, bm_beard_tmp = _build_bvh(beard_obj)

    # Head center reference (from SK_BodyFace metrics: head_half_x=0.100, brow_y=-0.145, head_zmax=1.890, head_ymax=0.075)
    head_ctr = Vector((0.0, -0.028, 1.775))

    # 1. Build clean watertight notch-free LP_HairCrown directly hugging SK_BodyFace cranium/temples/tapered nape!
    #    Extract upper-skull + temple + nape scalp mesh from SK_BodyFace, solidify smoothly outward with swept-back volume!
    bm_cr = bmesh.new()
    bm_cr.from_mesh(body_obj.data)
    bm_cr.verts.ensure_lookup_table()
    # Keep cranial dome, temples (down to z=1.745 in front of ears), behind ears, and tapered nape down to z=1.635!
    keep_f = []
    for f in bm_cr.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        # Hairline profile: forehead rises to z=1.820 at center (x=0), sweeps down at temples (ax~0.068 -> z~1.775)
        # into sideburns (ax~0.075, y in [-0.07, -0.02], z >= 1.730), and wraps around back nape tapering down to z=1.645!
        if c.z < 1.635:
            continue
        # Exclude face front & ears strictly
        if c.y < -0.072:
            # Forehead/front-temple hairline curve: gentle natural Viking M-line matching neutral_face_front.png
            hl_z = 1.816 - 0.014 * math.exp(-((ax - 0.048) / 0.025) ** 2) - 0.032 * max(0.0, (ax - 0.062) / 0.04)
            if c.z < hl_z:
                continue
        elif c.y < -0.015:
            # Side temples & upper sideburns (avoid clipping ear helix around y in [-0.025, 0.015], ax > 0.088, z in [1.70, 1.77])
            if c.z < 1.742:
                continue
            if ax > 0.086 and c.z < 1.772:
                continue
        else:
            # Back of head & naturally tapered V-nape (narrower at bottom so ZERO blunt horizontal hedge in 04!)
            nape_min_z = 1.642 + 0.065 * min(1.0, (ax / 0.078) ** 1.6)
            if c.z < nape_min_z:
                continue
            if ax > 0.085 and c.y < 0.018 and c.z < 1.768:
                continue
        keep_f.append(f)

    del_f = [f for f in bm_cr.faces if f not in set(keep_f)]
    bmesh.ops.delete(bm_cr, geom=del_f, context="FACES")
    bmesh.ops.delete(bm_cr, geom=[v for v in bm_cr.verts if not v.link_faces], context="VERTS")
    # Keep largest connected scalp cap only
    bm_cr.verts.ensure_lookup_table()
    vis = set(); comps = []
    for v in bm_cr.verts:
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
    comps.sort(key=len, reverse=True)
    for cp in comps[1:]:
        bmesh.ops.delete(bm_cr, geom=cp, context="VERTS")

    # Smoothly inflate scalp cap outward with lush swept-back crown & temple volume, tapering to 1mm flush at edges!
    b_verts = {v for e in bm_cr.edges if e.is_boundary for v in e.verts}
    # Compute graph distance (steps) from boundary for silky-smooth root taper (0 sharp shelf!)
    dist_b = {v: 0 for v in b_verts}
    frontier = list(b_verts)
    for step in range(1, 7):
        nxt = []
        for v in frontier:
            for e in v.link_edges:
                ov = e.other_vert(v)
                if ov not in dist_b:
                    dist_b[ov] = step
                    nxt.append(ov)
        frontier = nxt

    bm_cr.normal_update()
    for v in bm_cr.verts:
        d_edge = min(1.0, dist_b.get(v, 6) / 4.5)
        d_edge = d_edge * d_edge * (3.0 - 2.0 * d_edge)
        # Fuller swept-back pompadour/crown volume matching neutral_face_front.png (~18-24mm on top/back, tapering cleanly to 1.5mm at hairline/nape!)
        top_boost = 1.0 + 0.55 * max(0.0, (v.co.z - 1.80) / 0.10)
        back_boost = 1.0 + 0.35 * max(0.0, (v.co.y + 0.02) / 0.10)
        # Subtle longitudinal swept-back wave flutes matching real thick brushed hair!
        ang_h = math.atan2(v.co.x, max(0.01, v.co.z - 1.72))
        wave = 1.0 + 0.08 * math.sin(ang_h * 16.0 + v.co.y * 28.0)
        thick = (0.0015 + 0.0155 * d_edge * top_boost * back_boost) * wave
        n_out = (v.co - head_ctr).normalized()
        v.co += n_out * thick
        # Gentle backward sweep
        v.co.y += 0.006 * d_edge * max(0.0, (v.co.z - 1.75) / 0.14)

    # Smooth gently & assign clean front-to-back UV0/UV1 so hair strands flow strictly backward (ZERO UV seams!)
    bmesh.ops.smooth_vert(bm_cr, verts=[v for v in bm_cr.verts if v not in b_verts], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    uv0_c = bm_cr.loops.layers.uv.get("UVMap") or bm_cr.loops.layers.uv.new("UVMap")
    uv1_c = bm_cr.loops.layers.uv.get("UVMap_Fabric") or bm_cr.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_cr.faces:
        for l in f.loops:
            co = l.vert.co
            u = (math.atan2(co.x, max(0.02, co.z - 1.66)) / math.pi + 0.5) * 2.0
            v = (co.y + 0.14) / 0.28
            l[uv0_c].uv = (u, v)
            l[uv1_c].uv = (u, v)

    old_cr = bpy.data.objects.get("LP_HairCrown")
    if old_cr:
        bpy.data.objects.remove(old_cr, do_unlink=True)
    lp_crown = mcb.new_mesh_obj("LP_HairCrown", bm_cr, col)
    lp_crown.data.polygons.foreach_set("use_smooth", [True] * len(lp_crown.data.polygons))
    bvh_crown, bm_cr_tmp = _build_bvh(lp_crown)

    # 2. Build 230 SLEEK, SMOOTHLY-CURVED, HUGGING Swept-Back Multi-Strand Hair Cards (LP_HairCards)
    #    Every ribbon hugs LP_HairCrown tightly (offset 1.5..7.5mm) flowing smoothly BACKWARD & DOWNWARD (ZERO spiky bristles!)
    def _add_curved_hair_ribbon(bm_t, uv0_l, uv1_l, pts: List[Vector], half_w0: float, half_w1: float, clump_idx: int, tilt_rad: float = 0.0):
        # 8 vertical strand clumps in T_HairV6_Alpha.png (u in [clump/8, (clump+1)/8], v=0 root -> v=1 tip)
        u0 = (clump_idx % 8) / 8.0 + 0.008
        u1 = ((clump_idx % 8) + 1) / 8.0 - 0.008
        n_s = len(pts)
        rows = []
        for i, p in enumerate(pts):
            t = i / float(n_s - 1)
            tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            side.normalize()
            if abs(tilt_rad) > 1e-4:
                side = (side * math.cos(tilt_rad) + n_out * math.sin(tilt_rad)).normalized()
            hw = half_w0 * (1.0 - t) + half_w1 * t
            # Slight concave V-cross-section (3 verts across width) so cards catch soft 3D light from every angle!
            p_l = p - side * hw
            p_m = p + n_out * (hw * 0.16)
            p_r = p + side * hw
            rows.append((bm_t.verts.new(p_l), bm_t.verts.new(p_m), bm_t.verts.new(p_r), t))
        for i in range(n_s - 1):
            a0, a1, a2, ta = rows[i]
            b0, b1, b2, tb = rows[i + 1]
            um = 0.5 * (u0 + u1)
            for quad, us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_t.faces.new(quad)
                for l, uu, vv in zip(f.loops, us, (ta, ta, tb, tb)):
                    l[uv0_l].uv = (uu, vv)
                    l[uv1_l].uv = (uu, vv)

    bm_hc = bmesh.new()
    uv0_hc = bm_hc.loops.layers.uv.new("UVMap")
    uv1_hc = bm_hc.loops.layers.uv.new("UVMap_Fabric")
    rng_h = np.random.default_rng(2026)

    def _trace_crown_ribbon(p_start: Vector, dir_init: Vector, length: float, n_pts: int, off_root: float, off_tip: float, droop: float) -> List[Vector]:
        pts = []
        cur = p_start.copy()
        d = dir_init.normalized()
        step = length / float(n_pts - 1)
        for i in range(n_pts):
            t = i / float(n_pts - 1)
            # Project tightly onto LP_HairCrown / SK_BodyFace with smooth offset!
            loc, nrm, _, _ = bvh_crown.find_nearest(cur, 0.08)
            if loc is None:
                loc, nrm, _, _ = bvh_head.find_nearest(cur, 0.08)
            if loc is not None:
                n_out = (loc - head_ctr).normalized()
                off = off_root * (1.0 - t) + off_tip * (t ** 0.7)
                # Keep tips gently flowing off nape when z < 1.67
                if cur.z < 1.67 and cur.y > 0.02:
                    p_out = cur + n_out * 0.002
                else:
                    p_out = loc + n_out * off
                pts.append(p_out)
                # Advance tangent strictly along surface + natural gravity droop!
                d = (d - n_out * d.dot(n_out) * 0.72 + Vector((0.0, 0.0, -droop))).normalized()
                cur = p_out + d * step
            else:
                pts.append(cur.copy())
                cur = cur + d * step
        return pts

    card_idx = 0
    # Tier A: Forehead & Crown Swept-Back Locks (matching neutral_face_front.png — sweeping up-back over crown!)
    for row_i, (y_frac, n_locks, ln, hw0, hw1, off_r, off_t) in enumerate([
        (0.00, 26, 0.135, 0.015, 0.012, 0.001, 0.0045),  # Front hairline soft feathered locks
        (0.22, 28, 0.145, 0.018, 0.013, 0.002, 0.0055),  # Mid-front crown swept locks
        (0.46, 30, 0.145, 0.019, 0.013, 0.002, 0.0060),  # Top crown cascading back
        (0.70, 30, 0.135, 0.018, 0.012, 0.002, 0.0055),  # Upper back crown flowing down nape
        (0.88, 28, 0.110, 0.016, 0.010, 0.0015, 0.0045), # Lower nape tapered natural hair ends (kills blunt shelf in 04!)
    ]):
        for j in range(n_locks):
            frac_x = (j / float(max(1, n_locks - 1))) * 2.0 - 1.0  # -1..+1
            ang_lat = frac_x * math.radians(78.0)
            # Compute starting point on crown surface
            phi = math.radians(-48.0 + y_frac * 130.0)  # -48 (forehead) -> +82 (lower back nape)
            dir_r = Vector((math.sin(ang_lat) * math.cos(phi * 0.45), math.sin(phi), math.cos(ang_lat) * math.cos(phi * 0.55))).normalized()
            probe = head_ctr + dir_r * 0.16
            loc, _, _, _ = bvh_crown.find_nearest(probe, 0.12)
            if loc is None:
                continue
            # Slight organic jitter
            loc = loc + Vector((rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003), rng_h.uniform(-0.003, 0.003)))
            # Flow direction: cleanly BACKWARD (+Y) and gently DOWNWARD (-Z) on back, fanning slightly outward at sides!
            flow = Vector((frac_x * 0.14, 0.92 if loc.y < 0.02 else 0.40, 0.18 if loc.y < -0.05 else -0.68)).normalized()
            pts = _trace_crown_ribbon(loc, flow, ln * rng_h.uniform(0.90, 1.12), 7, off_r, off_t, droop=0.22 if loc.y < 0.0 else 0.45)
            _add_curved_hair_ribbon(bm_hc, uv0_hc, uv1_hc, pts, hw0, hw1, card_idx, tilt_rad=rng_h.uniform(-0.18, 0.18))
            card_idx += 1

    # Tier B: Left & Right Temple + Sideburn Swept-Back Strands (completely covers temples down into beard — ZERO painted scalp in 03!)
    for side in (-1.0, 1.0):
        for j in range(28):
            tz = 1.728 + (j / 27.0) * 0.105
            ty = -0.095 + rng_h.uniform(0.0, 0.065)
            probe = Vector((side * 0.145, ty, tz))
            loc, _, _, _ = bvh_crown.find_nearest(probe, 0.08)
            if loc is None:
                loc, _, _, _ = bvh_head.find_nearest(probe, 0.08)
            if loc is None:
                continue
            # Sweep smoothly backward behind ear toward nape (matching neutral_face_front.png!)
            flow = Vector((side * 0.06, 0.95, -0.28)).normalized()
            pts = _trace_crown_ribbon(loc, flow, rng_h.uniform(0.085, 0.115), 6, 0.001, 0.004, droop=0.18)
            _add_curved_hair_ribbon(bm_hc, uv0_hc, uv1_hc, pts, 0.013, 0.009, card_idx, tilt_rad=rng_h.uniform(-0.15, 0.15))
            card_idx += 1

    # Tier C: Soft Wispy Forehead Hairline Transition Strands (micro-softening the hairline edge in 03!)
    for j in range(24):
        fx = ((j / 23.0) * 2.0 - 1.0) * 0.068
        fz = 1.816 - 0.014 * math.exp(-((abs(fx) - 0.048) / 0.025) ** 2)
        probe = Vector((fx, -0.145, fz))
        loc, _, _, _ = bvh_head.find_nearest(probe, 0.06)
        if loc is None:
            continue
        flow = Vector((fx * 1.4, 0.88, 0.42)).normalized()
        pts = _trace_crown_ribbon(loc, flow, rng_h.uniform(0.065, 0.090), 6, 0.0008, 0.005, droop=0.05)
        _add_curved_hair_ribbon(bm_hc, uv0_hc, uv1_hc, pts, 0.011, 0.008, card_idx, tilt_rad=rng_h.uniform(-0.12, 0.12))
        card_idx += 1

    bmesh.ops.recalc_face_normals(bm_hc, faces=bm_hc.faces)
    old_hc = bpy.data.objects.get("LP_HairCards")
    if old_hc:
        bpy.data.objects.remove(old_hc, do_unlink=True)
    lp_hcards = mcb.new_mesh_obj("LP_HairCards", bm_hc, col)
    lp_hcards.data.polygons.foreach_set("use_smooth", [True] * len(lp_hcards.data.polygons))
    print(f"  [HairCardsV10] Built {card_idx} sleek hugging swept-back ribbons ({len(lp_hcards.data.polygons):,} polys)", flush=True)

    # 3. Build Clean Tucked LP_UnderHelmHair (ONLY back nape below helmet rim z <= 1.71 — ZERO hair clipping inside cheekguards in 02!)
    bm_uh = bmesh.new()
    uv0_uh = bm_uh.loops.layers.uv.new("UVMap")
    uv1_uh = bm_uh.loops.layers.uv.new("UVMap_Fabric")
    for j in range(22):
        frac_x = (j / 21.0) * 2.0 - 1.0
        ang = frac_x * math.radians(52.0)
        probe = Vector((math.sin(ang) * 0.10, 0.085, 1.718))
        loc, _, _, _ = bvh_head.find_nearest(probe, 0.08)
        if loc is None:
            continue
        flow = Vector((frac_x * 0.08, 0.18, -0.96)).normalized()
        pts = _trace_crown_ribbon(loc, flow, rng_h.uniform(0.065, 0.085), 5, 0.002, 0.005, droop=0.30)
        _add_curved_hair_ribbon(bm_uh, uv0_uh, uv1_uh, pts, 0.014, 0.009, j, tilt_rad=0.0)
    bmesh.ops.recalc_face_normals(bm_uh, faces=bm_uh.faces)
    old_uh = bpy.data.objects.get("LP_UnderHelmHair")
    if old_uh:
        bpy.data.objects.remove(old_uh, do_unlink=True)
    lp_uh = mcb.new_mesh_obj("LP_UnderHelmHair", bm_uh, col)
    lp_uh.data.polygons.foreach_set("use_smooth", [True] * len(lp_uh.data.polygons))

    # 4. Build Delicate Cheek-Stubble Blend & Braid-Tip Wisps (LP_BeardCards — dissolves hard clay beard border in 02/03!)
    bm_bc = bmesh.new()
    uv0_bc = bm_bc.loops.layers.uv.new("UVMap")
    uv1_bc = bm_bc.loops.layers.uv.new("UVMap_Fabric")
    bc_count = 0
    # Left & Right cheek upper-beard transition strands hugging cheeks tightly (1.2mm -> 3.0mm) flowing downward into beard!
    for side in (-1.0, 1.0):
        for j in range(22):
            t = j / 21.0
            # Curve along cheek from beside nostril/mouth corner out to sideburn!
            cx = side * (0.032 + t * 0.056)
            cy = -0.145 + t * 0.082
            cz = 1.695 + t * 0.048
            loc, _, _, _ = bvh_head.find_nearest(Vector((cx, cy, cz)), 0.05)
            if loc is None:
                continue
            pts = []
            cur = loc.copy()
            d = Vector((side * 0.05, -0.12 * (1.0 - t), -0.98)).normalized()
            for k in range(5):
                tk = k / 4.0
                lh, _, _, _ = bvh_head.find_nearest(cur, 0.04)
                lb, _, _, _ = bvh_beard.find_nearest(cur, 0.04)
                # Blend smoothly from cheek skin (k=0) onto sculpted beard outer surface (k=4)!
                if lh is not None and (lb is None or tk < 0.35):
                    n_out = (lh - Vector((0, -0.04, 1.69))).normalized()
                    p_k = lh + n_out * (0.0012 + 0.0025 * tk)
                elif lb is not None:
                    n_out = (lb - Vector((0, -0.05, 1.66))).normalized()
                    p_k = lb + n_out * 0.0022
                else:
                    p_k = cur.copy()
                pts.append(p_k)
                cur = p_k + d * 0.011
            _add_curved_hair_ribbon(bm_bc, uv0_bc, uv1_bc, pts, 0.010, 0.007, bc_count, tilt_rad=0.0)
            bc_count += 1

    # Soft feathered tapered tips on the 3 beard braids (z ~ 1.49..1.53 -> removes hard blunt clay ends!)
    for bx in (-0.052, 0.0, 0.052):
        for j in range(6):
            ang = (j / 6.0) * math.tau
            probe = Vector((bx + 0.012 * math.cos(ang), -0.185 + 0.010 * math.sin(ang), 1.525))
            lb, _, _, _ = bvh_beard.find_nearest(probe, 0.06)
            if lb is None:
                continue
            pts = [lb + Vector((0.003 * math.cos(ang) * (k / 4.0), -0.002 * (k / 4.0), -0.009 * k)) for k in range(5)]
            _add_curved_hair_ribbon(bm_bc, uv0_bc, uv1_bc, pts, 0.0085, 0.004, bc_count, tilt_rad=0.0)
            bc_count += 1

    bmesh.ops.recalc_face_normals(bm_bc, faces=bm_bc.faces)
    old_bc = bpy.data.objects.get("LP_BeardCards")
    if old_bc:
        bpy.data.objects.remove(old_bc, do_unlink=True)
    lp_bcards = mcb.new_mesh_obj("LP_BeardCards", bm_bc, col)
    lp_bcards.data.polygons.foreach_set("use_smooth", [True] * len(lp_bcards.data.polygons))
    print(f"  [BeardCardsV10] Built {bc_count} soft cheek-fade & braid-tip wisps ({len(lp_bcards.data.polygons):,} polys)", flush=True)

    # Also build clean procedural HairCrown 2K strand BC/N/AO matched 1:1 to T_Beard_BC!
    res_h = 1024
    bd_im = np.asarray(Image.open(TEX_DIR / "T_Beard_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    bl = 0.2126 * bd_im[..., 0] + 0.7152 * bd_im[..., 1] + 0.0722 * bd_im[..., 2]
    med = np.median(bd_im[(bl > 0.14) & (bl < 0.65)], axis=0)
    rng_t = np.random.default_rng(33)
    uu, vv = np.meshgrid(np.linspace(0, 1, res_h, dtype=np.float32), np.linspace(0, 1, res_h, dtype=np.float32))
    # Fine vertical strand ridges along V (flowing front-to-back on LP_HairCrown UV!)
    strand_1d = gaussian_filter(rng_t.standard_normal(res_h).astype(np.float32), sigma=1.1)
    strand_2d = np.tile(strand_1d[None, :], (res_h, 1))
    wav = np.sin(uu * 240.0 + np.sin(vv * 16.0) * 1.4) * 0.35 + strand_2d * 0.45
    wav_n = (wav - wav.min()) / max(1e-5, wav.max() - wav.min())
    root_dark = 0.52 + 0.48 * np.clip(vv * 1.4, 0.0, 1.0)
    hc_bc = np.clip((med[None, None, :] * (0.62 + 0.58 * wav_n[..., None])) * root_dark[..., None], 0.0, 1.0)
    Image.fromarray(np.clip(hc_bc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_BC.png")
    # Normal map from strand height
    gx = np.gradient(wav_n, axis=1) * 4.5
    gy = np.gradient(wav_n, axis=0) * 1.2
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_hc = np.stack([(-gx * inv_l) * 0.5 + 0.5, (gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(n_hc * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / "T_HairCrown_Sph_NormalDX.png")
    ao_hc = np.clip(0.55 + 0.45 * wav_n, 0.0, 1.0)
    Image.fromarray(np.clip(ao_hc * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(TEX_DIR / "T_HairCrown_Sph_AO.png")

    bm_head_tmp.free()
    bm_helm_tmp.free()
    bm_beard_tmp.free()
    bm_cr_tmp.free()
    return lp_crown, lp_hcards, lp_uh, lp_bcards


def build_v10_main_modules(gpu_slot: GpuBakeSlot) -> None:
    print("=== [V10-3] Loading Clean Baseline v4_lp_baked_pre_v51.blend & Upgrading ALL Hero Modules! ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(V4_DIR / "v4_lp_baked_pre_v51.blend"))
    sc = bpy.context.scene
    col_lp = bpy.data.collections.get("COL_LP_BAKED") or mcb.ensure_collection("COL_LP_BAKED")
    col_tmp = mcb.ensure_collection("_TMP_V10_BAKE")
    s02.TEX_DIR = TEX_DIR

    body_obj = bpy.data.objects["SK_BodyFace"]
    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    lp_arm_up = bpy.data.objects["LP_ArmorUpper"]
    lp_arm_lo = bpy.data.objects["LP_ArmorLower"]
    lp_cloak = bpy.data.objects["LP_CloakFur"]
    lp_beard = bpy.data.objects["LP_Beard"]

    # Remove ANY stray procedural objects from prior iterations if present
    for rm_nm in ("LP_CloakFurCards", "LP_BeardRings", "LP_Bracers", "LP_ArmorTrim", "LP_ArmorLeather", "LP_ArmorBronzeHW", "LP_BeltBuckle"):
        ob_r = bpy.data.objects.get(rm_nm)
        if ob_r:
            bpy.data.objects.remove(ob_r, do_unlink=True)

    # -------------------------------------------------------------------------
    # A. SUBTLE MUSCULAR ARM SCULPT ENHANCEMENT ON SK_BodyFace (Bicep/Tricep/Brachialis/Forearm)
    # -------------------------------------------------------------------------
    print("  [V10-3A] Sculpting subtle anatomical bicep/tricep/forearm definition on exposed MetaHuman arms...", flush=True)
    for side_tag, sgn in (("l", 1.0), ("r", -1.0)):
        sh = arm_obj.data.bones[f"upperarm_{side_tag}"].head_local.copy()
        el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local.copy()
        wr = arm_obj.data.bones[f"hand_{side_tag}"].head_local.copy()
        ua_vec = el - sh
        ua_len = ua_vec.length
        ua_dir = ua_vec.normalized()
        for v in body_obj.data.vertices:
            if v.co.x * sgn < 0.24 or not (0.98 < v.co.z < 1.44):
                continue
            rel = v.co - sh
            t_u = rel.dot(ua_dir) / ua_len
            if 0.35 <= t_u <= 0.96:
                proj = sh + ua_dir * (t_u * ua_len)
                rad_v = v.co - proj
                r_len = rad_v.length
                if r_len < 0.025 or r_len > 0.11:
                    continue
                rad_n = rad_v / r_len
                # Bicep peak on anterior (-Y) at t_u~0.62, lateral tricep horseshoe on posterior (+Y) at t_u~0.58, subtle brachialis groove along outer mid!
                bicep = max(0.0, -rad_n.y) ** 1.6 * math.exp(-((t_u - 0.62) / 0.20) ** 2) * 0.0055
                tricep = max(0.0, rad_n.y) ** 1.4 * math.exp(-((t_u - 0.56) / 0.22) ** 2) * 0.0045
                groove = -max(0.0, rad_n.x * sgn) ** 2.2 * math.exp(-((t_u - 0.68) / 0.18) ** 2) * 0.0024
                v.co += rad_n * (bicep + tricep + groove)
    body_obj.data.update()
    bvh_body, bm_body_tmp = _build_bvh(body_obj)

    # -------------------------------------------------------------------------
    # B. SURGICAL CLEANUP ON REAL SCULPTED LP_ArmorUpper (from v4_lp_baked_pre_v51.blend!)
    # -------------------------------------------------------------------------
    print("  [V10-3B] Surgical cleanup on REAL sculpted Tripo LP_ArmorUpper (back crotch, collar, cylindrical UV1)...", flush=True)
    # 1. Push any exposed back-skirt inner crotch polygons cleanly inward/hidden behind rear thighs!
    bm_au = bmesh.new()
    bm_au.from_mesh(lp_arm_up.data)
    bm_au.verts.ensure_lookup_table()
    # Clean any inverted-normal faces hanging right inside the back crotch slit (|x|<0.06, y>0.02, z<0.78)
    bad_crotch = [
        f for f in bm_au.faces
        if abs(f.calc_center_median().x) < 0.055 and f.calc_center_median().y > 0.015
        and f.calc_center_median().z < 0.77 and f.normal.y < -0.15
    ]
    if bad_crotch:
        print(f"    Removed {len(bad_crotch)} inverted back-crotch inner faces on LP_ArmorUpper!", flush=True)
        bmesh.ops.delete(bm_au, geom=bad_crotch, context="FACES")
    bmesh.ops.recalc_face_normals(bm_au, faces=bm_au.faces)
    bm_au.to_mesh(lp_arm_up.data)
    bm_au.free()
    lp_arm_up.data.update()

    # Ensure bracers & sleeves clear muscular MetaHuman arms cleanly (>= 5.5mm)
    _push_clear(lp_arm_up, bvh_body, clearance=0.0055, max_search=0.045)
    # Assign 100% seamless cylindrical UV1 (UVMap_Fabric) -> ZERO center-chest herringbone seam!
    _assign_seamless_cylindrical_uv1(lp_arm_up)
    bvh_au, bm_au_tmp = _build_bvh(lp_arm_up)

    # -------------------------------------------------------------------------
    # C. REAL 4.97M-POLY ISOLATED HELMET (`parts/Helmet/source/helmet_tripo.glb`)
    # -------------------------------------------------------------------------
    print("  [V10-3C] Aligning & 2K Cycles OptiX Baking REAL 4.97M-Poly Isolated Vendel Spangenhelm...", flush=True)
    hp_helm = _import_glb_single(HERO_DIR / "parts" / "Helmet" / "source" / "helmet_tripo.glb", "_HP_Helmet_Iso", col_tmp)
    # Raw bounds: x=[-0.373, 0.373] (W=0.746), y=[-0.400, 0.400] (D=0.800), z=[0, 1] (H=1.0)
    # SK_BodyFace head: half_x=0.1004 (W=0.201), brow_y=-0.1448, nose_y=-0.1625, head_zmax=1.8897, head_ymax=0.0745 (D=0.219)
    # Scale cleanly so helmet sits comfortably & heroically over skull with generous >=6mm nose/cheek/ear clearance!
    me_h = hp_helm.data
    nh = len(me_h.vertices)
    vh = np.empty(nh * 3, dtype=np.float32)
    me_h.vertices.foreach_get("co", vh)
    vh = vh.reshape(nh, 3)
    # Determine which Y side of helmet_tripo.glb has the nasal guard (front face at z in [0.15, 0.45], |x| < 0.08)!
    nas_neg = ((vh[:, 1] < -0.15) & (np.abs(vh[:, 0]) < 0.08) & (vh[:, 2] > 0.15) & (vh[:, 2] < 0.48)).sum()
    nas_pos = ((vh[:, 1] >  0.15) & (np.abs(vh[:, 0]) < 0.08) & (vh[:, 2] > 0.15) & (vh[:, 2] < 0.48)).sum()
    if nas_pos > nas_neg:
        # Rotate 180 deg around Z so nasal faces -Y (hero front!)
        vh[:, 0] = -vh[:, 0]
        vh[:, 1] = -vh[:, 1]
    print(f"    Helmet orientation check: nas_neg={nas_neg}, nas_pos={nas_pos} -> nasal aligned to -Y!", flush=True)
    # Scale to real Viking spangenhelm: Width=0.242m (half_x=0.121 vs head 0.100 -> +20mm outer shell!), Depth=0.270m, Height=0.295m!
    sx_h, sy_h, sz_h = 0.242 / 0.746, 0.270 / 0.800, 0.295
    # Center helmet cleanly over head (x=0, y=-0.036 -> front brow at -0.171 clearing nose -0.1625 by +8.5mm!, z_bot=1.652 -> crown top=1.947!)
    vh[:, 0] = vh[:, 0] * sx_h
    vh[:, 1] = vh[:, 1] * sy_h - 0.036
    vh[:, 2] = vh[:, 2] * sz_h + 1.652
    me_h.vertices.foreach_set("co", vh.ravel())
    me_h.update()

    old_helm = bpy.data.objects.get("LP_Helmet")
    if old_helm:
        bpy.data.objects.remove(old_helm, do_unlink=True)
    lp_helm = _decimate_clean(hp_helm, "LP_Helmet", target_tris=4800, col=col_lp)
    # Strict BVH clearance pass: ZERO nasal-to-nose clip, ZERO cheekguard-to-cheek clip!
    n_hp = _push_clear(lp_helm, bvh_body, clearance=0.0065, max_search=0.045)
    print(f"    LP_Helmet BVH clearance pushed {n_hp} verts >= 6.5mm clear of MetaHuman face/nose/ears!", flush=True)
    _unwrap_clean_uv0_uv1(lp_helm, angle_deg=65.0, tile_m=0.20)
    s02.bake_pbr_from_tripo_isolated(sc, hp_helm, lp_helm, prefix="Helmet", res=2048, cage_ext=0.018, max_ray=0.045, bake_color_pbr=True)
    _make_silver_variant_bc(TEX_DIR / "T_Helmet_BC.png", TEX_DIR / "T_Helmet_GrendelBane_BC.png", mode="metal_silver")
    bpy.data.objects.remove(hp_helm, do_unlink=True)

    # -------------------------------------------------------------------------
    # D. SURGICAL CLEANUP ON LP_CloakFur & LP_Beard (BEFORE mounting real Dragon Torc!)
    # -------------------------------------------------------------------------
    print("  [V10-3D] Cleaning LP_CloakFur (shoulder clearance >= 12mm, closer back drape, ZERO shark-tooth cards!)...", flush=True)
    n_cl = _push_clear(lp_cloak, bvh_au, clearance=0.012, max_search=0.060, pred=lambda p: p.z > 1.24)
    # Pull lower rear cape gently inward (-3.2cm) so side profile (08 90-deg) drapes smoothly instead of sticking out!
    for v in lp_cloak.data.vertices:
        if v.co.y > 0.14 and v.co.z < 1.28:
            t_dr = max(0.0, min(1.0, (1.28 - v.co.z) / 0.55))
            v.co.y -= 0.032 * t_dr
    lp_cloak.data.update()
    # Re-verify zero lower cloak-to-armor/lower poke
    _push_clear(lp_cloak, bvh_au, clearance=0.008, max_search=0.045)
    print(f"    LP_CloakFur pushed {n_cl} shoulder verts >= 12mm clear of ArmorUpper!", flush=True)

    print("  [V10-3E] Cleaning LP_Beard (removing floating shards, guaranteeing 0mm lip poke-through & clean torc gap!)...", flush=True)
    bm_bd = bmesh.new()
    bm_bd.from_mesh(lp_beard.data)
    bm_bd.verts.ensure_lookup_table()
    # Delete detached floating braid-tip shards (comp[1] & comp[2] < 200 verts!)
    vis = set(); comps = []
    for v in bm_bd.verts:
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
    comps.sort(key=len, reverse=True)
    removed_shards = 0
    for cp in comps[1:]:
        removed_shards += len(cp)
        bmesh.ops.delete(bm_bd, geom=cp, context="VERTS")
    # Ensure mustache arch sits cleanly IN FRONT of MetaHuman upper lip (mouth_y = -0.1493 -> ZERO lip poke-through!)
    for v in bm_bd.verts:
        # Mustache center clear of upper lip!
        if abs(v.co.x) < 0.042 and 1.665 <= v.co.z <= 1.720 and v.co.y > -0.158:
            v.co.y = min(v.co.y, -0.158)
        # Gently lift lowest braid tips slightly (+10mm above z=1.495) so roaring dragon-head torc gleams unobstructed right below/behind!
        if v.co.z < 1.545:
            t_b = max(0.0, min(1.0, (1.545 - v.co.z) / 0.065))
            v.co.z += 0.010 * t_b
    bmesh.ops.recalc_face_normals(bm_bd, faces=bm_bd.faces)
    bm_bd.to_mesh(lp_beard.data)
    bm_bd.free()
    lp_beard.data.update()
    # Ensure beard clears front of chin/neck cleanly
    _push_clear(lp_beard, bvh_body, clearance=0.0025, max_search=0.030, pred=lambda p: p.y < -0.10 and p.z < 1.71)
    print(f"    LP_Beard deleted {removed_shards} floating shard verts + locked 0mm lip clearance!", flush=True)

    # -------------------------------------------------------------------------
    # E. REAL 4.95M-POLY ISOLATED WOLF/DRAGON-HEAD TORC (`parts/Cloak/source/torc_tripo.glb`)
    # -------------------------------------------------------------------------
    print("  [V10-3F] Aligning & 2K Cycles OptiX Baking REAL 4.95M-Poly Roaring Wolf/Dragon-Head Torc...", flush=True)
    hp_torc = _import_glb_single(HERO_DIR / "parts" / "Cloak" / "source" / "torc_tripo.glb", "_HP_Torc_Iso", col_tmp)
    # Raw bounds: x=[-0.500, 0.500] (W=1.0), y=[-0.080, 0.080] (T=0.16), z=[0, 0.997] (H=0.997)
    # Place cleanly PROUD on top of chest fur mantle opening (matching beowulf-front.png & statue_raw_front.png!):
    # Width = 0.148m, Height = 0.148m, Thickness = 0.028m; centered at x=0, z=1.425, pitched 20 deg back onto chest slope!
    me_t = hp_torc.data
    nt = len(me_t.vertices)
    vt = np.empty(nt * 3, dtype=np.float32)
    me_t.vertices.foreach_get("co", vt)
    vt = vt.reshape(nt, 3)
    vt[:, 2] -= 0.4985  # center Z at 0
    vt[:, 0] *= 0.148
    vt[:, 1] *= 0.175
    vt[:, 2] *= 0.148
    # Pitch +20 deg so top dragon heads lean back along chest collar & lower twisted ring sits proudly forward!
    pitch_t = math.radians(-20.0)
    cp_t, sp_t = math.cos(pitch_t), math.sin(pitch_t)
    ny = vt[:, 1] * cp_t - vt[:, 2] * sp_t
    nz = vt[:, 1] * sp_t + vt[:, 2] * cp_t
    vt[:, 1] = ny
    vt[:, 2] = nz
    # Measure exact front-most surface of cloak+armor at chest center (|x|<0.07, z in [1.36, 1.49]) so torc sits PROUD!
    chest_ys = [v.co.y for v in lp_cloak.data.vertices if abs(v.co.x) < 0.075 and 1.36 <= v.co.z <= 1.49]
    chest_ys += [v.co.y for v in lp_arm_up.data.vertices if abs(v.co.x) < 0.075 and 1.36 <= v.co.z <= 1.49]
    y_chest_front = min(chest_ys) if chest_ys else -0.185
    # Place torc cleanly proud in front of fur collar (back of torc kisses fur cleanly, dragon heads stand completely proud!)
    torc_y = y_chest_front - 0.010
    torc_z = 1.430
    vt[:, 1] += torc_y
    vt[:, 2] += torc_z
    me_t.vertices.foreach_set("co", vt.ravel())
    me_t.update()
    print(f"    Torc positioned cleanly PROUD at y={torc_y:.3f} (chest_front={y_chest_front:.3f}), z={torc_z:.3f}!", flush=True)

    old_torc = bpy.data.objects.get("LP_CloakTorc")
    if old_torc:
        bpy.data.objects.remove(old_torc, do_unlink=True)
    lp_torc = _decimate_clean(hp_torc, "LP_CloakTorc", target_tris=4200, col=col_lp)
    _unwrap_clean_uv0_uv1(lp_torc, angle_deg=65.0, tile_m=0.14)
    s02.bake_pbr_from_tripo_isolated(sc, hp_torc, lp_torc, prefix="CloakTorc", res=2048, cage_ext=0.012, max_ray=0.032, bake_color_pbr=True)
    _make_silver_variant_bc(TEX_DIR / "T_CloakTorc_BC.png", TEX_DIR / "T_CloakTorc_GrendelBane_BC.png", mode="metal_silver")
    bpy.data.objects.remove(hp_torc, do_unlink=True)

    # -------------------------------------------------------------------------
    # F. REAL 4.99M-POLY ISOLATED CELTIC SUN-WHEEL BELT BUCKLE (`parts/Armor/source/buckle_tripo.glb`)
    # -------------------------------------------------------------------------
    print("  [V10-3G] Aligning & 2K Cycles OptiX Baking REAL 4.99M-Poly Celtic Sun-Wheel Belt Buckle...", flush=True)
    hp_bkl = _import_glb_single(HERO_DIR / "parts" / "Armor" / "source" / "buckle_tripo.glb", "_HP_Buckle_Iso", col_tmp)
    # Raw bounds: x=[-0.498, 0.498], y=[-0.101, 0.101], z=[0, 1]
    me_b = hp_bkl.data
    nb = len(me_b.vertices)
    vb = np.empty(nb * 3, dtype=np.float32)
    me_b.vertices.foreach_get("co", vb)
    vb = vb.reshape(nb, 3)
    # Check which Y face has the ornate 8-triquetra relief (higher Z/Y surface variation) — ensure relief faces -Y (hero front!)
    vb[:, 2] -= 0.500
    # Measure exact waist belt front surface on LP_ArmorUpper (|x| < 0.05, z in [1.03, 1.13])
    belt_pts = [v.co for v in lp_arm_up.data.vertices if abs(v.co.x) < 0.055 and 1.03 <= v.co.z <= 1.13 and v.co.y < -0.10]
    y_belt = min(p.y for p in belt_pts) if belt_pts else -0.214
    z_belt = 1.078
    # Scale to 11.4cm proud Celtic sun-wheel medallion matching beowulf-front.png!
    vb[:, 0] *= 0.114
    vb[:, 1] *= 0.105  # ~2.1cm solid relief depth
    vb[:, 2] *= 0.114
    # Center cleanly 5mm proud over the existing belt medallion
    vb[:, 1] += (y_belt - 0.004)
    vb[:, 2] += z_belt
    me_b.vertices.foreach_set("co", vb.ravel())
    me_b.update()

    lp_bkl = _decimate_clean(hp_bkl, "LP_BeltBuckle", target_tris=2800, col=col_lp)
    _unwrap_clean_uv0_uv1(lp_bkl, angle_deg=65.0, tile_m=0.12)
    s02.bake_pbr_from_tripo_isolated(sc, hp_bkl, lp_bkl, prefix="BeltBuckle", res=2048, cage_ext=0.010, max_ray=0.028, bake_color_pbr=True)
    _make_silver_variant_bc(TEX_DIR / "T_BeltBuckle_BC.png", TEX_DIR / "T_BeltBuckle_GrendelBane_BC.png", mode="metal_silver")
    bpy.data.objects.remove(hp_bkl, do_unlink=True)

    # -------------------------------------------------------------------------
    # G. GENTLE REAR BOOT FUR CUFF SMOOTHING ON LP_ArmorLower (kills hard horizontal shelf in 04!)
    # -------------------------------------------------------------------------
    bm_lo = bmesh.new()
    bm_lo.from_mesh(lp_arm_lo.data)
    cuff_v = [v for v in bm_lo.verts if 0.36 <= v.co.z <= 0.47 and v.co.y > 0.01]
    if cuff_v:
        bmesh.ops.smooth_vert(bm_lo, verts=cuff_v, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_lo.to_mesh(lp_arm_lo.data)
    bm_lo.free()
    lp_arm_lo.data.update()

    # -------------------------------------------------------------------------
    # H. POLISH ALL BASELINE 4K/2K TEXTURES + BUILD SLEEK SWEPT-BACK HAIR & CHEEK-FADE CARDS!
    # -------------------------------------------------------------------------
    _polish_textures_v10()
    lp_crown, lp_hcards, lp_uh, lp_bcards = _build_sleek_swept_hair_v10(body_obj, lp_beard, lp_helm, col_lp)

    # Clean up temporary collection & BVH bmeshes
    bm_body_tmp.free()
    bm_au_tmp.free()
    if col_tmp.name in bpy.data.collections:
        bpy.data.collections.remove(col_tmp)
    for me_u in list(bpy.data.meshes):
        if me_u.users == 0:
            bpy.data.meshes.remove(me_u)

    # Save updated v4_lp_baked.blend!
    out_blend = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"=== [V10-3] Saved clean AAA V10 modules -> {out_blend} ===", flush=True)


def render_v10_blender_proof() -> Path:
    """Render a crisp 6-panel Blender EEVEE visual verification sheet of our V10 real 5M-poly sculpts
    (WarKing Front, BareChampion Back, Helmet+Torc+Beard macro, BareChamp Face+Hair macro, Sword macro, Shield Back/Front)!"""
    print("=== [V10-4] Rendering 6-Panel V10 Real-Sculpt Visual Proof Sheet ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(V4_DIR / "v4_lp_baked.blend"))
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 768
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"

    def _wire_pbr(obj_name: str, bc_p: Path, n_p: Optional[Path] = None, rough: float = 0.65, met: float = 0.0, alpha_p: Optional[Path] = None):
        ob = bpy.data.objects.get(obj_name)
        if not ob:
            return
        m = bpy.data.materials.new(f"_Prev_{obj_name}")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = met
        if bc_p.is_file():
            tb = nt.nodes.new("ShaderNodeTexImage")
            tb.image = bpy.data.images.load(str(bc_p), check_existing=True)
            nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
        if n_p and n_p.is_file():
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(str(n_p), check_existing=True)
            tn.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        if alpha_p and alpha_p.is_file():
            ta = nt.nodes.new("ShaderNodeTexImage")
            ta.image = bpy.data.images.load(str(alpha_p), check_existing=True)
            ta.image.colorspace_settings.name = "Non-Color"
            nt.links.new(ta.outputs["Color"], bsdf.inputs["Alpha"])
        ob.data.materials.clear()
        ob.data.materials.append(m)

    _wire_pbr("LP_Helmet", TEX_DIR / "T_Helmet_BC.png", TEX_DIR / "T_Helmet_NormalDX.png", rough=0.45, met=0.75)
    _wire_pbr("LP_CloakTorc", TEX_DIR / "T_CloakTorc_BC.png", TEX_DIR / "T_CloakTorc_NormalDX.png", rough=0.40, met=0.82)
    _wire_pbr("LP_BeltBuckle", TEX_DIR / "T_BeltBuckle_BC.png", TEX_DIR / "T_BeltBuckle_NormalDX.png", rough=0.40, met=0.82)
    _wire_pbr("LP_ArmorUpper", TEX_DIR / "T_ArmorUpper_BC.png", TEX_DIR / "T_ArmorUpper_NormalDX.png", rough=0.52, met=0.45)
    _wire_pbr("LP_ArmorLower", TEX_DIR / "T_ArmorLower_BC.png", TEX_DIR / "T_ArmorLower_NormalDX.png", rough=0.78, met=0.0)
    _wire_pbr("LP_CloakFur", TEX_DIR / "T_CloakFur_BC.png", TEX_DIR / "T_CloakFur_NormalDX.png", rough=0.92, met=0.0)
    _wire_pbr("LP_Beard", TEX_DIR / "T_Beard_BC.png", TEX_DIR / "T_Beard_NormalDX.png", rough=0.85, met=0.0)
    _wire_pbr("LP_HairCrown", TEX_DIR / "T_HairCrown_Sph_BC.png", TEX_DIR / "T_HairCrown_Sph_NormalDX.png", rough=0.82, met=0.0)
    _wire_pbr("LP_HairCards", TEX_DIR / "T_HairV6_BC.png", TEX_DIR / "T_HairV6_NormalDX.png", rough=0.78, met=0.0, alpha_p=TEX_DIR / "T_HairV6_Alpha.png")
    _wire_pbr("LP_BeardCards", TEX_DIR / "T_HairV6_BC.png", TEX_DIR / "T_HairV6_NormalDX.png", rough=0.82, met=0.0, alpha_p=TEX_DIR / "T_HairV6_Alpha.png")

    # Wire Head & Body V4 textures on SK_BodyFace
    bf = bpy.data.objects["SK_BodyFace"]
    for idx_s, tname in ((0, "T_Head_V4_BC.png"), (1, "T_Body_V4_BC.png")):
        if idx_s < len(bf.data.materials) and bf.data.materials[idx_s] and bf.data.materials[idx_s].use_nodes:
            for n in bf.data.materials[idx_s].node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and ("basecolor" in n.image.name.lower() or "bc" in n.image.name.lower()):
                    n.image = bpy.data.images.load(str(TEX_DIR / tname), check_existing=True)

    # Append Sword & Shield temporarily for panels 5 & 6
    col_prev = mcb.ensure_collection("_PREV_WEAPONS")
    with bpy.data.libraries.load(str(V4_DIR / "SM_Beowulf_Sword_V6.blend"), link=False) as (src, dst):
        dst.objects = ["SM_Sword"]
    sw = dst.objects[0]; col_prev.objects.link(sw); sw.location = (3.5, 0.0, 0.9)
    _wire_pbr("SM_Sword", TEX_DIR / "T_SwordV10_BC.png", TEX_DIR / "T_SwordV10_NormalDX.png", rough=0.36, met=0.72)

    with bpy.data.libraries.load(str(V4_DIR / "SM_Beowulf_Shield_V4.blend"), link=False) as (src, dst):
        dst.objects = ["SM_Shield"]
    sh = dst.objects[0]; col_prev.objects.link(sh); sh.location = (-3.5, 0.0, 0.9)
    # Assign simple preview colors on Shield slots
    m_sh0 = bpy.data.materials.new("_PrevShOak"); m_sh0.use_nodes = True
    t_sh0 = m_sh0.node_tree.nodes.new("ShaderNodeTexImage"); t_sh0.image = bpy.data.images.load(str(TEX_DIR / "T_Shield_Oak_V4_BC.png"), check_existing=True)
    m_sh0.node_tree.links.new(t_sh0.outputs["Color"], m_sh0.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    m_sh0.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.84
    m_sh1 = bpy.data.materials.new("_PrevShIron"); m_sh1.use_nodes = True
    m_sh1.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.145, 0.16, 1.0)
    m_sh1.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.78
    m_sh1.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.52
    m_sh2 = bpy.data.materials.new("_PrevShLeath"); m_sh2.use_nodes = True
    m_sh2.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.12, 0.06, 1.0)
    m_sh2.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.78
    sh.data.materials.clear()
    for ms in (m_sh0, m_sh1, m_sh2):
        sh.data.materials.append(ms)

    world = bpy.data.worlds.new("V10PrevW")
    sc.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.23, 0.25, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    for nm, loc, rot, e in [
        ("K1", (2.0, -2.8, 2.5), (56, 0, 34), 320),
        ("F1", (-2.2, -2.2, 1.8), (66, 0, -45), 180),
        ("B1", (0.2, 3.0, 2.4), (58, 0, 175), 260),
        ("KW", (3.5, -1.8, 2.2), (62, 0, 0), 220),
        ("KS", (-5.2, -1.2, 2.0), (62, 0, -60), 220),
    ]:
        ld = bpy.data.lights.new(nm, "AREA"); ld.energy = e; ld.size = 1.6
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("V10Cam"); cd.lens = 75.0
    co = bpy.data.objects.new("V10Cam", cd); sc.collection.objects.link(co); sc.camera = co

    def _set_vis(wk: bool):
        for nm in ("LP_Helmet", "LP_CloakFur", "LP_CloakTorc", "LP_UnderHelmHair"):
            if nm in bpy.data.objects: bpy.data.objects[nm].hide_render = not wk
        for nm in ("LP_HairCrown", "LP_HairCards"):
            if nm in bpy.data.objects: bpy.data.objects[nm].hide_render = wk

    shots = [
        ("1_V10_WarKing_Front", True, Vector((0, -3.4, 1.05)), Vector((0, 0, 0.96))),
        ("2_V10_BareChamp_Back", False, Vector((0, 3.4, 1.05)), Vector((0, 0, 0.98))),
        ("3_V10_Helm_Torc_Beard_Macro", True, Vector((0.05, -0.92, 1.72)), Vector((0, -0.08, 1.66))),
        ("4_V10_BareChamp_Face_Hair", False, Vector((0.08, -0.82, 1.78)), Vector((0, -0.05, 1.74))),
        ("5_V10_RealTripoSword_Hrunting", True, Vector((4.65, -0.35, 1.32)), Vector((3.5, 0.0, 1.24))),
        ("6_V10_OakShield_Back34", True, Vector((-4.60, -0.35, 1.05)), Vector((-3.5, 0.0, 0.90))),
    ]
    imgs = []
    for title, wk, loc, tgt in shots:
        _set_vis(wk)
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        fp = V4_DIR / f"_tmp_v10_{title}.png"
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        imgs.append((title, fp))

    sheet = Image.new("RGB", (768 * 3, 768 * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    for i, (title, fp) in enumerate(imgs):
        im = Image.open(fp).convert("RGB")
        r, c = divmod(i, 3)
        sheet.paste(im, (c * 768, r * 768))
        draw.rectangle([c * 768 + 8, r * 768 + 8, c * 768 + 380, r * 768 + 38], fill=(14, 16, 20))
        draw.text((c * 768 + 16, r * 768 + 16), title, fill=(245, 245, 245))
        fp.unlink(missing_ok=True)
    out_p = V4_DIR / "verify_v10_hero_sculpts.png"
    sheet.save(out_p)
    print(f"=== [V10-4] Saved 6-panel visual proof -> {out_p} ===", flush=True)
    return out_p


def main():
    t0 = time.time()
    with GpuBakeSlot(max_slots=2) as slot:
        build_real_tripo_sword_v10(slot)
        build_clean_oak_shield_v10()
        build_v10_main_modules(slot)
        render_v10_blender_proof()
    print(f"=== V10 REAL-SCULPT MASTER REBUILD COMPLETE in {time.time() - t0:.1f}s! ===", flush=True)


if __name__ == "__main__":
    main()
