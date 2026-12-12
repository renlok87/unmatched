"""Little Red complexion, with the native UHM UV regions and tangent-space pores."""

from typing import Dict, Any, Optional
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from red_master import save_png, pad_voronoi, smoothstep, rnm_blend_dx, tile_image_to_res, TEX_DIR, MH_TEX


def exposed_skin(bake, bc, rough, eye_height):
    """Continuous rest-space tonal variation across the neck and the two UV tiles."""
    from scipy.ndimage import map_coordinates

    x, y, z = bake["pos"].transpose(2, 0, 1)
    arms = smoothstep(0.195, 0.284, np.abs(x))
    clavicle = smoothstep(1.116, 1.275, z) * smoothstep(eye_height - 0.085, eye_height - 0.141, z)
    envelope = np.maximum(arms, clavicle) * smoothstep(0.66, 0.80, z)
    take = bake["mask"] & (envelope > 0)
    if not take.any():
        return
    q = bake["pos"][take]
    n = bake["nrm"][take]
    weight = envelope[take]
    # Reuse the identical fields in head and body space, including the collar.
    rng = np.random.default_rng(230415)

    def field(cell):
        noise = gaussian_filter(rng.normal(size=(89, 57, 63)).astype(np.float32), 0.94, mode="wrap")
        noise /= max(float(noise.std()), 1e-5)
        return map_coordinates(noise, q.T / cell, order=1, mode="grid-wrap")

    broad = field(0.0124)
    fine = field(0.0038)
    warm = weight * (0.62 * broad + 0.38 * fine)
    lit = np.clip(0.69 - 0.27 * n[:, 1] + 0.17 * n[:, 2], 0.32, 1)
    colour = bc[take]
    colour += warm[:, None] * np.array([0.014, 0.019, 0.019], np.float32)
    colour += ((fine - broad) * weight)[:, None] * np.array([0.004, -0.002, -0.003], np.float32)
    # Sparse groups of sun spots with soft edges. Query one off-grid cloud, so
    # there is no seam or repetition between left and right limbs.
    centers = rng.uniform([-0.82, -0.19, 0.668], [0.82, 0.225, 1.493], (330000, 3))
    dist, near = cKDTree(centers).query(q, workers=2)
    r = rng.uniform(0.00056, 0.00129, len(centers))[near]
    pigment = np.exp(-((dist / r) ** 2)) * weight * lit * np.clip(1.08 + 0.39 * broad, 0.28, 1.46)
    colour -= pigment[:, None] * np.array([0.042, 0.050, 0.041], np.float32)
    colour -= ((0.43 + 0.57 * lit) * weight * clavicle[take])[:, None] * np.array(
        [0.003, 0.011, 0.009], np.float32
    )
    bc[take] = colour
    rough[take] += 0.018 * warm + 0.010 * pigment


def dermis(bake, cavity, region, lm):
    valid = bake["mask"]
    if valid.mean() < 0.08 or not np.all(np.isfinite(bake["normal_dx"])):
        raise ValueError("Invalid UV bake")
    x, y, z = bake["pos"].transpose(2, 0, 1)
    # Suppress differences between the two source UV islands near the sculpted collar.
    seam = smoothstep(0.032, 0.085, np.abs(z - 1.355))
    grain = cavity - 0.50
    noise = region - 0.5
    dry_grain = noise[..., 1] * 0.83 + noise[..., 2] * 0.17
    sweat_pat = np.sin(x * 86 + y * 16) * np.cos(z * 108 + y * 78)
    pigment = (noise[..., 0] * 0.045 + noise[..., 1] * 0.046 + noise[..., 2] * 0.038 + grain * 0.104) * seam
    bc = np.array([0.706, 0.504, 0.415], np.float32) + pigment[..., None] * np.array(
        [0.58, 0.72, 0.76], np.float32
    )
    # Common world-space low frequencies persist across tiles.
    bc += (0.005 * sweat_pat)[..., None]
    # Patiently vary the volume colour across extensor and flexor surfaces. Drive
    # a little local mottling by the actual UHM field to avoid aligned UV seams.
    ext = smoothstep(0.245, 0.34, np.abs(x))
    bc += (ext * (noise[..., 1] + 0.47 * noise[..., 2]))[..., None] * np.array(
        [0.022, 0.029, 0.027], np.float32
    )
    bc += (ext * (0.3 + 0.7 * np.abs(bake["nrm"][..., 0])))[..., None] * np.array(
        [-0.014, -0.027, -0.018], np.float32
    )
    # Preserve warmth in the upper arm, with low-amplitude, pore-scale
    # changes independent of the tonal shifts over the muscle planes.
    upper_limb = np.maximum(
        smoothstep(0.168, 0.29, np.abs(x)), 0.78 * smoothstep(1.41, 1.28, z) * smoothstep(1.05, 1.23, z)
    )
    pore = grain - gaussian_filter(grain, 1.4)
    epidermis = (
        upper_limb * seam * (pore * 0.11 + grain * 0.029 + noise[..., 0] * 0.010 + noise[..., 1] * 0.009)
    )
    bc += epidermis[..., None] * np.array([0.67, 0.78, 0.81], np.float32)
    rough = 0.575 + 0.45 * epidermis + (0.26 * dry_grain + 0.22 * grain) * seam + 0.015 * sweat_pat
    ao = np.clip(0.97 + (bake["ao"] - 0.97) * (0.32 + 0.68 * seam), 0.52, 1)
    exposed_skin(bake, bc, rough, lm["eye_mid"][2])
    return bc, rough, ao


