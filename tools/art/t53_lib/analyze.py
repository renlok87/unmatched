"""Board readability analysis command (cmd_analyze / _cmd_analyze)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from .checklist import write_checklist
from .config import (
    BOARDS,
    L,
    PROFILES,
    REPO,
    RING,
    T52,
    T52_EVIDENCE,
    analysis_thresholds,
    evidence_ring_bands,
    load_json,
    run_qa,
    threshold_revision,
    thresholds,
    token_textures,
)
from .hud import (
    chip_vs_ring,
    icon_binding,
    k3_panels,
    plate_vs_figures,
    tag_binding_scan,
    tags_damage,
)
from .rings_metrics import diag_range, rings_rev2
from .rings_shape import shape_in_variants
from .shot import Shot
from .zones import zone_pairs_by_shape, zones_rev2


def cmd_analyze(a) -> int:
    with RING.using_bands(evidence_ring_bands(thresholds(Path(a.evidence).resolve()))):
        return _cmd_analyze(a)


def _cmd_analyze(a) -> int:
    import numpy as np
    evidence = Path(a.evidence).resolve()
    th = analysis_thresholds(evidence)
    calib = th["calibration"]["bytes"]
    key = a.board
    spec = BOARDS[key]
    prof_doc = load_json(PROFILES)
    styles = prof_doc["zoneStyles"]
    cells = T52.board_cells(T52_EVIDENCE if key == "cobble-5x6" else evidence, key)
    out = evidence / "analysis" / key
    out.mkdir(parents=True, exist_ok=True)
    k1, k3 = Path(a.k1_run).resolve(), Path(a.k3_run).resolve()
    frames = {
        "K1_host": (k1 / "phase2-board-host-1920x1080.png", k1 / "phase2-client-host.trace.log", "host"),
        "K1_joiner": (k1 / "phase2-board-joiner-1920x1080.png", k1 / "phase2-client-joiner.trace.log", "joiner"),
    }
    k3_join_t, k3_host_t = k3 / "combat-client-joiner.trace.log", k3 / "combat-client-host.trace.log"
    k3_main = None
    for n in T52.K3_ORDER:
        p = k3 / "joiner" / n
        if p.is_file() and n != "s09-damage-number.png":
            s = Shot(p, k3_join_t)
            if s.block.icon is not None:
                k3_main = n
                break
    frames["K3"] = (k3 / "joiner" / (k3_main or "s09-combat-resolve-revealed.png"), k3_join_t, "joiner")
    dmg_frames = {}
    if (k3 / "joiner" / "s09-damage-number.png").is_file():
        dmg_frames["damage_first_joiner"] = (k3 / "joiner" / "s09-damage-number.png", k3_join_t, "joiner")
    for side, tp in (("host", k3_host_t), ("joiner", k3_join_t)):
        p = k3 / side / "s09-damage-combat.png"
        if p.is_file():
            dmg_frames[f"damage_combat_{side}"] = (p, tp, side)
    probes = {}
    for size, run in (("24", a.probe24_run), ("48", a.probe48_run)):
        if run:
            rr = Path(run).resolve()
            probes[size] = (rr / "phase2-board-host-1920x1080.png", rr / "phase2-client-host.trace.log", "host")
    summary = {"schema": "unmatched.t53-analysis/1", "board": key, "boardId": spec["boardId"],
               "status": "измерено (не приёмка)", "thresholds": (th.get("_sources") or {}).get("thresholds") or L.rel(evidence / "t53-thresholds.json"),
               "frames": {k: L.rel(v[0]) for k, v in {**frames, **dmg_frames}.items()},
               "probes": {k: L.rel(v[0]) for k, v in probes.items()}, "k3Frame": k3_main}
    shots = {k: Shot(*v[:2]) for k, v in {**frames, **dmg_frames, **{f"probe{k}": v for k, v in probes.items()}}.items()}
    # ---- classify: strict + render reference + pixel provenance
    all_pngs = [str(v[0]) for v in {**frames, **dmg_frames, **probes}.values()]
    cl = subprocess.run([sys.executable, str(T52.CLASSIFY)] + all_pngs + ["--strict", "--render-reference",
                                                                          "--require-captured", "--require",
                                                                          "packaged-live"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=L.NO_WINDOW)
    (out / "classify-strict-render-captured.json").write_text(cl.stdout, encoding="utf-8", newline="\n")
    cls = json.loads(cl.stdout) if cl.stdout.strip().startswith("[") else []
    summary["classify"] = {"exit": cl.returncode, "frames": [
        {"frame": Path(r["frame"]).name, "dir": Path(r["frame"]).parent.name, "class": r["class"], "grade": r["grade"],
         "rejected": r["rejected"], "S6": (r.get("live") or {}).get("strict", {}).get("S6_shot_captured"),
         "missing": (r.get("live") or {}).get("missingStrict")} for r in cls]}
    # ---- derivatives (gray / deuteranopia, outside git) for the contact sheet + manifest
    derived = Path(a.derived_root) / key
    rc, dm = run_qa(["derive"] + [str(frames[k][0]) for k in ("K1_host", "K1_joiner", "K3")] +
                    [str(v[0]) for v in dmg_frames.values()] + ["--out", str(derived)], out / "derive-manifest.json")
    summary["derive"] = {"exit": rc, "entries": len((dm or {}).get("entries", []))}
    from PIL import Image
    ents = {Path(e["input"]).as_posix(): e for e in (dm or {}).get("entries", [])}
    rows_ = [L.rel(frames["K1_joiner"][0]), L.rel(frames["K3"][0])]
    sheet = Image.new("RGB", (640 * 3, 360 * len(rows_)), (0, 0, 0))
    for ri, rp in enumerate(rows_):
        e = ents.get(rp)
        srcs = [REPO / rp] + ([Path(e["gray"]["path"]), Path(e["deuteranopia"]["path"])] if e else [])
        for ci, sp in enumerate(srcs):
            with Image.open(sp) as im:
                sheet.paste(im.convert("RGB").resize((640, 360), Image.LANCZOS), (640 * ci, 360 * ri))
    sheet.save(out / "contact-k1-k3-color-gray-deuteranopia.jpg", quality=85)
    # ---- render fingerprints (qa010 render)
    summary["render"] = {}
    for tag, (png, tr, _r) in {**frames, **dmg_frames}.items():
        rc, doc = run_qa(["render", "--trace", str(tr), "--frame", str(png)], out / f"render-{tag}.json")
        summary["render"][tag] = {"exit": rc, "reference": (doc or {}).get("reference")}
    # ---- rings rev 2 (+ rev 1 for T5.2 continuity)
    rings = {}
    for tag in ("K1_host", "K1_joiner", "K3"):
        rings[tag] = rings_rev2(shots[tag], th, calib, cells)
        for r in rings[tag]["fighters"]:
            if "look" in r:
                r["shapeVariants"] = shape_in_variants(shots[tag], r["fighter"], r["look"], calib,
                                                       th["calibration"]["pixelDeltaE"])
                r["shapePassAllVariants"] = r["shapePass"] and all(v == r["expectedShape"]
                                                                   for v in r["shapeVariants"].values())
    rev1 = {tag: T52.ring_metrics(shots[tag].png, shots[tag].trace_path, frames[tag][2])
            for tag in ("K1_host", "K1_joiner", "K3")}
    # view independence + absolute colour (K1 host vs joiner, same fighter same cell)
    vi = []
    h_by = {r["fighter"]: r for r in rings["K1_host"]["fighters"] if "fraction" in r}
    for r in rings["K1_joiner"]["fighters"]:
        o = h_by.get(r["fighter"])
        if not o or "fraction" not in r or o["cell"] != r["cell"]:
            continue
        de = (float(np.linalg.norm(np.array(o["fillMedianLab"]) - np.array(r["fillMedianLab"])))
              if o.get("fillMedianLab") and r.get("fillMedianLab") else None)
        vi.append({"fighter": r["fighter"], "name": r["name"], "cell": r["cell"], "host": o["fraction"],
                   "joiner": r["fraction"], "absDelta": round(abs(o["fraction"] - r["fraction"]), 4),
                   "pass": abs(o["fraction"] - r["fraction"]) <= th["rings"]["viewIndependence"]["maxAbsDelta"],
                   "fillDeltaE76HostJoiner": round(de, 2) if de is not None else None,
                   "sameColourPass": de is not None and de <= th["teams"]["absoluteSameColour"]["maxDeltaE76"]})
    # team separation per frame
    teams = {}
    for tag, rr in rings.items():
        p1 = [r for r in rr["fighters"] if r.get("look") == "P1" and r.get("fillMedianGrayY") is not None]
        p2 = [r for r in rr["fighters"] if r.get("look") == "P2" and r.get("fillMedianGrayY") is not None]
        if not p1 or not p2:
            continue
        y1 = float(np.median([r["fillMedianGrayY"] for r in p1]))
        y2 = float(np.median([r["fillMedianGrayY"] for r in p2]))
        lab1 = np.median(np.array([r["fillMedianLab"] for r in p1]), axis=0)
        lab2 = np.median(np.array([r["fillMedianLab"] for r in p2]), axis=0)
        from qa010lib import color as C
        rgb1 = np.array([[np.median(np.array([r["fillMedianRgb"] for r in p1]), axis=0)]], dtype=np.uint8)
        rgb2 = np.array([[np.median(np.array([r["fillMedianRgb"] for r in p2]), axis=0)]], dtype=np.uint8)
        d1 = C.linear_to_lab(C.u8_to_linear(C.deuteranopia(rgb1)))[0, 0]
        d2 = C.linear_to_lab(C.u8_to_linear(C.deuteranopia(rgb2)))[0, 0]
        teams[tag] = {"grayY": [round(y1, 1), round(y2, 1)], "absDeltaY": round(abs(y1 - y2), 1),
                      "colorDeltaE76": round(float(np.linalg.norm(lab1 - lab2)), 2),
                      "deutDeltaE76": round(float(np.linalg.norm(d1 - d2)), 2)}
        teams[tag]["pass"] = (teams[tag]["absDeltaY"] >= th["teams"]["grayDeltaY"]["min"] and
                              teams[tag]["colorDeltaE76"] >= th["teams"]["colorDeltaE76"]["min"] and
                              teams[tag]["deutDeltaE76"] >= th["teams"]["deutDeltaE76"]["min"])
    chips = {tag: chip_vs_ring(shots[tag], rings[tag], calib) for tag in rings}
    L.write_json(out / "team-rings-r2.json", {"schema": "unmatched.t53-team-rings/2", "status": "измерено",
                                              "method": th["rings"]["method"], "frames": rings,
                                              "viewIndependence": vi, "teams": teams, "chips": chips})
    L.write_json(out / "team-rings-rev1.json", {"schema": "unmatched.t52-team-rings/1",
                                                "status": "rev 1 (T5.2) для сопоставления, не гейт",
                                                "method": T52.RING_METHOD, "frames": rev1})
    ring_rows = [r for tag in rings for r in rings[tag]["fighters"] if "fraction" in r]
    summary["rings"] = {
        "fighters": len(ring_rows),
        "fractionFail": [f"{r['name']} {tag} {r['fraction']}" for tag in rings for r in rings[tag]["fighters"]
                         if "fraction" in r and not r["fractionPass"]],
        "shapeFail": [f"{r['name']} {tag} {r['shape']['shape']}/{r['expectedShape']} "
                      f"(breaks {r['shape']['breaks']}, kinks {r['shape']['kinks']})"
                      for tag in rings for r in rings[tag]["fighters"] if "fraction" in r and not r["shapePass"]],
        "shapeVariantFail": [f"{r['name']} {tag} {r.get('shapeVariants')}" for tag in rings for r in rings[tag]["fighters"]
                             if "fraction" in r and r["shapePass"] and not r.get("shapePassAllVariants")],
        "keylineVsTileFail": [f"{r['name']} {tag}" for tag in rings for r in rings[tag]["fighters"]
                              if "fraction" in r and not r["keylineVsTilePass"]],
        "keylineVsTileThinReference": [f"{r['name']} {tag} tilePx={r['tilePx']}" for tag in rings
                                       for r in rings[tag]["fighters"] if "fraction" in r and r["tilePx"] < 50],
        "keylineVsTileDiagRange": diag_range(rings),
        "fillVsKeylineFail": [f"{r['name']} {tag}" for tag in rings for r in rings[tag]["fighters"]
                              if "fraction" in r and not r["fillVsKeylinePass"]],
        "fractionRange": [min(r["fraction"] for r in ring_rows), max(r["fraction"] for r in ring_rows)] if ring_rows else None,
        "viewIndependenceFail": [v for v in vi if not v["pass"]], "sameColourFail": [v for v in vi if not v["sameColourPass"]],
        "teams": teams,
        "chipFail": [c for tag in chips for c in chips[tag] if not (c.get("colourPass") and c.get("shapePass"))],
        "chips": sum(len(v) for v in chips.values()),
        "rev1": {tag: [{"name": r["name"], "fraction": r["fraction"], "visible": r["visible"]} for r in v["fighters"]]
                 for tag, v in rev1.items()}}
    # ---- zones rev 2 (K1 joiner main; host / K3 recorded)
    zones = {tag: zones_rev2(shots[tag], cells, th, calib) for tag in ("K1_joiner", "K1_host", "K3")}
    L.write_json(out / "zone-contrast-r2.json", {"schema": "unmatched.t53-zones/2", "status": "измерено",
                                                 "method": th["zones"]["method"], "frames": zones,
                                                 "pairsByShape": zone_pairs_by_shape(cells, styles)})
    zj = zones["K1_joiner"]
    summary["zones"] = {z: {"slots": v["slots"], "pass": v["pass"], **{vn: v["variants"][vn] for vn in v["variants"]}}
                        for z, v in zj["zones"].items()}
    summary["multizone"] = {tag: {"cells": zones[tag]["multizone"]["cells"], "pass": zones[tag]["multizone"]["pass"],
                                  "failing": [m for m in zones[tag]["multizone"]["list"] if not m["pass"]]}
                            for tag in zones}
    summary["zonePairs"] = zone_pairs_by_shape(cells, styles)
    # rev 1 zone metrics (T5.2 method, T5.2 thresholds) for the before/after table
    th52 = load_json(T52_EVIDENCE / "t52-thresholds.json")
    fr52 = T52.Frame(shots["K1_joiner"].png, shots["K1_joiner"].trace_path)
    z52 = T52.zone_metrics(fr52, cells, styles, th52)
    L.write_json(out / "zone-contrast-rev1.json", {"schema": "unmatched.t52-zone-contrast/1",
                                                   "status": "rev 1 (метод T5.2) для сопоставления", **z52})
    summary["zonesRev1"] = {k: {vn: v["variants"][vn].get("wcag") for vn in ("color", "gray", "deuteranopia")}
                            for k, v in z52["zones"].items()}
    # ---- tags / damage rev 2
    td = {tag: tags_damage(shots[tag], th, {**frames, **dmg_frames}[tag][2]) for tag in list(frames) + list(dmg_frames)}
    L.write_json(out / "tags-damage-r2.json", {"schema": "unmatched.t53-tags-damage/2", "status": "измерено",
                                               "method": {"tags": th["tags"], "damage": th["damage"]}, "frames": td})
    tag_rows = [(tag, r) for tag in td for r in td[tag]["tags"]]
    # t53 revision 1: tag binding + plate-owner mode over EVERY late SHOT section of every published frame of the board
    rev1_th = threshold_revision(th, 1)
    if rev1_th is not None:
        runs = [k1, k3] + [Path(r).resolve() for r in (a.probe24_run, a.probe48_run) if r]
        traces = sorted({p for run in runs for p in run.glob("*client-*.trace.log")})
        scan = tag_binding_scan(traces)
        L.write_json(out / "tag-binding.json", {"schema": "unmatched.t53-tag-binding/1", "status": "измерено",
                                                "thresholdsRevision": 1, "rule": rev1_th["tags"]["binding"],
                                                "modeRule": rev1_th["tags"]["mode"],
                                                "traces": [L.rel(t) for t in traces], **scan})
        summary["tagBinding"] = {k: scan[k] for k in ("sections", "paintedTags", "bindingFail", "plateOwnerModeFail",
                                                      "pass", "placements", "gapToOwnerMax")}
        summary["tagBinding"]["traces"] = len(traces)
    summary["tags"] = {"tags": len([1 for _, r in tag_rows if r.get("painted")]),
                       "fail": [f"{r['name']} {tag}: text={r.get('textPass')} integrity={r.get('backgroundIntegrity')} "
                                f"overlap={r.get('overlaps')} mode={r.get('mode')}/{r.get('expectedMode')} "
                                f"binding={r.get('bindingPass')}"
                                for tag, r in tag_rows if not r.get("pass")],
                       "minText": min([min(v[vn] for vn in ("color", "gray", "deuteranopia") if v[vn] is not None)
                                       for _, r in tag_rows for v in (r.get("lines") or {}).values()
                                       if any(v[vn] is not None for vn in ("color", "gray", "deuteranopia"))] or [None]),
                       "overlapFigures": {f"{r['name']} {tag}": r.get("overlapOtherFigures") for tag, r in tag_rows
                                          if r.get("overlapOtherFigures")}}
    dmg_rows = [(tag, d) for tag in td for d in td[tag]["damage"]]
    summary["damage"] = [{"frame": tag, **{k: d[k] for k in ("name", "amount", "seq", "contrast", "overlaps",
                                                             "bindingPass", "overlapPass", "textPass", "placement")}}
                         for tag, d in dmg_rows]
    # ---- icon rev 3: K3 (32) + probes (24 / 48)
    icon = {}
    for tag, sh in [("K3", shots["K3"])] + [(f"probe{k}", shots[f"probe{k}"]) for k in probes]:
        ib = icon_binding(sh)
        entry = {"frame": L.rel(sh.png), "binding": ib}
        if ib["present"]:
            n = int(round(ib["bbox"][2] - ib["bbox"][0]))
            mask, token = token_textures(n)
            rc, doc = run_qa(["icon", str(sh.png), "--trace", str(sh.trace_path), "--shot", sh.png.name,
                              "--mask-texture", str(mask), "--token-texture", str(token)],
                             out / f"icon-{tag}.json")
            entry.update(size=n, exit=rc, result=(doc or {}).get("result"), variants=(doc or {}).get("variants"),
                         guard=(doc or {}).get("guard"), status=(doc or {}).get("status"))
        icon[tag] = entry
    L.write_json(out / "icon-r3.json", {"schema": "unmatched.t53-icon/3", "status": "измерено",
                                        "method": th["icon"]["method"], "frames": icon})
    summary["icon"] = {tag: {k: v.get(k) for k in ("size", "result", "status")} |
                       {"glyphVsBody": {vn: (v.get("variants") or {}).get(vn, {}).get("glyph_vs_body")
                                        for vn in ("color", "gray", "deuteranopia")},
                        "edge": {vn: (v.get("variants") or {}).get(vn, {}).get("edge") for vn in ("color", "gray", "deuteranopia")},
                        "guard": v.get("guard"), "anchor": v["binding"].get("anchor"),
                        "bindingPass": v["binding"].get("bindingPass"), "overlapPass": v["binding"].get("overlapPass"),
                        "present": v["binding"]["present"]}
                       for tag, v in icon.items()}
    # stale-icon check across every published K3 frame: a late icon line must mean an icon in the pixels
    stale = []
    for side, tp in (("joiner", k3_join_t), ("host", k3_host_t)):
        for png in sorted((k3 / side).glob("*.png")):
            try:
                sh = Shot(png, tp)
            except Exception as exc:  # noqa: BLE001
                stale.append({"frame": L.rel(png), "error": str(exc)[:200]})
                continue
            ib = icon_binding(sh)
            if not ib["present"]:
                stale.append({"frame": L.rel(png), "icon": "none (late: hidden)" if sh.block.icon_hidden_late else "none"})
                continue
            n = int(round(ib["bbox"][2] - ib["bbox"][0]))
            mask, token = token_textures(n)
            rc, doc = run_qa(["icon", str(png), "--trace", str(tp), "--shot", png.name,
                              "--mask-texture", str(mask), "--token-texture", str(token)],
                             out / "icon-presence" / f"{side}-{png.stem}.json")
            stale.append({"frame": L.rel(png), "icon": "traced", "guard": (doc or {}).get("guard")})
    summary["iconPresence"] = {"frames": len(stale),
                               "traced": sum(1 for s in stale if s.get("icon") == "traced"),
                               "tracedButAbsent": [s["frame"] for s in stale if s.get("icon") == "traced"
                                                   and not ((s.get("guard") or {}).get("present"))]}
    L.write_json(out / "icon-presence.json", {"schema": "unmatched.t53-icon-presence/1", "frames": stale,
                                              "rule": th["icon"]["guard"]["rule"]})
    # ---- K3 panel rule (D-10) and the plate vs other figures (K1 host)
    panels = k3_panels(shots["K3"], th)
    L.write_json(out / "k3-panels.json", {"schema": "unmatched.t53-k3-panels/1", "rule": th["k3Panels"]["rule"], **panels})
    summary["k3Panels"] = {k: panels[k] for k in ("pass", "gatedOverlaps", "otherCellOverlapPx2", "attacker", "target")}
    pv = plate_vs_figures(shots["K1_host"])
    summary["plateVsFigures"] = pv
    rc, pdoc = run_qa(["plate", "--trace", str(frames["K1_host"][1]), "--shot", frames["K1_host"][0].name,
                       "--frame", str(frames["K1_host"][0])], out / "plate-k1-host.json")
    summary["plateVsReachable"] = {"exit": rc, "result": (pdoc or {}).get("result"),
                                   "cells": ((pdoc or {}).get("checked_cells") or {}).get("count"),
                                   "violations": len((pdoc or {}).get("violations") or [])}
    # ---- luma sections + C-9 proxy (continuity with T5.2; no thresholds)
    light = prof_doc["lightProfiles"][T52.board_profile(spec["boardId"])["light"]]
    sections = T52.light_sections(T52.board_profile(spec["boardId"]), light, cells)
    L.write_json(out / "luma-sections.json", {"schema": "unmatched.t52-luma-sections/1", "status": "измерено (порога нет)",
                                              "frames": {"K1_joiner": T52.luma_sections(fr52, cells, sections)}})
    passable = ";".join(f"{c['x']},{c['y']}" for c in cells if not c["obstacle"])
    summary["c9"] = {}
    for tag in ("K1_host", "K1_joiner", "K3"):
        png, tr, _r = frames[tag]
        for gname, gspec in (("all", "board=trace-cells:all"), ("passable", f"passable=trace-cells:{passable}")):
            args = ["c9", str(png), "--trace", str(tr), "--game", gspec, "--decor", "tray_proxy=trace-ring:0.05,0.35"]
            for ex in T52.HUD_EXCLUDE:
                args += ["--exclude", ex]
            rc, doc = run_qa(args, out / f"c9-{tag}-{gname}.json")
            d = doc or {}
            summary["c9"][f"{tag}/{gname}"] = {"exit": rc, "status": d.get("status"),
                                               "dEV": (d.get("delta_ev") or {}).get("used"),
                                               "resultOnProxy": d.get("result_on_proxy")}
    # ---- the medusa MI identity lines of this board (team slot)
    mis = sorted({m.group(0) for s in shots.values() for m in re.finditer(
        r"ARTPREVIEW medusa materials fighter=\S+ team=\w+ mesh=\S+ slots=\d+ mi=(\S+) .*?miSha256=([0-9a-f]{64})"
        r" teamSlot=(P[12]) look=(P[12])", s.text)})
    summary["medusaMi"] = mis
    # ---- luma (frame level) + projection of K1 host + the QA-010 checklist (K1 + K3; K2 is T5.1)
    run_qa(["luma", str(frames["K1_host"][0]), str(frames["K3"][0])], out / "luma-frames.json")
    run_qa(["project", "--trace", str(frames["K1_host"][1]), "--shot", frames["K1_host"][0].name,
            "--frame", str(frames["K1_host"][0])], out / "project-k1-host.json")
    summary["checklist"] = write_checklist(out, key, spec, frames, summary, th)
    L.write_json(out / "summary.json", summary)
    print(json.dumps({"board": key, "classifyExit": summary["classify"]["exit"], "rings": {
        k: summary["rings"][k] for k in ("fractionFail", "shapeFail", "keylineVsTileFail", "fractionRange")},
        "multizone": summary["multizone"]["K1_joiner"], "tagsFail": len(summary["tags"]["fail"]),
        "icon": {k: (v["result"], v["glyphVsBody"]["color"]) for k, v in summary["icon"].items()},
        "k3Panels": summary["k3Panels"]["pass"]}, ensure_ascii=False, default=str)[:3000])
    return 0
