"""Tags, damage numbers, plate binding, icon binding, K3 panels, and chip-vs-ring metrics."""
from __future__ import annotations

import re
from pathlib import Path

from .config import (
    COMBAT_MARKER,
    FIGHTER_NAMES,
    L,
    inter_area,
    point_rect_dist,
    rect_gap,
    threshold_revision,
    wcag,
)
from .shot import Shot

PLATE_LINE = re.compile(r"(?:^|\s)PLATE fighter=(\S+) bbox=\((-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\)(.*)$")


def _bbox(w):
    b = w.get("bbox")
    return tuple(b) if isinstance(b, tuple) and len(b) == 4 else None


def text_contrast(shot: Shot, text_box, bg_box, text_rgb, bg_rgb, text_de=10.0, bg_de=6.0):
    np = shot.np
    tm = np.zeros((shot.h, shot.w), dtype=bool)
    bm = np.zeros((shot.h, shot.w), dtype=bool)
    x0, y0, x1, y1 = (int(round(v)) for v in text_box)
    tm[max(0, y0):y1, max(0, x0):x1] = True
    x0, y0, x1, y1 = (int(round(v)) for v in bg_box)
    bm[max(0, y0):y1, max(0, x0):x1] = True
    core = tm & (shot.de_to(text_rgb) <= text_de)
    bg = bm & (shot.de_to(bg_rgb) <= bg_de)
    out = {"textPx": int(core.sum()), "bgPx": int(bg.sum())}
    for vn in ("color", "gray", "deuteranopia"):
        lt, lb = shot.med_lum(core, vn), shot.med_lum(bg, vn)
        out[vn] = round(wcag(lt, lb), 3) if lt is not None and lb is not None and core.sum() >= 5 else None
    return out


def plate_bound(plate_box, owner: str | None, figs: dict) -> bool | None:
    """ChoosePlateRect / IsRectBoundTo: the plate's rect gap to its owner's figure is strictly smaller than to every
    other figure (None without a plate or an owner figure)."""
    if plate_box is None or owner not in figs:
        return None
    own = rect_gap(plate_box, figs[owner])
    return all(rect_gap(plate_box, r) > own for k, r in figs.items() if k != owner)


def plate_line_before(text: str, frame_name: str, owner: str | None) -> dict | None:
    """The client's own plate placement for `owner` in force when the LAST late section of `frame_name` was written:
    the last standalone `PLATE fighter=<owner> bbox=(..) … bound=0|1` line before it (C++ ChoosePlateRect)."""
    if not text or not owner:
        return None
    idx = text.rfind(f"SHOT late begin file={frame_name} ")
    if idx < 0:
        return None
    for line in reversed(text[:idx].splitlines()):
        m = PLATE_LINE.search(line)
        if m and m.group(1) == owner and "SHOT plate" not in line:
            b = re.search(r"\bbound=(\d)", m.group(6))
            return {"bbox": tuple(float(m.group(i)) for i in range(2, 6)),
                    "bound": None if b is None else b.group(1) == "1"}
    return None


def plate_state(widgets, figs: dict, text: str | None, frame_name: str) -> dict:
    """Plate owner + bound for the mode rule: the painted plate (rect rule on the pixels' bbox), or - when the plate is
    logically visible but not painted yet (it appeared in the capture frame) - the client's PLATE line."""
    plate = next((w for w in widgets if w.get("id") == "plate" and w.get("visible") == "1"), None)
    owner = plate.get("fighter") if plate is not None else None
    box = _bbox(plate) if plate is not None and plate.get("geom") == "painted" else None
    line = plate_line_before(text or "", frame_name, owner) if owner else None
    if box is not None:
        return {"owner": owner, "bbox": list(box), "bound": plate_bound(box, owner, figs), "source": "painted",
                "traceBound": line["bound"] if line else None}
    if line is not None:
        rb = plate_bound(line["bbox"], owner, figs)
        return {"owner": owner, "bbox": list(line["bbox"]), "bound": line["bound"] if line["bound"] is not None else rb,
                "source": "PLATE line (plate not painted in this frame)", "rectBound": rb}
    return {"owner": owner, "bbox": None, "bound": None, "source": None}