def hand_detail(bake, joints, adj, bc, rough):
    """Map the flushed knuckles and short folds in rest space across both UV islands."""
    xyz = bake["pos"]
    for side in "lr":
        wrist = np.array(joints["hand_" + side], np.float32)
        bases = [
            np.array(joints[f + "_01_" + side], np.float32) for f in ("index", "middle", "ring", "pinky")
        ]
        forward = np.mean(bases, axis=0) - wrist
        forward /= np.linalg.norm(forward)
        keep = (
            bake["mask"] & (np.abs(xyz[..., 0] - wrist[0]) < 0.17) & (np.abs(xyz[..., 2] - wrist[2]) < 0.21)
        )
        points = xyz[keep]
        reach = smoothstep(-0.127, 0.031, (points - wrist) @ forward)
        flush = np.zeros_like(reach)
        lines = np.zeros_like(reach)
        for finger in ("thumb", "index", "middle", "ring", "pinky"):
            bones = np.array([joints[f"{finger}_0{i}_{side}"] for i in (1, 2, 3)], np.float32)
            for i, pivot in enumerate(bones):
                axis = bones[min(i + 1, 2)] - bones[max(i - 1, 0)]
                axis /= np.linalg.norm(axis)
                vec = points - pivot
                dist_sq = np.sum(vec * vec, axis=-1)
                flush = np.maximum(flush, np.exp(-dist_sq / [0.00031, 0.000126, 0.000101][i]))
                if i:
                    along = vec @ axis + 0.00061 * np.sin(512 * vec[:, 1] - 302 * vec[:, 0])
                    cross = np.maximum(0, dist_sq - along**2)
                    fold = np.exp(-((along / 0.0011) ** 2)) + 0.61 * np.exp(
                        -(((along - 0.0031) / 0.00078) ** 2)
                    )
                    lines = np.maximum(lines, np.exp(-cross / 0.000136) * fold)
        nails = adj[keep][:, 1]
        factor = reach * (1.0 - nails)
        red = np.array([0.042, 0.055, 0.051], np.float32)
        bc[keep] -= factor[:, None] * (0.007 + red * flush[:, None] + 0.139 * lines[:, None])
        # Paired tendons and a cool, low-contrast vein follow a true wrist-to-hand basis.
        along = (points - wrist) @ forward
        lateral = bases[0] - bases[3]
        lateral = lateral - forward * (lateral @ forward)
        lateral /= np.linalg.norm(lateral)
        cross = (points - wrist) @ lateral
        gate = smoothstep(-0.149, -0.073, along) * (1.0 - smoothstep(0.045, 0.075, along))
        gate *= 1.0 - np.clip(adj[keep][:, 0] + nails, 0, 1)
        vein = np.exp(
            -(((cross - 0.014 * np.sin(along * 25 + 0.5) - 0.0026 * np.cos(along * 112)) / 0.0022) ** 2)
        )
        tendons = np.zeros_like(cross)
        for base in bases:
            t = ((base - wrist) @ lateral) * np.clip(0.45 + 6.4 * along, 0.29, 1.04)
            tendons += np.exp(-(((cross - t) / 0.0038) ** 2)) - 0.7 * np.exp(
                -(((cross - t + 0.0032) / 0.0027) ** 2)
            )
        bc[keep] += gate[:, None] * (
            tendons[:, None] * 0.051 - np.array([0.053, 0.019, 0.006], np.float32) * vein[:, None]
        )
        # Sample actual exposed skin in rest space. Nearest distances cross UV
        # seams, and the distribution is independent of pores and muscle fibres.
        pool = points[(gate > 0.3) & (flush < 0.50)]
        if len(pool):
            rng = np.random.default_rng(23017 if side == "l" else 23033)
            count = min(88, len(pool))
            seeds = pool[rng.choice(len(pool), count, replace=False)]
            width = rng.uniform(0.00050, 0.00115, count)
            opacity = rng.uniform(0.20, 0.68, count)
            d, nearest = cKDTree(seeds).query(points)
            spots = np.exp(-((d / width[nearest]) ** 2)) * opacity[nearest]
            pigment = spots * gate * (1.0 - flush)
            bc[keep] -= pigment[:, None] * np.array([0.032, 0.050, 0.041], np.float32)
        # Local darkening at the folded phalanges and true nail mask.
        hand_var = flush[:, None] * 0.65 + lines[:, None] * 0.35
        bc[keep] += (0.024 * gate[:, None] - 0.014 * factor[:, None]) * hand_var
        bc[keep] += np.array([0.055, 0.037, 0.041], np.float32) * nails[:, None]
        rough[keep] += factor * (0.04 + 0.053 * lines - 0.089 * flush)


