"""Preflight, Blender (import/verify/export/build), and atlas stages."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .constants import (
    AO_BAKE_LIBRARY,
    ATLAS_SCRIPT,
    ATLAS_TIMEOUT_S,
    BACKENDS,
    BLENDER_SCRIPTS,
    BUILD_LIBRARY,
    CANDIDATE,
    DEFAULT_UE_ROOT,
    EXIT_USAGE,
    FBX_PRESET_NAME,
    PREFLIGHT_LOGIC_VERSION,
    PipelineError,
    SKELETAL_ADOPT,
    STATIC,
    StageResult,
    TOOL_DIR,
    TOOL_NAME,
    TOOL_VERSION,
    UE_ALLOWED_ROOT,
    VERIFY_LOGIC_VERSION,
)
from .context import Context, HeadlessBlender, client_script
from .io_utils import (
    _no_window,
    dump_json,
    inspect_glb,
    is_within,
    load_json,
    sha256_file,
)
from .spec import (
    build_library_hashes,
    build_reference_file,
    candidate_export_rels,
    fbx_preset,
    load_build_profile,
    profile_reference_hashes,
    profile_schema,
    run_profile,
    skeletal_adopt,
    source_file,
    static_candidate_files,
)


def run_blender(ctx: Context, stage: str, params: dict, staging: Path, marker: str) -> None:
    params_path = staging / "params.json"
    params_path.write_text(dump_json(params), encoding="utf-8")
    log_path = staging / ("%s.log" % stage)
    code, text = ctx.blender.run_stage(stage, params_path, staging)
    log_path.write_text(text, encoding="utf-8")
    # Blender can exit 0 after a Python error; require the marker and no traceback.
    if code != 0 or marker not in text or re.search(r"Traceback|Error: script failed", text):
        raise PipelineError("Blender stage %s failed (%s backend, exit %s); see %s"
                            % (stage, ctx.backend, code, log_path))


def blend_rel(manifest: dict) -> str:
    return "work/%s.blend" % manifest["config"]["export_basename"]


def fbx_rel(manifest: dict) -> str:
    return "export/%s.fbx" % manifest["config"]["export_basename"]


def stage_output_sha(manifest: dict, stage: str, rel: str) -> str | None:
    rec = manifest["stages"].get(stage) or {}
    out = (rec.get("outputs") or {}).get(rel)
    return out["sha256"] if out else None


_ATLAS_DEPS = {}


def atlas_python_deps() -> dict:
    """Pillow/numpy of the Python that runs the atlas stage (checked in a subprocess; this tool stays stdlib-only)."""
    if not _ATLAS_DEPS:
        code = ("import json, platform, PIL, numpy; print(json.dumps({'python': platform.python_version(), "
                "'pillow': PIL.__version__, 'numpy': numpy.__version__}))")
        try:
            proc = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=120, **_no_window())
            data = json.loads(proc.stdout.decode("utf-8").strip() or "{}")
            _ATLAS_DEPS.update(data, ok=proc.returncode == 0 and bool(data))
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            _ATLAS_DEPS.update(ok=False, error=str(exc))
    return dict(_ATLAS_DEPS)


def fp_preflight(ctx: Context) -> dict:
    m = ctx.manifest
    try:
        blender = ctx.blender_version()
    except PipelineError:
        blender = None  # reported as a failed check by exec_preflight
    return {
        "logic": PREFLIGHT_LOGIC_VERSION,
        "tool": TOOL_VERSION,
        "blender": blender,
        "backend": ctx.backend,
        "scripts": dict({k: sha256_file(v) for k, v in sorted(BLENDER_SCRIPTS.items())},
                        **{"build_library/" + k: v for k, v in build_library_hashes().items()}),
        "sources": {sid: {f["role"]: f["sha256"] for f in s["files"]} for sid, s in sorted(m["sources"].items())},
        "config": m["config"],
    }


def fp_import(ctx: Context) -> dict:
    m = ctx.manifest
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    return {"script": sha256_file(BLENDER_SCRIPTS["import"]), "blender": ctx.blender_version(),
            "backend": ctx.backend, "source_sha256": primary["sha256"], "blend": blend_rel(m)}


def fp_verify(ctx: Context) -> dict:
    m = ctx.manifest
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    spec = m["sources"][m["config"]["primary_source"]]["spec"]
    return {"logic": VERIFY_LOGIC_VERSION, "source_sha256": primary["sha256"],
            "import_report": stage_output_sha(m, "import", "reports/import-report.json"),
            "expectations": (spec.get("expectations") or {}).get(m["config"]["primary_role"]),
            "tolerance": m["config"]["triangle_loss_tolerance"]}


def fp_export(ctx: Context) -> dict:
    m = ctx.manifest
    preset = fbx_preset(ctx)
    return {"script": sha256_file(BLENDER_SCRIPTS["export"]), "blender": ctx.blender_version(),
            "backend": ctx.backend, "blend": stage_output_sha(m, "import", blend_rel(m)),
            "verify_report": stage_output_sha(m, "verify", "reports/verify-report.json"),
            "fbx": fbx_rel(m), "fbx_preset": {"path": preset["rel"], "sha256": preset["sha256"]}}


def exec_preflight(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    checks = {}

    def check(name, passed, **detail):
        checks[name] = dict(passed=bool(passed), **detail)

    check("python_version", sys.version_info >= (3, 10), measured=platform.python_version().rsplit(".", 1)[0])
    check("backend_known", ctx.backend in BACKENDS, measured=ctx.blender.describe())
    if ctx.backend == "mcp":
        check("blender_mcp_client_present", client_script(ctx.blender_mcp_cmd).is_file(),
              measured=client_script(ctx.blender_mcp_cmd).name)
    try:
        version = ctx.blender_version()
        check("blender_runnable", True, measured=version, backend=ctx.backend)
    except PipelineError as exc:
        check("blender_runnable", False, error=str(exc), backend=ctx.backend)
    ue_cfg = m["config"].get("ue")
    if ue_cfg:
        checks["ue_stage_runnable_with_backend"] = {
            "passed": True, "required": False, "measured": ctx.backend == "mcp",
            "note": "informational; ue-import runs only with --backend mcp (live editor via unreal_mcp.py)"}
        check("ue_folder_is_pipeline_candidate", ue_cfg["folder"].startswith(UE_ALLOWED_ROOT),
              measured=ue_cfg["folder"])
        if ctx.backend == "mcp":
            client = client_script(ctx.unreal_mcp_cmd) if ctx.unreal_mcp_cmd else TOOL_DIR / "review" / "ue_live.py"
            check("unreal_mcp_client_present", client.is_file(), measured=client.name)
    checks["profile"] = {"passed": True, "required": False, "measured": run_profile(m)}
    if run_profile(m) == CANDIDATE:
        try:
            profile, ppath = load_build_profile(ctx)
            check("build_profile_valid", True, measured={"path": m["config"]["build_profile"],
                                                         "id": profile["profile_id"], "sha256": sha256_file(ppath)})
            check("build_profile_role_is_primary", profile["source_role"] == m["config"]["primary_role"],
                  measured=profile["source_role"], expected=m["config"]["primary_role"])
            problems = profile_schema().validate(profile)
            check("build_profile_schema", not problems, measured={"flow": profile_schema().flow_of(profile),
                                                                  "problems": problems},
                  note="blender/candidate_build/profile_schema.py (the build stage validates the same way)")
            ref = (profile.get("orientation") or {}).get("per_face_reference")
            if ref:
                try:
                    ref_file = build_reference_file(ctx, profile)
                    check("build_reference_source_registered", True,
                          measured="%s:%s %s" % (ref["source_id"], ref["role"], ref_file["path"]))
                except PipelineError as exc:
                    check("build_reference_source_registered", False, error=str(exc),
                          note="orientation.per_face_reference names a source that register-source must add first")
        except PipelineError as exc:
            check("build_profile_valid", False, error=str(exc))
        check("build_library_present", (BUILD_LIBRARY / "__init__.py").is_file() and BLENDER_SCRIPTS["build"].is_file(),
              measured={"library": build_library_hashes()})
        deps = atlas_python_deps()
        check("atlas_python_deps", deps.get("ok"), measured=deps)
    elif run_profile(m) == STATIC:
        try:
            profile, ppath = load_build_profile(ctx)
            check("build_profile_valid", profile.get("kind") == STATIC,
                  measured={"path": m["config"]["build_profile"], "id": profile["profile_id"],
                            "kind": profile.get("kind"), "sha256": sha256_file(ppath)}, expected={"kind": STATIC})
            check("build_profile_role_is_primary", profile["source_role"] == m["config"]["primary_role"],
                  measured=profile["source_role"], expected=m["config"]["primary_role"])
            missing = [rel for rel in static_candidate_files(profile).values() if not ctx.repo_path(rel).is_file()]
            check("static_candidate_files_present", not missing, missing=missing)
        except (PipelineError, KeyError) as exc:
            check("build_profile_valid", False, error=str(exc))
        check("candidate_scripts_present", ATLAS_SCRIPT.is_file() and BLENDER_SCRIPTS["build"].is_file(),
              scripts={"atlas": sha256_file(ATLAS_SCRIPT) if ATLAS_SCRIPT.is_file() else None})
    elif run_profile(m) == SKELETAL_ADOPT:
        try:
            profile, ppath = load_build_profile(ctx)
            check("build_profile_valid", profile.get("kind") == SKELETAL_ADOPT,
                  measured={"path": m["config"]["build_profile"], "id": profile["profile_id"],
                            "kind": profile.get("kind"), "sha256": sha256_file(ppath)}, expected={"kind": SKELETAL_ADOPT})
            check("build_profile_role_is_primary", profile["source_role"] == m["config"]["primary_role"],
                  measured=profile["source_role"], expected=m["config"]["primary_role"])
            sa = skeletal_adopt()
            sa.pointers(profile)  # the bake's report format is known
            missing = [rel for rel in sa.candidate_files(profile).values() if not ctx.repo_path(rel).is_file()]
            check("skeletal_candidate_files_present", not missing, missing=missing)
        except (PipelineError, KeyError) as exc:
            check("build_profile_valid", False, error=str(exc))
        except Exception as exc:  # noqa: BLE001 - skeletal_adopt.AdoptError (unknown report format)
            check("build_profile_valid", False, error="%s: %s" % (type(exc).__name__, exc))
        module = TOOL_DIR / "skeletal_adopt.py"
        check("skeletal_adopt_module_present", module.is_file(), measured=sha256_file(module) if module.is_file() else None)
    try:
        preset = fbx_preset(ctx)
        check("fbx_preset_is_um_fbx_v1", preset["name"] == FBX_PRESET_NAME and float(preset["rotation_z"]) == 90.0
              and preset["use_triangles"] is True,
              measured={k: preset[k] for k in ("rel", "sha256", "name", "rotation_z", "use_triangles")},
              expected={"name": FBX_PRESET_NAME, "rotation_z": 90.0, "use_triangles": True},
              note="axes standard 04-blender-production.md §1 (authored -Y -> UE +X), verified by ART-001")
    except PipelineError as exc:
        check("fbx_preset_is_um_fbx_v1", False, error=str(exc))
    ue_cmd = Path(os.environ.get("TRIPO_PIPELINE_UE_ROOT", DEFAULT_UE_ROOT)) / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    checks["unreal_editor_cmd_present"] = {"passed": True, "required": False, "measured": ue_cmd.is_file(),
                                           "note": "informational; this scaffold never launches UnrealEditor-Cmd"}
    check("repo_root_is_git_checkout", (ctx.repo_root / ".git").exists())
    check("blender_stage_scripts_present", all(p.is_file() for p in BLENDER_SCRIPTS.values()),
          scripts={k: sha256_file(v) if v.is_file() else None for k, v in sorted(BLENDER_SCRIPTS.items())})
    check("sources_registered", bool(m["sources"]), measured=sorted(m["sources"]))
    try:
        source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
        check("primary_source_registered", True, measured="%s:%s" % (m["config"]["primary_source"], m["config"]["primary_role"]))
    except PipelineError as exc:
        check("primary_source_registered", False, error=str(exc))
    unchanged, missing, changed, inside = [], [], [], []
    for sid, src in sorted(m["sources"].items()):
        for entry in src["files"]:
            path = ctx.repo_path(entry["path"])
            tag = "%s:%s" % (sid, entry["role"])
            if not path.is_file():
                missing.append(tag)
            elif sha256_file(path) != entry["sha256"]:
                changed.append(tag)
            else:
                unchanged.append(tag)
            if is_within(path, ctx.run_dir):
                inside.append(tag)
    check("source_files_present", not missing, missing=missing)
    check("source_files_unchanged_since_registration", not changed and not missing, changed=changed,
          verified=len(unchanged))
    check("originals_outside_run_dir", not inside, offenders=inside)
    tool_files = [TOOL_DIR / "tripo_pipeline.py"] + sorted((TOOL_DIR / "pipeline_lib").glob("*.py"))
    own = "\n".join(p.read_text(encoding="utf-8") for p in tool_files if p.is_file())
    net = re.findall(r"^\s*(?:import|from)\s+(urllib|http|socket|requests|ssl|ftplib|asyncio)\b", own, re.M)
    check("tool_has_no_network_imports", not net, measured=sorted(set(net)))
    passed = all(c["passed"] for c in checks.values())
    report = {"stage": "preflight", "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
              "backend": ctx.backend, "checks": checks, "passed": passed,
              "network": {"tripo_calls": 0, "paid_tasks_created": 0}}
    out = staging / "preflight.json"
    out.write_text(dump_json(report), encoding="utf-8")
    try:
        usage = shutil.disk_usage(ctx.run_dir)
        ctx.journal("preflight_disk", free_gb=round(usage.free / 1e9, 1))
    except OSError:
        pass
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    return StageResult({"reports/preflight.json": out},
                       {"passed": passed, "failed_checks": failed, "sources_verified": len(unchanged)},
                       passed, None if passed else "preflight failed: %s" % ", ".join(failed))


def exec_import(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    source = ctx.repo_path(primary["path"])
    if sha256_file(source) != primary["sha256"]:
        raise PipelineError("primary source changed since registration: %s" % primary["path"])
    blend = staging / "work.blend"
    report = staging / "import-report.json"
    run_blender(ctx, "import", {"source": str(source), "blend_out": str(blend), "report_out": str(report)},
                staging, "TRIPO_PIPELINE_STAGE_OK import")
    data = load_json(report)
    if data["source"]["sha256"] != primary["sha256"]:
        raise PipelineError("import report refers to a different source hash")
    return StageResult({blend_rel(m): blend, "reports/import-report.json": report},
                       {"mesh_count": data["mesh_count"], "triangles_total": data["triangles_total"],
                        "materials": data["material_count"], "images": data["image_count"]}, True)


def exec_verify(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    sid, role = m["config"]["primary_source"], m["config"]["primary_role"]
    primary = source_file(m, sid, role)
    spec = m["sources"][sid]["spec"]
    expect = (spec.get("expectations") or {}).get(role) or {}
    imp = load_json(ctx.run_path("reports/import-report.json"))
    source_path = ctx.repo_path(primary["path"])
    glb = inspect_glb(source_path)
    checks, warnings = {}, []

    def check(name, passed, measured=None, expected=None, note=None):
        item = {"passed": bool(passed), "measured": measured}
        if expected is not None:
            item["expected"] = expected
        if note:
            item["note"] = note
        checks[name] = item

    check("source_unchanged", sha256_file(source_path) == primary["sha256"], primary["sha256"])
    check("import_report_matches_source", imp["source"]["sha256"] == primary["sha256"], imp["source"]["sha256"])
    for key, measured in (("glb_mesh_count", glb["mesh_count"]), ("glb_triangles", glb["triangles"]),
                          ("glb_materials", glb["materials"]), ("glb_images", glb["images"]),
                          ("glb_skins", glb["skins"])):
        if key in expect:
            check("evidence_" + key, measured == expect[key], measured, expect[key],
                  "expected value copied from Tripo evidence JSON")
    check("blender_mesh_count_equals_glb", imp["mesh_count"] == glb["mesh_count"], imp["mesh_count"], glb["mesh_count"])
    lost = glb["triangles"] - imp["triangles_total"]
    tolerance = m["config"]["triangle_loss_tolerance"]
    per_mesh = {mesh["name"]: mesh["triangles"] for mesh in glb["meshes"]}
    deltas = {e["name"]: e["triangles"] - per_mesh.get(e["name"], 0) for e in imp["meshes"]
              if e["name"] in per_mesh and e["triangles"] != per_mesh[e["name"]]}
    check("blender_triangle_loss_within_tolerance",
          0 <= lost <= glb["triangles"] * tolerance,
          {"glb": glb["triangles"], "blender": imp["triangles_total"], "lost": lost, "per_mesh_delta": deltas},
          "<= %.3f%% of GLB triangles" % (tolerance * 100),
          "Blender glTF importer can drop degenerate/duplicate triangles; listed per mesh")
    if lost:
        warnings.append("Blender imported %d fewer triangles than the GLB declares: %s" % (lost, deltas))
    no_uv = [e["name"] for e in imp["meshes"] if not e["uv_layers"]]
    check("uv0_on_every_mesh", not no_uv, {"meshes_without_uv": no_uv})
    expected_arm = expect.get("armatures", 0)
    check("armatures_as_expected", imp["armatures"] == expected_arm, imp["armatures"], expected_arm)
    dims = imp["bounds"]["dimensions"]
    check("bounds_non_degenerate", all(d > 0 for d in dims), dims)
    diag = {e["name"]: e["diagnostic_weld_1e-7"] for e in imp["meshes"]}
    open_meshes = sorted(n for n, d in diag.items() if d["boundary_edges"] or d["non_manifold_edges"])
    if open_meshes:
        warnings.append("open/non-manifold edges after diagnostic weld in %d mesh(es); informational" % len(open_meshes))
    passed = all(c["passed"] for c in checks.values())
    report = {
        "stage": "verify",
        "logic": VERIFY_LOGIC_VERSION,
        "status": "measured" if passed else "failed",
        "source": {"source_id": sid, "role": role, "path": primary["path"], "sha256": primary["sha256"]},
        "glb_structure": {k: glb[k] for k in ("generator", "mesh_count", "triangles", "materials", "images",
                                              "skins", "animations", "primitive_modes")},
        "checks": checks,
        "passed": passed,
        "warnings": warnings,
        "diagnostics": {"bounds_source_units": imp["bounds"], "weld_1e-7_per_mesh": diag,
                        "degenerate_faces_total": sum(e["degenerate_faces"] for e in imp["meshes"])},
        "not_checked": [
            "budgets: numbers are measured only; budgets stay proposals until GD-058 is decided",
            "art acceptance, silhouette, lighting: art track",
            "rig, sockets, animation, UE import: later candidate stages",
        ],
    }
    out = staging / "verify-report.json"
    out.write_text(dump_json(report), encoding="utf-8")
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    return StageResult({"reports/verify-report.json": out},
                       {"passed": passed, "failed_checks": failed, "warnings": len(warnings)},
                       passed, None if passed else "verify failed: %s" % ", ".join(failed))


def exec_export(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    blend = ctx.run_path(blend_rel(m))
    fbx = staging / Path(fbx_rel(m)).name  # same file name as the final export (FBX stores it)
    report = staging / "export-report.json"
    run_blender(ctx, "export", {"blend": str(blend), "fbx_out": str(fbx), "report_out": str(report),
                                "fbx_preset": str(fbx_preset(ctx)["path"])},
                staging, "TRIPO_PIPELINE_STAGE_OK export")
    data = load_json(report)
    return StageResult({fbx_rel(m): fbx, "reports/export-report.json": report},
                       {"passed": data["passed"], "fbx_sha256": sha256_file(fbx), "fbx_bytes": fbx.stat().st_size,
                        "roundtrip_triangles": data["roundtrip_reimport"]["triangles_total"]},
                       data["passed"], None if data["passed"] else "export round-trip failed")


# ------------------------------------------------- skeletal-candidate: atlas, build

def fp_atlas(ctx: Context) -> dict:
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    refs = (profile["atlas"].get("reference_textures") or {}).values()
    deps = atlas_python_deps()
    fp = {"script": sha256_file(ATLAS_SCRIPT), "deps": {k: deps.get(k) for k in ("python", "pillow", "numpy")},
          "source_sha256": primary["sha256"], "profile_sha256": sha256_file(ppath),
          "references": profile_reference_hashes(ctx, profile, sorted(refs))}
    if profile["atlas"].get("ao_bake"):
        # 0.6.0: the AO bake is part of the atlas stage (headless Blender; its script and version decide the bytes).
        # It applies the build's orientation fixes with the build library's code (orientation, weld, flip, ray-escape
        # measure; W4-B review fix) and, for orientation.per_face_reference, reads the registered reference GLB
        ref_glb = build_reference_file(ctx, profile)
        fp["ao_bake"] = {"script": sha256_file(BLENDER_SCRIPTS["ao_bake"]),
                         "library": {k: v for k, v in build_library_hashes().items() if k in AO_BAKE_LIBRARY},
                         "reference_glb_sha256": ref_glb["sha256"] if ref_glb else None,
                         "blender": HeadlessBlender(ctx.blender_cmd).version()}
    return fp


def ao_bake_params(profile: dict) -> dict:
    """atlas.ao_bake -> bake_ao.py params (everything but paths). Parts = the atlas parts (all mesh nodes of the GLB
    minus atlas.exclude_parts); occluders_excluded = meshes.drop_parts unless the profile names its own list;
    flip_parts = the whole-part entries of orientation.expected_inside_out_parts (the build flips them);
    per_face_reference = orientation.per_face_reference with the build's weld distance and seat numbers (flow
    seated-parts only: the build applies it there, on the welded part in the seat frame)."""
    cfg = profile["atlas"]["ao_bake"]
    drops = (profile.get("meshes") or {}).get("drop_parts") or {}
    ocfg = profile.get("orientation") or {}
    inside_out = ocfg.get("expected_inside_out_parts") or []
    out = {"samples": int(cfg.get("samples", 128)), "distance_rel": float(cfg.get("distance_rel", 0.08)),
           "margin_px": int(cfg.get("margin_px", 8)), "seed": int(cfg.get("seed", 0)),
           "exclude_parts": sorted(profile["atlas"].get("exclude_parts") or {}),
           "occluders_excluded": sorted(cfg["occluders_excluded"] if "occluders_excluded" in cfg else drops),
           "flip_parts": sorted(p for p in inside_out if re.fullmatch(r"tripo_part_\d+", p)),
           "per_face_reference": None}
    ref = ocfg.get("per_face_reference")
    if ref:
        flow = (profile.get("build") or {}).get("flow")
        if flow != "seated-parts":
            raise PipelineError("atlas.ao_bake with orientation.per_face_reference needs build.flow seated-parts "
                                "(found %r): the bake repeats that flow's per-face fix" % flow, EXIT_USAGE)
        base = profile["meshes"]["base"]
        out["per_face_reference"] = {
            "parts": list(ref["parts"]), "max_reference_distance_m": ref["max_reference_distance_m"],
            "smoothing_lambda": ref["smoothing_lambda"], "smoothing_max_sweeps": ref["smoothing_max_sweeps"],
            "weld_distance_m": profile["weld"]["distance_m"],
            "seat": {"base_part": base["part"] if base["mode"] == "normalise-part" else base["source_part"],
                     "top_part": profile["scale"]["top_part"], "figure_height_m": profile["scale"]["figure_height_m"],
                     "base_height_m": base["footprint_m"][2]}}
    return out


def run_ao_bake(ctx: Context, profile: dict, source: Path, staging: Path) -> dict:
    """Headless Blender Cycles AO per atlas part (blender/bake_ao.py). Always a separate process, also under
    --backend mcp: it produces bytes and must not touch the live session."""
    out_dir = staging / "ao"
    report = staging / "ao-bake-report.json"
    params = dict(ao_bake_params(profile), source=str(source), out_dir=str(out_dir), report_out=str(report),
                  lib_dir=str(BLENDER_SCRIPTS["ao_bake"].parent))
    if params["per_face_reference"]:
        ref_glb = build_reference_file(ctx, profile)
        ref_path = ctx.repo_path(ref_glb["path"])
        if not ref_path.is_file() or sha256_file(ref_path) != ref_glb["sha256"]:
            raise PipelineError("reference GLB of orientation.per_face_reference missing or changed since "
                                "registration: %s" % ref_glb["path"])
        params["per_face_reference"] = dict(params["per_face_reference"], reference_glb=str(ref_path))
    params_path = staging / "ao-params.json"
    params_path.write_text(dump_json(params), encoding="utf-8")
    code, text = HeadlessBlender(ctx.blender_cmd).run_stage("ao_bake", params_path, staging)
    (staging / "ao_bake.log").write_text(text, encoding="utf-8")
    if code != 0 or "TRIPO_PIPELINE_STAGE_OK ao_bake" not in text:
        raise PipelineError("AO bake failed (exit %s); see %s" % (code, staging / "ao_bake.log"))
    data = load_json(report)
    for part, info in data["parts"].items():
        if sha256_file(out_dir / info["file"]) != info["sha256"]:
            raise PipelineError("AO bake report hash mismatch for %s" % part)
    return {"dir": str(out_dir), "report": str(report)}


def exec_atlas(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    source = ctx.repo_path(primary["path"])
    if sha256_file(source) != primary["sha256"]:
        raise PipelineError("primary source changed since registration: %s" % primary["path"])
    out_dir = staging / "textures"
    report = staging / "atlas-report.json"
    params = {"source": str(source), "profile": str(ppath), "out_dir": str(out_dir), "report_out": str(report),
              "repo_root": str(ctx.repo_root)}
    ao = run_ao_bake(ctx, profile, source, staging) if profile["atlas"].get("ao_bake") else None
    if ao:
        params["ao"] = ao
    params_path = staging / "params.json"
    params_path.write_text(dump_json(params), encoding="utf-8")
    log_path = staging / "atlas.log"
    try:
        proc = subprocess.run([sys.executable, str(ATLAS_SCRIPT), str(params_path)], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=ATLAS_TIMEOUT_S, **_no_window())
        code, text = proc.returncode, proc.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        code, text = -1, (exc.stdout or b"").decode("utf-8", "replace") + "\n[tripo-pipeline] TIMEOUT\n"
    log_path.write_text(text, encoding="utf-8")
    if code != 0 or "TRIPO_PIPELINE_STAGE_OK atlas" not in text or "Traceback" in text:
        raise PipelineError("atlas stage failed (exit %s); see %s" % (code, log_path))
    data = load_json(report)
    outputs = {"reports/atlas-report.json": report}
    if ao:
        outputs["reports/ao-bake-report.json"] = Path(ao["report"])
    for key, info in sorted(data["files"].items()):
        path = out_dir / info["file"]
        if sha256_file(path) != info["sha256"]:
            raise PipelineError("atlas report hash mismatch for %s" % info["file"])
        outputs["textures/%s" % info["file"]] = path
    refs = {k: v.get("bytes_identical") for k, v in (data.get("reference_comparison") or {}).items()}
    return StageResult(outputs, {"passed": data["passed"], "files": {k: v["sha256"][:12] for k, v in data["files"].items()},
                                 "reference_bytes_identical": refs},
                       data["passed"], None if data["passed"] else "atlas checks failed")


def candidate_blend_rel(manifest: dict) -> str:
    return "work/%s-candidate.blend" % manifest["config"]["export_basename"]


def fp_build(ctx: Context) -> dict:
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    atlas_outputs = (m["stages"].get("atlas") or {}).get("outputs") or {}
    ref = profile.get("reference") or {}
    ref_glb = build_reference_file(ctx, profile)
    return {"script": sha256_file(BLENDER_SCRIPTS["build"]), "library": build_library_hashes(),
            "blender": ctx.blender_version(), "backend": ctx.backend,
            "source_sha256": primary["sha256"], "profile_sha256": sha256_file(ppath),
            "reference_glb_sha256": ref_glb["sha256"] if ref_glb else None,
            "atlas_outputs": {k: v["sha256"] for k, v in sorted(atlas_outputs.items())},
            "references": profile_reference_hashes(ctx, profile, sorted(v for k, v in ref.items()
                                                                        if k in ("skeletal_fbx", "base_fbx"))),
            "exports": candidate_export_rels(profile), "blend": candidate_blend_rel(m),
            "fbx_preset": {k: v for k, v in fbx_preset(ctx).items() if k in ("rel", "sha256")}}


def exec_build(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    source = ctx.repo_path(primary["path"])
    if sha256_file(source) != primary["sha256"]:
        raise PipelineError("primary source changed since registration: %s" % primary["path"])
    atlas_rec = m["stages"].get("atlas") or {}
    for rel, info in (atlas_rec.get("outputs") or {}).items():
        path = ctx.run_path(rel)
        if not path.is_file() or sha256_file(path) != info["sha256"]:
            raise PipelineError("atlas output missing or changed since the atlas stage: %s" % rel)
    rels = candidate_export_rels(profile)
    sk = staging / Path(rels["skeletal"]).name  # same file name as the final export
    base = staging / Path(rels["base"]).name
    blend = staging / "work.blend"
    report = staging / "build-report.json"
    problems = profile_schema().validate(profile)
    if problems:
        raise PipelineError("build profile invalid (%s): %s" % (m["config"]["build_profile"], "; ".join(problems)))
    params = {"source": str(source), "profile": str(ppath), "atlas_report": str(ctx.run_path("reports/atlas-report.json")),
              "textures_dir": str(ctx.run_path("textures")), "repo_root": str(ctx.repo_root),
              "blend_out": str(blend), "sk_fbx_out": str(sk), "base_fbx_out": str(base), "report_out": str(report),
              "fbx_preset": str(fbx_preset(ctx)["path"]), "lib_dir": str(BLENDER_SCRIPTS["build"].parent)}
    ref_glb = build_reference_file(ctx, profile)
    if ref_glb:
        ref_path = ctx.repo_path(ref_glb["path"])
        if not ref_path.is_file() or sha256_file(ref_path) != ref_glb["sha256"]:
            raise PipelineError("reference GLB of orientation.per_face_reference missing or changed since "
                                "registration: %s" % ref_glb["path"])
        params["reference_glb"] = str(ref_path)
    run_blender(ctx, "build", params, staging, "TRIPO_PIPELINE_STAGE_OK build")
    data = load_json(report)
    for key, path in (("skeletal", sk), ("base", base)):
        if sha256_file(path) != data["exports"][key]["sha256"]:
            raise PipelineError("build report hash mismatch for %s" % path.name)
    failed = sorted(k for k, c in data["checks"].items() if not c["passed"])
    return StageResult({rels["skeletal"]: sk, rels["base"]: base, candidate_blend_rel(m): blend,
                        "reports/build-report.json": report},
                       {"passed": data["passed"], "failed_checks": failed,
                        "flow": data.get("flow"),
                        "skeletal_fbx_sha256": data["exports"]["skeletal"]["sha256"],
                        "base_fbx_sha256": data["exports"]["base"]["sha256"],
                        "flipped_parts": data["orientation"]["flipped_parts"],
                        "export_front_axis": ((data.get("axes") or {}).get("export_frame") or {}).get("front_axis")
                        or (data.get("axes") or {}).get("export_front_axis"),
                        "figure_top_m": (data.get("figure") or {}).get("figure_top_m"),
                        "skeletal_top_m": (data.get("figure") or {}).get("skeletal_top_m"),
                        "live_name_collisions": data.get("live_name_collisions")},
                       data["passed"], None if data["passed"] else "build checks failed: %s" % ", ".join(failed))
