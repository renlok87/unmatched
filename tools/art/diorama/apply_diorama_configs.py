#!/usr/bin/env python3
"""Generate and validate all 29 Unmatched diorama hotspot configs and 28 concept-paste env-layout overlays.

Single Source of Truth (SSOT):
  - docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json (v2.0 APPROVED)
  - unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json
  - unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl
  - unreal/Unmatched/Source/Unmatched/S08/S08DioramaAudioBankData.inl
  - docs/art-pipeline/map-vfx-interactivity-29/diorama-vfx-report.json (optional; filters User.* params so UserMissing == 0)

Outputs:
  - 29 x unreal/Unmatched/Config/ArtBoards/DioramaHotspots/<slug>.hotspots.json (schema "unmatched.diorama-hotspots/1")
  - 28 x unreal/Unmatched/Config/ArtBoards/EnvLayouts/<layoutKey>.concept.layout.json
    (CRITICAL P0-05: sarpedon.concept.layout.json and sarpedon.scene.layout.json are NEVER modified!)
  - docs/art-pipeline/map-vfx-interactivity-29/diorama-configs-audit.json

Usage:
  python -B tools/art/diorama/apply_diorama_configs.py --apply
  python -B tools/art/diorama/apply_diorama_configs.py --check
  python -B tools/art/diorama/apply_diorama_configs.py --apply --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
SPECS_PATH = REPO / "docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json"
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
AUDIO_MAIN_INL = REPO / "unreal/Unmatched/Source/Unmatched/S08/S08AudioBankData.inl"
AUDIO_DIORAMA_INL = REPO / "unreal/Unmatched/Source/Unmatched/S08/S08DioramaAudioBankData.inl"
HOTSPOTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/DioramaHotspots"
ENV_LAYOUTS_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
DEFAULT_VFX_REPORT = REPO / "docs/art-pipeline/map-vfx-interactivity-29/diorama-vfx-report.json"
DEFAULT_AUDIT_REPORT = REPO / "docs/art-pipeline/map-vfx-interactivity-29/diorama-configs-audit.json"

HOTSPOTS_SCHEMA = "unmatched.diorama-hotspots/1"
OVERLAY_SCHEMA = "unmatched.env-layout-overlay/1"
MAX_FX_PER_BOARD = 48
MAX_FX_USER_PARAMS = 16
MAX_FX_SCALE = 10.0
MAX_FX_WARMUP_S = 10.0
FRAME_FX_MARGIN_UU = 22.0
FRAME_HOTSPOT_GUARD_UU = 8.0
MAX_AMBIENT_COLOR_CHANNEL = 2.0
USER_PARAM_RE = re.compile(r"^[A-Za-z0-9 _.\-]{1,64}$")
AUDIO_BANK_RE = re.compile(r'S08_AUDIO_BANK\(\s*TEXT\("([^"]+)"\)')

# Exact field order for generated hotspot JSONs (matches DESIGN-BIBLE §3 & S08DioramaHotspots.cpp)
HOTSPOT_FIELDS = (
    "id",
    "labelRu",
    "labelEn",
    "objectDesc",
    "loc",
    "radiusUU",
    "tapDebounceS",
    "comboCooldownS",
    "burstSystem",
    "burstScale",
    "burstColor",
    "burstDurationS",
    "sfxBankId",
    "sfxGainMul",
    "pulseLightIds",
    "combatReactive",
    "screenUV",
    "combo",
)
COMBO_FIELDS = (
    "taps",
    "windowS",
    "burstSystem",
    "burstScale",
    "sfxBankId",
    "secondarySfxBankId",
    "secondaryDelayMs",
    "chainHotspotId",
    "pulseLightIds",
    "noteRu",
)


def write_json_lf(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def has_crlf(path: Path) -> bool:
    return b"\r\n" in path.read_bytes()


def deterministic_seed(slug: str, fx_id: str) -> int:
    return zlib.crc32(f"{slug}:{fx_id}".encode("utf-8")) & 0x7FFFFFFF


def dist_to_rect(x: float, y: float, rx: float, ry: float) -> float:
    """Signed Euclidean distance from (x, y) to axis-aligned box [-rx, rx] x [-ry, ry] (> 0 outside)."""
    dx = max(abs(x) - rx, 0.0)
    dy = max(abs(y) - ry, 0.0)
    if dx > 0.0 or dy > 0.0:
        return math.hypot(dx, dy)
    return -min(rx - abs(x), ry - abs(y))


def is_finite_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def normalize_param_name(name: str) -> str:
    return name[5:] if name.startswith("User.") else name


def param_type_accepts_value(niagara_type: str | None, value: Any) -> bool:
    """Mirror S08EnvLayoutPrivate::EnvApplyUser arity & type checks."""
    if isinstance(value, bool):
        arity = 1
    elif is_finite_number(value):
        arity = 1
    elif isinstance(value, list) and 2 <= len(value) <= 4 and all(is_finite_number(x) for x in value):
        arity = len(value)
    else:
        return False

    if not niagara_type:
        return True
    t = niagara_type.strip().lower()
    if t in ("float", "niagarafloat", "int", "int32", "niagaraint32", "bool", "niagarabool"):
        return arity == 1
    if t in ("vector2d", "vec2", "fvector2d", "vector2f"):
        return arity == 2
    if t in ("vector", "vec3", "fvector", "vector3f", "position", "niagaraposition"):
        return arity == 3
    if t in ("vector4", "vec4", "fvector4", "vector4f"):
        return arity == 4
    if t in ("linearcolor", "color", "flinearcolor"):
        return arity in (3, 4)
    # Unknown Niagara type label: fall back to valid S08EnvFxParam arity
    return True


def _maybe_json(obj: Any) -> Any:
    if isinstance(obj, str):
        s = obj.strip()
        if s.startswith("{") or s.startswith("["):
            try:
                return json.loads(s)
            except Exception:
                return obj
    return obj


def _extract_user_dict_from_entry(entry: dict[str, Any]) -> dict[str, str | None] | None:
    """Extract {param_name_without_User_prefix: type_str_or_None} from a VFX report entry."""
    candidates: list[Any] = []
    for nested_key in ("describe", "audit", "report"):
        nested = _maybe_json(entry.get(nested_key))
        if isinstance(nested, dict):
            if "user" in nested:
                candidates.append(nested["user"])
            inner = _maybe_json(nested.get("describe"))
            if isinstance(inner, dict) and "user" in inner:
                candidates.append(inner["user"])
    for key in ("exposedUserParams", "supportedUserParams", "userParams", "user_params", "user"):
        if key in entry:
            candidates.append(entry[key])

    for cand in candidates:
        cand = _maybe_json(cand)
        if isinstance(cand, dict):
            out: dict[str, str | None] = {}
            for k, v in cand.items():
                pname = normalize_param_name(str(k))
                if isinstance(v, dict):
                    ptype = v.get("type")
                    out[pname] = str(ptype) if ptype is not None else None
                elif isinstance(v, str):
                    out[pname] = v
                else:
                    out[pname] = None
            return out
        if isinstance(cand, list):
            out = {}
            for item in cand:
                if isinstance(item, str):
                    out[normalize_param_name(item)] = None
                elif isinstance(item, dict) and item.get("name"):
                    pname = normalize_param_name(str(item["name"]))
                    ptype = item.get("type")
                    out[pname] = str(ptype) if ptype is not None else None
            return out
    return None


def load_vfx_supported_user_params(vfx_report_path: Path | None) -> tuple[dict[str, dict[str, str | None]], str | None]:
    """Load exposed User.* parameter map per Niagara system from diorama-vfx-report.json if present.

    Returns (by_system_key, used_path_str_or_None), where by_system_key maps both full package path
    (e.g. '/Game/EnvKit/FX/Diorama/NS_Diorama_RainStreaks') and short asset name ('NS_Diorama_RainStreaks')
    to {param_name_without_User_prefix: niagara_type_or_None}.
    """
    if vfx_report_path is None or not vfx_report_path.is_file():
        return {}, None

    doc = json.loads(vfx_report_path.read_text(encoding="utf-8"))
    by_sys: dict[str, dict[str, str | None]] = {}

    def register(sys_id: str, params: dict[str, str | None]) -> None:
        clean = sys_id.split(".", 1)[0]
        short = clean.rsplit("/", 1)[-1]
        by_sys[clean] = params
        by_sys[short] = params

    # Format A: top-level dict mapping system name/path -> list/dict
    for top_map_key in ("supportedUserParams", "exposedUserParams", "userParamsBySystem"):
        if isinstance(doc.get(top_map_key), dict):
            for sys_key, spec in doc[top_map_key].items():
                parsed = _extract_user_dict_from_entry({"user": spec})
                if parsed is not None:
                    register(str(sys_key), parsed)

    # Format B: collections of system entries (ambient, bursts, systems, results)
    for section in ("ambient", "ambientSystems", "ambient_systems", "bursts", "burstSystems", "burst_systems", "systems", "results", "audit"):
        val = doc.get(section)
        if isinstance(val, dict):
            for k, entry in val.items():
                if not isinstance(entry, dict):
                    continue
                params = _extract_user_dict_from_entry(entry)
                if params is not None:
                    sys_path = str(entry.get("target") or entry.get("system") or entry.get("path") or entry.get("asset") or k)
                    register(sys_path, params)
                    register(str(k), params)
        elif isinstance(val, list):
            for entry in val:
                if not isinstance(entry, dict):
                    continue
                params = _extract_user_dict_from_entry(entry)
                if params is not None:
                    sys_path = str(entry.get("target") or entry.get("system") or entry.get("path") or entry.get("asset") or entry.get("name") or "")
                    if sys_path:
                        register(sys_path, params)
                    if entry.get("name"):
                        register(str(entry["name"]), params)

    return by_sys, vfx_report_path.relative_to(REPO).as_posix() if vfx_report_path.is_relative_to(REPO) else str(vfx_report_path)


def lookup_supported_params(
    supported_map: dict[str, dict[str, str | None]], system_path: str
) -> dict[str, str | None] | None:
    clean = system_path.split(".", 1)[0]
    if clean in supported_map:
        return supported_map[clean]
    short = clean.rsplit("/", 1)[-1]
    return supported_map.get(short)


def load_valid_audio_ids() -> set[str]:
    ids: set[str] = set()
    for p in (AUDIO_MAIN_INL, AUDIO_DIORAMA_INL):
        if p.is_file():
            ids.update(AUDIO_BANK_RE.findall(p.read_text(encoding="utf-8")))
    return ids


def load_profiles_by_id() -> dict[str, dict[str, Any]]:
    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    return {str(b["id"]): b for b in doc.get("boards", [])}


def compute_frame_half(board_profile: dict[str, Any]) -> tuple[float, float]:
    mi = board_profile["mapImage"]
    w_px, h_px = mi["srcSize"]
    uu = float(mi["uuPerPx"])
    frame_uu = float(mi.get("frameUU", 32.0))
    return (0.5 * float(w_px) * uu + frame_uu, 0.5 * float(h_px) * uu + frame_uu)


def get_active_lights(board_profile: dict[str, Any]) -> list[dict[str, Any]]:
    cp = board_profile.get("conceptPaste", {})
    mode = cp.get("mode", "paste")
    if mode == "lit3d":
        return list(cp.get("lit3d", {}).get("lights", []))
    return list(cp.get("lights", []))


def build_hotspot_document(map_spec: dict[str, Any]) -> dict[str, Any]:
    hotspots_out: list[dict[str, Any]] = []
    for hs in map_spec["hotspots"]:
        combo_src = hs["combo"]
        combo_out = {
            "taps": int(combo_src["taps"]),
            "windowS": float(combo_src["windowS"]),
            "burstSystem": str(combo_src["burstSystem"]),
            "burstScale": round(float(combo_src["burstScale"]), 3),
            "sfxBankId": str(combo_src["sfxBankId"]),
            "secondarySfxBankId": str(combo_src.get("secondarySfxBankId", "")),
            "secondaryDelayMs": int(combo_src.get("secondaryDelayMs", 0)),
            "chainHotspotId": str(combo_src.get("chainHotspotId", "")),
            "pulseLightIds": [str(lid) for lid in combo_src.get("pulseLightIds", [])],
            "noteRu": str(combo_src["noteRu"]),
        }
        hs_out = {
            "id": str(hs["id"]),
            "labelRu": str(hs["labelRu"]),
            "labelEn": str(hs["labelEn"]),
            "objectDesc": str(hs["objectDesc"]),
            "loc": [round(float(v), 2) for v in hs["loc"]],
            "radiusUU": float(hs["radiusUU"]),
            "tapDebounceS": float(hs["tapDebounceS"]),
            "comboCooldownS": float(hs["comboCooldownS"]),
            "burstSystem": str(hs["burstSystem"]),
            "burstScale": round(float(hs["burstScale"]), 3),
            "burstColor": [round(float(c), 3) for c in hs["burstColor"]],
            "burstDurationS": float(hs["burstDurationS"]),
            "sfxBankId": str(hs["sfxBankId"]),
            "sfxGainMul": float(hs["sfxGainMul"]),
            "pulseLightIds": [str(lid) for lid in hs.get("pulseLightIds", [])],
            "combatReactive": bool(hs["combatReactive"]),
            "screenUV": [round(float(v), 4) for v in hs["screenUV"]],
            "combo": combo_out,
        }
        hotspots_out.append(hs_out)

    return {
        "schema": HOTSPOTS_SCHEMA,
        "map": str(map_spec["slug"]),
        "profileId": str(map_spec["profileId"]),
        "mapKey": str(map_spec["mapKey"]),
        "musicKey": str(map_spec["musicKey"]),
        "frameHalf": [round(float(v), 1) for v in map_spec["frameHalf"]],
        "hotspots": hotspots_out,
    }


def build_fx_add_entry(
    slug: str,
    fx_spec: dict[str, Any],
    supported_map: dict[str, dict[str, str | None]],
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Convert one ambientVfx entry from map-vfx-specs.json into S08EnvLayout.h overlay fx.add format.

    Returns (fx_entry, kept_user_keys, dropped_user_keys).
    """
    fx_id = str(fx_spec["id"])
    sys_path = str(fx_spec["system"])
    entry: dict[str, Any] = {
        "id": fx_id,
        "system": sys_path,
        "loc": [round(float(v), 2) for v in fx_spec["loc"]],
        "yawDeg": 0.0,
        "scale": round(float(fx_spec["scale"]), 3),
        "seed": deterministic_seed(slug, fx_id),
        "warmupS": round(float(fx_spec["warmupS"]), 2),
        "reducedMotion": str(fx_spec["reducedMotion"]),
    }

    raw_user = fx_spec.get("user") or {}
    supported = lookup_supported_params(supported_map, sys_path)
    filtered_user: dict[str, Any] = {}
    kept: list[str] = []
    dropped: list[str] = []

    for raw_k, val in raw_user.items():
        k = normalize_param_name(str(raw_k))
        if supported is not None:
            if k not in supported or not param_type_accepts_value(supported[k], val):
                dropped.append(k)
                continue
        if isinstance(val, list):
            filtered_user[k] = [round(float(x), 3) for x in val]
        elif isinstance(val, bool):
            filtered_user[k] = val
        else:
            filtered_user[k] = round(float(val), 3)
        kept.append(k)

    if filtered_user:
        entry["user"] = filtered_user

    return entry, kept, dropped


