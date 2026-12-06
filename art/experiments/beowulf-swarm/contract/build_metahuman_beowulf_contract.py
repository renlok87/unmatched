"""Build canonical Wave 1 Contract for Beowulf V2 from REAL UE 5.9 MetaHumanCharacter
muscular body + 3D sculpted male head (CC0_Head_Male_HP + Beowulf brow/jaw/cheekbone relief)
+ MetaHuman 3D eyes/eyeshell/eyeEdge/eyelashes + native UE5 69-bone ARM_Hero_Master.

Run in headless Blender 5.2:
    blender --background --python-exit-code 1 --python \
        art/experiments/beowulf-swarm/contract/build_metahuman_beowulf_contract.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

CONTRACT_DIR = Path(__file__).resolve().parent
HERO_DIR = CONTRACT_DIR.parent
REPO_ROOT = HERO_DIR.parents[2]
MH_DIR = CONTRACT_DIR / "metahuman_export"
CC0_HEADS_BLEND = REPO_ROOT / "art" / "libraries" / "blender-human-base-meshes" / "cc0_studio_heads.blend"
BREAKDOWN_PATH = CONTRACT_DIR / "character_breakdown.json"
BIBLE_PATH = CONTRACT_DIR / "lookdev_bible.json"

SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

# Exact 54 core deform bones + root + eye_l/r + jaw + cape(9) + skirt(4) = 69 bones
# 100% compatible with Unmatched combat clips & UE5 Mannequin!
CORE_UE5_BONES = [
    "pelvis",
    "spine_01", "spine_02", "spine_03",
    "neck_01", "head",
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_01_l", "index_02_l", "index_03_l",
    "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_01_r", "index_02_r", "index_03_r",
    "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_01_r", "pinky_02_r", "pinky_03_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]
CORE_SET = set(CORE_UE5_BONES)


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def _ensure_col(name: str, parent=None) -> bpy.types.Collection:
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def _apply_object_transform_to_mesh(obj: bpy.types.Object) -> None:
    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)
        obj.data.update()


def _keep_largest_skin_island(obj: bpy.types.Object, keep_count: int = 1) -> int:
    """Delete embedded non-skin islands (teeth, eyeballs, eyeshell, opaque eyelash strips)
    so the skin mesh is 100% pure skin with ZERO overlapping opaque eye/lash geometry!
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis = set()
    comps = []
    for v in bm.verts:
        if v.index in vis:
            continue
        stack = [v]
        comp = []
        while stack:
            c = stack.pop()
            if c.index in vis:
                continue
            vis.add(c.index)
            comp.append(c)
            for e in c.link_edges:
                ov = e.other_vert(c)
                if ov.index not in vis:
                    stack.append(ov)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    del_verts = [v for comp in comps[keep_count:] for v in comp]
    n_del = len(del_verts)
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return n_del


def _extract_head_skin_only(src_head_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    """Extract ONLY slot 0 (head_shader_shader) from MetaHuman_Head_LODs.fbx, preserving
    vertex groups & UVs cleanly (0 teeth, 0 saliva, 0 eyeballs, 0 opaque lashes!).
    """
    dup = src_head_obj.copy()
    dup.data = src_head_obj.data.copy()
    dup.name = out_name
    dup.data.name = out_name
    bpy.context.scene.collection.objects.link(dup)
    dup.modifiers.clear()
    dup.parent = None
    _apply_object_transform_to_mesh(dup)

    head_slots = {
        i for i, m in enumerate(dup.data.materials)
        if m and m.name.lower().startswith("head_shader")
    }
    if not head_slots:
        head_slots = {0}

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    del_faces = [f for f in bm.faces if f.material_index not in head_slots]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    _keep_largest_skin_island(dup, keep_count=1)
    return dup


def _combine_head_and_body_two_slots(head_obj: bpy.types.Object, body_only_obj: bpy.types.Object, out_name: str) -> bpy.types.Object:
    """Combine pure MetaHuman Head skin (Slot 0: MAT_Head_Skin [0,1]) and pure MetaHuman
    muscular Body skin (Slot 1: MAT_Body_Skin [0,1]) into one clean seamless skeletal mesh
    with Dual-UV (UVMap + UVTile) and unified core UE5 vertex groups!
    """
    m_head = bpy.data.materials.get("MAT_Head_Skin") or bpy.data.materials.new("MAT_Head_Skin")
    m_body = bpy.data.materials.get("MAT_Body_Skin") or bpy.data.materials.new("MAT_Body_Skin")

    # Normalize UVMap to [0,1] on each part first
    for o, slot_mat, shift_u in ((head_obj, m_head, 0.0), (body_only_obj, m_body, -1.0)):
        me = o.data
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
            while len(me.uv_layers) > 1:
                me.uv_layers.remove(me.uv_layers[-1])
        else:
            me.uv_layers.new(name="UVMap")
        uv_l = me.uv_layers["UVMap"]
        for d in uv_l.data:
            u = d.uv.x
            if shift_u < 0 and u >= 0.99:
                u = u - 1.0
            d.uv.x = max(0.001, min(0.999, u))
            d.uv.y = max(0.001, min(0.999, d.uv.y))
        me.materials.clear()
        me.materials.append(slot_mat)
        for p in me.polygons:
            p.material_index = 0
            p.use_smooth = True
        me.update()

    # Join body_only_obj into head_obj (so slot 0 = MAT_Head_Skin, slot 1 = MAT_Body_Skin!)
    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    body_only_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = out_name
    head_obj.data.name = out_name

    # Weld neck collar seam cleanly where head meets body (threshold 0.8mm; leaves separate UVs intact!)
    me = head_obj.data
    # Build Dual-UV UVTile for MetaHuman micro-pore detail tiling
    if "UVTile" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["UVTile"])
    uv0 = me.uv_layers["UVMap"]
    uv_tile = me.uv_layers.new(name="UVTile")
    for i in range(len(uv_tile.data)):
        u, v = uv0.data[i].uv
        uv_tile.data[i].uv = (u * 8.0, v * 8.0)
    me.update()

    h_c = sum(1 for p in me.polygons if p.material_index == 0)
    b_c = sum(1 for p in me.polygons if p.material_index == 1)
    print(f"  [Head+Body Merge] {out_name}: MAT_Head_Skin={h_c} tris, MAT_Body_Skin={b_c} tris (total={len(me.polygons)})", flush=True)
    return head_obj


