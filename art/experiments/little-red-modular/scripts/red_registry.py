"""Edit only the requested object's JSON span. Keep other sessions' bytes and EOLs."""

import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from red_design import MESH, SKINS, UE, CLIPS, ROOT, SPEC, asset_paths

REPO = ROOT.parents[2]
REGISTRY = REPO / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json"
DOCS = REPO / "docs/art-pipeline/modular-next-level.json"
WORK = ROOT / "work"


def load(name):
    return json.loads((WORK / name).read_bytes())


def modular():
    fit = load("blend_qa_audit.json")
    if fit.get("status") != "PASS" or fit.get("p0_count") != 0:
        raise ValueError("Blender audit required")
    if (
        fit["budget"]["profile"] != "metahuman-modular-lod0"
        or fit["budget"]["peak"] > fit["budget"]["figure_tris_max"]
    ):
        raise ValueError("Invalid MetaHuman LOD0 budget")
    height = fit["bounds_top_uu"]

    def path(key):
        return f"{UE}/Meshes/{MESH[key]}"

    return {
        "enabled": True,
        "bodyMeshPath": path("Body"),
        "pedestalMeshPath": path("Pedestal"),
        "defaultSkin": "classic",
        "forwardYawDeg": round(load("ue5_import_audit.json")["fwd_yaw"], 4),
        "restMaxOffDeg": 15.0,
        "movementLeanScale": 0.0,
        "keyLightScale": 2.6,
        "figureTopUU": height,
        "boundsTopUU": height,
        "lungeContactFrame": 7,
        "parts": [
            {"id": k, "meshPath": path(k)} for k, n in MESH.items() if n.startswith("SK_") and k != "Body"
        ],
        "props": [
            {
                "id": k,
                "meshPath": path(k),
                "socketName": v["socket"],
                **({"contactArcPath": UE + "/Meshes/SM_LittleRed_Slash"} if k == "Axe" else {}),
            }
            for k, v in SPEC["sockets"].items()
        ],
        "clips": {
            ("Walk" if k == "WalkCycle" else k): f"{UE}/Animations/Anim_LittleRed_{k}" for k in CLIPS
        },
        "skins": [{**s, "materials": asset_paths(s["id"])} for s in SKINS],
    }


def paths(data):
    refs = [data["bodyMeshPath"], data["pedestalMeshPath"]]
    refs += [x["meshPath"] for x in data["parts"] + data["props"]]
    refs.extend(p["contactArcPath"] for p in data["props"] if "contactArcPath" in p)
    refs.extend(data["clips"].values())
    for s in data["skins"]:
        for row in s["materials"].values():
            refs.extend(row)
    return sorted(set(refs))


def check_assets(mod):
    imp = load("ue5_import_audit.json")
    if imp.get("status") != "OK" or imp.get("ue_root") != UE or imp.get("asset_id") != SPEC["asset_id"]:
        raise ValueError("Import missing or incomplete")
    content = REPO / "unreal/Unmatched/Content"
    refs = paths(mod)
    for ref in refs:
        if not ref.startswith(UE + "/") or ".." in ref:
            raise ValueError("Unexpected path " + ref)
        if not (content / (ref.removeprefix("/Game/") + ".uasset")).is_file():
            raise FileNotFoundError(ref)
    return len(refs)


def fighter(doc):
    (red,) = [x for x in doc["fighters"] if x["key"] == "LittleRed"]
    expected = {
        "artHubAssetId": SPEC["asset_id"],
        "isHero": True,
        "ownerHeroSlug": "little-red",
        "budgetUU": 84.513,
        "budgetMinUU": 79.903,
        "budgetMaxUU": 86.05,
        "lungeContactFrame": 7,
        "hitType": "BLADE",
        "audioKey": "LITTLERED",
    }
    if any(red.get(k) != v for k, v in expected.items()) or abs(24 * red["idleSeconds"] - 56) > 0.0001:
        raise ValueError("Identity or timing changed in the fighter record")
    return red


