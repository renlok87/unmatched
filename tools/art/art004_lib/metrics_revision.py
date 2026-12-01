"""Revision (rev1-t23) reprojected-mask K2 metrics, overlays, and placement review gate."""
from __future__ import annotations

import json
import math
from pathlib import Path

from .camera import (
    blender_camera_in_world,
    fighter_dir_to_world,
    fighter_to_world,
    parse_shot,
    ue_camera_from_trace,
)
from .config import (
    CLASS_ID,
    DARK_DILATE,
    DARK_LUMA,
    FIGURE_IDS,
    GAP_ID,
    ID_CLASSES,
    REPO,
    REV_MEASURED,
    REV_PENDING,
    REV_PLACEMENT_FAILED,
    REV_SMALL,
    SOCKET_TOL_UU,
    THRESHOLDS_JSON,
    _dig,
    _mean,
    _vec,
    _zoom_tag,
    load_json,
    load_threshold_set,
    rel,
    sha256_file,
    write_json,
)
from .masks import (
    load_mask_source,
    plane_mapping_error,
    reproject_labels,
    silhouette_registration,
)


def _k2_masks(cov: dict, cfg: dict):
    from scipy import ndimage
    thr = float(cfg["coverageMin"])
    alpha = sum(cov[i] for i in FIGURE_IDS) >= thr
    face = cov[CLASS_ID["features"]] >= thr
    crown = cov[CLASS_ID["crown"]] >= thr
    gap = cov[GAP_ID] >= thr
    it = int(cfg["erodePx"])
    erode = (lambda m: ndimage.binary_erosion(m, iterations=it)) if it > 0 else (lambda m: m)
    return {"alpha": alpha, "face": face, "crown": crown, "gap": gap, "gapCov": cov[GAP_ID],
            "faceMeasured": erode(face), "crownMeasured": erode(crown), "gapArea": float(cov[GAP_ID].sum()),
            "faceCoverageSum": float(cov[CLASS_ID["features"]].sum()),
            "crownCoverageSum": float(cov[CLASS_ID["crown"]].sum())}


def k2_revision_values(L, mag, masks: dict, cfg: dict) -> dict:
    """K2-02..K2-04 of one frame on the reprojected masks (thresholds.json revision params["masks"])."""
    import numpy as np
    from scipy import ndimage
    min_px = int(cfg["minMaskPx"])
    out = {}
    fm = masks["faceMeasured"]
    k202 = {"maskPx": int(masks["face"].sum()), "measuredPx": int(fm.sum()),
            "coverageSum": round(masks["faceCoverageSum"], 2)}
    if fm.sum() >= min_px:
        k202["value"] = round(float(mag[fm].mean()), 3)
        dark = (L < DARK_LUMA) & fm
        near = ndimage.binary_dilation(dark, iterations=DARK_DILATE) if dark.any() else dark
        k202["darkPixelDiagnostics"] = {
            "lumaBelow": DARK_LUMA, "dilateIterations": DARK_DILATE, "darkPx": int(dark.sum()),
            "energyWithoutDarkNeighbourhood": round(float(mag[fm & ~near].mean()), 3) if (fm & ~near).any() else None,
            "note": "диагностика (предложение T1.1), не зарегистрированная метрика"}
    else:
        k202["value"] = None
        k202["status"] = REV_SMALL
    out["K2_02"] = k202
    cm = masks["crownMeasured"]
    k203 = {"maskPx": int(masks["crown"].sum()), "measuredPx": int(cm.sum()),
            "coverageSum": round(masks["crownCoverageSum"], 2)}
    if cm.sum() >= min_px:
        thr = float(L[cm].mean())
        lab, n = ndimage.label(cm & (np.abs(L - thr) > float(cfg["contrastLuma"])))
        sizes = np.bincount(lab.ravel())[1:] if n else np.array([], dtype=int)
        keep = sorted((int(s) for s in sizes if s >= int(cfg["minComponentPx"])), reverse=True)
        k203.update({"value": len(keep), "maskMeanLuma": round(thr, 2), "componentPx": keep[:12]})
    else:
        k203["value"] = None
        k203["status"] = REV_SMALL
    out["K2_03"] = k203
    gm = masks["gap"]
    k204 = {"value": round(masks["gapArea"], 2), "unit": "px кадра (сумма покрытия)",
            "pxCoverageAtLeastHalf": int(gm.sum())}
    if gm.any():
        ring = ndimage.binary_dilation(gm, iterations=3) & ~gm & masks["alpha"]
        k204["liveDiagnostics"] = {
            "meanLumaUnderMask": round(float(L[gm].mean()), 2),
            "shareLumaBelow25": round(float((L[gm] < DARK_LUMA).mean()), 3),
            "meanLumaFigureRing3px": round(float(L[ring].mean()), 2) if ring.any() else None,
            "note": "диагностика: яркость живых пикселей под маской просвета и в кольце фигуры вокруг неё; "
                    "не метрика и не pass/fail"}
    out["K2_04"] = k204
    return out


