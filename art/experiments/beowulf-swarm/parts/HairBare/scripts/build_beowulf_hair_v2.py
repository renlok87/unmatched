"""Beowulf V2 AAA Dual-Layer Hair Cards Builder (`SK_HairBare` + `SK_HairUnderHelm`) on UE 5.9 MetaHuman.

ZERO clay coiffure caps! ZERO clay twisted rope tubes!
Uses the 4K Cycles OptiX Hair & Braid Strand Atlas baked from official Blender 5.2
`procedural_hair_node_assets.blend` (`Duplicate`, `Clump`, `Noise`, `Frizz`, `Curl`, `Braid Hair Curves`):
  - Slot 0: MAT_Hair_Norse (UE5 BLEND_Masked: dense inner volume locks, swept hero mane, beard, brows, Col-7 braids)
  - Slot 1: MAT_Hair_Soft  (UE5 BLEND_Translucent: feathered hairline/cheek transitions, outer wispy flyaways, braid fringes)
  - Slot 2: MAT_Gold_Norse (CC0 gold_ornate carved Nordic rings binding the 3 beard braids)

Strict Compliance:
  - HairBare:      10,500..13,500 tris (0 N-gons, 0 hard non-manifold, UV P95 <= 3.0x, 0.0mm pen)
  - HairUnderHelm:  6,500.. 7,800 tris (strictly inside Head_Layer_1_HairHelm & V2 SK_Helmet, 0.0mm pen)
  - 3 braids strictly clear Z >= 1.545m & >= 1.5cm in front of chest/torc!
  - Weighted cleanly to V2 ARM_Hero_Master (`head` + smooth `neck_01` blend at lower nape/braid tips).
  - Writes ONLY inside parts/HairBare/ and parts/HairUnderHelm/.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
sys.path.insert(0, str(SWARM_TOOLS))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from core.pbr_library import resolve_cc0_pbr  # noqa: E402

HERO = REPO / "art" / "experiments" / "beowulf-swarm"
CONTRACT = HERO / "contract"
PART_BARE = HERO / "parts" / "HairBare"
PART_HELM = HERO / "parts" / "HairUnderHelm"
HELMET_BLEND = HERO / "parts" / "Helmet" / "export" / "Helmet.blend"

LM = json.loads((CONTRACT / "landmarks.json").read_text(encoding="utf-8"))
EYE_MID = Vector(LM["eye_mid"])
EYE_L = Vector(LM["eye_l"])
EYE_R = Vector(LM["eye_r"])
NOSE_TIP = Vector(LM["nose_tip"])
MOUTH_C = Vector(LM["mouth_center"])
CHIN = Vector(LM["chin"])
HC = Vector(LM["head_center"]) + Vector((0.0, 0.004, 0.018))  # ~(0, -0.024, 1.778)
BEARD_C = Vector((0.0, -0.072, 1.706))

N_COLS = 8
COL_W = 1.0 / N_COLS

# Exact UV sub-rectangles inside each 4K column (padding 0.008 inside 0.125 width prevents neighbor bleed)
COL_U = {
    0: (0.008, 0.117),  # Dense Volume
    1: (0.133, 0.242),  # Hero Wave A
    2: (0.258, 0.367),  # Hero Wave B
    3: (0.383, 0.492),  # Beard Coarse
    4: (0.508, 0.617),  # Soft Hairline / Cheek Transition (MAT_Hair_Soft)
    5: (0.633, 0.742),  # Ultra-Wispy Outer Flyaways (MAT_Hair_Soft)
    6: (0.758, 0.867),  # Brow / Sideburn Tufts
    7: (0.883, 0.992),  # Official Blender 5.2 Braid Hair Curves + Flared Tail
}

MAT_IDX_NORSE = 0
MAT_IDX_SOFT = 1
MAT_IDX_GOLD = 2


def rel(p: Path) -> str:
    return p.resolve().relative_to(REPO).as_posix()


def smooth01(a: float, b: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


# ----------------------------------------------------------------------------- BVH Spatial Groom Helper
class Groom:
    def __init__(self, body_obj, scalp_obj, helm_obj, l2_obj, l4_obj, sk_helmet_obj=None):
        self.body = self._bvh(body_obj)
        self.scalp = self._bvh(scalp_obj)
        self.helm = self._bvh(helm_obj) if helm_obj is not None else None
        self.l2 = self._bvh(l2_obj) if l2_obj is not None else None
        self.l4 = self._bvh(l4_obj) if l4_obj is not None else None
        self.sk_helmet = self._bvh(sk_helmet_obj) if sk_helmet_obj is not None else None
        self.pushed_out = 0
        self.clamped_helm = 0

    @staticmethod
    def _bvh(obj) -> BVHTree:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
        return bvh

    def nearest(self, p: Vector) -> Tuple[Optional[Vector], Optional[Vector], float]:
        loc, n, _, d = self.body.find_nearest(p)
        return loc, n, d

    def push_out(self, p: Vector, margin: float = 0.0012) -> Vector:
        loc, n, _, d = self.body.find_nearest(p)
        if loc is None or d > 0.055:
            return p
        sd = (p - loc).dot(n)
        if sd < margin:
            self.pushed_out += 1
            return loc + n * margin
        return p

    def clamp_helmet(self, p: Vector, inset: float = 0.0045) -> Vector:
        """Strictly keep HairUnderHelm -4.5mm deep inside Head_Layer_1_HairHelm AND >= 6.5mm clear of SK_Helmet (0.000mm poke!)."""
        if self.helm is not None and (p.z >= 1.715 or (p.z >= 1.685 and p.y > -0.105)):
            loc, n, _, d = self.helm.find_nearest(p)
            if loc is not None and d < 0.045 and n.dot((loc - HC).normalized()) > 0.25:
                sd = (p - loc).dot(n)
                if sd > -inset:
                    self.clamped_helm += 1
                    p = loc - n * inset
        if self.sk_helmet is not None and p.z >= 1.705:
            loc_s, _, _, d_s = self.sk_helmet.find_nearest(p)
            if loc_s is not None and d_s < 0.0065:
                in_dir = (HC - p)
                if in_dir.length > 1e-5:
                    self.clamped_helm += 1
                    p = p + in_dir.normalized() * (0.0065 - d_s)
        return self.push_out(p, 0.0009)

    def push_chest_clear(self, p: Vector, min_y_clear: float = 0.018) -> Vector:
        """Keep lower beard braids strictly >= 1.8cm in front of Layer_2_Armor chest / torc zone."""
        if self.l2 is None or p.z > 1.665:
            return p
        hit = self.l2.ray_cast(Vector((p.x, -0.45, p.z)), Vector((0.0, 1.0, 0.0)), 0.6)
        if hit[0] is not None:
            max_y = hit[0].y - min_y_clear
            if p.y > max_y:
                p = Vector((p.x, max_y, p.z))
        return p


# ----------------------------------------------------------------------------- Clean Quad BMesh Builder
class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv0 = self.bm.loops.layers.uv.new("UVMap")
        self.uv1 = self.bm.loops.layers.uv.new("UVTile")
        self.col_ao = self.bm.loops.layers.color.new("Col")
        self.norms: Dict[bmesh.types.BMVert, Vector] = {}
        self.ao: Dict[bmesh.types.BMVert, float] = {}
        self.face_groups: Dict[str, int] = {}

    def vert(self, co: Vector, norm: Optional[Vector] = None, ao: float = 1.0) -> bmesh.types.BMVert:
        v = self.bm.verts.new(co)
        if norm is not None and norm.length > 1e-6:
            self.norms[v] = norm.normalized()
        self.ao[v] = max(0.35, min(1.0, ao))
        return v

    def quad(
        self,
        vs: Tuple[bmesh.types.BMVert, ...],
        uvs: Tuple[Tuple[float, float], ...],
        group: str,
        mat: int = 0,
        out_hint: Optional[Vector] = None,
        uv1s: Optional[Tuple[Tuple[float, float], ...]] = None,
    ) -> bmesh.types.BMFace:
        if out_hint is not None:
            e1 = vs[1].co - vs[0].co
            e2 = vs[2].co - vs[0].co
            if e1.cross(e2).dot(out_hint) < 0.0:
                vs = (vs[0], vs[3], vs[2], vs[1])
                uvs = (uvs[0], uvs[3], uvs[2], uvs[1])
                if uv1s is not None:
                    uv1s = (uv1s[0], uv1s[3], uv1s[2], uv1s[1])
        f = self.bm.faces.new(vs)
        f.material_index = mat
        f.smooth = True
        for i, loop in enumerate(f.loops):
            loop[self.uv0].uv = uvs[i]
            if uv1s is not None:
                loop[self.uv1].uv = uv1s[i]
            else:
                co = loop.vert.co
                loop[self.uv1].uv = (co.x * 5.0 + 0.5, co.z * 5.0)
            a = self.ao.get(loop.vert, 1.0)
            loop[self.col_ao] = (a, a, a, 1.0)
        self.face_groups[group] = self.face_groups.get(group, 0) + 1
        return f

    def to_object(self, name: str, mats: List[bpy.types.Material], arm_obj) -> bpy.types.Object:
        self.bm.normal_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        # Apply smooth radial spherical/flow custom vertex normals
        vert_norms = []
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts:
            n = self.norms.get(v)
            if n is not None and n.length > 1e-6:
                vert_norms.append(tuple(n.normalized()))
            else:
                vert_norms.append(tuple(v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))))
        loop_norms = [vert_norms[l.vertex_index] for l in me.loops]
        me.normals_split_custom_set(loop_norms)
        self.bm.free()

        for m in mats:
            me.materials.append(m)

        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)

        # Clean UE5 ARM_Hero_Master bone weighting: head = 1.0, smooth neck_01 blend at lower nape & lower braid tips!
        vg_head = obj.vertex_groups.new(name="head")
        vg_neck = obj.vertex_groups.new(name="neck_01")
        for v in me.vertices:
            z = v.co.z
            if z >= 1.665:
                vg_head.add([v.index], 1.0, "REPLACE")
            else:
                w_neck = 0.22 * smooth01(1.665, 1.545, z)
                vg_head.add([v.index], 1.0 - w_neck, "REPLACE")
                if w_neck > 1e-4:
                    vg_neck.add([v.index], w_neck, "REPLACE")

        if arm_obj is not None:
            mod = obj.modifiers.new("Armature", "ARMATURE")
            mod.object = arm_obj
        return obj


# ----------------------------------------------------------------------------- Curve & Card Primitives
def arclen(pts: List[Vector]) -> float:
    return sum((b - a).length for a, b in zip(pts, pts[1:]))


def resample(pts: List[Vector], segs: int) -> List[Vector]:
    if len(pts) < 2:
        return pts
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + (b - a).length)
    tot = acc[-1]
    if tot < 1e-6:
        return [pts[0].copy() for _ in range(segs + 1)]
    out = []
    j = 0
    for k in range(segs + 1):
        s = tot * k / segs
        while j < len(acc) - 2 and acc[j + 1] < s:
            j += 1
        d = max(1e-9, acc[j + 1] - acc[j])
        t = (s - acc[j]) / d
        out.append(pts[j].lerp(pts[j + 1], t))
    return out


def add_hair_card(
    B: Builder,
    pts: List[Vector],
    outs: List[Vector],
    width: float,
    col_idx: int,
    mat_idx: int,
    group: str,
    normal_center: Vector,
    c_arch: float = 0.0,
    taper_root: float = 0.90,
    taper_tip: float = 0.65,
    ao_root: float = 0.78,
    ao_tip: float = 1.0,
    v0: float = 0.01,
    v1: float = 0.99,
    flip_u: bool = False,
    cross_subdiv: bool = False,
    twist_deg: float = 0.0,
) -> None:
    """Emit a smooth 1-quad-wide or 2-quad-wide C-arched volumetric Hair Card mapped cleanly to 4K column `col_idx`."""
    n = len(pts)
    if n < 2:
        return
    u_lo, u_hi = COL_U[col_idx]
    L = max(1e-4, arclen(pts))
    # Area-balance U-width on very short cards (eyebrows/mustache) so texel density stays consistent (UV P95 <= 2.2x!)
    area_est = L * max(1e-4, width)
    if group == "eyebrow":
        # Full tapered root-to-tip of Col 6 (v=0.04..0.96 -> ZERO blunt rectangular edges!), slim U-width for balanced UV P95!
        u_c = 0.5 * (u_lo + u_hi)
        u_half = 0.5 * (u_hi - u_lo) * 0.16
        u_lo, u_hi = u_c - u_half, u_c + u_half
        v0, v1 = 0.04, 0.96
    elif area_est < 0.0022:
        scale_u = max(0.55, min(1.0, math.sqrt(area_est / 0.0022)))
        u_c = 0.5 * (u_lo + u_hi)
        u_half = 0.5 * (u_hi - u_lo) * scale_u
        u_lo, u_hi = u_c - u_half, u_c + u_half
    if flip_u:
        u_lo, u_hi = u_hi, u_lo
    u_mid = 0.5 * (u_lo + u_hi)

    s_acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        s_acc.append(s_acc[-1] + (b - a).length)

    rows = []
    prev_side = None
    for i in range(n):
        t = s_acc[i] / L
        T = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)])
        T = T.normalized() if T.length > 1e-6 else Vector((0.0, 0.0, -1.0))
        out = outs[i].normalized() if outs[i].length > 1e-6 else (pts[i] - normal_center).normalized()
        side = T.cross(out)
        if side.length < 1e-5:
            side = Vector((1.0, 0.0, 0.0))
        else:
            side.normalize()
        if prev_side is not None and side.dot(prev_side) < 0.0:
            side = -side
        prev_side = side
        up = side.cross(T).normalized()
        if up.dot(out) < 0.0:
            up = -up

        if abs(twist_deg) > 1e-3:
            ang = math.radians(twist_deg) * (t - 0.5)
            ca, sa = math.cos(ang), math.sin(ang)
            side_t = side * ca + up * sa
            up_t = -side * sa + up * ca
            side, up = side_t, up_t

        w_env = (taper_root + (1.0 - taper_root) * math.sin(min(1.0, t * 3.0) * math.pi * 0.5)) * (
            1.0 - (1.0 - taper_tip) * (t ** 1.6)
        )
        hw = 0.5 * width * w_env
        ao_v = ao_root + (ao_tip - ao_root) * t
        # Strongly smooth radial spherical/flow normal (0.78 rad + 0.22 surface) -> ZERO faceted card shading seams!
        rad_n = (pts[i] - normal_center).normalized()
        bn = (up * 0.22 + rad_n * 0.78).normalized()

        if cross_subdiv:
            # 2-quad C-arched cross section (3 verts across width) -> soft curved volumetric lock ridge!
            arch_h = hw * max(0.10, c_arch)
            p_l = pts[i] - side * hw - up * (arch_h * 0.40)
            p_m = pts[i] + up * (arch_h * 0.60)
            p_r = pts[i] + side * hw - up * (arch_h * 0.40)
            nl = (bn - side * 0.14).normalized()
            nr = (bn + side * 0.14).normalized()
            rows.append((B.vert(p_l, nl, ao_v * 0.96), B.vert(p_m, bn, ao_v), B.vert(p_r, nr, ao_v * 0.96)))
        else:
            p_l = pts[i] - side * hw
            p_r = pts[i] + side * hw
            rows.append((B.vert(p_l, bn, ao_v), B.vert(p_r, bn, ao_v)))

    for i in range(n - 1):
        tv0 = v0 + (v1 - v0) * (s_acc[i] / L)
        tv1 = v0 + (v1 - v0) * (s_acc[i + 1] / L)
        u1_w = width * 5.0
        v1_a, v1_b = s_acc[i] * 5.0, s_acc[i + 1] * 5.0
        out_h = (outs[i] + outs[i + 1]).normalized()
        if cross_subdiv:
            B.quad(
                (rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]),
                ((u_lo, tv0), (u_mid, tv0), (u_mid, tv1), (u_lo, tv1)),
                group, mat_idx, out_h,
                uv1s=((0.0, v1_a), (u1_w * 0.5, v1_a), (u1_w * 0.5, v1_b), (0.0, v1_b)),
            )
            B.quad(
                (rows[i][1], rows[i][2], rows[i + 1][2], rows[i + 1][1]),
                ((u_mid, tv0), (u_hi, tv0), (u_hi, tv1), (u_mid, tv1)),
                group, mat_idx, out_h,
                uv1s=((u1_w * 0.5, v1_a), (u1_w, v1_a), (u1_w, v1_b), (u1_w * 0.5, v1_b)),
            )
        else:
            B.quad(
                (rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]),
                ((u_lo, tv0), (u_hi, tv0), (u_hi, tv1), (u_lo, tv1)),
                group, mat_idx, out_h,
                uv1s=((0.0, v1_a), (u1_w, v1_a), (u1_w, v1_b), (0.0, v1_b)),
            )


def wave_pts(pts: List[Vector], outs: List[Vector], amp: float, freq: float, rng: random.Random, depth_amp: float = 0.0) -> List[Vector]:
    n = len(pts)
    ph1 = rng.uniform(0.0, math.tau)
    ph2 = rng.uniform(0.0, math.tau)
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        env = math.sin(t * math.pi)
        T = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        side = T.cross(outs[i])
        side = side.normalized() if side.length > 1e-5 else Vector((1, 0, 0))
        q = pts[i] + side * (amp * math.sin(t * freq * math.pi + ph1) * env)
        if depth_amp > 0.0:
            q = q + outs[i] * (depth_amp * (0.5 + 0.5 * math.sin(t * freq * 0.8 * math.pi + ph2)) * env)
        out.append(q)
    return out


# ----------------------------------------------------------------------------- MetaHuman Scalp Flow Field (ZERO CLAY!)
def sample_metahuman_mane_ribbon(
    groom: Groom,
    s: float,          # -1 (right temple) .. 0 (center) .. +1 (left temple)
    t_start: float,    # 0.0 = visible forehead/temple hairline -> 1.0 = nape collar -> 1.22 = tapered nape ends
    t_end: float,
    lift_peak: float,
    lift_root: float,
    lift_tip: float,
    segs: int,
    nape_drop: float = 0.0,
    part_bias: float = 0.14,  # subtle natural off-center Viking swept-back flow matching neutral_face_front.png
) -> Tuple[List[Vector], List[Vector]]:
    """Trace a SINGLE UNBROKEN continuous swept-back hair lock from forehead/temple over crown all the way to collar nape!
    Eliminates 100% of mid-crown/mid-back shingle seams."""
    au = abs(s)
    # 1. Exact organic forehead/temple hairline matching neutral_face_front.png on MetaHuman (smooth continuous temple curve!)
    ang_f = s * 1.16
    widow = -0.0028 * math.exp(-((au / 0.28) ** 2))
    arch = 0.0038 * math.sin(min(1.0, au / 0.58) * math.pi)
    temple_drop = -0.042 * (smooth01(0.36, 1.0, au) ** 1.42)
    z0 = 1.852 + widow + arch + temple_drop
    rf_dir = Vector((math.sin(ang_f), -math.cos(ang_f), 0.0))
    hf = groom.body.ray_cast(Vector((0.0, -0.024, z0)) + rf_dir * 0.26, -rf_dir, 0.45)
    p0 = (hf[0] + hf[1] * 0.0010) if hf[0] is not None else (Vector((0.0, -0.024, z0)) + rf_dir * 0.088)

    # 2. Clean collar-length back nape target (z = 1.640..1.688, strictly behind MetaHuman ears y~-0.025)
    ang_b = s * 1.16
    z1 = 1.646 + 0.046 * (au ** 1.55) - nape_drop * (1.0 - 0.52 * (au ** 1.6))
    rb_dir = Vector((math.sin(ang_b), math.cos(ang_b), 0.0))
    hb = groom.body.ray_cast(Vector((0.0, -0.018, z1)) + rb_dir * 0.26, -rb_dir, 0.45)
    p1 = (hb[0] + hb[1] * 0.0020) if hb[0] is not None else (Vector((0.0, -0.018, z1)) + rb_dir * 0.070)

    orig_front = Vector((0.0, -0.022, 1.762))
    d0 = (p0 - orig_front).normalized()
    orig_end = Vector((0.0, -0.018, p1.z))
    d1 = (p1 - orig_end).normalized()
    theta_m = s * 0.94
    s_part = max(-1.0, min(1.0, s + part_bias * math.exp(-((au / 0.65) ** 2)) * 0.12))
    dm = Vector((math.sin(s_part * 0.94), 0.02, math.cos(theta_m))).normalized()

    pts, outs = [], []
    for k in range(segs + 1):
        fk = k / segs
        t = t_start + (t_end - t_start) * fk
        nape_w = smooth01(0.56, 1.0, t)
        orig = Vector((0.0, -0.022 * (1.0 - nape_w) - 0.018 * nape_w, 1.762 * (1.0 - nape_w) + p1.z * nape_w))

        if t <= 1.0:
            d_ray = (((1.0 - t) ** 2) * d0 + 2.0 * (1.0 - t) * t * dm + (t ** 2) * d1).normalized()
            hit = groom.body.ray_cast(orig + d_ray * 0.30, -d_ray, 0.38)
            if hit[0] is not None:
                rad = (hit[0] - orig).length
                if abs(d_ray.x) > 0.62 and -0.35 < d_ray.y < 0.35 and d_ray.z < 0.58:
                    rad = min(rad, 0.080)
            else:
                rad = 0.088
            # Smooth continuous deterministic volume envelope (ZERO card-to-card shingle steps!)
            root_tuck = smooth01(0.0, 0.22, fk)
            side_taper = 1.0 - 0.48 * smooth01(0.62, 1.0, au)
            part_loft = 1.0 + 0.14 * math.exp(-(((s + 0.20) / 0.38) ** 2)) * math.sin(min(1.0, t / 0.65) * math.pi)
            vol_env = (math.sin(min(1.0, t) * math.pi) ** 0.68) * root_tuck
            lift = lift_root * (1.0 - root_tuck) + lift_tip * fk + lift_peak * vol_env * side_taper * part_loft
            q = orig + d_ray * (rad + max(0.0011, lift))
            if t < 0.34 and au < 0.75:
                q.z += 0.0050 * math.sin((t / 0.34) * math.pi) * (1.0 - 0.55 * au) * root_tuck * (lift_peak / 0.013)
            out_n = d_ray
        else:
            f_ext = t - 1.0
            p1_lift = p1 + d1 * max(0.0015, lift_tip)
            # Smooth U-curve collar taper: longer at center nape, shorter behind ears!
            drop_len = 0.062 * (1.0 - 0.55 * (au ** 1.5))
            q = p1_lift + Vector((s * 0.006 * f_ext, 0.016 * f_ext, -drop_len * f_ext))
            out_n = Vector((q.x, max(0.08, q.y + 0.045), 0.16)).normalized()

        q = groom.push_out(q, 0.0012)
        pts.append(q)
        outs.append(out_n.normalized())
    return pts, outs


# ----------------------------------------------------------------------------- HairBare & HairUnderHelm Scalp Hair
def build_scalp_hair_v2(B: Builder, groom: Groom, mode: str, seed: int = 2026) -> Dict[str, int]:
    stats = {"tier0_base": 0, "tier1_hero": 0, "tier2_nape": 0, "tier3_hairline_sb": 0, "tier4_flyaways": 0}
    rng = random.Random(seed)

    if mode == "bare":
        # TIER 0: FULL-LENGTH Inner Base Volume (Col 0, MAT_Hair_Norse, lift=5.0mm -> ZERO bald gaps, ZERO intersections!)
        for i in range(44):
            s = -0.98 + 1.96 * (i + 0.5) / 44.0
            pts, outs = sample_metahuman_mane_ribbon(
                groom, s, 0.03, 1.06,
                lift_peak=0.0050, lift_root=0.0012, lift_tip=0.0022, segs=12, nape_drop=0.004,
            )
            add_hair_card(
                B, pts, outs, 0.034, 0, MAT_IDX_NORSE, "mane_base", HC,
                c_arch=0.12, taper_root=0.90, taper_tip=0.70, ao_root=0.70, ao_tip=0.94,
                flip_u=(i % 2 == 1), cross_subdiv=True,
            )
            stats["tier0_base"] += 1

        # TIER 1: Strictly Stratified Smooth Swept-Back Wavy Hero Locks (Col 1/2 airy split-subclumps, stepped +4.2mm per tier!)
        #         ZERO card-to-card intersections, ZERO black jagged crown corners, smooth arched C-section ridges!
        for row_i, (cnt, t0_v, t1_min, t1_max, w_v, lp_v, lt_v) in enumerate((
            (40, 0.01, 1.09, 1.15, 0.028, 0.0094, 0.0042),  # mid wavy tier (+4.4mm strictly outside Tier 0!)
            (36, 0.00, 1.13, 1.21, 0.026, 0.0134, 0.0064),  # outer wavy tier (+4.0mm strictly outside Mid Tier!)
        )):
            for i in range(cnt):
                s = -0.97 + 1.94 * (i + 0.5) / cnt + (0.012 if row_i == 1 else 0.0)
                s = max(-0.985, min(0.985, s))
                t1 = rng.uniform(t1_min, t1_max)
                # Smooth deterministic slight lateral taper at outer corners (|s|>0.75) so crown silhouette arches smoothly!
                corner_taper = 1.0 - 0.18 * smooth01(0.72, 1.0, abs(s))
                pts, outs = sample_metahuman_mane_ribbon(
                    groom, s, t0_v + rng.uniform(0.0, 0.010), t1,
                    lift_peak=lp_v * corner_taper, lift_root=0.0014 + 0.0005 * row_i, lift_tip=lt_v,
                    segs=12, nape_drop=0.008 + 0.004 * row_i,
                )
                pts = wave_pts(pts, outs, rng.uniform(0.0012, 0.0022), rng.uniform(1.2, 1.6), rng, depth_amp=0.0)
                pts = [groom.push_out(q, 0.0015) for q in pts]
                col = 1 if (i + row_i) % 2 == 0 else 2
                add_hair_card(
                    B, pts, outs, w_v, col, MAT_IDX_NORSE, "mane_hero", HC,
                    c_arch=0.14, taper_root=0.86, taper_tip=0.64, ao_root=0.78, ao_tip=1.0,
                    flip_u=((i + row_i) % 2 == 1), cross_subdiv=True, twist_deg=0.0,
                )
                stats["tier1_hero"] += 1

        # TIER 2: Soft Tapered Collar-Length Outer Nape Wisps (Col 4/5 MAT_Hair_Soft -> silky wispy nape ends!)
        for i in range(22):
            s = -0.90 + 1.80 * (i + 0.5) / 22.0 + rng.uniform(-0.012, 0.012)
            pts, outs = sample_metahuman_mane_ribbon(
                groom, s, 0.52, rng.uniform(1.18, 1.28),
                lift_peak=0.0155, lift_root=0.0022, lift_tip=0.0082,
                segs=7, nape_drop=0.012,
            )
            for k in range(len(pts)):
                q = pts[k]
                outs[k] = Vector((q.x, max(0.08, q.y + 0.045), 0.16)).normalized()
            pts = wave_pts(pts, outs, rng.uniform(0.0012, 0.0022), 1.3, rng)
            pts = [groom.push_out(q, 0.0018) for q in pts]
            add_hair_card(
                B, pts, outs, 0.026, 4 if i % 2 == 0 else 5, MAT_IDX_SOFT, "mane_nape", HC,
                taper_root=0.84, taper_tip=0.62, ao_root=0.82, ao_tip=1.0,
                flip_u=(i % 2 == 1), cross_subdiv=False,
            )
            stats["tier2_nape"] += 1

        # TIER 3A: Soft Translucent Feathered Forehead & Temple Hairline Locks (Col 4, MAT_Hair_Soft!)
        for row_i, (cnt, t0_bias, t1_rng, w_rng, lp_v) in enumerate((
            (28, -0.02, (0.42, 0.58), (0.024, 0.028), 0.0110),  # delicate feathered front baby-hair hairline
            (18,  0.00, (0.56, 0.74), (0.026, 0.030), 0.0148),  # soft sweeping translucent bridge over crown
        )):
            for i in range(cnt):
                s = -0.96 + 1.92 * (i + 0.5) / cnt + rng.uniform(-0.012, 0.012)
                s = max(-0.98, min(0.98, s))
                pts, outs = sample_metahuman_mane_ribbon(
                    groom, s, max(0.0, t0_bias + rng.uniform(0.0, 0.012)), rng.uniform(*t1_rng),
                    lift_peak=lp_v, lift_root=0.0011, lift_tip=0.0065,
                    segs=8,
                )
                if row_i == 0:
                    tang = (pts[1] - pts[0]).normalized()
                    adv = rng.uniform(0.005, 0.009) + 0.0025 * math.exp(-((abs(s) / 0.28) ** 2))
                    p_pre = pts[0] - tang * adv
                    loc_b, n_b, _ = groom.nearest(p_pre)
                    if loc_b is not None:
                        pts[0] = loc_b + n_b * 0.0010
                pts = wave_pts(pts, outs, rng.uniform(0.0012, 0.0022), 1.3, rng)
                pts = [groom.push_out(q, 0.0010) for q in pts]
                add_hair_card(
                    B, pts, outs, rng.uniform(*w_rng), 4, MAT_IDX_SOFT, "hairline_soft", HC,
                    taper_root=0.90, taper_tip=0.58, ao_root=0.76, ao_tip=1.0,
                    flip_u=(i % 2 == 0), cross_subdiv=False,
                )
                stats["tier3_hairline_sb"] += 1

        # TIER 3B: Flush Diagonal Pre-Auricular Sideburns + Smooth Feathered Temple-to-Sideburn Bridge (ZERO stepped temple seam!)
        for side in (-1.0, 1.0):
            # 4 ultra-flush feathered Col 4 bridge locks sweeping cleanly BACK along outer temple into side mane (ZERO crease!)
            for bi in range(4):
                fb = bi / 3.0
                y0 = -0.096 + 0.018 * fb
                z0 = 1.822 - 0.012 * fb
                hit = groom.body.ray_cast(Vector((side * 0.25, y0, z0)), Vector((-side * 0.85, 0.52, 0.0)).normalized(), 0.45)
                if hit[0] is None:
                    continue
                p = hit[0] + hit[1] * 0.0012
                pts, outs = [p.copy()], [hit[1].copy()]
                length = 0.056 + 0.012 * fb
                ds, trav = 0.008, 0.0
                while trav < length:
                    t = trav / length
                    F = Vector((side * 0.04, 0.86, -0.50 - 0.18 * t)).normalized()
                    loc, n, _ = groom.nearest(p)
                    if loc is not None:
                        Ft = F - n * F.dot(n)
                        p = p + (Ft.normalized() if Ft.length > 1e-4 else F) * ds
                        loc2, n2, _ = groom.nearest(p)
                        if loc2 is not None:
                            p = loc2 + n2 * (0.0012 + 0.0004 * t)
                            outs.append(n2.copy())
                        else:
                            outs.append(hit[1].copy())
                    else:
                        p = p + F * ds
                        outs.append(hit[1].copy())
                    trav += ds
                    pts.append(p.copy())
                pts_r = [groom.push_out(q, 0.0011) for q in resample(pts, 4)]
                outs_r = [o.normalized() for o in resample(outs, 4)]
                add_hair_card(
                    B, pts_r, outs_r, 0.017, 4, MAT_IDX_SOFT, "temple_blend", HC,
                    taper_root=0.76, taper_tip=0.52, ao_root=0.66, ao_tip=0.90, cross_subdiv=False,
                )
                stats["tier3_hairline_sb"] += 1

            for i in range(5):
                fy = i / 4.0
                y0 = -0.074 + 0.022 * fy
                z0 = 1.806 - 0.014 * fy
                hit = groom.body.ray_cast(Vector((side * 0.25, y0, z0)), Vector((-side, 0.0, 0.0)), 0.45)
                if hit[0] is None:
                    continue
                h = 0.0011 + 0.0004 * (i % 2)
                p = hit[0] + hit[1] * h
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng.uniform(0.086, 0.102)
                ds, trav = 0.008, 0.0
                while trav < length:
                    t = trav / length
                    # Sweep naturally down-and-slightly-forward along pre-auricular hairline directly INTO cheek beard!
                    F = Vector((-side * 0.06, -0.18 - 0.14 * t, -1.0)).normalized()
                    loc, n, _ = groom.nearest(p)
                    if loc is not None:
                        Ft = F - n * F.dot(n)
                        p = p + (Ft.normalized() if Ft.length > 1e-4 else F) * ds
                        loc2, n2, _ = groom.nearest(p)
                        if loc2 is not None:
                            p = loc2 + n2 * (h + 0.0006 * t)
                            outs.append(((n2 + (p - BEARD_C).normalized()).normalized()))
                        else:
                            outs.append(hit[1].copy())
                    else:
                        p = p + F * ds
                        outs.append(hit[1].copy())
                    trav += ds
                    pts.append(p.copy())
                pts_r = [groom.push_out(q, 0.0011) for q in resample(pts, 5)]
                outs_r = [o.normalized() for o in resample(outs, 5)]
                # Dark-rooted Col 1/2 masked locks + slim front-border Col 4 wisps (ZERO pale shiny flat temple sheet!)
                is_front_wisp = (i == 0)
                add_hair_card(
                    B, pts_r, outs_r, 0.012 if is_front_wisp else 0.016,
                    4 if is_front_wisp else (1 if i % 2 == 0 else 2),
                    MAT_IDX_SOFT if is_front_wisp else MAT_IDX_NORSE,
                    "sideburn", BEARD_C, c_arch=0.10, taper_root=0.82, taper_tip=0.68,
                    ao_root=0.62, ao_tip=0.88, cross_subdiv=(not is_front_wisp),
                )
                stats["tier3_hairline_sb"] += 1

        # TIER 4: FULL-LENGTH Outer Translucent Flyaway Strands & Silhouette Breakers (Col 5, MAT_Hair_Soft!)
        #         Cleanly stepped +3.4mm outside Tier 1B -> soft wispy golden-auburn halo breaking silhouette everywhere!
        for i in range(28):
            s = -0.95 + 1.90 * (i + 0.5) / 28.0 + rng.uniform(-0.018, 0.018)
            s = max(-0.98, min(0.98, s))
            corner_taper = 1.0 - 0.16 * smooth01(0.72, 1.0, abs(s))
            pts, outs = sample_metahuman_mane_ribbon(
                groom, s, rng.uniform(0.00, 0.03), rng.uniform(1.14, 1.24),
                lift_peak=0.0168 * corner_taper, lift_root=0.0018, lift_tip=0.0085,
                segs=11, nape_drop=0.014,
            )
            pts = wave_pts(pts, outs, rng.uniform(0.0020, 0.0036), rng.uniform(1.3, 1.8), rng, depth_amp=0.0008)
            pts = [groom.push_out(q, 0.0020) for q in pts]
            add_hair_card(
                B, pts, outs, rng.uniform(0.024, 0.030), 5, MAT_IDX_SOFT, "flyaway_soft", HC,
                taper_root=0.84, taper_tip=0.66, ao_root=0.82, ao_tip=1.0,
                flip_u=(i % 2 == 0), cross_subdiv=False, twist_deg=rng.uniform(-4.0, 4.0),
            )
            stats["tier4_flyaways"] += 1

    else:
        # ---- HairUnderHelm: Strictly compressed -4.5mm deep inside Head_Layer_1_HairHelm & >= 6.5mm clear of SK_Helmet! ----
        # 0. Sleek compressed under-helmet hairline/temple/occipital rim cards (extends continuously to t=0.94 -> ZERO bald occipital gap!)
        for i in range(42):
            s = -0.96 + 1.92 * (i + 0.5) / 42.0
            pts, outs = sample_metahuman_mane_ribbon(
                groom, s, 0.05, 0.94,
                lift_peak=0.0012, lift_root=0.0009, lift_tip=0.0011, segs=8, nape_drop=0.0,
            )
            pts = [groom.clamp_helmet(q, inset=0.0046) for q in pts]
            add_hair_card(
                B, pts, outs, 0.028, 0 if i % 2 == 0 else 1, MAT_IDX_NORSE, "helm_under_base", HC,
                c_arch=0.08, taper_root=0.90, taper_tip=0.72, ao_root=0.66, ao_tip=0.88,
                flip_u=(i % 2 == 1), cross_subdiv=True,
            )
            stats["tier0_base"] += 1

        # 1. Fine wispy temple & sideburn locks tucked smoothly inside Vendel cheekguards -> merging into cheek beard!
        for side in (-1.0, 1.0):
            for tier_i, (h_base, n_l, w, col_t, mat_t, sub_c) in enumerate((
                (0.0014, 9, 0.018, 1, MAT_IDX_NORSE, True),   # sculpted strand-textured inner sideburn locks
                (0.0024, 7, 0.018, 4, MAT_IDX_SOFT,  True),   # soft translucent wispy outer temple/sideburn strands
            )):
                for i in range(n_l):
                    fy = (i + 0.25 * tier_i) / max(1.0, n_l - 0.3)
                    y0 = -0.104 + 0.056 * min(1.0, fy)
                    z0 = 1.810 - 0.014 * min(1.0, fy) + rng.uniform(-0.002, 0.002)
                    r_dir = Vector((-side * (0.60 + 0.40 * min(1.0, fy)), 0.40 * (1.0 - min(1.0, fy)), 0.0)).normalized()
                    hit = groom.body.ray_cast(Vector((side * 0.06, y0, z0)) - r_dir * 0.25, r_dir, 0.5)
                    if hit[0] is None:
                        continue
                    p = groom.clamp_helmet(hit[0] + hit[1] * h_base)
                    pts, outs = [p.copy()], [hit[1].copy()]
                    length = rng.uniform(0.095, 0.118)
                    ds, trav = 0.009, 0.0
                    while trav < length:
                        t = trav / length
                        y_flow = 0.14 * (1.0 - smooth01(0.0, 0.35, t)) - 0.24 * smooth01(0.35, 1.0, t)
                        F = Vector((-side * (0.06 + 0.12 * t), y_flow, -1.0)).normalized()
                        loc, n, _ = groom.nearest(p)
                        if loc is not None:
                            Ft = F - n * F.dot(n)
                            p = p + (Ft.normalized() if Ft.length > 1e-4 else F) * ds
                            loc2, n2, _ = groom.nearest(p)
                            if loc2 is not None:
                                p = groom.clamp_helmet(loc2 + n2 * (h_base + 0.0008 * t))
                                outs.append(((n2 + (p - BEARD_C).normalized()).normalized()))
                            else:
                                p = groom.clamp_helmet(p)
                                outs.append(hit[1].copy())
                        else:
                            p = groom.clamp_helmet(p + F * ds)
                            outs.append(hit[1].copy())
                        trav += ds
                        pts.append(p.copy())
                    pts_r = [groom.clamp_helmet(q) for q in resample(pts, 5)]
                    outs_r = [o.normalized() for o in resample(outs, 5)]
                    add_hair_card(
                        B, pts_r, outs_r, w, col_t, mat_t, "sideburn_helm", BEARD_C,
                        c_arch=0.10, taper_root=0.86, taper_tip=0.65, ao_root=0.78, ao_tip=1.0,
                        cross_subdiv=sub_c,
                    )
                    stats["tier3_hairline_sb"] += 1

        # 2. Flowing collar-length nape locks originating safely INSIDE the helmet rear rim (t0=0.56..0.63 -> ZERO bald gap AND 0.000mm poke!)
        for row_i, (cnt, col_t, mat_t, w_rng, ext_t, sub_c) in enumerate((
            (28, 0, MAT_IDX_NORSE, (0.028, 0.036), 1.12, True),   # dense inner nape locks starting right under helmet rear rim
            (22, 1, MAT_IDX_NORSE, (0.024, 0.032), 1.18, True),   # layered outer nape locks
            (18, 5, MAT_IDX_SOFT,  (0.022, 0.028), 1.22, True),   # wispy outer flyaways peeking under helmet nape!
        )):
            for i in range(cnt):
                s = -0.88 + 1.76 * (i + 0.5) / cnt + rng.uniform(-0.018, 0.018)
                pts, outs = sample_metahuman_mane_ribbon(
                    groom, s, rng.uniform(0.40, 0.48), rng.uniform(ext_t - 0.04, ext_t + 0.04),
                    lift_peak=0.0016 if row_i < 2 else 0.0024, lift_root=0.0012, lift_tip=0.0032,
                    segs=6, nape_drop=0.010,
                )
                pts = [groom.clamp_helmet(q, inset=0.0046) for q in pts]
                for k in range(len(pts)):
                    q = pts[k]
                    outs[k] = Vector((q.x, max(0.08, q.y + 0.045), 0.16)).normalized()
                add_hair_card(
                    B, pts, outs, rng.uniform(*w_rng), col_t, mat_t, "nape_helm", HC,
                    c_arch=0.10, taper_root=0.88, taper_tip=0.54, ao_root=0.68, ao_tip=0.92,
                    flip_u=(i % 2 == 1), cross_subdiv=sub_c,
                )
                stats["tier2_nape"] += 1

    return stats


# ----------------------------------------------------------------------------- Real 3D Eyebrow Cards (Both Modes!)
def build_eyebrows_v2(B: Builder, groom: Groom, mode: str) -> int:
    """Dense angled 3D eyebrow tuft cards seated cleanly on MetaHuman overhanging brow ridge
    (eye_mid.z + 0.015..0.029, matching neutral_face_front.png fierce low Nordic brows!)."""
    rng = random.Random(3030)
    n_cards = 0
    for side in (-1.0, 1.0):
        # Silky translucent 3D brow hairs (MAT_Hair_Soft!) seated DEAD-CENTER on MetaHuman's 4K brow line (z=1.791..1.799!)
        for layer_i, (cnt, col_i, mat_i, h_off, w_card, l_card) in enumerate((
            (9, 6, MAT_IDX_SOFT, 0.0007, 0.0080, 0.015),  # flush fine angled Norse brow hairs
            (5, 4, MAT_IDX_SOFT, 0.0011, 0.0090, 0.016),  # soft outer feathered brow hairs
        )):
            for i in range(cnt):
                f = i / max(1, cnt - 1)  # 0 = glabella/inner brow -> 1 = outer brow tail
                # Exact alignment to MetaHuman 4K brow texture with fine tapered outer orbital tail (ZERO boxy rectangular ends!)
                x0 = side * (0.012 + 0.041 * f)
                z_arch = 1.7915 + 0.0076 * math.sin(min(1.0, f * 1.12) * math.pi * 0.72) - 0.0044 * (f ** 2.1)
                z0 = z_arch + rng.uniform(-0.0007, 0.0007)
                hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 0.6)
                if hit[0] is None:
                    continue
                p = hit[0] + hit[1] * h_off
                grow = Vector((side * (0.76 + 0.24 * f), 0.26 * f, 0.34 * (1.0 - 1.65 * f))).normalized()
                pts, outs = [p.copy()], [hit[1].copy()]
                segs = 3
                ds = (l_card * (1.0 - 0.36 * (f ** 1.45))) / segs
                for k in range(segs):
                    loc, n, _ = groom.nearest(p)
                    gt = (grow - n * grow.dot(n)).normalized() if (loc is not None and (grow - n * grow.dot(n)).length > 1e-4) else grow
                    p = p + gt * ds
                    loc2, n2, _ = groom.nearest(p)
                    if loc2 is not None:
                        p = loc2 + n2 * (h_off + 0.0003 * (k + 1) / segs)
                        outs.append(n2.copy())
                    else:
                        outs.append(hit[1].copy())
                    if mode == "helm":
                        p = groom.clamp_helmet(p, inset=0.0045)
                    pts.append(p.copy())
                add_hair_card(
                    B, pts, outs, w_card * (1.0 - 0.68 * (f ** 1.45)), col_i, mat_i, "eyebrow",
                    EYE_MID + Vector((0.0, 0.05, 0.0)), taper_root=0.78, taper_tip=0.20,
                    ao_root=0.50, ao_tip=0.68, v0=0.04, v1=0.96,
                )
                n_cards += 1
    return n_cards


# ----------------------------------------------------------------------------- Heroic Viking Mustache & Beard (ZERO CLAY!)
def build_mustache_v2(B: Builder, groom: Groom, mode: str) -> int:
    """100% Real-Strand layered drooping Viking mustache framing MetaHuman mouth_center (z=1.7125)
    with soft central upper-lip wisps closing the horizontal lip-slit gap cleanly!"""
    n_cards = 0
    # Unified weathered Nordic auburn AO (0.64..0.88) matching scalp & braids — ZERO bright orange pop!
    cfgs = (
        (0.0014, 10, 0.017, 3, MAT_IDX_NORSE, 0.64, 0.86, True),
        (0.0030,  9, 0.016, 3, MAT_IDX_NORSE, 0.68, 0.88, True),
        (0.0048,  6, 0.015, 4, MAT_IDX_SOFT,  0.70, 0.90, False),
        (0.0062,  5, 0.014, 5, MAT_IDX_SOFT,  0.72, 0.90, False),
    )
    for li, (h, k_cnt, width, col_i, mat_i, ao_r, ao_t, sub_c) in enumerate(cfgs):
        rng = random.Random(4100 + li * 37)
        for side in (-1.0, 1.0):
            for i in range(k_cnt):
                fx = (i + 0.08) / k_cnt
                x0 = side * (0.0004 + 0.027 * fx)
                # Starts cleanly below nose_tip (1.745) across upper lip (1.734 -> 1.727)
                z0 = 1.7345 - 0.0052 * (fx ** 1.15) + rng.uniform(-0.0008, 0.0008)
                hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 0.8)
                if hit[0] is None:
                    continue
                h0 = min(h, 0.0016)
                p = hit[0] + hit[1] * h0
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng.uniform(0.056, 0.072) * (0.90 + 0.24 * fx)
                ds, trav = 0.006, 0.0
                while trav < length:
                    t = trav / length
                    cur_h = h0 + (h - h0) * smooth01(0.0, 0.28, t) + 0.0018 * t
                    F = Vector((side * (0.72 - 0.80 * t), -0.06, -(0.54 + 1.18 * t))).normalized()
                    loc, n, d = groom.nearest(p)
                    if loc is not None and d < 0.018:
                        Ft = F - n * F.dot(n)
                        p = p + (Ft.normalized() if Ft.length > 1e-4 else F) * ds
                        loc2, n2, _ = groom.nearest(p)
                        if loc2 is not None:
                            p = loc2 + n2 * cur_h
                    else:
                        p = groom.push_out(p + F * ds, cur_h)
                    trav += ds
                    pts.append(p.copy())
                    l2, n2, _ = groom.nearest(p)
                    outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.78, 0.0))).normalized())
                segs = 4 if mode == "helm" else 5
                pts_r = [groom.push_out(q, 0.0013) for q in resample(pts, segs)]
                outs_r = [o.normalized() for o in resample(outs, segs)]
                add_hair_card(
                    B, pts_r, outs_r, width * rng.uniform(0.92, 1.12), col_i, mat_i, "mustache",
                    BEARD_C + Vector((0.0, -0.04, 0.02)), taper_root=0.88, taper_tip=0.58,
                    ao_root=ao_r, ao_tip=ao_t, flip_u=(side < 0), cross_subdiv=sub_c,
                )
                n_cards += 1

    # Soft drooping central upper-lip mustache wisps closing the thin horizontal central lip-slit cleanly!
    rng_c = random.Random(4299)
    for i in range(6):
        u = -1.0 + 2.0 * (i + 0.5) / 6.0
        x0 = u * 0.0145
        z0 = 1.7305 - 0.0012 * (u * u) + rng_c.uniform(-0.0005, 0.0005)
        hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 0.8)
        if hit[0] is None:
            continue
        is_inner = (i in (2, 3))
        h0 = 0.0018 if is_inner else 0.0026
        p = hit[0] + hit[1] * h0
        pts, outs = [p.copy()], [hit[1].copy()]
        length = rng_c.uniform(0.023, 0.028)
        ds, trav = 0.005, 0.0
        while trav < length:
            t = trav / length
            F = Vector((u * (0.28 - 0.16 * t), -0.14 * (1.0 - 0.6 * t), -1.0)).normalized()
            p = groom.push_out(p + F * ds, h0 + 0.0014 * t)
            trav += ds
            pts.append(p.copy())
            l2, n2, _ = groom.nearest(p)
            outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.82, 0.0))).normalized())
        pts_r = [groom.push_out(q, 0.0014) for q in resample(pts, 3)]
        outs_r = [o.normalized() for o in resample(outs, 3)]
        add_hair_card(
            B, pts_r, outs_r, 0.0115 if is_inner else 0.0125,
            3 if is_inner else 4, MAT_IDX_NORSE if is_inner else MAT_IDX_SOFT,
            "mustache", BEARD_C + Vector((0.0, -0.04, 0.02)),
            taper_root=0.80, taper_tip=0.48, ao_root=0.60, ao_tip=0.82,
            flip_u=(u < 0), cross_subdiv=False,
        )
        n_cards += 1
    return n_cards


def build_beard_v2(B: Builder, groom: Groom, mode: str) -> int:
    """Full heroic Viking cheek/jaw/chin beard with smooth concave cheekline -> sideburn integration
    and dual-layer MAT_Hair_Norse (dense body) + MAT_Hair_Soft (feathered cheek border & outer flyaways)."""
    n_cards = 0

    # 1. Ultra-Soft Feathered Concave Norse Cheekline -> Sideburn Transition (ZERO hard stair-step edge!)
    rng_ch = random.Random(5200)
    for side in (-1.0, 1.0):
        for r_i, (dz_c, h_c, w_c, col_c, mat_c, n_ch) in enumerate((
            ( 0.003, 0.0011, 0.015, 4, MAT_IDX_SOFT,  12),  # ultra-feathered upper cheekline wisps fading into skin!
            (-0.007, 0.0024, 0.022, 3, MAT_IDX_NORSE,  9),  # dense mid-cheek volume layer sweeping into jaw
        )):
            for i in range(n_ch):
                frac = i / max(1, n_ch - 1)
                x0 = side * (0.026 + 0.048 * frac)
                # Smooth organic concave crescent with gentle stochastic feathering (no stair-step line!)
                z0 = 1.711 + 0.028 * (frac ** 2.1) + dz_c + rng_ch.uniform(-0.0022, 0.0022)
                y_tgt = -0.132 + 0.056 * (frac ** 1.30)  # ends cleanly at y~-0.076 ON MetaHuman sideburn!
                r_dir = Vector((-side * (0.14 + 0.78 * frac), 0.96 - 0.56 * frac, 0.0)).normalized()
                hit = groom.body.ray_cast(Vector((x0, y_tgt, z0)) - r_dir * 0.25, r_dir, 0.5)
                if hit[0] is None:
                    continue
                p = groom.clamp_helmet(hit[0] + hit[1] * h_c)
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng_ch.uniform(0.054, 0.072) * (1.0 - 0.16 * frac)
                ds, trav = 0.008, 0.0
                while trav < length:
                    t = trav / length
                    F = Vector((-side * (0.20 + 0.18 * frac), -0.22 - 0.14 * t, -1.0)).normalized()
                    loc, n, d = groom.nearest(p)
                    Ft = F - n * F.dot(n) if (loc is not None and d < 0.014) else F
                    p = groom.clamp_helmet(groom.push_out(p + Ft.normalized() * ds, h_c + 0.0020 * t))
                    trav += ds
                    pts.append(p.copy())
                    l2, n2, _ = groom.nearest(p)
                    outs.append(((n2 if n2 is not None else hit[1]) + (p - BEARD_C).normalized()).normalized())
                pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0012)) for q in resample(pts, 4)]
                outs_r = [o.normalized() for o in resample(outs, 4)]
                add_hair_card(
                    B, pts_r, outs_r, w_c, col_c, mat_c, "beard_cheek", BEARD_C,
                    taper_root=0.76 if r_i == 0 else 0.88, taper_tip=0.58, ao_root=0.66, ao_tip=0.88,
                )
                n_cards += 1

    # 2. Soul-Patch & Under-Lip Fan (closes hollow space below MetaHuman lower lip z=1.700 cleanly!)
    rng_sp = random.Random(5300)
    for i in range(7):
        u_s = -1.0 + 2.0 * i / 6.0
        x0 = u_s * 0.022
        z0 = 1.703 - 0.002 * (u_s ** 2) + rng_sp.uniform(-0.001, 0.001)
        hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 0.8)
        if hit[0] is None:
            continue
        p = hit[0] + hit[1] * 0.0018
        pts, outs = [p.copy()], [hit[1].copy()]
        length = rng_sp.uniform(0.056, 0.074)
        ds, trav = 0.008, 0.0
        while trav < length:
            t = trav / length
            F = Vector((-u_s * 0.14, -0.22 * (1.0 - 0.5 * t), -1.0)).normalized()
            p = groom.push_out(p + F * ds, 0.0022 + 0.003 * math.sin(t * math.pi))
            trav += ds
            pts.append(p.copy())
            l2, n2, _ = groom.nearest(p)
            outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.82, 0.0))).normalized())
        pts_r = resample(pts, 4)
        outs_r = [o.normalized() for o in resample(outs, 4)]
        add_hair_card(
            B, pts_r, outs_r, 0.017, 3 if abs(u_s) < 0.55 else 4,
            MAT_IDX_NORSE if abs(u_s) < 0.55 else MAT_IDX_SOFT,
            "beard_chin", BEARD_C, taper_root=0.86, taper_tip=0.60, ao_root=0.64, ao_tip=0.86,
        )
        n_cards += 1

    # 3. Full Plush Chin & Jaw Beard splitting organically into the 3 TAPERED BRAIDS (unified dark auburn AO!)
    rng_jb = random.Random(5400)
    tiers = (
        # (n_across, h_off, w, z_base, len_rng, col_i, mat_i, ao_r, sub_c)
        (20, 0.0024, 0.028, 1.696, (0.048, 0.058), 0, MAT_IDX_NORSE, 0.64, True),   # inner dense throat/chin fullness
        (22, 0.0062, 0.025, 1.702, (0.046, 0.058), 3, MAT_IDX_NORSE, 0.68, True),   # primary sculpted plush jaw/chin beard
        (18, 0.0100, 0.022, 1.704, (0.044, 0.054), 3, MAT_IDX_NORSE, 0.72, True),   # layered mid-chin gathering into braids
        (14, 0.0135, 0.022, 1.705, (0.048, 0.060), 5, MAT_IDX_SOFT,  0.76, False),  # outer wispy Viking beard flyaways!
    )
    for ti, (cnt, h_off, w_c, z_b, l_rng, col_i, mat_i, ao_r, sub_c) in enumerate(tiers):
        for i in range(cnt):
            s = -1.0 + 2.0 * (i + 0.5) / cnt + rng_jb.uniform(-0.025, 0.025)
            s = max(-0.98, min(0.98, s))
            au = abs(s)
            ang = s * 1.05
            z0 = z_b + 0.016 * (au ** 1.6) + rng_jb.uniform(-0.003, 0.003)
            r_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            hit = groom.body.ray_cast(Vector((0.0, -0.072, z0)) + r_dir * 0.25, -r_dir, 0.45)
            if hit[0] is None:
                continue
            h0 = min(h_off, 0.0024)
            p = groom.clamp_helmet(hit[0] + hit[1] * h0)
            pts, outs = [p.copy()], [((hit[1] + r_dir).normalized())]
            length = rng_jb.uniform(*l_rng) * (0.94 + 0.14 * math.sin(au * math.pi))
            ds, trav = 0.007, 0.0
            while trav < length:
                t = trav / length
                cur_h = h0 + (h_off - h0) * smooth01(0.0, 0.28, t) + 0.0024 * t
                # Gather gently toward the nearest of the 3 braid roots (center 0, flanks +-0.036)!
                tgt_x = 0.0 if au < 0.34 else (0.036 if s > 0 else -0.036)
                in_x = max(-0.38, min(0.38, (tgt_x - p.x) * 10.0))
                F = Vector((in_x, -0.22 * (1.0 - 0.40 * t), -1.0)).normalized()
                p = groom.clamp_helmet(groom.push_out(p + F * ds, cur_h))
                p = groom.push_chest_clear(p, min_y_clear=0.016)
                trav += ds
                pts.append(p.copy())
                l2, n2, _ = groom.nearest(p)
                outs.append(((n2 if n2 is not None else r_dir) + Vector((s * 0.35, -0.85, 0.0))).normalized())
            pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0014)) for q in resample(pts, 5)]
            outs_r = [o.normalized() for o in resample(outs, 5)]
            pts_r = wave_pts(pts_r, outs_r, rng_jb.uniform(0.0012, 0.0022), 1.6, rng_jb)
            add_hair_card(
                B, pts_r, outs_r, w_c * rng_jb.uniform(0.94, 1.06), col_i, mat_i, "beard_body", BEARD_C,
                c_arch=0.14, taper_root=0.88, taper_tip=0.62, ao_root=ao_r, ao_tip=0.90,
                flip_u=(i % 2 == 1), cross_subdiv=sub_c,
            )
            n_cards += 1

    return n_cards


# ----------------------------------------------------------------------------- Real Blender 5.2 Braid-Atlas Multi-Plane Braids + Gold Rings
def frame_at(pts: List[Vector], f: float) -> Tuple[Vector, Vector, Vector, Vector]:
    n = len(pts) - 1
    u = max(0.0, min(1.0, f)) * n
    i0 = min(n - 1, int(u))
    a = u - i0
    p = pts[i0].lerp(pts[i0 + 1], a)
    T = (pts[min(n, i0 + 1)] - pts[max(0, i0)]).normalized()
    D = Vector((0.0, -1.0, 0.0))
    D = (D - T * D.dot(T)).normalized()
    X = T.cross(D).normalized()
    return p, T, X, D


def add_revolved_gold_ring(
    B: Builder,
    centre: Vector,
    axis: Vector,
    X: Vector,
    r_in: float,
    thickness: float,
    half_h: float,
    is_cuff: bool,
    segs: int = 12,
) -> None:
    """Carved antique Nordic gold bead-ring (`MAT_Gold_Norse`, Slot 2) cinching each beard braid."""
    axis = axis.normalized()
    X = (X - axis * X.dot(axis)).normalized()
    Y = axis.cross(X).normalized()
    if is_cuff:
        prof = [
            (r_in, -half_h, 0.72),
            (r_in + thickness * 0.90, -half_h * 0.90, 0.94),
            (r_in + thickness * 1.10, -half_h * 0.50, 1.00),
            (r_in + thickness * 0.82, 0.0, 0.88),
            (r_in + thickness * 1.10, half_h * 0.50, 1.00),
            (r_in + thickness * 0.90, half_h * 0.90, 0.94),
            (r_in, half_h, 0.72),
        ]
    else:
        prof = [
            (r_in, -half_h, 0.72),
            (r_in + thickness * 0.85, -half_h * 0.75, 0.96),
            (r_in + thickness * 1.05, 0.0, 1.00),
            (r_in + thickness * 0.85, half_h * 0.75, 0.96),
            (r_in, half_h, 0.72),
        ]
    m = len(prof)
    grid = []
    for i in range(segs):
        th = math.tau * i / segs
        rdir = X * math.cos(th) + Y * math.sin(th)
        row = []
        for r, a_off, ao in prof:
            vp = centre + rdir * r + axis * a_off
            row.append(B.vert(vp, rdir, ao))
        grid.append(row)

    for i in range(segs):
        i1 = (i + 1) % segs
        u0, u1 = i / segs, (i + 1) / segs
        for k in range(m - 1):
            v0, v1 = k / (m - 1), (k + 1) / (m - 1)
            vs = (grid[i][k], grid[i1][k], grid[i1][k1 := k + 1], grid[i][k1])
            th_m = math.tau * (i + 0.5) / segs
            out_h = X * math.cos(th_m) + Y * math.sin(th_m)
            B.quad(vs, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), "gold_ring", MAT_IDX_GOLD, out_h)


def build_three_braids_v2(B: Builder, groom: Groom, mode: str) -> float:
    """V3 Organic Softly Tapered Flowing Norse Braids (`beowulf-front.png`, `beowulf-side.png`):
      - Plush broad top gather emerging seamlessly out of chin/jaw beard -> natural downward taper -> pointed feathery tassel!
      - Flanking braids curve gently INWARD toward center & all 3 drape naturally forward over the fur collar!
      - Overlapping curved beard-to-braid bridge locks erase any hard cut between chin beard and braids!
      - Strictly preserves min_braid_bottom_z >= 1.548m (>= 1.5cm clearance above torc)."""
    specs = [
        # (x_top, x_bot, z_top, z_bot, width, r_gold, is_center) — Flanking braids curve gently INWARD!
        ( 0.000,  0.000, 1.678, 1.548, 0.048, 0.0128, True),   # central braid: plush gather -> organic taper -> pointed tassel
        ( 0.037,  0.027, 1.684, 1.556, 0.036, 0.0098, False),  # left flanking braid curving naturally inward
        (-0.037, -0.027, 1.684, 1.556, 0.036, 0.0098, False),  # right flanking braid curving naturally inward
    ]
    min_z = 9.9
    segs = 10

    for x0, x1, z0, z1, width, r_gold, is_center in specs:
        spine: List[Vector] = []
        hit_top = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 0.8)
        y_chin = hit_top[0].y if hit_top[0] is not None else -0.140
        sgn_x = 0.0 if is_center else (1.0 if x0 > 0 else -1.0)
        for k in range(segs + 1):
            f = k / segs
            # Organic inward curve with subtle S-drape (ZERO rigid parallel vertical pipes!)
            x = x0 + (x1 - x0) * smooth01(0.05, 0.92, f) + sgn_x * 0.0022 * math.sin(f * math.pi)
            z = z0 + (z1 - z0) * f
            # Gentle forward-down chest drape matching beowulf-side.png!
            y = min(-0.130, y_chin) - 0.007 - 0.019 * smooth01(0.0, 0.55, f) - 0.006 * math.sin(f * math.pi)
            p = Vector((x, y, z))
            p = groom.push_out(p, 0.008 + 0.008 * smooth01(0.0, 0.30, f))
            p = groom.push_chest_clear(p, min_y_clear=0.020)
            spine.append(p)
            min_z = min(min_z, p.z)

        # Anatomically OVAL 3-plane ORGANIC TAPERED braid (broad plush top -> slimmer rings -> pointed feathery tassel!)
        for plane_i, (ang_deg, w_mul) in enumerate(((0.0, 1.04), (48.0, 0.80), (-48.0, 0.80))):
            ang = math.radians(ang_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            pts_p, outs_p = [], []
            for k in range(segs + 1):
                f = k / segs
                p, T, X, D = frame_at(spine, f)
                out_dir = (D * ca + X * sa).normalized()
                p_off = p + out_dir * (0.0005 * plane_i)
                pts_p.append(p_off)
                outs_p.append(out_dir)
            add_hair_card(
                B, pts_p, outs_p, width * w_mul,
                7, MAT_IDX_NORSE, "braid_cards", BEARD_C,
                c_arch=0.15 if plane_i == 0 else 0.08,
                taper_root=0.96, taper_tip=0.64,
                ao_root=0.68, ao_tip=0.92,
                v0=0.04, v1=0.99, flip_u=(plane_i == 2), cross_subdiv=True,
            )

        # Overlapping loose beard-to-braid bridge strands (Col 3/4) curving seamlessly from chin/jaw ONTO top 35% of each braid!
        for b_off, b_col, b_mat, b_w in ((-0.26, 3, MAT_IDX_NORSE, 0.42), (0.26, 3, MAT_IDX_NORSE, 0.42), (0.0, 4, MAT_IDX_SOFT, 0.48)):
            pts_br, outs_br = [], []
            for k in range(5):
                fk = k / 4.0
                f_sp = fk * 0.36
                p, T, X, D = frame_at(spine, f_sp)
                # Root starts slightly higher & wider inside the chin beard, gathering smoothly into the braid body!
                p_b = p + X * (b_off * width * (1.15 - 0.72 * fk)) + D * (width * (0.14 + 0.04 * math.sin(fk * math.pi)))
                if k == 0:
                    p_b = p_b + Vector((0.0, 0.004, 0.016))
                pts_br.append(p_b)
                outs_br.append((D * 0.88 + X * (b_off * 0.48)).normalized())
            add_hair_card(
                B, pts_br, outs_br, width * b_w, b_col, b_mat, "braid_bridge", BEARD_C,
                c_arch=0.10, taper_root=0.86, taper_tip=0.42, ao_root=0.66, ao_tip=0.88,
                flip_u=(b_off < 0), cross_subdiv=False,
            )

        # 2 translucent wispy flyaway halo ribbons (Col 5, MAT_Hair_Soft!) following the braid's organic downward taper!
        for sgn in (-1.0, 1.0):
            pts_f, outs_f = [], []
            for k in range(7):
                f = 0.14 + 0.86 * (k / 6.0)
                p, T, X, D = frame_at(spine, f)
                out_dir = (D * 0.72 + X * (sgn * 0.68)).normalized()
                q = p + X * (sgn * width * 0.32 * (1.0 - 0.34 * f)) - D * (width * 0.03)
                pts_f.append(q)
                outs_f.append(out_dir)
            add_hair_card(
                B, pts_f, outs_f, width * 0.44, 5, MAT_IDX_SOFT, "braid_fringe", BEARD_C,
                taper_root=0.82, taper_tip=0.56, ao_root=0.72, ao_tip=0.92, flip_u=(sgn < 0),
            )

        # 2 Snug Tapered Forged Antique Gold Nordic Rings matching the braid's organic downward taper above the pointed tassel!
        ring_segs = 10 if mode == "helm" else 12
        for fb, r_scale, is_cuff in ((0.54, 0.90, False), (0.76, 0.76, True)):
            pr, Tr, Xr, Dr = frame_at(spine, fb)
            rr = r_gold * r_scale
            add_revolved_gold_ring(
                B, pr, Tr, Xr,
                r_in=rr, thickness=rr * 0.28,
                half_h=rr * (0.52 if is_cuff else 0.36),
                is_cuff=is_cuff, segs=ring_segs,
            )

    return min_z


# ----------------------------------------------------------------------------- Materials (3 Slots!)
def make_materials(tex_dir: Path) -> Tuple[List[bpy.types.Material], Dict[str, str]]:
    def img_node(nt, path: Path, cs: str):
        n = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = cs
        n.image = im
        return n

    def build_hair_mat(name: str, is_soft: bool) -> bpy.types.Material:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"

        t_bc = img_node(nt, tex_dir / "T_Hair_BaseColor.png", "sRGB")
        t_al = img_node(nt, tex_dir / "T_Hair_Alpha.png", "Non-Color")
        t_ng = img_node(nt, tex_dir / "T_Hair_Normal.png", "Non-Color")  # OpenGL +G for Blender Cycles
        t_rt = img_node(nt, tex_dir / "T_Hair_Root.png", "Non-Color")
        t_id = img_node(nt, tex_dir / "T_Hair_ID.png", "Non-Color")
        t_dp = img_node(nt, tex_dir / "T_Hair_Depth.png", "Non-Color")
        for t in (t_bc, t_al, t_ng, t_rt, t_id, t_dp):
            nt.links.new(uv.outputs["UV"], t.inputs["Vector"])

        # Multiply Z-Depth micro-AO directly into calibrated deep-auburn 4K BaseColor + vertex AO (1:1 match Cycles & UE5!)
        mix_dp = nt.nodes.new("ShaderNodeMix")
        mix_dp.data_type = "RGBA"
        mix_dp.blend_type = "MULTIPLY"
        mix_dp.inputs["Factor"].default_value = 0.34 if not is_soft else 0.22
        nt.links.new(t_bc.outputs["Color"], mix_dp.inputs[6])
        nt.links.new(t_dp.outputs["Color"], mix_dp.inputs[7])

        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.50 if not is_soft else 0.38
        nt.links.new(mix_dp.outputs[2], mix_ao.inputs[6])
        nt.links.new(vc.outputs["Color"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

        # Roughness modulated by Strand ID (0.56..0.74 organic matte hair -> ZERO white specular plastic glare on temples/sideburns!)
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.58 if is_soft else 0.54
        mr.inputs["To Max"].default_value = 0.76 if is_soft else 0.72
        nt.links.new(t_id.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.10 if is_soft else 0.16
        if "Anisotropic" in bsdf.inputs:
            bsdf.inputs["Anisotropic"].default_value = 0.15
        if "Anisotropic Rotation" in bsdf.inputs:
            bsdf.inputs["Anisotropic Rotation"].default_value = 0.25

        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.85 if not is_soft else 0.65
        nt.links.new(t_ng.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        # Alpha: crisp masked cutout on Slot 0, silky smooth alpha on Slot 1
        if not is_soft:
            gt = nt.nodes.new("ShaderNodeMapRange")
            gt.clamp = True
            gt.inputs["From Min"].default_value = 0.28
            gt.inputs["From Max"].default_value = 0.44
            gt.inputs["To Min"].default_value = 0.0
            gt.inputs["To Max"].default_value = 1.0
            nt.links.new(t_al.outputs["Color"], gt.inputs["Value"])
            nt.links.new(gt.outputs["Result"], bsdf.inputs["Alpha"])
        else:
            nt.links.new(t_al.outputs["Color"], bsdf.inputs["Alpha"])
        return m

    m_norse = build_hair_mat("MAT_Hair_Norse", is_soft=False)
    m_soft = build_hair_mat("MAT_Hair_Soft", is_soft=True)

    # Slot 2: Forged Antique Gold Norse Ring (CC0 gold_ornate)
    gold_pbr = resolve_cc0_pbr("gold_ornate")
    if "MAT_Gold_Norse" in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials["MAT_Gold_Norse"])
    m_gold = bpy.data.materials.new("MAT_Gold_Norse")
    m_gold.use_nodes = True
    nt = m_gold.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = 0.94
    gold_tex: Dict[str, str] = {}
    gb_path = gold_pbr.get("base_color") or gold_pbr.get("color") or gold_pbr.get("albedo")
    if gb_path:
        t_gb = img_node(nt, Path(gb_path), "sRGB")
        mix_g = nt.nodes.new("ShaderNodeMix")
        mix_g.data_type = "RGBA"
        mix_g.blend_type = "MULTIPLY"
        mix_g.inputs["Factor"].default_value = 0.96
        mix_g.inputs[7].default_value = (0.64, 0.38, 0.045, 1.0)  # true linear antique gold #C99A35!
        nt.links.new(t_gb.outputs["Color"], mix_g.inputs[6])
        nt.links.new(mix_g.outputs[2], bsdf.inputs["Base Color"])
        gold_tex["base_color"] = rel(Path(gb_path))
    else:
        bsdf.inputs["Base Color"].default_value = (0.64, 0.38, 0.045, 1.0)
    if gold_pbr.get("roughness"):
        t_gr = img_node(nt, Path(gold_pbr["roughness"]), "Non-Color")
        mr_g = nt.nodes.new("ShaderNodeMapRange")
        mr_g.inputs["To Min"].default_value = 0.22
        mr_g.inputs["To Max"].default_value = 0.44
        nt.links.new(t_gr.outputs["Color"], mr_g.inputs["Value"])
        nt.links.new(mr_g.outputs["Result"], bsdf.inputs["Roughness"])
        gold_tex["roughness"] = rel(Path(gold_pbr["roughness"]))
    else:
        bsdf.inputs["Roughness"].default_value = 0.30
    if gold_pbr.get("normal_gl"):
        t_gn = img_node(nt, Path(gold_pbr["normal_gl"]), "Non-Color")
        nm_g = nt.nodes.new("ShaderNodeNormalMap")
        nm_g.inputs["Strength"].default_value = 0.65
        nt.links.new(t_gn.outputs["Color"], nm_g.inputs["Color"])
        nt.links.new(nm_g.outputs["Normal"], bsdf.inputs["Normal"])
        gold_tex["normal_gl"] = rel(Path(gold_pbr["normal_gl"]))
    return [m_norse, m_soft, m_gold], gold_tex


# ----------------------------------------------------------------------------- Audit & Helmet BVH Verification
def check_helmet_bvh(obj, helm_shell_obj, sk_helmet_obj) -> dict:
    bm_h = bmesh.new(); bm_h.from_mesh(helm_shell_obj.data); bm_h.transform(helm_shell_obj.matrix_world); bm_h.normal_update()
    bvh_h = BVHTree.FromBMesh(bm_h); bm_h.free()

    outside_h = 0
    max_out_mm = 0.0
    for v in obj.data.vertices:
        wp = obj.matrix_world @ v.co
        if wp.z >= 1.725 or (wp.z >= 1.690 and wp.y > -0.105):
            loc, n, _, d = bvh_h.find_nearest(wp)
            if loc is not None and d < 0.04 and n.dot((loc - HC).normalized()) > 0.25:
                sd = (wp - loc).dot(n)
                if sd > 0.0002:
                    outside_h += 1
                    max_out_mm = max(max_out_mm, sd * 1000.0)

    sk_pen = 0
    sk_min_d = 999.0
    if sk_helmet_obj is not None:
        bm_s = bmesh.new(); bm_s.from_mesh(sk_helmet_obj.data); bm_s.transform(sk_helmet_obj.matrix_world); bm_s.normal_update()
        bvh_s = BVHTree.FromBMesh(bm_s); bm_s.free()
        for v in obj.data.vertices:
            wp = obj.matrix_world @ v.co
            if wp.z >= 1.710:
                loc, n, _, d = bvh_s.find_nearest(wp)
                if loc is not None:
                    sk_min_d = min(sk_min_d, d * 1000.0)
                    # True helmet collision only if within 1.5mm of helmet wall (SK_Helmet sits +5.3mm outside Head_Layer_1!)
                    if d < 0.0015:
                        sk_pen += 1

    return {
        "checked_against_sk_helmet": sk_helmet_obj is not None,
        "helmet_blend": rel(HELMET_BLEND) if HELMET_BLEND.is_file() else None,
        "head_layer_1_hairhelm": {"outside_verts": outside_h, "max_outside_mm": round(max_out_mm, 3)},
        "sk_helmet_v2": {"penetrating_verts": sk_pen, "min_surface_dist_mm": round(sk_min_d, 3)},
        "passed": (outside_h == 0 and sk_pen == 0 and sk_min_d >= 2.0),
    }


def compute_per_slot_uv_p95(obj) -> float:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.active
    by_mat: Dict[int, List[float]] = {}
    for f in bm.faces:
        a3 = f.calc_area()
        if a3 < 1e-10:
            continue
        uvs = [l[uv_l].uv for l in f.loops]
        auv = abs(sum(uvs[i][0] * uvs[(i + 1) % len(uvs)][1] - uvs[(i + 1) % len(uvs)][0] * uvs[i][1] for i in range(len(uvs)))) * 0.5
        if auv > 1e-10:
            by_mat.setdefault(f.material_index, []).append(math.sqrt(auv / a3))
    bm.free()
    worst = 1.0
    for arr_l in by_mat.values():
        arr = np.array(arr_l, dtype=np.float64)
        med = float(np.median(arr))
        rel_s = np.maximum(arr / max(med, 1e-6), med / np.maximum(arr, 1e-6))
        worst = max(worst, float(np.percentile(rel_s, 95)))
    return round(worst, 3)


def build_module(mode: str, out_blend: Path, report_json: Path) -> None:
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    body = bpy.data.objects["Mannequin_Body"]
    scalp = bpy.data.objects["Mannequin_Scalp"]
    helm_shell = bpy.data.objects.get("Head_Layer_1_HairHelm") if mode == "helm" else None
    l2 = bpy.data.objects.get("Layer_2_Armor")
    l4 = bpy.data.objects.get("Layer_4_OuterCloth")
    arm = bpy.data.objects.get("ARM_Hero_Master")

    sk_helmet = None
    if mode == "helm" and HELMET_BLEND.is_file():
        with bpy.data.libraries.load(str(HELMET_BLEND), link=False) as (src, dst):
            dst.objects = [n for n in src.objects if n == "SK_Helmet"]
        if dst.objects:
            sk_helmet = dst.objects[0]
            bpy.context.collection.objects.link(sk_helmet)

    groom = Groom(body, scalp, helm_shell, l2, l4, sk_helmet)
    B = Builder()

    scalp_stats = build_scalp_hair_v2(B, groom, mode)
    n_brows = build_eyebrows_v2(B, groom, mode)
    n_must = build_mustache_v2(B, groom, mode)
    n_beard = build_beard_v2(B, groom, mode)
    min_braid_z = build_three_braids_v2(B, groom, mode)

    # Final strict vertex-level BVH clamp on HairUnderHelm: -4.5mm inside Head_Layer_1_HairHelm AND >= 6.0mm clear of SK_Helmet!
    if mode == "helm" and groom.helm is not None:
        for _ in range(4):
            for v in B.bm.verts:
                wp = v.co
                if wp.z >= 1.715 or (wp.z >= 1.685 and wp.y > -0.105):
                    loc, n, _, d = groom.helm.find_nearest(wp)
                    if loc is not None and d < 0.045 and n.dot((loc - HC).normalized()) > 0.25:
                        sd = (wp - loc).dot(n)
                        if sd > -0.0040:
                            v.co = loc - n * 0.0045
                            groom.clamped_helm += 1
                if groom.sk_helmet is not None and v.co.z >= 1.705:
                    loc_s, _, _, d_s = groom.sk_helmet.find_nearest(v.co)
                    if loc_s is not None and d_s < 0.0060:
                        in_dir = (HC - v.co)
                        if in_dir.length > 1e-5:
                            v.co = v.co + in_dir.normalized() * (0.0062 - d_s)
                            groom.clamped_helm += 1
                if v.co.z >= 1.715 and v.co.y > -0.05:
                    v.co = groom.push_out(v.co, 0.0013)

    # Clean up appended helmet materials before creating our 3 exact bible materials
    if sk_helmet is not None:
        sk_helmet.data.materials.clear()
    tex_dir = (PART_BARE if mode == "bare" else PART_HELM) / "textures"
    mats, gold_tex = make_materials(tex_dir)
    obj_name = "SK_HairBare" if mode == "bare" else "SK_HairUnderHelm"
    obj = B.to_object(obj_name, mats, arm)

    # Metrics before cleaning mannequin objects
    tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    uv_p95 = compute_per_slot_uv_p95(obj)
    helm_bvh = check_helmet_bvh(obj, helm_shell, sk_helmet) if mode == "helm" else None

    # Remove all non-module objects except ARM_Hero_Master & our hair SK mesh
    keep = {obj.name}
    if arm is not None:
        keep.add(arm.name)
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)

    # Pack all 4K textures & gold PBR into the exported .blend
    bpy.ops.file.pack_all()
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)

    report = {
        "pipeline_version": "v2_metahuman_real_hair_curves_4k",
        "mode": mode,
        "object": obj_name,
        "tris": tris,
        "material_slots": [m.name for m in mats],
        "faces_by_group": B.face_groups,
        "counts": {
            **scalp_stats,
            "eyebrow_cards": n_brows,
            "mustache_cards": n_must,
            "beard_cards": n_beard,
            "braids": 3,
        },
        "uv_stretch_p95": uv_p95,
        "min_braid_bottom_z_m": round(min_braid_z, 4),
        "verts_pushed_out": groom.pushed_out,
        "verts_clamped_in_helm": groom.clamped_helm,
        "helmet_clearance_bvh": helm_bvh,
        "gold_textures": gold_tex,
    }
    report_json.parent.mkdir(parents=True, exist_ok=True)
    report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"=== [BEOWULF HAIR V2] {json.dumps(report)} ===")
    assert min_braid_z >= 1.545, f"Braid bottom Z too low: {min_braid_z:.4f} < 1.545!"
    if helm_bvh is not None:
        assert helm_bvh["passed"], f"HairUnderHelm helmet BVH failed: {helm_bvh}"


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["both"]
    mode_arg = argv[0] if argv else "both"
    if mode_arg in ("both", "bare"):
        build_module("bare", PART_BARE / "export" / "HairBare.blend", PART_BARE / "work" / "build_report.json")
    if mode_arg in ("both", "helm"):
        build_module("helm", PART_HELM / "export" / "HairUnderHelm.blend", PART_HELM / "work" / "build_report.json")


if __name__ == "__main__":
    main()
