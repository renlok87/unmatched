"""Shared constants, asset path builders, and _common helpers for ENV-U10 themed ground tools."""
from __future__ import annotations

import sys
from pathlib import Path

try:  # inside UnrealEditor(-Cmd) only; --prep / --check run in plain Python
    import unreal as u  # type: ignore
except ImportError:  # pragma: no cover - plain Python
    u = None

HERE = Path(__file__).resolve().parents[1]
_TOOLS_DIR = Path(__file__).resolve().parents[3]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from _common import load_json, repo_root, sha256_file, write_json_atomic  # noqa: E402

REPO = repo_root(Path(__file__))
PARAMS_DEFAULT = REPO / "art/pipeline-candidates/ASSET-ENV-KIT-001/ground/ground-params.json"
STAGING_DEFAULT = REPO / "unreal/Unmatched/Saved/EnvKit/GroundSources"
LAYOUT_DIR = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
MAPS = {"marmoreal": "Marmoreal", "sarpedon": "Sarpedon"}
ROOT = "/Game/EnvKit/Ground"
SETS_ROOT = f"{ROOT}/Sets"
MATERIAL_NAME = "M_EnvGround"
MATERIAL_PATH = f"{ROOT}/{MATERIAL_NAME}"
FALL_MATERIAL_NAME = "M_EnvWaterfall"
FALL_MATERIAL_PATH = f"{ROOT}/{FALL_MATERIAL_NAME}"
SEA_MATERIAL_NAME = "M_EnvSea"
SEA_MATERIAL_PATH = f"{ROOT}/{SEA_MATERIAL_NAME}"
SEA_GRAPH_VERSION = "2"  # P5c: pack textures (Water Materials), surf, waves, sky lift
# P5 track B: the lane K meshes of a map (part -> (asset name, vertex colours)); folder /Game/EnvKit/Ground/<Map>
ENV_MESHES = {"sheet": ("SM_Env_S_Waterfall", "ignore"), "foam": ("SM_Env_S_WaterfallFoam", "ignore"),
              "lip": ("SM_Env_S_WaterfallLip", "replace"), "sea": ("SM_Env_S_SeaRing", "replace")}
MESH_SHA_TAG = "EnvGroundMeshSha256"
MESH_VC_TAG = "EnvGroundVertexColors"
MESH_BOUNDS_TOL_UU = 0.5
MESH_TRIS_TOL = 0.01
T2B_MI_PREFIX = "/Game/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_"
SHA_TAG = "EnvGroundSourceSha256"
GRAPH_TAG = "EnvGroundGraphVersion"
GRAPH_VERSION = "2"
FALL_GRAPH_VERSION = "3"  # P5b tune: FallCard.w = 1 flips v (graph 2); P5c: translucent + pack streaks (graph 3)
PREP_VERSION = "1"
KEYS = ("BC", "N", "ORMH")
LAYERS = 4
MANIFEST_SCHEMA = "unmatched.env-ground-sources/1"
# P4: the procedural water ripple normal (no CC0 water normal on ambientCG / Poly Haven; the ENV-U5 budget is used up)
RIPPLE_SET = "WaterRipple"
RIPPLE = {"version": "1", "size": 512, "seed": 4111, "lowCycles": 3.0, "highCycles": 12.0, "slopeP99": 0.55,
          "stretchY": 1.6}

# P5c track W: Water Materials (tharlevfx, CC BY 4.0 - docs/art-pipeline/CREDITS-fab.md)
PACK_ROOT = "/Game/WaterMaterials/Textures"
PACK_CONTENT_DIR = REPO / "unreal/Unmatched/Content/WaterMaterials/Textures"
PACK_TEXTURES = {  # material parameter -> (pack texture, sampler kind the pack uses)
    "SeaFoamTex": ("T_Ocean_Foam", "color"),
    "SeaNormalA": ("T_Water_Normal", "normal"),
    "SeaNormalB": ("T_Water_Normal_Large", "normal"),
    "FallStreakTex": ("T_Waterfall_Foam", "linear"),
}
SEA_PACK_PARAMS = ("SeaFoamTex", "SeaNormalA", "SeaNormalB")
PACK_FALLBACK_COLOR = "/Engine/EngineResources/DefaultTexture"


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(REPO).as_posix()
    except ValueError:
        return Path(path).as_posix()


def load_params(path: Path) -> dict:
    params = load_json(Path(path))
    if params.get("schema") != "unmatched.env-ground-params/1":
        raise SystemExit(f"{path}: not unmatched.env-ground-params/1")
    return params


def used_sets(params: dict, keys: list[str]) -> list[str]:
    out = []
    for key in keys:
        for lay in params["maps"][key]["layers"]:
            if lay["set"] not in out:
                out.append(lay["set"])
    return out


def texture_asset(set_id: str, key: str) -> str:
    return f"{SETS_ROOT}/T_Ground_{set_id}_{key}"


def splat_asset(key: str) -> str:
    return f"{ROOT}/T_EnvGround_{MAPS[key]}_Splat"


