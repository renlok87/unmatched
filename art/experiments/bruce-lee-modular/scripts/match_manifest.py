"""Describe and authenticate the independent match geometry without changing the studio contract."""

import hashlib
import json
from pathlib import Path

from ensemble import ROOT, UE_ROOT, SPEC, PARTS, SKINS, CLIPS, modular, triangle_budget

WORK = ROOT / "work"
CONTENT = ROOT.parents[2] / "unreal/Unmatched/Content"
HERO = CONTENT / UE_ROOT[6:]
BOARD = UE_ROOT + "/Board"
MANIFEST = ROOT / "contract/board_manifest.json"
MESHES_GAME = {
    row["id"]: BOARD + "/" + row["mesh"].replace("BruceLee_", "BruceLee_Board_") for row in SPEC["modules"]
}
PROFILE = "bruce-lee-board-v1"
MAX_TOTAL = 80000


def require(value, what):
    if not value:
        raise ValueError(what)
    return value


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(name):
    return json.loads((WORK / name).read_bytes())


def packed(data):
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def compose(export, slots):
    """Materials follow UE's live slot names. The dormant high-res outfit stays separate."""
    data = {"bounds_top_uu": export["fit"]["top_cm"], "meshes": {k: {"slots": s} for k, s in slots.items()}}
    result = modular(data)
    result["bodyMeshPath"] = MESHES_GAME["Body"]
    result["pedestalMeshPath"] = MESHES_GAME["Pedestal"]
    for part in result["parts"]:
        part["meshPath"] = MESHES_GAME[part["id"]]
    return result


def check_fit(export):
    require(
        export["status"] == "PASS" and export["p0"] == 0 and export["hero"] == "BruceLee", "DCC board check"
    )
    require(
        export["master"]
        == get("preview_qa.json")["sha256"]
        == json.loads((ROOT / "contract/board_pins.json").read_bytes())["master"],
        "Wrong master",
    )
    require(export["pins_sha256"] == sha(ROOT / "contract/board_pins.json"), "Fitting constraints changed")
    require(
        export["fbx_topology_and_weights"] and set(export["meshes"]) == set(MESHES_GAME), "Incomplete board"
    )
    require(
        len(export["bind_pose"]) == 9
        and all(info["rigid_clusters"] == 69 for info in export["bind_pose"].values()),
        "Skin binding",
    )
    fit = export["fit"]
    require(
        fit["poses"] == 816 and not fit["collisions"] and fit["clips"]["LungeAttack"]["extension_frame"] == 7,
        "Motion test",
    )
    for k, n in {"Tracksuit": 5, "Body": 1, "KungFuPants": 3, "MandarinShirt": 4, "WristWraps": 4}.items():
        topology = fit["topology"][k]
        require(
            not topology["nonmanifold_edges"]
            and len(topology["open_loops"]) == n
            and min(topology["open_loops"]) >= 12,
            k + " seam",
        )
    for k in ["Rest", *CLIPS]:
        measurement = fit["clips"][k]
        expected = 1 if k == "Rest" else 4 * SPEC["animation_library"]["clips"][k]["frames"] + 1
        require(
            measurement["poses"] == expected
            and measurement["min_mm"] >= 209.94
            and measurement["max_support_mm"] <= 210.06
            and measurement["min_pad"] >= 2
            and measurement["slip_mm"] <= 0.25
            and measurement["furthest_radius_mm"] <= 527.1
            and measurement["hand_floor_mm"] > 0
            and (k == "WalkCycle" or measurement["max_floor_mm"] <= 210.1),
            k + " ground contact",
        )
    measured = triangle_budget(export["meshes"])
    require(
        measured == export["budget"]
        and max(measured["peak"], measured["optional_dragon_wraps"]) + measured["base"] <= MAX_TOTAL,
        "Target exceeded",
    )
    return measured


def totals(budget):
    base = budget["base"]
    return {
        k: {"figure": n, "base": base, "visible_triangles": n + base}
        for k, n in budget["triangles_by_skin"].items()
    }


def published_board():
    intro = get("board_blender.json")
    budget = check_fit(intro)
    details = json.loads(MANIFEST.read_bytes())
    report = get("board_unreal.json")
    require(
        details["profile"] == PROFILE
        and details["meshes"] == MESHES_GAME
        and report["status"] == "PASS"
        and report["p0"] == 0,
        "Board approval missing",
    )
    require(
        details["board_sha256"] == report["board_sha256"] == intro["board_sha256"]
        and report["blender_sha256"] == sha(WORK / "board_blender.json")
        and report["manifest_sha256"] == sha(MANIFEST),
        "Stale game export",
    )
    require(
        set(report["meshes"]) == set(MESHES_GAME)
        and report["skins"] == totals(budget)
        and triangle_budget(report["meshes"]) == budget,
        "UE and Blender totals disagree",
    )
    for key, path in MESHES_GAME.items():
        mesh = report["meshes"][key]
        require(
            mesh["triangles"] == intro["meshes"][key]["tris"]
            and mesh["path"] == path
            and mesh["lod_count"] == 1
            and sorted(mesh["slots"]) == sorted(intro["meshes"][key]["slots"]),
            "Changed board mesh " + key,
        )
        require(sha(CONTENT / (path[6:] + ".uasset")) == mesh["sha256"], "Modified board package " + key)
    runtime = compose(intro, {k: m["slots"] for k, m in report["meshes"].items()})
    require(
        runtime == get("board_runtime.json") and report["runtime_sha256"] == packed(runtime),
        "Changed board selection",
    )
    require(
        abs(runtime["boundsTopUU"] * report["scale"] - SPEC["budgetUU"]) < 1e-5
        and report["pedestal_z_cm"] == [0.0, 21.0],
        "Height",
    )
    require(
        report["runtime"]["bones"] == 69
        and report["runtime"]["sockets"]["hand.R"]["live_readback_error_cm"] == 0.0
        and report["runtime"]["cpd_12_13_14_written"]
        and report["clips"]["LungeAttack"]["contact_frame"] == 7
        and set(report["clips"]) == set(CLIPS),
        "UE playback",
    )
    for skin in runtime["skins"]:
        onscreen = set(PARTS) - set(skin["hiddenParts"])
        require(
            skin["id"] in SKINS
            and onscreen == set(report["runtime"]["skins_tested"][skin["id"]]["visible_parts"]),
            "Wrong modules",
        )
    return runtime


def studio_inventory(root):
    """Account for both extra delivery folders by name and hash. Reject any unlisted files."""
    active = {}
    if (root / "Board").exists():
        published_board()
        active.update(
            {
                "Board/" + Path(m["path"]).name + ".uasset": m["sha256"]
                for m in get("board_unreal.json")["meshes"].values()
            }
        )
    if (root / "Audio").exists():
        audio = get("soundwaves.json")
        require(
            audio["status"] == "PASS"
            and audio["source_hash"] == sha(WORK / "foley.json")
            and len(audio["soundwaves"]) == 27,
            "Foley evidence",
        )
        active.update(
            {"Audio/" + name + ".uasset": r["package_sha256"] for name, r in audio["soundwaves"].items()}
        )
    for name, h in active.items():
        require(sha(root / name) == h, name)
    return sorted(p for p in root.rglob("*") if p.is_file() and p.relative_to(root).as_posix() not in active)
