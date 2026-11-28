"""Quantify orthographic silhouette fidelity of the reduced Kakodaemon mesh."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

POSES = (1, 11, 31, 65)
VIEWS = ((-90, 0), (0, 0), (90, 0), (180, 0), (-45, 30), (135, 30))
WIDTH, HEIGHT = 192, 240


def rays():
    x = (np.arange(WIDTH) + 0.5) / WIDTH * 0.82 - 0.41
    z = (np.arange(HEIGHT) + 0.5) / HEIGHT * 1.02 - 0.51
    center = np.array((0.0, 0.0, 0.5))
    for yaw, pitch in VIEWS:
        a, b = np.radians((yaw, pitch))
        camera = np.array((np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)))
        across = np.array((-np.sin(a), np.cos(a), 0.0))
        up = np.cross(camera, across)
        pixels = (
            center + camera * 1.6 + x[None, :, None] * across + z[:, None, None] * up
        )
        yield [Vector(row) for row in pixels.reshape(-1, 3)], Vector(-camera)


def read_views(path, cut_m, original):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0)
    scene = bpy.context.scene
    (mesh,) = [obj for obj in scene.objects if obj.type == "MESH"]

    def points(obj):
        coords = np.empty((len(obj.data.vertices), 3), np.float32)
        obj.data.vertices.foreach_get("co", coords.ravel())
        matrix = np.asarray(obj.matrix_world)
        return coords @ matrix[:3, :3].T + matrix[:3, 3]

    raw = mesh.data
    raw.calc_loop_triangles()
    indices = np.empty((len(raw.loop_triangles), 3), np.int32)
    raw.loop_triangles.foreach_get("vertices", indices.ravel())
    if original:
        indices = indices[(points(mesh)[indices, 2] >= cut_m).all(axis=1)]
    compact, tris = np.unique(indices, return_inverse=True)
    triangles = tris.reshape(-1, 3).tolist()
    views = list(rays())
    masks = {}
    for frame in POSES:
        scene.frame_set(frame)
        posed = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh_bvh = BVHTree.FromPolygons(
            points(posed)[compact].tolist(), triangles, all_triangles=True
        )
        sampled = []
        for pixels, direction in views:
            values = np.full(len(pixels), np.nan, np.float32)
            for i, start in enumerate(pixels):
                hit, _, _, distance = mesh_bvh.ray_cast(start, direction, 3.0)
                if hit is not None:
                    values[i] = distance
            sampled.append(values)
        masks[frame] = sampled
        print(
            path.name, frame, [int(np.isfinite(s).sum()) for s in sampled], flush=True
        )
    return masks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    build = json.loads((args.out / "build-readback.json").read_bytes())
    candidate = args.out / "AM_Kakodaemon_BudgetProbe.fbx"
    for path, expected in (
        (args.source, build["source_sha256"]),
        (candidate, build["files"][candidate.name]),
    ):
        with path.open("rb") as stream:
            assert file_digest(stream, "sha256").hexdigest() == expected
    cut = build["cut_plane_uu"] / 100
    original = read_views(args.source.resolve(), cut, True)
    reduced = read_views(candidate.resolve(), cut, False)

    metrics = []
    for frame in POSES:
        for index, (yaw, pitch) in enumerate(VIEWS):
            old, new = original[frame][index], reduced[frame][index]
            a, b = np.isfinite(old), np.isfinite(new)
            common = a & b
            union = a | b
            difference = abs(old[common] - new[common]) * 100
            metrics.append(
                {
                    "frame": frame,
                    "yaw_deg": yaw,
                    "elevation_deg": pitch,
                    "source_pixels": int(a.sum()),
                    "reduced_pixels": int(b.sum()),
                    "intersection_over_union": float(common.sum() / union.sum()),
                    "camera_depth_delta_p95_uu": float(np.quantile(difference, 0.95)),
                }
            )
    report = {
        "schema": "unmatched.kakodaemon-budget-silhouette/1",
        "source_sha256": build["source_sha256"],
        "candidate_sha256": build["files"][candidate.name],
        "grid": [WIDTH, HEIGHT],
        "sampled_poses": POSES,
        "view_angles": VIEWS,
        "samples": metrics,
        "minimum_iou": min(row["intersection_over_union"] for row in metrics),
        "worst_p95_camera_depth_delta_uu": max(
            row["camera_depth_delta_p95_uu"] for row in metrics
        ),
        "scope": "Fixed orthographic rays on the figure above the premade pedestal cut. The source crop excludes triangles crossing the cut plane.",
    }
    (args.out / "silhouette-readback.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print({k: v for k, v in report.items() if k != "samples"}, flush=True)


if __name__ == "__main__":
    main()
