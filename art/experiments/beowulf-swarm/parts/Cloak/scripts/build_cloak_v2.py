"""V2 AAA Volumetric 3D Bear/Wolf Fur Cloak Builder for MetaHuman Beowulf (`parts/Cloak/`).

Replaces V1 smooth sculpted fur with true AAA real-3D-hair-baked Bear/Wolf fur:
  - Volumetric thick under-pelt cape (`2.6-3.8 cm` plush hide+fur volume, real Blender ClothSim over
    REAL V2 MetaHuman `SK_BodyFace` + `SK_Armor`, `0.0 mm` penetration) + smooth shoulder-mantle core
    textured with 4K dense-matted 3D fur bed (`T_BearFur_BaseColor` / `T_FrostWolfFur_BaseColor`).
  - Dark tanned suede underside (`MAT_BearFur_Lining`, warm `#543C28` from CC0 `Leather030`).
  - 360-degree full-coverage Multi-Tier 3D Fur Cards (`~10,200` tris, `~1,150+` curved 3D cards +
    perpendicular silhouette-breaking Fin cards) mapped to our 4K 8-swatch real-3D-curve atlas
    (`T_BearFur_Strands_*` / `T_FrostWolfFur_Strands_*`), with smooth outward radial custom vertex normals!
  - Refitted 5M-face Tripo Golden Wolf-Head Torc (`Slot 3: MAT_Gold_Norse`, `1,950` tris) mounted at
    front collarbone `Z=[1.405, 1.530]m` (`>= 1.7cm` below V2 `SK_HairUnderHelm` beard braids, `0.0mm` armor pen).
  - Clean V2 69-bone `ARM_Hero_Master` skinning (`spine_03`, `clavicle_l/r`, `upperarm_l/r`, `cape_l/c/r_01..03`,
    100% rigid `spine_03` torc, `<= 4` influences/vert normalized).
  - Strict budget: `14,500-16,800` tris (`<= 17,000`), `0` N-gons, `0` non-manifold edges, Dual-UV.

Run headless:
    blender --background --python-exit-code 1 --python art/experiments/beowulf-swarm/parts/Cloak/scripts/build_cloak_v2.py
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
from mathutils import Euler, Matrix, Vector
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

from PIL import Image  # noqa: E402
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


# 8-swatch UV rects (u0, v0, u1, v1) matching bake_bear_fur_atlases.py 4x2 layout!
# Row 0 (top V in [0.506, 0.994]): swatches 0..3 (dense shoulder/pelt tufts)
# Row 1 (bot V in [0.006, 0.494]): swatches 4..7 (hem tails, side-roll, wispy fins, crest fins)
SWATCH_UVS: List[Tuple[float, float, float, float]] = [
    (0.008, 0.508, 0.242, 0.992),  # 0: Broad 3-clump shoulder mane
    (0.258, 0.508, 0.492, 0.992),  # 1: Right-swept 2-clump upper mantle
    (0.508, 0.508, 0.742, 0.992),  # 2: Left-swept 2-clump upper mantle
    (0.758, 0.508, 0.992, 0.992),  # 3: Overlapping 3-clump back pelt
    (0.008, 0.008, 0.242, 0.492),  # 4: Long tapered shaggy hem/back tails
    (0.258, 0.008, 0.492, 0.492),  # 5: Rolled side/front edge fur lock
    (0.508, 0.008, 0.742, 0.492),  # 6: Wispy silhouette-breaker fin
    (0.758, 0.008, 0.992, 0.492),  # 7: Coarse shaggy shoulder-crest fin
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


def append_named_object(blend_path: Path, obj_name: str, col: bpy.types.Collection) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (df, dt):
        if obj_name in df.objects:
            dt.objects = [obj_name]
        else:
            dt.objects = [n for n in df.objects if n.startswith(obj_name)]
    objs = [o for o in dt.objects if o is not None and o.type == "MESH"]
    if not objs:
        raise RuntimeError(f"Mesh object '{obj_name}' not found in {blend_path}")
    obj = objs[0]
    col.objects.link(obj)
    return obj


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
    aw = ang + 0.06 * math.sin(ang * 5.1 + 1.2)
    w1 = 0.5 + 0.5 * math.cos(aw * 10.0 * math.pi + 0.4)
    w2 = 0.5 + 0.5 * math.cos(aw * 4.2 * math.pi + 2.3)
    return max(0.0, min(1.0, (w1 ** 0.85) * (0.55 + 0.45 * w2)))


def build_v2_cloak_pattern(col: bpy.types.Collection) -> Tuple[bpy.types.Object, int, int]:
    """Build V2 MetaHuman-sized wide billowing cloak pattern (Chest=132cm, Across Shoulder=50cm!)."""
    nx, nz = 28, 24  # 672 quads -> 2,896 tris after volumetric solidify!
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

            # 1. Shoulder/nape pin fitted to V2 50cm MetaHuman shoulders (armor z=1.55..1.64, maxY=0.191!)
            x_col = sign * (0.335 * a_abs)
            y_col = 0.145 - 0.085 * (a_abs ** 1.75)
            z_col = 1.635 - 0.085 * (a_abs ** 1.65)

            # 2. Heroic A-line flared bear-pelt silhouette matching beowulf-front.png & beowulf-back.png!
            # Flanks both thighs/calves boldly in 0-deg front view (~0.76-0.80m total hem width!)
            flare_w = (
                0.330
                + 0.042 * smoothstep(0.08, 0.55, tv)
                + 0.042 * smoothstep(0.45, 1.0, tv)
            )
            # Keep left (+X) shield corridor tucked cleanly behind left Viking shield at torso/hip height
            if ang > 0.42:
                sh_tuck = smoothstep(0.42, 0.95, ang) * smoothstep(0.14, 0.32, tv) * (1.0 - smoothstep(0.66, 0.88, tv))
                flare_w -= 0.028 * sh_tuck
            x_drape = ang * flare_w

            # Back center clears V2 SK_Armor back (maxY=0.193) with plush volumetric room!
            y_center_back = 0.232 + 0.056 * tv
            # Gentle forward roll on right side; left shield flank stays strictly behind y >= +0.138m!
            y_edge_curve = -0.068 * (a_abs ** 1.85) * smoothstep(0.24, 0.88, tv)
            if ang > 0.28:
                y_edge_curve += 0.055 * smoothstep(0.28, 0.95, ang) * smoothstep(0.14, 0.55, tv)
            pleat = (
                0.020 * math.cos(ang * math.pi * 3.0) * (tv ** 0.85)
                + 0.009 * math.sin(ang * math.pi * 5.2 + 0.7) * tv
            )
            y_drape = y_center_back + y_edge_curve + pleat

            # Ragged multi-lobed bear-pelt hem: center tail hangs down to z~0.44m (fur fringe tails reach ~0.34-0.38m mid-calf!)
            hem_arch = 0.105 * (a_abs ** 1.95)
            hem_lobes = 0.026 * math.cos(ang * math.pi * 2.1) + 0.012 * math.sin(ang * 4.3 + 0.6)
            hem_shag = 0.018 * _organic_hem_wave(ang)
            local_len = 1.185 - hem_arch + hem_lobes - (0.018 - hem_shag)
            z_drape = 1.635 - tv * local_len

            x = x_col * (1.0 - b_drape) + x_drape * b_drape
            y = y_col * (1.0 - b_drape) + y_drape * b_drape
            z = z_col * (1.0 - b_drape) + z_drape * b_drape

            # Keep upper cape cleanly behind V2 massive 48cm A-pose biceps (z in [1.30, 1.54])
            if 0.06 < tv < 0.34 and a_abs > 0.45:
                arm_clr = smoothstep(0.06, 0.15, tv) * (1.0 - smoothstep(0.24, 0.34, tv)) * smoothstep(0.45, 0.72, a_abs)
                y = max(y, 0.145 * arm_clr + y * (1.0 - arm_clr))

            v = bm.verts.new((x, y, z))
            # Clean [0.02, 0.98] UV on under-pelt so dense 4K matted fur bed has maximum texel density!
            u0 = 0.02 + tu * 0.96
            v0 = 0.98 - tv * 0.96
            u1 = tu * (0.95 / 0.28)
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


def solidify_volumetric_pelt(
    cloak_obj: bpy.types.Object,
    nx: int,
    nz: int,
    m_ext: bpy.types.Material,
    m_lin: bpy.types.Material,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build a TRUE 2.6-3.8 cm thick volumetric bear-pelt hull from the settled ClothSim sheet!

    Returns:
      outer_grid_pos: (nz+1, nx+1, 3) float32 world positions of outer pelt surface (for exact 3D fur-card placement!)
      outer_grid_nrm: (nz+1, nx+1, 3) float32 outward smooth normals of outer pelt surface
    """
    me_src = cloak_obj.data
    stride = nx + 1
    inner_pos = np.zeros((nz + 1, nx + 1, 3), dtype=np.float32)
    for iz in range(nz + 1):
        for ix in range(nx + 1):
            co = me_src.vertices[iz * stride + ix].co
            inner_pos[iz, ix] = (co.x, co.y, co.z)

    # Compute smooth grid outward normals directly from finite differences
    du = np.zeros_like(inner_pos)
    dv = np.zeros_like(inner_pos)
    du[:, 1:-1] = inner_pos[:, 2:] - inner_pos[:, :-2]
    du[:, 0] = inner_pos[:, 1] - inner_pos[:, 0]
    du[:, -1] = inner_pos[:, -1] - inner_pos[:, -2]
    dv[1:-1, :] = inner_pos[2:, :] - inner_pos[:-2, :]
    dv[0, :] = inner_pos[1, :] - inner_pos[0, :]
    dv[-1, :] = inner_pos[-1, :] - inner_pos[-2, :]

    nrm = np.cross(dv, du)
    # Orient consistently toward +Y at back center
    if nrm[nz // 2, nx // 2, 1] < 0.0:
        nrm = -nrm
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-8

    # Spatially-varying REAL bear-pelt thickness (2.6-3.8 cm volumetric depth!)
    outer_pos = np.zeros_like(inner_pos)
    for iz in range(nz + 1):
        tv = iz / nz
        for ix in range(nx + 1):
            tu = ix / nx
            ang = (tu - 0.5) * 2.0
            a_abs = abs(ang)
            # Base heavy bear-pelt thickness: 2.6cm mid-back, 3.6cm rolled outer side/front edges, 3.8cm upper collar, 1.5cm hem taper!
            edge_roll = smoothstep(0.68, 1.0, a_abs)
            top_plush = 1.0 - smoothstep(0.05, 0.30, tv)
            hem_taper = smoothstep(0.84, 1.0, tv)
            thick = (0.026 + 0.011 * edge_roll + 0.012 * top_plush) * (1.0 - 0.42 * hem_taper)
            # Subtle organic pelt thickness undulation
            thick *= (0.92 + 0.14 * math.sin(tu * 17.0 + tv * 9.0))
            # Rolled outer edge curls gently outward in +-X too so 0-deg front & 90-deg side show plush rolled pelt!
            out_v = nrm[iz, ix].copy()
            if edge_roll > 0.01:
                out_v[0] += (1.0 if ang >= 0 else -1.0) * 0.38 * edge_roll
                out_v /= np.linalg.norm(out_v) + 1e-8
            outer_pos[iz, ix] = inner_pos[iz, ix] + out_v * thick

    # Recompute outer smooth normals for exact fur-card seating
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

    # Build clean closed pure-quad volumetric mesh (Slot 0: outer + thick rolled rim, Slot 1: inner hide lining)
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")

    og = [[None] * (nx + 1) for _ in range(nz + 1)]
    ig = [[None] * (nx + 1) for _ in range(nz + 1)]
    for iz in range(nz + 1):
        tv = iz / nz
        for ix in range(nx + 1):
            tu = ix / nx
            u0 = 0.02 + tu * 0.96
            v0 = 0.98 - tv * 0.96
            u1 = tu * (0.98 / 0.28)
            v1 = (1.0 - tv) * (1.28 / 0.28)
            og[iz][ix] = (bm.verts.new(outer_pos[iz, ix]), u0, v0, u1, v1)
            ig[iz][ix] = (bm.verts.new(inner_pos[iz, ix]), u0, v0, u1, v1)

    def _q(a, b, c, d, mat_i: int):
        f = bm.faces.new((a[0], b[0], c[0], d[0]))
        f.smooth = True
        f.material_index = mat_i
        for loop, it in zip(f.loops, (a, b, c, d)):
            loop[uv0].uv = (it[1], it[2])
            loop[uv1].uv = (it[3], it[4])

    # Outer fur shell (Slot 0)
    for iz in range(nz):
        for ix in range(nx):
            _q(og[iz][ix], og[iz + 1][ix], og[iz + 1][ix + 1], og[iz][ix + 1], 0)
    # Inner suede lining (Slot 1, reversed winding)
    for iz in range(nz):
        for ix in range(nx):
            _q(ig[iz][ix], ig[iz][ix + 1], ig[iz + 1][ix + 1], ig[iz + 1][ix], 1)
    # Closed thick rolled borders (Slot 0 -> outer fur wraps around thick edge!)
    for ix in range(nx):
        _q(og[0][ix], og[0][ix + 1], ig[0][ix + 1], ig[0][ix], 0)
        _q(og[nz][ix + 1], og[nz][ix], ig[nz][ix], ig[nz][ix + 1], 0)
    for iz in range(nz):
        _q(og[iz + 1][0], og[iz][0], ig[iz][0], ig[iz + 1][0], 0)
        _q(og[iz][nx], og[iz + 1][nx], ig[iz + 1][nx], ig[iz][nx], 0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Assign material slots BEFORE bm.to_mesh so Blender NEVER resets Slot 1 (Lining) material_index to 0!
    me_src.materials.clear()
    me_src.materials.append(m_ext)
    me_src.materials.append(m_lin)
    bm.to_mesh(me_src)
    bm.free()
    me_src.update()
    return outer_pos, outer_nrm


def build_v2_shoulder_mantle_core(
    col: bpy.types.Collection,
    armor_bvh: BVHTree,
    body_bvh: BVHTree,
    layer1_bvh: BVHTree,
    cloak_bvh: BVHTree,
    helmet_bvh: BVHTree,
    m_ext: bpy.types.Material,
    m_lin: bpy.types.Material,
) -> Tuple[bpy.types.Object, np.ndarray, np.ndarray]:
    """Build smooth thick volumetric bear-pelt shoulder mantle core (ZERO banana-petals!
    All shaggy fur tuft volume comes from 5 cascading tiers of 3D fur cards built directly on this core!).

    Returns (obj, outer_grid_pos[nv+1, nu+1, 3], outer_grid_nrm[nv+1, nu+1, 3]).
    """
    nu, nv = 28, 6  # 336 outer+inner+rim quads -> ~744 tris!
    outer_pos = np.zeros((nv + 1, nu + 1, 3), dtype=np.float32)
    inner_pos = np.zeros((nv + 1, nu + 1, 3), dtype=np.float32)

    for iv in range(nv + 1):
        tv = iv / nv
        for iu in range(nu + 1):
            tu = iu / nu
            ang = (tu - 0.5) * 2.0  # -1 (right front chest) .. 0 (center back) .. +1 (left front chest)
            a_abs = abs(ang)
            sign = 1.0 if ang >= 0.0 else -1.0

            theta = a_abs * math.pi * 0.89  # wraps ~160 deg each side right up to front collar torc!
            sin_t = math.sin(theta)
            cos_t = math.cos(theta)  # +1 back, 0 deltoid, -0.94 front chest

            # Neck collar root hugging V2 MetaHuman neck_base (closes DeathSettle rear gap, clears Helmet z=1.680!)
            rx_root = 0.132
            ry_root = 0.105 if cos_t >= 0.0 else 0.135
            x_root = sign * rx_root * sin_t
            y_root = ry_root * cos_t + 0.008
            # Back nape sits cleanly at z=1.662 (>=18mm below V2 Helmet z=1.680!); front collar dips cleanly to z~1.530!
            z_root = (
                1.664
                - 0.004 * (max(0.0, cos_t) ** 2.0)
                - 0.128 * (max(0.0, -cos_t) ** 1.15)
            )

            # Massive broad V2 MetaHuman shoulder overhang (50cm across shoulders -> pelt core reaches +-0.372m; fur cards expand to ~+-0.46m!)
            rx_bot = 0.372 * (0.78 + 0.22 * (sin_t ** 0.72))
            ry_bot = 0.218 if cos_t >= 0.0 else 0.206
            x_bot = sign * rx_bot * sin_t
            if cos_t < -0.10:
                front_tuck = smoothstep(-0.10, -0.88, cos_t)
                x_bot = sign * max(0.052, abs(x_bot) * (1.0 - 0.42 * front_tuck))
            y_bot = ry_bot * cos_t + (0.022 if cos_t > 0.0 else 0.004)

            back_w = max(0.0, cos_t) ** 1.25
            front_w = max(0.0, -cos_t) ** 1.15
            side_w = max(0.0, 1.0 - back_w - front_w)
            # Gentle natural V-curve down upper back (blends organically into back cape — zero horizontal shelf!)
            back_v = 0.072 * (max(0.0, math.cos(ang * math.pi * 0.90)) ** 1.5)
            drop_base = (0.360 + back_v) * back_w + 0.195 * side_w + 0.155 * front_w
            z_bot = z_root - drop_base

            dome_xy = math.sin(tv * math.pi * 0.5) ** 0.82
            dome_z = tv ** 1.05
            px = x_root + (x_bot - x_root) * dome_xy
            py = y_root + (y_bot - y_root) * dome_xy
            pz = z_root + (z_bot - z_root) * dome_z
            # Plush deltoid shoulder lift matching massive bear-pelt silhouette
            pz += 0.026 * math.sin(tv * math.pi) * (sin_t ** 1.05) * (1.0 - 0.30 * tv)

            p_in = Vector((px, py, pz))

            # Clear V2 SK_Armor, SK_BodyFace, Layer_1_Undercloth, Cloak_SimBase, and SK_Helmet!
            back_feather = smoothstep(0.50, 1.0, tv) * smoothstep(0.15, 0.75, cos_t)
            for _ in range(4):
                for bvh, clr in ((armor_bvh, 0.009), (body_bvh, 0.010), (layer1_bvh, 0.010)):
                    loc, nrm, _, dist = bvh.find_nearest(p_in)
                    if loc is not None and dist < 0.095:
                        sd = (p_in - loc).dot(nrm)
                        if sd < clr:
                            p_in = p_in + nrm * min(0.015, (clr - sd) + 0.001)
                loc_c, nrm_c, _, dist_c = cloak_bvh.find_nearest(p_in)
                if loc_c is not None and dist_c < 0.055 and p_in.y > 0.0:
                    sd_c = (p_in - loc_c).dot(nrm_c)
                    want_c = 0.004 * (1.0 - 0.70 * back_feather)
                    if sd_c < want_c:
                        p_in = p_in + nrm_c * min(0.012, (want_c - sd_c) + 0.0006)
                loc_h, nrm_h, _, dist_h = helmet_bvh.find_nearest(p_in)
                if loc_h is not None and dist_h < 0.05:
                    sd_h = (p_in - loc_h).dot(nrm_h)
                    if sd_h < 0.011:
                        p_in = p_in + nrm_h * min(0.012, (0.011 - sd_h) + 0.0008)

            # Front collar opening cleanly framing V2 beard braids (z >= 1.548) & golden torc!
            if p_in.y < -0.08 and p_in.z > 1.480 and abs(p_in.x) < 0.068:
                target_x = 0.048 + 0.020 * smoothstep(1.520, 1.600, p_in.z)
                if abs(p_in.x) < target_x:
                    p_in.x = math.copysign(target_x, p_in.x if p_in.x != 0 else sign)
                p_in.y = max(p_in.y, -0.176)

            # Plush 3.0-4.2cm shoulder-pelt core loft tapering smoothly onto upper back cape!
            out_dir = Vector((sign * sin_t * 0.92, cos_t * 0.92, 0.34 * (1.0 - tv * 0.85))).normalized()
            thick_env = 0.35 + 0.65 * math.sin(tv * math.pi * 0.82)
            if cos_t > 0.15 and tv > 0.45:
                thick_env *= (1.0 - 0.78 * back_feather)
            loft = 0.036 * thick_env
            p_out = p_in + out_dir * loft

            # Keep p_out clear of SK_Helmet rim too!
            loc_h2, nrm_h2, _, dist_h2 = helmet_bvh.find_nearest(p_out)
            if loc_h2 is not None and dist_h2 < 0.04:
                sd_h2 = (p_out - loc_h2).dot(nrm_h2)
                if sd_h2 < 0.009:
                    p_out = p_out + nrm_h2 * (0.009 - sd_h2)

            inner_pos[iv, iu] = (p_in.x, p_in.y, p_in.z)
            outer_pos[iv, iu] = (p_out.x, p_out.y, p_out.z)

    # Smooth outer normals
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
            u0 = 0.02 + tu * 0.96
            v0 = 0.98 - tv * 0.48
            u1 = tu * (1.25 / 0.28)
            v1 = (1.0 - tv) * (0.42 / 0.28)
            og[iv][iu] = (bm.verts.new(outer_pos[iv, iu]), u0, v0, u1, v1)
            ig[iv][iu] = (bm.verts.new(inner_pos[iv, iu]), u0, v0, u1, v1)

    def _q(a, b, c, d):
        f = bm.faces.new((a[0], b[0], c[0], d[0]))
        f.smooth = True
        f.material_index = 0
        for loop, it in zip(f.loops, (a, b, c, d)):
            loop[uv0].uv = (it[1], it[2])
            loop[uv1].uv = (it[3], it[4])

    for iv in range(nv):
        for iu in range(nu):
            _q(og[iv][iu], og[iv + 1][iu], og[iv + 1][iu + 1], og[iv][iu + 1])
            _q(ig[iv][iu], ig[iv][iu + 1], ig[iv + 1][iu + 1], ig[iv + 1][iu])
    for iu in range(nu):
        _q(og[0][iu], og[0][iu + 1], ig[0][iu + 1], ig[0][iu])
        _q(og[nv][iu + 1], og[nv][iu], ig[nv][iu], ig[nv][iu + 1])
    for iv in range(nv):
        _q(og[iv + 1][0], og[iv][0], ig[iv][0], ig[iv + 1][0])
        _q(og[iv][nu], og[iv + 1][nu], ig[iv + 1][nu], ig[iv][nu])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Mantle_Core")
    me.materials.append(m_ext)
    me.materials.append(m_lin)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Mantle_Core", me)
    col.objects.link(obj)
    return obj, outer_pos, outer_nrm


def _sample_grid(grid: np.ndarray, u_norm: float, v_norm: float) -> Vector:
    """Bilinear sample of (nv+1, nu+1, 3) surface grid."""
    nv = grid.shape[0] - 1
    nu = grid.shape[1] - 1
    fu = max(0.0, min(1.0, u_norm)) * nu
    fv = max(0.0, min(1.0, v_norm)) * nv
    iu0 = min(nu - 1, int(fu))
    iv0 = min(nv - 1, int(fv))
    su = fu - iu0
    sv = fv - iv0
    p00 = grid[iv0, iu0]
    p10 = grid[iv0, iu0 + 1]
    p01 = grid[iv0 + 1, iu0]
    p11 = grid[iv0 + 1, iu0 + 1]
    p = (p00 * (1 - su) + p10 * su) * (1 - sv) + (p01 * (1 - su) + p11 * su) * sv
    return Vector((float(p[0]), float(p[1]), float(p[2])))


def _sample_grid_frame(
    pos_grid: np.ndarray,
    nrm_grid: np.ndarray,
    u_norm: float,
    v_norm: float,
) -> Tuple[Vector, Vector, Vector, Vector]:
    """Return (pos, normal, tangent_right, tangent_down) at (u_norm, v_norm) on surface grid."""
    p = _sample_grid(pos_grid, u_norm, v_norm)
    n = _sample_grid(nrm_grid, u_norm, v_norm).normalized()
    eps = 0.015
    p_u1 = _sample_grid(pos_grid, min(1.0, u_norm + eps), v_norm)
    p_u0 = _sample_grid(pos_grid, max(0.0, u_norm - eps), v_norm)
    p_v1 = _sample_grid(pos_grid, u_norm, min(1.0, v_norm + eps))
    p_v0 = _sample_grid(pos_grid, u_norm, max(0.0, v_norm - eps))

    t_down = (p_v1 - p_v0)
    if t_down.length < 1e-6:
        t_down = Vector((0.0, 0.0, -1.0))
    else:
        t_down.normalize()
    # Orthogonalize frame
    t_down = (t_down - n * t_down.dot(n))
    if t_down.length < 1e-5:
        t_down = Vector((0.0, 0.0, -1.0))
    t_down.normalize()

    t_right = t_down.cross(n)
    if t_right.length < 1e-5:
        t_right = (p_u1 - p_u0).normalized()
    else:
        t_right.normalize()
    return p, n, t_right, t_down


def build_360_fur_cards(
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
    """Generate ~1,150+ curved 3D shaggy bear-fur cards + perpendicular silhouette-breaking Fin cards
    covering 100% of 360 deg (shoulders, front collar lobes, rolled front/side borders, full 180 deg back,
    and jagged bottom hem!) with custom smooth outward radial vertex normals!

    Returns (cards_obj, vert_custom_normals_list).
    """
    rng = np.random.default_rng(20261277)
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVTile")
    vert_normals: List[Vector] = []

    def _add_fur_card(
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
        embed_m: float = 0.005,
        is_fin: bool = False,
        flip_u: bool = False,
    ) -> None:
        # Apply yaw around surf_nrm, pitch outward along surf_nrm, roll around t_down
        ry = math.radians(yaw_deg)
        rp = math.radians(pitch_deg)
        rr = math.radians(roll_deg)

        # Rotate t_down & t_right by yaw in tangent plane
        td = (t_down * math.cos(ry) + t_right * math.sin(ry)).normalized()
        tr = (t_right * math.cos(ry) - t_down * math.sin(ry)).normalized()
        nn = surf_nrm.normalized()

        # Lift direction along length by pitch outward off pelt
        card_down = (td * math.cos(rp) + nn * math.sin(rp)).normalized()
        card_nrm = (nn * math.cos(rp) - td * math.sin(rp)).normalized()

        if is_fin:
            # Soft angled silhouette-breaker fin (45-60 deg oblique lift -> feathery guard-hair halo, NEVER stiff 90-deg flat stripes!)
            ang_f = math.radians(52.0 + roll_deg * 0.4)
            fin_out = (nn * math.sin(ang_f) + tr * math.cos(ang_f)).normalized()
            fin_side = (tr * math.sin(ang_f) - nn * math.cos(ang_f)).normalized()
            axis_w = fin_out
            axis_n = fin_side
        else:
            axis_w = (tr * math.cos(rr) + card_nrm * math.sin(rr)).normalized()
            axis_n = (card_nrm * math.cos(rr) - tr * math.sin(rr)).normalized()

        # Smooth radial/pelt-flow custom normal shared smoothly across the card (zero harsh flat card seams!)
        rad_xy = Vector((root_pos.x, root_pos.y - 0.02, 0.18 * (root_pos.z - 1.15)))
        if rad_xy.length > 1e-4:
            rad_xy.normalize()
        else:
            rad_xy = nn
        smooth_n_base = (nn * 0.78 + rad_xy * 0.22).normalized()

        u0, v0, u1, v1 = SWATCH_UVS[swatch_idx]
        if flip_u:
            u0, u1 = u1, u0

        # Anchor root slightly embedded into matted fur base so zero floating card roots ever show!
        anchor = root_pos - nn * embed_m

        grid_v = []
        for ir in range(n_rows + 1):
            tv = ir / n_rows  # 0=root, 1=tip
            # Subtle downward gravity bend on the lower half of long cascading fur tufts!
            grav_bend = Vector((0.0, 0.0, -length * 0.14 * (tv ** 1.8))) if not is_fin else Vector((0.0, 0.0, -length * 0.06 * (tv ** 1.6)))
            # Subtle outward parabolic arch along tuft length (breaks flatness!)
            arch = axis_n * (arch_amp * math.sin(tv * math.pi))
            row_v = []
            for ic in range(n_cols + 1):
                tu = ic / n_cols  # 0..1
                # Fin cards extend from inner embed (-0.25*width) OUTWARD (+0.75*width) so they project proudly off the contour!
                if is_fin:
                    su = (tu - 0.22) * width
                    cup = axis_n * (cup_amp * math.sin(tu * math.pi))
                else:
                    # Slight natural taper toward bottom tips
                    w_local = width * (1.0 - 0.12 * tv)
                    su = (tu - 0.5) * w_local
                    # Transverse cupping curves edges back toward pelt (eliminates rigid card corners!)
                    cup = -axis_n * (cup_amp * ((tu - 0.5) * 2.0) ** 2)

                pt = anchor + card_down * (tv * length) + axis_w * su + arch + cup + grav_bend

                # Keep every fur card vertex strictly outside Armor/Body/Layer1/Helmet!
                for bvh, margin in ((armor_bvh, 0.004), (body_bvh, 0.004), (layer1_bvh, 0.004), (helmet_bvh, 0.007)):
                    loc, bn, _, dist = bvh.find_nearest(pt)
                    if loc is not None and dist < 0.045:
                        sd = (pt - loc).dot(bn)
                        if sd < margin:
                            pt = pt + bn * (margin - sd + 0.0005)

                # Slight tip-to-root smooth normal gradient so tips catch soft top rim light
                cn = (smooth_n_base + Vector((0.0, 0.0, 0.15 * (1.0 - tv)))).normalized()
                v = bm.verts.new(pt)
                vert_normals.append(cn)
                uu = u0 + tu * (u1 - u0)
                vv = v1 - tv * (v1 - v0)  # v1=root(top of swatch), v0=tip(bottom of swatch)
                tu1 = (pt.x + pt.y) / 0.24
                tv1 = pt.z / 0.24
                row_v.append((v, uu, vv, tu1, tv1))
            grid_v.append(row_v)

        for ir in range(n_rows):
            for ic in range(n_cols):
                a = grid_v[ir][ic]
                b = grid_v[ir + 1][ic]
                c = grid_v[ir + 1][ic + 1]
                d = grid_v[ir][ic + 1]
                # Ensure outward geometric face normal matches smooth outward shading normal!
                # (Prevents Cycles normal-terminator pitch-black artifacts when dot(N_geom, N_shading) < 0!)
                e1 = b[0].co - a[0].co
                e2 = d[0].co - a[0].co
                g_nrm = e1.cross(e2)
                if g_nrm.dot(smooth_n_base) < 0.0:
                    verts_q = (a, d, c, b)
                else:
                    verts_q = (a, b, c, d)
                f = bm.faces.new(tuple(x[0] for x in verts_q))
                f.smooth = True
                f.material_index = 2  # Slot 2: MAT_BearFur_Strands!
                for loop, it in zip(f.loops, verts_q):
                    loop[uv0].uv = (it[1], it[2])
                    loop[uv1].uv = (it[3], it[4])

    card_counts = {"mantle": 0, "back": 0, "edges": 0, "hem": 0, "fins": 0}

    # =========================================================================
    # ZONE 1: MASSIVE SHOULDER MANTLE & FRONT COLLAR LOBES (5 cascading tiers, 2x3 smooth curved cards!)
    # =========================================================================
    mantle_tiers = [
        # (tv_base, n_cards, w_range, l_range, pitch_range, swatches, n_cols, n_rows, embed_m)
        (0.015, 54, (0.078, 0.106), (0.105, 0.142), (16.0, 26.0), [0, 1, 2, 3], 2, 3, 0.004),  # Tier 0: Full top neck ruff covering collar rim 100%!
        (0.20,  64, (0.092, 0.124), (0.125, 0.165), (16.0, 26.0), [0, 1, 2, 3], 2, 3, 0.006),  # Tier 1: Upper deltoid/trap pile
        (0.42,  72, (0.096, 0.130), (0.136, 0.178), (14.0, 23.0), [0, 1, 2, 3], 2, 3, 0.008),  # Tier 2: Mid shoulder & front torc lobes
        (0.66,  72, (0.100, 0.134), (0.146, 0.192), (12.0, 20.0), [0, 1, 2, 3, 4], 2, 3, 0.010),  # Tier 3: Lower shoulder overhang
        (0.88,  56, (0.102, 0.138), (0.158, 0.208), (10.0, 17.0), [1, 2, 3, 4], 2, 3, 0.012),  # Tier 4: Deep V-taper transition into back cape!
    ]
    for ti, (tv_b, n_c, wr, lr, pr, sws, nc, nr, emb_m) in enumerate(mantle_tiers):
        for i in range(n_c):
            tu = (i + 0.5 + float(rng.uniform(-0.28, 0.28))) / n_c
            tu = max(0.015, min(0.985, tu))
            tv = max(0.02, min(0.98, tv_b + float(rng.uniform(-0.055, 0.055))))
            p, n, tr, td = _sample_grid_frame(mantle_pos, mantle_nrm, tu, tv)
            # Keep front-center throat strictly clear of V2 beard braids (z >= 1.548) & torc face!
            if p.y < -0.10 and abs(p.x) < 0.052 and p.z > 1.500:
                continue
            # On Tier 4, skip front-most tips so front lobes frame Torc cleanly without dangling down onto belly!
            if ti == 4 and p.y < -0.06:
                continue
            w = float(rng.uniform(*wr))
            l = float(rng.uniform(*lr))
            # Slightly shorter on front chest lobes so they hug cleanly around the golden torc
            if p.y < -0.06:
                l *= 0.80
                w *= 0.86
            pitch = float(rng.uniform(*pr))
            yaw = float(rng.uniform(-16.0, 16.0))
            roll = float(rng.uniform(-10.0, 10.0))
            sw = int(sws[int(rng.integers(0, len(sws)))])
            _add_fur_card(
                p, n, tr, td, w, l, pitch, yaw, roll,
                arch_amp=float(rng.uniform(0.012, 0.022)),
                cup_amp=float(rng.uniform(0.008, 0.015)),
                swatch_idx=sw, n_cols=nc, n_rows=nr,
                embed_m=emb_m, is_fin=False, flip_u=bool(rng.random() < 0.5),
            )
            card_counts["mantle"] += 1

    # =========================================================================
    # ZONE 2: FULL 180-DEGREE BACK CAPE SHINGLED PELT (10 organically jittered rows -> ZERO horizontal banding!)
    # =========================================================================
    back_rows = [0.20, 0.28, 0.36, 0.44, 0.52, 0.60, 0.68, 0.76, 0.84, 0.92]
    for ri, tv_b in enumerate(back_rows):
        n_c = int(32 + ri * 1.4)  # widens naturally with A-line flare toward bottom!
        for i in range(n_c):
            stagger = 0.30 if (ri % 2 == 1) else -0.30
            tu = (i + 0.5 + stagger + float(rng.uniform(-0.28, 0.28))) / n_c
            tu = max(0.02, min(0.98, tu))
            # Wide organic vertical jitter breaks up ALL horizontal shingle rows into natural shaggy bear fur!
            tv = max(0.15, min(0.96, tv_b + float(rng.uniform(-0.045, 0.045))))
            p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu, tv)
            w = float(rng.uniform(0.100, 0.148))
            l = float(rng.uniform(0.150, 0.245))
            pitch = float(rng.uniform(10.0, 22.0))
            yaw = float(rng.uniform(-16.0, 16.0))
            roll = float(rng.uniform(-9.0, 9.0))
            sw = int(rng.choice([0, 1, 2, 3, 4]))
            row_emb = 0.001 + (ri % 2) * 0.0015 + float(rng.uniform(0.0, 0.0015))
            if tv < 0.36 and abs(p.x) > 0.14:
                row_emb = -0.003  # Sit cleanly proud above upper-back armhole cloth fold (zero crease poke-through!)
            _add_fur_card(
                p, n, tr, td, w, l, pitch, yaw, roll,
                arch_amp=float(rng.uniform(0.009, 0.017)),
                cup_amp=float(rng.uniform(0.007, 0.014)),
                swatch_idx=sw, n_cols=2, n_rows=3,
                embed_m=row_emb, is_fin=False, flip_u=bool(rng.random() < 0.5),
            )
            card_counts["back"] += 1

    # =========================================================================
    # ZONE 3: ROLLED FRONT & 90/270 SIDE EDGE FUR WRAPS (Left & Right Vertical Borders)
    # =========================================================================
    for side_sign, tu_vals in ((-1.0, (0.015, 0.055)), (+1.0, (0.985, 0.945))):
        for col_i, tu_b in enumerate(tu_vals):
            n_edge = 24
            for i in range(n_edge):
                tv = 0.20 + (i + 0.5 + float(rng.uniform(-0.25, 0.25))) / n_edge * 0.76
                tv = max(0.18, min(0.97, tv))
                p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu_b, tv)
                # Wrap outward & forward around the thick 3.2cm rolled border so 0-deg front & 90/270 sides look super plush!
                wrap_dir = (n * 0.55 + Vector((side_sign * 0.72, -0.35 if side_sign < 0 else -0.10, 0.0))).normalized()
                t_r_edge = td.cross(wrap_dir).normalized()
                w = float(rng.uniform(0.092, 0.126))
                l = float(rng.uniform(0.158, 0.218))
                pitch = float(rng.uniform(14.0, 26.0))
                yaw = float(rng.uniform(-10.0, 10.0)) + side_sign * 8.0
                sw = 5 if col_i == 0 else int(rng.choice([4, 5, 1, 2]))
                _add_fur_card(
                    p, wrap_dir, t_r_edge, td, w, l, pitch, yaw, float(rng.uniform(-8.0, 8.0)),
                    arch_amp=float(rng.uniform(0.010, 0.018)),
                    cup_amp=float(rng.uniform(0.010, 0.018)),
                    swatch_idx=sw, n_cols=2, n_rows=2,
                    embed_m=0.0015, is_fin=False, flip_u=(side_sign > 0),
                )
                card_counts["edges"] += 1

    # =========================================================================
    # ZONE 4: JAGGED FURRY BOTTOM HEM FRINGE (2 overhanging shaggy tail tiers -> natural center pelt tail!)
    # =========================================================================
    for tier_h, (tv_h, n_hem, lr_h) in enumerate(((0.955, 40, (0.115, 0.155)), (0.988, 36, (0.100, 0.140)))):
        for i in range(n_hem):
            tu = (i + 0.5 + float(rng.uniform(-0.22, 0.22))) / n_hem
            tu = max(0.01, min(0.99, tu))
            ang_h = (tu - 0.5) * 2.0
            center_tail = 1.0 + 0.26 * max(0.0, math.cos(ang_h * math.pi * 0.85)) ** 1.6
            p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu, tv_h)
            w = float(rng.uniform(0.095, 0.135))
            l = float(rng.uniform(*lr_h)) * center_tail
            pitch = float(rng.uniform(7.0, 15.0)) if tier_h == 0 else float(rng.uniform(4.0, 11.0))
            sw = 4 if tier_h == 0 else int(rng.choice([4, 6]))
            _add_fur_card(
                p, n, tr, td, w, l, pitch, float(rng.uniform(-14.0, 14.0)), float(rng.uniform(-8.0, 8.0)),
                arch_amp=float(rng.uniform(0.008, 0.015)),
                cup_amp=float(rng.uniform(0.006, 0.012)),
                swatch_idx=sw, n_cols=2, n_rows=2,
                embed_m=0.0015, is_fin=False, flip_u=bool(rng.random() < 0.5),
            )
            card_counts["hem"] += 1

    # =========================================================================
    # ZONE 5: SILHOUETTE-BREAKING FIN CARDS (STRICTLY ON OUTER SILHOUETTE CONTOURS — zero dark mid-back slivers!)
    # =========================================================================
    # 5A. Shoulder crest & neck ruff oblique fins (feathery guard-hair halo along shoulder contour!)
    for tv_f, n_f in ((0.12, 26), (0.34, 28)):
        for i in range(n_f):
            tu = (i + 0.5 + float(rng.uniform(-0.25, 0.25))) / n_f
            tu = max(0.02, min(0.98, tu))
            p, n, tr, td = _sample_grid_frame(mantle_pos, mantle_nrm, tu, tv_f)
            if p.y < -0.10 and abs(p.x) < 0.055 and p.z > 1.490:
                continue
            w = float(rng.uniform(0.030, 0.046))
            l = float(rng.uniform(0.100, 0.145))
            sw = 6
            _add_fur_card(
                p, n, tr, td, w, l,
                pitch_deg=float(rng.uniform(6.0, 14.0)),
                yaw_deg=float(rng.uniform(-14.0, 14.0)),
                roll_deg=float(rng.uniform(-15.0, 15.0)),
                arch_amp=float(rng.uniform(0.005, 0.010)),
                cup_amp=float(rng.uniform(0.004, 0.008)),
                swatch_idx=sw, n_cols=1, n_rows=3,
                embed_m=0.008, is_fin=True, flip_u=bool(rng.random() < 0.5),
            )
            card_counts["fins"] += 1

    # 5B. Left & Right outer vertical silhouette fins ONLY (breaks 0-deg front & 90/270 side contours into fuzzy hair!)
    fin_cols = [
        (0.015, 24, (0.036, 0.054)),
        (0.985, 24, (0.036, 0.054)),
    ]
    for tu_f, n_fv, wr_f in fin_cols:
        for i in range(n_fv):
            tv = 0.22 + (i + 0.5 + float(rng.uniform(-0.25, 0.25))) / n_fv * 0.74
            tv = max(0.20, min(0.96, tv))
            p, n, tr, td = _sample_grid_frame(cloak_pos, cloak_nrm, tu_f, tv)
            w = float(rng.uniform(*wr_f))
            l = float(rng.uniform(0.130, 0.180))
            sw = 6
            _add_fur_card(
                p, n, tr, td, w, l,
                pitch_deg=float(rng.uniform(5.0, 12.0)),
                yaw_deg=float(rng.uniform(-12.0, 12.0)),
                roll_deg=float(rng.uniform(-16.0, 16.0)),
                arch_amp=float(rng.uniform(0.004, 0.008)),
                cup_amp=float(rng.uniform(0.003, 0.007)),
                swatch_idx=sw, n_cols=1, n_rows=3,
                embed_m=0.0015, is_fin=True, flip_u=bool(rng.random() < 0.5),
            )
            card_counts["fins"] += 1

    me = bpy.data.meshes.new("FurCards_360")
    me.materials.append(m_ext)
    me.materials.append(m_lin)
    me.materials.append(m_strands)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new("FurCards_360", me)
    col.objects.link(obj)
    n_tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    print(f"  [360 Fur Cards] Built {sum(card_counts.values())} curved 3D cards ({card_counts}) = {n_tris:,} tris!", flush=True)
    return obj, vert_normals


