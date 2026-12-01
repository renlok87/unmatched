"""Stage execution engine, manifest commands, CLI parser, and main entry point."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from .constants import (
    BACKENDS,
    BUILD_PROFILE_KINDS,
    CANDIDATE,
    DEFAULT_TRIANGLE_LOSS_TOLERANCE,
    DEFAULT_UE_DIMENSION_TOLERANCE,
    EXIT_CONFLICT,
    EXIT_FAILED,
    EXIT_INTERRUPTED,
    EXIT_NEEDS_RESUME,
    EXIT_OK,
    EXIT_USAGE,
    EXPORT_OUTPUT_PREFIX,
    KNOWN_STAGES,
    MAX_TRIPO_IMAGE_BYTES,
    PASSTHROUGH,
    PROFILES,
    PipelineError,
    REQUEST_SCHEMA,
    RUN_SCHEMA,
    SERVICES,
    SKELETAL_ADOPT,
    STATIC,
    STATUS_LEGEND,
    StageResult,
    TOOL_DESCRIPTION,
    TOOL_DIR,
    TOOL_NAME,
    TOOL_VERSION,
    UE_ALLOWED_ROOT,
    UE_STAGE,
)
from .context import Context
from .io_utils import (
    atomic_write_text,
    canonical,
    dump_json,
    inspect_file,
    is_within,
    load_json,
    now_iso,
    repo_root,
    sha256_file,
    sha256_json,
    snapshot,
)
from .spec import (
    base_stages,
    build_source_record,
    run_profile,
    stage_order,
    validate_spec,
)
from .stages_adopt import exec_adopt, fp_adopt
from .stages_blender import (
    exec_atlas,
    exec_build,
    exec_export,
    exec_import,
    exec_preflight,
    exec_verify,
    fp_atlas,
    fp_build,
    fp_export,
    fp_import,
    fp_preflight,
    fp_verify,
)
from .stages_ue import exec_ue_import
from .ue_common import default_ue_folder, fp_ue_import, probe_ue_import

STAGE_IMPL = {
    "preflight": (fp_preflight, exec_preflight, True),
    "import": (fp_import, exec_import, False),
    "verify": (fp_verify, exec_verify, False),
    "export": (fp_export, exec_export, False),
    "atlas": (fp_atlas, exec_atlas, False),
    "build": (fp_build, exec_build, False),
    "adopt": (fp_adopt, exec_adopt, False),
    UE_STAGE: (fp_ue_import, exec_ue_import, False),
}
STAGE_PROBES = {UE_STAGE: probe_ue_import}


def outputs_intact(ctx: Context, rec: dict) -> bool:
    outputs = rec.get("outputs") or {}
    if not outputs:
        return False
    for rel, info in outputs.items():
        path = ctx.run_path(rel)
        if not path.is_file() or path.stat().st_size != info["bytes"] or sha256_file(path) != info["sha256"]:
            return False
    return True


def promote(ctx: Context, stage: str, result: StageResult) -> tuple:
    """Move staged files into place; identical files are not rewritten (hash dedupe)."""
    recorded, changes = {}, {}
    for rel, staged in sorted(result.outputs.items()):
        final = ctx.run_path(rel)
        digest = sha256_file(staged)
        size = staged.stat().st_size
        if final.is_file() and sha256_file(final) == digest:
            staged.unlink()
            changes[rel] = "unchanged"
        else:
            changes[rel] = "replaced" if final.exists() else "new"
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged, final)
        recorded[rel] = {"sha256": digest, "bytes": size}
    log = ctx.staging_root / stage / ("%s.log" % stage)
    if log.is_file():
        (ctx.run_dir / "logs").mkdir(exist_ok=True)
        os.replace(log, ctx.run_dir / "logs" / ("%s.log" % stage))
    return recorded, changes


def register_exports(ctx: Context, stage: str, recorded: dict, fingerprint: str) -> list:
    index = ctx.manifest.setdefault("exports", [])
    added = []
    for rel, info in recorded.items():
        if not rel.startswith(EXPORT_OUTPUT_PREFIX):
            continue
        if any(e["sha256"] == info["sha256"] for e in index):
            continue  # identical bytes already exported once: no duplicate entry
        for entry in index:
            if entry["path"] == rel and not entry.get("superseded_by"):
                entry["superseded_by"] = info["sha256"]
        entry = {"path": rel, "sha256": info["sha256"], "bytes": info["bytes"], "stage": stage,
                 "stage_fingerprint": fingerprint, "written_at": now_iso(),
                 "status": "technically_exported_not_art_accepted"}
        index.append(entry)
        added.append(rel)
    return added


def execute_stage(ctx: Context, name: str, force: bool = False) -> str:
    fp_fn, exec_fn, always = STAGE_IMPL[name]
    m = ctx.manifest
    rec = m["stages"].setdefault(name, {"status": "pending", "attempts": 0})
    fingerprint = sha256_json(fp_fn(ctx))
    up_to_date = (rec.get("status") == "completed" and rec.get("fingerprint") == fingerprint
                  and outputs_intact(ctx, rec))
    if up_to_date and name in STAGE_PROBES and not force:
        up_to_date = STAGE_PROBES[name](ctx, rec)
    if up_to_date and not force and not always:
        ctx.journal("stage_skipped", stage=name, reason="completed; fingerprint and output hashes unchanged",
                    fingerprint=fingerprint)
        return "skipped"
    staging = ctx.staging_root / name
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    if not always:
        rec.update(status="running", started_at=now_iso(), pending_fingerprint=fingerprint,
                   attempts=rec.get("attempts", 0) + 1)
        rec.pop("error", None)
        ctx.save()
    ctx.journal("stage_started", stage=name, fingerprint=fingerprint, forced=force)
    try:
        result = exec_fn(ctx, staging)
    except PipelineError as exc:
        log = staging / ("%s.log" % name)
        if log.is_file():
            (ctx.run_dir / "logs").mkdir(exist_ok=True)
            shutil.copyfile(log, ctx.run_dir / "logs" / ("%s.failed.log" % name))
        rec.update(status="failed", error=str(exc), finished_at=now_iso())
        rec.pop("pending_fingerprint", None)
        ctx.save()
        ctx.journal("stage_failed", stage=name, error=str(exc))
        raise
    if ctx.interrupt_at == name:
        # Diagnostic hook: die after the work, before anything is committed (lock and
        # "running" state are left behind exactly like a crash or a killed process).
        ctx.journal("simulated_interrupt", stage=name)
        sys.stdout.flush()
        os._exit(EXIT_INTERRUPTED)
    recorded, changes = promote(ctx, name, result)
    if always and up_to_date and all(v == "unchanged" for v in changes.values()) and result.passed:
        ctx.journal("stage_revalidated", stage=name, fingerprint=fingerprint, summary=result.summary)
        shutil.rmtree(staging, ignore_errors=True)
        return "revalidated"
    rec.pop("pending_fingerprint", None)
    if not result.passed:
        rec.update(status="failed", error=result.error, finished_at=now_iso(), outputs=recorded,
                   summary=result.summary, fingerprint=None)
        ctx.save()
        ctx.journal("stage_failed", stage=name, error=result.error, outputs=changes)
        shutil.rmtree(staging, ignore_errors=True)
        raise PipelineError(result.error or "%s failed" % name)
    if always:
        rec["attempts"] = rec.get("attempts", 0) + 1
        rec.setdefault("started_at", now_iso())
    rec.update(status="completed", fingerprint=fingerprint, finished_at=now_iso(), outputs=recorded,
               tool_version=TOOL_VERSION, backend=ctx.backend,
               summary=result.summary)
    added = register_exports(ctx, name, recorded, fingerprint)
    ctx.save()
    ctx.journal("stage_completed", stage=name, fingerprint=fingerprint, outputs=changes, exports_added=added)
    shutil.rmtree(staging, ignore_errors=True)
    return "executed"


def interrupted_stages(manifest: dict) -> list:
    return [n for n in KNOWN_STAGES if (manifest["stages"].get(n) or {}).get("status") == "running"]


def active_stages(ctx: Context) -> tuple:
    """Local stages of the run's profile always; the UE stage once configured (it then needs --backend mcp)."""
    return stage_order(ctx.manifest) if ctx.manifest["config"].get("ue") else base_stages(ctx.manifest)


