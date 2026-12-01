"""Team ring readability metrics (rev 2 and 5c-B1 rev 3 tile reference + shape)."""
from __future__ import annotations

import math

from .config import FIGHTER_NAMES, L, RING, wcag
from .rings_shape import (
    band_samples,
    classify_shape,
    classify_shape_v2,
    fighter_scale,
    in_sector,
    rim_bound_uu,
    rim_of,
    ring_bands,
    variant_mask,
    variant_masks,
)
from .shot import Shot


def umg_rects(shot: Shot) -> list:
    b = shot.block
    rects = [w.get("bbox") for w in b.widgets if isinstance(w.get("bbox"), tuple)]
    rects += [p["bbox"] for p in (getattr(b, "panels", None) or [])]
    rects += [d["bbox"] for d in (getattr(b, "damage", None) or [])]
    for t in (b.plate, b.icon):
        v = getattr(t, "value", None) if t is not None else None
        if isinstance(v, dict) and v.get("bbox"):
            rects.append(v["bbox"])
    return rects


def ring_tile_reference_rev3(shot: Shot, fid: str, calib: dict, cells: list[dict] | None, pde: float = 15.0,
                             rim: dict | None = None, min_px: int = 10) -> dict:
    """Ring keyline against the tile, reference rev 3 (5c-B1). Same annulus as rev 2 (r 30*FS..36 uu, |theta| <= 135,
    outside the glyph-slot squares +-32 +- 14 uu - the zone marks are excluded by GEOMETRY)."""
    np = shot.np
    f = shot.fighters[fid]
    info = shot.rings.get(fid) or {}
    look = info.get("look", "P1")
    fs = fighter_scale(fid)
    z = f.world[2] + RING.RING_SPEC["zMax"]
    bands = ring_bands(look)
    fill_m = shot.mask_of(shot.pixels(band_samples(look, bands["fill"][0], bands["fill"][1], fs, f.world, z)))
    key_band = shot.mask_of(shot.pixels(band_samples(look, bands["keylineIn"][0], bands["keylineIn"][1], fs, f.world, z)) |
                            shot.pixels(band_samples(look, bands["keylineOut"][0], bands["keylineOut"][1], fs, f.world, z)))
    key_mask = shot.de_to(calib["mark.keyline"]["screen"]) <= pde
    key_core = key_band & ~fill_m & key_mask
    tile_pts = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        dx, dy = math.cos(t), math.sin(t)
        if not in_sector(dx, dy):
            continue
        for rr in np.linspace(30.0 * fs, 36.0, 13):
            x, y = rr * dx, rr * dy
            if any(abs(x - gx) <= 14 and abs(y - gy) <= 14 for gx in (-32, 32) for gy in (-32, 32)):
                continue
            tile_pts.append((f.world[0] + x, f.world[1] + y, f.world[2]))
    tile = shot.mask_of(shot.pixels(tile_pts)) & ~key_mask
    for k in ("team.p1.fill", "team.p2.fill"):
        tile &= ~(shot.de_to(calib[k]["screen"]) <= pde)
    own = next((c for c in (cells or []) if (c["x"], c["y"]) == tuple(f.cell)), None)
    for zk in (own or {}).get("zones", []):
        if "zone." + zk in calib:
            tile &= ~(shot.de_to(calib["zone." + zk]["screen"]) <= pde)
    rects = umg_rects(shot) + [v["bbox"] for k, v in (shot.block.figures or {}).items() if k != fid and v.get("bbox")]
    for r in rects:
        x0, y0, x1, y1 = [int(round(v)) for v in r]
        tile[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = False
    rim = rim_of(look, calib, rim)
    rim_m = None
    if rim:
        pix = set()
        for r0, r1 in rim["bands"]:
            pix |= shot.pixels(band_samples(look, r0, r1, fs, f.world, z))
        rim_m = shot.mask_of(pix) & (shot.de_to(rim["screen"]) <= pde)
    n_key = int(key_core.sum())
    n_rim = int(rim_m.sum()) if rim_m is not None else None
    out = {"tilePx": int(tile.sum()), "keylinePx": n_key, "rimPx": n_rim, "minPx": min_px,
           "method": "ring tile reference rev 3 (5c-B1)"}
    for vn in ("color", "gray", "deuteranopia"):
        lk, lt = shot.med_lum(key_core, vn), shot.med_lum(tile, vn)
        rec = {"keylineRelLum": lk, "tileRelLum": lt,
               "keylineVsTile": round(wcag(lk, lt), 3) if lk is not None and lt is not None else None}
        cand = [rec["keylineVsTile"]] if n_key >= min_px and rec["keylineVsTile"] is not None else []
        if rim_m is not None:
            lr = shot.med_lum(rim_m, vn)
            rec["rimRelLum"] = lr
            rec["rimVsTile"] = round(wcag(lr, lt), 3) if lr is not None and lt is not None else None
            if n_rim >= min_px and rec["rimVsTile"] is not None:
                cand.append(rec["rimVsTile"])
        rec["edgeVsTile"] = max(cand) if cand else None
        out[vn] = rec
    return out


def rings_rev3(shot: Shot, calib: dict, cells: list[dict] | None, pde: float = 15.0, min_tile_px: int = 50,
               min_wcag: float = 3.0, rim: dict | None = None) -> dict:
    """5c-B1 proposal: per shown ring the shape (classify_shape_v2 in color / gray / deuteranopia) and the edge against
    the tile (reference rev 3). Not a registered gate until the 5c-B thresholds file registers it before the shots."""
    rows = []
    for fid, f in sorted(shot.fighters.items()):
        info = shot.rings.get(fid)
        if not info or not info["shown"]:
            continue
        look = info["look"]
        fs = fighter_scale(fid)
        z = f.world[2] + RING.RING_SPEC["zMax"]
        masks = variant_masks(shot, look, calib, pde)
        rim_l = rim_of(look, calib, rim)
        rims = variant_mask(shot, rim_l["screen"], pde) if rim_l else {}
        shapes = {vn: classify_shape_v2(shot, fid, tm, km, fs, z, rim_mask=rims.get(vn),
                                        rim_bound_uu=rim_bound_uu(look) if rims else None)
                  for vn, (tm, km) in masks.items()}
        want = "circle" if look == "P1" else "hexagon"
        ref = ring_tile_reference_rev3(shot, fid, calib, cells, pde, rim)
        edge_ok = ref["tilePx"] >= min_tile_px and all(
            ref[vn]["edgeVsTile"] is not None and ref[vn]["edgeVsTile"] >= min_wcag for vn in ("color", "gray", "deuteranopia"))
        rows.append({"fighter": fid, "name": FIGHTER_NAMES.get(fid, fid), "look": look, "scale": fs,
                     "expectedShape": want, "shape": {vn: s["shape"] for vn, s in shapes.items()},
                     "shapeDetail": {vn: {k: s.get(k) for k in ("filled", "circleRms", "hexRms", "hexOverCircle",
                                                                 "hexTheta0Deg", "cornerGaps", "otherGaps", "meanR")}
                                     for vn, s in shapes.items()},
                     "shapePass": {vn: s["shape"] == want for vn, s in shapes.items()},
                     "shapePassAllVariants": all(s["shape"] == want for s in shapes.values()),
                     "tileReference": ref, "edgeVsTilePass": bool(edge_ok)})
    return {"frame": L.rel(shot.png), "fighters": rows}


def rings_rev2(shot: Shot, th: dict, calib: dict, cells: list[dict] | None = None) -> dict:
    np = shot.np
    rt = th["rings"]
    pde = th["calibration"]["pixelDeltaE"]
    fill_bytes = {"P1": calib["team.p1.fill"]["screen"], "P2": calib["team.p2.fill"]["screen"]}
    key_bytes = calib["mark.keyline"]["screen"]
    team_masks = {s: shot.de_to(b) <= pde for s, b in fill_bytes.items()}
    key_mask = shot.de_to(key_bytes) <= pde
    # any zone/keyline colour (for the tile reference)
    marks = np.zeros((shot.h, shot.w), dtype=bool)
    for k, v in calib.items():
        if k.startswith("zone.") or k.startswith("mark."):
            marks |= shot.de_to(v["screen"]) <= 15.0
    rows = []
    for fid, f in sorted(shot.fighters.items()):
        info = shot.rings.get(fid)
        if not info or not info["shown"]:
            rows.append({"fighter": fid, "name": FIGHTER_NAMES.get(fid, fid), "ring": "not shown (trace)"})
            continue
        look = info["look"]
        fs = fighter_scale(fid)
        z = f.world[2] + RING.RING_SPEC["zMax"]
        bands = ring_bands(look)
        fill_pix = shot.pixels(band_samples(look, bands["fill"][0], bands["fill"][1], fs, f.world, z))
        key_pix = shot.pixels(band_samples(look, bands["keylineIn"][0], bands["keylineIn"][1], fs, f.world, z)) | \
            shot.pixels(band_samples(look, bands["keylineOut"][0], bands["keylineOut"][1], fs, f.world, z))
        fill_m = shot.mask_of(fill_pix)
        key_m = shot.mask_of(key_pix) & ~fill_m
        team = team_masks[look]
        n_zone = int(fill_m.sum())
        n_team = int((fill_m & team).sum())
        frac = n_team / n_zone if n_zone else 0.0
        need = rt["minFraction"]["hero" if fid.endswith("-hero") else "sidekick"]
        # tile reference: r 30*FS..36 in the sector, outside the glyph slot squares, not a mark colour
        tile_pts = []
        for i in range(720):
            t = 2 * math.pi * i / 720
            dx, dy = math.cos(t), math.sin(t)
            if not in_sector(dx, dy):
                continue
            for rr in np.linspace(30.0 * fs, 36.0, 13):
                x, y = rr * dx, rr * dy
                if any(abs(x - gx) <= 14 and abs(y - gy) <= 14 for gx in (-32, 32) for gy in (-32, 32)):
                    continue
                tile_pts.append((f.world[0] + x, f.world[1] + y, f.world[2]))
        tile_m = shot.mask_of(shot.pixels(tile_pts)) & ~marks & ~key_mask
        for tm in team_masks.values():
            tile_m &= ~tm
        # DIAGNOSTIC (after the shoot, NOT a gate): drops only keyline, team fills, and THIS cell's zones.
        diag = None
        if cells is not None:
            own = next((c for c in cells if (c["x"], c["y"]) == tuple(f.cell)), None)
            dm = shot.mask_of(shot.pixels(tile_pts)) & ~key_mask
            for tm in team_masks.values():
                dm &= ~tm
            for zk in (own or {}).get("zones", []):
                if "zone." + zk in calib:
                    dm &= ~(shot.de_to(calib["zone." + zk]["screen"]) <= 15.0)
            diag = {"tilePx": int(dm.sum()), "status": "диагностика после съёмки, не гейт"}
            for vn in ("color", "gray", "deuteranopia"):
                lk_, lt_ = shot.med_lum(key_m & key_mask, vn), shot.med_lum(dm, vn)
                diag[vn] = round(wcag(lk_, lt_), 3) if lk_ is not None and lt_ is not None else None
        fill_core = fill_m & team
        key_core = key_m & key_mask
        variants = {}
        for vn in ("color", "gray", "deuteranopia"):
            lf, lk, lt = shot.med_lum(fill_core, vn), shot.med_lum(key_core, vn), shot.med_lum(tile_m, vn)
            variants[vn] = {"fillVsKeyline": round(wcag(lf, lk), 3) if lf is not None and lk is not None else None,
                            "keylineVsTile": round(wcag(lk, lt), 3) if lk is not None and lt is not None else None,
                            "fillRelLum": lf, "keylineRelLum": lk, "tileRelLum": lt}
        shape = classify_shape(shot, fid, team, fs, z)
        want_shape = "circle" if look == "P1" else "hexagon"
        kv_min = rt["keylineVsTile"]["minWcag"]
        fk_min = rt["fillVsKeyline"]["minWcag"]
        rows.append({
            "fighter": fid, "name": FIGHTER_NAMES.get(fid, fid), "cell": list(f.cell), "team": info["team"],
            "look": look, "mode": info["mode"], "scale": fs, "zonePx": n_zone, "teamPx": n_team,
            "fraction": round(frac, 4), "minFraction": need, "fractionPass": bool(frac >= need),
            "keylinePx": int(key_core.sum()), "tilePx": int(tile_m.sum()),
            "fillMedianRgb": shot.med_rgb(fill_core), "fillMedianGrayY": (float(np.median(shot.luma_gray[fill_core]))
                                                                          if fill_core.any() else None),
            "fillMedianLab": ([round(float(x), 2) for x in np.median(shot.lab[fill_core].reshape(-1, 3), axis=0)]
                              if fill_core.any() else None),
            "variants": variants,
            "keylineVsTilePass": all(v["keylineVsTile"] is not None and v["keylineVsTile"] >= kv_min
                                     for v in variants.values()) and int(key_core.sum()) >= 10,
            "fillVsKeylinePass": all(v["fillVsKeyline"] is not None and v["fillVsKeyline"] >= fk_min
                                     for v in variants.values()),
            "shape": shape, "expectedShape": want_shape, "shapePass": shape["shape"] == want_shape,
            "keylineVsTileDiag": diag})
    return {"frame": L.rel(shot.png), "trace": L.rel(shot.trace_path), "projection": shot.proj.to_dict().get("ok"),
            "fighters": rows}


def diag_range(rings: dict) -> list | None:
    vals = [v for tag in rings for r in rings[tag]["fighters"] if "fraction" in r and r.get("keylineVsTileDiag")
            for vn, v in r["keylineVsTileDiag"].items() if vn in ("color", "gray", "deuteranopia") and v is not None]
    return [min(vals), max(vals)] if vals else None
