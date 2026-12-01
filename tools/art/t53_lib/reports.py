"""Readability crop sheets, before/after comparison table, live K1/K3 runners, and rings-rev3 CLI command."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from .config import (
    BOARDS,
    CONCURRENT,
    FIGHTER_NAMES,
    HERE,
    L,
    PERF_STATUS,
    REPO,
    RING,
    T52,
    T52_EVIDENCE,
    evidence_ring_bands,
    inter_area,
    load_json,
    thresholds,
)
from .hud import block_tag_binding
from .rings_metrics import rings_rev3
from .rings_shape import SHAPE_V2
from .shot import Shot


def _crop(img, box, pad, scale):
    from PIL import Image
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    c = img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad)))
    return c.resize((c.width * scale, c.height * scale), Image.NEAREST)


def _trace_for(png: Path) -> Path | None:
    """The client trace of a published frame: K1 (same dir, phase2-client-<side>) or K3 (<run>/<side>/x.png ->
    <run>/combat-client-<side>)."""
    side = "host" if ("-host-" in png.name or png.parent.name == "host") else "joiner"
    for d in (png.parent, png.parent.parent):
        c = sorted(d.glob(f"*client-{side}.trace.log"))
        if c:
            return c[0]
    return None


def _context_tiles(png: Path, trace: Path, label: str) -> list:
    """t53 revision 1 sheet row: each painted tag with its owner's figure and the neighbours, 1:1 pixels."""
    from PIL import Image, ImageDraw
    from qa010lib.trace import parse_trace
    blk = parse_trace(trace).find_shot(None, png.name)
    doc = block_tag_binding(blk, Path(trace).read_text(encoding="utf-8", errors="replace"))
    figs = {fid: tuple(v["bbox"]) for fid, v in blk.figures.items()}
    tiles = []
    with Image.open(png) as im0:
        im = im0.convert("RGB")
        for r in doc["tags"]:
            if not r.get("painted"):
                continue
            box, own = r["bbox"], figs[r["fighter"]]
            u = (min(box[0], own[0]), min(box[1], own[1]), max(box[2], own[2]), max(box[3], own[3]))
            pad = 36
            extra = max(0, 340 - (int(u[2]) - int(u[0]) + 2 * pad)) // 2  # room for the label line
            x0, y0 = max(0, int(u[0]) - pad - extra), max(0, int(u[1]) - pad)
            x1, y1 = min(im.width, int(u[2]) + pad + extra), min(im.height, int(u[3]) + pad + 14)
            t = im.crop((x0, y0, x1, y1))
            d = ImageDraw.Draw(t)

            def sh(rc, grow=0):
                return (rc[0] - x0 - grow, rc[1] - y0 - grow, rc[2] - x0 + grow - 1, rc[3] - y0 + grow - 1)
            for k, rc in figs.items():
                if k != r["fighter"] and inter_area(rc, (x0, y0, x1, y1)) > 0:
                    d.rectangle(sh(rc), outline=(150, 150, 150))
            d.rectangle(sh(own), outline=(0, 230, 0))
            d.rectangle(sh(box, 1), outline=(255, 230, 0))
            other = FIGHTER_NAMES.get(r["nearestOther"], r["nearestOther"]) or "-"
            d.rectangle((0, t.height - 13, t.width, t.height), fill=(0, 0, 0))
            d.text((2, t.height - 12), f"{label} {r['name']} gap {r['gapToOwner']:.0f} c>own {r['centreToOwner']:.0f} "
                                       f"c>{other} {r['centreToNearestOther']:.0f} {'OK' if r['bindingPass'] else 'FAIL'}",
                   fill=(255, 255, 0) if r["bindingPass"] else (255, 80, 80))
            tiles.append(t)
    return tiles


