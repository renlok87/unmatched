"""Project a swept radial bound onto all occupied spaces and straight board edges."""

from red_output import write_text
import hashlib
import json
import math
from itertools import combinations

from red_registry import REPO, WORK, load

BOARDS = ("Marmoreal", "Sarpedon")


def path_distance(a, b, point):
    x, y = a
    dx, dy = b[0] - x, b[1] - y
    px, py = point[0] - x, point[1] - y
    t = min(1.0, max(0.0, (dx * px + dy * py) / (dx * dx + dy * dy)))
    return math.hypot(px - t * dx, py - t * dy)


def layout(board):
    path = REPO / f"unreal/Unmatched/Config/Bench/S08Bench{board}-Huntsman.json"
    raw = json.loads(path.read_bytes())["raw"]
    game = json.loads(raw["data"]["gameState"]["state"])
    frame = game["boardState"]["layoutFrame"]
    factor = frame["uuPerPx"]
    cells = {
        (c["x"], c["y"]): c
        for row in game["boardState"]["cells"]
        for c in row
        if c.get("layout") and c.get("spaceId")
    }
    coords = {c["spaceId"]: tuple(c["layout"][k] * factor for k in ("x", "y")) for c in cells.values()}
    links = set()
    for c in cells.values():
        for link in c["links"]:
            d = cells[link["x"], link["y"]]
            links.add(tuple(sorted([c["spaceId"], d["spaceId"]])))
    occupied = {}
    for f in game["fighters"]:
        pos = f["position"]
        occupied[f["id"]] = cells[pos["x"], pos["y"]]["spaceId"]
    if len(coords) != len(cells) or len(occupied) != 6 or "f-1-hero" not in occupied:
        raise ValueError("Inconsistent board fixture")
    topology = json.loads(
        (REPO / f"backend/prisma/fixtures/boards/{board.lower()}.topology.json").read_bytes()
    )
    canonical = {
        s["id"]: tuple(s["layout"][k] * topology["uuPerPx"] for k in ("x", "y")) for s in topology["spaces"]
    }
    canonical_links = {
        tuple(sorted([s["id"], target])) for s in topology["spaces"] for target in s["links"]
    }
    if coords != canonical or links != canonical_links:
        raise ValueError("Bench diverges from the board topology")
    near, a, b = min((math.dist(coords[i], coords[j]), i, j) for i, j in combinations(sorted(coords), 2))
    side, i, j, k = min(
        (path_distance(coords[x], coords[y], coords[z]), x, y, z)
        for x, y in links
        for z in coords
        if z not in (x, y)
    )
    center = coords[occupied["f-1-hero"]]
    target, fighter = min(
        (math.dist(coords[cell], center), f) for f, cell in occupied.items() if f != "f-1-hero"
    )
    return {
        "cells": len(coords),
        "cell_pairs": math.comb(len(coords), 2),
        "edges": len(links),
        "edge_to_cell_cases": len(links) * (len(coords) - 2),
        "min_pitch_uu": round(near, 4),
        "closest_pair": [a, b],
        "nearest_other_center_from_path_uu": round(side, 4),
        "tightest_pass": {"edge": [i, j], "other": k},
        "fixture_nearest": {"fighter": fighter, "distance_uu": round(target, 4)},
        "layout_sha256": hashlib.sha256(
            json.dumps([coords, sorted(links)], sort_keys=True).encode()
        ).hexdigest(),
    }


