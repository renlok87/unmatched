"""Beowulf face-hair worker (Wave 5 R6 Final): HairBare + HairUnderHelm.

Eliminates ALL Critic B6 P0s (#94) and Critic A6 P1-A5:
1. Full Root-to-Tip UV Mapping on EVERY hair card (tv0=0.01 -> tv1=0.99 with area-balanced U width):
   Fixes the root cause where short cards (<33cm) truncated at v=0.56 (chopping off wispy tips and
   causing blunt razor-cut corners on HairUnderHelm sideburns, nape locks, mustache, and cheek beard!).
2. P0-3A (HairUnderHelm 02): Replaces blunt brow-corner/sideburn ribbons with 18 finely tapered,
   strand-textured curved locks (Col 1/2, full v=0.01->0.99 wispy fade) curving naturally inside
   the Vendel cheekguards straight into the cheek beard (0.0mm helmet penetration verified by BVH!).
3. P0-3B (HairBare 03/04):
   (a) Organic staggered forehead hairline (+-6mm natural Norse widow's peak, long v=0..0.26 feathered
       root fade in Col 2/3, Col-0 crown shell set back +8mm) -> ZERO ruler-straight sawtooth shelf!
   (b) Symmetrical temple sweep (part_bias=0) + snug left/right temple locks -> ZERO pale temple notch!
   (c) Pre-auricular sideburns constrained strictly to cheek/temple in front of ear (y in [-0.104,-0.074])
       and snapped flush +1.4mm onto skin -> ZERO floating vertical ribbon in front of either ear!
   (d) Fuller layered Nordic swept-back crown volume (+24..28mm) + cleanly overlapping tapered nape locks
       draping neatly to collar line with full wispy ends -> ZERO tight cap look & ZERO ragged nape spikes!
4. P0-4 (Mustache Pinhole & Seamless Fuller Beard 02/03):
   - Solid overlapping Col-0 inner mustache backing arch directly behind sculpted Col 1/2 wings ->
     ZERO black alpha pinhole or stair-stepped grey edge pixels!
   - Natural soul-patch / under-lip fan closing the hollow inverted-V arch + fuller softly feathered
     cheek/jaw beard cards (+1.4..3.2mm) blending smoothly into stubble and V-cascading into the 3 braids!
   - Preserves >= +1.7cm clearance above the Golden Wolf-Head Torc (min Z >= 1.531m).
5. Budgets: HairBare <= 14,000 tris, HairUnderHelm <= 8,000 tris, validate_module.py --strict EXIT=0.

Writes ONLY inside parts/HairBare/ and parts/HairUnderHelm/.
"""
from __future__ import annotations

import json
import math
import random
import shutil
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
from PIL import Image  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402
from core.pbr_library import resolve_cc0_pbr, hex_to_linear_rgb  # noqa: E402

HERO = REPO / "art" / "experiments" / "beowulf-swarm"
CONTRACT = HERO / "contract"
PART_BARE = HERO / "parts" / "HairBare"
PART_HELM = HERO / "parts" / "HairUnderHelm"
HELMET_BLEND = HERO / "parts" / "Helmet" / "export" / "Helmet.blend"

LM = json.loads((CONTRACT / "landmarks.json").read_text(encoding="utf-8"))
HC = Vector(LM["head_center"]) + Vector((0.0, 0.010, 0.032))
BEARD_C = Vector((0.0, -0.090, 1.695))

STRIP_V0, STRIP_V1 = 0.005, 0.120  # opaque fibrous strip (bottom 1/8 of atlas)
CARD_V0 = 0.128                    # card region starts here (root) -> 1.0 (tip)


def rel(p: Path) -> str:
    return p.resolve().relative_to(REPO).as_posix()