def cmd_sheets(a) -> int:
    from PIL import Image, ImageDraw
    evidence = Path(a.evidence).resolve()
    made = []
    for key in BOARDS:
        sp = evidence / "analysis" / key / "summary.json"
        if not sp.is_file():
            continue
        sm = load_json(sp)
        fr = {k: REPO / v for k, v in sm["frames"].items()}
        rows = []
        # row 1: rings of every fighter on K1 joiner (fighter base +- 70 px)
        rr = load_json(evidence / "analysis" / key / "team-rings-r2.json")["frames"]["K1_joiner"]["fighters"]
        sh = Shot(fr["K1_joiner"], Path(str(fr["K1_joiner"]).replace("phase2-board-joiner-1920x1080.png",
                                                                     "phase2-client-joiner.trace.log")))
        with Image.open(fr["K1_joiner"]) as im:
            im = im.convert("RGB")
            tiles = []
            for r in rr:
                f = sh.fighters.get(r["fighter"])
                p = sh.proj.camera.project(f.world) if f else None
                if not p:
                    continue
                t = _crop(im, (p[0] - 60, p[1] - 70, p[0] + 60, p[1] + 25), 0, 2)
                ImageDraw.Draw(t).text((4, 4), f"{r['name']} {r.get('look', '')} {r.get('fraction', '')} "
                                                f"{(r.get('shape') or {}).get('shape', '')}", fill=(255, 255, 0))
                tiles.append(t)
            rows.append(tiles)
            # row 2: tags on K1 joiner (x2, legibility)
            tiles = []
            for w in sh.block.widgets:
                if w.get("id") == "board.tag" and w.get("geom") == "painted":
                    tiles.append(_crop(im, w["bbox"], 6, 2))
            rows.append(tiles)
        # rows 3-5 (t53 revision 1): every painted tag IN CONTEXT
        for tag_name in ("K1_joiner", "K1_host", "K3"):
            png = fr.get(tag_name)
            trace = _trace_for(png) if png is not None and png.is_file() else None
            if trace is not None:
                rows.append(_context_tiles(png, trace, tag_name))
        # row 6: icon crops (K3 32, probe 24, probe 48) at x3
        tiles = []
        for tag in ("K3", "probe24", "probe48"):
            ij = evidence / "analysis" / key / f"icon-{tag}.json"
            if not ij.is_file():
                continue
            d = load_json(ij)
            src = REPO / d["frame"]["path"] if "path" in (d.get("frame") or {}) else None
            if src is None or not src.is_file():
                src = fr.get("K3") if tag == "K3" else REPO / sm["probes"].get(tag.replace("probe", ""), "")
            with Image.open(src) as im:
                t = _crop(im.convert("RGB"), d["bbox"], 16, 3)
            ImageDraw.Draw(t).text((3, 3), f"{tag} {d.get('size_px')}px {d.get('result')}", fill=(255, 255, 0))
            tiles.append(t)
        rows.append(tiles)
        # row 7: damage numbers
        td = load_json(evidence / "analysis" / key / "tags-damage-r2.json")["frames"]
        tiles = []
        for tag, doc in td.items():
            for d in doc["damage"]:
                with Image.open(REPO / doc["frame"]) as im:
                    t = _crop(im.convert("RGB"), d["bbox"], 90, 2)
                ImageDraw.Draw(t).text((3, 3), f"{tag} {d['name']} -{d['amount']}", fill=(255, 255, 0))
                tiles.append(t)
        rows.append(tiles)
        W = max(sum(t.width for t in r) + 8 * len(r) for r in rows if r)
        H = sum(max((t.height for t in r), default=0) + 8 for r in rows)
        sheet = Image.new("RGB", (W, H), (40, 40, 40))
        y = 0
        for r in rows:
            x = 0
            for t in r:
                sheet.paste(t, (x, y))
                x += t.width + 8
            y += max((t.height for t in r), default=0) + 8
        outp = evidence / "analysis" / key / "readability-sheet.jpg"
        sheet.save(outp, quality=88)
        made.append(L.rel(outp))
    # before / after: T5.2 vs W5b-R, K1 joiner and K3 (downscaled 960x540)
    for kind, t52k in (("K1_joiner", "K1_joiner"), ("K3", "K3")):
        tiles = []
        for key in BOARDS:
            a_ = T52_EVIDENCE / "analysis" / key / "summary.json"
            b_ = evidence / "analysis" / key / "summary.json"
            if not (a_.is_file() and b_.is_file()):
                continue
            before = REPO / load_json(a_)["frames"][t52k]
            after = REPO / load_json(b_)["frames"][kind]
            pair = []
            for p_, label in ((before, "T5.2"), (after, "W5b-R")):
                with Image.open(p_) as im:
                    t = im.convert("RGB").resize((960, 540), Image.LANCZOS)
                ImageDraw.Draw(t).text((8, 520), f"{key} {kind} {label}", fill=(255, 255, 0))
                pair.append(t)
            tiles.append(pair)
        if tiles:
            sheet = Image.new("RGB", (1928, 548 * len(tiles)), (0, 0, 0))
            for i, (b1, b2) in enumerate(tiles):
                sheet.paste(b1, (0, 548 * i))
                sheet.paste(b2, (968, 548 * i))
            outp = evidence / "analysis" / f"before-after-{kind.lower()}.jpg"
            sheet.save(outp, quality=85)
            made.append(L.rel(outp))
    print(json.dumps(made, ensure_ascii=False, indent=1))
    return 0


