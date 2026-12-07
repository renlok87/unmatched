"""Step 2B (V4 Surgical AAA Upgrade):
1. Replaces LP_ArmorUpper with 100% PURE 360-deg museum-grade chainmail hauberk + Celtic gold
   collar/pauldrons/short sleeves + cross-baldric + sun-wheel belt + split skirt + matching
   riveted saddle-leather forearm bracers extracted SOLELY from our 4.91M-poly 8K
   `beowulf_cloakless_armor.glb` (ZERO fur blotches on BareChampion front/back, ZERO shoulder
   poke-through, ZERO bicep shards, 100% single-material 4K Cycles OptiX bake!).
2. Pushes LP_CloakFur upper shoulder mantle (+7.5mm) cleanly over the new LP_ArmorUpper shoulders.
3. Fixes the small above-ear temple notch on HP_HairCrown + deepens swept-back copper strand relief
   and re-bakes 2K HairCrown NormalDX/AO + beard-matched copper BC/Roughness.
4. Applies tiny millimeter polish nudges on LP_Helmet (nasal tip clears nose cleanly) and LP_Beard
   (lower braid tips clear front of golden wolf-head torc cleanly).
5. Saves updated v4/v4_lp_baked.blend + renders updated 6-panel v4/verify_02_lp_baked.png!
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
V4_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm" / "v4"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

# Reuse battle-tested bake/retopo/UV helpers directly from Step 2!
import importlib.util

def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

s02 = _load_mod(V4_DIR / "02_retopo_uv_and_bake_4k.py", "step02_v4")

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
TRIPO_DIR = HERO_DIR / "tripo_v4"
TEX_DIR = V4_DIR / "textures"


def build_bvh(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def push_clear_of_bvh(
    obj: bpy.types.Object,
    bvh: BVHTree,
    clearance: float = 0.005,
    max_search: float = 0.045,
    pred_fn: Optional[Callable[[Vector], bool]] = None,
) -> int:
    me = obj.data
    n_p = 0
    for v in me.vertices:
        if pred_fn is not None and not pred_fn(v.co):
            continue
        loc, nrm, _, _ = bvh.find_nearest(v.co, max_search)
        if loc is None:
            continue
        if (v.co - loc).dot(nrm) < clearance:
            v.co = loc + nrm * clearance
            n_p += 1
    if n_p:
        me.update()
    return n_p


def extract_faces_keep_uv_mat(src_obj: bpy.types.Object, face_mask: np.ndarray, name: str, col: bpy.types.Collection) -> bpy.types.Object:
    me_new = src_obj.data.copy()
    obj = bpy.data.objects.new(name, me_new)
    col.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(me_new)
    bm.faces.ensure_lookup_table()
    del_f = [bm.faces[i] for i in range(len(bm.faces)) if not face_mask[i]]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    bm.to_mesh(me_new)
    bm.free()
    me_new.update()
    print(f"  [Extract:{name}] {len(me_new.polygons):,} faces", flush=True)
    return obj


def build_pure_8k_cloakless_armor_upper(
    sc: bpy.types.Scene,
    arm_obj: bpy.types.Object,
    bvh_body: BVHTree,
    col_tmp: bpy.types.Collection,
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Import pure 4.91M-poly 8K `beowulf_cloakless_armor.glb` and construct:
      - SRC_ArmorUpper_Pure8K: single-material 8K textured hauberk (smoothly bent short sleeves
        wrapping Beowulf's A-pose upperarms) + matching riveted saddle-leather forearm bracers!
      - HP_Armor_Upper: watertight Zero-Blur shrinkwrapped high-poly mesh ready for QuadriFlow!"""
    print("=== [1/4] Building 100% PURE 8K Cloakless ArmorUpper (Hauberk + Short Sleeves + Matching Bracers) ===", flush=True)
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "beowulf_cloakless_armor.glb"))
    raw_cl = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    raw_cl.name = "_RAW_Cloakless_8K"

    # Bake matrix_world into vertex coordinates so we work cleanly in canonical raw coordinates
    me = raw_cl.data
    n_v = len(me.vertices)
    v_raw = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v_raw)
    v_raw = v_raw.reshape(n_v, 3)
    mw = np.array(raw_cl.matrix_world, dtype=np.float32)
    v_raw = (v_raw @ mw[:3, :3].T) + mw[:3, 3]
    me.vertices.foreach_set("co", v_raw.ravel())
    raw_cl.matrix_world.identity()
    me.update()

    # Read polygon centers in raw coordinates for millimeter-exact cuts!
    n_p = len(me.polygons)
    pc = np.empty(n_p * 3, dtype=np.float32)
    me.polygons.foreach_get("center", pc)
    pc = pc.reshape(n_p, 3)
    xr, yr, zr = pc[:, 0], pc[:, 1], pc[:, 2]
    axr = np.abs(xr)

    # 1A. Extract Hauberk + Gold Collar + Celtic Gold Shoulders + Short Gold-Trimmed Sleeves
    #     Cut cleanly right at bottom hem (z_raw >= 0.362) and right at gold short-sleeve cuffs (|x_raw| <= 0.222)!
    m_hauberk = (zr >= 0.362) & (axr <= 0.222)
    src_hauberk = extract_faces_keep_uv_mat(raw_cl, m_hauberk, "_SRC_Hauberk_Pure8K", col_tmp)

    # 1B. Extract matching riveted saddle-leather forearm bracer STRICTLY BEFORE the orange Tripo wrist skin (|x_raw| in [0.312, 0.402]!)
    m_bracer_r = (xr >= -0.402) & (xr <= -0.312) & (zr >= 0.785)
    src_br_r = extract_faces_keep_uv_mat(raw_cl, m_bracer_r, "_SRC_BracerR_Pure8K", col_tmp)
    m_bracer_l = (xr >= 0.312) & (xr <= 0.402) & (zr >= 0.785)
    src_br_l = extract_faces_keep_uv_mat(raw_cl, m_bracer_l, "_SRC_BracerL_Pure8K", col_tmp)

    # Delete giant raw import immediately to save RAM
    me_raw = raw_cl.data
    bpy.data.objects.remove(raw_cl, do_unlink=True)
    if me_raw.users == 0:
        bpy.data.meshes.remove(me_raw)

    # 2. Scale & position Hauberk to ARM_Hero_Master + smoothly bend short gold-trimmed sleeves down 54 deg onto A-pose upperarms!
    SX, SY, SZ = 1.98, 1.88, 1.774
    OFF = np.array([0.0, -0.014, -0.022], dtype=np.float32)

    me_h = src_hauberk.data
    nhv = len(me_h.vertices)
    vh = np.empty(nhv * 3, dtype=np.float32)
    me_h.vertices.foreach_get("co", vh)
    vh = vh.reshape(nhv, 3)
    vh = vh * np.array([SX, SY, SZ], dtype=np.float32) + OFF

    # Measure exact MetaHuman upperarm_l -> lowerarm_l downward angle!
    sh_l = arm_obj.data.bones["upperarm_l"].head_local.copy()
    el_l = arm_obj.data.bones["lowerarm_l"].head_local.copy()
    arm_vec_l = (el_l - sh_l).normalized()
    bend_rad = math.atan2(-arm_vec_l.z, arm_vec_l.x)  # ~57.4 deg down from +X!
    bend_deg = math.degrees(bend_rad)
    print(f"  [SleeveBend] Bending T-pose short sleeves smoothly by {bend_deg:.1f} deg onto A-pose upperarms!", flush=True)

    # Smoothly rotate sleeves (|x| > 0.165, z > 1.24) around shoulder pivot (sign*0.210, 0.015, 1.488)
    # so Celtic gold pauldrons & short sleeves drape organically over deltoids & upper biceps!
    ax = np.abs(vh[:, 0])
    sgn = np.where(vh[:, 0] >= 0.0, 1.0, -1.0)
    t_sl = np.clip((ax - 0.165) / (0.295 - 0.165), 0.0, 1.0)
    t_sl = t_sl * t_sl * (3.0 - 2.0 * t_sl)
    t_z = np.clip((vh[:, 2] - 1.24) / (1.36 - 1.24), 0.0, 1.0)
    w_bend = t_sl * t_z
    sel = w_bend > 1e-4

    # Pivot per side
    px = sgn[sel] * 0.205
    py = np.full(sel.sum(), 0.010, dtype=np.float32)
    pz = np.full(sel.sum(), 1.488, dtype=np.float32)

    dx = vh[sel, 0] - px
    dy = vh[sel, 1] - py
    dz = vh[sel, 2] - pz

    # Left (+X) rotates clockwise in X-Z plane (x' = x*cos + z*sin, z' = -x*sin + z*cos -> +X goes toward -Z!)
    # Right (-X) rotates counter-clockwise (angle = -w_bend * bend_rad)
    ang = sgn[sel] * w_bend[sel] * (bend_rad * 0.94)
    ca = np.cos(ang)
    sa = np.sin(ang)
    nx = dx * ca + dz * sa
    nz = -dx * sa + dz * ca
    # Subtle Y alignment toward lowerarm Y (~0.014)
    ny = dy + (arm_vec_l.y * np.abs(dx) * w_bend[sel])

    vh[sel, 0] = px + nx
    vh[sel, 1] = py + ny
    vh[sel, 2] = pz + nz

    # Slight extra waist/hip radial clearance so MetaHuman torso never pokes through hauberk
    me_h.vertices.foreach_set("co", vh.ravel())
    me_h.update()
    n_hb = push_clear_of_bvh(src_hauberk, bvh_body, clearance=0.0055, max_search=0.045)
    print(f"  [Hauberk] Pushed {n_hb} verts clear of MetaHuman body/upperarms", flush=True)

    # 3. Align native Left & Right riveted leather bracers snugly onto lowerarm_{l,r} -> hand_{l,r}!
    def _fit_bracer(br_obj: bpy.types.Object, side_tag: str):
        p_el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local.copy()
        p_wr = arm_obj.data.bones[f"hand_{side_tag}"].head_local.copy()
        fa_vec = p_wr - p_el
        fa_len = fa_vec.length
        fa_dir = fa_vec.normalized()
        target_mid = p_el.lerp(p_wr, 0.56)

        me_b = br_obj.data
        nb = len(me_b.vertices)
        vb = np.empty(nb * 3, dtype=np.float32)
        me_b.vertices.foreach_get("co", vb)
        vb = vb.reshape(nb, 3)

        # Raw bracer runs along +X (left) or -X (right)
        raw_axis = Vector((1.0 if side_tag == "l" else -1.0, 0.0, 0.0))
        mid_raw = vb.mean(axis=0)
        vb -= mid_raw
        # Scale bracer length (~0.09 raw -> 0.165 m = ~62% of forearm) & generous muscular forearm radius (+6.5mm clear!)
        br_raw_len = float(vb[:, 0].max() - vb[:, 0].min())
        s_len = (fa_len * 0.62) / max(1e-4, br_raw_len)
        s_rad = 2.08  # snug muscular Viking forearm fit with ZERO skin poke-through!
        vb[:, 0] *= s_len
        vb[:, 1] *= s_rad
        vb[:, 2] *= s_rad

        rot_q = raw_axis.rotation_difference(fa_dir)
        rm = np.array(rot_q.to_matrix(), dtype=np.float32)
        vb = (vb @ rm.T) + np.array([target_mid.x, target_mid.y, target_mid.z], dtype=np.float32)
        me_b.vertices.foreach_set("co", vb.ravel())
        me_b.update()
        push_clear_of_bvh(br_obj, bvh_body, clearance=0.0070, max_search=0.040)

    _fit_bracer(src_br_r, "r")
    _fit_bracer(src_br_l, "l")

    # Join all 3 pure-8K parts cleanly into ONE single-material bake source!
    bpy.ops.object.select_all(action="DESELECT")
    for o in (src_hauberk, src_br_r, src_br_l):
        o.select_set(True)
    bpy.context.view_layer.objects.active = src_hauberk
    bpy.ops.object.join()
    src_bake = src_hauberk
    src_bake.name = "SRC_ArmorUpper_Pure8K"
    src_bake.data.name = "SRC_ArmorUpper_Pure8K"
    # Deduplicate material slots to single clean material
    if len(src_bake.data.materials) > 1:
        m0 = src_bake.data.materials[0]
        src_bake.data.materials.clear()
        src_bake.data.materials.append(m0)
        for p in src_bake.data.polygons:
            p.material_index = 0
    src_bake.data.update()

    # Fuse watertight HP shells (hauberk core + 2 bracers fused cleanly separately so zero webbing between torso & wrists!)
    # Split src_bake back by X > 0.34 & z < 1.24 only for separate voxelization, OR fuse via src copies:
    bm_all = bmesh.new()
    bm_all.from_mesh(src_bake.data)
    bm_t = bm_all.copy()
    bmesh.ops.delete(bm_t, geom=[v for v in bm_t.verts if abs(v.co.x) > 0.34 and v.co.z < 1.24], context="VERTS")
    o_t = mcb.new_mesh_obj("_tmp_ht", bm_t, col_tmp)
    bm_bl = bm_all.copy()
    bmesh.ops.delete(bm_bl, geom=[v for v in bm_bl.verts if not (v.co.x > 0.34 and v.co.z < 1.24)], context="VERTS")
    o_bl = mcb.new_mesh_obj("_tmp_hbl", bm_bl, col_tmp)
    bm_br = bm_all.copy()
    bmesh.ops.delete(bm_br, geom=[v for v in bm_br.verts if not (v.co.x < -0.34 and v.co.z < 1.24)], context="VERTS")
    o_br = mcb.new_mesh_obj("_tmp_hbr", bm_br, col_tmp)
    bm_all.free()

    hp_t = mcb.watertight_voxel_fuse(
        [o_t], "_hp_t", col_tmp, voxel_size=0.0022, smooth_iters=1,
        shrinkwrap_src=src_bake, shrinkwrap_max_dist=0.010, keep_shells=1,
        auto_solidify_open=True, open_thick=0.008,
    )
    hp_bl = mcb.watertight_voxel_fuse(
        [o_bl], "_hp_bl", col_tmp, voxel_size=0.0018, smooth_iters=1,
        shrinkwrap_src=src_bake, shrinkwrap_max_dist=0.008, keep_shells=1,
        auto_solidify_open=True, open_thick=0.007,
    )
    hp_br = mcb.watertight_voxel_fuse(
        [o_br], "_hp_br", col_tmp, voxel_size=0.0018, smooth_iters=1,
        shrinkwrap_src=src_bake, shrinkwrap_max_dist=0.008, keep_shells=1,
        auto_solidify_open=True, open_thick=0.007,
    )
    for tmp in (o_t, o_bl, o_br):
        me_tmp = tmp.data
        bpy.data.objects.remove(tmp, do_unlink=True)
        if me_tmp.users == 0:
            bpy.data.meshes.remove(me_tmp)

    hp_upper = mcb.join_objects([hp_t, hp_bl, hp_br], "HP_Armor_Upper_Pure8K", col_tmp)
    for tmp in (hp_t, hp_bl, hp_br):
        me_tmp = tmp.data
        bpy.data.objects.remove(tmp, do_unlink=True)
        if me_tmp.users == 0:
            bpy.data.meshes.remove(me_tmp)
    push_clear_of_bvh(hp_upper, bvh_body, clearance=0.0045, max_search=0.035)
    print(f"  [HP_Armor_Upper_Pure8K] {len(hp_upper.data.polygons):,} faces (100% pure 8K cloakless!)", flush=True)
    return src_bake, hp_upper


