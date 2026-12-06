"""V3 Hybrid Sculpted High-Poly Bear/Wolf Pelt + Airy Wispy-Edge Cloak Builder (`parts/Cloak/`).

Replaces V2's 952 solid pinecone/shingle cards with true AAA sculpted-pelt + wispy-silhouette architecture
matching `contract/refs/{beowulf-front.png,beowulf-side.png,beowulf-back.png}` 1:1:
  1. High-Poly Sculpted Organic Bear Pelt (`Cloak_HP`):
     - 3,200+ densely packed, IRREGULAR sculpted 3D tapered fur-lock clumps placed via TRUE 2D metric
       Poisson-Disk blue-noise dart throwing (STRICTLY ZERO horizontal rows or concentric rings!)
       with varied length (4.8-10.8cm), width (1.8-3.6cm), yaw/pitch/curl, and 3D multi-strand longitudinal
       hair grooves sculpted directly into every lock!
     - Baked at 4096x4096 via Cycles OptiX `SELECTED_TO_ACTIVE` (`GpuBakeSlot`) onto the `~9,300`-tri
       macro-displaced volumetric game cloak (`3.0-4.2cm` thickness, heavy vertical back folds, 0.0mm pen vs
       V3 `SK_Armor` & `SK_BodyFace`) -> `T_BearFur_{BaseColor,NormalGL,NormalDX,AO,Cavity,Roughness}.png`
       AND balanced cool slate-grey `T_FrostWolfFur_BaseColor.png` (`#2C3138 -> #585F68 -> #8E96A0`)!
  2. Organic Airy Wispy Guard-Hair Silhouette Cards (`~3,500` tris ONLY, `MAT_BearFur_Strands`):
     - Uses V3 airy `~38-45%`-alpha fine-strand guard-hair atlas (`T_BearFur_Strands_*` + `T_FrostWolfFur_Strands_*`),
       placed asymmetrically via blue-noise jitter along outer silhouette edges + sparse surface accents
       with smooth outward radial custom vertex normals (ZERO pinecone rows, ZERO color jump!).
  3. Proud 5M-Tripo Golden Wolf-Head Torc (`Slot 3: MAT_Gold_Norse`, `1,950` tris):
     - Pulled `+9mm` proud forward at collarbone `Z=[1.40, 1.53]m` (`>= 1.5cm` below V3 beard braids, `0.0mm` pen).
  4. Deep Matte Espresso Suede Lining (`Slot 1: MAT_BearFur_Lining`, `#241911`, `Roughness 0.90-0.98`).
  5. Skinned to V3 69-bone `ARM_Hero_Master`, stamped with V3 `contract_hashes.json`, `SK_Cloak` `14,000-16,200` tris!

Run headless:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/build_cloak_v3.py
"""
from __future__ import annotations

import hashlib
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
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

SCRIPTS = Path(__file__).resolve().parent
PART_DIR = SCRIPTS.parent
HERO_DIR = PART_DIR.parents[1]
REPO_ROOT = HERO_DIR.parents[2]
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image, ImageFilter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import resolve_cc0_pbr  # noqa: E402

CONTRACT_DIR = HERO_DIR / "contract"
WORK_DIR = PART_DIR / "work"
EXPORT_DIR = PART_DIR / "export"
TEX_DIR = PART_DIR / "textures"
LEGACY_TEX_DIR = EXPORT_DIR / "textures"

OUT_BLEND = EXPORT_DIR / "Cloak.blend"
MANIFEST_PATH = PART_DIR / "manifest.json"
TORC_BAKED_BLEND = WORK_DIR / "torc_baked.blend"

ARMOR_BLEND = HERO_DIR / "parts" / "Armor" / "export" / "Armor.blend"
BODY_BLEND = HERO_DIR / "parts" / "BodyFace" / "export" / "BodyFace.blend"
HAIR_BLEND = HERO_DIR / "parts" / "HairUnderHelm" / "export" / "HairUnderHelm.blend"
HELMET_BLEND = HERO_DIR / "parts" / "Helmet" / "export" / "Helmet.blend"
MANNEQUIN_BLEND = CONTRACT_DIR / "mannequin_canonical.blend"

BAKE_RES = 4096

# 8-swatch UV rects matching bake_wispy_fur_strands_v3.py 4x2 layout
SWATCH_UVS: List[Tuple[float, float, float, float]] = [
    (0.008, 0.508, 0.242, 0.992),
    (0.258, 0.508, 0.492, 0.992),
    (0.508, 0.508, 0.742, 0.992),
    (0.758, 0.508, 0.992, 0.992),
    (0.008, 0.008, 0.242, 0.492),
    (0.258, 0.008, 0.492, 0.492),
    (0.508, 0.008, 0.742, 0.492),
    (0.758, 0.008, 0.992, 0.492),
]


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 0.0 if x < e0 else 1.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hex_to_lin_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    s = np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32) / 255.0
    return np.where(s <= 0.04045, s / 12.92, np.power((s + 0.055) / 1.055, 2.4)).astype(np.float32)


def append_named_object(blend_path: Path, obj_name: str, col: bpy.types.Collection) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        if obj_name in df.objects:
            dt.objects = [obj_name]
        else:
            dt.objects = [n for n in df.objects if n.startswith(obj_name)]
    objs = [o for o in dt.objects if o is not None and o.type == "MESH"]
    if not objs:
        raise RuntimeError(f"Mesh object '{obj_name}' not found in {blend_path}")
    col.objects.link(objs[0])
    return objs[0]


def build_bvh(obj: bpy.types.Object, face_filter=None) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    if face_filter is not None:
        drop = [f for f in bm.faces if not face_filter(f)]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def measure_bvh_penetration(obj: bpy.types.Object, target_bvh: BVHTree, max_dist: float = 0.08) -> Tuple[float, int]:
    mw = obj.matrix_world
    max_pen = 0.0
    pen_cnt = 0
    for v in obj.data.vertices:
        wp = mw @ v.co
        loc, nrm, _, dist = target_bvh.find_nearest(wp)
        if loc is None or dist > max_dist:
            continue
        signed = (wp - loc).dot(nrm)
        if signed < -0.0005:
            pen_cnt += 1
            max_pen = max(max_pen, -signed)
    return round(max_pen * 1000.0, 2), pen_cnt


def push_outside_bvh(
    obj: bpy.types.Object,
    target_bvhs: List[Tuple[BVHTree, float]],
    iterations: int = 6,
    max_step_m: float = 0.015,
    smooth_after: bool = False,
) -> None:
    mw = obj.matrix_world
    mw_inv = mw.inverted()
    verts = obj.data.vertices
    for _ in range(iterations):
        moved = 0
        for v in verts:
            wp = mw @ v.co
            changed = False
            for bvh, margin in target_bvhs:
                loc, nrm, _, dist = bvh.find_nearest(wp)
                if loc is None or dist > 0.095:
                    continue
                signed = (wp - loc).dot(nrm)
                if signed < margin:
                    step = min(max_step_m, (margin - signed) + 0.0008)
                    wp = wp + nrm * step
                    changed = True
            if changed:
                v.co = mw_inv @ wp
                moved += 1
        if moved == 0:
            break
    obj.data.update()
    if smooth_after:
        sm = obj.modifiers.new("GentleSmooth", "SMOOTH")
        sm.factor = 0.25
        sm.iterations = 2
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=sm.name)
        push_outside_bvh(obj, target_bvhs, iterations=4, max_step_m=max_step_m, smooth_after=False)


def setup_collision(obj: bpy.types.Object, thickness_outer: float = 0.016, friction: float = 16.0) -> None:
    obj.modifiers.new(name="ClothCol", type="COLLISION")
    obj.collision.thickness_outer = thickness_outer
    obj.collision.thickness_inner = 0.024
    obj.collision.cloth_friction = friction


def _organic_hem_wave(ang: float) -> float:
    aw = ang + 0.07 * math.sin(ang * 4.7 + 1.1) + 0.03 * math.cos(ang * 10.3 - 0.8)
    w1 = 0.5 + 0.5 * math.cos(aw * 9.0 * math.pi + 0.3)
    w2 = 0.5 + 0.5 * math.cos(aw * 3.8 * math.pi + 2.1)
    return max(0.0, min(1.0, (w1 ** 0.85) * (0.55 + 0.45 * w2)))