def spans(src, key):
    start = re.search(r'"' + re.escape(key) + r'"\s*:\s*\[', src).end()
    # Decode each item for its start/end offsets. No reserialization of siblings.
    dec = json.JSONDecoder()
    while True:
        start = re.compile(r"[\s,]*").match(src, start).end()
        if src[start] == "]":
            return
        item, end = dec.raw_decode(src, start)
        yield start, end, item
        start = end


def dump(item, eol, indent):
    return json.dumps(item, indent=2, ensure_ascii=False).replace("\n", eol + " " * indent)


def transform(raw, approved=False):
    src = raw.decode("utf-8")
    eol = "\r\n" if "\r\n" in src else "\n"
    before = json.loads(src)
    if not approved:
        red = fighter(before)
        (span,) = [(a, b) for a, b, item in spans(src, "fighters") if item == red]
        a, b = span
        new = modular()
        if "modular" in red:
            if red["modular"] == new:
                return raw
            if red["modular"]["bodyMeshPath"] != new["bodyMeshPath"]:
                raise ValueError("A different modular hero already owns this record")
            a = re.compile(r'"modular"\s*:\s*').search(src, a, b).end()
            _, b = json.JSONDecoder().raw_decode(src, a)
            text = src[:a] + dump(new, eol, 6) + src[b:]
        else:
            offset = len(src[: b - 1].rstrip())
            text = src[:offset] + "," + eol + '      "modular": ' + dump(new, eol, 6) + src[offset:]
        red["modular"] = new
    else:
        entry = approved_entry()
        items = list(spans(src, "models"))
        present = [
            v for _, _, v in items if v.get("id") == entry["id"] or v.get("assetId") == entry["assetId"]
        ]
        if present:
            if present == [entry]:
                return raw
            # An approved revision may replace its own previous review in place.
            # Never overwrite a different fighter, a hold, or a newer review.
            keys = (
                "id",
                "assetId",
                "heroKey",
                "fighterKey",
                "fighterName",
                "role",
                "ueRoot",
                "reviewStatus",
            )
            if (
                len(present) != 1
                or any(present[0].get(k) != entry[k] for k in keys)
                or present[0].get("reviewedAt", "") > entry["reviewedAt"]
            ):
                raise ValueError("Conflicting review in the approval list")
            index = before["models"].index(present[0])
            start, end, _ = items[index]
            text = src[:start] + dump(entry, eol, 4) + src[end:]
            before["models"][index] = entry
        else:
            end = items[-1][1]
            text = src[:end] + "," + eol + "    " + dump(entry, eol, 4) + src[end:]
            before["models"].append(entry)
        if before["updatedAt"] < entry["reviewedAt"]:
            text = text.replace(
                '"updatedAt": "' + before["updatedAt"] + '"',
                '"updatedAt": "' + entry["reviewedAt"] + '"',
                1,
            )
            before["updatedAt"] = entry["reviewedAt"]
    if json.loads(text) != before:
        raise ValueError("Unexpected mutation outside the requested record")
    return text.encode("utf-8")


def apply_one(path, approved=False):
    original = path.read_bytes()
    result = transform(original, approved)
    if result == original:
        return "already current"
    # Optimistic concurrency. Any intervening write leaves the other file alone.
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".LittleRed-", suffix=".tmp", delete=False
    ) as stream:
        tmp = Path(stream.name)
        stream.write(result)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        if path.read_bytes() != original:
            raise RuntimeError("Concurrent edit, re-read the registry")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return "updated"