def tags_damage(shot: Shot, th: dict, role: str) -> dict:
    np = shot.np
    tg = th["tags"]
    txt, bg = (242, 236, 222), (22, 26, 40)
    figs = {fid: tuple(v["bbox"]) for fid, v in shot.block.figures.items()}
    plate = [_bbox(w) for w in shot.widgets("plate") if w.get("geom") == "painted" and w.get("visible") == "1"]
    icon = shot.block.icon.value["bbox"] if shot.block.icon is not None else None
    panels = [tuple(p["bbox"]) for p in shot.block.panels if p["visible"] and p["geom"] == "painted"]
    dmg = [w for w in shot.widgets("board.damage") if w.get("geom") == "painted"]
    dmg_boxes = [_bbox(w) for w in dmg]
    tags = {}
    for w in shot.block.widgets:
        wid = w.get("id", "")
        if not wid.startswith("board.tag"):
            continue
        tags.setdefault(w.get("fighter"), {})[wid] = w
    plate_owner = next((w.get("fighter") for w in shot.widgets("plate") if w.get("visible") == "1"), None)
    # t53 revision 1 (tags.mode, tags.binding): the plate owner's tag is hidden only while the plate is bound to it;
    # every painted tag's centre is nearer its owner's figure than any other figure
    rev1 = threshold_revision(th, 1)
    p_bound = plate_state(shot.block.widgets, figs, shot.text, shot.png.name)["bound"] if rev1 else None
    rows = []
    for fid, parts in sorted(tags.items()):
        root = parts.get("board.tag") or {}
        box = _bbox(root)
        painted = root.get("geom") == "painted" and root.get("visible") == "1" and box is not None
        rec = {"fighter": fid, "name": FIGHTER_NAMES.get(fid, fid), "mode": root.get("mode"), "painted": painted,
               "bbox": list(box) if box else None, "placement": root.get("placement")}
        fig = shot.block.figures.get(fid, {})
        by_type = "compact" if fig.get("art") == "1" and fig.get("blockout") == "0" else "full"
        if fid == plate_owner:
            expect = "compact" if p_bound is False else "hidden"
            rec["plateBound"] = p_bound
        else:
            expect = by_type
        rec["expectedMode"] = expect
        rec["modePass"] = rec["mode"] == expect
        if not painted:
            # a hidden tag is correct only when the rule says hidden (the plate owner)
            rec["pass"] = rec["mode"] == "hidden" and expect == "hidden"
            rows.append(rec)
            continue
        lines = {}
        for pid in ("board.tag.name", "board.tag.hp"):
            p = parts.get(pid)
            if p and p.get("geom") == "painted" and _bbox(p):
                lines[pid] = {**text_contrast(shot, _bbox(p), box, txt, bg), "font": int(p.get("font", 0))}
        rec["lines"] = lines
        excl = [_bbox(parts[p]) for p in ("board.tag.name", "board.tag.hp", "board.tag.bar", "board.tag.chip")
                if p in parts and _bbox(parts[p])]
        m = np.zeros((shot.h, shot.w), dtype=bool)
        x0, y0, x1, y1 = (int(round(v)) for v in box)
        m[y0:y1, x0:x1] = True
        for e in excl:
            ex0, ey0, ex1, ey1 = (int(round(v)) for v in e)
            m[ey0:ey1, ex0:ex1] = False
        integ = float((shot.de_to(bg)[m] <= 6.0).mean()) if m.any() else None
        rec["backgroundIntegrity"] = round(integ, 4) if integ is not None else None
        others = [_bbox(v["board.tag"]) for k, v in tags.items() if k != fid
                  and v.get("board.tag", {}).get("geom") == "painted" and _bbox(v.get("board.tag", {}))]
        rec["overlaps"] = {"tag": sum(inter_area(box, o) for o in others),
                           "icon": inter_area(box, icon) if icon else 0.0,
                           "plate": sum(inter_area(box, p) for p in plate if p),
                           "damage": sum(inter_area(box, d) for d in dmg_boxes if d),
                           "panel": sum(inter_area(box, p) for p in panels)}
        rec["overlapOtherFigures"] = sum(inter_area(box, r) for k, r in figs.items() if k != fid)
        eps = tg["overlaps"]["epsilonPx2"]
        rec["overlapPass"] = all(v <= eps for v in rec["overlaps"].values())
        rec["textPass"] = all(all(v[vn] is not None and v[vn] >= tg["textVsBackground"]["minWcag"]
                                  for vn in ("color", "gray", "deuteranopia")) for v in lines.values()) and bool(lines)
        rec["heightPass"] = all(v["font"] >= tg["textHeight"]["minSu"] for v in lines.values())
        rec["integrityPass"] = integ is not None and integ >= tg["backgroundIntegrity"]["min"]
        rec["pass"] = rec["textPass"] and rec["heightPass"] and rec["integrityPass"] and rec["overlapPass"] and rec["modePass"]
        if rev1 is not None and fid in figs:
            cen = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            own = point_rect_dist(cen, figs[fid])
            dists = {k: point_rect_dist(cen, r) for k, r in figs.items() if k != fid}
            nearest = min(dists, key=dists.get) if dists else None
            rec["binding"] = {"centreToOwner": round(own, 1), "nearestOther": nearest,
                              "centreToNearestOther": round(dists[nearest], 1) if nearest else None,
                              "gapToOwner": round(rect_gap(box, figs[fid]), 1)}
            rec["bindingPass"] = all(d > own for d in dists.values())
            rec["pass"] = rec["pass"] and rec["bindingPass"]
        rows.append(rec)
    # the plate owner: no tag expected (hidden) - with revision 1 only while the plate is bound
    if plate_owner and plate_owner not in tags:
        ok = p_bound is not False
        rows.append({"fighter": plate_owner, "name": FIGHTER_NAMES.get(plate_owner, plate_owner), "mode": "hidden",
                     "expectedMode": "hidden" if ok else "compact", "modePass": ok, "painted": False, "pass": ok,
                     "note": "владелец плашки: тег скрыт (плашка показывает то же)"})
    damage = []
    for w in dmg:
        box = _bbox(w)
        tbox = next((_bbox(t) for t in shot.widgets("board.damage.text") if t.get("fighter") == w.get("fighter")), box)
        tc = text_contrast(shot, tbox, box, (255, 224, 175), (22, 26, 40))
        target = w.get("fighter")
        cen = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        dists = {k: point_rect_dist(cen, r) for k, r in figs.items()}
        nearest = min(dists, key=dists.get) if dists else None
        ov = {"tag": sum(inter_area(box, tuple(v["board.tag"]["bbox"])) for v in tags.values()
                         if v.get("board.tag", {}).get("geom") == "painted"),
              "icon": inter_area(box, icon) if icon else 0.0, "plate": sum(inter_area(box, p) for p in plate if p)}
        dmin = th["damage"]["textVsCapsule"]["minWcag"]
        damage.append({"fighter": target, "name": FIGHTER_NAMES.get(target, target), "bbox": list(box),
                       "amount": w.get("amount"), "seq": w.get("seq"), "placement": w.get("placement"),
                       "stableFrames": w.get("stableFrames"), "contrast": tc, "overlaps": ov,
                       "nearestFigure": nearest, "bindingPass": nearest == target or target not in figs,
                       "overlapPass": all(v <= 0.5 for v in ov.values()),
                       "textPass": all(tc[vn] is not None and tc[vn] >= dmin for vn in ("color", "gray", "deuteranopia"))})
    return {"frame": L.rel(shot.png), "client": role, "plateOwner": plate_owner, "tags": rows, "damage": damage}


