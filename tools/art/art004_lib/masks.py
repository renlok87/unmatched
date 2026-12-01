"""Blender ID-mask provenance loading, depth-assisted reprojection, and silhouette registration."""
from __future__ import annotations

import hashlib
import math

from .camera import PinholeCamera
from .config import (
    CLASS_ID,
    GAP_ID,
    ID_CLASSES,
    REPO,
    load_json,
    rel,
    sha256_file,
)


def rgba_pixels_sha256(arr) -> str:
    """sha256 of the (H, W, 4) uint8 array, row 0 = top: the pixels_sha256 of blender-measurements.json."""
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def junction_gap_mask(idcull, band: int):
    """Enclosed transparent pixels in the face x collar zone of a part-ID render: the mask behind
    face_x_collar.enclosed_gap_px of tools/art/art004_junction_zones.enclosed_gap (same functions)."""
    import numpy as np
    import art004_junction_zones as jz
    a = idcull[..., 3] > 127
    rgb = idcull[..., :3].astype(int)
    face = a & jz.cls(rgb, jz.PAL["face"])
    collar = a & jz.cls(rgb, jz.PAL["collar"])
    zone = jz.dilate(face, band) & jz.dilate(collar, band)
    lab, _n = jz.label(~a)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    enclosed = ~a & ~np.isin(lab, list(border))
    return zone & enclosed


def id_label_image(idsplit, idcull, band: int):
    """uint8 label image: 0 background, CLASS_ID[...] for figure classes (idsplit colours), GAP_ID for the
    see-through junction pixels (from the unsplit id-cull render)."""
    import numpy as np
    a = idsplit[..., 3] > 127
    if not np.array_equal(a, idcull[..., 3] > 127):
        raise ValueError("idsplit and id-cull renders have different alpha (not the same camera/geometry)")
    rgb = idsplit[..., :3].astype(int)
    lab = np.zeros(a.shape, dtype=np.uint8)
    for name, colour in ID_CLASSES:
        lab[a & (np.abs(rgb - np.array(colour)).sum(axis=2) < 30)] = CLASS_ID[name]
    unknown = int((a & (lab == 0)).sum())
    if unknown:
        raise ValueError(f"{unknown} figure pixels with a colour outside the ID palette")
    red_cull = a & (np.abs(idcull[..., :3].astype(int) - np.array((255, 0, 0))).sum(axis=2) < 30)
    if not np.array_equal(red_cull, (lab == CLASS_ID["features"]) | (lab == CLASS_ID["throat"])):
        raise ValueError("face part of id-cull != features + throat of idsplit")
    gap = junction_gap_mask(idcull, band)
    lab[gap] = GAP_ID
    return lab


def full_depth(depth_uu, origin_xy, shape):
    """(raw, filled) full-render depth maps (uu along the Blender camera axis). raw: NaN where the render has
    no front-facing hit (background, see-through gaps, outside the stored bbox). filled: those pixels take the
    depth of the nearest hit pixel, so live samples next to the figure are lifted to the adjacent surface."""
    import numpy as np
    from scipy import ndimage
    raw = np.full(shape, np.nan, dtype=np.float32)
    x0, y0 = (int(v) for v in origin_xy)
    raw[y0:y0 + depth_uu.shape[0], x0:x0 + depth_uu.shape[1]] = depth_uu
    idx = ndimage.distance_transform_edt(np.isnan(raw), return_distances=False, return_indices=True)
    return raw, raw[tuple(idx)]


