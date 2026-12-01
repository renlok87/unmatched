"""Adopt stage for externally built static-candidate and skeletal-adopt candidates."""

from __future__ import annotations

from pathlib import Path

from .constants import (
    ADOPT_LOGIC_VERSION,
    ADOPT_PRESET_KEYS,
    PipelineError,
    SKELETAL_ADOPT,
    StageResult,
    TOOL_DIR,
)
from .context import Context
from .io_utils import dump_json, inspect_png, load_json, sha256_file
from .spec import (
    fbx_preset,
    load_build_profile,
    run_profile,
    skeletal_adopt,
    source_file,
    static_candidate_files,
)


def fp_adopt(ctx: Context) -> dict:
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    if run_profile(m) == SKELETAL_ADOPT:
        sa = skeletal_adopt()
        files = {key: (sha256_file(ctx.repo_path(rel)) if ctx.repo_path(rel).is_file() else None)
                 for key, rel in sorted(sa.candidate_files(profile).items())}
        return {"logic": sa.ADOPT_SKELETAL_LOGIC_VERSION, "module_sha256": sha256_file(TOOL_DIR / "skeletal_adopt.py"),
                "profile_sha256": sha256_file(ppath), "files": files, "fbx_preset": fbx_preset(ctx)["sha256"]}
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    files = {}
    for key, rel in sorted(static_candidate_files(profile).items()):
        path = ctx.repo_path(rel)
        files[key] = sha256_file(path) if path.is_file() else None
    return {"logic": ADOPT_LOGIC_VERSION, "profile_sha256": sha256_file(ppath), "source_sha256": primary["sha256"],
            "files": files, "fbx_preset": fbx_preset(ctx)["sha256"]}


def exec_adopt(ctx: Context, staging: Path) -> StageResult:
    """Pin the externally built static candidate (FBX + BC/N/ORM) against its own reports.

    Nothing is copied: the report records repo-relative paths and SHA-256; ue-import re-hashes them.
    """
    m = ctx.manifest
    if run_profile(m) == SKELETAL_ADOPT:
        return exec_adopt_skeletal(ctx, staging)
    profile, ppath = load_build_profile(ctx)
    c = profile["candidate"]
    files = static_candidate_files(profile)
    missing = [rel for rel in files.values() if not ctx.repo_path(rel).is_file()]
    if missing:
        raise PipelineError("static candidate files missing: %s" % missing)
    hashes = {key: sha256_file(ctx.repo_path(rel)) for key, rel in sorted(files.items())}
    report = load_json(ctx.repo_path(files["report"]))
    readback = load_json(ctx.repo_path(files["readback"]))
    primary = source_file(m, m["config"]["primary_source"], m["config"]["primary_role"])
    preset = fbx_preset(ctx)
    preset_data = load_json(preset["path"])
    checks = {}

    def check(name, passed, measured=None, expected=None, note=None):
        item = {"passed": bool(passed), "measured": measured}
        if expected is not None:
            item["expected"] = expected
        if note:
            item["note"] = note
        checks[name] = item

    check("candidate_report_schema", report.get("schema") == c["report_schema"], report.get("schema"),
          c["report_schema"])
    failed_checks = sorted(k for k, v in (report.get("checks") or {}).items() if v is not True)
    check("candidate_report_checks_passed", report.get("checks_passed") is True and not failed_checks,
          {"checks_passed": report.get("checks_passed"), "failed": failed_checks})
    check("candidate_not_claimed_art_accepted", (report.get("claims") or {}).get("art_accepted") is False,
          report.get("claims"))
    check("candidate_built_from_registered_primary_source",
          (report.get("source") or {}).get("sha256") == primary["sha256"],
          (report.get("source") or {}).get("sha256"), primary["sha256"])
    exp = report.get("export") or {}
    check("fbx_bytes_match_candidate_report", hashes["fbx"] == exp.get("sha256"), hashes["fbx"], exp.get("sha256"))
    outs = (report.get("textures") or {}).get("outputs") or {}
    tex_ok = {k: hashes["texture:" + k] == (outs.get(k) or {}).get("sha256") for k in c["textures"]}
    check("texture_bytes_match_candidate_report", all(tex_ok.values()), tex_ok)
    size = (report.get("params") or {}).get("texture_size")
    px = {k: inspect_png(ctx.repo_path(files["texture:" + k])).get("pixels") for k in c["textures"]}
    check("texture_size", all(v == [size, size] for v in px.values()), px, [size, size])
    settings = exp.get("settings") or {}
    diffs = {k: [settings.get(k), preset_data.get(k)] for k in ADOPT_PRESET_KEYS
             if settings.get(k) != preset_data.get(k)}
    conformance = exp.get("um_fbx_v1_conformance") or []
    check("fbx_export_settings_equal_preset", not diffs and bool(conformance) and
          all(i.get("conforms") for i in conformance),
          {"differences": diffs, "preset": preset["rel"], "conformance_rows": len(conformance)},
          note="candidate-report export.settings vs %s" % preset["rel"])
    rt = report.get("roundtrip") or {}
    topo = readback.get("topology_welded_1um") or {}
    check("readback_is_this_fbx", Path(readback.get("fbx", "")).as_posix() == files["fbx"], readback.get("fbx"),
          files["fbx"])
    check("readback_triangles_equal_report", readback.get("triangles") == rt.get("triangles"),
          readback.get("triangles"), rt.get("triangles"))
    check("readback_single_mesh_no_armature",
          readback.get("armatures") == 0 and len(readback.get("mesh_objects") or []) == 1,
          {"armatures": readback.get("armatures"), "mesh_objects": readback.get("mesh_objects")})
    check("readback_closed_manifold", bool(topo) and all(v == 0 for v in topo.values()), topo)
    check("readback_material_slots_equal_report",
          len(readback.get("material_slots") or []) == report.get("material_slots"),
          readback.get("material_slots"), report.get("material_slots"))
    lo, hi = readback.get("bounds_min_uu"), readback.get("bounds_max_uu")
    expected = {
        "triangles": rt.get("triangles"),
        "material_slots": report.get("material_slots"),
        "texture_px": size,
        "size_uu_at_import_scale_1": rt.get("expected_ue_dimensions_uu_at_import_scale_1"),
        # FBX read back in Blender = UM_FBX_v1 export frame; UE shows it as (x, -y, z) (ART-001)
        "ue_bounds_uu_predicted": {"min": [lo[0], -hi[1], lo[2]], "max": [hi[0], -lo[1], hi[2]]} if lo and hi else None,
        "protrusion_axis_export_frame": readback.get("protrusion_axis_blender"),
        "protrusion_direction_deg_from_plus_x": readback.get("protrusion_direction_deg_from_plus_x_ccw"),
    }
    passed = all(v["passed"] for v in checks.values())
    script = report.get("script_sha256_lf")
    out = {"stage": "adopt", "logic": ADOPT_LOGIC_VERSION, "status": "measured" if passed else "failed",
           "profile": {"path": m["config"]["build_profile"], "id": profile["profile_id"], "sha256": sha256_file(ppath)},
           "inputs": {files[k]: v for k, v in sorted(hashes.items())}, "keys": files,
           "expectations_for_ue": expected, "checks": checks, "passed": passed,
           "note": "the candidate is built outside this tool (%s); adopt copies nothing and re-hashes it"
                   % ("static_prop_candidate.py, script sha256 (LF) %s" % script if script else "external script")}
    path = staging / "adopt-report.json"
    path.write_text(dump_json(out), encoding="utf-8")
    failed = sorted(k for k, v in checks.items() if not v["passed"])
    return StageResult({"reports/adopt-report.json": path},
                       {"passed": passed, "failed_checks": failed, "inputs": len(hashes)},
                       passed, None if passed else "adopt failed: %s" % ", ".join(failed))