def block_tag_binding(block, text: str | None = None) -> dict:
    """t53 revision 1 on one SHOT block (late section): every painted tag's centre is strictly nearer its owner's
    FigureScreenRect than any other figure's, or its rect gap to every other figure exceeds the gap to the owner by 0.4 x the tag height
    (0 for a harpy: its digit names it; 2026-10-16, S08ArtHud bRectBind); the
    plate owner's tag is hidden only when the plate is bound."""
    figs = {fid: tuple(v["bbox"]) for fid, v in block.figures.items()}
    ps = plate_state(block.widgets, figs, text, block.name)
    plate_owner, p_bound = ps["owner"], ps["bound"]
    rows = []
    for w in block.widgets:
        if w.get("id") != "board.tag":
            continue
        fid = w.get("fighter")
        box = _bbox(w)
        painted = w.get("geom") == "painted" and w.get("visible") == "1" and box is not None and fid in figs
        rec = {"fighter": fid, "name": FIGHTER_NAMES.get(fid, fid), "mode": w.get("mode"), "painted": painted,
               "placement": w.get("placement"), "ring": w.get("ring"), "traceBound": w.get("bound"),
               "softPx2": w.get("softPx2")}
        if fid == plate_owner and p_bound is not None:
            rec["plateOwner"] = True
            rec["plateBound"] = p_bound
            rec["expectedPlateOwnerMode"] = "hidden" if p_bound else "compact"
            rec["plateOwnerModePass"] = rec["mode"] == rec["expectedPlateOwnerMode"]
        if painted:
            cen = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            own = point_rect_dist(cen, figs[fid])
            others = {k: point_rect_dist(cen, r) for k, r in figs.items() if k != fid}
            nearest = min(others, key=others.get) if others else None
            rec.update(bbox=list(box), centre=[round(cen[0], 1), round(cen[1], 1)], centreToOwner=round(own, 1),
                       nearestOther=nearest, centreToNearestOther=round(others[nearest], 1) if nearest else None,
                       gapToOwner=round(rect_gap(box, figs[fid]), 1),
                       overlapOtherFiguresPx2=round(sum(inter_area(box, r) for k, r in figs.items() if k != fid), 1),
                       # 2026-10-16: S08ArtHud tags also bind by rect gap (bRectBind) - a wide tag flush with its
                       # owner reads as the owner's even when its centre is nearer a neighbour
                       bindingPass=all(d > own for d in others.values()) or
                       all(rect_gap(box, r) > rect_gap(box, figs[fid]) +
                           (0.0 if "Harpies" in FIGHTER_NAMES.get(fid, "") else 0.4 * (box[3] - box[1]))
                           for k, r in figs.items() if k != fid))
        rows.append(rec)
    return {"plate": ps, "tags": rows}