def _outline(mask):
    from scipy import ndimage
    return mask & ~ndimage.binary_erosion(mask)


def write_revision_overlay(path: Path, tiles: list, target_px: int = 680) -> dict:
    """2 x 2 sheet: top raw crop, bottom masks (magenta outline = face features, cyan outline = crown,
    yellow = see-through at the junction, opacity 0.4 + 0.6 x coverage so that sub-pixel gaps stay visible);
    columns in `tiles` order."""
    import numpy as np
    from PIL import Image
    side = tiles[0]["crop"].shape[0]
    scale = max(1, int(round(target_px / side)))
    cells = []
    for t in tiles:
        raw = np.repeat(np.repeat(t["crop"], scale, axis=0), scale, axis=1)
        m = t["masks"]
        cov = np.clip(m["gapCov"], 0.0, 1.0)
        a = np.where(cov > 0, 0.4 + 0.6 * cov, 0.0)[..., None]  # visible even where the gap is sub-pixel
        marked = np.round(t["crop"] * (1.0 - a) + np.array((255.0, 255.0, 0.0)) * a).astype(np.uint8)
        marked[_outline(m["crown"])] = (0, 255, 255)
        marked[_outline(m["face"])] = (255, 0, 255)
        marked = np.repeat(np.repeat(marked, scale, axis=0), scale, axis=1)
        cells.append((raw, marked))
    gap = 8
    H = 2 * cells[0][0].shape[0] + gap
    W = len(cells) * cells[0][0].shape[1] + (len(cells) - 1) * gap
    sheet = np.full((H, W, 3), 255, dtype=np.uint8)
    for i, (raw, marked) in enumerate(cells):
        x = i * (raw.shape[1] + gap)
        sheet[:raw.shape[0], x:x + raw.shape[1]] = raw
        sheet[raw.shape[0] + gap:, x:x + raw.shape[1]] = marked
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(sheet).save(path)
    return {"file": rel(path), "sha256": sha256_file(path), "scale": scale}


def load_placement_review(path: str | None) -> dict:
    if not path:
        return {}
    doc = load_json(Path(path))
    out = {"file": rel(Path(path)), "sha256": sha256_file(Path(path)), "reviewer": doc.get("reviewer"),
           "entries": {}}
    for e in doc.get("reviews", []):
        out["entries"][e["overlay"]] = e
    return out


def placement_verdict(review: dict, overlay: dict, key: str, variants=("face-neck-v2", "head-tilt-v3")) -> tuple:
    """(counted?, reason). A review counts only for the exact overlay bytes (sha256)."""
    e = (review.get("entries") or {}).get(overlay["file"])
    if not e:
        return False, REV_PENDING
    if e.get("sha256") != overlay["sha256"]:
        return False, REV_PENDING + ": sha256 оверлея не совпадает с проверенным"
    flags = e.get(key) or {}
    if all(flags.get(v) is True for v in variants):
        return True, "размещение подтверждено проверкой оверлея"
    return False, REV_PLACEMENT_FAILED


