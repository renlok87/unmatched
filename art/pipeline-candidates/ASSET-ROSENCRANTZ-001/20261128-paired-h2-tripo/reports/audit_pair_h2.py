"""Measure the production pair GLB without importing or modifying game assets."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

from pair_h2_geometry import (
    FOOT_PARTS, PARTS_LEFT, PARTS_RIGHT, SHA, TASK, boundary_vertices,
    geometry_helper, load_parts, make_union, read_json,
)

DECK_TESTS = (
    (-.14,.07), (.15,.07), (-.14,-.145), (.15,-.145),
    (-.24,.16), (.24,.16), (0,.14), (0,-.14),
)
FOOT_TESTS = (
    ((-.24,-.07),(-.20,.02)), ((-.035,-.07),(-.08,.02)),
    ((.07,-.07),(.10,.02)), ((.243,-.07),(.215,.02)),
)


def merge(parts, ids):
    vertices, faces, offset = [], [], 0
    for k in ids:
        v, f = parts[k]
        vertices.append(v)
        faces.append(f + offset)
        offset += len(v)
    return np.concatenate(vertices), np.concatenate(faces)


def inside_box(points, lo, hi):
    return ((points >= lo) & (points <= hi)).all(axis=1)


def crop_triangles(v, f, region, pad):
    lo, hi = np.asarray(region, dtype=np.float64)
    tr = v[f]
    keep = ((tr.max(1) >= lo-pad) & (tr.min(1) <= hi+pad)).all(1)
    return f[keep]


def edge_bound(tr):
    return np.linalg.norm(tr - np.roll(tr, 1, axis=1), axis=2).max(initial=0)


def surface_distance(a, b, subdivisions=1):
    """Rigorous bounds on closest triangle-surface distance, even when faces touch."""
    v, f = a
    w, g = b
    vb = (v.min(0), v.max(0))
    wb = (w.min(0), w.max(0))
    # Vertices in any common cropped neighbourhood give a conservative upper bound.
    pad = float(max(.026, np.maximum(np.maximum(vb[0]-wb[1], wb[0]-vb[1]),0).max() + .018))
    for _ in range(4):
        rf = crop_triangles(v, f, wb, pad)
        rg = crop_triangles(w, g, vb, pad)
        if len(rf) and len(rg):
            aa, bb = v[np.unique(rf)], w[np.unique(rg)]
            # Limit the query extent, especially for points on opposite sides of a figure.
            d, idx = cKDTree(bb).query(aa, distance_upper_bound=pad)
            i = int(np.argmin(d))
            if np.isfinite(d[i]):
                break
        pad *= 2
    else:
        raise ValueError("Could not identify a pair of surface vertices")
    upper = float(d[i])
    va, vb_contact = aa[i], bb[idx[i]]
    # Any closest point lies on a face intersecting the other region's expanded bounds.
    # The nearest corner of any triangle is at most longest_edge/sqrt(3) from an interior point.
    candidate_f = crop_triangles(v, f, wb, upper+1e-10)
    candidate_g = crop_triangles(w, g, vb, upper+1e-10)
    edge_a = float(edge_bound(v[candidate_f].astype(np.float64)))
    edge_b = float(edge_bound(w[candidate_g].astype(np.float64)))
    # Refine the bound by using only vertices belonging to the remaining candidate faces.
    aa2, bb2 = v[np.unique(candidate_f)], w[np.unique(candidate_g)]
    d2, idx2 = cKDTree(bb2).query(aa2, distance_upper_bound=upper + 1e-9)
    j = int(np.argmin(d2))
    if np.isfinite(d2[j]) and d2[j] <= upper:
        upper = float(d2[j])
        va, vb_contact = aa2[j], bb2[idx2[j]]
    if subdivisions > 1:
        bary = np.array([
            (i, j)
            for i in range(subdivisions + 1)
            for j in range(subdivisions + 1 - i)
        ], dtype=float) / subdivisions

        def lattice(points):
            va, vb, vc = points.transpose(1, 0, 2).astype(np.float64)
            return (va[:, None, :] + (vb-va)[:, None, :] * bary[None, :, 0, None]
                    + (vc-va)[:, None, :] * bary[None, :, 1, None]).reshape(-1, 3)

        la, lb = lattice(v[candidate_f]), lattice(w[candidate_g])
        dense_dist, dense_idx = cKDTree(lb).query(la, distance_upper_bound=upper + 1e-9)
        dense_i = int(np.argmin(dense_dist))
        if not np.isfinite(dense_dist[dense_i]):
            raise ValueError("No finite pair on the surface lattice")
        upper = float(dense_dist[dense_i])
        va, vb_contact = la[dense_i], lb[dense_idx[dense_i]]
    lower = max(0., upper - (edge_a + edge_b) / (subdivisions * np.sqrt(3.)) - 1e-9)
    return {
        "triangle_subdivisions_per_edge": subdivisions,
        "surface_distance_lower_bound": float(lower),
        "surface_distance_upper_bound_from_sample_pair": upper,
        "candidate_face_counts": [len(candidate_f), len(candidate_g)],
        "candidate_max_edge_lengths": [edge_a, edge_b],
        "surface_sample_pair_for_upper_bound": [va.tolist(), vb_contact.tolist()],
    }


def boundary_readback(boundary_a, boundary_b):
    d, idx = cKDTree(boundary_b).query(boundary_a)
    i = int(d.argmin())
    return {
        "minimum_vertex_distance": float(d[i]),
        "source_boundary_vertices": len(boundary_a),
        "within_1e_4": int(np.count_nonzero(d < 1e-4)),
        "within_1e_3": int(np.count_nonzero(d < 1e-3)),
        "closest_pair": [boundary_a[i].tolist(), boundary_b[idx[i]].tolist()],
    }


def z_slice(helper, v, f, levels):
    hz = v[f, 2]
    lo, hi = hz.min(1), hz.max(1)
    result = {}
    for z in levels:
        zz, bad, loops = helper.slice_loops(v, f, lo, hi, z)
        major = [helper.polygon(loop) for loop in loops if abs(helper.signed_area(loop)) >= .0005]
        result[str(z)] = {
            "sampled_z": zz, "open_or_branch_nodes": bad,
            "all_closed_loop_count": len(loops),
            "major_loops": sorted(major,key=lambda item:item["centroid"][0]),
        }
    return result


def ray_helper(helper, verts, faces):
    tri = verts[faces].astype(np.float64)
    lo, hi = tri[:,:,:2].min(1), tri[:,:,:2].max(1)
    return lambda xy: helper.signed_hits(tri, lo, hi, xy)


def region_below(node, limit):
    v, f = node
    inside = f[(v[f,2] <= limit).all(axis=1)]
    used, inv = np.unique(inside,return_inverse=True)
    return v[used], inv.reshape(-1,3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    helper = geometry_helper(args.repo)
    src = args.run / "source/rosencrantz-pair-h2-tripo-cda51fb2-parts19.glb"
    preview = args.run / "preview-geometry"
    parts, sha = load_parts(src)
    framing = read_json(preview / "ortho-framing.json")
    if sha != SHA or framing["glb"]["sha256"] != sha or set(parts) != set(range(19)):
        raise ValueError("Source geometry or ortho identity mismatch")
    source_orthos = {}
    for name in ["front", "left", "back", "right"]:
        shot = preview / framing["views"][name]["file"]
        source_orthos[name] = hashlib.sha256(shot.read_bytes()).hexdigest()
        if source_orthos[name] != framing["outputs"][name]["sha256"]:
            raise ValueError(f"{name} orthographic image hash mismatch")

    v, f = make_union(parts)
    slices = z_slice(helper, v, f, (.030,.070,.0735,.074,.0745,.075,.076,.077,.080,.0825,.085,.090,.100,.120))
    boundary = {k:boundary_vertices(*rec) for k, rec in parts.items()}
    all_rays = ray_helper(helper, v, f)
    base_rays = ray_helper(helper, *parts[4])
    deck = [{"xy": xy, "part_4_surface_hits": base_rays(xy)} for xy in DECK_TESTS]
    deck_z = [item["part_4_surface_hits"][1][0] for item in deck]
    feet = []
    for i, (k, (toe, heel)) in enumerate(zip(FOOT_PARTS,FOOT_TESTS),1):
        rays = []
        for label, xy in (("toe",toe),("heel",heel)):
            hits = all_rays(xy)
            supported = bool(
                len(hits)>=2 and [hit[1] for hit in hits[:2]] == [-1,1]
                and hits[0][0] < min(deck_z) and hits[1][0] > .077
            )
            rays.append({"kind":label,"xy":xy,"combined_source_hits":hits,
                         "uninterrupted_first_interval_crosses_deck":supported})
        feet.append({"viewer_left_to_right":i,"part":k,
                     "boundary_to_part_4":boundary_readback(boundary[k],boundary[4]),
                     "vertical_probes":rays})

    characters = []
    for name, part_ids in (("Rosencrantz", PARTS_LEFT), ("Guildenstern", PARTS_RIGHT)):
        own, _ = merge(parts, part_ids)
        characters.append({"character":name, "parts":part_ids, "min":own.min(0).tolist(), "max":own.max(0).tolist()})
    pair_separation = surface_distance(merge(parts,PARTS_LEFT),merge(parts,PARTS_RIGHT),subdivisions=4)
    blade = surface_distance(parts[13],merge(parts,(1,2,3,5,10,11)),subdivisions=6)
    blade_tip = surface_distance(region_below(parts[13], .470),merge(parts,(1,2,3,5,10,11)),subdivisions=4)
    blade_holder = boundary_readback(boundary[13],boundary[18])
    holder_arm = boundary_readback(boundary[18],boundary[8])
    dispatch_candidate = region_below(parts[9], .470)
    dispatch_candidates = {k:surface_distance(dispatch_candidate,parts[k]) for k in (0,12,14)}
    chosen_dispatch_target = min(dispatch_candidates, key=lambda k: dispatch_candidates[k]["surface_distance_upper_bound_from_sample_pair"])
    dispatch_clearance = {**dispatch_candidates[chosen_dispatch_target],
                          "nearest_sample_target_part":chosen_dispatch_target,
                          "individual_target_part_readbacks":dispatch_candidates}

    pivot = np.array(framing["base_center_m"])
    per_part = {}
    for k, (xyz, faces) in parts.items():
        radii = np.linalg.norm(xyz[:,:2] - pivot, axis=1)
        per_part[k] = {"vertices":len(xyz),"triangles":len(faces),"min_xyz":xyz.min(0).tolist(),
                       "max_xyz":xyz.max(0).tolist(),"max_radial_distance":float(radii.max()),
                       "max_radial_xyz":xyz[radii.argmax()].tolist()}
    limiting_part = max(per_part, key=lambda k: per_part[k]["max_radial_distance"])
    full_radius = per_part[limiting_part]["max_radial_distance"]
    checks = {
        "three_slices_below_deck_show_one_major_pedestal_loop": all(
            len(slices[str(h)]["major_loops"])==1 for h in (.030,.070,.0735)
        ),
        "four_above_deck_slices_show_four_major_boot_loops": all(
            len(slices[str(h)]["major_loops"])==4 for h in (.085,.090,.100,.120)
        ),
        "eight_toe_and_heel_sample_rays_are_continuous_through_deck": all(
            ray["uninterrupted_first_interval_crosses_deck"] for foot in feet for ray in foot["vertical_probes"]
        ),
        "character_groups_have_positive_measured_surface_gap": pair_separation["surface_distance_lower_bound"]>0,
    }
    report = {
        "schema":"unmatched.rosencrantz-guildenstern-h2-geometry-audit/1",
        "source":{"task_id":TASK,"file":src.name,"sha256":sha,"bytes":src.stat().st_size,
                  "parts":len(parts),"triangles":len(f),"vertices_after_exact_position_weld_for_section_analysis":len(v)},
        "orthographic_hashes":source_orthos,
        "axis_convention":"Blender X right of front image, Y inward from front, Z up",
        "units":"Normalized source units (full source height 1.0)",
        "checks":checks,
        "per_part":per_part,
        "pedestal":{"part":4,"deck_surface_z_median":float(np.median(deck_z)),
                    "sampled_deck_z_range":[min(deck_z),max(deck_z)],"exposed_deck_vertical_probes":deck},
        "foot_contacts":feet,
        "cross_sections":slices,
        "character_regions":{"groups":characters,"measured_gap_excluding_shared_pedestal":pair_separation},
        "props":{
            "part_13_blade_to_rosencrantz_core_clothing_and_legs":blade,
            "part_13_blade_distal_faces_entirely_at_z_le_0p470_vs_same_body_region":blade_tip,
            "part_13_boundary_to_part_18_grip_hilt_candidate":blade_holder,
            "part_18_boundary_to_part_8_outer_sleeve":holder_arm,
            "relevant_part_9_all_below_z_0p470_candidate_dispatch_region_to_part_0_coat_and_adjacent_12_14":{
                "face_count":len(dispatch_candidate[1]),**dispatch_clearance,
            },
        },
        "radial_footprint":{
            "pivot_xy":pivot.tolist(),"pedestal_radius_source_units":per_part[4]["max_radial_distance"],
            "complete_radius_source_units":full_radius,"limiting_part":limiting_part,
            "radius_budget_both_boards_uu":33.6,"neutral_h2_max_scale_uu_per_source_unit":33.6/full_radius,
        },
        "limitations":[
            "Feet have finite probe support and matching boundary regions. The segmented export has open chains in sections through the actual seams, so this does not certify watertight support patches.",
            "The full dagger-side distance compares named parts, not a semantically masked whole character. The part 18 hand/hilt region is excluded from the clothing distance and measured separately.",
            "The low candidate dispatch region is cropped from part 9, which also contains the outer sleeve and gripping hand. Its numerical distance does not certify clearance around the entire dispatch, including the upper edge or intentional grip.",
            "Triangle-surface distances are bounded and may not give an exact nearest point. A zero lower bound leaves contact/intersection unresolved unless corroborated independently.",
            "The neutral source radius bounds this H2 export only. Recompute on final retopology, substituted base and gameplay poses.",
        ],
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"checks":checks, "deck_z_range":report["pedestal"]["sampled_deck_z_range"],
                      "gap":pair_separation,"props":report["props"],"radial":report["radial_footprint"]},indent=1))


if __name__=="__main__":
    main()
