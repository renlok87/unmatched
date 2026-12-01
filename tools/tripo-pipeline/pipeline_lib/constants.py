"""Shared constants, schemas, paths, exit codes, and core types for tripo-pipeline."""

from __future__ import annotations

import os
import sys
from pathlib import Path

TOOL_NAME = "tripo-pipeline"
TOOL_VERSION = "0.8.0"  # 0.8.0 (W5c): skeletal-adopt ue.target_skeleton (mesh onto a canonical hero skeleton)
# 0.7.0 (W5c): profile skeletal-adopt (H2 bakes into UE)
TOOL_DESCRIPTION = "tripo-pipeline: local, resumable, idempotent pipeline scaffold for Tripo results."
RUN_SCHEMA = "unmatched.tripo-pipeline.run/1"
SPEC_SCHEMA = "unmatched.tripo-pipeline.source-spec/1"
REQUEST_SCHEMA = "unmatched.tripo-pipeline.generation-request/1"
BUILD_PROFILE_SCHEMA = "unmatched.tripo-pipeline.build-profile/1"
VERIFY_LOGIC_VERSION = "verify/1"
PREFLIGHT_LOGIC_VERSION = "preflight/4"
UE_IMPORT_LOGIC_VERSION = "ue-import/2"
UE_CANDIDATE_LOGIC_VERSION = "ue-candidate/7"  # /4: socket bones use the UE bone name ('.' -> '_');
# /6: a vertex-mask base is imported with its vertex colours by editor Python;
# /7 (0.6.0, W4-B): both meshes through UE_PY_IMPORT_FBX (explicit legacy FbxFactory + FbxImportUI, normal import
# method ImportNormals, Nanite off), material route "um-master" (MI of M_UM_Figure / M_UM_BaseMarker, hex team colours
# through FLinearColor::FromSRGBColor), checks nanite == false, normal method, factory, parent material
UE_NORMAL_IMPORT_METHOD = "FBXNIM_IMPORT_NORMALS"  # UM_FBX_v1 writes normals, no tangent layer (use_tspace off)
UE_PY_IMPORT_FBX = r'''"""tripo-pipeline ue-import: FBX import with an explicit legacy FbxFactory (run inside the live editor).

Why not MCP import_file (engine gate memo, importer topic; W4-B): MCP StaticMeshTools/SkeletalMeshTools.import_file
build an FbxImportUI but take no normal import method (the skeletal default is ComputeNormals, while the production
ArtPreview Medusa was imported with its FBX normals) and no vertex-colour option (a vertex-mask base lost its mask,
T3.1). AssetTools only switches to Interchange when a task has no factory (AssetTools.cpp), so the explicit FbxFactory
also pins the legacy importer independently of Interchange.FeatureFlags.Import.FBX. Nothing global is changed: the
options live on this task's FbxImportUI only (changing a class default dirtied 47 packages in T3.1).
args: {"kind": "static" | "skeletal", "folder_path", "asset_name", "source_file", "import_materials",
       "import_textures", "combine_meshes", "vertex_colors": "replace" | "ignore", "normal_import_method",
       "skeleton": null | "/Game/.../SK_Hero_Skeleton.SK_Hero_Skeleton", "out"}
skeleton (0.8.0, profile skeletal-adopt ue.target_skeleton): the skeletal mesh is imported onto that existing
(canonical) skeleton instead of creating <asset>_Skeleton next to it; the skeleton is read back and reported and
is never listed as imported (the run does not own it).
"""
import json
import sys

import unreal as u

a = json.load(open(sys.argv[-1], encoding="utf-8"))
res = {"kind": a["kind"], "factory": "FbxFactory", "normal_import_method": a["normal_import_method"],
       "vertex_colors": a.get("vertex_colors", "ignore")}


def setp(obj, name, value):
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception:  # noqa: BLE001 - optional property (engine version)
        return False


try:
    if u.EditorAssetLibrary.does_asset_exist("%s/%s" % (a["folder_path"], a["asset_name"])):
        raise RuntimeError("import_asset: %s at %s already exists" % (a["asset_name"], a["folder_path"]))
    skeletal = a["kind"] == "skeletal"
    kind = u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_STATIC_MESH
    o = u.FbxImportUI()
    o.set_editor_property("automated_import_should_detect_type", False)
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", skeletal)
    o.set_editor_property("mesh_type_to_import", kind)
    o.set_editor_property("original_import_type", kind)
    o.set_editor_property("import_materials", bool(a["import_materials"]))
    o.set_editor_property("import_textures", bool(a["import_textures"]))
    o.set_editor_property("import_animations", False)
    method = getattr(u.FBXNormalImportMethod, a["normal_import_method"])
    if skeletal:
        o.set_editor_property("create_physics_asset", False)
        if a.get("skeleton"):
            target_skel = u.load_asset(a["skeleton"])
            if target_skel is None or not isinstance(target_skel, u.Skeleton):
                raise RuntimeError("target skeleton not found: %s" % a["skeleton"])
            o.set_editor_property("skeleton", target_skel)
        d = o.get_editor_property("skeletal_mesh_import_data")
        setp(d, "import_morph_targets", False)
    else:
        d = o.get_editor_property("static_mesh_import_data")
        d.set_editor_property("combine_meshes", bool(a.get("combine_meshes", True)))
        d.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE
                              if a.get("vertex_colors") == "replace" else u.VertexColorImportOption.IGNORE)
        if a.get("generate_lightmap_uvs") is not None:
            # 0.9.0: a base with an authored UV1 (M_UM_Figure_v2 detail in metres) must not get UV1 overwritten
            res["generate_lightmap_uvs_set"] = setp(d, "generate_lightmap_u_vs", bool(a["generate_lightmap_uvs"]))
    d.set_editor_property("normal_import_method", method)
    d.set_editor_property("import_uniform_scale", 1.0)
    res["build_nanite_option_set_false"] = setp(d, "build_nanite", False)
    t = u.AssetImportTask()
    t.set_editor_property("filename", a["source_file"])
    t.set_editor_property("destination_path", a["folder_path"])
    t.set_editor_property("destination_name", a["asset_name"])
    t.set_editor_property("replace_existing", False)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    t.set_editor_property("factory", u.FbxFactory())
    t.set_editor_property("options", o)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    res["imported"] = [str(x) for x in t.get_editor_property("imported_object_paths")]
    if not res["imported"]:
        raise RuntimeError("the import produced no assets")
    asset = u.load_asset("%s/%s" % (a["folder_path"], a["asset_name"]))
    aid = asset.get_editor_property("asset_import_data") if asset else None
    res["asset_import_data_class"] = aid.get_class().get_name() if aid else None
    if aid is not None:
        nim = aid.get_editor_property("normal_import_method")
        res["normal_import_method_read_back"] = getattr(nim, "name", str(nim))
    if not skeletal and asset is not None:
        try:  # 0.9.0: UV channels of LOD0 and the lightmap-UV build setting, read back
            sms = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
            res["uv_channels_lod0"] = int(sms.get_num_uv_channels(asset, 0))
            bs = sms.get_lod_build_settings(asset, 0)
            res["build_generate_lightmap_uvs"] = bool(bs.get_editor_property("generate_lightmap_u_vs"))
        except Exception as exc:  # noqa: BLE001 - measurement only
            res["uv_read_back_error"] = str(exc)
    if skeletal and asset is not None:
        # the skeleton created next to the mesh is part of the import (MCP import_file also returned it)
        skel = asset.get_editor_property("skeleton")
        if skel is not None:
            res["skeleton_read_back"] = skel.get_path_name()
            if not a.get("skeleton"):
                res["imported"].append(skel.get_path_name())
except Exception as exc:  # noqa: BLE001 - reported to the CLI
    res["error"] = "%s: %s" % (type(exc).__name__, exc)
with open(a["out"], "w", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
'''
UE_PY_LAUNCHER = r'''"""tripo-pipeline editor-Python launcher: proves to the CLI that the typed command started, then runs
the target script with the same arguments (McpUnreal.editor_python)."""
import runpy
import sys

with open(r"@STARTED@", "w", encoding="utf-8") as handle:
    handle.write("started\n")
sys.argv = [r"@TARGET@"] + sys.argv[1:]
runpy.run_path(r"@TARGET@", run_name="__main__")
'''
UE_STATIC_LOGIC_VERSION = "ue-static-candidate/2"  # /2 (0.6.0): checks nanite == false, normal import method, master
ADOPT_LOGIC_VERSION = "adopt/1"
# skeletal-adopt (0.7.0): ue-import of an adopted skeletal candidate = exec_ue_candidate on the adopt report's views,
# plus the skeletal LOD/triangle measurement in the editor (UE_PY_MEASURE_SKELETAL)
UE_SKELETAL_ADOPT_LOGIC_VERSION = "ue-skeletal-adopt/1"
UE_PY_MEASURE_SKELETAL = r'''"""tripo-pipeline ue-import: skeletal mesh measurement (run inside the live editor).

MCP SkeletalMeshTools has no triangle count: LOD triangles are read through GeometryScript
(copy_mesh_from_skeletal_mesh into a transient DynamicMesh; nothing is created or saved).
args: {"mesh": "/Game/.../SK_X.SK_X", "lods": <LOD count from MCP>, "out"}
"""
import json
import sys

import unreal as u

a = json.load(open(sys.argv[-1], encoding="utf-8"))
res = {"mesh": a["mesh"], "triangles": [], "vertices": []}
try:
    mesh = u.load_asset(a["mesh"])
    if mesh is None:
        raise RuntimeError("asset not found: %s" % a["mesh"])
    for lod in range(max(1, int(a.get("lods") or 1))):
        dm = u.DynamicMesh()
        read = u.GeometryScriptMeshReadLOD()
        read.set_editor_property("lod_index", lod)
        _dm, outcome = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
            mesh, dm, u.GeometryScriptCopyMeshFromAssetOptions(), read)
        if "SUCCESS" not in str(outcome):
            raise RuntimeError("LOD %d: %s" % (lod, outcome))
        res["triangles"].append(int(u.GeometryScript_MeshQueries.get_num_triangle_i_ds(dm)))
        res["vertices"].append(int(u.GeometryScript_MeshQueries.get_vertex_count(dm)))
        try:  # 0.9.0: UV sets of the LOD (M_UM_Figure_v2 reads UV1 in metres)
            res.setdefault("uv_sets", []).append(int(u.GeometryScript_MeshQueries.get_num_uv_sets(dm)))
        except Exception as exc:  # noqa: BLE001 - measurement only
            res["uv_sets_error"] = str(exc)
    res["method"] = "GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh + get_num_triangle_i_ds"
except Exception as exc:  # noqa: BLE001 - reported to the CLI
    res["error"] = "%s: %s" % (type(exc).__name__, exc)
with open(a["out"], "w", encoding="utf-8", newline="\n") as handle:
    handle.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
'''

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_CONFLICT = 3
EXIT_LOCKED = 4
EXIT_NEEDS_RESUME = 5
EXIT_INTERRUPTED = 75