def tag_binding_scan(traces: list[Path]) -> dict:
    """Every late SHOT section of the given client traces (all published frames), t53 revision 1."""
    from qa010lib.trace import parse_trace
    frames, painted, fails, mode_fails = [], 0, [], []
    for tp in traces:
        tr = parse_trace(tp)
        text = Path(tp).read_text(encoding="utf-8", errors="replace")
        side = "host" if "client-host" in tp.name else "joiner"
        published = {p.name for p in tp.parent.rglob("*.png") if p.parent.name == side or f"-{side}-" in p.name}
        last = {}
        for blk in tr.shots:
            if blk.late:
                last[blk.name] = blk
        for blk in last.values():
            doc = block_tag_binding(blk, text)
            if not doc["tags"]:
                continue
            fr = {"trace": L.rel(tp), "frame": blk.name, "lateFrame": blk.late_frame,
                  "published": blk.name in published, **doc}
            frames.append(fr)
            for r in doc["tags"]:
                if r.get("painted"):
                    painted += 1
                    if not r.get("bindingPass"):
                        fails.append(f"{L.rel(tp)} {blk.name} {r['name']} centre→owner {r['centreToOwner']} "
                                     f"vs {FIGHTER_NAMES.get(r['nearestOther'], r['nearestOther'])} "
                                     f"{r['centreToNearestOther']}")
                if r.get("plateOwner") and not r.get("plateOwnerModePass"):
                    mode_fails.append(f"{L.rel(tp)} {blk.name} {r['name']} mode={r['mode']} "
                                      f"expected={r['expectedPlateOwnerMode']} (plate bound={r['plateBound']})")
    placements = {}
    for fr in frames:
        for r in fr["tags"]:
            if r.get("painted"):
                key = f"{r.get('placement')} ring {r.get('ring')}"
                placements[key] = placements.get(key, 0) + 1
    gaps = [r["gapToOwner"] for fr in frames for r in fr["tags"] if r.get("painted")]
    return {"sections": len(frames), "paintedTags": painted, "bindingFail": fails, "plateOwnerModeFail": mode_fails,
            "pass": painted > 0 and not fails and not mode_fails, "placements": placements,
            "gapToOwnerMax": max(gaps) if gaps else None, "frames": frames}