def run_stages(ctx: Context, stages, force=()) -> dict:
    outcome = {}
    for name in stages:
        if name == UE_STAGE and ctx.backend != "mcp":
            ctx.journal("stage_not_run", stage=name, reason="needs --backend mcp")
            outcome[name] = "not-run (needs --backend mcp)"
            continue
        outcome[name] = execute_stage(ctx, name, force=name in force)
    return outcome


def require_upstream(ctx: Context, name: str) -> None:
    order = list(stage_order(ctx.manifest))
    if name not in order:
        raise PipelineError("stage %s is not part of profile %s (stages: %s)"
                            % (name, run_profile(ctx.manifest), ", ".join(order)), EXIT_USAGE)
    for up in order[1:order.index(name)]:
        rec = ctx.manifest["stages"].get(up) or {}
        if rec.get("status") != "completed":
            raise PipelineError("stage %s needs %s completed first (status: %s)" % (name, up, rec.get("status")),
                                EXIT_USAGE)


# ---------------------------------------------------------------------- commands

def new_manifest(args) -> dict:
    manifest = {
        "schema": RUN_SCHEMA,
        "run_id": args.run_id or Path(args.run_dir).resolve().name,
        "asset_id": args.asset_id,
        "created_at": now_iso(),
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
        "status_legend": STATUS_LEGEND,
        "claims": {"art_accepted": False, "game_ready": False, "budgets_declared": False,
                   "note": "technical pipeline evidence only"},
        "network": {"tripo_calls": 0, "paid_tasks_created": 0,
                    "policy": "no network code; Tripo results are registered from existing local files"},
        "config": {
            "primary_source": args.primary_source,
            "primary_role": args.primary_role,
            "export_basename": args.export_basename or "%s_%s" % (args.asset_id, args.primary_role),
            "triangle_loss_tolerance": args.triangle_loss_tolerance,
        },
        "sources": {},
        "stages": {},
        "exports": [],
        "generation_requests": [],
    }
    profile = getattr(args, "profile", None) or PASSTHROUGH
    if profile in BUILD_PROFILE_KINDS:
        if not args.build_profile:
            raise PipelineError("--profile %s needs --build-profile <repo-relative JSON>" % profile, EXIT_USAGE)
        manifest["config"]["profile"] = profile
        manifest["config"]["build_profile"] = Path(args.build_profile).as_posix()
    elif getattr(args, "build_profile", None):
        raise PipelineError("--build-profile is only used with --profile %s" % "|".join(BUILD_PROFILE_KINDS),
                            EXIT_USAGE)
    return manifest


