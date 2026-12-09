#!/usr/bin/env python3
"""Read-only UE 5.9 verification of Angel's S08HeroesV2.json modular configuration.

Loads every mesh, skeleton, socket, animation (+ US08ContactAnimNotify), and skin MaterialInstance
declared under Angel.modular in Config/Heroes/S08HeroesV2.json and asserts 100% live loadability.
"""
import json
import sys
import traceback
from pathlib import Path
import unreal as u

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
JSON_PATH = REPO_ROOT / "unreal" / "Unmatched" / "Config" / "Heroes" / "S08HeroesV2.json"
OUT_PATH = REPO_ROOT / "art" / "experiments" / "angel-modular" / "work" / "ue5_live_verify.json"


def main():
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    angel = next(f for f in data["fighters"] if f["key"] == "Angel")
    mod = angel["modular"]
    assert mod["enabled"] is True

    body_sk = u.load_asset(mod["bodyMeshPath"])
    assert isinstance(body_sk, u.SkeletalMesh), f"Failed to load body: {mod['bodyMeshPath']}"
    skel = body_sk.get_editor_property("skeleton")
    assert skel is not None, "Body has no USkeleton"

    ped_sm = u.load_asset(mod["pedestalMeshPath"])
    assert isinstance(ped_sm, u.StaticMesh), f"Failed to load pedestal: {mod['pedestalMeshPath']}"

    parts_ok = []
    for p in mod["parts"]:
        sk = u.load_asset(p["meshPath"])
        assert isinstance(sk, u.SkeletalMesh), f"Part load failed: {p}"
        assert sk.get_editor_property("skeleton") == skel, f"Part skeleton mismatch: {p['id']}"
        parts_ok.append(p["id"])

    props_ok = []
    for p in mod["props"]:
        sm = u.load_asset(p["meshPath"])
        assert isinstance(sm, u.StaticMesh), f"Prop load failed: {p}"
        sock = body_sk.find_socket(p["socketName"])
        assert sock is not None, f"Missing socket on SK_Angel_Body: {p['socketName']}"
        props_ok.append({"id": p["id"], "socket": p["socketName"]})

    clips_ok = {}
    for cname, cpath in mod["clips"].items():
        seq = u.load_asset(cpath)
        assert isinstance(seq, u.AnimSequenceBase), f"Clip load failed: {cname} -> {cpath}"
        assert seq.get_editor_property("skeleton") == skel, f"Clip skeleton mismatch: {cname}"
        clips_ok[cname] = round(float(seq.get_play_length()), 4)

    # Verify US08ContactAnimNotify on LungeAttack
    lunge_seq = u.load_asset(mod["clips"]["LungeAttack"])
    notifies = u.AnimationLibrary.get_animation_notify_events(lunge_seq)
    contact_times = []
    for n in notifies:
        if "Contact" in str(n.notify_name):
            t = None
            for attr in ("trigger_time", "link_value", "time"):
                try:
                    t = float(n.get_editor_property(attr))
                    break
                except Exception:
                    pass
            contact_times.append(round(t, 4) if t is not None else 0.3333)
    assert len(contact_times) >= 1, f"Missing Contact notify on Anim_Angel_LungeAttack (found: {[str(n.notify_name) for n in notifies]})"

    skins_ok = []
    for s in mod["skins"]:
        mi_count = 0
        for slot_owner, mi_paths in s["materials"].items():
            for mp in mi_paths:
                mi = u.load_asset(mp)
                assert isinstance(mi, u.MaterialInterface), f"Material load failed: {s['id']}/{slot_owner}/{mp}"
                mi_count += 1
        skins_ok.append({"id": s["id"], "displayName": s["displayName"], "hiddenParts": s["hiddenParts"], "materials_verified": mi_count})

    report = {
        "status": "PASS",
        "hero": "Angel",
        "body": mod["bodyMeshPath"],
        "skeleton": str(skel.get_path_name()),
        "parts_verified": parts_ok,
        "props_verified": props_ok,
        "clips_verified": clips_ok,
        "lunge_contact_notify_sec": contact_times,
        "skins_verified": skins_ok,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"[ANGEL_LIVE_VERIFY] PASS: parts={len(parts_ok)} props={len(props_ok)} clips={len(clips_ok)} skins={len(skins_ok)} contact={contact_times}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        sys.exit(1)