def revision_frame(rd: Path, role: str, rev: dict, cache: dict) -> dict:
    """Reprojected-mask K2 values of one packaged-live frame (host or joiner)."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    p = rev["params"]
    png = rd / f"phase2-board-{role}-1920x1080.png"
    trace = rd / f"phase2-client-{role}.trace.log"
    row = {"run": rel(rd), "role": role, "frame": rel(png)}
    if not png.is_file() or not trace.is_file():
        row["error"] = "нет кадра или трассы клиента"
        return row
    row["frameSha256"] = sha256_file(png)
    status = load_json(rd / "art-preview-status.json")
    row.update({"variant": status.get("medusaVariant"), "explicit": status.get("medusaVariantExplicit")})
    shot = parse_shot(trace.read_text(encoding="utf-8-sig", errors="replace"))
    if len(shot["requested"]) != 1 or not shot["requested"][0].replace("\\", "/").endswith("/" + png.name):
        row["error"] = f"в трассе не ровно один SHOT requested для {png.name}: {shot['requested']}"
        return row
    known = p["maskSources"]["meshes"]
    if role == "host":
        head = next((h for h in shot["heads"] if h.get("fighter") == shot["selected"]), None)
    else:
        cands = [h for h in shot["heads"] if h.get("mesh") in known]
        head = cands[0] if len(cands) == 1 else None
    if head is None or not shot["ctx"] or not shot["camera"]:
        row["error"] = "нет SHOT ctx/camera/head для фигуры Medusa"
        return row
    fid = head["fighter"]
    zoom = float(shot["camera"]["zoom"])
    row.update({"fighter": fid, "mesh": head.get("mesh"), "zoom": zoom, "zoomTag": _zoom_tag(zoom),
                "cameraTrace": shot["camera"], "headTrace": head})
    fw = shot["fighters"].get(fid)
    if not fw:
        row["error"] = f"нет SHOT fighter {fid}"
        return row
    W = np.array(_vec(fw["world"]))
    yaw = 0.0 if W[1] < 0 else 180.0  # S08FighterActor: the 5x6 board's negative-Y side faces +Y
    row["fighterWorld"], row["fighterYaw"] = W.tolist(), yaw
    if yaw != 0.0:
        row["error"] = "фигура с yaw 180 видна сзади: маски ревизии есть только для фронтального K2 (k2-front-d300)"
        return row
    try:
        ue_cam, cam_check = ue_camera_from_trace(shot, head)
    except ValueError as e:
        row["error"] = str(e)
        return row
    row["camera"] = {"model": ue_cam.describe(), "check": cam_check}
    src = load_mask_source(head["mesh"], p, cache)
    row["maskSource"] = {k: src.get(k) for k in ("tag", "variant", "ok", "problems", "fbxSha256", "importReport")}
    sock = fighter_to_world(src.get("headSocketLocalUu") or p["headSocketLocalUu"], W, yaw)
    wh = np.array(_vec(head["world"]))
    row["socketCheck"] = {"expectedWorld": [round(float(v), 3) for v in sock], "tracedWorld": wh.tolist(),
                          "errUu": round(float(np.abs(sock - wh).max()), 3), "tolUu": SOCKET_TOL_UU}
    row["socketCheck"]["ok"] = row["socketCheck"]["errUu"] <= SOCKET_TOL_UU
    # K2-01 by the revision: centre proj(Head + cropCenterDz), side factor x |proj(Head + segmentDz) - proj(Head)|
    cp = p["crop"]
    ref = wh + np.array([0.0, 0.0, float(cp["centerDzUu"])])
    cx, cy, _ = ue_cam.project(ref)
    hx, hy, _ = ue_cam.project(wh)
    sx, sy, _ = ue_cam.project(wh + np.array([0.0, 0.0, float(cp["segmentDzUu"])]))
    seg = math.hypot(sx - hx, sy - hy)
    side = max(int(cp["minSidePx"]), int(round(float(cp["factor"]) * seg)))
    x0, y0 = int(round(cx - side / 2)), int(round(cy - side / 2))
    box = [x0, y0, x0 + side, y0 + side]
    row["K2_01_crop"] = {"center": [round(float(cx), 2), round(float(cy), 2)], "segmentPx": round(seg, 2),
                         "side": side, "box": box, "pxPerUuZ": round(seg / float(cp["segmentDzUu"]), 3)}
    if not (cam_check["ok"] and row["socketCheck"]["ok"] and src["ok"]):
        row["error"] = "маски не применены: " + "; ".join(
            (["модель камеры не согласуется с трассой"] if not cam_check["ok"] else [])
            + (["сокет Head не совпадает с ожидаемым для маски"] if not row["socketCheck"]["ok"] else [])
            + list(src.get("problems") or []))
        return row
    bl_cam = blender_camera_in_world(p["blenderView"], W, yaw)
    row["blenderCamera"] = bl_cam.describe()
    rp = p["reprojectionPlane"]
    plane = (fighter_to_world(rp["pointLocalUu"], W, yaw), fighter_dir_to_world(rp["normalLocal"], yaw))
    bpl = ue_cam.depth(ref) / bl_cam.depth(ref)  # Blender px per live px near the crop centre
    k = max(int(p["masks"]["minSupersample"]), int(math.ceil(2 * bpl)))
    dstats: dict = {}
    cov = reproject_labels(ue_cam, bl_cam, plane, src["label"], box, k, depth=src.get("depthFull"),
                           iterations=int(p["masks"]["depthIterations"]), stats=dstats,
                           march_steps=int(p["masks"]["depthMarchSteps"]))
    hb = p["headBoxLocalUu"]
    corners = [fighter_to_world((x, y, z), W, yaw) for x in hb["x"] for y in hb["y"] for z in hb["z"]]
    row["reprojection"] = {"method": "глубина ID-рендера (карта k2-id-depth) + итерация по лучу кадра; "
                                     "вертикальная плоскость фигуры — только начальное приближение",
                           "initialPlane": rp, "blenderPxPerLivePx": round(bpl, 4), "supersample": k,
                           "depthIteration": dstats,
                           "planeOnlyErrorBoundLivePx": round(plane_mapping_error(ue_cam, bl_cam, plane, corners), 3),
                           "planeOnlyErrorNote": "оценка ошибки без карты глубины (только плоскость) по углам габарита "
                                                 "головы headBoxLocalUu — обоснование, зачем нужна глубина",
                           "headBoxLocalUu": hb}
    img = Image.open(png).convert("RGB")
    crop = np.asarray(img.crop(tuple(box)), dtype=np.uint8)
    rgbf = crop.astype(np.float32)
    L = 0.2126 * rgbf[..., 0] + 0.7152 * rgbf[..., 1] + 0.0722 * rgbf[..., 2]
    mag = np.hypot(ndimage.sobel(L, axis=1), ndimage.sobel(L, axis=0))
    masks = _k2_masks(cov, p["masks"])
    row.update(k2_revision_values(L, mag, masks, p["masks"]))
    row["registration"] = silhouette_registration(masks["alpha"], mag, int(p["placementGate"]["autoWindowPx"]))
    row["_crop"], row["_masks"] = crop, masks
    return row


def cmd_metrics_revision(a) -> int:
    import numpy as np
    from PIL import Image
    rev = load_threshold_set(a.threshold_set, Path(a.thresholds) if getattr(a, "thresholds", None) else None)
    p = rev["params"]
    roles = [r.strip() for r in (a.roles or "host,joiner").split(",") if r.strip()]
    out_path = Path(a.out).resolve()
    crops_dir = Path(a.crops_dir).resolve() if a.crops_dir else out_path.parent / f"k2-crops-{rev['id']}"
    review = load_placement_review(a.placement_review)
    cache: dict = {}
    rows = [revision_frame(Path(d).resolve(), role, rev, cache) for d in a.run_dirs for role in roles]
    ok_rows = [r for r in rows if "error" not in r]
    # K2-05 / E2 in the revised crop: 3 control repeats (no variant flag) of each role/zoom
    groups: dict = {}
    for r in ok_rows:
        groups.setdefault((r["role"], r["zoomTag"], r["variant"], r["explicit"]), []).append(r)
    noise = []
    for (role, ztag, variant, explicit), grp in sorted(groups.items(), key=lambda kv: str(kv[0])):
        box = grp[0]["K2_01_crop"]["box"]
        arrs = [np.asarray(Image.open(REPO / g["frame"]).convert("RGB").crop(box), dtype=np.float32) for g in grp]
        pairs = [round(float(np.abs(arrs[i] - arrs[j]).mean()), 3) for i in range(len(arrs)) for j in range(i + 1, len(arrs))]
        spread = {}
        for key in ("K2_02", "K2_03", "K2_04"):
            vals = [g[key].get("value") for g in grp if g[key].get("value") is not None]
            spread[key] = round(max(vals) - min(vals), 3) if len(vals) >= 2 else None
        noise.append({"role": role, "zoomTag": ztag, "variant": variant, "explicit": explicit,
                      "runs": [g["run"] for g in grp], "roiBox": box, "pairwiseMeanAbsDeltaRGB": pairs,
                      "maxPairwise": max(pairs) if pairs else None, "metricRepeatSpread": spread})
    comparisons, overlays = [], []
    for role, ztag in sorted({(r["role"], r["zoomTag"]) for r in ok_rows}, key=lambda t: (t[0] != "host", t[1])):
        sel = [r for r in ok_rows if r["role"] == role and r["zoomTag"] == ztag]
        v2 = [r for r in sel if r["variant"] == "face-neck-v2" and r["explicit"]]
        v3 = [r for r in sel if r["variant"] == "head-tilt-v3"]
        ctl_all = [n for n in noise if n["role"] == role and n["explicit"] is False and len(n["runs"]) >= 3]
        ctl = next((n for n in ctl_all if n["zoomTag"] == ztag), ctl_all[0] if ctl_all else None)
        if not v2 or not v3:
            continue
        ov = write_revision_overlay(crops_dir / f"k2-bands-{rev['id']}-{ztag}-{role}-v2-left-v3-right.png",
                                    [{"crop": v2[0]["_crop"], "masks": v2[0]["_masks"]},
                                     {"crop": v3[0]["_crop"], "masks": v3[0]["_masks"]}])
        ov.update({"role": role, "zoomTag": ztag, "v2Frame": v2[0]["frame"], "v3Frame": v3[0]["frame"],
                   "legend": "слева v2, справа v3; верх — кроп без разметки, низ — маски: пурпурный контур — черты "
                             "лица (K2-02, считается после эрозии 1 px), голубой контур — венец (K2-03), жёлтый "
                             "(непрозрачность 0,4 + 0,6 × покрытие, чтобы был виден и просвет уже пикселя) — "
                             "сквозной просвет у стыка (K2-04)"})
        overlays.append(ov)
        box = v2[0]["K2_01_crop"]["box"]
        cross = []
        for r2 in v2:
            for r3 in v3:
                i2 = np.asarray(Image.open(REPO / r2["frame"]).convert("RGB").crop(box), dtype=np.float32)
                i3 = np.asarray(Image.open(REPO / r3["frame"]).convert("RGB").crop(box), dtype=np.float32)
                cross.append(round(float(np.abs(i2 - i3).mean()), 3))
        thr_noise = round(2 * ctl["maxPairwise"], 3) if ctl and ctl["maxPairwise"] is not None else None
        comp = {"role": role, "zoomTag": ztag, "zoom": sel[0]["zoom"], "v2Runs": [r["run"] for r in v2],
                "v3Runs": [r["run"] for r in v3], "overlay": ov["file"], "roiBox": box,
                "noise": {"controlRuns": ctl["runs"] if ctl else None, "controlZoomTag": ctl["zoomTag"] if ctl else None,
                          "maxPairwise": ctl["maxPairwise"] if ctl else None, "threshold2xNoise": thr_noise,
                          "note": "E2: 3 повтора без флага варианта той же роли клиента; для зума без своих повторов "
                                  "берётся шум контрольной группы этой роли (как в T1.1)"},
                "v2VsV3MeanAbsDeltaRGB": cross,
                "v2VsV3AboveNoiseThreshold": (min(cross) > thr_noise) if (cross and thr_noise) else None,
                "registrationOk": {"v2": [r["registration"].get("ok") for r in v2],
                                   "v3": [r["registration"].get("ok") for r in v3]}}
        for key, gate_key, better in (("K2_02", "faceMaskOnFace", ">="), ("K2_03", "crownMaskOnCrown", ">="),
                                      ("K2_04", "gapMaskOnNeckline", "<=")):
            m2 = _mean([r[key].get("value") for r in v2])
            m3 = _mean([r[key].get("value") for r in v3])
            small = any(r[key].get("value") is None for r in v2 + v3)
            counted, why = placement_verdict(review, ov, gate_key)
            entry = {"v2": m2, "v3": m3, "comparator": f"v3 {better} v2",
                     "controlRepeatSpread": ctl.get("metricRepeatSpread", {}).get(key)
                     if (ctl and ctl["zoomTag"] == ztag) else None}
            if small:
                entry.update({"status": REV_SMALL, "counted": False, "v3VsV2Holds": None})
            elif not counted:
                entry.update({"status": why, "counted": False, "v3VsV2Holds": None,
                              "v3VsV2Formal": (m3 >= m2) if better == ">=" else (m3 <= m2)})
            else:
                entry.update({"status": REV_MEASURED, "counted": True, "placement": why,
                              "v3VsV2Holds": (m3 >= m2) if better == ">=" else (m3 <= m2)})
            spread = entry["controlRepeatSpread"]
            if m2 is not None and m3 is not None and spread is not None:
                entry["differenceWithinControlRepeatSpread"] = abs(m3 - m2) <= spread
            comp[key] = entry
        comparisons.append(comp)
    # per (variant, zoom, role) reprojected label maps for inspection
    mask_files = []
    seen = set()
    colours = {CLASS_ID[n]: c for n, c in ID_CLASSES}
    colours[GAP_ID] = (255, 128, 0)
    for r in ok_rows:
        key = (r["maskSource"]["tag"], r["zoomTag"], r["role"])
        if key in seen:
            continue
        seen.add(key)
        m = r["_masks"]
        vis = np.full(m["alpha"].shape + (3,), 128, dtype=np.uint8)
        vis[m["alpha"]] = (60, 60, 60)
        vis[m["crown"]] = colours[CLASS_ID["crown"]]
        vis[m["face"]] = colours[CLASS_ID["features"]]
        vis[m["gap"]] = colours[GAP_ID]
        path = crops_dir / f"k2-masks-{rev['id']}-{key[0]}-{key[1]}-{key[2]}.png"
        crops_dir.mkdir(parents=True, exist_ok=True)
        Image.fromarray(vis).save(path)
        mask_files.append({"tag": key[0], "zoomTag": key[1], "role": key[2], "file": rel(path), "sha256": sha256_file(path),
                           "legend": "серый — фон, тёмно-серый — фигура, красный — черты лица, зелёный — венец, "
                                     "оранжевый — сквозной просвет (покрытие ≥ 0,5, до эрозии)"})
    public_rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    summary = []
    for c in comparisons:
        for key, name in (("K2_02", "K2-02 лицо"), ("K2_03", "K2-03 венец"), ("K2_04", "K2-04 просвет")):
            e = c[key]
            verdict = ("выполнено" if e["v3VsV2Holds"] else "не выполнено") if e.get("counted") else e["status"]
            extra = ""
            if e.get("differenceWithinControlRepeatSpread") is not None:
                extra = (", разница в пределах разброса контрольных повторов" if e["differenceWithinControlRepeatSpread"]
                         else ", разница больше разброса контрольных повторов")
            summary.append(f"{c['zoomTag']} {c['role']}: {name}: v2 {e['v2']} -> v3 {e['v3']} ({e['comparator']}): "
                           f"{verdict}{extra}")
    counted_any = any(c[k].get("counted") for c in comparisons for k in ("K2_02", "K2_03", "K2_04"))
    doc = {"schema": "unmatched.art004-k2-metrics-revision/1",
           "thresholdSet": rev["id"], "thresholdSetStatus": rev.get("status"),
           "thresholds": f"{rel(Path(a.thresholds)) if getattr(a, 'thresholds', None) else rel(THRESHOLDS_JSON)} "
                         f"revisions[id={rev['id']}]",
           "status": ("измерено по ревизии (ретроспективно на кадрах T1.1; E3: ревизия зарегистрирована после этих "
                      "прогонов и не является их гейтом)" if counted_any else REV_PENDING),
           "frames": {"total": len(rows), "withMasks": len(ok_rows), "roles": roles},
           "maskSources": {m: {k: v for k, v in s.items() if k not in ("label", "depthFull")} for m, s in cache.items()},
           "params": p, "placementReview": {k: v for k, v in review.items() if k != "entries"} or None,
           "summary": summary,
           "overlays": overlays, "maskMaps": mask_files, "comparisons": comparisons, "repeatNoise": noise,
           "rows": public_rows,
           "caveat": "Кадры packaged-live с HUD, подписями и boardState. Маски — геометрия Blender (покой, без анимации) "
                     "той же сетки, репроецированная через камеру из трассы; K2-04 — геометрическая величина при камере "
                     "кадра, живые пиксели для неё только диагностика. Это измерение, не художественная приёмка лица "
                     "(открыта до T4.1/T6)."}
    write_json(out_path, doc)
    print(json.dumps([{"frame": r.get("frame"), "zoom": r.get("zoomTag"), "err": r.get("error"),
                       "K2_02": _dig(r, ("K2_02", "value")), "K2_03": _dig(r, ("K2_03", "value")),
                       "K2_04": _dig(r, ("K2_04", "value")), "reg": _dig(r, ("registration", "bestShift"))}
                      for r in public_rows], ensure_ascii=False, indent=1))
    print(json.dumps([{k: c[k] for k in ("role", "zoomTag", "K2_02", "K2_03", "K2_04", "v2VsV3AboveNoiseThreshold")}
                      for c in comparisons], ensure_ascii=False, indent=1))
    return 0 if all("error" not in r for r in rows) else 3