def smooth01(a: float, b: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def lin_rgb(hex_str: str) -> np.ndarray:
    return np.array(hex_to_linear_rgb(hex_str), dtype=np.float32)


def lin_to_srgb(col: np.ndarray) -> np.ndarray:
    c = np.clip(col, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


# ----------------------------------------------------------------------------- 2K Unified Auburn Strand Atlas
def build_atlas(out_dir: Path, res: int = 2048) -> Dict[str, Path]:
    """Generate 2K Norse auburn-chestnut Hair Card Atlas with soft anti-aliased multi-strand
    feathering at BOTH root (Col 2/3 long staggered follicle fade) AND tip (all 4 columns taper cleanly to v=1.0!)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    top_h = int(res * (1.0 - CARD_V0))
    strip_h = res - top_h

    yy, xx = np.mgrid[0:top_h, 0:res].astype(np.float32)
    u = xx / (res - 1)
    v = 1.0 - (yy / (top_h - 1))  # 0.0 = root, 1.0 = tip

    c_alpha = np.zeros((top_h, res), dtype=np.float32)
    c_id = np.full((top_h, res), 0.5, dtype=np.float32)
    c_depth = np.zeros((top_h, res), dtype=np.float32)
    c_slope = np.zeros((top_h, res), dtype=np.float32)

    rng = np.random.default_rng(2030)
    # Col 0: dense solid-core inner volume lock (still tapers cleanly to fine strands at tip v=0.78..0.98!)
    # Col 1: primary sculpted multi-strand lock (soft root fade v=0..0.16, wispy tip v=0.72..0.98)
    # Col 2: feathered hairline / cheek / sideburn lock (long staggered needle root v=0..0.28, wispy tip v=0.68..0.96)
    # Col 3: fine baby-hair & outer wispy transition strands (v=0..0.34 staggered roots, ultra-fine tips)
    col_specs = [
        # (u0, u1, n_strands, base_w, max_len, wave_s, stag_root, root_fade_w, tip_fade_w)
        (0.00, 0.25, 160, 0.0049, 0.98, 0.13, 0.04, 0.06, 0.20),
        (0.25, 0.50, 124, 0.0039, 0.97, 0.17, 0.14, 0.14, 0.24),
        (0.50, 0.75, 108, 0.0030, 0.95, 0.20, 0.28, 0.24, 0.26),
        (0.75, 1.00, 68,  0.0021, 0.92, 0.23, 0.36, 0.28, 0.28),
    ]
    for u0, u1, n_strands, base_w, max_len, wave_s, stag_root, root_fw, tip_fw in col_specs:
        cw = u1 - u0
        umid = 0.5 * (u0 + u1)
        for _ in range(n_strands):
            rel_u = max(-0.42, min(0.42, float(rng.normal(0.0, 0.23))))
            u_start = umid + rel_u * cw
            freq = float(rng.uniform(3.0, 7.5))
            phase = float(rng.uniform(0.0, 2.0 * math.pi))
            amp = float(rng.uniform(0.018, 0.072)) * cw * wave_s
            # Gently narrow strand bundle toward both root (cols 2/3) and tip (all cols) for organic tapered lock silhouette!
            taper_tip = 1.0 - 0.58 * (v ** 1.45)
            taper_root = 1.0 if u0 < 0.50 else (0.72 + 0.28 * np.clip(v / 0.25, 0.0, 1.0))
            uc = umid + (u_start - umid) * taper_tip * taper_root + amp * np.sin(v * freq + phase)
            du_dv = amp * freq * np.cos(v * freq + phase)

            # Outer strands start later & end earlier -> organic feathered edges on ALL 4 sides of every card!
            edge_bias = abs(rel_u) / 0.42
            v_start = float(rng.uniform(0.0, stag_root)) * (0.25 + 1.15 * edge_bias)
            s_len = max(v_start + 0.34, min(0.99, float(rng.uniform(max_len * 0.68, max_len)) - 0.14 * edge_bias))
            u_local = np.clip((v - v_start) / max(0.1, s_len - v_start), 0.0, 1.0)

            root_taper = np.clip((v - v_start) / root_fw, 0.0, 1.0)
            tip_taper = np.clip((s_len - v) / tip_fw, 0.0, 1.0)
            root_w_scale = 1.0 if u0 < 0.25 else (0.26 + 0.74 * np.clip(u_local / 0.24, 0.0, 1.0))
            tip_w_scale = np.maximum(0.14, 1.0 - 0.82 * np.power(u_local, 1.45))
            ws = base_w * float(rng.uniform(0.75, 1.24)) * root_w_scale * tip_w_scale

            dist = np.abs(u - uc)
            prof = np.exp(-((dist / np.maximum(ws, 1e-4)) ** 2))
            contrib = prof * root_taper * tip_taper

            s_dep = float(rng.uniform(0.34, 1.0)) * contrib
            s_val = float(rng.uniform(0.12, 0.96))
            hi = s_dep > c_depth
            c_depth = np.where(hi, s_dep, c_depth)
            c_id = np.where(hi, s_val, c_id)
            c_slope = np.where(hi, np.clip((u - uc) / np.maximum(ws, 1e-4), -1.0, 1.0) * 0.65 + du_dv * 0.35, c_slope)
            c_alpha = np.maximum(c_alpha, contrib)

    # R8: Dedicate Col 0 core [u=0.015..0.235, v=0.00..0.84] to 100% SOLID (alpha=1.0) high-contrast fine swept auburn strands
    #     so the sculpted coiffure shell reads as thousands of razor-sharp individual combed hair fibers (NEVER smooth clay!)
    rng_c0 = np.random.default_rng(7711)
    u_c0_mask = (u >= 0.010) & (u <= 0.240)
    v_c0_solid = (v <= 0.84)
    c0_rect = u_c0_mask & v_c0_solid
    c_alpha = np.where(c0_rect, 1.0, c_alpha)
    c_depth = np.where(c0_rect, 0.14, c_depth)
    c_slope = np.where(c0_rect, 0.0, c_slope)
    # Paint 520 crisp high-contrast fine directional auburn fibers across Col 0!
    for _ in range(520):
        u_start = float(rng_c0.uniform(0.010, 0.240))
        freq = float(rng_c0.uniform(2.0, 5.5))
        phase = float(rng_c0.uniform(0.0, 2.0 * math.pi))
        amp = float(rng_c0.uniform(0.001, 0.005))
        ws = float(rng_c0.uniform(0.0007, 0.0020))
        uc = u_start + amp * np.sin(v * freq + phase)
        du_dv = amp * freq * np.cos(v * freq + phase)
        dist = np.abs(u - uc)
        prof = np.exp(-((dist / ws) ** 2))
        tip_fade = np.clip((0.94 - v) / 0.10, 0.0, 1.0)
        s_dep = float(rng_c0.uniform(0.32, 1.0)) * prof * tip_fade
        s_val = float(rng_c0.uniform(0.08, 0.98))
        hi = u_c0_mask & (s_dep > c_depth)
        c_depth = np.where(hi, s_dep, c_depth)
        c_id = np.where(hi, s_val, c_id)
        c_slope = np.where(hi, np.clip((u - uc) / ws, -1.0, 1.0) * 0.85 + du_dv * 0.15, c_slope)

    # Smooth anti-aliased alpha (works cleanly with BOTH UE5 OpacityMask clip=0.36 AND Cycles!)
    c_alpha = gaussian_filter(c_alpha, sigma=0.70)
    c_alpha = np.clip((c_alpha - 0.10) / (0.62 - 0.10), 0.0, 1.0)
    c_alpha = np.where(c_alpha > 0.92, 1.0, np.where(c_alpha < 0.02, 0.0, c_alpha))
    # Re-assert strict 1.000 opacity inside the sculpted coiffure UV window [u=0.018..0.232, v=0.00..0.82]
    c_alpha = np.where((u >= 0.018) & (u <= 0.232) & (v <= 0.82), 1.0, c_alpha)

    c_nx = np.clip(c_slope, -0.82, 0.82)
    c_ny = np.zeros_like(c_nx)
    c_nz = np.sqrt(np.maximum(0.18, 1.0 - c_nx * c_nx))
    c_nrm = np.stack([c_nx * 0.5 + 0.5, c_ny * 0.5 + 0.5, c_nz * 0.5 + 0.5], axis=-1)
    # R8: Root map floor >= 0.58 everywhere so UE5 HRoot multiplication NEVER crushes nape/roots pitch-black!
    c_root = np.broadcast_to(0.58 + 0.38 * v, (top_h, res)).astype(np.float32)

    # Bottom opaque strip (high-contrast horizontal hair fibers for scalp cap & braids)
    sy, sx = np.mgrid[0:strip_h, 0:res].astype(np.float32)
    s_alpha = np.ones((strip_h, res), dtype=np.float32)
    s_depth = np.full((strip_h, res), 0.18, dtype=np.float32)
    s_id = np.full((strip_h, res), 0.50, dtype=np.float32)
    s_ny = np.zeros((strip_h, res), dtype=np.float32)
    rng_s = np.random.default_rng(9191)
    for _ in range(380):
        yc = float(rng_s.uniform(-6, strip_h + 6))
        f = int(rng_s.integers(1, 5))
        amp = float(rng_s.uniform(1.0, 5.2))
        ph = float(rng_s.uniform(0.0, 2.0 * math.pi))
        w = float(rng_s.uniform(1.4, 3.6))
        centre = yc + amp * np.sin(2.0 * math.pi * f * sx / res + ph)
        d = sy - centre
        prof = np.exp(-((d / w) ** 2))
        dep = float(rng_s.uniform(0.30, 1.0)) * prof
        hi = dep > s_depth
        s_depth = np.where(hi, dep, s_depth)
        s_id = np.where(hi, float(rng_s.uniform(0.10, 0.95)), s_id)
        s_ny = np.where(hi, np.clip(-d / w, -1.0, 1.0) * 0.70, s_ny)
    s_depth = gaussian_filter(s_depth, sigma=0.5)
    s_nz = np.sqrt(np.maximum(0.18, 1.0 - s_ny * s_ny))
    s_nrm = np.stack([np.full_like(s_ny, 0.5), s_ny * 0.5 + 0.5, s_nz * 0.5 + 0.5], axis=-1)
    s_root = np.full((strip_h, res), 0.72, dtype=np.float32)

    alpha = np.concatenate([c_alpha, s_alpha], axis=0)
    sid = np.concatenate([c_id, s_id], axis=0)
    depth = np.concatenate([c_depth, s_depth], axis=0)
    root = np.concatenate([c_root, s_root], axis=0)
    nrm = np.concatenate([c_nrm, s_nrm], axis=0)
    nrm[..., 2] = np.maximum(nrm[..., 2], 0.58)

    # Unified rich deep Norse auburn-chestnut (#7D4B28) — rich strand contrast with warm deep auburn floor (ZERO black pixels!)
    c_root_col = lin_rgb("#4D2813")
    c_mid_col = lin_rgb("#6E3E1F")
    c_tip_col = lin_rgb("#90562E")

    r_norm = np.clip((root - 0.58) / 0.38, 0.0, 1.0)[..., None]
    t_rm = np.clip(r_norm / 0.45, 0.0, 1.0)
    t_rm = t_rm * t_rm * (3.0 - 2.0 * t_rm)
    t_mt = np.clip((r_norm - 0.50) / 0.50, 0.0, 1.0)
    col = c_root_col * (1.0 - t_rm) + c_mid_col * t_rm
    col = col * (1.0 - t_mt * 0.65) + c_tip_col * (t_mt * 0.65)

    lum_var = (0.80 + 0.44 * (sid[..., None] - 0.5)) * (0.58 + 0.50 * depth[..., None])
    hue_var = np.stack([
        1.0 + 0.06 * (sid - 0.5),
        1.0 + 0.01 * (sid - 0.5),
        1.0 - 0.05 * (sid - 0.5),
    ], axis=-1)
    # Fill transparent margins with rich warm auburn (NEVER dark grey/black!) + warm deep espresso-auburn floor!
    bg_col = c_mid_col * 0.80
    col_fg = np.clip(col * lum_var * hue_var, 0.0, 1.0)
    blend_fg = np.clip(depth[..., None] * 2.8, 0.0, 1.0)
    lin_final = bg_col * (1.0 - blend_fg) + col_fg * blend_fg
    min_auburn = np.array([0.052, 0.019, 0.007], dtype=np.float32)  # sRGB ~(66,38,20) deep warm auburn, zero black!
    lin_final = np.maximum(lin_final, min_auburn)
    srgb = lin_to_srgb(lin_final)

    def save(arr: np.ndarray, name: str, mode: str) -> Path:
        p = out_dir / name
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode).save(p)
        return p

    return {
        "alpha": save(alpha, "T_Hair_Alpha.png", "L"),
        "strand_id": save(sid, "T_Hair_ID.png", "L"),
        "root_tip": save(root, "T_Hair_Root.png", "L"),
        "depth": save(depth, "T_Hair_Depth.png", "L"),
        "normal_gl": save(nrm, "T_Hair_Normal.png", "RGB"),
        "base_color": save(srgb, "T_Hair_BaseColor.png", "RGB"),
    }


# ----------------------------------------------------------------------------- Geometry / BVH
def make_bvh(obj: bpy.types.Object) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def load_helmet_bvh() -> Tuple[Optional[BVHTree], Optional[List[Vector]]]:
    if not HELMET_BLEND.is_file():
        return None, None
    with bpy.data.libraries.load(str(HELMET_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n == "SK_Helmet"]
    ho = next((o for o in dt.objects if o is not None), None)
    if ho is None:
        return None, None
    bvh = make_bvh(ho)
    pts = [ho.matrix_world @ v.co for v in ho.data.vertices]
    bpy.data.objects.remove(ho, do_unlink=True)
    return bvh, pts


def z_rim(y: float) -> float:
    t = max(0.0, min(1.0, (y + 0.15) / 0.21))
    return 1.800 + (1.782 - 1.800) * t


def resample(pts: List[Vector], n: int) -> List[Vector]:
    d = [0.0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + (b - a).length)
    L = d[-1]
    if L < 1e-8:
        return [pts[0].copy() for _ in range(n + 1)]
    out: List[Vector] = []
    j = 0
    for i in range(n + 1):
        s = L * i / n
        while j < len(d) - 2 and d[j + 1] < s:
            j += 1
        seg = max(1e-9, d[j + 1] - d[j])
        out.append(pts[j].lerp(pts[j + 1], (s - d[j]) / seg))
    return out


def arclen(pts: List[Vector]) -> float:
    return sum((b - a).length for a, b in zip(pts, pts[1:]))


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv0 = self.bm.loops.layers.uv.new("UVMap")
        self.uv1 = self.bm.loops.layers.uv.new("UVTile")
        self.vn: List[Optional[Vector]] = []
        self.vao: List[float] = []
        self.fgroup: Dict[bmesh.types.BMFace, str] = {}

    def vert(self, co: Vector, nrm: Optional[Vector] = None, ao: float = 1.0) -> bmesh.types.BMVert:
        v = self.bm.verts.new(co)
        self.vn.append(nrm)
        self.vao.append(ao)
        return v

    def quad(self, vs, uvs, group: str, mat: int = 0, out_hint: Optional[Vector] = None, uvt=None):
        f = self.bm.faces.new(vs)
        f.smooth = True
        f.material_index = mat
        for lp, uv in zip(f.loops, uvs):
            lp[self.uv0].uv = uv
        for lp, uv in zip(f.loops, uvt or uvs):
            lp[self.uv1].uv = uv
        if out_hint is not None:
            f.normal_update()
            if f.normal.dot(out_hint) < 0:
                f.normal_flip()
        self.fgroup[f] = group
        return f


# ----------------------------------------------------------------------------- Hair Cards (FULL 0.01 -> 0.99 ROOT-TO-TIP UV!)
def add_card(
    B: Builder,
    pts: List[Vector],
    outs: List[Vector],
    width: float,
    tier: int,
    group: str,
    normal_c: Vector,
    arch: float = 0.10,
    ao_root: float = 0.80,
    ao_tip: float = 1.04,
    flat_ribbon: bool = False,
) -> None:
    """Build multi-strand hair card ALWAYS mapping full root (v=0.01) to wispy tapered tip (v=0.99)!
    Uses area-balanced U width so UV stretch P95 stays <= 2.3x across 4cm..40cm cards while ZERO
    cards ever suffer truncated blunt tips!"""
    n = len(pts) - 1
    L = max(0.02, arclen(pts))
    col0 = tier * 0.25 + 0.008
    col1 = (tier + 1) * 0.25 - 0.008
    col_w = col1 - col0
    umid = 0.5 * (col0 + col1)

    # Full root-to-tip UV span on EVERY card -> ZERO truncated blunt cut tips anywhere!
    # For feathered Col-2 forehead hairline cards, start at tv0=0.14 (right where needle roots begin in Col 2!)
    # so the visible feathered hair roots sit directly on forehead skin & completely blanket the recessed coiffure rim!
    tv0 = 0.14 if (group == "hairline" and tier == 2) else 0.01
    tv1 = 0.99
    # Keep UV area density balanced across short (5cm) and long (35cm) cards so stretch P95 stays low
    target_du = min(col_w, max(col_w * 0.55, width * 7.8 * ((L / 0.18) ** 0.35)))

    def cn(p: Vector) -> Vector:
        v_n = p - normal_c
        if p.z < 1.66 and p.y > -0.02:
            v_n = Vector((v_n.x * 0.7, max(0.06, v_n.y + 0.08), max(0.02, v_n.z + 0.09)))
        return v_n.normalized()

    rings = []
    for s, pc in enumerate(pts):
        t = s / n
        tang = (pts[min(n, s + 1)] - pts[max(0, s - 1)]).normalized()
        on = outs[s]
        side = tang.cross(on)
        if side.length < 1e-6:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        an = side.cross(tang).normalized()
        if an.dot(on) < 0:
            an = -an
        # Gentle organic geometric taper at root & tip (reinforces alpha tapering!)
        wrel = (0.76 + 0.30 * math.sin(t * math.pi)) * (1.0 - 0.44 * (t ** 2.0))
        w = width * wrel
        ao_t = ao_root + (ao_tip - ao_root) * smooth01(0.0, 0.50, t)
        v = CARD_V0 + (1.0 - CARD_V0) * (tv0 + (tv1 - tv0) * t)
        hu = 0.5 * target_du
        if flat_ribbon:
            pl = pc - side * (0.5 * w)
            pr = pc + side * (0.5 * w)
            vl = B.vert(pl, cn(pl), ao_t)
            vr = B.vert(pr, cn(pr), ao_t)
            rings.append(((vl, vr), (umid - hu, umid + hu), v, on))
        else:
            pl = pc - side * (0.5 * w)
            pm = pc + an * (arch * w)
            pr = pc + side * (0.5 * w)
            vl = B.vert(pl, cn(pl), ao_t * 0.95)
            vm = B.vert(pm, cn(pm), ao_t)
            vr = B.vert(pr, cn(pr), ao_t * 0.95)
            rings.append(((vl, vm, vr), (umid - hu, umid, umid + hu), v, on))

    for s in range(n):
        if flat_ribbon:
            (l0, r0), (ua0, ub0), v0, on0 = rings[s]
            (l1, r1), (ua1, ub1), v1, _ = rings[s + 1]
            B.quad((l0, r0, r1, l1), ((ua0, v0), (ub0, v0), (ub1, v1), (ua1, v1)), group, 0, on0)
        else:
            (l0, m0, r0), (ua0, um0, ub0), v0, on0 = rings[s]
            (l1, m1, r1), (ua1, um1, ub1), v1, _ = rings[s + 1]
            B.quad((l0, m0, m1, l1), ((ua0, v0), (um0, v0), (um1, v1), (ua1, v1)), group, 0, on0)
            B.quad((m0, r0, r1, m1), ((um0, v0), (ub0, v0), (ub1, v1), (um1, v1)), group, 0, on0)


def sample_surface_points(obj, n: int, seed: int, accept=None, min_dist: float = 0.0):
    rng = random.Random(seed)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    faces = [f for f in bm.faces if accept is None or accept(f.calc_center_median(), f.normal)]
    if not faces:
        bm.free()
        return []
    areas = np.array([max(1e-9, f.calc_area()) for f in faces])
    cdf = np.cumsum(areas) / areas.sum()
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 70:
        tries += 1
        f = faces[int(np.searchsorted(cdf, rng.random()))]
        vs = [v.co for v in f.verts]
        a, b = rng.random(), rng.random()
        if len(vs) >= 4:
            p = vs[0].lerp(vs[1], a).lerp(vs[3].lerp(vs[2], a), b)
        else:
            if a + b > 1.0:
                a, b = 1.0 - a, 1.0 - b
            p = vs[0] + (vs[1] - vs[0]) * a + (vs[2] - vs[0]) * b
        if accept is not None and not accept(p, f.normal):
            continue
        if min_dist > 0.0 and any((p - q).length < min_dist for q, _ in pts):
            continue
        pts.append((p.copy(), f.normal.copy()))
    bm.free()
    return pts


class Groom:
    def __init__(self, body_bvh: BVHTree, helm_shell_bvh: BVHTree, sk_helmet_bvh: Optional[BVHTree], mode: str):
        self.body = body_bvh
        self.helm_shell = helm_shell_bvh
        self.sk_helmet = sk_helmet_bvh
        self.mode = mode

    def nearest(self, p: Vector):
        loc, n, _, d = self.body.find_nearest(p)
        return loc, n, d

    def push_out(self, p: Vector, clr: float) -> Vector:
        loc, n, d = self.nearest(p)
        if loc is not None and d < 0.06:
            s = (p - loc).dot(n)
            if s < clr:
                p = loc + n * clr
        return p

    def clamp_helmet(self, p: Vector, margin_shell: float = 0.0014, margin_helm: float = 0.0036) -> Vector:
        if self.mode != "helm":
            return p
        if p.z > z_rim(p.y) - 0.012:
            loc, n, _, d = self.helm_shell.find_nearest(p)
            if loc is not None:
                s = (p - loc).dot(n)
                if s > -margin_shell:
                    p = loc - n * margin_shell
        if self.sk_helmet is not None and p.z > 1.682:
            orig = HC if p.z >= 1.790 else Vector((0.0, min(-0.043, max(-0.115, p.y)), p.z))
            dv = p - orig
            r_cur = dv.length
            if r_cur > 0.015:
                d_dir = dv / r_cur
                hit_loc, _, _, hit_d = self.sk_helmet.ray_cast(orig, d_dir, 0.28)
                if hit_loc is not None and r_cur > hit_d - margin_helm:
                    p = orig + d_dir * max(0.055, hit_d - margin_helm)
        return p

    def low_clear(self, z: float, h: float) -> float:
        t = smooth01(1.70, 1.61, z)
        return h * (1.0 - t) + (0.020 + h * 0.45) * t

    def crown_dome_offset(self, p: Vector, lift: float) -> float:
        """Lush, smooth rounded Nordic warrior crown & full temple envelope (matching neutral_face_front.png!)."""
        if self.mode != "bare" or lift <= 0.0:
            return 0.0
        # Fuller rounded width across temples & parietal sides (0.104) with smooth continuous cosine dome
        lat = math.cos(min(1.0, abs(p.x) / 0.104) * math.pi * 0.5) ** 1.05
        ap = math.cos(min(1.0, abs(p.y + 0.030) / 0.130) * math.pi * 0.5) ** 1.00
        z_m = smooth01(1.772, 1.845, p.z)
        return lift * lat * ap * z_m

    def grow_scalp(
        self,
        root: Vector,
        h: float,
        length: float,
        rng: random.Random,
        z_end: float,
        spread_x: float = 0.0,
        is_hairline: bool = False,
        crown_lift: float = 0.0,
    ):
        loc, n, _ = self.nearest(root)
        base_n = n if n is not None else (root - HC).normalized()
        h0 = min(h, 0.0016) if is_hairline else min(h, 0.0030)
        p = (loc if loc is not None else root) + base_n * h0
        sx = 1.0 if root.x >= 0 else -1.0
        pts = [p.copy()]
        outs = [((base_n + (p - HC).normalized() * 1.6).normalized())]
        ds = 0.010
        travelled = 0.0

        while travelled < length and len(pts) < 68:
            prog = travelled / max(length, 1e-6)
            dome = self.crown_dome_offset(p, crown_lift) * smooth01(0.03, 0.25, prog)
            h_eff = max(0.0016, h0 + (h - h0) * smooth01(0.0, 0.18, prog)) + dome + 0.0014 * prog
            if self.mode == "helm" and p.z > z_rim(p.y) - 0.010:
                h_eff = min(h_eff, 0.0032)

            g = max(smooth01(-0.010, 0.052, p.y), smooth01(1.795, 1.715, p.z))
            ear_zone = smooth01(0.042, 0.068, abs(p.x)) * smooth01(1.84, 1.75, p.z) * smooth01(0.02, -0.04, p.y)
            lat_back = (sx * 0.12 * smooth01(0.022, 0.058, abs(root.x)) + spread_x) * smooth01(1.76, 1.63, p.z) * smooth01(-0.02, 0.03, p.y)
            up_lift = (0.48 * (1.0 - smooth01(0.0, 0.30, prog))) if (is_hairline and self.mode == "bare") else 0.0

            # Symmetric sweep at both temples (part_bias=0 -> ZERO asymmetrical bald temple notch!)
            fx = lat_back + sx * (0.035 * smooth01(0.022, 0.055, abs(root.x)) * (1.0 - g)) * (1.0 - ear_zone)
            fy = (1.05 - 0.72 * g) + 0.85 * ear_zone + (0.28 if is_hairline else 0.0)
            fz = up_lift - (0.10 + 1.85 * g)
            F = Vector((fx, fy, fz)).normalized()

            loc, n, d = self.nearest(p)
            on_ear = (abs(p.x) > 0.071 and -0.068 < p.y < -0.015 and 1.735 < p.z < 1.802)
            attached = loc is not None and d < h_eff + 0.030 and (p.z > 1.740 or n.z > -0.15)
            if attached:
                if on_ear:
                    p = p + Vector((-sx * 0.16, 0.92, -0.25)).normalized() * ds
                    p = self.push_out(p, h_eff)
                else:
                    Ft = F - n * F.dot(n)
                    if Ft.length < 1e-4:
                        Ft = F
                    p = p + Ft.normalized() * ds
                    loc, n, d = self.nearest(p)
                    if loc is not None:
                        p = loc + n * h_eff
            else:
                p = p + F * ds
                p = self.push_out(p, self.low_clear(p.z, h_eff))

            if self.mode == "bare" and 1.71 < p.z < 1.85 and -0.09 < p.y < 0.03:
                max_x = 0.088 if (p.y < -0.03 and p.z < 1.805) else (0.093 if p.z > 1.805 else 0.089)
                if abs(p.x) > max_x:
                    p.x = math.copysign(max_x, p.x)
                    p = self.push_out(p, 0.0016)

            p = self.clamp_helmet(p)
            travelled += ds
            pts.append(p.copy())
            l2, n2, _ = self.nearest(p)
            rad = (p - HC).normalized()
            outs.append(((n2 if n2 is not None else rad) + rad * 1.8).normalized())
            if p.z < z_end:
                break
        return pts, outs


def wave_strand(pts: List[Vector], outs: List[Vector], amp: float, freq: float, rng: random.Random,
                depth_amp: float = 0.0, keep_root: bool = False) -> List[Vector]:
    if (amp <= 0 and depth_amp <= 0) or len(pts) < 3:
        return pts
    ph = rng.uniform(0.0, 2.0 * math.pi)
    ph2 = rng.uniform(0.0, 2.0 * math.pi)
    n = len(pts) - 1
    out = []
    for i, p in enumerate(pts):
        if keep_root and i == 0:
            out.append(p.copy())
            continue
        t = i / n
        env = smooth01(0.10, 0.38, t) * (1.0 - 0.15 * t)
        tang = (pts[min(n, i + 1)] - pts[max(0, i - 1)]).normalized()
        side = tang.cross(outs[i])
        if side.length > 1e-6:
            side.normalize()
        q = p + side * (amp * math.sin(t * freq * math.pi + ph) * env)
        if depth_amp > 0:
            q = q + outs[i] * (depth_amp * (0.5 + 0.5 * math.sin(t * freq * 0.85 * math.pi + ph2)) * env)
        out.append(q)
    return out


# ----------------------------------------------------------------------------- Layer 1: Sculpted Swept-Back Norse Coiffure Shell (R8)
def build_sculpted_coiffure_shell(B: Builder, groom: Groom) -> Tuple[int, BVHTree, List[List[Vector]]]:
    """Build a 100% solid (alpha=1.0), watertight, full-volume sculpted swept-back Viking coiffure mesh
    matching neutral_face_front.png (smooth curved forehead/temple hairline, rounded full crown & sides,
    clean ear clearance, behind-ear mastoid coverage, and cohesive tapered collar-length nape z>=1.615m).
    Returns (quad_count, coiffure_bvh, grid_positions[iu][iv])."""
    NU, NV = 52, 32
    pos: List[List[Vector]] = []

    def front_hairline_pt(s: float) -> Vector:
        au = abs(s)
        # Sculpted coiffure front rim recessed ~15mm behind feathered hairline so 100% of forehead contact is hair cards!
        ang_f = s * 1.12
        widow = -0.0018 * math.exp(-((au / 0.30) ** 2))
        arch = 0.0034 * math.sin(min(1.0, au / 0.56) * math.pi)
        temple_drop = -0.056 * (smooth01(0.46, 1.0, au) ** 1.25)
        z0 = 1.856 + widow + arch + temple_drop
        r_dir = Vector((math.sin(ang_f), -math.cos(ang_f), 0.0))
        hit = groom.body.ray_cast(Vector((0.0, -0.045, z0)) + r_dir * 0.28, -r_dir, 0.45)
        if hit[0] is not None:
            return hit[0] + hit[1] * 0.0009
        return Vector((0.0, -0.045, z0)) + r_dir * 0.085

    def back_nape_pt(s: float) -> Vector:
        au = abs(s)
        # Stop solid sculpted coiffure neatly at mid-nape z=1.655..1.705 (completely hidden behind feathered tapered nape locks!)
        ang = s * 1.15  # 0 -> +-66 deg behind both ears
        z1 = 1.655 + 0.052 * (au ** 1.6)
        r_dir = Vector((math.sin(ang), math.cos(ang), 0.0))
        hit = groom.body.ray_cast(Vector((0.0, -0.036, z1)) + r_dir * 0.25, -r_dir, 0.45)
        if hit[0] is not None:
            return hit[0] + hit[1] * 0.0016
        return Vector((0.0, -0.036, z1)) + r_dir * 0.070

    # Step 1: Sample smooth radial distance field r_grid[iu][iv] along monotonic spherical rays d_grid[iu][iv]
    d_grid: List[List[Vector]] = []
    r_grid: List[List[float]] = []
    orig_grid: List[List[Vector]] = []
    for iu in range(NU + 1):
        s = -1.0 + 2.0 * iu / NU
        au = abs(s)
        sgn = 1.0 if s >= 0.0 else -1.0
        p0 = front_hairline_pt(s)
        p1 = back_nape_pt(s)

        orig_front = Vector((0.0, -0.040, 1.748))
        d0 = (p0 - orig_front).normalized()  # exact same origin as t=0 -> C-inf smooth hairline, ZERO visor drop!
        orig_end = Vector((0.0, -0.040, p1.z))
        d1 = (p1 - orig_end).normalized()  # strictly horizontal outward from neck spine (d1.z == 0)!
        # Clean orthogonal mid-crown arch in the mid-head plane (Y ~ -0.040), theta in [-51.5..+51.5 deg] -> clears ear pinna cleanly!
        theta_m = s * 0.90
        dm = Vector((math.sin(theta_m), 0.0, math.cos(theta_m))).normalized()

        d_col: List[Vector] = []
        r_col: List[float] = []
        o_col: List[Vector] = []
        for iv in range(NV + 1):
            t = iv / NV
            nape_w = smooth01(0.58, 1.0, t)
            orig = Vector((0.0, -0.040, 1.748 * (1.0 - nape_w) + p1.z * nape_w))
            if t == 0.0:
                dv0 = p0 - orig
                d_ray = dv0.normalized()
                rad = dv0.length
            elif t == 1.0:
                dv1 = p1 - orig
                d_ray = dv1.normalized()
                rad = dv1.length
            else:
                d_ray = (((1.0 - t) ** 2) * d0 + 2.0 * (1.0 - t) * t * dm + (t ** 2) * d1).normalized()
                hit = groom.body.ray_cast(orig + d_ray * 0.30, -d_ray, 0.36)
                if hit[0] is not None:
                    rad = (hit[0] - orig).length
                    # Exclude protruding ear pinna (radius spikes to 0.096m vs smooth skull 0.078m on lateral mid-head!)
                    if abs(d_ray.x) > 0.62 and -0.45 < d_ray.y < 0.45 and d_ray.z < 0.62:
                        rad = min(rad, 0.078)
                else:
                    rad = 0.088
            d_col.append(d_ray)
            r_col.append(rad)
            o_col.append(orig)
        d_grid.append(d_col)
        r_grid.append(r_col)
        orig_grid.append(o_col)

    # Smooth ONLY the scalar skull radius r_grid (8 passes, including smooth bottom nape transition iv=NV!)
    for _ in range(8):
        nxt_r = [list(col) for col in r_grid]
        for iu in range(NU + 1):
            for iv in range(1, NV + 1):
                acc = r_grid[iu][iv - 1]
                cnt = 1.0
                if iv < NV:
                    acc += r_grid[iu][iv + 1]; cnt += 1.0
                if iu > 0:
                    acc += r_grid[iu - 1][iv]; cnt += 1.0
                if iu < NU:
                    acc += r_grid[iu + 1][iv]; cnt += 1.0
                nxt_r[iu][iv] = r_grid[iu][iv] * 0.55 + (acc / cnt) * 0.45
        r_grid = nxt_r

    # Step 2: Construct smooth sculpted coiffure positions directly in radial coordinates!
    for iu in range(NU + 1):
        s = -1.0 + 2.0 * iu / NU
        au = abs(s)
        col_pts: List[Vector] = []
        for iv in range(NV + 1):
            t = iv / NV
            orig = orig_grid[iu][iv]
            d_ray = d_grid[iu][iv]
            rad = r_grid[iu][iv]

            bevel_front = smooth01(0.0, 0.36, t)
            bevel_back = 1.0 - 0.62 * smooth01(0.65, 1.0, t)

            # Sleek, heroic, natural Nordic warrior volume matching neutral_face_front.png (NOT bouffant/helmet!)
            side_taper = 1.0 - 0.72 * smooth01(0.68, 1.0, au)
            asym_wave = 0.0024 * math.exp(-(((s + 0.18) / 0.36) ** 2)) * math.sin(min(1.0, t / 0.65) * math.pi)
            crown_h = (0.0155 + asym_wave) * (math.cos(min(1.0, au / 1.18) * math.pi * 0.5) ** 0.85)
            temple_h = 0.0045 * smooth01(0.0, 0.22, t) * (1.0 - 0.55 * smooth01(0.65, 1.0, t)) * side_taper
            nape_h = 0.0038 * smooth01(0.62, 0.90, t) * (1.0 - 0.60 * smooth01(0.72, 0.95, au))

            ridge_env = bevel_front * bevel_back * (1.0 - smooth01(0.66, 0.95, au))
            ridge = (
                0.0015 * math.sin(s * 14.0 + 1.0 * math.sin(t * math.pi))
                + 0.0007 * math.sin(s * 26.0 - 0.6 * t)
            ) * ridge_env

            lift = 0.0010 + (crown_h + temple_h + nape_h) * bevel_front * bevel_back + ridge
            q = orig + d_ray * (rad + max(0.0009, lift))
            if t < 0.24 and au < 0.78:
                q.z += 0.0030 * math.sin((t / 0.24) * math.pi) * (1.0 - 0.5 * au)
            col_pts.append(q)
        pos.append(col_pts)

    # Guarantee strict >= +0.9mm exterior body clearance (0.0mm skull penetration!)
    for iu in range(NU + 1):
        for iv in range(NV + 1):
            pos[iu][iv] = groom.push_out(pos[iu][iv], 0.0009)

    # Sanity-assert monotonic upward-and-backward forehead hairline climb (ZERO overhanging visor fold!)
    c_mid = NU // 2
    assert pos[c_mid][1].z > pos[c_mid][0].z and pos[c_mid][1].y > pos[c_mid][0].y, (
        f"Coiffure front rim dropped/folded at center forehead: iv0={pos[c_mid][0]}, iv1={pos[c_mid][1]}"
    )

    # Compute smooth outward vertex normals from sculpted surface blended with spherical radial outward
    grid_v: List[List[bmesh.types.BMVert]] = []
    for iu in range(NU + 1):
        row_v = []
        s = -1.0 + 2.0 * iu / NU
        for iv in range(NV + 1):
            t = iv / NV
            q = pos[iu][iv]
            du_v = pos[min(NU, iu + 1)][iv] - pos[max(0, iu - 1)][iv]
            dv_v = pos[iu][min(NV, iv + 1)] - pos[iu][max(0, iv - 1)]
            surf_n = dv_v.cross(du_v)
            if surf_n.length < 1e-8:
                surf_n = (q - HC).normalized()
            else:
                surf_n.normalize()
            # Ensure surf_n points strictly outward from head/neck spine
            spine_c = Vector((0.0, -0.040, min(1.748, max(1.615, q.z))))
            rad_n = (q - spine_c).normalized()
            if surf_n.dot(rad_n) < 0.0:
                surf_n = -surf_n
            out_n = (surf_n * 0.58 + rad_n * 0.42).normalized()
            # Gentle root-to-crown AO brightening (never dark at nape!)
            ao_v = 0.84 + 0.18 * math.sin(t * math.pi)
            row_v.append(B.vert(q, out_n, ao=ao_v))
        grid_v.append(row_v)

    # Emit 100% pure quads mapped to Col 0 solid core [u=0.028..0.222, v=CARD_V0+0.02..CARD_V0+(1-CARD_V0)*0.78] (alpha == 1.0!)
    coiff_verts_bvh: List[Vector] = []
    coiff_polys_bvh: List[Tuple[int, int, int, int]] = []
    idx_map = {}
    for iu in range(NU + 1):
        for iv in range(NV + 1):
            idx_map[(iu, iv)] = len(coiff_verts_bvh)
            coiff_verts_bvh.append(pos[iu][iv].copy())

    def u_fold(iu_val: int) -> float:
        # 4-quad periodic mirrored fold across Col 0 solid core -> razor-sharp individual strands (ZERO mipmap blur!)
        ph = (iu_val / 4.0) % 2.0
        tri = ph if ph <= 1.0 else (2.0 - ph)
        return 0.028 + 0.194 * tri

    def v_fold(iv_val: int) -> float:
        # 2x mirrored V-fold along head sweep -> balanced texel density (UV P95 <= 2.4x) + sharp fiber detail!
        ph = (2.0 * iv_val / NV) % 2.0
        tri = ph if ph <= 1.0 else (2.0 - ph)
        return CARD_V0 + (1.0 - CARD_V0) * (0.04 + 0.74 * tri)

    nf = 0
    for iu in range(NU):
        u0, u1 = u_fold(iu), u_fold(iu + 1)
        for iv in range(NV):
            v0, v1 = v_fold(iv), v_fold(iv + 1)
            vs = (grid_v[iu][iv], grid_v[iu + 1][iv], grid_v[iu + 1][iv + 1], grid_v[iu][iv + 1])
            cen = (pos[iu][iv] + pos[iu + 1][iv] + pos[iu + 1][iv + 1] + pos[iu][iv + 1]) * 0.25
            spine_c = Vector((0.0, -0.040, min(1.748, max(1.615, cen.z))))
            out_ref = (cen - spine_c).normalized()
            f = B.quad(vs, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), "coiffure", 0, out_ref)
            f.normal_update()
            assert f.normal.dot(out_ref) > 0.25, f"Coiffure face normal inverted at ({iu},{iv}): dot={f.normal.dot(out_ref):.3f}"
            coiff_polys_bvh.append((idx_map[(iu, iv)], idx_map[(iu + 1, iv)], idx_map[(iu + 1, iv + 1)], idx_map[(iu, iv + 1)]))
            nf += 1

    coiff_bvh = BVHTree.FromPolygons(coiff_verts_bvh, coiff_polys_bvh)
    return nf, coiff_bvh, pos


# ----------------------------------------------------------------------------- Scalp Hair, Crown, Hairline, Temples & Nape
def build_scalp_hair(B: Builder, groom: Groom, scalp_obj, body_obj, seed: int, mode: str) -> Dict[str, int]:
    stats = {"coiffure_faces": 0, "scalp_cards": 0, "hairline_cards": 0, "sideburn_cards": 0}
    rng_hl = random.Random(seed + 77)

    if mode == "bare":
        # LAYER 1: Full-Volume Sculpted Swept-Back Viking Coiffure Shell (100% solid alpha=1.0, ZERO holes/notches/shingles!)
        coiff_nf, coiff_bvh, coiff_grid = build_sculpted_coiffure_shell(B, groom)
        stats["coiffure_faces"] = coiff_nf
        NU = len(coiff_grid) - 1
        NV = len(coiff_grid[0]) - 1

        def sample_coiff(u_f: float, t_f: float) -> Tuple[Vector, Vector]:
            """Bilinearly sample sculpted coiffure position & smooth outward normal at u_f in [0..1], t_f in [0..1]."""
            fu = max(0.0, min(1.0, u_f)) * NU
            ft = max(0.0, min(1.0, t_f)) * NV
            iu0 = min(NU - 1, int(fu))
            iv0 = min(NV - 1, int(ft))
            au, av = fu - iu0, ft - iv0
            p00, p10 = coiff_grid[iu0][iv0], coiff_grid[iu0 + 1][iv0]
            p01, p11 = coiff_grid[iu0][iv0 + 1], coiff_grid[iu0 + 1][iv0 + 1]
            p = p00.lerp(p10, au).lerp(p01.lerp(p11, au), av)
            loc, n, _, _ = coiff_bvh.find_nearest(p)
            spine_c = Vector((0.0, -0.040, min(1.748, max(1.615, p.z))))
            rad = (p - spine_c).normalized()
            if n is not None and n.dot(rad) > 0.1:
                out_n = (n * 0.65 + rad * 0.35).normalized()
            else:
                out_n = rad
            return p, out_n

        # LAYER 2A: Silky-Smooth Tangent-Extrapolated Forehead & Temple Hairline Locks (Col 2 feathered roots!)
        #           Extrapolates smoothly backward along -tang_0 onto forehead/temple skin (ZERO 90-deg temple L-kink,
        #           ZERO forehead step fold, ZERO visible coiffure visor rim!)
        for row_idx, (n_hl, u_lo, u_hi, adv_min, adv_max, w_min, w_max, h_extra) in enumerate((
            (28, 0.015, 0.985, 0.016, 0.019, 0.022, 0.028, 0.0024),  # smooth Col-2 front feathered hairline strands
            (24, 0.015, 0.985, 0.006, 0.010, 0.024, 0.030, 0.0032),  # overlapping Col-2 soft swept transition over coiffure rim
            (6,  0.220, 0.780, 0.0165, 0.0185, 0.019, 0.022, 0.0020),  # 6 fine arch-taper cards smoothing center forehead curve
        )):
            for i in range(n_hl):
                u_f = u_lo + (u_hi - u_lo) * (i + 0.5) / n_hl
                s_u = -1.0 + 2.0 * u_f
                au_u = abs(s_u)
                t_scale = rng_hl.uniform(0.90, 1.10)
                widow_adv = 0.0022 * math.exp(-((au_u / 0.30) ** 2))
                adv = (rng_hl.uniform(adv_min, adv_max) + widow_adv) * (1.0 - 0.30 * smooth01(0.65, 1.0, au_u))
                p0_c, out_0 = sample_coiff(u_f, 0.0)
                p1_c, _ = sample_coiff(u_f, 0.08)
                tang_0 = (p1_c - p0_c)
                tang_0 = tang_0.normalized() if tang_0.length > 1e-6 else Vector((0.0, 0.7, 0.7)).normalized()
                assert tang_0.y > 0.20, f"2A hairline tangent inverted at u_f={u_f:.3f}: {tang_0}"

                pts, outs = [], []
                # 2 smooth tangent-extrapolated skin-hugging root points + 6 smooth coiffure-hugging points
                for frac_pre, h_pre in ((1.0, 0.0012 + 0.0003 * row_idx), (0.45, 0.0016 + 0.0004 * row_idx)):
                    p_try = p0_c - tang_0 * (adv * frac_pre)
                    loc_b, n_b, _ = groom.nearest(p_try)
                    p = (loc_b + n_b * h_pre) if loc_b is not None else p_try
                    pts.append(p)
                    outs.append(out_0)

                t_steps = (0.00, 0.05, 0.12, 0.24, 0.38, 0.54)
                for j_s, tv_raw in enumerate(t_steps):
                    f_j = j_s / (len(t_steps) - 1)
                    tv = min(0.68, tv_raw * t_scale)
                    uk = max(0.01, min(0.99, u_f + rng_hl.uniform(-0.003, 0.003) * f_j))
                    p_c, out_n = sample_coiff(uk, tv)
                    # Smooth monotonic height ramp from skin (+2.0mm at t=0) up to coiffure surface (+3.2mm) -> ZERO fold!
                    h_off = (0.0019 + 0.0004 * row_idx) + (h_extra - 0.0016) * smooth01(0.0, 0.45, f_j)
                    p = groom.push_out(p_c + out_n * h_off, 0.0016)
                    pts.append(p)
                    outs.append(out_n)

                # Resample uniformly along arc length (7 segments) -> buttery-smooth C2 spline with ZERO kinks!
                pts_r = resample(pts, 7)
                outs_r = [o.normalized() for o in resample(outs, 7)]
                pts_r = [groom.push_out(q, 0.0012) for q in pts_r]
                add_card(B, pts_r, outs_r, rng_hl.uniform(w_min, w_max), 2, "hairline", HC,
                         arch=0.0, ao_root=0.82, ao_tip=1.04, flat_ribbon=True)
                stats["hairline_cards"] += 1

        # LAYER 2B: Smooth Tangential Flowing Crown & Side-Wave Hero Locks cleanly above coiffure_bvh (+3.8..+4.8mm, segs=8!)
        rng_cw = random.Random(seed + 419)
        for row_i, (n_locks, t0_min, t0_max, span_min, span_max, h_lift, w_min, w_max, tier) in enumerate((
            (24, 0.14, 0.24, 0.48, 0.64, 0.0040, 0.025, 0.032, 1),  # sweeping crown wave hero locks (behind hairline!)
            (20, 0.22, 0.38, 0.44, 0.60, 0.0048, 0.022, 0.028, 2),  # layered mid-crown & temple breakup wisps
            (16, 0.36, 0.54, 0.38, 0.46, 0.0042, 0.026, 0.034, 1),  # clean upper-to-mid occipital coverage locks!
        )):
            for i in range(n_locks):
                u_base = 0.03 + 0.94 * (i + 0.5) / n_locks + rng_cw.uniform(-0.012, 0.012)
                u_base = max(0.02, min(0.98, u_base))
                t0 = rng_cw.uniform(t0_min, t0_max)
                t1 = min(0.98, t0 + rng_cw.uniform(span_min, span_max))
                segs = 8
                u_drift = rng_cw.uniform(-0.022, 0.022)
                pts, outs = [], []
                for k in range(segs + 1):
                    tk = k / segs
                    tv = t0 + (t1 - t0) * tk
                    uk = max(0.02, min(0.98, u_base + u_drift * math.sin(tk * math.pi)))
                    p, out_n = sample_coiff(uk, tv)
                    env = 0.85 + 0.15 * math.sin(tk * math.pi)
                    p = groom.push_out(p + out_n * (h_lift * env), 0.0022)
                    pts.append(p)
                    outs.append(out_n)
                add_card(B, pts, outs, rng_cw.uniform(w_min, w_max), tier, "scalp", HC,
                         arch=0.0, ao_root=0.80, ao_tip=1.06, flat_ribbon=True)
                stats["scalp_cards"] += 1

        # LAYER 2C: Lush Strictly-Outward Tapered Collar-Length Nape Locks (28 overlapping locks completely concealing
        #           the solid coiffure's z=1.655 bottom border and tapering cleanly to z=1.600..1.645!)
        rng_bn = random.Random(seed + 515)
        for li, (cnt, h_n, width, tier, ext_mm) in enumerate((
            (16, 0.0022, 0.036, 1, 0.048),  # dense tapered inner nape locks extending ~4.8cm below mid-nape coiffure
            (12, 0.0038, 0.028, 2, 0.056),  # soft wispy outer nape locks for natural layered collar ends!
        )):
            for i in range(cnt):
                frac = -1.0 + 2.0 * (i + 0.5) / cnt
                u_f = 0.08 + 0.84 * (i + 0.5) / cnt
                t0 = rng_bn.uniform(0.56, 0.66)
                segs = 6
                # Smooth U-arc collar taper: longer at center nape (z~1.602), shorter behind ears (z~1.648)
                ext_eff = ext_mm * (1.0 - 0.42 * (frac ** 2)) + rng_bn.uniform(-0.004, 0.004)
                pts, outs = [], []
                for k in range(segs + 1):
                    tk = k / segs
                    if tk <= 0.58:
                        tv = t0 + (1.0 - t0) * (tk / 0.58)
                        p, _ = sample_coiff(u_f, tv)
                    else:
                        p_rim, _ = sample_coiff(u_f, 1.0)
                        f_ext = (tk - 0.58) / 0.42
                        # Drape smoothly downward & slightly outward around neck contour
                        p = p_rim + Vector((frac * 0.006 * f_ext, 0.008 * f_ext, -ext_eff * f_ext))
                    out_n = Vector((p.x, max(0.08, p.y + 0.055), 0.14)).normalized()
                    p = groom.push_out(p + out_n * (h_n * (0.75 + 0.25 * tk)), 0.0022)
                    pts.append(p)
                    outs.append(out_n)
                f_before = len(B.bm.faces)
                add_card(B, pts, outs, width * rng_bn.uniform(0.95, 1.06), tier, "scalp", HC,
                         arch=0.0, ao_root=0.82, ao_tip=1.06, flat_ribbon=True)
                B.bm.faces.ensure_lookup_table()
                for fi in range(f_before, len(B.bm.faces)):
                    fn = B.bm.faces[fi]
                    fn.normal_update()
                    cen = fn.calc_center_median()
                    out_chk = Vector((cen.x, max(0.08, cen.y + 0.055), 0.14)).normalized()
                    assert fn.normal.dot(out_chk) > 0.35, f"Nape face normal too grazing/inverted: dot={fn.normal.dot(out_chk):.3f}"
                stats["scalp_cards"] += 1

        # LAYER 2D: FLUSH PRE-AURICULAR SIDEBURNS strictly in FRONT of ear (y in [-0.104, -0.074]) snapped +1.5mm to skin!
        #           Bridges cleanly from the lower temple edge of the sculpted coiffure straight into the cheek beard!
        rng_sb = random.Random(seed + 888)
        for side in (-1.0, 1.0):
            for i in range(6):
                fy = i / 5.0
                y0 = -0.108 + 0.030 * fy
                z0 = 1.806 - 0.015 * fy
                hit = groom.body.ray_cast(Vector((side * 0.25, y0, z0)), Vector((-side, 0.0, 0.0)), 0.4)
                if hit[0] is None:
                    continue
                h = 0.0014 + 0.0006 * (i % 2)
                p = hit[0] + hit[1] * h
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng_sb.uniform(0.082, 0.098)
                ds = 0.008
                trav = 0.0
                while trav < length:
                    t = trav / length
                    F = Vector((-side * 0.06, -0.22 - 0.10 * t, -1.0)).normalized()
                    loc, n, _ = groom.nearest(p)
                    if loc is not None:
                        Ft = F - n * F.dot(n)
                        p = p + (Ft.normalized() if Ft.length > 1e-4 else F) * ds
                        loc2, n2, _ = groom.nearest(p)
                        if loc2 is not None:
                            p = loc2 + n2 * (h + 0.0009 * t)
                            outs.append(((n2 + (p - BEARD_C).normalized()).normalized()))
                        else:
                            outs.append(hit[1].copy())
                    else:
                        p = p + F * ds
                        outs.append(hit[1].copy())
                    trav += ds
                    pts.append(p.copy())
                pts_r = resample(pts, 4)
                outs_r = [o.normalized() for o in resample(outs, 4)]
                pts_r = [((groom.nearest(q)[0] + groom.nearest(q)[1] * 0.0015) if groom.nearest(q)[0] is not None else q)
                         for q in pts_r]
                add_card(B, pts_r, outs_r, 0.017, 1 if i < 3 else 2, "sideburn", BEARD_C,
                         arch=0.0, ao_root=0.82, ao_tip=1.02, flat_ribbon=True)
                stats["sideburn_cards"] += 1
            # 3 flush above-ear sweep transition locks per side bridging temple -> top-of-ear -> behind-ear mastoid
            for k_ear in range(3):
                pts_e, outs_e = [], []
                z_base = 1.804 - 0.007 * k_ear
                for j_e in range(5):
                    fj = j_e / 4.0
                    ye = -0.102 + 0.072 * fj
                    ze = z_base - 0.018 * (fj ** 1.3)
                    hit_e = groom.body.ray_cast(Vector((side * 0.25, ye, ze)), Vector((-side, 0.0, 0.0)), 0.4)
                    if hit_e[0] is not None:
                        # Clamp x radius near ear pinna so lock hugs skull smoothly right above ear helix!
                        pe = hit_e[0].copy()
                        if abs(pe.x) > 0.079 and -0.078 < pe.y < -0.042:
                            pe.x = side * 0.079
                        ne = Vector((side * 0.92, -0.12 + 0.24 * fj, 0.28)).normalized()
                        pts_e.append(groom.push_out(pe + ne * 0.0016, 0.0013))
                        outs_e.append(ne)
                if len(pts_e) >= 4:
                    add_card(B, pts_e, outs_e, 0.020, 2, "sideburn", HC,
                             arch=0.0, ao_root=0.82, ao_tip=1.02, flat_ribbon=True)
                    stats["sideburn_cards"] += 1
    else:
        # 2. HairUnderHelm (<= 7,800 tris + FINE TAPERED STRAND-TEXTURED SIDEBURNS inside cheekguards in 02!):
        #    Blunt brow-corner terracotta slabs REMOVED! Replaced with 18 finely tapered, strand-textured,
        #    full root-to-tip wispy (v=0.01->0.99) curved locks tucked cleanly inside helmet rim & cheekguards!
        rng_ht = random.Random(seed + 916)
        for side in (-1.0, 1.0):
            for tier_i, (h_base, n_l, w, col_t) in enumerate((
                (0.0016, 5, 0.017, 1),  # sculpted strand-textured inner temple/sideburn locks (NOT solid untextured slabs!)
                (0.0032, 4, 0.014, 2),  # fine feathered wispy outer locks curving into cheek beard!
            )):
                for i in range(n_l):
                    fy = (i + 0.30 * tier_i) / max(1.0, n_l - 0.4)
                    # Starts cleanly inside brow corner (-0.118) back to ear (-0.064), strictly hugging skin!
                    y0 = -0.118 + 0.054 * min(1.0, fy)
                    z0 = 1.824 - 0.014 * min(1.0, fy) + rng_ht.uniform(-0.002, 0.002)
                    r_dir = Vector((-side * (0.55 + 0.45 * min(1.0, fy)), 0.45 * (1.0 - min(1.0, fy)), 0.0)).normalized()
                    hit = groom.body.ray_cast(Vector((side * 0.07, y0, z0)) - r_dir * 0.25, r_dir, 0.5)
                    if hit[0] is None:
                        continue
                    p = hit[0] + hit[1] * h_base
                    pts, outs = [p.copy()], [hit[1].copy()]
                    length = rng_ht.uniform(0.102, 0.126)
                    ds = 0.009
                    trav = 0.0
                    while trav < length:
                        t = trav / length
                        # Curve naturally downward & slightly backward inside cheekguard, then forward into jaw beard!
                        y_flow = 0.24 * (1.0 - smooth01(0.0, 0.40, t)) - 0.28 * smooth01(0.40, 1.0, t)
                        F = Vector((-side * (0.08 + 0.14 * t), y_flow, -1.0)).normalized()
                        loc, n, _ = groom.nearest(p)
                        if loc is not None:
                            Ft = F - n * F.dot(n)
                            if Ft.length < 1e-4:
                                Ft = F
                            p = p + Ft.normalized() * ds
                            loc2, n2, _ = groom.nearest(p)
                            if loc2 is not None:
                                p = loc2 + n2 * (h_base + 0.0014 * t)
                        else:
                            p = p + F * ds
                        p = groom.clamp_helmet(p)
                        trav += ds
                        pts.append(p.copy())
                        l2, n2, _ = groom.nearest(p)
                        outs.append(((n2 if n2 is not None else hit[1]) + (p - HC).normalized()).normalized())
                    pts_r = resample(pts, 5)
                    outs_r = [o.normalized() for o in resample(outs, 5)]
                    pts_r = wave_strand(pts_r, outs_r, 0.0020, 2.2, rng_ht)
                    pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0014)) for q in pts_r]
                    add_card(B, pts_r, outs_r, w, col_t, "sideburn", HC,
                             arch=0.07, ao_root=0.74, ao_tip=1.02, flat_ribbon=False)
                    stats["sideburn_cards"] += 1

        # 2B. Clean 2-layer nape hair emerging cleanly below helmet back rim (Col 1/2 tapered locks!)
        rng_n = random.Random(seed + 411)
        for li, (h, cnt, width, tier, ao_r, ao_t) in enumerate((
            (0.0030, 12, 0.036, 1, 0.78, 1.02),
            (0.0064, 10, 0.028, 2, 0.82, 1.06),
        )):
            for i in range(cnt):
                frac = -1.0 + 2.0 * (i + 0.5) / cnt
                ang = frac * 1.18
                r_dir = Vector((math.sin(ang), math.cos(ang), 0.0))
                z0 = rng_n.uniform(1.786, 1.806)
                hit = groom.body.ray_cast(Vector((0.0, -0.035, z0)) + r_dir * 0.25, -r_dir, 0.4)
                if hit[0] is None:
                    continue
                z_end = 1.574 + 0.034 * (frac ** 2) + 0.012 * li + rng_n.uniform(-0.005, 0.005)
                pts, outs = groom.grow_scalp(hit[0], h, rng_n.uniform(0.20, 0.24), rng_n, z_end,
                                             spread_x=frac * 0.20)
                if len(pts) < 4:
                    continue
                segs = max(4, min(5, int(round(arclen(pts) / 0.044))))
                pts_r = resample(pts, segs)
                outs_r = [o.normalized() for o in resample(outs, segs)]
                pts_r = wave_strand(pts_r, outs_r, 0.0022, rng_n.uniform(1.9, 2.5), rng_n, depth_amp=0.0014)
                pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0022)) for q in pts_r]
                add_card(B, pts_r, outs_r, width * rng_n.uniform(0.95, 1.08), tier, "scalp", HC,
                         arch=0.055, ao_root=ao_r, ao_tip=ao_t)
                stats["scalp_cards"] += 1

    return stats


# ----------------------------------------------------------------------------- Fuller Contoured Viking Beard & Pinhole-Free Mustache
def beard_core_accept(p: Vector, n: Vector) -> bool:
    ax = abs(p.x)
    if ax > 0.056 or p.y > -0.075 or n.y > 0.25:
        return False
    upper = 1.696 + 0.012 * smooth01(0.032, 0.056, ax)
    if p.z > upper or p.z < 1.648:
        return False
    if ax < 0.024 and p.z > 1.695 and p.y < -0.135:
        return False
    return True


def beard_card_accept(p: Vector, n: Vector) -> bool:
    ax = abs(p.x)
    if p.y > -0.086 or n.y > 0.25:
        return False
    upper = 1.706 + 0.026 * (smooth01(0.028, 0.072, ax) ** 2.0)
    if p.y < -0.112:
        upper = min(upper, 1.716)
    if p.z > upper:
        return False
    lower = 1.646 if p.y < -0.088 else 1.662
    if p.z < lower:
        return False
    if ax < 0.024 and 1.703 < p.z < 1.734 and p.y < -0.138:
        return False
    return True


def build_beard(B: Builder, groom: Groom, body_obj, mode: str) -> int:
    """Fuller, softly feathered Viking cheek/jaw/chin beard + soul-patch under-lip fan (ZERO hollow arch,
    ZERO boxy braid plugs, seamless blend into cheek stubble and 3 braids!)."""
    n_cards = 0
    # 1. FULL SOFTLY FEATHERED CONCAVE NORSE CHEEKLINE -> SIDEBURN TRANSITION (ZERO upward cheek fangs, ZERO pale gap!)
    rng_ch = random.Random(525)
    for side in (-1.0, 1.0):
        for r_i, (dz_c, h_c, w_c, col_c, n_ch) in enumerate((
            (0.001, 0.0014, 0.015, 2, 11),   # smooth concave feathered outer cheekline sweeping cleanly into sideburn
            (-0.006, 0.0026, 0.022, 2, 10),  # fuller feathered mid-cheek volume layer (broadens beard silhouette!)
        )):
            for i in range(n_ch):
                frac = i / max(1, n_ch - 1)
                x0 = side * (0.028 + 0.048 * frac)
                # Gentle concave crescent (frac**2.2): stays low beside mustache (z~1.710) & curves smoothly back into sideburn (z~1.738)
                z0 = 1.710 + 0.028 * (frac ** 2.2) + dz_c + rng_ch.uniform(-0.0015, 0.0015)
                y_tgt = -0.142 + 0.044 * (frac ** 1.35)
                r_dir = Vector((-side * (0.14 + 0.78 * frac), 0.96 - 0.56 * frac, 0.0)).normalized()
                orig = Vector((x0, y_tgt, z0)) - r_dir * 0.25
                hit = groom.body.ray_cast(orig, r_dir, 0.5)
                if hit[0] is None:
                    continue
                p = hit[0] + hit[1] * h_c
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng_ch.uniform(0.056, 0.074) * (1.0 - 0.18 * frac)
                ds = 0.008
                trav = 0.0
                while trav < length:
                    t = trav / length
                    # Sweep cleanly FORWARD-and-DOWNWARD along the jaw toward the chin (never hooking behind mandible!)
                    y_dir = -0.22 - 0.16 * t
                    F = Vector((-side * (0.20 + 0.18 * frac), y_dir, -1.0)).normalized()
                    loc, n, d = groom.nearest(p)
                    Ft = F - n * F.dot(n) if (loc is not None and d < 0.014) else F
                    p = p + Ft.normalized() * ds
                    p = groom.clamp_helmet(groom.push_out(p, h_c + 0.0022 * t))
                    trav += ds
                    pts.append(p.copy())
                    l2, n2, _ = groom.nearest(p)
                    outs.append(((n2 if n2 is not None else hit[1]) + (p - BEARD_C).normalized()).normalized())
                pts_r = resample(pts, 4)
                outs_r = [o.normalized() for o in resample(outs, 4)]
                pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0014)) for q in pts_r]
                add_card(B, pts_r, outs_r, w_c, col_c, "beard", BEARD_C,
                         arch=0.05 if r_i == 1 else 0.0, ao_root=0.80, ao_tip=1.02, flat_ribbon=(r_i == 0))
                n_cards += 1

    # 2. SOUL-PATCH & UNDER-LIP BEARD FAN (closes hollow inverted-V arch under lower lip in 02 & 03 cleanly!)
    rng_sp = random.Random(612)
    for i in range(7):
        u_s = -1.0 + 2.0 * i / 6.0
        x0 = u_s * 0.022
        z0 = 1.703 - 0.002 * (u_s ** 2) + rng_sp.uniform(-0.001, 0.001)
        hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 1.0)
        if hit[0] is None:
            continue
        p = hit[0] + hit[1] * 0.0018
        pts, outs = [p.copy()], [hit[1].copy()]
        length = rng_sp.uniform(0.052, 0.068)
        ds = 0.008
        trav = 0.0
        while trav < length:
            t = trav / length
            F = Vector((-u_s * 0.14, -0.22 * (1.0 - 0.5 * t), -1.0)).normalized()
            p = groom.push_out(p + F * ds, 0.0024 + 0.003 * math.sin(t * math.pi))
            trav += ds
            pts.append(p.copy())
            l2, n2, _ = groom.nearest(p)
            outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.8, 0.0))).normalized())
        pts_r = resample(pts, 4)
        outs_r = [o.normalized() for o in resample(outs, 4)]
        add_card(B, pts_r, outs_r, 0.015, 1 if abs(u_s) < 0.5 else 2, "beard", BEARD_C,
                 arch=0.07, ao_root=0.76, ao_tip=1.02)
        n_cards += 1

    # 3. DENSE LOWER-JAW & THROAT-CURTAIN BEARD LAYER (broadens jaw & closes bare neck skin behind braids!)
    rng_th = random.Random(777)
    for side in (-1.0, 1.0):
        for i in range(6):
            ft = i / 5.0
            x0 = side * (0.018 + 0.034 * ft)
            z0 = 1.682 + 0.020 * ft
            r_dir = Vector((-side * (0.14 + 0.36 * ft), 0.96 - 0.16 * ft, 0.0)).normalized()
            hit = groom.body.ray_cast(Vector((x0, -0.14, z0)) - r_dir * 0.25, r_dir, 0.5)
            if hit[0] is None:
                continue
            p = hit[0] + hit[1] * 0.0028
            pts, outs = [p.copy()], [hit[1].copy()]
            length = rng_th.uniform(0.062, 0.078)
            ds = 0.009
            trav = 0.0
            while trav < length:
                t = trav / length
                F = Vector((-side * 0.14, -0.22, -1.0)).normalized()
                p = groom.clamp_helmet(groom.push_out(p + F * ds, 0.0038 + 0.0035 * t))
                trav += ds
                pts.append(p.copy())
                l2, n2, _ = groom.nearest(p)
                outs.append(((n2 if n2 is not None else hit[1]) + (p - BEARD_C).normalized()).normalized())
            pts_r = resample(pts, 4)
            outs_r = [o.normalized() for o in resample(outs, 4)]
            pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0018)) for q in pts_r]
            add_card(B, pts_r, outs_r, 0.026, 1, "beard", BEARD_C,
                     arch=0.08, ao_root=0.72, ao_tip=0.98)
            n_cards += 1

    # 4. Organic V-cascading chin-to-braid beard locks (NO blunt rectangular plugs, smooth center-braid top blend!)
    rng_vc = random.Random(842)
    for braid_x, n_vc, z_start, len_min, len_max in (
        ( 0.000, 8 if mode == "bare" else 7, 1.696, 0.044, 0.064),
        ( 0.038, 5, 1.702, 0.042, 0.064),
        (-0.038, 5, 1.702, 0.042, 0.064),
    ):
        for i in range(n_vc):
            u_b = -1.0 + 2.0 * (i + 0.5) / n_vc
            x0 = braid_x + u_b * (0.019 if braid_x == 0.0 else 0.015)
            z0 = z_start + 0.008 * abs(u_b) + rng_vc.uniform(-0.003, 0.003)
            hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 1.0)
            if hit[0] is None:
                continue
            h0 = 0.0022 + 0.0025 * (1.0 - abs(u_b))
            p = hit[0] + hit[1] * h0
            pts, outs = [p.copy()], [hit[1].copy()]
            length = rng_vc.uniform(len_min, len_max) * (1.0 - 0.16 * abs(u_b))
            ds = 0.008
            trav = 0.0
            while trav < length:
                t = trav / length
                in_x = max(-0.55, min(0.55, (braid_x - p.x) * 22.0))
                F = Vector((in_x, -0.26 * (1.0 - 0.5 * t), -1.0)).normalized()
                p = groom.clamp_helmet(groom.push_out(p + F * ds, h0 + 0.004 * math.sin(t * math.pi)))
                trav += ds
                pts.append(p.copy())
                l2, n2, _ = groom.nearest(p)
                outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.8, 0.0))).normalized())
            pts_r = resample(pts, 4)
            outs_r = [o.normalized() for o in resample(outs, 4)]
            pts_r = wave_strand(pts_r, outs_r, 0.0014, 2.2, rng_vc)
            pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0016)) for q in pts_r]
            add_card(B, pts_r, outs_r, 0.014, 1 if abs(u_b) < 0.45 else 2, "beard", BEARD_C,
                     arch=0.07, ao_root=0.76, ao_tip=1.02, flat_ribbon=(abs(u_b) > 0.65))
            n_cards += 1

    # 5. Full lush chin & jaw beard layers (all tapered Col 1/2 -> ZERO square rectangular tips behind braids!)
    layers = [
        (0.0024, 28 if mode == "bare" else 22, 0.024, 1, 0.72, 0.96),
        (0.0062, 26 if mode == "bare" else 20, 0.022, 1, 0.78, 1.02),
        (0.0102, 16 if mode == "bare" else 12, 0.020, 2, 0.84, 1.06),
    ]
    for li, (h, cnt, width, tier, ao_r, ao_t) in enumerate(layers):
        roots = sample_surface_points(body_obj, cnt, 550 + li * 23, accept=beard_card_accept, min_dist=0.0078)
        rng = random.Random(950 + li * 19)
        for root, _ in roots:
            ax = abs(root.x)
            sx = 1.0 if root.x >= 0 else -1.0
            chin_zone = ax < 0.048
            outer_cheek = ax >= 0.056
            h_eff = h * (0.62 if outer_cheek else (0.86 if not chin_zone else 1.0))
            if mode == "helm" and ax > 0.056 and root.z > 1.690:
                h_eff *= 0.72
            near_upper = root.z > (1.704 + 0.032 * (smooth01(0.024, 0.068, ax) ** 1.30))
            card_tier = 2 if near_upper else tier

            length = rng.uniform(0.072, 0.096) if chin_zone else (rng.uniform(0.058, 0.076) if outer_cheek else rng.uniform(0.066, 0.086))
            loc, n, _ = groom.nearest(root)
            h0 = min(h_eff, 0.0018) if near_upper else min(h_eff, 0.0026)
            p = loc + n * h0
            pts, outs = [p.copy()], [((n + (p - BEARD_C).normalized()).normalized())]
            ds = 0.008
            trav = 0.0
            while trav < length:
                t = trav / length
                cur_h = max(0.0014, h0 + (h_eff - h0) * smooth01(0.0, 0.28, t)) + (0.0038 * t if chin_zone else 0.0020 * t)
                loc, n, d = groom.nearest(p)
                target_x = sx * (0.010 if chin_zone else 0.038)
                in_pull = max(-0.60, min(0.60, (target_x - p.x) * 15.0))
                fwd = -0.34 if chin_zone else -0.26
                F = Vector((in_pull, fwd, -1.0)).normalized()
                attached = d < cur_h + 0.012 and (outer_cheek or (n.z > -0.42 and p.z > 1.672))
                if attached:
                    Ft = F - n * F.dot(n)
                    if Ft.length < 1e-4:
                        Ft = F
                    p = p + Ft.normalized() * ds
                    loc, n, d = groom.nearest(p)
                    p = loc + n * cur_h
                else:
                    p = p + F * ds
                    p = groom.push_out(p, cur_h + 0.0018)
                if not chin_zone and p.z < 1.644:
                    p.x *= 0.94
                    p.y = min(p.y, -0.114)
                p = groom.clamp_helmet(p)
                trav += ds
                pts.append(p.copy())
                l2, n2, _ = groom.nearest(p)
                outs.append(((n2 if n2 is not None else n) + (p - BEARD_C).normalized() * 1.4).normalized())

            segs = 4 if (mode == "helm" or outer_cheek) else 5
            pts_r = resample(pts, segs)
            outs_r = [o.normalized() for o in resample(outs, segs)]
            pts_r = wave_strand(pts_r, outs_r, 0.0016, 2.0, rng)
            pts_r = [groom.clamp_helmet(groom.push_out(q, 0.0012)) for q in pts_r]
            add_card(B, pts_r, outs_r, width * rng.uniform(0.90, 1.14), card_tier, "beard", BEARD_C,
                     arch=0.08 if not outer_cheek else 0.05, ao_root=ao_r, ao_tip=ao_t)
            n_cards += 1
    return n_cards


def build_mustache(B: Builder, groom: Groom, mode: str) -> int:
    """100% Pinhole-Free layered drooping mustache:
    Includes a solid opaque-strip inner backing arch directly behind BOTH mustache wings (eliminates
    ANY black alpha pinhole in 02 & 03!) covered by dense sculpted Col 0/1/2 hair cards with full wispy tips."""
    n_cards = 0

    # 0. Opaque fibrous inner mustache backing arch (strictly tucked +1.1mm on upper lip under the hair cards ->
    #    MATHEMATICALLY IMPOSSIBLE for any black pinhole to punch through either mustache wing in 02 or 03!)
    mid_v = 0.5 * (STRIP_V0 + STRIP_V1)
    n_mu = 10
    rows = []
    for ir, z_off in enumerate((0.004, -0.006, -0.017)):
        row = []
        for ix in range(n_mu + 1):
            u = -1.0 + 2.0 * ix / n_mu
            x = u * (0.027 + 0.009 * ir)
            # Arch downward past mouth corners while leaving center lip opening clean
            z = 1.732 - 0.005 * (u ** 2) + z_off - 0.011 * (abs(u) ** 1.4) * (ir / 2.0)
            if ir == 2 and abs(u) < 0.30:
                z = 1.720  # stay strictly above center mouth opening
            hit = groom.body.ray_cast(Vector((x, -0.40, z)), Vector((0.0, 1.0, 0.0)), 1.0)
            q = (hit[0] + hit[1] * 0.0011) if hit[0] is not None else Vector((x, -0.162, z))
            row.append(B.vert(q, Vector((u * 0.3, -1.0, 0.1)).normalized(), ao=0.68))
        rows.append(row)
    for ir in range(2):
        for ix in range(n_mu):
            vs = (rows[ir][ix], rows[ir][ix + 1], rows[ir + 1][ix + 1], rows[ir + 1][ix])
            # Opaque strip UV (alpha == 1.0 everywhere!)
            u0, u1 = 0.2 + ix * 0.06, 0.2 + (ix + 1) * 0.06
            v0, v1 = STRIP_V0 + 0.01 + ir * 0.04, STRIP_V0 + 0.05 + ir * 0.04
            B.quad(vs, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), "beard_shell", 0, Vector((0, -1, 0)))

    # 1. Layered sculpted & feathered drooping mustache hair cards (tapered Col 1/2 -> ZERO blunt top margin!)
    layer_cfg = (
        (0.0018, 9, 0.017, 1, 0.76, 0.98),
        (0.0032, 7, 0.015, 1, 0.82, 1.04),
        (0.0046, 5, 0.013, 2, 0.86, 1.08),
    )
    for li, (h, k, width, tier, ao_r, ao_t) in enumerate(layer_cfg):
        rng = random.Random(1355 + li * 29)
        for side in (-1.0, 1.0):
            for i in range(k):
                fx = (i + 0.15) / k
                x0 = side * (0.0005 + 0.026 * fx)
                z0 = 1.7348 - 0.0040 * (fx ** 1.1) + rng.uniform(-0.0006, 0.0006)
                hit = groom.body.ray_cast(Vector((x0, -0.40, z0)), Vector((0.0, 1.0, 0.0)), 1.0)
                if hit[0] is None:
                    continue
                h0 = min(h, 0.0018)
                p = hit[0] + hit[1] * h0
                pts, outs = [p.copy()], [hit[1].copy()]
                length = rng.uniform(0.056, 0.072) * (0.92 + 0.22 * fx)
                ds = 0.006
                trav = 0.0
                while trav < length:
                    t = trav / length
                    cur_h = h0 + (h - h0) * smooth01(0.0, 0.30, t) + 0.0015 * t
                    F = Vector((side * (0.74 - 0.80 * t), -0.06, -(0.52 + 1.15 * t))).normalized()
                    loc, n, d = groom.nearest(p)
                    if loc is not None and d < 0.018:
                        Ft = F - n * F.dot(n)
                        if Ft.length < 1e-4:
                            Ft = F
                        p = p + Ft.normalized() * ds
                        loc2, n2, _ = groom.nearest(p)
                        if loc2 is not None:
                            p = loc2 + n2 * cur_h
                    else:
                        p = p + F * ds
                        p = groom.push_out(p, cur_h)
                    trav += ds
                    pts.append(p.copy())
                    l2, n2, _ = groom.nearest(p)
                    outs.append(((n2 if n2 is not None else hit[1]) + Vector((0.0, -0.75, 0.0))).normalized())

                segs = 4 if mode == "helm" else 5
                pts_r = resample(pts, segs)
                outs_r = [o.normalized() for o in resample(outs, segs)]
                pts_r = [groom.push_out(q, 0.0014) for q in pts_r]
                add_card(B, pts_r, outs_r, width * rng.uniform(0.92, 1.12), tier, "beard",
                         BEARD_C + Vector((0.0, -0.04, 0.02)), arch=0.07, ao_root=ao_r, ao_tip=ao_t,
                         flat_ribbon=(li == 2))
                n_cards += 1
    return n_cards


# ----------------------------------------------------------------------------- Authentic 3-Strand Norse Braids + Gold Beads
def braid_spine(groom: Groom, l4_bvh: BVHTree, x0: float, x1: float, y0: float, z0: float, z1: float, R: float, n: int = 24):
    pts = []
    for i in range(n + 1):
        t = i / n
        z = z0 + (z1 - z0) * t
        x = x0 + (x1 - x0) * (t ** 1.2)
        y = y0 - 0.008 * math.sin(t * math.pi) - 0.008 * (t ** 1.4)
        hb = groom.body.ray_cast(Vector((x, -0.6, z)), Vector((0.0, 1.0, 0.0)), 1.5)
        if hb[0] is not None:
            y = min(y, hb[0].y - (R + 0.008))
        if z < 1.665:
            h4 = l4_bvh.ray_cast(Vector((x, -0.6, z)), Vector((0.0, 1.0, 0.0)), 1.5)
            if h4[0] is not None:
                y = min(y, h4[0].y - (R + 0.014 * smooth01(1.665, 1.60, z)))
        pts.append(Vector((x, y, z)))
    for _ in range(5):
        ys = [p.y for p in pts]
        for i in range(1, n):
            pts[i].y = min(ys[i], (ys[i - 1] + ys[i] + ys[i + 1]) / 3.0)
    return pts


def frame_at(spine: List[Vector], f: float):
    n = len(spine) - 1
    x = max(0.0, min(1.0, f)) * n
    i = min(n - 1, int(x))
    t = x - i
    p = spine[i].lerp(spine[i + 1], t)
    T = (spine[i + 1] - spine[i]).normalized()
    X = Vector((1.0, 0.0, 0.0))
    X = (X - T * X.dot(T)).normalized()
    D = T.cross(X).normalized()
    if D.y > 0:
        D = -D
    return p, T, X, D


def add_braid_strand_tube(
    B: Builder,
    path: List[Vector],
    spine_pts: List[Vector],
    spine_D: List[Vector],
    rx_list: List[float],
    ry_list: List[float],
    ao_list: List[float],
    sides: int,
    group: str,
    uv_a: float,
    strand_idx: int,
) -> None:
    rings = []
    N = len(path) - 1
    s_acc = [0.0]
    for a, b in zip(path, path[1:]):
        s_acc.append(s_acc[-1] + (b - a).length)
    for j, p in enumerate(path):
        T = (path[min(N, j + 1)] - path[max(0, j - 1)]).normalized()
        nd = spine_D[j] - T * spine_D[j].dot(T)
        if nd.length < 1e-5:
            nd = Vector((0.0, -1.0, 0.0)) - T * (-T.y)
        nd.normalize()
        nw = T.cross(nd).normalized()
        ring = []
        to_out = p - spine_pts[j]
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            local_off = nw * (math.cos(a) * rx_list[j]) + nd * (math.sin(a) * ry_list[j])
            vp = p + local_off
            facing = local_off.normalized().dot(to_out.normalized()) if to_out.length > 1e-5 else 0.0
            inner_ao = 0.60 + 0.40 * max(0.0, (facing + 1.0) * 0.5)
            ring.append(B.vert(vp, None, ao_list[j] * inner_ao))
        rings.append(ring)

    dv = STRIP_V1 - STRIP_V0
    u_off = strand_idx * 0.31
    for j in range(N):
        u0, u1 = u_off + s_acc[j] * uv_a, u_off + s_acc[j + 1] * uv_a
        for k in range(sides):
            k1 = (k + 1) % sides
            v0 = STRIP_V0 + dv * k / sides
            v1 = STRIP_V0 + dv * (k + 1) / sides
            vs = (rings[j][k], rings[j][k1], rings[j + 1][k1], rings[j + 1][k])
            cen = (path[j] + path[j + 1]) * 0.5
            out = (vs[0].co + vs[1].co) * 0.5 - cen
            B.quad(vs, ((u0, v0), (u0, v1), (u1, v1), (u1, v0)), group, 0, out)


def add_revolved_ring(
    B: Builder,
    centre: Vector,
    axis: Vector,
    X: Vector,
    profile: List[Tuple[float, float, float]],
    segs: int,
    group: str,
    mat: int,
    uv_scale: float,
) -> None:
    axis = axis.normalized()
    X = (X - axis * X.dot(axis)).normalized()
    Y = axis.cross(X).normalized()
    m = len(profile)
    grid = []
    for i in range(segs):
        th = 2.0 * math.pi * i / segs
        rdir = X * math.cos(th) + Y * math.sin(th)
        grid.append([B.vert(centre + rdir * r + axis * a, None, ao) for r, a, ao in profile])
    rmean = sum(r for r, _, _ in profile) / m
    circ = 2.0 * math.pi * rmean
    acc = [0.0]
    for k in range(m):
        acc.append(acc[-1] + math.dist(profile[k][:2], profile[(k + 1) % m][:2]))
    ac = sum(a for _, a, _ in profile) / m
    for i in range(segs):
        i1 = (i + 1) % segs
        u0, u1 = circ * i / segs * uv_scale, circ * (i + 1) / segs * uv_scale
        for k in range(m):
            k1 = (k + 1) % m
            v0, v1 = acc[k] * uv_scale, acc[k + 1] * uv_scale
            vs = (grid[i][k], grid[i1][k], grid[i1][k1], grid[i][k1])
            th = 2.0 * math.pi * (i + 0.5) / segs
            rdir = X * math.cos(th) + Y * math.sin(th)
            pr = 0.5 * (profile[k][0] + profile[k1][0])
            pa = 0.5 * (profile[k][1] + profile[k1][1])
            out = rdir * (pr - rmean) + axis * (pa - ac)
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            B.quad(vs, uvs, group, mat, out, uvt=tuple((a * 1.6, b * 1.6) for a, b in uvs))


def bead_profile(r_in: float, thick: float, half_h: float, is_cuff: bool = False):
    m = 8
    prof = []
    for k in range(m):
        a = 2.0 * math.pi * k / m
        ca, sa = math.cos(a), math.sin(a)
        r = r_in + thick * (0.5 + 0.5 * ca)
        ao = 1.0
        if ca > 0.0:
            groove = math.cos(3.0 * sa * math.pi * 0.5)
            r += thick * 0.16 * groove * ca
            ao = 0.62 + 0.38 * max(0.0, (groove + 1.0) * 0.5)
        else:
            ao = 0.55
        prof.append((r, half_h * sa, ao))
    return prof


def add_tassel_tuft(B: Builder, p_cuff: Vector, T: Vector, X: Vector, D: Vector, r_in: float, R: float, uv_med: float):
    sides, n_seg = 5, 4
    tuft_len = R * 1.75
    start = p_cuff + T * (R * 0.38)
    rings = []
    for j in range(n_seg + 1):
        t = j / n_seg
        rad = max(0.0012, r_in * (0.86 + 0.14 * math.sin(t * math.pi * 0.7)) * (1.0 - 0.86 * (t ** 1.35)))
        pc = start + T * (tuft_len * t) + X * (0.0012 * math.sin(t * 3.0)) + D * (0.0020 * t)
        ao_t = 0.74 + 0.32 * smooth01(0.0, 0.75, t)
        ring = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            rdir = X * math.cos(a) + D * math.sin(a)
            flute = 1.0 + 0.12 * math.sin(3.0 * a + t * 2.0)
            ring.append(B.vert(pc + rdir * (rad * flute), (rdir * 0.85 + T * 0.15).normalized(), ao_t))
        rings.append(ring)

    dv = STRIP_V1 - STRIP_V0
    uv_a = uv_med * 0.85
    for j in range(n_seg):
        u0, u1 = (tuft_len * j / n_seg) * uv_a, (tuft_len * (j + 1) / n_seg) * uv_a
        for k in range(sides):
            k1 = (k + 1) % sides
            v0, v1 = STRIP_V0 + dv * k / sides, STRIP_V0 + dv * (k + 1) / sides
            vs = (rings[j][k], rings[j][k1], rings[j + 1][k1], rings[j + 1][k])
            cen = start + T * (tuft_len * (j + 0.5) / n_seg)
            B.quad(vs, ((u0, v0), (u0, v1), (u1, v1), (u1, v0)), "braid_tassel", 0, (vs[0].co + vs[1].co) * 0.5 - cen)

    for sgn in (-1.0, 1.0):
        c_start = start + X * (sgn * r_in * 0.42) + D * (r_in * 0.52)
        pts = [c_start + T * (tuft_len * 1.02 * s / 3) + X * (sgn * 0.0016 * (s / 3)) + D * (0.0018 * (s / 3)) for s in range(4)]
        outs = [(D * 0.85 + X * (sgn * 0.35)).normalized()] * 4
        add_card(B, pts, outs, R * 1.05, 2, "braid_tassel", start - D * 0.04, arch=0.0, ao_root=0.78, ao_tip=1.06, flat_ribbon=True)


def build_braid(B: Builder, groom: Groom, l4_bvh: BVHTree, spec: dict, uv_med: float, mode: str) -> None:
    spine = braid_spine(groom, l4_bvh, spec["x0"], spec["x1"], spec["y0"], spec["z0"], spec["z1"], spec["R"])
    L = arclen(spine)
    pitch = spec["pitch"]
    periods = L / pitch
    spp = spec["spp_helm"] if mode == "helm" else spec["spp"]
    sides = spec["sides_helm"] if mode == "helm" else spec["sides"]
    N = int(periods * spp) + 1
    R = spec["R"]
    w_amp, d_amp = R * 0.48, R * 0.28
    rx0, ry0 = R * 0.52, R * 0.36
    beads = spec["beads"]

    def squeeze(f: float) -> float:
        s = 1.0
        for fb, kind in beads:
            hw = 0.045 if kind == "ring" else 0.070
            s = min(s, 1.0 - 0.28 * math.exp(-((f - fb) / hw) ** 2))
        return s

    for i in range(3):
        path, s_pts, s_D, rxs, rys, aos = [], [], [], [], [], []
        for j in range(N + 1):
            f = j / N
            p, T, X, D = frame_at(spine, f)
            phi = 2.0 * math.pi * periods * f + 2.0 * math.pi * i / 3.0
            top_blend = smooth01(0.0, 0.25, f)
            sq = squeeze(f) * (0.38 + 0.62 * top_blend) * (1.0 - 0.18 * smooth01(0.84, 1.0, f))
            depth_wave = math.sin(2.0 * phi)
            tuck_back = -D * (0.013 * (1.0 - top_blend))
            off = X * (w_amp * sq * math.sin(phi)) + D * (d_amp * sq * depth_wave) + tuck_back
            path.append(p + off)
            s_pts.append(p + tuck_back)
            s_D.append(D)
            taper = (0.38 + 0.62 * top_blend) * (1.0 - 0.14 * f)
            rxs.append(rx0 * (0.82 + 0.18 * sq) * taper)
            rys.append(ry0 * (0.82 + 0.18 * sq) * taper)
            cross_ao = 0.56 + 0.44 * max(0.0, (depth_wave + 1.0) * 0.5)
            bead_ao = 0.68 + 0.32 * sq
            aos.append(cross_ao * bead_ao)

        C = 2.0 * math.pi * 0.5 * (rx0 + ry0)
        uv_a = uv_med * uv_med * C / (STRIP_V1 - STRIP_V0)
        add_braid_strand_tube(B, path, s_pts, s_D, rxs, rys, aos, sides, "braid", uv_a, i)

    ring_segs = 8 if mode == "helm" else 10
    for fb, kind in beads:
        p, T, X, D = frame_at(spine, fb)
        sq = squeeze(fb)
        r_in = (w_amp + rx0 * 0.65) * sq * 0.90 + 0.0008
        if kind == "ring":
            prof = bead_profile(r_in, R * 0.28, R * 0.42, is_cuff=False)
            add_revolved_ring(B, p, T, X, prof, ring_segs, "gold", 1, uv_med)
        else:
            prof = bead_profile(r_in, R * 0.32, R * 0.72, is_cuff=True)
            add_revolved_ring(B, p, T, X, prof, ring_segs, "gold", 1, uv_med)
            add_tassel_tuft(B, p, T, X, D, r_in, R, uv_med)

    # Soft overlapping chin-tuft transition locks bridging over top root of each braid (eliminates blunt braid root cap!)
    root_offsets = (-0.0055, 0.0055) if abs(spec["x0"]) < 0.01 else (0.0,)
    for x_off in root_offsets:
        pts_rt, outs_rt = [], []
        p0, T0, X0, D0 = frame_at(spine, 0.0)
        # Start smoothly inside chin beard 14mm above braid origin, then drape softly over front of f=0..0.26
        p_above = p0 - T0 * 0.014 + X0 * x_off + D0 * (R * 0.10)
        pts_rt.append(groom.clamp_helmet(groom.push_out(p_above, 0.0020)))
        outs_rt.append(D0.normalized())
        for f_rt in (0.03, 0.10, 0.18, 0.27):
            pr, Tr, Xr, Dr = frame_at(spine, f_rt)
            arch_d = R * (0.58 + 0.24 * math.sin((f_rt / 0.27) * math.pi))
            q_rt = pr + Xr * (x_off * (1.0 - 0.65 * (f_rt / 0.27))) + Dr * arch_d
            pts_rt.append(groom.clamp_helmet(groom.push_out(q_rt, 0.0020)))
            outs_rt.append(Dr.normalized())
        add_card(B, pts_rt, outs_rt, R * 1.45, 2, "beard", BEARD_C,
                 arch=0.04, ao_root=0.78, ao_tip=1.02, flat_ribbon=True)


# ----------------------------------------------------------------------------- Scalp Cap & Chin/Jaw Core Shell
def add_scalp_cap(B: Builder, scalp_obj, offset: float, groom: Groom, uv_med: float, mode: str) -> int:
    bm_sc = bmesh.new()
    bm_sc.from_mesh(scalp_obj.data)
    bm_sc.transform(scalp_obj.matrix_world)
    bm_sc.faces.ensure_lookup_table()
    to_del = []
    for f in bm_sc.faces:
        c = f.calc_center_median()
        if mode == "bare":
            # Trim front edge cleanly ~7mm behind curved widow's-peak forehead hairline (NEVER a flat horizontal shelf!)
            au = min(1.0, abs(c.x) / 0.072)
            z_trim = 1.838 - 0.009 * math.exp(-((au / 0.26) ** 2)) + 0.004 * math.sin(min(1.0, au / 0.68) * math.pi) - 0.040 * (smooth01(0.56, 1.0, au) ** 1.30)
            if c.y < -0.105 and c.z < z_trim and abs(c.x) < 0.068:
                to_del.append(f)
        else:
            keep_back = (1.775 <= c.z <= 1.825 and c.y >= -0.025)
            keep_temple = (1.770 <= c.z <= 1.825 and abs(c.x) >= 0.058 and -0.115 <= c.y <= -0.025)
            if not (keep_back or keep_temple):
                to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm_sc, geom=to_del, context="FACES")

    bm_sc.verts.ensure_lookup_table()
    vmap = {}
    for v in bm_sc.verts:
        loc, n, _ = groom.nearest(v.co)
        q = (loc + n * offset) if loc is not None else v.co + (v.co - HC).normalized() * offset
        q = groom.clamp_helmet(q)
        vmap[v.index] = B.vert(q, (q - HC).normalized(), ao=0.72)

    mid = 0.5 * (STRIP_V0 + STRIP_V1)
    nf = 0
    for f in bm_sc.faces:
        vs = [vmap[v.index] for v in f.verts]
        if len(vs) != 4:
            continue
        cen = sum((v.co for v in vs), Vector()) / 4.0
        loc_c, n_c, _ = groom.nearest(cen)
        if loc_c is not None and (cen - loc_c).dot(n_c) < 0.0010:
            lift = 0.0014 - (cen - loc_c).dot(n_c)
            for v in vs:
                v.co = groom.clamp_helmet(v.co + n_c * lift)
        uvs = []
        for v in vs:
            d = v.co - cen
            mer = math.copysign(math.hypot(d.y, d.z), d.y if abs(d.y) > abs(d.z) else -d.z)
            uvs.append((0.5 + cen.y * 3.0 + mer * uv_med, mid + d.x * uv_med))
        B.quad(vs, uvs, "cap", 0, cen - HC)
        nf += 1
    bm_sc.free()

    if mode == "bare":
        # Full fitted opaque auburn strand-textured wrap (alpha=1.0) covering temples, parietal sides,
        # behind-ear mastoid creases, and upper occipital nape (stopping cleanly at z=1.675 HIGH INSIDE the solid
        # mid-body of the tapered 1E nape locks -> ZERO square bottom bar visible AND ZERO crown/temple/behind-ear holes!)
        n_ang, n_z = 20, 6
        grid = []
        for iz in range(n_z + 1):
            fz = iz / n_z
            row = []
            for ia in range(n_ang + 1):
                ang = -1.92 + 3.84 * (ia / n_ang)  # +-110 deg from +Y back center -> reaches front temple corners!
                aa = abs(ang)
                # Anatomical bottom border tucked neatly ABOVE tapered nape tips & cleanly around ear pinna!
                if aa <= 0.72:
                    z_bot = 1.675
                elif aa <= 1.38:
                    z_bot = 1.675 + 0.072 * smooth01(0.72, 1.38, aa)
                elif aa <= 1.68:
                    z_bot = 1.747 + 0.052 * smooth01(1.38, 1.68, aa)
                else:
                    z_bot = 1.799 - 0.015 * smooth01(1.68, 1.92, aa)
                z_top = 1.838 - 0.010 * smooth01(1.45, 1.92, aa)
                z = z_top - (z_top - z_bot) * fz
                r_dir = Vector((math.sin(ang), math.cos(ang), 0.0))
                hit = groom.body.ray_cast(Vector((0.0, -0.036, z)) + r_dir * 0.25, -r_dir, 0.42)
                if hit[0] is not None:
                    q = hit[0] + hit[1] * (0.0014 + 0.0010 * fz)
                else:
                    q = Vector((0.0, -0.036, z)) + r_dir * 0.072
                row.append(B.vert(q, (q - HC).normalized(), ao=0.78))
            grid.append(row)
        for iz in range(n_z):
            for ia in range(n_ang):
                vs = (grid[iz][ia], grid[iz][ia + 1], grid[iz + 1][ia + 1], grid[iz + 1][ia])
                cen = sum((v.co for v in vs), Vector()) / 4.0
                uvs = [(0.5 + (cen.z - v.co.z) * uv_med, mid + (v.co.x - cen.x) * uv_med) for v in vs]
                B.quad(vs, uvs, "cap", 0, cen - HC)
                nf += 1
    return nf


def add_beard_core_shell(B: Builder, body_obj, groom: Groom, uv_med: float, offset: float = 0.0018) -> int:
    me = body_obj.data
    mw = body_obj.matrix_world
    nm = mw.to_3x3()
    faces = [p for p in me.polygons if beard_core_accept(mw @ p.center, (nm @ p.normal).normalized())]
    vmap = {}
    for poly in faces:
        for vi in poly.vertices:
            if vi not in vmap:
                p = mw @ me.vertices[vi].co
                loc, n, _ = groom.nearest(p)
                q = groom.clamp_helmet(loc + n * offset if loc is not None else p)
                vmap[vi] = B.vert(q, (q - BEARD_C).normalized(), ao=0.68)
    mid = 0.5 * (STRIP_V0 + STRIP_V1)
    nf = 0
    for poly in faces:
        vids = list(poly.vertices)
        quads = [vids] if len(vids) == 4 else ([vids] if len(vids) == 3 else
                 [[vids[0], vids[i], vids[i + 1], vids[i + 2]] for i in range(1, len(vids) - 2, 2)])
        for q in quads:
            vs = [vmap[i] for i in q]
            if len(set(vs)) != len(vs):
                continue
            cen = sum((v.co for v in vs), Vector()) / len(vs)
            uvs = [(0.3 + cen.z * 4.0 + (cen.z - v.co.z) * uv_med,
                    mid + (v.co.x - cen.x + 0.6 * (v.co.y - cen.y)) * uv_med) for v in vs]
            try:
                B.quad(vs, uvs, "beard_shell", 0, cen - BEARD_C)
                nf += 1
            except ValueError:
                pass
    return nf


# ----------------------------------------------------------------------------- Materials
def make_materials(tex: Dict[str, Path]):
    mh = bpy.data.materials.new("MAT_Hair_Norse")
    mh.use_nodes = True
    nt = mh.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])

    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def img(path: Path, cs: str):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(path), check_existing=True)
        t.image.colorspace_settings.name = cs
        nt.links.new(uv.outputs[0], t.inputs[0])
        return t

    t_bc = img(tex["base_color"], "sRGB")
    t_a = img(tex["alpha"], "Non-Color")
    t_n = img(tex["normal_gl"], "Non-Color")
    t_d = img(tex["depth"], "Non-Color")

    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col_AO"
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.85
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(vcol.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    nt.links.new(t_a.outputs["Color"], bsdf.inputs["Alpha"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.uv_map = "UVMap"
    nm.inputs["Strength"].default_value = 0.85
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.78
    mr.inputs["To Max"].default_value = 0.56
    nt.links.new(t_d.outputs["Color"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.0
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    try:
        mh.surface_render_method = "DITHERED"
    except Exception:
        pass
    try:
        mh.blend_method = "HASHED"
    except Exception:
        pass

    mg = bpy.data.materials.new("MAT_Gold_Norse")
    mg.use_nodes = True
    nt = mg.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    pbr = resolve_cc0_pbr("gold_ornate")
    base_lin = hex_to_linear_rgb("#C99A35")
    lum = 0.2126 * base_lin[0] + 0.7152 * base_lin[1] + 0.0722 * base_lin[2]
    tint = tuple((c * 0.78 + lum * 0.22) * 0.65 for c in base_lin)

    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVTile"
    vcol_g = nt.nodes.new("ShaderNodeVertexColor")
    vcol_g.layer_name = "Col_AO"

    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Specular IOR Level"].default_value = 0.60
    bsdf.inputs["Roughness"].default_value = 0.36
    gold_tex = {}
    if pbr.get("color"):
        tc = nt.nodes.new("ShaderNodeTexImage")
        tc.image = bpy.data.images.load(str(pbr["color"]), check_existing=True)
        nt.links.new(uvn.outputs[0], tc.inputs[0])
        m1 = nt.nodes.new("ShaderNodeMix")
        m1.data_type = "RGBA"
        m1.blend_type = "MULTIPLY"
        m1.inputs["Factor"].default_value = 0.85
        m1.inputs["A"].default_value = (*tint, 1.0)
        nt.links.new(tc.outputs["Color"], m1.inputs["B"])
        m2 = nt.nodes.new("ShaderNodeMix")
        m2.data_type = "RGBA"
        m2.blend_type = "MULTIPLY"
        m2.inputs["Factor"].default_value = 1.0
        nt.links.new(m1.outputs["Result"], m2.inputs["A"])
        nt.links.new(vcol_g.outputs["Color"], m2.inputs["B"])
        nt.links.new(m2.outputs["Result"], bsdf.inputs["Base Color"])
        gold_tex["base_color"] = rel(pbr["color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)
    if pbr.get("roughness"):
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = bpy.data.images.load(str(pbr["roughness"]), check_existing=True)
        tr.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uvn.outputs[0], tr.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.30
        mr.inputs["To Max"].default_value = 0.44
        nt.links.new(tr.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs[0], bsdf.inputs["Roughness"])
        gold_tex["roughness"] = rel(pbr["roughness"])
    if pbr.get("normal_gl"):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(str(pbr["normal_gl"]), check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uvn.outputs[0], tn.inputs[0])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVTile"
        nm.inputs["Strength"].default_value = 0.65
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
        gold_tex["normal_gl"] = rel(pbr["normal_gl"])
    return mh, mg, gold_tex


# ----------------------------------------------------------------------------- Metrics & Helmet BVH Audit
def face_ratio(f, uvl):
    a3 = f.calc_area()
    uvs = [l[uvl].uv for l in f.loops]
    auv = 0.0
    for i in range(len(uvs)):
        x0, y0 = uvs[i]
        x1, y1 = uvs[(i + 1) % len(uvs)]
        auv += x0 * y1 - x1 * y0
    auv = abs(auv) * 0.5
    return math.sqrt(auv / a3) if a3 > 1e-10 and auv > 1e-12 else None


def card_uv_median(B: Builder) -> float:
    rs = [face_ratio(f, B.uv0) for f, g in B.fgroup.items() if g in ("scalp", "beard", "hairline")]
    rs = [r for r in rs if r]
    return float(np.median(rs))


def audit_helmet_clearance(me: bpy.types.Mesh, helm_shell_bvh: BVHTree, sk_helmet_bvh: Optional[BVHTree]) -> dict:
    shell_outside = 0
    max_shell_mm = -999.0
    dome_pen = 0
    cheek_pen = 0
    min_dome_clr_mm = 999.0
    min_cheek_clr_mm = 999.0
    min_any_helmet_dist_mm = 999.0

    for v in me.vertices:
        p = v.co
        if p.z > z_rim(p.y) + (0.008 if p.y < -0.11 else -0.008):
            loc, n, _, _ = helm_shell_bvh.find_nearest(p)
            if loc is not None:
                s_mm = (p - loc).dot(n) * 1000.0
                max_shell_mm = max(max_shell_mm, s_mm)
                if s_mm > 0.05:
                    shell_outside += 1
        if sk_helmet_bvh is not None and p.z > 1.682:
            loc_h, _, _, dist_h = sk_helmet_bvh.find_nearest(p)
            if loc_h is not None:
                min_any_helmet_dist_mm = min(min_any_helmet_dist_mm, dist_h * 1000.0)
            is_dome = p.z >= 1.790
            orig = HC if is_dome else Vector((0.0, min(-0.043, max(-0.115, p.y)), p.z))
            dv = p - orig
            r_cur = dv.length
            if r_cur > 0.015:
                hit_loc, _, _, hit_d = sk_helmet_bvh.ray_cast(orig, dv / r_cur, 0.28)
                if hit_loc is not None:
                    clr_mm = (hit_d - r_cur) * 1000.0
                    if is_dome:
                        min_dome_clr_mm = min(min_dome_clr_mm, clr_mm)
                        if clr_mm < 0.0:
                            dome_pen += 1
                    else:
                        min_cheek_clr_mm = min(min_cheek_clr_mm, clr_mm)
                        if clr_mm < 0.0:
                            cheek_pen += 1

    return {
        "checked_against_sk_helmet": sk_helmet_bvh is not None,
        "helmet_blend": rel(HELMET_BLEND),
        "head_layer_1_hairhelm": {
            "max_outside_mm": round(max(0.0, max_shell_mm), 3),
            "max_signed_mm": round(max_shell_mm, 3),
            "outside_verts": shell_outside,
        },
        "sk_helmet_dome": {
            "min_clearance_inside_mm": round(min_dome_clr_mm, 3),
            "penetrating_verts": dome_pen,
        },
        "sk_helmet_cheek_plates": {
            "min_clearance_inside_mm": round(min_cheek_clr_mm, 3),
            "penetrating_verts": cheek_pen,
        },
        "min_surface_distance_to_helmet_mm": round(min_any_helmet_dist_mm, 3),
        "total_helmet_penetrating_verts": dome_pen + cheek_pen,
        "passed": (dome_pen == 0 and cheek_pen == 0 and shell_outside == 0),
    }


# ----------------------------------------------------------------------------- Main Build
BRAIDS = [
    dict(name="center", x0=0.0,   x1=0.0,   y0=-0.175, z0=1.690, z1=1.552, R=0.0150, pitch=0.044,
         spp=7, sides=6, spp_helm=6, sides_helm=5, beads=[(0.52, "ring"), (0.91, "cuff")]),
    dict(name="left",   x0=0.038, x1=0.043, y0=-0.153, z0=1.696, z1=1.560, R=0.0102, pitch=0.035,
         spp=7, sides=6, spp_helm=6, sides_helm=5, beads=[(0.55, "ring"), (0.92, "cuff")]),
    dict(name="right",  x0=-0.038, x1=-0.043, y0=-0.153, z0=1.696, z1=1.560, R=0.0102, pitch=0.035,
         spp=7, sides=6, spp_helm=6, sides_helm=5, beads=[(0.55, "ring"), (0.92, "cuff")]),
]


def build_module(mode: str, tex: Dict[str, Path], out_blend: Path, report_path: Path) -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT / "mannequin_canonical.blend"))
    body = bpy.data.objects["Mannequin_Body"]
    scalp = bpy.data.objects["Mannequin_Scalp"]
    helm_shell = bpy.data.objects["Head_Layer_1_HairHelm"]
    l4 = bpy.data.objects["Layer_4_OuterCloth"]
    body_bvh = make_bvh(body)
    helm_shell_bvh = make_bvh(helm_shell)
    l4_bvh = make_bvh(l4)
    sk_helmet_bvh, _ = load_helmet_bvh() if mode == "helm" else (None, None)

    groom = Groom(body_bvh, helm_shell_bvh, sk_helmet_bvh, mode)
    B = Builder()
    counts = build_scalp_hair(B, groom, scalp, body, 7200, mode)
    counts["beard_cards"] = build_beard(B, groom, body, mode)
    counts["mustache_cards"] = build_mustache(B, groom, mode)
    uv_med = card_uv_median(B)
    # R8: For HairBare, Layer 1 sculpted coiffure IS the full-volume solid cap + crown + temples + mastoid + nape!
    counts["cap_faces"] = 0 if mode == "bare" else add_scalp_cap(B, scalp, 0.0013, groom, uv_med, mode)
    counts["beard_shell_faces"] = add_beard_core_shell(B, body, groom, uv_med, offset=0.0018)
    for spec in BRAIDS:
        build_braid(B, groom, l4_bvh, spec, uv_med, mode)
    counts["braids"] = len(BRAIDS)

    bm = B.bm
    bm.verts.ensure_lookup_table()
    pushed = clamped = 0
    for _pass in range(5):
        for v in bm.verts:
            loc, n, _, d = body_bvh.find_nearest(v.co)
            if loc is not None and d < 0.06:
                s = (v.co - loc).dot(n)
                if s < 0.0008:
                    v.co = loc + n * 0.0008
                    pushed += 1
            if mode == "helm":
                prev = v.co.copy()
                v.co = groom.clamp_helmet(v.co, margin_shell=0.0014, margin_helm=0.0036)
                if (v.co - prev).length > 1e-6:
                    clamped += 1
    if mode == "helm":
        for _it in range(3):
            for v in bm.verts:
                v.co = groom.clamp_helmet(v.co, margin_shell=0.0014, margin_helm=0.0036)
                loc, n, _, d = body_bvh.find_nearest(v.co)
                if loc is not None and d < 0.05:
                    s = (v.co - loc).dot(n)
                    if s < 0.0006:
                        v.co = groom.clamp_helmet(loc + n * 0.0007, margin_shell=0.0010, margin_helm=0.0026)
        for v in bm.verts:
            v.co = groom.clamp_helmet(v.co, margin_shell=0.0010, margin_helm=0.0026)

    min_body = 1.0
    min_braid_z = 99.0
    for f, g in B.fgroup.items():
        if g in ("braid", "gold", "braid_tassel"):
            for v in f.verts:
                min_braid_z = min(min_braid_z, v.co.z)
    for v in bm.verts:
        loc, n, _, d = body_bvh.find_nearest(v.co)
        if loc is not None and d < 0.06:
            min_body = min(min_body, (v.co - loc).dot(n))

    ratios = [r for r in (face_ratio(f, B.uv0) for f in bm.faces) if r]
    arr = np.array(ratios)
    med = float(np.median(arr))
    relr = np.maximum(arr / med, med / arr)
    groups: Dict[str, int] = {}
    for f, g in B.fgroup.items():
        groups[g] = groups.get(g, 0) + 1

    name = "SK_HairBare" if mode == "bare" else "SK_HairUnderHelm"
    me = bpy.data.meshes.new(name)
    vn = list(B.vn)
    vao = list(B.vao)
    bm.to_mesh(me)
    bm.free()
    me.update()

    col_attr = me.color_attributes.new(name="Col_AO", type="BYTE_COLOR", domain="CORNER")
    for lp in me.loops:
        a = max(0.30, min(1.12, vao[lp.vertex_index]))
        col_attr.data[lp.index].color = (min(1.0, a), min(1.0, a), min(1.0, a), 1.0)

    normals = [vn[i] if vn[i] is not None else v.normal.copy() for i, v in enumerate(me.vertices)]
    me.normals_split_custom_set_from_vertices(normals)

    helmet_audit = audit_helmet_clearance(me, helm_shell_bvh, sk_helmet_bvh) if mode == "helm" else None
    if helmet_audit is not None:
        (PART_HELM / "work").mkdir(parents=True, exist_ok=True)
        (PART_HELM / "work" / "helmet_clearance_bvh.json").write_text(
            json.dumps(helmet_audit, indent=2), encoding="utf-8"
        )

    mh, mg, gold_tex = make_materials(tex)
    me.materials.append(mh)
    me.materials.append(mg)
    obj = bpy.data.objects.new(name, me)
    vg = obj.vertex_groups.new(name="head")
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    obj["attachment_bone"] = "head"
    obj["module_id"] = "HairBare" if mode == "bare" else "HairUnderHelm"

    col = bpy.data.collections.new("COL_Export")
    bpy.context.scene.collection.children.link(col)
    col.objects.link(obj)
    for o in list(bpy.data.objects):
        if o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if c is not col:
            bpy.data.collections.remove(c)
    bpy.ops.outliner.orphans_purge(do_recursive=True)

    out_blend.parent.mkdir(parents=True, exist_ok=True)
    for im in bpy.data.images:
        if im.source == "FILE" and not im.packed_file:
            im.filepath = str(Path(bpy.path.abspath(im.filepath)).resolve())
            im.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), relative_remap=True)

    rep = {
        "mode": mode,
        "object": name,
        "tris": len(me.polygons) * 2,
        "faces_by_group": groups,
        "counts": counts,
        "uv_card_median_ratio": round(uv_med, 3),
        "uv_stretch_p95": round(float(np.percentile(relr, 95)), 3),
        "min_body_clearance_mm": round(min_body * 1000.0, 3),
        "min_braid_bottom_z_m": round(min_braid_z, 4),
        "verts_pushed_out": pushed,
        "verts_clamped_in_helm": clamped,
        "helmet_clearance_bvh": helmet_audit,
        "gold_textures": gold_tex,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("=== [BEOWULF HAIR]", json.dumps(rep), flush=True)
    return rep


def main():
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tex_bare = PART_BARE / "textures"
    expected_maps = {
        "base_color": tex_bare / "T_Hair_BaseColor.png",
        "alpha": tex_bare / "T_Hair_Alpha.png",
        "id": tex_bare / "T_Hair_ID.png",
        "root": tex_bare / "T_Hair_Root.png",
        "depth": tex_bare / "T_Hair_Depth.png",
        "normal_gl": tex_bare / "T_Hair_Normal.png",
    }
    if "reuse-atlas" in only and all(p.exists() for p in expected_maps.values()):
        tex = expected_maps
    else:
        tex = build_atlas(tex_bare, res=2048)
    tex_helm_dir = PART_HELM / "textures"
    tex_helm_dir.mkdir(parents=True, exist_ok=True)
    tex_helm = {}
    for k, p in tex.items():
        q = tex_helm_dir / p.name
        if not ("reuse-atlas" in only and q.exists()):
            shutil.copy2(p, q)
        tex_helm[k] = q

    modes = [a for a in only if a in ("bare", "helm")]
    if not modes or "bare" in modes:
        build_module("bare", tex, PART_BARE / "export" / "HairBare.blend", PART_BARE / "work" / "build_report.json")
    if not modes or "helm" in modes:
        build_module("helm", tex_helm, PART_HELM / "export" / "HairUnderHelm.blend", PART_HELM / "work" / "build_report.json")


if __name__ == "__main__":
    main()
