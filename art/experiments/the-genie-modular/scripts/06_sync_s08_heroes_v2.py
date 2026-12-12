"""Update only TheGenie.modular. No reserialization of adjacent fighter records."""

import json
import os
import re
import sys
import thegenie_contract as pc


def updated(raw, mod):
    text = raw.decode("utf-8")
    (where,) = re.finditer(r'"key"\s*:\s*"TheGenie"', text)
    start = text.rindex("{", 0, where.start())
    record, end = json.JSONDecoder().raw_decode(text, start)
    registry = json.loads(text)
    (row,) = [f for f in registry["fighters"] if f["key"] == "TheGenie"]
    if (
        record != row
        or row["artHubAssetId"] != pc.SPEC["asset_id"]
        or not row["isHero"]
        or row["ownerHeroSlug"] != "the-genie"
    ):
        raise ValueError("Wrong TheGenie record")
    assert row["lungeContactFrame"] == 7 and abs(row["idleSeconds"] - 60 / 24) < 1e-6
    assert row["hitType"] == "MAGIC" and row["budgetUU"] == pc.SPEC["budgetUU"]
    if record.get("modular") == mod:
        return raw
    newline = "\r\n" if "\r\n" in text else "\n"
    chunk = json.dumps(mod, ensure_ascii=False, indent=2).replace("\n", newline + "      ")
    if "modular" in row:
        if not row["modular"]["bodyMeshPath"].startswith(pc.UE + "/"):
            raise ValueError("Unrecognized existing modular entry")
        field = re.search(r'"modular"\s*:\s*', text[start:end])
        lo = start + field.end()
        _, hi = json.JSONDecoder().raw_decode(text, lo)
    else:
        lo = hi = len(text[: end - 1].rstrip())
        chunk = "," + newline + '      "modular": ' + chunk
    result = text[:lo] + chunk + text[hi:]
    row["modular"] = mod
    assert json.loads(result) == registry
    return result.encode("utf8")


def main():
    report = json.loads((pc.WORK / "ue5_import_audit.json").read_text())
    if report.get("status") != "OK" or abs(report["fwd_yaw"]) > 0.25:
        raise RuntimeError("Import did not verify canonical +X facing")
    from board_check import gate

    mod = gate()
    paths = pc.refs(mod)
    content = pc.ROOT / "unreal/Unmatched/Content"
    missing = [p for p in paths if not (content / (p[len("/Game/") :] + ".uasset")).is_file()]
    if missing:
        raise FileNotFoundError(missing)
    for name in pc.RENDERS:
        if not (pc.BASE / "renders" / name).is_file():
            raise FileNotFoundError(name)
    before = pc.REGISTRY.read_bytes()
    after = updated(before, mod)
    assert updated(after, mod) == after
    if after != before:
        if "--check" in sys.argv:
            raise RuntimeError("The registry is out of sync")
        preserve = pc.BASE / "scratch" / "registry.original"
        if not preserve.exists():
            preserve.write_bytes(before)
        tmp = pc.BASE / "scratch" / "registry.new"
        tmp.write_bytes(after)
        if before != pc.REGISTRY.read_bytes():
            raise RuntimeError("Concurrent edit to S08HeroesV2.json")
        os.replace(tmp, pc.REGISTRY)
    print(f"TheGenie registry, {len(paths)} unique paths, missing 0")


if __name__ == "__main__":
    main()
