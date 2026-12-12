"""Regional skin and ocular maps in Bruce's native MetaHuman UV layout."""

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt
from studio import MH, WORK, TEX, REPO, rgb, smooth, save_png, check
from scipy.ndimage import map_coordinates
from anatomy import abdomen


def face_colour(albedo, x, y, z, lm, guide):
    u = abs(x)
    h = z - lm["eye_mid"][2]
    front = smooth(-0.071, -0.106, y)

    def gaussian(t, radius):
        return np.exp(-np.square(t / radius))

    # The supplied orthographic front sheet has eye centres at (542,181) and (588,181).
    # Transfer regional chroma and band-limited values only. Never project eyes or hair.
    tx = 565.3 + 681 * x
    ty = np.interp(h, [-0.128, -0.109, -0.0766, -0.045, 0, 0.044], [270, 259, 232.3, 214, 181, 151])
    shade = map_coordinates(guide, [ty, tx], order=1, mode="nearest")
    orbit = gaussian(u - 0.033, 0.020) * gaussian(h, 0.012)
    mask = front * smooth(0.064, 0.046, u) * smooth(-0.123, -0.103, h) * smooth(0.031, 0.014, h)
    mask *= 1 - smooth(0.35, 0.69, orbit)
    albedo *= (1 + mask * np.clip(shade, -0.32, 0.24))[..., None]
    side = np.sign(x)
    glabella = gaussian(u - 0.005 - 0.135 * h, 0.00172) * gaussian(h - 0.015 - 0.002 * side, 0.008)
    crease = gaussian(h + 0.0105 - 8.5 * (u - 0.031) ** 2, 0.00134) * gaussian(u - 0.033, 0.014)
    nose_fold = gaussian(u - 0.019 + 0.47 * (h + 0.046), 0.0029) * gaussian(h + 0.060, 0.019)
    inner_brow = gaussian(h - 0.008 - 0.34 * (u - 0.017), 0.008) * gaussian(u - 0.022, 0.023)
    pinch = gaussian(h - 0.005 + 3.91 * u**2, 0.0012) * gaussian(u, 0.014)
    cheek = gaussian(h + 0.017 + 0.68 * (u - 0.032), 0.0029) * gaussian(u - 0.042, 0.011)
    shade = (0.108 + 0.037 * side) * glabella + 0.125 * crease + 0.132 * nose_fold + 0.186 * orbit
    shade += 0.107 * inner_brow + 0.081 * pinch + 0.102 * cheek
    malar = gaussian(h + 0.044 - 0.39 * (u - 0.043), 0.012) * gaussian(u - 0.045, 0.016)
    shade += 0.079 * malar
    albedo *= (1 - front * shade)[..., None]
    # Broken compression creases under each eye and just above the active brow.
    for k, (base, rise, radius, gain) in enumerate(
        [
            (-0.0142, 0.57, 0.00118, 0.132),
            (-0.0185, 0.52, 0.00087, 0.068),
            (0.019, -0.71, 0.0011, 0.061),
            (0.025, -0.62, 0.0012, 0.032),
        ]
    ):
        center = 0.024 if k < 2 else 0.016
        offset = h - base + (u - center) * rise + 0.00075 * np.sin(side * 1.82 + k + 190 * u)
        v = gaussian(offset, radius) - 0.33 * gaussian(offset - 0.0021, radius * 1.6)
        albedo *= (1 - gain * front * v * gaussian(u - center - 0.004, 0.0103))[..., None]
    albedo = mix(
        albedo, rgb("#B67152"), 0.174 * front * gaussian(u - 0.047, 0.021) * gaussian(h + 0.027, 0.016)
    )
    # The closed vermilion border is measured from the dip in the actual sagittal section.
    seam = h + 0.0766 + 0.0027 * (u / 0.028) ** 2 + 0.00098 * gaussian(u, 0.0042)
    cupid = 0.0064 + 0.00135 * gaussian(u - 0.0061, 0.0034) - 0.0008 * gaussian(u, 0.0026)
    taper = smooth(0.030, 0.010, u)
    lip = smooth(cupid * taper + 0.0022, cupid * taper - 0.0015, seam)
    lip *= smooth(-0.0093 * taper - 0.002, -0.0093 * taper + 0.0014, seam) * front * smooth(0.029, 0.023, u)
    tone = mix(rgb("#B47163"), rgb("#844F42"), smooth(-0.003, 0.0015, seam))
    albedo = mix(albedo, tone, 0.741 * lip)
    albedo *= (1 - 0.53 * front * gaussian(seam, 0.00117) * smooth(0.029, 0.022, u))[..., None]
    albedo *= (1 - 0.168 * front * gaussian(h + 0.090, 0.0028) * gaussian(u, 0.015))[..., None]
    albedo = mix(
        albedo, rgb("#573022"), 0.57 * front * gaussian(u - 0.012, 0.005) * gaussian(h + 0.048, 0.0026)
    )
    return albedo, lip