def aux_asset(key: str) -> str:
    return f"{ROOT}/T_EnvGround_{MAPS[key]}_Aux"


def ripple_asset() -> str:
    return texture_asset(RIPPLE_SET, "N")


def mi_asset(key: str) -> str:
    return f"{ROOT}/MI_EnvGround_{MAPS[key]}"


def fall_mi_asset(key: str) -> str:
    return f"{ROOT}/MI_EnvWaterfall_{MAPS[key]}"


def sea_mi_asset(key: str) -> str:
    return f"{ROOT}/MI_EnvSea_{MAPS[key]}"


def has_sea(params: dict, key: str) -> bool:
    return bool(params["maps"][key].get("sea"))


def mesh_asset(key: str, part: str) -> str:
    return f"{ROOT}/{MAPS[key]}/{ENV_MESHES[part][0]}"


def mesh_parts(params: dict, key: str) -> dict:
    """{part: lane K run (repo-relative)} of the meshes a map needs: sheet + foam (+ lip) for a fall with 'mesh', the
    sea ring for 'sea'."""
    parts = {}
    for f in (params["maps"][key].get("water") or {}).get("falls") or []:
        m = f.get("mesh")
        if m:
            parts.update(sheet=m["run"], foam=m["run"])
            if m.get("lip", True):
                parts["lip"] = m["run"]
    sea = params["maps"][key].get("sea")
    if sea:
        parts["sea"] = sea["run"]
    return parts


def has_falls(params: dict, key: str) -> bool:
    return bool((params["maps"][key].get("water") or {}).get("falls"))


def srgb8_to_linear(c) -> tuple:
    """sRGB bytes (0..255) -> linear floats (the water colour of ground-params 'water.colorSrgb')."""
    out = []
    for v in c:
        x = float(v) / 255.0
        out.append(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def split(path: str) -> tuple[str, str]:
    folder, leaf = path.rsplit("/", 1)
    return folder, leaf


def pack_asset(param: str) -> str:
    name = PACK_TEXTURES[param][0]
    return f"{PACK_ROOT}/{name}"


def pack_plan() -> dict:
    """Plain Python: which pack textures are in the worktree Content (the UE stage loads them; missing = fallback)."""
    out = {}
    for param, (name, kind) in PACK_TEXTURES.items():
        f = PACK_CONTENT_DIR / f"{name}.uasset"
        out[param] = {"asset": pack_asset(param), "sampler": kind, "present": f.is_file()}
    return out


def planned_assets(params: dict) -> set:
    """Every asset this tool may own under /Game/EnvKit/Ground (the 'foreign' listing of the report)."""
    planned = {MATERIAL_PATH, FALL_MATERIAL_PATH, ripple_asset()}
    planned |= {mi_asset(k) for k in MAPS} | {splat_asset(k) for k in MAPS} | {aux_asset(k) for k in MAPS}
    planned |= {fall_mi_asset(k) for k in MAPS}
    planned |= {SEA_MATERIAL_PATH} | {sea_mi_asset(k) for k in MAPS}
    planned |= {mesh_asset(k, part) for k in MAPS for part in ENV_MESHES}
    planned |= {texture_asset(s, k) for s in params["sets"] for k in KEYS}
    return planned


__all__ = [
    "u",
    "HERE",
    "REPO",
    "load_json",
    "sha256_file",
    "write_json_atomic",
    "PARAMS_DEFAULT",
    "STAGING_DEFAULT",
    "LAYOUT_DIR",
    "MAPS",
    "ROOT",
    "SETS_ROOT",
    "MATERIAL_NAME",
    "MATERIAL_PATH",
    "FALL_MATERIAL_NAME",
    "FALL_MATERIAL_PATH",
    "SEA_MATERIAL_NAME",
    "SEA_MATERIAL_PATH",
    "SEA_GRAPH_VERSION",
    "ENV_MESHES",
    "MESH_SHA_TAG",
    "MESH_VC_TAG",
    "MESH_BOUNDS_TOL_UU",
    "MESH_TRIS_TOL",
    "T2B_MI_PREFIX",
    "SHA_TAG",
    "GRAPH_TAG",
    "GRAPH_VERSION",
    "FALL_GRAPH_VERSION",
    "PREP_VERSION",
    "KEYS",
    "LAYERS",
    "MANIFEST_SCHEMA",
    "RIPPLE_SET",
    "RIPPLE",
    "PACK_ROOT",
    "PACK_CONTENT_DIR",
    "PACK_TEXTURES",
    "SEA_PACK_PARAMS",
    "PACK_FALLBACK_COLOR",
    "rel",
    "load_params",
    "used_sets",
    "texture_asset",
    "splat_asset",
    "aux_asset",
    "ripple_asset",
    "mi_asset",
    "fall_mi_asset",
    "sea_mi_asset",
    "has_sea",
    "mesh_asset",
    "mesh_parts",
    "has_falls",
    "srgb8_to_linear",
    "split",
    "pack_asset",
    "pack_plan",
    "planned_assets",
]