def skin_maps(
    bk_head: Dict[str, np.ndarray],
    bk_body: Dict[str, np.ndarray],
    lm: Dict[str, Any],
    joints: Dict[str, tuple],
    res: int = 2048,
) -> Dict[str, Path]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    def _load_tga(path: Path, mode: str = "RGB", size: Optional[int] = None) -> np.ndarray:
        im = Image.open(path).convert(mode)
        if size is not None and im.size != (size, size):
            # Region maps pack four independent fields. Resampling premultiplied
            # RGBA destroys the lip and cheek masks wherever the scalp channel is dark.
            im = Image.merge(mode, [c.resize((size, size), Image.LANCZOS) for c in im.split()])
        return np.asarray(im, dtype=np.float32) / 255.0

    def _normal3c_to_dx(arr_rgba: np.ndarray) -> np.ndarray:
        """Convert UE5 MetaHuman Lookdev_UHM 3C pore texture (R=X, G=Y, reconstruct Z) into DX tangent normal."""
        nx = np.clip(arr_rgba[..., 0] * 2.0 - 1.0, -0.95, 0.95)
        ny = np.clip(arr_rgba[..., 1] * 2.0 - 1.0, -0.95, 0.95)
        nz = np.sqrt(np.maximum(0.05, 1.0 - nx * nx - ny * ny))
        return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1).astype(np.float32)

    mh_micro_n = _load_tga(MH_TEX / "MH_SkinMicroNormal.tga", "RGB")
    mh_micro_c = _load_tga(MH_TEX / "MH_SkinMicroCavity.tga", "L")
    mh_micro3_n = _load_tga(MH_TEX / "MH_SkinMicro3_N.tga", "RGB")
    mh_micro3_c = _load_tga(MH_TEX / "MH_SkinMicro3_CAV.tga", "L")
    mh_detail_n = _load_tga(MH_TEX / "MH_MicroDetail001_N.tga", "RGB")

    pore_reg = _load_tga(MH_TEX / "MH_Pores_RegionMask.tga", "RGB", size=res)
    p_neutral = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Neutral_Normal3C.tga", "RGBA")), res, tiles=22
    )
    p_nose = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Nose_Normal3C.tga", "RGBA")), res, tiles=20
    )
    p_horiz = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Horizontal_Normal3C.tga", "RGBA")), res, tiles=18
    )
    p_vert = tile_image_to_res(
        _normal3c_to_dx(_load_tga(MH_TEX / "MH_Pores_Vertical_Normal3C.tga", "RGBA")), res, tiles=16
    )

    acc1 = _load_tga(
        MH_TEX / "MH_SkinAccent_001.tga", "RGBA", size=res
    )  # R=Cheeks, G=Chin, B=Ears, A=Forehead
    acc2 = _load_tga(
        MH_TEX / "MH_SkinAccent_002.tga", "RGBA", size=res
    )  # R=Lips, G=UnderEye, B=Nose, A=Scalp
    rn_head = _load_tga(MH_TEX / "MH_RegionNoises.1001.tga", "RGB", size=res)
    rn_body = _load_tga(MH_TEX / "MH_RegionNoises.1002.tga", "RGB", size=res)
    freckles = _load_tga(MH_TEX / "MH_Freckles_001.tga", "RGB", size=res)
    hand_adj = _load_tga(
        MH_TEX / "MH_HandAdjustment.tga", "RGBA", size=res
    )  # R=Palms, G=Fingernails, B=Soles

    w_nose_p = smoothstep(0.55, 0.85, pore_reg[..., 1]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 0]))
    w_fh_p = smoothstep(0.35, 0.65, pore_reg[..., 0]) * (1.0 - smoothstep(0.15, 0.35, pore_reg[..., 2]))
    w_lip_p = acc2[..., 0]
    w_ear_calm = smoothstep(0.45, 0.85, pore_reg[..., 2]) * (1.0 - w_lip_p)
    head_pore_mix = p_neutral.copy()
    head_pore_mix = head_pore_mix * (1.0 - w_nose_p[..., None]) + p_nose * w_nose_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_fh_p[..., None]) + p_horiz * w_fh_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - w_lip_p[..., None]) + p_vert * w_lip_p[..., None]
    head_pore_mix = head_pore_mix * (1.0 - 0.65 * w_ear_calm[..., None]) + np.array(
        [0.5, 0.5, 1.0], dtype=np.float32
    ) * (0.65 * w_ear_calm[..., None])

    head_micro_n = rnm_blend_dx(
        head_pore_mix, tile_image_to_res(mh_micro_n, res, tiles=20), micro_strength=0.52
    )
    head_micro_n = rnm_blend_dx(
        head_micro_n, tile_image_to_res(mh_micro3_n, res, tiles=32), micro_strength=0.18
    )
    head_micro_c = 0.62 * tile_image_to_res(mh_micro_c, res, tiles=20) + 0.38 * tile_image_to_res(
        mh_micro3_c, res, tiles=28
    )
    body_micro_n = rnm_blend_dx(
        tile_image_to_res(mh_micro_n, res, tiles=44),
        tile_image_to_res(mh_detail_n, res, tiles=60),
        micro_strength=0.52,
    )
    body_micro_c = 0.60 * tile_image_to_res(mh_micro_c, res, tiles=44) + 0.40 * tile_image_to_res(
        mh_micro3_c, res, tiles=60
    )

    eye_z_c = float(lm["eye_mid"][2])
    collar_z_exact = (
        float(np.percentile(bk_head["pos"][bk_head["mask"], 2], 1.5))
        if bk_head["mask"].any()
        else (float(lm["shoulder_l"][2]) - 0.025)
    )
    head_micro_w = 0.62 + 0.28 * smoothstep(collar_z_exact + 0.04, eye_z_c - 0.11, bk_head["pos"][..., 2])
    head_nrm_dx = rnm_blend_dx(bk_head["normal_dx"], head_micro_n, micro_strength=head_micro_w)
    body_nrm_dx = rnm_blend_dx(bk_body["normal_dx"], body_micro_n, micro_strength=0.72)

    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    h_seam_w = np.exp(-(((bk_head["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    b_seam_w = np.exp(-(((bk_body["pos"][..., 2] - collar_z_exact) / 0.038) ** 2))
    head_nrm_dx = head_nrm_dx * (1.0 - 0.78 * h_seam_w[..., None]) + flat_n * (0.78 * h_seam_w[..., None])
    body_nrm_dx = body_nrm_dx * (1.0 - 0.78 * b_seam_w[..., None]) + flat_n * (0.78 * b_seam_w[..., None])

    head_bc, head_rough, head_ao_out = dermis(bk_head, head_micro_c, rn_head, lm)
    body_bc, body_rough, body_ao_out = dermis(bk_body, body_micro_c, rn_body, lm)
    x, y, z = bk_head["pos"].transpose(2, 0, 1)
    ax = np.abs(x)
    h = z - eye_z_c
    f = 1 - smoothstep(lm["eye_mid"][1] + 0.018, lm["eye_mid"][1] + 0.067, y)

    def patch(a, b, w, d):
        return np.exp(-(((ax - a) / w) ** 2) - ((h - b) / d) ** 2) * f

    def tint(rgb, weight):
        head_bc[:] += (np.array(rgb, np.float32) - head_bc) * weight[..., None]

    cheeks = np.clip(acc1[..., 0] * 0.72 + patch(0.044, -0.031, 0.026, 0.021), 0, 1)
    tint([0.776, 0.388, 0.316], 0.239 * cheeks + 0.24 * acc1[..., 2] + 0.12 * acc2[..., 2])
    tint(
        [0.832, 0.658, 0.516],
        0.28 * patch(0, 0.01, 0.011, 0.032) + 0.21 * patch(0.042, -0.016, 0.021, 0.006),
    )
    # Short broken chain of freckles across the cheekbones and nose bridge.
    freckle_w = patch(0.036, -0.024, 0.039, 0.014) + 0.26 * patch(0.007, -0.018, 0.017, 0.016)
    tint([0.41, 0.201, 0.105], 0.151 * freckle_w * np.clip((1 - freckles[..., 0]) * 1.14, 0, 1))
    # Warm periocular transition, the upper lid crease and the crease below the lip.
    eyelid = 0.0011 + 0.0047 * np.clip(1 - ((ax - 0.0313) / 0.0158) ** 2, 0, 1) + 0.095 * (ax - 0.03)
    lid_sh = 0.144 * patch(0.031, 0.007, 0.021, 0.008) + 0.035 * acc2[..., 1]
    lid_sh += 0.238 * patch(0.032, 0.003, 0.016, 0.012) * np.exp(-(((h - eyelid) / 0.00126) ** 2))
    lid_sh += 0.082 * patch(0.012, 0.009, 0.008, 0.017)
    lid_sh += 0.012 * patch(0.039, -0.048, 0.025, 0.019)
    lid_sh += 0.093 * patch(0, -0.075, 0.015, 0.0038)
    lid_sh += 0.119 * patch(0.007, -0.040, 0.007, 0.0038)
    lid_sh += 0.066 * patch(0.028, -0.011, 0.019, 0.004)
    lid_sh += 0.083 * patch(0, -0.104, 0.036, 0.016)
    lid_sh += 0.142 * patch(0.061, 0.013, 0.022, 0.051)
    lid_sh += 0.118 * patch(0.0, 0.049, 0.06, 0.016)
    lid_sh += 0.109 * patch(0.043, -0.001, 0.009, 0.007)
    lid_sh += 0.122 * patch(0.025, -0.0049, 0.018, 0.00135)
    lid_sh = np.minimum(0.37, lid_sh)
    head_bc *= (1 - lid_sh)[..., None]
    orb_ao_m = 1 - 0.08 * patch(0.031, 0.002, 0.020, 0.015)
    head_ao_out *= orb_ao_m
    # Slightly inward, low medial brow, thinning toward the temples.
    tau = np.clip((ax - 0.012) / 0.040, 0, 1)
    brow_z = 0.0094 + 0.0098 * np.sin(tau * 1.48) - 0.0043 * tau**7
    brow = np.exp(-(((h - brow_z) / (0.00232 + 0.00172 * (1 - tau))) ** 2))
    tint(
        [0.153, 0.068, 0.043],
        0.58 * brow * f * smoothstep(0.010, 0.015, ax) * (1 - smoothstep(0.046, 0.055, ax)),
    )
    lips = np.clip(acc2[..., 0] * 1.18 + 0.18 * patch(0.005, -0.064, 0.020, 0.0065), 0, 1)
    tint([0.497, 0.247, 0.234], lips * 0.89)
    tint([0.209, 0.061, 0.056], lips * 0.62 * patch(0.008, -0.0642, 0.021, 0.00082))
    tint([0.844, 0.486, 0.363], lips * 0.35 * patch(0.004, -0.0679, 0.009, 0.00135))
    head_rough -= 0.29 * lips + 0.060 * acc2[..., 2] + 0.033 * acc1[..., 3]
    # The broad vermilion border has two high points, a narrow medial notch
    # and a cooler upper lip. Use intrinsic surface position, keeping the UHM
    # wrinkle, micro-normal and cavity terms through this pigment pass.
    r = np.clip(ax / 0.0236, 0, 1)
    line = -0.0635 - 0.0016 * r**1.33 + 0.00039 * np.cos(10.2 * r)
    cupid = -0.0569 + 0.00145 * np.exp(-(((ax - 0.0063) / 0.0038) ** 2)) - 0.00885 * r**2.2
    edge = -0.0723 + 0.0075 * r**2.6
    lipstick = f * (1 - smoothstep(0.0199, 0.0247, ax))
    lips = (
        lipstick
        * smoothstep(edge - 0.00145, edge + 0.00165, h)
        * (1 - smoothstep(cupid - 0.0015, cupid + 0.00135, h))
    )
    gloss = np.exp(-(((h + 0.0684) / 0.0021) ** 2)) * (1 - r) ** 1.52
    lowerlip = 1 - smoothstep(line - 0.00018, line + 0.00073, h)
    tint([0.428, 0.193, 0.163], 0.94 * lips)
    tint([0.598, 0.329, 0.280], 0.90 * lips * lowerlip)
    tint([0.875, 0.612, 0.54], 0.33 * lips * gloss)
    tint([0.17, 0.043, 0.048], 0.74 * lipstick * np.exp(-(((h - line) / 0.00094) ** 2)))
    tint([0.265, 0.109, 0.080], 0.49 * patch(0.023, -0.0648, 0.0038, 0.0015))
    tint([0.30, 0.146, 0.105], 0.17 * patch(0.006, -0.077, 0.017, 0.0036))
    head_rough -= 0.067 * lips * lowerlip + 0.059 * lips * gloss
    # Sculpt the outer eye corner and sweep upper-lid pigment toward the brow.
    socket = patch(0.032, 0.004, 0.020, 0.012)
    shadow = 0.146 * socket + 0.175 * patch(0.046, 0.003, 0.009, 0.006)
    shadow += 0.119 * patch(0.029, -0.007, 0.022, 0.0037)
    tint([0.252, 0.15, 0.123], shadow)
    lid = 0.00072 + 0.00481 * np.clip(1 - ((ax - 0.0316) / 0.0168) ** 2, 0, 1) + 0.092 * (ax - 0.031)
    tint(
        [0.067, 0.026, 0.021],
        0.94
        * f
        * np.exp(-(((h - lid) / 0.0014) ** 2))
        * smoothstep(0.013, 0.023, ax)
        * (1 - smoothstep(0.048, 0.053, ax)),
    )
    tint([0.119, 0.051, 0.041], 0.66 * patch(0.0075, -0.0387, 0.00345, 0.00195))
    # Give the clavicles the same low-contrast warm and cool tones as the arms.
    clavicles = (
        np.exp(-(((z - 1.345 + 0.13 * ax) / 0.013) ** 2))
        * smoothstep(0.005, 0.034, ax)
        * smoothstep(0.166, 0.13, ax)
    )
    tint([0.746, 0.538, 0.447], 0.22 * clavicles)
    # Fade pigment into the actual scalp below the hair parting. Never draw a cap mesh.
    hairline = (
        0.0465 + 0.004 * np.exp(-(((ax - 0.023) / 0.011) ** 2)) - 0.021 * smoothstep(0.042, 0.065, ax)
    )
    growth = smoothstep(hairline - 0.0105, hairline + 0.006, h + 0.0015 * rn_head[..., 1])
    scalp = np.maximum(growth, acc2[..., 3] * smoothstep(-0.036, 0.025, h) * (1 - f))
    tint([0.193, 0.104, 0.064], np.clip(scalp, 0, 1) * 0.974)
    for chan, tone, k in ((0, [0.772, 0.539, 0.446], 0.46), (1, [0.690, 0.421, 0.342], 0.78)):
        body_bc += (np.array(tone, np.float32) - body_bc) * (k * hand_adj[..., chan, None])
    body_rough -= 0.17 * hand_adj[..., 1]
    hand_detail(bk_body, joints, hand_adj, body_bc, body_rough)
    for layer, bake in (
        (head_bc, bk_head),
        (head_nrm_dx, bk_head),
        (head_rough, bk_head),
        (head_ao_out, bk_head),
        (body_bc, bk_body),
        (body_nrm_dx, bk_body),
        (body_rough, bk_body),
        (body_ao_out, bk_body),
    ):
        layer[:] = pad_voronoi(layer, bake["mask"])
    from red_pores import dermal_detail

    dermal_detail()
    e_res = 1024
    scl = _load_tga(MH_TEX / "MH_EyeSclera_D.tga", "RGB", size=e_res)
    veins = _load_tga(MH_TEX / "MH_EyeVeins_D.tga", "RGB", size=e_res)
    iris_d = _load_tga(MH_TEX / "MH_Iris001_01_D.tga", "RGB", size=e_res)
    iri = _load_tga(MH_TEX / "MH_Iris_A_M.tga", "L", size=e_res)
    eao = _load_tga(MH_TEX / "MH_Shared_Eye_AO.tga", "L", size=e_res)

    eyy, exx = np.mgrid[0:e_res, 0:e_res].astype(np.float32) / (e_res - 1)
    ed = np.sqrt((exx - 0.5) ** 2 + (eyy - 0.5) ** 2)
    eang = np.arctan2(eyy - 0.5, exx - 0.5)
    iris_r = 0.175
    pupil_r = 0.078
    iris_mask = 1.0 - smoothstep(iris_r - 0.010, iris_r + 0.007, ed)
    pupil_mask = 1.0 - smoothstep(pupil_r - 0.005, pupil_r + 0.005, ed)
    limbal = 1.0 - 0.79 * np.exp(-(((ed - iris_r) / 0.011) ** 2))
    iris_tex_lum = np.clip(0.48 + 1.48 * np.mean(iris_d, axis=-1), 0.35, 1.42)
    fibers = (0.48 + 0.52 * iri) * iris_tex_lum + 0.18 * np.sin(eang * 58.0 + ed * 78.0)
    iris_col = (
        np.array([0.512, 0.344, 0.194], dtype=np.float32)[None, None, :] * (fibers * limbal)[..., None]
    )
    collarette = np.exp(-(((ed - 0.132) / 0.032) ** 2))
    iris_col += np.array([0.167, 0.098, 0.047], dtype=np.float32)[None, None, :] * collarette[..., None]
    lower_caustic = (
        np.exp(-(((exx - 0.52) / 0.088) ** 2 + ((eyy - 0.575) / 0.052) ** 2))
        * iris_mask
        * (1.0 - pupil_mask)
    )
    iris_col += np.array([0.101, 0.060, 0.029], dtype=np.float32)[None, None, :] * lower_caustic[..., None]
    lid_curve_y = 0.35 + 0.05 * ((exx - 0.5) / 0.35) ** 2
    upper_lid_ao = 0.34 + 0.66 * smoothstep(lid_curve_y, lid_curve_y + 0.22, eyy)
    lower_lid_ao = 0.68 + 0.32 * (1.0 - smoothstep(0.58, 0.76, eyy))
    corner_ao = 1.0 - 0.30 * smoothstep(0.16, 0.38, ed)
    scl_edge = smoothstep(0.22, 0.42, ed)
    scl_vein_norm = np.clip(scl / np.maximum(0.15, float(np.percentile(scl, 88))), 0.0, 1.00)
    scl_with_veins = scl_vein_norm * (1.0 - 0.40 * scl_edge[..., None] * (1.0 - veins))
    scl_tint = (1.0 - 0.30 * scl_edge[..., None]) * np.array([0.77, 0.735, 0.69], dtype=np.float32) + (
        0.30 * scl_edge[..., None]
    ) * np.array([0.52, 0.35, 0.33], dtype=np.float32)
    scl_clean = np.clip(
        scl_with_veins
        * scl_tint
        * (0.86 + 0.14 * eao[..., None])
        * upper_lid_ao[..., None]
        * lower_lid_ao[..., None]
        * corner_ao[..., None],
        0.0,
        0.70,
    )
    eye_bc = (
        scl_clean * (1.0 - iris_mask[..., None])
        + (iris_col * (0.64 + 0.36 * upper_lid_ao[..., None])) * iris_mask[..., None]
    )
    eye_bc = (
        eye_bc * (1.0 - pupil_mask[..., None])
        + np.array([0.005, 0.004, 0.004], dtype=np.float32) * pupil_mask[..., None]
    )
    glint1 = np.exp(-(((exx - 0.464) / 0.013) ** 2 + ((eyy - 0.486) / 0.013) ** 2))
    glint2 = np.exp(-(((exx - 0.542) / 0.007) ** 2 + ((eyy - 0.546) / 0.007) ** 2))
    eye_bc = np.clip(
        eye_bc
        + glint1[..., None] * np.array([0.92, 0.90, 0.87], dtype=np.float32)
        + glint2[..., None] * np.array([0.30, 0.30, 0.34], dtype=np.float32),
        0.0,
        1.0,
    )

    l_res = 1024
    lyy, lxx = np.mgrid[0:l_res, 0:l_res].astype(np.float32) / (l_res - 1)
    lv = 1.0 - lyy
    lash_a = np.zeros((l_res, l_res), dtype=np.float32)
    rng_l = np.random.default_rng(2309)
    for _ in range(90):
        u0 = rng_l.uniform(0.05, 0.95)
        curve = rng_l.uniform(-0.009, 0.009)
        llen = rng_l.uniform(0.15, 0.27)
        w0 = rng_l.uniform(0.0011, 0.0017)
        uc = u0 + curve * (lv**1.5)
        wt = w0 * np.maximum(0.20, 1.0 - 0.80 * (lv / llen))
        p_l = np.exp(-(((lxx - uc) / np.maximum(wt, 1e-4)) ** 2))
        fade = np.clip(lv / 0.04, 0.35, 1.0) * np.clip((llen - lv) / 0.14, 0.0, 1.0)
        lash_a = np.maximum(lash_a, p_l * fade)
    lash_rgba = np.zeros((l_res, l_res, 4), dtype=np.float32)
    lash_rgba[..., :3] = np.array([0.045, 0.034, 0.028], dtype=np.float32)
    lash_rgba[..., 3] = np.clip(lash_a * 0.92, 0.0, 1.0)

    paths = {
        "head_bc": TEX_DIR / "T_LittleRed_Head_BC.png",
        "head_nrm": TEX_DIR / "T_LittleRed_Head_Normal_DX.png",
        "head_rough": TEX_DIR / "T_LittleRed_Head_Roughness.png",
        "head_ao": TEX_DIR / "T_LittleRed_Head_AO.png",
        "body_bc": TEX_DIR / "T_LittleRed_Body_BC.png",
        "body_nrm": TEX_DIR / "T_LittleRed_Body_Normal_DX.png",
        "body_rough": TEX_DIR / "T_LittleRed_Body_Roughness.png",
        "body_ao": TEX_DIR / "T_LittleRed_Body_AO.png",
        "eye_bc": TEX_DIR / "T_LittleRed_Eye_BC.png",
        "lash_rgba": TEX_DIR / "T_LittleRed_Eyelashes_RGBA.png",
    }
    save_png(head_bc, paths["head_bc"], "RGB")
    save_png(head_nrm_dx, paths["head_nrm"], "RGB")
    save_png(head_rough, paths["head_rough"], "L")
    save_png(head_ao_out, paths["head_ao"], "L")
    save_png(body_bc, paths["body_bc"], "RGB")
    save_png(body_nrm_dx, paths["body_nrm"], "RGB")
    save_png(body_rough, paths["body_rough"], "L")
    save_png(body_ao_out, paths["body_ao"], "L")
    save_png(eye_bc, paths["eye_bc"], "RGB")
    save_png(lash_rgba, paths["lash_rgba"], "RGBA")
    print(f"  [Textures] Saved 10 clean skin/face/eye/lash textures into {TEX_DIR}", flush=True)
    return paths