def native(key, size=None, mode="RGB"):
    extension = ".png" if key == "Iris_A_N" else ".tga"
    with Image.open(MH / "textures" / ("MH_" + key + extension)) as image:
        data = image.convert(mode)
        if size and data.size != (size, size):
            data = data.resize((size, size), Image.Resampling.LANCZOS)
        return np.asarray(data, dtype=np.float32) / 255


def tile(key, n, repeats, mode="RGB"):
    a = native(key, round(n / repeats), mode)
    ii = np.arange(n) % len(a)
    return a[ii[:, None], ii]


def mix(a, b, f):
    return a + (b - a) * f[..., None]


def temple_fade(albedo, x, y, dz, lm, grain):
    # Use the same scalp pole as the groom. Extend the soft roots by 0.049 radians
    # and stop on the skin in front of the tragus, leaving the auricle untouched.
    angle = np.abs(np.arctan2(x - lm["eye_mid"][0], lm["eye_mid"][1] + 0.072 - y))
    approach = smooth(0.973, 1.022, angle) * smooth(1.48, 1.34, angle)
    edge = -0.027 + 0.035 * ((angle - 1.02) / 0.53) ** 2
    taper = smooth(edge - 0.0035, edge + 0.009, dz + 0.00072 * grain)
    fade = approach * taper * smooth(0.073, 0.058, dz) * smooth(0.084, 0.073, np.abs(x))
    pigment = np.array([0.052, 0.036, 0.026], np.float32)
    follicles = 0.65 + 0.29 * smooth(0.29, 1.13, grain)
    return mix(albedo, pigment, fade * follicles)


def eyes():
    n = 1024
    lash = native("Lashes", n, "L")
    save_png("Lashes_BC", np.dstack((np.full((n, n, 3), 0.047, np.float32), lash)))
    save_png("Lashes_Opacity", lash)
    # Eyelash ribbons have their own native UVs and a one-channel UHM
    # coverage field. Use its profile for the cylindrical fibre relief.
    density = gaussian_filter(lash, 1.15)
    gy, gx = np.gradient(density)
    u, v = 0.36 * gx, -0.36 * gy
    nz = 0.5 + np.sqrt(np.maximum(0.0, 0.25 - u * u - v * v))
    save_png("Lashes_Normal_DX", np.dstack((0.5 + u, 0.5 + v, nz)))
    save_png("Lashes_AO", 1 - 0.32 * gaussian_filter(lash, 4.2))
    save_png("Lashes_Roughness", 0.77 - 0.18 * density)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / (n - 1) - 0.5
    d = np.hypot(x, y)
    lid = 0.32 + 0.68 * smooth(-0.152 + 0.51 * x * x, 0.068, y)
    corner = 1 - 0.44 * smooth(0.185, 0.435, d)
    ao = native("Shared_Eye_AO", n, "L")
    scl = native("EyeSclera_D", n)
    scl = np.clip(scl / max(0.25, np.percentile(scl, 87)), 0, 1)
    scl *= np.array([0.674, 0.656, 0.641], np.float32)
    scl *= (lid * corner * (0.85 + 0.15 * ao))[..., None]
    scl *= 1 - 0.36 * smooth(0.2, 0.37, d)[..., None] * (1 - native("EyeVeins_D", n))
    angle = np.arctan2(y, x)
    fibers = 0.70 + 0.77 * native("Iris_A_M", n, "L") + 0.095 * np.sin(angle * 98 + 57 * d)
    iris = rgb("iris") * (fibers * (1 - 0.77 * np.exp(-(((d - 0.216) / 0.017) ** 2))))[..., None]
    iris += rgb("#19130F") * np.exp(-(((d - 0.116) / 0.04) ** 2))[..., None]
    iris *= (0.75 + 0.25 * lid)[..., None]
    base = mix(scl, iris, smooth(0.216, 0.199, d))
    base = mix(base, rgb("#090604"), smooth(0.089, 0.082, d))
    glint = np.exp(-((x + 0.039) ** 2 + (y + 0.034) ** 2) / 0.018**2)
    glint += 0.41 * np.exp(-((x - 0.055) ** 2 + (y - 0.043) ** 2) / 0.007**2)
    base += glint[..., None] * rgb("#F5F2E7")
    save_png("Eye_BC", base)
    save_png(
        "Eye_Normal_DX", mix(np.array([0.5, 0.5, 1]), native("Iris_A_N", n), 0.07 * smooth(0.23, 0.20, d))
    )
    save_png("Eye_Roughness", 0.24 + 0.18 * smooth(0.215, 0.28, d))
    save_png("Eye_AO", 0.92 + 0.08 * ao)


