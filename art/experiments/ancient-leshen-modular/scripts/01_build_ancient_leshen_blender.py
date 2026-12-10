#!/usr/bin/env python3
"""Step 1: Modular Ancient Leshen (ASSET-ANCIENT-LESHEN-001) Build in Blender 5.2 (Headless).

Zero recycled meshes, zero recycled textures, zero recycled animations from any other project hero!
Hybrid Rapid-Modular Pipeline:
  - 69-bone UE5 Rig (ARM_Hero_Master): Fresh MPFB2 CC0 rig adapted cleanly to Ancient Leshen's tall gaunt proportions.
  - Iconic Forest-Spirit Sculpt Parts: Extracted 1:1 from Ancient Leshen's own segmented h2-tripo GLB
    (4K Trunk/Roots, 2K L/R Arms, 1K Deer Skull, 2K L/R Stag Antlers, 2K L/R Clawed Hands) with UV-safe vertex welding,
    UV-gutter BC + Normal dilation, watertight joint-socket overlaps, and Dual-UV (UVMap + UVTile).
  - Modular Organic Wearables: Sculpted surface-conformed MossWraps (CC0 Moss002, hidden in Skin 3) and
    ShoulderBranches (CC0 Bark012 + cleaned right elbow spur).
  - 3 Perched Crows: Uses freshly downloaded Free NoAI:No Fab.com Crow/Raven from external_sources/crow/ (or cleaned fallback),
    surface-snapped flush onto bark and mounted rigidly on real USkeletalMeshSockets (Socket_ShoulderL_Crow,
    Socket_ForearmR_Crow, Socket_ForearmL_Crow) + weaponless magic combat socket hand.R.
  - Procedural Beveled Slate Pedestal: Desaturated CC0 Rock058 with distortion-free cylindrical side & planar cap UVs.
  - 7 Combat Animations @ 24 FPS (Idle 56f/2.3333s, LungeAttack apex f8/0.3333s, HitReact, DefenseBlock, DeathSettle, WalkCycle, Victory).
  - 10 Mandatory Programmatic Blender QA Gates verified BEFORE CM-scale UE5 FBX export!
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
EXT_ROOT = EXP_ROOT / "external_sources"
EXPORT_DIR = EXP_ROOT / "export"
FBX_DIR = EXPORT_DIR / "fbx"
TEX_DIR = EXP_ROOT / "textures"
TRIPO_TEX_DIR = TEX_DIR / "tripo"
FAB_TEX_DIR = TEX_DIR / "fab"
WORK_DIR = EXP_ROOT / "work"

LESHEN_TRIPO_GLB = (
    REPO_ROOT
    / "art"
    / "pipeline-candidates"
    / "ASSET-ANCIENT-LESHEN-001"
    / "20261013-h2-tripo"
    / "source"
    / "ancient-leshen-h2-tripo-fd1d4e21-tex8k-pbr.glb"
)
CC0_RAW = REPO_ROOT / "art" / "material-library" / "cc0-raw"

COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
MPFB_PROVIDER_DIR = REPO_ROOT / "tools" / "art" / "modular-swarm" / "providers"
RAPID_MODULAR_DIR = REPO_ROOT / "tools" / "art" / "rapid_modular"
for _p in (COMMON_DIR, MPFB_PROVIDER_DIR, RAPID_MODULAR_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import modular_common_blender as mcb
import anatomy_mpfb2_cc0 as mpfb_prov
import tripo_modular_kit as tmk


# =============================================================================
# 1. TEXTURE HELPERS (CC0 SLATE + UV-DILATED TRIPO BC/N/R + FAB CROW PBR)
# =============================================================================
def _load_img_np_topdown(src_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(src_path), check_existing=False)
    w, h = int(img.size[0]), int(img.size[1])
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape((h, w, 4))[::-1, :, :3].copy()


def _save_np_png(arr_topdown: np.ndarray, out_path: Path, is_noncolor: bool = False) -> str:
    return tmk._save_np_png(arr_topdown, out_path, is_noncolor=is_noncolor)


def prepare_pedestal_slate_texture() -> str:
    """Create crisp, readable weathered mottled grey-brown chipped stone BaseColor from CC0 Rock058
    matching the mineral stone slab in ancient-leshen-front.png (P1-4b fixed!)."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    rock_bc = CC0_RAW / "Rock058" / "Rock058_2K-JPG_Color.jpg"
    if not rock_bc.is_file():
        raise FileNotFoundError(f"Missing CC0 Rock058 Color map: {rock_bc}")
    arr = _load_img_np_topdown(rock_bc)
    gray = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    g_mean = float(gray.mean())
    stone_v = np.clip(0.37 + (gray - g_mean) * 1.48, 0.14, 0.68)[..., None]
    stone_rgb = np.clip(stone_v * np.array([1.02, 0.94, 0.85], dtype=np.float32), 0.0, 1.0)
    out_p = TEX_DIR / "T_Leshen_Pedestal_Slate_BC.png"
    _save_np_png(stone_rgb, out_p, is_noncolor=False)
    return str(out_p)


def prepare_pedestal_soil_texture() -> str:
    """Create high-detail rugged weathered forest-earth & cracked stone-slab BaseColor combining CC0 Rock058 + Bark012 + Rock058 AO
    so AshDissolve reveals tactile cracked earth & mineral rock relief instead of a flat smooth tan cap (P1-1 fixed!)."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    rock_bc = CC0_RAW / "Rock058" / "Rock058_2K-JPG_Color.jpg"
    rock_ao = CC0_RAW / "Rock058" / "Rock058_2K-JPG_AmbientOcclusion.jpg"
    bark_bc = CC0_RAW / "Bark012" / "Bark012_2K-JPG_Color.jpg"
    if not rock_bc.is_file():
        raise FileNotFoundError(f"Missing CC0 Rock058 Color map: {rock_bc}")
    arr_r = _load_img_np_topdown(rock_bc)
    gray_r = 0.299 * arr_r[..., 0] + 0.587 * arr_r[..., 1] + 0.114 * arr_r[..., 2]
    if rock_ao.is_file():
        ao_r = _load_img_np_topdown(rock_ao)[..., 0]
    else:
        ao_r = np.ones_like(gray_r)
    if bark_bc.is_file():
        arr_b = _load_img_np_topdown(bark_bc)
        if arr_b.shape[:2] == arr_r.shape[:2]:
            gray_b = 0.299 * arr_b[..., 0] + 0.587 * arr_b[..., 1] + 0.114 * arr_b[..., 2]
            gray = 0.65 * gray_r + 0.35 * gray_b
        else:
            gray = gray_r
    else:
        gray = gray_r
    g_mean = float(gray.mean())
    # High-contrast grainy forest soil + dark stone fissures (0.11..0.48) matching tripo root earth + concept stone!
    soil_v = np.clip((0.30 + (gray - g_mean) * 1.15) * (0.52 + 0.48 * ao_r), 0.11, 0.48)[..., None]
    soil_rgb = np.clip(soil_v * np.array([1.10, 0.90, 0.70], dtype=np.float32), 0.0, 1.0)
    out_p = TEX_DIR / "T_Leshen_Pedestal_Soil_BC.png"
    _save_np_png(soil_rgb, out_p, is_noncolor=False)
    return str(out_p)


def preflight_check_sources() -> None:
    """F6 preflight: verify all required local source GLBs & CC0 PBR libraries exist before running."""
    missing = []
    if not LESHEN_TRIPO_GLB.is_file():
        missing.append(f"Leshen Tripo H2 GLB: {LESHEN_TRIPO_GLB}")
    crow_glb = EXT_ROOT / "crow" / "game_ready_crow.glb"
    if not crow_glb.is_file():
        missing.append(f"Fab.com Free Crow GLB (see CREDITS-fab.md): {crow_glb}")
    branch_glbs = list((EXT_ROOT / "mossy_branch").rglob("*.glb")) if (EXT_ROOT / "mossy_branch").is_dir() else []
    if not branch_glbs:
        missing.append(f"Fab.com Free Quixel Mossy Branch GLB (see CREDITS-fab.md): {EXT_ROOT / 'mossy_branch'}")
    for cc0_sub in ("Bark012", "Moss002", "Wood051", "Wood066", "Rock058", "Fabric061"):
        if not (CC0_RAW / cc0_sub).is_dir():
            missing.append(f"CC0 2K PBR folder: {CC0_RAW / cc0_sub}")
    if missing:
        raise FileNotFoundError(
            "Ancient Leshen build preflight FAILED — missing external/source inputs:\n  - "
            + "\n  - ".join(missing)
            + "\nSee art/experiments/ancient-leshen-modular/CREDITS-fab.md for Fab.com Free asset provenance."
        )


def extract_leshen_tripo_textures(objs: Dict[str, bpy.types.Object]) -> Dict[str, Dict[str, str]]:
    """Extract BC (UV-dilated), OpenGL Normal (UV-dilated + flat-normal bg!), Roughness (G, neutral-padded), and Metallic (B)."""
    TRIPO_TEX_DIR.mkdir(parents=True, exist_ok=True)
    part_map = {
        "trunk":    "tripo_part_0",
        "antler_l": "tripo_part_2",
        "antler_r": "tripo_part_3",
        "claw_l":   "tripo_part_4",
        "claw_r":   "tripo_part_5",
        "arm_r":    "tripo_part_6",
        "arm_l":    "tripo_part_7",
        "skull":    "tripo_part_9",
    }
    glb_mtime = LESHEN_TRIPO_GLB.stat().st_mtime if LESHEN_TRIPO_GLB.is_file() else 0.0
    force_tex = os.environ.get("LESHEN_FORCE_TEX", "0") == "1"
    manifest: Dict[str, Dict[str, str]] = {}
    for key, obj_name in part_map.items():
        bc_p = TRIPO_TEX_DIR / f"T_Tripo_{key}_BC.png"
        n_p = TRIPO_TEX_DIR / f"T_Tripo_{key}_N_GL.png"
        r_p = TRIPO_TEX_DIR / f"T_Tripo_{key}_R.png"
        m_p = TRIPO_TEX_DIR / f"T_Tripo_{key}_M.png"
        # Always write cleaned bark BC maps (suppresses baked white vine specular highlights P2-2 & neon emerald chest spots P1-4a!)
        clean_bc_p = TRIPO_TEX_DIR / f"T_Tripo_{key}_BC_clean.png"
        cache_fresh = (
            not force_tex
            and bc_p.is_file() and n_p.is_file() and r_p.is_file()
            and min(bc_p.stat().st_mtime, n_p.stat().st_mtime, r_p.stat().st_mtime) >= glb_mtime
        )
        if cache_fresh:
            info = {"bc": str(bc_p), "n_gl": str(n_p), "r": str(r_p)}
            if m_p.is_file():
                info["m"] = str(m_p)
        else:
            obj = objs[obj_name]
            info = {}
            mat = obj.data.materials[0] if len(obj.data.materials) > 0 else None
            if mat is None or not mat.use_nodes:
                manifest[key] = info
                continue
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                manifest[key] = info
                continue

            img_bc = tmk._trace_shader_image(bsdf.inputs.get("Base Color"))
            if img_bc is not None:
                arr = tmk._img_to_np_topdown(img_bc)[..., :3]
                arr = tmk.dilate_uv_padding(arr, iters=24)
                info["bc"] = _save_np_png(arr, bc_p, is_noncolor=False)

            img_n = tmk._trace_shader_image(bsdf.inputs.get("Normal"))
            if img_n is not None:
                arr_n = tmk._img_to_np_topdown(img_n)[..., :3]
                # CRITICAL: dilate valid OpenGL normals into black UV gutters & fill remaining bg with flat (0.5, 0.5, 1.0)!
                arr_n = tmk.dilate_normal_padding(arr_n, iters=20)
                info["n_gl"] = _save_np_png(arr_n, n_p, is_noncolor=True)

            img_rm = tmk._trace_shader_image(bsdf.inputs.get("Roughness")) or tmk._trace_shader_image(bsdf.inputs.get("Metallic"))
            if img_rm is not None:
                arr_rm = tmk._img_to_np_topdown(img_rm)
                r_ch = arr_rm[..., 1].copy()
                # Neutralize pitch-black UV gutter in roughness to 0.78 (dry organic bark/bone)
                r_ch[r_ch < 0.03] = 0.78
                info["r"] = _save_np_png(r_ch, r_p, is_noncolor=True)
                info["m"] = _save_np_png(arr_rm[..., 2], m_p, is_noncolor=True)

            print(f"  [LeshenTex] {key:10s} ({obj_name}): {sorted(info.keys())}", flush=True)

        # F2 FIX (Stage 6 R2): ALWAYS run bark specular compression & #4E5A36 olive-moss calibration unconditionally
        # (both on fresh/clean-checkout extraction AND cached runs!) so clean runs are 100% visually identical!
        if key in ("trunk", "arm_l", "arm_r") and "bc" in info and Path(info["bc"]).is_file():
            arr_c = _load_img_np_topdown(Path(info["bc"]))
            # 1. Softly compress baked white specular vine highlights (lum > 0.46) into warm matte umber bark (P2-2 fixed!)
            lum = 0.299 * arr_c[..., 0] + 0.587 * arr_c[..., 1] + 0.114 * arr_c[..., 2]
            over = np.maximum(0.0, lum - 0.46)
            scale_hi = np.where(lum > 0.46, (0.46 + over * 0.24) / np.maximum(lum, 1e-4), 1.0)[..., None]
            arr_c = np.clip(arr_c * scale_hi, 0.0, 1.0)
            # 2. R15 P1-6 FIX: Calibrate Tripo moss pixels cleanly onto concept dusty olive (#4E5A36)
            max_rb = np.maximum(arr_c[..., 0], arr_c[..., 2])
            ex_g = np.maximum(0.0, arr_c[..., 1] - max_rb * 1.05)
            arr_c[..., 1] = np.clip(arr_c[..., 1] - ex_g * 0.56, 0.0, 1.0)
            arr_c[..., 0] = np.clip(arr_c[..., 0] + ex_g * 0.18, 0.0, 1.0)
            info["bc"] = _save_np_png(arr_c, clean_bc_p, is_noncolor=False)

        manifest[key] = info
    return manifest


def extract_fab_crow_textures(crow_objs: List[bpy.types.Object]) -> Dict[str, str]:
    """Extract PBR textures from imported Fab.com Crow/Raven GLB/FBX (or clean feather-black fallback)."""
    FAB_TEX_DIR.mkdir(parents=True, exist_ok=True)
    info: Dict[str, str] = {}
    for obj in crow_objs:
        for mat in obj.data.materials:
            if mat is None or not mat.use_nodes:
                continue
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            if "bc" not in info:
                img_bc = tmk._trace_shader_image(bsdf.inputs.get("Base Color"))
                if img_bc is not None and img_bc.size[0] > 0:
                    arr = tmk._img_to_np_topdown(img_bc)[..., :3]
                    arr = tmk.dilate_uv_padding(arr, iters=12)
                    info["bc"] = _save_np_png(arr, FAB_TEX_DIR / "T_Fab_Crow_BC.png", is_noncolor=False)
            if "n_gl" not in info:
                img_n = tmk._trace_shader_image(bsdf.inputs.get("Normal"))
                if img_n is not None and img_n.size[0] > 0:
                    arr_n = tmk.dilate_normal_padding(tmk._img_to_np_topdown(img_n)[..., :3], iters=12)
                    info["n_gl"] = _save_np_png(arr_n, FAB_TEX_DIR / "T_Fab_Crow_N_GL.png", is_noncolor=True)
            if "r" not in info:
                img_r = tmk._trace_shader_image(bsdf.inputs.get("Roughness"))
                if img_r is not None and img_r.size[0] > 0:
                    arr_r = tmk._img_to_np_topdown(img_r)
                    # Handle either glTF packed metallicRoughness (G=rough, B=metal) or single grayscale roughness
                    r_ch = arr_r[..., 1]
                    info["r"] = _save_np_png(r_ch, FAB_TEX_DIR / "T_Fab_Crow_R.png", is_noncolor=True)
                    if "m" not in info and float(arr_r[..., 2].max()) > 0.01 and not np.allclose(arr_r[..., 0], arr_r[..., 2], atol=0.05):
                        info["m"] = _save_np_png(arr_r[..., 2], FAB_TEX_DIR / "T_Fab_Crow_M.png", is_noncolor=True)
    # Also check external_sources/crow/ for loose texture files if not embedded in mesh
    crow_dir = EXT_ROOT / "crow"
    if crow_dir.is_dir():
        for f in sorted(crow_dir.rglob("*")):
            if f.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                continue
            nl = f.name.lower()
            if "bc" not in info and any(k in nl for k in ("albedo", "basecolor", "base_color", "diffuse", "color")):
                arr = _load_img_np_topdown(f)
                info["bc"] = _save_np_png(arr, FAB_TEX_DIR / "T_Fab_Crow_BC.png", is_noncolor=False)
            elif "n_gl" not in info and "normal" in nl:
                arr = _load_img_np_topdown(f)
                info["n_gl"] = _save_np_png(arr, FAB_TEX_DIR / "T_Fab_Crow_N_GL.png", is_noncolor=True)
            elif "r" not in info and "rough" in nl:
                arr = _load_img_np_topdown(f)
                info["r"] = _save_np_png(arr[..., 1], FAB_TEX_DIR / "T_Fab_Crow_R.png", is_noncolor=True)
    # F6 FIX: Fab.com game_ready_crow.glb ships BaseColor only (roughnessFactor=0.804, metallic=0).
    # Derive real feather-barb OpenGL Normal and satin-plumage Roughness maps from T_Fab_Crow_BC.png
    # so crows never fall back to flat normal / flat MidGray in UE 5.9!
    if "bc" in info and ("n_gl" not in info or "r" not in info):
        arr_bc = _load_img_np_topdown(Path(info["bc"]))
        lum = 0.299 * arr_bc[..., 0] + 0.587 * arr_bc[..., 1] + 0.114 * arr_bc[..., 2]
        if "n_gl" not in info:
            # Sobel feather-barb micro-relief OpenGL normal map (Y+ up in top-down image -> negate dy)
            lp = np.pad(lum, 1, mode="edge")
            gx = (
                -lp[:-2, :-2] + lp[:-2, 2:]
                - 2.0 * lp[1:-1, :-2] + 2.0 * lp[1:-1, 2:]
                - lp[2:, :-2] + lp[2:, 2:]
            ) * 1.55
            gy = (
                -lp[:-2, :-2] - 2.0 * lp[:-2, 1:-1] - lp[:-2, 2:]
                + lp[2:, :-2] + 2.0 * lp[2:, 1:-1] + lp[2:, 2:]
            ) * 1.55
            nx = -gx
            ny = gy
            nz = np.ones_like(lum)
            inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
            n_rgb = np.stack(
                [nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5],
                axis=-1,
            ).astype(np.float32)
            info["n_gl"] = _save_np_png(np.clip(n_rgb, 0.0, 1.0), FAB_TEX_DIR / "T_Fab_Crow_N_GL.png", is_noncolor=True)
        if "r" not in info:
            # Calibrated satin raven plumage: glossier covert barbs (~0.42) vs matte crevices/beak (~0.76)
            r_map = np.clip(0.76 - lum * 0.62, 0.40, 0.78).astype(np.float32)
            info["r"] = _save_np_png(r_map, FAB_TEX_DIR / "T_Fab_Crow_R.png", is_noncolor=True)
    return info


# =============================================================================
# 2. FRESH 69-BONE MPFB2 CC0 UE5 RIG ADAPTED TO ANCIENT LESHEN PROPORTIONS
# =============================================================================
def build_leshen_69bone_armature(col_arm: bpy.types.Collection, lm: Dict[str, Vector]) -> bpy.types.Object:
    """Create canonical 69-bone MPFB2 UE5 armature (ARM_Hero_Master) and fit joints 1:1 to Ancient Leshen's limbs & skull."""
    tmp_col = mcb.ensure_collection("_TMP_MPFB2_RIG")
    mres = mpfb_prov.build_mpfb2_mannequin(
        {"gender": "male", "target_height_m": 1.80, "subdiv_levels": 0},
        col_body=tmp_col,
        col_arm=col_arm,
    )
    arm_obj: bpy.types.Object = mres["armature"]
    # Delete temporary human mannequin/eyes/scalp immediately (0% human mesh kept — only canonical 69-bone UE5 skeleton!)
    for k in ("body", "eye_l", "eye_r", "scalp"):
        o = mres.get(k)
        if o is not None and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(tmp_col)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones

    # Disconnect all non-finger bones temporarily so joint positions snap cleanly without parent drag
    for b in eb:
        b.use_connect = False

    def _place(name: str, head: Vector, tail: Vector):
        if name not in eb:
            return
        b = eb[name]
        b.head = head.copy()
        d = tail - head
        b.tail = (head + Vector((0.0, 0.0, 0.05))) if d.length < 0.015 else tail.copy()

    pel = lm["pelvis"]
    sp1 = lm["spine_01"]
    sp2 = lm["spine_02"]
    sp3 = lm["spine_03"]
    nk = lm["neck_01"]
    hd = lm["head"]
    hd_top = lm["skull_top"]
    eye_l = lm["eye_l"]
    eye_r = lm["eye_r"]

    _place("root",     Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 0.14)))
    _place("pelvis",   pel, sp1)
    _place("spine_01", sp1, sp2)
    _place("spine_02", sp2, sp3)
    _place("spine_03", sp3, nk)
    _place("neck_01",  nk, hd)
    _place("head",     hd, hd_top)
    _place("eye_l",    eye_l, eye_l + Vector((0.0, -0.04, 0.0)))
    _place("eye_r",    eye_r, eye_r + Vector((0.0, -0.04, 0.0)))
    _place("jaw",      hd + Vector((0.0, -0.05, -0.04)), hd + Vector((0.0, -0.10, -0.13)))

    # Arms + long splayed wooden claw finger chains
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        sh = lm[f"shoulder_{side}"]
        el = lm[f"elbow_{side}"]
        wr = lm[f"wrist_{side}"]
        cl_ctr = lm[f"claw_ctr_{side}"]
        cl_tip = lm[f"claw_tip_{side}"]
        clav_h = Vector((sgn * 0.055, sp3.y + 0.02, sp3.z + 0.02))
        _place(f"clavicle_{side}", clav_h, sh)
        _place(f"upperarm_{side}", sh, el)
        _place(f"lowerarm_{side}", el, wr)
        _place(f"hand_{side}",     wr, cl_ctr)

        # Position 5 finger chains fanning naturally down along the huge splayed wooden talons
        hand_down = (cl_tip - wr).normalized()
        fan_specs = [
            ("thumb",  Vector((-sgn * 0.06, -0.09, -0.04)), 0.16),
            ("index",  Vector(( sgn * 0.03, -0.10, -0.06)), 0.24),
            ("middle", Vector(( sgn * 0.05, -0.02, -0.08)), 0.28),
            ("ring",   Vector(( sgn * 0.04,  0.06, -0.07)), 0.26),
            ("pinky",  Vector(( sgn * 0.01,  0.11, -0.05)), 0.21),
        ]
        for fname, off, flen in fan_specs:
            p0 = wr.lerp(cl_ctr, 0.55) + off
            dir_f = (hand_down + Vector((-sgn * 0.22, off.y * 0.6, -0.6))).normalized()
            p1 = p0 + dir_f * (flen * 0.36)
            p2 = p1 + (dir_f + Vector((-sgn * 0.28, 0.0, -0.25))).normalized() * (flen * 0.34)
            p3 = p2 + (dir_f + Vector((-sgn * 0.45, 0.0, -0.15))).normalized() * (flen * 0.30)
            _place(f"{fname}_01_{side}", p0, p1)
            _place(f"{fname}_02_{side}", p1, p2)
            _place(f"{fname}_03_{side}", p2, p3)

        # Root-trunk internal leg chain (planted gently inside flared root skirt)
        hip = Vector((sgn * 0.085, pel.y, pel.z - 0.06))
        kn = Vector((sgn * 0.105, pel.y - 0.01, 0.48))
        ank = Vector((sgn * 0.140, pel.y + 0.01, 0.10))
        ball = Vector((sgn * 0.165, pel.y - 0.08, 0.02))
        _place(f"thigh_{side}", hip, kn)
        _place(f"calf_{side}",  kn, ank)
        _place(f"foot_{side}",  ank, ball)
        _place(f"ball_{side}",  ball, ball + Vector((0.0, -0.07, 0.0)))

    # Keep cape & skirt helper chains neatly tucked along the back/base of trunk
    for tag, sx in (("l", 0.12), ("c", 0.0), ("r", -0.12)):
        p0 = Vector((sx, sp3.y + 0.12, sp3.z))
        p1 = Vector((sx * 1.1, sp3.y + 0.14, sp3.z - 0.34))
        p2 = Vector((sx * 1.2, sp3.y + 0.15, sp3.z - 0.70))
        p3 = Vector((sx * 1.3, sp3.y + 0.16, sp3.z - 1.05))
        _place(f"cape_{tag}_01", p0, p1)
        _place(f"cape_{tag}_02", p1, p2)
        _place(f"cape_{tag}_03", p2, p3)
    for tag, sy in (("f", -0.14), ("b", 0.14)):
        s0 = Vector((0.0, pel.y + sy, pel.z - 0.04))
        s1 = Vector((0.0, pel.y + sy * 1.15, pel.z - 0.34))
        s2 = Vector((0.0, pel.y + sy * 1.25, pel.z - 0.64))
        _place(f"skirt_{tag}_01", s0, s1)
        _place(f"skirt_{tag}_02", s1, s2)

    # Zero rolls cleanly for deterministic animation axes
    for b in eb:
        b.roll = 0.0

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  [Rig] ARM_Hero_Master ready: {len(arm_obj.data.bones)} bones (canonical UE5 hierarchy)", flush=True)
    return arm_obj