def cmd_init(ctx: Context, args) -> int:
    fresh = new_manifest(args)
    if ctx.manifest_path.exists():
        ctx.load()
        existing_cfg = {k: v for k, v in ctx.manifest.get("config", {}).items() if k != "ue"}
        same = ctx.manifest.get("asset_id") == fresh["asset_id"] and existing_cfg == fresh["config"]
        if not same:
            raise PipelineError("run already initialised with a different asset/config; use a new --run-dir",
                                EXIT_CONFLICT)
        ctx.journal("init_noop", reason="already initialised with identical config")
        print("init: already initialised, no change")
        return EXIT_OK
    ctx.manifest, ctx._manifest_text = fresh, None
    ctx.save()
    ctx.journal("init", config=fresh["config"], asset_id=fresh["asset_id"])
    print("init: created %s" % ctx.manifest_path)
    return EXIT_OK


def cmd_register(ctx: Context, args) -> int:
    ctx.load()
    spec_path = Path(args.spec).resolve()
    spec = load_json(spec_path)
    validate_spec(spec)
    if spec["asset_id"] != ctx.manifest["asset_id"]:
        raise PipelineError("spec asset %s != run asset %s" % (spec["asset_id"], ctx.manifest["asset_id"]), EXIT_USAGE)
    record = build_source_record(ctx, spec)
    sid = spec["source_id"]
    existing = ctx.manifest["sources"].get(sid)
    if existing:
        volatile = ("registered_at", "registered_by")
        comparable = {k: v for k, v in existing.items() if k not in volatile}
        if canonical(comparable) == canonical({k: v for k, v in record.items() if k not in volatile}):
            ctx.journal("register_noop", source_id=sid, reason="identical spec and file hashes already registered")
            print("register-source: %s already registered with identical content; no change" % sid)
            return EXIT_OK
        raise PipelineError("source %s already registered with different content; refusing to overwrite "
                            "(register under a new source_id or use a new run dir)" % sid, EXIT_CONFLICT)
    record["registered_at"] = now_iso()
    ctx.manifest["sources"][sid] = record
    ctx.save()
    ctx.journal("source_registered", source_id=sid, task_id=spec["task_id"], service=spec["service"],
                files={f["role"]: f["sha256"] for f in record["files"]},
                historical_credits_observed=record["historical_credits_observed"])
    print("register-source: registered %s (%d files, historical spend %s; this command spent 0)"
          % (sid, len(record["files"]), record["historical_credits_observed"]))
    return EXIT_OK


