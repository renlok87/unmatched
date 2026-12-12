"""Checks shared by the Blender export, cold UE readback and release registration."""

import hashlib
import json
from pathlib import Path
import re

from board_budget import OMIT
from lookdev import DATA

PARTS = {m["id"] for m in DATA["modules"]}
CLIPS = DATA["animation_library"]["clips"]
SKINS = DATA["skins"]
MAX_TOTAL = 45_000
MAX_BASE = 2_500


def require(condition, message):
    if not condition:
        raise ValueError(message)


def runtime_hash(spec):
    # Object key order and checkout line endings are irrelevant. Array order
    # matters: swapping two valid material names changes their section targets.
    payload = json.dumps(spec, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def clearance(check, digest):
    samples = {k: 2 * spec["frames"] + 1 for k, spec in CLIPS.items()}
    require(
        check["status"] == "PASS"
        and not check["overlaps"]
        and check["fps"] == 24
        and check["samples"] == samples
        and check["interpolated_midpoints"] == {k: n // 2 for k, n in samples.items()}
        and sorted(check["modules"]) == sorted(PARTS - {"Axe"})
        and check["master_sha256"] == digest,
        "Stale or incomplete animated wardrobe clearance",
    )


def poses(actions, height):
    require(set(actions) == set(CLIPS) and set(height) == set(SKINS), "Missing animation or outfit")
    for key, value in height.items():
        require(DATA["budgetMinUU"] <= value <= DATA["budgetMaxUU"], f"Figure bounds: {key}")
    for name, a in actions.items():
        frames = CLIPS[name]["frames"]
        hits = a["triangle_intersections"]
        require(
            a["frames"] == frames
            and a["samples"] == frames + 1
            and set(hits) == {"Coat-Trousers", "ShirtVest-Trousers", "Coat-Gear", "Body-Gear", "Bracers-Gear"}
            and not any(hits.values()),
            f"Incomplete or intersecting animation: {name}",
        )
        require(
            a["min_grounded_vertices_per_boot"] >= 6
            and 0 < a["max_sole_radius_cm"] <= 51.3
            and len(a["sole_min_cm"]) == len(a["sole_max_cm"]) == 2
            and all(abs(z - 21) <= 0.01 for z in a["sole_min_cm"] + a["sole_max_cm"])
            and a["grip_edge_clearance_mm"] >= 0
            and a["prop_min_z_cm"] > 21,
            f"Invalid pose: {name}",
        )


def geometry(meshes, studio):
    """Match channel order to the master and require weight data for every skinned part."""
    require(
        set(meshes) == PARTS and studio["status"] == "PASS" and studio["p0"] == 0,
        "Missing game parts or unapproved studio mesh",
    )
    original = {}
    for module in DATA["modules"]:
        part, key = module["id"], module["mesh"]
        source, m = studio["meshes"][key], meshes[part]
        original[part] = source["triangles"]
        require(
            type(m["triangles"]) is int
            and 0 < m["polys"] == m["triangles"] == sum(m["sections"].values()) < original[part]
            and all(type(n) is int and n > 0 for n in m["sections"].values())
            and len(m["materials"]) == len(m["sections"])
            and set(m["sections"]) == set(m["materials"])
            and m["uv_layers"] == source["uv_layers"]
            and m["ngons"] == m["nonfinite_uv"] == m["nan_verts"] == 0,
            f"Invalid game geometry or UV channels: {part}",
        )
        if key.startswith("SK_"):
            require(
                m.get("zero_weight_verts") == m.get("invalid_bone_groups") == 0
                and 1 <= m.get("max_bone_influences", 0) <= 4
                and 0 <= m.get("maximum_weight_error", -1) <= 0.0001,
                f"Invalid or missing skin weights: {part}",
            )
    return original


def build_result(build, master, contacts, studio):
    require(
        build["status"] == master["status"] == "PASS"
        and build["source_sha256"] == master["sha256"]
        and build["bones"] == master["bones"] == 69,
        "Game geometry must come from the approved rig",
    )
    clearance(contacts, build["board_sha256"])
    poses(build["actions"], build["height_uu"])
    meshes, files = build["meshes"], build["fbx_sha256"]
    require(
        set(meshes) == set(files) == PARTS
        and len(set(files.values())) == len(PARTS)
        and all(re.fullmatch("[0-9a-f]{64}", v) for v in (*files.values(), build["board_sha256"])),
        "Incomplete game mesh export",
    )
    originals = geometry(meshes, studio)
    base = meshes["Pedestal"]
    require(
        base["min_z_cm"] == 0 and base["max_z_cm"] == 21 and 0 < base["triangles"] <= MAX_BASE, "Invalid pedestal"
    )
    totals = {k: sum(meshes[p]["triangles"] for p in PARTS - set(cfg["hiddenParts"])) for k, cfg in SKINS.items()}
    require(
        totals == build["triangles_including_base"] and max(totals.values()) <= MAX_TOTAL,
        "Blender triangle totals disagree with the visible outfits or exceed the budget",
    )
    return originals


def layout(doc, manifest):
    require(set(manifest) == {"meshes", "slots", "board_sha256", "fbx_sha256"}, "Unexpected board manifest fields")
    require(
        set(manifest["slots"]) == set(manifest["meshes"]) == set(doc["meshes"]) == set(doc["slots"]) == PARTS,
        "Incomplete game wardrobe",
    )
    for name, path in manifest["meshes"].items():
        expected = doc["ueRoot"] + "/Board/" + Path(doc["meshes"][name]).name + "_Board"
        slots = manifest["slots"][name]
        used = set(doc["slots"][name]) - set(OMIT.get(name, ()))
        require(
            path == expected and slots and len(slots) == len(used) and set(slots) == used,
            f"Unexpected game mesh or material slots for {name}",
        )


def readback(report, build, manifest, spec, studio, originals):
    require(
        report["status"] == "PASS"
        and report["source_sha256"] == build["source_sha256"]
        and report["board_sha256"] == build["board_sha256"] == manifest["board_sha256"]
        and manifest["fbx_sha256"] == build["fbx_sha256"],
        "Game audits belong to different builds",
    )
    require(report["runtime_sha256"] == runtime_hash(spec), "Game registration differs from the tested UE layout")
    ref, socket = report["reference_pose"], report["socket"]
    require(
        report["skeleton"] == studio["skeleton"]
        and ref["bones"] == socket["bones_count"] == 69
        and 0 <= ref["max_delta_cm"] < 0.001
        and 0 <= ref["max_basis_error"] < 0.0001
        and 0 <= ref["max_scale_error"] < 0.0001,
        "Invalid game skeleton or reference pose",
    )
    hand = socket["sockets"]["Socket_HandR_Axe"]
    require(
        hand["parent_bone"] == "hand_r"
        and 0 <= hand["live_readback_error_cm"] <= socket["max_error_cm"] <= 0.0001
        and all(0 <= report["axes"][k] <= 0.00001 for k in ("direction_error", "up_error")),
        "Invalid game socket or orientation",
    )
    require(not report["dependencies"]["foreign_game_references"], "Foreign game reference")
    meshes = report["meshes"]
    worn = report["wardrobe"]["skins_tested"]
    require(set(meshes) == PARTS and set(worn) == set(report["skins"]) == set(SKINS), "Incomplete UE wardrobe")
    for name, m in meshes.items():
        source = build["meshes"][name]
        require(
            m["lods"] == 1
            and m["sections"] == len(manifest["slots"][name])
            and set(source["materials"]) == set(manifest["slots"][name])
            and 0.975 * source["triangles"]
            <= m["triangles"]
            <= m["blender_triangles"]
            == source["triangles"]
            < m["original_triangles"]
            == originals[name],
            f"Invalid UE mesh or triangle count: {name}",
        )
    bound = sum(m["sections"] for m in meshes.values())
    for name, cfg in SKINS.items():
        row = report["skins"][name]
        hidden = set(cfg["hiddenParts"])
        visible = PARTS - hidden
        require(
            worn[name]["slots_bound"] == bound
            and sorted(worn[name]["visible"]) == sorted(visible)
            and sorted(worn[name]["hidden"]) == sorted(hidden),
            f"Wardrobe readback mismatch: {name}",
        )
        total = sum(meshes[p]["triangles"] for p in visible)
        base = meshes["Pedestal"]["triangles"]
        require(
            0 < base == row["base"] <= MAX_BASE
            and 0 < row["figure"] == total - base
            and total == row["visible_triangles"] <= MAX_TOTAL
            and row["original"] == sum(meshes[p]["original_triangles"] for p in visible)
            and row["sections"] == sum(meshes[p]["sections"] for p in visible),
            f"Invalid in-game triangle totals: {name}",
        )
