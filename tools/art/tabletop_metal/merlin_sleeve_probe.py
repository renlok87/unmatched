"""Apply and verify Merlin's sleeve weight correction with Blender's background Python."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Matrix
import numpy as np

_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_merlin_cast_preview as cast
from rig_probe_common import digest, weight_readback

ASSET = Path('art/pipeline-candidates/ASSET-MERLIN-001/20261128-cast-skin-probe')
SLEEVE_BONES = ('hips', 'spine', 'arm_upper.L', 'arm_lower.L')
RIGID_BONES = ('foot.L', 'foot.R', 'hand.L', 'weapon.R')


def read_json(path):
    return _common_load_json(path)


def import_fbx(path):
    scene = bpy.data.scenes.new(path.stem)
    cast.core.import_fbx_into(scene, path)
    scene.render.fps = 24
    arm, = (obj for obj in scene.objects if obj.type == 'ARMATURE')
    meshes = [obj for obj in scene.objects if obj.type == 'MESH']
    return scene, arm, meshes


def coordinates(obj):
    world = np.asarray(obj.matrix_world)
    return 100 * (cast.points(obj) @ world[:3, :3].T + world[:3, 3])


def mesh_data(arm, mesh):
    mesh.data.calc_loop_triangles()
    loops = len(mesh.data.loops)
    edge_ids = np.empty(len(mesh.data.edges) * 2, dtype=np.int32)
    normal_values = np.empty(loops * 3, dtype=np.float32)
    mesh.data.edges.foreach_get('vertices', edge_ids)
    mesh.data.corner_normals.foreach_get('vector', normal_values)
    uvs = {}
    for layer in mesh.data.uv_layers:
        values = np.empty(loops * 2, dtype=np.float32)
        layer.uv.foreach_get('vector', values)
        uvs[layer.name] = values.tolist()
    return {
        'rest': coordinates(mesh),
        'edges': edge_ids.reshape((-1, 2)),
        'faces': [(tuple(row.vertices), row.material_index) for row in mesh.data.polygons],
        'triangles': len(mesh.data.loop_triangles),
        'normals': normal_values.reshape((-1, 3)),
        'uvs': uvs,
        'materials': [re.sub(r'\.\d{3}$', '', m.name) for m in mesh.data.materials],
        'rig': {b.name: (b.parent.name if b.parent else None, np.asarray(arm.matrix_world @ b.matrix_local),
                         np.array(arm.matrix_world @ b.tail_local))
                for b in arm.data.bones},
        'weights': weight_readback(mesh),
    }


def protect_rigid_vertices(weights, edges):
    rigid = np.array([any(row.get(bone, 0.0) > .99999 for bone in RIGID_BONES) for row in weights])
    return np.unique(edges[rigid[edges].any(axis=1)])


def apply_weights(mesh, weights, protected, rows):
    assert rows and set(rows).isdisjoint(protected)
    for index, row in rows.items():
        assert 0 <= index < len(weights) and set(weights[index]).issubset(SLEEVE_BONES)
        assert len(row) == len(SLEEVE_BONES) and all(type(value) is int and value >= 0 for value in row)
        assert sum(row) == 255
        vertex = mesh.data.vertices[index]
        previous_groups = [g.group for g in vertex.groups]
        for group_index in previous_groups:
            mesh.vertex_groups[group_index].remove([index])
        for name, value in zip(SLEEVE_BONES, row, strict=True):
            if value:
                mesh.vertex_groups[name].add([index], value / 255, 'REPLACE')


def export_candidate(scene, arm, mesh, target, repo):
    assert target.suffix.lower() == '.fbx' and not target.exists()
    preset = cast.core.load_preset(repo / 'blender/_tools/presets/UM_FBX_v1.json')
    with cast.core.scene_context(scene):
        arm.matrix_world = Matrix.Identity(4)
        mesh.matrix_parent_inverse = Matrix.Identity(4)
        mesh.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
    restore = cast.core.make_fbx_deterministic()
    try:
        cast.core.export_fbx(scene, target, [arm, mesh], arm, {'ARMATURE', 'MESH'}, preset)
    finally:
        restore()


def compare_meshes(before, after, protected, changes):
    for field in ('faces', 'triangles', 'uvs', 'materials'):
        assert before[field] == after[field], field
    rest_delta = float(np.linalg.norm(before['rest'] - after['rest'], axis=1).max())
    normal_delta = float(np.linalg.norm(before['normals'] - after['normals'], axis=1).max())
    assert rest_delta <= .0001 and normal_delta <= .001
    assert tuple(before['rig']) == tuple(after['rig']) and len(after['rig']) == 17
    bind_delta = 0.0
    for name, (parent, matrix, tail) in before['rig'].items():
        new_parent, new_matrix, new_tail = after['rig'][name]
        assert new_parent == parent
        bind_delta = max(bind_delta, float(np.max(abs(matrix - new_matrix))), float(np.max(abs(tail - new_tail))))
    assert bind_delta < .000001

    changed = set()
    maximum_weight_error = 0.
    for index, (old, new) in enumerate(zip(before['weights'], after['weights'], strict=True)):
        expected = old
        if index in changes:
            expected = {name: value / 255 for name, value in zip(SLEEVE_BONES, changes[index], strict=True) if value}
        assert set(new) == set(expected) and 1 <= len(new) <= 4
        maximum_weight_error = max(maximum_weight_error, max(abs(new[bone] - expected[bone]) for bone in new))
        assert sum(round(value * 255) for value in new.values()) == 255
        if set(old) != set(new) or any(abs(old[bone] - new[bone]) > .00001 for bone in old):
            changed.add(index)
    assert changed == changes.keys() and changed.isdisjoint(protected)
    assert maximum_weight_error <= .000001
    return {
        'vertices': len(after['rest']),
        'triangles': after['triangles'],
        'bones': len(after['rig']),
        'materials': after['materials'],
        'uvLayers': list(after['uvs']),
        'neutralPositionMaxDeltaUU': rest_delta,
        'cornerNormalMaxDelta': normal_delta,
        'bindMaxComponentDeltaBlenderUnits': bind_delta,
        'roundtripWeightMaxDelta': maximum_weight_error,
        'changedWeightVertices': len(changed),
        'protectedWeightVertices': len(protected),
        'weightScale': 255,
        'maxInfluences': max(map(len, after['weights'])),
    }


def read_samples(model, action, start, count):
    scene, rig, (mesh,) = model
    with cast.core.scene_context(scene):
        data = rig.animation_data_create()
        data.action = action.action
        data.action_slot = action.action_slot
        poses = []
        for index in range(count):
            frame = start + index / 2
            scene.frame_set(math.floor(frame), subframe=frame % 1)
            poses.append(coordinates(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())))
    return np.stack(poses)


def edge_metrics(poses, edges, lengths):
    sampled = np.linalg.norm(poses[:, edges[:, 0]] - poses[:, edges[:, 1]], axis=2)
    severe = (sampled > lengths * 5.) & (sampled - lengths > .9)
    return {
        'maxSevereEdgesInPose': int(severe.sum(axis=1).max()),
        'uniqueSevereEdges': int(severe.any(axis=0).sum()),
        'severeEdgeSamples': int(severe.sum()),
        'affectedFrameSamples': np.flatnonzero(severe.any(axis=1)).tolist(),
    }


def compare_clip(repo, record, old, new, baseline, protected, changes, scale):
    source = repo / record['source']
    assert digest(source) == record['sha256']
    _, anim_rig, _ = import_fbx(source)
    action = anim_rig.animation_data
    start, end = action.action.frame_range
    count = round(2 * (end - start)) + 1
    assert count == record['samples']
    poses_a = read_samples(old, action, start, count)
    poses_b = read_samples(new, action, start, count)
    edges, rest = baseline['edges'], baseline['rest']
    lengths = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    error = np.linalg.norm(poses_a - poses_b, axis=2)
    locked_drift = float(error[:, protected].max())
    assert locked_drift <= .0001
    fixed = np.ones(len(rest), dtype=bool)
    fixed[changes] = False
    assert float(error[:, fixed].max()) <= .0001
    after = edge_metrics(poses_b, edges, lengths)
    assert after['maxSevereEdgesInPose'] == 0
    return {
        'source': record['source'],
        'sha256': record['sha256'],
        'samples': count,
        'before': edge_metrics(poses_a, edges, lengths),
        'after': after,
        'protectedPoseMaxDeltaUU': locked_drift,
        'changedPoseMaxDeltaUU': float(error[:, changes].max()),
        'changedPoseP95DeltaUU': float(np.quantile(error[:, changes], .95)),
        'scaledBodyRadiusBeforeUU': float(np.linalg.norm(poses_a[:, :, :2], axis=2).max() * scale),
        'scaledBodyRadiusAfterUU': float(np.linalg.norm(poses_b[:, :, :2], axis=2).max() * scale),
    }, poses_a, poses_b


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, default=Path.cwd())
    cli.add_argument('--weights', type=Path, required=True)
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--poses', type=Path, help='optional scratch array for rendering the worst baseline pose')
    args = cli.parse_args(sys.argv[sys.argv.index('--') + 1:])
    args.out.mkdir(parents=True)
    source_info = read_json(args.repo / ASSET / 'lod45/lod-report.json')['output']
    source = args.repo / ASSET / 'lod45' / source_info['file']
    clips = read_json(args.repo / ASSET / 'skin-probe.json')
    patch = read_json(args.weights)
    assert patch['sourceSha256'] == source_info['sha256'] == digest(source)
    assert tuple(patch['bones']) == SLEEVE_BONES
    changes = {int(index): row for index, row in patch['weights255'].items()}
    assert len(changes) == len(patch['weights255'])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, rig, (mesh,) = import_fbx(source)
    before = mesh_data(rig, mesh)
    protected = protect_rigid_vertices(before['weights'], before['edges'])
    apply_weights(mesh, before['weights'], protected, changes)
    target = args.out / 'SK_Merlin_TabletopMetalSleeveWeights.fbx'
    export_candidate(scene, rig, mesh, target, args.repo)
    source_model = import_fbx(source)
    new_model = import_fbx(target)
    after = mesh_data(new_model[1], new_model[2][0])
    report = compare_meshes(before, after, protected, changes)
    motion = {}
    for clip, row in clips['clips'].items():
        result, poses_a, poses_b = compare_clip(args.repo, row, source_model, new_model, before,
                                                 protected, sorted(changes), clips['engineScale'])
        motion[clip] = result
        if clip == 'LungeAttack' and args.poses:
            sample = 18
            np.savez_compressed(args.poses, baseline=poses_a[sample], candidate=poses_b[sample],
                                triangles=np.array([face for face, _ in before['faces']]), changed=sorted(changes))
        print(f"{clip}: {result['samples']} samples, {result['before']['uniqueSevereEdges']} → {result['after']['uniqueSevereEdges']} severe edges", flush=True)
    assert motion['LungeAttack']['before']['uniqueSevereEdges'] == 9
    with (args.out / 'report.json').open('w', encoding='utf-8') as handle:
        json.dump({'schema': 1, 'status': 'verified_in_blender',
                   'source': {'file': source.relative_to(args.repo).as_posix(), 'sha256': digest(source)},
                   'candidate': {'file': target.name, 'sha256': digest(target)},
                   'weightPatchSha256': digest(args.weights), 'roundtrip': report,
                   'sampleRateHz': 48, 'scope': 'four historical Merlin motion clips, no animation selection',
                   'boardRadiusLimitUU': 33.6, 'clips': motion}, handle, indent=2)
        handle.write('\n')


if __name__ == '__main__':
    main()