def print_outcome(outcome: dict) -> None:
    for name, state in outcome.items():
        print("  %-9s %s" % (name, state))


def cmd_stage(ctx: Context, args) -> int:
    ctx.load()
    if interrupted_stages(ctx.manifest):
        raise PipelineError("interrupted stage(s) %s; use resume" % interrupted_stages(ctx.manifest), EXIT_NEEDS_RESUME)
    name = args.command
    if name != "preflight":
        require_upstream(ctx, name)
    outcome = {name: execute_stage(ctx, name, force=args.force)}
    print_outcome(outcome)
    return EXIT_OK


def cmd_ue_import(ctx: Context, args) -> int:
    ctx.load()
    ctx.unreal()  # refuses early (before touching the manifest) for --backend headless
    if interrupted_stages(ctx.manifest):
        raise PipelineError("interrupted stage(s) %s; use resume" % interrupted_stages(ctx.manifest), EXIT_NEEDS_RESUME)
    require_upstream(ctx, UE_STAGE)
    wanted = {"folder": (args.ue_folder or "").rstrip("/") or None, "asset_name": args.asset_name,
              "import_materials": not args.no_materials, "import_textures": not args.no_materials,
              "dimension_tolerance": args.dimension_tolerance}
    if run_profile(ctx.manifest) == CANDIDATE:
        # The candidate path never lets the FBX importer create materials/textures: it imports the atlas
        # PNGs and builds its own material. Record the flags that are really used (T4 wrote true here).
        wanted.update(import_materials=False, import_textures=False,
                      import_note="skeletal-candidate: meshes imported with import_materials=false, "
                                  "import_textures=false; textures come from the atlas stage")
    elif run_profile(ctx.manifest) == SKELETAL_ADOPT:
        wanted.update(import_materials=False, import_textures=False,
                      import_note="skeletal-adopt: meshes imported with import_materials=false, "
                                  "import_textures=false; textures are the adopted 2K runtime PNGs")
    elif run_profile(ctx.manifest) == STATIC:
        wanted.update(import_materials=False, import_textures=False,
                      import_note="static-candidate: mesh imported with import_materials=false, "
                                  "import_textures=false; BC/N/ORM are the adopted candidate PNGs")
    cfg = ctx.manifest["config"].get("ue")
    if cfg is None:
        wanted["folder"] = wanted["folder"] or default_ue_folder(ctx.manifest)
        if not (wanted["folder"] + "/").startswith(UE_ALLOWED_ROOT) or ".." in wanted["folder"]:
            raise PipelineError("UE folder must be inside %s (never /Game/ART004 or /Game/ArtPreview): %s"
                                % (UE_ALLOWED_ROOT, wanted["folder"]), EXIT_USAGE)
        ctx.manifest["config"]["ue"] = wanted
        ctx.save()
        ctx.journal("ue_configured", ue=wanted)
    else:
        explicit = {k: v for k, v in wanted.items() if v is not None and k in ("folder", "asset_name")}
        if any(cfg.get(k) != v for k, v in explicit.items()):
            raise PipelineError("UE target already configured as %s; use a new run dir for another target"
                                % {k: cfg.get(k) for k in ("folder", "asset_name")}, EXIT_CONFLICT)
    print_outcome({UE_STAGE: execute_stage(ctx, UE_STAGE, force=args.force)})
    return EXIT_OK


def cmd_run(ctx: Context, args) -> int:
    ctx.load()
    stuck = interrupted_stages(ctx.manifest)
    if stuck:
        raise PipelineError("interrupted stage(s) %s from a previous process; use resume" % stuck, EXIT_NEEDS_RESUME)
    ctx.journal("run_started", force=args.force or [], backend=ctx.backend)
    outcome = run_stages(ctx, active_stages(ctx), force=set(args.force or []))
    ctx.journal("run_finished", outcome=outcome)
    print_outcome(outcome)
    return EXIT_OK