def git_file_untouched(rel_path: str) -> tuple[bool, str]:
    """Check whether rel_path matches git HEAD (byte-for-byte ignoring nothing)."""
    p = REPO / rel_path
    if not p.is_file():
        return False, "missing"
    try:
        proc = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", rel_path],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return True, "clean"
        if proc.returncode == 1:
            return False, "modified-vs-HEAD"
        return False, f"git-error-{proc.returncode}"
    except OSError as exc:
        return False, f"git-unavailable:{exc}"


def run_apply(specs: dict[str, Any], supported_map: dict[str, dict[str, str | None]]) -> dict[str, Any]:
    HOTSPOTS_DIR.mkdir(parents=True, exist_ok=True)
    hs_written = 0
    layouts_updated = 0
    skipped_preserved: list[str] = []
    total_fx_written = 0
    total_user_kept = 0
    total_user_dropped = 0
    dropped_by_system: dict[str, set[str]] = {}

    for m in specs["maps"]:
        slug = str(m["slug"])
        layout_key = str(m["layoutKey"])

        # 1. Write <slug>.hotspots.json for ALL 29 maps
        hs_doc = build_hotspot_document(m)
        hs_path = HOTSPOTS_DIR / f"{slug}.hotspots.json"
        write_json_lf(hs_path, hs_doc)
        hs_written += 1

        # 2. Update 28 concept-paste env-layout overlays (CRITICAL P0-05: skip Sarpedon preserveSceneFx=true!)
        if m.get("preserveSceneFx", False) or layout_key == "sarpedon":
            skipped_preserved.append(layout_key)
            continue

        overlay_path = ENV_LAYOUTS_DIR / f"{layout_key}.concept.layout.json"
        if not overlay_path.is_file():
            raise FileNotFoundError(f"Expected existing concept overlay: {overlay_path}")

        overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
        # Preserve schema, map, variant, boardId, props (exact remove/add), conceptPaste, notes, and fx.remove
        fx_section = overlay.get("fx")
        if not isinstance(fx_section, dict):
            fx_section = {"remove": [], "add": []}
            overlay["fx"] = fx_section
        if "remove" not in fx_section or not isinstance(fx_section["remove"], list):
            fx_section["remove"] = []

        new_add: list[dict[str, Any]] = []
        for fx_spec in m["ambientVfx"]:
            fx_entry, kept, dropped = build_fx_add_entry(slug, fx_spec, supported_map)
            new_add.append(fx_entry)
            total_fx_written += 1
            total_user_kept += len(kept)
            total_user_dropped += len(dropped)
            if dropped:
                sys_short = str(fx_spec["system"]).rsplit("/", 1)[-1]
                dropped_by_system.setdefault(sys_short, set()).update(dropped)

        fx_section["add"] = new_add
        write_json_lf(overlay_path, overlay)
        layouts_updated += 1

    return {
        "hotspotsWritten": hs_written,
        "conceptLayoutsUpdated": layouts_updated,
        "preservedSkipped": skipped_preserved,
        "ambientFxWritten": total_fx_written,
        "userParamsKept": total_user_kept,
        "userParamsDropped": total_user_dropped,
        "droppedBySystem": {k: sorted(v) for k, v in sorted(dropped_by_system.items())},
    }