# Inside pipeline_lib/constants.py, parents[1] is tools/tripo-pipeline/.
TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

BLENDER_SCRIPTS = {
    "import": TOOL_DIR / "blender" / "import_source.py",
    "export": TOOL_DIR / "blender" / "export_fbx.py",
    "build": TOOL_DIR / "blender" / "build_candidate.py",
    "ao_bake": TOOL_DIR / "blender" / "bake_ao.py",  # atlas sub-step (atlas.ao_bake), always headless
}
ATLAS_SCRIPT = TOOL_DIR / "candidate" / "atlas.py"
BUILD_LIBRARY = TOOL_DIR / "blender" / "candidate_build"  # the build stage's library (loaded by build_candidate.py)
DEFAULT_FBX_PRESET = "blender/_tools/presets/UM_FBX_v1.json"  # repo-relative; ART-001 PASS 2026-09-27
FBX_PRESET_NAME = "UM_FBX_v1"
FBX_PRESET_KEYS = ("name", "axis_forward", "axis_up", "export_space_rotation_z_degrees", "temporary_data_scale",
                   "patch_fbx_unit_scale_to", "apply_unit_scale", "apply_scale_options", "use_triangles",
                   "mesh_smooth_type", "add_leaf_bones", "primary_bone_axis", "secondary_bone_axis", "path_mode")
