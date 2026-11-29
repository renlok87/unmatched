"""Read the exact Jackalope pedestal render LOD in an isolated Unreal project."""
import hashlib
import json
import math
from pathlib import Path
import struct
import unreal as u

STEM = 'PipelineCandidates/TheJackalope/TabletopMetal/Meshes/SM_TheJackalope_TabletopMetal_Base'
EXPECTED_SHA256 = '6f33ec7b10ccdd3c734d53a167c1f4808834fa864c25c672d5fa1da6fa5c7769'
ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
LIMIT = 33.60
CELL = 84.0
TOP = 46.0

def f32(value):
    return struct.unpack('>f', struct.pack('>f', value))[0]

def mesh_positions(asset, lod_type):
    utils = u.GeometryScript_AssetUtils
    if utils.get_num_static_mesh_lods_of_type(asset, lod_type) < 1:
        raise RuntimeError(f'LOD0 is missing for {lod_type}')
    result, outcome = utils.copy_mesh_from_static_mesh(
        asset, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=lod_type, lod_index=0),
    )
    if 'SUCCESS' not in str(outcome).upper():
        raise RuntimeError(f'Could not read LOD0: {outcome}')
    _, vectors, _ = u.GeometryScript_MeshQueries.get_all_vertex_positions(result, True)
    return u.GeometryScript_List.convert_vector_list_to_array(vectors)

def measured_lod(asset, lod_type):
    positions = mesh_positions(asset, lod_type)
    if not positions:
        raise RuntimeError(f'No vertices in {lod_type}')
    farthest = max(positions, key=lambda p: math.hypot(p.x, p.y))
    return {
        'vertexCount': len(positions),
        'uniquePositions': len({(p.x,p.y,p.z) for p in positions}),
        'radiusUU': math.hypot(farthest.x, farthest.y),
        'farthestVertexUU': [farthest.x, farthest.y, farthest.z],
    }

def evaluate(budget, local_radius):
    rb = f32(budget)
    scale = max(.5, min(2., f32(rb / f32(TOP))))
    radial = local_radius * scale
    return {
        'registryBudgetUU': budget,
        'budgetFloat32': rb,
        'scaleFloat32': scale,
        'scaleBits': struct.pack('>f', scale).hex(),
        'radiusUU': radial,
        'cellDiameterPercent': 100 * 2 * radial / CELL,
        'marginUU': LIMIT - radial,
        'pass': radial <= LIMIT,
    }

def main():
    if ROOT.name != 'jackalope-render-lod0' or ROOT.parent.name != 'wolf-flow-refs':
        raise RuntimeError(f'Unexpected probe root: {ROOT}')
    package = ROOT / 'Content' / (STEM + '.uasset')
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise RuntimeError(f'Unexpected pedestal digest: {digest}')
    asset = u.load_asset('/Game/' + STEM)
    if not isinstance(asset, u.StaticMesh):
        raise TypeError(f'Expected static mesh for {STEM}')
    render = measured_lod(asset, u.GeometryScriptLODType.RENDER_DATA)
    source = measured_lod(asset, u.GeometryScriptLODType.SOURCE_MODEL)
    guard_budget = 73.59
    expected = evaluate(guard_budget, render['radiusUU'])
    if not expected['pass'] or not 79.95 <= expected['cellDiameterPercent'] <= 80:
        raise RuntimeError('Proposed budget leaves the intended envelope')
    proof = {
        'scope': 'Isolated copy of the exact pedestal asset loaded by the board client',
        'sourcePackage': 'Content/' + STEM + '.uasset',
        'assetObjectPath': asset.get_path_name(),
        'assetSHA256': digest,
        'ueVersion': u.SystemLibrary.get_engine_version(),
        'boardCellDiameterUU': CELL,
        'allowedRadiusUU': LIMIT,
        'registryFigureTopUU': TOP,
        'renderLOD0': render,
        'sourceLOD0': source,
        'registered73_6': evaluate(73.6, render['radiusUU']),
        'oneInputUlpDown73_59999': evaluate(73.59999, render['radiusUU']),
        'candidate73_59': expected,
        'boardExecutionsThisStep': 0,
    }
    (ROOT / 'render-lod0-footprint.json').write_text(
        json.dumps(proof, indent=2) + '\n', encoding='utf-8', newline='\n',
    )
    u.log('JACKALOPE_FOOTPRINT_PASS ' + json.dumps(proof, separators=(',', ':')))

main()
