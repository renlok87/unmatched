#!/usr/bin/env python3
"""tripo-pipeline: local, resumable, idempotent pipeline scaffold for Tripo results.

This tool NEVER talks to Tripo (no Studio automation, no API client, no network
imports at all). It registers Tripo results that already exist on disk, runs
local stages (Blender headless for import/export) and keeps a run manifest with
hashes, tool versions, costs and a stage journal. Documentation (Russian):
docs/art-pipeline/PIPELINE.md.

Commands:
  init               create/confirm a run directory and its config
  register-source    register an existing Tripo result from a source-spec JSON
  preflight          check tools, paths and hashes (also stage 0 of `run`)
  import             Blender: read the primary GLB into work/<basename>.blend
  verify             check the import against GLB structure and spec expectations
  export             Blender: deterministic FBX (preset UM_FBX_v1) + round-trip re-import check
                     (profile passthrough)
  atlas              Python/Pillow: pack part textures into BC/N/ORM atlas (profile skeletal-candidate);
                     profile options: atlas.exclude_parts, atlas.normal_renormalise, team_color.mask (TeamMask)
  build              Blender: skeletal candidate + separate base from a build profile, deterministic
                     FBX with the profile's preset (UM_FBX_v1: face -Y -> +X), round-trip and
                     reference checks (profile skeletal-candidate). The algorithm is chosen and
                     parameterised by the profile (build.flow: whole-figure = Medusa T4, seated-parts =
                     heroes: weapon split/parts/none, normalised or parametric base, closure caps,
                     per-face orientation vote, heat/rigid/wing/axis weights, anatomy, sockets);
                     library blender/candidate_build/, no per-asset builder scripts
  adopt              pin an externally built static prop candidate (FBX + BC/N/ORM, e.g. from
                     blender/static_prop_candidate.py) against its candidate/read-back reports
                     (profile static-candidate); copies nothing. Profile skeletal-adopt: pin an externally
                     built skeletal candidate (the H2 bake of a hero: SK + base FBX, 2K BC/N/ORM/TeamMask) against
                     the bake's own reports and normalise them for ue-import (skeletal_adopt.py); copies nothing
  ue-import          UE (only --backend mcp): import into /Game/PipelineCandidates/... without
                     duplicates and measure the import contracts
  run                all stages of the run's profile (skips up-to-date stages):
                       passthrough:        preflight -> import -> verify -> export [-> ue-import]
                       skeletal-candidate: preflight -> import -> verify -> atlas -> build [-> ue-import]
                       static-candidate:   preflight -> adopt [-> ue-import]
                       skeletal-adopt:     preflight -> adopt [-> ue-import]  (ue-import = the skeletal-candidate
                                           import on the adopted files: UM master MIs, legacy FbxFactory, sockets)
  resume             continue an interrupted run from the first unfinished stage
  status             print the manifest summary
  snapshot           hash every run file (proof of "no duplicates" between runs)
  prepare-generation dry-run package of generation inputs; never submits; refuses inputs + mode +
                     service that were already generated (any model label) unless
                     --allow-duplicate --duplicate-reason "..."

Backends (--backend, default headless):
  headless  Blender stages in a fresh `blender -b` process; UE stage refused
  mcp       Blender stages in the running Blender GUI through blender_mcp.py
            (addon socket 127.0.0.1:9876, execute_code, isolated temp scenes);
            UE stage in the running UnrealEditor through unreal_mcp.py
            (127.0.0.1:8123/mcp: AssetTools / StaticMeshTools / SkeletalMeshTools).
  MCP traffic goes through those external client scripts (subprocess); this
  file itself has no network code and never contacts Tripo.

FBX axes: every FBX this tool writes follows the verified preset UM_FBX_v1
(blender/_tools/presets/UM_FBX_v1.json, ART-001 PASS; 04-blender-production.md §1/§1.1):
authored front -Y is rotated to +X before export, so UE shows the front along +X.

Statuses written by this tool are only "measured" / "technically imported"; it
never marks anything as art-accepted and declares no budgets.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from pipeline_lib import (  # noqa: E402, F401
    ADOPT_LOGIC_VERSION,
    ADOPT_PRESET_KEYS,
    ALL_STAGES,
    AO_BAKE_LIBRARY,
    ATLAS_SCRIPT,
    ATLAS_TIMEOUT_S,
    AXIS_MAPS,
    AXIS_NAMES,
    AXIS_VECTORS,
    BACKENDS,
    BLENDER_SCRIPTS,
    BLENDER_TIMEOUT_S,
    BUILD_LIBRARY,
    BUILD_PROFILE_KINDS,
    BUILD_PROFILE_SCHEMA,
    CANDIDATE,
    CANDIDATE_STAGES,
    COMMANDS,
    Context,
    DEFAULT_BLENDER,
    DEFAULT_FBX_PRESET,
    DEFAULT_MCP_CLIENTS,
    DEFAULT_TRIANGLE_LOSS_TOLERANCE,
    DEFAULT_UE_DIMENSION_TOLERANCE,
    DEFAULT_UE_ROOT,
    EXIT_CONFLICT,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_LOCKED,
    EXIT_NEEDS_RESUME,
    EXIT_OK,
    EXIT_USAGE,
    EXPORT_OUTPUT_PREFIX,
    FBX_PRESET_KEYS,
    FBX_PRESET_NAME,
    GENERATION_MODES,
    HeadlessBlender,
    IMPORTER_SIDE_PRODUCT_CLASSES,
    KNOWN_STAGES,
    MAX_TRIPO_IMAGE_BYTES,
    McpBlender,
    McpUnreal,
    PASSTHROUGH,
    PREFLIGHT_LOGIC_VERSION,
    PROFILES,
    PipelineError,
    READ_ONLY,
    REQUEST_SCHEMA,
    RUN_SCHEMA,
    SERVICES,
    SKELETAL_ADOPT,
    SKELETAL_ADOPT_STAGES,
    SKELETAL_KINDS,
    SNAPSHOT_EXCLUDE,
    SPEC_SCHEMA,
    STAGES,
    STAGE_IMPL,
    STAGE_PROBES,
    STATIC,
    STATIC_STAGES,
    STATUS_LEGEND,
    StageResult,
    TOOL_DESCRIPTION,
    TOOL_DIR,
    TOOL_NAME,
    TOOL_VERSION,
    UE_ALLOWED_ROOT,
    UE_BASE_MATERIAL_MODES,
    UE_CANDIDATE_LOGIC_VERSION,
    UE_DELETE_RANK,
    UE_IMPORT_LOGIC_VERSION,
    UE_MATERIAL_ROUTES,
    UE_NORMAL_IMPORT_METHOD,
    UE_PY_IMPORT_FBX,
    UE_PY_LAUNCHER,
    UE_PY_MEASURE_SKELETAL,
    UE_SKELETAL_ADOPT_LOGIC_VERSION,
    UE_STAGE,
    UE_STATIC_LOGIC_VERSION,
    UE_TEAM_COLOR_MODES,
    UE_TOOLSETS,
    VERIFY_LOGIC_VERSION,
    _ATLAS_DEPS,
    _PROFILE_SCHEMA,
    _no_window,
    active_stages,
    adopted_skeletal_inputs,
    ao_bake_params,
    atlas_python_deps,
    atomic_write_text,
    base_stages,
    blend_rel,
    build_library_hashes,
    build_parser,
    build_reference_file,
    build_source_record,
    candidate_blend_rel,
    candidate_export_rels,
    candidate_socket_plan,
    canonical,
    client_command,
    client_script,
    cmd_init,
    cmd_prepare_generation,
    cmd_register,
    cmd_resume,
    cmd_run,
    cmd_snapshot,
    cmd_stage,
    cmd_status,
    cmd_ue_import,
    default_ue_folder,
    dump_json,
    exec_adopt,
    exec_adopt_skeletal,
    exec_atlas,
    exec_build,
    exec_export,
    exec_import,
    exec_preflight,
    exec_ue_candidate,
    exec_ue_import,
    exec_ue_static_candidate,
    exec_verify,
    execute_stage,
    fbx_preset,
    fbx_rel,
    fp_adopt,
    fp_atlas,
    fp_build,
    fp_export,
    fp_import,
    fp_preflight,
    fp_ue_import,
    fp_verify,
    import_contract_checks,
    inspect_file,
    inspect_glb,
    inspect_jpeg,
    inspect_png,
    interrupted_stages,
    is_within,
    load_build_profile,
    load_json,
    main as _runner_main,
    map_xy,
    match_axis_map,
    match_xy_map,
    material_route,
    new_manifest,
    now_iso,
    outputs_intact,
    pid_alive,
    print_outcome,
    probe_ue_import,
    profile_reference_hashes,
    profile_schema,
    promote,
    register_exports,
    rel_posix,
    repo_root,
    require_upstream,
    run_ao_bake,
    run_blender,
    run_client,
    run_profile,
    run_stages,
    sha256_file,
    sha256_json,
    skeletal_adopt,
    snapshot,
    source_file,
    stage_order,
    stage_output_sha,
    static_candidate_files,
    target_skeleton_of,
    team_linear,
    ue_bone_name,
    ue_delete_owned,
    ue_editor_measure,
    ue_import_fbx,
    ue_listing,
    ue_minmax,
    ue_obj,
    ue_object_path,
    ue_package,
    ue_plan,
    ue_safe,
    um_master_checks,
    um_master_instances,
    um_masters,
    unreal_client_override,
    validate_spec,
    within,
    write_json_atomic,
)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # RB-11/F47: UTF-8 even in a cp1251 pipe (agents' Bash tool)
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    return _runner_main(argv)


if __name__ == "__main__":
    sys.exit(main())
