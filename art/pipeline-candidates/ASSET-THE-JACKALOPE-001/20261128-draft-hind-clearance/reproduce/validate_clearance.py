"""Read-only geometric comparison of the 6e646a20 Jackalope draft and a revised GLB."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

SOURCE_SHA = "43762c8907fdf455f9535bfefde49bcdabf728e62ea7f5c012b04bba192aa15e"
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
BASE_LEVELS = (.035, .082)
PAW_LEVELS = (.0892, .095, .100, .107)
PROTECTED = {"fore.R": (-.080, -.221), "fore.L": (.080, -.221),
             "hind.R": (-.190, -.117), "hind.L": (.190, -.117)}
BASE_CONTROLS = ((.275, 0), (-.275, 0), (.002, .282), (.002, -.291))
MIDLINE = tuple((x, y) for x in (-.02037, .00037, .02037)
                for y in (.10033, .13033, .16033, .17833))
REAR_GAP = tuple((x, y) for x in (-.07937, -.04037, .04037, .07937)
                 for y in (.13033, .14833, .16333, .17833))
HIND_ROI = (.145, .250, -.167, -.063)
MIN_MAJOR_AREA = .0001


def local_transform(node):
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    strength = np.linalg.norm([x, y, z, w])
    if strength == 0:
        raise ValueError("Invalid zero rotation quaternion")
    x, y, z, w = np.asarray([x, y, z, w]) / strength
    rotation = np.array([
        [1 - 2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1 - 2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1 - 2*(x*x+y*y)],
    ])
    out = np.eye(4)
    out[:3, :3] = rotation * node.get("scale", (1, 1, 1))
    out[:3, 3] = node.get("translation", (0, 0, 0))
    return out


def load(path):
    data = path.read_bytes()
    if struct.unpack_from("<4sII", data) != (b"glTF", 2, len(data)):
        raise ValueError(f"Invalid GLB header in {path}")
    cursor, doc, binary = 12, None, None
    while cursor < len(data):
        size, kind = struct.unpack_from("<I4s", data, cursor)
        chunk = memoryview(data)[cursor+8:cursor+8+size]
        if len(chunk) != size:
            raise ValueError("Truncated GLB chunk")
        if kind == b"JSON":
            doc = json.loads(bytes(chunk))
        if kind == b"BIN\x00":
            binary = chunk
        cursor += 8 + size
    if not doc or binary is None:
        raise ValueError("GLB needs an embedded JSON and BIN chunk")

    def accessor(index, shape):
        a = doc["accessors"][index]
        b = doc["bufferViews"][a["bufferView"]]
        if "sparse" in a or b.get("buffer", 0) != 0:
            raise ValueError("Unsupported sparse or external accessor")
        dt = np.dtype(TYPES[a["componentType"]])
        offset = a.get("byteOffset", 0) + b.get("byteOffset", 0)
        step = b.get("byteStride", shape * dt.itemsize)
        return np.ndarray((a["count"], shape), dtype=dt, buffer=binary,
                          offset=offset, strides=(step, dt.itemsize))

    points, triangles = [], []
    vertices_so_far = 0

    def visit(index, parent_matrix):
        nonlocal vertices_so_far
        node = doc["nodes"][index]
        transform = parent_matrix @ local_transform(node)
        if "mesh" in node:
            if node.get("skin") is not None:
                raise ValueError("Expected draft geometry without a skin")
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                if part.get("mode", 4) != 4 or part.get("targets"):
                    raise ValueError("Expected static triangle primitives")
                local = accessor(part["attributes"]["POSITION"], 3)
                world = np.asarray(local, dtype=np.float64) @ transform[:3, :3].T + transform[:3, 3]
                converted = world[:, [0, 2, 1]] * [1, -1, 1]
                ids = accessor(part["indices"], 1).reshape(-1) if "indices" in part else np.arange(len(local))
                if ids.size % 3 or ids.min() < 0 or ids.max() >= len(local):
                    raise ValueError("Invalid triangle indices")
                f = np.int32(ids.reshape(-1, 3)) + vertices_so_far
                if np.linalg.det(transform[:3,:3]) < 0:
                    f = f[:, [0, 2, 1]]
                vertices_so_far += len(local)
                points.append(converted)
                triangles.append(f)
        for child in node.get("children", ()):
            visit(child, transform)

    for node_id in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(node_id, np.eye(4))
    if not points:
        raise ValueError("No mesh found in the default scene")
    vertices, faces = np.concatenate(points), np.concatenate(triangles)
    if not np.isfinite(vertices).all():
        raise ValueError("Non-finite mesh position")
    return vertices, faces, hashlib.sha256(data).hexdigest()


def topology(vertices, faces):
    vertex_count = len(vertices)
    directed = faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    low, high = directed.min(1), directed.max(1)
    keys = low.astype(np.uint64) * vertex_count + high
    order = np.argsort(keys)
    unq, starts, counts = np.unique(keys[order], return_index=True, return_counts=True)
    del keys
    forward = (directed[:, 0] == low)[order]
    orient = np.add.reduceat(forward, starts)
    del order, directed, low, high, starts, forward
    graph = coo_matrix((np.ones(len(unq), dtype=bool), (unq//vertex_count, unq%vertex_count)),
                       shape=(vertex_count, vertex_count))
    component_count, groups = connected_components(graph, directed=False)
    sized = np.bincount(groups)
    degenerate = (faces[:, 0] == faces[:, 1]) | (faces[:, 1] == faces[:, 2]) | (faces[:, 0] == faces[:, 2])
    anomalies = (counts != 2) | ((counts == 2) & (orient != 1))
    samples = []
    for key, face_count, forward_count in zip(unq[anomalies][:30], counts[anomalies][:30], orient[anomalies][:30]):
        a, b = divmod(int(key), vertex_count)
        endpoints = sorted([vertices[a].tolist(), vertices[b].tolist()])
        if vertices[a].tolist() != endpoints[0]:
            forward_count = face_count - forward_count
        samples.append({"endpoints_m": endpoints, "edge_face_count": int(face_count), "forward_count": int(forward_count)})
    return {
        "vertices": vertex_count, "triangles": len(faces), "edges": len(unq), "chi": vertex_count - len(unq) + len(faces),
        "boundary_edges": int(np.count_nonzero(counts == 1)), "multiple_edges": int(np.count_nonzero(counts > 2)),
        "same_direction_two_face_edges": int(np.count_nonzero((counts == 2) & (orient != 1))),
        "repeated_vertex_triangles": int(np.count_nonzero(degenerate)),
        "components_including_unused_vertices": component_count,
        "largest_component_sizes": sorted(sized.tolist(), reverse=True)[:10],
        "anomaly_samples": samples,
        "anomaly_sample_limit": 30,
    }


def signed_area(points):
    if len(points) < 3:
        return 0.
    return float(np.sum(points[:, 0]*np.roll(points[:, 1], -1) - points[:, 1]*np.roll(points[:, 0], -1))/2)


def polygon(points):
    area = signed_area(points)
    if abs(area) < 1e-14:
        center = points.mean(axis=0)
    else:
        following = np.roll(points, -1, axis=0)
        cross = points[:, 0]*following[:, 1] - points[:, 1]*following[:, 0]
        center = np.sum((points+following)*cross[:, None], axis=0)/(6*area)
    return {"area_m2": abs(area), "centroid": center.tolist(), "min": points.min(0).tolist(), "max": points.max(0).tolist(),
            "nodes": len(points)}


def cut_half(points, axis, boundary, sign):
    out = []
    for a, b in zip(np.roll(points, 1, axis=0), points):
        inside_a, inside_b = sign*(a[axis]-boundary) >= 0, sign*(b[axis]-boundary) >= 0
        if inside_a != inside_b:
            out.append(a+(b-a)*((boundary-a[axis])/(b[axis]-a[axis])))
        if inside_b:
            out.append(b)
    return np.asarray(out).reshape(-1, 2)


def toe_area(points, side):
    a, b, c, d = HIND_ROI
    poly = points*[side, 1]
    for axis, value, sign in ((0, a, 1), (0, b, -1), (1, c, 1), (1, d, -1)):
        poly = cut_half(poly, axis, value, sign)
    return abs(signed_area(poly))


def slice_loops(v, f, bottom, top, level):
    if np.min(np.abs(v[:, 2]-level)) < 1e-11:
        level += 2.7e-7
    rows = f[(bottom < level) & (top > level)]
    crossing_edges = rows[:, [[0, 1], [1, 2], [2, 0]]]
    changes = (v[crossing_edges[:, :, 0], 2] > level) != (v[crossing_edges[:, :, 1], 2] > level)
    ends, contig = np.unique(np.sort(crossing_edges[changes], axis=1), axis=0, return_inverse=True)
    a,b = v[ends[:, 0]], v[ends[:, 1]]
    xy = (a+(b-a)*((level-a[:, 2])/(b[:, 2]-a[:, 2]))[:, None])[:, :2]
    graphs = [[] for _ in ends]
    for i,j in contig.reshape(-1, 2):
        graphs[i].append(j)
        graphs[j].append(i)
    degrees = [len(n) for n in graphs]
    bad = int(np.count_nonzero(np.asarray(degrees) != 2))
    seen, results = set(), []
    if bad:
        return level, bad, results
    for start in range(len(ends)):
        if start in seen:
            continue
        path, previous, current = [], -1, start
        while current not in seen:
            seen.add(current)
            path.append(current)
            options = graphs[current]
            previous, current = current, options[int(options[0] == previous)]
        if current != start:
            raise ValueError("Cross-section path did not close")
        results.append(xy[path])
    return level, bad, sorted(results,key=lambda p:-abs(signed_area(p)))


def sections(v, f):
    z = v[f, 2]
    bottom, top = z.min(1), z.max(1)
    out = {}
    for h in (*BASE_LEVELS, *PAW_LEVELS):
        sampled, open_nodes, slices = slice_loops(v, f, bottom, top, h)
        major = [p for p in slices if abs(signed_area(p)) > MIN_MAJOR_AREA]
        feet = {}
        if h in PAW_LEVELS:
            for p in major:
                shape = polygon(p)
                x,y = shape["centroid"]
                xlo,ylo = shape["min"]
                xhi,yhi = shape["max"]
                if xlo < 0 < xhi:
                    continue
                name = ("fore" if y < -.167 else "hind") + (".L" if x > 0 else ".R")
                if name in feet or not (.03 < abs(x) < .28):
                    continue
                feet[name] = shape
        # Original posterior loop includes each plantar ROI. Exact upper loops are disjoint.
        toe_areas = {key: sum(toe_area(p, sign) for p in major) for key,sign in (("hind.R",-1),("hind.L",1))}
        out[str(h)] = {
            "sampled_z_m": sampled, "bad_degree_nodes": open_nodes, "loop_count": len(slices),
            "major_loops": [polygon(p) for p in major], "ordered_feet": feet,
            "hind_toe_roi_areas_m2": toe_areas,
        }
    return out


def signed_hits(triangles, low, high, loc):
    x,y = loc
    eligible = triangles[((low <= [x,y]) & ([x,y] <= high)).all(1)]
    a,b,c = eligible.transpose(1, 0, 2)
    ab,ac = b-a,c-a
    dx,dy = x-a[:,0],y-a[:,1]
    det = ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
    good = np.abs(det) > 1e-14
    u = np.divide(dx*ac[:,1]-dy*ac[:,0],det,where=good,out=np.full_like(dx,np.nan))
    v = np.divide(ab[:,0]*dy-ab[:,1]*dx,det,where=good,out=np.full_like(dx,np.nan))
    hit = good & (u >= -1e-9) & (v >= -1e-9) & (u+v <= 1+1e-9)
    z = a[:,2]+u*ab[:,2]+v*ac[:,2]
    hits = []
    for value, direction in sorted(zip(z[hit], np.sign(det[hit]))):
        if hits and abs(hits[-1][0]-value) <= 1e-6 and hits[-1][1] == direction:
            continue
        hits.append([float(value), int(direction)])
    return hits


def rays(v, f):
    triangles = v[f]
    low, high = triangles[:, :, :2].min(1), triangles[:, :, :2].max(1)
    return {
        "disk_unedited_control": {"%.5f,%.5f" % p: signed_hits(triangles, low, high, p) for p in BASE_CONTROLS},
        "protected_contact_centers": {tag: signed_hits(triangles, low, high, p) for tag,p in PROTECTED.items()},
        "midline_clearance": {"%.5f,%.5f" % p: signed_hits(triangles, low, high, p) for p in MIDLINE},
        "rear_clearance": {"%.5f,%.5f" % p: signed_hits(triangles, low, high, p) for p in REAR_GAP},
    }


def measure(path):
    vertices,faces,sha = load(path)
    raw = topology(vertices, faces)
    welded, mapping = np.unique(vertices, axis=0, return_inverse=True)
    wf = mapping[faces].astype(np.int32)
    exact = raw if len(vertices) == len(welded) else topology(welded, wf)
    del vertices, mapping, faces
    sampled = sections(welded, wf)
    hits = rays(welded, wf)
    return {
        "path": str(path), "sha256": sha, "raw_topology": raw, "exact_coordinate_weld_topology": exact,
        "bounds_min": welded.min(0).tolist(), "bounds_max": welded.max(0).tolist(), "sections": sampled, "rays": hits,
    }


def geometry_gate(before, after):
    one = after["exact_coordinate_weld_topology"]
    old,new = before["sections"],after["sections"]
    flags = {}
    flags["welded_single_closed_oriented_component"] = one["components_including_unused_vertices"] == 1 and not any(
        one[k] for k in ("boundary_edges", "multiple_edges", "same_direction_two_face_edges", "repeated_vertex_triangles"))
    flags["overall_bounds_preserved_1mm"] = all(
        max(abs(np.asarray(after[key])-before[key])) <= .001 for key in ("bounds_min","bounds_max"))
    for h in BASE_LEVELS:
        a,b = old[str(h)],new[str(h)]
        shapes = b["major_loops"]
        flags[f"disk_{h:g}_closed_shape_preserved"] = b["bad_degree_nodes"] == 0 and b["loop_count"] == len(shapes) == 1
        if flags[f"disk_{h:g}_closed_shape_preserved"]:
            a,b = a["major_loops"][0],shapes[0]
            flags[f"disk_{h:g}_closed_shape_preserved"] = (abs(b["area_m2"]/a["area_m2"]-1) <= .005 and
                all(max(abs(np.asarray(b[k])-a[k])) <= .0005 for k in ("min","max","centroid")))
    for p,b in after["rays"]["disk_unedited_control"].items():
        a=before["rays"]["disk_unedited_control"][p]
        flags[f"disk_signed_surface_{p}"] = (len(b) >= 2 and [x[1] for x in b[:2]] == [-1,1]
                                            and max(abs(b[i][0]-a[i][0]) for i in (0,1)) <= .0005)
    for h in PAW_LEVELS:
        a,b = old[str(h)],new[str(h)]
        feet = b["ordered_feet"]
        flags[f"four_closed_paw_shapes_{h:g}"] = b["bad_degree_nodes"] == 0 and len(b["major_loops"]) == 4 and set(feet)==set(PROTECTED)
        if flags[f"four_closed_paw_shapes_{h:g}"]:
            for key in ("fore.R","fore.L"):
                old_fore=a["ordered_feet"][key]
                fore=feet[key]
                flags[f"{key}_area_centroid_{h:g}"] = abs(fore["area_m2"]/old_fore["area_m2"]-1) <= .05 and max(
                    abs(np.asarray(fore["centroid"])-old_fore["centroid"])) <= .006
        for key in ("hind.R","hind.L"):
            fkey=f"{key}_toe_area_{h:g}"
            flags[fkey]=.90 <= b["hind_toe_roi_areas_m2"][key]/a["hind_toe_roi_areas_m2"][key] <= 1.10
            if key in feet:
                fx,fy=feet[key]["centroid"]
                flags[f"{key}_location_{h:g}"] = .125 <= abs(fx) <= .235 and -.17 <= fy <= .075
    for paw,b in after["rays"]["protected_contact_centers"].items():
        a=before["rays"]["protected_contact_centers"][paw]
        flags[f"{paw}_solid_from_disk_through_0p107"]=(len(b)>=2 and [x[1] for x in b[:2]]==[-1,1] and
              abs(b[0][0]-a[0][0])<=.0005 and b[1][0]>=.107 and abs(b[1][0]-a[1][0])<=.015)
    gaps={}
    for band,threshold in (("midline_clearance", .025),("rear_clearance", .018)):
        samples={}
        for label,hits in after["rays"][band].items():
            old_hits=before["rays"][band][label]
            ordered=len(hits)>=4 and [v[1] for v in hits[:4]]==[-1,1,-1,1]
            solid=ordered and .0882<=hits[1][0]<=.0894 and hits[2][0]-hits[1][0]>=threshold
            z_old_roof=next(value for value,sign in old_hits if value>.28 and sign==1)
            roof=ordered and abs(hits[3][0]-z_old_roof)<=.007
            rows={"gap_m": hits[2][0]-hits[1][0] if ordered else None,
                  "body_underside_m": hits[2][0] if ordered else None, "ordered_closed_floor_underbody": ordered,
                  "roof_preserved": roof, "pass": bool(solid and roof and abs(hits[0][0]-old_hits[0][0])<=.0005)}
            samples[label]=rows
        gaps[band]=samples
        flags[f"{band}_at_least_{threshold:g}m_each"] = all(row["pass"] for row in samples.values())
    center=[row["body_underside_m"] for key,row in gaps["midline_clearance"].items() if key.startswith("0.00037,")]
    flags["center_underside_varies_3mm_or_more"] = all(v is not None for v in center) and max(center)-min(center)>=.003
    return flags,gaps


def serialize_numpy(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f'Unsupported JSON value {type(value).__name__}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--revised",type=Path,required=True)
    p.add_argument("--compact",action="store_true")
    opts=p.parse_args()
    source=measure(opts.source)
    if source["sha256"] != SOURCE_SHA:
        raise ValueError("Source GLB does not match exact 6e646a20 SHA-256")
    revised=source if opts.revised.resolve()==opts.source.resolve() else measure(opts.revised)
    checks,gaps=geometry_gate(source,revised)
    old_topology = source["exact_coordinate_weld_topology"]
    new_topology = revised["exact_coordinate_weld_topology"]
    counts = ("boundary_edges", "multiple_edges", "same_direction_two_face_edges")
    new_welded_anomalies = None
    if all(sum(t[k] for k in counts) <= t["anomaly_sample_limit"] for t in (old_topology,new_topology)):
        new_welded_anomalies = [e for e in new_topology["anomaly_samples"] if e not in old_topology["anomaly_samples"]]
    result={
        "new_welded_anomalies_if_samples_complete": new_welded_anomalies,
        "schema":"unmatched.jackalope-independent-hind-gap-check/1", "source":source, "revised":revised,
        "checks":checks, "gap_samples":gaps, "all_gates_pass":all(checks.values()),
    }
    if opts.compact:
        result={"all_gates_pass":result["all_gates_pass"], "not_passed":[k for k,v in checks.items() if not v],
                "checks":checks, "new_welded_anomalies_if_samples_complete":new_welded_anomalies, "revised_raw":revised["raw_topology"], "revised_welded":revised["exact_coordinate_weld_topology"],
                "revised_sections":revised["sections"], "gap_samples":gaps}
    json.dump(result, sys.stdout, indent=2, default=serialize_numpy)
    print()
    return 0 if result["all_gates_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