def icon_binding(shot: Shot) -> dict:
    ic = shot.block.icon
    if ic is None:
        return {"present": False, "iconHiddenLate": shot.block.icon_hidden_late}
    box = ic.value["bbox"]
    target = ic.value["fighter"]
    figs = {fid: tuple(v["bbox"]) for fid, v in shot.block.figures.items()}
    cen = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    d = {k: point_rect_dist(cen, r) for k, r in figs.items()}
    nearest = min(d, key=d.get) if d else None
    ov = {k: inter_area(box, r) for k, r in figs.items() if k != target}
    return {"present": True, "fighter": target, "bbox": list(box), "anchor": ic.value.get("anchor"),
            "fallback": ic.value.get("fallback"), "texture": ic.value.get("texture"), "geom": ic.value.get("geom"),
            "nearestFigure": nearest, "bindingPass": nearest == target, "overlapOtherFigures": ov,
            "overlapPass": all(v <= 0.5 for v in ov.values())}


def k3_panels(shot: Shot, th: dict) -> dict:
    from qa010lib.geometry import clip_polygon_to_rect, polygon_area
    from qa010lib.projection import cell_world_quad, project_polygon
    figs = {fid: tuple(v["bbox"]) for fid, v in shot.block.figures.items()}
    panels = [p for p in shot.block.panels if p["visible"] and p["geom"] == "painted"]
    names = {v: k for k, v in FIGHTER_NAMES.items()}
    attacker = target = None
    for m in COMBAT_MARKER.finditer(shot.text[:shot.text.find("SHOT late begin file=" + shot.png.name)]):
        nm = m.group(1).strip()
        if m.group(2) == "1":
            attacker = names.get(nm, nm)
        if m.group(3) == "1":
            target = names.get(nm, nm)
    if shot.block.icon is not None:
        target = shot.block.icon.value["fighter"]
    key_cells = set()
    for fid in (attacker, target):
        f = shot.fighters.get(fid) if fid else None
        if f:
            key_cells.add(tuple(f.cell))
    reach = set(tuple(c) for c in (shot.block.reachable.value["cells"] if shot.block.reachable else []))
    cam = shot.proj.camera
    gated, other = [], []

    def quad_rect(x, y):
        q = project_polygon(cam, cell_world_quad(shot.board, x, y))
        if q is None:
            return None
        xs, ys = [p[0] for p in q], [p[1] for p in q]
        return (min(xs), min(ys), max(xs), max(ys)), q

    for p in panels:
        pr = tuple(p["bbox"])
        for fid, r in figs.items():
            a = inter_area(pr, r)
            if a > th["k3Panels"]["epsilonPx2"]:
                gated.append({"panel": p["id"], "what": f"figure {fid}", "px2": round(a, 1)})
        for y in range(shot.board.height):
            for x in range(shot.board.width):
                qr = quad_rect(x, y)
                if qr is None:
                    continue
                a = polygon_area(clip_polygon_to_rect(qr[1], pr))
                if a <= 0.5:
                    continue
                entry = {"panel": p["id"], "cell": [x, y], "px2": round(a, 1)}
                if (x, y) in key_cells or (x, y) in reach:
                    gated.append({**entry, "what": "attacker/target cell" if (x, y) in key_cells else "reachable cell"})
                else:
                    other.append(entry)
    return {"frame": L.rel(shot.png), "panels": [{"id": p["id"], "bbox": list(p["bbox"])} for p in panels],
            "attacker": attacker, "target": target, "gatedOverlaps": gated, "pass": not gated,
            "otherCellOverlaps": other, "otherCellOverlapPx2": round(sum(o["px2"] for o in other), 1)}


