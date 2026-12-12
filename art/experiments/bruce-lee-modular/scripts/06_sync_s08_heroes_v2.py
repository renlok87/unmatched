"""Synchronise exactly one fighter's modular object, with no full-file JSON rewrite."""

from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from ensemble import ROOT, SPEC, UE_ROOT, SHOTS, SKINS, modular, mesh_index, fitting

WORK = ROOT / "work"
PROJECT = ROOT.parents[2] / "unreal/Unmatched"
REGISTRY = PROJECT / "Config/Heroes/S08HeroesV2.json"


def read(name):
    return json.loads((WORK / name).read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(test, reason):
    if not test:
        raise ValueError(reason)


def packages(node):
    if isinstance(node, dict):
        for child in node.values():
            yield from packages(child)
    elif isinstance(node, list):
        for child in node:
            yield from packages(child)
    elif isinstance(node, str) and node.startswith("/"):
        yield node


def verified_studio():
    audit = mesh_index(read("blend_qa_audit.json"))
    fitting(audit)
    check(
        audit["status"] == "PASS" and audit["p0"] == 0 and audit["collision_frames"] == 0, "Blender blockers"
    )
    made = read("ue5_import_audit.json")
    table = read("marmoreal_board_audit.json")
    check(made["status"] == table["status"] == "OK", "Incomplete live captures")
    check(
        made["blend_sha256"] == sha(WORK / "blend_qa_audit.json")
        and table["import_sha256"] == sha(WORK / "ue5_import_audit.json"),
        "Stale export",
    )
    check(not table["saved_s08_arena"] and abs(table["pitch_deg"] - 55) < 0.001, "Wrong board")
    check(
        made["protected_before"]
        == made["protected_after"]
        == table["protected_before"]
        == table["protected_after"],
        "Protected file changed during capture",
    )
    digests = {**made["plate_sha256"], **table["plate_sha256"]}
    check(digests == {k: sha(ROOT / "renders" / k) for k in SHOTS}, "Plate mismatch")
    for key, slots in made["slots"].items():
        check(sorted(audit["meshes"][key]["slots"]) == sorted(slots), "Imported slots " + key)
        audit["meshes"][key]["slots"] = slots
    result = modular(audit)
    check(result == read("modular.json") and [s["id"] for s in result["skins"]] == SKINS, "Skin contract")
    for p in set(packages(result)):
        check(p.startswith(UE_ROOT + "/") and ".." not in p, "External reference " + p)
        f = PROJECT / "Content" / (p.removeprefix("/Game/") + ".uasset")
        check(f.is_file() and f.stat().st_size > 512, "Missing " + p)
    return result


def verified_block():
    from match_manifest import MANIFEST, published_board

    studio = verified_studio()
    if not MANIFEST.exists() and not (WORK / "board_unreal.json").exists():
        check(
            not (PROJECT / "Content/Experiments/BruceLeeModular/Board").exists(), "Unaudited game mesh folder"
        )
        return studio
    result = published_board()
    check(result["clips"] == studio["clips"], "Board animation mismatch")
    for p in set(packages(result)):
        check(
            p.startswith(UE_ROOT + "/")
            and ".." not in p
            and (PROJECT / "Content" / (p[6:] + ".uasset")).is_file(),
            p,
        )
    return result


def replace_block(data, block):
    """Preserve the original whitespace, EOLs and every other field, even in a dirty checkout."""
    text = data.decode("utf8")
    eol = "\r\n" if "\r\n" in text else "\n"
    expected = json.loads(text)
    candidates = [f for f in expected["fighters"] if f.get("key") == SPEC["hero_key"]]
    check(len(candidates) == 1, "Expected a single BruceLee entry")
    target = candidates[0]
    for k, v in {
        "isHero": True,
        "artHubAssetId": SPEC["asset_id"],
        "ownerHeroSlug": SPEC["ownerHeroSlug"],
        "budgetUU": SPEC["budgetUU"],
        "budgetMinUU": SPEC["budgetRangeUU"][0],
        "budgetMaxUU": SPEC["budgetRangeUU"][1],
        "idleSeconds": 2.5,
        "lungeContactFrame": 7,
        "hitType": SPEC["hitType"],
    }.items():
        check(target[k] == v, "Fighter metadata changed: " + k)
    if target.get("modular") == block:
        return data
    decoder = json.JSONDecoder()
    anchor = re.search(r'(?m)^    \{(?=\r?\n      "fighterName": "Bruce Lee",)', text)
    check(anchor is not None, "Unknown registry formatting")
    start = anchor.end() - 1
    old, end = decoder.raw_decode(text, start)
    check(old == target, "Ambiguous row")
    replacement = json.dumps(block, ensure_ascii=False, indent=2).replace("\n", eol + "      ")
    if "modular" in old:
        key = re.search(r'"modular"\s*:\s*(?=\{)', text[start:end])
        check(key is not None, "Expected a modular object")
        start += key.end()
        previous, end = decoder.raw_decode(text, start)
        check(previous == old["modular"], "Ambiguous modular object")
    else:
        start = end = len(text[: end - 1].rstrip())
        replacement = "," + eol + '      "modular": ' + replacement
    updated = text[:start] + replacement + text[end:]
    target["modular"] = block
    check(json.loads(updated) == expected, "Update changed unrelated data")
    return updated.encode("utf8")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on registry drift without writing")
    args = parser.parse_args()
    old = REGISTRY.read_bytes()
    block = verified_block()
    new = replace_block(old, block)
    if new != old:
        check(not args.check, "The BruceLee modular object is stale")
        with tempfile.NamedTemporaryFile(dir=REGISTRY.parent, prefix=".BruceLee-", delete=False) as swap:
            swap.write(new)
        try:
            check(REGISTRY.read_bytes() == old, "The shared registry changed concurrently. Retry")
            os.replace(swap.name, REGISTRY)
        finally:
            Path(swap.name).unlink(missing_ok=True)
    print(
        "BruceLee", len(set(packages(block))), "local paths, scale", SPEC["budgetUU"] / block["boundsTopUU"]
    )


if __name__ == "__main__":
    main()
