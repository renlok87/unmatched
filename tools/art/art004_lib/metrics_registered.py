"""Registered (T1.1) K2 crop metrics command for ART-004 live K2."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .config import (
    BAND_STATUS_INVALID,
    DARK_DILATE,
    DARK_LUMA,
    FALLBACK_BAND_AUDIT,
    OBSERVED_HEAD_ZONE_Z,
    PROPOSED_THRESHOLD_REVISION,
    REPO,
    THRESHOLD_SET_REGISTERED,
    _dig,
    _zoom_tag,
    load_json,
    rel,
    sha256_file,
    write_json,
)
from .metrics_revision import cmd_metrics_revision


def cmd_metrics(a) -> int:
    if getattr(a, "threshold_set", THRESHOLD_SET_REGISTERED) != THRESHOLD_SET_REGISTERED:
        return cmd_metrics_revision(a)
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy import ndimage

    def luma(img):
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2], arr

    rows = []
    # Derived crops live outside the run dirs (they are not packaged-live frames themselves).
    crop_dir = Path(a.out).resolve().parent / "k2-crops"
    for d in a.run_dirs:
        rd = Path(d).resolve()
        png = rd / "phase2-board-host-1920x1080.png"
        timing = load_json(rd / "timing.json")
        status = load_json(rd / "art-preview-status.json")
        host = timing["host"]
        tr = (rd / "phase2-client-host.trace.log").read_text(encoding="utf-8-sig", errors="replace")
        m = re.search(r"ARTPREVIEW selection ownHero=1 selected=1 .* fighterId=(\S+)", tr)
        sel = m.group(1) if m else None
        head = next((h for h in host.get("shotHeads", []) if h.get("fighter") == sel), None)
        if not head:
            rows.append({"run": rel(rd), "error": "no SHOT head line for the selected hero"})
            continue
        cx, cy = [float(v) for v in head["screen"].strip("()").split(",")]
        head_px = float(head["headPx"])
        side = max(96, int(round(3 * head_px)))
        x0, y0 = int(round(cx - side / 2)), int(round(cy - side / 2))
        img = Image.open(png)
        crop = img.crop((x0, y0, x0 + side, y0 + side))
        crop_dir.mkdir(parents=True, exist_ok=True)
        crop_path = crop_dir / f"k2crop-{rd.parent.parent.name}-{rd.parent.name}-{rd.name}-host.png"
        crop.save(crop_path)
        L, rgb = luma(crop)
        gx = ndimage.sobel(L, axis=1)
        gy = ndimage.sobel(L, axis=0)
        mag = np.hypot(gx, gy)
        # Screen scale along world Z at the head: the trace projects Head+-6 uu -> headPx.
        spu = head_px / 12.0
        hy = cy - y0  # Head socket row inside the crop

        def rect(z_lo, z_hi, half_w):
            r0 = max(0, int(round(hy - z_hi * spu)))
            r1 = min(side, max(r0 + 1, int(round(hy - z_lo * spu))))
            c0 = max(0, int(round(side / 2 - half_w)))
            c1 = min(side, max(c0 + 1, int(round(side / 2 + half_w))))
            return (slice(r0, r1), slice(c0, c1)), [c0, r0, c1, r1]

        # Registered fallback bands (FALLBACK_BAND_AUDIT: on screen they miss the face and the crown).
        lit, lit_box = rect(2.0, 6.0, side / 6.0)        # literal "upper third of Head +- 6 uu"
        face, face_box = rect(2.0, 9.0, side / 6.0)      # K2-02 band, middle third of the crop width
        crown, crown_box = rect(10.0, 18.0, 0.3 * side)  # K2-03 band, 60 % of the crop width
        zone, zone_box = rect(OBSERVED_HEAD_ZONE_Z[0], OBSERVED_HEAD_ZONE_Z[1], side / 6.0)
        k202 = float(mag[face].mean()) if mag[face].size else None
        k202_lit = float(mag[lit].mean()) if mag[lit].size else None
        # Dark-pixel diagnostics of the K2-02 band (verify rule: luma < 25, two 4-neighbour dilations).
        fb, fm = L[face], mag[face]
        dark = fb < DARK_LUMA
        darkd = ndimage.binary_dilation(dark, iterations=DARK_DILATE) if dark.any() else dark
        dark_diag = {"lumaBelow": DARK_LUMA, "dilateIterations": DARK_DILATE, "darkPx": int(dark.sum()),
                     "bandPx": int(fb.size),
                     "sobelShareNearDark": round(float(fm[darkd].sum() / fm.sum()), 3) if fm.sum() else None,
                     "energyWithoutDarkNeighbourhood": round(float(fm[~darkd].mean()), 3) if (~darkd).any() else None}
        band = L[crown]
        segs = None
        comps = []
        if band.size:
            thr = band.mean()
            lab, n = ndimage.label(np.abs(band - thr) > 12)
            sizes = ndimage.sum(np.ones_like(band), lab, range(1, n + 1)) if n else []
            keep = [i + 1 for i, sz in enumerate(sizes) if sz >= 6]
            segs = len(keep)
            crgb = rgb[crown]
            for i in keep:
                ys, xs = np.where(lab == i)
                comps.append({"px": int(len(ys)),
                              "bboxInCrop": [int(xs.min()) + crown_box[0], int(ys.min()) + crown_box[1],
                                             int(xs.max()) + crown_box[0] + 1, int(ys.max()) + crown_box[1] + 1],
                              "vsBandMean": "brighter" if float(band[lab == i].mean()) > thr else "darker",
                              "meanRGB": [int(round(float(x))) for x in crgb[lab == i].mean(axis=0)]})
            comps.sort(key=lambda c: -c["px"])
        variant = status.get("medusaVariant")
        rows.append({
            "run": rel(rd), "variant": variant, "explicit": status.get("medusaVariantExplicit"),
            "zoom": status.get("hostFocusZoom"), "selectedFighter": sel, "mesh": head.get("mesh"),
            "headSocketWorld": head.get("world"),
            "K2_01_crop": {"center": [cx, cy], "headPx": head_px, "side": side, "box": [x0, y0, x0 + side, y0 + side],
                           "pxPerUuZ": round(spu, 3), "file": rel(crop_path), "sha256": sha256_file(crop_path),
                           "note": "центр — проекция сокета Head у основания шеи, поэтому кроп центрирован на груди"},
            "K2_02": {"status": BAND_STATUS_INVALID,
                      "formalValueRegisteredBand": round(k202, 3) if k202 is not None else None,
                      "formalValueLiteralUpperThirdHeadSpan": round(k202_lit, 3) if k202_lit is not None else None,
                      "bandZ": "Head+2..Head+9 uu", "bandBoxInCrop": face_box,
                      "literalBandZ": "Head+2..Head+6 uu", "literalBandBoxInCrop": lit_box,
                      "method": "mean Sobel magnitude of display luma in the band; fallback without Blender ID-mask "
                                "reprojection, middle third of the crop width",
                      "bandCovers": FALLBACK_BAND_AUDIT["K2_02"]["bandCovers"].get(variant),
                      "darkPixelDiagnostics": dark_diag},
            "K2_03": {"status": BAND_STATUS_INVALID,
                      "formalValueRegisteredBand": segs,
                      "bandZ": "Head+10..Head+18 uu", "bandBoxInCrop": crown_box,
                      "rule": "connected components (4-neighbour) of |luma - band mean| > 12 with >= 6 px, 60 % of "
                              "the crop width",
                      "bandCovers": FALLBACK_BAND_AUDIT["K2_03"]["bandCovers"].get(variant),
                      "formalComponents": comps},
            "K2_04": {"status": "не измерено", "neckSeeThroughPx": None,
                      "note": "в packaged-кадре нет маски сегментации; репроекция ID-маски Blender не выполнялась"},
            "diagnostics": {
                "note": "не зарегистрированная метрика, без pass/fail (E3)",
                "observedHeadZone": {"bandZ": f"Head+{OBSERVED_HEAD_ZONE_Z[0]:g}..Head+{OBSERVED_HEAD_ZONE_Z[1]:g} uu "
                                              "(screen projection), middle third of the crop width",
                                     "boxInCrop": zone_box,
                                     "sobelEnergy": round(float(mag[zone].mean()), 3) if mag[zone].size else None}},
            "cropMeanRGB": [round(float(x), 2) for x in rgb.reshape(-1, 3).mean(axis=0)]})
    # K2-05 / E2: repeat noise = max pairwise mean |dRGB| of the same configuration in a fixed ROI (the crop box
    # of the first run of that configuration)
    groups: dict = {}
    for r in rows:
        if "error" in r:
            continue
        groups.setdefault((r["variant"], r["explicit"], r["zoom"]), []).append(r)
    noise = []
    for key, grp in groups.items():
        box = grp[0]["K2_01_crop"]["box"]
        arrs = [np.asarray(Image.open(REPO / g["run"] / "phase2-board-host-1920x1080.png").convert("RGB").crop(box),
                           dtype=np.float32) for g in grp]
        pairs = []
        for i in range(len(arrs)):
            for j in range(i + 1, len(arrs)):
                pairs.append(round(float(np.abs(arrs[i] - arrs[j]).mean()), 3))
        noise.append({"variant": key[0], "explicit": key[1], "zoom": key[2], "runs": [g["run"] for g in grp],
                      "roiBox": box, "pairwiseMeanAbsDeltaRGB": pairs, "maxPairwise": max(pairs) if pairs else None})
    # E2 noise from the 3-repeat control group (no variant flag), threshold = 2 x noise
    ctl = next((n for n in noise if n["explicit"] is False and len(n["runs"]) >= 3), None)
    noise_level = ctl["maxPairwise"] if ctl else None
    threshold = round(2 * noise_level, 3) if noise_level is not None else None
    for n in noise:
        n["K2_05_pass"] = (n["maxPairwise"] is not None and threshold is not None and n["maxPairwise"] <= threshold)
    comparisons = []
    overlays = []

    def mean(xs):
        xs = [x for x in xs if x is not None]
        return round(sum(xs) / len(xs), 3) if xs else None

    for z in sorted({r["zoom"] for r in rows if "error" not in r}):
        v2 = [r for r in rows if "error" not in r and r["zoom"] == z and r["variant"] == "face-neck-v2" and r["explicit"]]
        v3 = [r for r in rows if "error" not in r and r["zoom"] == z and r["variant"] == "head-tilt-v3"]
        if not v2 or not v3:
            continue
        box = v2[0]["K2_01_crop"]["box"]
        cross = []
        for a2 in v2:
            for a3 in v3:
                i2 = np.asarray(Image.open(REPO / a2["run"] / "phase2-board-host-1920x1080.png").convert("RGB").crop(box), dtype=np.float32)
                i3 = np.asarray(Image.open(REPO / a3["run"] / "phase2-board-host-1920x1080.png").convert("RGB").crop(box), dtype=np.float32)
                cross.append(round(float(np.abs(i2 - i3).mean()), 3))

        def col(rs, *path):
            return mean([_dig(r, path) for r in rs])

        comparisons.append({
            "zoom": z, "roiBox": box, "v2Runs": [r["run"] for r in v2], "v3Runs": [r["run"] for r in v3],
            "v2VsV3MeanAbsDeltaRGB": cross,
            "v2VsV3AboveNoiseThreshold": (min(cross) > threshold) if (cross and threshold) else None,
            "K2_02": {"status": BAND_STATUS_INVALID, "v3AtLeastV2": None,
                      "formal": {"v2": col(v2, "K2_02", "formalValueRegisteredBand"),
                                 "v3": col(v3, "K2_02", "formalValueRegisteredBand"),
                                 "literal": {"v2": col(v2, "K2_02", "formalValueLiteralUpperThirdHeadSpan"),
                                             "v3": col(v3, "K2_02", "formalValueLiteralUpperThirdHeadSpan")}},
                      "darkPx": {"v2": col(v2, "K2_02", "darkPixelDiagnostics", "darkPx"),
                                 "v3": col(v3, "K2_02", "darkPixelDiagnostics", "darkPx")},
                      "sobelShareNearDark": {"v2": col(v2, "K2_02", "darkPixelDiagnostics", "sobelShareNearDark"),
                                             "v3": col(v3, "K2_02", "darkPixelDiagnostics", "sobelShareNearDark")},
                      "withoutDarkNeighbourhood": {
                          "v2": col(v2, "K2_02", "darkPixelDiagnostics", "energyWithoutDarkNeighbourhood"),
                          "v3": col(v3, "K2_02", "darkPixelDiagnostics", "energyWithoutDarkNeighbourhood")},
                      "reason": FALLBACK_BAND_AUDIT["K2_02"]["reason"]},
            "K2_03": {"status": BAND_STATUS_INVALID, "v3AtLeastV2": None,
                      "formal": {"v2": col(v2, "K2_03", "formalValueRegisteredBand"),
                                 "v3": col(v3, "K2_03", "formalValueRegisteredBand")},
                      "reason": FALLBACK_BAND_AUDIT["K2_03"]["reason"]},
            "K2_04": "не измерено",
            "diagnostics": {"note": "не зарегистрированная метрика, без pass/fail (E3). В этой зоне у v2 лежит венец с "
                                    "резкими краями, у v3 — лицо: энергия градиента не отличает черты лица от края "
                                    "венца, поэтому число не подтверждает и не опровергает читаемость лица",
                            "observedHeadZoneSobelEnergy": {
                                "v2": col(v2, "diagnostics", "observedHeadZone", "sobelEnergy"),
                                "v3": col(v3, "diagnostics", "observedHeadZone", "sobelEnergy")}}})
        # Band overlay: v2 (left) and v3 (right), nearest-neighbour upscale; magenta = K2-02 band,
        # cyan = K2-03 band. A reviewer checks here whether a band lies on the face / crown.
        scale = max(1, int(round(680 / v2[0]["K2_01_crop"]["side"])))
        tiles = []
        for r in (v2[0], v3[0]):
            im = Image.open(REPO / r["run"] / "phase2-board-host-1920x1080.png").convert("RGB").crop(tuple(r["K2_01_crop"]["box"]))
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            dr = ImageDraw.Draw(im)
            for bx, colr in ((r["K2_02"]["bandBoxInCrop"], (255, 0, 255)), (r["K2_03"]["bandBoxInCrop"], (0, 255, 255))):
                dr.rectangle([bx[0] * scale, bx[1] * scale, bx[2] * scale - 1, bx[3] * scale - 1], outline=colr, width=2)
            tiles.append(im)
        gap = 8
        sheet = Image.new("RGB", (tiles[0].width + gap + tiles[1].width, max(t.height for t in tiles)), (255, 255, 255))
        sheet.paste(tiles[0], (0, 0))
        sheet.paste(tiles[1], (tiles[0].width + gap, 0))
        crop_dir.mkdir(parents=True, exist_ok=True)
        ov_path = crop_dir / f"k2-bands-{_zoom_tag(z)}-v2-left-v3-right.png"
        sheet.save(ov_path)
        overlays.append({"zoom": z, "file": rel(ov_path), "sha256": sha256_file(ov_path), "scale": scale,
                         "v2Run": v2[0]["run"], "v3Run": v3[0]["run"],
                         "legend": "слева v2, справа v3; пурпурная рамка — полоса K2-02, голубая — полоса K2-03"})
    doc = {"schema": "unmatched.art004-k2-metrics/2",
           "status": "измерено: K2-01, K2-05 и разница v2<->v3 над шумом (K2-07 — artcheck в каталогах прогонов); "
                     "K2-02 и K2-03 — не измерено (невалидно): зарегистрированные полосы не попадают на лицо и "
                     "венец; K2-04 — не измерено",
           "supersedes": "unmatched.art004-k2-metrics/1 того же дня: в ней K2-02/K2-03 ошибочно записаны как "
                         "v3AtLeastV2=true (ложный PASS); формальные числа не изменились",
           "thresholds": "docs/art-pipeline/evidence/s3-baseline-2026-09-28/thresholds.json (E1_k2_live, E2_repeat_noise)",
           "noise": {"group": ctl["runs"] if ctl else None, "noiseMeanAbsDeltaRGB": noise_level,
                     "threshold2xNoise": threshold,
                     "rule": "E2: 3 repeats of one configuration, noise = max pairwise mean |dRGB| in the fixed ROI"},
           "bandAudit": FALLBACK_BAND_AUDIT, "bandOverlays": overlays,
           "proposedThresholdRevision": PROPOSED_THRESHOLD_REVISION,
           "visualObservation": "наблюдение исполнителя, не метрика и не подтверждение через K2-02/K2-03: при 5x у v3 "
                                "лицо открыто, у v2 венец закрывает глаза; у v3 по вырезу хитона тёмная V-полоса (P1). "
                                "При 1,6x черт лица не различить ни у одного варианта",
           "rows": rows, "repeatNoise": noise, "comparisons": comparisons,
           "caveat": "Metrics are computed on packaged-live frames with HUD, labels and boardState. They are "
                     "measurements, not an artistic acceptance of the face (open until T4.1/T6)."}
    write_json(Path(a.out).resolve(), doc)
    print(json.dumps([{"run": r.get("run"), "variant": r.get("variant"), "zoom": r.get("zoom"),
                       "K2_02_formal": _dig(r, ("K2_02", "formalValueRegisteredBand")),
                       "K2_03_formal": _dig(r, ("K2_03", "formalValueRegisteredBand"))} for r in rows],
                     ensure_ascii=False, indent=1))
    print(json.dumps(noise, ensure_ascii=False, indent=1))
    print(json.dumps({"noise": doc["noise"], "comparisons": comparisons, "bandOverlays": overlays},
                     ensure_ascii=False, indent=1))
    return 0