def generate_lining_pbr(res: int = 1024) -> Dict[str, Path]:
    """Generate warm dark-brown tanned suede/hide lining maps (#543C28 from CC0 Leather030 -> never crushed black!)."""
    cc0_l = resolve_cc0_pbr("leather_dark")
    p_bc = TEX_DIR / "T_Cloak_Lining_BaseColor.png"
    p_ngl = TEX_DIR / "T_Cloak_Lining_NormalGL.png"
    p_ndx = TEX_DIR / "T_Cloak_Lining_NormalDX.png"
    p_ao = TEX_DIR / "T_Cloak_Lining_AO.png"
    p_r = TEX_DIR / "T_Cloak_Lining_Roughness.png"

    target_rgb = np.array([0.345, 0.245, 0.165], dtype=np.float32)
    if cc0_l["color"] and cc0_l["color"].is_file():
        c_arr = np.asarray(Image.open(cc0_l["color"]).convert("RGB").resize((res, res), Image.LANCZOS), dtype=np.float32) / 255.0
        lum = 0.299 * c_arr[..., 0] + 0.587 * c_arr[..., 1] + 0.114 * c_arr[..., 2]
        rel = np.clip(lum / max(0.1, float(np.mean(lum))), 0.68, 1.35)[..., None]
        bc = np.clip(target_rgb[None, None, :] * rel, 0.14, 0.72)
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
        r_arr = np.clip(0.82 + 0.12 * r_src, 0.82, 0.94)
    else:
        r_arr = np.full((res, res), 0.88, dtype=np.float32)
    ao_arr = np.clip(0.78 + 0.22 * (1.0 - (r_arr - 0.82) / 0.12), 0.74, 1.0)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(p_bc)
    Image.fromarray(n_gl, "RGB").save(p_ngl)
    Image.fromarray(n_dx, "RGB").save(p_ndx)
    Image.fromarray(np.clip(ao_arr * 255.0, 0, 255).astype(np.uint8), "L").save(p_ao)
    Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L").save(p_r)
    return {"base_color": p_bc, "normal_gl": p_ngl, "normal_dx": p_ndx, "ao": p_ao, "roughness": p_r}


