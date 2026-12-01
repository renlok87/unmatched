"""Import or reopen the pilot rig candidates in a disposable Unreal project."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path

import unreal as ue

import sys
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402


PROJECT_NAME = "TabletopRigImportProbe"
SOURCE_TAG = "UM_SourceFbxSha256"
CANONICAL_MERLIN = "/Game/PipelineCandidates/Merlin/Rig/SK_Merlin_Skeleton"
PROBE_FOLDER = "/Game/RigImportProbe"


def read_json(path):
    return _common_load_json(path)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def same(actual, expected, tolerance, label):
    if not math.isclose(actual, expected, abs_tol=tolerance):
        raise RuntimeError(f"{label}: imported {actual:.6f}, expected {expected:.6f}")


def load_asset(path, cls):
    asset = ue.load_asset(path)
    if not isinstance(asset, cls):
        raise RuntimeError(f"{path} did not resolve to {cls.__name__}")
    return asset


def path_record(repo, body_path, body_sha, base_path, contract, parents, triangles):
    base = contract["base"]
    paths = {role: repo / name for role, name in (("body", body_path), ("base", base_path))}
    hashes = {"body": body_sha, "base": base["sha256"]}
    for role, path in paths.items():
        if digest(path) != hashes[role]:
            raise RuntimeError(f"Source file mismatch: {path}")
    return {
        "paths": paths,
        "hashes": hashes,
        "contract": contract,
        "parents": parents,
        "triangles": triangles,
    }


def with_published_bounds(spec, published):
    center, half_size = published["bodyBoundsUU"]["center"], published["bodyBoundsUU"]["halfSize"]
    return {
        **spec,
        "publishedBounds": {
            "bodyBoundsUU": {
                "minimum": [c - h for c, h in zip(center, half_size)],
                "maximum": [c + h for c, h in zip(center, half_size)],
            },
            "pedestalBoundsUU": published["pedestalBoundsUU"],
        },
        "contactPointToleranceUU": 0.001,
    }


def sources(repo):
    genesis = repo / "art/pipeline-candidates/ASSET-THE-GENIE-001/20261128-cast-rig-probe"
    genie = read_json(genesis / "rig-probe.json")
    merlin_lod = repo / "art/pipeline-candidates/ASSET-MERLIN-001/20261128-cast-skin-probe/lod45"
    merlin_cast = repo / "art/pipeline-candidates/ASSET-MERLIN-001/20261127-cast-preview/export"
    merlin = read_json(merlin_lod / "lod-report.json")
    diagram = read_json(repo / "docs/art-pipeline/rig/rig-contract.json")
    merlin_rig = diagram["skeletons"]["UM_HUMANOID_17_v2"]
    merlin_bones = merlin_rig["bones"]
    merlin_parents = {
        bone["name"]: bone["parent"] for bone in merlin_bones if bone["name"] != "weapon.L"
    }
    wrapper = merlin_rig["armature_object"]["name"]
    merlin_parents["root"] = wrapper
    merlin_parents[wrapper] = None

    chupacabra_probe = repo / "art/pipeline-candidates/ASSET-CHUPACABRA-001/20261128-cast-rig-probe"
    chupacabra_batch = repo / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-05"
    chupacabra = read_json(chupacabra_probe / "rig-probe.json")
    if len(chupacabra["boneParents"]) != 19 or chupacabra["mesh"]["triangles"] != 45_000:
        raise RuntimeError("Chupacabra probe must have 19 bones and 45,000 triangles.")
    published = read_json(chupacabra_batch / "ue-source-cast-verify.json")["figures"]["Chupacabra"]
    chupa_spec = path_record(
        repo, chupacabra_probe / chupacabra["candidateFbx"]["file"], chupacabra["candidateFbx"]["sha256"],
        chupacabra["publishedBase"]["path"],
        read_json(chupacabra_batch / "exports/Chupacabra/build-report.json")["ue_import_contract"],
        chupacabra["boneParents"], chupacabra["mesh"]["triangles"],
    )
    chupa_spec = with_published_bounds(chupa_spec, published)
    sinbad_probe = repo / "art/pipeline-candidates/ASSET-SINBAD-001/20261128-cast-rig-probe"
    sinbad_batch = repo / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-03"
    sinbad_cast = sinbad_batch / "exports/Sinbad"
    sinbad = read_json(sinbad_probe / "rig-probe.json")
    sinbad_contract = read_json(sinbad_cast / "build-report.json")["ue_import_contract"]
    sinbad_spec = path_record(
        repo, sinbad_probe / sinbad["candidateFbx"]["file"], sinbad["candidateFbx"]["sha256"],
        sinbad_cast / sinbad_contract["base"]["file"], sinbad_contract,
        sinbad["boneParents"], sinbad["mesh"]["triangles"],
    )
    published = read_json(sinbad_batch / "ue-source-cast-verify.json")["figures"]["Sinbad"]
    sinbad_spec = with_published_bounds(sinbad_spec, published)
    return {
        "TheGenie": path_record(
            repo, genesis / genie["candidateFbx"]["path"], genie["candidateFbx"]["sha256"],
            genie["sourceBase"]["path"],
            read_json((repo / genie["sourceBody"]["path"]).with_name("build-report.json"))["ue_import_contract"],
            genie["boneParents"], genie["triangles"],
        ),
        "Merlin": path_record(
            repo, merlin_lod / merlin["output"]["file"], merlin["output"]["sha256"],
            merlin_cast / "SM_Merlin_TabletopMetal_Base.fbx",
            read_json(merlin_cast / "blender-build.json")["ue_import_contract"],
            merlin_parents, merlin["triangles"]["candidate"],
        ),
        "Chupacabra": chupa_spec,
        "Sinbad": sinbad_spec,
    }


def import_asset(source, path, cls, signature, skeleton):
    skeletal = cls is ue.SkeletalMesh
    kind = ue.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else ue.FBXImportType.FBXIT_STATIC_MESH
    options = ue.FbxImportUI()
    for key, value in {
        "automated_import_should_detect_type": False,
        "import_mesh": True,
        "import_as_skeletal": skeletal,
        "mesh_type_to_import": kind,
        "original_import_type": kind,
        "import_materials": False,
        "import_textures": False,
        "import_animations": False,
        "create_physics_asset": False,
    }.items():
        options.set_editor_property(key, value)
    if skeletal:
        settings = options.get_editor_property("skeletal_mesh_import_data")
        options.set_editor_property("skeleton", skeleton)
        settings.set_editor_property("update_skeleton_reference_pose", False)
        settings.set_editor_property("use_t0_as_ref_pose", False)
    else:
        settings = options.get_editor_property("static_mesh_import_data")
        settings.set_editor_property("combine_meshes", True)
        settings.set_editor_property("auto_generate_collision", False)
    settings.set_editor_property("import_uniform_scale", 1.0)
    settings.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    task = ue.AssetImportTask()
    folder, name = path.rsplit("/", 1)
    for key, value in {
        "filename": source.as_posix(),
        "destination_path": folder,
        "destination_name": name,
        "replace_existing": False,
        "automated": True,
        "save": False,
        "factory": ue.FbxFactory(),
        "options": options,
    }.items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = load_asset(path, cls)
    ue.EditorAssetLibrary.set_metadata_tag(asset, SOURCE_TAG, signature)
    if not ue.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return asset


def hierarchy(mesh):
    component = ue.SkeletalMeshComponent()
    component.set_skeletal_mesh_asset(mesh)
    result = {}
    for i in range(component.get_num_bones()):
        name = component.get_bone_name(i)
        parent = component.get_parent_bone(name)
        result[str(name)] = None if str(parent).lower() in ("", "none") else str(parent)
    return result


def lod_geometry(asset, copy_mesh):
    mesh = ue.DynamicMesh()
    _, outcome = copy_mesh(asset, mesh, ue.GeometryScriptCopyMeshFromAssetOptions(), ue.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(outcome).upper():
        raise RuntimeError(f"Could not read {asset.get_path_name()} LOD0: {outcome}")
    _, vectors, _ = ue.GeometryScript_MeshQueries.get_all_vertex_positions(mesh, True)
    points = [(v.x, v.y, v.z) for v in ue.GeometryScript_List.convert_vector_list_to_array(vectors)]
    if not points:
        raise RuntimeError(f"Empty LOD0 for {asset.get_path_name()}")
    return points, mesh.get_triangle_count()


def xyz(points, fn):
    return [round(fn(point[i] for point in points), 5) for i in range(3)]


def close_contacts(points, anchors, base_top, point_tolerance):
    contacts = {}
    for label, expected in anchors.items():
        nearest = min(points, key=lambda p: math.dist(p, expected))
        distance = math.dist(nearest, expected)
        same(distance, 0.0, point_tolerance, f"{label} rest contact")
        same(nearest[2], base_top, 0.35, f"{label} relative to pedestal top")
        contacts[label] = {"positionUU": list(nearest), "distanceUU": round(distance, 6)}
    return contacts


def verify(body, base, spec, skeleton):
    for role, asset in (("body", body), ("base", base)):
        if ue.EditorAssetLibrary.get_metadata_tag(asset, SOURCE_TAG) != spec["hashes"][role]:
            raise RuntimeError(f"Source provenance differs for {asset.get_path_name()}")
    attached = body.get_editor_property("skeleton")
    if not attached or (skeleton and attached != skeleton):
        raise RuntimeError(f"Unexpected skeleton on {body.get_path_name()}")
    bones = hierarchy(body)
    ue_name = lambda name: name.replace(".", "_") if name is not None else None
    expected = {ue_name(name): ue_name(parent) for name, parent in spec["parents"].items()}
    if bones != expected:
        raise RuntimeError(f"Imported hierarchy differs: {bones}, expected {expected}")
    geometry = ue.GeometryScript_AssetUtils
    points, triangles = lod_geometry(body, geometry.copy_mesh_from_skeletal_mesh)
    base_points, base_triangles = lod_geometry(base, geometry.copy_mesh_from_static_mesh)
    if triangles != spec["triangles"]:
        raise RuntimeError(f"Expected {spec['triangles']} body triangles, read back {triangles}")
    body_min, body_max = xyz(points, min), xyz(points, max)
    base_min, base_max = xyz(base_points, min), xyz(base_points, max)
    contract = spec["contract"]
    pedestal = contract["base"]
    same(body_max[2], contract["body"]["top_uu"], 0.15, "Body top")
    same(base_min[2], pedestal["bottom_uu"], 0.15, "Pedestal bottom")
    same(base_max[2], pedestal["top_uu"], 0.15, "Pedestal top")
    for axis in range(2):
        same(base_max[axis] - base_min[axis], pedestal["diameter_uu"], 0.15, "Pedestal diameter")
    bounds = {
        "bodyBoundsUU": {"minimum": body_min, "maximum": body_max},
        "pedestalBoundsUU": {"minimum": base_min, "maximum": base_max},
    }
    for role, reference in spec.get("publishedBounds", {}).items():
        for limit in ("minimum", "maximum"):
            for axis, actual, expected in zip("XYZ", bounds[role][limit], reference[limit]):
                same(actual, expected, 0.001, f"{role} {limit} {axis}")
    contacts = close_contacts(
        points, contract["anchors_uu"], base_max[2], spec.get("contactPointToleranceUU", 0.35),
    )
    materials = [str(m.material_slot_name) for m in body.get_editor_property("materials")]
    if materials != ["TabletopCast"]:
        raise RuntimeError(f"Unexpected material slots on {body.get_path_name()}: {materials}")
    return {
        "bodyPath": body.get_path_name(),
        "basePath": base.get_path_name(),
        "sourceSHA256": spec["hashes"],
        "skeletonPath": attached.get_path_name(),
        "boneParents": bones,
        "lod0Triangles": triangles,
        "pedestalTriangles": base_triangles,
        **bounds,
        "contacts": contacts,
        "materialSlots": materials,
    }


def reference_transforms(skeleton):
    poses = ue.AnimPoseExtensions
    pose = poses.get_reference_pose(skeleton)
    result = {}
    for name in poses.get_bone_names(pose):
        transform = poses.get_ref_bone_pose(pose, name, ue.AnimPoseSpaces.LOCAL)
        result[str(name)] = [
            tuple(getattr(value, axis) for axis in axes)
            for value, axes in (
                (transform.translation, "xyz"), (transform.rotation, "xyzw"), (transform.scale3d, "xyz")
            )
        ]
    return result


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    descriptor = project / f"{PROJECT_NAME}.uproject"
    declared = read_json(descriptor)
    if declared.get("Modules") or not declared.get("DisableEnginePluginsByDefault") or project.parent.name == "unreal":
        raise RuntimeError("Run only against the disposable Blueprint-free import project.")
    repo = Path(os.environ["UM_TABLETOP_RIG_IMPORT_REPO"]).resolve()
    phase = os.environ["UM_TABLETOP_RIG_IMPORT_PHASE"]
    if phase not in ("import", "reopen") or project == repo or repo in project.parents:
        raise RuntimeError("Expected an import or reopen pass in a separate directory.")
    canonical_rel = "Content/" + CANONICAL_MERLIN.removeprefix("/Game/") + ".uasset"
    canonical_file = project / canonical_rel
    expected_hash = digest(repo / "unreal/Unmatched" / canonical_rel)
    if digest(canonical_file) != expected_hash:
        raise RuntimeError("The disposable Merlin skeleton does not match the project skeleton.")
    canonical = load_asset(CANONICAL_MERLIN, ue.Skeleton)
    canonical_rest = reference_transforms(canonical)
    figures = {}
    for name, spec in sources(repo).items():
        skeleton = canonical if name == "Merlin" else None
        folder = f"{PROBE_FOLDER}/{name}"
        assets = {}
        for role, cls in (("body", ue.SkeletalMesh), ("base", ue.StaticMesh)):
            path = f"{folder}/{name}_{role}"
            if phase == "import":
                if ue.EditorAssetLibrary.does_asset_exist(path):
                    raise RuntimeError(f"Probe output already exists: {path}")
                assets[role] = import_asset(spec["paths"][role], path, cls, spec["hashes"][role], skeleton)
            else:
                assets[role] = load_asset(path, cls)
        if phase == "import" and skeleton is None:
            new_skeleton = assets["body"].get_editor_property("skeleton")
            if not ue.EditorAssetLibrary.save_loaded_asset(new_skeleton, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save the generated {name} skeleton.")
        figures[name] = verify(assets["body"], assets["base"], spec, skeleton)
    if digest(canonical_file) != expected_hash or reference_transforms(canonical) != canonical_rest:
        raise RuntimeError("Import changed the isolated canonical Merlin skeleton.")
    report = {
        "phase": phase,
        "engineVersion": ue.SystemLibrary.get_engine_version(),
        "project": PROJECT_NAME,
        "merlinCanonicalSkeletonSHA256": expected_hash,
        "merlinCanonicalSkeletonRestUnchanged": True,
        "figures": figures,
    }
    (project / f"{phase}-receipt.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    ue.log(f"TABLETOP_RIG_IMPORT_PASS {phase}")


if __name__ == "__main__":
    run()