def hand_colour(albedo, rough, points, nail, lm):
    """Follow the knuckle rolls and flexion lines in the native finger rest frames."""
    selected = (np.abs(points[..., 0]) > 0.384) & (points[..., 2] > 0.652) & (points[..., 2] < 1.141)
    if not np.any(selected):
        return
    p = points[selected].copy()
    p[:, 0] = abs(p[:, 0])
    joints = lm["joints"]

    def bone(key):
        return np.array(joints[key + "_l"], np.float32)

    def unit(q):
        return q / np.linalg.norm(q)

    wrist = bone("hand")
    normal = unit(np.cross(bone("middle_02") - bone("middle_01"), bone("index_01") - bone("pinky_01")))
    crease = np.zeros(len(p), np.float32)
    knuckle = crease.copy()
    laces = crease.copy()
    for digit in ("index", "middle", "ring", "pinky", "thumb"):
        root, mid, end = (bone(digit + key) for key in ("_01", "_02", "_03"))
        if digit != "thumb":
            route = root - wrist
            t = ((p - wrist) * route).sum(1) / np.dot(route, route)
            delta = p - wrist - route * t[:, None]
            dist = (delta * unit(np.cross(normal, route))).sum(1)
            dorsal = smooth(-0.003, -0.012, (delta * normal).sum(1))
            laces += (
                np.exp(-np.square((dist - 0.002) / 0.0039))
                * dorsal
                * smooth(0.04, 0.55, t)
                * smooth(1.06, 0.81, t)
            )
        for j, (anchor, tangent) in enumerate(((root, mid - root), (mid, end - root), (end, end - mid))):
            axis = unit(tangent)
            lateral = unit(np.cross(normal, axis))
            outward = unit(np.cross(axis, lateral))
            dp = p - anchor
            across = (dp * lateral).sum(1)
            height = (dp * outward).sum(1)
            along = (dp * axis).sum(1) + 7.2 * across * across + 0.00058 * np.cos(231 * across + j + 0.2)
            band = np.exp(-np.square(across / (0.0106 if not j else 0.0077))) * smooth(
                0.021, 0.014, abs(height)
            )
            base = smooth(0.0009, 0.005, abs(height)) * band
            crease += base * (
                0.251 * np.exp(-np.square(along / 0.00120))
                + 0.138 * np.exp(-np.square((along - 0.00269) / 0.00089))
                + 0.090 * np.exp(-np.square((along + 0.00259) / 0.0009))
            )
            knuckle += band * np.exp(-np.square((along + 0.0017) / 0.0077))
    palm = albedo[selected]
    tint = np.array([0.935, 0.911, 0.895], np.float32)
    blend = smooth(0.386, 0.476, p[:, 0]) * (1 - 0.69 * nail[selected])
    palm *= 1 + (tint - 1) * blend[:, None]
    palm *= np.clip(1 - 0.92 * crease + 0.088 * laces, 0.66, 1.12)[:, None]
    albedo[selected] = mix(palm, rgb("#A5593F"), 0.309 * np.minimum(knuckle, 1.0) * (1 - nail[selected]))
    rough[selected] += 0.046 * crease - 0.076 * knuckle - 0.042 * laces


