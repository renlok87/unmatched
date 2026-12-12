"""Validate the lightweight Genie as a distinct runtime asset, independent of the studio budget."""

import hashlib
import json
import sys
import thegenie_contract as pc

sys.path.insert(0, str(pc.ROOT / "tools/art/acceptance"))
import metahuman_budget

COOK = pc.ROOT / "unreal/Unmatched/Config/DefaultGame.ini"
FOLDERS = ("Animations", "Board", "Materials", "Textures")
MANIFEST = pc.BASE / "contract/board_manifest.json"


def cook_config(raw):
    line = b'+DirectoriesToAlwaysCook=(Path="/Game/PipelineCandidates/TheGenie/HPLD")'
    assert raw.count(line) == 1
    rows = [f'+DirectoriesToAlwaysCook=(Path="{pc.UE}/{name}")'.encode() for name in FOLDERS]
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    actual = [x for x in raw.splitlines() if pc.UE.encode() in x]
    if actual:
        assert actual == rows, actual
        return raw
    return raw.replace(line, eol.join([line, *rows]))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(name):
    return json.loads((pc.WORK / (name + ".json")).read_bytes())


def gate(check_local=False):
    if not __debug__:
        raise RuntimeError("Enable validation assertions")
    mod = pc.board_block()
    build = report("board_build")
    audit = report("board_unreal")
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["meshes"] == pc.GAME_MESHES
    assert build["status"] == audit["status"] == "PASS"
    assert manifest["board_sha256"] == build["board_sha256"] == audit["board_sha256"]
    assert manifest["fbx_sha256"] == build["fbx_sha256"] and set(build["fbx_sha256"]) == set(pc.GAME_MESHES)
    assert set(audit["meshes"]) == set(pc.GAME_MESHES) == set(build["meshes"])
    signature = json.dumps(mod, sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert audit["runtime_sha256"] == hashlib.sha256(signature.encode()).hexdigest()
    assert audit["packages"] == pc.board_packages()
    assert len(pc.refs(mod)) == audit["dependencies"]
    assert audit["reference_pose"]["bones"] == 69 and audit["reference_pose"]["max_delta_cm"] < 0.001
    assert audit["sockets"]["max_error_cm"] <= 0.05 and audit["runtime"]["cpd_12_13_14_written"]
    assert audit["contact_frame"] == 7 and audit["motion_readback"]["samples"] == 251
    assert set(build["clips"]) == set(pc.SPEC["animation_library"]["clips"])
    for row in build["clips"].values():
        assert row["spout_gap_mm"] < 3 and row["max_prop_drift_cm"] <= 0.05
        assert not any(v for k, v in row.items() if k.endswith("_intersections"))
    assert build["lamp_contact"] > 0 and build["clips"]["Idle"]["clearance_mm"] > 7
    spec = {**pc.SPEC, "skins": mod["skins"]}
    counts = metahuman_budget.evaluate(spec, audit["meshes"])
    exported = metahuman_budget.evaluate(spec, build["meshes"])
    for hero, stats in audit["meshes"].items():
        assert (
            stats["lods"] == 1
            and 0.98 * build["meshes"][hero]["tris"] <= stats["triangles"] <= build["meshes"][hero]["tris"]
        )
    for key, n in counts["triangles_by_skin"].items():
        row = audit["skins"][key]
        assert row == dict(figure=n, base=counts["base"], visible_triangles=n + counts["base"])
        total = exported["triangles_by_skin"][key] + exported["base"]
        assert row["visible_triangles"] <= total == build["triangles_including_base"][key] <= 45000
    if check_local:
        assert digest(pc.WORK / "TheGenie_Board.blend") == manifest["board_sha256"]
        assert digest(pc.WORK / "thegenie_dressed_master.blend") == build["master_sha256"]
        for key, path in pc.GAME_MESHES.items():
            assert (
                digest(pc.BASE / "export/board/fbx" / (path.split("/")[-1] + ".fbx"))
                == manifest["fbx_sha256"][key]
            )
    return mod


if __name__ == "__main__":
    mod = gate("--local" in sys.argv)
    raw = COOK.read_bytes()
    assert cook_config(raw) == raw
    assert metahuman_budget.measure(pc.BASE)["triangles_by_skin"] == {
        k: v["figure"] for k, v in report("board_unreal")["skins"].items()
    }
    import verify_voice

    verify_voice.validate()
    levels = report("voice_levels")
    voice = report("voice_readback")["clips"]
    assert set(levels) == set(voice)
    for name, row in levels.items():
        assert (
            row["ue_pcm_sha256"] == voice[name]["ue_pcm_sha256"]
            and -21 <= row["lufs"] <= -17
            and row["peak_db"] < 0
            and abs(row["delta_lufs"]) <= 1
        )
    arena = report("board_marmoreal")
    assert arena["status"] == report("board_studio")["status"] == "OK"
    assert (
        arena["camera_deg"] == 55
        and not arena["saved_s08_arena"]
        and arena["map_sha256_before"] == arena["map_sha256_after"]
    )
    if "--release" in sys.argv:
        review = report("board_review")
        audit = report("board_unreal")
        assert review["board_sha256"] == audit["board_sha256"]
        assert review["renders"] == {name: digest(pc.BASE / "board/renders" / name) for name in pc.RENDERS}
        cook = report("game_cook")
        match = report("game_bench")
        assert cook["status"] == match["status"] == "PASS" and cook["exe_sha256"] == match["exe_sha256"]
        assert cook["runtime_sha256"] == match["runtime_sha256"] == audit["runtime_sha256"]
        assert cook["studio_meshes"] == 0 and cook["meshes"] == 17 and cook["voice_packages"] == 42
        assert {s["skin"] for s in match["results"]} == set(audit["skins"])
        for run in match["results"]:
            still = pc.BASE / "board/client" / (run["skin"] + ".png")
            assert digest(still) == run["frame_sha256"]["bench-K2x2.5-Idle-f15-1920x1080.png"]
    print("PASS", report("board_unreal")["skins"])