def exec_adopt_skeletal(ctx: Context, staging: Path) -> StageResult:
    """Profile skeletal-adopt: pin the H2 bake (SK + base FBX, 2K BC/N/ORM/TeamMask) against the bake's own reports and
    write the normalised views ue-import reads (skeletal_adopt.adopt). Copies nothing."""
    m = ctx.manifest
    profile, ppath = load_build_profile(ctx)
    sa = skeletal_adopt()
    preset = fbx_preset(ctx)
    try:
        res = sa.adopt(profile, ctx.repo_path, sha256_file, lambda p: inspect_png(p).get("pixels"),
                       load_json(preset["path"]))
    except sa.AdoptError as exc:
        raise PipelineError("adopt: %s" % exc)
    passed = res["passed"]
    out = {"stage": "adopt", "logic": sa.ADOPT_SKELETAL_LOGIC_VERSION, "kind": SKELETAL_ADOPT,
           "status": "measured" if passed else "failed",
           "profile": {"path": m["config"]["build_profile"], "id": profile["profile_id"], "sha256": sha256_file(ppath)},
           "fbx_preset": {"path": preset["rel"], "sha256": preset["sha256"]},
           "bake": res["bake"], "inputs": res["inputs"], "keys": res["keys"], "checks": res["checks"],
           "passed": passed, "views": res["views"],
           "note": "the candidate is built outside this tool (%s, profile %s); adopt copies nothing and re-hashes it; "
                   "views.build / views.atlas are what ue-import reads" % (res["bake"]["report_format"],
                                                                            res["bake"]["profile_id"])}
    path = staging / "adopt-report.json"
    path.write_text(dump_json(out), encoding="utf-8")
    failed = sorted(k for k, v in res["checks"].items() if not v["passed"])
    return StageResult({"reports/adopt-report.json": path},
                       {"passed": passed, "failed_checks": failed, "inputs": len(res["inputs"])},
                       passed, None if passed else "adopt failed: %s" % ", ".join(failed))


def adopted_skeletal_inputs(ctx: Context) -> tuple:
    """(build view, atlas view, inputs {rel: sha}, paths {"skeletal", "base", "texture:<key>": Path}) of an adopted
    skeletal candidate; every pinned file is re-hashed (a file changed since adopt blocks the UE stage)."""
    adopt = load_json(ctx.run_path("reports/adopt-report.json"))
    for rel, digest in adopt["inputs"].items():
        path = ctx.repo_path(rel)
        if not path.is_file() or sha256_file(path) != digest:
            raise PipelineError("adopted candidate file missing or changed since adopt: %s" % rel)
    keys = adopt["keys"]
    paths = {"skeletal": ctx.repo_path(keys["fbx:skeletal"]), "base": ctx.repo_path(keys["fbx:base"])}
    paths.update({k: ctx.repo_path(v) for k, v in keys.items() if k.startswith("texture:")})
    return adopt["views"]["build"], adopt["views"]["atlas"], dict(adopt["inputs"]), paths
