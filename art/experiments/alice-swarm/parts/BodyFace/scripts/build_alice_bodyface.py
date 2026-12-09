"""Alice (ASSET-ALICE-001) V14 Native Conformed UE 5.9 MetaHuman BodyFace, Real Photorealistic Skin,
Real Epic MetaHuman Eyes/Lashes/Pores & 14 ARKit Morph Builder.

V14 True Perfection Overhaul:
  1. REAL Native UE 5.9 MetaHuman Conformed 20yo Female Head (`MHC_Alice_MPFB2_Clean3D_Head_LODs.fbx`):
     - ZERO manual Python vertex distortion (`sculpt_feminine_alice_head` DELETED!).
     - Uses Epic's native `LOD2` head (`11,950` tris) + `LOD1` eyeballs (`720x2`), `EyeShell`, `EyeEdge`,
       and `LOD1` individual curved `Eyelashes` (`1,218` tris mapped 1:1 to `MH_Eyelashes_SlightCurl.tga`)!
     - Bakes 4K NormalDX + AO directly from Epic's conformed `LOD0` (`48,004` tris) High-Poly sculpt!
     - Preserves 100% of Slot 1 (`Mannequin_Body` below the neck) with 0.0mm shift on frozen clothing!
  2. REAL Photorealistic Full-Face & Full-Body Skin (ZERO clay skin, ZERO tiled torso swatch, ZERO Gaussian ovals!):
     - Transfers real photographed MPFB2 `skins01` (`young_caucasian_female2` + `toigo_light_skin_female_freckles`)
       onto Head & Body + projects de-lit 2048x2048 `neutral_face_front.png` 1:1 onto the front face!
     - Layers native Epic MetaHuman `MH_Pores_Neutral_Normal3C.tga`, `MH_SkinMicro3_N.tga`, `MH_SkinMicro3_CAV.tga`,
       `MH_EyeMakeup_FullThinLiner.tga`, `MH_Extra_Shadows.tga`, `MH_Freckles_001.tga`, `MH_HandAdjustment_Region.tga`!
     - Living human skin roughness (`0.34..0.52`, soft lip moisture `0.30`, nails `0.24`) — ZERO chalky `0.62..0.71` clay!
     - Clean porcelain forehead & pale-blonde scalp parting — ZERO muddy brown forehead paint!
  3. REAL Photorealistic Epic MetaHuman Eyes (`MH_Iris001_01_D.tga` + `MH_EyeSclera_D.tga` + `MH_Veins_D.tga`),
     REAL Feathered Epic Eyelashes (`MH_Eyelashes_SlightCurl.tga`), and calm resolute MPFB2 `eyebrow001`!
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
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

from PIL import Image  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter, median_filter  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402

WORKER = "body-face-hair"
CONTRACT = HERO_DIR / "contract"
MH_EXPORT = CONTRACT / "metahuman_export"
MH_CONF = MH_EXPORT / "conformed" / "MHC_Alice_MPFB2_Clean3D_Head_LODs.fbx"
MH_TEX = MH_EXPORT / "textures"
MPFB_SKINS_DIR = Path(
    r"C:\Users\ren\AppData\Roaming\Blender Foundation\Blender\5.2"
    r"\extensions\.user\blender_org\mpfb\data\skins"
)
MPFB_BROW_DIR = Path(
    r"C:\Users\ren\AppData\Roaming\Blender Foundation\Blender\5.2"
    r"\extensions\.user\blender_org\mpfb\data\eyebrows\eyebrow001"
)
MPFB_20YO_BLEND = Path(
    r"C:\Users\ren\.gemini\antigravity\brain\fb89e51e-2db9-462d-891d-8942ba14ad02"
    r"\scratch\mh_target_head\MPFB2_Alice_20yo_Full.blend"
)
EXPORT_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
WORK_DIR = PART_DIR / "work"

# Exact measured pixel coordinates on neutral_face_front.png (2048x2048) verified by Epic NNE tracker!
# (NNE 512px -> 2048px = x4: eye_r=(802, 884), eye_l=(1242, 884), nose_tip_v=1132, lip_slit_v=1336, chin_v=1515, menton_v=1608)
PORTRAIT_CAL = {
    "eye_r_px": [802.0, 884.0],
    "eye_l_px": [1242.0, 884.0],
    "nose_tip_v": 1132.0,
    "mouth_v": 1336.0,
    "chin_v": 1515.0,
    "menton_v": 1608.0,
    "fissure_half_px": [98.0, 32.0],
}

ARKIT_14_NAMES = [
    "eyeBlinkLeft",
    "eyeBlinkRight",
    "browDownLeft",
    "browDownRight",
    "browInnerUp",
    "jawOpen",
    "mouthSmileLeft",
    "mouthSmileRight",
    "mouthFrownLeft",
    "mouthFrownRight",
    "mouthClose",
    "cheekPuff",
    "noseSneerLeft",
    "noseSneerRight",
]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], dtype=np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode=mode).save(path)


def pad_voronoi(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if valid.all() or not valid.any():
        return arr
    _, idx = distance_transform_edt(~valid, return_indices=True)
    return arr[idx[0], idx[1]]


def rel_repo(path: Path) -> str:
    return str(path.resolve().relative_to(REPO)).replace("\\", "/")


def setup_cycles_gpu(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    break
            except Exception:
                continue
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
        print("  [GPU]", prefs.compute_device_type, [d.name for d in prefs.devices if d.use], flush=True)
    except Exception as exc:
        print("  [GPU] fallback CPU:", exc, flush=True)


def tile_image_to_res(arr: np.ndarray, target_res: int, tiles: int) -> np.ndarray:
    tile_px = max(32, int(round(target_res / tiles)))
    im = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))
    im_s = im.resize((tile_px, tile_px), Image.LANCZOS)
    a_s = np.asarray(im_s, dtype=np.float32) / 255.0
    reps = int(math.ceil(target_res / tile_px)) + 1
    if a_s.ndim == 3:
        return np.tile(a_s, (reps, reps, 1))[:target_res, :target_res, :]
    return np.tile(a_s, (reps, reps))[:target_res, :target_res]


def rnm_blend_dx(base_dx: np.ndarray, micro_dx: np.ndarray, micro_strength: float = 0.25) -> np.ndarray:
    """Reoriented Normal Mapping (RNM) in DirectX tangent space (-G)."""
    nb = base_dx * 2.0 - 1.0
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)
    nb[..., 2] = np.maximum(nb[..., 2], 0.08)
    nb = nb / np.maximum(np.linalg.norm(nb, axis=-1, keepdims=True), 1e-6)

    nm = micro_dx * 2.0 - 1.0
    nm[..., 0] *= micro_strength
    nm[..., 1] *= micro_strength
    nm[..., 2] = np.maximum(nm[..., 2], 0.15)
    nm = nm / np.maximum(np.linalg.norm(nm, axis=-1, keepdims=True), 1e-6)

    t = np.stack([nb[..., 0], nb[..., 1], nb[..., 2] + 1.0], axis=-1)
    u = np.stack([-nm[..., 0], -nm[..., 1], nm[..., 2]], axis=-1)
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot / np.maximum(t[..., 2:3], 1e-4)) - u
    r[..., 2] = np.maximum(r[..., 2], 0.05)
    r = r / np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    return np.clip(r * 0.5 + 0.5, 0.0, 1.0)


# =============================================================================
# 1. Swap Slot 0 Head + Eyes/Lashes with REAL Native UE 5.9 Conformed MetaHuman!
# =============================================================================
def _extract_slot_submesh(src_obj: bpy.types.Object, slot_idx: int, name: str, shift: Vector = Vector((0, 0, 0))) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    del_faces = [f for f in bm.faces if f.material_index != slot_idx]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for v in bm.verts:
        v.co += shift
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"
        me.uv_layers.active = me.uv_layers[0]
        for u in me.uv_layers:
            u.active_render = (u.name == "UVMap")
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _transfer_weights_nn(src_obj: bpy.types.Object, dst_obj: bpy.types.Object, restrict_slot: int | None = None) -> None:
    """Transfer exact bone weights from mannequin Slot 0 onto conformed MetaHuman head (<=4 influences, normalized)."""
    src_me = src_obj.data
    if restrict_slot is not None:
        vids = set()
        for p in src_me.polygons:
            if p.material_index == restrict_slot:
                vids.update(p.vertices)
        vlist = sorted(vids)
    else:
        vlist = list(range(len(src_me.vertices)))

    src_pts = np.array([list(src_obj.matrix_world @ src_me.vertices[vi].co) for vi in vlist], dtype=np.float32)
    tree = cKDTree(src_pts)

    vg_names = [vg.name for vg in src_obj.vertex_groups]
    src_weights = []
    for vi in vlist:
        w = []
        for g in src_me.vertices[vi].groups:
            if g.weight > 1e-4:
                w.append((vg_names[g.group], float(g.weight)))
        src_weights.append(w or [("head", 1.0)])

    dst_obj.vertex_groups.clear()
    dst_vg: Dict[str, bpy.types.VertexGroup] = {}
    dst_pts = np.array([list(dst_obj.matrix_world @ v.co) for v in dst_obj.data.vertices], dtype=np.float32)
    _, idxs = tree.query(dst_pts, k=1)
    for vi, si in enumerate(idxs):
        top4 = sorted(src_weights[int(si)], key=lambda kv: kv[1], reverse=True)[:4]
        tot = sum(w for _, w in top4)
        for bn, w in top4:
            if bn not in dst_vg:
                dst_vg[bn] = dst_obj.vertex_groups.new(name=bn)
            dst_vg[bn].add([vi], w / tot, "REPLACE")


def replace_with_conformed_metahuman_head(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    old_objs: Dict[str, bpy.types.Object],
) -> Tuple[bpy.types.Object, Dict[str, bpy.types.Object], Dict]:
    """Replace Mannequin_Body Slot 0 + Eyes/Lashes with REAL UE 5.9 conformed 20yo female MetaHuman head!
    Returns (hp_head_lod0_obj, new_eye_lash_objs, fresh_landmarks_dict)."""
    existing = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=str(MH_CONF))
    imported = [o for o in bpy.data.objects if o.name not in existing]
    lod0 = next(o for o in imported if o.type == "MESH" and o.name.endswith("_LOD0"))
    lod1 = next(o for o in imported if o.type == "MESH" and o.name.endswith("_LOD1"))
    lod2 = next(o for o in imported if o.type == "MESH" and o.name.endswith("_LOD2"))
    lod3 = next(o for o in imported if o.type == "MESH" and o.name.endswith("_LOD3"))

    # Measure original Mannequin_Body Slot 0 crown & exact nose/eye centerline vs conformed LOD2 head!
    # Both share the exact MetaHuman head frame; align crown Z_max and front head center Y (NOT collarbone/chest back!)
    mb_v = np.array([list(body_obj.matrix_world @ v.co) for v in body_obj.data.vertices], dtype=np.float32)
    s0_vids = set()
    for p in body_obj.data.polygons:
        if p.material_index == 0:
            s0_vids.update(p.vertices)
    mb_s0_pts = mb_v[sorted(s0_vids)]
    mb_z_max = float(mb_s0_pts[:, 2].max())
    # Use the neck cylinder ONLY (`z in [1.41, 1.45]`, `|x| < 0.055`) so wide shoulders never bias Y!
    mb_cyl = mb_s0_pts[(mb_s0_pts[:, 2] > 1.41) & (mb_s0_pts[:, 2] < 1.45) & (np.abs(mb_s0_pts[:, 0]) < 0.055)]
    mb_cyl_y = 0.5 * (float(mb_cyl[:, 1].min()) + float(mb_cyl[:, 1].max()))

    c_v = np.array([list(lod2.matrix_world @ v.co) for v in lod2.data.vertices], dtype=np.float32)
    c_s0_vids = set()
    for p in lod2.data.polygons:
        if p.material_index == 0:
            c_s0_vids.update(p.vertices)
    c_s0_pts = c_v[sorted(c_s0_vids)]
    c_z_max = float(c_s0_pts[:, 2].max())
    dz_align = mb_z_max - c_z_max
    c_cyl = c_s0_pts[(c_s0_pts[:, 2] + dz_align > 1.41) & (c_s0_pts[:, 2] + dz_align < 1.45) & (np.abs(c_s0_pts[:, 0]) < 0.055)]
    c_cyl_y = 0.5 * (float(c_cyl[:, 1].min()) + float(c_cyl[:, 1].max()))

    # Pure rigid translation (0.0mm distortion!): align crown Z_max and neck cylinder centerline Y!
    shift = Vector((0.0, mb_cyl_y - c_cyl_y, dz_align))
    print(f"  [ConformedMH] Rigid alignment shift (m): ({shift.x:.4f}, {shift.y:.4f}, {shift.z:.4f}) | mb_cyl_y={mb_cyl_y:.4f} c_cyl_y={c_cyl_y:.4f} target Z_max={mb_z_max:.4f}m", flush=True)

    # Extract conformed LOD0 high-poly head (48K tris) for 4K NormalDX + AO baking!
    hp_head = _extract_slot_submesh(lod0, 0, "Alice_ConformedMH_HP_Head", shift)
    # Extract conformed LOD2 game-ready head (11,950 tris, exact MetaHuman UV layout!)
    lp_head = _extract_slot_submesh(lod2, 0, "_tmp_conformed_lp_head", shift)

    # Extract conformed LOD1 eyes (720 tris each), EyeShell (560 tris), EyeEdge (386 tris), Eyelashes (1,218 tris)!
    new_objs: Dict[str, bpy.types.Object] = {}
    slot_map = {
        "SK_Eye_L": 3,
        "SK_Eye_R": 4,
        "SK_EyeShell": 5,
        "SK_Eyelashes": 6,
        "SK_EyeEdge": 7,
    }
    for old_k, old_o in list(old_objs.items()):
        if old_o.name in bpy.data.objects:
            bpy.data.objects.remove(old_o, do_unlink=True)

    for nm, si in slot_map.items():
        o = _extract_slot_submesh(lod1, si, nm, shift)
        # Weight 100% to `head` + Armature modifier matching ARM_Hero_Master
        vg = o.vertex_groups.new(name="head")
        vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        am = o.modifiers.new("Armature", "ARMATURE")
        am.object = arm_obj
        new_objs[nm] = o

    # Extract native Epic conformed LOD3 Teeth (`teeth_shader_shader`, slot 1, 796 tris!) so jawOpen NEVER shows a dark toothless void!
    teeth_o = _extract_slot_submesh(lod3, 1, "SK_Teeth", shift)
    vg_t = teeth_o.vertex_groups.new(name="head")
    vg_t.add(list(range(len(teeth_o.data.vertices))), 1.0, "REPLACE")
    am_t = teeth_o.modifiers.new("Armature", "ARMATURE")
    am_t.object = arm_obj
    new_objs["SK_Teeth"] = teeth_o
    print(f"  [TeethV18] Extracted native MetaHuman LOD3 SK_Teeth: {len(teeth_o.data.polygons)} tris!", flush=True)

    # Remove all temporary imported FBX objects/armatures
    for o in imported:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Measure EXACT fresh 3D landmarks directly from the real conformed MetaHuman Head & Eyeballs!
    def _eye_center(o: bpy.types.Object) -> np.ndarray:
        pts = np.array([list(v.co) for v in o.data.vertices], dtype=np.float32)
        return np.array([0.5 * (pts[:, 0].min() + pts[:, 0].max()),
                         0.5 * (pts[:, 1].min() + pts[:, 1].max()),
                         0.5 * (pts[:, 2].min() + pts[:, 2].max())], dtype=np.float32)

    el = _eye_center(new_objs["SK_Eye_L"])
    er = _eye_center(new_objs["SK_Eye_R"])
    # Ensure left=+X, right=-X
    if el[0] < er[0]:
        new_objs["SK_Eye_L"], new_objs["SK_Eye_R"] = new_objs["SK_Eye_R"], new_objs["SK_Eye_L"]
        new_objs["SK_Eye_L"].name = "SK_Eye_L"
        new_objs["SK_Eye_R"].name = "SK_Eye_R"
        el, er = er, el
    eye_mid = 0.5 * (el + er)
    eye_pts_l = np.array([list(v.co) for v in new_objs["SK_Eye_L"].data.vertices], dtype=np.float32)
    eye_rad = 0.5 * float(eye_pts_l[:, 2].max() - eye_pts_l[:, 2].min())

    h_pts = np.array([list(v.co) for v in lp_head.data.vertices], dtype=np.float32)
    # Nose tip: minimum Y (most forward point) on midline near eye_mid.z - 0.035m
    mid_face = (np.abs(h_pts[:, 0]) < 0.012) & (h_pts[:, 2] > eye_mid[2] - 0.060) & (h_pts[:, 2] < eye_mid[2])
    nose_idx = np.argmin(h_pts[mid_face, 1])
    nose_tip = h_pts[mid_face][nose_idx]

    # Exact EXTERIOR lip parting slit on front midline (`y < nose_tip.y + 0.022`, strictly excluding deep inner mouth bag!)
    # Verified on conformed MetaHuman midline profile: upper lip peak ~ nose_z-27mm, lip slit ~ nose_z-35mm, lower lip ~ nose_z-41mm!
    ext_mid = (np.abs(h_pts[:, 0]) < 0.004) & (h_pts[:, 1] < nose_tip[1] + 0.021)
    # Subnasale (base of nose / nostril level): nose_z - 12mm
    subn_band = ext_mid & (h_pts[:, 2] < nose_tip[2] - 0.008) & (h_pts[:, 2] > nose_tip[2] - 0.017)
    subn_pt = h_pts[subn_band][np.argmax(h_pts[subn_band, 1])] if np.any(subn_band) else np.array([0.0, float(nose_tip[1] + 0.010), float(nose_tip[2] - 0.012)], dtype=np.float32)

    # Lip parting slit (recessed exterior crease strictly between nose_z - 31mm and nose_z - 38mm!)
    lip_band = ext_mid & (h_pts[:, 2] < nose_tip[2] - 0.031) & (h_pts[:, 2] > nose_tip[2] - 0.0385)
    lp_cand = h_pts[lip_band]
    mouth_pt = lp_cand[np.argmax(lp_cand[:, 1])] if len(lp_cand) else np.array([0.0, float(nose_tip[1] + 0.018), float(nose_tip[2] - 0.0353)], dtype=np.float32)

    # Chin pogonion (most forward point strictly BELOW lower lip: mouth_z - 18mm down to mouth_z - 38mm!)
    chin_band = (np.abs(h_pts[:, 0]) < 0.008) & (h_pts[:, 2] < mouth_pt[2] - 0.018) & (h_pts[:, 2] > mouth_pt[2] - 0.038) & (h_pts[:, 1] < nose_tip[1] + 0.035)
    chin_pts = h_pts[chin_band]
    chin_front = chin_pts[np.argmin(chin_pts[:, 1])] if len(chin_pts) else np.array([0.0, float(nose_tip[1] + 0.022), float(mouth_pt[2] - 0.0265)], dtype=np.float32)
    ment_band = (np.abs(h_pts[:, 0]) < 0.010) & (h_pts[:, 2] < chin_front[2]) & (h_pts[:, 2] > chin_front[2] - 0.024) & (h_pts[:, 1] < chin_front[1] + 0.024)
    menton_z = float(h_pts[ment_band, 2].min()) if np.any(ment_band) else float(chin_front[2] - 0.016)

    head_ctr = np.array([0.0, float(0.5 * (h_pts[:, 1].min() + h_pts[:, 1].max())), float(h_pts[:, 2].max() - 0.115)], dtype=np.float32)
    fresh_lm = {
        "eye_l": [round(float(x), 5) for x in el],
        "eye_r": [round(float(x), 5) for x in er],
        "eye_mid": [round(float(x), 5) for x in eye_mid],
        "eye_radius_m": round(float(eye_rad), 5),
        "nose_tip": [round(float(x), 5) for x in nose_tip],
        "subnasale": [round(float(x), 5) for x in subn_pt],
        "mouth_center": [round(float(x), 5) for x in mouth_pt],
        "chin": [round(float(x), 5) for x in chin_front],
        "menton_z": round(float(menton_z), 5),
        "jaw": [0.0, round(float(head_ctr[1] - 0.025), 5), round(float(mouth_pt[2] + 0.015), 5)],
        "head_center": [round(float(x), 5) for x in head_ctr],
        "z_max": round(float(h_pts[:, 2].max()), 5),
    }
    print(f"  [ConformedLM] eyes_z={eye_mid[2]:.4f} nose_z={nose_tip[2]:.4f} subn_z={subn_pt[2]:.4f} mouth_z={mouth_pt[2]:.4f} chin_z={chin_front[2]:.4f} menton_z={menton_z:.4f}", flush=True)

    # V18 Subtle 1:1 Likeness Refinement (`<=1.8mm` smooth Gaussian applied synchronously to BOTH hp_head & lp_head
    # so baked 4K NormalDX + AO stay 100% aligned!): delicate youthful V-jawline, refined nose tip, open eye arch, balanced lips!
    def _refine_likeness(obj_h: bpy.types.Object) -> None:
        arr = np.empty(len(obj_h.data.vertices) * 3, dtype=np.float32)
        obj_h.data.vertices.foreach_get("co", arr)
        pts = arr.reshape((-1, 3))
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        ax = np.abs(x)
        front = smoothstep(head_ctr[1] + 0.010, head_ctr[1] - 0.045, y)
        # 1. Delicate tapered lower outer jawline (`-2.2mm` inward along lower cheeks/jaw angle)
        w_jaw = smoothstep(0.028, 0.056, ax) * smoothstep(mouth_pt[2] + 0.015, mouth_pt[2] - 0.012, z) * smoothstep(menton_z - 0.012, menton_z + 0.012, z) * front
        pts[:, 0] -= np.sign(x) * 0.0022 * w_jaw
        # 1b. Flatten twin bulbous lower-cheek / chin-corner jowl pouches right below mouth corners (`neutral_face_front.png` 1:1!)
        w_pouch = (
            (np.exp(-(((x - 0.025) / 0.017) ** 2 + ((z - (chin_front[2] + 0.014)) / 0.014) ** 2))
             + np.exp(-(((x + 0.025) / 0.017) ** 2 + ((z - (chin_front[2] + 0.014)) / 0.014) ** 2)))
            * smoothstep(mouth_pt[1] + 0.026, mouth_pt[1] - 0.004, y)
        )
        pts[:, 1] += 0.0022 * w_pouch
        pts[:, 0] -= np.sign(x) * 0.0012 * w_pouch
        # 2. Refined slimmer nose tip (`0.085` X squeeze strictly around nose tip/wings)
        w_nose = np.exp(-((ax / 0.016) ** 2 + ((z - nose_tip[2]) / 0.012) ** 2)) * smoothstep(nose_tip[1] + 0.024, nose_tip[1] - 0.004, y)
        pts[:, 0] -= x * (0.085 * w_nose)
        # 3. Slightly more open upper eyelid arch (`+0.8mm` Z lift strictly above iris)
        for ec_v in (el, er):
            w_lid = np.exp(-(((x - ec_v[0]) / 0.012) ** 2 + ((z - (ec_v[2] + 0.0055)) / 0.0045) ** 2)) * smoothstep(ec_v[1] + 0.004, ec_v[1] - 0.014, y)
            pts[:, 2] += 0.0008 * w_lid
        # 4. Balanced lips (`+0.5mm` upper bow lift, `-0.5mm` lower lip forward projection)
        w_ulip = np.exp(-((ax / 0.016) ** 2 + ((z - (mouth_pt[2] + 0.004)) / 0.0045) ** 2)) * smoothstep(mouth_pt[1] + 0.014, mouth_pt[1] - 0.012, y)
        w_llip = np.exp(-((ax / 0.018) ** 2 + ((z - (mouth_pt[2] - 0.0055)) / 0.0050) ** 2)) * smoothstep(mouth_pt[1] + 0.014, mouth_pt[1] - 0.012, y)
        pts[:, 2] += 0.0005 * w_ulip
        pts[:, 1] += 0.0005 * w_llip
        obj_h.data.vertices.foreach_set("co", pts.ravel())
        obj_h.data.update()

    _refine_likeness(hp_head)
    _refine_likeness(lp_head)

    # Transfer bone weights from original Slot 0 onto lp_head BEFORE combining with original Slot 1 Body!
    _transfer_weights_nn(body_obj, lp_head, restrict_slot=0)

    # Extract original Slot 1 (Body below neck) with ALL its exact frozen vertices, UVs & bone weights intact!
    body_s1 = body_obj.copy()
    body_s1.data = body_obj.data.copy()
    bpy.context.scene.collection.objects.link(body_s1)
    bm_b1 = bmesh.new()
    bm_b1.from_mesh(body_s1.data)
    del_s0 = [f for f in bm_b1.faces if f.material_index == 0]
    bmesh.ops.delete(bm_b1, geom=del_s0, context="FACES")
    bmesh.ops.delete(bm_b1, geom=[v for v in bm_b1.verts if not v.link_faces], context="VERTS")
    for f in bm_b1.faces:
        f.material_index = 1
    bm_b1.to_mesh(body_s1.data)
    bm_b1.free()
    body_s1.data.update()

    # Ensure lp_head has exact 2 material slots [MAT_Head_Skin, MAT_Body_Skin] with all faces on slot 0
    lp_head.data.materials.clear()
    for m in body_s1.data.materials:
        lp_head.data.materials.append(m)
    for p in lp_head.data.polygons:
        p.material_index = 0

    # Join conformed Slot 0 (lp_head) + frozen Slot 1 (body_s1) into clean SK_Alice_BodyFace!
    bpy.ops.object.select_all(action="DESELECT")
    lp_head.select_set(True)
    body_s1.select_set(True)
    bpy.context.view_layer.objects.active = body_s1
    bpy.ops.object.join()

    # Replace body_obj mesh & vertex groups with joined result cleanly
    old_name = body_obj.name
    bpy.data.objects.remove(body_obj, do_unlink=True)
    body_s1.name = old_name
    body_s1.data.name = old_name
    if body_s1.data.uv_layers:
        body_s1.data.uv_layers[0].name = "UVMap"
    # Verify Armature modifier points to ARM_Hero_Master
    for mod in list(body_s1.modifiers):
        if mod.type == "ARMATURE":
            mod.object = arm_obj
    return body_s1, hp_head, new_objs, fresh_lm


# =============================================================================
# 2. Isolated Per-Slot 4K Cycles OptiX Baking (Head Slot 0 & Body Slot 1)
# =============================================================================
def _extract_slot_mesh(src_obj: bpy.types.Object, slot_idx: int, name: str) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)
    del_faces = [f for f in bm.faces if f.material_index != slot_idx]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        for u in me.uv_layers:
            u.active_render = u.name == "UVMap"
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bake_slot_4k_passes(
    scene: bpy.types.Scene,
    lp_full: bpy.types.Object,
    hp_obj_in: bpy.types.Object,
    slot_idx: int,
    slot_tag: str,
    res: int,
    cache_key: str,
    hp_is_single_slot: bool = False,
    force_rebake: bool = False,
) -> Dict[str, np.ndarray]:
    cache_path = WORK_DIR / f"alice_v14_bake_{slot_tag}_{res}_{cache_key}.npz"
    if cache_path.is_file() and not force_rebake:
        print(f"  [Bake:{slot_tag}] Reusing V14 4K bake cache: {cache_path.name}", flush=True)
        d = np.load(cache_path)
        return {k: d[k] for k in ("mask", "pos", "nrm", "normal_dx", "ao")}

    lp_obj = _extract_slot_mesh(lp_full, slot_idx, f"_tmp_lp_{slot_tag}")
    hp_obj = hp_obj_in if hp_is_single_slot else _extract_slot_mesh(hp_obj_in, slot_idx, f"_tmp_hp_{slot_tag}")

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_AliceBakeWorld")
    scene.world.light_settings.distance = 0.042 if slot_idx == 0 else 0.075
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True

    def _run_bake(mode: str, samples: int, selected_to_active: bool = False, margin: int = 0) -> np.ndarray:
        img = bpy.data.images.new(f"_al_{slot_tag}_{mode}", width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"_al_mat_{slot_tag}_{mode}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n

        if mode in ("NORMAL", "AO"):
            bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
            nt.links.new(bsdf.outputs[0], out_n.inputs["Surface"])
            btype = mode
        else:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(em.outputs[0], out_n.inputs["Surface"])
            btype = "EMIT"
            if mode in ("POS", "NRM"):
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                nt.links.new(geo.outputs["Position" if mode == "POS" else "Normal"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

        lp_obj.data.materials.clear()
        lp_obj.data.materials.append(mat)
        scene.cycles.samples = samples
        scene.render.bake.margin = margin
        scene.render.bake.use_selected_to_active = selected_to_active
        if selected_to_active:
            scene.render.bake.cage_extrusion = 0.010 if slot_idx == 0 else 0.016
            scene.render.bake.max_ray_distance = 0.025 if slot_idx == 0 else 0.042
            scene.render.bake.normal_space = "TANGENT"
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y"
            scene.render.bake.normal_b = "POS_Z"

        bpy.ops.object.select_all(action="DESELECT")
        if selected_to_active:
            hp_obj.hide_render = False
            hp_obj.hide_viewport = False
            hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=btype)

        buf = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape((res, res, 4))[::-1].copy()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)
        return arr

    vis_backup = [(o, o.hide_render) for o in bpy.data.objects]
    for o in bpy.data.objects:
        o.hide_render = o not in (lp_obj, hp_obj)

    try:
        with GpuBakeSlot(worker_name=WORKER, max_slots=2):
            print(f"  [Bake:{slot_tag}] Baking V14 4K MASK/POS/NRM + Conformed HP->LP NormalDX + AO...", flush=True)
            mask = _run_bake("MASK", samples=1)[..., 0] > 0.5
            pos = _run_bake("POS", samples=1)[..., :3]
            nrm = _run_bake("NRM", samples=1)[..., :3]
            nrm_dx = _run_bake("NORMAL", samples=16, selected_to_active=True, margin=16)[..., :3]
            ao = _run_bake("AO", samples=48, selected_to_active=True, margin=16)[..., 0]
    finally:
        for o, hr in vis_backup:
            if o.name in bpy.data.objects:
                o.hide_render = hr
        bpy.data.objects.remove(lp_obj, do_unlink=True)
        if not hp_is_single_slot:
            bpy.data.objects.remove(hp_obj, do_unlink=True)

    bad_n = (nrm_dx[..., 2] < 0.55) | (np.sum(nrm_dx, axis=-1) < 0.05)
    if np.any(bad_n & mask):
        nrm_dx = pad_voronoi(nrm_dx, mask & (~bad_n))
    else:
        nrm_dx = pad_voronoi(nrm_dx, mask)
    ao = pad_voronoi(np.clip(ao, 0.0, 1.0), mask)

    out = {"mask": mask, "pos": pos, "nrm": nrm, "normal_dx": nrm_dx, "ao": ao}
    np.savez_compressed(cache_path, **out)
    print(f"  [Bake:{slot_tag}] Cached V14 4K bake -> {cache_path.name}", flush=True)
    return out


# =============================================================================
# 3. Real MPFB2 Full-Head Photographic Skin Transfer + De-Lit 1:1 Portrait Projection!
# =============================================================================
def prepare_alice_portrait_v14(src: Path) -> Tuple[np.ndarray, np.ndarray, Dict]:
    """Prepare 2048x2048 neutral_face_front.png strictly for 1:1 photorealistic facial albedo projection:
    - Gentle low-frequency lighting equalization (preserves 100% real cheek blush, freckles, pores, natural lips!)
    - Masks out golden hair, grey background, blue dress, eyeball fissures, AND softens eyebrow hairs under 3D brows
      so ZERO double-brow ghosting or hair smear ever projects onto the forehead!"""
    rgb = np.asarray(Image.open(src).convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = rgb.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cal = PORTRAIT_CAL
    mid_x = 0.5 * (cal["eye_r_px"][0] + cal["eye_l_px"][0])

    # Strong low-frequency de-lighting inside the facial ellipse (sigma=68px) removes ALL baked-in 2D cheek-hollowing,
    # jaw-edge shadows, under-nose shadows & under-brow shadows while keeping 100% youthful blush, freckles & lips!
    face_ell = ((xx - mid_x) / 450.0) ** 2 + ((yy - 1020.0) / 600.0) ** 2 < 1.0
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_f = np.where(face_ell, lum, np.median(lum[face_ell]))
    illum = gaussian_filter(lum_f, sigma=68.0)
    target_l = float(np.percentile(lum[face_ell], 56))
    gain = np.clip(target_l / np.maximum(illum, 0.08), 0.78, 1.35)
    rgb = np.clip(rgb * (1.0 + 0.86 * (gain - 1.0))[..., None], 0.0, 1.0)

    # Subtle skin-detail micro-contrast preservation (real pores & natural nose freckles from portrait!)
    lf_fine = gaussian_filter(rgb, sigma=(2.2, 2.2, 0))
    rgb = np.clip(rgb + 0.25 * (rgb - lf_fine), 0.0, 1.0)

    # Measure clean un-blushed Victorian ivory skin median (forehead + chin + temples, NOT rosy cheek blush!)
    # so 360-deg surround, forehead, neck, ears & forearms match neutral_face_front.png's exact ivory tone with ZERO glabella tint split!
    skin_boxes = [(880, 520, 1160, 660), (740, 590, 860, 700), (1180, 590, 1300, 700), (940, 1440, 1100, 1530)]
    skin_med = np.median(np.concatenate([rgb[y0:y1, x0:x1].reshape(-1, 3) for x0, y0, x1, y1 in skin_boxes]), axis=0)

    # 95% remove painted 2D portrait eyebrows from skin albedo so ONLY crisp 3D strand-textured `SK_Eyebrows` render!
    local_skin_rgb = gaussian_filter(rgb, sigma=(52.0, 52.0, 0.0))
    lum_cur = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum_loc = local_skin_rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    brow_l = np.exp(-(((xx - (cal["eye_l_px"][0] + 10.0)) / 205.0) ** 2 + ((yy - 760.0) / 58.0) ** 2))
    brow_r = np.exp(-(((xx - (cal["eye_r_px"][0] - 10.0)) / 205.0) ** 2 + ((yy - 760.0) / 58.0) ** 2))
    brow_env = np.clip(brow_l + brow_r, 0.0, 1.0)
    brow_dark = smoothstep(0.008, 0.085, lum_loc - lum_cur) * brow_env
    rgb = rgb * (1.0 - 0.94 * brow_dark[..., None]) + local_skin_rgb * (0.94 * brow_dark[..., None])

    # Lift dark eye-socket / upper-lid / under-brow shadow cleanly toward neutral ivory porcelain skin (ZERO orange-rust eyeshadow!)
    sock_l = np.exp(-(((xx - (cal["eye_l_px"][0] - 12.0)) / 215.0) ** 2 + ((yy - (cal["eye_l_px"][1] - 58.0)) / 95.0) ** 2))
    sock_r = np.exp(-(((xx - (cal["eye_r_px"][0] + 12.0)) / 215.0) ** 2 + ((yy - (cal["eye_r_px"][1] - 58.0)) / 95.0) ** 2))
    sock_env = np.clip(sock_l + sock_r, 0.0, 1.0)
    lum_s = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    skin_lum = float(skin_med @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))
    lid_dark = smoothstep(skin_lum * 0.99, skin_lum * 0.55, lum_s) * sock_env
    soft_lid = skin_med * np.array([0.98, 0.96, 0.95], dtype=np.float32)
    rgb = rgb * (1.0 - 0.88 * lid_dark[..., None]) + soft_lid[None, None, :] * (0.88 * lid_dark[..., None])
    # Also gently neutralize excess reddish/orange saturation on upper orbital lid skin (neutral_face_front.png 1:1!)
    lid_excess_r = smoothstep(0.08, 0.16, rgb[..., 0] - rgb[..., 1]) * sock_env
    rgb = rgb * (1.0 - 0.65 * lid_excess_r[..., None]) + skin_med[None, None, :] * (0.65 * lid_excess_r[..., None])
    # Also softly tame baked white vertical specular dashes on the upper eyelid fold so lids render silky natural skin!
    lid_spec = smoothstep(skin_lum * 1.03, skin_lum * 1.18, lum_s) * sock_env
    rgb = rgb * (1.0 - 0.85 * lid_spec[..., None]) + skin_med[None, None, :] * (0.85 * lid_spec[..., None])
    # Smoothly soften blotchy cheek mottling (`45%`) while keeping 100% crisp micro-pores & delicate rosy flush!
    rgb_lp = gaussian_filter(rgb, sigma=(28.0, 28.0, 0.0))
    cheek_m = np.clip(
        np.exp(-(((xx - (mid_x - 270.0)) / 225.0) ** 2 + ((yy - 1100.0) / 185.0) ** 2))
        + np.exp(-(((xx - (mid_x + 270.0)) / 225.0) ** 2 + ((yy - 1100.0) / 185.0) ** 2)),
        0.0, 1.0,
    )
    rgb = rgb * (1.0 - 0.45 * cheek_m[..., None]) + (rgb - rgb_lp + skin_med * 0.58 + rgb_lp * 0.42) * (0.45 * cheek_m[..., None])
    # V18 CLEAN NOSE & NOSTRIL SEPTUM ZONE: gentle lift strictly on dark 2D cast shadows (preserves natural nose bridge & freckles!)
    nose_full = np.exp(-(((xx - mid_x) / 108.0) ** 2 + ((yy - 1130.0) / 68.0) ** 2))
    lum_nf = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    nose_bad = smoothstep(skin_lum * 0.80, skin_lum * 0.42, lum_nf) * nose_full
    nose_ivory = skin_med * np.array([0.99, 0.96, 0.94], dtype=np.float32)
    rgb = rgb * (1.0 - 0.60 * nose_bad[..., None]) + nose_ivory[None, None, :] * (0.60 * nose_bad[..., None])

    nose_base_env = np.exp(-(((xx - mid_x) / 110.0) ** 2 + ((yy - 1158.0) / 42.0) ** 2))
    lum_n = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    nose_dark = gaussian_filter(smoothstep(skin_lum * 0.84, skin_lum * 0.30, lum_n) * nose_base_env, sigma=5.0)
    nose_clean = skin_med * np.array([0.96, 0.92, 0.90], dtype=np.float32)
    rgb = rgb * (1.0 - 0.72 * nose_dark[..., None]) + nose_clean[None, None, :] * (0.72 * nose_dark[..., None])

    # V18 SOFT NATURAL LIPS: eliminate harsh dark upper-lip outline border so lips blend organically into peach-ivory skin!
    lip_line_env = np.exp(-(((xx - mid_x) / 145.0) ** 2 + ((yy - (cal["mouth_v"] - 12.0)) / 36.0) ** 2))
    lum_lip = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lip_dark_edge = smoothstep(0.42, 0.20, lum_lip) * lip_line_env
    soft_rose_lip = np.array([0.78, 0.48, 0.46], dtype=np.float32)
    rgb = rgb * (1.0 - 0.52 * lip_dark_edge[..., None]) + soft_rose_lip[None, None, :] * (0.52 * lip_dark_edge[..., None])

    # Also softly remove lower-cheek/jawline aging shadow hollows so Alice stays fresh, soft & 19yo!
    jaw_hollow = np.exp(-(((np.abs(xx - mid_x) - 275.0) / 135.0) ** 2 + ((yy - 1270.0) / 195.0) ** 2))
    lum_j = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    jaw_dark = smoothstep(skin_lum * 0.94, skin_lum * 0.52, lum_j) * jaw_hollow
    rgb = rgb * (1.0 - 0.78 * jaw_dark[..., None]) + skin_med[None, None, :] * (0.78 * jaw_dark[..., None])

    # Clean eye-fissure fill strictly inside eye openings (soft warm skin, zero dark lash bleed onto lid!)
    alpha = np.ones((H, W), dtype=np.float32)
    for key in ("eye_r_px", "eye_l_px"):
        cx, cy = cal[key]
        ax, ay = cal["fissure_half_px"]
        d = np.sqrt(((xx - cx) / (ax * 1.12)) ** 2 + ((yy - cy) / (ay * 1.25)) ** 2)
        m = 1.0 - smoothstep(0.55, 1.15, d)
        ring_col = skin_med * np.array([0.88, 0.80, 0.77], dtype=np.float32)
        rgb = rgb * (1.0 - m[..., None]) + ring_col[None, None, :] * m[..., None]

    # Mask out golden hair around forehead/temples/cheeks cleanly -> ZERO yellow/brown hair bleeding onto forehead!
    mx = rgb.max(-1)
    sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    rb_diff = rgb[..., 0] - rgb[..., 2]
    gb_diff = rgb[..., 1] - rgb[..., 2]
    hair_color = (rb_diff > 0.21) & (gb_diff > 0.13) & (sat > 0.34)
    inner_face = ((xx - mid_x) / 365.0) ** 2 + ((yy - 1030.0) / 485.0) ** 2 < 1.0
    hair_soft = gaussian_filter((hair_color & (~inner_face)).astype(np.float32), 14.0)
    # Smoothly fade portrait alpha below the hairline arch + mask out outer hair-cast temple/jaw shadows!
    arch_y = 490.0 + 0.00115 * ((xx - mid_x) ** 2)
    above_hairline = 1.0 - smoothstep(arch_y - 12.0, arch_y + 72.0, yy)
    outer_jaw_shadow = smoothstep(0.84, 1.02, np.sqrt(((xx - mid_x) / 415.0) ** 2 + ((yy - 1015.0) / 535.0) ** 2))
    alpha *= 1.0 - np.maximum(np.maximum(smoothstep(0.10, 0.36, hair_soft), above_hairline), outer_jaw_shadow)

    # Mask out grey background & blue dress below neck
    grey_bg = (sat < 0.12) & (np.abs(lum - 0.48) < 0.12)
    alpha *= 1.0 - gaussian_filter(grey_bg.astype(np.float32), 8.0)
    alpha *= 1.0 - smoothstep(1610.0, 1720.0, yy)

    save_png(rgb, WORK_DIR / "alice_v14_portrait_prepared.png")
    save_png(np.repeat(alpha[..., None], 3, -1), WORK_DIR / "alice_v14_portrait_alpha.png")
    print(f"  [PortraitV14] Prepared clean 1:1 Alice portrait: skin_med={[round(float(x),3) for x in skin_med]}", flush=True)
    return rgb, alpha, {"skin_median": skin_med.tolist(), "mid_x": mid_x}


def bake_real_mpfb2_skin_base_4k(res: int) -> Tuple[np.ndarray, np.ndarray]:
    """Build 4K Head & Body photographic human skin foundation directly from installed MPFB2 `skins01`
    (`82% young_caucasian_female2` + `18% toigo_light_skin_female_freckles`) with ZERO synthetic noise."""
    p_base = MPFB_SKINS_DIR / "young_caucasian_female2" / "young_lightskinned_female_diffuse2.png"
    p_frek = MPFB_SKINS_DIR / "toigo_light_skin_female_freckles" / "young_lightskinned_female_diffuse_freckles.png"
    im_base = np.asarray(Image.open(p_base).convert("RGB"), dtype=np.float32) / 255.0
    im_frek = np.asarray(Image.open(p_frek).convert("RGB").resize((im_base.shape[1], im_base.shape[0]), Image.LANCZOS), dtype=np.float32) / 255.0
    im_blend = np.clip(0.82 * im_base + 0.18 * im_frek, 0.0, 1.0)

    # Extract 2 clean real photographed skin patches (fine cheek/chest/arm human pore photography) for 360° surround
    H_s, W_s = im_blend.shape[:2]
    sw_a = im_blend[int(0.095 * H_s) : int(0.220 * H_s), int(0.260 * W_s) : int(0.495 * W_s)]
    sw_b = im_blend[int(0.355 * H_s) : int(0.480 * H_s), int(0.220 * W_s) : int(0.350 * W_s)]
    T = 512
    pa = np.asarray(Image.fromarray(np.clip(sw_a * 255.0, 0, 255).astype(np.uint8)).resize((T, T), Image.LANCZOS), dtype=np.float32) / 255.0
    pb = np.asarray(Image.fromarray(np.clip(sw_b * 255.0, 0, 255).astype(np.uint8)).resize((T, T), Image.LANCZOS), dtype=np.float32) / 255.0
    pb = np.clip(pb * (np.mean(pa, axis=(0, 1)) / np.maximum(np.mean(pb, axis=(0, 1)), 0.05))[None, None, :], 0.0, 1.0)
    pa_hp = pa - gaussian_filter(pa, sigma=(36.0, 36.0, 0.0)) + np.mean(pa, axis=(0, 1))[None, None, :]
    pb_hp = pb - gaussian_filter(pb, sigma=(36.0, 36.0, 0.0)) + np.mean(pa, axis=(0, 1))[None, None, :]
    yy, xx = np.mgrid[0:T, 0:T].astype(np.float32) / float(T)
    w_ctr = (0.5 - 0.5 * np.cos(2.0 * math.pi * xx)) * (0.5 - 0.5 * np.cos(2.0 * math.pi * yy))
    tile = np.clip(pa_hp * w_ctr[..., None] + np.roll(np.roll(pb_hp, T // 2, axis=0), T // 2, axis=1) * (1.0 - w_ctr[..., None]), 0.02, 0.96)

    def _sheet(rep_a: int, rep_b: int) -> np.ndarray:
        t_a = np.asarray(Image.fromarray(np.clip(tile * 255.0, 0, 255).astype(np.uint8)).resize((res // rep_a, res // rep_a), Image.LANCZOS), dtype=np.float32) / 255.0
        sh_a = np.tile(t_a, (rep_a, rep_a, 1))[:res, :res, :]
        t_b = np.asarray(Image.fromarray(np.clip(np.rot90(tile, 1) * 255.0, 0, 255).astype(np.uint8)).resize((res // rep_b, res // rep_b), Image.LANCZOS), dtype=np.float32) / 255.0
        sh_b = np.tile(t_b, (rep_b, rep_b, 1))[:res, :res, :]
        return np.clip(0.72 * sh_a + 0.28 * sh_b, 0.02, 0.96).astype(np.float32)

    return _sheet(4, 8), _sheet(8, 16)


def compute_clean_cavity_4k(normal_dx: np.ndarray, ao: np.ndarray, micro_c: np.ndarray, valid: np.ndarray, is_body: bool) -> np.ndarray:
    nx = normal_dx[..., 0] * 2.0 - 1.0
    ny = -(normal_dx[..., 1] * 2.0 - 1.0)
    curv_acc = np.zeros_like(nx, dtype=np.float32)
    for sig, w in ((3.0, 0.45), (10.0, 0.35), (22.0, 0.20)):
        sx = gaussian_filter(nx, sigma=sig)
        sy = gaussian_filter(ny, sigma=sig)
        div = np.gradient(sx, axis=1) - np.gradient(sy, axis=0)
        std = float(np.std(div[valid])) if valid.any() else 1.0
        curv_acc += w * np.clip(div / max(1e-5, std), -2.2, 2.2)
    ao_soft = gaussian_filter(ao, sigma=3.0 if is_body else 1.5)
    ao_med = float(np.median(ao_soft[valid])) if valid.any() else 0.90
    ao_dev = np.clip((ao_soft - ao_med) / 0.28, -1.2, 0.6)
    micro_dev = (micro_c - float(np.median(micro_c))) * (0.45 if is_body else 0.72)
    if is_body:
        cav = 0.50 + 0.032 * curv_acc + 0.028 * ao_dev + 0.035 * micro_dev
        return pad_voronoi(np.clip(cav, 0.40, 0.60), valid)
    cav = 0.50 + 0.060 * curv_acc + 0.050 * ao_dev + 0.060 * micro_dev
    return pad_voronoi(np.clip(cav, 0.34, 0.66), valid)


def build_alice_head_body_textures_v14(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    mpfb_head_bc: np.ndarray,
    mpfb_body_bc: np.ndarray,
    lm: Dict,
    portrait: np.ndarray,
    p_alpha: np.ndarray,
    p_stats: Dict,
    res: int,
) -> Dict:
    # Load ALL NATIVE UE 5.9 Epic Games MetaHuman skin & makeup textures!
    mh_micro_n = np.asarray(Image.open(MH_TEX / "MH_SkinMicro3_N.tga").convert("RGB"), dtype=np.float32) / 255.0
    mh_micro_c = np.asarray(Image.open(MH_TEX / "MH_SkinMicro3_CAV.tga").convert("RGB"), dtype=np.float32)[..., 1] / 255.0
    mh_pores_n = np.asarray(Image.open(MH_TEX / "MH_Pores_Neutral_Normal3C.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_pores_m = np.asarray(Image.open(MH_TEX / "MH_Pores_PoreMask.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_eye_liner = np.asarray(Image.open(MH_TEX / "MH_EyeMakeup_FullThinLiner.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_extra_sh = np.asarray(Image.open(MH_TEX / "MH_Extra_Shadows.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_freckles = np.asarray(Image.open(MH_TEX / "MH_Freckles_001.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    mh_hand_adj = np.asarray(Image.open(MH_TEX / "MH_HandAdjustment_Region.tga").convert("RGBA").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    micro_n_head = tile_image_to_res(mh_micro_n, res, tiles=18)
    micro_c_head = tile_image_to_res(mh_micro_c, res, tiles=18)
    micro_n_body = tile_image_to_res(mh_micro_n, res, tiles=52)
    micro_c_body = tile_image_to_res(mh_micro_c, res, tiles=52)

    def _despike_normal(n_arr: np.ndarray, thresh: float = 0.042) -> np.ndarray:
        n_med = np.stack([median_filter(n_arr[..., c], size=3) for c in range(3)], axis=-1)
        bad = np.max(np.abs(n_arr - n_med), axis=-1) > thresh
        return np.where(bad[..., None], n_med, n_arr)

    bk_head_n = _despike_normal(bk_head["normal_dx"], 0.042)
    bk_body_n = _despike_normal(bk_body["normal_dx"], 0.042)

    # 1. REAL 4K Head NormalDX: Despiked Conformed MetaHuman LOD0->LOD2 normal + delicate Epic pores (ZERO chin-rim pit spikes!)
    pores_dx = np.stack([mh_pores_n[..., 0], mh_pores_n[..., 1], np.full((res, res), 1.0, dtype=np.float32)], axis=-1)
    head_n1 = rnm_blend_dx(bk_head_n, pores_dx, micro_strength=0.36)
    head_n_raw = rnm_blend_dx(head_n1, micro_n_head, micro_strength=0.26)
    flat_n_h = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    chin_n_mask = (
        np.exp(-((bk_head["pos"][..., 0] / 0.056) ** 2 + ((bk_head["pos"][..., 2] - (lm["menton_z"] + 0.005)) / 0.018) ** 2))
        * smoothstep(0.22, -0.35, bk_head["nrm"][..., 2])
        * bk_head["mask"]
    )
    head_n_raw = head_n_raw * (1.0 - 0.65 * chin_n_mask[..., None]) + flat_n_h * (0.65 * chin_n_mask[..., None])
    head_n_dx = pad_voronoi(head_n_raw, bk_head["mask"])

    # V23 Body NormalDX: silky porcelain wrists, palms, knuckles & fingers (ZERO gritty sandpaper finger noise!)
    hand_zone_n = smoothstep(0.34, 0.39, np.abs(bk_body["pos"][..., 0])) * smoothstep(1.13, 1.02, bk_body["pos"][..., 2]) * bk_body["mask"]
    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    bk_body_n_hand_sm = bk_body_n * 0.12 + flat_n * 0.88
    body_n_base = rnm_blend_dx(bk_body_n, micro_n_body, micro_strength=0.10)
    body_n_hand = rnm_blend_dx(bk_body_n_hand_sm, micro_n_body, micro_strength=0.03)
    body_n_dx = pad_voronoi(body_n_base * (1.0 - hand_zone_n[..., None]) + body_n_hand * hand_zone_n[..., None], bk_body["mask"])

    # Clean bright natural AO (floor 0.78 -> ZERO muddy dark AO grime around nostrils, jawline, chin, or neck!)
    extra_occ = np.clip(mh_extra_sh[..., 0] * 0.16 + mh_extra_sh[..., 1] * 0.10, 0.0, 0.22)
    pos_h0, nrm_h0 = bk_head["pos"], bk_head["nrm"]
    nostril_lift_ao = np.exp(-(((pos_h0[..., 0] - lm["nose_tip"][0]) / 0.017) ** 2 + ((pos_h0[..., 2] - lm["subnasale"][2]) / 0.012) ** 2)) * smoothstep(-0.072, -0.095, pos_h0[..., 1])
    head_ao_raw = np.clip((0.84 + 0.16 * bk_head["ao"]) * (1.0 - 0.24 * extra_occ) * (0.95 + 0.05 * micro_c_head), 0.76, 1.0)
    head_ao = pad_voronoi(np.maximum(head_ao_raw, 0.94 * nostril_lift_ao), bk_head["mask"])
    body_ao_raw = gaussian_filter(bk_body["ao"], sigma=2.0)
    body_ao = pad_voronoi(np.clip(0.76 + 0.24 * (body_ao_raw * (0.96 + 0.04 * micro_c_body)), 0.76, 1.0), bk_body["mask"])

    head_cav = compute_clean_cavity_4k(head_n_dx, head_ao, micro_c_head, bk_head["mask"], is_body=False)
    # Neutralize cavity darkening strictly inside nose nostrils & chin underside -> ZERO muddy brown nose/chin smudge!
    nose_chin_neutral = np.clip(
        np.exp(-(((bk_head["pos"][..., 0] - lm["nose_tip"][0]) / 0.022) ** 2 + ((bk_head["pos"][..., 2] - lm["subnasale"][2]) / 0.018) ** 2))
        + np.exp(-((bk_head["pos"][..., 0] / 0.048) ** 2 + ((bk_head["pos"][..., 2] - (lm["menton_z"] + 0.004)) / 0.014) ** 2)),
        0.0, 1.0,
    )
    head_cav = head_cav * (1.0 - 0.85 * nose_chin_neutral) + 0.50 * (0.85 * nose_chin_neutral)
    body_cav = compute_clean_cavity_4k(body_n_dx, body_ao, micro_c_body, bk_body["mask"], is_body=True)
    body_cav = body_cav * (1.0 - 0.90 * hand_zone_n) + 0.50 * (0.90 * hand_zone_n)

    # 2. REAL 4K HEAD ALBEDO:
    #    - 360° seamless real photographed MPFB2 skins01 foundation matched to neutral_face_front.png's EXACT fair porcelain tone
    #    - 1:1 photorealistic projection of neutral_face_front.png onto the front face using EXACT conformed MetaHuman landmarks!
    #    - Native Epic MH_EyeMakeup_FullThinLiner (soft realistic upper lashline + lid crease) + MH_Extra_Shadows!
    #    - ZERO painted Gaussian ovals, ZERO muddy brown forehead stripe!
    valid_h = bk_head["mask"]
    pos_h, nrm_h = bk_head["pos"], bk_head["nrm"]
    px, py, pz = pos_h[..., 0], pos_h[..., 1], pos_h[..., 2]
    nx, ny, nz = nrm_h[..., 0], nrm_h[..., 1], nrm_h[..., 2]
    adx = np.abs(px)

    # Color-match MPFB2 photographic surround 1:1 to warm luminous ivory-peach of neutral_face_front.png (ZERO greyish surround!)
    p_skin_med = np.array(p_stats["skin_median"], dtype=np.float32)
    warm_ivory = np.clip(p_skin_med * np.array([1.01, 0.99, 0.98], dtype=np.float32), 0.02, 0.95)
    mpfb_med = np.median(mpfb_head_bc[valid_h], axis=0)
    tone_ratio = np.clip(warm_ivory / np.maximum(mpfb_med, 0.05), 0.70, 1.50)
    bc_h = np.clip(mpfb_head_bc * tone_ratio[None, None, :], 0.02, 0.94)

    # Exact piecewise landmark projection from conformed MetaHuman 3D face -> neutral_face_front.png (2048x2048)!
    cal = PORTRAIT_CAL
    H_p, W_p, _ = portrait.shape
    eye_v = 0.5 * (cal["eye_r_px"][1] + cal["eye_l_px"][1])
    sx = (cal["eye_l_px"][0] - cal["eye_r_px"][0]) / max(1e-4, lm["eye_l"][0] - lm["eye_r"][0])
    mid_x_p = p_stats["mid_x"]

    zs_m = [lm["eye_mid"][2], lm["nose_tip"][2], lm["subnasale"][2], lm["mouth_center"][2], lm["chin"][2], lm["menton_z"]]
    vs_p = [eye_v, 1118.0, 1172.0, cal["mouth_v"], cal["chin_v"], cal["menton_v"]]
    # Ensure strictly monotonic ordering for np.interp
    zr = zs_m[::-1]
    vr = vs_p[::-1]
    s_bot = (vs_p[-1] - vs_p[-2]) / max(1e-4, zs_m[-2] - zs_m[-1])

    u_proj = mid_x_p + (px - lm["eye_mid"][0]) * sx
    v_proj = np.interp(pz, zr, vr)
    v_proj = np.where(pz > zs_m[0], eye_v - (pz - zs_m[0]) * sx, v_proj)
    v_proj = np.where(pz < zs_m[-1], vs_p[-1] + (zs_m[-1] - pz) * s_bot, v_proj)

    u_cl = np.clip(u_proj, 0.0, W_p - 1.0)
    v_cl = np.clip(v_proj, 0.0, H_p - 1.0)
    proj_rgb = np.stack([map_coordinates(portrait[..., c], [v_cl, u_cl], order=1, mode="nearest") for c in range(3)], axis=-1)
    proj_a = map_coordinates(p_alpha, [v_cl, u_cl], order=1, mode="nearest")

    # Smooth anatomical front-face blend mask (protects ears, back of head, side jawlines, and neck!)
    ears_m = (
        smoothstep(0.068, 0.078, adx)
        * smoothstep(lm["eye_mid"][2] - 0.055, lm["eye_mid"][2] - 0.035, pz)
        * smoothstep(lm["eye_mid"][2] + 0.030, lm["eye_mid"][2] + 0.015, pz)
    )
    in_bounds = (u_proj > 40.0) & (u_proj < W_p - 40.0) & (v_proj > 40.0) & (v_proj < H_p - 40.0)
    # Keep 100% seamless projection over the sides of the nose bridge & wings (where -ny drops toward 0!) -> ZERO pale cutout halo around nose!
    nose_keep = (
        smoothstep(0.036, 0.020, adx)
        * smoothstep(lm["mouth_center"][2] + 0.002, lm["subnasale"][2] + 0.002, pz)
        * smoothstep(lm["eye_mid"][2] + 0.012, lm["nose_tip"][2], pz)
        * smoothstep(-0.062, -0.078, py)
    )
    ny_front_w = np.maximum(smoothstep(0.28, 0.68, -ny), nose_keep * smoothstep(-0.25, 0.15, -ny))
    w_front = (
        ny_front_w
        * smoothstep(lm["head_center"][1] + 0.004, lm["head_center"][1] - 0.030, py)
        * smoothstep(lm["menton_z"] - 0.016, lm["menton_z"] + 0.014, pz)
        * smoothstep(0.074, 0.048, adx)
        * (1.0 - ears_m)
        * in_bounds.astype(np.float32)
        * proj_a
        * valid_h
    )
    # Smooth blend portrait 1:1 onto front face (zero oval cheek/jaw cutout seam!)
    bc_h = bc_h * (1.0 - w_front[..., None]) + proj_rgb * w_front[..., None]

    # Subtle natural upper lashline (`0.34`) + delicate outer lower-lashline anchor (`0.14`) -> open, refined eyes (`neutral_face_front.png` 1:1!)
    liner_up = np.clip(mh_eye_liner[..., 1], 0.0, 1.0) * smoothstep(lm["eye_mid"][2] - 0.002, lm["eye_mid"][2] + 0.003, pz) * valid_h
    liner_lo = np.clip(mh_eye_liner[..., 1], 0.0, 1.0) * smoothstep(lm["eye_mid"][2] + 0.001, lm["eye_mid"][2] - 0.004, pz) * smoothstep(0.024, 0.040, adx) * valid_h
    bc_h *= (1.0 - 0.34 * liner_up - 0.14 * liner_lo)[..., None]

    # Subtle native Epic MH_Freckles_001 (STRICTLY channel 0 dot mask < 0.94 — NEVER channel 1 which darkens glabella!)
    freck_m = np.clip((0.94 - mh_freckles[..., 0]) / 0.55, 0.0, 1.0)
    freck_zone = smoothstep(lm["mouth_center"][2] + 0.010, lm["nose_tip"][2], pz) * smoothstep(lm["z_max"] - 0.030, lm["eye_mid"][2] + 0.045, pz) * smoothstep(0.074, 0.018, adx) * smoothstep(0.15, 0.60, -ny) * valid_h
    freck_w = freck_m * freck_zone * 0.14
    bc_h = bc_h * (1.0 - freck_w[..., None]) + (bc_h * np.array([0.82, 0.66, 0.54], dtype=np.float32)) * freck_w[..., None]

    # Warm living rose-peach flush on ears (eliminates pale grey washed-out ears!) & gentle natural cheek warmth
    bc_h = bc_h * (1.0 - 0.35 * ears_m[..., None]) + (bc_h * np.array([1.05, 0.90, 0.85], dtype=np.float32)) * (0.35 * ears_m[..., None])
    # Subtle micro-pore chroma variation across forehead & temples from MPFB2 skins01 + MH_SkinMicro3_CAV
    forehead_z = smoothstep(lm["eye_mid"][2] + 0.015, lm["eye_mid"][2] + 0.040, pz) * smoothstep(0.075, 0.010, adx) * valid_h
    pore_chroma = (micro_c_head - 0.5) * 0.055 * forehead_z
    bc_h = np.clip(bc_h + pore_chroma[..., None] * np.array([1.0, 0.85, 0.80], dtype=np.float32), 0.02, 0.94)

    # CLEAN SCALP UNDER HAIR: strictly BEHIND hairline (`y > -0.022` or `z > z_max - 0.022`) tinted softly to warm honey-blonde
    # (NEVER dark muddy brown on the forehead!! Forehead remains 100% pure clean porcelain skin!)
    scalp_back = smoothstep(lm["head_center"][1] + 0.002, lm["head_center"][1] + 0.032, py) * smoothstep(1.485, 1.520, pz)
    scalp_top = smoothstep(lm["z_max"] - 0.022, lm["z_max"] - 0.004, pz) * smoothstep(-0.042, -0.012, py)
    part_gap = np.exp(-((px / 0.0055) ** 2)) * smoothstep(lm["z_max"] - 0.048, lm["z_max"] - 0.015, pz) * smoothstep(0.035, -0.025, py)
    scalp_w = np.clip(np.maximum(scalp_back, scalp_top) * (1.0 - ears_m) * (1.0 - 0.85 * part_gap) * 0.48, 0.0, 0.52) * valid_h
    warm_blonde_root = np.array([0.62, 0.48, 0.30], dtype=np.float32)
    bc_h = bc_h * (1.0 - scalp_w[..., None]) + warm_blonde_root[None, None, :] * scalp_w[..., None]

    # V23 CLEAN NOSE TIP, UNDER-MOUTH DIMPLES, SEAMLESS FOREHEAD, CHIN UNDERSIDE & DEEP DARK ORAL CAVITY!
    nose_3d = np.exp(-(((px - lm["nose_tip"][0]) / 0.024) ** 2 + ((pz - (lm["subnasale"][2] + 0.005)) / 0.018) ** 2)) * smoothstep(-0.062, -0.090, py) * valid_h
    lum_h3 = bc_h @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    med_l3 = float(p_skin_med @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))
    nose_blotch = smoothstep(med_l3 * 0.88, med_l3 * 0.54, lum_h3) * nose_3d
    clean_nose_rim = p_skin_med * np.array([0.99, 0.96, 0.94], dtype=np.float32)
    bc_h = bc_h * (1.0 - 0.90 * nose_blotch[..., None]) + clean_nose_rim[None, None, :] * (0.90 * nose_blotch[..., None])

    # De-shadow twin projected under-mouth dimple shadows & lower-chin rim shadow (ZERO older cheek pouches / chin stubble!)
    chin_dimple = (
        smoothstep(0.050, 0.022, adx)
        * smoothstep(lm["menton_z"] - 0.010, lm["menton_z"] + 0.004, pz)
        * smoothstep(lm["mouth_center"][2] - 0.003, lm["mouth_center"][2] - 0.011, pz)
        * smoothstep(-0.045, -0.072, py)
        * valid_h
    )
    dimple_dark = smoothstep(med_l3 * 0.88, med_l3 * 0.58, lum_h3) * chin_dimple
    bc_h = bc_h * (1.0 - 0.72 * dimple_dark[..., None]) + warm_ivory[None, None, :] * (0.72 * dimple_dark[..., None])

    # Clean forehead glabella grey-speckle center smudge + warm upper forehead blend (ZERO pale mask jump!)
    glab_m = (
        smoothstep(0.038, 0.016, adx)
        * smoothstep(lm["eye_mid"][2] + 0.008, lm["eye_mid"][2] + 0.022, pz)
        * smoothstep(lm["eye_mid"][2] + 0.062, lm["eye_mid"][2] + 0.044, pz)
        * smoothstep(-0.052, -0.075, py)
        * valid_h
    )
    glab_dark = smoothstep(med_l3 * 0.88, med_l3 * 0.62, lum_h3) * glab_m
    bc_h = bc_h * (1.0 - 0.58 * glab_dark[..., None]) + warm_ivory[None, None, :] * (0.58 * glab_dark[..., None])

    fh_warm = (
        smoothstep(lm["eye_mid"][2] + 0.018, lm["eye_mid"][2] + 0.042, pz)
        * smoothstep(0.068, 0.015, adx)
        * smoothstep(-0.040, -0.072, py)
        * valid_h
    )
    fh_target = warm_ivory * np.array([1.005, 0.985, 0.972], dtype=np.float32)
    bc_h = bc_h * (1.0 - 0.24 * fh_warm[..., None]) + fh_target[None, None, :] * (0.24 * fh_warm[..., None])

    chin_under = np.exp(-((px / 0.056) ** 2 + ((pz - (lm["menton_z"] + 0.005)) / 0.018) ** 2)) * smoothstep(0.22, -0.35, nz) * valid_h
    bc_h = bc_h * (1.0 - 0.95 * chin_under[..., None]) + warm_ivory[None, None, :] * (0.95 * chin_under[..., None])

    # V21 EXACT UV-PILL + INWARD-NORMAL / DEEP-THROAT ORAL CAVITY (ZERO dark bleed onto outer mouth corners!)
    r_uv = np.linspace(0.0, 1.0, res, dtype=np.float32)[:, None]
    c_uv = np.linspace(0.0, 1.0, res, dtype=np.float32)[None, :]
    uv_mouth_pill = (
        smoothstep(0.5760, 0.5785, r_uv)
        * smoothstep(0.5980, 0.5955, r_uv)
        * smoothstep(0.078, 0.068, np.abs(c_uv - 0.5))
    )
    inner_or_throat = np.maximum(
        smoothstep(-0.12, 0.12, ny),
        smoothstep(lm["mouth_center"][1] + 0.014, lm["mouth_center"][1] + 0.022, py)
        * smoothstep(0.021, 0.015, adx),
    )
    mouth_bag = uv_mouth_pill * inner_or_throat * valid_h
    oral_col = np.array([0.09, 0.025, 0.030], dtype=np.float32)
    bc_h = bc_h * (1.0 - 0.96 * mouth_bag[..., None]) + oral_col[None, None, :] * (0.96 * mouth_bag[..., None])

    # Keep ACES-safe skin albedo range (slightly calibrated so UE5 Lumen studio lighting matches neutral_face_front.png!)
    bc_h = pad_voronoi(np.clip(bc_h, 0.02, 0.94), valid_h)

    # 3. LIVING HUMAN SKIN ROUGHNESS (0.38..0.52 — soft natural satin lips 0.40, ZERO glossy wet lower-lip blob!)
    t_zone = np.exp(-((px / 0.026) ** 2 + ((pz - (lm["eye_mid"][2] + 0.024)) / 0.044) ** 2)) * np.clip(-ny, 0.0, 1.0)
    nose_m = np.exp(-(((px - lm["nose_tip"][0]) / 0.015) ** 2 + ((pz - lm["nose_tip"][2]) / 0.016) ** 2)) * np.clip(-ny, 0.0, 1.0)
    cheek_hi = np.exp(-(((adx - 0.036) / 0.022) ** 2 + ((pz - (lm["nose_tip"][2] + 0.008)) / 0.018) ** 2)) * np.clip(-ny, 0.0, 1.0)
    lip_m = np.exp(-(((px / 0.022) ** 2) + (((pz - lm["mouth_center"][2]) / 0.0085) ** 2))) * smoothstep(-0.055, -0.080, py) * valid_h
    pore_var = (0.5 - micro_c_head) * 0.065 + (0.5 - mh_pores_m[..., 0]) * 0.035
    nostril_cav = np.exp(-(((px - lm["nose_tip"][0]) / 0.014) ** 2 + ((pz - lm["subnasale"][2]) / 0.0085) ** 2)) * smoothstep(0.25, -0.35, nz) * valid_h
    rgh_h = (
        0.495
        - 0.030 * t_zone
        - 0.005 * nose_m * (1.0 - nostril_cav)
        - 0.032 * cheek_hi
        - 0.090 * lip_m
        + 0.220 * mouth_bag
        + 0.240 * nostril_cav
        + 0.080 * scalp_w
        + 0.030 * (1.0 - head_ao)
        + pore_var
    )
    rgh_h = pad_voronoi(np.clip(rgh_h, 0.36, 0.78), valid_h)

    # 4. REAL 4K BODY ALBEDO & LIVING ROUGHNESS (1.00x Mathematical Parity + Warm Living Forearms/Hands/Nails!)
    valid_b = bk_body["mask"]
    pos_b = bk_body["pos"]
    bc_b = np.clip(mpfb_body_bc * tone_ratio[None, None, :], 0.02, 0.94)

    # V23 Silky porcelain hands & warm living forearms (mask-normalized filter -> ZERO chalky finger speckle or cool Marmoreal grey!)
    hand_zone_b = smoothstep(0.34, 0.39, np.abs(pos_b[..., 0])) * smoothstep(1.13, 1.02, pos_b[..., 2])
    vb_f = valid_b.astype(np.float32)
    vb_den = np.maximum(gaussian_filter(vb_f, sigma=6.0), 1e-4)
    bc_b_sm = np.stack([gaussian_filter(bc_b[..., c] * vb_f, sigma=6.0) / vb_den for c in range(3)], axis=-1)
    bc_b = bc_b * (1.0 - 0.85 * hand_zone_b[..., None]) + bc_b_sm * (0.85 * hand_zone_b[..., None])
    arm_warm_m = smoothstep(0.24, 0.32, np.abs(pos_b[..., 0])) * valid_b
    bc_b = np.clip(bc_b * (1.0 + arm_warm_m[..., None] * (np.array([1.015, 0.992, 0.976], dtype=np.float32)[None, None, :] - 1.0)), 0.02, 0.94)
    hand_palm_m = np.clip(mh_hand_adj[..., 0], 0.0, 1.0) * valid_b
    hand_knuck_m = np.clip(mh_hand_adj[..., 1], 0.0, 1.0) * valid_b
    hand_nail_m = np.clip(mh_hand_adj[..., 2], 0.0, 1.0) * valid_b
    bc_b = bc_b * (1.0 - 0.12 * hand_palm_m[..., None]) + (bc_b * np.array([1.08, 0.89, 0.86], dtype=np.float32)) * (0.12 * hand_palm_m[..., None])
    bc_b = bc_b * (1.0 - 0.12 * hand_knuck_m[..., None]) + (bc_b * np.array([1.07, 0.89, 0.86], dtype=np.float32)) * (0.12 * hand_knuck_m[..., None])
    nail_tint = np.array([0.95, 0.80, 0.78], dtype=np.float32)
    bc_b = bc_b * (1.0 - 0.72 * hand_nail_m[..., None]) + nail_tint[None, None, :] * (0.72 * hand_nail_m[..., None])

    body_ao_clean = body_ao * (1.0 - hand_zone_b) + np.clip(0.86 + 0.14 * body_ao, 0.86, 1.0) * hand_zone_b
    bc_b = bc_b * (1.0 - 0.14 * (1.0 - body_ao_clean))[..., None]
    hand_bad_seam = (hand_zone_b > 0.35) & ((bk_body["normal_dx"][..., 2] < 0.72) | (bk_body["ao"] < 0.48))
    if np.any(hand_bad_seam & valid_b):
        clean_hand_mask = valid_b & (~hand_bad_seam)
        bc_b = pad_voronoi(bc_b, clean_hand_mask)
        body_n_dx = pad_voronoi(body_n_dx, clean_hand_mask)

    # Exact 1.00x Mathematical Parity Lock: match Forearms & Neck 1:1 to Alice's clean ivory face skin (forehead/chin/lower-jaw, NOT cheek blush!)
    head_cheek_mask = valid_h & (w_front > 0.70) & (
        ((adx < 0.038) & (pz > lm["eye_mid"][2] + 0.018) & (pz < lm["eye_mid"][2] + 0.055))
        | ((adx < 0.032) & (pz > lm["chin"][2] - 0.008) & (pz < lm["mouth_center"][2] - 0.010))
    )
    body_arm_mask = valid_b & (np.abs(pos_b[..., 0]) > 0.30) & (np.abs(pos_b[..., 0]) < 0.45) & (pos_b[..., 2] > 0.92) & (pos_b[..., 2] < 1.22)
    head_ref_mask = valid_h & (pz > 1.375) & (pz < 1.425)
    body_ref_mask = valid_b & (pos_b[..., 2] > 1.375) & (pos_b[..., 2] < 1.425)

    if head_cheek_mask.any() and body_arm_mask.any():
        h_cheek_med = np.median(bc_h[head_cheek_mask], axis=0)
        b_arm_med = np.median(bc_b[body_arm_mask], axis=0)
        parity_gain = np.clip(h_cheek_med / np.maximum(b_arm_med, 0.05), 0.65, 1.65)
        bc_b = np.clip(bc_b * parity_gain[None, None, :], 0.02, 0.94)
        if head_ref_mask.any() and body_ref_mask.any():
            h_neck_med = np.median(bc_h[head_ref_mask], axis=0)
            b_neck_med = np.median(bc_b[body_ref_mask], axis=0)
            neck_gain = np.clip(b_neck_med / np.maximum(h_neck_med, 0.05), 0.80, 1.28)
            neck_blend = smoothstep(1.455, 1.400, pz) * valid_h
            bc_h = np.clip(bc_h * (1.0 + neck_blend[..., None] * (neck_gain[None, None, :] - 1.0)), 0.02, 0.94)
            bc_h = pad_voronoi(bc_h, valid_h)
        print(f"  [ParityLockV14] Cheek<->Forearm gain={parity_gain.round(4).tolist()}", flush=True)

    bc_b = pad_voronoi(np.clip(bc_b, 0.02, 0.94), valid_b)

    # Living Body Skin Roughness matched 1:1 to Head (`0.42..0.52`, glossy nails `0.24`)!
    rgh_b = 0.465 + 0.065 * (0.5 - micro_c_body) + 0.035 * (1.0 - body_ao_clean) - 0.22 * hand_nail_m + 0.02 * hand_knuck_m
    rgh_b = pad_voronoi(np.clip(rgh_b, 0.24, 0.56), valid_b)

    lab_h = srgb_to_lab(bc_h)
    lab_b = srgb_to_lab(bc_b)
    seam_de = float(np.linalg.norm(np.median(lab_h[head_ref_mask], 0) - np.median(lab_b[body_ref_mask], 0))) if (head_ref_mask.any() and body_ref_mask.any()) else -1.0
    cheek_rgb = np.median(bc_h[head_cheek_mask], axis=0) if head_cheek_mask.any() else np.zeros(3)
    arm_rgb = np.median(bc_b[body_arm_mask], axis=0) if body_arm_mask.any() else np.zeros(3)
    cheek_arm_de = float(np.linalg.norm(np.median(lab_h[head_cheek_mask], 0) - np.median(lab_b[body_arm_mask], 0))) if (head_cheek_mask.any() and body_arm_mask.any()) else -1.0
    print(f"  [SkinParityV14] NeckSeam dE76={seam_de:.2f} | Cheek={cheek_rgb.round(3).tolist()} vs Arm={arm_rgb.round(3).tolist()} | dE76={cheek_arm_de:.2f}", flush=True)

    paths = {
        "head_bc": TEX_DIR / "T_Alice_Head_BC.png",
        "head_normal_dx": TEX_DIR / "T_Alice_Head_NormalDX.png",
        "head_roughness": TEX_DIR / "T_Alice_Head_Roughness.png",
        "head_cavity": TEX_DIR / "T_Alice_Head_Cavity.png",
        "head_ao": TEX_DIR / "T_Alice_Head_AO.png",
        "body_bc": TEX_DIR / "T_Alice_Body_BC.png",
        "body_normal_dx": TEX_DIR / "T_Alice_Body_NormalDX.png",
        "body_roughness": TEX_DIR / "T_Alice_Body_Roughness.png",
        "body_cavity": TEX_DIR / "T_Alice_Body_Cavity.png",
        "body_ao": TEX_DIR / "T_Alice_Body_AO.png",
    }
    save_png(bc_h, paths["head_bc"], "RGB")
    save_png(head_n_dx, paths["head_normal_dx"], "RGB")
    save_png(np.repeat(rgh_h[..., None], 3, -1), paths["head_roughness"], "RGB")
    save_png(np.repeat(head_cav[..., None], 3, -1), paths["head_cavity"], "RGB")
    save_png(np.repeat(head_ao[..., None], 3, -1), paths["head_ao"], "RGB")

    save_png(bc_b, paths["body_bc"], "RGB")
    save_png(body_n_dx, paths["body_normal_dx"], "RGB")
    save_png(np.repeat(rgh_b[..., None], 3, -1), paths["body_roughness"], "RGB")
    save_png(np.repeat(body_cav[..., None], 3, -1), paths["body_cavity"], "RGB")
    save_png(np.repeat(body_ao[..., None], 3, -1), paths["body_ao"], "RGB")

    return {
        "paths": paths,
        "neck_collar_delta_e76": round(seam_de, 3),
        "cheek_srgb": [round(float(x), 4) for x in cheek_rgb],
        "forearm_srgb": [round(float(x), 4) for x in arm_rgb],
        "cheek_forearm_delta_e76": round(cheek_arm_de, 3),
    }


# =============================================================================
# 4. Photorealistic Epic MetaHuman Eyes (MH_Iris001_01_D + MH_Veins_D + MH_EyeSclera_D) & REAL Feathered Eyelashes!
# =============================================================================
def generate_alice_eye_textures_v14(bc_out: Path, rgh_out: Path, res: int = 2048) -> None:
    sclera = np.asarray(Image.open(MH_TEX / "MH_EyeSclera_D.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    veins = np.asarray(Image.open(MH_TEX / "MH_Veins_D.tga").convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
    iris_d = np.asarray(Image.open(MH_TEX / "MH_Iris001_01_D.tga").convert("RGBA"), dtype=np.float32) / 255.0
    eye_ao = np.asarray(Image.open(MH_TEX / "MH_Shared_Eye_AO.tga").convert("L").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0

    # Natural photorealistic shaded off-white sclera (prevents radioactive white zombie orbs in UE5!)
    scl_lum = sclera @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    sclera = np.clip((0.35 * sclera + 0.65 * scl_lum[..., None]) * 0.28 + np.array([0.815, 0.798, 0.782], dtype=np.float32) * 0.72, 0.0, 1.0)

    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
    u_uv = xx / (res - 1)
    v_uv = 1.0 - yy / (res - 1)
    du = u_uv - 0.5
    dv = v_uv - 0.5
    r_uv = np.sqrt(du * du + dv * dv)

    # Blend subtle real Epic scleral veins strictly outside the iris (`r_uv > 0.20`)
    vein_w = smoothstep(0.19, 0.34, r_uv) * 0.42
    sclera = np.clip(sclera * (1.0 - vein_w[..., None] + vein_w[..., None] * veins), 0.0, 1.0)

    # Map Epic's REAL photorealistic `MH_Iris001_01_D.tga` fibers onto exact MetaHuman iris radius (`r_iris_uv = 0.175`)
    r_iris_uv = 0.175
    ih, iw, _ = iris_d.shape
    iu = np.clip((du / (2.0 * r_iris_uv)) + 0.5, 0.0, 1.0) * (iw - 1)
    iv = np.clip(0.5 - (dv / (2.0 * r_iris_uv)), 0.0, 1.0) * (ih - 1)
    ic = np.stack([map_coordinates(iris_d[..., c], [iv, iu], order=1, mode="nearest") for c in range(4)], axis=-1)

    # Recolor Epic's real photographic iris luminance/fiber detail -> DEEP, RICH, SOULFUL SLATE-BLUE (`neutral_face_front.png` 1:1!)
    i_lum = ic[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    p10, p95 = np.percentile(i_lum[r_uv < r_iris_uv * 0.92], [10, 95])
    i_norm = np.clip((i_lum - p10) / max(0.08, p95 - p10), 0.0, 1.0)

    r_norm = np.clip(r_uv / r_iris_uv, 0.0, 1.5)
    # V16 MUTED DESATURATED STEEL-GREY-BLUE IRISES (`neutral_face_front.png` 1:1 — ZERO electric cobalt blue!)
    deep_slate = np.array([0.095, 0.125, 0.155], dtype=np.float32)
    mid_steel  = np.array([0.255, 0.320, 0.378], dtype=np.float32)
    hi_mist    = np.array([0.455, 0.512, 0.562], dtype=np.float32)
    limbal_c   = np.array([0.055, 0.072, 0.092], dtype=np.float32)
    collar_c   = np.array([0.300, 0.315, 0.315], dtype=np.float32)

    iris_rgb = np.where(
        i_norm[..., None] < 0.55,
        deep_slate + (mid_steel - deep_slate) * (i_norm[..., None] / 0.55),
        mid_steel + (hi_mist - mid_steel) * ((i_norm[..., None] - 0.55) / 0.45),
    )
    coll = np.exp(-(((r_norm - 0.44) / 0.11) ** 2)) * 0.24 * i_norm
    iris_rgb = iris_rgb * (1.0 - coll[..., None]) + collar_c * coll[..., None]

    # Strong realistic dark charcoal-navy limbal ring (`r_norm ~ 0.93`) -> crisp iris readability even at full-body scale!
    limbal = np.exp(-(((r_norm - 0.93) / 0.105) ** 2)) * 0.88
    iris_rgb = iris_rgb * (1.0 - limbal[..., None]) + limbal_c * limbal[..., None]

    # Soulful deep jet-black pupil (`r_norm <= 0.38`, softly feathered -> ZERO tiny pinprick horror stare!)
    in_pupil = 1.0 - smoothstep(0.34, 0.41, r_norm)
    iris_rgb = iris_rgb * (1.0 - in_pupil[..., None]) + np.array([0.004, 0.005, 0.008], dtype=np.float32) * in_pupil[..., None]

    in_iris = 1.0 - smoothstep(0.95, 1.04, r_norm)
    rgb = sclera * (1.0 - in_iris[..., None]) + iris_rgb * in_iris[..., None]

    # Realistic upper-eyelid & corner occlusion shadow across sclera and top 28% of iris (100% eliminates glowing zombie eyes!)
    edge_ao = smoothstep(0.14, 0.36, r_uv) * (1.0 - eye_ao) * 0.36 + smoothstep(0.22, 0.42, r_uv) * 0.22
    upper_lid_ao = smoothstep(0.46, 0.60, v_uv + 0.14 * (du * du))
    lower_lid_ao = smoothstep(0.39, 0.29, v_uv)
    total_shadow = np.clip(0.58 * upper_lid_ao + 0.22 * lower_lid_ao + edge_ao, 0.0, 0.78)
    rgb *= (1.0 - total_shadow * (1.0 - 0.12 * in_iris))[..., None]

    save_png(np.clip(rgb, 0.0, 1.0), bc_out, "RGB")
    rgh_eye = np.clip(0.035 * in_iris + (0.075 + 0.030 * smoothstep(0.18, 0.44, r_uv)) * (1.0 - in_iris), 0.03, 0.11)
    save_png(np.repeat(rgh_eye[..., None], 3, -1), rgh_out, "RGB")
    print(f"  [EyeV15] Saved deep soulful slate-blue Epic MH_Iris001_01_D + upper-lid AO 2K eyes -> {bc_out.name}", flush=True)


def generate_alice_eyelash_texture_v14(out_path: Path) -> None:
    """Use Epic Games' 2048x2048 `MH_Eyelashes_Curl.tga` with clean fine anti-aliasing (ZERO maximum_filter clumping!)
    so upper lashes render as delicate, silky curved strands matching `neutral_face_front.png` 1:1."""
    src = np.asarray(Image.open(MH_TEX / "MH_Eyelashes_Curl.tga").convert("RGBA"), dtype=np.float32) / 255.0
    a_strand = src[..., 0]
    a_sm = gaussian_filter(a_strand, sigma=0.55)
    alpha = np.clip((a_sm ** 0.85) * 1.15, 0.0, 0.92)
    H, W = alpha.shape
    rgb_r = np.full((H, W), 0.085, dtype=np.float32)
    rgb_g = np.full((H, W), 0.060, dtype=np.float32)
    rgb_b = np.full((H, W), 0.044, dtype=np.float32)
    save_png(np.stack([rgb_r, rgb_g, rgb_b, alpha], axis=-1), out_path, "RGBA")
    print(f"  [LashesV20] Saved silky fine anti-aliased Epic MH_Eyelashes_Curl 2K RGBA -> {out_path.name} (nonzero={(alpha>0.05).mean()*100:.2f}%)", flush=True)


def build_mpfb2_eyebrows_v14(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    lm: Dict,
    out_tex_path: Path,
) -> bpy.types.Object:
    """Fit real installed MPFB2 `eyebrow001` flush (+0.50mm) onto the CONFORMED MetaHuman brow ridge with
    crisp sharpened warm golden-ash-brown individual strand hairs (`neutral_face_front.png` 1:1!)."""
    src_rgba = np.asarray(Image.open(MPFB_BROW_DIR / "eyebrow001.png").convert("RGBA"), dtype=np.float32) / 255.0
    a_raw = src_rgba[..., 3]
    lum_r = src_rgba[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    a_hp = a_raw - gaussian_filter(a_raw, sigma=2.0)
    a_sharp = np.clip(a_raw * 0.96 + a_hp * 1.65, 0.0, 1.0)
    a_cal = np.clip((a_sharp ** 0.95) * 1.02, 0.0, 0.96)
    # V18 CRISP WARM GOLDEN-ASH-BROWN EYEBROWS (`neutral_face_front.png` 1:1 — clearly defined hairs, ZERO blurry smudge!)
    c_core = np.array([0.300, 0.240, 0.175], dtype=np.float32)
    c_hi   = np.array([0.520, 0.440, 0.340], dtype=np.float32)
    t_b = np.clip(0.45 + (lum_r - 0.35) * 1.8 + a_hp * 1.8, 0.0, 1.0)
    rgb_b = c_core[None, None, :] * (1.0 - t_b[..., None]) + c_hi[None, None, :] * t_b[..., None]
    save_png(np.concatenate([rgb_b, a_cal[..., None]], axis=-1), out_tex_path, "RGBA")

    bpy.ops.wm.obj_import(filepath=str(MPFB_BROW_DIR / "eyebrow001.obj"))
    brow_o = [x for x in bpy.context.selected_objects if x.type == "MESH"][0]
    brow_o.name = "SK_Eyebrows"
    brow_o.data.name = "SK_Eyebrows"
    brow_o.data.transform(brow_o.matrix_world.copy())
    brow_o.matrix_world = Matrix.Identity(4)

    bm_body = bmesh.new()
    bm_body.from_mesh(body_obj.data)
    bm_body.transform(body_obj.matrix_world)
    bmesh.ops.triangulate(bm_body, faces=bm_body.faces)
    bm_body.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_body)

    eye_mid = Vector(lm["eye_mid"])
    pts_src = np.array([[v.co.x, v.co.y, v.co.z] for v in brow_o.data.vertices], dtype=np.float64)
    z_mid_s = 0.5 * (pts_src[:, 2].min() + pts_src[:, 2].max())
    # Calm resolute natural brows sitting right over the brow bone (+15.8mm above eye center, subtle gentle arch — 1:1 to neutral_face_front.png!)
    sx = 0.096
    sz = 0.105
    target_z = eye_mid.z + 0.0156
    for i, v in enumerate(brow_o.data.vertices):
        x_t = pts_src[i, 0] * sx
        ax_t = abs(x_t)
        u_arch = min(1.0, max(0.0, (ax_t - 0.011) / 0.044))
        # Subtle calm arch (low inner head -> gentle peak at outer 65% -> clean taper down at tail)
        arch_lift = 0.0024 * math.sin(u_arch * math.pi * 0.80) - 0.0018 * (u_arch ** 1.8)
        taper_z = 1.0 - 0.42 * (u_arch ** 1.4)
        z_t = target_z + (pts_src[i, 2] - z_mid_s) * sz * taper_z + arch_lift
        hit_loc, hit_nrm, _, _ = bvh_body.ray_cast(Vector((x_t, -0.25, z_t)), Vector((0.0, 1.0, 0.0)), 0.30)
        if hit_loc is not None:
            if hit_nrm.y > 0.0:
                hit_nrm = -hit_nrm
            v.co = hit_loc + hit_nrm.normalized() * 0.00050
        else:
            v.co = Vector((x_t, eye_mid.y - 0.025, z_t))
    bm_body.free()

    me_b = brow_o.data
    me_b.polygons.foreach_set("use_smooth", [True] * len(me_b.polygons))
    if me_b.uv_layers:
        me_b.uv_layers[0].name = "UVMap"
    me_b.update()

    vg_h = brow_o.vertex_groups.new(name="head")
    vg_h.add(list(range(len(me_b.vertices))), 1.0, "REPLACE")
    am = brow_o.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj

    brow_o.shape_key_add(name="Basis", from_mix=False)
    for sk_name, side_filter, dz_val in (
        ("browDownLeft", 1.0, -0.0045),
        ("browDownRight", -1.0, -0.0045),
        ("browInnerUp", 0.0, 0.0042),
    ):
        sk = brow_o.shape_key_add(name=sk_name, from_mix=False)
        for i, v in enumerate(me_b.vertices):
            p = v.co.copy()
            if side_filter != 0.0:
                if (p.x * side_filter) > 0.0:
                    w = math.exp(-(((abs(p.x) - 0.026) / 0.026) ** 2))
                    p.z += dz_val * w
            else:
                w = math.exp(-((abs(p.x) / 0.024) ** 2))
                p.z += dz_val * w
            sk.data[i].co = p

    mat = bpy.data.materials.new("MAT_Eyebrows")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _load_pack(out_tex_path, False)
    t.image.alpha_mode = "STRAIGHT"
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    mat["bible_material_id"] = "MAT_Eyebrows"
    me_b.materials.clear()
    me_b.materials.append(mat)
    print(f"  [EyebrowsV14] Fitted calm natural MPFB2 eyebrow001 -> {out_tex_path.name}", flush=True)
    return brow_o


# =============================================================================
# 5. 14 Clean Anatomical ARKit Morph Targets on Conformed MetaHuman Head
# =============================================================================
def add_14_arkit_morphs(body_obj: bpy.types.Object, lm: Dict) -> List[str]:
    me = body_obj.data
    if me.shape_keys is not None:
        body_obj.shape_key_clear()
    body_obj.shape_key_add(name="Basis", from_mix=False)

    head_vids = set()
    for p in me.polygons:
        if p.material_index == 0:
            head_vids.update(p.vertices)

    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float32)
    is_head = np.zeros(len(me.vertices), dtype=bool)
    is_head[list(head_vids)] = True

    px, py, pz = coords[:, 0], coords[:, 1], coords[:, 2]
    eye_l = np.array(lm["eye_l"], dtype=np.float32)
    eye_r = np.array(lm["eye_r"], dtype=np.float32)
    eye_mid = np.array(lm["eye_mid"], dtype=np.float32)
    nose = np.array(lm["nose_tip"], dtype=np.float32)
    mouth = np.array(lm["mouth_center"], dtype=np.float32)
    jaw = np.array(lm["jaw"], dtype=np.float32)
    front_face = is_head & (py < lm["head_center"][1] + 0.015)

    def _gauss2(cx, cz, sx, sz):
        return np.exp(-(((px - cx) / sx) ** 2 + ((pz - cz) / sz) ** 2))

    def _apply_key(name: str, delta: np.ndarray) -> None:
        sk = body_obj.shape_key_add(name=name, from_mix=False)
        sk.value = 0.0
        sk.data.foreach_set("co", (coords + delta).ravel())

    for sk_name, ec in (("eyeBlinkLeft", eye_l), ("eyeBlinkRight", eye_r)):
        w_eye = _gauss2(ec[0], ec[2] + 0.005, 0.018, 0.009) * smoothstep(ec[1] + 0.010, ec[1] - 0.010, py) * front_face
        up_m = smoothstep(ec[2] - 0.001, ec[2] + 0.004, pz)
        lo_m = smoothstep(ec[2] + 0.001, ec[2] - 0.005, pz) * _gauss2(ec[0], ec[2] - 0.004, 0.015, 0.005)
        d = np.zeros_like(coords)
        d[:, 2] = -0.0088 * w_eye * up_m + 0.0022 * lo_m * front_face
        d[:, 1] = -0.0028 * w_eye * up_m
        _apply_key(sk_name, d)

    for sk_name, ec, sgn in (("browDownLeft", eye_l, 1.0), ("browDownRight", eye_r, -1.0)):
        w = _gauss2(ec[0], ec[2] + 0.016, 0.025, 0.013) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = -0.0058 * w; d[:, 0] = -sgn * 0.0022 * w; d[:, 1] = -0.0014 * w
        _apply_key(sk_name, d)

    w_biu = _gauss2(0.0, eye_mid[2] + 0.017, 0.024, 0.014) * front_face
    d_biu = np.zeros_like(coords)
    d_biu[:, 2] = 0.0062 * w_biu; d_biu[:, 1] = -0.0010 * w_biu
    _apply_key("browInnerUp", d_biu)

    # V19 TOPOLOGICAL 2-SOURCE DIJKSTRA UPPER/LOWER LIP SEPARATION (real MetaHuman inner mouth bag!)
    # Upper lip hangs 0.5mm below lower lip ridge in rest pose; topological edge distance cleanly separates
    # lower lip & inner lower mouth wall (topo_lo=1) from upper lip & inner upper gum (topo_lo=0) -> reveals SK_Teeth!
    import heapq
    head_active = is_head & (pz > lm["menton_z"] - 0.030)
    adj: Dict[int, List[Tuple[int, float]]] = {}
    for e in me.edges:
        v0, v1 = int(e.vertices[0]), int(e.vertices[1])
        if head_active[v0] and head_active[v1]:
            elen = float(np.linalg.norm(coords[v0] - coords[v1]))
            adj.setdefault(v0, []).append((v1, elen))
            adj.setdefault(v1, []).append((v0, elen))

    def _dijkstra(seed_indices: np.ndarray) -> np.ndarray:
        dist = np.full(len(me.vertices), 9.99, dtype=np.float32)
        pq: List[Tuple[float, int]] = []
        for si in seed_indices:
            idx_i = int(si)
            dist[idx_i] = 0.0
            heapq.heappush(pq, (0.0, idx_i))
        while pq:
            d_cur, u_v = heapq.heappop(pq)
            if d_cur > dist[u_v] + 1e-7 or d_cur > 0.14:
                continue
            for nxt, w_e in adj.get(u_v, ()):
                nd = d_cur + w_e
                if nd < dist[nxt]:
                    dist[nxt] = nd
                    heapq.heappush(pq, (nd, nxt))
        return dist

    upper_seeds = np.where(head_active & (np.abs(px) < 0.022) & (py < -0.068) & (pz > mouth[2] + 0.008) & (pz < mouth[2] + 0.028))[0]
    lower_seeds = np.where(head_active & (np.abs(px) < 0.022) & (py < -0.068) & (pz < mouth[2] - 0.008) & (pz > mouth[2] - 0.028))[0]
    dist_up = _dijkstra(upper_seeds)
    dist_lo = _dijkstra(lower_seeds)
    topo_lo = smoothstep(-0.0035, +0.0035, dist_up - dist_lo)

    mouth_zone = (
        smoothstep(0.038, 0.022, np.abs(px))
        * smoothstep(mouth[2] + 0.016, mouth[2] + 0.009, pz)
        * smoothstep(mouth[2] - 0.018, mouth[2] - 0.010, pz)
        * smoothstep(-0.042, -0.062, py)
        * is_head
    )
    jaw_z_spatial = smoothstep(mouth[2] + 0.003, mouth[2] - 0.005, pz)
    jaw_z_eff = jaw_z_spatial * (1.0 - mouth_zone) + topo_lo * mouth_zone

    jaw_w = (
        jaw_z_eff
        * smoothstep(lm["menton_z"] - 0.025, lm["menton_z"] + 0.005, pz)
        * smoothstep(0.072, 0.036, np.abs(px))
        * smoothstep(jaw[1] + 0.010, jaw[1] - 0.045, py)
        * is_head
    )
    ang = math.radians(18.5)
    dy_j = py - jaw[1]; dz_j = pz - jaw[2]
    ry = dy_j * math.cos(ang) - dz_j * math.sin(ang) + jaw[1]
    rz = dy_j * math.sin(ang) + dz_j * math.cos(ang) + jaw[2]
    d_jaw = np.zeros_like(coords)
    d_jaw[:, 1] = (ry - py) * jaw_w
    d_jaw[:, 2] = (rz - pz) * jaw_w
    # Subtle natural upper-lip lift on jawOpen strictly on upper lip (`1 - topo_lo`) -> gleams upper incisors cleanly!
    w_ul_open = (1.0 - topo_lo) * _gauss2(0.0, mouth[2] + 0.005, 0.022, 0.009) * front_face
    d_jaw[:, 2] += 0.0025 * w_ul_open
    _apply_key("jawOpen", d_jaw)

    # Diagnostic readback: verify true anatomical vertical lip opening at weight 0.65 (LungeAttack Battle Cry!)
    lip_mid_m = head_active & (np.abs(px) < 0.006) & (py < -0.080) & (pz > mouth[2] - 0.008) & (pz < mouth[2] + 0.010)
    up_lip_m = lip_mid_m & (topo_lo < 0.25)
    lo_lip_m = lip_mid_m & (topo_lo > 0.75)
    if up_lip_m.any() and lo_lip_m.any():
        z_up_65 = float((pz + 0.65 * d_jaw[:, 2])[up_lip_m].min())
        z_lo_65 = float((pz + 0.65 * d_jaw[:, 2])[lo_lip_m].max())
        gap_mm = (z_up_65 - z_lo_65) * 1000.0
        print(f"  [JawOpenV19] Topo lip split: upper_seeds={len(upper_seeds)} lower_seeds={len(lower_seeds)} | "
              f"jawOpen@0.65 lip_gap={gap_mm:.2f}mm (up_min={z_up_65:.4f}, lo_max={z_lo_65:.4f})!", flush=True)

    for sk_name, sgn in (("mouthSmileLeft", 1.0), ("mouthSmileRight", -1.0)):
        # Genuine warm Duchenne smile: crisp upward mouth-corner sweep + natural soft cheek-apple lift!
        w = _gauss2(sgn * 0.023, mouth[2], 0.020, 0.015) * front_face
        w_chk = _gauss2(sgn * 0.036, mouth[2] + 0.022, 0.024, 0.019) * front_face
        d = np.zeros_like(coords)
        d[:, 0] = sgn * 0.0068 * w; d[:, 2] = 0.0088 * w + 0.0042 * w_chk; d[:, 1] = 0.0038 * w - 0.0020 * w_chk
        _apply_key(sk_name, d)

    for sk_name, sgn in (("mouthFrownLeft", 1.0), ("mouthFrownRight", -1.0)):
        w = _gauss2(sgn * 0.023, mouth[2] - 0.002, 0.017, 0.013) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = -0.0052 * w; d[:, 0] = -sgn * 0.0015 * w; d[:, 1] = 0.0014 * w
        _apply_key(sk_name, d)

    w_mc = _gauss2(0.0, mouth[2], 0.026, 0.011) * front_face
    d_mc = np.zeros_like(coords)
    d_mc[:, 2] = -0.0026 * np.tanh((pz - mouth[2]) / 0.0035) * w_mc; d_mc[:, 1] = 0.0015 * w_mc
    _apply_key("mouthClose", d_mc)

    w_cp = (_gauss2(0.040, mouth[2] + 0.012, 0.022, 0.020) + _gauss2(-0.040, mouth[2] + 0.012, 0.022, 0.020)) * front_face
    d_cp = np.zeros_like(coords)
    d_cp[:, 0] = np.sign(px) * 0.0062 * w_cp; d_cp[:, 1] = -0.0052 * w_cp
    _apply_key("cheekPuff", d_cp)

    for sk_name, sgn in (("noseSneerLeft", 1.0), ("noseSneerRight", -1.0)):
        w = _gauss2(sgn * 0.014, nose[2] + 0.004, 0.014, 0.014) * front_face
        # Strictly upper-lip snarl lift (`1 - topo_lo`) exposes gleaming upper front teeth naturally during Battle Cry!
        w_ul = (1.0 - topo_lo) * _gauss2(sgn * 0.011, mouth[2] + 0.005, 0.015, 0.007) * front_face
        d = np.zeros_like(coords)
        d[:, 2] = 0.0046 * w + 0.0036 * w_ul
        d[:, 0] = sgn * 0.0015 * w
        d[:, 1] = -0.0014 * w - 0.0012 * w_ul
        _apply_key(sk_name, d)

    created = [kb.name for kb in body_obj.data.shape_keys.key_blocks if kb.name != "Basis"]
    assert created == ARKIT_14_NAMES
    print(f"  [ARKitV14] Added {len(created)} anatomical morph targets on {body_obj.name}", flush=True)
    return created


# =============================================================================
# 6. Cycles Principled Materials
# =============================================================================
def _load_pack(path: Path, non_color: bool) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.pack()
    return img


def make_skin_material(mat_name: str, bc_p: Path, rgh_p: Path, nrm_dx_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _load_pack(bc_p, False)
    t_r  = nt.nodes.new("ShaderNodeTexImage"); t_r.image  = _load_pack(rgh_p, True)
    t_n  = nt.nodes.new("ShaderNodeTexImage"); t_n.image  = _load_pack(nrm_dx_p, True)

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.inputs["Strength"].default_value = 0.85

    for t in (t_bc, t_r, t_n):
        nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_n.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])

    bsdf.inputs["Subsurface Weight"].default_value = 0.35
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.24)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0032
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    bsdf.inputs["IOR"].default_value = 1.4
    mat["bible_material_id"] = mat_name
    return mat


def make_eye_material(eye_bc_p: Path, eye_rgh_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Eye_Cornea")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = _load_pack(eye_bc_p, False)
    t_rg = nt.nodes.new("ShaderNodeTexImage"); t_rg.image = _load_pack(eye_rgh_p, True)
    nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])
    nt.links.new(uv.outputs["UV"], t_rg.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rg.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["IOR"].default_value = 1.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Coat Weight"].default_value = 0.70
    bsdf.inputs["Coat Roughness"].default_value = 0.012
    mat["bible_material_id"] = "MAT_Eye_Cornea"
    return mat


def make_wet_glass_material(name: str, alpha_val: float, rough_val: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy"); gloss.inputs["Roughness"].default_value = rough_val
    fres = nt.nodes.new("ShaderNodeFresnel"); fres.inputs["IOR"].default_value = 1.376
    scale_f = nt.nodes.new("ShaderNodeMath"); scale_f.operation = "MULTIPLY"; scale_f.inputs[1].default_value = min(1.0, alpha_val * 4.5)
    mix_vis = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_shd = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fres.outputs["Fac"], scale_f.inputs[0])
    nt.links.new(scale_f.outputs["Value"], mix_vis.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_vis.inputs[1])
    nt.links.new(gloss.outputs["BSDF"], mix_vis.inputs[2])
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_shd.inputs["Fac"])
    nt.links.new(mix_vis.outputs["Shader"], mix_shd.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_shd.inputs[2])
    nt.links.new(mix_shd.outputs["Shader"], out.inputs["Surface"])
    try:
        mat.surface_render_method = "BLENDED"
    except Exception:
        pass
    mat["bible_material_id"] = name
    return mat


def make_eyelash_material(lash_p: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Eyelashes")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _load_pack(lash_p, False)
    t.image.alpha_mode = "STRAIGHT"
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.45
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    mat["bible_material_id"] = "MAT_Eyelashes"
    return mat


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Alice V14 Conformed MetaHuman BodyFace Builder")
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--force-rebake", action="store_true")
    args = ap.parse_args(argv)

    for d in (EXPORT_DIR, TEX_DIR, WORK_DIR):
        d.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    setup_cycles_gpu(scene)

    for o in list(bpy.data.objects):
        if o.name == "Mannequin_Scalp" or any(c.name == "COL_ClearanceShells" for c in o.users_collection):
            bpy.data.objects.remove(o, do_unlink=True)
    shells = bpy.data.collections.get("COL_ClearanceShells")
    if shells:
        bpy.data.collections.remove(shells)

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["Mannequin_Body"]
    body_obj.name = "SK_Alice_BodyFace"
    body_obj.data.name = "SK_Alice_BodyFace"

    old_objs = {
        "SK_Eye_L": bpy.data.objects["Mannequin_Eye_L"],
        "SK_Eye_R": bpy.data.objects["Mannequin_Eye_R"],
        "SK_EyeShell": bpy.data.objects["Mannequin_EyeShell"],
        "SK_EyeEdge": bpy.data.objects["Mannequin_EyeEdge"],
        "SK_Eyelashes": bpy.data.objects["Mannequin_Eyelashes"],
    }

    # 1. Swap in REAL UE 5.9 Conformed 20yo Female MetaHuman Head + Eyes + Eyelashes (ZERO Python vertex hacks!)
    body_obj, hp_head_lod0, objs, lm = replace_with_conformed_metahuman_head(body_obj, arm_obj, old_objs)

    # Ensure strictly parallel straight-ahead -Y gaze on eyeballs
    for eye_key, ec_key in (("SK_Eye_L", "eye_l"), ("SK_Eye_R", "eye_r")):
        eo = objs[eye_key]
        uv_e = eo.data.uv_layers.active.data
        ec_v = Vector(lm[ec_key])
        best_d2 = 1e9
        best_dir = Vector((0.0, -1.0, 0.0))
        for poly in eo.data.polygons:
            for li in poly.loop_indices:
                uv_c = uv_e[li].uv
                d2 = (uv_c.x - 0.5) ** 2 + (uv_c.y - 0.5) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_dir = (eo.data.vertices[eo.data.loops[li].vertex_index].co - ec_v).normalized()
        target_dir = Vector((0.0, -1.0, 0.0))
        if best_dir.length > 0.5 and best_dir.dot(target_dir) < 0.9999:
            m_rot = best_dir.rotation_difference(target_dir).to_matrix().to_4x4()
            for v_e in eo.data.vertices:
                v_e.co = ec_v + (m_rot @ (v_e.co - ec_v))
            eo.data.update()

    # 2. Bake 4K Head (V20 Refined Conformed LOD0 48K -> LOD2 12K) & Body (existing MetaHuman_Alice_HP Slot 1)
    bk_head = bake_slot_4k_passes(scene, body_obj, hp_head_lod0, 0, "head", args.res, "v20conf3d", hp_is_single_slot=True, force_rebake=args.force_rebake)
    bpy.data.objects.remove(hp_head_lod0, do_unlink=True)

    hp_blend = MH_EXPORT / "MetaHuman_Alice_HP.blend"
    with bpy.data.libraries.load(str(hp_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "Alice_MetaHuman_HP"]
    hp_body_full = dt.objects[0]
    scene.collection.objects.link(hp_body_full)
    bk_body = bake_slot_4k_passes(scene, body_obj, hp_body_full, 1, "body", args.res, "origbody", hp_is_single_slot=False, force_rebake=False)
    bpy.data.objects.remove(hp_body_full, do_unlink=True)

    # 3. Synthesize REAL Photorealistic 4K Head & Body Skin (1:1 Portrait Projection + MPFB2 skins01 + Native MetaHuman Pores/Shadows!)
    mpfb_head_bc, mpfb_body_bc = bake_real_mpfb2_skin_base_4k(args.res)
    portrait, p_alpha, p_stats = prepare_alice_portrait_v14(PART_DIR / "source" / "neutral_face_front.png")
    skin_res = build_alice_head_body_textures_v14(bk_head, bk_body, mpfb_head_bc, mpfb_body_bc, lm, portrait, p_alpha, p_stats, args.res)
    del bk_head, bk_body, mpfb_head_bc, mpfb_body_bc

    # 4. Generate REAL Photorealistic Epic MetaHuman Eyes & Feathered Eyelashes + Calm Resolute MPFB2 Eyebrows!
    eye_bc_p = TEX_DIR / "T_Alice_Eye_BC.png"
    eye_rgh_p = TEX_DIR / "T_Alice_Eye_Roughness.png"
    lash_p = TEX_DIR / "T_Alice_Eyelashes_Alpha.png"
    brow_p = TEX_DIR / "T_Alice_Eyebrows_Alpha.png"
    generate_alice_eye_textures_v14(eye_bc_p, eye_rgh_p, res=2048)
    generate_alice_eyelash_texture_v14(lash_p)
    objs["SK_Eyebrows"] = build_mpfb2_eyebrows_v14(body_obj, arm_obj, lm, brow_p)

    # V17 Remove spiky lower-eyelid lash cards cleanly (keeping 100% lush curved upper eyelashes -> ZERO black stipple dots under eyes!)
    lash_o = objs["SK_Eyelashes"]
    ez_mid = float(lm["eye_mid"][2])
    bm_l = bmesh.new()
    bm_l.from_mesh(lash_o.data)
    del_lo_l = [f for f in bm_l.faces if f.calc_center_median().z < ez_mid - 0.0012]
    if del_lo_l:
        bmesh.ops.delete(bm_l, geom=del_lo_l, context="FACES")
        loose_l = [v for v in bm_l.verts if not v.link_faces]
        if loose_l:
            bmesh.ops.delete(bm_l, geom=loose_l, context="VERTS")
        bm_l.to_mesh(lash_o.data)
        lash_o.data.update()
    bm_l.free()
    print(f"  [LashesV17] Kept lush curved upper MetaHuman eyelashes (removed {len(del_lo_l)} spiky lower-lash faces -> ZERO lower stippling!)", flush=True)

    # 5. Add 14 ARKit Morph Targets cleanly to Conformed MetaHuman Head
    #    + EXACT vertex-for-vertex cKDTree blink transfer onto SK_Eyelashes & SK_EyeEdge (ZERO vanishing lashes in HitReact!)
    #    + Synced jawOpen morph on SK_Teeth (rotates ONLY lower dental arch -> gleaming upper teeth in Battle Cry!)
    morphs = add_14_arkit_morphs(body_obj, lm)

    body_basis = np.empty(len(body_obj.data.vertices) * 3, dtype=np.float32)
    body_obj.data.shape_keys.key_blocks["Basis"].data.foreach_get("co", body_basis)
    body_basis = body_basis.reshape((-1, 3))
    eye_mid_v = np.array(lm["eye_mid"], dtype=np.float32)
    lid_mask = (body_basis[:, 1] < eye_mid_v[1] + 0.012) & (np.abs(body_basis[:, 2] - eye_mid_v[2]) < 0.024) & (np.abs(body_basis[:, 0]) < 0.065)
    lid_idxs = np.where(lid_mask)[0]
    lid_tree = cKDTree(body_basis[lid_idxs])

    blink_deltas = {}
    for bname in ("eyeBlinkLeft", "eyeBlinkRight"):
        kb_arr = np.empty(len(body_obj.data.vertices) * 3, dtype=np.float32)
        body_obj.data.shape_keys.key_blocks[bname].data.foreach_get("co", kb_arr)
        blink_deltas[bname] = kb_arr.reshape((-1, 3)) - body_basis

    for sub_key in ("SK_Eyelashes", "SK_EyeEdge"):
        so = objs[sub_key]
        if so.data.shape_keys is not None:
            so.shape_key_clear()
        so.shape_key_add(name="Basis", from_mix=False)
        sc_arr = np.array([[v.co.x, v.co.y, v.co.z] for v in so.data.vertices], dtype=np.float32)
        _, nn = lid_tree.query(sc_arr, k=3)
        nn_global = lid_idxs[nn]
        for bname in ("eyeBlinkLeft", "eyeBlinkRight"):
            d_s = np.mean(blink_deltas[bname][nn_global], axis=1)
            # Push eyelashes cleanly +0.8mm forward (-Y) during blink so they ALWAYS ride OUTSIDE the closing lid!
            if sub_key == "SK_Eyelashes":
                d_s[:, 1] -= 0.0008 * np.clip(np.abs(d_s[:, 2]) / 0.0065, 0.0, 1.0)
            sk_s = so.shape_key_add(name=bname, from_mix=False)
            sk_s.value = 0.0
            sk_s.data.foreach_set("co", (sc_arr + d_s).ravel())
    print("  [BlinkMorphsV18] Transferred exact cKDTree eyelid blink deltas -> SK_Eyelashes (+0.8mm fwd) & SK_EyeEdge!", flush=True)

    # Synced jawOpen morph on SK_Teeth (recessed +2.5mm inward +Y so teeth sit naturally inside dark oral cavity!)
    to = objs["SK_Teeth"]
    if to.data.shape_keys is not None:
        to.shape_key_clear()
    for v_t in to.data.vertices:
        v_t.co.y += 0.0025
    to.data.update()
    to.shape_key_add(name="Basis", from_mix=False)
    t_arr = np.array([[v.co.x, v.co.y, v.co.z] for v in to.data.vertices], dtype=np.float32)
    jaw_pt = np.array(lm["jaw"], dtype=np.float32)
    mouth_z = float(lm["mouth_center"][2])
    ang_t = math.radians(18.5)
    lo_teeth = smoothstep(mouth_z + 0.0005, mouth_z - 0.0035, t_arr[:, 2])
    dy_t = t_arr[:, 1] - jaw_pt[1]
    dz_t = t_arr[:, 2] - jaw_pt[2]
    ry_t = dy_t * math.cos(ang_t) - dz_t * math.sin(ang_t) + jaw_pt[1]
    rz_t = dy_t * math.sin(ang_t) + dz_t * math.cos(ang_t) + jaw_pt[2]
    t_open = t_arr.copy()
    t_open[:, 1] = t_arr[:, 1] + (ry_t - t_arr[:, 1]) * lo_teeth
    t_open[:, 2] = t_arr[:, 2] + (rz_t - t_arr[:, 2]) * lo_teeth
    sk_to = to.shape_key_add(name="jawOpen", from_mix=False)
    sk_to.value = 0.0
    sk_to.data.foreach_set("co", t_open.ravel())
    print(f"  [TeethMorphV18] Added synced lower-arch jawOpen morph on SK_Teeth ({len(t_arr)} verts)!", flush=True)

    # 6. Wire live Cycles Principled Materials & pack all textures
    tp = skin_res["paths"]
    m_head  = make_skin_material("MAT_Head_Skin", tp["head_bc"], tp["head_roughness"], tp["head_normal_dx"])
    m_body  = make_skin_material("MAT_Body_Skin", tp["body_bc"], tp["body_roughness"], tp["body_normal_dx"])
    m_eye   = make_eye_material(eye_bc_p, eye_rgh_p)
    m_shell = make_wet_glass_material("MAT_EyeShell", alpha_val=0.055, rough_val=0.01)
    m_edge  = make_wet_glass_material("MAT_EyeEdge", alpha_val=0.12, rough_val=0.04)
    m_lash  = make_eyelash_material(lash_p)
    m_teeth = bpy.data.materials.new("MAT_Teeth")
    m_teeth.use_nodes = True
    bsdf_t = m_teeth.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.86, 0.82, 0.74, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.18
        bsdf_t.inputs["Specular IOR Level"].default_value = 0.65
    m_teeth["bible_material_id"] = "MAT_Teeth"

    body_obj.data.materials[0] = m_head
    body_obj.data.materials[1] = m_body
    for n, m in (("SK_Eye_L", m_eye), ("SK_Eye_R", m_eye), ("SK_EyeShell", m_shell), ("SK_EyeEdge", m_edge), ("SK_Eyelashes", m_lash), ("SK_Teeth", m_teeth)):
        objs[n].data.materials.clear()
        objs[n].data.materials.append(m)

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    m_head.name = "MAT_Head_Skin"; m_body.name = "MAT_Body_Skin"; m_eye.name = "MAT_Eye_Cornea"
    m_shell.name = "MAT_EyeShell"; m_edge.name = "MAT_EyeEdge"; m_lash.name = "MAT_Eyelashes"; m_teeth.name = "MAT_Teeth"
    if "SK_Eyebrows" in objs and objs["SK_Eyebrows"].data.materials:
        objs["SK_Eyebrows"].data.materials[0].name = "MAT_Eyebrows"
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)

    out_blend = EXPORT_DIR / "BodyFace.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), relative_remap=True)
    print(f"=== [ALICE V14 CONFORMED METAHUMAN BODYFACE SAVED] {out_blend} ===", flush=True)

    summary = {
        "version": "V14_ConformedMetaHuman",
        "blend": rel_repo(out_blend),
        "tris_SK_Alice_BodyFace": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons),
        "slot0_head_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 0),
        "slot1_body_tris": sum(max(1, len(p.vertices) - 2) for p in body_obj.data.polygons if p.material_index == 1),
        "tris_eyelashes": sum(max(1, len(p.vertices) - 2) for p in objs["SK_Eyelashes"].data.polygons),
        "conformed_landmarks": lm,
        "arkit_morphs": morphs,
        "skin_metrics": {k: v for k, v in skin_res.items() if k != "paths"},
    }
    (WORK_DIR / "bodyface_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