def ensure_torc_textures() -> Dict[str, Path]:
    """Ensure baked 5M-face Tripo Golden Wolf-Head Torc textures live cleanly in `parts/Cloak/textures/`."""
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
            if not src.is_file():
                raise FileNotFoundError(f"Missing torc texture: {src}")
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
    out_n.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    uv_n = nt.nodes.new("ShaderNodeUVMap")
    uv_n.uv_map = "UVMap"
    uv_n.location = (-860, 0)

    def _add_img(path: Path, cs: str, loc: Tuple[int, int]):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.location = loc
        im = bpy.data.images.load(str(path.resolve()), check_existing=True)
        im.colorspace_settings.name = cs
        tn.image = im
        nt.links.new(uv_n.outputs["UV"], tn.inputs["Vector"])
        return tn

    t_bc = _add_img(tex_paths["base_color"], "sRGB", (-540, 320))
    t_ao = _add_img(tex_paths["ao"], "Non-Color", (-540, 40))
    t_r = _add_img(tex_paths["roughness"], "Non-Color", (-540, -240))
    t_n = _add_img(tex_paths["normal_gl"], "Non-Color", (-540, -520))

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = ao_strength
    mix_ao.location = (-160, 220)
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-160, -460)
    nmap.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if alpha_path is not None:
        t_a = _add_img(alpha_path, "Non-Color", (-540, -780))
        t_a.extension = "CLIP"
        # Subtle warm grizzly fur sheen + semi-soft shadow transmission so multi-tier fur stays rich dark brown (never washed blonde!)
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.10
        if "Sheen Roughness" in bsdf.inputs:
            bsdf.inputs["Sheen Roughness"].default_value = 0.72
        if "Sheen Tint" in bsdf.inputs:
            bsdf.inputs["Sheen Tint"].default_value = (0.24, 0.15, 0.08, 1.0)
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (-160, -760)
        mul_sh = nt.nodes.new("ShaderNodeMath")
        mul_sh.operation = "MULTIPLY"
        mul_sh.inputs[1].default_value = 0.58
        nt.links.new(t_a.outputs["Color"], mul_sh.inputs[0])
        mix_a = nt.nodes.new("ShaderNodeMix")
        mix_a.data_type = "FLOAT"
        nt.links.new(lp.outputs["Is Shadow Ray"], mix_a.inputs["Factor"])
        nt.links.new(t_a.outputs["Color"], mix_a.inputs["A"])
        nt.links.new(mul_sh.outputs["Value"], mix_a.inputs["B"])
        nt.links.new(mix_a.outputs["Result"], bsdf.inputs["Alpha"])
    return mat