def cmd_resume(ctx: Context, args) -> int:
    ctx.load()
    m = ctx.manifest
    unfinished = [n for n in active_stages(ctx) if (m["stages"].get(n) or {}).get("status") != "completed"]
    for name in interrupted_stages(m):
        rec = m["stages"][name]
        rec.setdefault("interruptions", []).append({"started_at": rec.get("started_at"), "detected_at": now_iso()})
        rec["status"] = "interrupted"
        rec.pop("pending_fingerprint", None)
    shutil.rmtree(ctx.staging_root, ignore_errors=True)
    ctx.save()
    resume_from = unfinished[0] if unfinished else None
    ctx.journal("resume_started", resume_from=resume_from, unfinished=unfinished, backend=ctx.backend)
    print("resume: first unfinished stage = %s" % resume_from)
    outcome = run_stages(ctx, active_stages(ctx))
    ctx.journal("resume_finished", outcome=outcome)
    print_outcome(outcome)
    return EXIT_OK


def cmd_status(ctx: Context, args) -> int:
    m = ctx.load()
    print("run %s  asset %s  created by tool %s  (this tool %s, backend %s)"
          % (m["run_id"], m["asset_id"], m["tool"]["version"], TOOL_VERSION, ctx.backend))
    for sid, src in sorted(m["sources"].items()):
        s = src["spec"]
        print("source %s  task %s  %s  credits(historical) %s" % (sid, s["task_id"], s["service"],
                                                                  src["historical_credits_observed"]))
    print("profile %s%s" % (run_profile(m), "  build profile %s" % m["config"]["build_profile"]
                                 if m["config"].get("build_profile") else ""))
    for name in stage_order(m):
        rec = m["stages"].get(name) or {}
        if name == UE_STAGE and not m["config"].get("ue"):
            continue
        print("stage %-9s %-11s attempts=%s%s" % (name, rec.get("status", "pending"), rec.get("attempts", 0),
                                                 "  by %s/%s" % (rec["tool_version"], rec.get("backend")) if rec.get("tool_version") else ""))
    for e in m.get("exports", []):
        print("export %s %s%s" % (e["path"], e["sha256"][:12], " (superseded)" if e.get("superseded_by") else ""))
    print("network: tripo_calls=%s paid_tasks_created=%s" % (m["network"]["tripo_calls"], m["network"]["paid_tasks_created"]))
    return EXIT_OK


def cmd_snapshot(ctx: Context, args) -> int:
    data = {"run_dir": str(ctx.run_dir), "taken_at": now_iso(), "files": snapshot(ctx.run_dir)}
    text = dump_json(data)
    if args.out:
        out = Path(args.out).resolve()
        if is_within(out, ctx.run_dir):
            raise PipelineError("snapshot --out must be outside the run dir", EXIT_USAGE)
        atomic_write_text(out, text)
        print("snapshot: %d files -> %s" % (len(data["files"]), out))
    else:
        sys.stdout.write(text)
    return EXIT_OK