def contact_bounds(sweep, scale):
    """Independent phase, any yaw, equal anchors and scale for the two characters."""
    windows = sweep["drape"]["prop_envelope_cm"]
    all_extents = {k: v["radial_extent_cm"] for k, v in sweep["clips"].items()}
    if windows.keys() != {"LungeAttack", "HitReact", "DefenseBlock", "DeathSettle"}:
        raise ValueError("Invalid reaction envelopes")
    for clip, shape in windows.items():
        if not shape or abs(max(shape.values()) - all_extents[clip]["Axe"]) > 0.001:
            raise ValueError("Incomplete prop slab coverage")
    result = {}
    for key in ("HitReact", "DefenseBlock", "DeathSettle"):
        a, b = windows["LungeAttack"], windows[key]
        # Include every visible module pairing. A single pair of large
        # silhouettes requires a tighter, height-aware bound on Sarpedon.
        other = max(
            (r + s) * scale
            for m, r in all_extents["LungeAttack"].items()
            for n, s in all_extents[key].items()
            if (m, n) != ("Axe", "Axe")
        )
        matching = max(((a[z] + b[z]) * scale for z in a.keys() & b.keys()), default=0)
        # Reserve 0.001 UU for decimal roundoff in the stored radii and pitch.
        result[key] = round(max(other, matching) + 0.001, 5)
    return result


def evaluate():
    sweep = load("interframe_qa.json")
    blend = load("blend_qa_audit.json")
    if sweep["status"] != "PASS" or blend["status"] != "PASS" or sweep["samples"] != 839:
        raise ValueError("No complete sweep")
    scale = float(blend["modular_scale"])
    radii = {}
    for clip, record in sweep["clips"].items():
        radial = record["radial_extent_cm"]
        part = max(radial, key=radial.get)
        radii[clip] = {"max_radius_uu": round(radial[part] * scale, 4), "outermost": part}
    pedestal = max(v["radial_extent_cm"]["Pedestal"] for v in sweep["clips"].values()) * scale
    full = max(v["max_radius_uu"] for v in radii.values())
    walk = max(radii[k]["max_radius_uu"] for k in ("WalkCycle", "Idle"))
    idle = radii["Idle"]["max_radius_uu"]
    reach = contact_bounds(sweep, scale)
    layouts = {}
    for board in BOARDS:
        data = layout(board)
        pitch, path = data["min_pitch_uu"], data["nearest_other_center_from_path_uu"]
        # Positive distances disprove an intersection for every pair of yaw angles,
        # independent of interpolation speed along the horizontal board edge.
        bounds = dict(
            idle_vs_equal_idle=pitch - 2 * idle,
            each_clip_vs_equal_pedestal=pitch - full - pedestal,
            each_clip_vs_equal_idle=pitch - full - idle,
            moving_figure_vs_equal_idle=path - walk - idle,
            moving_pedestal_vs_equal_pedestal=path - 2 * pedestal,
            moving_figure_vs_equal_pedestal=path - walk - pedestal,
            max_clip_vs_fixture_neighbor_with_equal_idle_radius=data["fixture_nearest"]["distance_uu"]
            - full
            - idle,
        )
        for reaction, extent in reach.items():
            bounds[f"lunge_vs_equal_{reaction}"] = pitch - extent
        data["lower_bounds_uu"] = {k: round(v, 4) for k, v in bounds.items()}
        if min(bounds.values()) <= 0:
            raise ValueError((board, "Bounding circles alone cannot rule out overlap", bounds))
        layouts[board] = data
    return {
        "status": "PASS",
        "scope": "Bounding circles for all visible modules including props, sampled at 96 Hz. One moving piece against an equal idle disc, plus a matched Little Red lunge and reaction at distinct cell centres with arbitrary orientation and phase. No VFX, opposing lunges, simultaneous travel, or assumptions about other characters.",
        "master_sha256": sweep["master_sha256"],
        "scale": scale,
        "pedestal_radius_uu": round(pedestal, 4),
        "clip_envelopes": radii,
        "contact_pair_reach_uu": reach,
        "layouts": layouts,
    }


if __name__ == "__main__":
    proof = evaluate()
    write_text(
        (WORK / "board_clearance.json"), json.dumps(proof, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        "Verified projected board clearances",
        {k: v["lower_bounds_uu"] for k, v in proof["layouts"].items()},
    )
