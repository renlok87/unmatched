"""Team ring band sampling and circle-vs-hexagon shape classifiers (rev 1 and 5c-B1 rev 2)."""
from __future__ import annotations

import math

from .config import RING
from .shot import Shot

SHAPE_V2 = {"rays": 360, "rhoMin": 16.0, "rhoMax": 34.0, "rhoStep": 0.25, "boundUU": 1.5, "minFilledShare": 0.25,
            "hexRatioMax": 0.75, "circleRatioMin": 1.35, "maxResidualShare": 0.045, "cornerTolDeg": 4.0}


def fighter_scale(fid: str) -> float:
    return 1.0 if fid.endswith("-hero") else 0.78


def in_sector(dx: float, dy: float, half_deg: float = 135.0) -> bool:
    return abs(math.degrees(math.atan2(dx, dy))) <= half_deg


def band_samples(look: str, r0: float, r1: float, fs: float, center, z: float, step: float = 0.25):
    """World points of a ring band (P1 annulus / P2 trimmed hexagon band) in the |theta| <= 135 deg sector."""
    cx, cy = center[0], center[1]
    pts = []
    if look == "P1":
        n_r = max(2, int(round((r1 - r0) * fs / step)) + 1)
        for i in range(0, 2160):
            t = 2 * math.pi * i / 2160
            dx, dy = math.cos(t), math.sin(t)
            if not in_sector(dx, dy):
                continue
            for k in range(n_r):
                r = (r0 + (r1 - r0) * (k + 0.5) / n_r) * fs
                pts.append((cx + r * dx, cy + r * dy, z))
        return pts
    for quad in RING.hex_band_quads(r0, r1, RING.RING_SPEC["p2"]["cornerGapUU"]):
        q = [(x * fs, y * fs) for (x, y) in quad]
        nu = 80
        nv = max(2, int(round((r1 - r0) * fs / step)) + 1)
        for i in range(nu):
            u = (i + 0.5) / nu
            a = (q[0][0] + (q[3][0] - q[0][0]) * u, q[0][1] + (q[3][1] - q[0][1]) * u)
            b = (q[1][0] + (q[2][0] - q[1][0]) * u, q[1][1] + (q[2][1] - q[1][1]) * u)
            for k in range(nv):
                v = (k + 0.5) / nv
                x, y = a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v
                if in_sector(x, y):
                    pts.append((cx + x, cy + y, z))
    return pts


def ring_bands(look: str) -> dict:
    spec = RING.RING_SPEC["p1" if look == "P1" else "p2"]["bands"]
    return {k: tuple(v) for k, v in spec.items()}


def classify_shape(shot: Shot, fid: str, team_mask, fs: float, z: float) -> dict:
    """72 samples of theta in [-135, 135] from +Y; per ray a radial profile 18..34 uu x FS (step 0.25) in the ring
    plane; 'fill' when >= 2 profile points are team pixels, r(theta) = their mean radius. Breaks = runs of 1..3 empty
    samples between filled ones; kinks = local maxima of r(theta) with prominence >= 0.06 * mean r (window +-15 deg)."""
    f = shot.fighters[fid]
    cx, cy = f.world[0], f.world[1]
    cam = shot.proj.camera
    thetas = [-135.0 + 270.0 * i / 71 for i in range(72)]
    rs = []
    for th in thetas:
        t = math.radians(th)
        dx, dy = math.sin(t), math.cos(t)  # theta measured from +Y
        hits = []
        rho = 18.0
        while rho <= 34.0 + 1e-6:
            p = cam.project((cx + rho * fs * dx, cy + rho * fs * dy, z))
            if p is not None:
                x, y = int(math.floor(p[0])), int(math.floor(p[1]))
                if 0 <= x < shot.w and 0 <= y < shot.h and team_mask[y, x]:
                    hits.append(rho)
            rho += 0.25
        rs.append(sum(hits) / len(hits) if len(hits) >= 2 else None)
    filled = [r is not None for r in rs]
    breaks, long_gaps = 0, 0
    i = 0
    while i < len(rs):
        if filled[i]:
            i += 1
            continue
        j = i
        while j < len(rs) and not filled[j]:
            j += 1
        run = j - i
        bounded = i > 0 and j < len(rs)
        if bounded and run <= 3:
            breaks += 1
        elif run >= 4:
            long_gaps += 1
        i = j
    vals = [r for r in rs if r is not None]
    rbar = sum(vals) / len(vals) if vals else 0.0
    kinks = 0
    win = 4  # +-15 deg
    for k, r in enumerate(rs):
        if r is None:
            continue
        nb = [rs[q] for q in range(max(0, k - win), min(len(rs), k + win + 1)) if q != k and rs[q] is not None]
        if len(nb) < 3:
            continue
        if r >= max(nb) and r - min(nb) >= 0.06 * rbar:
            kinks += 1
    spread = (max(vals) - min(vals)) if vals else 0.0
    if breaks == 0 and (kinks == 0 or spread <= 0.06 * rbar):
        shape = "circle"
    elif breaks >= 2 and kinks >= 2:
        shape = "hexagon"
    else:
        shape = "unclassified"
    return {"samples": 72, "filled": sum(filled), "breaks": breaks, "longGaps": long_gaps, "kinks": kinks,
            "meanR": round(rbar, 2), "spreadR": round(spread, 2), "shape": shape,
            "profile": [round(r, 2) if r is not None else None for r in rs]}


