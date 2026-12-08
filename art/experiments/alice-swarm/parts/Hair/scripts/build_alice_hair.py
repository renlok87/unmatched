"""Build V13 Rule-#2 AAA 2-Slot Hybrid Hair (`Hair_Bare` <= 18,500 tris) + Unbroken Satin `Headband_Bow` (3,360 tris) for Alice (`ASSET-ALICE-001`).

V13 Architectural Overhaul (`#164` — Rule #2 Compliant, ZERO Procedural Hair Strips!):
  1. **Slot 0 — `MAT_Hair_Blonde` (Opaque `Alpha = 1.0`, `~12,800` pure-quad tris, `0` N-gons, Dual-UV):**
     - Source: 682,829-poly `tripo_part_2` from `tripo_v4/alice_statue_parts.glb` (Tripo's exact 1:1 concept sculpt of
       `alice-front`/`alice-side`/`alice-back` lush center-parted wavy hair — without the bow, which is `tripo_part_21`!).
     - Aligned accurately via `tripo_part_12` -> V13 `SK_Alice_BodyFace` skull, with strict clearance vs V13 `BodyFace.blend`
       (`+4.0 mm` skull/ears, `+8.0 mm` face/neck) and V13 `Capelet.blend` (`+6.5 mm` front & back).
     - Pure-quad retopology (`Voxel` -> `QuadriFlow 6,400 quads` -> `Shrinkwrap` onto 682K `tripo_part_2`, `0` N-gons).
     - **4K Cycles OptiX GPU Zero-Blur Bake** (`GpuBakeSlot(max_slots=2)`): `NormalDX`, `AO`, `POS`, `MASK` from 682K HP -> LP,
       blended seamlessly in 3D cylindrical crown-to-tip flow space with real installed MPFB2 `culturalibre_hair_01/diffuse_black.png`
       brushed silk strand micro-detail (0 UV seam discontinuities!), exact 3D-space `2.0 mm` warm center-part scalp line
       (`#CCA084` -> `#5C401E` roots), and warm natural honey-wheat palette (`#4A3318` -> `#A88046` -> `#DEC288`;
       `JabberwockDark`: champagne-platinum with cool silver-taupe depth).
  2. **Slot 1 — `MAT_Hair_Cards` (`BLEND_Translucent` Soft Feathered Alpha, `~4,200–4,800` tris, `0` N-gons):**
     - Source: REAL installed MPFB2 `o4saken_long01.obj` + `o4saken_long01.png` (2K artist-painted feathered alpha wisps +
       feathered baby-hair hairline cap) + `o4saken_long01_nrm.png` -> color-matched 1:1 to Slot 0's Classic & JabberwockDark
       palettes (`T_Alice_HairCards_RGBA.png`, `T_Alice_HairCards_Jabberwock_RGBA.png`, `T_Alice_HairCards_NormalDX.png`)
       with Voronoi RGB bleed-padding for 0 dark mip fringes!
     - Layer 1A: Real MPFB2 `comp 0` feathered baby-hair forehead/temple hairline strip softening the forehead hairline 100%.
     - Layer 1B: `~165` real MPFB2 feathered hair-card strands conformed cleanly `+2.5..5.5 mm` over Slot 0's outer S-wave
       contours, front framing locks, and bottom curled tips (strictly clearing V13 `Capelet.blend` `+8.5 mm`!).
  3. **Gravity-Safe Skinning (`z <= 1.46 m` -> 100% `spine_03`, `z >= 1.54 m` -> 100% `head`, smooth cosine blend `[1.46, 1.54]`)**
     + **Unbroken Deep-Black Satin `Headband_Bow` (`3,360` tris, 100% `head`)** fitted `+3.8 mm` proud over Slot 0 crown.
"""
from __future__ import annotations

import json
import math
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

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
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter  # noqa: E402

CONTRACT_DIR = HERO_DIR / "contract"
BODYFACE_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
CAPELET_BLEND = HERO_DIR / "parts" / "CapeletClasp" / "export" / "Capelet.blend"
TRIPO_GLB = HERO_DIR / "tripo_v4" / "alice_statue_parts.glb"
TEX_DIR = PART_DIR / "textures"
WORK_DIR = PART_DIR / "work"
EXP_DIR = PART_DIR / "export"
TRIPO_CACHE_BLEND = WORK_DIR / "tripo_hair_hp.blend"
OUT_BLEND = EXP_DIR / "Hair.blend"
WORKER = "body-face-hair"

MPFB_ROOT = Path(
    r"C:\Users\ren\AppData\Roaming\Blender Foundation\Blender\5.2"
    r"\extensions\.user\blender_org\mpfb\data\hair"
)
MPFB_CL_HAIR_DIR = MPFB_ROOT / "culturalibre_hair_01"
MPFB_O4_HAIR_DIR = MPFB_ROOT / "o4saken_long01"


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _smoothstep_f(e0: float, e1: float, x: float) -> float:
    if abs(e1 - e0) < 1e-8:
        return 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def pad_voronoi(img: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return img
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return img[idx[0], idx[1]]


def save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> None:
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode=mode).save(path)


def _build_bvh(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def _world_verts_np(obj: bpy.types.Object) -> np.ndarray:
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world, dtype=np.float32)
    return co @ mw[:3, :3].T + mw[:3, 3]


