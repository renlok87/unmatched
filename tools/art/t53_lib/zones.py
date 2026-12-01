"""Zone mark slot sampling and rev 2 contrast/multizone metrics."""
from __future__ import annotations

import math

from .config import L, wcag
from .shot import Shot

GLYPH_SLOT = {0: (-32.0, 32.0), 1: (32.0, -32.0), 2: (-32.0, -32.0), 3: (32.0, 32.0)}


def slot_points(cx, cy, i, z=0.4, step=0.5):
    side = i % 4
    pts = []
    u = -46.0
    while u <= 46.0:
        d = 33.0
        while d <= 45.0:
            if side == 0:
                pts.append((cx + u, cy + d, z))
            elif side == 1:
                pts.append((cx - d, cy + u, z))
            elif side == 2:
                pts.append((cx + u, cy - d, z))
            else:
                pts.append((cx + d, cy + u, z))
            d += step
        u += step
    gx, gy = GLYPH_SLOT[side]
    a = -14.0
    while a <= 14.0:
        b = -14.0
        while b <= 14.0:
            pts.append((cx + gx + a, cy + gy + b, z))
            b += step
        a += step
    return pts


def zones_rev2(shot: Shot, cells: list[dict], th: dict, calib: dict) -> dict:
    np = shot.np
    pde = th["calibration"]["pixelDeltaE"]
    zt = th["zones"]
    key_mask = shot.de_to(calib["zone.keyline"]["screen"]) <= pde
    occupied = {tuple(f.cell) for f in shot.fighters.values()}
    excl_pts = []
    for (x, y) in occupied:
        c = shot.board.cell_center(x, y)
        for i in range(360):
            t = 2 * math.pi * i / 360
            for rr in np.linspace(0.0, 31.0, 32):
                excl_pts.append((c[0] + rr * math.cos(t), c[1] + rr * math.sin(t), 0.4))
    excl = shot.mask_of(shot.pixels(excl_pts))
    passable = {(c["x"], c["y"]): c for c in cells if not c["obstacle"]}
    zone_keys = sorted({z for c in cells for z in c["zones"]})
    fill_masks = {k: shot.de_to(calib["zone." + k]["screen"]) <= pde for k in zone_keys}

    def tile_mask(cl):
        pts = []
        for (x, y) in cl:
            c = shot.board.cell_center(x, y)
            a = -18.0
            while a <= 18.0:
                b = -18.0
                while b <= 18.0:
                    pts.append((c[0] + a, c[1] + b, 0.0))
                    b += 1.0
                a += 1.0
        return shot.mask_of(shot.pixels(pts))

    tiles = {}
    for k in zone_keys:
        free = [p for p, c in passable.items() if k in c["zones"] and p not in occupied]
        tiles[k] = tile_mask(free) & ~key_mask
    per_slot = []
    for (x, y), c in sorted(passable.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if not c["zones"]:
            continue
        cc = shot.board.cell_center(x, y)
        for i, k in enumerate(c["zones"]):
            sm = shot.mask_of(shot.pixels(slot_points(cc[0], cc[1], i))) & ~excl
            kmask = sm & key_mask
            fmask = sm & fill_masks[k]
            rec = {"cell": [x, y], "zone": k, "slot": i % 4, "occupied": (x, y) in occupied,
                   "multizone": len(c["zones"]) > 1, "keylinePx": int(kmask.sum()), "fillPx": int(fmask.sum()),
                   "variants": {}}
            ok_all = rec["keylinePx"] >= zt["minKeylinePxPerSlot"]
            for vn in ("color", "gray", "deuteranopia"):
                lk, lf, lt = shot.med_lum(kmask, vn), shot.med_lum(fmask, vn), shot.med_lum(tiles[k], vn)
                kv = round(wcag(lk, lt), 3) if lk is not None and lt is not None else None
                fk = round(wcag(lf, lk), 3) if lf is not None and lk is not None else None
                rec["variants"][vn] = {"keylineVsTile": kv, "fillVsKeyline": fk}
                ok_all &= kv is not None and kv >= zt["keylineVsTile"]["minWcag"]
                ok_all &= fk is not None and fk >= zt["fillVsKeyline"]["minWcag"]
            rec["pass"] = bool(ok_all)
            per_slot.append(rec)
    # per zone aggregate (free cells only) + multizone verdicts
    zones = {}
    for k in zone_keys:
        recs = [r for r in per_slot if r["zone"] == k and not r["occupied"]]
        zones[k] = {"slots": len(recs), "pass": sum(r["pass"] for r in recs),
                    "keylinePxMedian": float(np.median([r["keylinePx"] for r in recs])) if recs else None,
                    "variants": {vn: {m: (round(float(np.median(vals)), 3) if vals else None)
                                      for m, vals in (("keylineVsTile", [r["variants"][vn]["keylineVsTile"] for r in recs
                                                                         if r["variants"][vn]["keylineVsTile"]]),
                                                      ("fillVsKeyline", [r["variants"][vn]["fillVsKeyline"] for r in recs
                                                                         if r["variants"][vn]["fillVsKeyline"]]))}
                                 for vn in ("color", "gray", "deuteranopia")}}
    mz_cells = sorted({tuple(r["cell"]) for r in per_slot if r["multizone"]})
    mz = []
    for cell in mz_cells:
        recs = [r for r in per_slot if tuple(r["cell"]) == cell]
        mz.append({"cell": list(cell), "zones": [r["zone"] for r in recs], "pass": all(r["pass"] for r in recs),
                   "failing": [r["zone"] for r in recs if not r["pass"]]})
    return {"frame": L.rel(shot.png), "zones": zones, "slots": per_slot,
            "multizone": {"cells": len(mz), "pass": sum(m["pass"] for m in mz), "list": mz},
            "method": "t53-thresholds.json zones (rev 2)"}


def zone_pairs_by_shape(cells: list[dict], styles: dict) -> dict:
    out = []
    for c in cells:
        zs = c["zones"]
        for i in range(len(zs)):
            for j in range(i + 1, len(zs)):
                a, b = styles[zs[i]], styles[zs[j]]
                out.append({"cell": [c["x"], c["y"]], "pair": [zs[i], zs[j]],
                            "shapeDiffers": a["stroke"] != b["stroke"] or a["glyph"] != b["glyph"]})
    return {"pairs": len(out), "shapeDiffers": sum(p["shapeDiffers"] for p in out),
            "failing": [p for p in out if not p["shapeDiffers"]]}