def project_many(cam, pts) -> "object":
    """Vectorised Camera.project: (N, 3) world -> (N, 2) screen, NaN behind the near plane."""
    import numpy as np
    from qa010lib.projection import NEAR_CLIP_UU
    f, r, u = (np.asarray(v, dtype=np.float64) for v in cam.axes())
    d = np.asarray(pts, dtype=np.float64) - np.asarray(cam.pos, dtype=np.float64)
    depth = d @ f
    w, h = cam.viewport
    focal = (w * 0.5) / math.tan(math.radians(cam.hfov_deg) * 0.5)
    with np.errstate(divide="ignore", invalid="ignore"):
        sx = w * 0.5 + (d @ r) / depth * focal
        sy = h * 0.5 - (d @ u) / depth * focal
    out = np.stack([sx, sy], -1)
    out[depth <= NEAR_CLIP_UU] = np.nan
    return out


def ray_centerline(labels, rhos, bound_uu: float, prefer: float, outer=("K",),
                   rim_bound_uu: float | None = None) -> float | None:
    """One ray of the classifier: labels per radial sample ('K' keyline, 'T' team fill, 'R' light rim of the two-tone
    ring, 'O' other). The fill run must be BOUNDED on both sides: a keyline sample within bound_uu before its first
    sample and a sample of `outer` within bound_uu after its last - a tile pixel of the fill colour (grey variant, light
    fixture tiles) or a wing over the ring is not a bounded run."""
    runs, i, n = [], 0, len(labels)
    while i < n:
        if labels[i] != "T":
            i += 1
            continue
        j = i
        while j < n and labels[j] == "T":
            j += 1
        runs.append((i, j))
        i = j
    best, best_d = None, None
    for i, j in runs:
        if j - i < 2:
            continue
        lo, hi = rhos[i], rhos[j - 1]
        k_before = any(labels[q] == "K" and lo - bound_uu <= rhos[q] < lo for q in range(max(0, i - 12), i))
        rb = bound_uu if rim_bound_uu is None else rim_bound_uu
        k_after = any(labels[q] in outer and hi < rhos[q] <= hi + (rb if labels[q] == "R" else bound_uu)
                      for q in range(j, min(n, j + 16)))
        if not (k_before and k_after):
            continue
        r = sum(rhos[i:j]) / (j - i)
        d = abs(r - prefer)
        if best is None or d < best_d:
            best, best_d = r, d
    return best