def cmd_prepare_generation(ctx: Context, args) -> int:
    if not args.dry_run:
        raise PipelineError("submission is not implemented: this scaffold never calls Tripo. "
                            "Re-run with --dry-run to prepare an input package only.", EXIT_USAGE)
    ctx.load()
    if args.service not in SERVICES:
        raise PipelineError("--service must be one of %s" % sorted(SERVICES), EXIT_USAGE)
    if args.mode == "batch":
        raise PipelineError("batch = several independent tasks; prepare one request per task", EXIT_USAGE)
    views = {}
    for item in args.view or []:
        if "=" not in item:
            raise PipelineError("--view expects name=path", EXIT_USAGE)
        view, rel = item.split("=", 1)
        if view in views:
            raise PipelineError("duplicate view %s" % view, EXIT_USAGE)
        views[view] = rel
    if args.mode == "multi-view" and len(views) < 2:
        raise PipelineError("multi-view needs >=2 views of the same object", EXIT_USAGE)
    if args.mode != "multi-view" and len(views) > 1:
        raise PipelineError("only one view for mode %s" % args.mode, EXIT_USAGE)
    reason = (args.duplicate_reason or "").strip()
    if args.allow_duplicate and not reason:
        raise PipelineError("--allow-duplicate needs --duplicate-reason \"...\" (why a second paid task with the "
                            "same inputs is wanted); it is recorded in the package and the journal", EXIT_USAGE)
    if reason and not args.allow_duplicate:
        raise PipelineError("--duplicate-reason is only used together with --allow-duplicate", EXIT_USAGE)
    inputs, problems = {}, []
    for view, rel in sorted(views.items()):
        path = ctx.repo_path(rel)
        if not path.is_file():
            raise PipelineError("input missing: %s" % rel)
        info = inspect_file(path)
        size = path.stat().st_size
        if info.get("format") not in ("png", "jpeg"):
            problems.append("%s: unsupported format %s" % (view, info.get("format")))
        if size > MAX_TRIPO_IMAGE_BYTES:
            problems.append("%s: %d bytes > %d" % (view, size, MAX_TRIPO_IMAGE_BYTES))
        inputs[view] = {"path": Path(rel).as_posix(), "sha256": sha256_file(path), "bytes": size,
                        "pixels": info.get("pixels")}
    core = {"service": args.service, "mode": args.mode, "model_label": args.model_label,
            "views": {v: i["sha256"] for v, i in inputs.items()}}
    key = sha256_json(core)
    # A duplicate is the same input hashes + mode + service. The model label is free UI text
    # ("H3.1" vs "H3.1 - Макс.кач. ..."), so it never decides; it is only reported.
    duplicates = []
    for sid, src in sorted(ctx.manifest["sources"].items()):
        gen = src["spec"].get("generation") or {}
        registered = {v: (i or {}).get("sha256") for v, i in (gen.get("views") or {}).items() if i}
        if registered == core["views"] and gen.get("mode") == args.mode and src["spec"]["service"] == args.service:
            same_model = src["spec"].get("model_version", {}).get("ui_label") == args.model_label
            duplicates.append({"source_id": sid, "task_id": src["spec"]["task_id"], "same_model_label": same_model,
                               "registered_model_label": src["spec"].get("model_version", {}).get("ui_label")})
    if duplicates and not args.allow_duplicate:
        ctx.journal("generation_request_refused_duplicate", key=key, duplicate_of=duplicates)
        raise PipelineError("the same inputs (SHA-256), mode and service were already generated as %s (model label "
                            "is not compared); a new paid task would duplicate it. Only --allow-duplicate "
                            "--duplicate-reason \"...\" bypasses this" % [d["task_id"] for d in duplicates],
                            EXIT_CONFLICT)
    request = {
        "schema": REQUEST_SCHEMA, "request_key": key, "asset_id": ctx.manifest["asset_id"],
        "dry_run": True, "submitted": False, "network_calls": 0, "paid_tasks_created": 0,
        "service": args.service, "mode": args.mode, "model_label": args.model_label, "inputs": inputs,
        "input_problems": problems, "same_inputs_as_registered": duplicates,
        "duplicate_allowed": {"reason": reason, "duplicate_of": [d["task_id"] for d in duplicates]}
        if duplicates else None,
        "cost": {"unit": SERVICES[args.service], "quoted": None,
                 "note": "price is read from the Studio form / API pricing at submission time, not estimated here"},
        "note": "automatic checks only; geometric consistency of views needs a separate manual review",
    }
    rel = "generation-requests/%s.json" % key[:16]
    path = ctx.run_path(rel)
    text = dump_json(request)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        ctx.journal("generation_request_noop", key=key)
        print("prepare-generation: identical dry-run package already exists: %s" % rel)
        return EXIT_OK
    atomic_write_text(path, text)
    reqs = ctx.manifest.setdefault("generation_requests", [])
    if not any(r["request_key"] == key for r in reqs):
        reqs.append({"request_key": key, "path": rel, "sha256": sha256_file(path), "dry_run": True, "submitted": False})
    ctx.save()
    ctx.journal("generation_request_prepared", key=key, path=rel, problems=problems,
                duplicate_allowed=request["duplicate_allowed"])
    print("prepare-generation: dry-run package %s (problems: %d; nothing submitted)" % (rel, len(problems)))
    return EXIT_OK if not problems else EXIT_FAILED