def skin_textures(files, lm):
    eyes()
    guide_file = REPO / "art/imagegen/concept-bruce-lee-codex/bruce-lee-front.png"
    source = np.asarray(Image.open(guide_file).convert("L"), np.float32) / 255
    guide = (gaussian_filter(source, 0.48) - gaussian_filter(source, 7.5)) * 0.965
    # Bake data is 2K. Compose native 4K regional signals and tiled pores in strips.
    n = 4096
    for head, name in enumerate(files):
        is_head = head == 0
        label = "Head" if is_head else "Body"
        print("Painting", label, flush=True)
        with np.load(WORK / name) as raw:
            mask = raw["mask"]
            ii, jj = distance_transform_edt(~mask, return_distances=False, return_indices=True)
            pos = raw["pos"][ii, jj]
            normal = raw["normal_dx"]
            ao = raw["ao"]
        region = native("RegionNoises.1001" if is_head else "RegionNoises.1002", n)
        micro = tile("SkinMicroNormal", n, 22 if is_head else 48)
        micro2 = tile("SkinMicro3_N" if is_head else "MicroDetail001_N", n, 31 if is_head else 58)
        cavity = 0.57 * tile("SkinMicroCavity", n, 22 if is_head else 48, "L")
        cavity += 0.43 * tile("SkinMicro3_CAV", n, 28 if is_head else 54, "L")
        if is_head:
            a1, a2 = native("SkinAccent_001", n, "RGBA"), native("SkinAccent_002", n, "RGBA")
            freckles = native("Freckles_001", n, "L")
            zones = native("Pores_RegionMask", n)
            pore = tile("Pores_Neutral_Normal3C", n, 21)
            for zone, t, rep in [
                (zones[..., 1], "Nose", 20),
                (zones[..., 0], "Horizontal", 17),
                (a2[..., 0], "Vertical", 15),
            ]:
                pore = mix(pore, tile("Pores_" + t + "_Normal3C", n, rep), smooth(0.39, 0.80, zone))
            micro = mix(micro, pore, np.full((n, n), 0.54, np.float32))
            del pore, zones
        else:
            hands = native("HandAdjustment", n, "RGBA")
        out = {
            k: np.empty((n, n, 3) if k in ["BC", "Normal_DX", "Scar_BC"] else (n, n), dtype=np.uint8)
            for k in ["BC", "Normal_DX", "Roughness", "AO"] + ([] if is_head else ["Scar_BC"])
        }

        def put(key, value, sl):
            check(np.isfinite(value).all(), key + " NaN")
            out[key][sl] = np.clip(value * 255 + 0.5, 0, 255).astype(np.uint8)

        # Native UV coordinates meet on different islands. Fade UV-specific signals along the
        # measured weld, using the same low-frequency colour and roughness on both sides.
        from scipy.spatial import cKDTree

        seam = cKDTree(lm["seam_positions"])
        rng = np.random.default_rng(1973)
        for i in range(0, n, 128):
            sl = slice(i, i + 128)
            a = np.arange(i, i + 128)[:, None]
            b = np.arange(n)[None, :]

            def upsample(field):
                from scipy.ndimage import map_coordinates

                grid = np.broadcast_arrays((a + 0.5) * 0.5 - 0.5, (b + 0.5) * 0.5 - 0.5)
                if field.ndim == 2:
                    return map_coordinates(field, grid, order=1, mode="nearest")
                return np.stack(
                    [map_coordinates(c, grid, order=1, mode="nearest") for c in field.transpose(2, 0, 1)], -1
                )

            p = upsample(pos)
            x, y, z = p.transpose(2, 0, 1)
            lateral = np.abs(x)
            seam_fade = np.ones(x.shape, np.float32)
            near = np.abs(z - lm["joints"]["neck_01"][2]) < 0.23
            if near.any():
                seam_fade[near] = smooth(0.004, 0.037, seam.query(p[near])[0])
            grain = rng.standard_normal(x.shape, dtype=np.float32)
            noise = (region[sl, :, 0] - 0.5) * 0.64 + (region[(a * 2) % n, (b * 2) % n, 1] - 0.5) * 0.25
            noise += (region[(a * 5) % n, (b * 5) % n, 2] - 0.5) * 0.11
            intensity = 1 + seam_fade * (0.089 * noise + 0.056 * (cavity[sl] - 0.62) + 0.013 * grain)
            albedo = intensity[..., None] * rgb("skin")
            depth = upsample(ao)
            dry_grain = 0.033 * grain + 0.20 * noise
            sweat_pat = smooth(0.53, 0.84, region[sl, :, 2]) * (0.55 + 0.45 * region[sl, :, 1])
            rough = 0.552 + (0.075 * (1 - cavity[sl]) + dry_grain - 0.156 * sweat_pat) * seam_fade
            shading = (1 - np.clip(depth, 0.12, 1)) * seam_fade
            if is_head:
                cheeks, chin, ears, _ = a1[sl].transpose(2, 0, 1)
                lips, orbit, nose, _ = a2[sl].transpose(2, 0, 1)
                albedo = mix(albedo, rgb("#C47659"), (0.31 * cheeks + 0.24 * ears + 0.18 * nose) * seam_fade)
                albedo = mix(albedo, rgb("#866456"), 0.23 * chin)
                albedo = mix(albedo, rgb("#925D4C"), 0.50 * lips)
                albedo *= (1 - 0.08 * orbit - 0.035 * (1 - freckles[sl]))[..., None]
                dz = z - lm["eye_mid"][2]
                front = smooth(lm["eye_mid"][1] + 0.035, lm["eye_mid"][1] + 0.002, y)
                albedo, lip_mask = face_colour(albedo, x, y, z, lm, guide)
                brow_z = 0.0078 + 0.278 * (lateral - 0.012) - 0.69 * np.maximum(lateral - 0.046, 0)
                brow_z += 0.00054 * np.sin(119 * lateral + 1.1) - 0.0005 * np.sign(x)
                brow = (
                    np.exp(-(((dz - brow_z) / 0.0052) ** 2))
                    * smooth(0.0092, 0.016, lateral)
                    * smooth(0.057, 0.044, lateral)
                    * front
                )
                albedo = mix(albedo, rgb("#271711"), 0.529 * brow)
                lid = front * np.exp(
                    -(((dz - 0.004) / 0.006) ** 2) - ((lateral - abs(lm["eye_l"][0])) / 0.016) ** 2
                )
                albedo *= (1 - 0.227 * lid)[..., None]
                albedo = temple_fade(albedo, x, y, dz, lm, grain)
                stubble = smooth(-0.048, -0.091, dz) * smooth(-0.135, -0.108, dz) * front
                albedo *= (1 - 0.105 * stubble * smooth(0.67, 1.95, grain))[..., None]
                shading *= 1 - 0.72 * orbit
                rough -= 0.17 * lip_mask + 0.095 * nose
            else:
                palm, nail, _, _ = hands[sl].transpose(2, 0, 1)
                albedo = mix(albedo, rgb("#DEA882"), 0.31 * palm)
                albedo = mix(albedo, rgb("#DBA58C"), 0.63 * nail)
                rough -= 0.27 * nail
                hand_colour(albedo, rough, p, nail, lm)
                s = lm["joints"]["upperarm_l"][2]
                unit = s - lm["joints"]["pelvis"][2]
                nipple = np.hypot(lateral - 0.092, z - s + 0.18 * unit)
                albedo = mix(
                    albedo, rgb("#78412C"), 0.57 * smooth(0.013, 0.008, nipple) * smooth(0.0, -0.067, y)
                )
                albedo *= (1 - 0.28 * np.exp(-((nipple / 0.004) ** 2)) * smooth(0.0, -0.067, y))[..., None]
                v = (z - lm["joints"]["pelvis"][2]) / unit
                ax = np.abs(x)

                def lobe(f, w):
                    return np.exp(-((f / w) ** 2))

                definition = 0.107 * lobe(ax, 0.011) * lobe(v - 0.71, 0.19)
                definition += (
                    0.108 * lobe(v - 0.674 - 0.041 * (ax / 0.123) ** 2, 0.022) * smooth(0.155, 0.106, ax)
                )
                full, lines = abdomen(x, v)
                definition += 31.7 * lines - 4.0 * full
                for k in range(4):
                    definition += (
                        0.06
                        * lobe(ax - 0.134 + k * 0.006, 0.028)
                        * lobe(v - 0.64 + k * 0.053 - 1.38 * (ax - 0.12), 0.012)
                    )
                spine = 0.13 * lobe(ax, 0.011) * lobe(v - 0.63, 0.32) + 0.115 * lobe(
                    ax - 0.084 - 0.145 * (v - 0.642), 0.011
                ) * lobe(v - 0.675, 0.21)
                shade = definition * smooth(0.007, -0.083, y) + spine * smooth(0.01, 0.071, y)
                # Let the iliac line and the descending lat catch oblique light.
                back_fan = lobe(ax - 0.119 - 0.073 * (v - 0.68), 0.032) * lobe(v - 0.68, 0.186)
                scapula = lobe(v - 0.83 + 0.68 * (ax - 0.075), 0.030) * lobe(ax - 0.097, 0.044)
                shade += smooth(0.019, 0.076, y) * (0.082 * scapula - 0.072 * back_fan)
                albedo *= (1 - shade * smooth(0.182, 0.15, ax) * seam_fade)[..., None]
                belly = np.exp(-((x / 0.007) ** 2) - ((z - s + 0.687 * unit) / 0.009) ** 2) * smooth(
                    -0.01, -0.044, y
                )
                albedo *= (1 - 0.34 * belly)[..., None]
                scar = albedo.copy()
                for j, (start, length, drop, span) in enumerate(
                    (
                        (0.012, 0.155, 0.057, 0.0034),
                        (0.043, 0.176, 0.068, 0.0039),
                        (0.031, 0.144, 0.055, 0.0026),
                    )
                ):
                    t = (x + start) / length
                    dist = z - s + 0.079 + 0.020 * j + drop * t + 0.0047 * np.sin(4.6 * t + j * 0.43)
                    dist += 0.00065 * np.sin(t * 44 + j * 5) + 0.0013 * noise + 0.00026 * grain
                    radius = span * np.maximum(0, np.sin(np.pi * np.clip(t, 0, 1))) ** 0.66
                    radius *= 1 + 0.158 * np.sin(t * 35 + 9.21 * j) + 0.16 * noise
                    visible = smooth(-0.026, -0.075, y) * smooth(0.0, 0.041, t) * smooth(1, 0.94, t)
                    visible *= (
                        0.97
                        - 0.38 * lobe(t - 0.77 + 0.21 * j, 0.020)
                        - 0.30 * lobe(t - 0.24 - 0.16 * j, 0.012)
                    )
                    scar = mix(
                        scar,
                        rgb("#DFB28D"),
                        smooth(radius + 0.0019, radius, abs(dist - 0.0008)) * visible * 0.63,
                    )
                    scar = mix(
                        scar, rgb("scar"), smooth(radius + 0.0007, radius * 0.25, abs(dist)) * visible * 0.87
                    )
                put("Scar_BC", scar, sl)
            base = upsample(normal)[..., :2] - 0.5
            if not is_head:
                # At the bottom of the axilla the closed A-pose fold bakes
                # two opposing normals next to one another. As the arm rises
                # they stretch into a hard line. Let skinned surface normals
                # describe this fold and keep the full UHM pore signal.
                hinge = ((lateral - 0.186) / 0.020) ** 2
                hinge += ((y - 0.033) / 0.047) ** 2 + ((z - 1.246) / 0.025) ** 2
                opening = smooth(1.52, 0.42, hinge)
                base *= (1.0 - opening)[..., None]
                shading *= 1.0 - 0.79 * opening
            detail = 0.46 * (micro[sl, :, :2] - 0.5) + 0.24 * (micro2[sl, :, :2] - 0.5)
            xy = (base + detail) * (0.15 + 0.85 * seam_fade[..., None])
            xy = np.clip(xy, -0.32, 0.32)
            nz = 0.5 + 0.5 * np.sqrt(np.maximum(0, 1 - 4 * (xy * xy).sum(axis=2)))
            put("Normal_DX", np.dstack((xy + 0.5, nz)), sl)
            put("AO", 1 - shading, sl)
            put("Roughness", np.clip(rough, 0.22, 0.84), sl)
            put("BC", albedo, sl)
        for key, pixels in out.items():
            file = "BodyScar_BC" if key == "Scar_BC" else label + "_" + key
            Image.fromarray(pixels).save(TEX / f"T_BruceLee_{file}.png", compress_level=3)
        out.clear()
        del pixels, micro, micro2, region