DEFAULT_BLENDER = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
DEFAULT_UE_ROOT = "C:/Program Files/Epic Games/UE_5.9"
DEFAULT_MCP_CLIENTS = Path(os.environ.get("UNMATCHED_MCP_CLIENTS") or (Path.home() / ".claude" / "mcp-servers" / "clients"))
BACKENDS = ("headless", "mcp")
PASSTHROUGH = "passthrough"
CANDIDATE = "skeletal-candidate"
STATIC = "static-candidate"
SKELETAL_ADOPT = "skeletal-adopt"  # 0.7.0: an externally built skeletal candidate (H2 bake), see skeletal_adopt.py
PROFILES = (PASSTHROUGH, CANDIDATE, STATIC, SKELETAL_ADOPT)
BUILD_PROFILE_KINDS = (CANDIDATE, STATIC, SKELETAL_ADOPT)  # profiles that read --build-profile
SKELETAL_KINDS = (CANDIDATE, SKELETAL_ADOPT)  # profiles whose ue-import is exec_ue_candidate
STAGES = ("preflight", "import", "verify", "export")  # passthrough profile (T3)
CANDIDATE_STAGES = ("preflight", "import", "verify", "atlas", "build")
# static-candidate: the candidate FBX/BC/N/ORM were built outside this tool (static_prop_candidate.py);
# `adopt` pins their bytes against the candidate report before the UE stage imports them.
STATIC_STAGES = ("preflight", "adopt")
SKELETAL_ADOPT_STAGES = ("preflight", "adopt")  # skeletal-adopt: adopt pins the H2 bake (skeletal_adopt.py)
UE_STAGE = "ue-import"
ALL_STAGES = STAGES + (UE_STAGE,)
KNOWN_STAGES = ("preflight", "import", "verify", "export", "atlas", "build", "adopt", UE_STAGE)
UE_ALLOWED_ROOT = "/Game/PipelineCandidates/"
UE_TOOLSETS = {
    "asset": "editor_toolset.toolsets.asset.AssetTools",
    "static": "editor_toolset.toolsets.static_mesh.StaticMeshTools",
    "skeletal": "editor_toolset.toolsets.skeletal_mesh.SkeletalMeshTools",
    "texture": "editor_toolset.toolsets.texture.TextureTools",
    "material": "editor_toolset.toolsets.material.MaterialTools",
    "instance": "editor_toolset.toolsets.material_instance.MaterialInstanceTools",
    "object": "editor_toolset.toolsets.object.ObjectTools",
    "logs": "EditorToolset.LogsToolset",
    "slate": "SlateInspectorToolset.SlateInspectorToolset",
}
ATLAS_TIMEOUT_S = 600
DEFAULT_UE_DIMENSION_TOLERANCE = 0.01  # fraction of the Blender-measured size
SERVICES = {"tripo-studio": "studio-credits", "tripo-api": "api-credits"}
GENERATION_MODES = ("multi-view", "single-image", "text")
MAX_TRIPO_IMAGE_BYTES = 20_000_000
DEFAULT_TRIANGLE_LOSS_TOLERANCE = 0.001  # fraction; Blender's glTF importer may drop degenerate tris
BLENDER_TIMEOUT_S = 1800

