"""Source specs, build profiles, FBX presets, and candidate layout helpers."""

from __future__ import annotations

import sys
from pathlib import Path

from .constants import (
    BUILD_LIBRARY,
    BUILD_PROFILE_KINDS,
    BUILD_PROFILE_SCHEMA,
    CANDIDATE,
    CANDIDATE_STAGES,
    DEFAULT_FBX_PRESET,
    EXIT_USAGE,
    FBX_PRESET_KEYS,
    GENERATION_MODES,
    PASSTHROUGH,
    PipelineError,
    SERVICES,
    SKELETAL_ADOPT,
    SKELETAL_ADOPT_STAGES,
    SPEC_SCHEMA,
    STAGES,
    STATIC,
    STATIC_STAGES,
    TOOL_DIR,
    TOOL_NAME,
    TOOL_VERSION,
    UE_STAGE,
)
from .context import Context
from .io_utils import inspect_file, is_within, load_json, sha256_file, sha256_json


# ------------------------------------------------------------------ source specs

def validate_spec(spec: dict) -> None:
    def fail(msg):
        raise PipelineError("source spec invalid: " + msg, EXIT_USAGE)

    if spec.get("schema") != SPEC_SCHEMA:
        fail("schema must be %s" % SPEC_SCHEMA)
    for key in ("source_id", "asset_id", "service", "task_id", "operations", "files"):
        if not spec.get(key):
            fail("missing %s" % key)
    if spec["service"] not in SERVICES:
        fail("service must be one of %s (Studio and API are tracked separately)" % sorted(SERVICES))
    unit = SERVICES[spec["service"]]
    gen = spec.get("generation")
    if gen is not None:
        mode = gen.get("mode")
        if mode == "batch":
            fail("'batch' is several independent tasks; register each Tripo task as its own source")
        if mode not in GENERATION_MODES:
            fail("generation.mode must be one of %s" % (GENERATION_MODES,))
        views = {k: v for k, v in (gen.get("views") or {}).items() if v}
        if mode == "multi-view" and len(views) < 2:
            fail("multi-view means one model from >=2 views of the same object")
        if mode != "multi-view" and len(views) > 1:
            fail("several views given for mode %s" % mode)
    for op in spec["operations"]:
        if not op.get("op"):
            fail("operation without 'op'")
        credits = op.get("credits") or {}
        if credits and credits.get("unit") != unit:
            fail("operation %s: credits.unit must be %s for %s (never mix Studio credits, API credits and USD)"
                 % (op["op"], unit, spec["service"]))
    roles = [f.get("role") for f in spec["files"]]
    if len(roles) != len(set(roles)) or not all(roles):
        fail("file roles must be unique and non-empty")


def build_source_record(ctx: Context, spec: dict) -> dict:
    files = []
    for entry in spec["files"]:
        path = ctx.repo_path(entry["path"])
        if not path.is_file():
            raise PipelineError("source file missing: %s" % entry["path"])
        if is_within(path, ctx.run_dir):
            raise PipelineError("Tripo originals must live outside the run directory: %s" % entry["path"])
        digest = sha256_file(path)
        size = path.stat().st_size
        expected = entry.get("expected_sha256")
        if expected and expected != digest:
            raise PipelineError("hash mismatch for %s: evidence %s, file %s" % (entry["path"], expected, digest))
        if entry.get("expected_bytes") is not None and entry["expected_bytes"] != size:
            raise PipelineError("size mismatch for %s: evidence %s, file %s" % (entry["path"], entry["expected_bytes"], size))
        record = {
            "role": entry["role"],
            "path": Path(entry["path"]).as_posix(),
            "sha256": digest,
            "bytes": size,
            "hash_check": "matches_evidence" if expected else "measured_at_registration_no_evidence_hash",
            "structure": inspect_file(path),
        }
        for key in ("produced_by", "origin"):
            if entry.get(key):
                record[key] = entry[key]
        files.append(record)
    evidence = []
    for rel in spec.get("evidence", []):
        path = ctx.repo_path(rel)
        if not path.is_file():
            raise PipelineError("evidence file missing: %s" % rel)
        evidence.append({"path": Path(rel).as_posix(), "sha256": sha256_file(path)})
    inputs = []
    for view, item in sorted(((spec.get("generation") or {}).get("views") or {}).items()):
        if not item:
            continue
        path = ctx.repo_path(item["path"])
        present = path.is_file()
        measured = sha256_file(path) if present else None
        if present and item.get("sha256") and measured != item["sha256"]:
            raise PipelineError("generation input %s changed since the Tripo task: %s" % (view, item["path"]))
        inputs.append({"view": view, "path": Path(item["path"]).as_posix(), "sha256": item.get("sha256"),
                       "present": present})
    credits_by_unit = {}
    for op in spec["operations"]:
        credits = op.get("credits") or {}
        if credits.get("observed_debit") is not None:
            credits_by_unit[credits["unit"]] = credits_by_unit.get(credits["unit"], 0) + credits["observed_debit"]
    return {
        "spec_sha256": sha256_json(spec),
        "spec": spec,
        "files": sorted(files, key=lambda f: f["role"]),
        "evidence": evidence,
        "generation_inputs": inputs,
        "historical_credits_observed": credits_by_unit,
        "registered_by": "%s %s" % (TOOL_NAME, TOOL_VERSION),
    }