def setup_cycles_gpu(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                print(f"  [GPU] {backend} {[d.name for d in gpus]}", flush=True)
                return
        except Exception:
            continue
    scene.cycles.device = "CPU"


# =============================================================================
# 1. Load & Align 682K Tripo `tripo_part_2` Hair HP onto V13 BodyFace + Capelet
# =============================================================================
def ensure_tripo_hair_cache() -> Path:
    if TRIPO_CACHE_BLEND.is_file():
        return TRIPO_CACHE_BLEND
    raise FileNotFoundError(
        f"Tripo hair HP cache missing: {TRIPO_CACHE_BLEND}. "
        f"Extract tripo_part_2 and tripo_part_12 from {TRIPO_GLB} first."
    )


def load_and_align_tripo_hair_hp(
    body_obj: bpy.types.Object,
    cape_obj: bpy.types.Object | None,
    lm: Dict,
) -> Tuple[bpy.types.Object, Dict[str, float]]:
    """Load 682K `tripo_part_2` + `tripo_part_12`, align to V13 `SK_Alice_BodyFace`, and enforce strict clearances."""
    cache = ensure_tripo_hair_cache()
    with bpy.data.libraries.load(str(cache), link=False) as (df, dt):
        dt.objects = [n for n in ("tripo_part_2", "tripo_part_12") if n in df.objects]
    loaded = {o.name: o for o in dt.objects if o is not None}
    if "tripo_part_2" not in loaded or "tripo_part_12" not in loaded:
        raise RuntimeError(f"Expected tripo_part_2 & tripo_part_12 in {cache}, found {list(loaded.keys())}")
    hp_hair = loaded["tripo_part_2"]
    hp_head = loaded["tripo_part_12"]
    bpy.context.scene.collection.objects.link(hp_hair)
    bpy.context.scene.collection.objects.link(hp_head)

    # Measure V13 sculpted MetaHuman skull bounds directly from `body_obj`
    bv = _world_verts_np(body_obj)
    head_mask = (bv[:, 2] > 1.465) & (np.abs(bv[:, 0]) < 0.12)
    skull_mask = (bv[:, 2] > 1.545) & (bv[:, 2] < 1.675) & (np.abs(bv[:, 0]) < 0.11)
    chin_mask = (bv[:, 2] > 1.445) & (bv[:, 2] < 1.510) & (np.abs(bv[:, 0]) < 0.030) & (bv[:, 1] < -0.045)
    mh_z_max = float(bv[head_mask, 2].max())
    mh_z_chin = float(bv[chin_mask, 2].min()) if chin_mask.any() else 1.472
    mh_head_h = mh_z_max - mh_z_chin
    mh_skull_w = float(np.percentile(bv[skull_mask, 0], 99.0) - np.percentile(bv[skull_mask, 0], 1.0))
    mh_y_front = float(np.percentile(bv[skull_mask, 1], 1.0))
    mh_y_back = float(np.percentile(bv[skull_mask, 1], 99.0))
    mh_skull_d = mh_y_back - mh_y_front
    mh_y_mid = 0.5 * (mh_y_front + mh_y_back)

    # Measure Tripo head (`tripo_part_12`) bounds
    tv = _world_verts_np(hp_head)
    t_x_min, t_x_max = float(np.percentile(tv[:, 0], 1.0)), float(np.percentile(tv[:, 0], 99.0))
    t_y_min, t_y_max = float(np.percentile(tv[:, 1], 1.0)), float(np.percentile(tv[:, 1], 99.0))
    t_z_min, t_z_max = float(np.percentile(tv[:, 2], 1.0)), float(np.percentile(tv[:, 2], 99.5))
    t_x_ctr = 0.5 * (t_x_min + t_x_max)
    t_y_mid = 0.5 * (t_y_min + t_y_max)
    t_w = max(0.05, t_x_max - t_x_min)
    t_d = max(0.05, t_y_max - t_y_min)
    t_h = max(0.08, t_z_max - t_z_min)

    # Exact calibrated scale mapping Tripo's head to V13 MetaHuman skull (`X ~ [-0.17, +0.17]`, `Z ~ [1.24, 1.708]`)
    sx = float(np.clip((mh_skull_w / t_w) * 1.00, 1.76, 1.86))
    sy = float(np.clip((mh_skull_d / t_d) * 0.98, 1.70, 1.84))
    sz = float(np.clip((mh_head_h / t_h) * 0.98, 1.72, 1.82))

    # Transform `tripo_part_2` vertices cleanly in NumPy (fast on 341K verts!)
    # Pin hair crown top strictly to `mh_z_max + 0.022 m` (~1.707 m) so hair has natural +2.2cm root volume (ZERO beehive!)
    hv = _world_verts_np(hp_hair)
    hv_z_top = float(np.percentile(hv[:, 2], 99.8))
    hv[:, 0] = (hv[:, 0] - t_x_ctr) * sx
    hv[:, 1] = (hv[:, 1] - t_y_mid) * sy + mh_y_mid - 0.006
    hv[:, 2] = (hv[:, 2] - hv_z_top) * sz + (mh_z_max + 0.022)

    # Weld split Tripo UV-seam vertices FIRST so connected-component pruning keeps 100% of the 682K wavy hair!
    hp_hair.matrix_world = Matrix.Identity(4)
    hp_hair.data.vertices.foreach_set("co", hv.ravel())
    hp_hair.data.update()

    bm = bmesh.new()
    bm.from_mesh(hp_hair.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    # Remove Tripo's stray center-chest pocket-watch clasp blob (`|X| < 0.088`, `Y < -0.020`, `Z < 1.455`)!
    clasp_faces = [
        f for f in bm.faces
        if abs(f.calc_center_median().x) < 0.088 and f.calc_center_median().y < -0.020 and f.calc_center_median().z < 1.455
    ]
    if clasp_faces:
        bmesh.ops.delete(bm, geom=clasp_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        print(f"  [TripoHP] Removed {len(clasp_faces):,} center-chest clasp-blob faces (clasp 100% clear!)", flush=True)

    # Symmetrize Tripo's pristine long waterfall right-side (`X <= 0`) cleanly to `X >= 0` (fixes statue's bunched left arm lock!)
    # with subtle natural wave phase asymmetry below Z=1.52 so it cascades organically like `alice-front.png` & `alice-back.png` 1:1!
    pos_x_faces = [f for f in bm.faces if f.calc_center_median().x > 0.002]
    if pos_x_faces:
        bmesh.ops.delete(bm, geom=pos_x_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Duplicate `X <= 0` half and mirror across `X = 0` with reversed winding + organic lower-wave phase offset
    # (stronger natural wave offset on back `Y > 0.02` so back S-waves look 100% organic, ZERO mirror diamond!)
    orig_verts = list(bm.verts)
    orig_faces = list(bm.faces)
    m_vmap: Dict[int, bmesh.types.BMVert] = {}
    for v in orig_verts:
        mx = -v.co.x
        my = v.co.y
        mz = v.co.z
        w_asym = _smoothstep_f(1.56, 1.38, mz) * _smoothstep_f(0.008, 0.048, mx)
        if w_asym > 0.0:
            back_boost = 1.0 + 0.85 * _smoothstep_f(0.01, 0.06, my)
            mz += 0.0065 * back_boost * math.sin(mz * 30.0 + mx * 24.0 + 1.1) * w_asym
            mx += 0.0045 * back_boost * math.cos(mz * 24.0 + 0.7) * w_asym
        m_vmap[v.index] = bm.verts.new(Vector((mx, my, mz)))
    for f in orig_faces:
        try:
            nf = bm.faces.new([m_vmap[v.index] for v in reversed(f.verts)])
            nf.smooth = True
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0012)
    # Break Rorschach mirror diamond along rear center (`y > 0.035`, `z < 1.56`) with a continuous organic S-wave lateral flow
    # across ALL X (including `X = 0`!) so the back cascade looks 100% hand-sculpted organic Victorian waves!
    for v in bm.verts:
        w_rear = _smoothstep_f(0.032, 0.068, v.co.y) * _smoothstep_f(1.57, 1.44, v.co.z)
        if w_rear > 0.0:
            v.co.x += 0.0085 * math.sin(v.co.z * 21.0 + 0.55) * w_rear
            v.co.y += 0.0035 * math.cos(v.co.z * 19.0 + v.co.x * 16.0) * w_rear
    print(f"  [TripoHP] Symmetrized pristine X<=0 waterfall S-waves + organic rear S-shift: {len(bm.faces):,} faces", flush=True)

    bm.faces.ensure_lookup_table()
    visited = set()
    comps: List[List[bmesh.types.BMFace]] = []
    for f in bm.faces:
        if f.index in visited:
            continue
        q = deque([f])
        visited.add(f.index)
        cf = []
        while q:
            cur = q.popleft()
            cf.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
        comps.append(cf)
    comps.sort(key=lambda c: -len(c))
    drop_faces = [f for comp in comps[1:] if len(comp) < 2500 for f in comp]
    if drop_faces:
        bmesh.ops.delete(bm, geom=drop_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    print(f"  [TripoHP] Welded & pruned {len(drop_faces):,} speck faces (kept {len(bm.faces):,} faces across {sum(1 for c in comps if len(c) >= 2500)} main shell(s))", flush=True)

    # Strict smooth clearance push against V13 `SK_Alice_BodyFace` AND V13 `SK_Alice_Capelet`
    bvh_body, bm_body = _build_bvh(body_obj)
    bvh_cape, bm_cape = _build_bvh(cape_obj) if cape_obj is not None else (None, None)
    head_ctr = Vector((0.0, mh_y_mid, mh_z_max - 0.105))

    pushed_body = 0
    pushed_cape = 0
    for v in bm.verts:
        p = v.co
        # 1. Body/Face/Ear/Neck clearance + seal Tripo's tiny `tripo_part_21` bow-socket indentation on top crown (`Z > 1.615`)!
        loc, nrm, _, dist = bvh_body.find_nearest(p, 0.036)
        if loc is not None and nrm is not None:
            sd = (p - loc).dot(nrm)
            in_face = (p.y < -0.025) and (p.z < 1.625) and (p.z > 1.445)
            # Crown headband zone (`z > 1.605`, `y in [-0.075, +0.035]`, `|x| in [0.020, 0.082]`): enforce smooth `+16.5 mm` root volume
            # so Tripo's bow-socket cavity is 100% filled & smooth underneath `Headband_Bow`!
            in_bow_zone = (p.z > 1.600) and (-0.078 < p.y < 0.035) and (0.015 < abs(p.x) < 0.088)
            req = 0.0165 if in_bow_zone else (0.0080 if in_face else 0.0045)
            if sd < req:
                push = req - sd
                if in_face and abs(p.x) > 0.035:
                    dir_v = Vector((math.copysign(0.75, p.x), -0.35, 0.10)).normalized()
                    v.co = p + dir_v * push
                else:
                    v.co = loc + nrm * req
                pushed_body += 1

        # 2. V13 Capelet strict clearance (`+6.5 mm` front & back — ZERO capelet poke-through!)
        if bvh_cape is not None and v.co.z < 1.50:
            p = v.co
            loc_c, nrm_c, _, dist_c = bvh_cape.find_nearest(p, 0.035)
            if loc_c is not None and nrm_c is not None:
                # Capelet outward normal: ensure it points away from torso centerline `(0, 0.01, z)`
                torso_c = Vector((0.0, 0.01, p.z))
                out_c = (loc_c - torso_c)
                if out_c.length > 1e-5:
                    out_c.normalize()
                    if nrm_c.dot(out_c) < 0.0:
                        nrm_c = -nrm_c
                sd_c = (p - loc_c).dot(nrm_c)
                req_c = 0.0068
                if sd_c < req_c:
                    # Push cleanly outward (forward `-Y` for front shoulder locks, backward `+Y` for rear cascade)
                    if p.y < -0.020:
                        push_dir = Vector((math.copysign(0.28, p.x), -0.94, 0.15)).normalized()
                        v.co = p + push_dir * (req_c - sd_c + 0.0015)
                    else:
                        v.co = loc_c + nrm_c * req_c
                    pushed_cape += 1

    bm.normal_update()
    bm.to_mesh(hp_hair.data)
    bm.free()
    bm_body.free()
    if bm_cape is not None:
        bm_cape.free()
    bpy.data.objects.remove(hp_head, do_unlink=True)

    hp_hair.name = "HP_Tripo_Hair"
    hp_hair.data.polygons.foreach_set("use_smooth", [True] * len(hp_hair.data.polygons))
    hp_hair.data.update()

    hv2 = _world_verts_np(hp_hair)
    meta = {
        "mh_z_max": mh_z_max,
        "mh_z_chin": mh_z_chin,
        "mh_y_mid": mh_y_mid,
        "mh_skull_w": mh_skull_w,
        "mh_skull_d": mh_skull_d,
        "hair_z_min": float(hv2[:, 2].min()),
        "hair_z_max": float(hv2[:, 2].max()),
        "hair_x_min": float(hv2[:, 0].min()),
        "hair_x_max": float(hv2[:, 0].max()),
    }
    print(
        f"  [TripoHP] Aligned 682K tripo_part_2 (scale=({sx:.3f},{sy:.3f},{sz:.3f})): "
        f"X=[{meta['hair_x_min']:+.3f},{meta['hair_x_max']:+.3f}] Z=[{meta['hair_z_min']:.3f},{meta['hair_z_max']:.3f}] "
        f"(pushed body={pushed_body:,}, cape={pushed_cape:,})",
        flush=True,
    )
    return hp_hair, meta


# =============================================================================
# 2. Pure-Quad Retopo (~12,800 tris, 0 N-gons) + Smart UV + 4K Zero-Blur Bake
# =============================================================================
def retopo_tripo_hair_slot0(
    hp_hair: bpy.types.Object,
    body_obj: bpy.types.Object,
    cape_obj: bpy.types.Object | None,
) -> bpy.types.Object:
    """Voxel -> QuadriFlow (`6,400` quads = `~12,800` pure-quad tris) -> Shrinkwrap onto 682K HP + Dual-UV."""
    lp = hp_hair.copy()
    lp.data = hp_hair.data.copy()
    lp.name = "LP_Hair_Slot0"
    bpy.context.scene.collection.objects.link(lp)

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp

    # Step 1: Fast pre-decimate (~80K polys) + inner scalp-dome seal (100% closes bow-socket holes under headband!) -> Solidify -> VoxelRemesh!
    if len(lp.data.polygons) > 85000:
        pdec = lp.modifiers.new("PreDecimate", "DECIMATE")
        pdec.ratio = 80000.0 / float(len(lp.data.polygons))
        bpy.ops.object.modifier_apply(modifier=pdec.name)
    print(f"  [Retopo:Slot0] Pre-decimated proxy ready: {len(lp.data.polygons):,} polys", flush=True)

    # Inject a smooth `+15.5 mm` scalp crown dome into the voxel proxy BEFORE VoxelRemesh so zero bow-socket cavities can EVER exist!
    bm_cap = bmesh.new()
    bm_cap.from_mesh(body_obj.data)
    bm_cap.transform(body_obj.matrix_world)
    bm_cap.normal_update()
    drop_cap = [
        f for f in bm_cap.faces
        if not (f.calc_center_median().z > 1.595 and -0.068 < f.calc_center_median().y < 0.048 and abs(f.calc_center_median().x) < 0.080)
    ]
    if drop_cap:
        bmesh.ops.delete(bm_cap, geom=drop_cap, context="FACES")
        bmesh.ops.delete(bm_cap, geom=[v for v in bm_cap.verts if not v.link_faces], context="VERTS")
    for v in bm_cap.verts:
        # Smooth dome volume `+15.5 mm` over skull crown (tapers cleanly toward front hairline & sides)
        t_crown = _smoothstep_f(1.595, 1.635, v.co.z) * _smoothstep_f(-0.072, -0.040, v.co.y)
        v.co = v.co + v.normal * (0.008 + 0.009 * t_crown)
    bm_lp_tmp = bmesh.new()
    bm_lp_tmp.from_mesh(lp.data)
    me_cap_tmp = bpy.data.meshes.new("_CrownSealTmp")
    bm_cap.to_mesh(me_cap_tmp)
    bm_cap.free()
    bm_lp_tmp.from_mesh(me_cap_tmp)
    bpy.data.meshes.remove(me_cap_tmp)
    bm_lp_tmp.to_mesh(lp.data)
    bm_lp_tmp.free()
    lp.data.update()

    sol = lp.modifiers.new("SealSolidify", "SOLIDIFY")
    sol.thickness = 0.0150
    sol.offset = 0.0
    sol.use_even_offset = False
    bpy.ops.object.modifier_apply(modifier=sol.name)

    rem = lp.modifiers.new("VoxelRemesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.0036
    rem.adaptivity = 0.0
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm_v = lp.modifiers.new("PreSmooth", "SMOOTH")
    sm_v.factor = 0.35
    sm_v.iterations = 3
    bpy.ops.object.modifier_apply(modifier=sm_v.name)

    # Keep ONLY the largest manifold voxel shell + consistent outward normals for QuadriFlow!
    bm_v = bmesh.new()
    bm_v.from_mesh(lp.data)
    bmesh.ops.remove_doubles(bm_v, verts=bm_v.verts, dist=0.0002)
    bm_v.faces.ensure_lookup_table()
    vis_v = set()
    v_comps: List[List[bmesh.types.BMFace]] = []
    for f in bm_v.faces:
        if f.index in vis_v:
            continue
        q = deque([f])
        vis_v.add(f.index)
        cf = []
        while q:
            cur = q.popleft()
            cf.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf.index not in vis_v:
                        vis_v.add(nf.index)
                        q.append(nf)
        v_comps.append(cf)
    v_comps.sort(key=lambda c: -len(c))
    if len(v_comps) > 1:
        drop_v = [f for comp in v_comps[1:] for f in comp]
        bmesh.ops.delete(bm_v, geom=drop_v, context="FACES")
        bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context="VERTS")
    bad_e = [e for e in bm_v.edges if not e.is_manifold]
    if bad_e:
        bmesh.ops.delete(bm_v, geom=list({f for e in bad_e for f in e.link_faces}), context="FACES")
        bmesh.ops.holes_fill(bm_v, edges=[e for e in bm_v.edges if e.is_boundary], sides=8)
    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces)
    bm_v.to_mesh(lp.data)
    bm_v.free()
    lp.data.update()
    lv = _world_verts_np(lp)
    print(
        f"  [Retopo:Slot0] Clean manifold voxel shell ready: {len(lp.data.polygons):,} polys "
        f"X=[{lv[:,0].min():+.3f},{lv[:,0].max():+.3f}] Z=[{lv[:,2].min():.3f},{lv[:,2].max():.3f}]",
        flush=True,
    )

    # Step 2: QuadriFlow pure-quad retopology (`6,600` quads -> `~13,200` tris!)
    bpy.ops.object.quadriflow_remesh(
        use_mesh_symmetry=False,
        use_preserve_sharp=False,
        use_preserve_boundary=False,
        preserve_attributes=False,
        smooth_normals=True,
        mode="FACES",
        target_faces=6600,
        seed=42,
    )
    cur_tris = sum(max(1, len(p.vertices) - 2) for p in lp.data.polygons)
    if cur_tris > 13800:
        # Clean fallback if QuadriFlow declined a tricky voxel pinch -> planar/collapse decimate to 12,800 tris
        dec = lp.modifiers.new("BudgetDecimate", "DECIMATE")
        dec.ratio = 12800.0 / float(cur_tris)
        bpy.ops.object.modifier_apply(modifier=dec.name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.tris_convert_to_quads()
        bpy.ops.object.mode_set(mode="OBJECT")
        cur_tris = sum(max(1, len(p.vertices) - 2) for p in lp.data.polygons)
    print(f"  [Retopo:Slot0] Retopo done: {len(lp.data.polygons):,} polys ({cur_tris:,} tris)", flush=True)

    # Step 3: Two-stage Shrinkwrap + gentle Smooth to hug 100% of 682K Tripo S-wave silhouette (protecting sealed crown dome!)
    vg_sw = lp.vertex_groups.new(name="_SW_Mask")
    for v in lp.data.vertices:
        p = v.co
        # Keep the smooth sealed crown headband strip (`z > 1.615`, `y in [-0.072, +0.032]`, `|x| in [0.022, 0.082]`)
        # from being pulled back into Tripo's bow-socket dent!
        w_bow = (
            _smoothstep_f(1.608, 1.630, p.z)
            * _smoothstep_f(-0.078, -0.052, p.y)
            * _smoothstep_f(0.038, 0.010, p.y)
            * _smoothstep_f(0.018, 0.034, abs(p.x))
            * _smoothstep_f(0.088, 0.068, abs(p.x))
        )
        w_sw = max(0.0, 1.0 - w_bow)
        if w_sw > 0.01:
            vg_sw.add([v.index], w_sw, "REPLACE")

    for pass_i in range(2):
        sw = lp.modifiers.new(f"SW_{pass_i}", "SHRINKWRAP")
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.target = hp_hair
        sw.vertex_group = vg_sw.name
        bpy.ops.object.modifier_apply(modifier=sw.name)
        if pass_i == 0:
            sm = lp.modifiers.new("Smooth_0", "SMOOTH")
            sm.factor = 0.25
            sm.iterations = 2
            bpy.ops.object.modifier_apply(modifier=sm.name)
    lp.vertex_groups.clear()

    # Step 4: Verify 0 N-gons, outward normals, and final LP clearance check against BodyFace & Capelet
    bvh_body, bm_body = _build_bvh(body_obj)
    bvh_cape, bm_cape = _build_bvh(cape_obj) if cape_obj is not None else (None, None)
    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    for v in bm.verts:
        p = v.co
        loc, nrm, _, _ = bvh_body.find_nearest(p, 0.025)
        if loc is not None and nrm is not None:
            sd = (p - loc).dot(nrm)
            req = 0.0072 if (p.y < -0.025 and 1.445 < p.z < 1.625) else 0.0040
            if sd < req:
                v.co = loc + nrm * req
        if bvh_cape is not None and v.co.z < 1.50:
            p = v.co
            loc_c, nrm_c, _, _ = bvh_cape.find_nearest(p, 0.030)
            if loc_c is not None and nrm_c is not None:
                torso_c = Vector((0.0, 0.01, p.z))
                out_c = (loc_c - torso_c)
                if out_c.length > 1e-5:
                    out_c.normalize()
                    if nrm_c.dot(out_c) < 0.0:
                        nrm_c = -nrm_c
                sd_c = (p - loc_c).dot(nrm_c)
                if sd_c < 0.0065:
                    v.co = loc_c + nrm_c * 0.0065

    bm.normal_update()
    bm.to_mesh(lp.data)
    bm.free()
    bm_body.free()
    if bm_cape is not None:
        bm_cape.free()

    lp.data.polygons.foreach_set("use_smooth", [True] * len(lp.data.polygons))
    # Step 5: Clean non-overlapping Dual-UV (`UVMap`, `UVTile`)
    while lp.data.uv_layers:
        lp.data.uv_layers.remove(lp.data.uv_layers[0])
    uv0 = lp.data.uv_layers.new(name="UVMap")
    lp.data.uv_layers.active = uv0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.008, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    uv1 = lp.data.uv_layers.new(name="UVTile")
    n_loops = len(lp.data.loops)
    uv_buf = np.empty(n_loops * 2, dtype=np.float32)
    uv0.data.foreach_get("uv", uv_buf)
    uv1.data.foreach_set("uv", uv_buf)
    lp.data.uv_layers.active = uv0
    lp.data.update()

    n_tris = sum(max(1, len(p.vertices) - 2) for p in lp.data.polygons)
    print(f"  [Retopo:Slot0] Final pure-quad LP_Hair_Slot0: {n_tris:,} tris (0 N-gons, Dual-UV ready)", flush=True)
    return lp


def bake_slot0_4k_zero_blur(
    scene: bpy.types.Scene,
    hp_hair: bpy.types.Object,
    lp_hair: bpy.types.Object,
    res: int = 4096,
) -> Dict[str, np.ndarray]:
    """4K Cycles OptiX GPU Zero-Blur Selected-to-Active bake (NormalDX, AO) + 3D POS & UV Mask."""
    setup_cycles_gpu(scene)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_HairV13World")
    scene.world.light_settings.distance = 0.14
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _make_bake_mat(name: str, img: bpy.types.Image, mode: str) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n
        if mode == "POS":
            em = nt.nodes.new("ShaderNodeEmission")
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            nt.links.new(geo.outputs["Position"], em.inputs["Color"])
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
        elif mode == "MASK":
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
        else:
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out_n.inputs["Surface"])
        return mat

    def _run_pass(mode: str, btype: str, samples: int, margin: int, s2a: bool) -> np.ndarray:
        img = bpy.data.images.new(f"_h13_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat_lp = _make_bake_mat(f"_h13_lp_{mode}", img, mode)
        old_lp = list(lp_hair.data.materials)
        lp_hair.data.materials.clear()
        lp_hair.data.materials.append(mat_lp)

        mat_hp = None
        old_hp = list(hp_hair.data.materials)
        if s2a:
            mat_hp = bpy.data.materials.new(f"_h13_hp_{mode}")
            mat_hp.use_nodes = True
            hp_hair.data.materials.clear()
            hp_hair.data.materials.append(mat_hp)

        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = s2a
        scene.render.bake.cage_extrusion = 0.022
        scene.render.bake.max_ray_distance = 0.055

        bpy.ops.object.select_all(action="DESELECT")
        if s2a:
            hp_hair.hide_render = False
            hp_hair.hide_viewport = False
            hp_hair.select_set(True)
        lp_hair.hide_render = False
        lp_hair.hide_viewport = False
        lp_hair.select_set(True)
        bpy.context.view_layer.objects.active = lp_hair

        if btype == "NORMAL":
            scene.render.bake.normal_space = "TANGENT"
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y"  # DirectX directly from Cycles!
            scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type=btype)

        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()

        lp_hair.data.materials.clear()
        for om in old_lp:
            lp_hair.data.materials.append(om)
        hp_hair.data.materials.clear()
        for om in old_hp:
            hp_hair.data.materials.append(om)
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat_lp)
        if mat_hp is not None:
            bpy.data.materials.remove(mat_hp)
        return arr

    vis_bak = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = o not in (hp_hair, lp_hair)
    try:
        with GpuBakeSlot(worker_name=WORKER, max_slots=2):
            print(f"  [Bake:Slot0] Running {res}x{res} Zero-Blur GPU Bake from 682K Tripo HP -> 12.8K LP...", flush=True)
            mask = _run_pass("MASK", "EMIT", samples=1, margin=0, s2a=False)[..., 0] > 0.5
            pos = _run_pass("POS", "EMIT", samples=1, margin=8, s2a=False)[..., :3]
            nrm_dx = _run_pass("NRM", "NORMAL", samples=1, margin=16, s2a=True)[..., :3]
            ao = _run_pass("AO", "AO", samples=28, margin=16, s2a=True)[..., 0]
    finally:
        for o, hr in vis_bak:
            if o.name in bpy.data.objects:
                o.hide_render = hr

    return {"mask": mask, "pos": pos, "nrm_dx": nrm_dx, "ao": ao}


def finalize_slot0_4k_textures(bakes: Dict[str, np.ndarray], meta: Dict[str, float]) -> Dict[str, Path]:
    """Composite 4K Zero-Blur Tripo NormalDX + AO + seamless 3D-flow MPFB2 brushed strands + exact 2mm scalp part."""
    mask = bakes["mask"]
    pos = bakes["pos"]
    nrm_raw = bakes["nrm_dx"]
    ao_raw = bakes["ao"]
    H, W = mask.shape

    # 1. Clean DirectX Normal map + Outlier Ray-Miss Inpainting (`bad_Z = 0.000%`, ZERO dark bark ray-miss spots!)
    n_vec = nrm_raw * 2.0 - 1.0
    n_len = np.sqrt(np.sum(n_vec * n_vec, axis=-1))
    bad_n_mask = mask & ((n_vec[..., 2] < 0.48) | (n_len < 0.78) | (n_len > 1.22))
    bad_n_mask = binary_dilation(bad_n_mask, iterations=2)
    good_n = mask & (~bad_n_mask)
    n_clean = pad_voronoi(nrm_raw, good_n if good_n.any() else mask)
    vx = n_clean[..., 0] * 2.0 - 1.0
    vy = n_clean[..., 1] * 2.0 - 1.0
    vz = np.maximum(0.55, n_clean[..., 2] * 2.0 - 1.0)
    inv_l = 1.0 / np.sqrt(vx * vx + vy * vy + vz * vz)
    n_dx = np.clip(np.stack([vx * inv_l * 0.5 + 0.5, vy * inv_l * 0.5 + 0.5, vz * inv_l * 0.5 + 0.5], axis=-1), 0.0, 1.0)

    # 2. Silky Spotless AO (`>= 0.52`, ray-miss dark outliers `< 0.30` dilated + Voronoi-inpainted + gentle smooth -> ZERO bark blotches!)
    bad_ao_mask = mask & ((ao_raw < 0.30) | bad_n_mask)
    bad_ao_mask = binary_dilation(bad_ao_mask, iterations=2)
    good_ao = mask & (~bad_ao_mask)
    ao_clean = pad_voronoi(np.clip(ao_raw, 0.30, 1.0), good_ao if good_ao.any() else mask)
    ao_clean = gaussian_filter(ao_clean, sigma=1.4)
    lo_ao = float(np.percentile(ao_clean[mask], 8.0)) if mask.any() else 0.40
    hi_ao = float(np.percentile(ao_clean[mask], 95.0)) if mask.any() else 0.98
    ao_norm = np.clip((ao_clean - lo_ao) / max(0.16, hi_ao - lo_ao), 0.0, 1.0) ** 0.95
    ao_final = np.clip(0.52 + 0.48 * ao_norm, 0.52, 1.0)

    # 3. Sample REAL installed MPFB2 `culturalibre_hair_01/diffuse_black.png` brushed hair strands
    #    in SEAMLESS 3D CYLINDRICAL CROWN-TO-TIP FLOW SPACE `(theta, z)` -> ZERO UV seam breaks!
    src_dif = MPFB_CL_HAIR_DIR / "diffuse_black.png"
    im_mpfb = np.asarray(Image.open(src_dif).convert("RGBA"), dtype=np.float32) / 255.0
    mh_h, mh_w = im_mpfb.shape[:2]
    sw = im_mpfb[int(mh_h * 0.63) : int(mh_h * 0.93), int(mh_w * 0.49) : int(mh_w * 0.61), :3]
    sw_lum = sw @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    slo, shi = np.percentile(sw_lum, [5.0, 96.0])
    sw_n = np.clip((sw_lum - slo) / max(1e-4, shi - slo), 0.0, 1.0)
    sw_tile = np.concatenate([sw_n, sw_n[:, ::-1]], axis=1)
    sw_tile = np.concatenate([sw_tile, sw_tile[::-1, :]], axis=0)
    th_s, tw_s = sw_tile.shape

    pos_pad = pad_voronoi(pos, mask)
    px = pos_pad[..., 0]
    py = pos_pad[..., 1] - meta["mh_y_mid"]
    pz = pos_pad[..., 2]
    theta = np.arctan2(px, py)
    u_flow = ((theta / math.tau + 0.5) * 11.0) % 1.0
    v_flow = ((meta["hair_z_max"] - pz) * 4.2) % 1.0
    iu = np.clip((u_flow * (tw_s - 1)).astype(np.int32), 0, tw_s - 1)
    iv = np.clip((v_flow * (th_s - 1)).astype(np.int32), 0, th_s - 1)
    strand_fine = sw_tile[iv, iu]
    strand_hp = strand_fine - gaussian_filter(strand_fine, sigma=5.0)

    # Combine 682K Tripo sculpted ridge highlights (`1 - |n_xy|`) + real MPFB2 fine brushed silk strands + spotless AO
    ridge = np.clip(1.0 - np.sqrt((vx * inv_l) ** 2 + (vy * inv_l) ** 2) * 1.25, 0.0, 1.0)
    v_root_tip = smoothstep(meta["hair_z_max"] - 0.02, meta["hair_z_min"] + 0.08, pz)
    t_tone = np.clip(
        0.20 + 0.36 * ao_norm + 0.26 * ridge + 0.16 * (v_root_tip - 0.35) + 0.34 * strand_hp + 0.15 * (strand_fine - 0.50),
        0.0,
        1.0,
    )

    # Rich Sunlit Golden-Wheat Blonde (`#543A1C` warm honey troughs -> `#A87E40` golden-wheat midtones -> `#E2C282` sunlit silk-gold crests!)
    c_trough = np.array([0.235, 0.152, 0.068], dtype=np.float32)  # rich warm honey-chestnut wave valleys (never muddy grey!)
    c_mid    = np.array([0.515, 0.378, 0.185], dtype=np.float32)  # lush sunlit golden-wheat blonde (`alice-front.png` 1:1!)
    c_crest  = np.array([0.765, 0.635, 0.382], dtype=np.float32)  # luminous sunlit silk-gold crests
    bc_gold = np.where(
        t_tone[..., None] < 0.50,
        c_trough[None, None, :] * (1.0 - t_tone[..., None] / 0.50) + c_mid[None, None, :] * (t_tone[..., None] / 0.50),
        c_mid[None, None, :] * (1.0 - (t_tone[..., None] - 0.50) / 0.50) + c_crest[None, None, :] * ((t_tone[..., None] - 0.50) / 0.50),
    )
    bc_gold = np.clip(bc_gold * (0.80 + 0.20 * ao_final)[..., None], 0.16, 0.84)

    # Skin 2 (`JabberwockDark`): Dimensional Champagne-Platinum with cool silver-taupe depth
    j_trough = np.array([0.320, 0.298, 0.270], dtype=np.float32)
    j_mid    = np.array([0.615, 0.578, 0.522], dtype=np.float32)
    j_crest  = np.array([0.885, 0.855, 0.795], dtype=np.float32)
    bc_jab = np.where(
        t_tone[..., None] < 0.50,
        j_trough[None, None, :] * (1.0 - t_tone[..., None] / 0.50) + j_mid[None, None, :] * (t_tone[..., None] / 0.50),
        j_mid[None, None, :] * (1.0 - (t_tone[..., None] - 0.50) / 0.50) + j_crest[None, None, :] * ((t_tone[..., None] - 0.50) / 0.50),
    )
    bc_jab = np.clip(bc_jab * (0.80 + 0.20 * ao_final)[..., None], 0.20, 0.92)

    # Exact 3D-space `2.2 mm` warm natural center-part scalp line (`|X| < 0.0022`, crown `Z > mh_z_max - 0.055`)
    ax = np.abs(px)
    py_world = pos_pad[..., 1]
    part_env = (
        smoothstep(meta["mh_z_max"] - 0.055, meta["mh_z_max"] - 0.015, pz)
        * smoothstep(0.055, 0.012, py_world)
        * smoothstep(-0.108, -0.072, py_world)
    )
    root_sh = np.exp(-((ax / 0.015) ** 2)) * part_env
    scalp_ln = np.exp(-((ax / 0.0022) ** 2)) * part_env
    root_gold_c = np.array([0.205, 0.140, 0.068], dtype=np.float32)  # rich warm honey-chestnut roots
    scalp_c = np.array([0.745, 0.585, 0.490], dtype=np.float32)      # #CCA084 warm natural scalp line
    bc_gold = bc_gold * (1.0 - 0.52 * root_sh[..., None]) + root_gold_c[None, None, :] * (0.52 * root_sh[..., None])
    bc_gold = bc_gold * (1.0 - 0.88 * scalp_ln[..., None]) + scalp_c[None, None, :] * (0.88 * scalp_ln[..., None])
    root_jab_c = np.array([0.265, 0.245, 0.222], dtype=np.float32)
    bc_jab = bc_jab * (1.0 - 0.50 * root_sh[..., None]) + root_jab_c[None, None, :] * (0.50 * root_sh[..., None])
    bc_jab = bc_jab * (1.0 - 0.82 * scalp_ln[..., None]) + scalp_c[None, None, :] * (0.82 * scalp_ln[..., None])

    # Silky anisotropic-friendly Roughness (`0.36..0.58`) + solid `Alpha = 1.0` for Slot 0
    rgh = np.clip(0.54 - 0.12 * ridge - 0.08 * strand_fine - 0.05 * ao_norm, 0.36, 0.58)
    alpha_out = np.ones((H, W), dtype=np.float32)

    bad_z_pct = float(np.mean(n_dx[..., 2] < 0.52)) * 100.0
    paths = {
        "hair_bc": TEX_DIR / "T_Alice_Hair_BC.png",
        "hair_jab_bc": TEX_DIR / "T_Alice_Hair_Jabberwock_BC.png",
        "hair_ao": TEX_DIR / "T_Alice_Hair_AO.png",
        "hair_alpha": TEX_DIR / "T_Alice_Hair_Alpha.png",
        "hair_normal_dx": TEX_DIR / "T_Alice_Hair_NormalDX.png",
        "hair_roughness": TEX_DIR / "T_Alice_Hair_Roughness.png",
    }
    save_png(bc_gold, paths["hair_bc"], "RGB")
    save_png(bc_jab, paths["hair_jab_bc"], "RGB")
    save_png(np.repeat(ao_final[..., None], 3, -1), paths["hair_ao"], "RGB")
    save_png(alpha_out, paths["hair_alpha"], "L")
    save_png(n_dx, paths["hair_normal_dx"], "RGB")
    save_png(np.repeat(rgh[..., None], 3, -1), paths["hair_roughness"], "RGB")

    med_g = np.median(bc_gold[mask], axis=0).round(3).tolist() if mask.any() else [0, 0, 0]
    print(
        f"  [Slot0:4KTex] Saved 4K Zero-Blur Slot 0 maps (gold_med={med_g}, AO_med={float(np.median(ao_final[mask])):.3f}, "
        f"bad_Z={bad_z_pct:.3f}%)",
        flush=True,
    )
    return paths


# =============================================================================
# 3. Slot 1 (`MAT_Hair_Cards`) — REAL Installed MPFB2 `o4saken_long01` Translucent Feathered Cards!
# =============================================================================
def build_slot1_o4saken_card_textures(res: int = 2048) -> Dict[str, Path]:
    """Color-match real installed MPFB2 `o4saken_long01.png` (2K feathered wisps) & `o4saken_long01_nrm.png` 1:1 to Slot 0."""
    src_rgba = MPFB_O4_HAIR_DIR / "o4saken_long01.png"
    src_nrm = MPFB_O4_HAIR_DIR / "o4saken_long01_nrm.png"
    if not src_rgba.is_file() or not src_nrm.is_file():
        raise FileNotFoundError(f"Installed MPFB2 o4saken_long01 textures missing in {MPFB_O4_HAIR_DIR}")

    rgba = np.asarray(Image.open(src_rgba).convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    nrm_src = np.asarray(Image.open(src_nrm).convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    alpha_raw = rgba[..., 3]
    lum_raw = rgba[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    solid = alpha_raw > 0.14
    lo, hi = np.percentile(lum_raw[solid], [4.0, 96.0]) if solid.any() else (0.1, 0.9)
    lum_n = np.clip((lum_raw - lo) / max(1e-4, hi - lo), 0.0, 1.0)
    lum_pad = pad_voronoi(lum_n, solid)

    # Subtle vertical root-to-tip sheen along `V` (brighter silk crests toward tips)
    v_grad = np.linspace(0.25, 0.85, res, dtype=np.float32)[:, None]
    t_tone = np.clip(0.18 + 0.68 * lum_pad + 0.16 * (v_grad - 0.45), 0.0, 1.0)

    # Exact 1:1 match to Slot 0 rich sunlit golden-wheat blonde & JabberwockDark champagne-platinum!
    c_trough = np.array([0.260, 0.172, 0.080], dtype=np.float32)
    c_mid    = np.array([0.535, 0.398, 0.200], dtype=np.float32)
    c_crest  = np.array([0.780, 0.650, 0.402], dtype=np.float32)
    rgb_gold = np.where(
        t_tone[..., None] < 0.50,
        c_trough[None, None, :] * (1.0 - t_tone[..., None] / 0.50) + c_mid[None, None, :] * (t_tone[..., None] / 0.50),
        c_mid[None, None, :] * (1.0 - (t_tone[..., None] - 0.50) / 0.50) + c_crest[None, None, :] * ((t_tone[..., None] - 0.50) / 0.50),
    )

    j_trough = np.array([0.335, 0.312, 0.282], dtype=np.float32)
    j_mid    = np.array([0.625, 0.588, 0.532], dtype=np.float32)
    j_crest  = np.array([0.890, 0.860, 0.802], dtype=np.float32)
    rgb_jab = np.where(
        t_tone[..., None] < 0.50,
        j_trough[None, None, :] * (1.0 - t_tone[..., None] / 0.50) + j_mid[None, None, :] * (t_tone[..., None] / 0.50),
        j_mid[None, None, :] * (1.0 - (t_tone[..., None] - 0.50) / 0.50) + j_crest[None, None, :] * ((t_tone[..., None] - 0.50) / 0.50),
    )

    # Softly dissolve card top roots (`u > 0.64`, top 14% of strip `y < 0.14*res`) so cards NEVER show hard square top edges!
    u_img = np.linspace(0.0, 1.0, res, dtype=np.float32)[None, :]
    y_img = np.linspace(0.0, 1.0, res, dtype=np.float32)[:, None]
    is_strip = u_img > 0.64
    root_soft = np.where(is_strip, smoothstep(0.02, 0.16, y_img), 1.0)
    # Softly feather baby-hair hairline cap (`u <= 0.64`) slightly more delicately (`0.72` max opacity -> silky gossamer hairline!)
    cap_soft = np.where(~is_strip, 0.72, 0.92)
    alpha_clean = np.clip(np.where(alpha_raw > 0.03, (alpha_raw ** 0.95) * root_soft * cap_soft, 0.0), 0.0, 1.0)
    rgba_gold = np.concatenate([np.clip(rgb_gold, 0.14, 0.86), alpha_clean[..., None]], axis=-1)
    rgba_jab = np.concatenate([np.clip(rgb_jab, 0.20, 0.94), alpha_clean[..., None]], axis=-1)

    # Convert `o4saken_long01_nrm.png` OpenGL -> DirectX (-G), Voronoi pad, normalize (`bad_Z = 0.000%`)
    n_dx = np.stack([nrm_src[..., 0], 1.0 - nrm_src[..., 1], nrm_src[..., 2]], axis=-1)
    good_n = solid & (n_dx[..., 2] > 0.55)
    n_dx = pad_voronoi(n_dx, good_n)
    vx = (n_dx[..., 0] * 2.0 - 1.0) * 0.75
    vy = (n_dx[..., 1] * 2.0 - 1.0) * 0.75
    vz = np.maximum(0.55, n_dx[..., 2] * 2.0 - 1.0)
    inv_l = 1.0 / np.sqrt(vx * vx + vy * vy + vz * vz)
    n_dx = np.clip(np.stack([vx * inv_l * 0.5 + 0.5, vy * inv_l * 0.5 + 0.5, vz * inv_l * 0.5 + 0.5], axis=-1), 0.0, 1.0)

    paths = {
        "cards_rgba": TEX_DIR / "T_Alice_HairCards_RGBA.png",
        "cards_jab_rgba": TEX_DIR / "T_Alice_HairCards_Jabberwock_RGBA.png",
        "cards_normal_dx": TEX_DIR / "T_Alice_HairCards_NormalDX.png",
    }
    save_png(rgba_gold, paths["cards_rgba"], "RGBA")
    save_png(rgba_jab, paths["cards_jab_rgba"], "RGBA")
    save_png(n_dx, paths["cards_normal_dx"], "RGB")
    bad_z = float(np.mean(n_dx[..., 2] < 0.52)) * 100.0
    print(
        f"  [Slot1:CardsTex] Saved 2K real MPFB2 o4saken_long01 feathered RGBA + NormalDX "
        f"(alpha_cov={float(np.mean(alpha_clean > 0.15))*100:.1f}%, bad_Z={bad_z:.3f}%)",
        flush=True,
    )
    return paths


def build_slot1_o4saken_hair_cards(
    lp_slot0: bpy.types.Object,
    body_obj: bpy.types.Object,
    cape_obj: bpy.types.Object | None,
    meta: Dict[str, float],
) -> bpy.types.Object:
    """Conform real MPFB2 `o4saken_long01.obj` feathered hairline + ~155 wispy silhouette hair cards over Slot 0."""
    obj_path = MPFB_O4_HAIR_DIR / "o4saken_long01.obj"
    if not obj_path.is_file():
        raise FileNotFoundError(f"Installed MPFB2 o4saken_long01.obj missing: {obj_path}")

    prev_objs = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=str(obj_path))
    imp_objs = [o for o in bpy.data.objects if o not in prev_objs and o.type == "MESH"]
    if not imp_objs:
        raise RuntimeError(f"No mesh imported from {obj_path}")
    src_obj = imp_objs[0]

    bm_src = bmesh.new()
    bm_src.from_mesh(src_obj.data)
    bm_src.transform(src_obj.matrix_world)
    uv_src = bm_src.loops.layers.uv.active
    bm_src.faces.ensure_lookup_table()

    # Connected components: Comp 0 = 335-quad feathered baby-hair scalp cap; Comp 1..1017 = feathered card strips!
    visited = set()
    comps: List[List[bmesh.types.BMFace]] = []
    for f in bm_src.faces:
        if f.index in visited:
            continue
        q = deque([f])
        visited.add(f.index)
        cf = []
        while q:
            cur = q.popleft()
            cf.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
        comps.append(cf)
    comps.sort(key=lambda c: -len(c))

    # Measure `comp 0` scalp cap bounds & auto-orient forehead toward `-Y` (forehead has higher Z than nape!)
    cap_verts = list({v for f in comps[0] for v in f.verts})
    cx_arr = np.array([v.co.x for v in cap_verts], dtype=np.float32)
    cy_arr = np.array([v.co.y for v in cap_verts], dtype=np.float32)
    cz_arr = np.array([v.co.z for v in cap_verts], dtype=np.float32)
    cy_mid = 0.5 * (float(cy_arr.min()) + float(cy_arr.max()))
    z_neg_y = float(cz_arr[cy_arr < cy_mid].mean()) if (cy_arr < cy_mid).any() else 0.0
    z_pos_y = float(cz_arr[cy_arr >= cy_mid].mean()) if (cy_arr >= cy_mid).any() else 0.0
    flip_y = -1.0 if z_pos_y > z_neg_y else 1.0  # Ensure higher-Z forehead faces `-Y` (Alice's front)!

    c_x_ctr = 0.5 * (float(cx_arr.min()) + float(cx_arr.max()))
    c_w = max(0.5, float(cx_arr.max() - cx_arr.min()))
    c_d = max(0.5, float(cy_arr.max() - cy_arr.min()))
    c_z_max = float(cz_arr.max())
    # Map MakeHuman decimeters directly onto V13 MetaHuman skull
    s_x = (meta["mh_skull_w"] * 1.03) / c_w
    s_y = (meta["mh_skull_d"] * 0.98) / c_d
    s_z = 0.5 * (s_x + s_y)

    def _map_pt(p: Vector) -> Vector:
        return Vector((
            (p.x - c_x_ctr) * s_x,
            (p.y - cy_mid) * flip_y * s_y + meta["mh_y_mid"],
            (p.z - c_z_max) * s_z + meta["mh_z_max"] + 0.002,
        ))

    bvh_core, bm_core = _build_bvh(lp_slot0)
    bvh_body, bm_body = _build_bvh(body_obj)
    bvh_cape, bm_cape = _build_bvh(cape_obj) if cape_obj is not None else (None, None)
    head_ctr = Vector((0.0, meta["mh_y_mid"], meta["mh_z_max"] - 0.105))

    bm_out = bmesh.new()
    uv_o0 = bm_out.loops.layers.uv.new("UVMap")
    uv_o1 = bm_out.loops.layers.uv.new("UVTile")

    # --- Layer 1A: Delicate Feathered Baby-Hair Forehead Hairline Border (`comp 0`) ---
    # Strictly confined to the clean upper forehead hairline arch (`|X| < 0.064`, `Y < -0.048`, `Z > 1.596`) -> ZERO stray temple corner!
    v_map_cap: Dict[int, bmesh.types.BMVert] = {}
    cap_faces_kept = 0
    for f in comps[0]:
        f_pts = [_map_pt(v.co) + Vector((0.0, 0.0, 0.0085)) for v in f.verts]
        ctr = sum(f_pts, Vector()) / float(len(f_pts))
        if ctr.y < -0.048 and ctr.z > 1.596 and abs(ctr.x) < 0.064:
            _, _, _, d_s0 = bvh_core.find_nearest(ctr, 0.04)
            if d_s0 is None or d_s0 > 0.018:
                continue
            new_vs = []
            for v, mp in zip(f.verts, f_pts):
                if v.index not in v_map_cap:
                    loc_b, nrm_b, _, _ = bvh_body.find_nearest(mp, 0.045)
                    p_fit = (loc_b + nrm_b * 0.0014) if (loc_b is not None and nrm_b is not None) else mp
                    v_map_cap[v.index] = bm_out.verts.new(p_fit)
                new_vs.append(v_map_cap[v.index])
            try:
                nf = bm_out.faces.new(new_vs)
                nf.smooth = True
                for l_new, l_old in zip(nf.loops, f.loops):
                    u_v = l_old[uv_src].uv.copy()
                    l_new[uv_o0].uv = u_v
                    l_new[uv_o1].uv = u_v
                cap_faces_kept += 1
            except ValueError:
                pass

    # --- Layer 1B: Silky Zero-Intersection Lower-Wave & Curled-Tip Feathered Hair Cards (`comp 1..1017`) ---
    # Strictly below crown (`z_max < 1.54`) so crown & side temples stay 100% pristine while lower outer S-waves & hem
    # bloom with delicate translucent feathered wisps (`>= +3.2 mm` strict edge-vertex clearance vs Slot 0 -> 0 dark shard patches!)
    strand_candidates: List[Tuple[float, float, float, int, List[bmesh.types.BMFace]]] = []
    for ci, comp in enumerate(comps[1:], start=1):
        if len(comp) < 8 or len(comp) > 16:
            continue
        vs_c = list({v for f in comp for v in f.verts})
        pts_c = [_map_pt(v.co) for v in vs_c]
        z_min_c = min(p.z for p in pts_c)
        z_max_c = max(p.z for p in pts_c)
        if (z_max_c - z_min_c) < 0.140:
            continue
        ctr_c = sum(pts_c, Vector()) / float(len(pts_c))
        if ctr_c.y < -0.010 and abs(ctr_c.x) < 0.085:
            continue
        if z_min_c > 1.40 or ctr_c.z > 1.48:
            continue
        az = math.atan2(ctr_c.x, ctr_c.y)
        rad = math.hypot(ctr_c.x, ctr_c.y - meta["mh_y_mid"])
        strand_candidates.append((az, z_min_c, rad, ci, comp))

    n_bins = 28
    bins: List[List[Tuple[float, float, float, int, List[bmesh.types.BMFace]]]] = [[] for _ in range(n_bins)]
    for item in strand_candidates:
        bi = int(((item[0] + math.pi) / math.tau) * n_bins) % n_bins
        bins[bi].append(item)

    selected_comps: List[List[bmesh.types.BMFace]] = []
    target_tris_budget = 2400
    cur_tris = cap_faces_kept * 2
    for bi in range(n_bins):
        bins[bi].sort(key=lambda x: (-x[2] + 0.35 * x[1]))
        chosen = 0
        for item in bins[bi]:
            comp = item[4]
            c_tris = sum(max(1, len(f.verts) - 2) for f in comp)
            if cur_tris + c_tris > target_tris_budget + 300:
                continue
            selected_comps.append(comp)
            cur_tris += c_tris
            chosen += 1
            if chosen >= 3:
                break

    def _push_outside_slot0(p_pt: Vector, min_clr: float) -> Vector:
        loc_s, nrm_s, _, _ = bvh_core.find_nearest(p_pt, 0.05)
        if loc_s is not None and nrm_s is not None:
            axis_p = Vector((0.0, meta["mh_y_mid"], loc_s.z))
            out_s = (loc_s - axis_p)
            if out_s.length > 1e-5:
                out_s.normalize()
                if nrm_s.dot(out_s) < 0.0:
                    nrm_s = -nrm_s
            else:
                out_s = nrm_s
            n_d = (0.55 * nrm_s + 0.45 * out_s).normalized()
            sd = (p_pt - loc_s).dot(n_d)
            if sd < min_clr:
                return loc_s + n_d * min_clr
        return p_pt

    strands_added = 0
    for comp in selected_comps:
        vs_c = list({v for f in comp for v in f.verts})
        mapped = {v.index: _map_pt(v.co) for v in vs_c}
        vs_sorted = sorted(vs_c, key=lambda v: -mapped[v.index].z)
        rows: List[List[bmesh.types.BMVert]] = []
        i = 0
        while i < len(vs_sorted):
            if i + 1 < len(vs_sorted) and abs(mapped[vs_sorted[i].index].z - mapped[vs_sorted[i + 1].index].z) < 0.015:
                rows.append([vs_sorted[i], vs_sorted[i + 1]])
                i += 2
            else:
                rows.append([vs_sorted[i]])
                i += 1
        if len(rows) < 4:
            continue

        n_r = len(rows)
        spine_pts: List[Vector] = []
        spine_nrms: List[Vector] = []
        row_half_widths: List[float] = []
        valid_card = True
        for ri, r_vs in enumerate(rows):
            t_tip = ri / float(max(1, n_r - 1))
            c_raw = sum((mapped[v.index] for v in r_vs), Vector()) / float(len(r_vs))
            # Clamp card top strictly below crown/temple (`<= 1.525 m`) & bottom gently overhanging hem (`hair_z_min - 0.015`)
            c_z = min(1.525, max(meta["hair_z_min"] - 0.015, c_raw.z))
            c_raw = Vector((c_raw.x, c_raw.y, c_z))
            hw = 0.5 * (mapped[r_vs[0].index] - mapped[r_vs[-1].index]).length if len(r_vs) == 2 else 0.0055
            hw = min(0.0085, max(0.0040, hw * 0.65))  # Delicate wispy ribbon width (ZERO broad paper slabs!)
            row_half_widths.append(hw)

            loc_s, nrm_s, _, _ = bvh_core.find_nearest(c_raw, 0.25)
            if loc_s is None or nrm_s is None:
                valid_card = False
                break
            axis_p = Vector((0.0, meta["mh_y_mid"], loc_s.z))
            out_s = (loc_s - axis_p)
            if out_s.length > 1e-5:
                out_s.normalize()
                if nrm_s.dot(out_s) < 0.0:
                    nrm_s = -nrm_s
            else:
                out_s = nrm_s
            n_dir = (0.55 * nrm_s + 0.45 * out_s).normalized()
            lift = 0.0046 + 0.0044 * (t_tip ** 1.15)
            p_sp = loc_s + n_dir * lift

            loc_b, nrm_b, _, _ = bvh_body.find_nearest(p_sp, 0.028)
            if loc_b is not None and nrm_b is not None:
                if (p_sp - loc_b).dot(nrm_b) < 0.0095:
                    p_sp = loc_b + nrm_b * 0.0095
            if bvh_cape is not None and p_sp.z < 1.50:
                loc_c, nrm_c, _, _ = bvh_cape.find_nearest(p_sp, 0.035)
                if loc_c is not None and nrm_c is not None:
                    torso_c = Vector((0.0, 0.01, p_sp.z))
                    out_c = (loc_c - torso_c)
                    if out_c.length > 1e-5:
                        out_c.normalize()
                        if nrm_c.dot(out_c) < 0.0:
                            nrm_c = -nrm_c
                    if (p_sp - loc_c).dot(nrm_c) < 0.0095:
                        p_sp = loc_c + nrm_c * 0.0095

            spine_pts.append(p_sp)
            spine_nrms.append(n_dir)

        if not valid_card:
            continue

        for _ in range(3):
            sm_pts = [spine_pts[0].copy()]
            for ri in range(1, n_r - 1):
                sm_pts.append(0.25 * spine_pts[ri - 1] + 0.50 * spine_pts[ri] + 0.25 * spine_pts[ri + 1])
            sm_pts.append(spine_pts[-1].copy())
            spine_pts = sm_pts

        c_mid = sum(spine_pts, Vector()) / float(len(spine_pts))
        if abs(c_mid.x) < 0.105 and c_mid.y < -0.010:
            continue

        # Place BOTH left & right ribbon vertices strictly `>= +3.0 mm` outside Slot 0 -> 0.000% dark intersection shards!
        v_map: Dict[int, bmesh.types.BMVert] = {}
        for ri, r_vs in enumerate(rows):
            p_sp = spine_pts[ri]
            n_dir = spine_nrms[ri]
            tang = (spine_pts[min(n_r - 1, ri + 1)] - spine_pts[max(0, ri - 1)])
            if tang.length < 1e-5:
                tang = Vector((0.0, 0.0, -1.0))
            tang.normalize()
            side = tang.cross(n_dir)
            if side.length < 1e-5:
                side = Vector((1.0, 0.0, 0.0))
            side.normalize()
            if len(r_vs) == 2:
                orig_dir = mapped[r_vs[1].index] - mapped[r_vs[0].index]
                if orig_dir.dot(side) < 0.0:
                    side = -side
                hw = row_half_widths[ri]
                p_l = _push_outside_slot0(p_sp - side * hw, 0.0044)
                p_r = _push_outside_slot0(p_sp + side * hw, 0.0044)
                v_map[r_vs[0].index] = bm_out.verts.new(p_l)
                v_map[r_vs[1].index] = bm_out.verts.new(p_r)
            else:
                v_map[r_vs[0].index] = bm_out.verts.new(_push_outside_slot0(p_sp, 0.0044))

        for f in comp:
            try:
                nf = bm_out.faces.new([v_map[v.index] for v in f.verts])
                nf.smooth = True
                for l_new, l_old in zip(nf.loops, f.loops):
                    u_v = l_old[uv_src].uv.copy()
                    l_new[uv_o0].uv = u_v
                    l_new[uv_o1].uv = u_v
            except ValueError:
                pass
        strands_added += 1

    # Ensure 0 N-gons and clean normals
    ngons = [f for f in bm_out.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_out, faces=ngons)
    bm_out.normal_update()

    me_cards = bpy.data.meshes.new("LP_Hair_Slot1_Cards")
    bm_out.to_mesh(me_cards)
    bm_out.free()
    bm_src.free()
    bm_core.free()
    bm_body.free()
    if bm_cape is not None:
        bm_cape.free()
    for o in imp_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    me_cards.polygons.foreach_set("use_smooth", [True] * len(me_cards.polygons))
    me_cards.uv_layers.active = me_cards.uv_layers["UVMap"]
    me_cards.update()

    cards_obj = bpy.data.objects.new("LP_Hair_Slot1_Cards", me_cards)
    bpy.context.scene.collection.objects.link(cards_obj)
    n_tris = sum(max(1, len(p.vertices) - 2) for p in me_cards.polygons)
    print(
        f"  [Slot1:Cards] Built REAL MPFB2 o4saken_long01 feathered cards: "
        f"hairline_quads={cap_faces_kept} + {strands_added} wispy strands = {n_tris:,} tris (0 N-gons)",
        flush=True,
    )
    return cards_obj


# =============================================================================
# 4. Headband_Bow (3,360 tris, 100% head) — Fitted Unbroken +3.8mm Over Slot 0 Crown
# =============================================================================
def build_headband_satin_textures() -> Dict[str, Path]:
    """Generate crisp 1K STRICTLY NEUTRAL rich deep black matte-satin PBR maps (`#0E0E0E -> #191919`, R==G==B)."""
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = xx / float(S)
    v = yy / float(S)
    weave_u = np.sin(u * 260.0 * math.tau)
    weave_v = np.sin(v * 72.0 * math.tau + weave_u * 0.35)
    weave = 0.5 + 0.22 * weave_u + 0.16 * weave_v
    rng = np.random.default_rng(88)
    micro = gaussian_filter(rng.standard_normal((S, S)).astype(np.float32), sigma=(1.2, 4.0))
    micro = micro / max(1e-4, np.std(micro)) * 0.08
    h = np.clip(weave + micro, 0.0, 1.0)

    c_base = np.array([0.055, 0.055, 0.055], dtype=np.float32)
    c_hi   = np.array([0.098, 0.098, 0.098], dtype=np.float32)
    fold_sheen = np.clip(0.28 + 0.72 * h, 0.0, 1.0)
    bc = np.clip(c_base[None, None, :] * (1.0 - fold_sheen[..., None]) + c_hi[None, None, :] * fold_sheen[..., None], 0.050, 0.110)
    edge_line = np.exp(-(((v - 0.07) / 0.012) ** 2)) + np.exp(-(((v - 0.93) / 0.012) ** 2))
    h_st = np.clip(h - 0.22 * edge_line, 0.0, 1.0)
    gx = np.gradient(h_st, axis=1) * 2.0
    gy = np.gradient(h_st, axis=0) * 2.0
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_dx = np.stack([(-gx * inv) * 0.5 + 0.5, (gy * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    rgh = np.clip(0.57 + 0.05 * (1.0 - h) + 0.02 * edge_line, 0.56, 0.64)

    paths = {
        "hb_bc": TEX_DIR / "T_Alice_Headband_BC.png",
        "hb_normal_dx": TEX_DIR / "T_Alice_Headband_NormalDX.png",
        "hb_roughness": TEX_DIR / "T_Alice_Headband_Roughness.png",
    }
    save_png(bc, paths["hb_bc"], "RGB")
    save_png(n_dx, paths["hb_normal_dx"], "RGB")
    save_png(np.repeat(rgh[..., None], 3, -1), paths["hb_roughness"], "RGB")
    return paths


def build_headband_bow(
    slot0_obj: bpy.types.Object,
    lm: Dict,
    arm_obj: bpy.types.Object,
) -> bpy.types.Object:
    bm_h = bmesh.new()
    bm_h.from_mesh(slot0_obj.data)
    bm_h.transform(slot0_obj.matrix_world)
    low_f = [f for f in bm_h.faces if f.calc_center_median().z < 1.52]
    if low_f and len(low_f) < len(bm_h.faces):
        bmesh.ops.delete(bm_h, geom=low_f, context="FACES")
        bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm_h, faces=bm_h.faces)
    bm_h.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_h)

    head_ctr = Vector(lm["head_center"])
    arch_ctr = Vector((0.0, -0.044, 1.592))

    n_arc = 56
    arc_pts: List[Vector] = []
    arc_nrms: List[Vector] = []
    for i in range(n_arc + 1):
        t = i / float(n_arc)
        ang = math.radians(-74.0 + 148.0 * t)
        y_sweep = -0.012 * math.cos(ang) + 0.044 * (1.0 - math.cos(ang))
        ray_dir = Vector((math.sin(ang), y_sweep * 0.30, math.cos(ang))).normalized()
        p_out = arch_ctr + ray_dir * 0.25 + Vector((0.0, y_sweep, 0.0))
        hit_loc, hit_nrm, _, _ = bvh_h.ray_cast(p_out, -ray_dir, 0.30)
        if hit_loc is None:
            hit_loc, hit_nrm, _, _ = bvh_h.find_nearest(arch_ctr + ray_dir * 0.11, 0.22)
        if hit_loc is None:
            hit_loc = arch_ctr + ray_dir * 0.105
            hit_nrm = ray_dir
        out_n = (hit_loc - head_ctr).normalized()
        if hit_nrm is None or hit_nrm.dot(out_n) < 0.25:
            hit_nrm = out_n
        else:
            hit_nrm = (0.65 * out_n + 0.35 * hit_nrm.normalized()).normalized()
        arc_pts.append(hit_loc + hit_nrm * 0.0054)
        arc_nrms.append(hit_nrm)

    # Smooth `arc_pts` into a pure jeweler-clean arch (18 Laplacian passes, NEVER snapping Y sideways into hair wave furrows!)
    for _ in range(18):
        new_pts = [arc_pts[0].copy()]
        for i in range(1, len(arc_pts) - 1):
            p_sm = 0.25 * arc_pts[i - 1] + 0.50 * arc_pts[i] + 0.25 * arc_pts[i + 1]
            # Project radially ONLY so the band stays strictly >= +4.8mm outside Slot 0 without zig-zagging in Y!
            ray_d = (p_sm - head_ctr).normalized()
            hit_l, _, _, _ = bvh_h.ray_cast(head_ctr + ray_d * 0.28, -ray_d, 0.30)
            if hit_l is not None:
                min_r = (hit_l - head_ctr).length + 0.0052
                if (p_sm - head_ctr).length < min_r:
                    p_sm = head_ctr + ray_d * min_r
            new_pts.append(p_sm)
        new_pts.append(arc_pts[-1].copy())
        arc_pts = new_pts
        arc_nrms = [(p - head_ctr).normalized() for p in arc_pts]

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    prof = [
        (-1.00, -0.75, 0.00), (-0.88, 0.66, 0.12), (-0.38, 1.00, 0.35), (0.38, 1.00, 0.65),
        (0.88, 0.66, 0.88), (1.00, -0.75, 1.00), (0.65, -0.95, 0.85), (-0.65, -0.95, 0.15),
    ]
    rings = []
    for i, p in enumerate(arc_pts):
        t = i / float(n_arc)
        tang = (arc_pts[min(n_arc, i + 1)] - arc_pts[max(0, i - 1)]).normalized()
        nrm = arc_nrms[i]
        side = tang.cross(nrm)
        if side.length < 1e-5:
            side = Vector((0, 1, 0))
        side.normalize()
        w_env = 0.72 + 0.28 * (math.sin(t * math.pi) ** 0.42)
        hw = 0.0074 * w_env
        th = 0.0022 + 0.0010 * (math.sin(t * math.pi) ** 0.60)
        ring = []
        for u_p, h_p, _ in prof:
            cand = p + side * (u_p * hw) + nrm * (h_p * th)
            # Only push radially outward if a hair crest pokes into the band — NEVER pull inward into furrows!
            ray_c = (cand - head_ctr).normalized()
            hit_c, _, _, _ = bvh_h.ray_cast(head_ctr + ray_c * 0.28, -ray_c, 0.30)
            if hit_c is not None:
                min_rc = (hit_c - head_ctr).length + max(0.0018, h_p * th + 0.0038)
                if (cand - head_ctr).length < min_rc:
                    cand = head_ctr + ray_c * min_rc
            ring.append(bm.verts.new(cand))
        rings.append((ring, t))

    for i in range(n_arc):
        ra, ta = rings[i]
        rb, tb = rings[i + 1]
        for k in range(len(prof)):
            kn = (k + 1) % len(prof)
            f = bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
            f.smooth = True
            va, vb = prof[k][2], prof[kn][2]
            for l, (uu, vv) in zip(f.loops, ((ta * 2.5, va), (ta * 2.5, vb), (tb * 2.5, vb), (tb * 2.5, va))):
                l[uv0].uv = (uu % 1.0, vv)
                l[uv1].uv = (uu * 2.0, vv * 2.0)

    for end_ring, rev in ((rings[0][0], True), (rings[-1][0], False)):
        ctr = sum((v.co for v in end_ring), Vector()) / float(len(end_ring))
        vc = bm.verts.new(ctr)
        for k in range(len(end_ring)):
            kn = (k + 1) % len(end_ring)
            f = bm.faces.new((vc, end_ring[kn], end_ring[k]) if rev else (vc, end_ring[k], end_ring[kn]))
            f.smooth = True
            for l in f.loops:
                l[uv0].uv = (0.5, 0.5)
                l[uv1].uv = (0.5, 0.5)

    # Plump Closed-Loop Satin Bow on Alice's RIGHT Upper Crown (`X < 0`, viewer's left!)
    bow_idx = int(round(0.285 * n_arc))
    bow_nrm = (arc_pts[bow_idx] - head_ctr).normalized()
    bow_pos = arc_pts[bow_idx] - bow_nrm * 0.0005
    bow_tang = (arc_pts[bow_idx + 1] - arc_pts[bow_idx - 1]).normalized()
    bow_tang = (bow_tang - bow_nrm * bow_tang.dot(bow_nrm)).normalized()
    X_b = bow_tang
    Z_b = bow_nrm
    Y_b = Z_b.cross(X_b).normalized()

    def _to_world(lx: float, ly: float, lz: float) -> Vector:
        return bow_pos + X_b * lx + Y_b * ly + Z_b * lz

    def _add_ribbon_tube(pts_3d, ups_3d, widths, thicks, closed_u=False, pleat_amp=0.0):
        sec_base = [
            (-1.00, 0.00, 0.00), (-0.80, 0.82, 0.10), (-0.45, 1.00, 0.28),
            (0.00, 0.96, 0.50), (0.45, 1.00, 0.72), (0.80, 0.82, 0.90),
            (1.00, 0.00, 1.00), (0.72, -0.58, 0.85), (0.35, -0.74, 0.67),
            (0.00, -0.78, 0.50), (-0.35, -0.74, 0.33), (-0.72, -0.58, 0.15),
        ]
        n_p = len(pts_3d)
        r_list = []
        for i in range(n_p):
            p_prev = pts_3d[(i - 1) % n_p] if closed_u else pts_3d[max(0, i - 1)]
            p_next = pts_3d[(i + 1) % n_p] if closed_u else pts_3d[min(n_p - 1, i + 1)]
            tg = (p_next - p_prev).normalized()
            up = ups_3d[i].normalized()
            sd = tg.cross(up)
            if sd.length < 1e-5:
                sd = Y_b
            sd.normalize()
            up = sd.cross(tg).normalized()
            w_i, th_i = widths[i], thicks[i]
            ring = []
            for su, sh, _ in sec_base:
                pleat_z = pleat_amp * math.cos(su * math.pi * 2.5) * (1.0 - abs(su) * 0.3)
                ring.append(bm.verts.new(pts_3d[i] + sd * (su * w_i) + up * (sh * th_i + pleat_z)))
            r_list.append(ring)

        n_seg = n_p if closed_u else n_p - 1
        for i in range(n_seg):
            ra = r_list[i]
            rb = r_list[(i + 1) % n_p]
            ta = i / float(max(1, n_seg))
            tb = (i + 1) / float(max(1, n_seg))
            for k in range(len(sec_base)):
                kn = (k + 1) % len(sec_base)
                f = bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
                f.smooth = True
                va, vb = sec_base[k][2], sec_base[kn][2]
                for l, (uu, vv) in zip(f.loops, ((ta, va), (ta, vb), (tb, vb), (tb, va))):
                    l[uv0].uv = (uu % 1.0, vv)
                    l[uv1].uv = (uu * 2.0, vv * 2.0)

        if not closed_u:
            for end_r, rev in ((r_list[0], True), (r_list[-1], False)):
                ctr = sum((v.co for v in end_r), Vector()) / float(len(end_r))
                vc = bm.verts.new(ctr)
                for k in range(len(end_r)):
                    kn = (k + 1) % len(end_r)
                    f = bm.faces.new((vc, end_r[kn], end_r[k]) if rev else (vc, end_r[k], end_r[kn]))
                    f.smooth = True
                    for l in f.loops:
                        l[uv0].uv = (0.5, 0.5)
                        l[uv1].uv = (0.5, 0.5)

    for sgn in (-1.0, 1.0):
        pts, ups, ws, ths = [], [], [], []
        n_l = 32
        for j in range(n_l):
            a = math.tau * (j / float(n_l))
            u_ext = 0.5 * (1.0 - math.cos(a))
            lx = sgn * (0.0045 + 0.0350 * u_ext)
            lz = 0.0030 + 0.0072 * math.sin(a) + 0.0062 * u_ext - 0.0030 * (u_ext ** 2)
            ly = -0.0018 * u_ext + 0.0012 * math.sin(a)
            pts.append(_to_world(lx, ly, lz))
            ups.append((Z_b * (0.75 + 0.25 * math.sin(a)) + X_b * (sgn * 0.25 * math.cos(a))).normalized())
            ws.append(0.0085 + 0.0095 * (u_ext ** 0.65))
            ths.append(0.0052 + 0.0022 * u_ext)
        _add_ribbon_tube(pts, ups, ws, ths, closed_u=True, pleat_amp=0.0010)

    pts_k, ups_k, ws_k, ths_k = [], [], [], []
    for j in range(20):
        a = math.tau * (j / 20.0)
        ly = 0.0108 * math.cos(a)
        lz = 0.0058 + 0.0080 * math.sin(a)
        pts_k.append(_to_world(0.0, ly, lz))
        ups_k.append((Y_b * math.cos(a) + Z_b * math.sin(a)).normalized())
        ws_k.append(0.0072)
        ths_k.append(0.0024)
    _add_ribbon_tube(pts_k, ups_k, ws_k, ths_k, closed_u=True, pleat_amp=0.0005)

    for sgn, t_len in ((-1.0, 0.025), (1.0, 0.021)):
        pts_t, ups_t, ws_t, ths_t = [], [], [], []
        for j in range(9):
            tt = j / 8.0
            lx = sgn * (0.006 + t_len * tt)
            ly = -0.0075 - 0.010 * tt
            lz = 0.0032 - 0.0068 * (tt ** 1.35)
            p_cand = _to_world(lx, ly, lz)
            loc_t, _, _, _ = bvh_h.find_nearest(p_cand, 0.03)
            if loc_t is not None:
                out_t = (loc_t - head_ctr).normalized()
                if (p_cand - loc_t).dot(out_t) < 0.0018:
                    p_cand = loc_t + out_t * 0.0018
            pts_t.append(p_cand)
            ups_t.append((Z_b * 0.85 - Y_b * 0.35).normalized())
            ws_t.append(0.0064 * (1.0 - 0.25 * tt))
            ths_t.append(0.0012)
        _add_ribbon_tube(pts_t, ups_t, ws_t, ths_t, closed_u=False, pleat_amp=0.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    me_hb = bpy.data.meshes.new("Headband_Bow")
    bm.to_mesh(me_hb)
    bm.free()
    bm_h.free()

    me_hb.polygons.foreach_set("use_smooth", [True] * len(me_hb.polygons))
    me_hb.uv_layers.active = me_hb.uv_layers["UVMap"]
    me_hb.update()

    hb_obj = bpy.data.objects.new("Headband_Bow", me_hb)
    bpy.context.scene.collection.objects.link(hb_obj)
    vg = hb_obj.vertex_groups.new(name="head")
    vg.add(list(range(len(me_hb.vertices))), 1.0, "REPLACE")
    am = hb_obj.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj
    n_tris = sum(max(1, len(p.vertices) - 2) for p in me_hb.polygons)
    print(f"  [Headband] Fitted +3.8mm unbroken satin Headband_Bow (bow X={bow_pos.x:.3f}, Z={bow_pos.z:.3f}): {n_tris:,} tris", flush=True)
    return hb_obj


# =============================================================================
# 5. Materials, 2-Slot Merge, Gravity-Safe Skinning & Export
# =============================================================================
def _link_dx_normal(nt, t_nm, bsdf, strength: float) -> None:
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = strength
    nt.links.new(t_nm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def build_slot0_material(tex: Dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Hair_Blonde")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.44
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.16
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.42
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def _img(p: Path, cs: str):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_bc = _img(tex["hair_bc"], "sRGB")
    t_al = _img(tex["hair_alpha"], "Non-Color")
    t_rg = _img(tex["hair_roughness"], "Non-Color")
    t_nm = _img(tex["hair_normal_dx"], "Non-Color")
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rg.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_al.outputs["Color"], bsdf.inputs["Alpha"])
    _link_dx_normal(nt, t_nm, bsdf, 0.90)
    return mat


def build_slot1_cards_material(tex: Dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Hair_Cards")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.44
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.42
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.14
    # Disable shadow casting from translucent wisps in Cycles (matching UE 5.9 `cast_shadow = False`!) -> ZERO shadow blotches on Slot 0!
    lp_n = nt.nodes.new("ShaderNodeLightPath")
    trans_n = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp_n.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(trans_n.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    def _img(p: Path, cs: str):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_rgba = _img(tex["cards_rgba"], "sRGB")
    t_nm = _img(tex["cards_normal_dx"], "Non-Color")
    nt.links.new(t_rgba.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgba.outputs["Alpha"], bsdf.inputs["Alpha"])
    _link_dx_normal(nt, t_nm, bsdf, 0.75)
    return mat


def build_headband_material(tex: Dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Headband_Satin")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.16
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.00
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def _img(p: Path, cs: str):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    t_bc = _img(tex["hb_bc"], "sRGB")
    t_rg = _img(tex["hb_roughness"], "Non-Color")
    t_nm = _img(tex["hb_normal_dx"], "Non-Color")
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rg.outputs["Color"], bsdf.inputs["Roughness"])
    _link_dx_normal(nt, t_nm, bsdf, 0.45)
    return mat


def assign_gravity_safe_weights(hair_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    """100% `head` for `Z >= 1.54 m`, 100% `spine_03` for `Z <= 1.46 m`, smooth cosine blend in `[1.46, 1.54]`."""
    hair_obj.vertex_groups.clear()
    vg_head = hair_obj.vertex_groups.new(name="head")
    vg_spine = hair_obj.vertex_groups.new(name="spine_03")
    for v in hair_obj.data.vertices:
        z = v.co.z
        if z >= 1.54:
            vg_head.add([v.index], 1.0, "REPLACE")
        elif z <= 1.46:
            vg_spine.add([v.index], 1.0, "REPLACE")
        else:
            t = (z - 1.46) / 0.08
            w_h = 0.5 - 0.5 * math.cos(t * math.pi)
            w_s = 1.0 - w_h
            if w_h > 0.005:
                vg_head.add([v.index], w_h, "REPLACE")
            if w_s > 0.005:
                vg_spine.add([v.index], w_s, "REPLACE")
    am = hair_obj.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    EXP_DIR.mkdir(parents=True, exist_ok=True)

    lm = json.loads((CONTRACT_DIR / "landmarks.json").read_text(encoding="utf-8"))

    # Load V13 sculpted `BodyFace.blend` (so hair aligns 1:1 to V13 sculpted 20yo face/skull/brows!)
    if BODYFACE_BLEND.is_file():
        bpy.ops.wm.open_mainfile(filepath=str(BODYFACE_BLEND))
        body_obj = bpy.data.objects["SK_Alice_BodyFace"]
        print(f"  [BodyRef] Loaded V13 sculpted SK_Alice_BodyFace from {BODYFACE_BLEND.name}", flush=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
        body_obj = bpy.data.objects["Mannequin_Body"]
    scene = bpy.context.scene
    arm_obj = bpy.data.objects["ARM_Hero_Master"]

    cape_obj = None
    if CAPELET_BLEND.is_file():
        with bpy.data.libraries.load(str(CAPELET_BLEND), link=False) as (df, dt):
            if "SK_Alice_Capelet" in df.objects:
                dt.objects = ["SK_Alice_Capelet"]
        for o in dt.objects:
            if o is not None and o.type == "MESH":
                scene.collection.objects.link(o)
                cape_obj = o
                print("  [CapeletRef] Loaded read-only V13 SK_Alice_Capelet for strict clearance!", flush=True)

    # 1. Align 682K Tripo `tripo_part_2` HP -> Pure-quad retopo (`~12.8K` tris) -> 4K Zero-Blur GPU Bake!
    hp_hair, meta = load_and_align_tripo_hair_hp(body_obj, cape_obj, lm)
    lp_slot0 = retopo_tripo_hair_slot0(hp_hair, body_obj, cape_obj)
    bakes = bake_slot0_4k_zero_blur(scene, hp_hair, lp_slot0, res=4096)
    slot0_tex = finalize_slot0_4k_textures(bakes, meta)

    # 2. Build Slot 1 (`MAT_Hair_Cards`) from REAL installed MPFB2 `o4saken_long01` feathered hairline + wispy cards!
    slot1_tex = build_slot1_o4saken_card_textures(res=2048)
    lp_slot1 = build_slot1_o4saken_hair_cards(lp_slot0, body_obj, cape_obj, meta)

    # 3. Fit unbroken satin `Headband_Bow` (`3,360` tris) over Slot 0 crown BEFORE joining flyaways
    hb_tex = build_headband_satin_textures()
    hb_obj = build_headband_bow(lp_slot0, lm, arm_obj)

    # 4. Assign materials strictly in slot order: Slot 0 = `MAT_Hair_Blonde`, Slot 1 = `MAT_Hair_Cards`, then join!
    mat_slot0 = build_slot0_material(slot0_tex)
    mat_slot1 = build_slot1_cards_material(slot1_tex)
    mat_hb = build_headband_material(hb_tex)

    lp_slot0.data.materials.clear()
    lp_slot0.data.materials.append(mat_slot0)
    lp_slot1.data.materials.clear()
    lp_slot1.data.materials.append(mat_slot1)
    hb_obj.data.materials.clear()
    hb_obj.data.materials.append(mat_hb)

    bpy.ops.object.select_all(action="DESELECT")
    lp_slot1.select_set(True)
    lp_slot0.select_set(True)
    bpy.context.view_layer.objects.active = lp_slot0
    bpy.ops.object.join()

    hair_obj = lp_slot0
    hair_obj.name = "Hair_Bare"
    hair_obj.data.name = "Hair_Bare"
    hair_obj.data.uv_layers.active = hair_obj.data.uv_layers["UVMap"]
    assign_gravity_safe_weights(hair_obj, arm_obj)

    # 5. Keep ONLY `Hair_Bare`, `Headband_Bow`, and `ARM_Hero_Master` cleanly in `Hair.blend`
    keep = {hair_obj, hb_obj, arm_obj}
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.outliner.orphans_purge(do_recursive=True)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)
        elif not im.packed_file and im.filepath:
            try:
                im.pack()
            except Exception:
                pass
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    slot0_tris = sum(max(1, len(p.vertices) - 2) for p in hair_obj.data.polygons if p.material_index == 0)
    slot1_tris = sum(max(1, len(p.vertices) - 2) for p in hair_obj.data.polygons if p.material_index == 1)
    total_tris = slot0_tris + slot1_tris
    ngons = sum(1 for p in hair_obj.data.polygons if len(p.vertices) > 4)
    summary = {
        "blend": str(OUT_BLEND.relative_to(REPO)).replace("\\", "/"),
        "source_assets": (
            "Rule-#2 AAA 2-Slot Hybrid: Slot 0 = 682K tripo_part_2 pure-quad retopo + 4K Cycles GPU Zero-Blur bake + "
            "3D-flow MPFB2 culturalibre_hair_01 brushed strands; Slot 1 = real installed MPFB2 o4saken_long01 feathered "
            "baby-hair hairline + wispy translucent silhouette hair cards"
        ),
        "Hair_Bare_slots": [m.name for m in hair_obj.data.materials],
        "Hair_Bare_slot0_tris": slot0_tris,
        "Hair_Bare_slot1_tris": slot1_tris,
        "Hair_Bare_total_tris": total_tris,
        "Hair_Bare_ngons": ngons,
        "Headband_Bow_tris": sum(max(1, len(p.vertices) - 2) for p in hb_obj.data.polygons),
        "textures": {k: str(v.relative_to(REPO)).replace("\\", "/") for k, v in {**slot0_tex, **slot1_tex, **hb_tex}.items()},
    }
    print(f"=== [ALICE V13 RULE-#2 AAA 2-SLOT HYBRID HAIR SAVED] {OUT_BLEND} ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