def approved_entry():
    sheet = load("render_manifest.json")
    ue = load("ue5_qa_audit.json")
    review = load("blind_qa.json")
    blend = load("blend_qa_audit.json")
    for report in (blend, ue):
        if report.get("status") != "PASS" or report.get("p0_count") != 0 or report.get("p0_failures") != []:
            raise ValueError("Both strict technical audits must pass before approval")
    sweep = load("interframe_qa.json")
    drape = sweep.get("drape", {})
    if (
        drape.get("sample_count") != 839
        or drape.get("self_intersections") != {}
        or drape.get("panel_checks") != 839 * len(drape.get("panel_triangles", {}))
        or drape.get("panel_checks") != ue["source_check"].get("continuous_panel_samples")
        or len(drape.get("tip_drop_mm", [])) != 2
        or min(drape["tip_drop_mm"]) < 65
        or drape["tip_drop_mm"] != ue["source_check"].get("tip_drop_mm")
    ):
        raise ValueError("Missing or stale cloth deformation check")
    if (
        sweep.get("master_sha256") != ue["source_check"]["master_sha256"]
        or sweep.get("status") != "PASS"
        or sweep.get("p0_count") != 0
        or sweep.get("p0_failures") != []
        or sweep.get("pair_samples") != 72993
        or sweep.get("skirt_layer_samples") != 839
        or sweep.get("ribbon_panel_samples") != 839
        or blend.get("budget") != ue["source_check"].get("budget")
        or blend["budget"]["profile"] != "metahuman-modular-lod0"
        or sweep.get("stitched_attachment_checks") != 839 * 5
    ):
        raise ValueError("Missing or stale interframe sweep")
    if ue.get("audio", {}).get("wave_count") != 33 or ue["audio"].get("status") != "PASS":
        raise ValueError("Missing SoundWave check")
    hashes = {n: hashlib.sha256((ROOT / "renders" / n).read_bytes()).hexdigest() for n in sheet["renders"]}
    if hashes != {n: v["sha256"] for n, v in sheet["renders"].items()}:
        raise ValueError("The live panels changed after the macro check")
    if (
        hashlib.sha256((WORK / "little_red_dressed_master.blend").read_bytes()).hexdigest()
        != ue["source_check"]["master_sha256"]
    ):
        raise ValueError("The inspected Blender master has changed")
    if len(hashes) != 6 or hashes != review["render_sha256"] or hashes != ue["render_sha256"]:
        raise ValueError("The reviewed renders are not the live verified set")
    weights = {
        "face_hair": 0.25,
        "body_skin_plinth": 0.20,
        "gear_fabrics_hands": 0.15,
        "animations": 0.15,
        "skins": 0.10,
        "vfx_board": 0.15,
    }
    score = round(sum(review["categories"][k] * v for k, v in weights.items()), 6)
    if any(not 0 <= review["categories"][k] <= 10 for k in weights) or score != review["weighted_score"]:
        raise ValueError("Invalid category results")
    if review["verdict"] != "SHIP" or score < 8.8 or review["p0_blockers"] or not review["fresh_context"]:
        raise ValueError("Independent SHIP result required")
    return {
        "id": "little-red-modular",
        "assetId": SPEC["asset_id"],
        "heroKey": "little-red",
        "fighterKey": "LittleRed",
        "fighterName": "Little Red",
        "role": "hero",
        "reviewStatus": "approved",
        "reviewedBy": f"blind-qa-{review['reviewer']}-ship-{score:.3f}".rstrip("0").rstrip("."),
        "reviewedAt": review["reviewed_at"],
        "ueRoot": UE,
        "ueLevel": UE + "/L_LittleRedModularShowcase",
        "skins": [s["displayName"] for s in SKINS],
        "reviewNote": (
            "Little Red has an isolated MetaHuman body and face, two Blender Essentials grooms, "
            "simulated wool, a handwoven basket and three modular outfits. "
            "Seven Fab clips run at 24 fps with contact on frame 7. Both socket position errors measure 0.0 cm. "
            "33 ElevenLabs sound effects and 33 new Ivy takes passed PCM round-trip checks. "
            "All three LOD0 outfits passed the modular MetaHuman budget and a 96 Hz scan of 87 co-visible mesh pairs. "
            f"Checked {len(drape['panel_triangles'])} connected panels for internal crossings. "
            "The two technical checks passed with 0 P0. "
            f"Independent blind review of six UE 5.9 renders including Marmoreal at 55° earned {score:g}/10, SHIP, 0 P0."
        ),
    }