def plate_vs_figures(shot: Shot) -> dict:
    owner = next((w.get("fighter") for w in shot.widgets("plate") if w.get("visible") == "1"), None)
    box = next((_bbox(w) for w in shot.widgets("plate") if w.get("visible") == "1" and w.get("geom") == "painted"), None)
    if box is None and shot.block.plate is not None:
        box = shot.block.plate.value["bbox"]
    if box is None:
        return {"plate": None}
    ov = {k: round(inter_area(box, tuple(v["bbox"])), 1) for k, v in shot.block.figures.items() if k != owner}
    # binding (recorded, NOT a registered gate): rect gap of the plate to its owner vs to every other figure
    gaps = {k: round(rect_gap(box, tuple(v["bbox"])), 1) for k, v in shot.block.figures.items()}
    own = gaps.get(owner)
    nearest_other = min((g for k, g in gaps.items() if k != owner), default=None)
    return {"plate": list(box), "owner": owner, "overlaps": ov, "pass": all(v <= 0.5 for v in ov.values()),
            "binding": {"gapToOwner": own, "nearestOtherGap": nearest_other, "gaps": gaps,
                        "bound": own is not None and (nearest_other is None or own < nearest_other),
                        "status": "записывается, не гейт (правило не регистрировалось до съёмки)"}}


def chip_vs_ring(shot: Shot, rings: dict, calib: dict) -> list[dict]:
    """Chip colour (tag chip / plate team shape pixels) against the ring fill median of the same fighter."""
    np = shot.np
    ring_by = {r["fighter"]: r for r in rings["fighters"] if r.get("fillMedianLab")}
    out = []
    chips = [(w, "tag") for w in shot.widgets("board.tag.chip") if w.get("geom") == "painted"]
    chips += [(w, "plate") for w in shot.widgets("plate.teamshape") if w.get("geom") == "painted"]
    for w, kind in chips:
        fid = w.get("fighter")
        box = _bbox(w)
        look = w.get("look") or (rings and next((r["look"] for r in rings["fighters"] if r["fighter"] == fid
                                                 and "look" in r), None))
        want = calib["team.p1.fill" if look == "P1" else "team.p2.fill"]["screen"]
        m = np.zeros((shot.h, shot.w), dtype=bool)
        x0, y0, x1, y1 = (int(round(v)) for v in box)
        m[y0:y1, x0:x1] = True
        m &= shot.de_to(want) <= 25.0
        rec = {"fighter": fid, "kind": kind, "bbox": list(box), "chipPx": int(m.sum()),
               "shapeTrace": w.get("shape") or ("circle" if look == "P1" else "hex")}
        r = ring_by.get(fid)
        if m.any() and r:
            chip_lab = np.median(shot.lab[m].reshape(-1, 3), axis=0)
            de = float(np.linalg.norm(chip_lab - np.array(r["fillMedianLab"])))
            rec.update(deltaE76=round(de, 2), ringShape=r["shape"]["shape"],
                       colourPass=de <= 6.0,
                       shapePass=(rec["shapeTrace"] in ("circle",) and r["shape"]["shape"] == "circle") or
                       (rec["shapeTrace"] in ("hex", "hexagon") and r["shape"]["shape"] == "hexagon"))
        out.append(rec)
    return out