def fit_shape(thetas_deg, rs, corner_tol_deg: float = 4.0) -> dict:
    """Circle (r = R) against hexagon (r = A / cos(phi), phi = angle to the nearest flat normal, corners at theta0 + 60k
    in the world XY plane, theta0 free) on the filled rays; theta measured from +Y like classify_shape (world angle from
    +X = 90 - theta). Gaps (runs of empty rays) are classified by position: at a fitted corner = 'cornerGap' (the P2
    design), elsewhere = 'otherGap' (occlusion by a wing / neighbour) - neither enters the fit."""
    import numpy as np
    th = np.asarray(thetas_deg, dtype=np.float64)
    ok = np.array([r is not None for r in rs])
    r = np.array([x if x is not None else np.nan for x in rs], dtype=np.float64)
    res = {"rays": int(len(rs)), "filled": int(ok.sum())}
    if ok.sum() < 8:
        return dict(res, shape="unclassified", why="too few filled rays")
    rv, tv = r[ok], (90.0 - th[ok])
    rbar = float(rv.mean())
    rc = float(np.sqrt(np.mean((rv - rbar) ** 2)))
    best = None
    for t0 in np.arange(0.0, 60.0, 0.5):
        phi = ((tv - t0) % 60.0) - 30.0  # corners (phi = -+30) at t0 + 60k, flats (phi = 0) at t0 + 30 + 60k
        g = 1.0 / np.cos(np.radians(phi))
        a = float((rv * g).sum() / (g * g).sum())
        rh = float(np.sqrt(np.mean((rv - a * g) ** 2)))
        if best is None or rh < best[0]:
            best = (rh, float(t0), a)
    rh, t0, apo = best
    # gaps by position
    gaps_c, gaps_o = 0, 0
    i, n = 0, len(rs)
    corners = [(t0 + 60.0 * k) % 360.0 for k in range(6)]
    while i < n:
        if ok[i]:
            i += 1
            continue
        j = i
        while j < n and not ok[j]:
            j += 1
        if i > 0 and j < n:
            mid = 90.0 - 0.5 * (th[i] + th[j - 1])
            dmin = min(abs(((mid - c) + 180.0) % 360.0 - 180.0) for c in corners)
            half = 0.5 * abs(th[j - 1] - th[i])
            if dmin <= corner_tol_deg + half:
                gaps_c += 1
            else:
                gaps_o += 1
        i = j
    q = rh / max(rc, 1e-9)
    res.update({"meanR": round(rbar, 3), "circleRms": round(rc, 3), "hexRms": round(rh, 3), "hexOverCircle": round(q, 3),
                "hexTheta0Deg": t0, "hexApothem": round(apo, 3), "cornerGaps": gaps_c, "otherGaps": gaps_o})
    return res


def classify_shape_v2(shot: Shot, fid: str, team_mask, key_mask, fs: float, z: float, spec: dict | None = None,
                      rim_mask=None, rim_bound_uu: float | None = None) -> dict:
    """teamShape rev 2 (5c-B1): 360 rays in theta in [-135, 135] from +Y; per ray a radial profile 16..34 uu x FS in the
    ring plane labelled K / T / R / O from the keyline, team and (two-tone ring) rim masks of the variant."""
    import numpy as np
    sp = dict(SHAPE_V2, **(spec or {}))
    f = shot.fighters[fid]
    cx, cy = f.world[0], f.world[1]
    n = int(sp["rays"])
    thetas = [-135.0 + 270.0 * i / (n - 1) for i in range(n)]
    rhos = list(np.arange(sp["rhoMin"], sp["rhoMax"] + 1e-6, sp["rhoStep"]))
    pts = []
    for t in thetas:
        tr = math.radians(t)
        dx, dy = math.sin(tr), math.cos(tr)
        for rho in rhos:
            pts.append((cx + rho * fs * dx, cy + rho * fs * dy, z))
    scr = project_many(shot.proj.camera, pts).reshape(n, len(rhos), 2)
    rs = []
    for i in range(n):
        labels = []
        for k in range(len(rhos)):
            x, y = scr[i, k]
            if not (np.isfinite(x) and np.isfinite(y)):
                labels.append("O")
                continue
            xi, yi = int(math.floor(x)), int(math.floor(y))
            if not (0 <= xi < shot.w and 0 <= yi < shot.h):
                labels.append("O")
            elif key_mask[yi, xi]:
                labels.append("K")
            elif team_mask[yi, xi]:
                labels.append("T")
            elif rim_mask is not None and rim_mask[yi, xi]:
                labels.append("R")
            else:
                labels.append("O")
        rs.append(ray_centerline(labels, rhos, sp["boundUU"], prefer=25.0, outer=("K", "R"), rim_bound_uu=rim_bound_uu))
    fit = fit_shape(thetas, rs, sp["cornerTolDeg"])
    shape = "unclassified"
    if fit.get("filled", 0) >= sp["minFilledShare"] * n and "hexOverCircle" in fit:
        lim = sp["maxResidualShare"] * fit["meanR"]
        if fit["hexOverCircle"] <= sp["hexRatioMax"] and fit["hexRms"] <= lim:
            shape = "hexagon"
        elif fit["hexOverCircle"] >= sp["circleRatioMin"] and fit["circleRms"] <= lim:
            shape = "circle"
    fit["shape"] = shape
    fit["method"] = "teamShape rev 2 (5c-B1)"
    fit["rimBound"] = rim_mask is not None
    fit["rimBoundUU"] = rim_bound_uu if rim_mask is not None else None
    return fit