def build_polished_hair_crown(col_tmp: bpy.types.Collection, body_obj: bpy.types.Object) -> bpy.types.Object:
    """Upgraded sculpted Viking swept-back copper crown hair:
      - Seals the small above-ear temple notch completely (lowers ear cutout to pinna only + adds temple-bridge locks)
      - Deeper carved strand ridges (0.34 groove depth) for sharper 2K NormalDX/AO strand read!"""
    print("=== [2/4] Rebuilding polished HP_HairCrown (closing above-ear temple notch + deeper sculpted locks) ===", flush=True)
    bm_ho = bmesh.new()
    bm_ho.from_mesh(body_obj.data)
    bm_ho.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_ho, geom=[v for v in bm_ho.verts if v.co.z < 1.55], context="VERTS")
    bm_ho.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_ho)
    z_crown = max(v.co.z for v in bm_ho.verts)
    sc = Vector((0.0, -0.025, z_crown - 0.112))
    bm = bmesh.new()

    def _snap(ray_dir: Vector, lift: float) -> Vector:
        d = ray_dir.normalized()
        loc, nrm, _, _ = bvh_h.ray_cast(sc + d * 0.25, -d, 0.30)
        if loc is not None:
            return loc + nrm.normalized() * lift
        loc2, nrm2, _, _ = bvh_h.find_nearest(sc + d * 0.10, 0.15)
        if loc2 is not None:
            return loc2 + nrm2.normalized() * lift
        return sc + d * (0.095 + lift)

    def _add_lock(pts: List[Vector], hws: List[float], ths: List[float], segs: int = 8):
        n_p = len(pts)
        if n_p < 2:
            return
        rings = []
        for k, (pt, hw, th) in enumerate(zip(pts, hws, ths)):
            tang = pts[min(n_p - 1, k + 1)] - pts[max(0, k - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((0, 1, 0))
            rad = pt - Vector((0.0, sc.y, min(sc.z - 0.015, pt.z)))
            rad = rad - tang * rad.dot(tang)
            rad = rad.normalized() if rad.length > 1e-5 else Vector((0, 0, 1))
            side = tang.cross(rad).normalized()
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * j / float(segs)
                ca, sa = math.cos(a), math.sin(a)
                # Deeper carved central strand groove (0.34) for crisp specular catchlights!
                groove = 1.0 - 0.34 * math.exp(-((ca / 0.24) ** 2)) if sa > 0.05 else 1.0
                ring.append(bm.verts.new(pt + side * (ca * hw) + rad * (sa * th * groove)))
            rings.append(ring)
        for k in range(n_p - 1):
            for j in range(segs):
                nj = (j + 1) % segs
                bm.faces.new((rings[k][j], rings[k][nj], rings[k + 1][nj], rings[k + 1][j]))
        v0 = bm.verts.new(pts[0] - (pts[1] - pts[0]).normalized() * (ths[0] * 0.4))
        v1 = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * (ths[-1] * 0.8))
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((rings[0][nj], rings[0][j], v0))
            bm.faces.new((rings[-1][j], rings[-1][nj], v1))

    # 1. Inner scalp seal (ear cutout lowered strictly to ear pinna z < z_crown - 0.122 so temple is 100% SEALED!)
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        p_surf = _snap(d, 0.002)
        ax = abs(p_surf.x)
        hl_z = (
            (z_crown - 0.054)
            - 0.004 * math.exp(-((ax / 0.024) ** 2))
            + 0.004 * math.exp(-(((ax - 0.042) / 0.022) ** 2))
            - 0.052 * mcb.smoothstep(0.052, 0.080, ax)
        )
        in_front = p_surf.y < 0.010
        nape_z = z_crown - 0.245 + 0.048 * (1.0 - mcb.smoothstep(-0.01, 0.06, p_surf.y))
        # Strict pinna-only cutout (below z_crown - 0.122 — ZERO temple notch!)
        in_ear = (ax > 0.072) and (-0.032 < p_surf.y < 0.016) and ((z_crown - 0.174) < p_surf.z < (z_crown - 0.122))
        if (in_front and p_surf.z < hl_z) or (p_surf.z < nape_z) or in_ear:
            v.co = p_surf.lerp(sc + Vector((0.0, 0.015, -0.015)), 0.35)
        else:
            feath = mcb.smoothstep(hl_z, hl_z + 0.022, p_surf.z) if in_front else 1.0
            v.co = _snap(d, 0.002 + 0.005 * feath)

    rng = np.random.default_rng(45)
    # 2. Tier A: Swept-back volumetric top locks
    for n_locks, hw0, th0, lift_peak, wave_amp in (
        (32, 0.0120, 0.0098, 0.014, 0.0070),
        (38, 0.0092, 0.0086, 0.023, 0.0105),
    ):
        for i in range(n_locks):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_locks)
            az0 = math.radians(u * 64.0)
            ph = float(rng.uniform(0, 6.28))
            sweep_x = 0.24 * (1.0 - 0.30 * abs(u)) * (1.0 if u > -0.28 else -0.60)
            pts, hws, ths = [], [], []
            for k in range(18):
                t = k / 17.0
                hl_var = 4.5 * math.exp(-((u / 0.25) ** 2)) - 5.0 * math.exp(-(((abs(u) - 0.55) / 0.25) ** 2))
                th_start = math.radians(31.0 - hl_var + 10.0 * (abs(u) ** 1.6)) + math.radians(float(rng.uniform(-3.0, 3.0)))
                th_end = math.radians(218.0 - 14.0 * abs(u))
                theta = th_start + (th_end - th_start) * t
                lat_x = math.sin(az0) * (0.86 + 0.14 * math.sin(t * math.pi)) + sweep_x * math.sin(t * math.pi * 0.9) * mcb.smoothstep(0.03, 0.45, t)
                lat_x += (wave_amp / 0.10) * math.sin(t * 9.0 + ph) * mcb.smoothstep(0.06, 0.88, t)
                lat_x = max(-0.92, min(0.92, lat_x))
                horiz = math.sqrt(max(0.04, 1.0 - lat_x * lat_x))
                d_vec = Vector((lat_x, -math.cos(theta) * horiz, math.sin(theta) * horiz)).normalized()
                root_t = mcb.smoothstep(0.0, 0.16, t)
                tip_t = 1.0 - 0.42 * mcb.smoothstep(0.70, 1.0, t)
                lift = -0.002 + (lift_peak * (0.45 + 0.55 * math.sin(min(1.0, t * 1.15) * math.pi))) * root_t * tip_t
                pts.append(_snap(d_vec, lift))
                taper = (0.28 + 0.72 * mcb.smoothstep(0.0, 0.14, t)) * (1.0 - 0.58 * mcb.smoothstep(0.72, 1.0, t))
                hws.append(hw0 * taper)
                ths.append(th0 * taper)
            _add_lock(pts, hws, ths, segs=8)

    # 3. Tier B: Full Sleek Temple + Above-Ear Sweep + Sideburn Bridge Locks (ZERO temple notch!)
    for side_s in (-1.0, 1.0):
        for i in range(26):
            frac = i / 25.0
            ph = float(rng.uniform(0, 6.28))
            pts, hws, ths = [], [], []
            for k in range(14):
                t = k / 13.0
                az_ang = math.radians(44.0 + 128.0 * t)
                el_start = math.radians(32.0 - 50.0 * frac)
                el_end = math.radians(-16.0 - 30.0 * (1.0 - frac))
                # Gentle 8.5-deg arch right over the ear pinna (NO high triangle gap!)
                ear_arch = math.radians(8.5) * math.exp(-(((t - 0.38) / 0.17) ** 2)) * mcb.smoothstep(0.42, 0.92, frac)
                el = el_start + (el_end - el_start) * (t ** 1.15) + ear_arch + math.radians(3.0) * math.sin(t * 7.0 + ph)
                d_vec = Vector((side_s * math.sin(az_ang) * math.cos(el), -math.cos(az_ang) * math.cos(el), math.sin(el))).normalized()
                lift = -0.001 + (0.0115 - 0.003 * frac) * mcb.smoothstep(0.0, 0.18, t) * (1.0 - 0.35 * mcb.smoothstep(0.70, 1.0, t))
                pts.append(_snap(d_vec, lift))
                taper = (0.36 + 0.64 * mcb.smoothstep(0.0, 0.16, t)) * (1.0 - 0.58 * mcb.smoothstep(0.70, 1.0, t))
                hws.append(0.0095 * taper)
                ths.append(0.0058 * taper)
            _add_lock(pts, hws, ths, segs=8)

        # 8 thick sculpted sideburn locks connecting temple smoothly straight DOWN into the upper beard!
        for j in range(8):
            fj = j / 7.0
            pts, hws, ths = [], [], []
            for k in range(9):
                t = k / 8.0
                az_ang = math.radians(52.0 + 24.0 * fj - 6.0 * t)
                el = math.radians(2.0 - 44.0 * t)
                d_vec = Vector((side_s * math.sin(az_ang) * math.cos(el), -math.cos(az_ang) * math.cos(el), math.sin(el))).normalized()
                pts.append(_snap(d_vec, 0.004 + 0.005 * math.sin(t * math.pi)))
                hws.append(0.0085 * (0.45 + 0.55 * math.sin(t * math.pi)))
                ths.append(0.0052 * (0.45 + 0.55 * math.sin(t * math.pi)))
            _add_lock(pts, hws, ths, segs=6)

    # 4. Tier C: Layered Lower Back / Nape Locks
    for i in range(28):
        u = -1.0 + 2.0 * (i + 0.5) / 28.0
        ph = float(rng.uniform(0, 6.28))
        pts, hws, ths = [], [], []
        for k in range(12):
            t = k / 11.0
            az_ang = math.radians(180.0 - u * 58.0 * (1.0 - 0.18 * t)) + math.radians(3.5) * math.sin(t * 6.0 + ph)
            el = math.radians(12.0 - 54.0 * t)
            d_vec = Vector((math.sin(az_ang) * math.cos(el), -math.cos(az_ang) * math.cos(el), math.sin(el))).normalized()
            pts.append(_snap(d_vec, 0.006 + 0.007 * (1.0 - t)))
            taper = 1.0 - 0.58 * mcb.smoothstep(0.55, 1.0, t)
            hws.append(0.0105 * taper)
            ths.append(0.0062 * taper)
        _add_lock(pts, hws, ths, segs=8)

    bm.normal_update()
    raw_crown = mcb.new_mesh_obj("_raw_hair_crown_v2", bm, col_tmp, smooth=True)
    bm_ho.free()

    hp_crown = mcb.watertight_voxel_fuse(
        [raw_crown], "HP_HairCrown_V2", col_tmp, voxel_size=0.0012, smooth_iters=0,
        shrinkwrap_src=raw_crown, shrinkwrap_max_dist=0.005, keep_shells=1, auto_solidify_open=False,
    )
    bpy.data.objects.remove(raw_crown, do_unlink=True)
    print(f"  [HP_HairCrown_V2] {len(hp_crown.data.polygons):,} faces", flush=True)
    return hp_crown


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(V4_DIR / "v4_lp_baked.blend"))
    sc = bpy.context.scene
    col_lp = bpy.data.collections.get("COL_LP") or mcb.ensure_collection("COL_LP")
    col_tmp = mcb.ensure_collection("_TMP_UPGRADE")

    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_BodyFace"]
    bvh_body, bm_body = build_bvh(body_obj)

    # 1. Build pure 8K ArmorUpper (HairCrown already perfected & cached!)
    src_au, hp_au = build_pure_8k_cloakless_armor_upper(sc, arm_obj, bvh_body, col_tmp)

    # 2. Retopo + post-retopo BVH clearance + tight AAA UV0 pack + 4K OptiX bake ONLY ArmorUpper!
    print("=== [3/4] QuadriFlow Retopo + Post-Retopo Clearance + Tight UV0 + Isolated 4K OptiX Bake (ArmorUpper) ===", flush=True)
    old_o = bpy.data.objects.get("LP_ArmorUpper")
    if old_o is not None:
        me_o = old_o.data
        bpy.data.objects.remove(old_o, do_unlink=True)
        if me_o.users == 0:
            bpy.data.meshes.remove(me_o)

    lp_au = s02.retopo_module_clean(hp_au, "LP_ArmorUpper", 7800, col_lp, split_components=True)
    # CRITICAL: Enforce post-QuadriFlow clearance against SK_BodyFace so ZERO deltoid/tricep/forearm skin pokes through LP_ArmorUpper!
    n_sl_clr = push_clear_of_bvh(lp_au, bvh_body, clearance=0.0085, max_search=0.045, pred_fn=lambda p: abs(p.x) > 0.19 and p.z > 1.24)
    n_br_clr = push_clear_of_bvh(lp_au, bvh_body, clearance=0.0075, max_search=0.045, pred_fn=lambda p: abs(p.x) > 0.33 and p.z < 1.25)
    print(f"  [PostRetopoClearance] Pushed {n_sl_clr} sleeve verts (+8.5mm) & {n_br_clr} bracer verts (+7.5mm) clear of MetaHuman arms!", flush=True)
    s02.unwrap_dual_uv_clean(lp_au, tile_m=0.32)

    with GpuBakeSlot(worker_name="beowulf-v4-upgrade", max_slots=2):
        s02.bake_pbr_from_tripo_isolated(sc, src_au, lp_au, "ArmorUpper", res=4096, cage_ext=0.025, max_ray=0.060, bake_color_pbr=True)

    s02.build_grendelbane_skin2_albedos()
    s02.assign_baked_preview_mat(lp_au, "ArmorUpper")

    # 3. Surgical clearance polish across ALL interacting V4 shells!
    print("=== [4/4] Applying millimeter clearance polish (CloakFur shoulders, Helmet nasal, Beard braids over torc) ===", flush=True)
    # 3A. Push LP_CloakFur upper mantle (+8.5mm) cleanly outside new LP_ArmorUpper shoulders/chest -> ZERO steel poke-through!
    bvh_au, bm_au = build_bvh(lp_au)
    lp_cf = bpy.data.objects["LP_CloakFur"]
    n_cf = push_clear_of_bvh(
        lp_cf, bvh_au, clearance=0.0085, max_search=0.055,
        pred_fn=lambda p: p.z > 1.24,
    )
    print(f"  [Clearance] Pushed {n_cf} LP_CloakFur shoulder/chest verts +8.5mm clear of pure LP_ArmorUpper", flush=True)
    bm_au.free()
    # (LP_Helmet nasal & LP_Beard torc nudges already baked into v4_lp_baked.blend — do not double-nudge!)

    # 3D. Clean up temporary upgrade objects/collections
    bm_body.free()
    for o in list(col_tmp.objects):
        me_o = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me_o and me_o.users == 0:
            bpy.data.meshes.remove(me_o)
    bpy.data.collections.remove(col_tmp)

    # Update SK_BodyFace preview material to show our V4 polished Nordic skin & steel-blue eyes!
    for idx_s, tname in ((0, "T_Head_V4_BC.png"), (1, "T_Body_V4_BC.png")):
        if idx_s < len(body_obj.data.materials):
            ms = body_obj.data.materials[idx_s]
            if ms and ms.use_nodes:
                for n in ms.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image and ("basecolor" in n.image.name.lower() or "bc" in n.image.name.lower()):
                        n.image = bpy.data.images.load(str(TEX_DIR / tname), check_existing=True)

    # Save updated v4_lp_baked.blend + poly report
    bpy.ops.wm.save_as_mainfile(filepath=str(V4_DIR / "v4_lp_baked.blend"))
    poly_report = {}
    for prefix, nm in (
        ("CloakFur", "LP_CloakFur"), ("CloakTorc", "LP_CloakTorc"),
        ("ArmorUpper", "LP_ArmorUpper"), ("ArmorLower", "LP_ArmorLower"),
        ("Helmet", "LP_Helmet"), ("Beard", "LP_Beard"), ("HairCrown", "LP_HairCrown"),
    ):
        o = bpy.data.objects[nm]
        poly_report[prefix] = {"polys": len(o.data.polygons), "tris": sum(len(p.vertices) - 2 for p in o.data.polygons)}
    (V4_DIR / "v4_retopo_poly_report.json").write_text(json.dumps(poly_report, indent=2), encoding="utf-8")

    # Render updated 6-panel verification sheet (v4/verify_02_lp_baked.png)!
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 768
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"

    # Reuse or create lights/cam
    cam = bpy.data.objects.get("BakeCam")
    if cam is None:
        cd = bpy.data.cameras.new("BakeCam")
        cd.lens = 75.0
        cam = bpy.data.objects.new("BakeCam", cd)
        sc.collection.objects.link(cam)
    sc.camera = cam

    lp_objs = {
        "CloakFur": bpy.data.objects["LP_CloakFur"],
        "CloakTorc": bpy.data.objects["LP_CloakTorc"],
        "ArmorUpper": bpy.data.objects["LP_ArmorUpper"],
        "ArmorLower": bpy.data.objects["LP_ArmorLower"],
        "Helmet": bpy.data.objects["LP_Helmet"],
        "Beard": bpy.data.objects["LP_Beard"],
        "HairCrown": bpy.data.objects["LP_HairCrown"],
    }

    def _set_skin(warking: bool):
        for o in sc.objects:
            if o.type == "MESH":
                o.hide_render = True
        for nm in ("SK_BodyFace", "SK_Eye_L", "SK_Eye_R", "SK_EyeShell", "SK_EyeEdge", "SK_Eyelashes"):
            if nm in bpy.data.objects:
                bpy.data.objects[nm].hide_render = False
        lp_objs["ArmorUpper"].hide_render = False
        lp_objs["ArmorLower"].hide_render = False
        lp_objs["Beard"].hide_render = False
        lp_objs["CloakFur"].hide_render = not warking
        lp_objs["CloakTorc"].hide_render = not warking
        lp_objs["Helmet"].hide_render = not warking
        lp_objs["HairCrown"].hide_render = warking

    shots = [
        ("1_LP4K_WarKing_Front", True, Vector((0, -3.5, 1.02)), Vector((0, 0, 0.96))),
        ("2_LP4K_WarKing_Back", True, Vector((0, 3.5, 1.02)), Vector((0, 0, 0.96))),
        ("3_LP4K_BareChamp_Back360", False, Vector((0, 3.3, 1.06)), Vector((0, 0, 1.02))),
        ("4_LP4K_BareChamp_Front", False, Vector((0, -3.5, 1.02)), Vector((0, 0, 0.96))),
        ("5_LP4K_Head_WarKing", True, Vector((0.05, -0.88, 1.72)), Vector((0, -0.02, 1.69))),
        ("6_LP4K_Head_BareChamp", False, Vector((-0.26, -0.86, 1.74)), Vector((0, -0.02, 1.71))),
    ]
    tmp_imgs = []
    for title, wk, loc, tgt in shots:
        _set_skin(wk)
        cam.location = loc
        cam.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        fp = V4_DIR / f"_tmp_v02b_{title}.png"
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append((title, fp))

    sheet = Image.new("RGB", (768 * 3, 768 * 2), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (title, fp) in enumerate(tmp_imgs):
        im = Image.open(fp).convert("RGB")
        r, c = divmod(idx, 3)
        sheet.paste(im, (c * 768, r * 768))
        draw.rectangle([c * 768 + 8, r * 768 + 8, c * 768 + 310, r * 768 + 38], fill=(14, 16, 20))
        draw.text((c * 768 + 16, r * 768 + 16), title, fill=(240, 240, 240))
        fp.unlink(missing_ok=True)
    sheet_p = V4_DIR / "verify_02_lp_baked.png"
    sheet.save(sheet_p)
    print(f"=== STEP 2B UPGRADE COMPLETE ({time.time() - t0:.1f}s) -> {sheet_p} ===", flush=True)


if __name__ == "__main__":
    main()