def _rng(vals):
    vals = [v for v in vals if v is not None]
    return f"{min(vals):.2f}–{max(vals):.2f}".replace(".", ",") if vals else "—"


def cmd_table(a) -> int:
    evidence = Path(a.evidence).resolve()
    t52 = Path(a.t52).resolve() if a.t52 else T52_EVIDENCE
    rows = []
    doc = {"schema": "unmatched.t53-before-after/1", "status": "измерено (не приёмка)", "before": L.rel(t52),
           "after": L.rel(evidence), "boards": {}}
    for key in BOARDS:
        a_, b_ = t52 / "analysis" / key / "summary.json", evidence / "analysis" / key / "summary.json"
        if not (a_.is_file() and b_.is_file()):
            continue
        A, B = load_json(a_), load_json(b_)
        ra = [r["fraction"] for rows_ in A["rings"].values() for r in rows_]
        bad_a = sum(1 for rows_ in A["rings"].values() for r in rows_ if not r["visible"])
        rb1 = [r["fraction"] for rows_ in B["rings"]["rev1"].values() for r in rows_]
        zm = A["zoneMarks"]
        zb = B["zones"]
        ld = load_json(t52 / "analysis" / key / "labels-damage.json")["frames"]
        lab = [r.get("crWorst") for f_ in ld.values() for r in f_["items"] if r.get("kind") == "label"]
        dmg_items = [r for f_ in ld.values() for r in f_["items"] if r.get("kind") == "damage"]
        dmg_a = [r.get("crWorst") for r in dmg_items]
        dmg_share = [c.get("shareOfDamageBbox") for r in dmg_items for c in (r.get("collidesWithLabels") or [])]
        mza = A.get("multizone") or {}
        mzb = B["multizone"]["K1_joiner"]
        ic_a = {s_["size_px"]: s_["contrast_ratio"] for s_ in A["icon"]["sizes"]}
        ic_b = {v.get("size"): v["glyphVsBody"].get("color") for v in B["icon"].values() if v.get("size")}
        edge_b = {v.get("size"): v["edge"].get("color") for v in B["icon"].values() if v.get("size")}
        dm_b = B["damage"]
        teams = B["rings"]["teams"]
        entry = {
            "rings": {"before_rev1_fraction": _rng(ra), "before_invisible": bad_a,
                      "after_rev1_fraction_same_method": _rng(rb1),
                      "after_rev2_fraction": _rng(B["rings"]["fractionRange"] or []),
                      "after_rev2_below_threshold": len(B["rings"]["fractionFail"]),
                      "after_shape_unclassified": len(B["rings"]["shapeFail"]),
                      "after_keyline_vs_tile_fail": len(B["rings"]["keylineVsTileFail"]),
                      "after_keyline_vs_tile_thin_reference": len(B["rings"].get("keylineVsTileThinReference") or []),
                      "after_keyline_vs_tile_diag_range": B["rings"].get("keylineVsTileDiagRange"),
                      "after_fighters": B["rings"]["fighters"]},
            "teamsGray": {"before": "агент: не различаются (нет замера)",
                          "after_absDeltaY": {k: v["absDeltaY"] for k, v in teams.items()},
                          "after_pass": all(v["pass"] for v in teams.values())},
            "zones": {"before_mark_vs_tile": {z: _rng([v.get(vn) for vn in ("color", "gray", "deuteranopia")])
                                              for z, v in zm.items()},
                      "after_rev1_same_method": {z: _rng(list(v.values())) for z, v in B.get("zonesRev1", {}).items()},
                      "after_keyline_vs_tile": {z: _rng([v[vn]["keylineVsTile"] for vn in ("color", "gray", "deuteranopia")])
                                                for z, v in zb.items()},
                      "after_fill_vs_keyline": {z: _rng([v[vn]["fillVsKeyline"] for vn in ("color", "gray", "deuteranopia")])
                                                for z, v in zb.items()},
                      "after_slots_pass": {z: f"{v['pass']}/{v['slots']}" for z, v in zb.items()}},
            "multizone": {"before": (f"{mza.get('multizoneCells', 0) - len(mza.get('cellsWithUnreadableZone', []))}/"
                                     f"{mza.get('multizoneCells', 0)} читаемы") if mza.get("multizoneCells") else "нет",
                          "after": f"{mzb['pass']}/{mzb['cells']}" if mzb["cells"] else "нет"},
            "icon": {"before_rev2": ic_a, "after_rev3_glyph_vs_body": ic_b, "after_rev3_edge": edge_b},
            "labels": {"before_world_labels": _rng(lab), "after_tags_min_text": B["tags"]["minText"],
                       "after_tags_fail": len(B["tags"]["fail"]),
                       "after_tags_binding": (f"{B['tagBinding']['paintedTags'] - len(B['tagBinding']['bindingFail'])}/"
                                              f"{B['tagBinding']['paintedTags']}" if B.get("tagBinding") else None),
                       "after_plate_owner_mode_fail": (len(B["tagBinding"]["plateOwnerModeFail"])
                                                       if B.get("tagBinding") else None)},
            "damage": {"before": _rng(dmg_a) if dmg_a else "см. акт T5.2 §4.10",
                       "before_overlap_share_on_label": _rng(dmg_share) if dmg_share else "—",
                       "before_source": "урон способности (эррата W5b-R), кадр joiner/s09-damage-number.png",
                       "after": [{"frame": d["frame"], "name": d["name"], "text": d["contrast"].get("color"),
                                  "binding": d["bindingPass"], "overlapPass": d["overlapPass"]} for d in dm_b]},
            "plate": {"before_vs_reachable": A["plate"]["result"], "after_vs_reachable": B["plateVsReachable"]["result"],
                      "after_vs_figures": B["plateVsFigures"].get("pass"),
                      "after_bound": (B["plateVsFigures"].get("binding") or {}).get("bound")},
            "k3Panels": {"before": "не измерялось (строк SHOT panel нет)", "after": B["k3Panels"]["pass"]},
        }
        doc["boards"][key] = entry
        rows.append((key, entry))
    L.write_json(evidence / "analysis" / "qa010-before-after.json", doc)
    print(json.dumps(doc, ensure_ascii=False, indent=1)[:6000])
    return 0