def rim_bound_uu(look: str) -> float | None:
    """teamShape rev 2 revision 1 (5c-B1): the outer bound window of a rim sample = boundUU + the outer keyline width of
    the look (hero-scale uu: P1 1.5 + 1.5 = 3.0, P2 1.5 + 1.0 = 2.5); None for a one-tone ring (no rimOut band)."""
    b = ring_bands(look)
    if "rimOut" not in b:
        return None
    return SHAPE_V2["boundUU"] + (b["keylineOut"][1] - b["keylineOut"][0])


def variant_masks(shot: Shot, look: str, calib: dict, pde: float) -> dict:
    """{variant: (team_mask, key_mask)}: pixels within pde of the variant-transformed screen bytes of the fill / keyline."""
    from qa010lib import color as C
    np = shot.np
    fill = np.array(calib["team.p1.fill" if look == "P1" else "team.p2.fill"]["screen"], dtype=np.uint8).reshape(1, 1, 3)
    key = np.array(calib["mark.keyline"]["screen"], dtype=np.uint8).reshape(1, 1, 3)
    out = {}
    for vn, fn in (("color", None), ("gray", C.grayscale), ("deuteranopia", C.deuteranopia)):
        lab = shot.lab if fn is None else C.linear_to_lab(C.u8_to_linear(shot.variants[vn]))
        tf = C.linear_to_lab(C.u8_to_linear(fill if fn is None else fn(fill)))[0, 0]
        tk = C.linear_to_lab(C.u8_to_linear(key if fn is None else fn(key)))[0, 0]
        out[vn] = (np.linalg.norm(lab - tf, axis=-1) <= pde, np.linalg.norm(lab - tk, axis=-1) <= pde)
    return out


def variant_mask(shot: Shot, screen, pde: float) -> dict:
    """{variant: mask}: pixels within pde of the variant-transformed screen bytes `screen` (e.g. the ring rim)."""
    from qa010lib import color as C
    np = shot.np
    px = np.array(screen, dtype=np.uint8).reshape(1, 1, 3)
    out = {}
    for vn, fn in (("color", None), ("gray", C.grayscale), ("deuteranopia", C.deuteranopia)):
        lab = shot.lab if fn is None else C.linear_to_lab(C.u8_to_linear(shot.variants[vn]))
        t = C.linear_to_lab(C.u8_to_linear(px if fn is None else fn(px)))[0, 0]
        out[vn] = np.linalg.norm(lab - t, axis=-1) <= pde
    return out


def rim_of(look: str, calib: dict, rim: dict | None) -> dict | None:
    """The rim of the two-tone ring for this look: explicit {'screen', 'bands'} (bands = [(r0, r1), ...] or
    {'P1': [...], 'P2': [...]}) or, when RING_SPEC already has a 'rimOut' band (after B1-3) and the thresholds calibrate
    'team.rim', that band with those screen bytes; None = one-tone ring."""
    if rim is None:
        b = ring_bands(look).get("rimOut")
        return {"screen": calib["team.rim"]["screen"], "bands": [tuple(b)]} if b and "team.rim" in calib else None
    bands = rim["bands"]
    if isinstance(bands, dict):
        bands = bands.get(look) or []
    return {"screen": rim["screen"], "bands": [tuple(x) for x in bands]} if bands else None


def shape_in_variants(shot: Shot, fid: str, look: str, calib: dict, pde: float) -> dict:
    """The classifier on the gray and deuteranopia derivatives: a team pixel there = within pixelDeltaE of the
    variant-transformed screen bytes of the fill."""
    from qa010lib import color as C
    np = shot.np
    out = {}
    f = shot.fighters[fid]
    fs = fighter_scale(fid)
    z = f.world[2] + RING.RING_SPEC["zMax"]
    fill = np.array(calib["team.p1.fill" if look == "P1" else "team.p2.fill"]["screen"], dtype=np.uint8).reshape(1, 1, 3)
    for vn, fn in (("gray", C.grayscale), ("deuteranopia", C.deuteranopia)):
        img = shot.variants[vn]
        lab = C.linear_to_lab(C.u8_to_linear(img))
        target = C.linear_to_lab(C.u8_to_linear(fn(fill)))[0, 0]
        mask = np.linalg.norm(lab - target, axis=-1) <= pde
        out[vn] = classify_shape(shot, fid, mask, fs, z)["shape"]
    return out