def source_file(manifest: dict, source_id: str, role: str) -> dict:
    source = manifest["sources"].get(source_id)
    if not source:
        raise PipelineError("source %s is not registered" % source_id, EXIT_USAGE)
    for entry in source["files"]:
        if entry["role"] == role:
            return entry
    raise PipelineError("source %s has no file with role %s" % (source_id, role), EXIT_USAGE)


# ---------------------------------------------------------------------- profiles

def run_profile(manifest: dict) -> str:
    return manifest["config"].get("profile", PASSTHROUGH)


def base_stages(manifest: dict) -> tuple:
    return {CANDIDATE: CANDIDATE_STAGES, STATIC: STATIC_STAGES,
            SKELETAL_ADOPT: SKELETAL_ADOPT_STAGES}.get(run_profile(manifest), STAGES)


def stage_order(manifest: dict) -> tuple:
    return base_stages(manifest) + (UE_STAGE,)


def load_build_profile(ctx: Context) -> tuple:
    rel = ctx.manifest["config"].get("build_profile")
    if not rel:
        raise PipelineError("run has no build profile (init --profile %s --build-profile ...)"
                            % "|".join(BUILD_PROFILE_KINDS), EXIT_USAGE)
    path = ctx.repo_path(rel)
    if not path.is_file():
        raise PipelineError("build profile missing: %s" % rel)
    profile = load_json(path)
    if profile.get("schema") != BUILD_PROFILE_SCHEMA:
        raise PipelineError("build profile schema must be %s: %s" % (BUILD_PROFILE_SCHEMA, rel), EXIT_USAGE)
    if profile.get("asset_id") != ctx.manifest["asset_id"]:
        raise PipelineError("build profile asset %s != run asset %s" % (profile.get("asset_id"), ctx.manifest["asset_id"]),
                            EXIT_USAGE)
    return profile, path


_PROFILE_SCHEMA = {}


def profile_schema():
    """blender/candidate_build/profile_schema.py (stdlib only; shared with the Blender build stage)."""
    if "module" not in _PROFILE_SCHEMA:
        import importlib.util
        path = BUILD_LIBRARY / "profile_schema.py"
        spec = importlib.util.spec_from_file_location("tripo_pipeline_profile_schema", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _PROFILE_SCHEMA["module"] = module
    return _PROFILE_SCHEMA["module"]


def build_library_hashes() -> dict:
    """SHA-256 of every module of the build library (part of the build fingerprint)."""
    return {p.name: sha256_file(p) for p in sorted(BUILD_LIBRARY.glob("*.py"))}


def build_reference_file(ctx: Context, profile: dict):
    """The registered reference GLB of orientation.per_face_reference (None when the profile has none)."""
    ref = (profile.get("orientation") or {}).get("per_face_reference")
    if not ref:
        return None
    return source_file(ctx.manifest, ref["source_id"], ref["role"])


def profile_reference_hashes(ctx: Context, profile: dict, keys) -> dict:
    """SHA-256 of the read-only reference files a profile compares against (None if absent)."""
    out = {}
    for rel in keys:
        path = ctx.repo_path(rel)
        out[rel] = sha256_file(path) if path.is_file() else None
    return out


def candidate_export_rels(profile: dict) -> dict:
    return {"skeletal": "export/%s" % profile["exports"]["skeletal_fbx"],
            "base": "export/%s" % profile["exports"]["base_fbx"]}


def fbx_preset(ctx: Context) -> dict:
    """The FBX preset of this run: build profile `fbx_preset` (skeletal-candidate) or UM_FBX_v1 (passthrough).

    Returns {"rel", "path", "sha256", "name", "rotation_z"}; raises when missing or not UM_FBX_v1-shaped.
    """
    if run_profile(ctx.manifest) in BUILD_PROFILE_KINDS:
        profile, _ = load_build_profile(ctx)
        rel = profile.get("fbx_preset")
        if not rel:
            raise PipelineError("build profile %s has no fbx_preset; since tool 0.4.0 every candidate FBX follows "
                                "%s (04-blender-production.md §1.1, ART-001)" % (ctx.manifest["config"]["build_profile"],
                                                                                 DEFAULT_FBX_PRESET), EXIT_USAGE)
    else:
        rel = DEFAULT_FBX_PRESET
    path = ctx.repo_path(rel)
    if not path.is_file():
        raise PipelineError("FBX preset missing: %s" % rel)
    data = load_json(path)
    missing = [k for k in FBX_PRESET_KEYS if k not in data]
    if missing:
        raise PipelineError("FBX preset %s lacks %s" % (rel, missing))
    return {"rel": Path(rel).as_posix(), "path": path, "sha256": sha256_file(path), "name": data["name"],
            "rotation_z": data["export_space_rotation_z_degrees"], "use_triangles": data["use_triangles"]}


def static_candidate_files(profile: dict) -> dict:
    """Repo-relative paths of the adopted candidate: fbx, texture:<key>, report, readback."""
    c = profile["candidate"]
    base = c["dir"].rstrip("/")
    files = {"fbx": "%s/%s" % (base, c["fbx"]), "report": "%s/%s" % (base, c["report"]),
             "readback": "%s/%s" % (base, c["readback"])}
    for key, rel in sorted(c["textures"].items()):
        files["texture:" + key] = "%s/%s" % (base, rel)
    return files


def skeletal_adopt():
    """tools/tripo-pipeline/skeletal_adopt.py (profile skeletal-adopt); imported on use."""
    if str(TOOL_DIR) not in sys.path:
        sys.path.insert(0, str(TOOL_DIR))
    import skeletal_adopt as module
    return module
