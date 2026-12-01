"""ENV-MAPS P2 track GROUND (ENV-U10): the themed ground of the original-map boards in UE (/Game/EnvKit/Ground, out of git).

Three stages, thin CLI facade over tools/art/env_kit/ground_lib/:
  --prep   (plain Python: numpy + PIL) CC0 sets + procedural water ripple -> 2K staging PNGs + manifest
  --check  (plain Python) verify staging, splat / aux PNGs, layouts, waterfall / sea meshes, pack plan
  (UE)     UnrealEditor-Cmd -run=pythonscript: import textures, M_EnvGround / M_EnvWaterfall / M_EnvSea, MIs, meshes

Run (repository root; the editor must be CLOSED; never inside a GPU-measurement window):
  python -B tools/art/env_kit/ground_splat.py --write-layouts
  python -B tools/art/env_kit/ue_import_env_ground.py --prep
  python -B tools/art/env_kit/ue_import_env_ground.py --check
  UnrealEditor-Cmd.exe <repo>/unreal/Unmatched/Unmatched.uproject -run=pythonscript
      -script="<repo>/tools/art/env_kit/ue_import_env_ground.py" -unattended -nosplash -nullrhi
Options: --maps marmoreal,sarpedon  --params <json>  --staging <dir>  --report <json>  --force
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from ground_lib import (  # noqa: E402, F401
    ENV_MESHES,
    FALL_BLENDS,
    FALL_CORE_INPUTS,
    FALL_GRAPH_VERSION,
    FALL_MATERIAL_NAME,
    FALL_MATERIAL_PATH,
    FALL_SCALAR_DEFAULTS,
    FALL_VECTOR_DEFAULTS,
    GRAPH_TAG,
    GRAPH_VERSION,
    HERE,
    HLSL_ALBEDO,
    HLSL_AO,
    HLSL_BOARD_XY,
    HLSL_EMISSIVE,
    HLSL_FALL_ALBEDO,
    HLSL_FALL_CORE,
    HLSL_FALL_EMISSIVE,
    HLSL_FALL_NORMAL,
    HLSL_FALL_OPACITY,
    HLSL_FALL_OPACITY_MASK,
    HLSL_FALL_RIPPLE_UV,
    HLSL_FALL_ROUGH,
    HLSL_FALL_SPECULAR,
    HLSL_FALL_STREAK_UV1,
    HLSL_FALL_STREAK_UV2,
    HLSL_METAL,
    HLSL_NORMAL,
    HLSL_RIPPLE_UV1,
    HLSL_RIPPLE_UV2,
    HLSL_ROUGH,
    HLSL_SEA_ALBEDO,
    HLSL_SEA_CORE,
    HLSL_SEA_EMISSIVE,
    HLSL_SEA_NORMAL,
    HLSL_SEA_ROUGH,
    HLSL_SEA_SPECULAR,
    HLSL_SEA_UV_FA,
    HLSL_SEA_UV_FB,
    HLSL_SEA_UV_NA,
    HLSL_SEA_UV_NB,
    HLSL_SPECULAR,
    HLSL_SPLAT_UV,
    HLSL_WATER,
    HLSL_WEIGHTS,
    KEYS,
    LAYERS,
    LAYOUT_DIR,
    MANIFEST_SCHEMA,
    MAPS,
    MATERIAL_NAME,
    MATERIAL_PATH,
    MESH_BOUNDS_TOL_UU,
    MESH_SHA_TAG,
    MESH_TRIS_TOL,
    MESH_VC_TAG,
    PACK_CONTENT_DIR,
    PACK_FALLBACK_COLOR,
    PACK_ROOT,
    PACK_TEXTURES,
    PARAMS_DEFAULT,
    PREP_VERSION,
    REPO,
    RIPPLE,
    RIPPLE_SET,
    ROOT,
    SCALAR_DEFAULTS,
    SEA_CORE_INPUTS,
    SEA_GRAPH_VERSION,
    SEA_MATERIAL_NAME,
    SEA_MATERIAL_PATH,
    SEA_PACK_PARAMS,
    SEA_SCALAR_DEFAULTS,
    SEA_UV_NODES,
    SEA_VECTOR_DEFAULTS,
    SETS_ROOT,
    SHA_TAG,
    STAGING_DEFAULT,
    T2B_MI_PREFIX,
    VECTOR_DEFAULTS,
    _Graph,
    _begin_material,
    _blend_override,
    _finish_material,
    _np_hash12,
    _np_sstep,
    _np_value_noise,
    _outputs_fresh,
    _set_blend_override,
    _setp,
    _staged,
    _sub,
    _translucent_lit,
    _water,
    aux_asset,
    build_material,
    build_ripple,
    build_sea_material as _build_sea_material,
    build_set,
    build_waterfall_material,
    compare_mesh,
    describe_texture,
    ensure_decor_mesh,
    ensure_instance,
    fall_mi_asset,
    fall_mi_want,
    has_falls,
    has_sea,
    import_env_meshes,
    import_static_mesh,
    import_texture,
    load_pack,
    load_params,
    measure_mesh,
    mesh_asset,
    mesh_parts,
    mi_asset,
    mi_want,
    pack_asset,
    pack_plan,
    plan,
    plan_meshes,
    planned_assets,
    prep,
    raw_inputs,
    rel,
    ripple_asset,
    rot90_dx_normal,
    run_import,
    sampler_type_for,
    sea_cpu,
    sea_graph1_cpu,
    sea_mi_asset,
    sea_mi_want,
    settings_match,
    sha256_file,
    sm_api,
    splat_asset,
    split,
    srgb8_to_linear,
    texture_asset,
    texture_settings,
    u,
    used_sets,
    water_ripple_normal,
)


def build_sea_material(pack_tex: dict, force: bool) -> dict:
    """Build M_EnvSea (graph 2, BLEND_OPAQUE, lit, one-sided) via ground_lib.ue_materials."""
    return _build_sea_material(pack_tex, force)


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--maps", default=",".join(MAPS))
    ap.add_argument("--params", default=str(PARAMS_DEFAULT))
    ap.add_argument("--staging", default=str(STAGING_DEFAULT))
    ap.add_argument("--report", default=None)
    ap.add_argument("--prep", action="store_true", help="plain Python: build the staging PNGs from the CC0 sets")
    ap.add_argument("--check", action="store_true", help="plain Python: verify staging, splats and layouts")
    ap.add_argument("--force", action="store_true", help="rebuild the staging (--prep) / re-import everything (UE)")
    args = ap.parse_args(argv)
    started = time.time()
    keys = [k.strip() for k in args.maps.split(",") if k.strip()]
    unknown = [k for k in keys if k not in MAPS]
    if unknown:
        print(f"unknown map key(s) {unknown}; known: {sorted(MAPS)}")
        return 2
    params_path = Path(args.params).resolve()
    params = load_params(params_path)
    staging = Path(args.staging)
    mode = "prep" if args.prep else ("check" if (args.check or u is None) else "import")
    report = {"schema": "unmatched.env-ground-ue-import/1", "tool": "tools/art/env_kit/ue_import_env_ground.py",
              "mode": mode, "params": rel(params_path), "staging": staging.as_posix(), "contentRoot": ROOT,
              "material": MATERIAL_PATH, "graphVersion": GRAPH_VERSION, "waterfallMaterial": FALL_MATERIAL_PATH,
              "waterfallGraphVersion": FALL_GRAPH_VERSION, "seaMaterial": SEA_MATERIAL_PATH,
              "seaGraphVersion": SEA_GRAPH_VERSION, "packRoot": PACK_ROOT, "maps": keys}
    ok = True
    if mode == "prep":
        if u is not None:
            print("--prep needs plain Python (numpy / PIL), not the editor")
            return 2
        manifest, ok = prep(params, keys, staging, args.force)
        report["sets"] = {k: {"action": v.get("action"), "error": v.get("error")} for k, v in manifest["sets"].items()}
    pl = plan(params, keys, staging, params_path)
    report["plan"] = pl
    ok = ok and pl["ok"]
    if mode == "import":
        imported, import_ok = run_import(pl, params, keys, args.force)
        report["ue"] = imported
        report["engine"] = str(u.SystemLibrary.get_engine_version())
        ok = ok and import_ok
    report["ok"] = ok
    report["seconds"] = round(time.time() - started, 1)
    text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
    if args.report:
        report_path = Path(args.report)
    elif u is not None:
        report_path = Path(u.Paths.project_saved_dir()) / "EnvKit" / "ue-ground-import-report.json"
    else:
        report_path = None
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_bytes((text + "\n").encode("utf-8"))
    bad = [f"{s}/{k}: {t.get('error')}" for s, it in pl["sets"].items() for k, t in it["textures"].items() if not t["ok"]]
    bad += [f"{k}: {m.get('error')}" for k, m in pl["maps"].items() if not m["ok"]]
    bad += list(pl.get("errors") or [])
    for param, it in (pl.get("pack") or {}).items():
        if not it["present"]:
            print(f"  WARN  pack texture {it['asset']} ({param}) missing: the procedural fallback is used")
    for b in bad:
        print("  ERROR " + b)
    print("ENVGROUND-IMPORT-REPORT " + json.dumps(report, ensure_ascii=False, default=str))
    print(f"ENVGROUND-IMPORT-RESULT {'ok' if ok else 'failed'} mode={mode} maps={','.join(keys)} "
          f"sets={len(pl['sets'])} textures={sum(len(i['textures']) for i in pl['sets'].values())}")
    return 0 if ok else 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("ENVGROUND import failed - see ENVGROUND-IMPORT-REPORT")