def cmd_k1(a) -> int:
    evidence = Path(a.evidence).resolve()
    spec = BOARDS[a.board]
    sub = "k1" if not a.probe else f"k1-probe{a.probe}"
    ev = evidence / sub / a.board
    ev.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(HERE / "art004_live_k2.py"), "run", "--label", f"K1-{a.board}" + (f"-probe{a.probe}" if a.probe else ""),
           "--evidence-dir", str(ev), "--work", str(Path(a.work) / "k1"), "--board-id", spec["boardId"],
           "--variant", "face-neck-v2", "--shot-after", "36", "--run-seconds", "50", "--client-fps", "30",
           "--csv-frames", "1200", "--build-record", a.build_record, "--package-record", a.package_record,
           "--demo-arg=-RequireRenderReference", "--demo-arg=-RequireShotCaptured",
           "--perf-status", PERF_STATUS, "--concurrent-gpu-users", CONCURRENT]
    if a.probe:
        cmd += ["--demo-arg=-ArtPreviewIconProbe", "--demo-arg=-ArtPreviewIconSize", f"--demo-arg={a.probe}"]
    print(" ".join(cmd))
    r = subprocess.run(cmd, cwd=str(REPO), creationflags=L.NO_WINDOW)
    return r.returncode


def cmd_k3(a) -> int:
    evidence = Path(a.evidence).resolve()
    spec = BOARDS[a.board]
    cmd = [sys.executable, str(HERE / "t52_art3_live.py"), "k3", "--label", f"K3-{a.board}",
           "--evidence-dir", str(evidence / "k3" / a.board), "--work", str(Path(a.work) / "k3"),
           "--board-id", spec["boardId"], "--run-seconds", "240", "--client-fps", "30",
           "--build-record", a.build_record, "--package-record", a.package_record, "--extra-demo-arg=-RequireShotCaptured"]
    print(" ".join(cmd))
    r = subprocess.run(cmd, cwd=str(REPO), creationflags=L.NO_WINDOW)
    return r.returncode