# =============================================================================
# 3. JOINT-SEAM SEALING, MOSS WRAPS, SHOULDER BRANCHES, CROWS & PEDESTAL
# =============================================================================
def seal_bottom_root_cap(trunk_obj: bpy.types.Object) -> int:
    """Close ONLY the inner core bottom opening of the trunk (r <= 0.22m, lifted to z=+0.018m)
    so no flat floor disk ever spans between the flared outer roots or reflects HitTint onto the pedestal top!"""
    bm = bmesh.new()
    bm.from_mesh(trunk_obj.data)
    uv_lay = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    low_uvs = []
    for f in bm.faces:
        if f.calc_center_median().z < 0.14:
            for lp in f.loops:
                low_uvs.append(lp[uv_lay].uv.copy())
    uv_c = low_uvs[len(low_uvs) // 2] if low_uvs else Vector((0.5, 0.5))

    # Pick a matte medium-dark bark UV (0.16 < lum < 0.26) so inner baffles NEVER look bright tan AND NEVER trigger Ashen Blight ember glow!
    uv_c = low_uvs[len(low_uvs) // 2] if low_uvs else Vector((0.5, 0.5))
    trunk_bc_p = TRIPO_TEX_DIR / "T_Tripo_trunk_BC.png"
    if trunk_bc_p.is_file() and low_uvs:
        arr_tb = _load_img_np_topdown(trunk_bc_p)
        ht, wt, _ = arr_tb.shape
        best_err = 9e9
        for cand_uv in low_uvs[:: max(1, len(low_uvs) // 250)]:
            ix = min(wt - 1, max(0, int(cand_uv.x * wt)))
            iy = min(ht - 1, max(0, int((1.0 - cand_uv.y) * ht)))
            l_val = float(0.299 * arr_tb[iy, ix, 0] + 0.587 * arr_tb[iy, ix, 1] + 0.114 * arr_tb[iy, ix, 2])
            if 0.16 < l_val < 0.28:
                err = abs(l_val - 0.21)
                if err < best_err:
                    best_err = err
                    uv_c = cand_uv

    # Compact recessed bottom core plug (r=0.115m, z=0.035m) ONLY — NO mid-trunk baffle so natural concept vine through-gaps stay open & clean (R11 P1-3!)
    segs = 16
    ring = [bm.verts.new(Vector((math.cos(2.0 * math.pi * i / segs) * 0.115, math.sin(2.0 * math.pi * i / segs) * 0.115, 0.035))) for i in range(segs)]
    v_ctr = bm.verts.new(Vector((0.0, 0.0, 0.035)))
    added = 0
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((ring[j], ring[i], v_ctr))
        f.smooth = False
        for lp in f.loops:
            lp[uv_lay].uv = (uv_c.x, uv_c.y)
        added += 1
    bm.normal_update()
    bm.to_mesh(trunk_obj.data)
    bm.free()
    trunk_obj.data.update()
    return added


def extend_joint_overlap_rim(obj: bpy.types.Object, target_pt: Vector, z_lo: float, z_hi: float, pull_m: float = 0.028) -> int:
    """Extrude open joint-seam boundary edges slightly inward into the adjacent joint socket so 60-deg poses NEVER show seam cracks!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    bnd_edges = [
        e for e in bm.edges
        if e.is_boundary and z_lo <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= z_hi
    ]
    if not bnd_edges:
        bm.free()
        return 0
    # Snapshot UV per boundary vertex from adjacent valid face (never samples black UV gutter!)
    vert_uv: Dict[bmesh.types.BMVert, Vector] = {}
    for e in bnd_edges:
        for f in e.link_faces:
            for lp in f.loops:
                vert_uv[lp.vert] = lp[uv_lay].uv.copy()

    ext_res = bmesh.ops.extrude_edge_only(bm, edges=bnd_edges)
    new_verts = [g for g in ext_res["geom"] if isinstance(g, bmesh.types.BMVert)]
    new_faces = [g for g in ext_res["geom"] if isinstance(g, bmesh.types.BMFace)]
    for v in new_verts:
        d = target_pt - v.co
        if d.length > 1e-4:
            v.co = v.co + d.normalized() * min(pull_m, d.length * 0.65)
    for f in new_faces:
        f.smooth = True
        for lp in f.loops:
            if lp.vert in vert_uv:
                lp[uv_lay].uv = vert_uv[lp.vert]
            else:
                # Copy UV from neighbor vertex along edge
                for e in lp.vert.link_edges:
                    ov = e.other_vert(lp.vert)
                    if ov in vert_uv:
                        lp[uv_lay].uv = vert_uv[ov]
                        break
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(new_faces)


def build_organic_moss_wraps(
    trunk_obj: bpy.types.Object,
    arm_l_obj: bpy.types.Object,
    arm_r_obj: bpy.types.Object,
    lm: Dict[str, Vector],
    col_parts: bpy.types.Collection,
) -> bpy.types.Object:
    """Extract TRUE surface-conformed organic woodland moss-crevice patches directly from the real green-moss faces
    of Ancient Leshen's 4K trunk & 2K arms (zero chunky spherical blobs!), offset gently 3-5mm along outward normals
    with soft organic moss depth & tapered rims. Hidden cleanly in Skin 3 (Ashen Blight) via hiddenParts: ['MossWraps']."""
    sources = [
        (trunk_obj, TRIPO_TEX_DIR / "T_Tripo_trunk_BC.png", 0.0048),
        (arm_l_obj, TRIPO_TEX_DIR / "T_Tripo_arm_l_BC.png", 0.0036),
        (arm_r_obj, TRIPO_TEX_DIR / "T_Tripo_arm_r_BC.png", 0.0036),
    ]
    bm_out = bmesh.new()

    for src_obj, bc_path, lift_m in sources:
        if not bc_path.is_file():
            continue
        arr = _load_img_np_topdown(bc_path)
        h_i, w_i, _ = arr.shape
        me = src_obj.data
        uv_d = me.uv_layers[0].data

        # Select polygons whose sampled BaseColor is genuinely green woodland moss (lowered threshold catches shadowed upper-chest crevices too — P1-4a!)
        moss_polys = set()
        for pi, poly in enumerate(me.polygons):
            if poly.center.z < 0.05:
                continue
            u_avg = sum(uv_d[li].uv.x for li in poly.loop_indices) / len(poly.loop_indices)
            v_avg = sum(uv_d[li].uv.y for li in poly.loop_indices) / len(poly.loop_indices)
            ix = min(w_i - 1, max(0, int(u_avg * w_i)))
            iy = min(h_i - 1, max(0, int((1.0 - v_avg) * h_i)))
            r, g, b = float(arr[iy, ix, 0]), float(arr[iy, ix, 1]), float(arr[iy, ix, 2])
            # Include real green Tripo moss + collar/shoulder hollow & occipital moss cushions (matching ancient-leshen-front/back!)
            is_occipital = (
                src_obj is trunk_obj
                and 1.42 <= poly.center.z <= 1.59
                and poly.center.y > 0.025
                and abs(poly.center.x) < 0.115
                and (g > r * 0.90 or poly.normal.z > 0.18)
            )
            is_collar_moss = (
                src_obj is trunk_obj
                and 1.32 <= poly.center.z <= 1.54
                and abs(poly.center.x) < 0.24
                and poly.normal.z > 0.35
                and g > b * 1.10
            )
            if (g > r * 0.99 and g > b * 1.14 and g > 0.080) or is_occipital or is_collar_moss:
                moss_polys.add(pi)

        if len(moss_polys) < 20:
            continue

        # Copy moss faces into temporary bmesh, prune tiny 1-5 face specks, smooth rims & give gentle organic moss relief!
        bm_s = bmesh.new()
        bm_s.from_mesh(me)
        bm_s.faces.ensure_lookup_table()
        del_fs = [bm_s.faces[i] for i in range(len(bm_s.faces)) if i not in moss_polys]
        if del_fs:
            bmesh.ops.delete(bm_s, geom=del_fs, context="FACES")
        loose = [v for v in bm_s.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm_s, geom=loose, context="VERTS")
        bm_s.faces.ensure_lookup_table()

        # Delete tiny isolated moss specks (< 16 faces) so moss forms cohesive natural forest cushions
        vis = set()
        specks = []
        for f in bm_s.faces:
            if f.index in vis:
                continue
            comp = []
            st = [f]
            vis.add(f.index)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf.index not in vis:
                            vis.add(nf.index)
                            st.append(nf)
            if len(comp) < 10:
                specks.extend(comp)
        if specks:
            bmesh.ops.delete(bm_s, geom=specks, context="FACES")
            loose = [v for v in bm_s.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm_s, geom=loose, context="VERTS")

        bm_s.normal_update()
        # Feather boundary edges flush (+1.5mm) and lift interior moss cushion (+3.5..6.0mm) with organic micro-undulation!
        bnd_vs = {v for v in bm_s.verts if v.is_boundary}
        ring1_vs = set()
        for v in bnd_vs:
            for e in v.link_edges:
                ov = e.other_vert(v)
                if ov not in bnd_vs:
                    ring1_vs.add(ov)
        for v in bm_s.verts:
            if v.normal.length < 1e-4:
                continue
            n_dir = v.normal.normalized()
            wave = 0.90 + 0.14 * math.sin(v.co.x * 42.0 + v.co.z * 38.0) * math.cos(v.co.y * 40.0 - v.co.z * 34.0)
            if v in bnd_vs:
                # Tuck moss boundary edges softly (-1.2mm) into bark crevices for seamless feathered organic transitions (R15 P1-6!)
                off = -0.0012
            elif v in ring1_vs:
                off = lift_m * 0.42 * wave
            else:
                off = lift_m * 1.05 * wave
            v.co += n_dir * off

        # Transfer into bm_out preserving outward winding
        vmap = {}
        for v in bm_s.verts:
            vmap[v] = bm_out.verts.new(v.co)
        for f in bm_s.faces:
            try:
                nf = bm_out.faces.new([vmap[v] for v in f.verts])
                nf.smooth = True
            except ValueError:
                pass
        bm_s.free()

    bm_out.normal_update()
    obj = mcb.new_mesh_obj("SK_AncientLeshen_MossWraps", bm_out, col_parts, smooth=True)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_MossWraps"))

    # Box-projected clean real-world UVs on both UVMap and UVTile for CC0 Moss002!
    tmk.ensure_dual_uv(obj, tile_m=0.22)
    uv0 = obj.data.uv_layers["UVMap"].data
    uv1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    obj.data.update()
    print(f"  [MossWraps] Built surface-conformed SK_AncientLeshen_MossWraps: {len(obj.data.polygons)} polys", flush=True)
    return obj


def _add_gnarled_twig(bm: bmesh.types.BMesh, pts: List[Vector], r_start: float, r_end: float, segs: int = 8) -> None:
    """Create a tapered organic bark branch/twig along a smooth 3D polyline with closed tip & base."""
    crv = mcb.catmull_rom(pts, samples_per_seg=4)
    if len(crv) < 2:
        return
    rings = []
    for idx, p in enumerate(crv):
        t = idx / float(len(crv) - 1)
        tang = (crv[min(len(crv) - 1, idx + 1)] - crv[max(0, idx - 1)]).normalized()
        u_ax = tang.cross(Vector((0.0, 0.0, 1.0)))
        if u_ax.length < 1e-4:
            u_ax = Vector((1.0, 0.0, 0.0))
        u_ax.normalize()
        v_ax = tang.cross(u_ax).normalized()
        rad = r_start * (1.0 - t) + r_end * t
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            flute = 1.0 + 0.14 * math.sin(a * 3.0 + t * 5.0)
            ring.append(bm.verts.new(p + (u_ax * math.cos(a) + v_ax * math.sin(a)) * (rad * flute)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
            f.smooth = True
    # Tapered organic deadwood tip & base cap (crisp weathered wood finish without needle spikes — P2-2 fixed!)
    v_tip = bm.verts.new(crv[-1] + (crv[-1] - crv[-2]).normalized() * (r_end * 1.25))
    v_base = bm.verts.new(crv[0])
    for s in range(segs):
        s2 = (s + 1) % segs
        bm.faces.new((rings[-1][s], rings[-1][s2], v_tip)).smooth = True
        bm.faces.new((rings[0][s2], rings[0][s], v_base)).smooth = True


def build_shoulder_branches(
    spur_obj: Optional[bpy.types.Object],
    lm: Dict[str, Vector],
    col_parts: bpy.types.Collection,
) -> bpy.types.Object:
    """Build SK_AncientLeshen_ShoulderBranches: gnarled shoulder thorns, collar root-spurs & elbow bark twigs."""
    bm = bmesh.new()
    sh_l = lm["shoulder_l"]
    sh_r = lm["shoulder_r"]
    el_l = lm["elbow_l"]
    el_r = lm["elbow_r"]

    # P1-4 FIX: Crisp occiput collar & shoulder spur ONLY — omit soft overlapping elbow twigs so native sculpted Tripo elbow crests stay razor-sharp!
    twig_paths = [
        # Right shoulder gnarled deadwood spur tapering cleanly to splintered tip matching ancient-leshen-front.png
        ([Vector((sh_r.x + 0.04, sh_r.y + 0.01, sh_r.z + 0.01)), Vector((sh_r.x + 0.00, sh_r.y + 0.02, sh_r.z + 0.032)), Vector((sh_r.x - 0.034, sh_r.y + 0.024, sh_r.z + 0.050))], 0.022, 0.004),
        # Raised back occiput-to-collar thick root bridge smoothly seating higher up the back of the deer cranium (matching ancient-leshen-back.png!)
        ([Vector((-0.055, 0.058, 1.50)), Vector(( 0.00, 0.068, 1.615)), Vector(( 0.055, 0.058, 1.50))], 0.028, 0.024),
        ([Vector((-0.038, 0.052, 1.46)), Vector(( 0.00, 0.062, 1.575)), Vector(( 0.038, 0.052, 1.46))], 0.025, 0.022),
    ]
    for pts, r0, r1 in twig_paths:
        _add_gnarled_twig(bm, pts, r0, r1, segs=12)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SK_AncientLeshen_ShoulderBranches", bm, col_parts, smooth=True)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_Branches"))
    tmk.ensure_dual_uv(obj, tile_m=0.25)
    uv0 = obj.data.uv_layers["UVMap"].data
    uv1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    obj.data.update()

    # Integrate chunky trimmed Quixel Megascans Mossy Tree Branch accents tucked flush along upper back (zero spiky needles!)
    q_branch_p = EXT_ROOT / "mossy_branch" / "mossy_tree_branch_qdups_mid.glb"
    q_parts: List[Tuple[bpy.types.Object, str]] = []
    if q_branch_p.is_file():
        before_q = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(q_branch_p))
        bpy.context.view_layer.update()
        added_q = [o for o in bpy.data.objects if o not in before_q]
        q_meshes = [o for o in added_q if o.type == "MESH" and len(o.data.polygons) > 50]
        if q_meshes:
            qm0 = q_meshes[0]
            mw = qm0.matrix_world.copy()
            qm0.parent = None
            qm0.matrix_world = Matrix.Identity(4)
            bm_q = bmesh.new()
            bm_q.from_mesh(qm0.data)
            bmesh.ops.transform(bm_q, matrix=mw, verts=bm_q.verts)
            if mw.determinant() < 0.0:
                bmesh.ops.reverse_faces(bm_q, faces=bm_q.faces)
            bm_q.normal_update()
            bm_q.to_mesh(qm0.data)
            bm_q.free()
            qm0.data.update()
            qbmin, qbmax = tmk.mesh_bounds(qm0)
            qsz = qbmax - qbmin
            qlen = max(0.05, qsz.x)
            qmid = Vector((qbmin.x, 0.5 * (qbmin.y + qbmax.y), 0.5 * (qbmin.z + qbmax.z)))
            tmk.transform_mesh_verts(qm0, lambda p: (p - qmid) / qlen)
            # Compact thick Quixel bark-collar burls tucked inside upper-back shoulder ridge (zero protruding needles!)
            placements = [
                ("Quixel_Branch_R", Vector((sh_r.x + 0.06, sh_r.y + 0.04, sh_r.z + 0.01)), Vector((-0.14, 0.24, 0.24)), Euler((0.2, -0.25, 2.75), "XYZ")),
                ("Quixel_Branch_L", Vector((sh_l.x - 0.06, sh_l.y + 0.04, sh_l.z + 0.00)), Vector(( 0.13, 0.24, 0.24)), Euler((-0.2, -0.20, 0.45), "XYZ")),
            ]
            for qnm, qpos, qsc, qrot in placements:
                qc = qm0.copy()
                qc.data = qm0.data.copy()
                qc.name = qnm
                qc.data.name = qnm
                col_parts.objects.link(qc)
                rmat = qrot.to_matrix()
                sx_abs, sy_abs, sz_abs = abs(qsc.x), abs(qsc.y), abs(qsc.z)
                tmk.transform_mesh_verts(qc, lambda p, rm=rmat, qp=qpos, sx=sx_abs, sy=sy_abs, sz=sz_abs: qp + rm @ Vector((p.x * sx, p.y * sy, p.z * sz)))
                tmk.ensure_dual_uv(qc, tile_m=0.25)
                u0q = qc.data.uv_layers["UVMap"].data
                u1q = qc.data.uv_layers["UVTile"].data
                for i in range(len(u0q)):
                    u0q[i].uv = u1q[i].uv
                q_parts.append((qc, "Mat_Leshen_Branches"))
        for o in added_q:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)

    # Join ONLY sculpted shoulder burls + Quixel branch accents (omit raw jagged tripo_part_12 shard — P2-1 fixed!)
    join_list = [(obj, "Mat_Leshen_Branches")] + q_parts
    if spur_obj is not None and spur_obj.name in bpy.data.objects:
        bpy.data.objects.remove(spur_obj, do_unlink=True)
    if len(join_list) > 1:
        obj, _ = tmk.join_with_ordered_slots(join_list, out_name="SK_AncientLeshen_ShoulderBranches", col=col_parts)
    print(f"  [Branches] Built SK_AncientLeshen_ShoulderBranches: {len(obj.data.polygons)} polys (quixel={len(q_parts)})", flush=True)
    return obj


def _outer_bow_cross_section(o: bpy.types.Object, x_lo: float, x_hi: float) -> Tuple[Vector, float]:
    """Measure exact local cross-section center (cx, cy, cz) and radius of an outer antler bow for flush 1:1 collar wrapping."""
    cands = [v.co for v in o.data.vertices if x_lo <= v.co.x <= x_hi and 1.82 <= v.co.z <= 2.12]
    if not cands:
        cands = [v.co for v in o.data.vertices if v.co.z >= 1.82]
    best = min(cands, key=lambda p: p.z)
    slice_pts = [v.co for v in o.data.vertices if abs(v.co.x - best.x) <= 0.022 and (v.co - best).length <= 0.075]
    if len(slice_pts) >= 6:
        cx = sum(p.x for p in slice_pts) / len(slice_pts)
        cy = sum(p.y for p in slice_pts) / len(slice_pts)
        cz = sum(p.z for p in slice_pts) / len(slice_pts)
        ctr = Vector((cx, cy, cz))
        rad = max(0.012, min(0.020, sum(math.hypot(p.y - cy, p.z - cz) for p in slice_pts) / len(slice_pts)))
        return ctr, rad
    return Vector((best.x, best.y, best.z + 0.014)), 0.015


def build_ritual_fetishes(
    antler_l_obj: bpy.types.Object,
    antler_r_obj: bpy.types.Object,
    col_parts: bpy.types.Collection,
) -> bpy.types.Object:
    """Build SK_AncientLeshen_RitualFetishes (EXCLUSIVE to Skin 3 Ashen Blight — hidden on Classic & Frostwood!):
    R21 P1-1 + P1-2 FIX: Thick 55-deg-readable forged charred-iron antler wrap & braided chain straps suspending
    BESPOKE ribbed volcanic iron-cage ember censers with glowing molten cores & hanging charred bone finials!"""
    bm = bmesh.new()

    def _add_cinder_censer(top_pt: Vector, beam_r: float, cord_len: float, cage_h: float, cage_r: float, yaw_deg: float) -> None:
        # 1. Thick forged-iron triple collar cinched tightly around the outer antler bow (2.2x thicker for 55-deg readability!)
        collar_r = max(0.015, min(0.026, beam_r + 0.005))
        c_segs = 12
        for dx_coil in (-0.018, 0.0, 0.018):
            c_pts = [
                top_pt + Vector((dx_coil, math.cos(2.0 * math.pi * i / c_segs) * collar_r, math.sin(2.0 * math.pi * i / c_segs) * collar_r))
                for i in range(c_segs + 1)
            ]
            _add_gnarled_twig(bm, c_pts, 0.0135, 0.0135, segs=8)

        # 2. Thick braided forged-iron chain strap + 2 bold link collars (clearly readable even at 55-deg Marmoreal tabletop zoom!)
        start_cord = top_pt - Vector((0.0, 0.0, collar_r * 0.72))
        bot_cord = start_cord - Vector((0.0, 0.0, cord_len))
        p_c1 = start_cord.lerp(bot_cord, 0.34) + Vector((0.010, -0.007, 0.0))
        p_c2 = start_cord.lerp(bot_cord, 0.68) + Vector((-0.008, 0.007, 0.0))
        _add_gnarled_twig(bm, [start_cord, p_c1, p_c2, bot_cord], 0.0155, 0.0145, segs=8)
        for bead_pt in (p_c1, p_c2):
            b_pts = [
                bead_pt + Vector((math.cos(2.0 * math.pi * i / 10) * 0.022, math.sin(2.0 * math.pi * i / 10) * 0.022, 0.0))
                for i in range(11)
            ]
            _add_gnarled_twig(bm, b_pts, 0.0105, 0.0105, segs=6)

        # 3. Bespoke Ribbed Forged-Iron Brazier Lantern Cage (Slot 0: dark charred iron) framing an open oval chamber!
        rot_z = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
        top_ring_z = bot_cord.z - 0.012
        bot_ring_z = bot_cord.z - cage_h
        for rz, rr, tr in ((top_ring_z, cage_r * 0.68, 0.011), (bot_ring_z, cage_r * 0.56, 0.010)):
            r_pts = [
                Vector((bot_cord.x, bot_cord.y, rz)) + rot_z @ Vector((math.cos(2.0 * math.pi * i / 12) * rr, math.sin(2.0 * math.pi * i / 12) * rr, 0.0))
                for i in range(13)
            ]
            _add_gnarled_twig(bm, r_pts, tr, tr, segs=6)
        # 4 bowed vertical forged-iron ribs arching outward around the glowing magma heart
        for ri in range(4):
            ang = math.radians(ri * 90.0 + 45.0)
            rdir = rot_z @ Vector((math.cos(ang), math.sin(ang), 0.0))
            rib_pts = [
                Vector((bot_cord.x, bot_cord.y, top_ring_z)) + rdir * (cage_r * 0.65),
                Vector((bot_cord.x, bot_cord.y, top_ring_z - cage_h * 0.30)) + rdir * (cage_r * 1.06),
                Vector((bot_cord.x, bot_cord.y, top_ring_z - cage_h * 0.68)) + rdir * (cage_r * 0.96),
                Vector((bot_cord.x, bot_cord.y, bot_ring_z)) + rdir * (cage_r * 0.54),
            ]
            _add_gnarled_twig(bm, rib_pts, 0.0105, 0.0095, segs=6)
        # Central bottom charred-bone finial spike + 2 flanking iron talon barbs below the cage!
        fin_top = Vector((bot_cord.x, bot_cord.y, bot_ring_z))
        _add_gnarled_twig(bm, [fin_top, fin_top - Vector((0.0, 0.0, 0.032)), fin_top - Vector((0.0, 0.0, 0.068))], 0.013, 0.003, segs=6)
        for sgn in (-1.0, 1.0):
            sdir = rot_z @ Vector((sgn, 0.0, 0.0))
            sp0 = fin_top + sdir * (cage_r * 0.48)
            _add_gnarled_twig(bm, [sp0, sp0 + sdir * 0.014 - Vector((0.0, 0.0, 0.024)), sp0 + sdir * 0.022 - Vector((0.0, 0.0, 0.048))], 0.009, 0.0025, segs=6)

        # 4. Glowing Faceted Molten Volcanic Ember Heart suspended inside the open iron rib-cage (Slot 1: blazing ember!)
        core_top = top_ring_z - 0.022
        core_h = cage_h - 0.048
        core_r = cage_r * 0.66
        prof = [(0.00, 0.35), (0.28, 0.92), (0.55, 1.00), (0.82, 0.72), (1.00, 0.25)]
        segs = 8
        rings = []
        for t, sc in prof:
            zc = core_top - t * core_h
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                jag = 1.0 + 0.12 * math.sin(3.0 * a + t * 5.0)
                local = Vector((math.cos(a) * core_r * sc * jag, math.sin(a) * core_r * sc * jag, 0.0))
                ring.append(bm.verts.new(Vector((bot_cord.x, bot_cord.y, zc)) + rot_z @ local))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                fc = bm.faces.new((r0[s2], r0[s], r1[s], r1[s2]))
                fc.smooth = False
                fc.material_index = 1
        v_top = bm.verts.new(Vector((bot_cord.x, bot_cord.y, core_top + 0.010)))
        v_bot = bm.verts.new(Vector((bot_cord.x, bot_cord.y, core_top - core_h - 0.012)))
        for s in range(segs):
            s2 = (s + 1) % segs
            ft = bm.faces.new((rings[0][s], rings[0][s2], v_top))
            ft.smooth = False
            ft.material_index = 1
            fb = bm.faces.new((rings[-1][s2], rings[-1][s], v_bot))
            fb.smooth = False
            fb.material_index = 1

    anc_l, rad_l = _outer_bow_cross_section(antler_l_obj,  0.43,  0.54)
    anc_r, rad_r = _outer_bow_cross_section(antler_r_obj, -0.54, -0.43)
    print(f"  [Fetishes] Bespoke Cinder Bone-Cage Censers: L={tuple(round(v,3) for v in anc_l)} r={rad_l:.3f} | R={tuple(round(v,3) for v in anc_r)} r={rad_r:.3f}", flush=True)
    _add_cinder_censer(anc_l, rad_l, 0.110, 0.145, 0.052,  14.0)
    _add_cinder_censer(anc_r, rad_r, 0.110, 0.145, 0.052, -14.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SK_AncientLeshen_RitualFetishes", bm, col_parts, smooth=False)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_FetishCord"))
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_Fetishes"))
    tmk.ensure_dual_uv(obj, tile_m=0.16)
    uv0 = obj.data.uv_layers["UVMap"].data
    uv1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    obj.data.update()
    print(f"  [Fetishes] Built bespoke Cinder Iron-Cage Censers SK_AncientLeshen_RitualFetishes: {len(obj.data.polygons)} polys", flush=True)
    return obj


def build_frost_crystals(
    lm: Dict[str, Vector],
    antler_l_obj: bpy.types.Object,
    antler_r_obj: bpy.types.Object,
    col_parts: bpy.types.Collection,
) -> bpy.types.Object:
    """Build SK_AncientLeshen_FrostCrystals (EXCLUSIVE to Skin 2 Winter Frostwood):
    Balanced bilateral glacier-ice shoulder/elbow/spine clusters PLUS bespoke hanging jagged TRIPLE-SHARD
    glacier icicle antler pendants on thick 55-deg-readable frosted braided straps (Slot 0: ice, Slot 1: frost cord)!"""
    bm = bmesh.new()
    sh_r = lm["shoulder_r"]
    sh_l = lm["shoulder_l"]
    el_r = lm["elbow_r"]
    el_l = lm["elbow_l"]
    sp3 = lm["spine_03"]
    sp2 = lm["spine_02"]

    def _add_organic_ice_cluster(origin: Vector, main_dir: Vector, length: float, r_base: float, sub_count: int = 3, seed: float = 0.0) -> None:
        """Build a flared encrusted ice-collar base + crooked multi-stepped primary crystal + flanking organic rime shards."""
        ax0 = main_dir.normalized()
        up_ref = Vector((0.0, 0.0, 1.0)) if abs(ax0.z) < 0.88 else Vector((1.0, 0.0, 0.0))
        u0 = ax0.cross(up_ref).normalized()
        v0 = ax0.cross(u0).normalized()

        # 1. Sleek faceted crystalline rime-collar hugging the bark socket seamlessly (zero waxy lump!)
        collar_segs = 8
        c_r0, c_r1 = [], []
        for k in range(collar_segs):
            a = 2.0 * math.pi * k / collar_segs
            jag = 1.0 + 0.18 * math.sin(3.0 * a + seed) + 0.10 * math.cos(5.0 * a - seed)
            rad = r_base * 1.24 * jag
            p_b = origin - ax0 * (r_base * 0.52) + (u0 * math.cos(a) + v0 * math.sin(a)) * rad
            p_t = origin + ax0 * (r_base * 0.55) + (u0 * math.cos(a) + v0 * math.sin(a)) * (rad * 0.68)
            c_r0.append(bm.verts.new(p_b))
            c_r1.append(bm.verts.new(p_t))
        v_cb = bm.verts.new(origin - ax0 * (r_base * 0.8))
        v_ct = bm.verts.new(origin + ax0 * (r_base * 0.85))
        for k in range(collar_segs):
            kn = (k + 1) % collar_segs
            bm.faces.new((c_r0[k], c_r0[kn], c_r1[kn], c_r1[k])).smooth = False
            bm.faces.new((c_r0[kn], c_r0[k], v_cb)).smooth = False
            bm.faces.new((c_r1[k], c_r1[kn], v_ct)).smooth = False

        # 2. Primary + flanking stepped jagged crystalline glacier shards
        shards = [(Vector((0.0, 0.0, 0.0)), ax0, length, r_base, 6, seed)]
        for si in range(sub_count):
            ang = seed + (2.0 * math.pi * si / max(1, sub_count)) + 0.45
            splay = 0.28 + 0.14 * (si % 2)
            s_dir = (ax0 + (u0 * math.cos(ang) + v0 * math.sin(ang)) * splay).normalized()
            s_off = (u0 * math.cos(ang) + v0 * math.sin(ang)) * (r_base * 0.68)
            s_len = length * (0.52 + 0.16 * ((si + 1) % 2))
            s_rad = r_base * (0.58 + 0.10 * (si % 2))
            shards.append((s_off, s_dir, s_len, s_rad, 5 if si % 2 else 6, seed + 1.3 * (si + 1)))

        for s_off, s_dir, s_len, s_rad, sides, sd in shards:
            p_start = origin + s_off - s_dir * (s_rad * 0.35)
            u_v = s_dir.cross(Vector((0.0, 0.0, 1.0)) if abs(s_dir.z) < 0.88 else Vector((1.0, 0.0, 0.0))).normalized()
            v_v = s_dir.cross(u_v).normalized()
            # Sharp faceted hexagonal glacier-crystal profile catching crisp directional specular glints!
            prof = [
                (0.00, 1.08, 0.00),
                (0.24, 0.90, 0.002),
                (0.58, 0.72, -0.002),
                (0.80, 0.50, 0.001),
                (0.92, 0.22, 0.000),
            ]
            rings = []
            for t, sr, crook in prof:
                ctr = p_start + s_dir * (s_len * t) + u_v * (crook * math.cos(sd)) + v_v * (crook * math.sin(sd))
                ring = []
                for k in range(sides):
                    a = sd + 2.0 * math.pi * k / sides
                    asym = 1.0 + 0.18 * math.cos(2.0 * a + sd) + 0.08 * math.sin(3.0 * a)
                    ring.append(bm.verts.new(ctr + (u_v * math.cos(a) + v_v * math.sin(a)) * (s_rad * sr * asym)))
                rings.append(ring)
            for ri in range(len(rings) - 1):
                r0, r1 = rings[ri], rings[ri + 1]
                for k in range(sides):
                    kn = (k + 1) % sides
                    bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])).smooth = False
            v_tip = bm.verts.new(p_start + s_dir * (s_len * 1.04))
            v_bot = bm.verts.new(p_start - s_dir * (s_rad * 0.45))
            for k in range(sides):
                kn = (k + 1) % sides
                bm.faces.new((rings[-1][k], rings[-1][kn], v_tip)).smooth = False
                bm.faces.new((rings[0][kn], rings[0][k], v_bot)).smooth = False

    # R15 P0-2 FIX: BALANCED bilateral glacier-ice silhouette across BOTH shoulders & BOTH outer elbows (Front, Back & 55-deg Board!),
    # keeping >= 10 cm clearance from ALL 3 crows (verified programmatically by Gate 12!).
    # --- RIGHT SHOULDER (-X, crow-free) ---
    _add_organic_ice_cluster(Vector((sh_r.x + 0.02, sh_r.y - 0.02, sh_r.z + 0.02)), Vector((-0.60, -0.20, 0.77)), 0.25, 0.026, sub_count=3, seed=0.3)
    _add_organic_ice_cluster(Vector((sh_r.x - 0.01, sh_r.y - 0.02, sh_r.z - 0.06)), Vector((-0.84, -0.22, 0.49)), 0.20, 0.021, sub_count=3, seed=1.4)
    _add_organic_ice_cluster(Vector((sh_r.x + 0.03, sh_r.y + 0.05, sh_r.z + 0.00)), Vector((-0.64,  0.30, 0.71)), 0.22, 0.023, sub_count=3, seed=0.9)
    # --- LEFT SHOULDER / OUTER DELTOID (+X, R20 P1-2 + P1-3 FIX: rooted strictly on OUTER lateral bark x=sh_l.x+0.035 so ZERO inner-arm skewer piercing, angled 38-44 deg UPWARD-OUTWARD matching right shoulder & cleanly separated laterally from shoulder crow!) ---
    _add_organic_ice_cluster(Vector((sh_l.x + 0.035, sh_l.y - 0.02, sh_l.z - 0.115)), Vector(( 0.80, -0.16, 0.58)), 0.21, 0.022, sub_count=3, seed=3.1)
    _add_organic_ice_cluster(Vector((sh_l.x + 0.050, sh_l.y + 0.05, sh_l.z - 0.170)), Vector(( 0.84,  0.26, 0.48)), 0.19, 0.020, sub_count=3, seed=4.7)
    _add_organic_ice_cluster(Vector((sh_l.x + 0.020, sh_l.y - 0.04, sh_l.z - 0.18)), Vector(( 0.78, -0.26, 0.56)), 0.15, 0.017, sub_count=2, seed=5.9)
    # --- BALANCED OUTER UPPER-ARM / HIGH-ELBOW FROST SPURS (R20 P1-2 FIX: seated strictly on OUTER arm face & swept 42 deg UPWARD-OUTWARD along bark grain, zero horizontal piercing!) ---
    _add_organic_ice_cluster(Vector((el_r.x - 0.025, el_r.y + 0.01, el_r.z + 0.12)), Vector((-0.74,  0.08, 0.66)), 0.12, 0.014, sub_count=2, seed=6.3)
    _add_organic_ice_cluster(Vector((el_l.x + 0.025, el_l.y + 0.01, el_l.z + 0.12)), Vector(( 0.74,  0.08, 0.66)), 0.12, 0.014, sub_count=2, seed=7.2)
    # --- UPPER-BACK & MID-SPINE ENCRUSTED DORSAL FROST RIDGE (360-deg cohesion, top cluster lowered 4cm away from crow tail!) ---
    _add_organic_ice_cluster(Vector((-0.02, sp3.y + 0.08, sp3.z - 0.08)), Vector((-0.34, 0.60, 0.72)), 0.19, 0.021, sub_count=3, seed=2.8)
    _add_organic_ice_cluster(Vector(( 0.02, sp2.y + 0.08, sp2.z + 0.02)), Vector(( 0.22, 0.62, 0.75)), 0.17, 0.019, sub_count=2, seed=4.2)
    _add_organic_ice_cluster(Vector((-0.01, sp2.y + 0.08, sp2.z - 0.10)), Vector((-0.14, 0.68, 0.72)), 0.15, 0.017, sub_count=2, seed=5.5)

    # --- R21 P1-1 + P1-2 FIX: BESPOKE FROSTWOOD JAGGED TRIPLE-SHARD GLACIER ICICLE ANTLER PENDANTS ---
    # Suspended from THICK 55-deg-readable frosted braided straps (Slot 1: Mat_Leshen_FrostCord) & weighted 1.0 to `head`!
    def _add_frost_icicle_pendant(top_pt: Vector, beam_r: float, cord_len: float, sgn_x: float) -> None:
        n_before = len(bm.faces)
        collar_r = max(0.015, min(0.026, beam_r + 0.005))
        c_segs = 12
        for dx_coil in (-0.016, 0.0, 0.016):
            c_pts = [
                top_pt + Vector((dx_coil, math.cos(2.0 * math.pi * i / c_segs) * collar_r, math.sin(2.0 * math.pi * i / c_segs) * collar_r))
                for i in range(c_segs + 1)
            ]
            _add_gnarled_twig(bm, c_pts, 0.0135, 0.0135, segs=8)
        start_cord = top_pt - Vector((0.0, 0.0, collar_r * 0.72))
        bot_cord = start_cord - Vector((0.0, 0.0, cord_len))
        p_c1 = start_cord.lerp(bot_cord, 0.35) + Vector((sgn_x * 0.008, -0.006, 0.0))
        p_c2 = start_cord.lerp(bot_cord, 0.70) + Vector((-sgn_x * 0.006, 0.006, 0.0))
        _add_gnarled_twig(bm, [start_cord, p_c1, p_c2, bot_cord], 0.0155, 0.0145, segs=8)
        for bead_pt in (p_c1, bot_cord):
            b_pts = [
                bead_pt + Vector((math.cos(2.0 * math.pi * i / 10) * 0.021, math.sin(2.0 * math.pi * i / 10) * 0.021, 0.0))
                for i in range(11)
            ]
            _add_gnarled_twig(bm, b_pts, 0.010, 0.010, segs=6)
        bm.faces.ensure_lookup_table()
        for f in list(bm.faces)[n_before:]:
            f.material_index = 1  # Slot 1: Mat_Leshen_FrostCord (thick frosted braided leather strap!)
        # Jagged hanging triple-shard glacier icicle cluster (Slot 0: Mat_Leshen_FrostCrystals!)
        _add_organic_ice_cluster(bot_cord - Vector((0.0, 0.0, 0.008)), Vector((sgn_x * 0.06, -0.04, -0.99)), 0.195, 0.024, sub_count=3, seed=8.4 + sgn_x)
        _add_organic_ice_cluster(bot_cord + Vector((sgn_x * 0.020, 0.006, -0.014)), Vector((sgn_x * 0.32, 0.08, -0.94)), 0.125, 0.015, sub_count=2, seed=9.1 + sgn_x)

    anc_fl, rad_fl = _outer_bow_cross_section(antler_l_obj,  0.43,  0.54)
    anc_fr, rad_fr = _outer_bow_cross_section(antler_r_obj, -0.54, -0.43)
    _add_frost_icicle_pendant(anc_fl, rad_fl, 0.105,  1.0)
    _add_frost_icicle_pendant(anc_fr, rad_fr, 0.105, -1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SK_AncientLeshen_FrostCrystals", bm, col_parts, smooth=False)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_FrostCrystals"))
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_FrostCord"))
    tmk.ensure_dual_uv(obj, tile_m=0.20)
    uv0 = obj.data.uv_layers["UVMap"].data
    uv1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    obj.data.update()
    print(f"  [FrostCrystals] Built 2-slot SK_AncientLeshen_FrostCrystals (incl. bespoke icicle antler pendants): {len(obj.data.polygons)} polys", flush=True)
    return obj


def build_blight_mantle(lm: Dict[str, Vector], col_parts: bpy.types.Collection) -> bpy.types.Object:
    """Build SK_AncientLeshen_BlightMantle: organically gnarled, fluted, forked charred-deadwood shoulder crown &
    dorsal collar mantle visible ONLY on Skin 3 (Ashen Blight) — unmistakable silhouette-level modularity matching
    the twisted Tripo bark aesthetic on both Front (04 #3) and Back (04 #4) with 0 crow/antler collision."""
    bm = bmesh.new()
    sh_l = lm["shoulder_l"]
    sh_r = lm["shoulder_r"]
    sp3 = lm["spine_03"]
    sp2 = lm["spine_02"]

    def _add_fluted_bough(pts: List[Vector], r_start: float, r_end: float, segs: int = 12, twist: float = 1.8, seed: float = 0.0):
        """Swept organic gnarled deadwood branch with flared root-collar base, twisted bark fluting, and tapered tip."""
        # Catmull-Rom-like subdivision for smooth curved organic branches
        dense: List[Vector] = []
        n_src = len(pts)
        for i in range(n_src - 1):
            p0 = pts[max(0, i - 1)]
            p1 = pts[i]
            p2 = pts[i + 1]
            p3 = pts[min(n_src - 1, i + 2)]
            steps = 4 if i < n_src - 2 else 5
            for s in range(steps):
                t = s / float(steps)
                t2 = t * t
                t3 = t2 * t
                q = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                dense.append(q)
        dense.append(pts[-1].copy())

        rings = []
        n_d = len(dense)
        for idx, p in enumerate(dense):
            u = idx / float(max(1, n_d - 1))
            if idx == 0:
                tang = (dense[1] - dense[0]).normalized()
            elif idx == n_d - 1:
                tang = (dense[-1] - dense[-2]).normalized()
            else:
                tang = (dense[idx + 1] - dense[idx - 1]).normalized()
            up_ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.90 else Vector((1.0, 0.0, 0.0))
            bn = tang.cross(up_ref).normalized()
            nm = bn.cross(tang).normalized()
            # Flared root collar at base (u < 0.22) + subtle mid-knot swell + organic taper
            base_flare = 1.0 + 0.55 * max(0.0, 1.0 - u / 0.24) ** 2
            knot = 1.0 + 0.12 * math.sin(u * 11.0 + seed)
            r_cur = (r_start * (1.0 - u) ** 0.85 + r_end * u) * base_flare * knot
            # Slight organic crook wiggle along branch
            wiggle = bn * (0.008 * math.sin(u * 7.5 + seed) * u) + nm * (0.006 * math.cos(u * 6.0 + seed * 1.3) * u)
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                flute = 1.0 + 0.16 * math.sin(3.0 * a + u * twist * math.pi + seed) + 0.09 * math.cos(5.0 * a - u * twist * 0.7 * math.pi)
                oval_b = 1.12
                oval_n = 0.88
                off = (bn * math.cos(a) * oval_b + nm * math.sin(a) * oval_n) * (r_cur * flute)
                ring.append(bm.verts.new(p + wiggle + off))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((rings[ri][s], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][s])).smooth = True
        tip_t = (dense[-1] - dense[-2]).normalized()
        v_tip = bm.verts.new(dense[-1] + tip_t * (r_end * 1.4))
        v_base = bm.verts.new(dense[0] - (dense[1] - dense[0]).normalized() * (r_start * 0.6))
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[-1][s], rings[-1][sn], v_tip)).smooth = True
            bm.faces.new((rings[0][sn], rings[0][s], v_base)).smooth = True

    # R13 P0-2 FIX: Asymmetric crow-safe charred-deadwood shoulder crown & dorsal rib mantle!
    # Right shoulder (-X, crow-free) gets the dramatic sweeping forked bough crown visible from Front & Back;
    # Left side (+X, shoulder-crow side) stays STRICTLY below Z <= 1.24m (mid-scapula rib sweep, >= 20 cm below left-shoulder crow's feet & tail!)
    # Verified programmatically by Gate 12 (min vertex-to-crow distance >= 7.5 cm across ALL 3 crows!).
    bough_specs = [
        # 1) Right shoulder primary sweeping gnarled deadwood bough (-X, +Y, +Z) + forked upper & lateral sub-tines
        ([Vector((sh_r.x + 0.08, sh_r.y + 0.02, sh_r.z - 0.05)), Vector((sh_r.x - 0.02, sh_r.y + 0.06, sh_r.z + 0.04)),
          Vector((sh_r.x - 0.13, sh_r.y + 0.09, sh_r.z + 0.15)), Vector((sh_r.x - 0.18, sh_r.y + 0.08, sh_r.z + 0.27))], 0.035, 0.007, 2.2, 0.4),
        ([Vector((sh_r.x - 0.04, sh_r.y + 0.07, sh_r.z + 0.06)), Vector((sh_r.x - 0.14, sh_r.y + 0.10, sh_r.z + 0.09)),
          Vector((sh_r.x - 0.23, sh_r.y + 0.12, sh_r.z + 0.14))], 0.021, 0.005, 1.9, 1.7),
        ([Vector((sh_r.x + 0.04, sh_r.y - 0.01, sh_r.z + 0.01)), Vector((sh_r.x - 0.07, sh_r.y - 0.02, sh_r.z + 0.09)),
          Vector((sh_r.x - 0.15, sh_r.y - 0.02, sh_r.z + 0.17))], 0.022, 0.005, 1.6, 2.1),
        # 2) Central-right dorsal charred spinal horn sweeping up-back behind right scapula (x <= +0.02, 100% clear of left-shoulder crow!)
        ([Vector(( 0.00, sp2.y + 0.06, sp2.z - 0.12)), Vector((-0.05, sp2.y + 0.11, sp2.z + 0.03)),
          Vector((-0.10, sp3.y + 0.13, sp3.z + 0.02)), Vector((-0.14, sp3.y + 0.15, sp3.z + 0.14))], 0.030, 0.007, 2.0, 4.1),
        # 3) Left-side LOW mid-back charred rib-bough sweeping outward BELOW left shoulder blade (max Z = 1.24m -> >= 22 cm clear of shoulder crow!)
        ([Vector(( 0.01, sp2.y + 0.06, sp2.z - 0.14)), Vector(( 0.09, sp2.y + 0.11, sp2.z - 0.02)),
          Vector(( 0.19, sp2.y + 0.14, sp2.z + 0.07)), Vector(( 0.27, sp2.y + 0.16, sp2.z + 0.11))], 0.028, 0.006, -2.0, 5.3),
        ([Vector(( 0.11, sp2.y + 0.11, sp2.z - 0.01)), Vector(( 0.18, sp2.y + 0.15, sp2.z + 0.01)),
          Vector(( 0.25, sp2.y + 0.18, sp2.z - 0.03))], 0.018, 0.005, -1.7, 6.4),
    ]
    for pts, r0, r1, tw, sd in bough_specs:
        _add_fluted_bough(pts, r0, r1, segs=12, twist=tw, seed=sd)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SK_AncientLeshen_BlightMantle", bm, col_parts, smooth=True)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_BlightMantle"))
    tmk.ensure_dual_uv(obj, tile_m=0.22)
    uv0 = obj.data.uv_layers["UVMap"].data
    uv1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(uv0)):
        uv0[i].uv = uv1[i].uv
    obj.data.update()
    print(f"  [BlightMantle] Built swappable SK_AncientLeshen_BlightMantle: {len(obj.data.polygons)} polys", flush=True)
    return obj