def simulate_overlay_merge_checks(
    slug: str,
    layout_key: str,
    overlay: dict[str, Any],
    base_path: Path,
    errors: list[str],
) -> tuple[int, list[dict[str, Any]]]:
    """Mirror S08EnvLayout::MergeOverlay validation rules against <layoutKey>.layout.json."""
    if not base_path.is_file():
        errors.append(f"{layout_key}.concept.layout.json: missing base layout {base_path.name}")
        return 0, []

    base = json.loads(base_path.read_text(encoding="utf-8"))
    if overlay.get("schema") != OVERLAY_SCHEMA:
        errors.append(f"{layout_key}.concept.layout.json: schema {overlay.get('schema')!r} != {OVERLAY_SCHEMA!r}")
    if overlay.get("map") != layout_key:
        errors.append(f"{layout_key}.concept.layout.json: map {overlay.get('map')!r} != {layout_key!r}")
    if overlay.get("variant") != "concept":
        errors.append(f"{layout_key}.concept.layout.json: variant {overlay.get('variant')!r} != 'concept'")
    if overlay.get("boardId") != base.get("boardId"):
        errors.append(
            f"{layout_key}.concept.layout.json: boardId {overlay.get('boardId')!r} != base {base.get('boardId')!r}"
        )
    for forbidden in ("lights", "ground", "tray", "apron"):
        if forbidden in overlay:
            errors.append(f"{layout_key}.concept.layout.json: forbidden top-level key {forbidden!r}")

    # Props remove -> drop anchored fx
    base_props = {str(p["id"]): p for p in base.get("props", [])}
    props_sec = overlay.get("props", {})
    if not isinstance(props_sec, dict):
        errors.append(f"{layout_key}.concept.layout.json: props is not an object")
        return 0, []
    removed_props: set[str] = set()
    for pid in props_sec.get("remove", []):
        if pid not in base_props:
            errors.append(f"{layout_key}.concept.layout.json: props.remove '{pid}' not in base layout")
        else:
            removed_props.add(pid)

    kept_base_fx: list[dict[str, Any]] = []
    dropped_with_anchor: set[str] = set()
    for fx in base.get("fx", []):
        anc = fx.get("anchor", "")
        if anc and anc in removed_props:
            dropped_with_anchor.add(str(fx["id"]))
            continue
        kept_base_fx.append(fx)

    fx_sec = overlay.get("fx", {})
    if not isinstance(fx_sec, dict):
        errors.append(f"{layout_key}.concept.layout.json: fx is not an object")
        return 0, []
    for k in fx_sec:
        if k not in ("remove", "replace", "add"):
            errors.append(f"{layout_key}.concept.layout.json: unknown fx op {k!r}")

    kept_by_id = {str(f["id"]): f for f in kept_base_fx}
    for fid in fx_sec.get("remove", []):
        if fid in kept_by_id:
            del kept_by_id[fid]
        elif fid not in dropped_with_anchor:
            errors.append(f"{layout_key}.concept.layout.json: fx.remove '{fid}' not in base layout")

    merged_fx = list(kept_by_id.values())
    existing_ids = set(kept_by_id.keys())
    add_list = fx_sec.get("add", [])
    if not isinstance(add_list, list):
        errors.append(f"{layout_key}.concept.layout.json: fx.add is not a list")
        return len(merged_fx), merged_fx

    for entry in add_list:
        if not isinstance(entry, dict) or not entry.get("id"):
            errors.append(f"{layout_key}.concept.layout.json: fx.add entry missing id")
            continue
        fid = str(entry["id"])
        if fid in existing_ids:
            errors.append(f"{layout_key}.concept.layout.json: fx.add duplicate id '{fid}'")
            continue
        existing_ids.add(fid)
        merged_fx.append(entry)

    if len(merged_fx) > MAX_FX_PER_BOARD:
        errors.append(f"{layout_key}.concept.layout.json: merged fx count {len(merged_fx)} > {MAX_FX_PER_BOARD}")

    return len(merged_fx), merged_fx