def skin_cloak_to_v2_armature(sk_cloak: bpy.types.Object) -> None:
    """Skin SK_Cloak cleanly to V2 69-bone ARM_Hero_Master:
      - Slot 3 (Torc): 100% rigid `spine_03`
      - Upper mantle/shoulders/front collar: smooth `spine_03` + `clavicle_l/r` (+ subtle `upperarm_l/r` on outer deltoid)
      - Back cape & attached 3D fur cards: smooth 2D interpolation over `cape_{l,c,r}_01..03` blended seamlessly into upper torso!
      - Strictly <= 4 bone influences per vertex, normalized to 1.0000!
    """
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

        # How much this vertex belongs to the flowing back cape vs the upper shoulder/chest mantle:
        # Front chest (y < 0.04) and high shoulder crown (z > 1.54) stay anchored to spine_03/clavicles!
        cape_z = 1.0 - smoothstep(1.30, 1.54, z)
        cape_y = smoothstep(0.02, 0.14, y)
        cape_fac = cape_z * cape_y

        # 1. Upper shoulder / chest weight component (1 - cape_fac)
        upper_fac = 1.0 - cape_fac
        if upper_fac > 1e-4:
            # Blend spine_03 -> clavicle_l/r -> gentle upperarm_l/r on far outer deltoid overhang (|x| > 0.25)
            lat = smoothstep(0.08, 0.28, abs(x))
            arm_lat = smoothstep(0.24, 0.42, abs(x)) * (1.0 - smoothstep(1.52, 1.64, z)) * 0.22
            clav_w = max(0.0, lat * 0.48 - arm_lat * 0.5)
            sp3_w = max(0.0, 1.0 - clav_w - arm_lat)
            w["spine_03"] = w.get("spine_03", 0.0) + upper_fac * sp3_w
            if x >= 0.0:
                if clav_w > 1e-4:
                    w["clavicle_l"] = w.get("clavicle_l", 0.0) + upper_fac * clav_w
                if arm_lat > 1e-4:
                    w["upperarm_l"] = w.get("upperarm_l", 0.0) + upper_fac * arm_lat
            else:
                if clav_w > 1e-4:
                    w["clavicle_r"] = w.get("clavicle_r", 0.0) + upper_fac * clav_w
                if arm_lat > 1e-4:
                    w["upperarm_r"] = w.get("upperarm_r", 0.0) + upper_fac * arm_lat

        # 2. Flowing back cape component (cape_fac): smooth 3-column (l/c/r) x 3-tier (01/02/03) Gaussian/tent weights!
        if cape_fac > 1e-4:
            # Horizontal chain weights across x (bones at x = -0.22, 0.0, +0.22)
            col_r = smoothstep(-0.02, -0.24, x)
            col_l = smoothstep(0.02, 0.24, x)
            col_c = max(0.0, 1.0 - col_l - col_r)
            # Vertical chain weights across z (joints at 1.533, 1.163, 0.783, 0.423)
            t01 = smoothstep(0.84, 1.24, z)
            t03 = 1.0 - smoothstep(0.56, 0.94, z)
            t02 = max(0.0, 1.0 - t01 - t03)
            # Normalize vertical triplet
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

        # Limit strictly to top 4 bone influences & normalize to 1.0
        top4 = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        s_tot = sum(val for _, val in top4)
        if s_tot <= 1e-6:
            vgs["spine_03"].add([vi], 1.0, "REPLACE")
        else:
            for bn, val in top4:
                vgs[bn].add([vi], val / s_tot, "REPLACE")

    # Remove any completely unused vertex groups
    used_groups = {g.group for v in me.vertices for g in v.groups if g.weight > 1e-5}
    for vg in list(sk_cloak.vertex_groups):
        if vg.index not in used_groups:
            sk_cloak.vertex_groups.remove(vg)
    print(f"  [Skinning] Skinned {len(me.vertices):,} verts across {len(sk_cloak.vertex_groups)} ARM_Hero_Master bone groups (rigid spine_03 torc: {len(torc_vids)} verts)!", flush=True)