def load_mask_source(mesh: str, params: dict, cache: dict | None = None) -> dict:
    """Per-variant Blender ID masks for the traced mesh, with provenance checks. Returns a dict with "ok"; a
    mask is used only when the FBX of the render equals the FBX of the UE import of that mesh."""
    import numpy as np
    from PIL import Image
    if cache is not None and mesh in cache:
        return cache[mesh]
    ms = params["maskSources"]
    entry = ms["meshes"].get(mesh)
    out = {"mesh": mesh, "ok": False, "problems": []}
    if entry is None:
        out["problems"].append(f"нет ID-маски для сетки {mesh}")
        if cache is not None:
            cache[mesh] = out
        return out
    tag = entry["tag"]
    base = REPO / ms["dir"]
    meas = load_json(base / ms["measurements"])
    views = (meas.get("part_id_views") or {}).get(tag) or {}
    files = {"idsplit": base / ms["idsplitPattern"].format(tag=tag), "idcull": base / ms["idcullPattern"].format(tag=tag)}
    arrays, recs = {}, {}
    for kind, p in files.items():
        if not p.is_file():
            out["problems"].append(f"нет файла {rel(p)}")
            continue
        arr = np.array(Image.open(p).convert("RGBA"))
        arrays[kind] = arr
        want = (views.get(ms["idsplitView"]) if kind == "idsplit" else views.get(ms["idcullView"])) or {}
        got = rgba_pixels_sha256(arr)
        recs[kind] = {"file": rel(p), "sha256": sha256_file(p), "pixelsSha256": got,
                      "pixelsSha256Recorded": want.get("pixels_sha256"), "pixelsMatch": got == want.get("pixels_sha256")}
        if not recs[kind]["pixelsMatch"]:
            out["problems"].append(f"pixels_sha256 {rel(p)} не совпадает с {ms['measurements']}")
    fbx_sha = (meas.get("inputs_sha256") or {}).get(tag)
    imp = entry.get("importReport")
    out.update({"tag": tag, "variant": entry.get("variant"), "files": recs, "fbxSha256": fbx_sha,
                "importReport": imp, "headSocketLocalUu": entry.get("headSocketLocalUu") or params["headSocketLocalUu"]})
    if not imp:
        out["problems"].append("нет отчёта импорта UE с тем же sha256 FBX (для v3.1 — после T4.1)")
    else:
        rep = load_json(REPO / imp)
        out["importFbxSha256"] = rep.get("source_fbx_sha256")
        if rep.get("source_fbx_sha256") != fbx_sha:
            out["problems"].append("sha256 FBX ID-рендера не совпадает с source_fbx_sha256 отчёта импорта")
        if not str(rep.get("skeletal_mesh", "")).endswith("." + mesh):
            out["problems"].append(f"отчёт импорта {imp} не про сетку {mesh}")
    depth = None
    dcfg = ms.get("depth")
    if dcfg:
        dbase = REPO / dcfg["dir"]
        dpath = dbase / dcfg["pattern"].format(tag=tag)
        drep = load_json(dbase / dcfg["report"])
        dv = (drep.get("variants") or {}).get(tag) or {}
        if not dpath.is_file():
            out["problems"].append(f"нет карты глубины {rel(dpath)}")
        else:
            with np.load(dpath) as z:
                d_uu, d_org = z["depth_uu"], z["origin_xy"]
            got = rgba_pixels_sha256(d_uu)
            out["depth"] = {"file": rel(dpath), "sha256": sha256_file(dpath), "depthSha256": got,
                            "report": rel(dbase / dcfg["report"]), "alphaAgreement": dv.get("alphaAgreement"),
                            "alphaWithoutHitPx": dv.get("alphaWithoutHitPx"), "hitWithoutAlphaPx": dv.get("hitWithoutAlphaPx")}
            if got != dv.get("depthSha256"):
                out["problems"].append("depthSha256 карты глубины не совпадает с depth-report.json")
            if dv.get("fbxSha256") != fbx_sha or dv.get("idsplitPixelsSha256") != (recs.get("idsplit") or {}).get("pixelsSha256"):
                out["problems"].append("карта глубины снята не с того FBX или не для того ID-рендера")
            if (dv.get("alphaAgreement") or 0.0) < float(dcfg["minAlphaAgreement"]):
                out["problems"].append("карта глубины не согласуется с альфой ID-рендера")
            depth = (d_uu, d_org)
    if len(arrays) == 2 and not out["problems"]:
        band = int(params["masks"]["gapZoneBandPx"])
        lab = id_label_image(arrays["idsplit"], arrays["idcull"], band)
        out["label"] = lab
        out["gapPxAtRender"] = int((lab == GAP_ID).sum())
        want_gap = ((views.get(ms["idcullView"]) or {}).get("face_x_collar") or {}).get("enclosed_gap_px")
        out["gapPxRecorded"] = want_gap
        if want_gap is not None and want_gap != out["gapPxAtRender"]:
            out["problems"].append(f"маска просвета {out['gapPxAtRender']} px != face_x_collar.enclosed_gap_px {want_gap}")
            out.pop("label")
        out["classPxAtRender"] = {name: int((lab == cid).sum()) for name, cid in CLASS_ID.items()}
        if depth is not None and "label" in out:
            out["depthFull"] = full_depth(depth[0], depth[1], lab.shape)
    out["ok"] = "label" in out and not out["problems"] and (not dcfg or "depthFull" in out)
    if cache is not None:
        cache[mesh] = out
    return out