def run_check(
    specs: dict[str, Any],
    supported_map: dict[str, dict[str, str | None]],
    vfx_report_used: str | None,
) -> dict[str, Any]:
    profiles_by_id = load_profiles_by_id()
    valid_audio_ids = load_valid_audio_ids()

    errors: list[str] = []
    warnings: list[str] = []
    per_map: list[dict[str, Any]] = []

    expected_slugs = {str(m["slug"]) for m in specs["maps"]}
    actual_hs_files = sorted(HOTSPOTS_DIR.glob("*.hotspots.json")) if HOTSPOTS_DIR.is_dir() else []
    actual_hs_slugs = {p.name[: -len(".hotspots.json")] for p in actual_hs_files}
    stray_hs = sorted(actual_hs_slugs - expected_slugs)
    if stray_hs:
        errors.append(f"Stray hotspot JSON files in DioramaHotspots/: {stray_hs}")

    total_hotspots = 0
    global_hotspot_ids: set[str] = set()
    invalid_pulse_lights = 0
    invalid_audio_ids = 0
    hotspot_frame_violations = 0
    min_hs_margin = math.inf

    updated_layouts_checked = 0
    total_ambient_fx = 0
    emitters_inside_frame22 = 0
    ambient_color_over_2 = 0
    max_fx_per_board = 0
    min_fx_dist = math.inf
    user_params_total = 0
    user_missing = 0
    crlf_files: list[str] = []

    # P0-05: Sarpedon untouched verification
    sarp_scene_rel = "unreal/Unmatched/Config/ArtBoards/EnvLayouts/sarpedon.scene.layout.json"
    sarp_concept_rel = "unreal/Unmatched/Config/ArtBoards/EnvLayouts/sarpedon.concept.layout.json"
    sarp_scene_ok, sarp_scene_state = git_file_untouched(sarp_scene_rel)
    sarp_concept_ok, sarp_concept_state = git_file_untouched(sarp_concept_rel)
    if not sarp_scene_ok:
        errors.append(f"P0-05 violation: {sarp_scene_rel} is not untouched ({sarp_scene_state})")
    if not sarp_concept_ok:
        errors.append(f"P0-05 violation: {sarp_concept_rel} is not untouched ({sarp_concept_state})")
    # Also ensure both parse cleanly
    for rel in (sarp_scene_rel, sarp_concept_rel):
        p = REPO / rel
        if p.is_file():
            try:
                json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"{rel}: failed to parse JSON: {exc}")

    for m in specs["maps"]:
        slug = str(m["slug"])
        layout_key = str(m["layoutKey"])
        pid = str(m["profileId"])
        preserve = bool(m.get("preserveSceneFx", False))

        profile = profiles_by_id.get(pid)
        if profile is None:
            errors.append(f"{slug}: profileId '{pid}' not found in S08ArtBoardProfiles.json")
            continue

        fhx, fhy = compute_frame_half(profile)
        active_lights = get_active_lights(profile)
        active_light_ids = {str(lt["id"]) for lt in active_lights}
        active_lights_by_id = {str(lt["id"]): lt for lt in active_lights}

        # --- Check 1: <slug>.hotspots.json ---
        hs_path = HOTSPOTS_DIR / f"{slug}.hotspots.json"
        map_hs_ok = True
        map_min_hs_margin = math.inf
        if not hs_path.is_file():
            errors.append(f"{slug}: missing {hs_path.relative_to(REPO).as_posix()}")
            map_hs_ok = False
        else:
            if has_crlf(hs_path):
                crlf_files.append(hs_path.relative_to(REPO).as_posix())
                errors.append(f"{hs_path.name}: contains CRLF line endings")
                map_hs_ok = False
            try:
                hs_doc = json.loads(hs_path.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"{hs_path.name}: JSON parse error: {exc}")
                hs_doc = None
                map_hs_ok = False

            if isinstance(hs_doc, dict):
                if hs_doc.get("schema") != HOTSPOTS_SCHEMA:
                    errors.append(f"{hs_path.name}: schema {hs_doc.get('schema')!r} != {HOTSPOTS_SCHEMA!r}")
                    map_hs_ok = False
                if hs_doc.get("map") != slug:
                    errors.append(f"{hs_path.name}: map {hs_doc.get('map')!r} != {slug!r}")
                    map_hs_ok = False
                for top_k in ("profileId", "mapKey", "musicKey"):
                    if hs_doc.get(top_k) != m[top_k]:
                        errors.append(f"{hs_path.name}: {top_k} {hs_doc.get(top_k)!r} != {m[top_k]!r}")
                        map_hs_ok = False
                fh = hs_doc.get("frameHalf")
                if not (isinstance(fh, list) and len(fh) == 2 and all(is_finite_number(v) for v in fh)):
                    errors.append(f"{hs_path.name}: invalid frameHalf {fh!r}")
                    map_hs_ok = False
                elif abs(float(fh[0]) - fhx) > 0.2 or abs(float(fh[1]) - fhy) > 0.2:
                    errors.append(f"{hs_path.name}: frameHalf {fh} mismatches profile ({fhx:.2f}, {fhy:.2f})")
                    map_hs_ok = False

                hotspots = hs_doc.get("hotspots")
                if not isinstance(hotspots, list) or len(hotspots) != 4:
                    errors.append(f"{hs_path.name}: expected exactly 4 hotspots, got {len(hotspots) if isinstance(hotspots, list) else type(hotspots).__name__}")
                    map_hs_ok = False
                else:
                    local_ids = {str(h.get("id", "")) for h in hotspots if isinstance(h, dict)}
                    if len(local_ids) != 4:
                        errors.append(f"{hs_path.name}: duplicate hotspot ids")
                        map_hs_ok = False
                    for idx, hs in enumerate(hotspots):
                        total_hotspots += 1
                        if not isinstance(hs, dict):
                            errors.append(f"{hs_path.name}[{idx}]: not an object")
                            map_hs_ok = False
                            continue
                        for req_k in HOTSPOT_FIELDS:
                            if req_k not in hs:
                                errors.append(f"{hs_path.name}[{idx}]: missing field '{req_k}'")
                                map_hs_ok = False
                        hid = str(hs.get("id", ""))
                        if hid in global_hotspot_ids:
                            errors.append(f"{hs_path.name}: duplicate global hotspot id '{hid}'")
                            map_hs_ok = False
                        global_hotspot_ids.add(hid)

                        loc = hs.get("loc")
                        rad = hs.get("radiusUU")
                        if not (isinstance(loc, list) and len(loc) == 3 and all(is_finite_number(v) for v in loc)):
                            errors.append(f"{hs_path.name}/{hid}: invalid loc {loc!r}")
                            map_hs_ok = False
                        elif not is_finite_number(rad) or float(rad) <= 0.0:
                            errors.append(f"{hs_path.name}/{hid}: invalid radiusUU {rad!r}")
                            map_hs_ok = False
                        else:
                            d_frame = dist_to_rect(float(loc[0]), float(loc[1]), fhx, fhy)
                            margin = d_frame - (float(rad) + FRAME_HOTSPOT_GUARD_UU)
                            min_hs_margin = min(min_hs_margin, margin)
                            map_min_hs_margin = min(map_min_hs_margin, margin)
                            if d_frame < float(rad) + FRAME_HOTSPOT_GUARD_UU:
                                hotspot_frame_violations += 1
                                errors.append(
                                    f"{hs_path.name}/{hid}: dist_to_frame={d_frame:.2f} < radiusUU+8={float(rad)+8.0:.2f}"
                                )
                                map_hs_ok = False

                        # Validate burstSystem path
                        bsys = str(hs.get("burstSystem", ""))
                        if not bsys.startswith("/Game/EnvKit/FX/Diorama/Bursts/"):
                            errors.append(f"{hs_path.name}/{hid}: unexpected burstSystem {bsys!r}")
                            map_hs_ok = False
                        elif vfx_report_used is not None and lookup_supported_params(supported_map, bsys) is None:
                            errors.append(f"{hs_path.name}/{hid}: burstSystem '{bsys}' missing from {vfx_report_used}")
                            map_hs_ok = False

                        # Validate pulseLightIds (top-level & combo)
                        top_lights = hs.get("pulseLightIds", [])
                        if not isinstance(top_lights, list):
                            errors.append(f"{hs_path.name}/{hid}: pulseLightIds is not a list")
                            map_hs_ok = False
                        else:
                            for lid in top_lights:
                                if lid not in active_light_ids:
                                    invalid_pulse_lights += 1
                                    errors.append(
                                        f"{hs_path.name}/{hid}: invalid pulseLightId '{lid}' (active: {sorted(active_light_ids)})"
                                    )
                                    map_hs_ok = False
                                elif isinstance(loc, list) and len(loc) == 3:
                                    lt = active_lights_by_id[lid]
                                    dist2d = math.hypot(float(loc[0]) - float(lt["loc"][0]), float(loc[1]) - float(lt["loc"][1]))
                                    if dist2d > 180.01:
                                        warnings.append(
                                            f"{hs_path.name}/{hid}: pulseLightId '{lid}' dist2d={dist2d:.1f} > 180 UU"
                                        )

                        combo = hs.get("combo")
                        if not isinstance(combo, dict):
                            errors.append(f"{hs_path.name}/{hid}: combo is not an object")
                            map_hs_ok = False
                        else:
                            for ck in COMBO_FIELDS:
                                if ck not in combo:
                                    errors.append(f"{hs_path.name}/{hid}: combo missing '{ck}'")
                                    map_hs_ok = False
                            cbsys = str(combo.get("burstSystem", ""))
                            if not cbsys.startswith("/Game/EnvKit/FX/Diorama/Bursts/"):
                                errors.append(f"{hs_path.name}/{hid}: unexpected combo.burstSystem {cbsys!r}")
                                map_hs_ok = False
                            elif vfx_report_used is not None and lookup_supported_params(supported_map, cbsys) is None:
                                errors.append(f"{hs_path.name}/{hid}: combo.burstSystem '{cbsys}' missing from {vfx_report_used}")
                                map_hs_ok = False
                            for lid in combo.get("pulseLightIds", []):
                                if lid not in active_light_ids:
                                    invalid_pulse_lights += 1
                                    errors.append(
                                        f"{hs_path.name}/{hid}: invalid combo.pulseLightId '{lid}' (active: {sorted(active_light_ids)})"
                                    )
                                    map_hs_ok = False
                            ch = str(combo.get("chainHotspotId", ""))
                            if ch and (ch not in local_ids or ch == hid):
                                errors.append(f"{hs_path.name}/{hid}: invalid combo.chainHotspotId '{ch}'")
                                map_hs_ok = False
                            # Audio IDs
                            for label, aid in (
                                ("sfxBankId", str(hs.get("sfxBankId", ""))),
                                ("combo.sfxBankId", str(combo.get("sfxBankId", ""))),
                                ("combo.secondarySfxBankId", str(combo.get("secondarySfxBankId", ""))),
                            ):
                                if label == "combo.secondarySfxBankId" and not aid:
                                    continue
                                if aid not in valid_audio_ids:
                                    invalid_audio_ids += 1
                                    errors.append(f"{hs_path.name}/{hid}: invalid {label} '{aid}'")
                                    map_hs_ok = False

        # --- Check 2: <layoutKey>.concept.layout.json (28 maps, skip sarpedon) ---
        map_fx_count = 0
        map_merged_fx_count = 0
        map_min_fx_dist = None
        if not preserve and layout_key != "sarpedon":
            overlay_path = ENV_LAYOUTS_DIR / f"{layout_key}.concept.layout.json"
            base_path = ENV_LAYOUTS_DIR / f"{layout_key}.layout.json"
            if not overlay_path.is_file():
                errors.append(f"{slug}: missing {overlay_path.relative_to(REPO).as_posix()}")
            else:
                updated_layouts_checked += 1
                if has_crlf(overlay_path):
                    crlf_files.append(overlay_path.relative_to(REPO).as_posix())
                    errors.append(f"{overlay_path.name}: contains CRLF line endings")
                try:
                    overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
                except Exception as exc:
                    errors.append(f"{overlay_path.name}: JSON parse error: {exc}")
                    overlay = None

                if isinstance(overlay, dict):
                    map_merged_fx_count, _ = simulate_overlay_merge_checks(slug, layout_key, overlay, base_path, errors)
                    max_fx_per_board = max(max_fx_per_board, map_merged_fx_count)

                    add_list = overlay.get("fx", {}).get("add", [])
                    map_fx_count = len(add_list)
                    total_ambient_fx += map_fx_count

                    if map_fx_count != len(m["ambientVfx"]):
                        errors.append(
                            f"{overlay_path.name}: fx.add count {map_fx_count} != spec ambientVfx count {len(m['ambientVfx'])}"
                        )

                    local_min_fx_dist = math.inf
                    for fx in add_list:
                        fid = str(fx.get("id", ""))
                        sys_path = str(fx.get("system", ""))
                        if not sys_path.startswith("/Game/EnvKit/"):
                            errors.append(f"{overlay_path.name}/{fid}: system '{sys_path}' not under /Game/EnvKit/")
                        if "screenUV" in fx:
                            errors.append(f"{overlay_path.name}/{fid}: unexpected authoring field 'screenUV'")

                        loc = fx.get("loc")
                        if not (isinstance(loc, list) and len(loc) == 3 and all(is_finite_number(v) for v in loc)):
                            errors.append(f"{overlay_path.name}/{fid}: invalid loc {loc!r}")
                        else:
                            x, y = float(loc[0]), float(loc[1])
                            d_frame = dist_to_rect(x, y, fhx, fhy)
                            min_fx_dist = min(min_fx_dist, d_frame)
                            local_min_fx_dist = min(local_min_fx_dist, d_frame)
                            inside_pad22 = (abs(x) < fhx + FRAME_FX_MARGIN_UU) and (abs(y) < fhy + FRAME_FX_MARGIN_UU)
                            if d_frame < FRAME_FX_MARGIN_UU or inside_pad22:
                                emitters_inside_frame22 += 1
                                errors.append(
                                    f"{overlay_path.name}/{fid}: inside frameHalf+{FRAME_FX_MARGIN_UU:.0f} UU "
                                    f"(loc=({x},{y}), fhx={fhx:.1f}, fhy={fhy:.1f}, d={d_frame:.2f})"
                                )
                            if layout_key == "marmoreal":
                                if not (abs(x) > 469.67 or abs(y) > 312.67):
                                    errors.append(f"marmoreal.concept/{fid}: pivot inside S08EnvLayoutTests FrameHalf")
                                if fx.get("reducedMotion") != "off":
                                    errors.append(f"marmoreal.concept/{fid}: reducedMotion must be 'off' for S08EnvLayoutTests")
                                if fx.get("anchor"):
                                    errors.append(f"marmoreal.concept/{fid}: must have no anchor for S08EnvLayoutTests")

                        yaw = fx.get("yawDeg")
                        if not is_finite_number(yaw):
                            errors.append(f"{overlay_path.name}/{fid}: invalid yawDeg {yaw!r}")
                        scale = fx.get("scale")
                        if not is_finite_number(scale) or float(scale) <= 0.0 or float(scale) > MAX_FX_SCALE:
                            errors.append(f"{overlay_path.name}/{fid}: invalid scale {scale!r}")
                        warmup = fx.get("warmupS")
                        if not is_finite_number(warmup) or float(warmup) < 0.0 or float(warmup) > MAX_FX_WARMUP_S:
                            errors.append(f"{overlay_path.name}/{fid}: invalid warmupS {warmup!r}")
                        seed = fx.get("seed")
                        exp_seed = deterministic_seed(slug, fid)
                        if not (isinstance(seed, int) and not isinstance(seed, bool) and seed == exp_seed):
                            errors.append(f"{overlay_path.name}/{fid}: seed {seed!r} != expected CRC32 {exp_seed}")
                        rm = fx.get("reducedMotion")
                        if rm not in ("off", "freeze"):
                            errors.append(f"{overlay_path.name}/{fid}: invalid reducedMotion {rm!r}")

                        user_obj = fx.get("user")
                        supported = lookup_supported_params(supported_map, sys_path)
                        if vfx_report_used is not None and supported is None:
                            errors.append(f"{overlay_path.name}/{fid}: system '{sys_path}' missing from {vfx_report_used}")
                        if user_obj is not None:
                            if not isinstance(user_obj, dict) or len(user_obj) > MAX_FX_USER_PARAMS:
                                errors.append(f"{overlay_path.name}/{fid}: invalid user object")
                            else:
                                for uk, uv in user_obj.items():
                                    user_params_total += 1
                                    norm_uk = normalize_param_name(str(uk))
                                    if not USER_PARAM_RE.match(norm_uk):
                                        errors.append(f"{overlay_path.name}/{fid}: invalid user param name '{uk}'")
                                    if not param_type_accepts_value(None, uv):
                                        errors.append(f"{overlay_path.name}/{fid}: invalid user param '{uk}' value {uv!r}")
                                    if norm_uk == "Color" and isinstance(uv, list):
                                        if any(float(ch) > MAX_AMBIENT_COLOR_CHANNEL + 1e-6 for ch in uv[:3]):
                                            ambient_color_over_2 += 1
                                            errors.append(
                                                f"{overlay_path.name}/{fid}: ambient Color channel > {MAX_AMBIENT_COLOR_CHANNEL}: {uv}"
                                            )
                                    if supported is not None:
                                        if norm_uk not in supported or not param_type_accepts_value(supported[norm_uk], uv):
                                            user_missing += 1
                                            errors.append(
                                                f"{overlay_path.name}/{fid}: User.{norm_uk} not supported by {sys_path} "
                                                f"(exposed: {sorted(supported.keys())})"
                                            )

                    if local_min_fx_dist < math.inf:
                        map_min_fx_dist = round(local_min_fx_dist, 2)

        per_map.append(
            {
                "slug": slug,
                "layoutKey": layout_key,
                "profileId": pid,
                "preserveSceneFx": preserve,
                "hotspotsOk": map_hs_ok,
                "hotspotsCount": 4 if map_hs_ok else None,
                "minHotspotMarginOverRPlus8UU": round(map_min_hs_margin, 2) if map_min_hs_margin < math.inf else None,
                "activeLights": sorted(active_light_ids),
                "ambientFxCount": map_fx_count,
                "mergedFxCount": map_merged_fx_count,
                "minAmbientFxDistToFrameUU": map_min_fx_dist,
            }
        )

    if total_hotspots != 116:
        errors.append(f"Expected 116 total hotspots across 29 maps, got {total_hotspots}")
    if updated_layouts_checked != 28:
        errors.append(f"Expected 28 updated concept overlays, got {updated_layouts_checked}")
    if total_ambient_fx != int(specs["summary"]["totalAmbientEmitters"]):
        errors.append(
            f"Expected {specs['summary']['totalAmbientEmitters']} ambient FX across 28 maps, got {total_ambient_fx}"
        )

    # Summarize supported User.* params if VFX report was provided
    unique_sys_params: dict[str, dict[str, str | None]] = {}
    for k, v in sorted(supported_map.items()):
        if not k.startswith("/"):
            unique_sys_params[k] = v

    return {
        "schema": "unmatched.diorama-configs-audit/1",
        "ok": len(errors) == 0,
        "vfxReportUsed": vfx_report_used,
        "summary": {
            "totalMaps": len(specs["maps"]),
            "hotspotFilesChecked": len(actual_hs_files),
            "totalHotspots": total_hotspots,
            "hotspotFrameViolations": hotspot_frame_violations,
            "minHotspotMarginOverRPlus8UU": round(min_hs_margin, 2) if min_hs_margin < math.inf else None,
            "invalidPulseLightIds": invalid_pulse_lights,
            "invalidAudioBankIds": invalid_audio_ids,
            "conceptLayoutsChecked": updated_layouts_checked,
            "totalAmbientEmitters": total_ambient_fx,
            "emittersInsideFramePlus22": emitters_inside_frame22,
            "minAmbientFxDistToFrameUU": round(min_fx_dist, 2) if min_fx_dist < math.inf else None,
            "ambientColorChannelsOver2": ambient_color_over_2,
            "maxMergedFxPerBoard": max_fx_per_board,
            "userParamsChecked": user_params_total,
            "userMissing": user_missing,
            "crlfFiles": len(crlf_files),
            "sarpedonSceneUntouched": sarp_scene_ok,
            "sarpedonSceneStatus": sarp_scene_state,
            "sarpedonSceneSha256": sha256_file(REPO / sarp_scene_rel) if (REPO / sarp_scene_rel).is_file() else None,
            "sarpedonConceptUntouched": sarp_concept_ok,
            "sarpedonConceptStatus": sarp_concept_state,
            "sarpedonConceptSha256": sha256_file(REPO / sarp_concept_rel) if (REPO / sarp_concept_rel).is_file() else None,
            "errorsCount": len(errors),
            "warningsCount": len(warnings),
        },
        "systemSupportedUserParams": unique_sys_params,
        "errors": errors,
        "warnings": warnings,
        "perMap": per_map,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate & validate 29-map Unmatched diorama hotspots and concept layouts.")
    ap.add_argument("--apply", action="store_true", help="Write all 29 hotspot JSONs and update 28 concept layouts.")
    ap.add_argument("--check", action="store_true", help="Validate all 29 hotspot JSONs and 28 concept layouts.")
    ap.add_argument(
        "--vfx-report",
        type=Path,
        default=DEFAULT_VFX_REPORT,
        help="Optional diorama-vfx-report.json for filtering/checking exposed Niagara User.* parameters.",
    )
    ap.add_argument(
        "--no-vfx-report",
        action="store_true",
        help="Ignore diorama-vfx-report.json even if present on disk.",
    )
    ap.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_AUDIT_REPORT,
        help="Path to write diorama-configs-audit.json during --check.",
    )
    args = ap.parse_args(argv)

    if not args.apply and not args.check:
        ap.error("Specify at least one of --apply or --check")

    specs = json.loads(SPECS_PATH.read_text(encoding="utf-8"))
    vfx_report_path = None if args.no_vfx_report else args.vfx_report
    supported_map, vfx_report_used = load_vfx_supported_user_params(vfx_report_path)

    apply_summary: dict[str, Any] | None = None
    if args.apply:
        apply_summary = run_apply(specs, supported_map)
        print(
            f"APPLY OK: hotspots={apply_summary['hotspotsWritten']} "
            f"conceptLayouts={apply_summary['conceptLayoutsUpdated']} "
            f"preserved={apply_summary['preservedSkipped']} "
            f"ambientFx={apply_summary['ambientFxWritten']} "
            f"userKept={apply_summary['userParamsKept']} "
            f"userDropped={apply_summary['userParamsDropped']} "
            f"vfxReport={vfx_report_used or 'none'}"
        )
        if apply_summary["droppedBySystem"]:
            print(f"  Filtered unsupported User.* params: {apply_summary['droppedBySystem']}")

    if args.check:
        audit = run_check(specs, supported_map, vfx_report_used)
        if apply_summary is not None:
            audit["lastApply"] = apply_summary
        write_json_lf(args.report, audit)
        s = audit["summary"]
        status = "PASS" if audit["ok"] else "FAIL"
        print(
            f"CHECK {status}: maps={s['totalMaps']} hotspots={s['totalHotspots']} "
            f"hsViolations={s['hotspotFrameViolations']} minHsMargin={s['minHotspotMarginOverRPlus8UU']}UU "
            f"badLights={s['invalidPulseLightIds']} badAudio={s['invalidAudioBankIds']} "
            f"conceptLayouts={s['conceptLayoutsChecked']} ambientFx={s['totalAmbientEmitters']} "
            f"fxInFrame22={s['emittersInsideFramePlus22']} colorOver2={s['ambientColorChannelsOver2']} "
            f"maxFx={s['maxMergedFxPerBoard']} userMissing={s['userMissing']} "
            f"sarpedonUntouched=({s['sarpedonSceneUntouched']},{s['sarpedonConceptUntouched']}) "
            f"crlf={s['crlfFiles']} errors={s['errorsCount']}"
        )
        print(f"  Audit report -> {args.report.relative_to(REPO).as_posix() if args.report.is_relative_to(REPO) else args.report}")
        for err in audit["errors"]:
            print(f"  ERROR: {err}")
        for warn in audit["warnings"]:
            print(f"  WARN: {warn}")
        return 0 if audit["ok"] else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
