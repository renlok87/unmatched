"""Write only Huntsman's modular record. Catalogue approval is a separate post-review action."""

import argparse
from decimal import Decimal
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from lookdev import BASE, DATA

REPO = BASE.parents[2]
GAME = REPO / "unreal/Unmatched"
REGISTRY = GAME / "Config/Heroes/S08HeroesV2.json"
CATALOG = REPO / "docs/art-pipeline/modular-next-level.json"
ROOT = "/Game/Experiments/HuntsmanModular"
KEY = "Huntsman"


def read_json(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def paths_in(data):
    if isinstance(data, dict):
        for item in data.values():
            yield from paths_in(item)
    elif isinstance(data, list):
        for item in data:
            yield from paths_in(item)
    elif isinstance(data, str) and data.startswith("/"):
        yield data


def check_clearance():
    check = read_json("work/prop_clearance.json")
    samples = {k: 2 * spec["frames"] + 1 for k, spec in DATA["animation_library"]["clips"].items()}
    master = read_json("work/master_readback.json")
    expected = {r["id"] for r in DATA["modules"]} - {"Axe"}
    if (
        check["status"] != "PASS"
        or check["overlaps"]
        or check["samples"] != samples
        or check["interpolated_midpoints"] != {k: n // 2 for k, n in samples.items()}
        or set(check["modules"]) != expected
        or check["master_sha256"] != master["sha256"]
    ):
        raise RuntimeError("Check the saved prop against every animated wardrobe")
    return check["master_sha256"]


def delivery_checksums(*, game_only=False):
    """Seal the UE delivery and, on the authoring machine, the two local source folders."""
    folders = {
        "ue": (GAME / "Content/Experiments/HuntsmanModular", {".uasset", ".umap"}),
        "fbx": (BASE / "export/fbx", {".fbx"}),
        "textures": (BASE / "textures", {".png"}),
    }
    seals = {}
    for name, (root, extensions) in folders.items():
        if game_only and name != "ue":
            continue
        manifest = {}
        for path in root.rglob("*"):
            # Board meshes have their own manifest. Keep the signed studio delivery verifiable.
            if name == "ue" and path.relative_to(root).parts[0] == "Board":
                continue
            if path.suffix.lower() in extensions and path.is_file():
                with path.open("rb") as stream:
                    manifest[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
        if not manifest:
            raise FileNotFoundError(root)
        raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        seals[name] = {"count": len(manifest), "sha256": hashlib.sha256(raw).hexdigest()}
    return seals


def verify_content(doc):
    with (BASE / "work/huntsman_dressed_master.blend").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != check_clearance():
            raise RuntimeError("The packed master has changed since the clearance check")
    if doc["key"] != KEY or doc["assetId"] != DATA["asset_id"] or doc["ueRoot"] != ROOT:
        raise ValueError("Foreign manifest")
    for path in set(paths_in(doc)) - {ROOT}:
        if not path.startswith(ROOT + "/") or ".." in path:
            raise ValueError(path)
        suffix = ".umap" if path == doc["level"] else ".uasset"
        asset = GAME / "Content" / (path.removeprefix("/Game/") + suffix)
        if not asset.is_file() or not asset.stat().st_size:
            raise FileNotFoundError(asset)
    blend = read_json("work/blend_qa_audit.json")
    if blend["status"] != "PASS" or blend["p0"] or blend["bounds_top_uu"] != doc["figureTopUU"]:
        raise RuntimeError("UE manifest and Blender audit disagree")
    if set(doc["materials"]) != set(DATA["skins"]):
        raise ValueError("Wardrobe mismatch")
    for skin, slots in doc["materials"].items():
        if set(slots) != set(doc["meshes"]) or any(len(v) != len(doc["slots"][k]) for k, v in slots.items()):
            raise ValueError(f"Mismatched material slots on {skin}")


def link_previews():
    # Art Hub scans renders/ue5, while the calibrated review uses renders directly.
    base = BASE / "renders"
    folder = base / "ue5"
    folder.mkdir(parents=True, exist_ok=True)
    for path in base.glob("*.png"):
        link = folder / path.name
        if not link.exists():
            link.hardlink_to(path)
        if not link.samefile(path):
            raise RuntimeError(f"Conflicting local preview {link}")


def link_master():
    # The Art Hub collector looks under export. Keep one physical copy of the
    # packed master, retaining the canonical work path for the Blender pipeline.
    master = BASE / "work/huntsman_dressed_master.blend"
    folder = BASE / "export"
    dst = folder / master.name
    stamp = folder / ".huntsman-preview.json"

    def identity(item):
        st = item.stat()
        return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]

    if not master.is_file() or master.stat().st_size < 1024:
        raise FileNotFoundError(master)
    if dst.is_symlink():
        raise RuntimeError(f"Unexpected symlink at {dst}")
    if not dst.exists():
        dst.hardlink_to(master)
    elif not dst.samefile(master):
        if not stamp.exists() or json.loads(stamp.read_text()) != identity(dst):
            raise RuntimeError(f"Conflicting local Blender export {dst}")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            link = Path(tmp) / master.name
            link.hardlink_to(master)
            os.replace(link, dst)
    if not dst.samefile(master):
        raise RuntimeError("Packed master not linked")
    stamp.write_text(json.dumps(identity(dst)), encoding="utf-8")


def board_checksums():
    root = GAME / "Content/Experiments/HuntsmanModular/Board"
    paths = read_json("contract/board_manifest.json")["meshes"]
    expected = {Path(path).name + ".uasset" for path in paths.values()}
    files = [p for p in root.rglob("*") if p.suffix in {".umap", ".uasset"} and p.is_file()]
    if len(files) != 15 or {p.relative_to(root).as_posix() for p in files} != expected:
        raise ValueError("Missing or extra Huntsman board assets")
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def board_contract(doc):
    board = read_json("contract/board_manifest.json")
    if set(board["slots"]) != set(doc["slots"]) or set(board["meshes"]) != set(doc["meshes"]):
        raise ValueError("Incomplete game wardrobe")
    for name, path in board["meshes"].items():
        expected = ROOT + "/Board/" + doc["meshes"][name].split("/")[-1] + "_Board"
        slots = board["slots"][name]
        if (
            path != expected
            or not slots
            or len(set(slots)) != len(slots)
            or not set(slots) <= set(doc["slots"][name])
        ):
            raise ValueError(f"Unexpected game mesh or material slots for {name}")
    # Only the game variants omit masked skin and tiny decorative sections.
    # Resolve overrides by slot name, not by layout index in the source mesh.
    materials = {
        skin: {
            name: [rows[name][doc["slots"][name].index(slot)] for slot in slots]
            for name, slots in board["slots"].items()
        }
        for skin, rows in doc["materials"].items()
    }
    return {**doc, **board, "materials": materials}


def verify_board():
    report = read_json("work/board_unreal.json")
    build = read_json("work/board_build.json")
    for audit in (report, build):
        if audit["status"] != "PASS" or audit["source_sha256"] != read_json("work/master_readback.json")["sha256"]:
            raise ValueError("Rebuild and verify the game LOD from the approved master")
    manifest = read_json("contract/board_manifest.json")
    if not report["board_sha256"] == build["board_sha256"] == manifest["board_sha256"]:
        raise ValueError("Game audits belong to different builds")
    if manifest["fbx_sha256"] != build["fbx_sha256"] or set(build["fbx_sha256"]) != set(build["meshes"]):
        raise ValueError("Game FBX set does not match the Blender build")
    if report["delivery"] != board_checksums():
        raise ValueError("Game LOD changed after Unreal verification")
    if set(report["skins"]) != set(DATA["skins"]):
        raise ValueError("Missing game skin")
    for name, skin in report["skins"].items():
        if not (0 < skin["base"] <= 2500 and 0 < skin["figure"] <= skin["visible_triangles"] <= 45000):
            raise ValueError(f"{name} exceeds its in-game budget")


def runtime(doc, *, board=True):
    if board:
        doc = board_contract(doc)
    meshes = doc["meshes"]
    parts = [dict(id=k, meshPath=v) for k, v in meshes.items() if k not in ("Body", "Axe", "Pedestal")]
    skins = [
        dict(
            id=key,
            displayName=v["label"],
            labelEn=v["labelEn"],
            labelRu=v["labelRu"],
            hiddenParts=v["hiddenParts"],
            hiddenProps=[],
            materials=doc["materials"][key],
        )
        for key, v in DATA["skins"].items()
    ]
    return dict(
        enabled=True,
        bodyMeshPath=meshes["Body"],
        pedestalMeshPath=meshes["Pedestal"],
        defaultSkin="classic",
        forwardYawDeg=doc["forward_yaw"],
        restMaxOffDeg=15,
        keyLightScale=3.0,
        figureTopUU=doc["figureTopUU"],
        boundsTopUU=doc["figureTopUU"],
        lungeContactFrame=7,
        parts=parts,
        props=[dict(id="Axe", meshPath=meshes["Axe"], socketName="Socket_HandR_Axe")],
        clips={("Walk" if k == "WalkCycle" else k): v for k, v in doc["clips"].items()},
        skins=skins,
    )


def indent(item, nl, prefix=4):
    return (nl + " " * prefix).join(json.dumps(item, ensure_ascii=False, indent=2).splitlines())


def registered(text, doc):
    obj = json.loads(text)
    rows = [x for x in obj["fighters"] if x["key"] == KEY]
    if len(rows) != 1:
        raise ValueError("Expected one Huntsman")
    row = rows[0]
    for k in ("budgetUU", "budgetMinUU", "budgetMaxUU", "hitType", "ownerHeroSlug", "isHero"):
        if row[k] != DATA[k]:
            raise ValueError(f"Unexpected {k}: {row[k]}")
    if (
        row["artHubAssetId"] != DATA["asset_id"]
        or row["lungeContactFrame"] != 7
        or abs(row["idleSeconds"] - 56 / 24) > 1e-6
    ):
        raise ValueError("Identity or timing mismatch")
    if "modular" in row and any(not p.startswith(ROOT + "/") for p in paths_in(row["modular"])):
        raise RuntimeError("Conflicting modular registration")
    matches = list(re.finditer(r'(?m)^    (\{)\r?\n      "fighterName": "Huntsman",', text))
    if len(matches) != 1:
        raise ValueError("Ambiguous fighter block")
    start = matches[0].start(1)
    old, end = json.JSONDecoder().raw_decode(text, start)
    if old != row:
        raise RuntimeError("Wrong fighter")
    row["modular"] = runtime(doc)
    nl = "\r\n" if "\r\n" in text else "\n"
    out = text[:start] + indent(row, nl) + text[end:]
    if json.loads(out) != obj:
        raise RuntimeError("Registration touched another fighter")
    return out


def approval(doc):
    check_clearance()
    qa = read_json("work/ue5_qa_audit.json")
    review = read_json("work/blind_qa.json")
    if qa["status"] != "PASS" or qa["p0"] != 0 or qa["missing"] != 0 or not qa["git_hygiene"]["protected_clean"]:
        raise RuntimeError("Audit required")
    weights = {"face": 25, "body": 20, "gear": 15, "animation": 15, "skins": 10, "vfx_board": 15}
    scores = review["categories"]
    if set(scores) != set(weights) or not all(0 <= n <= 10 for n in scores.values()):
        raise RuntimeError("Incomplete review rubric")
    weighted = sum(Decimal(str(scores[k])) * v for k, v in weights.items()) / 100
    if weighted != Decimal(str(review["score"])) or weighted < Decimal("8.80"):
        raise RuntimeError("Blind score mismatch or below threshold")
    if review["verdict"] != "SHIP" or review["p0"] != 0 or review["blockers"]:
        raise RuntimeError("Cold blind sign-off required")
    seals = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (BASE / "renders").glob("*.png")}
    if len(seals) != 6 or seals != review["sha256"] or seals != qa["sha256"]:
        raise RuntimeError("Reviewed plates have changed")
    crop_review = read_json("work/macro_qa.json")
    if crop_review["sha256"] != seals or crop_review["zoom"] != 2 or crop_review["p0"] != 0:
        raise RuntimeError("Inspect final macro crops before approval")
    crops = crop_review["crops"]
    if set(item["source"] for item in crops.values()) != set(seals) or any(
        item["zoom"] != 2 or item["sha256"] != seals[item["source"]] for item in crops.values()
    ):
        raise RuntimeError("Macro sources do not match the six final renders")
    rnd = review["round"]
    score = f"{weighted:.2f}" if weighted == round(weighted, 2) else str(weighted.normalize())
    return dict(
        id="huntsman-modular",
        assetId=DATA["asset_id"],
        heroKey="huntsman",
        fighterKey=KEY,
        fighterName=KEY,
        role="sidekick",
        reviewStatus="approved",
        reviewedBy=f"blind-qa-r{rnd}-ship-{score}",
        reviewedAt=review["reviewedAt"],
        ueRoot=ROOT,
        ueLevel=doc["level"],
        skins=[v["label"] for v in DATA["skins"].values()],
        reviewNote=(
            "Little Red's Huntsman. UE 5.9 MetaHuman Body LOD0 and Head LOD1 with a welded collar, "
            "Lookdev_UHM skin and Burley SSS. Procedural Hair Cards, simulated kaftan, separate winter "
            "mantle and uncapped camp outfit. Seven 24 fps Fab clips. Right-hand axe socket, contact at f7, "
            "CPD 12/13/14, 71.999 UU on Marmoreal at 55 degrees. Blender and UE audits PASS, "
            f"zero missing packages. Blind AAA R{rnd} SHIP {score}/10, zero P0."
        ),
    )


def catalogued(text, entry):
    obj = json.loads(text)
    nl = "\r\n" if "\r\n" in text else "\n"
    for row in obj["models"]:
        if row.get("fighterKey") == KEY or row.get("assetId") == DATA["asset_id"]:
            if row == entry:
                return text
            raise RuntimeError("Conflicting Huntsman catalogue entry")
    pos = text.rfind("]")
    if pos < 0 or text[:pos].rstrip()[-1] != "}":
        raise RuntimeError("Unrecognized model list")
    cut = len(text[:pos].rstrip())
    out = text[:cut] + "," + nl + "    " + indent(entry, nl) + text[cut:]
    obj["models"].append(entry)
    # Preserve a newer catalogue date written by a parallel editor.
    if date.fromisoformat(obj["updatedAt"]) < date.fromisoformat(entry["reviewedAt"]):
        obj["updatedAt"] = entry["reviewedAt"]
        out = re.sub(r'(?m)^  "updatedAt": "[0-9-]+",', '  "updatedAt": "' + obj["updatedAt"] + '",', out, count=1)
    if json.loads(out) != obj:
        raise RuntimeError("Catalogue edit exceeded the requested change")
    return out


def update(path, transform, check):
    for _ in range(5):
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
        result = transform(text)
        if result == text:
            print("Verified", path)
            return
        if check:
            raise RuntimeError(f"{path}: outdated")
        output = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + result.encode("utf-8")
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".huntsman-", delete=False) as tmp:
            tmp.write(output)
        try:
            if path.read_bytes() != raw:
                continue
            os.replace(tmp.name, path)
            print("Updated", path)
            return
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    raise RuntimeError(f"Concurrent edits to {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = read_json("contract/ue_manifest.json")
    verify_content(manifest)
    verify_board()
    update(REGISTRY, lambda t: registered(t, manifest), args.check)
    if not args.check:
        link_previews()
        link_master()
    if args.approve:
        if delivery_checksums() != read_json("work/ue5_qa_audit.json")["delivery"]:
            raise RuntimeError("Local content changed after the UE audit")
        row = approval(manifest)
        update(CATALOG, lambda t: catalogued(t, row), args.check)