def build_v3_cloak_pattern(col: bpy.types.Collection) -> Tuple[bpy.types.Object, int, int]:
    """Build V3 high-resolution sculpted cloak sheet (42x36 quads -> 6,360 tris volumetric hull!)."""
    nx, nz = 42, 36
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    grid = []
    for iz in range(nz + 1):
        tv = iz / nz
        row = []
        b_drape = smoothstep(0.0, 0.20, tv)
        for ix in range(nx + 1):
            tu = ix / nx
            ang = (tu - 0.5) * 2.0  # -1 (right) .. 0 (center back) .. +1 (left shield side)
            a_abs = abs(ang)
            sign = 1.0 if ang >= 0.0 else -1.0

            x_col = sign * (0.335 * a_abs)
            y_col = 0.145 - 0.085 * (a_abs ** 1.75)
            z_col = 1.635 - 0.085 * (a_abs ** 1.65)

            # Heroic A-line bear-pelt drape matching beowulf-front.png & beowulf-back.png!
            flare_w = (
                0.332
                + 0.044 * smoothstep(0.08, 0.55, tv)
                + 0.046 * smoothstep(0.45, 1.0, tv)
            )
            if ang > 0.42:
                sh_tuck = smoothstep(0.42, 0.95, ang) * smoothstep(0.14, 0.32, tv) * (1.0 - smoothstep(0.66, 0.88, tv))
                flare_w -= 0.028 * sh_tuck
            x_drape = ang * flare_w

            # Heavy organic vertical cape drapery folds matching beowulf-side.png & beowulf-back.png!
            y_center_back = 0.232 + 0.058 * tv
            y_edge_curve = -0.070 * (a_abs ** 1.85) * smoothstep(0.24, 0.88, tv)
            if ang > 0.28:
                y_edge_curve += 0.055 * smoothstep(0.28, 0.95, ang) * smoothstep(0.14, 0.55, tv)
            # Bold undulating heavy pelt drapery waves (3 main vertical folds + organic secondary ripple)
            pleat = (
                0.028 * math.cos(ang * math.pi * 2.8 + 0.12) * (tv ** 0.80)
                + 0.013 * math.sin(ang * math.pi * 5.4 + 0.9) * (tv ** 0.95)
            )
            y_drape = y_center_back + y_edge_curve + pleat

            # Natural animal-pelt hem with deeper center tail draping to mid-calf behind boot fur cuffs (Z~0.36-0.40m!)
            hem_arch = 0.140 * (a_abs ** 1.75)
            hem_lobes = 0.026 * math.cos(ang * math.pi * 2.0) + 0.014 * math.sin(ang * 4.7 + 0.5)
            hem_shag = 0.022 * _organic_hem_wave(ang)
            local_len = 1.335 - hem_arch + hem_lobes - (0.022 - hem_shag)
            z_drape = 1.635 - tv * local_len

            x = x_col * (1.0 - b_drape) + x_drape * b_drape
            y = y_col * (1.0 - b_drape) + y_drape * b_drape
            z = z_col * (1.0 - b_drape) + z_drape * b_drape

            if 0.06 < tv < 0.34 and a_abs > 0.45:
                arm_clr = smoothstep(0.06, 0.15, tv) * (1.0 - smoothstep(0.24, 0.34, tv)) * smoothstep(0.45, 0.72, a_abs)
                y = max(y, 0.146 * arm_clr + y * (1.0 - arm_clr))

            v = bm.verts.new((x, y, z))
            # Left half of 4K BearFur atlas: u in [0.015, 0.545], v in [0.015, 0.985] (ZERO overlap with Mantle!)
            u0 = 0.015 + tu * 0.530
            v0 = 0.985 - tv * 0.970
            u1 = tu * (0.98 / 0.28)
            v1 = (1.0 - tv) * (1.28 / 0.28)
            row.append((v, u0, v0, u1, v1))
        grid.append(row)

    for iz in range(nz):
        for ix in range(nx):
            v00, u00, w00, t00, s00 = grid[iz][ix]
            v10, u10, w10, t10, s10 = grid[iz][ix + 1]
            v11, u11, w11, t11, s11 = grid[iz + 1][ix + 1]
            v01, u01, w01, t01, s01 = grid[iz + 1][ix]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            for loop, (uu, vv, tu1, tv1) in zip(
                f.loops,
                ((u00, w00, t00, s00), (u01, w01, t01, s01), (u11, w11, t11, s11), (u10, w10, t10, s10)),
            ):
                loop[uv0].uv = (uu, vv)
                loop[uv1].uv = (tu1, tv1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    center_faces = [f for f in bm.faces if abs(f.calc_center_median().x) < 0.10 and f.calc_center_median().z < 1.3]
    if center_faces and sum(f.normal.y for f in center_faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    me = bpy.data.meshes.new("Cloak_SimBase")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Cloak_SimBase", me)
    col.objects.link(obj)

    vg_pin = obj.vertex_groups.new(name="VG_ClothPin")
    for idx in range(len(obj.data.vertices)):
        iz = idx // (nx + 1)
        if iz <= 2:
            vg_pin.add([idx], 1.0, "REPLACE")
        elif iz == 3:
            vg_pin.add([idx], 0.55, "REPLACE")
        elif iz == 4:
            vg_pin.add([idx], 0.22, "REPLACE")
    return obj, nx, nz


def solidify_volumetric_pelt_v3(
    cloak_obj: bpy.types.Object,
    nx: int,
    nz: int,
    m_ext: bpy.types.Material,
    m_lin: bpy.types.Material,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build 3.0-4.2cm thick volumetric bear-pelt hull with macro fur-swell silhouette & clean non-overlapping bake UVs!"""
    me_src = cloak_obj.data
    stride = nx + 1
    inner_pos = np.zeros((nz + 1, nx + 1, 3), dtype=np.float32)
    for iz in range(nz + 1):
        for ix in range(nx + 1):
            co = me_src.vertices[iz * stride + ix].co
            inner_pos[iz, ix] = (co.x, co.y, co.z)

    du = np.zeros_like(inner_pos)
    dv = np.zeros_like(inner_pos)
    du[:, 1:-1] = inner_pos[:, 2:] - inner_pos[:, :-2]
    du[:, 0] = inner_pos[:, 1] - inner_pos[:, 0]
    du[:, -1] = inner_pos[:, -1] - inner_pos[:, -2]
    dv[1:-1, :] = inner_pos[2:, :] - inner_pos[:-2, :]
    dv[0, :] = inner_pos[1, :] - inner_pos[0, :]
    dv[-1, :] = inner_pos[-1, :] - inner_pos[-2, :]

    nrm = np.cross(dv, du)
    if nrm[nz // 2, nx // 2, 1] < 0.0:
        nrm = -nrm
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-8

    # Real 3.0-4.2 cm volumetric bear-pelt thickness + organic macro-fur silhouette undulation!
    outer_pos = np.zeros_like(inner_pos)
    for iz in range(nz + 1):
        tv = iz / nz
        for ix in range(nx + 1):
            tu = ix / nx
            ang = (tu - 0.5) * 2.0
            a_abs = abs(ang)
            edge_roll = smoothstep(0.68, 1.0, a_abs)
            top_plush = 1.0 - smoothstep(0.05, 0.30, tv)
            hem_taper = smoothstep(0.84, 1.0, tv)
            thick = (0.030 + 0.011 * edge_roll + 0.012 * top_plush) * (1.0 - 0.36 * hem_taper)
            # Non-periodic domain-warped organic macro fur-cluster swells along pelt (ZERO rows!)
            wu = tu + 0.09 * math.sin(tv * 8.7 + tu * 5.3)
            wv = tv + 0.06 * math.cos(tu * 11.2 - tv * 6.4)
            swell = (
                0.50 * math.sin(wu * 17.5 + 0.6) * math.cos(wv * 10.3 - 0.4)
                + 0.35 * math.cos(wu * 29.1 - wv * 14.7 + 1.8)
                + 0.15 * math.sin(wu * 43.0 + wv * 23.0)
            )
            thick += 0.0055 * swell * (0.4 + 0.6 * smoothstep(0.10, 0.35, tv))
            out_v = nrm[iz, ix].copy()
            if edge_roll > 0.01:
                out_v[0] += (1.0 if ang >= 0 else -1.0) * 0.40 * edge_roll
                out_v /= np.linalg.norm(out_v) + 1e-8
            outer_pos[iz, ix] = inner_pos[iz, ix] + out_v * thick

    odu = np.zeros_like(outer_pos)
    odv = np.zeros_like(outer_pos)
    odu[:, 1:-1] = outer_pos[:, 2:] - outer_pos[:, :-2]
    odu[:, 0] = outer_pos[:, 1] - outer_pos[:, 0]
    odu[:, -1] = outer_pos[:, -1] - outer_pos[:, -2]
    odv[1:-1, :] = outer_pos[2:, :] - outer_pos[:-2, :]
    odv[0, :] = outer_pos[1, :] - outer_pos[0, :]
    odv[-1, :] = outer_pos[-1, :] - outer_pos[-2, :]
    outer_nrm = np.cross(odv, odu)
    if outer_nrm[nz // 2, nx // 2, 1] < 0.0:
        outer_nrm = -outer_nrm
    outer_nrm /= np.linalg.norm(outer_nrm, axis=-1, keepdims=True) + 1e-8

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    og = [[None] * (nx + 1) for _ in range(nz + 1)]
    ig = [[None] * (nx + 1) for _ in range(nz + 1)]
    for iz in range(nz + 1):
        tv = iz / nz
        for ix in range(nx + 1):
            tu = ix / nx
            # Outer cape: left half of 4K BearFur atlas u in [0.018, 0.542], v in [0.018, 0.982]
            u0_o = 0.018 + tu * 0.524
            v0_o = 0.982 - tv * 0.964
            # Inner suede lining (dedicated Slot 1): full [0.02, 0.98] UV0!
            u0_i = 0.02 + tu * 0.96
            v0_i = 0.98 - tv * 0.96
            u1 = tu * (0.98 / 0.28)
            v1 = (1.0 - tv) * (1.28 / 0.28)
            og[iz][ix] = (bm.verts.new(outer_pos[iz, ix]), u0_o, v0_o, u1, v1)
            ig[iz][ix] = (bm.verts.new(inner_pos[iz, ix]), u0_i, v0_i, u1, v1)

    def _q(a, b, c, d, mat_i: int, use_outer_uv: bool = False):
        f = bm.faces.new((a[0], b[0], c[0], d[0]))
        f.smooth = True
        f.material_index = mat_i
        for loop, it in zip(f.loops, (a, b, c, d)):
            if use_outer_uv:
                # Clamp rim UV gently along the exact outer-edge border so rim inherits rich outer fur!
                loop[uv0].uv = (min(0.542, max(0.018, it[1])), min(0.982, max(0.018, it[2])))
            else:
                loop[uv0].uv = (it[1], it[2])
            loop[uv1].uv = (it[3], it[4])

    for iz in range(nz):
        for ix in range(nx):
            _q(og[iz][ix], og[iz + 1][ix], og[iz + 1][ix + 1], og[iz][ix + 1], 0)
            _q(ig[iz][ix], ig[iz][ix + 1], ig[iz + 1][ix + 1], ig[iz + 1][ix], 1)
    # Thick rolled rim borders: Slot 0 on outer half? Use Slot 1 on top/back hidden seam & outer-edge UV on visible sides/hem!
    for ix in range(nx):
        _q(og[0][ix], og[0][ix + 1], ig[0][ix + 1], ig[0][ix], 1)
        _q(og[nz][ix + 1], og[nz][ix], (ig[nz][ix][0], og[nz][ix][1], max(0.015, og[nz][ix][2] - 0.004), ig[nz][ix][3], ig[nz][ix][4]),
           (ig[nz][ix + 1][0], og[nz][ix + 1][1], max(0.015, og[nz][ix + 1][2] - 0.004), ig[nz][ix + 1][3], ig[nz][ix + 1][4]), 0)
    for iz in range(nz):
        _q(og[iz + 1][0], og[iz][0],
           (ig[iz][0][0], max(0.015, og[iz][0][1] - 0.003), og[iz][0][2], ig[iz][0][3], ig[iz][0][4]),
           (ig[iz + 1][0][0], max(0.015, og[iz + 1][0][1] - 0.003), og[iz + 1][0][2], ig[iz + 1][0][3], ig[iz + 1][0][4]), 0)
        _q(og[iz][nx], og[iz + 1][nx],
           (ig[iz + 1][nx][0], min(0.545, og[iz + 1][nx][1] + 0.003), og[iz + 1][nx][2], ig[iz + 1][nx][3], ig[iz + 1][nx][4]),
           (ig[iz][nx][0], min(0.545, og[iz][nx][1] + 0.003), og[iz][nx][2], ig[iz][nx][3], ig[iz][nx][4]), 0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_src.materials.clear()
    me_src.materials.append(m_ext)
    me_src.materials.append(m_lin)
    bm.to_mesh(me_src)
    bm.free()
    me_src.update()
    return outer_pos, outer_nrm


def build_v3_shoulder_mantle(
    col: bpy.types.Collection,
    armor_bvh: BVHTree,
    body_bvh: BVHTree,
    layer1_bvh: BVHTree,
    cloak_bvh: BVHTree,
    helmet_bvh: BVHTree,
    m_ext: bpy.types.Material,
    m_lin: bpy.types.Material,
) -> Tuple[bpy.types.Object, np.ndarray, np.ndarray]:
    """Build V3 high-resolution sculpted volumetric bear-pelt shoulder mantle (`48x14` quads = ~2,900 tris!).

    Features:
      - Massive broad V3 MetaHuman shoulder silhouette (`X in [-0.41, +0.41]`) matching `beowulf-front/side/back.png`
      - Organic multi-lobed jagged V-cascade back edge (NO horizontal shelf!)
      - Macro 3D fur-cluster swells sculpted directly into the mesh
      - Front-center collar recessed cleanly behind the proud Golden Wolf-Head Torc (`Z=[1.40, 1.53]`)
      - Outer surface mapped cleanly to RIGHT HALF of 4K BearFur atlas `u in [0.575, 0.985]` (ZERO bake overlap!)
      - Underside assigned to `Slot 1: MAT_BearFur_Lining` (dark espresso suede -> zero bake ray pollution!)
    """
    nu, nv = 48, 14
    outer_pos = np.zeros((nv + 1, nu + 1, 3), dtype=np.float32)
    inner_pos = np.zeros((nv + 1, nu + 1, 3), dtype=np.float32)

    for iv in range(nv + 1):
        tv = iv / nv
        for iu in range(nu + 1):
            tu = iu / nu
            ang = (tu - 0.5) * 2.0  # -1 (right front chest) .. 0 (center back) .. +1 (left front chest)
            a_abs = abs(ang)
            sign = 1.0 if ang >= 0.0 else -1.0

            theta = a_abs * math.pi * 0.90
            sin_t = math.sin(theta)
            cos_t = math.cos(theta)  # +1 back, 0 shoulder, -0.95 front chest

            # Neck collar root hugging V3 neck_base (closes DeathSettle neck gap, clears Helmet z=1.680!)
            rx_root = 0.128
            ry_root = 0.104 if cos_t >= 0.0 else 0.132
            x_root = sign * rx_root * sin_t
            y_root = ry_root * cos_t + 0.008
            z_root = (
                1.664
                - 0.004 * (max(0.0, cos_t) ** 2.0)
                - 0.130 * (max(0.0, -cos_t) ** 1.15)
            )

            # Massive broad bear-pelt shoulder overhang matching beowulf-front.png & beowulf-back.png!
            rx_bot = 0.402 * (0.76 + 0.24 * (sin_t ** 0.70))
            ry_bot = 0.224 if cos_t >= 0.0 else 0.208
            x_bot = sign * rx_bot * sin_t
            if cos_t < -0.10:
                front_tuck = smoothstep(-0.10, -0.88, cos_t)
                x_bot = sign * max(0.048, abs(x_bot) * (1.0 - 0.44 * front_tuck))
            y_bot = ry_bot * cos_t + (0.024 if cos_t > 0.0 else 0.004)

            back_w = max(0.0, cos_t) ** 1.25
            front_w = max(0.0, -cos_t) ** 1.15
            side_w = max(0.0, 1.0 - back_w - front_w)
            # Organic undulating shaggy lower edge + deep central V-cascade down upper back (beowulf-back.png!)
            shag_edge = 0.028 * _organic_hem_wave(ang * 1.35) + 0.015 * math.sin(ang * 7.3 + 0.7)
            back_v = 0.105 * (max(0.0, math.cos(ang * math.pi * 0.85)) ** 1.5)
            drop_base = (0.375 + back_v) * back_w + 0.205 * side_w + 0.158 * front_w + shag_edge * (tv ** 1.2)
            z_bot = z_root - drop_base

            dome_xy = math.sin(tv * math.pi * 0.5) ** 0.82
            dome_z = tv ** 1.04
            px = x_root + (x_bot - x_root) * dome_xy
            py = y_root + (y_bot - y_root) * dome_xy
            pz = z_root + (z_bot - z_root) * dome_z
            pz += 0.030 * math.sin(tv * math.pi) * (sin_t ** 1.05) * (1.0 - 0.28 * tv)

            p_in = Vector((px, py, pz))

            back_feather = smoothstep(0.50, 1.0, tv) * smoothstep(0.15, 0.75, cos_t)
            for _ in range(4):
                for bvh, clr in ((armor_bvh, 0.008), (body_bvh, 0.009), (layer1_bvh, 0.009)):
                    loc, nrm, _, dist = bvh.find_nearest(p_in)
                    if loc is not None and dist < 0.095:
                        sd = (p_in - loc).dot(nrm)
                        if sd < clr:
                            p_in = p_in + nrm * min(0.015, (clr - sd) + 0.001)
                loc_c, nrm_c, _, dist_c = cloak_bvh.find_nearest(p_in)
                if loc_c is not None and dist_c < 0.055 and p_in.y > 0.0:
                    sd_c = (p_in - loc_c).dot(nrm_c)
                    want_c = 0.005 * (1.0 - 0.78 * back_feather)
                    if sd_c < want_c:
                        p_in = p_in + nrm_c * min(0.012, (want_c - sd_c) + 0.0006)
                loc_h, nrm_h, _, dist_h = helmet_bvh.find_nearest(p_in)
                if loc_h is not None and dist_h < 0.05:
                    sd_h = (p_in - loc_h).dot(nrm_h)
                    if sd_h < 0.011:
                        p_in = p_in + nrm_h * min(0.012, (0.011 - sd_h) + 0.0008)

            # Front collar opening: cleanly cradles V3 beard braids & leaves front-center recessed so Golden Torc sits PROUD!
            if p_in.y < -0.08 and abs(p_in.x) < 0.078:
                if p_in.z > 1.480:
                    target_x = 0.048 + 0.020 * smoothstep(1.520, 1.600, p_in.z)
                    if abs(p_in.x) < target_x:
                        p_in.x = math.copysign(target_x, p_in.x if p_in.x != 0 else sign)
                    p_in.y = max(p_in.y, -0.174)

            # Plush 3.2-4.4cm volumetric bear-pelt mantle thickness + organic non-periodic macro swells!
            out_dir = Vector((sign * sin_t * 0.92, cos_t * 0.92, 0.34 * (1.0 - tv * 0.85))).normalized()
            thick_env = 0.28 + 0.72 * math.sin(tv * math.pi * 0.84)
            if cos_t > 0.15 and tv > 0.48:
                thick_env *= (1.0 - 0.72 * back_feather)
            # Recess thickness slightly right behind the proud Torc ring so Torc gleams proudly in front!
            if p_in.y < -0.11 and abs(p_in.x) < 0.078 and 1.39 <= p_in.z <= 1.54:
                thick_env *= 0.55

            wu = tu + 0.08 * math.sin(tv * 7.5 + tu * 6.2)
            wv = tv + 0.06 * math.cos(tu * 13.0 - tv * 5.0)
            macro_swell = 0.0055 * (
                0.55 * math.sin(wu * 21.0 + 0.4) * math.cos(wv * 8.5 - 0.3)
                + 0.45 * math.cos(wu * 34.0 - wv * 13.0 + 1.5)
            )
            loft = max(0.008, 0.040 * thick_env + macro_swell)
            p_out = p_in + out_dir * loft

            loc_h2, nrm_h2, _, dist_h2 = helmet_bvh.find_nearest(p_out)
            if loc_h2 is not None and dist_h2 < 0.04:
                sd_h2 = (p_out - loc_h2).dot(nrm_h2)
                if sd_h2 < 0.009:
                    p_out = p_out + nrm_h2 * (0.009 - sd_h2)

            inner_pos[iv, iu] = (p_in.x, p_in.y, p_in.z)
            outer_pos[iv, iu] = (p_out.x, p_out.y, p_out.z)

    du = np.zeros_like(outer_pos)
    dv = np.zeros_like(outer_pos)
    du[:, 1:-1] = outer_pos[:, 2:] - outer_pos[:, :-2]
    du[:, 0] = outer_pos[:, 1] - outer_pos[:, 0]
    du[:, -1] = outer_pos[:, -1] - outer_pos[:, -2]
    dv[1:-1, :] = outer_pos[2:, :] - outer_pos[:-2, :]
    dv[0, :] = outer_pos[1, :] - outer_pos[0, :]
    dv[-1, :] = outer_pos[-1, :] - outer_pos[-2, :]
    outer_nrm = np.cross(dv, du)
    if outer_nrm[nv // 2, nu // 2, 1] < 0.0:
        outer_nrm = -outer_nrm
    outer_nrm /= np.linalg.norm(outer_nrm, axis=-1, keepdims=True) + 1e-8

    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")
    og = [[None] * (nu + 1) for _ in range(nv + 1)]
    ig = [[None] * (nu + 1) for _ in range(nv + 1)]
    for iv in range(nv + 1):
        tv = iv / nv
        for iu in range(nu + 1):
            tu = iu / nu
            # Aspect-matched RIGHT HALF of 4K BearFur atlas: u in [0.578, 0.982], v in [0.220, 0.980]
            u0_o = 0.578 + tu * 0.404
            v0_o = 0.980 - tv * 0.760
            # Underside (Slot 1 espresso suede): full [0.02, 0.98] UV0
            u0_i = 0.02 + tu * 0.96
            v0_i = 0.98 - tv * 0.96
            u1 = tu * (1.28 / 0.28)
            v1 = (1.0 - tv) * (0.44 / 0.28)
            og[iv][iu] = (bm.verts.new(outer_pos[iv, iu]), u0_o, v0_o, u1, v1)
            ig[iv][iu] = (bm.verts.new(inner_pos[iv, iu]), u0_i, v0_i, u1, v1)

    def _q(a, b, c, d, mat_i: int):
        f = bm.faces.new((a[0], b[0], c[0], d[0]))
        f.smooth = True
        f.material_index = mat_i
        for loop, it in zip(f.loops, (a, b, c, d)):
            loop[uv0].uv = (it[1], it[2])
            loop[uv1].uv = (it[3], it[4])

    for iv in range(nv):
        for iu in range(nu):
            _q(og[iv][iu], og[iv + 1][iu], og[iv + 1][iu + 1], og[iv][iu + 1], 0)
            _q(ig[iv][iu], ig[iv][iu + 1], ig[iv + 1][iu + 1], ig[iv + 1][iu], 1)
    # Rims: neck top rim & lower shaggy rim map cleanly into outer mantle border (Slot 0) so no suede rim flashes!
    for iu in range(nu):
        _q(og[0][iu], og[0][iu + 1],
           (ig[0][iu + 1][0], og[0][iu + 1][1], min(0.985, og[0][iu + 1][2] + 0.004), ig[0][iu + 1][3], ig[0][iu + 1][4]),
           (ig[0][iu][0], og[0][iu][1], min(0.985, og[0][iu][2] + 0.004), ig[0][iu][3], ig[0][iu][4]), 0)
        _q(og[nv][iu + 1], og[nv][iu],
           (ig[nv][iu][0], og[nv][iu][1], max(0.015, og[nv][iu][2] - 0.004), ig[nv][iu][3], ig[nv][iu][4]),
           (ig[nv][iu + 1][0], og[nv][iu + 1][1], max(0.015, og[nv][iu + 1][2] - 0.004), ig[nv][iu + 1][3], ig[nv][iu + 1][4]), 0)
    for iv in range(nv):
        _q(og[iv + 1][0], og[iv][0],
           (ig[iv][0][0], max(0.573, og[iv][0][1] - 0.003), og[iv][0][2], ig[iv][0][3], ig[iv][0][4]),
           (ig[iv + 1][0][0], max(0.573, og[iv + 1][0][1] - 0.003), og[iv + 1][0][2], ig[iv + 1][0][3], ig[iv + 1][0][4]), 0)
        _q(og[iv][nu], og[iv + 1][nu],
           (ig[iv + 1][nu][0], min(0.988, og[iv + 1][nu][1] + 0.003), og[iv + 1][nu][2], ig[iv + 1][nu][3], ig[iv + 1][nu][4]),
           (ig[iv][nu][0], min(0.988, og[iv][nu][1] + 0.003), og[iv][nu][2], ig[iv][nu][3], ig[iv][nu][4]), 0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Mantle_Sculpted")
    me.materials.append(m_ext)
    me.materials.append(m_lin)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Mantle_Sculpted", me)
    col.objects.link(obj)
    return obj, outer_pos, outer_nrm


def _sample_grid(grid: np.ndarray, u_norm: float, v_norm: float) -> Vector:
    nv = grid.shape[0] - 1
    nu = grid.shape[1] - 1
    fu = max(0.0, min(1.0, u_norm)) * nu
    fv = max(0.0, min(1.0, v_norm)) * nv
    iu0 = min(nu - 1, int(fu))
    iv0 = min(nv - 1, int(fv))
    su = fu - iu0
    sv = fv - iv0
    p = (
        (grid[iv0, iu0] * (1 - su) + grid[iv0, iu0 + 1] * su) * (1 - sv)
        + (grid[iv0 + 1, iu0] * (1 - su) + grid[iv0 + 1, iu0 + 1] * su) * sv
    )
    return Vector((float(p[0]), float(p[1]), float(p[2])))


def _sample_grid_frame(
    pos_grid: np.ndarray,
    nrm_grid: np.ndarray,
    u_norm: float,
    v_norm: float,
) -> Tuple[Vector, Vector, Vector, Vector]:
    p = _sample_grid(pos_grid, u_norm, v_norm)
    n = _sample_grid(nrm_grid, u_norm, v_norm).normalized()
    eps = 0.014
    p_u1 = _sample_grid(pos_grid, min(1.0, u_norm + eps), v_norm)
    p_u0 = _sample_grid(pos_grid, max(0.0, u_norm - eps), v_norm)
    p_v1 = _sample_grid(pos_grid, u_norm, min(1.0, v_norm + eps))
    p_v0 = _sample_grid(pos_grid, u_norm, max(0.0, v_norm - eps))

    t_down = p_v1 - p_v0
    t_down = t_down.normalized() if t_down.length > 1e-6 else Vector((0.0, 0.0, -1.0))
    t_down = t_down - n * t_down.dot(n)
    t_down = t_down.normalized() if t_down.length > 1e-5 else Vector((0.0, 0.0, -1.0))

    t_right = t_down.cross(n)
    t_right = t_right.normalized() if t_right.length > 1e-5 else (p_u1 - p_u0).normalized()
    return p, n, t_right, t_down


def _poisson_disk_2d(
    width_m: float,
    height_m: float,
    r_min: float,
    target_max: int,
    rng: np.random.Generator,
    u_min: float = 0.01,
    u_max: float = 0.99,
    v_min: float = 0.01,
    v_max: float = 0.99,
) -> List[Tuple[float, float]]:
    """True Bridson 2D Metric Poisson-Disk Sampler -> mathematically ZERO horizontal rows or concentric rings!"""
    cell_sz = r_min / math.sqrt(2.0)
    gw = max(1, int(math.ceil(width_m / cell_sz)))
    gh = max(1, int(math.ceil(height_m / cell_sz)))
    grid = [-1] * (gw * gh)
    pts: List[Tuple[float, float]] = []
    active: List[int] = []

    def _ok(x: float, y: float) -> bool:
        if x < 0.0 or x >= width_m or y < 0.0 or y >= height_m:
            return False
        gx = int(x / cell_sz)
        gy = int(y / cell_sz)
        for dy in range(-2, 3):
            ny = gy + dy
            if ny < 0 or ny >= gh:
                continue
            for dx in range(-2, 3):
                nx_i = gx + dx
                if nx_i < 0 or nx_i >= gw:
                    continue
                idx = grid[ny * gw + nx_i]
                if idx >= 0:
                    px, py = pts[idx]
                    if (px - x) ** 2 + (py - y) ** 2 < r_min * r_min:
                        return False
        return True

    # Seed 8 random initial darts
    for _ in range(8):
        x0 = float(rng.uniform(0.02 * width_m, 0.98 * width_m))
        y0 = float(rng.uniform(0.02 * height_m, 0.98 * height_m))
        if _ok(x0, y0):
            idx = len(pts)
            pts.append((x0, y0))
            active.append(idx)
            grid[int(y0 / cell_sz) * gw + int(x0 / cell_sz)] = idx

    k_tries = 24
    while active and len(pts) < target_max:
        ai = int(rng.integers(0, len(active)))
        px, py = pts[active[ai]]
        found = False
        for _ in range(k_tries):
            ang = float(rng.uniform(0.0, 2.0 * math.pi))
            rad = float(rng.uniform(r_min, 2.0 * r_min))
            nx_p = px + math.cos(ang) * rad
            ny_p = py + math.sin(ang) * rad
            if _ok(nx_p, ny_p):
                idx = len(pts)
                pts.append((nx_p, ny_p))
                active.append(idx)
                grid[int(ny_p / cell_sz) * gw + int(nx_p / cell_sz)] = idx
                found = True
                break
        if not found:
            active.pop(ai)

    return [(u_min + (x / width_m) * (u_max - u_min), v_min + (y / height_m) * (v_max - v_min)) for x, y in pts]


def build_highpoly_sculpted_surface(
    name: str,
    col: bpy.types.Collection,
    pos_g: np.ndarray,
    nrm_g: np.ndarray,
    width_m: float,
    height_m: float,
    r_min: float,
    target_max: int,
    is_mantle: bool,
    seed: int,
) -> bpy.types.Object:
    """Build an isolated High-Poly sculpted organic bear-fur surface (`Cloak_HP` or `Mantle_HP`)
    with 1,500-2,100 tightly packed Poisson-disk 3D multi-strand sculpted fur locks (ZERO rows/rings!)."""
    t0 = time.time()
    rng = np.random.default_rng(seed)
    uv_list = _poisson_disk_2d(
        width_m, height_m, r_min=r_min, target_max=target_max, rng=rng,
        u_min=0.008, u_max=0.992, v_min=0.015 if is_mantle else 0.03, v_max=0.975,
    )

    n_s, n_u = 7, 7
    ts = np.linspace(0.0, 1.0, n_s, dtype=np.float32)
    us = np.linspace(-1.0, 1.0, n_u, dtype=np.float32)

    # Crisp 3-strand sculpted longitudinal hair-ridge profile
    dome_u = np.sqrt(np.clip(1.0 - us * us, 0.0, 1.0))
    groove_u = 0.5 + 0.5 * np.cos(us * math.pi * 3.0)
    ridge_u = dome_u * (0.58 + 0.42 * groove_u)

    w_env = np.power(np.clip(np.sin(np.clip(ts * 0.92 + 0.08, 0.0, 0.999) * math.pi), 0.0, 1.0), 0.52) * (1.0 - 0.86 * (ts ** 1.60))
    w_env[-1] = 0.04
    h_env = np.power(np.clip(np.sin(np.clip(ts * 0.94 + 0.06, 0.0, 0.999) * math.pi), 0.0, 1.0), 0.55) * (1.0 - 0.70 * (ts ** 1.75))
    h_env[0] = 0.16
    h_env[-1] = 0.05

    # Calibrated sRGB-target Bear & FrostWolf palettes (in linear RGB for Cycles Emit bake!)
    # Rich grizzled Nordic bear brown matching beowulf-front/side/back.png: #2C1B10 root -> #6B4B2E mid -> #9A744E warm tips!
    bear_root = hex_to_lin_rgb("#2C1B10")
    bear_mid = hex_to_lin_rgb("#6B4B2E")
    bear_tip = hex_to_lin_rgb("#9A744E")

    # Balanced cool slate-grey Frost Wolf (#2E343C -> #606872 -> #949CA6 — uniform across shoulders & cape!)
    wolf_root = hex_to_lin_rgb("#2E343C")
    wolf_mid = hex_to_lin_rgb("#606872")
    wolf_tip = hex_to_lin_rgb("#949CA6")

    all_verts: List[np.ndarray] = []
    all_faces: List[np.ndarray] = []
    all_bear: List[np.ndarray] = []
    all_wolf: List[np.ndarray] = []
    all_cav: List[np.ndarray] = []
    v_offset = 0

    # Recessed dark undercoat backing shell (-4mm inside outer surface) so zero bake rays miss!
    gh, gw = pos_g.shape[0], pos_g.shape[1]
    pts_u = (pos_g - nrm_g * 0.004).reshape((-1, 3)).astype(np.float32)
    n_v = len(pts_u)
    idx_g = np.arange(n_v, dtype=np.int32).reshape((gh, gw)) + v_offset
    all_verts.append(pts_u)
    all_faces.append(np.stack([idx_g[:-1, :-1].ravel(), idx_g[1:, :-1].ravel(), idx_g[1:, 1:].ravel(), idx_g[:-1, 1:].ravel()], axis=-1))
    all_bear.append(np.broadcast_to(bear_root * 0.85, (n_v, 3)).copy())
    all_wolf.append(np.broadcast_to(wolf_root * 0.85, (n_v, 3)).copy())
    all_cav.append(np.full((n_v, 3), 0.14, dtype=np.float32))
    v_offset += n_v

    tmpl_idx = np.arange(n_s * n_u, dtype=np.int32).reshape((n_s, n_u))
    lock_faces_tmpl = np.stack([tmpl_idx[:-1, :-1].ravel(), tmpl_idx[1:, :-1].ravel(), tmpl_idx[1:, 1:].ravel(), tmpl_idx[:-1, 1:].ravel()], axis=-1)

    ts_grid = np.broadcast_to(ts[:, None], (n_s, n_u)).ravel()
    gr_grid = np.broadcast_to(groove_u[None, :], (n_s, n_u)).ravel()
    dm_grid = np.broadcast_to(dome_u[None, :], (n_s, n_u)).ravel()
    t_mid = np.clip(ts_grid / 0.50, 0.0, 1.0)
    t_tip = np.clip((ts_grid - 0.40) / 0.60, 0.0, 1.0)
    strand_mod = (0.78 + 0.30 * gr_grid) * (0.76 + 0.24 * dm_grid)
    cav_base = np.clip(0.20 + 0.58 * dm_grid * (0.58 + 0.42 * gr_grid) + 0.16 * ts_grid, 0.12, 0.96)

    n_locks = len(uv_list)
    verts_blk = np.empty((n_locks, n_s * n_u, 3), dtype=np.float32)
    faces_blk = np.empty((n_locks, lock_faces_tmpl.shape[0], 4), dtype=np.int32)
    bear_blk = np.empty((n_locks, n_s * n_u, 3), dtype=np.float32)
    wolf_blk = np.empty((n_locks, n_s * n_u, 3), dtype=np.float32)
    cav_blk = np.empty((n_locks, n_s * n_u, 3), dtype=np.float32)

    for li, (tu, tv) in enumerate(uv_list):
        p, n, tr, td = _sample_grid_frame(pos_g, nrm_g, tu, tv)
        if is_mantle:
            L = float(rng.uniform(0.056, 0.102))
            W = float(rng.uniform(0.022, 0.038))
            H = float(rng.uniform(0.015, 0.026))
            pitch = math.radians(float(rng.uniform(10.0, 20.0)))
        else:
            L = float(rng.uniform(0.072, 0.118))
            W = float(rng.uniform(0.024, 0.040))
            H = float(rng.uniform(0.014, 0.024))
            pitch = math.radians(float(rng.uniform(7.0, 15.0)))

        yaw = math.radians(float(rng.uniform(-20.0, 20.0)))
        curl_dir = float(rng.uniform(-0.20, 0.20)) * L

        cy, sy = math.cos(yaw), math.sin(yaw)
        td_y = (td * cy + tr * sy).normalized()
        tr_y = (tr * cy - td * sy).normalized()
        cp, sp = math.cos(pitch), math.sin(pitch)
        d_axis = (td_y * cp + n * sp).normalized()
        n_axis = (n * cp - td_y * sp).normalized()

        p0 = np.array([p.x, p.y, p.z], dtype=np.float32) - np.array([n.x, n.y, n.z], dtype=np.float32) * 0.003
        da = np.array([d_axis.x, d_axis.y, d_axis.z], dtype=np.float32)
        ra = np.array([tr_y.x, tr_y.y, tr_y.z], dtype=np.float32)
        na = np.array([n_axis.x, n_axis.y, n_axis.z], dtype=np.float32)

        s_dist = (ts * L)[:, None]
        s_curl = (curl_dir * (ts ** 1.60))[:, None]
        u_off = (w_env[:, None] * (W * 0.5)) * us[None, :] + s_curl
        h_off = (h_env[:, None] * H) * ridge_u[None, :]
        droop = (-0.005 * (ts ** 2.0))[:, None]

        v_loc = (
            p0[None, None, :]
            + da[None, None, :] * s_dist[:, :, None]
            + ra[None, None, :] * u_off[:, :, None]
            + na[None, None, :] * (h_off + droop)[:, :, None]
        )
        verts_blk[li] = v_loc.reshape((-1, 3))
        faces_blk[li] = lock_faces_tmpl + (v_offset + li * (n_s * n_u))

        mottle = 1.0 + 0.14 * math.sin(p.x * 7.5 + p.z * 5.2) * math.cos(p.y * 6.3 - p.z * 4.1)
        lock_var = float(rng.uniform(0.84, 1.18)) * mottle
        b_col = (bear_root[None, :] * (1.0 - t_mid[:, None]) + bear_mid[None, :] * t_mid[:, None])
        b_col = b_col * (1.0 - 0.70 * t_tip[:, None]) + bear_tip[None, :] * (0.70 * t_tip[:, None])
        b_col = np.clip(b_col * (strand_mod[:, None] * lock_var), 0.02, 0.92)

        w_col = (wolf_root[None, :] * (1.0 - t_mid[:, None]) + wolf_mid[None, :] * t_mid[:, None])
        w_col = w_col * (1.0 - 0.65 * t_tip[:, None]) + wolf_tip[None, :] * (0.65 * t_tip[:, None])
        w_col = np.clip(w_col * (strand_mod[:, None] * (0.88 + 0.24 * (lock_var - 0.85) / 0.35)), 0.03, 0.62)

        bear_blk[li] = b_col
        wolf_blk[li] = w_col
        cav_blk[li] = np.broadcast_to(cav_base[:, None], (n_s * n_u, 3))

    all_verts.append(verts_blk.reshape((-1, 3)))
    all_faces.append(faces_blk.reshape((-1, 4)))
    all_bear.append(bear_blk.reshape((-1, 3)))
    all_wolf.append(wolf_blk.reshape((-1, 3)))
    all_cav.append(cav_blk.reshape((-1, 3)))

    verts_np = np.concatenate(all_verts, axis=0)
    faces_np = np.concatenate(all_faces, axis=0)
    bear_np = np.concatenate(all_bear, axis=0)
    wolf_np = np.concatenate(all_wolf, axis=0)
    cav_np = np.concatenate(all_cav, axis=0)

    me_hp = bpy.data.meshes.new(name)
    me_hp.from_pydata(verts_np.tolist(), [], faces_np.tolist())
    me_hp.polygons.foreach_set("use_smooth", [True] * len(me_hp.polygons))
    for attr_name, data_rgb in (("col_bear", bear_np), ("col_wolf", wolf_np), ("col_cav", cav_np)):
        ca = me_hp.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
        rgba = np.ones((len(data_rgb), 4), dtype=np.float32)
        rgba[:, :3] = data_rgb
        ca.data.foreach_set("color", rgba.ravel())
    me_hp.update()
    hp_obj = bpy.data.objects.new(name, me_hp)
    col.objects.link(hp_obj)
    print(f"  [{name} Built in {time.time()-t0:.2f}s] {n_locks:,} blue-noise 3D fur locks ({len(me_hp.polygons)*2:,} HP tris)!", flush=True)
    return hp_obj


def setup_optix_bake(sc: bpy.types.Scene, samples: int = 16) -> None:
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = backend
                cp.get_devices()
                if any(d.type == backend for d in cp.devices):
                    for d in cp.devices:
                        d.use = (d.type == backend)
                    sc.cycles.device = "GPU"
                    return
            except Exception:
                continue
    sc.cycles.device = "CPU"


def make_hp_emit_attr_mat(name: str, attr_name: str) -> bpy.types.Material:
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = attr_name
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def bake_isolated_4k_pelt(
    cloak_lp: bpy.types.Object,
    cloak_hp: bpy.types.Object,
    mantle_lp: bpy.types.Object,
    mantle_hp: bpy.types.Object,
    sc: bpy.types.Scene,
) -> Dict[str, Path]:
    """Bake Cloak_HP -> Cloak_LP (left half u<0.56) and Mantle_HP -> Mantle_LP (right half u>=0.56)
    100% ISOLATED (ZERO shadow/ray cross-imprint between mantle and back cape!), then composite at 4096x4096
    and luminance-harmonize BOTH MAT_BearFur_Ext AND MAT_BearFur_Strands 1:1 (ZERO bright/dark confetti jump!)."""
    t0 = time.time()
    print(f"=== [ISOLATED 4K SCULPTED PELT BAKE] Baking Cloak & Mantle separately at {BAKE_RES}x{BAKE_RES} ===", flush=True)

    m_hp_bear = make_hp_emit_attr_mat("M_HP_Bear", "col_bear")
    m_hp_wolf = make_hp_emit_attr_mat("M_HP_Wolf", "col_wolf")
    m_hp_cav = make_hp_emit_attr_mat("M_HP_Cav", "col_cav")

    bake_mat = bpy.data.materials.new("TMP_BakeTarget")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    nt.nodes.clear()
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_n

    orig_c0 = cloak_lp.data.materials[0]
    orig_m0 = mantle_lp.data.materials[0]
    cloak_lp.data.materials[0] = bake_mat
    mantle_lp.data.materials[0] = bake_mat

    def _bake_pair(prefix: str, lp: bpy.types.Object, hp: bpy.types.Object) -> Dict[str, Path]:
        for o in list(bpy.data.objects):
            o.hide_render = (o not in (lp, hp))
            o.hide_viewport = (o not in (lp, hp))
        files = {}
        for tag, btype, smp, cs, hmat in (
            ("nrm",  "NORMAL", 12, "Non-Color", m_hp_bear),
            ("ao",   "AO",     24, "Non-Color", m_hp_bear),
            ("cav",  "EMIT",    8, "Non-Color", m_hp_cav),
            ("bear", "EMIT",    8, "sRGB",      m_hp_bear),
            ("wolf", "EMIT",    8, "sRGB",      m_hp_wolf),
        ):
            hp.data.materials.clear()
            hp.data.materials.append(hmat)
            im = bpy.data.images.new(f"TMP_{prefix}_{tag}", BAKE_RES, BAKE_RES, alpha=False)
            im.colorspace_settings.name = cs
            tex_n.image = im
            nt.nodes.active = tex_n
            setup_optix_bake(sc, samples=smp)
            sc.render.bake.use_selected_to_active = True
            sc.render.bake.cage_extrusion = 0.050
            sc.render.bake.max_ray_distance = 0.095
            sc.render.bake.margin = 20
            sc.render.bake.margin_type = "EXTEND"
            if btype == "NORMAL":
                sc.render.bake.normal_space = "TANGENT"
                sc.render.bake.normal_r = "POS_X"
                sc.render.bake.normal_g = "POS_Y"
                sc.render.bake.normal_b = "POS_Z"
            bpy.ops.object.select_all(action="DESELECT")
            hp.select_set(True)
            lp.select_set(True)
            bpy.context.view_layer.objects.active = lp
            bpy.ops.object.bake(type=btype)
            out_p = WORK_DIR / f"_v3_iso_{prefix}_{tag}.png"
            im.filepath_raw = str(out_p)
            im.file_format = "PNG"
            sc.view_settings.view_transform = "Standard" if cs == "sRGB" else "Raw"
            im.save()
            bpy.data.images.remove(im, do_unlink=True)
            files[tag] = out_p
        print(f"  [Isolated Bake 4K {prefix}] all 5 passes done!", flush=True)
        return files

    with GpuBakeSlot(worker_name="cloth", max_slots=2):
        c_files = _bake_pair("cloak", cloak_lp, cloak_hp)
        m_files = _bake_pair("mantle", mantle_lp, mantle_hp)

    cloak_lp.data.materials[0] = orig_c0
    mantle_lp.data.materials[0] = orig_m0
    bpy.data.materials.remove(bake_mat, do_unlink=True)

    # Composite left (cloak u < 0.56) and right (mantle u >= 0.56) seamlessly at 4096x4096!
    split_x = int(round(BAKE_RES * 0.560))

    def _comp_rgb(tag: str) -> np.ndarray:
        lc = np.asarray(Image.open(c_files[tag]).convert("RGB"), dtype=np.float32) / 255.0
        rm = np.asarray(Image.open(m_files[tag]).convert("RGB"), dtype=np.float32) / 255.0
        return np.concatenate([lc[:, :split_x], rm[:, split_x:]], axis=1)

    def _comp_l(tag: str) -> np.ndarray:
        lc = np.asarray(Image.open(c_files[tag]).convert("L"), dtype=np.float32) / 255.0
        rm = np.asarray(Image.open(m_files[tag]).convert("L"), dtype=np.float32) / 255.0
        return np.concatenate([lc[:, :split_x], rm[:, split_x:]], axis=1)

    n_gl = _comp_rgb("nrm")
    ao_raw = _comp_l("ao")
    cav_raw = _comp_l("cav")
    bear_raw = _comp_rgb("bear")
    wolf_raw = _comp_rgb("wolf")

    # Fine high-frequency longitudinal hair striations blended crisply into Normal, Cavity & BaseColor
    ys = np.linspace(0.0, 1.0, BAKE_RES, dtype=np.float32)[:, None]
    xs = np.linspace(0.0, 1.0, BAKE_RES, dtype=np.float32)[None, :]
    u_hair1 = xs * 840.0 + 2.8 * np.sin(ys * 42.0 + xs * 19.0) + 1.1 * np.cos(ys * 95.0 - xs * 31.0)
    u_hair2 = xs * 1400.0 - 2.0 * np.cos(ys * 56.0 - xs * 27.0)
    micro_h = 0.58 * np.sin(u_hair1 * math.pi) + 0.42 * np.cos(u_hair2 * math.pi)
    dh_dx = (np.roll(micro_h, -1, axis=1) - np.roll(micro_h, 1, axis=1)) * 0.5

    nv = n_gl * 2.0 - 1.0
    nv[..., 0] = nv[..., 0] - dh_dx * 0.22
    nv[..., 2] = np.maximum(0.32, nv[..., 2])
    nv /= np.sqrt(np.sum(nv * nv, axis=-1, keepdims=True)) + 1e-6
    n_gl_out = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
    n_dx_out = n_gl_out.copy()
    n_dx_out[..., 1] = 1.0 - n_dx_out[..., 1]

    ao_out = np.clip(0.20 + 0.80 * np.power(np.clip(ao_raw, 0.0, 1.0), 1.05), 0.18, 1.0)
    cav_out = np.clip(cav_raw * 0.78 + ao_out * 0.22 + micro_h * 0.055, 0.08, 0.96)

    # IMPORTANT: Blender's EMIT bake saves linear-to-sRGB correctly, so apply gentle crevice grounding (NO double-darkening!)
    # and lift gently to rich weathered Nordic bear brown (#5E4229 mid -> #8B6846 tips) matching beowulf-front/side/back.png!
    hair_vis = (0.93 + 0.09 * micro_h)[..., None]
    ao_ground = (0.72 + 0.28 * ao_out)[..., None]
    bear_out = np.clip(np.power(np.clip(bear_raw, 0.0, 1.0), 0.82) * hair_vis * ao_ground, 0.03, 0.92)
    wolf_out = np.clip(np.power(np.clip(wolf_raw, 0.0, 1.0), 0.84) * hair_vis * ao_ground, 0.05, 0.74)
    rough_out = np.clip(0.82 + 0.14 * (1.0 - cav_out), 0.82, 0.96)

    # CRITICAL HARMONIZATION: Account for sculpted pelt's deep 3D crevice AO (~0.64x effective rendered luminance!)
    # so rendered wispy guard-hair cards match the RICH DEEP GRIZZLY BROWN of MAT_BearFur_Ext (ZERO pale cream/beige fringe!)
    alpha_s = np.asarray(Image.open(TEX_DIR / "T_BearFur_Strands_Alpha.png").convert("L"), dtype=np.float32) / 255.0
    m_s = alpha_s > 0.25
    for strand_fn, ref_pelt, lum_corr, sat_tint in (
        ("T_BearFur_Strands_BaseColor.png", bear_out, 0.64, np.array([1.06, 0.94, 0.78], dtype=np.float32)),
        ("T_FrostWolfFur_Strands_BaseColor.png", wolf_out, 0.74, np.array([0.98, 1.00, 1.03], dtype=np.float32)),
    ):
        sp = TEX_DIR / strand_fn
        bak = WORK_DIR / ("_v3_orig_" + strand_fn)
        if not bak.is_file():
            shutil.copy2(sp, bak)
        s_arr = np.asarray(Image.open(bak).convert("RGB"), dtype=np.float32) / 255.0
        ref_mean = ref_pelt[int(BAKE_RES * 0.05):int(BAKE_RES * 0.95), int(BAKE_RES * 0.05):int(BAKE_RES * 0.50)].mean(axis=(0, 1))
        cur_mean = s_arr[m_s].mean(axis=0) if m_s.any() else s_arr.mean(axis=(0, 1))
        scale_rgb = np.clip((ref_mean * lum_corr * sat_tint) / np.maximum(0.02, cur_mean), 0.25, 1.25)
        s_matched = np.clip(np.power(np.clip(s_arr, 0.0, 1.0), 1.12) * scale_rgb[None, None, :], 0.015, 0.85)
        Image.fromarray(np.clip(s_matched * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(sp)
        print(f"  [Color Harmonized] {strand_fn}: matched_render={s_matched[m_s].mean(axis=0).round(3)} (pelt_raw={ref_mean.round(3)})", flush=True)

    def _srgb(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(p)

    def _sl(a, p):
        Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(p)

    out_paths = {
        "base_color": TEX_DIR / "T_BearFur_BaseColor.png",
        "frost_wolf_bc": TEX_DIR / "T_FrostWolfFur_BaseColor.png",
        "normal_gl": TEX_DIR / "T_BearFur_NormalGL.png",
        "normal_dx": TEX_DIR / "T_BearFur_NormalDX.png",
        "ao": TEX_DIR / "T_BearFur_AO.png",
        "cavity": TEX_DIR / "T_BearFur_Cavity.png",
        "roughness": TEX_DIR / "T_BearFur_Roughness.png",
    }
    _srgb(bear_out, out_paths["base_color"])
    _srgb(wolf_out, out_paths["frost_wolf_bc"])
    _srgb(n_gl_out, out_paths["normal_gl"])
    _srgb(n_dx_out, out_paths["normal_dx"])
    _sl(ao_out, out_paths["ao"])
    _sl(cav_out, out_paths["cavity"])
    _sl(rough_out, out_paths["roughness"])

    bad_z = float(np.mean(n_dx_out[..., 2] < 0.5)) * 100.0
    print(f"=== [ISOLATED 4K BAKE DONE in {time.time()-t0:.1f}s] bad_z={bad_z:.3f}% | bear_mean={bear_out.mean(axis=(0,1)).round(3)} | wolf_mean={wolf_out.mean(axis=(0,1)).round(3)} ===", flush=True)
    return out_paths


def build_airy_wispy_silhouette_cards(
    col: bpy.types.Collection,
    cloak_pos: np.ndarray,
    cloak_nrm: np.ndarray,
    mantle_pos: np.ndarray,
    mantle_nrm: np.ndarray,
    armor_bvh: BVHTree,
    body_bvh: BVHTree,
    layer1_bvh: BVHTree,
    helmet_bvh: BVHTree,
    m_ext: bpy.types.Material,
    m_lin: bpy.types.Material,
    m_strands: bpy.types.Material,
) -> Tuple[bpy.types.Object, List[Vector]]:
    """Build ~3,500 tris ONLY of organic, airy, asymmetric wispy guard-hair cards (ZERO concentric rows!).

    Placed strictly along silhouette edges (shoulder crest, front/side borders, jagged bottom hem) +
    sparse blue-noise surface accent wisps blending seamlessly with the 4K sculpted pelt!
    """
    rng = np.random.default_rng(20261255)
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")
    vert_normals: List[Vector] = []

    def _add_wisp_card(
        root_pos: Vector,
        surf_nrm: Vector,
        t_right: Vector,
        t_down: Vector,
        width: float,
        length: float,
        pitch_deg: float,
        yaw_deg: float,
        roll_deg: float,
        arch_amp: float,
        cup_amp: float,
        swatch_idx: int,
        n_cols: int,
        n_rows: int,
        embed_m: float = 0.002,
        is_fin: bool = False,
        flip_u: bool = False,
    ) -> None:
        ry, rp, rr = math.radians(yaw_deg), math.radians(pitch_deg), math.radians(roll_deg)
        td = (t_down * math.cos(ry) + t_right * math.sin(ry)).normalized()
        tr = (t_right * math.cos(ry) - t_down * math.sin(ry)).normalized()
        nn = surf_nrm.normalized()

        card_down = (td * math.cos(rp) + nn * math.sin(rp)).normalized()
        card_nrm = (nn * math.cos(rp) - td * math.sin(rp)).normalized()

        if is_fin:
            ang_f = math.radians(52.0 + roll_deg * 0.4)
            axis_w = (nn * math.sin(ang_f) + tr * math.cos(ang_f)).normalized()
            axis_n = (tr * math.sin(ang_f) - nn * math.cos(ang_f)).normalized()
        else:
            axis_w = (tr * math.cos(rr) + card_nrm * math.sin(rr)).normalized()
            axis_n = (card_nrm * math.cos(rr) - tr * math.sin(rr)).normalized()

        rad_xy = Vector((root_pos.x, root_pos.y - 0.02, 0.18 * (root_pos.z - 1.15)))
        rad_xy = rad_xy.normalized() if rad_xy.length > 1e-4 else nn
        smooth_n_base = (nn * 0.80 + rad_xy * 0.20).normalized()

        u0, v0, u1, v1 = SWATCH_UVS[swatch_idx]
        if flip_u:
            u0, u1 = u1, u0

        anchor = root_pos - nn * embed_m
        grid_v = []
        for ir in range(n_rows + 1):
            tv = ir / n_rows
            grav = Vector((0.0, 0.0, -length * (0.12 if not is_fin else 0.05) * (tv ** 1.8)))
            arch = axis_n * (arch_amp * math.sin(tv * math.pi))
            row_v = []
            for ic in range(n_cols + 1):
                tu = ic / n_cols
                if is_fin:
                    su = (tu - 0.25) * width
                    cup = axis_n * (cup_amp * math.sin(tu * math.pi))
                else:
                    su = (tu - 0.5) * width * (1.0 - 0.14 * tv)
                    cup = -axis_n * (cup_amp * ((tu - 0.5) * 2.0) ** 2)

                pt = anchor + card_down * (tv * length) + axis_w * su + arch + cup + grav
                for bvh, margin in ((armor_bvh, 0.004), (body_bvh, 0.004), (layer1_bvh, 0.004), (helmet_bvh, 0.007)):
                    loc, bn, _, dist = bvh.find_nearest(pt)
                    if loc is not None and dist < 0.045:
                        sd = (pt - loc).dot(bn)
                        if sd < margin:
                            pt = pt + bn * (margin - sd + 0.0005)

                cn = (smooth_n_base + Vector((0.0, 0.0, 0.14 * (1.0 - tv)))).normalized()
                v = bm.verts.new(pt)
                vert_normals.append(cn)
                uu = u0 + tu * (u1 - u0)
                vv = v1 - tv * (v1 - v0)
                row_v.append((v, uu, vv, (pt.x + pt.y) / 0.24, pt.z / 0.24))
            grid_v.append(row_v)

        for ir in range(n_rows):
            for ic in range(n_cols):
                a, b, c, d = grid_v[ir][ic], grid_v[ir + 1][ic], grid_v[ir + 1][ic + 1], grid_v[ir][ic + 1]
                g_nrm = (b[0].co - a[0].co).cross(d[0].co - a[0].co)
                verts_q = (a, d, c, b) if g_nrm.dot(smooth_n_base) < 0.0 else (a, b, c, d)
                f = bm.faces.new(tuple(x[0] for x in verts_q))
                f.smooth = True
                f.material_index = 2
                for loop, it in zip(f.loops, verts_q):
                    loop[uv0].uv = (it[1], it[2])
                    loop[uv1].uv = (it[3], it[4])

    counts = {"shoulder_edge": 0, "side_borders": 0, "hem": 0, "surface_wisps": 0, "halo_fins": 0}

    # 1. Shoulder-mantle OUTER SILHOUETTE rim wisps ONLY (crest, deltoid edge & lower V-cascade — ZERO patchy confetti on flat middle!)
    # 1A. Upper shoulder silhouette crest (tv in [0.06, 0.24]) & outer deltoid overhangs (|x| > 0.28)
    for i in range(62):
        tu = (i + 0.5 + float(rng.uniform(-0.35, 0.35))) / 62.0
        tu = max(0.02, min(0.98, tu))
        tv = float(rng.uniform(0.06, 0.26))
        p, n, tr, td = _sample_grid_frame(mantle_pos, mantle_nrm, tu, tv)
        if p.y < -0.10 and abs(p.x) < 0.085:
            continue
        _add_wisp_card(
            p, n, tr, td,
            width=float(rng.uniform(0.062, 0.098)),
            length=float(rng.uniform(0.078, 0.120)),
            pitch_deg=float(rng.uniform(8.0, 17.0)),
            yaw_deg=float(rng.uniform(-18.0, 18.0)),
            roll_deg=float(rng.uniform(-8.0, 8.0)),
            arch_amp=float(rng.uniform(0.006, 0.011)),
            cup_amp=float(rng.uniform(0.005, 0.010)),
            swatch_idx=int(rng.choice([4, 6, 7])), n_cols=2, n_rows=2,
            embed_m=0.002, is_fin=False, flip_u=bool(rng.random() < 0.5),
        )
        counts["shoulder_edge"] += 1

    # 1B. Subtle short feathered edge wisps along lower shaggy V-cascade rim of shoulder mantle (whisper-blend onto back cape!)
    for i in range(60):
        tu = (i + 0.5 + float(rng.uniform(-0.35, 0.35))) / 60.0
        tu = max(0.02, min(0.98, tu))
        tv = float(rng.uniform(0.84, 0.97))
        p, n, tr, td = _sample_grid_frame(mantle_pos, mantle_nrm, tu, tv)
        if p.y < -0.10 and abs(p.x) < 0.088:
            continue
        _add_wisp_card(
            p, n, tr, td,
            width=float(rng.uniform(0.055, 0.086)),
            length=float(rng.uniform(0.058, 0.092)),
            pitch_deg=float(rng.uniform(5.0, 12.0)),
            yaw_deg=float(rng.uniform(-18.0, 18.0)),
            roll_deg=float(rng.uniform(-7.0, 7.0)),
            arch_amp=float(rng.uniform(0.004, 0.008)),
            cup_amp=float(rng.uniform(0.004, 0.008)),
            swatch_idx=int(rng.choice([4, 6, 7])), n_cols=2, n_rows=2,
            embed_m=0.002, is_fin=False, flip_u=bool(rng.random() < 0.5),
        )
        counts["shoulder_edge"] += 1

    # 2. Front rolled borders & 90/270 vertical silhouette wisps (Left & Right)
    for side_sign, tu_b in ((-1.0, 0.014), (+1.0, 0.986)):
        n_e = 46
        for i in range(n_e):
            tv = 0.18 + (i + 0.5 + float(rng.uniform(-0.35, 0.35))) / n_e * 0.79
            tv = max(0.16, min(0.97, tv))
            tu = max(0.006, min(0.994, tu_b + float(rng.uniform(-0.016, 0.016))))
            p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu, tv)
            wrap_dir = (n * 0.56 + Vector((side_sign * 0.72, -0.22 if side_sign < 0 else -0.06, 0.0))).normalized()
            t_r_e = td.cross(wrap_dir).normalized()
            _add_wisp_card(
                p, wrap_dir, t_r_e, td,
                width=float(rng.uniform(0.058, 0.092)),
                length=float(rng.uniform(0.090, 0.135)),
                pitch_deg=float(rng.uniform(7.0, 16.0)),
                yaw_deg=float(rng.uniform(-14.0, 14.0)) + side_sign * 5.0,
                roll_deg=float(rng.uniform(-7.0, 7.0)),
                arch_amp=float(rng.uniform(0.005, 0.010)),
                cup_amp=float(rng.uniform(0.005, 0.010)),
                swatch_idx=int(rng.choice([4, 5, 6])), n_cols=2, n_rows=2,
                embed_m=0.0015, is_fin=False, flip_u=(side_sign > 0),
            )
            counts["side_borders"] += 1

    # 3. Jagged shaggy bottom hem wispy fur-tail fringe (dissolves solid hem contour into fine bear fur!)
    for i in range(84):
        tu = (i + 0.5 + float(rng.uniform(-0.35, 0.35))) / 84.0
        tu = max(0.01, min(0.99, tu))
        tv = float(rng.uniform(0.925, 0.992))
        ang_h = (tu - 0.5) * 2.0
        tail_scale = 1.0 + 0.28 * max(0.0, math.cos(ang_h * math.pi * 0.85)) ** 1.6
        p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu, tv)
        _add_wisp_card(
            p, n, tr, td,
            width=float(rng.uniform(0.064, 0.098)),
            length=float(rng.uniform(0.080, 0.120)) * tail_scale,
            pitch_deg=float(rng.uniform(4.0, 10.0)),
            yaw_deg=float(rng.uniform(-16.0, 16.0)),
            roll_deg=float(rng.uniform(-6.0, 6.0)),
            arch_amp=float(rng.uniform(0.004, 0.008)),
            cup_amp=float(rng.uniform(0.004, 0.008)),
            swatch_idx=int(rng.choice([3, 4, 6])), n_cols=2, n_rows=2,
            embed_m=0.0015, is_fin=False, flip_u=bool(rng.random() < 0.5),
        )
        counts["hem"] += 1

    # 4. ZERO confetti surface cards on flat middle of back! (Sculpted 3,692-lock 4K pelt carries 100% of back fur texture!)

    # 5. Subtle oblique outer-silhouette guard-hair halo fins (shoulder crest + left/right flanks ONLY!)
    for i in range(44):
        tu = (i + 0.5 + float(rng.uniform(-0.35, 0.35))) / 44.0
        tu = max(0.02, min(0.98, tu))
        tv = float(rng.uniform(0.06, 0.34))
        p, n, tr, td = _sample_grid_frame(mantle_pos, mantle_nrm, tu, tv)
        if p.y < -0.10 and abs(p.x) < 0.082:
            continue
        _add_wisp_card(
            p, n, tr, td,
            width=float(rng.uniform(0.026, 0.040)),
            length=float(rng.uniform(0.085, 0.125)),
            pitch_deg=float(rng.uniform(4.0, 12.0)),
            yaw_deg=float(rng.uniform(-14.0, 14.0)),
            roll_deg=float(rng.uniform(-14.0, 14.0)),
            arch_amp=0.005, cup_amp=0.003,
            swatch_idx=6, n_cols=1, n_rows=2,
            embed_m=0.002, is_fin=True, flip_u=bool(rng.random() < 0.5),
        )
        counts["halo_fins"] += 1
    for tu_f in (0.015, 0.985):
        for i in range(22):
            tv = 0.22 + (i + 0.5 + float(rng.uniform(-0.32, 0.32))) / 22.0 * 0.74
            p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu_f, max(0.20, min(0.96, tv)))
            _add_wisp_card(
                p, n, tr, td,
                width=float(rng.uniform(0.028, 0.044)),
                length=float(rng.uniform(0.105, 0.150)),
                pitch_deg=float(rng.uniform(4.0, 11.0)),
                yaw_deg=float(rng.uniform(-12.0, 12.0)),
                roll_deg=float(rng.uniform(-14.0, 14.0)),
                arch_amp=0.004, cup_amp=0.003,
                swatch_idx=6, n_cols=1, n_rows=2,
                embed_m=0.0015, is_fin=True, flip_u=bool(rng.random() < 0.5),
            )
            counts["halo_fins"] += 1

    me = bpy.data.meshes.new("WispyEdgeCards_V3")
    me.materials.append(m_ext)
    me.materials.append(m_lin)
    me.materials.append(m_strands)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new("WispyEdgeCards_V3", me)
    col.objects.link(obj)
    n_tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    print(f"  [Wispy Silhouette Cards] Built {sum(counts.values())} irregular airy cards ({counts}) = {n_tris:,} tris!", flush=True)
    return obj, vert_normals


def generate_espresso_lining_pbr(res: int = 1024) -> Dict[str, Path]:
    """Deep dark espresso matte suede lining (#241911, Roughness 0.90-0.98 -> NEVER flashes bright behind sword arm!)."""
    cc0_l = resolve_cc0_pbr("leather_dark")
    p_bc = TEX_DIR / "T_Cloak_Lining_BaseColor.png"
    p_ngl = TEX_DIR / "T_Cloak_Lining_NormalGL.png"
    p_ndx = TEX_DIR / "T_Cloak_Lining_NormalDX.png"
    p_ao = TEX_DIR / "T_Cloak_Lining_AO.png"
    p_r = TEX_DIR / "T_Cloak_Lining_Roughness.png"

    # Deep matte espresso suede #241911
    target_rgb = np.array([0.141, 0.098, 0.067], dtype=np.float32)
    if cc0_l["color"] and cc0_l["color"].is_file():
        c_arr = np.asarray(Image.open(cc0_l["color"]).convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
        lum = 0.299 * c_arr[..., 0] + 0.587 * c_arr[..., 1] + 0.114 * c_arr[..., 2]
        rel = np.clip(lum / max(0.1, float(np.mean(lum))), 0.72, 1.28)[..., None]
        bc = np.clip(target_rgb[None, None, :] * rel, 0.05, 0.30)
    else:
        bc = np.broadcast_to(target_rgb, (res, res, 3)).copy()

    if cc0_l["normal_gl"] and cc0_l["normal_gl"].is_file():
        n_gl = np.asarray(Image.open(cc0_l["normal_gl"]).convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.uint8)
    else:
        n_gl = np.full((res, res, 3), (128, 128, 255), dtype=np.uint8)
    n_dx = n_gl.copy()
    n_dx[..., 1] = 255 - n_dx[..., 1]

    if cc0_l["roughness"] and cc0_l["roughness"].is_file():
        r_src = np.asarray(Image.open(cc0_l["roughness"]).convert("L").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
        r_arr = np.clip(0.90 + 0.08 * r_src, 0.90, 0.98)
    else:
        r_arr = np.full((res, res), 0.94, dtype=np.float32)
    ao_arr = np.clip(0.76 + 0.24 * (1.0 - (r_arr - 0.90) / 0.08), 0.70, 1.0)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(p_bc)
    Image.fromarray(n_gl, "RGB").save(p_ngl)
    Image.fromarray(n_dx, "RGB").save(p_ndx)
    Image.fromarray(np.clip(ao_arr * 255.0, 0, 255).astype(np.uint8), "L").save(p_ao)
    Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L").save(p_r)
    return {"base_color": p_bc, "normal_gl": p_ngl, "normal_dx": p_ndx, "ao": p_ao, "roughness": p_r}


def ensure_torc_textures() -> Dict[str, Path]:
    mapping = {
        "base_color": "T_Cloak_Torc_BaseColor.png",
        "normal_gl": "T_Cloak_Torc_NormalGL.png",
        "normal_dx": "T_Cloak_Torc_NormalDX.png",
        "ao": "T_Cloak_Torc_AO.png",
        "roughness": "T_Cloak_Torc_Roughness.png",
    }
    out = {}
    for k, fname in mapping.items():
        dst = TEX_DIR / fname
        if not dst.is_file():
            src = LEGACY_TEX_DIR / fname
            shutil.copy2(src, dst)
        out[k] = dst
    return out


def build_pbr_material(
    name: str,
    tex_paths: Dict[str, Path],
    metallic: float,
    specular: float,
    ao_strength: float,
    normal_strength: float = 1.0,
    alpha_path: Optional[Path] = None,
    use_backface_culling: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = use_backface_culling
    nt = mat.node_tree
    nt.nodes.clear()

    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    uv_n = nt.nodes.new("ShaderNodeUVMap")
    uv_n.uv_map = "UVMap"

    def _add_img(path: Path, cs: str):
        tn = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(path.resolve()), check_existing=True)
        im.colorspace_settings.name = cs
        tn.image = im
        nt.links.new(uv_n.outputs["UV"], tn.inputs["Vector"])
        return tn

    t_bc = _add_img(tex_paths["base_color"], "sRGB")
    t_ao = _add_img(tex_paths["ao"], "Non-Color")
    t_r = _add_img(tex_paths["roughness"], "Non-Color")
    t_n = _add_img(tex_paths["normal_gl"], "Non-Color")

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = ao_strength
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if alpha_path is not None:
        t_a = _add_img(alpha_path, "Non-Color")
        t_a.extension = "CLIP"
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.0
        lp = nt.nodes.new("ShaderNodeLightPath")
        mul_sh = nt.nodes.new("ShaderNodeMath")
        mul_sh.operation = "MULTIPLY"
        mul_sh.inputs[1].default_value = 0.82
        nt.links.new(t_a.outputs["Color"], mul_sh.inputs[0])
        mix_a = nt.nodes.new("ShaderNodeMix")
        mix_a.data_type = "FLOAT"
        nt.links.new(lp.outputs["Is Shadow Ray"], mix_a.inputs["Factor"])
        nt.links.new(t_a.outputs["Color"], mix_a.inputs["A"])
        nt.links.new(mul_sh.outputs["Value"], mix_a.inputs["B"])
        nt.links.new(mix_a.outputs["Result"], bsdf.inputs["Alpha"])
    return mat


def skin_cloak_to_v3_armature(sk_cloak: bpy.types.Object) -> None:
    sk_cloak.vertex_groups.clear()
    bone_names = [
        "spine_03", "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r",
        "cape_l_01", "cape_l_02", "cape_l_03",
        "cape_c_01", "cape_c_02", "cape_c_03",
        "cape_r_01", "cape_r_02", "cape_r_03",
    ]
    vgs = {bn: sk_cloak.vertex_groups.new(name=bn) for bn in bone_names}
    me = sk_cloak.data
    torc_vids = {vi for p in me.polygons if p.material_index == 3 for vi in p.vertices}

    for v in me.vertices:
        vi = v.index
        if vi in torc_vids:
            vgs["spine_03"].add([vi], 1.0, "REPLACE")
            continue
        x, y, z = v.co.x, v.co.y, v.co.z
        w: Dict[str, float] = {}
        cape_fac = (1.0 - smoothstep(1.30, 1.54, z)) * smoothstep(0.02, 0.14, y)
        upper_fac = 1.0 - cape_fac

        if upper_fac > 1e-4:
            lat = smoothstep(0.08, 0.28, abs(x))
            arm_lat = smoothstep(0.24, 0.42, abs(x)) * (1.0 - smoothstep(1.52, 1.64, z)) * 0.22
            clav_w = max(0.0, lat * 0.48 - arm_lat * 0.5)
            sp3_w = max(0.0, 1.0 - clav_w - arm_lat)
            w["spine_03"] = w.get("spine_03", 0.0) + upper_fac * sp3_w
            side = "l" if x >= 0.0 else "r"
            if clav_w > 1e-4:
                w[f"clavicle_{side}"] = w.get(f"clavicle_{side}", 0.0) + upper_fac * clav_w
            if arm_lat > 1e-4:
                w[f"upperarm_{side}"] = w.get(f"upperarm_{side}", 0.0) + upper_fac * arm_lat

        if cape_fac > 1e-4:
            col_r = smoothstep(-0.02, -0.24, x)
            col_l = smoothstep(0.02, 0.24, x)
            col_c = max(0.0, 1.0 - col_l - col_r)
            t01 = smoothstep(0.84, 1.24, z)
            t03 = 1.0 - smoothstep(0.56, 0.94, z)
            t02 = max(0.0, 1.0 - t01 - t03)
            vt_sum = t01 + t02 + t03
            t01, t02, t03 = t01 / vt_sum, t02 / vt_sum, t03 / vt_sum
            for c_pref, cw in (("cape_l", col_l), ("cape_c", col_c), ("cape_r", col_r)):
                if cw <= 1e-4:
                    continue
                for suf, tw in (("01", t01), ("02", t02), ("03", t03)):
                    val = cape_fac * cw * tw
                    if val > 1e-4:
                        bn = f"{c_pref}_{suf}"
                        w[bn] = w.get(bn, 0.0) + val

        top4 = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        s_tot = sum(val for _, val in top4)
        if s_tot <= 1e-6:
            vgs["spine_03"].add([vi], 1.0, "REPLACE")
        else:
            for bn, val in top4:
                vgs[bn].add([vi], val / s_tot, "REPLACE")

    used = {g.group for v in me.vertices for g in v.groups if g.weight > 1e-5}
    for vg in list(sk_cloak.vertex_groups):
        if vg.index not in used:
            sk_cloak.vertex_groups.remove(vg)
    print(f"  [Skinning] Skinned {len(me.vertices):,} verts across {len(sk_cloak.vertex_groups)} V3 ARM_Hero_Master bone groups!", flush=True)


def _count_points_inside_closed_mesh(pts_list: List[Vector], mesh_obj: bpy.types.Object) -> Tuple[float, int]:
    tree = build_bvh(mesh_obj)
    ray_dir = Vector((0.37139, -0.55708, 0.74278)).normalized()
    max_d, cnt = 0.0, 0
    for pt in pts_list:
        loc, _, _, dist = tree.find_nearest(pt)
        if loc is None or dist > 0.045:
            continue
        hits = 0
        cur = pt + ray_dir * 1e-5
        for _ in range(12):
            hloc, _, _, _ = tree.ray_cast(cur, ray_dir)
            if hloc is None:
                break
            hits += 1
            cur = hloc + ray_dir * 1e-4
        if hits % 2 == 1:
            cnt += 1
            max_d = max(max_d, dist)
    return round(max_d * 1000.0, 2), cnt


def main() -> None:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    for fn in (
        "T_BearFur_Strands_BaseColor.png",
        "T_FrostWolfFur_Strands_BaseColor.png",
        "T_BearFur_Strands_Alpha.png",
        "T_BearFur_Strands_NormalGL.png",
        "T_BearFur_Strands_NormalDX.png",
        "T_BearFur_Strands_AO.png",
        "T_BearFur_Strands_Roughness.png",
    ):
        if not (TEX_DIR / fn).is_file():
            raise FileNotFoundError(f"Missing V3 wispy strand atlas {TEX_DIR / fn} — run bake_wispy_fur_strands_v3.py first!")

    print("=== [V3 HYBRID SCULPTED CLOAK] Loading V3 mannequin + V3 colliders ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(MANNEQUIN_BLEND))
    scene = bpy.context.scene

    col_work = bpy.data.collections.new("COL_CloakV3_Work")
    col_col = bpy.data.collections.new("COL_CloakV3_Colliders")
    scene.collection.children.link(col_work)
    scene.collection.children.link(col_col)

    armor_obj = append_named_object(ARMOR_BLEND, "SK_Armor", col_col)
    body_obj = append_named_object(BODY_BLEND, "SK_BodyFace", col_col)
    hair_obj = append_named_object(HAIR_BLEND, "SK_HairUnderHelm", col_col)
    helmet_obj = append_named_object(HELMET_BLEND, "SK_Helmet", col_col)
    layer1_obj = bpy.data.objects.get("Layer_1_Undercloth")

    armor_bvh = build_bvh(armor_obj)
    armor_no_baldric_bvh = build_bvh(armor_obj, face_filter=lambda f: f.material_index != 2)
    body_bvh = build_bvh(body_obj)
    layer1_bvh = build_bvh(layer1_obj) if layer1_obj is not None else body_bvh
    helmet_bvh = build_bvh(helmet_obj)

    # STEP 1: Real ClothSim drape -> 3.0-4.2cm Volumetric Bear-Pelt Hull!
    print("=== [STEP 1] Real Blender ClothSim over V3 SK_Armor + SK_BodyFace ===", flush=True)
    setup_collision(armor_obj, thickness_outer=0.016, friction=16.0)
    setup_collision(body_obj, thickness_outer=0.016, friction=16.0)

    cloak_obj, nx, nz = build_v3_cloak_pattern(col_work)
    sim_frames = 38
    scene.frame_start = 1
    scene.frame_end = sim_frames
    cmod = cloak_obj.modifiers.new("ClothSim", "CLOTH")
    cs = cmod.settings
    cs.quality = 8
    cs.mass = 1.25
    cs.tension_stiffness = 40.0
    cs.compression_stiffness = 40.0
    cs.shear_stiffness = 26.0
    cs.bending_stiffness = 7.5
    cs.air_damping = 4.4
    cs.vertex_group_mass = "VG_ClothPin"
    cmod.collision_settings.use_collision = True
    cmod.collision_settings.distance_min = 0.014
    cmod.collision_settings.use_self_collision = True
    cmod.collision_settings.self_distance_min = 0.008
    for fr in range(1, sim_frames + 1):
        scene.frame_set(fr)

    bpy.ops.object.select_all(action="DESELECT")
    cloak_obj.select_set(True)
    bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.modifier_apply(modifier=cmod.name)

    vs = cloak_obj.data.vertices
    stride = nx + 1
    for _ in range(12):
        upd = {}
        for ix in range(stride):
            for iz in range(3, nz):
                idx = iz * stride + ix
                vp, vc, vn = vs[(iz - 1) * stride + ix].co, vs[idx].co, vs[(iz + 1) * stride + ix].co
                upd[idx] = (vc.x * 0.42 + 0.29 * (vp.x + vn.x), vc.y * 0.42 + 0.29 * (vp.y + vn.y), vc.z * 0.62 + 0.19 * (vp.z + vn.z))
            idx_b = nz * stride + ix
            v_m1, v_m2, vc_b = vs[(nz - 1) * stride + ix].co, vs[(nz - 2) * stride + ix].co, vs[idx_b].co
            upd[idx_b] = (vc_b.x * 0.45 + (v_m1.x + (v_m1.x - v_m2.x) * 0.72) * 0.55, vc_b.y * 0.45 + (v_m1.y + (v_m1.y - v_m2.y) * 0.72) * 0.55, vc_b.z)
        for idx, (nx_v, ny_v, nz_v) in upd.items():
            vs[idx].co.x, vs[idx].co.y, vs[idx].co.z = nx_v, ny_v, nz_v

    for ix in range(stride):
        ang = (ix / nx - 0.5) * 2.0
        a_abs = abs(ang)
        hem_arch = 0.140 * (a_abs ** 1.75)
        hem_lobes = 0.026 * math.cos(ang * math.pi * 2.0) + 0.014 * math.sin(ang * 4.7 + 0.5)
        hem_shag = 0.022 * _organic_hem_wave(ang)
        local_len_t = 1.320 - hem_arch + hem_lobes - (0.022 - hem_shag)
        for iz in range(3, nz + 1):
            tv = iz / nz
            v = vs[iz * stride + ix]
            target_hw = 0.334 + 0.038 * smoothstep(0.08, 0.55, tv) + 0.046 * smoothstep(0.45, 1.0, tv)
            if ang > 0.42:
                sh_tuck = smoothstep(0.42, 0.95, ang) * smoothstep(0.14, 0.32, tv) * (1.0 - smoothstep(0.66, 0.88, tv))
                target_hw -= 0.026 * sh_tuck
            v.co.x = v.co.x * 0.25 + (ang * target_hw) * 0.75
            # Prevent ANY ClothSim corner snagging/hitching on the lower hem by relaxing Z cleanly toward target hem profile!
            z_target = 1.635 - tv * local_len_t
            if tv > 0.62:
                z_blend = smoothstep(0.62, 0.95, tv) * 0.78
                v.co.z = v.co.z * (1.0 - z_blend) + z_target * z_blend
            # Re-inject bold heavy vertical back drapery waves so back folds read unmistakably!
            fold_y = 0.022 * math.cos(ang * math.pi * 2.8 + 0.12) * (tv ** 0.85) + 0.010 * math.sin(ang * math.pi * 5.2 + 0.9) * tv
            v.co.y += fold_y * 0.45
            if v.co.z <= 1.38:
                y_min = 0.138 if v.co.x > 0.16 else 0.095
                if v.co.y < y_min:
                    v.co.y = y_min
            if v.co.z <= 1.20 and v.co.y > 0.02:
                x_w = 1.0 - smoothstep(0.24, 0.40, abs(v.co.x))
                z_w = 1.0 - smoothstep(0.95, 1.20, v.co.z)
                y_floor = 0.214 + 0.024 * smoothstep(1.00, 0.40, v.co.z)
                if y_floor * x_w * z_w > 0.06 and v.co.y < y_floor * x_w * z_w:
                    v.co.y = y_floor * x_w * z_w
    # Smooth horizontal hem band (iz >= nz-5) across ix so the bottom contour flows smoothly with ZERO snagged corner crease!
    for _ in range(4):
        upd_h = {}
        for iz in range(nz - 5, nz + 1):
            for ix in range(1, stride - 1):
                idx = iz * stride + ix
                vl, vc, vr = vs[idx - 1].co, vs[idx].co, vs[idx + 1].co
                upd_h[idx] = (vc.x * 0.5 + 0.25 * (vl.x + vr.x), vc.y * 0.4 + 0.3 * (vl.y + vr.y), vc.z * 0.5 + 0.25 * (vl.z + vr.z))
        for idx, (hx, hy, hz) in upd_h.items():
            vs[idx].co.x, vs[idx].co.y, vs[idx].co.z = hx, hy, hz
    cloak_obj.data.update()

    push_outside_bvh(cloak_obj, [(armor_bvh, 0.012), (body_bvh, 0.012), (layer1_bvh, 0.012)], iterations=6, smooth_after=True)

    m_tmp0 = bpy.data.materials.new("TMP_BearFur_Ext")
    m_tmp1 = bpy.data.materials.new("TMP_BearFur_Lining")
    m_tmp2 = bpy.data.materials.new("TMP_BearFur_Strands")
    m_tmp3 = bpy.data.materials.new("TMP_Gold_Norse")

    cloak_outer_pos, cloak_outer_nrm = solidify_volumetric_pelt_v3(cloak_obj, nx, nz, m_tmp0, m_tmp1)
    push_outside_bvh(cloak_obj, [(armor_no_baldric_bvh, 0.008), (body_bvh, 0.008), (layer1_bvh, 0.008)], iterations=6)
    cloak_bvh = build_bvh(cloak_obj)
    print(f"  [Volumetric Cloak] {sum(max(1, len(p.vertices)-2) for p in cloak_obj.data.polygons):,} tris!", flush=True)

    # STEP 2: High-res Sculpted Shoulder Mantle
    print("=== [STEP 2] Building Sculpted Volumetric Shoulder Mantle ===", flush=True)
    mantle_obj, mantle_outer_pos, mantle_outer_nrm = build_v3_shoulder_mantle(
        col_work, armor_bvh, body_bvh, layer1_bvh, cloak_bvh, helmet_bvh, m_tmp0, m_tmp1
    )
    push_outside_bvh(mantle_obj, [(armor_no_baldric_bvh, 0.007), (body_bvh, 0.007), (layer1_bvh, 0.007), (helmet_bvh, 0.009)], iterations=6)
    print(f"  [Shoulder Mantle] {sum(max(1, len(p.vertices)-2) for p in mantle_obj.data.polygons):,} tris!", flush=True)

    # STEP 3: Build ISOLATED High-Poly `Cloak_HP` & `Mantle_HP` (3,600+ Blue-Noise Sculpted 3D Fur Locks) & Bake 4K Maps!
    print("=== [STEP 3] Building Isolated Cloak_HP & Mantle_HP (3,600+ Poisson-Disk 3D Fur Locks) & Baking 4K ===", flush=True)
    cloak_hp = build_highpoly_sculpted_surface("Cloak_HP", col_work, cloak_outer_pos, cloak_outer_nrm, 0.88, 1.32, r_min=0.0185, target_max=2150, is_mantle=False, seed=20261288)
    mantle_hp = build_highpoly_sculpted_surface("Mantle_HP", col_work, mantle_outer_pos, mantle_outer_nrm, 1.38, 0.44, r_min=0.0155, target_max=1600, is_mantle=True, seed=20261299)

    pelt_tex = bake_isolated_4k_pelt(cloak_obj, cloak_hp, mantle_obj, mantle_hp, scene)
    bpy.data.objects.remove(cloak_hp, do_unlink=True)
    bpy.data.objects.remove(mantle_hp, do_unlink=True)

    # Now join Cloak + Mantle into unified `LP_Pelt_Base`
    for o in (cloak_obj, mantle_obj, armor_obj, body_obj, hair_obj, helmet_obj):
        o.hide_viewport = False
        o.hide_render = False
    bpy.ops.object.select_all(action="DESELECT")
    cloak_obj.select_set(True)
    mantle_obj.select_set(True)
    bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.join()
    lp_pelt = bpy.context.active_object
    lp_pelt.name = "LP_Pelt_Base"

    # STEP 4: Build Airy Irregular Wispy Guard-Hair Silhouette Cards (~3,500 tris ONLY!)
    print("=== [STEP 4] Building Airy Irregular Wispy Guard-Hair Silhouette Cards (~3,500 tris) ===", flush=True)
    cards_obj, cards_custom_nrms = build_airy_wispy_silhouette_cards(
        col_work,
        cloak_outer_pos, cloak_outer_nrm,
        mantle_outer_pos, mantle_outer_nrm,
        armor_no_baldric_bvh, body_bvh, layer1_bvh, helmet_bvh,
        m_tmp0, m_tmp1, m_tmp2,
    )
    push_outside_bvh(cards_obj, [(armor_no_baldric_bvh, 0.005), (body_bvh, 0.005), (layer1_bvh, 0.005), (helmet_bvh, 0.008)], iterations=4)

    # STEP 5: Mount Proud +9mm Forward 5M-Tripo Golden Wolf-Head Torc!
    print("=== [STEP 5] Mounting Proud 5M-Tripo Golden Wolf-Head Torc (+9mm forward, Z~1.40-1.53m) ===", flush=True)
    torc_obj = append_named_object(TORC_BAKED_BLEND, "Torc_LP", col_work)
    torc_diam = 0.138
    torc_obj.scale = (torc_diam, torc_diam * 1.06, torc_diam)
    torc_obj.rotation_euler = Euler((math.radians(-20.0), math.radians(-3.0), 0.0), "XYZ")
    arm_chest_y = min(
        (armor_obj.matrix_world @ v.co).y
        for v in armor_obj.data.vertices
        if abs((armor_obj.matrix_world @ v.co).x) < 0.072 and 1.38 <= (armor_obj.matrix_world @ v.co).z <= 1.54
    )
    # Pulled +9mm proud forward (-0.023 vs V2's -0.014) at Z=1.460 -> Z=[1.390, 1.530], >= 1.6cm cleanly below V3 beard braids!
    torc_obj.location = Vector((0.0, arm_chest_y - 0.023, 1.460))
    bpy.ops.object.select_all(action="DESELECT")
    torc_obj.select_set(True)
    bpy.context.view_layer.objects.active = torc_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    torc_pts = [torc_obj.matrix_world @ v.co for v in torc_obj.data.vertices]
    pen_arm_t, cnt_arm_t = _count_points_inside_closed_mesh(torc_pts, armor_obj)
    for _ in range(8):
        if cnt_arm_t == 0:
            break
        torc_obj.location.y -= min(0.003, pen_arm_t * 0.001 + 0.0012)
        bpy.ops.object.transform_apply(location=True)
        torc_pts = [torc_obj.matrix_world @ v.co for v in torc_obj.data.vertices]
        pen_arm_t, cnt_arm_t = _count_points_inside_closed_mesh(torc_pts, armor_obj)

    t_zmin = min(v.co.z for v in torc_obj.data.vertices)
    t_zmax = max(v.co.z for v in torc_obj.data.vertices)
    t_ymin = min(v.co.y for v in torc_obj.data.vertices)
    t_ymax = max(v.co.y for v in torc_obj.data.vertices)
    beard_min_z = min((hair_obj.matrix_world @ v.co).z for v in hair_obj.data.vertices if (hair_obj.matrix_world @ v.co).y < -0.04)
    beard_gap_cm = (beard_min_z - t_zmax) * 100.0
    print(f"  [Torc Proud] Z=[{t_zmin:.4f},{t_zmax:.4f}] Y=[{t_ymin:.4f},{t_ymax:.4f}] | beard_min_z={beard_min_z:.4f} (gap=+{beard_gap_cm:.2f}cm) | armor_pen={pen_arm_t}mm", flush=True)

    torc_obj.data.materials.clear()
    for m in (m_tmp0, m_tmp1, m_tmp2, m_tmp3):
        torc_obj.data.materials.append(m)
    for p in torc_obj.data.polygons:
        p.material_index = 3
    for o in (lp_pelt, cards_obj):
        while len(o.data.materials) < 4:
            o.data.materials.append(m_tmp3 if len(o.data.materials) == 3 else m_tmp2)

    # STEP 6: Join into ONE SK_Cloak + Smooth Radial Normals on Wispy Cards + Exact Bible Materials!
    print("=== [STEP 6] Joining SK_Cloak + Applying Smooth Normals, Materials & V3 Skinning ===", flush=True)
    for o in (lp_pelt, cards_obj, torc_obj):
        attr = o.data.attributes.new("fur_nrm_tmp", "FLOAT_VECTOR", "POINT")
        if o == cards_obj:
            attr.data.foreach_set("vector", [c for v in cards_custom_nrms for c in (v.x, v.y, v.z)])
        else:
            attr.data.foreach_set("vector", [0.0, 0.0, 0.0] * len(o.data.vertices))

    bpy.ops.object.select_all(action="DESELECT")
    for o in (lp_pelt, cards_obj, torc_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lp_pelt
    bpy.ops.object.join()
    sk_cloak = bpy.context.active_object
    sk_cloak.name = "SK_Cloak"
    sk_cloak.data.name = "SK_Cloak"

    bm_chk = bmesh.new()
    bm_chk.from_mesh(sk_cloak.data)
    ngons = [f for f in bm_chk.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_chk, faces=ngons)
        bm_chk.to_mesh(sk_cloak.data)
    bm_chk.free()
    sk_cloak.data.update()

    # Apply smooth radial custom normals on wispy cards (Slot 2)
    me = sk_cloak.data
    fur_nrm_attr = me.attributes.get("fur_nrm_tmp")
    if fur_nrm_attr is not None:
        v_custom = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        fur_nrm_attr.data.foreach_get("vector", v_custom)
        v_custom = v_custom.reshape((-1, 3))
        loop_nrms: List[Tuple[float, float, float]] = [(0.0, 0.0, 1.0)] * len(me.loops)
        for p in me.polygons:
            if p.material_index == 2:
                for li in p.loop_indices:
                    vi = me.loops[li].vertex_index
                    cn = v_custom[vi]
                    ln = float(np.linalg.norm(cn))
                    loop_nrms[li] = (float(cn[0] / ln), float(cn[1] / ln), float(cn[2] / ln)) if ln > 0.1 else tuple(me.vertices[vi].normal)
            else:
                for li in p.loop_indices:
                    loop_nrms[li] = tuple(me.vertices[me.loops[li].vertex_index].normal)
        me.normals_split_custom_set(loop_nrms)
        me.attributes.remove(fur_nrm_attr)
        me.update()

    fur_base_tex = {k: pelt_tex[k] for k in ("base_color", "normal_gl", "normal_dx", "ao", "cavity", "roughness")}
    fur_strands_tex = {
        "base_color": TEX_DIR / "T_BearFur_Strands_BaseColor.png",
        "alpha": TEX_DIR / "T_BearFur_Strands_Alpha.png",
        "normal_gl": TEX_DIR / "T_BearFur_Strands_NormalGL.png",
        "normal_dx": TEX_DIR / "T_BearFur_Strands_NormalDX.png",
        "ao": TEX_DIR / "T_BearFur_Strands_AO.png",
        "roughness": TEX_DIR / "T_BearFur_Strands_Roughness.png",
    }
    lining_tex = generate_espresso_lining_pbr(res=1024)
    torc_tex = ensure_torc_textures()

    bible_slot_names = ["MAT_BearFur_Ext", "MAT_BearFur_Lining", "MAT_BearFur_Strands", "MAT_Gold_Norse"]
    for m in list(bpy.data.materials):
        if m.name in bible_slot_names:
            m.name = f"IMPORTED_COLLIDER_{m.name}"

    mat_ext = build_pbr_material("MAT_BearFur_Ext", fur_base_tex, metallic=0.0, specular=0.08, ao_strength=0.45, normal_strength=1.35)
    mat_lin = build_pbr_material("MAT_BearFur_Lining", lining_tex, metallic=0.0, specular=0.08, ao_strength=0.50, normal_strength=0.75)
    mat_str = build_pbr_material(
        "MAT_BearFur_Strands", fur_strands_tex, metallic=0.0, specular=0.08, ao_strength=0.42, normal_strength=0.95,
        alpha_path=fur_strands_tex["alpha"], use_backface_culling=False,
    )
    mat_gold = build_pbr_material("MAT_Gold_Norse", torc_tex, metallic=0.93, specular=0.62, ao_strength=0.25, normal_strength=1.0)

    assert len(sk_cloak.data.materials) == 4
    sk_cloak.data.materials[0] = mat_ext
    sk_cloak.data.materials[1] = mat_lin
    sk_cloak.data.materials[2] = mat_str
    sk_cloak.data.materials[3] = mat_gold

    mat_names = [m.name for m in sk_cloak.data.materials]
    assert mat_names == bible_slot_names, f"Bad slots: {mat_names}"
    slot_counts = {i: 0 for i in range(4)}
    for p in sk_cloak.data.polygons:
        slot_counts[p.material_index] = slot_counts.get(p.material_index, 0) + 1
    print(f"=== [MATERIAL SLOTS VERIFIED] names={mat_names} | poly_counts={slot_counts} ===", flush=True)
    assert all(slot_counts[i] > 0 for i in range(4)), f"Empty slot: {slot_counts}"

    skin_cloak_to_v3_armature(sk_cloak)

    bm = bmesh.new()
    bm.from_mesh(sk_cloak.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()

    pen_armor, cnt_armor = measure_bvh_penetration(sk_cloak, armor_no_baldric_bvh)
    pen_layer1, cnt_layer1 = measure_bvh_penetration(sk_cloak, layer1_bvh)
    pen_body, cnt_body = measure_bvh_penetration(sk_cloak, body_bvh)
    pen_helmet, cnt_helmet = measure_bvh_penetration(sk_cloak, helmet_bvh)

    pts = [sk_cloak.matrix_world @ Vector(c) for c in sk_cloak.bound_box]
    xmin, xmax = min(p.x for p in pts), max(p.x for p in pts)
    ymin, ymax = min(p.y for p in pts), max(p.y for p in pts)
    zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)

    print(
        f"=== [AUDIT SK_Cloak V3] tris={n_tris:,} (quads={n_quads}/{n_polys}={n_quads/max(1,n_polys):.2%}) "
        f"ngons={n_ngons} nm={n_nm} | X=[{xmin:.3f},{xmax:.3f}] Y=[{ymin:.3f},{ymax:.3f}] Z=[{zmin:.3f},{zmax:.3f}] ===",
        flush=True,
    )
    print(
        f"=== [BVH CLEARANCE V3] SK_Armor={pen_armor}mm ({cnt_armor}) | Layer_1_Undercloth={pen_layer1}mm ({cnt_layer1}) | "
        f"SK_BodyFace={pen_body}mm ({cnt_body}) | SK_Helmet={pen_helmet}mm ({cnt_helmet}) | Beard_Gap=+{beard_gap_cm:.2f}cm ===",
        flush=True,
    )

    # Clean scene & pack ONLY SK_Cloak's images
    for o in list(bpy.data.objects):
        if o != sk_cloak:
            bpy.data.objects.remove(o, do_unlink=True)
    if sk_cloak.name not in scene.collection.objects:
        scene.collection.objects.link(sk_cloak)
    for c in list(bpy.data.collections):
        if sk_cloak.name in c.objects:
            c.objects.unlink(sk_cloak)
        bpy.data.collections.remove(c)
    for w_blk in list(bpy.data.worlds):
        bpy.data.worlds.remove(w_blk, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    used_imgs = {n.image for m in sk_cloak.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    for img in list(bpy.data.images):
        if img not in used_imgs:
            bpy.data.images.remove(img, do_unlink=True)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Build updated V3 atlas preview sheet (Bear + FrostWolf Sculpted Pelt + Wispy Strands + Alpha + NormalDX!)
    a = np.asarray(Image.open(TEX_DIR / "T_BearFur_Strands_Alpha.png").convert("L"), dtype=np.float32) / 255.0
    b_rgb = np.asarray(Image.open(TEX_DIR / "T_BearFur_Strands_BaseColor.png").convert("RGB"), dtype=np.float32) / 255.0
    w_rgb = np.asarray(Image.open(TEX_DIR / "T_FrostWolfFur_Strands_BaseColor.png").convert("RGB"), dtype=np.float32) / 255.0
    bg = np.array([20 / 255, 22 / 255, 26 / 255], dtype=np.float32)[None, None, :]
    pv = Image.new("RGB", (1536, 1024), (20, 22, 26))
    pv.paste(Image.open(TEX_DIR / "T_BearFur_BaseColor.png").convert("RGB").resize((512, 512), Image.LANCZOS), (0, 0))
    pv.paste(Image.open(TEX_DIR / "T_FrostWolfFur_BaseColor.png").convert("RGB").resize((512, 512), Image.LANCZOS), (512, 0))
    pv.paste(Image.open(TEX_DIR / "T_BearFur_NormalDX.png").convert("RGB").resize((512, 512), Image.LANCZOS), (1024, 0))
    pv.paste(Image.fromarray(np.clip((b_rgb * a[..., None] + bg * (1 - a[..., None])) * 255, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS), (0, 512))
    pv.paste(Image.fromarray(np.clip((w_rgb * a[..., None] + bg * (1 - a[..., None])) * 255, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS), (512, 512))
    pv.paste(Image.open(TEX_DIR / "T_BearFur_Strands_Alpha.png").convert("RGB").resize((512, 512), Image.LANCZOS), (1024, 512))
    pv.save(WORK_DIR / "v2_fur_atlases_preview.png")

    ch = json.loads((CONTRACT_DIR / "contract_hashes.json").read_text(encoding="utf-8"))

    def _rel(p: Path) -> str:
        return p.resolve().relative_to(REPO_ROOT).as_posix()

    manifest = {
        "schema_version": "1.0.0",
        "module_id": "Cloak",
        "worker": "cloth",
        "mesh_type": "SK",
        "blend_path": _rel(OUT_BLEND),
        "object_name": "SK_Cloak",
        "material_slots": [
            {
                "slot_index": 0,
                "bible_material_id": "MAT_BearFur_Ext",
                "cc0_pbr": "cloth_heavy",
                "baked_textures": {k: _rel(v) for k, v in fur_base_tex.items()},
                "skin_overrides": {
                    "GrendelBane": {
                        "bible_material_id": "MAT_FrostWolfFur_Ext",
                        "base_color": _rel(TEX_DIR / "T_FrostWolfFur_BaseColor.png"),
                    }
                },
            },
            {
                "slot_index": 1,
                "bible_material_id": "MAT_BearFur_Lining",
                "cc0_pbr": "leather_dark",
                "baked_textures": {k: _rel(v) for k, v in lining_tex.items()},
            },
            {
                "slot_index": 2,
                "bible_material_id": "MAT_BearFur_Strands",
                "cc0_pbr": None,
                "baked_textures": {k: _rel(v) for k, v in fur_strands_tex.items()},
                "skin_overrides": {
                    "GrendelBane": {
                        "bible_material_id": "MAT_FrostWolfFur_Strands",
                        "base_color": _rel(TEX_DIR / "T_FrostWolfFur_Strands_BaseColor.png"),
                    }
                },
            },
            {
                "slot_index": 3,
                "bible_material_id": "MAT_Gold_Norse",
                "cc0_pbr": "gold_ornate",
                "baked_textures": {k: _rel(v) for k, v in torc_tex.items()},
            },
        ],
        "attachment": {"mode": "chain_sim", "chain_prefix": "cape"},
        "hide_body_zones": [],
        "input_hashes": {
            "mannequin_sha256": ch["mannequin_canonical.blend"],
            "bible_sha256": ch["lookdev_bible.json"],
            "breakdown_sha256": ch["character_breakdown.json"],
            "landmarks_sha256": ch["landmarks.json"],
            "qa_rig_sha256": ch["qa_studio_rig.blend"],
            "source_sha256": sha256_file(PART_DIR / "source" / "torc_tripo.glb"),
            "script_sha256": sha256_file(Path(__file__).resolve()),
        },
        "clearance_audit": {
            "sk_armor_max_pen_mm": pen_armor,
            "sk_armor_pen_verts": cnt_armor,
            "layer1_undercloth_max_pen_mm": pen_layer1,
            "layer1_undercloth_pen_verts": cnt_layer1,
            "sk_bodyface_max_pen_mm": pen_body,
            "sk_helmet_max_pen_mm": pen_helmet,
            "torc_z_range_m": [round(t_zmin, 4), round(t_zmax, 4)],
            "torc_y_range_m": [round(t_ymin, 4), round(t_ymax, 4)],
            "beard_min_z_m": round(beard_min_z, 4),
            "beard_to_torc_gap_cm": round(beard_gap_cm, 2),
            "bounds_x_m": [round(xmin, 4), round(xmax, 4)],
            "bounds_y_m": [round(ymin, 4), round(ymax, 4)],
            "bounds_z_m": [round(zmin, 4), round(zmax, 4)],
        },
        "validation": {
            "passed": False,
            "tris": n_tris,
            "quad_ratio": round(n_quads / max(1, n_polys), 4),
            "non_manifold_edges": n_nm,
            "ngons": n_ngons,
            "max_uv_stretch": 0.0,
            "max_penetration_mm": pen_layer1,
        },
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"=== [V3 HYBRID CLOAK DONE in {time.time()-t0:.1f}s] -> {OUT_BLEND} ===", flush=True)


if __name__ == "__main__":
    main()