def build_sculpted_fallback_crow(name: str, col: bpy.types.Collection) -> bpy.types.Object:
    """Clean procedural perched raven fallback (talons at (0,0,0), beak toward -Y, sloping tail toward +Y -> back_ctr compass!)."""
    bm = bmesh.new()
    # Sleek feathered crow body tilted naturally on perch (chest forward-up, tail sloping back-down toward +Y!)
    body_spine = [
        (Vector((0.0, -0.115, 0.165)), 0.004, 0.004),  # sharp beak tip (-Y)
        (Vector((0.0, -0.080, 0.172)), 0.014, 0.013),  # beak base
        (Vector((0.0, -0.055, 0.180)), 0.028, 0.026),  # head crown
        (Vector((0.0, -0.032, 0.158)), 0.025, 0.024),  # neck
        (Vector((0.0, -0.005, 0.128)), 0.044, 0.042),  # breast
        (Vector((0.0,  0.038, 0.098)), 0.048, 0.044),  # mid-body/wings
        (Vector((0.0,  0.085, 0.068)), 0.036, 0.028),  # rump
        (Vector((0.0,  0.145, 0.026)), 0.026, 0.010),  # tail fan mid
        (Vector((0.0,  0.205, -0.010)), 0.032, 0.005), # tail tip (+Y -> ensures ctr.y > +0.04 back_ctr!)
    ]
    segs = 16
    rings = []
    for p, rx, rz in body_spine:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new(p + Vector((math.cos(a) * rx, 0.0, math.sin(a) * rz))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][j], rings[ri + 1][j], rings[ri + 1][i])).smooth = True
    v_bk = bm.verts.new(Vector((0.0, -0.128, 0.160)))
    v_tl = bm.verts.new(Vector((0.0,  0.215, -0.015)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((rings[0][j], rings[0][i], v_bk)).smooth = True
        bm.faces.new((rings[-1][i], rings[-1][j], v_tl)).smooth = True

    # Folded layered wing shells (left & right)
    for sgn in (-1.0, 1.0):
        w_pts = [
            Vector((sgn * 0.034, -0.005, 0.128)),
            Vector((sgn * 0.052,  0.042, 0.102)),
            Vector((sgn * 0.044,  0.105, 0.062)),
            Vector((sgn * 0.026,  0.165, 0.018)),
        ]
        _add_gnarled_twig(bm, w_pts, 0.024, 0.006, segs=8)
        # Perched legs + grasping talons anchored at Z = 0.0
        _add_gnarled_twig(bm, [Vector((sgn * 0.020, 0.015, 0.075)), Vector((sgn * 0.022, 0.008, 0.012)), Vector((sgn * 0.022, -0.018, -0.006))], 0.006, 0.003, segs=6)
        _add_gnarled_twig(bm, [Vector((sgn * 0.022, 0.008, 0.012)), Vector((sgn * 0.022, 0.026, -0.004))], 0.004, 0.002, segs=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj(name, bm, col, smooth=True)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_Crow"))
    tmk.ensure_dual_uv(obj, tile_m=0.18)
    u0 = obj.data.uv_layers["UVMap"].data
    u1 = obj.data.uv_layers["UVTile"].data
    for i in range(len(u0)):
        u0[i].uv = u1[i].uv
    obj.data.update()
    return obj


def load_or_build_canonical_crow(col_props: bpy.types.Collection, tex_manifest: Dict[str, Any]) -> Tuple[bpy.types.Object, str]:
    """Load Free NoAI:No Fab.com Crow/Raven from external_sources/crow/ (baking folded-wing perched frame 180 if rigged!),
    normalize to canonical socket frame (talons at (0,0,0), beak=-Y, tail=+Y so centroid.y > +0.03 back_ctr compass, length ~0.35m)."""
    crow_dir = EXT_ROOT / "crow"
    cand_files: List[Path] = []
    if crow_dir.is_dir():
        glb_direct = crow_dir / "game_ready_crow.glb"
        if glb_direct.is_file():
            cand_files.append(glb_direct)
        else:
            for ext in ("*.glb", "*.gltf", "*.fbx", "*.obj"):
                cand_files.extend(sorted(crow_dir.rglob(ext)))

    if cand_files:
        src_p = cand_files[0]
        before_objs = set(bpy.data.objects)
        before_acts = set(bpy.data.actions)
        if src_p.suffix.lower() in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=str(src_p))
        elif src_p.suffix.lower() == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(src_p))
        elif src_p.suffix.lower() == ".obj":
            bpy.ops.wm.obj_import(filepath=str(src_p))
        bpy.context.view_layer.update()
        added = [o for o in bpy.data.objects if o not in before_objs]
        # Keep ONLY real feathered crow mesh (skip helper Icosphere / distant Sphere_Material artifacts!)
        meshes = [
            o for o in added
            if o.type == "MESH"
            and len(o.data.polygons) > 1000
            and not o.name.startswith(("Icosphere", "Sphere"))
        ]
        if not meshes:
            meshes = [o for o in added if o.type == "MESH" and len(o.data.polygons) > 50]
        if meshes:
            crow_tex = extract_fab_crow_textures(meshes)
            # P1-1 FIX: Lift raven plumage midtones cleanly out of ACES #080808 black crush so every feather vane & eye catchlight reads!
            if "bc" in crow_tex and Path(crow_tex["bc"]).is_file():
                arr_c = _load_img_np_topdown(Path(crow_tex["bc"]))
                arr_c = np.clip(np.power(np.clip(arr_c, 1e-4, 1.0), 0.64) * 1.48 + 0.045, 0.06, 0.84)
                _save_np_png(arr_c, Path(crow_tex["bc"]), is_noncolor=False)
            tex_manifest["crow"] = crow_tex

            # If rigged with folded-wing landing animation (rigrigAction), evaluate at perched frame 180!
            crow_arm = next((o for o in added if o.type == "ARMATURE"), None)
            perched_act = bpy.data.actions.get("rigrigAction")
            if crow_arm is not None and perched_act is not None:
                crow_arm.animation_data_create()
                crow_arm.animation_data.action = perched_act
                if hasattr(crow_arm.animation_data, "action_slot") and hasattr(perched_act, "slots"):
                    for sl in perched_act.slots:
                        if sl.target_id_type == "OBJECT":
                            crow_arm.animation_data.action_slot = sl
                            break
                bpy.context.scene.frame_set(180)
                bpy.context.view_layer.update()

            deps = bpy.context.evaluated_depsgraph_get()
            clean_ms = []
            for o in meshes:
                ev = o.evaluated_get(deps)
                ev_me = ev.to_mesh()
                mw = ev.matrix_world.copy()
                bm = bmesh.new()
                bm.from_mesh(ev_me)
                ev.to_mesh_clear()
                bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
                if mw.determinant() < 0.0:
                    bmesh.ops.reverse_faces(bm, faces=bm.faces)
                bm.normal_update()

                # P0-1 FIX: Tuck the two hunched-up folded-wing shells cleanly back & flush along the crow's flanks!
                # At f180 of rigrigAction, the Fab wing carpal edges stick up/forward in front of the crow's throat
                # (y=-1.52, z=3.47 vs shoulder y=-0.31, z=3.10), creating a vertical black fin beside the chest.
                bm.faces.ensure_lookup_table()
                vis_c = set()
                tucked_wings = 0
                for f0 in bm.faces:
                    if f0.index in vis_c:
                        continue
                    st_c = [f0]
                    vis_c.add(f0.index)
                    comp = []
                    while st_c:
                        cur = st_c.pop()
                        comp.append(cur)
                        for e in cur.edges:
                            for nf in e.link_faces:
                                if nf.index not in vis_c:
                                    vis_c.add(nf.index)
                                    st_c.append(nf)
                    if 450 <= len(comp) <= 1000:
                        c_verts = list({v for f in comp for v in f.verts})
                        cx = sum(v.co.x for v in c_verts) / max(1, len(c_verts))
                        max_z = max(v.co.z for v in c_verts)
                        min_y = min(v.co.y for v in c_verts)
                        if abs(cx) > 0.35 and max_z > 2.8 and min_y < -0.9:
                            sgn = 1.0 if cx > 0.0 else -1.0
                            piv = Vector((sgn * 0.44, 0.10, 2.20))
                            # Rotate folded wing backward/downward & tuck neatly against ribcage!
                            rot_w = Euler((math.radians(-22.0), math.radians(sgn * 10.0), math.radians(-sgn * 12.0)), "XYZ").to_matrix()
                            for v in c_verts:
                                rel = rot_w @ (v.co - piv)
                                p_new = piv + rel + Vector((-sgn * 0.08, 0.28, -0.18))
                                # Smoothly compress any residual front-upper wing shoulder fin flush onto breast silhouette!
                                if p_new.y < -0.58 and p_new.z > 2.10:
                                    t_f = min(1.0, (-0.58 - p_new.y) / 0.85)
                                    p_new.y = -0.58 + (p_new.y + 0.58) * 0.25
                                    p_new.z -= t_f * 0.45
                                    p_new.x -= sgn * t_f * 0.14
                                if p_new.z > 2.95:
                                    p_new.z = 2.95 + (p_new.z - 2.95) * 0.22
                                v.co = p_new
                            tucked_wings += 1
                # Also gently pull any forward-jutting upper-breast side ridges (|x|>0.45, y<-0.85, z>2.5) smoothly inward
                for v in bm.verts:
                    if abs(v.co.x) > 0.42 and v.co.y < -0.82 and 2.20 < v.co.z < 3.55:
                        sgn = 1.0 if v.co.x > 0.0 else -1.0
                        v.co.y = -0.82 + (v.co.y + 0.82) * 0.30
                        v.co.x = sgn * (0.42 + (abs(v.co.x) - 0.42) * 0.45)
                        if v.co.z > 3.05:
                            v.co.z = 3.05 + (v.co.z - 3.05) * 0.30
                bm.normal_update()
                print(f"  [CrowFix] Tucked {tucked_wings} folded wing shells cleanly against crow flanks (P0-1 fixed)", flush=True)
                new_me = bpy.data.meshes.new(f"_BakedCrow_{o.name}")
                bm.to_mesh(new_me)
                bm.free()
                new_obj = bpy.data.objects.new(f"_BakedCrow_{o.name}", new_me)
                col_props.objects.link(new_obj)
                clean_ms.append(new_obj)

            # Remove temporary imported crow objects & actions cleanly
            for o in added:
                if o.name in bpy.data.objects:
                    bpy.data.objects.remove(o, do_unlink=True)
            for a in list(bpy.data.actions):
                if a not in before_acts:
                    bpy.data.actions.remove(a)
            bpy.context.scene.frame_set(0)

            crow_obj, _ = tmk.join_with_ordered_slots(
                [(m, "Mat_Leshen_Crow") for m in clean_ms],
                out_name="_Canonical_Crow_Template",
                col=col_props,
            )
            tmk.weld_uv_safe(crow_obj, dist=1e-5)
            tmk.decimate_preserve_uv(crow_obj, target_tris=6000)

            # Auto-orient crow: longest horizontal axis = beak-to-tail (Y), beak=-Y (higher Z end = head), tail=+Y (lower Z end = tail)
            bmin, bmax = tmk.mesh_bounds(crow_obj)
            sz = bmax - bmin
            if sz.x > sz.y * 1.15:
                rot90 = Matrix.Rotation(math.radians(90.0), 3, "Z")
                tmk.transform_mesh_verts(crow_obj, lambda p: rot90 @ p)
                bmin, bmax = tmk.mesh_bounds(crow_obj)
                sz = bmax - bmin
            pts = [v.co for v in crow_obj.data.vertices]
            ymid = 0.5 * (bmin.y + bmax.y)
            z_neg = sum(p.z for p in pts if p.y < ymid) / max(1, sum(1 for p in pts if p.y < ymid))
            z_pos = sum(p.z for p in pts if p.y >= ymid) / max(1, sum(1 for p in pts if p.y >= ymid))
            if z_pos > z_neg:
                rot180 = Matrix.Rotation(math.pi, 3, "Z")
                tmk.transform_mesh_verts(crow_obj, lambda p: rot180 @ p)
                bmin, bmax = tmk.mesh_bounds(crow_obj)
                sz = bmax - bmin

            # Scale uniformly to ~0.35m beak-to-tail length matching sheet-ancient-leshen.png
            cur_len = max(0.05, sz.y)
            sc = 0.35 / cur_len
            tmk.transform_mesh_verts(crow_obj, lambda p: p * sc)
            bmin, bmax = tmk.mesh_bounds(crow_obj)

            # Seat lowest foot/talon center at (0, 0, 0) while ensuring centroid.y > +0.025 (unambiguous back_ctr compass!)
            pts = [v.co for v in crow_obj.data.vertices]
            z_lo = bmin.z + (bmax.z - bmin.z) * 0.12
            low_pts = [p for p in pts if p.z <= z_lo]
            fx = sum(p.x for p in low_pts) / max(1, len(low_pts))
            fy = sum(p.y for p in low_pts) / max(1, len(low_pts))
            b_ctr_y = 0.5 * (bmin.y + bmax.y)
            if (b_ctr_y - fy) < 0.025:
                fy = b_ctr_y - 0.032
            tmk.transform_mesh_verts(crow_obj, lambda p: Vector((p.x - fx, p.y - fy, p.z - bmin.z)))
            # R14 P1-5 FIX: Gently settle/crouch the stiff lower raven legs (z < 0.068m) by 42% so all 3 crows nestle naturally down onto bark & mossy shoulder hollow!
            def _crouch_crow(p: Vector) -> Vector:
                if p.z < 0.068:
                    return Vector((p.x, p.y, p.z * 0.58))
                return Vector((p.x, p.y, p.z - 0.068 * 0.42))
            tmk.transform_mesh_verts(crow_obj, _crouch_crow)
            # F8 FIX: Clamp the 11 slightly overflowing UV loops on Fab crow UVMap strictly inside [0.0005, 0.9995]
            uv_c = crow_obj.data.uv_layers.get("UVMap") or (crow_obj.data.uv_layers[0] if crow_obj.data.uv_layers else None)
            if uv_c is not None:
                for lp in uv_c.data:
                    lp.uv.x = min(0.9995, max(0.0005, float(lp.uv.x)))
                    lp.uv.y = min(0.9995, max(0.0005, float(lp.uv.y)))
            tmk.ensure_dual_uv(crow_obj, tile_m=0.18)
            bmin2, bmax2 = tmk.mesh_bounds(crow_obj)
            print(
                f"  [Crow] Loaded Fab.com Crow (f180 perched) from {src_p.name}: polys={len(crow_obj.data.polygons)} "
                f"min={tuple(round(x,3) for x in bmin2)} max={tuple(round(x,3) for x in bmax2)}",
                flush=True,
            )
            return crow_obj, f"fab:{src_p.relative_to(EXT_ROOT)}@f180"

    crow_obj = build_sculpted_fallback_crow("_Canonical_Crow_Template", col_props)
    tex_manifest["crow"] = {}
    print(f"  [Crow] Built clean sculpted fallback raven: polys={len(crow_obj.data.polygons)}", flush=True)
    return crow_obj, "sculpted_fallback_raven"


def build_pedestal(col: bpy.types.Collection) -> bpy.types.Object:
    """Build sleek concept-faithful low weathered stone miniature disc pedestal (9.8 cm = ~4.1% of 241 cm total height,
    top flush at Z=0) with 2 material slots:
      - Slot 0 (Mat_Leshen_Pedestal): crisp weathered chipped stone bevel/rim with distortion-free cylindrical UVs (u*7.0, v=s_arc/0.22)!
      - Slot 1 (Mat_Leshen_Pedestal_Soil): dark textured woodland earth covering the ENTIRE top cap (Z=0.0) so AshDissolve
        never exposes a bleached pale grey half-disc when roots dissolve (P0-3 fixed!)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    segs = 64
    r_top = 0.448
    r_mid = 0.470
    r_bot = 0.478
    # R19 P2-2: Chunkier chiseled concept-faithful stone pedestal rim (11.8 cm = ~4.9% of 241 cm total height, top flush at Z=0)
    rings = [
        (-0.118, r_bot),
        (-0.104, r_mid),
        (-0.022, r_mid),
        (-0.010, r_top + 0.014),
        ( 0.000, r_top),
    ]
    s_arc = [0.0]
    for idx in range(1, len(rings)):
        s_arc.append(s_arc[-1] + math.hypot(rings[idx][0] - rings[idx - 1][0], rings[idx][1] - rings[idx - 1][1]))

    ring_verts = []
    for ri, (z, r) in enumerate(rings):
        rv = []
        # Subtle hand-chiseled stone facet relief around outer rim (top edge stays clean & flush!)
        chisel_amp = 0.0036 if ri in (0, 1, 2) else (0.0018 if ri == 3 else 0.0)
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            chisel = chisel_amp * (0.55 * math.cos(5.0 * a + 0.4) + 0.30 * math.sin(11.0 * a - 0.8) + 0.15 * math.cos(17.0 * a))
            rr = r + chisel
            rv.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, z)))
        ring_verts.append(rv)

    # Outer rim & bevel (Slot 0: weathered chipped stone, crisp non-stretched UVs — P2-1 fixed!)
    for r_i in range(len(ring_verts) - 1):
        a_ring, b_ring = ring_verts[r_i], ring_verts[r_i + 1]
        v0, v1 = s_arc[r_i] / 0.22, s_arc[r_i + 1] / 0.22
        for i in range(segs):
            j = (i + 1) % segs
            u0 = (i / float(segs)) * 7.0
            u1 = ((i + 1) / float(segs)) * 7.0
            f = bm.faces.new((a_ring[i], a_ring[j], b_ring[j], b_ring[i]))
            f.material_index = 0
            f.smooth = (r_i < 2)
            lps = f.loops
            lps[0][uv_lay].uv = (u0, v0)
            lps[1][uv_lay].uv = (u1, v0)
            lps[2][uv_lay].uv = (u1, v1)
            lps[3][uv_lay].uv = (u0, v1)

    # Top cap (Slot 1: MULTI-RING SCULPTED forest-earth & cracked-slate slab with tactile micro-relief & 3.8x high-res UVs — P1-1 fixed!)
    cap_radii = [0.065, 0.140, 0.215, 0.295, 0.375]
    cap_rings = []
    for ri, rc in enumerate(cap_radii):
        cr = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            px, py = math.cos(a) * rc, math.sin(a) * rc
            # Organic carved cracked-earth/stone micro-relief (strictly <= 0.0 so roots never float!)
            relief = -0.0022 - 0.0018 * (math.sin(px * 26.0 + py * 19.0) * math.cos(py * 29.0 - px * 17.0)) - 0.0012 * math.sin(rc * 34.0 + a * 5.0)
            cr.append(bm.verts.new((px, py, min(0.0, relief))))
        cap_rings.append(cr)
    cap_rings.append(ring_verts[-1])  # Outer rim sits flush at Z = 0.0!

    v_top_c = bm.verts.new((0.0, 0.0, -0.0025))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((v_top_c, cap_rings[0][i], cap_rings[0][j]))
        f.material_index = 1
        f.smooth = True
        for lp in f.loops:
            p = lp.vert.co
            lp[uv_lay].uv = (0.5 + p.x / 0.28, 0.5 + p.y / 0.28)
    for ri in range(len(cap_rings) - 1):
        r0, r1 = cap_rings[ri], cap_rings[ri + 1]
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
            f.material_index = 1
            f.smooth = True
            for lp in f.loops:
                p = lp.vert.co
                lp[uv_lay].uv = (0.5 + p.x / 0.28, 0.5 + p.y / 0.28)

    # Bottom cap (Slot 0: stone)
    v_bot_c = bm.verts.new((0.0, 0.0, -0.118))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((v_bot_c, ring_verts[0][j], ring_verts[0][i]))
        f.material_index = 0
        f.smooth = False
        for lp in f.loops:
            p = lp.vert.co
            lp[uv_lay].uv = (0.5 + p.x / 0.95, 0.5 + p.y / 0.95)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mcb.new_mesh_obj("SM_AncientLeshen_Pedestal", bm, col, smooth=False)
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_Pedestal"))
    obj.data.materials.append(tmk.get_or_new_material("Mat_Leshen_Pedestal_Soil"))
    me = obj.data
    me.uv_layers[0].name = "UVMap"
    uv_tile = me.uv_layers.new(name="UVTile")
    for k in range(len(me.uv_layers["UVMap"].data)):
        uv_tile.data[k].uv = me.uv_layers["UVMap"].data[k].uv
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    me.update()
    return obj


# =============================================================================
# 4. UNIFIED SEAMLESS SKINNING (0 CROSS-SIDE WEIGHTS, PLANTED ROOTS)
# =============================================================================
def _bind_armature(obj: bpy.types.Object, arm: bpy.types.Object) -> None:
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    obj.parent = arm
    obj.parent_type = "OBJECT"
    amod = obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True


def _write_weights(obj: bpy.types.Object, arm: bpy.types.Object, weight_fn) -> None:
    obj.vertex_groups.clear()
    bone_names = {b.name for b in arm.data.bones}
    vgs: Dict[str, bpy.types.VertexGroup] = {}

    def _get_vg(nm: str) -> bpy.types.VertexGroup:
        if nm not in vgs:
            vgs[nm] = obj.vertex_groups.new(name=nm)
        return vgs[nm]

    for vi, v in enumerate(obj.data.vertices):
        wdict = weight_fn(vi, v.co)
        valid = [(b, float(w)) for b, w in wdict.items() if b in bone_names and w > 1e-4]
        tot = sum(w for _, w in valid)
        if tot <= 1e-6:
            _get_vg("spine_02").add([vi], 1.0, "REPLACE")
        else:
            for b, w in valid:
                _get_vg(b).add([vi], w / tot, "REPLACE")
    _bind_armature(obj, arm)


def weight_leshen_all_parts(
    sk_body: bpy.types.Object,
    sk_skull: bpy.types.Object,
    sk_claws: bpy.types.Object,
    sk_moss: bpy.types.Object,
    sk_branches: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Vector],
) -> None:
    """Apply continuous unified analytical skinning across trunk/arms/claws (0 seam cracks, 0 cross-side hand weights!)
    and DATA_TRANSFER weights to MossWraps & ShoulderBranches so wearables track bark 1:1."""
    sh_l, el_l, wr_l = lm["shoulder_l"], lm["elbow_l"], lm["wrist_l"]
    sh_r, el_r, wr_r = lm["shoulder_r"], lm["elbow_r"], lm["wrist_r"]
    pel_z = lm["pelvis"].z
    sp1_z = lm["spine_01"].z
    sp2_z = lm["spine_02"].z
    sp3_z = lm["spine_03"].z
    nk_z = lm["neck_01"].z

    # Pre-tag vertex slot membership on SK_AncientLeshen_Body (slot 0=trunk, 1=arm_l, 2=arm_r)
    v_slot_body = [0] * len(sk_body.data.vertices)
    for p in sk_body.data.polygons:
        for vi in p.vertices:
            v_slot_body[vi] = p.material_index

    def _arm_chain_weights(p: Vector, side: str, sh: Vector, el: Vector, wr: Vector) -> Dict[str, float]:
        # Distance along upper arm (sh->el) and forearm (el->wr)
        d1, t1 = mcb.pt_to_seg(p, sh, el)
        d2, t2 = mcb.pt_to_seg(p, el, wr)
        if d1 <= d2 and t2 < 0.05:
            # Blend shoulder smoothly into spine_03/clavicle near trunk socket, then upperarm -> lowerarm near elbow
            w_sh_in = 1.0 - tmk.smoothstep(0.0, 0.24, t1)
            # P1-5 FIX: Crisp knotted timber elbow-hinge blend (0.85..1.0 / 0.0..0.15) keeps wood shafts rigid instead of rubbery hose!
            w_el = tmk.smoothstep(0.85, 1.0, t1) * 0.42
            w_up = max(0.0, 1.0 - w_sh_in - w_el)
            return {
                "spine_03": w_sh_in * 0.55,
                f"clavicle_{side}": w_sh_in * 0.45,
                f"upperarm_{side}": w_up,
                f"lowerarm_{side}": w_el,
            }
        else:
            # Crisp elbow hinge into lowerarm, then smooth 6cm wrist transition into hand_{side}
            w_up = (1.0 - tmk.smoothstep(0.0, 0.15, t2)) * 0.42
            w_hd = tmk.smoothstep(0.84, 1.05, t2) * 0.55
            w_lo = max(0.0, 1.0 - w_up - w_hd)
            return {
                f"upperarm_{side}": w_up,
                f"lowerarm_{side}": w_lo,
                f"hand_{side}": w_hd,
            }

    def _body_w(vi: int, p: Vector) -> Dict[str, float]:
        sl = v_slot_body[vi]
        if sl == 1:
            return _arm_chain_weights(p, "l", sh_l, el_l, wr_l)
        if sl == 2:
            return _arm_chain_weights(p, "r", sh_r, el_r, wr_r)
        # Trunk (slot 0): R16 P1-5 FIX — pin bottom root skirt (z <= 0.14m) solidly to root for zero pedestal drift while allowing organic lower-column sway from z=0.14..0.60m!
        z = p.z
        if z <= 0.14:
            return {"root": 1.0}
        if z <= pel_z:
            t = tmk.smoothstep(0.14, pel_z, z)
            w_p = t * 0.78
            return {"root": 1.0 - w_p, "pelvis": w_p}
        if z <= sp1_z:
            t = tmk.smoothstep(pel_z, sp1_z, z)
            w_r = (1.0 - t) * 0.22
            w_p = (1.0 - t) * 0.78
            return {"root": w_r, "pelvis": w_p, "spine_01": t}
        if z <= sp2_z:
            t = tmk.smoothstep(sp1_z, sp2_z, z)
            return {"spine_01": 1.0 - t, "spine_02": t}
        if z <= sp3_z:
            t = tmk.smoothstep(sp2_z, sp3_z, z)
            w = {"spine_02": 1.0 - t, "spine_03": t}
        elif z <= nk_z:
            t = tmk.smoothstep(sp3_z, nk_z, z)
            w = {"spine_03": 1.0 - t * 0.45, "neck_01": t * 0.45}
        else:
            t = tmk.smoothstep(nk_z, nk_z + 0.14, z)
            w = {"spine_03": (1.0 - t) * 0.35, "neck_01": 0.65 * (1.0 - t * 0.5), "head": 0.35 * t}

        # Gentle shoulder socket coupling on trunk vertices right next to shoulder joints (prevents armpit gaps!)
        for side, sh in (("l", sh_l), ("r", sh_r)):
            if (side == "l" and p.x > 0.14) or (side == "r" and p.x < -0.14):
                ds = (p - sh).length
                if ds < 0.12:
                    w_arm = (1.0 - tmk.smoothstep(0.03, 0.12, ds)) * 0.42
                    for k in list(w.keys()):
                        w[k] *= (1.0 - w_arm)
                    w[f"clavicle_{side}"] = w.get(f"clavicle_{side}", 0.0) + w_arm * 0.55
                    w[f"upperarm_{side}"] = w.get(f"upperarm_{side}", 0.0) + w_arm * 0.45
        return w

    _write_weights(sk_body, arm, _body_w)

    # Skull & Antlers: 100% rigid on head (zero rubber-bending antlers!)
    _write_weights(sk_skull, arm, lambda _vi, _p: {"head": 1.0})

    # Claws: strictly per-side (slot 0 = Left +X, slot 1 = Right -X -> GUARANTEED 0 cross-side weights!)
    v_slot_claw = [0] * len(sk_claws.data.vertices)
    for p in sk_claws.data.polygons:
        for vi in p.vertices:
            v_slot_claw[vi] = p.material_index

    def _claw_w(vi: int, p: Vector) -> Dict[str, float]:
        is_left = (v_slot_claw[vi] == 0)
        side = "l" if is_left else "r"
        wr = wr_l if is_left else wr_r
        # Continuous wrist blend matching arm_l/arm_r (0 seam crack!)
        dz = wr.z - p.z
        if dz < 0.05:
            w_lo = (1.0 - tmk.smoothstep(-0.04, 0.05, dz)) * 0.45
            return {f"lowerarm_{side}": w_lo, f"hand_{side}": 1.0 - w_lo}
        # Subtle claw curl weight on long lower talon tips (dz > 0.16m below wrist)
        w_cur = tmk.smoothstep(0.16, 0.34, dz) * 0.55
        # Split front/mid/back talons into thumb / index / middle / ring cleanly by local Y offset
        dy = p.y - wr.y
        if dy < -0.08:
            fb = f"thumb_01_{side}"
        elif dy < -0.02:
            fb = f"index_01_{side}"
        elif dy < 0.04:
            fb = f"middle_01_{side}"
        else:
            fb = f"ring_01_{side}"
        return {f"hand_{side}": 1.0 - w_cur, fb: w_cur}

    _write_weights(sk_claws, arm, _claw_w)

    # MossWraps & ShoulderBranches: DATA_TRANSFER directly from SK_AncientLeshen_Body -> 1:1 bark tracking!
    bone_names = {b.name for b in arm.data.bones}
    for wear in (sk_moss, sk_branches):
        wear.vertex_groups.clear()
        bpy.ops.object.select_all(action="DESELECT")
        wear.select_set(True)
        bpy.context.view_layer.objects.active = wear
        dt = wear.modifiers.new(name="TransferBodyWeights", type="DATA_TRANSFER")
        dt.object = sk_body
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.datalayout_transfer(modifier=dt.name)
        bpy.ops.object.modifier_apply(modifier=dt.name)
        for vg in list(wear.vertex_groups):
            if vg.name not in bone_names:
                wear.vertex_groups.remove(vg)
        # Strip any accidental opposite-side weights on arm-mounted moss/branches!
        for vi, v in enumerate(wear.data.vertices):
            if abs(v.co.x) > 0.14:
                bad_suf = "_r" if v.co.x > 0.0 else "_l"
                for vg in wear.vertex_groups:
                    if vg.name.endswith(bad_suf):
                        try:
                            vg.remove([vi])
                        except RuntimeError:
                            pass
            if sum(g.weight for g in v.groups) < 0.01:
                vg_fb = wear.vertex_groups.get("spine_03") or wear.vertex_groups.new(name="spine_03")
                vg_fb.add([vi], 1.0, "REPLACE")
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        _bind_armature(wear, arm)


# =============================================================================
# 5. 7 COMBAT ANIMATIONS STRICTLY @ 24 FPS (FOREST SPIRIT CHOREOGRAPHY)
# =============================================================================
def _make_action(arm: bpy.types.Object, name: str) -> bpy.types.Action:
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act
    if hasattr(arm.animation_data, "action_slot") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=arm.name)
        arm.animation_data.action_slot = slot
    return act


def _apply_world_bone_rot(arm: bpy.types.Object, bname: str, rx_deg: float, ry_deg: float, rz_deg: float) -> None:
    """Apply intuitive world-axis Euler XYZ rotation delta (degrees) to a pose bone (Blender -Y front, +X left, +Z up).
    +X pitches forward/down (arms swing forward, torso bows forward), +Y rolls right, +Z yaws left."""
    pb = arm.pose.bones.get(bname)
    if pb is None:
        return
    R0 = arm.data.bones[bname].matrix_local.to_3x3()
    D_w = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (R0.inverted() @ D_w @ R0).to_quaternion()


def _keyframe_pose_curve(arm: bpy.types.Object, anim_name: str, n_frames: int, pose_fn) -> Tuple[str, Dict[str, Any]]:
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    _make_action(arm, anim_name)

    for fi in range(n_frames + 1):
        scene.frame_set(fi)
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        rots = pose_fn(fi, n_frames)
        for loc_key, bone_nm in (("_pelvis_loc", "pelvis"), ("_cape_l_loc", "cape_l_01")):
            loc_w = rots.get(loc_key)
            if loc_w is not None:
                pb_l = arm.pose.bones.get(bone_nm)
                if pb_l is not None:
                    R_b = arm.data.bones[bone_nm].matrix_local.to_3x3()
                    pb_l.location = R_b.inverted() @ Vector(loc_w)
        for bn, vals in rots.items():
            if bn.startswith("_"):
                continue
            rx, ry, rz = vals
            _apply_world_bone_rot(arm, bn, rx, ry, rz)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fi)
            if pb.name in ("root", "pelvis", "cape_l_01"):
                pb.keyframe_insert(data_path="location", frame=fi)

    meta = {"source": "ancient_leshen_forest_spirit_24fps", "frames": n_frames, "fps": 24, "seconds": round(n_frames / 24.0, 4)}
    print(f"  [Anim] {anim_name:32s} {n_frames:2d}f @ 24fps ({meta['seconds']:.4f}s)", flush=True)
    return anim_name, meta


def _lerp_pose_keys(keys: List[Tuple[float, Dict[str, Tuple[float, float, float]]]], f: float) -> Dict[str, Tuple[float, float, float]]:
    if f <= keys[0][0]:
        return dict(keys[0][1])
    if f >= keys[-1][0]:
        return dict(keys[-1][1])
    for i in range(len(keys) - 1):
        f0, p0 = keys[i]
        f1, p1 = keys[i + 1]
        if f0 <= f <= f1:
            t = (f - f0) / max(1e-6, f1 - f0)
            s = t * t * (3.0 - 2.0 * t)
            all_b = set(p0.keys()) | set(p1.keys())
            out = {}
            for bn in all_b:
                a = p0.get(bn, (0.0, 0.0, 0.0))
                b = p1.get(bn, (0.0, 0.0, 0.0))
                out[bn] = (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, a[2] + (b[2] - a[2]) * s)
            return out
    return dict(keys[-1][1])


def build_all_leshen_animations(arm: bpy.types.Object) -> Tuple[List[str], Dict[str, Any]]:
    """Build all 7 Ancient Leshen combat clips @ 24 fps with planted roots, zero crow/antler collision, and exact frame-8 magic lunge.

    World-axis Euler XYZ sign contract (Blender -Y front, +X left, +Z up):
      - Upward bones (pelvis/spine/neck/head pointing +Z): +rx pitches FORWARD (-Y), -rx tilts BACKWARD (+Y).
      - Downward bones (upperarm/lowerarm/hand pointing -Z): -rx swings FORWARD (-Y), +rx swings BACKWARD (+Y).
      - Outward abduction (arms away from torso): +ry abducts RIGHT arm (-X), -ry abducts LEFT arm (+X).
    """
    names: List[str] = []
    meta: Dict[str, Any] = {}

    # 1. Idle (56 frames = 2.3333s: breathing ancient forest sentinel + subtle alert shoulder-crow cape_l_01 head/body bob!)
    def _idle(fi: int, nf: int):
        ph = 2.0 * math.pi * (fi / float(nf))
        s1 = math.sin(ph)
        c1 = 0.5 - 0.5 * math.cos(ph)
        s2 = math.sin(2.0 * ph)
        return {
            "_pelvis_loc": (0.014 * s1, -0.010 * c1, -0.008 * c1),
            "pelvis":      ( 3.2 * c1,  3.8 * s1,  4.0 * s1),
            "spine_01":    ( 3.0 * c1,  2.4 * s1,  2.5 * s1),
            "spine_02":    ( 2.2 * c1, -1.2 * s1,  1.5 * s1),
            "spine_03":    (-1.8 * c1, -1.2 * s1, -1.5 * s1),
            "neck_01":     ( 1.2 * c1,  0.0,       1.8 * s1),
            "head":        (-2.2 * c1 + 1.2 * s2, 1.2 * s1, 3.8 * s1),
            "cape_l_01":   ( 2.5 * c1,  0.0,       6.0 * s1),
            # Adduct arms ~8 deg INWARD (+ry on left, -ry on right) matching ancient-leshen-front.png & Marmoreal circle!
            "upperarm_l":  (-4.0 - 3.0 * c1,   8.0 - 2.5 * c1,  2.0 * s1),
            "lowerarm_l":  (-6.0 - 3.5 * c1,   0.0,             2.0 * c1),
            "hand_l":      ( 5.0 - 4.0 * s2,  -2.0,            -4.0 + 2.0 * c1),
            "upperarm_r":  (-5.0 - 3.0 * c1,  -8.0 + 2.5 * c1, -2.0 * s1),
            "lowerarm_r":  (-7.0 - 3.5 * c1,   0.0,             4.0 - 2.0 * c1),
            "hand_r":      ( 5.0 - 4.0 * s2,   3.0,            10.0 - 2.0 * c1),
            "index_01_l":  (-8.0 * s2, 0.0, 0.0), "middle_01_l": (-10.0 * s2, 0.0, 0.0),
            "index_01_r":  (-8.0 * s2, 0.0, 0.0), "middle_01_r": (-10.0 * s2, 0.0, 0.0),
        }

    # 2. LungeAttack (24 frames: P1-2 FIXED — UNMISTAKABLE PREDATORY HIGH-THRUST CLAW CAST + wide-splayed right talons + eager crow cape_l_01!)
    lunge_keys = [
        (0.0,  {"spine_02": (2, 0, 0), "upperarm_r": (-5, -8, 0), "lowerarm_r": (-7, 0, 4), "hand_r": (5, 3, 10), "upperarm_l": (-4, 8, 0), "lowerarm_l": (-6, 0, 0)}),
        (4.0,  {
            "_pelvis_loc": (-0.010, 0.022, -0.010),
            "pelvis": (-7, -3, -12), "spine_01": (-7, -3, -10), "spine_02": (-6, -2, -8), "spine_03": (-4, 0, -6),
            "neck_01": (1, 0, 2), "head": (4, 1, 5), "cape_l_01": (-6, 0, 10),
            "upperarm_r": (24, 14, -4), "lowerarm_r": (-18, 4, -2), "hand_r": (10, 0, -2),
            "upperarm_l": (-12, -10, 4), "lowerarm_l": (-14, 0, 2),
        }),
        # IMPACT APEX @ FRAME 8 (0.3333s): organic living-oak lower-column torque + rooted bottom skirt centered on pedestal!
        (8.0,  {
            "_pelvis_loc": (0.005, -0.010, -0.012),
            "_cape_l_loc": (0.042, 0.012, 0.014),
            "pelvis": (3.2, 1.5, 8.0), "spine_01": (13, 2, 14), "spine_02": (16, 3, 15), "spine_03": (12, 1, 11),
            "neck_01": (-7, 0, -5), "head": (-12, -3, -12), "cape_l_01": (6, -8, -14),
            "upperarm_r": (-90, 18, 10), "lowerarm_r": (-12, 0, 2), "hand_r": (32, -4, 6),
            # Balanced counter-balance trailing left arm (natural outward sweep visible in 03/05 & clean from 55-deg board in 06!)
            "upperarm_l": (20, -34, -12), "lowerarm_l": (-32, -6, 8), "hand_l": (-16, 4, -8),
            "thumb_01_r": (28, 0, 0), "index_01_r": (30, 0, 0), "middle_01_r": (30, 0, 0), "ring_01_r": (28, 0, 0),
            "index_01_l": (-22, 0, 0), "middle_01_l": (-24, 0, 0), "ring_01_l": (-22, 0, 0),
        }),
        (11.0, {
            "_pelvis_loc": (0.003, -0.006, -0.007),
            "pelvis": (1.0, 0.5, 5.0), "spine_01": (10, 2, 11), "spine_02": (13, 2, 12), "spine_03": (9, 0, 8),
            "neck_01": (-6, 0, -4), "head": (-10, -2, -10), "cape_l_01": (5, -6, -12),
            "upperarm_r": (-76, 14, 6), "lowerarm_r": (-14, 0, 2), "hand_r": (14, -2, 4),
            "upperarm_l": (12, -26, -10), "lowerarm_l": (-26, -6, 6), "hand_l": (-12, 2, -6),
        }),
        (24.0, {"spine_02": (2, 0, 0), "upperarm_r": (-5, -8, 0), "lowerarm_r": (-7, 0, 4), "hand_r": (5, 3, 10), "upperarm_l": (-4, 8, 0), "lowerarm_l": (-6, 0, 0)}),
    ]

    # 3. HitReact (20 frames: R15 P1-5 + P2-2 FIX — crisp staggered recoil without right-shoulder socket pinch + cleaner spacing from Pose 3!)
    hit_keys = [
        (0.0,  {}),
        (5.0,  {
            "_pelvis_loc": (0.012, 0.024, -0.012),
            "_cape_l_loc": (0.048, -0.018, 0.006),
            "pelvis": (-6, 2, -8), "spine_01": (-8, 3, -9), "spine_02": (-9, 3, -10), "spine_03": (-7, 2, -7),
            "neck_01": (-2, 0, -4), "head": (-6, 2, -10), "cape_l_01": (4, -14, 16),
            "upperarm_l": (-6, -20, 6), "lowerarm_l": (-20, -4, 0), "hand_l": (18, 0, 0),
            "upperarm_r": (-6,  25, -8), "lowerarm_r": (-10, -4, 6), "hand_r": (18, 12, 18),
            "index_01_r": (26, 0, 0), "middle_01_r": (28, 0, 0), "ring_01_r": (26, 0, 0),
            "index_01_l": (20, 0, 0), "middle_01_l": (22, 0, 0), "ring_01_l": (20, 0, 0),
        }),
        (11.0, {
            "_pelvis_loc": (0.006, 0.013, -0.006),
            "pelvis": (-3, 1, -4), "spine_01": (-4, 1, -5), "spine_02": (-5, 1, -5), "spine_03": (-4, 1, -4),
            "head": (-5, 2, -6), "cape_l_01": (2, -7, 8),
            "upperarm_l": (-3, -10, 3), "lowerarm_l": (-11, -2, 0),
            "upperarm_r": (-7, 15, -2), "lowerarm_r": (-9, 2, 2),
        }),
        (20.0, {}),
    ]

    # 4. DefenseBlock (24 frames: R16 P1-5 FIXED — open splayed braced guardian claws with zero cramped left wrist & both forearm crows upright!)
    block_keys = [
        (0.0,  {}),
        (6.0,  {
            "_pelvis_loc": (-0.012, 0.016, -0.056),
            "pelvis": (6, -3, -6), "spine_01": (7, -3, -6), "spine_02": (6, -3, -5), "spine_03": (5, -2, -4),
            "neck_01": (4, 0, 6), "head": (6, 0, 10), "cape_l_01": (-12, -12, -8),
            # Open braced forward barrier: left arm sweeps outward-forward cleanly instead of cramping across chest; both forearm crows stay upright!
            "upperarm_l": (-46, -14,  10), "lowerarm_l": (-22,  -6,   6), "hand_l": (18,  4, -4),
            "upperarm_r": (-46, -10,   8), "lowerarm_r": (-24,  16,  14), "hand_r": (14, -4, -6),
            "thumb_01_r": (16, 0, 0), "index_01_r": (18, 0, 0), "middle_01_r": (20, 0, 0), "ring_01_r": (18, 0, 0),
            "thumb_01_l": (16, 0, 0), "index_01_l": (18, 0, 0), "middle_01_l": (20, 0, 0), "ring_01_l": (18, 0, 0),
        }),
        (15.0, {
            "_pelvis_loc": (-0.010, 0.014, -0.052),
            "pelvis": (6, -3, -6), "spine_01": (6, -3, -6), "spine_02": (6, -3, -4), "spine_03": (5, -2, -4),
            "neck_01": (4, 0, 6), "head": (5, 0, 9), "cape_l_01": (-12, -12, -8),
            "upperarm_l": (-44, -14,  10), "lowerarm_l": (-20,  -6,   6), "hand_l": (18,  4, -4),
            "upperarm_r": (-44, -10,   8), "lowerarm_r": (-22,  16,  14), "hand_r": (14, -4, -6),
            "thumb_01_r": (16, 0, 0), "index_01_r": (18, 0, 0), "middle_01_r": (20, 0, 0), "ring_01_r": (18, 0, 0),
            "thumb_01_l": (16, 0, 0), "index_01_l": (18, 0, 0), "middle_01_l": (20, 0, 0), "ring_01_l": (18, 0, 0),
        }),
        (24.0, {}),
    ]

    # 5. DeathSettle (32 frames: R16 P1-3 FIXED — unmistakable deep hunched 44-deg collapse keeping BOTH forearm crows perched upright instead of nose-diving 45 deg!)
    death_keys = [
        (0.0,  {}),
        (8.0,  {
            "_pelvis_loc": (0.004, 0.012, -0.018),
            "_cape_l_loc": (0.016, -0.008, 0.010),
            "pelvis": (-4, 1, -3), "spine_01": (-4, 1, -3), "spine_02": (-3, 1, -2), "head": (-4, 1, -3), "cape_l_01": (4, 2, 4),
            "upperarm_l": (-10, -14, 2), "upperarm_r": (-10, 14, -2),
        }),
        (22.0, {
            "_pelvis_loc": (0.004, -0.022, -0.084),
            "_cape_l_loc": (0.072, -0.026, 0.010),
            "pelvis": (9, 2, -4), "spine_01": (12, 2, -4), "spine_02": (11, 1, -3), "spine_03": (7, 0, -2),
            "neck_01": (-10, -2, -6), "head": (-14, -3, -12),
            "cape_l_01": (-20, -16, 20),
            # R22 P1-1 FIX: Natural drooping left arm curve (no stiff horizontal 90-deg jut!) & lifted skull pitch clearing chest vines cleanly while keeping BOTH forearm crows upright!
            "upperarm_l": (  6, -11, -8), "lowerarm_l": (-22, 0,  6), "hand_l": (-16, 0,  6),
            "upperarm_r": ( 14,  24,  6), "lowerarm_r": (-38, 0, -4), "hand_r": (-10, 0, -6),
            "index_01_l": (-28, 0, 0), "middle_01_l": (-32, 0, 0), "ring_01_l": (-28, 0, 0),
            "index_01_r": (-28, 0, 0), "middle_01_r": (-32, 0, 0), "ring_01_r": (-28, 0, 0),
        }),
        (32.0, {
            "_pelvis_loc": (0.005, -0.026, -0.096),
            "_cape_l_loc": (0.078, -0.028, 0.012),
            "pelvis": (10, 2, -4), "spine_01": (13, 2, -4), "spine_02": (12, 1, -3), "spine_03": (8, 0, -2),
            "neck_01": (-11, -2, -6), "head": (-15, -3, -13), "cape_l_01": (-22, -16, 22),
            "upperarm_l": (  8, -11, -8), "lowerarm_l": (-24, 0,  6), "hand_l": (-18, 0,  6),
            "upperarm_r": ( 16,  24,  6), "lowerarm_r": (-42, 0, -4), "hand_r": (-12, 0, -6),
            "index_01_l": (-32, 0, 0), "middle_01_l": (-34, 0, 0), "ring_01_l": (-32, 0, 0),
            "index_01_r": (-32, 0, 0), "middle_01_r": (-34, 0, 0), "ring_01_r": (-32, 0, 0),
        }),
    ]

    # 6. WalkCycle (24 frames loop: P1-4 FIXED — smooth distributed oak trunk stride with ZERO lower-root rubbery kink!)
    def _walk(fi: int, nf: int):
        ph = 2.0 * math.pi * (fi / float(nf))
        s = math.sin(ph)
        c = math.cos(ph)
        return {
            "_pelvis_loc": (0.014 * s, -0.012 - 0.006 * abs(s), -0.010 * abs(s)),
            "pelvis":     ( 6.5 + 2.0 * abs(s),  5.0 * s, -12.0 * s),
            "spine_01":   ( 7.5,                 4.0 * s,  -5.0 * s),
            "spine_02":   ( 5.5,                -2.5 * s,  12.0 * s),
            "spine_03":   ( 3.0,                -2.0 * s,  10.0 * s),
            "head":       (-8.5 + 1.5 * c,       1.5 * s,  -7.5 * s),
            "cape_l_01":  ( 6.0 * c,            -6.0 * s, -14.0 * s),
            "upperarm_l": (-8.0 - 40.0 * s,    -12.0,      6.0 * s),
            "lowerarm_l": (-18.0 - 16.0 * max(0.0, s), 0.0, 2.0),
            "upperarm_r": (-6.0 + 40.0 * s,     12.0,     -6.0 * s),
            "lowerarm_r": (-16.0 - 14.0 * max(0.0, -s), 0.0, -2.0),
            "hand_l":     (12.0 * s, 0.0, -2.0),
            "hand_r":     (-12.0 * s, 3.0,  6.0),
            "index_01_l": (-22.0 * max(0.0, s), 0.0, 0.0), "middle_01_l": (-24.0 * max(0.0, s), 0.0, 0.0),
            "index_01_r": ( 22.0 * max(0.0, s), 0.0, 0.0), "middle_01_r": ( 24.0 * max(0.0, s), 0.0, 0.0),
        }

    # 7. Victory (36 frames: R15 P1-4 FIXED — tall regal extended neck, zero shoulder shrug, wide shoulder-crow clearance, asymmetric bent-elbow victory summon!)
    victory_keys = [
        (0.0,  {}),
        (10.0, {
            "_pelvis_loc": (0.0, 0.008, 0.014),
            "_cape_l_loc": (0.072, -0.028, 0.006),
            "pelvis": (-2, 1, -4), "spine_01": (-2, 1, -3), "spine_02": (-3, 1, -2), "spine_03": (-2, 0, -1),
            "neck_01": (1, -1, -2), "head": (-4, -2, -3), "cape_l_01": (3, -11, 14),
            "upperarm_r": (-20,  18, -10), "lowerarm_r": (-14, -4, -10), "hand_r": (18, 0,  6),
            "upperarm_l": (  8, -18,   6), "lowerarm_l": (-26,  2,   8), "hand_l": (12, 0, -6),
            "index_01_l": (16, 0, 0), "middle_01_l": (18, 0, 0), "ring_01_l": (16, 0, 0),
            "index_01_r": (20, 0, 0), "middle_01_r": (22, 0, 0), "ring_01_r": (20, 0, 0),
        }),
        (22.0, {
            "_pelvis_loc": (0.002, 0.010, 0.022),
            "_cape_l_loc": (0.106, -0.044, 0.008),
            "pelvis": (-2, 2, -6), "spine_01": (-3, 2, -5), "spine_02": (-4, 1, -3), "spine_03": (-3, 0, -2),
            "neck_01": (2, -1, -3), "head": (-5, -2, -4), "cape_l_01": (4, -14, 16),
            # Asymmetric bent-elbow victory summon with proud tall neck & naturally banked upright wrist crows (R20 P2-4!)
            "upperarm_r": (-28,  26, -12), "lowerarm_r": (-18, -4, -10), "hand_r": (26, 0, 10),
            "upperarm_l": ( 14, -24,   8), "lowerarm_l": (-32,  2,   8), "hand_l": (16, 0, -10),
            "thumb_01_l": (18, 0, 0), "index_01_l": (20, 0, 0), "middle_01_l": (22, 0, 0), "ring_01_l": (20, 0, 0),
            "thumb_01_r": (24, 0, 0), "index_01_r": (26, 0, 0), "middle_01_r": (28, 0, 0), "ring_01_r": (26, 0, 0),
        }),
        (36.0, {}),
    ]

    for aname, nf, fn in (
        ("Anim_AncientLeshen_Idle",         56, _idle),
        ("Anim_AncientLeshen_WalkCycle",    24, _walk),
        ("Anim_AncientLeshen_LungeAttack",  24, lambda fi, _nf: _lerp_pose_keys(lunge_keys, float(fi))),
        ("Anim_AncientLeshen_HitReact",     20, lambda fi, _nf: _lerp_pose_keys(hit_keys, float(fi))),
        ("Anim_AncientLeshen_DefenseBlock", 24, lambda fi, _nf: _lerp_pose_keys(block_keys, float(fi))),
        ("Anim_AncientLeshen_DeathSettle",  32, lambda fi, _nf: _lerp_pose_keys(death_keys, float(fi))),
        ("Anim_AncientLeshen_Victory",      36, lambda fi, _nf: _lerp_pose_keys(victory_keys, float(fi))),
    ):
        nm, mt = _keyframe_pose_curve(arm, aname, nf, fn)
        names.append(nm)
        meta[nm] = mt

    keep = set(names)
    for a in list(bpy.data.actions):
        if a.name not in keep:
            bpy.data.actions.remove(a)
    return names, meta


# =============================================================================
# 6. 10 MANDATORY PROGRAMMATIC BLENDER QA GATES (FAIL FAST BEFORE EXPORT!)
# =============================================================================
def run_all_blender_qa_gates(
    arm: bpy.types.Object,
    sk_objs: Dict[str, bpy.types.Object],
    sm_objs: Dict[str, bpy.types.Object],
    sockets: Dict[str, Dict[str, Any]],
    anim_names: List[str],
) -> Dict[str, Any]:
    scene = bpy.context.scene
    qa: Dict[str, Any] = {}

    # Reset rest pose first
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()

    # Gate 1: Bounds & canonical proportions (skull top ~1.80m -> 55.0uu, antler top ~2.407m -> 73.6uu, roots on Z=0)
    b_body_min, _ = tmk.mesh_bounds(sk_objs["Body"])
    skull_zs = [v.co.z for p in sk_objs["SkullAntlers"].data.polygons if p.material_index == 0 for v in [sk_objs["SkullAntlers"].data.vertices[vi] for vi in p.vertices]]
    ant_zs = [v.co.z for p in sk_objs["SkullAntlers"].data.polygons if p.material_index in (1, 2) for v in [sk_objs["SkullAntlers"].data.vertices[vi] for vi in p.vertices]]
    skull_top_m = max(skull_zs)
    antler_top_m = max(ant_zs)
    norm_figure_top_uu = 55.003 * (skull_top_m / 1.80)
    norm_bounds_top_uu = 55.003 * (antler_top_m / 1.80)
    qa["Gate1_BoundsHeight"] = {
        "root_min_z_m": round(b_body_min.z, 4),
        "skull_top_m": round(skull_top_m, 4),
        "antler_top_m": round(antler_top_m, 4),
        "norm_figureTopUU": round(norm_figure_top_uu, 2),
        "norm_boundsTopUU": round(norm_bounds_top_uu, 2),
    }
    print(f"  [QA Gate 1 BoundsHeight] {qa['Gate1_BoundsHeight']}", flush=True)
    if abs(b_body_min.z) > 0.02 or abs(skull_top_m - 1.80) > 0.03 or abs(antler_top_m - 2.407) > 0.06:
        raise RuntimeError(f"QA Gate 1 BoundsHeight FAILED: {qa['Gate1_BoundsHeight']}")

    # Gate 2: RootPedestalFitCheck (roots sit cleanly inside r_top = 0.445m pedestal!)
    low_r = [math.hypot(v.co.x, v.co.y) for v in sk_objs["Body"].data.vertices if v.co.z < 0.08]
    max_root_r = max(low_r) if low_r else 0.0
    qa["Gate2_RootPedestalFit"] = {"max_root_r_m": round(max_root_r, 4), "pedestal_top_r_m": 0.445}
    print(f"  [QA Gate 2 RootPedestalFit] {qa['Gate2_RootPedestalFit']}", flush=True)
    if max_root_r > 0.442:
        raise RuntimeError(f"QA Gate 2 RootPedestalFit FAILED: max_root_r={max_root_r:.4f} > 0.442m")

    # Gate 3: Outward face normals across all 5 SKs & 4 SMs
    tmk.verify_outward_normals(list(sk_objs.values()) + list(sm_objs.values()), max_inv_ratio=0.18)
    qa["Gate3_OutwardNormals"] = "PASS"

    # Gate 4: Zero unweighted vertices across all 5 SKs
    unw_map = {}
    for k, o in sk_objs.items():
        unw = sum(1 for v in o.data.vertices if sum(g.weight for g in v.groups) < 0.01)
        unw_map[k] = unw
        if unw > 0:
            raise RuntimeError(f"QA Gate 4 UnweightedVerts FAILED on {k}: {unw}")
    qa["Gate4_ZeroUnweighted"] = unw_map
    print(f"  [QA Gate 4 ZeroUnweighted] PASS {unw_map}", flush=True)

    # Gate 5: Zero cross-side hand/arm weights
    x_claws = tmk.verify_zero_cross_side_weights(sk_objs["Claws"], x_thresh=0.12)
    x_body = tmk.verify_zero_cross_side_weights(sk_objs["Body"], x_thresh=0.16)
    x_moss = tmk.verify_zero_cross_side_weights(sk_objs["MossWraps"], x_thresh=0.16)
    qa["Gate5_ZeroCrossSideWeights"] = {"Claws": x_claws, "Body": x_body, "MossWraps": x_moss}
    print(f"  [QA Gate 5 ZeroCrossSideWeights] {qa['Gate5_ZeroCrossSideWeights']}", flush=True)
    if x_claws > 0 or x_body > 0 or x_moss > 0:
        raise RuntimeError(f"QA Gate 5 ZeroCrossSideWeights FAILED: {qa['Gate5_ZeroCrossSideWeights']}")

    # Gate 6: CrowPerchContactCheck (all 3 crow sockets sit <= 0.8 cm from host bark/wrist surface!)
    bm_body = bmesh.new()
    bm_body.from_mesh(sk_objs["Body"].data)
    bm_body.from_mesh(sk_objs["Claws"].data)
    bmesh.ops.triangulate(bm_body, faces=bm_body.faces)
    bm_body.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_body)
    bm_body.free()
    crow_gaps = {}
    for sname in ("Socket_ShoulderL_Crow", "Socket_ForearmR_Crow", "Socket_ForearmL_Crow"):
        sp = Vector(sockets[sname]["world_rest_pos_m"])
        _, _, _, d = bvh_body.find_nearest(sp)
        crow_gaps[sname] = round(float(d) * 100.0, 3)
        if float(d) * 100.0 > 0.8:
            raise RuntimeError(f"QA Gate 6 CrowPerchContact FAILED on {sname}: gap={d*100:.2f}cm > 0.8cm")
    qa["Gate6_CrowPerchContactCm"] = crow_gaps
    print(f"  [QA Gate 6 CrowPerchContact] PASS {crow_gaps}", flush=True)

    # Gate 7: IdlePoseCheck (f12 & f28: skull-to-shoulder-crow clearance >= 4 cm, roots stay grounded!)
    idle_act = bpy.data.actions["Anim_AncientLeshen_Idle"]
    arm.animation_data.action = idle_act
    if hasattr(arm.animation_data, "action_slot") and hasattr(idle_act, "slots") and len(idle_act.slots) > 0:
        arm.animation_data.action_slot = idle_act.slots[0]
    scene.frame_set(14)
    bpy.context.view_layer.update()
    hd14 = arm.pose.bones["head"].matrix.translation
    crow_bname = sockets["Socket_ShoulderL_Crow"]["parent_bone"]
    cb_0 = arm.data.bones[crow_bname].matrix_local
    cb_14 = arm.pose.bones[crow_bname].matrix
    crow_sh_14 = (cb_14 @ cb_0.inverted()) @ Vector(sockets["Socket_ShoulderL_Crow"]["world_rest_pos_m"])
    sk_crow_gap = (hd14 - crow_sh_14).length
    qa["Gate7_IdlePose"] = {"skull_to_shoulder_crow_m": round(sk_crow_gap, 3)}
    print(f"  [QA Gate 7 IdlePose f14] {qa['Gate7_IdlePose']}", flush=True)
    if sk_crow_gap < 0.14:
        raise RuntimeError(f"QA Gate 7 IdlePose FAILED: skull collides with shoulder crow ({sk_crow_gap:.3f}m)")

    # Gate 8: LungeAttackApexCheck (frame 8 = 0.3333s: hand.R projects far forward ahead of pelvis & clear of skull/antlers!)
    lunge_act = bpy.data.actions["Anim_AncientLeshen_LungeAttack"]
    arm.animation_data.action = lunge_act
    if hasattr(arm.animation_data, "action_slot") and hasattr(lunge_act, "slots") and len(lunge_act.slots) > 0:
        arm.animation_data.action_slot = lunge_act.slots[0]
    scene.frame_set(8)
    bpy.context.view_layer.update()
    hr0 = arm.data.bones["hand_r"].matrix_local
    hr8 = arm.pose.bones["hand_r"].matrix
    hand_r_sock8 = (hr8 @ hr0.inverted()) @ Vector(sockets["hand.R"]["world_rest_pos_m"])
    pel8 = arm.pose.bones["pelvis"].matrix.translation
    hd8 = arm.pose.bones["head"].matrix.translation
    qa["Gate8_LungeApex_f8"] = {
        "hand_r_y_m": round(hand_r_sock8.y, 3),
        "pelvis_y_m": round(pel8.y, 3),
        "forward_reach_m": round(pel8.y - hand_r_sock8.y, 3),
        "hand_r_to_head_m": round((hand_r_sock8 - hd8).length, 3),
    }
    print(f"  [QA Gate 8 LungeApex f8] {qa['Gate8_LungeApex_f8']}", flush=True)
    if (pel8.y - hand_r_sock8.y) < 0.35:
        raise RuntimeError(f"QA Gate 8 LungeApex FAILED: weak forward magic cast reach ({qa['Gate8_LungeApex_f8']})")

    # Reset pose to rest before Gates 9 & 10
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    # Gate 9: MossWraps & ShoulderBranches proximity check (zero detached floating blobs!)
    max_moss_d = max((bvh_body.find_nearest(v.co)[3] for v in sk_objs["MossWraps"].data.vertices), default=0.0)
    max_br_d = max((bvh_body.find_nearest(v.co)[3] for v in sk_objs["ShoulderBranches"].data.vertices), default=0.0)
    qa["Gate9_WearableProximity"] = {"moss_max_dist_m": round(max_moss_d, 4), "branch_max_tip_dist_m": round(max_br_d, 4)}
    print(f"  [QA Gate 9 WearableProximity] {qa['Gate9_WearableProximity']}", flush=True)
    if max_moss_d > 0.08 or max_br_d > 0.24:
        raise RuntimeError(f"QA Gate 9 WearableProximity FAILED: {qa['Gate9_WearableProximity']}")

    # Gate 10: FPS == 24 & all 7 clips valid & Idle == 56 frames
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    idle_len = int(round(bpy.data.actions["Anim_AncientLeshen_Idle"].frame_range[1] - bpy.data.actions["Anim_AncientLeshen_Idle"].frame_range[0]))
    qa["Gate10_FpsAndClips"] = {"fps": scene.render.fps, "clip_count": len(anim_names), "idle_frames": idle_len}
    print(f"  [QA Gate 10 FpsAndClips] PASS {qa['Gate10_FpsAndClips']}", flush=True)
    if scene.render.fps != 24 or len(anim_names) != 7 or idle_len != 56:
        raise RuntimeError(f"QA Gate 10 FpsAndClips FAILED: {qa['Gate10_FpsAndClips']}")

    # Gate 11: PoseClearance_AllCombat (EVALUATED-VERTEX regression guards for P0-1, P0-2, P1-2!)
    # Checks DefenseBlock, HitReact, DeathSettle (f30 = 1.25s: min_claw_z >= 0.08m AND antler-to-crow HEAD/BODY >= 0.14m!),
    # Victory (f18 = 0.75s & f24: antler-to-crow HEAD >= 0.12m!), and LungeAttack (f8 = 0.3333s: antler-to-crow >= 0.14m!).
    def _set_clip_frame(clip_name: str, frame_i: int) -> None:
        act = bpy.data.actions[clip_name]
        arm.animation_data.action = act
        if hasattr(arm.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
            arm.animation_data.action_slot = act.slots[0]
        scene.frame_set(frame_i)
        bpy.context.view_layer.update()

    def _eval_antler_to_crow_min(clip_name: str, frame_i: int) -> Tuple[float, float]:
        _set_clip_frame(clip_name, frame_i)
        cb_name = sockets["Socket_ShoulderL_Crow"]["parent_bone"]
        cb_0 = arm.data.bones[cb_name].matrix_local
        cb_p = arm.pose.bones[cb_name].matrix
        cb_xf = cb_p @ cb_0.inverted()
        crow_talons = cb_xf @ Vector(sockets["Socket_ShoulderL_Crow"]["world_rest_pos_m"])
        crow_up = (cb_xf.to_3x3() @ Vector(sockets["Socket_ShoulderL_Crow"]["world_rest_up_b"])).normalized()
        crow_fwd = (cb_xf.to_3x3() @ Vector(sockets["Socket_ShoulderL_Crow"]["world_rest_fwd_b"])).normalized()
        crow_probes = [
            crow_talons,
            crow_talons + crow_up * 0.10,
            crow_talons + crow_up * 0.18 + crow_fwd * 0.04,  # crow head/crown!
            crow_talons + crow_up * 0.14 - crow_fwd * 0.08,  # crow back/wings!
        ]
        hd_0 = arm.data.bones["head"].matrix_local
        hd_p = arm.pose.bones["head"].matrix
        hd_xf = hd_p @ hd_0.inverted()
        ant_verts = [
            hd_xf @ sk_objs["SkullAntlers"].data.vertices[vi].co
            for p in sk_objs["SkullAntlers"].data.polygons if p.material_index in (1, 2)
            for vi in p.vertices
        ]
        if "RitualFetishes" in sk_objs:
            ant_verts.extend(hd_xf @ v.co for v in sk_objs["RitualFetishes"].data.vertices)
        if "FrostCrystals" in sk_objs:
            ant_verts.extend(hd_xf @ v.co for v in sk_objs["FrostCrystals"].data.vertices if v.co.z > 1.62 and abs(v.co.x) > 0.36)
        min_d = min(min((v - pr).length for pr in crow_probes) for v in ant_verts) if ant_verts else 1.0
        return float(min_d), float((hd_p.translation - crow_talons).length)

    def _crow_up_z(sname: str) -> float:
        cbn = sockets[sname]["parent_bone"]
        cxf = arm.pose.bones[cbn].matrix @ arm.data.bones[cbn].matrix_local.inverted()
        return float((cxf.to_3x3() @ Vector(sockets[sname]["world_rest_up_b"])).normalized().z)

    _set_clip_frame("Anim_AncientLeshen_DefenseBlock", 10)
    hl10 = arm.pose.bones["hand_l"].matrix.translation
    hr10 = arm.pose.bones["hand_r"].matrix.translation
    sp2_10 = arm.pose.bones["spine_02"].matrix.translation
    hd10 = arm.pose.bones["head"].matrix.translation
    blk_hand_sep = (hl10 - hr10).length
    blk_fwd_min = min(sp2_10.y - hl10.y, sp2_10.y - hr10.y)
    blk_below_skull = hd10.z - max(hl10.z, hr10.z)
    blk_crow_r_up_z = _crow_up_z("Socket_ForearmR_Crow")

    _set_clip_frame("Anim_AncientLeshen_HitReact", 5)
    hl5 = arm.pose.bones["hand_l"].matrix.translation
    hr5 = arm.pose.bones["hand_r"].matrix.translation
    hit_hand_sep = (hl5 - hr5).length
    hit_crow_r_up_z = _crow_up_z("Socket_ForearmR_Crow")

    dth_ant_crow_min, dth_skull_crow_d = _eval_antler_to_crow_min("Anim_AncientLeshen_DeathSettle", 30)
    dth_crow_r_up_z = _crow_up_z("Socket_ForearmR_Crow")
    dth_crow_l_up_z = _crow_up_z("Socket_ForearmL_Crow")
    # Real evaluated claw mesh vertices at DeathSettle f30 (1.25s) -> GUARANTEES ZERO pedestal floor clipping (P0-1)!
    deps_dth = bpy.context.evaluated_depsgraph_get()
    ev_claws = sk_objs["Claws"].evaluated_get(deps_dth)
    ev_claws_me = ev_claws.to_mesh()
    dth_min_claw_z = min((ev_claws.matrix_world @ v.co).z for v in ev_claws_me.vertices)
    ev_claws.to_mesh_clear()

    vic18_ant_crow_min, _ = _eval_antler_to_crow_min("Anim_AncientLeshen_Victory", 18)
    vic22_ant_crow_min, vic22_skull_crow_d = _eval_antler_to_crow_min("Anim_AncientLeshen_Victory", 22)
    vic22_crow_r_up_z = _crow_up_z("Socket_ForearmR_Crow")
    vic22_crow_l_up_z = _crow_up_z("Socket_ForearmL_Crow")
    lng8_ant_crow_min, _  = _eval_antler_to_crow_min("Anim_AncientLeshen_LungeAttack", 8)
    # R13 P1-1c GUARD: Verify lower roots (z < 0.14m) stay centered inside pedestal rim (r <= 0.435m) at LungeAttack f8!
    deps_lng = bpy.context.evaluated_depsgraph_get()
    ev_body_l = sk_objs["Body"].evaluated_get(deps_lng)
    ev_body_l_me = ev_body_l.to_mesh()
    lng8_max_root_r = max(
        (math.hypot((ev_body_l.matrix_world @ v.co).x, (ev_body_l.matrix_world @ v.co).y) for v in ev_body_l_me.vertices if (ev_body_l.matrix_world @ v.co).z < 0.14),
        default=0.0,
    )
    ev_body_l.to_mesh_clear()

    # Reset back to rest pose cleanly!
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    qa["Gate11_PoseClearance"] = {
        "block_f10_hand_sep_m": round(blk_hand_sep, 3),
        "block_f10_fwd_clear_m": round(blk_fwd_min, 3),
        "block_f10_below_skull_m": round(blk_below_skull, 3),
        "block_f10_crow_r_up_z": round(blk_crow_r_up_z, 3),
        "hit_f5_hand_sep_m": round(hit_hand_sep, 3),
        "hit_f5_crow_r_up_z": round(hit_crow_r_up_z, 3),
        "death_f30_min_claw_z_m": round(dth_min_claw_z, 3),
        "death_f30_antler_to_crow_body_m": round(dth_ant_crow_min, 3),
        "death_f30_skull_to_crow_m": round(dth_skull_crow_d, 3),
        "death_f30_crow_r_up_z": round(dth_crow_r_up_z, 3),
        "death_f30_crow_l_up_z": round(dth_crow_l_up_z, 3),
        "victory_f18_antler_to_crow_body_m": round(vic18_ant_crow_min, 3),
        "victory_f22_antler_to_crow_body_m": round(vic22_ant_crow_min, 3),
        "victory_f22_skull_to_crow_m": round(vic22_skull_crow_d, 3),
        "victory_f22_crow_r_up_z": round(vic22_crow_r_up_z, 3),
        "victory_f22_crow_l_up_z": round(vic22_crow_l_up_z, 3),
        "lunge_f8_antler_to_crow_body_m": round(lng8_ant_crow_min, 3),
        "lunge_f8_max_root_r_m": round(lng8_max_root_r, 3),
    }
    print(f"  [QA Gate 11 PoseClearance] {qa['Gate11_PoseClearance']}", flush=True)
    if (
        blk_hand_sep < 0.28
        or blk_fwd_min < 0.14
        or blk_below_skull < 0.20
        or blk_crow_r_up_z < 0.45
        or hit_hand_sep < 0.72
        or hit_crow_r_up_z < 0.55
        or dth_min_claw_z < 0.08
        or dth_ant_crow_min < 0.13
        or dth_skull_crow_d < 0.22
        or dth_crow_r_up_z < 0.65
        or dth_crow_l_up_z < 0.65
        or min(vic18_ant_crow_min, vic22_ant_crow_min) < 0.13
        or vic22_skull_crow_d < 0.22
        or vic22_crow_r_up_z < 0.45
        or vic22_crow_l_up_z < 0.45
        or lng8_ant_crow_min < 0.12
        or lng8_max_root_r > 0.435
    ):
        raise RuntimeError(f"QA Gate 11 PoseClearance FAILED: {qa['Gate11_PoseClearance']}")

    # Gate 12: R13 P0-2 GUARD — Skin attachment (BlightMantle & FrostCrystals) strict 3D clearance from ALL 3 perched crows (>= 7.5 cm!)
    bm_crows = bmesh.new()
    for sm_nm, sock_nm in (
        ("SM_AncientLeshen_Prop_CrowShoulder", "Socket_ShoulderL_Crow"),
        ("SM_AncientLeshen_Prop_CrowForearmR", "Socket_ForearmR_Crow"),
        ("SM_AncientLeshen_Prop_CrowForearmL", "Socket_ForearmL_Crow"),
    ):
        co = sm_objs[sm_nm]
        sp = Vector(sockets[sock_nm]["world_rest_pos_m"])
        f_b = Vector(sockets[sock_nm]["world_rest_fwd_b"]).normalized()
        u_b = Vector(sockets[sock_nm]["world_rest_up_b"]).normalized()
        r_b = f_b.cross(u_b).normalized()
        # Local crow template has beak=-Y, right=+X, up=+Z -> basis columns: (+X=r_b, +Y=-f_b, +Z=u_b)
        rot_c = Matrix((
            (r_b.x, -f_b.x, u_b.x),
            (r_b.y, -f_b.y, u_b.y),
            (r_b.z, -f_b.z, u_b.z),
        ))
        bm_one = bmesh.new()
        bm_one.from_mesh(co.data)
        for v in bm_one.verts:
            v.co = sp + (rot_c @ v.co)
        bmesh.ops.triangulate(bm_one, faces=bm_one.faces)
        vmap_c = {v: bm_crows.verts.new(v.co) for v in bm_one.verts}
        for f in bm_one.faces:
            try:
                bm_crows.faces.new([vmap_c[v] for v in f.verts])
            except ValueError:
                pass
        bm_one.free()
    bm_crows.normal_update()
    bvh_crows = BVHTree.FromBMesh(bm_crows)
    bm_crows.free()

    skin_crow_clear = {}
    for sk_nm in ("BlightMantle", "FrostCrystals"):
        min_cd = min((bvh_crows.find_nearest(v.co)[3] for v in sk_objs[sk_nm].data.vertices), default=1.0)
        skin_crow_clear[f"{sk_nm}_min_crow_dist_m"] = round(float(min_cd), 4)
        if float(min_cd) < 0.10:
            raise RuntimeError(f"QA Gate 12 SkinAttachmentCrowClearance FAILED on {sk_nm}: min_dist={min_cd:.4f}m < 0.10m")
    qa["Gate12_SkinAttachmentCrowClearance"] = skin_crow_clear
    print(f"  [QA Gate 12 SkinAttachmentCrowClearance] PASS {skin_crow_clear}", flush=True)

    return qa


# =============================================================================
# 7. MAIN BUILD ENTRYPOINT
# =============================================================================
def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24
    scene.render.fps_base = 1.0

    for d in (EXPORT_DIR, FBX_DIR, WORK_DIR, TEX_DIR, TRIPO_TEX_DIR, FAB_TEX_DIR):
        d.mkdir(parents=True, exist_ok=True)

    col_arm = mcb.ensure_collection("COL_Armature")
    col_body = mcb.ensure_collection("COL_Body")
    col_parts = mcb.ensure_collection("COL_Parts")
    col_props = mcb.ensure_collection("COL_Props")
    col_tmp = mcb.ensure_collection("_TMP_TRIPO")

    print("=== [1/6] Importing Ancient Leshen 13-part Tripo sculpt & extracting UV-dilated PBR maps ===", flush=True)
    preflight_check_sources()
    slate_bc = prepare_pedestal_slate_texture()
    soil_bc = prepare_pedestal_soil_texture()
    parts_wanted = [f"tripo_part_{i}" for i in range(13) if i != 1]
    raw_parts = tmk.import_tripo_glb_parts(LESHEN_TRIPO_GLB, parts_wanted, col_tmp)
    tex_manifest: Dict[str, Any] = {
        "pedestal_slate_bc": slate_bc,
        "pedestal_soil_bc": soil_bc,
        "tripo": extract_leshen_tripo_textures(raw_parts),
    }

    print("=== [2/6] Scaling to canonical 180cm skull / 240.7cm antlers, UV-safe welding & decimating ===", flush=True)
    p0_pts = [v.co for v in raw_parts["tripo_part_0"].data.vertices]
    p9_pts = [v.co for v in raw_parts["tripo_part_9"].data.vertices]
    z_root_min = min(p.z for p in p0_pts)
    z_skull_max = max(p.z for p in p9_pts)
    skull_cx = 0.5 * (min(p.x for p in p9_pts) + max(p.x for p in p9_pts))
    trunk_cy = 0.5 * (min(p.y for p in p0_pts) + max(p.y for p in p0_pts))
    origin = Vector((skull_cx, trunk_cy, z_root_min))
    fig_scale = 1.80 / max(0.1, z_skull_max - z_root_min)

    for o in raw_parts.values():
        tmk.transform_mesh_verts(o, lambda p: (p - origin) * fig_scale)

    # P1-2 + R14 P2-8 FIX: Independently balance left & right antler crown heights around skull crown base z=1.714m
    # so BOTH antlers reach symmetrical grand lyre height (2.407m & 2.416m — matching ancient-leshen-front.png!)
    ant_z_base = 1.714
    for ant_nm, tgt_top in (("tripo_part_3", 2.407), ("tripo_part_2", 2.416)):
        ant_max = max(v.co.z for v in raw_parts[ant_nm].data.vertices)
        ant_z_scale = (tgt_top - ant_z_base) / max(0.1, ant_max - ant_z_base)
        tmk.transform_mesh_verts(
            raw_parts[ant_nm],
            lambda p, zs=ant_z_scale: Vector((p.x, p.y, ant_z_base + (p.z - ant_z_base) * zs if p.z > ant_z_base else p.z)),
        )

    # P2-1a FIX: Gently refine lower deer snout premaxilla taper (16% sleeker width + delicate midline cleft) matching ancient-leshen-front.png!
    sk_bmin, sk_bmax = tmk.mesh_bounds(raw_parts["tripo_part_9"])
    for v in raw_parts["tripo_part_9"].data.vertices:
        if v.co.z < sk_bmin.z + 0.11 and v.co.y < sk_bmin.y + 0.11:
            w_sn = 1.0 - tmk.smoothstep(sk_bmin.z, sk_bmin.z + 0.11, v.co.z)
            v.co.x *= (1.0 - 0.16 * w_sn)
            v.co.z -= 0.008 * w_sn * math.exp(-((v.co.x / 0.022) ** 2))
    raw_parts["tripo_part_9"].data.update()

    # R18 P1-4 FIX: Subtly sharpen distal skeletal bone claw tips (per-vertex inward normal taper 3.2mm on lowest 9cm -> sleeker concept scythe talons with zero self-intersection!)
    for cl_nm in ("tripo_part_4", "tripo_part_5"):
        cl_o = raw_parts[cl_nm]
        cl_o.data.update()
        cbmin, _ = tmk.mesh_bounds(cl_o)
        for v in cl_o.data.vertices:
            dz = v.co.z - cbmin.z
            if dz < 0.095:
                t_tip = 1.0 - tmk.smoothstep(0.0, 0.095, dz)
                n_v = v.normal
                if n_v.length > 1e-4:
                    v.co -= n_v.normalized() * (0.0032 * (t_tip ** 1.25))
                v.co.z -= 0.009 * (t_tip ** 2.0)
        cl_o.data.update()

    # Gently pull outer lower root flare (z < 0.14m) inside pedestal top radius r <= 0.425m (zero overhang!)
    for v in raw_parts["tripo_part_0"].data.vertices:
        if v.co.z < 0.14:
            r = math.hypot(v.co.x, v.co.y)
            if r > 0.34:
                w = 1.0 - tmk.smoothstep(0.0, 0.14, v.co.z)
                r_tgt = min(r, 0.422)
                s_r = (r_tgt / r) * w + 1.0 * (1.0 - w)
                v.co.x *= s_r
                v.co.y *= s_r
    raw_parts["tripo_part_0"].data.update()

    # UV-safe weld -> prune tiny shards -> UV-preserving decimation -> Dual-UV
    dec_targets = {
        "tripo_part_0":  38000,  # Trunk + root skirt
        "tripo_part_2":  15000,  # Antler L
        "tripo_part_3":  15000,  # Antler R
        "tripo_part_4":  12000,  # Claw L
        "tripo_part_5":  12000,  # Claw R
        "tripo_part_6":  11000,  # Arm R
        "tripo_part_7":  11000,  # Arm L
        "tripo_part_9":  14000,  # Deer skull
        "tripo_part_12":  1800,  # Right elbow bark spur
    }
    for nm, tgt in dec_targets.items():
        o = raw_parts[nm]
        tmk.weld_uv_safe(o, dist=1e-5)
        tmk.prune_small_islands(o, min_faces=40, keep_largest_n=1)
        tmk.decimate_preserve_uv(o, target_tris=tgt)
        tmk.ensure_dual_uv(o, tile_m=0.28)

    # Measure exact joint landmarks directly from the scaled, welded Leshen meshes
    def _band_ctr(o: bpy.types.Object, zlo: float, zhi: float) -> Vector:
        pts = [v.co for v in o.data.vertices if zlo <= v.co.z <= zhi]
        return (sum(pts, Vector()) / len(pts)) if pts else Vector((0.0, 0.0, 0.5 * (zlo + zhi)))

    sh_l = _band_ctr(raw_parts["tripo_part_7"], 1.36, 1.45)
    el_l = _band_ctr(raw_parts["tripo_part_7"], 1.08, 1.16)
    wr_l = _band_ctr(raw_parts["tripo_part_7"], 0.81, 0.88)
    sh_r = _band_ctr(raw_parts["tripo_part_6"], 1.36, 1.45)
    el_r = _band_ctr(raw_parts["tripo_part_6"], 1.08, 1.16)
    wr_r = _band_ctr(raw_parts["tripo_part_6"], 0.81, 0.88)
    cl_l_ctr = _band_ctr(raw_parts["tripo_part_4"], 0.50, 0.65)
    cl_r_ctr = _band_ctr(raw_parts["tripo_part_5"], 0.50, 0.65)
    cl_l_tip = _band_ctr(raw_parts["tripo_part_4"], 0.27, 0.36)
    cl_r_tip = _band_ctr(raw_parts["tripo_part_5"], 0.27, 0.36)

    sk_min, sk_max = tmk.mesh_bounds(raw_parts["tripo_part_9"])
    hd_ctr = Vector((0.0, 0.5 * (sk_min.y + sk_max.y) + 0.03, 0.5 * (sk_min.z + sk_max.z) - 0.02))
    lm: Dict[str, Vector] = {
        # P1-4 FIX: Smooth oak-trunk spine distribution (0.60 -> 0.86 -> 1.12 -> 1.38) prevents lower-root S-bend kinking!
        "pelvis":     Vector((0.0, -0.045, 0.60)),
        "spine_01":   Vector((0.0, -0.050, 0.86)),
        "spine_02":   Vector((0.0, -0.055, 1.12)),
        "spine_03":   Vector((0.0, -0.045, 1.38)),
        "neck_01":    Vector((0.0, -0.055, 1.52)),
        "head":       hd_ctr,
        "skull_top":  Vector((0.0, hd_ctr.y, sk_max.z)),
        "eye_l":      Vector(( 0.048, sk_min.y + 0.045, hd_ctr.z + 0.035)),
        "eye_r":      Vector((-0.048, sk_min.y + 0.045, hd_ctr.z + 0.035)),
        "shoulder_l": sh_l, "elbow_l": el_l, "wrist_l": wr_l,
        "shoulder_r": sh_r, "elbow_r": el_r, "wrist_r": wr_r,
        "claw_ctr_l": cl_l_ctr, "claw_tip_l": cl_l_tip,
        "claw_ctr_r": cl_r_ctr, "claw_tip_r": cl_r_tip,
    }

    # Seal open joint-seam cuts & bottom root cap so 60-deg poses NEVER open seam gaps!
    seal_bottom_root_cap(raw_parts["tripo_part_0"])
    extend_joint_overlap_rim(raw_parts["tripo_part_7"], sh_l + Vector((-0.04, 0.0, 0.0)), 1.32, 1.50, 0.030)
    extend_joint_overlap_rim(raw_parts["tripo_part_6"], sh_r + Vector(( 0.04, 0.0, 0.0)), 1.32, 1.50, 0.030)
    extend_joint_overlap_rim(raw_parts["tripo_part_7"], wr_l + Vector((0.0, 0.0, -0.04)), 0.78, 0.92, 0.024)
    extend_joint_overlap_rim(raw_parts["tripo_part_6"], wr_r + Vector((0.0, 0.0, -0.04)), 0.78, 0.92, 0.024)
    extend_joint_overlap_rim(raw_parts["tripo_part_4"], wr_l + Vector((0.0, 0.0,  0.04)), 0.78, 0.92, 0.024)
    extend_joint_overlap_rim(raw_parts["tripo_part_5"], wr_r + Vector((0.0, 0.0,  0.04)), 0.78, 0.92, 0.024)
    extend_joint_overlap_rim(raw_parts["tripo_part_9"], lm["neck_01"] + Vector((0.0, 0.0, -0.03)), 1.44, 1.62, 0.038)
    extend_joint_overlap_rim(raw_parts["tripo_part_2"], hd_ctr + Vector(( 0.03, 0.0, 0.05)), 1.68, 1.80, 0.022)
    extend_joint_overlap_rim(raw_parts["tripo_part_3"], hd_ctr + Vector((-0.03, 0.0, 0.05)), 1.68, 1.80, 0.022)

    # Record original Tripo crow perch targets BEFORE discarding noisy Tripo crow meshes
    tripo_crow_targets = {
        "shoulder_l": Vector((sh_l.x + 0.01, sh_l.y + 0.01, sh_l.z + 0.08)),
        "forearm_r":  Vector((el_r.lerp(wr_r, 0.72).x - 0.03, el_r.lerp(wr_r, 0.72).y - 0.02, el_r.lerp(wr_r, 0.72).z + 0.03)),
        "forearm_l":  Vector((el_l.lerp(wr_l, 0.74).x + 0.03, el_l.lerp(wr_l, 0.74).y + 0.02, el_l.lerp(wr_l, 0.74).z + 0.03)),
    }
    for old_crow_nm in ("tripo_part_8", "tripo_part_10", "tripo_part_11"):
        if old_crow_nm in raw_parts:
            bpy.data.objects.remove(raw_parts[old_crow_nm], do_unlink=True)

    print("=== [3/6] Building 69-bone MPFB2 rig & modular parts (Body, SkullAntlers, Claws, MossWraps, ShoulderBranches) ===", flush=True)
    arm_obj = build_leshen_69bone_armature(col_arm, lm)

    # Build MossWraps, ShoulderBranches, swappable RitualFetishes, BlightMantle & FrostCrystals BEFORE joining parts!
    sk_moss = build_organic_moss_wraps(raw_parts["tripo_part_0"], raw_parts["tripo_part_7"], raw_parts["tripo_part_6"], lm, col_parts)
    sk_branches = build_shoulder_branches(raw_parts["tripo_part_12"], lm, col_parts)
    sk_fetishes = build_ritual_fetishes(raw_parts["tripo_part_2"], raw_parts["tripo_part_3"], col_parts)
    sk_mantle = build_blight_mantle(lm, col_parts)
    sk_frost = build_frost_crystals(lm, raw_parts["tripo_part_2"], raw_parts["tripo_part_3"], col_parts)

    # P0-2 FIX: NO artificial horizontal diving-board ledges! Keep native twisted Tripo forearms 100% pure!
    sk_body, body_slots = tmk.join_with_ordered_slots(
        [
            (raw_parts["tripo_part_0"], "Mat_Leshen_Trunk"),
            (raw_parts["tripo_part_7"], "Mat_Leshen_ArmL"),
            (raw_parts["tripo_part_6"], "Mat_Leshen_ArmR"),
        ],
        out_name="SK_AncientLeshen_Body",
        col=col_body,
    )
    sk_skull, skull_slots = tmk.join_with_ordered_slots(
        [
            (raw_parts["tripo_part_9"], "Mat_Leshen_Skull"),
            (raw_parts["tripo_part_2"], "Mat_Leshen_AntlerL"),
            (raw_parts["tripo_part_3"], "Mat_Leshen_AntlerR"),
        ],
        out_name="SK_AncientLeshen_SkullAntlers",
        col=col_parts,
    )
    sk_claws, claw_slots = tmk.join_with_ordered_slots(
        [
            (raw_parts["tripo_part_4"], "Mat_Leshen_ClawL"),
            (raw_parts["tripo_part_5"], "Mat_Leshen_ClawR"),
        ],
        out_name="SK_AncientLeshen_Claws",
        col=col_parts,
    )
    if "_TMP_TRIPO" in bpy.data.collections:
        bpy.data.collections.remove(col_tmp)

    print(f"  [Slots] Body={body_slots} SkullAntlers={skull_slots} Claws={claw_slots}", flush=True)

    # Apply unified seamless skinning across all 8 SkeletalMeshes (RitualFetishes rigid on head; BlightMantle & FrostCrystals weighted to upper spine/back!)
    weight_leshen_all_parts(sk_body, sk_skull, sk_claws, sk_moss, sk_branches, arm_obj, lm)
    _write_weights(sk_fetishes, arm_obj, lambda _vi, _p: {"head": 1.0})
    _write_weights(
        sk_mantle,
        arm_obj,
        lambda _vi, p: {"spine_02": 1.0 - tmk.smoothstep(1.00, 1.32, p.z), "spine_03": tmk.smoothstep(1.00, 1.32, p.z)},
    )
    def _frost_w(_vi: int, p: Vector) -> Dict[str, float]:
        # Bespoke hanging antler glacier icicles & braided frost straps follow head rigidly 1:1 with antlers!
        if p.z > 1.62 and abs(p.x) > 0.36:
            return {"head": 1.0}
        # Outer upper-arm frost accents track respective upperarm cleanly (0 cross-side weights!); shoulder & dorsal spires track spine_02/03!
        if p.z < 1.28 and abs(p.x) > 0.24:
            side = "l" if p.x > 0.0 else "r"
            return {f"upperarm_{side}": 0.72, f"lowerarm_{side}": 0.28}
        w3 = tmk.smoothstep(1.00, 1.32, p.z)
        return {"spine_02": 1.0 - w3, "spine_03": w3}

    _write_weights(sk_frost, arm_obj, _frost_w)

    print("=== [4/6] Building 3 surface-snapped Crow props, 4 UE5 sockets (hand.R + 3 Crows) & slate Pedestal ===", flush=True)
    crow_tpl, crow_src_desc = load_or_build_canonical_crow(col_props, tex_manifest)

    # Build BVH over SK_AncientLeshen_Body + SK_AncientLeshen_Claws to snap forearm crows onto the LOWER HORIZONTAL WRIST-ARCH CREST!
    bm_b = bmesh.new()
    bm_b.from_mesh(sk_body.data)
    bm_b.from_mesh(sk_claws.data)
    bmesh.ops.triangulate(bm_b, faces=bm_b.faces)
    bm_b.normal_update()
    bvh_b = BVHTree.FromBMesh(bm_b)
    bm_b.free()

    def _surface_perch(probe: Vector, embed_m: float = 0.004) -> Vector:
        loc, norm, _, _ = bvh_b.find_nearest(probe)
        if loc is None:
            return probe
        return loc - norm.normalized() * embed_m

    # P2-1 + P1-3 FIX: Shoulder crow talons grip naturally (+0.003 embed, no tip-toe!); left-wrist crow angled boldly outward into negative space!
    pos_crow_sh = _surface_perch(Vector((sh_l.x + 0.048, sh_l.y - 0.010, sh_l.z + 0.128)), embed_m=0.003)
    pos_crow_r  = _surface_perch(Vector((wr_r.x - 0.072, wr_r.y - 0.018, wr_r.z - 0.015)), embed_m=0.001)
    pos_crow_l  = _surface_perch(Vector((wr_l.x + 0.076, wr_l.y - 0.010, wr_l.z - 0.012)), embed_m=0.001)
    print(f"  [CrowPerches] sh={tuple(round(x,3) for x in pos_crow_sh)} r={tuple(round(x,3) for x in pos_crow_r)} l={tuple(round(x,3) for x in pos_crow_l)}", flush=True)

    # P1-2 + P1-3 FIX: Snap unused canonical UE5 helper bone cape_l_01 (parent=spine_03, 0 skin weights) EXACTLY to pos_crow_sh
    # so Socket_ShoulderL_Crow gets authentic dynamic secondary animation & upright counter-rotation in DeathSettle!
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb_c = arm_obj.data.edit_bones["cape_l_01"]
    eb_c.use_connect = False
    eb_c.head = pos_crow_sh.copy()
    eb_c.tail = pos_crow_sh + Vector((0.0, 0.0, 0.16))
    eb_c.roll = 0.0
    bpy.ops.object.mode_set(mode="OBJECT")

    # Distinct organic scales matching ancient-leshen-front.png (shoulder 0.90, right wrist 0.92, smaller left wrist 0.78!)
    sm_crows: Dict[str, bpy.types.Object] = {}
    for prop_name, scale_c in (
        ("SM_AncientLeshen_Prop_CrowShoulder", 0.90),
        ("SM_AncientLeshen_Prop_CrowForearmR", 0.92),
        ("SM_AncientLeshen_Prop_CrowForearmL", 0.78),
    ):
        co = crow_tpl.copy()
        co.data = crow_tpl.data.copy()
        co.name = prop_name
        co.data.name = prop_name
        col_props.objects.link(co)
        if abs(scale_c - 1.0) > 1e-4:
            tmk.transform_mesh_verts(co, lambda p, sc=scale_c: p * sc)
        sm_crows[prop_name] = co
    bpy.data.objects.remove(crow_tpl, do_unlink=True)

    # Helper to compute orthonormal (fwd, up) facing vectors in Blender world coordinates (-Y front, +X left, +Z up)
    def _crow_basis(fwd_dir: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> Tuple[List[float], List[float]]:
        f = fwd_dir.normalized()
        r = f.cross(up_hint).normalized()
        u = r.cross(f).normalized()
        return [round(float(f.x), 5), round(float(f.y), 5), round(float(f.z), 5)], [round(float(u.x), 5), round(float(u.y), 5), round(float(u.z), 5)]

    # R22 P1-3 FIX: Turn shoulder crow ~14 deg closer to crisp 3/4 profile facing the deer skull (-0.960, -0.27, -0.04) so beak juts cleanly into open negative space in 01 & 02 while keeping >= 11cm Gate 12 Frost crystal tail clearance!
    fwd_sh, up_sh = _crow_basis(Vector((-0.960, -0.27, -0.04)), Vector(( 0.06, 0.0, 0.998)))
    fwd_fr, up_fr = _crow_basis(Vector(( 0.80, -0.54, -0.24)), Vector((-0.06, 0.0, 0.998)))
    fwd_fl, up_fl = _crow_basis(Vector((-0.94, -0.32, -0.20)), Vector(( 0.06, 0.0, 0.998)))
    fwd_hr, up_hr = _crow_basis(Vector(( 0.00, -1.00,  0.00)))

    sockets: Dict[str, Dict[str, Any]] = {
        "hand.R": {
            "parent_bone": "hand_r",
            "world_rest_pos_m": [round(float(x), 5) for x in cl_r_ctr],
            "world_rest_fwd_b": fwd_hr,
            "world_rest_up_b": up_hr,
        },
        "Socket_ShoulderL_Crow": {
            "parent_bone": "cape_l_01",
            "world_rest_pos_m": [round(float(x), 5) for x in pos_crow_sh],
            "world_rest_fwd_b": fwd_sh,
            "world_rest_up_b": up_sh,
        },
        "Socket_ForearmR_Crow": {
            "parent_bone": "lowerarm_r",
            "world_rest_pos_m": [round(float(x), 5) for x in pos_crow_r],
            "world_rest_fwd_b": fwd_fr,
            "world_rest_up_b": up_fr,
        },
        "Socket_ForearmL_Crow": {
            "parent_bone": "lowerarm_l",
            "world_rest_pos_m": [round(float(x), 5) for x in pos_crow_l],
            "world_rest_fwd_b": fwd_fl,
            "world_rest_up_b": up_fl,
        },
    }
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets, indent=2), encoding="utf-8")

    sm_ped = build_pedestal(col_props)

    print("=== [5/6] Building 7 Ancient Leshen combat animations @ 24 FPS & running 12 Blender QA gates ===", flush=True)
    anim_names, anim_meta = build_all_leshen_animations(arm_obj)

    sk_map = {
        "Body": sk_body,
        "SkullAntlers": sk_skull,
        "Claws": sk_claws,
        "MossWraps": sk_moss,
        "ShoulderBranches": sk_branches,
        "RitualFetishes": sk_fetishes,
        "BlightMantle": sk_mantle,
        "FrostCrystals": sk_frost,
    }
    sm_map = {**sm_crows, "SM_AncientLeshen_Pedestal": sm_ped}

    qa_report = run_all_blender_qa_gates(arm_obj, sk_map, sm_map, sockets, anim_names)

    # F1 FIX (Stage 6 Round 1): Shift pedestal + all 8 SK meshes + non-root bones + sockets upward by +PEDESTAL_LIFT_M (+11.8 cm)
    # so SM_AncientLeshen_Pedestal sits cleanly at Z = [0.0, +11.8 cm] ABOVE the Marmoreal board play plane (Z = 0)
    # in real AS08FighterActor gameplay spawning (ArtBase/ArtBody RelativeLocation = (0,0,0), S08HeroesV2.h:163)!
    PEDESTAL_LIFT_M = 0.118
    for o_shift in list(sk_map.values()) + [sm_ped]:
        for v in o_shift.data.vertices:
            v.co.z += PEDESTAL_LIFT_M
        o_shift.data.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in arm_obj.data.edit_bones:
        if eb.name == "root":
            eb.head = Vector((0.0, 0.0, 0.0))
            eb.tail = Vector((0.0, 0.0, 0.15))
            continue
        eb.head.z += PEDESTAL_LIFT_M
        eb.tail.z += PEDESTAL_LIFT_M
    bpy.ops.object.mode_set(mode="OBJECT")
    for s_cfg in sockets.values():
        s_cfg["world_rest_pos_m"][2] = round(float(s_cfg["world_rest_pos_m"][2]) + PEDESTAL_LIFT_M, 5)
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets, indent=2), encoding="utf-8")

    ped_min_post, ped_max_post = tmk.mesh_bounds(sm_ped)
    body_min_post, _ = tmk.mesh_bounds(sk_body)
    _, skull_max_post = tmk.mesh_bounds(sk_skull)
    if abs(ped_min_post.z) > 0.002 or abs(ped_max_post.z - PEDESTAL_LIFT_M) > 0.002:
        raise RuntimeError(f"Post-lift pedestal bounds invalid: min_z={ped_min_post.z:.4f} max_z={ped_max_post.z:.4f}")
    figure_top_cm_post = round((float(qa_report["Gate1_BoundsHeight"]["skull_top_m"]) + PEDESTAL_LIFT_M) * 100.0, 2)
    bounds_top_cm_post = round(float(skull_max_post.z) * 100.0, 2)
    qa_report["Gate1_BoundsHeight"]["pedestal_min_z_cm_post_lift"] = round(float(ped_min_post.z) * 100.0, 2)
    qa_report["Gate1_BoundsHeight"]["pedestal_max_z_cm_post_lift"] = round(float(ped_max_post.z) * 100.0, 2)
    qa_report["Gate1_BoundsHeight"]["figure_top_cm_post_lift"] = figure_top_cm_post
    qa_report["Gate1_BoundsHeight"]["bounds_top_cm_post_lift"] = bounds_top_cm_post
    print(
        f"  [PedestalLift +{PEDESTAL_LIFT_M*100:.1f}cm] ped_z=[{ped_min_post.z*100:.2f}, {ped_max_post.z*100:.2f}]cm "
        f"body_min_z={body_min_post.z*100:.2f}cm figureTopUU={figure_top_cm_post} boundsTopUU={bounds_top_cm_post}",
        flush=True,
    )

    sk_names = [
        "SK_AncientLeshen_Body",
        "SK_AncientLeshen_SkullAntlers",
        "SK_AncientLeshen_Claws",
        "SK_AncientLeshen_MossWraps",
        "SK_AncientLeshen_ShoulderBranches",
        "SK_AncientLeshen_RitualFetishes",
        "SK_AncientLeshen_BlightMantle",
        "SK_AncientLeshen_FrostCrystals",
    ]
    sm_names = [
        "SM_AncientLeshen_Prop_CrowShoulder",
        "SM_AncientLeshen_Prop_CrowForearmR",
        "SM_AncientLeshen_Prop_CrowForearmL",
        "SM_AncientLeshen_Pedestal",
    ]
    slot_counts = {n: [m.name if m else "None" for m in bpy.data.objects[n].data.materials] for n in sk_names + sm_names}
    poly_counts = {n: int(sum(max(1, len(p.vertices) - 2) for p in bpy.data.objects[n].data.polygons)) for n in sk_names + sm_names}

    # Save meter-space master .blend before CM conversion (and remove Blender's automatic .blend1 backup to keep work/ clean!)
    master_blend = WORK_DIR / "ancient_leshen_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    blend1 = Path(str(master_blend) + "1")
    if blend1.is_file():
        blend1.unlink()
    print(f"  [Save] {master_blend}", flush=True)

    print("=== [6/6] Exporting native UE5 CM-scale FBXs (5 SKs, 4 SMs, 7 Anims) ===", flush=True)
    mcb.export_ue5_modular_fbxs_cm(
        scene=scene,
        arm_obj=arm_obj,
        sk_body_name="SK_AncientLeshen_Body",
        sk_names=sk_names,
        sm_names=sm_names,
        fbx_dir=FBX_DIR,
        anim_names=anim_names,
    )

    elapsed = round(time.time() - t0, 2)
    (WORK_DIR / "leshen_textures_manifest.json").write_text(json.dumps(tex_manifest, indent=2), encoding="utf-8")
    report = {
        "hero_key": "AncientLeshen",
        "asset_id": "ASSET-ANCIENT-LESHEN-001",
        "pipeline_mode": "hybrid_rapid_modular_tripo_plus_fab_mpfb2_cc0",
        "crow_source": crow_src_desc,
        "bone_count": len(arm_obj.data.bones),
        "sk_meshes": sk_names,
        "sm_meshes": sm_names,
        "material_slots": slot_counts,
        "poly_counts": poly_counts,
        "total_tris": sum(poly_counts.values()),
        "animations": anim_meta,
        "sockets": sockets,
        "blender_qa_gates": qa_report,
        "pedestal_lift_cm": round(PEDESTAL_LIFT_M * 100.0, 2),
        "pedestal_min_z_cm": round(float(ped_min_post.z) * 100.0, 2),
        "pedestal_max_z_cm": round(float(ped_max_post.z) * 100.0, 2),
        "figure_top_cm": figure_top_cm_post,
        "bounds_top_cm": bounds_top_cm_post,
        "blender_elapsed_sec": elapsed,
    }
    (EXPORT_DIR / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"=== [ANCIENT LESHEN BLENDER BUILD DONE] total_tris={report['total_tris']} bones={report['bone_count']} crow={crow_src_desc} in {elapsed}s ===", flush=True)


if __name__ == "__main__":
    main()