def cmd_rings_rev3(a) -> int:
    with RING.using_bands(evidence_ring_bands(thresholds(Path(a.evidence).resolve()))):
        return _cmd_rings_rev3(a)


def _cmd_rings_rev3(a) -> int:
    """Re-evaluate the published frames of an analysed board (summary.json frames K1_host / K1_joiner / K3) with the
    5c-B1 methods (shape classifier rev 2, ring tile reference rev 3) next to the registered rev 2 verdicts. Read-only
    on the evidence; the JSON goes to --out."""
    evidence = Path(a.evidence).resolve()
    th = thresholds(evidence)
    calib = th["calibration"]["bytes"]
    key = a.board
    cells = T52.board_cells(T52_EVIDENCE if key == "cobble-5x6" else evidence, key)
    summ = load_json(evidence / "analysis" / key / "summary.json")
    rev2 = load_json(evidence / "analysis" / key / "team-rings-r2.json")["frames"]
    doc = {"schema": "unmatched.t53-rings-rev3/1", "status": "измерено по кадрам r3 (предложение 5c-B1, не гейт W5b-R)",
           "board": key, "shapeSpec": SHAPE_V2, "frames": {}}
    for tag in ("K1_host", "K1_joiner", "K3"):
        png = REPO / summ["frames"][tag]
        trace = _trace_for(png)
        shot = Shot(png, trace)
        r3 = rings_rev3(shot, calib, cells, th["calibration"]["pixelDeltaE"])
        old = {r["fighter"]: r for r in rev2[tag]["fighters"] if "look" in r}
        for r in r3["fighters"]:
            o = old.get(r["fighter"]) or {}
            r["rev2"] = {"shape": (o.get("shape") or {}).get("shape"), "shapeVariants": o.get("shapeVariants"),
                         "keylineVsTile": {vn: (o.get("variants") or {}).get(vn, {}).get("keylineVsTile")
                                           for vn in ("color", "gray", "deuteranopia")},
                         "tilePx": o.get("tilePx")}
        doc["frames"][tag] = r3
    rows = [r for f in doc["frames"].values() for r in f["fighters"]]
    doc["summary"] = {
        "rings": len(rows),
        "shapeColorRev2": sum(1 for r in rows if r["rev2"]["shape"] == r["expectedShape"]),
        "shapeColorRev3": sum(1 for r in rows if r["shapePass"]["color"]),
        "shapeAllVariantsRev3": sum(1 for r in rows if r["shapePassAllVariants"]),
        "edgeVsTileRev3Pass": sum(1 for r in rows if r["edgeVsTilePass"]),
        "edgeVsTileRev3Min": min((r["tileReference"][vn]["edgeVsTile"] for r in rows for vn in ("color", "gray", "deuteranopia")
                                  if r["tileReference"][vn]["edgeVsTile"] is not None), default=None),
        "tilePxMin": min((r["tileReference"]["tilePx"] for r in rows), default=None)}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    L.write_json(out, doc)
    print(json.dumps(doc["summary"], ensure_ascii=False))
    return 0