def live_to_blender(ue_cam: PinholeCamera, bl_cam: PinholeCamera, plane: tuple, X, Y, depth=None,
                    iterations: int = 8, march_steps: int = 96, stats: dict | None = None):
    """Blender-render coordinates (continuous px, row 0 = top) of the surface seen through live image points
    (X, Y). First guess: the ray meets `plane` (point, normal) -- the figure's vertical plane. With `depth` =
    (raw, filled) full-render depth along the Blender camera axis (uu) each point is moved along its live ray
    to the depth of the Blender pixel it lands on (fixed-point iteration on the filled map); points that do
    not settle (steep depth, silhouette jumps) are resolved by marching along the live ray to the first point
    at or behind the rendered surface (raw map), or, without a crossing (the ray passes the surface:
    background or see-through), to the ray point closest in depth to the neighbouring rendered surface."""
    import numpy as np
    P = ue_cam.ray_plane_points(X, Y, *plane)
    xb, yb, db = bl_cam.project(P)
    if depth is None:
        return xb, yb, db
    raw, filled = depth
    H, W = raw.shape
    D = ue_cam.rays(X, Y)
    dF = D @ bl_cam.F
    c0 = float((ue_cam.C - bl_cam.C) @ bl_cam.F)
    step = np.zeros(np.shape(xb))
    for _ in range(iterations):
        ib = np.clip(np.floor(xb).astype(np.int64), 0, W - 1)
        jb = np.clip(np.floor(yb).astype(np.int64), 0, H - 1)
        t = (filled[jb, ib] - c0) / dF
        nx, ny, db = bl_cam.project(ue_cam.C + t[..., None] * D)
        step = np.maximum(np.abs(nx - xb), np.abs(ny - yb))
        xb, yb = nx, ny
    bad = step > 0.25
    found = 0
    if bad.any():
        zlo, zhi = float(np.nanmin(raw)) - 2.0, float(np.nanmax(raw)) + 2.0
        Db, dFb = D[bad], dF[bad]
        fx, fy = xb[bad].copy(), yb[bad].copy()
        hit = np.zeros(fx.shape, dtype=bool)
        best = np.full(fx.shape, np.inf)
        cx_, cy_ = fx.copy(), fy.copy()
        for z in np.linspace(zlo, zhi, march_steps):
            px, py, _ = bl_cam.project(ue_cam.C + ((z - c0) / dFb)[..., None] * Db)
            ib = np.clip(np.floor(px).astype(np.int64), 0, W - 1)
            jb = np.clip(np.floor(py).astype(np.int64), 0, H - 1)
            zm = raw[jb, ib]
            now = ~hit & ~np.isnan(zm) & (z >= zm)
            fx[now], fy[now] = px[now], py[now]
            hit |= now
            gap_ = np.abs(z - filled[jb, ib])  # closest approach to the rendered surface depth
            closer = gap_ < best
            best[closer], cx_[closer], cy_[closer] = gap_[closer], px[closer], py[closer]
        fx[~hit], fy[~hit] = cx_[~hit], cy_[~hit]
        xb[bad], yb[bad] = fx, fy
        found = int(hit.sum())
    if stats is not None:
        stats.update({"fixedPointIterations": iterations, "samples": int(step.size),
                      "notSettledSamples": int(bad.sum()), "resolvedByMarching": found, "marchSteps": march_steps,
                      "note": "не сошедшиеся за итерации отсчёты (скачки глубины у края силуэта и стыка) решены "
                              "проходом по лучу кадра до первой точки на/за поверхностью рендера; без пересечения "
                              "луч проходит мимо поверхности (фон или просвет) — берётся точка луча, ближайшая по "
                              "глубине к соседней поверхности рендера"})
    return xb, yb, db


