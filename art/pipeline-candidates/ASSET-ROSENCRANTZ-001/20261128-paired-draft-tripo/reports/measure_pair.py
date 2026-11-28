"""Read-only geometry QA for the Tripo Rosencrantz & Guildenstern 1b draft."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


TASK = "0f95072b-c925-4c76-a34d-44aeaa9a0725"
EXPECTED_SHA = "3f90bcba91044b2556d7f13904a36d6ac9c9df089b63ab3b979ccbcde7fadd9e"
HELPER = (
    "art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance"
    "/reproduce/validate_clearance.py"
)
BASE_SLICES = (0.025, 0.060, 0.070)
SOLE_SLICES = (0.075, 0.0775, 0.080, 0.0825)
BOOT_SLICES = (0.085, 0.090, 0.095, 0.100, 0.120)
ABOVE_DECK = 0.075
MIN_MAJOR_AREA = 0.0005
CONTACT_PROBES = (
    ((-0.230, -0.070), (-0.200, 0.014)),
    ((-0.045, -0.070), (-0.075, 0.015)),
    ((0.070, -0.070), (0.100, 0.015)),
    ((0.245, -0.070), (0.216, 0.015)),
)
DECK_PROBES = (
    (-0.140, 0.070), (0.150, 0.070), (-0.140, -0.145), (0.150, -0.145),
    (-0.240, 0.100), (0.240, 0.100), (0.000, 0.000), (0.000, 0.120),
    (0.000, -0.120), (-0.100, 0.080), (0.100, 0.080), (-0.138, 0.150),
    (0.150, 0.150),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def import_helper(repo):
    spec = importlib.util.spec_from_file_location("stock_qa_geometry", repo / HELPER)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def cross_sections(helper, vertices, faces):
    face_heights = vertices[faces, 2]
    low, high = face_heights.min(1), face_heights.max(1)
    measurements = []
    for target in (*BASE_SLICES, *SOLE_SLICES, *BOOT_SLICES):
        sampled, bad_nodes, contours = helper.slice_loops(vertices, faces, low, high, target)
        polygons = [helper.polygon(contour) for contour in contours]
        measured = sorted(
            (polygon for polygon in polygons if polygon["area_m2"] >= MIN_MAJOR_AREA),
            key=lambda polygon: polygon["centroid"][0],
        )
        measurements.append({
            "z": sampled,
            "bad_degree_nodes": bad_nodes,
            "total_closed_loops": len(contours),
            "major_loops": measured,
        })
    return measurements


def point_in_polygon(point, polygon):
    first = polygon
    following = np.roll(polygon, -1, axis=0)
    x, y = point
    crossings = (first[:, 1] > y) != (following[:, 1] > y)
    a, b = first[crossings], following[crossings]
    intersections = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return bool(np.count_nonzero(x < intersections) % 2)


def sample_contacts(helper, vertices, faces):
    triangles = vertices[faces]
    low, high = triangles[:, :, :2].min(1), triangles[:, :, :2].max(1)

    def sample(xy):
        hits = helper.signed_hits(triangles, low, high, xy)
        if len(hits) < 2 or [direction for _, direction in hits[:2]] != [-1, 1]:
            raise ValueError(f"First ray interval cannot be established at {xy}: {hits}")
        return {"xy": xy, "first_solid_interval_z": [hit[0] for hit in hits[:2]], "surface_hits": hits}

    deck = [sample(xy) for xy in DECK_PROBES]
    heights = [entry["first_solid_interval_z"][1] for entry in deck]
    face_heights = triangles[:, :, 2]
    low_z, high_z = face_heights.min(1), face_heights.max(1)
    _, bad_nodes, sole_polygons = helper.slice_loops(vertices, faces, low_z, high_z, 0.080)
    if bad_nodes:
        raise ValueError("Cannot attribute contact points to closed near-deck sole loops")
    foot_results = []
    for index, (toe, heel) in enumerate(CONTACT_PROBES, start=1):
        probes = {}
        for description, xy in (("toe", toe), ("heel", heel)):
            record = sample(xy)
            polygons = [helper.polygon(poly) for poly in sole_polygons if point_in_polygon(xy, poly)]
            if len(polygons) != 1:
                raise ValueError(f"Expected one near-deck contour containing {xy}")
            record["near_deck_loop_centroid_xy_at_z_0p080"] = polygons[0]["centroid"]
            bottom, top = record["first_solid_interval_z"]
            record["continuous_solid_crosses_sampled_deck_height"] = bool(
                bottom < min(heights) <= max(heights) < ABOVE_DECK < top
            )
            probes[description] = record
        foot_results.append({
            "foot_image_left_to_right": index,
            "figure_image_side": "left" if index <= 2 else "right",
            "probes": probes,
        })
    return {
        "deck_control_probes": deck,
        "deck_control_top_median_z": float(np.median(heights)),
        "deck_control_top_min_z": min(heights),
        "deck_control_top_max_z": max(heights),
        "four_sole_probe_pairs": foot_results,
    }


def above_deck_components(vertices, faces):
    edges = faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    above = vertices[:, 2] > ABOVE_DECK
    active_ids = np.flatnonzero(above)
    local_ids = np.full(len(vertices), -1, dtype=np.int32)
    local_ids[active_ids] = np.arange(len(active_ids), dtype=np.int32)
    active_ends = above[edges]
    retained = local_ids[edges[active_ends.all(1)]]
    graph = coo_matrix(
        (np.ones(len(retained), dtype=bool), (retained[:, 0], retained[:, 1])),
        shape=(len(active_ids), len(active_ids)),
    ).tocsr()
    count, labels = connected_components(graph, directed=False)
    active_vertices = vertices[active_ids]
    # Include every crossing point so component bounds cover the complete clipped triangles.
    crossing = edges[active_ends[:, 0] != active_ends[:, 1]]
    start, end = vertices[crossing[:, 0]], vertices[crossing[:, 1]]
    fraction = (ABOVE_DECK - start[:, 2]) / (end[:, 2] - start[:, 2])
    intersections = start + (end - start) * fraction[:, None]
    retained_end = np.where(above[crossing[:, 0]], crossing[:, 0], crossing[:, 1])
    crossing_labels = labels[local_ids[retained_end]]
    components = []
    for label in range(count):
        interior = active_vertices[labels == label]
        clipped_points = np.concatenate([interior, intersections[crossing_labels == label]])
        components.append({
            "above_plane_vertex_count": len(interior),
            "clipped_min_xyz": clipped_points.min(0).tolist(),
            "clipped_max_xyz": clipped_points.max(0).tolist(),
            "above_plane_mean_xyz": interior.mean(0).tolist(),
        })
    components.sort(key=lambda component: component["above_plane_mean_xyz"][0])
    gap = None
    if len(components) == 2:
        gap = components[1]["clipped_min_xyz"][0] - components[0]["clipped_max_xyz"][0]
    return {"clip_plane_z": ABOVE_DECK, "count": count, "components_image_left_to_right": components,
            "global_x_separation_lower_bound": gap}


def horizontal_footprint(vertices, framing):
    pivot = np.asarray(framing["base_center_m"])
    radii = np.linalg.norm(vertices[:, :2] - pivot, axis=1)
    pedestal_band = vertices[:, 2] < ABOVE_DECK
    radial_max = float(radii.max())
    cell_radius_uu, fraction = 42.0, 0.80
    max_uu = cell_radius_uu * fraction
    return {
        "pivot_xy": pivot.tolist(),
        "max_full_radius": radial_max,
        "max_below_z_0p075_radius": float(radii[pedestal_band].max()),
        "max_above_z_0p075_radius": float(radii[~pedestal_band].max()),
        "furthest_vertex_xyz": vertices[int(radii.argmax())].tolist(),
        "cell_radius_uu_both_boards": cell_radius_uu,
        "max_fraction": fraction,
        "radial_budget_uu": max_uu,
        "neutral_draft_max_uniform_uu_per_source_unit": max_uu / radial_max,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    helper = import_helper(args.repo)
    source = args.run / "source" / f"rosencrantz-draft-tripo-{TASK[:8]}.glb"
    framing_file = args.run / "orthos/ortho-framing.json"
    framing = read_json(framing_file)
    run_report = read_json(args.run / "reports/tripo-run.json")
    vertices, faces, sha = helper.load(source)
    if run_report["task_id"] != TASK or sha != EXPECTED_SHA or sha != framing["glb"]["sha256"]:
        raise ValueError("Run identity differs from the expected Tripo draft and orthographic source")
    if sha != run_report["glb"]["sha256"]:
        raise ValueError("GLB does not match the standard run report")
    ortho_sha = {}
    for view in ("front", "left", "back", "right"):
        filename = framing["views"][view]["file"]
        actual = hashlib.sha256((args.run / "orthos" / filename).read_bytes()).hexdigest()
        if actual != framing["outputs"][view]["sha256"]:
            raise ValueError(f"Orthographic image hash mismatch: {view}")
        ortho_sha[view] = actual
    sections = cross_sections(helper, vertices, faces)
    contacts = sample_contacts(helper, vertices, faces)
    components = above_deck_components(vertices, faces)
    footprint = horizontal_footprint(vertices, framing)
    contour_count = {section["z"]: len(section["major_loops"]) for section in sections}
    checks = {
        "slices_have_closed_contours": all(section["bad_degree_nodes"] == 0 for section in sections),
        "one_pedestal_major_loop_at_all_three_below_deck_levels": all(
            contour_count[h] == 1 for h in BASE_SLICES
        ),
        "eight_near_deck_major_loops_across_toes_and_heels": all(
            contour_count[h] == 8 for h in SOLE_SLICES
        ),
        "four_boot_major_loops_at_all_five_above_deck_levels": all(
            contour_count[h] == 4 for h in BOOT_SLICES
        ),
        "all_eight_toe_and_heel_probes_connect_to_pedestal": all(
            record["continuous_solid_crosses_sampled_deck_height"]
            for foot in contacts["four_sole_probe_pairs"]
            for record in foot["probes"].values()
        ),
        "two_body_components_with_positive_x_separation_above_deck": bool(
            components["count"] == 2 and components["global_x_separation_lower_bound"] > 0
        ),
    }
    report = {
        "schema": "unmatched.rosencrantz-pair-draft-geometry-qa/1",
        "task_id": TASK,
        "stage": "1b neutral draft",
        "source": {"file": source.name, "sha256": sha, "bytes": source.stat().st_size,
                   "vertices": len(vertices), "triangles": len(faces)},
        "input_orthographic_sha256": ortho_sha,
        "axis_convention": "Blender coordinates; orthographic front image +X points viewer right; Z up",
        "distance_units": "Unscaled GLB source units, normalized source figure height 1.0",
        "checks": checks,
        "all_reported_checks_pass": all(checks.values()),
        "major_loop_area_threshold_source_units_squared": MIN_MAJOR_AREA,
        "cross_sections": sections,
        "sole_contacts": contacts,
        "figure_separation": components,
        "horizontal_footprint": footprint,
        "limitations": [
            "Finite contact probes establish eight sampled continuous intervals; full contact patch areas and topology are not certified.",
            "The body gap is a lower bound from disjoint X ranges of geometry above the stated clip plane, not the exact nearest surface distance.",
            "Dagger and dispatch-to-clothing clearances were not measured. Both require identified surfaces outside the intentional grips.",
            "Runtime scale requires remeasurement on authored geometry, actual pedestal and animated gameplay poses on both boards.",
        ],
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checks": checks,
        "deck_z": contacts["deck_control_top_median_z"],
        "gap": components["global_x_separation_lower_bound"],
        "footprint": footprint,
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