# --------------------------------------------------------------------------- main

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tripo_pipeline", description=TOOL_DESCRIPTION)
    parser.add_argument("--repo-root", default=str(repo_root(TOOL_DIR)))
    parser.add_argument("--blender", default=None, help="Blender executable (default: Blender 5.2 path)")
    parser.add_argument("--backend", choices=BACKENDS, default=None,
                        help="headless: blender -b per stage (default); mcp: live Blender/UE via MCP clients")
    parser.add_argument("--blender-mcp-client", default=None, help="path to blender_mcp.py")
    parser.add_argument("--unreal-mcp-client", default=None, help="path to unreal_mcp.py")
    sub = parser.add_subparsers(dest="command", required=True)

    def with_run(p):
        p.add_argument("--run-dir", required=True)
        return p

    p = with_run(sub.add_parser("init"))
    p.add_argument("--asset-id", required=True)
    p.add_argument("--primary-source", required=True)
    p.add_argument("--primary-role", required=True)
    p.add_argument("--export-basename")
    p.add_argument("--run-id")
    p.add_argument("--triangle-loss-tolerance", type=float, default=DEFAULT_TRIANGLE_LOSS_TOLERANCE)
    p.add_argument("--profile", choices=PROFILES, default=PASSTHROUGH,
                   help="passthrough (T3 static FBX), skeletal-candidate (atlas + build from --build-profile), "
                        "static-candidate (adopt a static prop candidate FBX + BC/N/ORM named by --build-profile) or "
                        "skeletal-adopt (adopt an H2 bake: SK + base FBX + 2K BC/N/ORM/TeamMask, --build-profile)")
    p.add_argument("--build-profile", help="repo-relative build profile JSON (skeletal-candidate, static-candidate, "
                                            "skeletal-adopt)")
    p = with_run(sub.add_parser("register-source"))
    p.add_argument("--spec", required=True)
    for name in [s for s in KNOWN_STAGES if s != UE_STAGE]:
        p = with_run(sub.add_parser(name))
        p.add_argument("--force", action="store_true", help="re-execute even if up to date (output dedupe still applies)")
        p.add_argument("--interrupt-at", choices=KNOWN_STAGES, help=argparse.SUPPRESS)
    p = with_run(sub.add_parser(UE_STAGE))
    p.add_argument("--ue-folder", help="content folder under %s (default: %s<Asset>/<run_id>)"
                   % (UE_ALLOWED_ROOT, UE_ALLOWED_ROOT))
    p.add_argument("--asset-name", default=None)
    p.add_argument("--no-materials", action="store_true")
    p.add_argument("--dimension-tolerance", type=float, default=DEFAULT_UE_DIMENSION_TOLERANCE)
    p.add_argument("--force", action="store_true")
    p.add_argument("--interrupt-at", choices=KNOWN_STAGES, help=argparse.SUPPRESS)
    p = with_run(sub.add_parser("run"))
    p.add_argument("--force", action="append", choices=KNOWN_STAGES)
    p.add_argument("--interrupt-at", choices=KNOWN_STAGES,
                   help="diagnostic: exit 75 after this stage's work, before committing it")
    p = with_run(sub.add_parser("resume"))
    p.add_argument("--interrupt-at", choices=KNOWN_STAGES, help=argparse.SUPPRESS)
    with_run(sub.add_parser("status"))
    p = with_run(sub.add_parser("snapshot"))
    p.add_argument("--out")
    p = with_run(sub.add_parser("prepare-generation"))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--service", required=True)
    p.add_argument("--mode", required=True)
    p.add_argument("--model-label", required=True)
    p.add_argument("--view", action="append", help="name=repo-relative path; repeat per view")
    p.add_argument("--allow-duplicate", action="store_true",
                   help="prepare a package even though the same inputs/mode/service were generated (needs a reason)")
    p.add_argument("--duplicate-reason", default=None, help="why a duplicate paid task is wanted (recorded)")
    return parser


COMMANDS = {
    "init": cmd_init, "register-source": cmd_register, "preflight": cmd_stage, "import": cmd_stage,
    "verify": cmd_stage, "export": cmd_stage, "atlas": cmd_stage, "build": cmd_stage, "adopt": cmd_stage,
    UE_STAGE: cmd_ue_import, "run": cmd_run, "resume": cmd_resume, "status": cmd_status,
    "snapshot": cmd_snapshot, "prepare-generation": cmd_prepare_generation,
}
READ_ONLY = {"status", "snapshot"}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # RB-11/F47: UTF-8 even in a cp1251 pipe (agents' Bash tool)
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        ctx = Context(Path(args.run_dir), Path(args.repo_root), args.blender, getattr(args, "interrupt_at", None),
                      backend=args.backend, blender_mcp_client=args.blender_mcp_client,
                      unreal_mcp_client=args.unreal_mcp_client)
    except PipelineError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return exc.code
    try:
        if args.command not in READ_ONLY:
            ctx.acquire_lock(args.command)
        try:
            return COMMANDS[args.command](ctx, args)
        finally:
            ctx.release_lock()
    except PipelineError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return exc.code