STATUS_LEGEND = {
    "proposed": "предложено — план или норматив без проверки",
    "measured": "измерено — число получено инструментом из файла",
    "technically_imported": "технически импортировано — файл прочитан/записан без ошибок, контракты проверены",
    "art_accepted": "художественно принято — только решением арт-трека; этот инструмент его не ставит",
}

# build-library modules the AO bake imports (their bytes are part of the atlas fingerprint)
AO_BAKE_LIBRARY = ("__init__.py", "core.py", "measure.py", "mesh_ops.py", "orientation.py")

UE_TEAM_COLOR_MODES = ("multiply", "mask", "none")  # skeletal-candidate atlas material (ue.team_color_mode)
UE_BASE_MATERIAL_MODES = ("atlas-instance", "vertex-mask")  # base material (ue.base_material_mode)
UE_MATERIAL_ROUTES = ("own-material", "um-master")  # ue.material_route (0.6.0; absent = own-material)

IMPORTER_SIDE_PRODUCT_CLASSES = ("Material", "MaterialInstanceConstant", "Texture2D")
UE_DELETE_RANK = {"MaterialInstanceConstant": 0, "SkeletalMesh": 1, "StaticMesh": 1, "PhysicsAsset": 1,
                  "Skeleton": 2, "Material": 3, "Texture2D": 4}

# 2x2 maps of Blender (x, y) onto UE (x, y); z is up in both. Named by where Blender -Y (front) lands.
AXIS_MAPS = [((1, 0), (0, 1)), ((1, 0), (0, -1)), ((-1, 0), (0, 1)), ((-1, 0), (0, -1)),
             ((0, 1), (1, 0)), ((0, 1), (-1, 0)), ((0, -1), (1, 0)), ((0, -1), (-1, 0))]
AXIS_NAMES = {(1, 0): "+X", (-1, 0): "-X", (0, 1): "+Y", (0, -1): "-Y"}
AXIS_VECTORS = {v: k for k, v in AXIS_NAMES.items()}

ADOPT_PRESET_KEYS = ("axis_forward", "axis_up", "export_space_rotation_z_degrees", "temporary_data_scale",
                     "patch_fbx_unit_scale_to", "apply_scale_options", "use_triangles", "mesh_smooth_type",
                     "path_mode")

EXPORT_OUTPUT_PREFIX = "export/"
SNAPSHOT_EXCLUDE = {"journal.jsonl", "run.lock"}


class PipelineError(Exception):
    def __init__(self, message: str, code: int = EXIT_FAILED):
        super().__init__(message)
        self.code = code


class StageResult:
    def __init__(self, outputs: dict, summary: dict, passed: bool, error: str | None = None):
        self.outputs = outputs  # final relpath -> staging Path
        self.summary = summary
        self.passed = passed
        self.error = error