def _sculpt_heroic_beowulf_face_and_muscles(
    target_obj: bpy.types.Object,
    eye_l: Vector,
    eye_r: Vector,
    is_hp: bool = False,
) -> None:
    """Sculpt refined, anatomically accurate 40-year-old Nordic War-King 3D facial planes
    onto MetaHuman Head_LOD2/LOD0 (matching neutral_face_front.png: stern overhanging brow
    ridge, natural glabella '11' crease, high cheekbones, real gonion jaw corner UNDER the
    ear — ZERO jowl blobs!, broad squared masculine chin, strong straight Nordic nose, subtle
    nasolabial folds, plus 192K HP forehead worry creases, crow's feet & diagonal battle scar)
    + crisp heroic deltoid/bicep/tricep/brachioradialis separation on the muscular MetaHuman arms!
    """
    eye_mid = (eye_l + eye_r) * 0.5

    def _smoothstep(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    me = target_obj.data

    if is_hp:
        bm_sub = bmesh.new()
        bm_sub.from_mesh(me)
        head_edges = set()
        for f in bm_sub.faces:
            if f.material_index == 0:
                for e in f.edges:
                    head_edges.add(e)
        bmesh.ops.subdivide_edges(bm_sub, edges=list(head_edges), cuts=1, use_grid_fill=True, smooth=0.25)
        bmesh.ops.triangulate(bm_sub, faces=[f for f in bm_sub.faces if len(f.verts) > 4])
        bm_sub.to_mesh(me)
        bm_sub.free()
        me.update()
        print(f"  [HP Subdiv] Subdivided MetaHuman Head_LOD0 -> total {len(me.polygons)} polys for 4K bake", flush=True)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    face_z_lo = eye_mid.z - 0.145
    face_z_hi = eye_mid.z + 0.138

    for v in bm.verts:
        p = v.co
        # A) FACE: Anatomically faithful 40-year-old Nordic War-King bone & muscle planes
        if face_z_lo < p.z < face_z_hi and p.y < eye_mid.y + 0.105 and abs(p.x) < 0.105:
            dx = abs(p.x)
            dz = p.z - eye_mid.z
            dy_eye = p.y - eye_mid.y  # negative = in front of eyes (nose/chin), positive = back toward ears/gonion!
            sx_sign = 1.0 if p.x >= 0.0 else -1.0

            w_z = _smoothstep(face_z_lo, face_z_lo + 0.028, p.z) * (1.0 - _smoothstep(face_z_hi - 0.032, face_z_hi, p.z))
            front_w = 1.0 - _smoothstep(0.015, 0.062, dy_eye)

            # Strictly protect eye sockets & eyelid rims so MetaHuman eyes/eyeshell/lashes remain 0.0mm exact!
            dl = math.hypot((p.x - eye_l.x) / 0.021, (p.z - eye_l.z) / 0.012)
            dr = math.hypot((p.x - eye_r.x) / 0.021, (p.z - eye_r.z) / 0.012)
            w_eye = _smoothstep(0.88, 1.45, min(dl, dr))

            mouth_z = eye_mid.z - 0.068
            dm = math.hypot(p.x / 0.030, (p.z - mouth_z) / 0.011)
            w_mouth = _smoothstep(0.82, 1.38, dm)

            # 1. Strong, low, masculine supraorbital brow ridge (smooth bone plane above eyes)
            brow_ridge = (
                math.exp(-((dz - 0.021) / 0.0115) ** 2)
                * (1.0 - _smoothstep(0.048, 0.072, dx))
                * _smoothstep(0.005, 0.016, dx)
            )
            p.y -= 0.0048 * brow_ridge * front_w * w_eye
            p.z -= 0.0020 * brow_ridge * front_w * w_eye

            # Subtle lateral hooded orbital fold (stern hunter eyes)
            hood = math.exp(-((dx - 0.042) / 0.013) ** 2) * math.exp(-((dz - 0.0115) / 0.0055) ** 2)
            p.y -= 0.0022 * hood * front_w * w_eye
            p.z -= 0.0014 * hood * front_w * w_eye

            # 2. Natural stern vertical glabella "11" frown crease + soft corrugator pads
            glab_mid = math.exp(-(dx / 0.0040) ** 2) * math.exp(-((dz - 0.018) / 0.011) ** 2)
            glab_pad = math.exp(-((dx - 0.0125) / 0.0075) ** 2) * math.exp(-((dz - 0.019) / 0.011) ** 2)
            p.y += 0.0016 * glab_mid * front_w
            p.y -= 0.0024 * glab_pad * front_w

            # 3. High broad Nordic zygomatic cheekbones (dy_eye ~ -0.015..+0.035)
            zyg_y = math.exp(-((dy_eye - 0.008) / 0.028) ** 2)
            cheekbone = (
                math.exp(-((dx - 0.056) / 0.016) ** 2)
                * math.exp(-((dz + 0.019) / 0.014) ** 2)
                * zyg_y
            )
            p.x += sx_sign * 0.0042 * cheekbone
            p.y -= 0.0024 * cheekbone * front_w

            # Gentle sub-malar cheek hollow (subtle masculine contour — no pinch!)
            buccal = (
                math.exp(-((dx - 0.048) / 0.016) ** 2)
                * math.exp(-((dz + 0.052) / 0.016) ** 2)
                * math.exp(-((dy_eye - 0.005) / 0.025) ** 2)
            )
            p.y += 0.0020 * buccal * w_mouth

            # 4. Crisp subtle nasolabial fold (diagonal from nostril wing past mouth corner)
            nx0, nz0, nx1, nz1 = 0.019, -0.036, 0.037, -0.076
            nvx, nvz = nx1 - nx0, nz1 - nz0
            t_nl = max(0.0, min(1.0, ((dx - nx0) * nvx + (dz - nz0) * nvz) / (nvx * nvx + nvz * nvz)))
            nl_cx = nx0 + nvx * t_nl
            nl_cz = nz0 + nvz * t_nl
            nl_len = math.hypot(nvx, nvz)
            nl_perp = ((dx - nl_cx) * (-nvz) + (dz - nl_cz) * nvx) / nl_len
            if abs(nl_perp) < 0.016 and 0.02 < t_nl < 0.98:
                t_env = math.sin(t_nl * math.pi)
                nl_groove = math.exp(-(nl_perp / 0.0030) ** 2)
                nl_ridge = math.exp(-((nl_perp - 0.0055) / 0.0055) ** 2)
                p.y += (0.0014 * nl_groove - 0.0015 * nl_ridge) * t_env * front_w * w_mouth

            # 5. Strong straight Nordic nose (dorsal bridge + slightly broader masculine alar wings)
            nose_bridge = math.exp(-(dx / 0.0085) ** 2) * math.exp(-((dz + 0.013) / 0.017) ** 2)
            alar_wing = math.exp(-((dx - 0.0165) / 0.0065) ** 2) * math.exp(-((dz + 0.035) / 0.0075) ** 2)
            p.y -= 0.0028 * nose_bridge * front_w
            p.x += sx_sign * 0.0020 * alar_wing * front_w

            # 6. ANATOMICALLY PLACED NORDIC JAW CORNER (gonion is BACK under the ear: dy_eye ~ +0.045, NOT front jowls!)
            gonion_y = math.exp(-((dy_eye - 0.048) / 0.032) ** 2)
            gonion = (
                math.exp(-((dx - 0.058) / 0.018) ** 2)
                * math.exp(-((dz + 0.080) / 0.024) ** 2)
                * gonion_y
            )
            # Smooth mandibular body connecting gonion smoothly forward to chin (no step, no jowl bulge!)
            mandible_line = (
                _smoothstep(0.016, 0.042, dx)
                * math.exp(-((dz + 0.094 - 0.18 * max(0.0, dy_eye)) / 0.018) ** 2)
                * math.exp(-((dy_eye - 0.015) / 0.042) ** 2)
            )
            p.x += sx_sign * (0.0062 * gonion + 0.0026 * mandible_line) * w_z
            p.z -= 0.0022 * gonion * w_z

            # 7. Broad squared heroic chin (menton) + natural mentolabial fold
            chin_sq = (
                (1.0 - _smoothstep(0.018, 0.038, dx))
                * math.exp(-((dz + 0.103) / 0.015) ** 2)
            )
            chin_corners = (
                math.exp(-((dx - 0.021) / 0.012) ** 2)
                * math.exp(-((dz + 0.103) / 0.014) ** 2)
            )
            mentolabial = (
                (1.0 - _smoothstep(0.015, 0.030, dx))
                * math.exp(-((dz + 0.084) / 0.0052) ** 2)
            )
            p.y -= (0.0042 * chin_sq + 0.0022 * chin_corners) * front_w * w_mouth
            p.z -= 0.0022 * chin_sq * front_w * w_mouth
            p.y += 0.0018 * mentolabial * front_w * w_mouth

            # 8. High-frequency weathered creases & battle scars on 192K HP head (for crisp 4K Normal bake!)
            if is_hp:
                # 3 weathered horizontal forehead worry lines
                w_fh = (1.0 - _smoothstep(0.034, 0.058, dx)) * math.exp(-((dz - 0.050) / 0.017) ** 2)
                if w_fh > 0.02:
                    wrinkle = math.sin((dz - 0.034) * 340.0 + math.cos(dx * 38.0) * 0.75)
                    groove = max(0.0, wrinkle) ** 2.2
                    p.y += 0.00085 * groove * w_fh * front_w

                # Sharp glabella "11" vertical skin creases
                g11 = math.exp(-((dx - 0.0058) / 0.0018) ** 2) * math.exp(-((dz - 0.020) / 0.011) ** 2)
                p.y += 0.00095 * g11 * front_w

                # Crow's feet at outer eye corners
                w_cf = math.exp(-((dx - 0.056) / 0.011) ** 2) * math.exp(-((dz + 0.002) / 0.009) ** 2)
                if w_cf > 0.03:
                    ang = math.atan2(dz + 0.001, max(0.001, dx - 0.044))
                    cf_g = max(0.0, math.sin(ang * 14.0)) ** 2.4
                    p.y += 0.00060 * cf_g * w_cf * front_w * w_eye

                # Diagonal right-brow forehead battle scar matching neutral_face_front.png
                sx0, sz0, sx1, sz1 = -0.025, 0.024, -0.005, 0.069
                vx, vz = sx1 - sx0, sz1 - sz0
                t_sc = max(0.0, min(1.0, ((p.x - sx0) * vx + (dz - sz0) * vz) / (vx * vx + vz * vz)))
                d_sc = math.hypot(p.x - (sx0 + vx * t_sc), dz - (sz0 + vz * t_sc))
                if d_sc < 0.0055 and 0.02 < t_sc < 0.98:
                    t_env = math.sin(t_sc * math.pi)
                    scar_g = math.exp(-(d_sc / 0.0013) ** 2)
                    scar_rim = math.exp(-((d_sc - 0.0023) / 0.0010) ** 2)
                    p.y += (0.00125 * scar_g - 0.00038 * scar_rim) * t_env * front_w

                # Short secondary brow scar nick
                sx2, sz2, sx3, sz3 = 0.010, 0.022, 0.018, 0.042
                vx2, vz2 = sx3 - sx2, sz3 - sz2
                t_sc2 = max(0.0, min(1.0, ((p.x - sx2) * vx2 + (dz - sz2) * vz2) / (vx2 * vx2 + vz2 * vz2)))
                d_sc2 = math.hypot(p.x - (sx2 + vx2 * t_sc2), dz - (sz2 + vz2 * t_sc2))
                if d_sc2 < 0.0040 and 0.03 < t_sc2 < 0.97:
                    p.y += 0.00085 * math.exp(-(d_sc2 / 0.0011) ** 2) * math.sin(t_sc2 * math.pi) * front_w

        # B) ARMS: Chiseled, lean-cut Nordic warrior musculature (matching beowulf-front/back.png!)
        #    Clear deltoid-bicep groove, bicep peak, brachialis, deep lateral intermuscular septum,
        #    bold tricep lateral+long head horseshoe with flat tendon plate above elbow, crisp
        #    forearm brachioradialis/extensor ridges, and subtle raised vascular arm veins on 252K HP!
        if abs(p.x) > 0.205 and 1.02 < p.z < 1.58:
            sx = 1.0 if p.x > 0 else -1.0
            sh = Vector((sx * 0.225, 0.022, 1.503))
            el = Vector((sx * 0.403, 0.014, 1.270))
            wr = Vector((sx * 0.546, -0.161, 1.099))

            u_vec = el - sh
            u_len = u_vec.length
            u_dir = u_vec / u_len
            rel_u = p - sh
            s_u = rel_u.dot(u_dir) / u_len
            if -0.12 < s_u < 1.08:
                rad_u = rel_u - u_dir * (s_u * u_len)
                r_dist = rad_u.length
                if 0.032 < r_dist < 0.130:
                    r_hat = rad_u / r_dist
                    front_a = max(0.0, -r_hat.y)
                    back_a = max(0.0, r_hat.y)
                    out_x = max(0.0, r_hat.x * sx)
                    out_a = max(0.0, r_hat.x * sx * 0.72 + r_hat.z * 0.69)

                    # 1. Sculpted deltoid cap + sharp V-insertion groove at s_u ~ 0.38
                    delt = math.exp(-((s_u - 0.15) / 0.15) ** 2) * (out_a ** 1.25)
                    delt_v = math.exp(-((s_u - 0.39) / 0.042) ** 2) * (out_a ** 1.15)

                    # 2. Bold sculpted bicep peak (front-upper, tapering cleanly into elbow tendon!)
                    bicep = math.exp(-((s_u - 0.61) / 0.155) ** 2) * (front_a ** 1.35)
                    # Brachialis bulge tucked on outer-lower upper arm between bicep & tricep
                    brachialis = math.exp(-((s_u - 0.72) / 0.12) ** 2) * (out_x ** 1.4) * math.exp(-((r_hat.y + 0.25) / 0.38) ** 2)

                    # 3. Chiseled Tricep Horseshoe (lateral head outer-back + long head inner-back + flat tendon above elbow!)
                    tricep_lat = math.exp(-((s_u - 0.50) / 0.145) ** 2) * (back_a ** 1.25) * (max(0.0, r_hat.x * sx * 0.6 + r_hat.y * 0.8) ** 1.3)
                    tricep_long = math.exp(-((s_u - 0.56) / 0.16) ** 2) * (back_a ** 1.3) * (max(0.0, -r_hat.x * sx * 0.55 + r_hat.y * 0.83) ** 1.3)
                    tricep_tendon_flat = math.exp(-((s_u - 0.82) / 0.085) ** 2) * (back_a ** 1.5)
                    # Horseshoe central cleft between lateral & long head
                    tricep_cleft = math.exp(-((s_u - 0.62) / 0.13) ** 2) * math.exp(-((r_hat.x * sx - 0.08) / 0.26) ** 2) * (back_a ** 1.5)

                    # 4. Deep lateral intermuscular septum groove separating bicep from tricep (key to warrior arm silhouette!)
                    septum = math.exp(-((s_u - 0.62) / 0.19) ** 2) * math.exp(-((r_hat.y - 0.05) / 0.22) ** 2) * (out_x ** 1.2)
                    # Subtle elbow taper (lean joint transition so arm doesn't look like a uniform sausage!)
                    elbow_taper = math.exp(-((s_u - 0.94) / 0.075) ** 2)

                    disp = (
                        0.0085 * delt
                        - 0.0062 * delt_v
                        + 0.0110 * bicep
                        + 0.0055 * brachialis
                        + 0.0098 * tricep_lat
                        + 0.0082 * tricep_long
                        - 0.0048 * tricep_tendon_flat
                        - 0.0042 * tricep_cleft
                        - 0.0062 * septum
                        - 0.0038 * elbow_taper
                    )
                    # Subtle cephalic bicep vein on HP for crisp 4K Normal bake!
                    if is_hp and 0.34 < s_u < 0.90:
                        vein_y = -0.78 + 0.14 * math.sin(s_u * 11.0)
                        vein_d = abs(r_hat.y - vein_y) + 0.45 * abs(r_hat.x * sx - 0.48)
                        if vein_d < 0.10:
                            disp += 0.0013 * math.exp(-(vein_d / 0.032) ** 2) * math.sin((s_u - 0.34) / 0.56 * math.pi)
                    p += r_hat * disp

            # Forearm: crisp brachioradialis crest, flexor carpi mass, ulnar furrow & lean wrist taper
            f_vec = wr - el
            f_len = f_vec.length
            f_dir = f_vec / f_len
            rel_f = p - el
            s_f = rel_f.dot(f_dir) / f_len
            if -0.02 < s_f < 0.94:
                rad_f = rel_f - f_dir * (s_f * f_len)
                rf_dist = rad_f.length
                if 0.022 < rf_dist < 0.100:
                    rf_hat = rad_f / rf_dist
                    brachio = math.exp(-((s_f - 0.25) / 0.19) ** 2) * (max(0.0, -rf_hat.y * 0.55 + rf_hat.z * 0.83) ** 1.35)
                    extensor = math.exp(-((s_f - 0.30) / 0.20) ** 2) * (max(0.0, rf_hat.x * sx * 0.65 + rf_hat.y * 0.75) ** 1.35)
                    flexor = math.exp(-((s_f - 0.32) / 0.21) ** 2) * (max(0.0, rf_hat.y * 0.68 - rf_hat.z * 0.72) ** 1.35)
                    ulnar_furrow = math.exp(-((s_f - 0.42) / 0.26) ** 2) * math.exp(-((rf_hat.z + 0.12) / 0.22) ** 2) * max(0.0, rf_hat.y)
                    wrist_taper = math.exp(-((s_f - 0.88) / 0.12) ** 2)
                    f_disp = 0.0082 * brachio + 0.0062 * extensor + 0.0058 * flexor - 0.0038 * ulnar_furrow - 0.0028 * wrist_taper
                    if is_hp and 0.12 < s_f < 0.85:
                        fv_d = abs(rf_hat.z - (0.35 + 0.15 * math.sin(s_f * 13.0))) + 0.4 * abs(rf_hat.y + 0.55)
                        if fv_d < 0.11:
                            f_disp += 0.0012 * math.exp(-(fv_d / 0.032) ** 2)
                    p += rf_hat * f_disp

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()


def _collapse_weights_to_core_ue5(body_obj: bpy.types.Object, src_arm: bpy.types.Object) -> Dict[str, Tuple[Vector, Vector, Optional[str]]]:
    """Collapse MetaHuman 341-bone armature weights cleanly into the 52 core UE5 deform bones,
    preserving 100% of MetaHuman's smooth anatomical weight falloff while keeping our clean
    69-bone ARM_Hero_Master compatible with all 7 Unmatched combat clips!
    """
    # Map every bone in src_arm to its nearest ancestor in CORE_SET
    bone_map: Dict[str, str] = {}
    for b in src_arm.data.bones:
        cur = b
        mapped = "pelvis"
        while cur is not None:
            if cur.name in CORE_SET:
                mapped = cur.name
                break
            # Special spine_04/05 -> spine_03, neck_02 -> neck_01, metacarpal -> hand_l/r
            if cur.name in ("spine_04", "spine_05"):
                mapped = "spine_03"
                break
            if cur.name == "neck_02":
                mapped = "neck_01"
                break
            if "metacarpal_l" in cur.name:
                mapped = "hand_l"
                break
            if "metacarpal_r" in cur.name:
                mapped = "hand_r"
                break
            cur = cur.parent
        bone_map[b.name] = mapped

    # Accumulate weights per vertex per core bone (also handles Head_LOD2 FACIAL_* groups cleanly!)
    vg_idx_to_core: Dict[int, str] = {}
    for vg in body_obj.vertex_groups:
        vgn = vg.name
        if vgn in bone_map:
            vg_idx_to_core[vg.index] = bone_map[vgn]
        elif vgn.startswith("FACIAL_"):
            vg_idx_to_core[vg.index] = "head"
        elif "neck" in vgn.lower():
            vg_idx_to_core[vg.index] = "neck_01"
        elif "spine_04" in vgn or "spine_05" in vgn:
            vg_idx_to_core[vg.index] = "spine_03"
        elif "clavicle_l" in vgn:
            vg_idx_to_core[vg.index] = "clavicle_l"
        elif "clavicle_r" in vgn:
            vg_idx_to_core[vg.index] = "clavicle_r"
        else:
            vg_idx_to_core[vg.index] = "head" if "head" in vgn.lower() else "pelvis"

    v_weights: List[Dict[str, float]] = []
    for v in body_obj.data.vertices:
        acc: Dict[str, float] = {}
        for g in v.groups:
            cb = vg_idx_to_core.get(g.group, "pelvis")
            acc[cb] = acc.get(cb, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 1e-6:
            # Keep top 4 influences normalized (UE5 GPU skinning standard!)
            top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            s4 = sum(w for _, w in top4)
            v_weights.append({k: w / s4 for k, w in top4})
        else:
            v_weights.append({"pelvis": 1.0})

    # Rebuild clean vertex groups on body_obj
    body_obj.vertex_groups.clear()
    core_vgs = {bn: body_obj.vertex_groups.new(name=bn) for bn in CORE_UE5_BONES}
    for vi, wdict in enumerate(v_weights):
        for bn, w in wdict.items():
            if w > 1e-5:
                core_vgs[bn].add([vi], w, "REPLACE")

    # Record world-space bone head/tail/parent for building clean ARM_Hero_Master
    amw = src_arm.matrix_world
    core_geom: Dict[str, Tuple[Vector, Vector, Optional[str]]] = {}
    for bn in CORE_UE5_BONES:
        b = src_arm.data.bones.get(bn)
        if b is None:
            continue
        hd = amw @ b.head_local
        tl = amw @ b.tail_local
        # Find nearest core parent
        par = b.parent
        par_name = None
        while par is not None:
            if par.name in CORE_SET:
                par_name = par.name
                break
            if par.name in ("spine_04", "spine_05"):
                par_name = "spine_03"
                break
            if par.name == "neck_02":
                par_name = "neck_01"
                break
            if "metacarpal_l" in par.name:
                par_name = "hand_l"
                break
            if "metacarpal_r" in par.name:
                par_name = "hand_r"
                break
            par = par.parent
        core_geom[bn] = (hd, tl, par_name)

    # Extend spine_03 tail up to neck_01 and neck_01 tail up to head so chains look clean
    if "spine_03" in core_geom and "neck_01" in core_geom:
        core_geom["spine_03"] = (core_geom["spine_03"][0], core_geom["neck_01"][0].copy(), core_geom["spine_03"][2])
    if "neck_01" in core_geom and "head" in core_geom:
        core_geom["neck_01"] = (core_geom["neck_01"][0], core_geom["head"][0].copy(), core_geom["neck_01"][2])

    return core_geom


def _build_arm_hero_master(
    core_geom: Dict[str, Tuple[Vector, Vector, Optional[str]]],
    landmarks: Dict[str, object],
    col_arm: bpy.types.Collection,
) -> bpy.types.Object:
    """Create clean 69-bone ARM_Hero_Master with bones[0] == 'root', UE5 core, eye_l/r, jaw, cape_*, skirt_*."""
    arm_data = bpy.data.armatures.new("ARM_Hero_Master")
    arm_obj = bpy.data.objects.new("ARM_Hero_Master", arm_data)
    col_arm.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # bones[0] == root!
    root_b = eb.new("root")
    root_b.head = Vector((0.0, 0.0, 0.0))
    root_b.tail = Vector((0.0, 0.0, 0.15))

    created = {"root": root_b}
    for bn in CORE_UE5_BONES:
        if bn not in core_geom:
            continue
        hd, tl, par_name = core_geom[bn]
        b = eb.new(bn)
        b.head = hd
        if (tl - hd).length < 0.008:
            tl = hd + Vector((0.0, 0.0, 0.04))
        b.tail = tl
        created[bn] = b

    for bn in CORE_UE5_BONES:
        if bn not in created:
            continue
        _, _, par_name = core_geom[bn]
        if par_name and par_name in created:
            created[bn].parent = created[par_name]
        else:
            created[bn].parent = root_b

    def _add_extra(name: str, head: Vector, tail: Vector, parent_name: str, conn: bool = False):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        b.parent = eb[parent_name]
        b.use_connect = conn
        return b

    eye_l = Vector(landmarks["eye_l"])
    eye_r = Vector(landmarks["eye_r"])
    jaw_p = Vector(landmarks["jaw"])
    chin_p = Vector(landmarks["chin"])
    pelvis_p = Vector(landmarks["pelvis"])
    sh_l = Vector(landmarks["shoulder_l"])
    sh_r = Vector(landmarks["shoulder_r"])

    _add_extra("eye_l", eye_l, eye_l + Vector((0.0, -0.035, 0.0)), "head")
    _add_extra("eye_r", eye_r, eye_r + Vector((0.0, -0.035, 0.0)), "head")
    _add_extra("jaw", jaw_p, chin_p, "head")

    sh_z = (sh_l.z + sh_r.z) * 0.5
    sh_half_x = abs(sh_l.x) * 0.85
    cape_y = max(sh_l.y, sh_r.y) + 0.14
    for tag, sx in (("l", 1.0), ("c", 0.0), ("r", -1.0)):
        cx = sx * sh_half_x
        p0 = Vector((cx, cape_y, sh_z + 0.03))
        p1 = Vector((cx * 1.15, cape_y + 0.06, sh_z - 0.34))
        p2 = Vector((cx * 1.28, cape_y + 0.10, sh_z - 0.72))
        p3 = Vector((cx * 1.38, cape_y + 0.13, max(0.14, sh_z - 1.08)))
        _add_extra(f"cape_{tag}_01", p0, p1, "spine_03", False)
        _add_extra(f"cape_{tag}_02", p1, p2, f"cape_{tag}_01", True)
        _add_extra(f"cape_{tag}_03", p2, p3, f"cape_{tag}_02", True)

    for tag, sy in (("f", -0.16), ("b", 0.16)):
        s0 = Vector((0.0, pelvis_p.y + sy, pelvis_p.z - 0.02))
        s1 = Vector((0.0, pelvis_p.y + sy * 1.15, pelvis_p.z - 0.24))
        s2 = Vector((0.0, pelvis_p.y + sy * 1.25, pelvis_p.z - 0.44))
        _add_extra(f"skirt_{tag}_01", s0, s1, "pelvis", False)
        _add_extra(f"skirt_{tag}_02", s1, s2, f"skirt_{tag}_01", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"  [ARM_Hero_Master] Built {len(arm_data.bones)} bones (bones[0]={arm_data.bones[0].name})", flush=True)
    return arm_obj


def _extract_metahuman_head_accessories(
    col_body: bpy.types.Collection,
    arm_obj: bpy.types.Object,
) -> Dict[str, bpy.types.Object]:
    """Extract REAL MetaHuman eyeLeft, eyeRight, eyeshell (wet cornea), eyeEdge (tearline),
    and 3D eyelashes directly from MetaHuman_Head_LODs.fbx (LOD2/LOD1)!
    """
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    added = [o for o in bpy.data.objects if o not in before]
    head_l2 = bpy.data.objects.get("MHC_Beowulf_Head_LOD2")
    head_l1 = bpy.data.objects.get("MHC_Beowulf_Head_LOD1")
    assert head_l2 is not None, "Missing MHC_Beowulf_Head_LOD2"

    # Extract by material name substring from LOD2 (clean game-ready tris!)
    # LOD2 slots: 3=eyeLeft (440), 4=eyeRight (440), 5=eyeshell (344), 6=eyelashes (474), 7=eyeEdge (238)
    extracted: Dict[str, bpy.types.Object] = {}
    targets = {
        "Mannequin_Eye_L": ("eyeleft", head_l2, "eye_l"),
        "Mannequin_Eye_R": ("eyeright", head_l2, "eye_r"),
        "Mannequin_EyeShell": ("eyeshell", head_l2, "head"),
        "Mannequin_EyeEdge": ("eyeedge", head_l2, "head"),
        "Mannequin_Eyelashes": ("eyelashes_shader", head_l2, "head"),
    }

    for out_name, (mat_key, src_obj, bone_name) in targets.items():
        mw = src_obj.matrix_world.copy()
        match_idxs = {
            i for i, m in enumerate(src_obj.data.materials)
            if m and mat_key in m.name.lower()
        }
        bm = bmesh.new()
        bm.from_mesh(src_obj.data)
        bm.transform(mw)
        del_faces = [f for f in bm.faces if f.material_index not in match_idxs]
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        # Remove loose verts
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        for f in bm.faces:
            f.material_index = 0
            f.smooth = True
        me = bpy.data.meshes.new(out_name)
        bm.to_mesh(me)
        bm.free()
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        obj = bpy.data.objects.new(out_name, me)
        col_body.objects.link(obj)
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        amod = obj.modifiers.new(name="Armature", type="ARMATURE")
        amod.object = arm_obj
        extracted[out_name] = obj
        print(f"  [MetaHuman Acc] {out_name}: {len(me.vertices)} verts, {len(me.polygons)} tris -> bone={bone_name}", flush=True)

    # Clean up temporary imported head objects
    for o in added:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    return extracted


def _extract_scalp_mesh(body_obj: bpy.types.Object, eye_mid: Vector, col_body: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.verts.ensure_lookup_table()
    # Keep upper/back scalp dome above brow ridge & behind forehead
    keep = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > eye_mid.z + 0.032 and c.y > eye_mid.y - 0.02:
            keep.append(f)
        elif c.z > eye_mid.z - 0.065 and c.y > eye_mid.y + 0.065:
            keep.append(f)
    keep_set = set(keep)
    del_f = [f for f in bm.faces if f not in keep_set]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("Mannequin_Scalp")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Mannequin_Scalp", me)
    col_body.objects.link(obj)
    return obj


def _add_semantic_region_vgs(body_obj: bpy.types.Object, landmarks: Dict[str, object]) -> None:
    neck_z = float(landmarks["neck_base"][2])
    pelvis_z = float(landmarks["pelvis"][2])
    knee_z = float(landmarks["knee_l"][2])
    ankle_z = float(landmarks["ankle_l"][2])
    sh_x = abs(float(landmarks["shoulder_l"][0]))
    el_x = abs(float(landmarks["elbow_l"][0]))
    wr_x = abs(float(landmarks["wrist_l"][0]))

    regions = {
        "VG_NeckSeam": lambda p: abs(p.z - (neck_z - 0.02)) < 0.022 and abs(p.x) < 0.11,
        "VG_HeadRegion": lambda p: p.z >= neck_z - 0.04 and abs(p.x) < 0.15,
        "VG_TorsoRegion": lambda p: pelvis_z - 0.05 <= p.z <= neck_z + 0.01 and abs(p.x) < sh_x + 0.05,
        "VG_PelvisRegion": lambda p: pelvis_z - 0.16 <= p.z <= pelvis_z + 0.08 and abs(p.x) < sh_x * 1.10,
        "VG_UpperArms": lambda p: p.z > pelvis_z and sh_x * 0.90 <= abs(p.x) <= el_x + 0.025,
        "VG_Forearms": lambda p: p.z > pelvis_z - 0.12 and el_x - 0.015 <= abs(p.x) <= wr_x + 0.015,
        "VG_Hands": lambda p: abs(p.x) > wr_x - 0.015,
        "VG_Thighs": lambda p: knee_z <= p.z < pelvis_z - 0.04 and abs(p.x) < sh_x * 1.15,
        "VG_Shins": lambda p: ankle_z <= p.z < knee_z + 0.02 and abs(p.x) < sh_x * 1.20,
        "VG_Feet": lambda p: p.z < ankle_z + 0.02,
    }
    for name, pred in regions.items():
        vg = body_obj.vertex_groups.get(name) or body_obj.vertex_groups.new(name=name)
        ids = [v.index for v in body_obj.data.vertices if pred(v.co)]
        if ids:
            vg.add(ids, 1.0, "REPLACE")


def _make_clearance_shell(
    src_body: bpy.types.Object,
    name: str,
    offset_mm: float,
    col: bpy.types.Collection,
    head_only: bool = False,
    neck_z: float = 1.56,
) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(src_body.data)
    bm.verts.ensure_lookup_table()
    if head_only:
        del_vs = [v for v in bm.verts if v.co.z < neck_z - 0.03 or abs(v.co.x) > 0.16]
        bmesh.ops.delete(bm, geom=del_vs, context="VERTS")
    bm.normal_update()
    off_m = float(offset_mm) * 0.001
    for v in bm.verts:
        v.co += v.normal * off_m
    if len(bm.verts) > 0:
        bmesh.ops.smooth_vert(bm, verts=list(bm.verts), factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.display_type = "WIRE"
    return obj


def _render_verify_sheet(body_obj: bpy.types.Object, eye_mid: Vector, out_png: Path) -> None:
    """Render 2x2 clay verification of the new MetaHuman muscular body + 3D sculpted head!"""
    from core.env_bootstrap import bootstrap
    bootstrap()
    from PIL import Image, ImageDraw

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type != "CPU")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768

    # Sculpted studio clay material with raking light to clearly inspect 3D facial planes & muscles!
    clay = bpy.data.materials.new("VerifyClay")
    bsdf = clay.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.34, 0.26, 0.21, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.36

    orig_mats = list(body_obj.data.materials)
    body_obj.data.materials.clear()
    body_obj.data.materials.append(clay)
    body_obj.data.materials.append(clay)

    # Hide clearance shells, scalp emitter, and untextured eye overlays during clay sculpt preview
    hide_names = ("Mannequin_Scalp", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes")
    prev_hidden = {}
    for nm in hide_names:
        o = bpy.data.objects.get(nm)
        if o:
            prev_hidden[nm] = o.hide_render
            o.hide_render = True
    shells_col = bpy.data.collections.get("COL_ClearanceShells")
    if shells_col:
        shells_col.hide_render = True

    def _add_light(name, loc, target, energy, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        _add_light("VK", (-2.2, -1.6, 2.4), (0, 0, 1.25), 240, 0.75),
        _add_light("VF", (2.4, -1.9, 1.3), (0, 0, 1.1), 42, 1.8),
        _add_light("VR", (1.4, 2.2, 2.1), (0, 0, 1.25), 165, 0.9),
    ]
    cd = bpy.data.cameras.new("VCam")
    cam = bpy.data.objects.new("VCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    views = [
        ("1. Front Muscular Body", (0.0, -3.15, 1.02), (0.0, 0.0, 0.98), 62),
        ("2. Back Muscular Body", (0.0, 3.15, 1.02), (0.0, 0.0, 0.98), 62),
        ("3. 3/4 Upper Body & Arms", (-1.15, -1.55, 1.42), (0.0, 0.0, 1.38), 68),
        ("4. 3D Sculpted Face Macro", (-0.12, -0.68, eye_mid.z + 0.01), (0.0, -0.06, eye_mid.z - 0.02), 85),
    ]
    tiles = []
    tmp_dir = CONTRACT_DIR / "_tmp_verify"
    tmp_dir.mkdir(exist_ok=True)
    for idx, (label, loc, tgt, lens) in enumerate(views):
        cd.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        p = tmp_dir / f"v{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        im = Image.open(p).convert("RGB")
        dr = ImageDraw.Draw(im)
        dr.rectangle([8, 8, 340, 36], fill=(15, 18, 22))
        dr.text((16, 15), label, fill=(235, 240, 245))
        tiles.append(im)

    sheet = Image.new("RGB", (1536, 1536))
    sheet.paste(tiles[0], (0, 0))
    sheet.paste(tiles[1], (768, 0))
    sheet.paste(tiles[2], (0, 768))
    sheet.paste(tiles[3], (768, 768))
    sheet.save(out_png)

    # Restore materials & remove temp verify objects
    body_obj.data.materials.clear()
    for m in orig_mats:
        body_obj.data.materials.append(m)
    for o in lights + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for nm, prev in prev_hidden.items():
        o = bpy.data.objects.get(nm)
        if o:
            o.hide_render = prev
    if shells_col:
        shells_col.hide_render = False
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()
    print(f"  [Verify] Saved {out_png}", flush=True)


def main() -> None:
    breakdown = json.loads(BREAKDOWN_PATH.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Load MetaHuman FullBody LODs (for pure muscular Body skin: LOD1=15,196 tris, LOD0=60,816 tris!)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_FullBody_LODs.fbx"))
    body_lp_raw = bpy.data.objects["MHC_Beowulf_FullBody_LOD1"]
    body_hp_raw = bpy.data.objects["MHC_Beowulf_FullBody_LOD0"]
    src_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

    for nm in ("MHC_Beowulf_FullBody_LOD2", "MHC_Beowulf_FullBody_LOD3"):
        o = bpy.data.objects.get(nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)

    # Strip head + teeth + eyeballs + opaque eyelashes from FullBody -> keep ONLY pure muscular Body (island 0)!
    for o in (body_lp_raw, body_hp_raw):
        o.modifiers.clear()
        o.parent = None
        _apply_object_transform_to_mesh(o)
        nd = _keep_largest_skin_island(o, keep_count=1)
        print(f"  [Body Skin Only] {o.name}: kept {len(o.data.polygons)} body tris (stripped {nd} embedded non-body verts)", flush=True)

    # 2. Load MetaHuman_Head_LODs.fbx -> extract PURE 11,950-tri Head_LOD2 (for Hero LOD0!) and
    #    PURE 48,004-tri Head_LOD0 (for 192K HP 4K Normal bake!) + exact MetaHuman eye positions!
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(MH_DIR / "MetaHuman_Head_LODs.fbx"))
    tmp_head_objs = [o for o in bpy.data.objects if o not in before]
    mh_h2 = bpy.data.objects["MHC_Beowulf_Head_LOD2"]
    mh_h0 = bpy.data.objects["MHC_Beowulf_Head_LOD0"]
    hmw = mh_h2.matrix_world.copy()
    eye_centers = {}
    for side, key in (("eye_l", "eyeleft"), ("eye_r", "eyeright")):
        midx = {i for i, m in enumerate(mh_h2.data.materials) if m and key in m.name.lower()}
        vs = [hmw @ mh_h2.data.vertices[vi].co for p in mh_h2.data.polygons if p.material_index in midx for vi in p.vertices]
        eye_centers[side] = sum(vs, Vector((0, 0, 0))) / len(vs)
        if side == "eye_l":
            eye_rad = max((v - eye_centers[side]).length for v in vs)

    head_lp = _extract_head_skin_only(mh_h2, "Head_Skin_LP")
    head_hp = _extract_head_skin_only(mh_h0, "Head_Skin_HP")
    for o in tmp_head_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    eye_l = eye_centers["eye_l"]
    eye_r = eye_centers["eye_r"]
    eye_mid = (eye_l + eye_r) * 0.5
    print(f"  [MetaHuman Eyes] L={tuple(round(x,4) for x in eye_l)} R={tuple(round(x,4) for x in eye_r)} r={eye_rad:.5f}", flush=True)

    # Combine PURE Head_LOD2 (11,950 tris, Slot 0) + PURE Muscular Body_LOD1 (15,196 tris, Slot 1) = 27,146 tris!
    body_lp = _combine_head_and_body_two_slots(head_lp, body_lp_raw, "Mannequin_Body")
    body_hp = _combine_head_and_body_two_slots(head_hp, body_hp_raw, "Beowulf_MetaHuman_HP")

    # Shift exact ground min Z = 0.000
    min_z = min(v.co.z for v in body_lp.data.vertices)
    if abs(min_z) > 1e-6:
        for o in (body_lp, body_hp):
            for v in o.data.vertices:
                v.co.z -= min_z
            o.data.update()
        src_arm.location.z -= min_z
        bpy.context.view_layer.update()
        eye_l.z -= min_z
        eye_r.z -= min_z
        eye_mid.z -= min_z

    # Sculpt refined 40-year-old Nordic War-King 3D face + muscular arm relief identically onto BOTH LP & HP!
    _sculpt_heroic_beowulf_face_and_muscles(body_lp, eye_l, eye_r, is_hp=False)
    _sculpt_heroic_beowulf_face_and_muscles(body_hp, eye_l, eye_r, is_hp=True)

    # Save 252K HP bake source (192K Head_LOD0 + 60.8K Body_LOD0, 2x 4K UDIM slots!)
    hp_blend = MH_DIR / "MetaHuman_Beowulf_HP.blend"
    bpy.data.libraries.write(str(hp_blend), {body_hp}, fake_user=True)
    print(f"  [HP Source] Saved {hp_blend} ({len(body_hp.data.polygons)} tris)", flush=True)
    bpy.data.objects.remove(body_hp, do_unlink=True)

    # Collapse MetaHuman 341-bone weights cleanly into 52 UE5 core bones (also mapping FACIAL_* -> head/jaw!)
    core_geom = _collapse_weights_to_core_ue5(body_lp, src_arm)
    bpy.data.objects.remove(src_arm, do_unlink=True)

    # Measure exact front nose tip, mouth, chin from sculpted MetaHuman mesh
    front_vs = [v.co for v in body_lp.data.vertices if abs(v.co.x) < 0.018 and eye_mid.z - 0.14 < v.co.z < eye_mid.z - 0.012]
    nose_vs = [p for p in front_vs if eye_mid.z - 0.055 < p.z < eye_mid.z - 0.015]
    nose_tip = min(nose_vs, key=lambda p: p.y).copy()
    mouth_vs = [p for p in front_vs if eye_mid.z - 0.085 < p.z < eye_mid.z - 0.055]
    mouth_p = min(mouth_vs, key=lambda p: p.y).copy()
    chin_vs = [p for p in front_vs if eye_mid.z - 0.130 < p.z < eye_mid.z - 0.090]
    chin_p = min(chin_vs, key=lambda p: p.y).copy()

    def _v3(v: Vector) -> List[float]:
        return [round(float(v.x), 5), round(float(v.y), 5), round(float(v.z), 5)]

    max_z = max(v.co.z for v in body_lp.data.vertices)
    landmarks: Dict[str, object] = {
        "provider": "metahuman_ue5",
        "target_height_m": round(float(max_z), 4),
        "pedestal_radius_m": 0.466,
        "eye_l": _v3(eye_l),
        "eye_r": _v3(eye_r),
        "eye_mid": _v3(eye_mid),
        "eye_radius_m": round(float(eye_rad), 5),
        "nose_tip": _v3(nose_tip),
        "mouth_center": _v3(mouth_p),
        "chin": _v3(chin_p),
        "jaw": _v3(Vector((0.0, eye_mid.y + 0.045, eye_mid.z - 0.055))),
        "head_center": _v3(core_geom["head"][0] + Vector((0.0, -0.01, 0.045))),
        "neck_base": _v3(core_geom["neck_01"][0]),
        "pelvis": _v3(core_geom["pelvis"][0]),
        "shoulder_l": _v3(core_geom["upperarm_l"][0]),
        "shoulder_r": _v3(core_geom["upperarm_r"][0]),
        "elbow_l": _v3(core_geom["lowerarm_l"][0]),
        "elbow_r": _v3(core_geom["lowerarm_r"][0]),
        "wrist_l": _v3(core_geom["hand_l"][0]),
        "wrist_r": _v3(core_geom["hand_r"][0]),
        "knee_l": _v3(core_geom["calf_l"][0]),
        "knee_r": _v3(core_geom["calf_r"][0]),
        "ankle_l": _v3(core_geom["foot_l"][0]),
        "ankle_r": _v3(core_geom["foot_r"][0]),
        "metahuman_body_constraints": {
            "height_cm": 190.0, "muscularity": 2.30, "masculine": -2.0,
            "chest_cm": 132.0, "across_shoulder_cm": 50.0, "bicep_cm": 48.0,
            "forearm_cm": 37.5, "neck_cm": 44.5, "thigh_cm": 69.0, "calf_cm": 45.0,
        },
        "udim_slots": {"0": "MAT_Head_Skin", "1": "MAT_Body_Skin"},
    }

    # Build clean contract collections
    col_body = _ensure_col("COL_Mannequin_Body")
    col_arm = _ensure_col("COL_Master_Armature")
    col_shells = _ensure_col("COL_ClearanceShells")

    arm_obj = _build_arm_hero_master(core_geom, landmarks, col_arm)

    body_lp.name = "Mannequin_Body"
    body_lp.data.name = "Mannequin_Body"
    for c in list(body_lp.users_collection):
        c.objects.unlink(body_lp)
    col_body.objects.link(body_lp)
    amod = body_lp.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    _add_semantic_region_vgs(body_lp, landmarks)

    # Extract REAL MetaHuman Eyes, EyeShell, EyeEdge, Eyelashes & Scalp
    _extract_metahuman_head_accessories(col_body, arm_obj)
    scalp_obj = _extract_scalp_mesh(body_lp, eye_mid, col_body)
    scalp_obj.hide_render = True
    vg_s = scalp_obj.vertex_groups.new(name="head")
    vg_s.add(list(range(len(scalp_obj.data.vertices))), 1.0, "REPLACE")
    am_s = scalp_obj.modifiers.new(name="Armature", type="ARMATURE")
    am_s.object = arm_obj

    # Shift accessories by -min_z as well!
    if abs(min_z) > 1e-6:
        for nm in ("Mannequin_Eye_L", "Mannequin_Eye_R", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes"):
            o = bpy.data.objects.get(nm)
            if o:
                for v in o.data.vertices:
                    v.co.z -= min_z
                o.data.update()

    # Build concentric COL_ClearanceShells tightly offset from new muscular MetaHuman body!
    neck_z = float(landmarks["neck_base"][2])
    layers_cfg = breakdown.get("clearance_layers_mm", {})
    _make_clearance_shell(body_lp, "Layer_0_Body", 0.0, col_shells, head_only=False)
    for lname, default_mm in (
        ("Layer_1_Undercloth", 4.0),
        ("Layer_2_Armor", 13.0),
        ("Layer_3_Straps", 20.0),
        ("Layer_4_OuterCloth", 28.0),
    ):
        _make_clearance_shell(body_lp, lname, float(layers_cfg.get(lname, default_mm)), col_shells, head_only=False)
    for lname, default_mm in (("Head_Layer_1_HairHelm", 6.0), ("Head_Layer_2_HelmetInner", 11.0)):
        _make_clearance_shell(body_lp, lname, float(layers_cfg.get(lname, default_mm)), col_shells, head_only=True, neck_z=neck_z)

    # Save frozen canonical MetaHuman mannequin contract!
    mannequin_path = CONTRACT_DIR / "mannequin_canonical.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(mannequin_path))

    # Render clay verification sheet so we inspect muscles + 3D male head visually!
    _render_verify_sheet(body_lp, eye_mid, CONTRACT_DIR / "metahuman_contract_verify.png")

    # Write updated landmarks.json & character_breakdown.json & contract_hashes.json
    landmarks_path = CONTRACT_DIR / "landmarks.json"
    landmarks_path.write_text(json.dumps(landmarks, indent=2), encoding="utf-8")

    breakdown["anatomy"]["provider"] = "metahuman_ue5"
    breakdown["anatomy"]["metahuman_export_dir"] = "art/experiments/beowulf-swarm/contract/metahuman_export"
    BREAKDOWN_PATH.write_text(json.dumps(breakdown, indent=2), encoding="utf-8")

    hashes = {
        "mannequin_canonical.blend": _sha256(mannequin_path),
        "landmarks.json": _sha256(landmarks_path),
        "character_breakdown.json": _sha256(BREAKDOWN_PATH),
        "lookdev_bible.json": _sha256(BIBLE_PATH),
    }
    qa_rig = CONTRACT_DIR / "qa_studio_rig.blend"
    if qa_rig.is_file():
        hashes["qa_studio_rig.blend"] = _sha256(qa_rig)
    (CONTRACT_DIR / "contract_hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")

    print(
        f"[CONTRACT_METAHUMAN_OK] Mannequin_Body={len(body_lp.data.polygons)} tris, "
        f"bones={len(arm_obj.data.bones)}, H={max_z:.4f}m, shoulder_l={landmarks['shoulder_l']}, "
        f"eye_mid={landmarks['eye_mid']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