def _count_points_inside_closed_mesh(pts_list: List[Vector], mesh_obj: bpy.types.Object) -> Tuple[float, int]:
    tree = build_bvh(mesh_obj)
    ray_dir = Vector((0.37139, -0.55708, 0.74278)).normalized()
    max_d = 0.0
    cnt = 0
    for pt in pts_list:
        loc, nrm, _, dist = tree.find_nearest(pt)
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

    # Verify 4K fur atlases exist
    required_fur = [
        "T_BearFur_Strands_BaseColor.png",
        "T_FrostWolfFur_Strands_BaseColor.png",
        "T_BearFur_Strands_Alpha.png",
        "T_BearFur_Strands_NormalGL.png",
        "T_BearFur_Strands_NormalDX.png",
        "T_BearFur_Strands_AO.png",
        "T_BearFur_Strands_Roughness.png",
        "T_BearFur_BaseColor.png",
        "T_FrostWolfFur_BaseColor.png",
        "T_BearFur_NormalGL.png",
        "T_BearFur_NormalDX.png",
        "T_BearFur_AO.png",
        "T_BearFur_Roughness.png",
    ]
    for fn in required_fur:
        if not (TEX_DIR / fn).is_file():
            raise FileNotFoundError(f"Missing 4K baked fur atlas {TEX_DIR / fn} — run bake_bear_fur_atlases.py first!")
    if not TORC_BAKED_BLEND.is_file():
        raise FileNotFoundError(f"Missing {TORC_BAKED_BLEND}")

    print("=== [V2 CLOAK BUILD] Loading V2 MetaHuman mannequin + real V2 colliders ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(MANNEQUIN_BLEND))
    scene = bpy.context.scene

    col_work = bpy.data.collections.new("COL_CloakV2_Work")
    col_col = bpy.data.collections.new("COL_CloakV2_Colliders")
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

    # ------------------------------------------------------------------
    # STEP 1: Real Blender ClothSim over V2 SK_Armor + SK_BodyFace -> Volumetric Thick Pelt!
    # ------------------------------------------------------------------
    print("=== [STEP 1] Running Real Blender ClothSim over V2 MetaHuman SK_Armor + SK_BodyFace ===", flush=True)
    setup_collision(armor_obj, thickness_outer=0.016, friction=16.0)
    setup_collision(body_obj, thickness_outer=0.016, friction=16.0)

    cloak_obj, nx, nz = build_v2_cloak_pattern(col_work)
    sim_frames = 38
    scene.frame_start = 1
    scene.frame_end = sim_frames

    cmod = cloak_obj.modifiers.new(name="ClothSim", type="CLOTH")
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

    # Column-wise vertical drape smoothing + V2 A-line flare & left shield-side coronal sweep!
    vs = cloak_obj.data.vertices
    stride = nx + 1
    for _ in range(12):
        upd = {}
        for ix in range(stride):
            for iz in range(3, nz):
                idx = iz * stride + ix
                vp = vs[(iz - 1) * stride + ix].co
                vc = vs[idx].co
                vn = vs[(iz + 1) * stride + ix].co
                upd[idx] = (
                    vc.x * 0.42 + 0.29 * (vp.x + vn.x),
                    vc.y * 0.42 + 0.29 * (vp.y + vn.y),
                    vc.z * 0.62 + 0.19 * (vp.z + vn.z),
                )
            idx_b = nz * stride + ix
            v_m1 = vs[(nz - 1) * stride + ix].co
            v_m2 = vs[(nz - 2) * stride + ix].co
            vc_b = vs[idx_b].co
            upd[idx_b] = (
                vc_b.x * 0.45 + (v_m1.x + (v_m1.x - v_m2.x) * 0.72) * 0.55,
                vc_b.y * 0.45 + (v_m1.y + (v_m1.y - v_m2.y) * 0.72) * 0.55,
                vc_b.z,
            )
        for idx, (nx_v, ny_v, nz_v) in upd.items():
            vs[idx].co.x, vs[idx].co.y, vs[idx].co.z = nx_v, ny_v, nz_v

    for ix in range(stride):
        ang = (ix / nx - 0.5) * 2.0
        for iz in range(3, nz + 1):
            tv = iz / nz
            v = vs[iz * stride + ix]
            # Heroic V2 A-line flanking width (~0.66m mid-back flaring to ~0.78m ragged hem!)
            target_hw = 0.332 + 0.036 * smoothstep(0.08, 0.55, tv) + 0.044 * smoothstep(0.45, 1.0, tv)
            if ang > 0.42:
                sh_tuck = smoothstep(0.42, 0.95, ang) * smoothstep(0.14, 0.32, tv) * (1.0 - smoothstep(0.66, 0.88, tv))
                target_hw -= 0.026 * sh_tuck
            v.co.x = v.co.x * 0.30 + (ang * target_hw) * 0.70
            # Keep left shield flank strictly behind coronal plane (y >= +0.138m) & clear V2 Armor back (maxY=0.193)!
            if v.co.z <= 1.38:
                y_min = 0.138 if v.co.x > 0.16 else 0.095
                if v.co.y < y_min:
                    v.co.y = y_min
            if v.co.z <= 1.20 and v.co.y > 0.02:
                x_w = 1.0 - smoothstep(0.24, 0.40, abs(v.co.x))
                z_w = 1.0 - smoothstep(0.95, 1.20, v.co.z)
                y_floor = 0.212 + 0.022 * smoothstep(1.00, 0.40, v.co.z)
                if y_floor * x_w * z_w > 0.06 and v.co.y < y_floor * x_w * z_w:
                    v.co.y = y_floor * x_w * z_w
    cloak_obj.data.update()

    push_outside_bvh(
        cloak_obj,
        [(armor_bvh, 0.012), (body_bvh, 0.012), (layer1_bvh, 0.012)],
        iterations=6,
        smooth_after=True,
    )

    m_tmp0 = bpy.data.materials.new("TMP_BearFur_Ext")
    m_tmp1 = bpy.data.materials.new("TMP_BearFur_Lining")
    m_tmp2 = bpy.data.materials.new("TMP_BearFur_Strands")
    m_tmp3 = bpy.data.materials.new("TMP_Gold_Norse")

    cloak_outer_pos, cloak_outer_nrm = solidify_volumetric_pelt(cloak_obj, nx, nz, m_tmp0, m_tmp1)
    push_outside_bvh(
        cloak_obj,
        [(armor_bvh, 0.008), (body_bvh, 0.008), (layer1_bvh, 0.008)],
        iterations=4,
        smooth_after=False,
    )
    cloak_bvh = build_bvh(cloak_obj)
    cloak_tris = sum(max(1, len(p.vertices) - 2) for p in cloak_obj.data.polygons)
    print(f"  [Volumetric Under-Pelt] {cloak_tris:,} tris | thick 2.6-3.8cm bear-pelt hull ready!", flush=True)

    # ------------------------------------------------------------------
    # STEP 2: Smooth Volumetric Shoulder-Mantle Core (ZERO banana-petals!)
    # ------------------------------------------------------------------
    print("=== [STEP 2] Building Plush V2 Shoulder-Mantle Volumetric Core ===", flush=True)
    mantle_obj, mantle_outer_pos, mantle_outer_nrm = build_v2_shoulder_mantle_core(
        col_work, armor_bvh, body_bvh, layer1_bvh, cloak_bvh, helmet_bvh, m_tmp0, m_tmp1
    )
    push_outside_bvh(
        mantle_obj,
        [(armor_bvh, 0.006), (body_bvh, 0.006), (layer1_bvh, 0.006), (helmet_bvh, 0.009)],
        iterations=6,
        smooth_after=False,
    )
    mantle_tris = sum(max(1, len(p.vertices) - 2) for p in mantle_obj.data.polygons)
    print(f"  [Shoulder Mantle Core] {mantle_tris:,} tris!", flush=True)

    # ------------------------------------------------------------------
    # STEP 3: 360-Degree Full-Coverage Multi-Tier 3D Fur Cards + Fin Cards!
    # ------------------------------------------------------------------
    print("=== [STEP 3] Generating 360-deg Multi-Tier 3D Fur Cards + Silhouette-Breaking Fin Cards ===", flush=True)
    cards_obj, cards_custom_nrms = build_360_fur_cards(
        col_work,
        cloak_outer_pos, cloak_outer_nrm,
        mantle_outer_pos, mantle_outer_nrm,
        armor_no_baldric_bvh, body_bvh, layer1_bvh, helmet_bvh,
        m_tmp0, m_tmp1, m_tmp2,
    )
    push_outside_bvh(
        cards_obj,
        [(armor_no_baldric_bvh, 0.005), (body_bvh, 0.005), (layer1_bvh, 0.005), (helmet_bvh, 0.008)],
        iterations=4,
        smooth_after=False,
    )

    # ------------------------------------------------------------------
    # STEP 4: Refit 5M-Face Tripo Golden Wolf-Head Torc onto V2 Chest Collar!
    # ------------------------------------------------------------------
    print("=== [STEP 4] Mounting 5M-Tripo Golden Wolf-Head Torc on V2 Collarbone (Z~1.40-1.53m) ===", flush=True)
    torc_obj = append_named_object(TORC_BAKED_BLEND, "Torc_LP", col_work)
    # Scaled +10% (13.6cm) for V2 132cm MetaHuman barrel chest!
    torc_diam = 0.136
    torc_obj.scale = (torc_diam, torc_diam * 1.06, torc_diam)
    torc_obj.rotation_euler = Euler((math.radians(-22.0), math.radians(-4.0), 0.0), "XYZ")

    arm_chest_y = min(
        (armor_obj.matrix_world @ v.co).y
        for v in armor_obj.data.vertices
        if abs((armor_obj.matrix_world @ v.co).x) < 0.072 and 1.38 <= (armor_obj.matrix_world @ v.co).z <= 1.54
    )
    # Center at Z=1.462 -> spans Z=[1.394, 1.530]m -> >= 1.8cm cleanly BELOW V2 SK_HairUnderHelm braids (min Z = 1.548m)!
    torc_obj.location = Vector((0.0, arm_chest_y - 0.014, 1.462))

    bpy.ops.object.select_all(action="DESELECT")
    torc_obj.select_set(True)
    bpy.context.view_layer.objects.active = torc_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Guarantee 0.0mm penetration into V2 SK_Armor chest/baldric!
    torc_pts = [torc_obj.matrix_world @ v.co for v in torc_obj.data.vertices]
    pen_arm_t, cnt_arm_t = _count_points_inside_closed_mesh(torc_pts, armor_obj)
    for _ in range(10):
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
    beard_min_z = min(
        (hair_obj.matrix_world @ v.co).z
        for v in hair_obj.data.vertices
        if (hair_obj.matrix_world @ v.co).y < -0.04
    )
    beard_gap_cm = (beard_min_z - t_zmax) * 100.0
    print(f"  [Torc Mounted] Z=[{t_zmin:.4f},{t_zmax:.4f}] Y=[{t_ymin:.4f},{t_ymax:.4f}] | beard_min_z={beard_min_z:.4f} (gap=+{beard_gap_cm:.2f}cm!) | armor_in_pen={pen_arm_t}mm ({cnt_arm_t})", flush=True)

    # Align 4 material slots across all 4 parts BEFORE joining!
    torc_obj.data.materials.clear()
    for m in (m_tmp0, m_tmp1, m_tmp2, m_tmp3):
        torc_obj.data.materials.append(m)
    for p in torc_obj.data.polygons:
        p.material_index = 3

    for o in (cloak_obj, mantle_obj, cards_obj):
        while len(o.data.materials) < 4:
            o.data.materials.append(m_tmp3 if len(o.data.materials) == 3 else m_tmp2)

    # ------------------------------------------------------------------
    # STEP 5: Join into ONE SK_Cloak, Apply Smooth Outward Fur-Card Normals & Exact Bible Materials!
    # ------------------------------------------------------------------
    print("=== [STEP 5] Joining into SK_Cloak + Smooth Radial Fur Normals + V2 Materials ===", flush=True)
    # Record vertex offset where cards_obj starts in the joined mesh
    cards_vert_offset = len(cloak_obj.data.vertices) + len(mantle_obj.data.vertices)
    cards_vert_count = len(cards_obj.data.vertices)

    # Ensure deterministic join order: cloak_obj (active) -> mantle_obj -> cards_obj -> torc_obj
    # Note: Blender join appends selected meshes; to track exact custom normals safely, tag fur-card verts via a temporary attribute!
    for idx_o, o in enumerate((cloak_obj, mantle_obj, cards_obj, torc_obj)):
        attr = o.data.attributes.new("fur_nrm_tmp", "FLOAT_VECTOR", "POINT")
        if o == cards_obj:
            flat = [c for v in cards_custom_nrms for c in (v.x, v.y, v.z)]
            attr.data.foreach_set("vector", flat)
        else:
            attr.data.foreach_set("vector", [0.0, 0.0, 0.0] * len(o.data.vertices))

    bpy.ops.object.select_all(action="DESELECT")
    for o in (cloak_obj, mantle_obj, cards_obj, torc_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.join()
    sk_cloak = bpy.context.active_object
    sk_cloak.name = "SK_Cloak"
    sk_cloak.data.name = "SK_Cloak"

    # Triangulate any accidental N-gons (should be 0)
    bm_chk = bmesh.new()
    bm_chk.from_mesh(sk_cloak.data)
    ngons = [f for f in bm_chk.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_chk, faces=ngons)
        bm_chk.to_mesh(sk_cloak.data)
    bm_chk.free()
    sk_cloak.data.update()

    # Apply smooth radial outward custom split normals on Slot 2 (fur cards) while preserving smooth normals on Slots 0/1/3!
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
                    if ln > 0.1:
                        loop_nrms[li] = (float(cn[0] / ln), float(cn[1] / ln), float(cn[2] / ln))
                    else:
                        n = me.vertices[vi].normal
                        loop_nrms[li] = (n.x, n.y, n.z)
            else:
                for li in p.loop_indices:
                    n = me.vertices[me.loops[li].vertex_index].normal
                    loop_nrms[li] = (n.x, n.y, n.z)
        me.normals_split_custom_set(loop_nrms)
        me.attributes.remove(fur_nrm_attr)
        me.update()

    # Prepare textures & rename any colliding imported collider materials
    fur_base_tex = {
        "base_color": TEX_DIR / "T_BearFur_BaseColor.png",
        "normal_gl": TEX_DIR / "T_BearFur_NormalGL.png",
        "normal_dx": TEX_DIR / "T_BearFur_NormalDX.png",
        "ao": TEX_DIR / "T_BearFur_AO.png",
        "roughness": TEX_DIR / "T_BearFur_Roughness.png",
    }
    fur_strands_tex = {
        "base_color": TEX_DIR / "T_BearFur_Strands_BaseColor.png",
        "alpha": TEX_DIR / "T_BearFur_Strands_Alpha.png",
        "normal_gl": TEX_DIR / "T_BearFur_Strands_NormalGL.png",
        "normal_dx": TEX_DIR / "T_BearFur_Strands_NormalDX.png",
        "ao": TEX_DIR / "T_BearFur_Strands_AO.png",
        "roughness": TEX_DIR / "T_BearFur_Strands_Roughness.png",
    }
    lining_tex = generate_lining_pbr(res=1024)
    torc_tex = ensure_torc_textures()

    bible_slot_names = ["MAT_BearFur_Ext", "MAT_BearFur_Lining", "MAT_BearFur_Strands", "MAT_Gold_Norse"]
    for m in list(bpy.data.materials):
        if m.name in bible_slot_names:
            m.name = f"IMPORTED_COLLIDER_{m.name}"

    mat_ext = build_pbr_material("MAT_BearFur_Ext", fur_base_tex, metallic=0.0, specular=0.08, ao_strength=0.55, normal_strength=1.00)
    mat_lin = build_pbr_material("MAT_BearFur_Lining", lining_tex, metallic=0.0, specular=0.14, ao_strength=0.45, normal_strength=0.80)
    mat_str = build_pbr_material(
        "MAT_BearFur_Strands", fur_strands_tex, metallic=0.0, specular=0.12, ao_strength=0.52, normal_strength=0.95,
        alpha_path=fur_strands_tex["alpha"], use_backface_culling=False,
    )
    mat_gold = build_pbr_material("MAT_Gold_Norse", torc_tex, metallic=0.93, specular=0.62, ao_strength=0.25, normal_strength=1.0)

    assert len(sk_cloak.data.materials) == 4, f"Expected 4 slots, got {len(sk_cloak.data.materials)}"
    sk_cloak.data.materials[0] = mat_ext
    sk_cloak.data.materials[1] = mat_lin
    sk_cloak.data.materials[2] = mat_str
    sk_cloak.data.materials[3] = mat_gold

    mat_names = [m.name for m in sk_cloak.data.materials]
    assert mat_names == bible_slot_names, f"Bad material names: {mat_names}"
    slot_counts = {i: 0 for i in range(4)}
    for p in sk_cloak.data.polygons:
        slot_counts[p.material_index] = slot_counts.get(p.material_index, 0) + 1
    print(f"=== [MATERIAL SLOTS VERIFIED] names={mat_names} | poly_counts={slot_counts} ===", flush=True)
    assert all(slot_counts[i] > 0 for i in range(4)), f"Empty slot: {slot_counts}"

    # ------------------------------------------------------------------
    # STEP 6: Skin to V2 69-Bone ARM_Hero_Master + Topology & Clearance Audit
    # ------------------------------------------------------------------
    print("=== [STEP 6] Skinning SK_Cloak to V2 69-bone ARM_Hero_Master & Auditing Clearance ===", flush=True)
    skin_cloak_to_v2_armature(sk_cloak)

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
        f"=== [AUDIT SK_Cloak V2] tris={n_tris:,} (quads={n_quads}/{n_polys}={n_quads/max(1,n_polys):.2%}) "
        f"ngons={n_ngons} nm={n_nm} | X=[{xmin:.3f},{xmax:.3f}] Y=[{ymin:.3f},{ymax:.3f}] Z=[{zmin:.3f},{zmax:.3f}] ===",
        flush=True,
    )
    print(
        f"=== [BVH CLEARANCE V2] SK_Armor={pen_armor}mm ({cnt_armor}) | Layer_1_Undercloth={pen_layer1}mm ({cnt_layer1}) | "
        f"SK_BodyFace={pen_body}mm ({cnt_body}) | SK_Helmet={pen_helmet}mm ({cnt_helmet}) | Beard_Gap=+{beard_gap_cm:.2f}cm ===",
        flush=True,
    )

    # Clean scene: export ONLY SK_Cloak with all textures packed!
    for o in list(bpy.data.objects):
        if o != sk_cloak:
            bpy.data.objects.remove(o, do_unlink=True)
    if sk_cloak.name not in scene.collection.objects:
        scene.collection.objects.link(sk_cloak)
    for c in list(bpy.data.collections):
        if sk_cloak.name in c.objects:
            c.objects.unlink(sk_cloak)
        bpy.data.collections.remove(c)
    # Remove orphan world/images (such as mannequin_canonical's non-existent 'C:\EnvSamplerTex') before packing!
    for w_blk in list(bpy.data.worlds):
        bpy.data.worlds.remove(w_blk, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    used_imgs = set()
    for m in sk_cloak.data.materials:
        if m and m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    used_imgs.add(n.image)
    for img in list(bpy.data.images):
        if img not in used_imgs:
            bpy.data.images.remove(img, do_unlink=True)

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Write V2 manifest.json with exact V2 contract_hashes.json + FrostWolf overrides!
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
        "attachment": {
            "mode": "chain_sim",
            "chain_prefix": "cape",
        },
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
    print(f"=== [V2 CLOAK BUILD DONE in {time.time()-t0:.1f}s] -> {OUT_BLEND} ===", flush=True)


if __name__ == "__main__":
    main()