def reproject_labels(ue_cam: PinholeCamera, bl_cam: PinholeCamera, plane: tuple, label, box, k: int,
                     depth=None, iterations: int = 8, stats: dict | None = None, march_steps: int = 96):
    """Coverage (0..1) of every label value for each pixel of `box` in the live frame: k x k sub-pixel
    samples per live pixel, mapped by live_to_blender(), nearest Blender pixel of the label image.
    Returns {label value: float32 (h, w)}."""
    import numpy as np
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    offs = (np.arange(k) + 0.5) / k
    xs = (x0 + np.repeat(np.arange(w), k) + np.tile(offs, w))
    ys = (y0 + np.repeat(np.arange(h), k) + np.tile(offs, h))
    X, Y = np.meshgrid(xs, ys)
    xb, yb, db = live_to_blender(ue_cam, bl_cam, plane, X, Y, depth, iterations, march_steps, stats)
    H, W = label.shape
    ib, jb = np.floor(xb).astype(np.int64), np.floor(yb).astype(np.int64)
    valid = (db > 0) & (ib >= 0) & (jb >= 0) & (ib < W) & (jb < H)
    lab = np.zeros(X.shape, dtype=np.uint8)
    lab[valid] = label[jb[valid], ib[valid]]
    cov = {}
    for v in range(0, GAP_ID + 1):
        m = (lab == v).reshape(h, k, w, k)
        cov[v] = m.mean(axis=(1, 3), dtype=np.float32)
    return cov


def plane_mapping_error(ue_cam: PinholeCamera, bl_cam: PinholeCamera, plane: tuple, points) -> float:
    """Max error (live px) of the plane reprojection for 3D points off the plane (depth spread of the head):
    the Blender-image distance between the true projection and the plane-lifted one, divided by the Blender
    px per live px at the plane point."""
    import numpy as np
    blender_px_per_live_px = ue_cam.depth(plane[0]) / bl_cam.depth(plane[0])
    worst = 0.0
    for p in points:
        xu, yu, _ = ue_cam.project(p)
        q = ue_cam.ray_plane_points(np.array([xu]), np.array([yu]), *plane)[0]
        xb1, yb1, _ = bl_cam.project(q)
        xb2, yb2, _ = bl_cam.project(p)
        worst = max(worst, math.hypot(float(xb1 - xb2), float(yb1 - yb2)) / blender_px_per_live_px)
    return worst


def silhouette_registration(alpha, mag, max_shift: int = 3) -> dict:
    """Automatic placement aid: mean live edge strength on the reprojected silhouette contour for integer
    shifts; the best shift must stay within +-1 px. Not a replacement for the overlay review."""
    import numpy as np
    from scipy import ndimage
    if not alpha.any():
        return {"ok": None, "note": "в кропе нет силуэта"}
    edge = (alpha & ~ndimage.binary_erosion(alpha)) | (ndimage.binary_dilation(alpha) & ~alpha)
    ys, xs = np.nonzero(edge)
    h, w = mag.shape
    scores = {}
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            yy, xx = ys + dy, xs + dx
            keep = (yy >= 0) & (xx >= 0) & (yy < h) & (xx < w)
            scores[(dx, dy)] = float(mag[yy[keep], xx[keep]].mean()) if keep.any() else 0.0
    best = max(scores, key=lambda s: (scores[s], -abs(s[0]) - abs(s[1])))
    return {"contourPx": int(edge.sum()), "scoreAtZero": round(scores[(0, 0)], 3), "bestShift": list(best),
            "bestScore": round(scores[best], 3), "window": max_shift,
            "ok": bool(abs(best[0]) <= 1 and abs(best[1]) <= 1)}
