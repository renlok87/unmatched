"""Universal 29-Map ConceptPaste UE 5.9 Importer, EnvLayout Overlay Writer & Profile Updater.

Imports baked Universal ConceptPaste assets (produced by build_universal_concept_paste.py) into UE 5.9,
writes clean EnvLayouts/<mapKey>.concept.layout.json overlays, and updates S08ArtBoardProfiles.json
while enforcing 100% of S08ConceptPaste.cpp, S08ConceptPasteAnim.cpp, S08EnvLayout.cpp, and
S08BoardArtTests.cpp contracts.

Asset targets per map (<Name> = mapImage.name, e.g. SherwoodForest):
  /Game/EnvMaps/<Name>/ConceptPaste/T_<Name>_ConceptPlateA   4096x2048 RGBA sRGB, TC_Default, TA_Clamp
  /Game/EnvMaps/<Name>/ConceptPaste/T_<Name>_ConceptPlateB   2048x1024 RGBA sRGB, TC_Default, TA_Clamp
  /Game/EnvMaps/<Name>/ConceptPaste/T_<Name>_ConceptAnim     2048x1024 RGBA Linear, TC_Masks, TA_Clamp
  /Game/EnvMaps/<Name>/ConceptPaste/SM_<Name>_ConceptSheet   Shared relief sheet FBX (Std/Compact/LG),
                                                             Nanite OFF, NoCollision, MI_ConceptPaste_Anim

Modes:
  Plain Python offline verification (never launches UE5, never edits configs):
    python -B tools/art/concept_paste/import_universal_concept_paste_ue5.py --check [--slugs sherwood-forest]

  Write EnvLayouts/<mapKey>.concept.layout.json & update S08ArtBoardProfiles.json (only when authorized!):
    python -B tools/art/concept_paste/import_universal_concept_paste_ue5.py --write-configs [--slugs ...]

  Headless UE 5.9 commandlet import (ONLY when holding exclusive UE5 lock, editor CLOSED!):
    UnrealEditor-Cmd.exe unreal/Unmatched/Unmatched.uproject -run=pythonscript
      -script="tools/art/concept_paste/import_universal_concept_paste_ue5.py --all-ready --write-configs"
      -unattended -nosplash -nullrhi
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

try:
    import unreal as u  # type: ignore
except ImportError:
    u = None
if u is not None and not hasattr(u, "EditorAssetLibrary"):
    u = None

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PROFILES_PATH = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
ENV_LAYOUTS_DIR = REPO / "unreal" / "Unmatched" / "Config" / "ArtBoards" / "EnvLayouts"
DEFAULT_OUT_ROOT = REPO / "art" / "mapkit-library" / "concept-paste-29"

ENVMAPS_ROOT = "/Game/EnvMaps/"
NEVER_COOK_ROOT = "/Game/EnvMaps/Data/"
MATERIAL_PATH = "/Game/EnvMaps/ConceptPaste/M_ConceptPaste"
ANIM_MI_PATH = "/Game/EnvMaps/ConceptPaste/MI_ConceptPaste_Anim"
SHA_TAG = "EnvMapsConceptSha256"

# Protected anchor profiles (NEVER overwritten by the universal 27-map pipeline)
ANCHOR_PROFILES = {"marmoreal-original", "sarpedon-original"}

# Curated live Niagara FX profiles for ALL 27 non-anchor ConceptPaste maps (ZERO maps with empty fx.add!)
# Every system path is verified cooked under /Game/EnvKit/FX/ and placed strictly outside the 3D frame.
FX_FLAME = "/Game/EnvKit/FX/NS_Env_LanternFlame"
FX_SMOKE_SOHO = "/Game/EnvKit/FX/Soho/NS_Env_SohoChimneySmoke"
FX_SPRAY = "/Game/EnvKit/FX/NS_Env_FallsSpray"
FX_EMBERS = "/Game/EnvKit/FX/NS_Env_FireEmbers"
FX_FIRE_SMOKE = "/Game/EnvKit/FX/NS_Env_FireSmoke"
FX_PETALS = "/Game/EnvKit/FX/NS_Env_CherryPetals"
FX_MOTES = "/Game/EnvKit/FX/NS_Env_FirefliesDot"

MAP_FX_THEMES: dict[str, dict] = {
    "soho": {"smoke": True, "spraySouth": True, "motes": [3.4, 2.2, 0.7], "moteRate": 1.8},
    "venice": {"spraySouth": True, "motes": [3.8, 2.5, 0.75], "moteRate": 2.4},
    "baskerville-manor": {"smoke": True, "motes": [2.2, 2.65, 1.35], "moteRate": 2.2},
    "sherwood-forest": {"embers": True, "motes": [3.55, 2.25, 0.35], "moteRate": 3.0},
    "azuchi-castle": {"sakura": True, "motes": [3.6, 2.1, 0.5], "moteRate": 2.2},
    "globe-theatre": {"embers": True, "motes": [3.6, 2.7, 1.3], "moteRate": 2.4},
    "yukon": {"snow": True, "fireSmoke": True, "spraySouth": True},
    "yukon-1900": {"snow": True, "smoke": True, "spraySouth": True},
    "heorot": {"embers": True, "fireSmoke": True, "motes": [3.9, 1.9, 0.45], "moteRate": 2.2},
    "hanging-gardens": {"sprayFlanks": True, "motes": [3.4, 2.4, 0.55], "moteRate": 2.8},
    "king-solomons-mine": {"embers": True, "motes": [4.2, 2.9, 0.55], "moteRate": 2.6},
    "raptor-paddock": {"sprayFlanks": True, "motes": [2.4, 3.2, 1.1], "moteRate": 2.4},
    "t-rex-paddock": {"spraySouth": True, "motes": [2.6, 3.1, 1.0], "moteRate": 2.2},
    "hells-kitchen": {"smoke": True, "motes": [3.6, 1.6, 0.6], "moteRate": 2.0},
    "helicarrier": {"sprayFlanks": True, "motes": [1.4, 2.8, 4.2], "moteRate": 2.2},
    "navy-pier": {"spraySouth": True, "motes": [3.6, 2.6, 1.1], "moteRate": 2.4},
    "sanctum-sanctorum": {"motes": [4.0, 2.7, 0.65], "moteRate": 3.2, "embers": True},
    "the-raft": {"spraySouth": True, "sprayFlanks": True, "motes": [1.5, 2.4, 3.8], "moteRate": 2.0},
    "kaer-morhen": {"snow": True, "embers": True, "motes": [3.2, 2.3, 1.1], "moteRate": 1.8},
    "fayrlund-forest": {"embers": True, "motes": [1.8, 3.4, 2.1], "moteRate": 3.0},
    "streets-of-novigrad": {"smoke": True, "spraySouth": True, "embers": True},
    "naglfar": {"snow": True, "spraySouth": True, "motes": [1.4, 3.0, 3.9], "moteRate": 2.2},
    "sunnydale-high": {"motes": [2.6, 2.8, 3.4], "moteRate": 2.4, "sprayFlanks": True},
    "the-bronze": {"motes": [3.6, 1.5, 3.8], "moteRate": 3.0, "smoke": True},
    "santas-workshop": {"snow": True, "embers": True, "motes": [4.0, 3.0, 1.1], "moteRate": 2.4},
    "mcminnville-or": {"motes": [1.2, 4.2, 2.8], "moteRate": 3.2, "sprayFlanks": True},
    "point-pleasant": {"spraySouth": True, "motes": [4.0, 1.2, 0.9], "moteRate": 2.6},
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel_repo(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def write_json_lf(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def _is_valid_asset_path(path: str) -> bool:
    return (
        isinstance(path, str)
        and path.startswith(ENVMAPS_ROOT)
        and not path.startswith(NEVER_COOK_ROOT)
        and " " not in path
        and "." not in path
        and len(path) > len(ENVMAPS_ROOT)
    )


def _is_hex_color(text: str) -> bool:
    return isinstance(text, str) and bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", text))


def validate_concept_paste_block(block: dict, profile_points: int, board_id: str) -> list[str]:
    """Mirror S08ConceptPaste.cpp + S08ConceptPasteAnim.cpp + S08BoardArtTests.cpp parser checks."""
    errs: list[str] = []
    if block.get("default") not in ("on", "off"):
        errs.append(f"{board_id}: default must be on|off")
    if block.get("mode", "paste") != "paste":
        errs.append(f"{board_id}: mode must be paste")
    for key in ("material", "sheetMesh", "plateA", "plateB"):
        val = block.get(key)
        if not val or not _is_valid_asset_path(val):
            errs.append(f"{board_id}: invalid cooked asset path {key}={val!r}")
    lights = block.get("lights", [])
    if len(lights) + profile_points > 6:
        errs.append(f"{board_id}: CombinedPointBudget exceeded ({len(lights)} + {profile_points} > 6)")
    if lights and "layoutLights" not in block.get("hide", []):
        errs.append(f"{board_id}: lights present without hide 'layoutLights'")
    light_ids = set()
    for i, lt in enumerate(lights):
        lid = lt.get("id", "")
        if not lid or lid in light_ids:
            errs.append(f"{board_id}: lights[{i}] duplicate/missing id")
        light_ids.add(lid)
        if not _is_hex_color(lt.get("colorSrgb", "")):
            errs.append(f"{board_id}: lights[{i}] bad colorSrgb")
        loc = lt.get("loc", [])
        if len(loc) != 3 or any(abs(float(c)) > 5000.0 for c in loc):
            errs.append(f"{board_id}: lights[{i}] bad loc")
        if not (0.0 <= float(lt.get("intensityCd", -1)) <= 10000.0):
            errs.append(f"{board_id}: lights[{i}] bad intensityCd")
        if not (1.0 <= float(lt.get("radius", -1)) <= 5000.0):
            errs.append(f"{board_id}: lights[{i}] bad radius")
        fl = lt.get("flicker")
        if fl is not None:
            if not (0.0 <= float(fl.get("amp", -1)) <= 0.5 and 0.0 <= float(fl.get("hz", -1)) <= 20.0):
                errs.append(f"{board_id}: lights[{i}] bad flicker")
    grade = block.get("grade", {})
    if not (0.1 <= float(grade.get("gainLinear", -1)) <= 4.0):
        errs.append(f"{board_id}: gainLinear out of [0.1, 4.0]")
    if not (0.0 <= float(grade.get("devignette", -1)) <= 1.0):
        errs.append(f"{board_id}: devignette out of [0, 1]")
    anim = block.get("anim")
    if anim is not None:
        if not _is_valid_asset_path(anim.get("mask", "")):
            errs.append(f"{board_id}: bad anim.mask {anim.get('mask')!r}")
        slots = anim.get("lanterns", [])
        if len(slots) > 8:
            errs.append(f"{board_id}: anim.lanterns count {len(slots)} > 8")
        for i, sl in enumerate(slots):
            if ("light" in sl) == ("flicker" in sl):
                errs.append(f"{board_id}: anim.lanterns[{i}] needs exactly one of light|flicker")
            if "light" in sl and sl["light"] not in light_ids:
                errs.append(f"{board_id}: anim.lanterns[{i}] unknown light {sl['light']!r}")
            if not (4.0 <= float(sl.get("radiusPx", 0)) <= 320.0):
                errs.append(f"{board_id}: anim.lanterns[{i}] radiusPx out of [4, 320]")
        wind = anim.get("wind")
        if wind is not None:
            if float(wind.get("ampPx", 0)) * (1.0 + float(wind.get("gustAmp", 0))) > 4.0 + 1e-4:
                errs.append(f"{board_id}: anim.wind exceeds 4 C0 px limit")
        mist = anim.get("mist")
        if mist is not None:
            pan = mist.get("panPxPerS", [0, 0])
            if not (0.0 <= float(mist.get("opacity", -1)) <= 0.4):
                errs.append(f"{board_id}: anim.mist opacity out of [0, 0.4]")
            if math.hypot(float(pan[0]), float(pan[1])) > 30.0:
                errs.append(f"{board_id}: anim.mist pan > 30")
            if not (32.0 <= float(mist.get("noisePx", 0)) <= 1024.0):
                errs.append(f"{board_id}: anim.mist noisePx out of [32, 1024]")
            if not _is_hex_color(mist.get("colorSrgb", "")):
                errs.append(f"{board_id}: anim.mist bad colorSrgb")
    wmask = block.get("waterMask")
    if wmask is not None and not _is_valid_asset_path(wmask):
        errs.append(f"{board_id}: bad waterMask {wmask!r}")
    flow = block.get("flow")
    if flow is not None:
        regs = flow.get("regions", [])
        if len(regs) > 2:
            errs.append(f"{board_id}: flow.regions count {len(regs)} > 2")
        for i, rg in enumerate(regs):
            rect = rg.get("rectPx", [])
            vel = rg.get("velocityPx", [])
            if len(rect) != 4 or float(rect[2]) <= 0 or float(rect[3]) <= 0:
                errs.append(f"{board_id}: flow.regions[{i}] bad rectPx")
            if len(vel) != 2 or abs(float(vel[0])) > 200.0 or abs(float(vel[1])) > 200.0:
                errs.append(f"{board_id}: flow.regions[{i}] bad velocityPx")
            if not (0.0 <= float(rg.get("ampPx", -1)) <= 6.0):
                errs.append(f"{board_id}: flow.regions[{i}] bad ampPx")
    return errs


def build_concept_overlay(
    slug: str,
    map_key: str,
    size_class: str,
    base_layout_path: Path,
    lights: list[dict] | None = None,
) -> tuple[dict, list[str]]:
    """Build clean EnvLayouts/<mapKey>.concept.layout.json removing conflicting base props/fx and adding
    curated, frame-safe live Niagara FX for every map."""
    errs: list[str] = []
    if not base_layout_path.is_file():
        return {}, [f"base layout missing: {base_layout_path}"]
    base = json.loads(base_layout_path.read_text(encoding="utf-8"))
    if base.get("map") != map_key:
        errs.append(f"{base_layout_path.name}: base map {base.get('map')!r} != {map_key!r}")
    board_id = base.get("boardId", "")
    base_prop_ids = [p["id"] for p in base.get("props", []) if isinstance(p, dict) and p.get("id")]
    base_fx_ids = [f["id"] for f in base.get("fx", []) if isinstance(f, dict) and f.get("id")]

    scale_x = 1.22 if size_class == "lg" else 1.0
    scale_y = 1.24 if size_class == "lg" else (0.87 if size_class == "compact" else 1.0)
    seed_base = int(hashlib.md5(slug.encode("utf-8")).hexdigest()[:8], 16) % 1900000000
    theme = MAP_FX_THEMES.get(slug, {"motes": [3.2, 2.4, 1.0], "moteRate": 2.2})
    fx_add: list[dict] = []

    # 1. Atmospheric fireflies / motes / magic / club / alien sparkles on west & east flanks
    if "motes" in theme:
        for idx, (side, sx, sy) in enumerate((("w", -585.0 * scale_x, 120.0 * scale_y), ("e", 585.0 * scale_x, 120.0 * scale_y))):
            fx_add.append(
                {
                    "id": f"cp-motes-{side}",
                    "system": FX_MOTES,
                    "loc": [round(sx, 1), round(sy, 1), 42.0],
                    "yawDeg": 0.0,
                    "scale": 1.0,
                    "seed": int(seed_base + 17 + idx * 73),
                    "warmupS": 3.5,
                    "reducedMotion": "off",
                    "user": {
                        "SpawnRate": float(theme.get("moteRate", 2.2)),
                        "Lifetime Min": 4.0,
                        "Lifetime Max": 6.0,
                        "Sphere Radius": 28.0,
                        "Uniform Sprite Size Min": 3.2,
                        "Uniform Sprite Size Max": 4.4,
                        "Noise Strength": 5.5,
                        "Color": list(theme["motes"]),
                    },
                }
            )

    # 2. Falling snow or sakura petals across outer flanks (tinted NS_Env_CherryPetals)
    if theme.get("snow") or theme.get("sakura"):
        is_snow = bool(theme.get("snow"))
        color = [14.0, 16.5, 22.0] if is_snow else [24.0, 9.0, 40.0]
        size_min = [3.6, 3.6] if is_snow else [5.0, 5.0]
        size_max = [5.4, 5.4] if is_snow else [7.0, 7.0]
        rate = 5.5 if is_snow else 4.0
        for idx, (side, sx, gx) in enumerate((("w", -575.0 * scale_x, -2.0), ("e", 575.0 * scale_x, 2.0))):
            fx_add.append(
                {
                    "id": f"cp-{'snow' if is_snow else 'sakura'}-{side}",
                    "system": FX_PETALS,
                    "loc": [round(sx, 1), -45.0 * scale_y, 235.0],
                    "yawDeg": 0.0,
                    "scale": 1.0,
                    "seed": int(seed_base + 301 + idx * 97),
                    "warmupS": 5.5,
                    "reducedMotion": "off",
                    "user": {
                        "SpawnRate": rate,
                        "Lifetime Min": 6.0,
                        "Lifetime Max": 9.0,
                        "Drag": 1.0,
                        "Minimum_Noise Strength": 4.0,
                        "Maximum_Noise Strength": 8.0,
                        "Sphere Radius": 55.0,
                        "Sprite Size Min": size_min,
                        "Sprite Size Max": size_max,
                        "Color": color,
                        "Gravity": [gx, 0.0, -16.0],
                    },
                }
            )

    # 3. Warm hearth / torch / campfire embers anchored outside north edge (or first warm light)
    if theme.get("embers"):
        em_loc = [0.0, round(-445.0 * scale_y, 1), 58.0]
        if lights:
            lt0 = lights[0].get("loc") or em_loc
            em_loc = [round(float(lt0[0]), 1), round(float(lt0[1]), 1), round(max(42.0, float(lt0[2]) - 12.0), 1)]
        fx_add.append(
            {
                "id": "cp-embers-key",
                "system": FX_EMBERS,
                "loc": em_loc,
                "yawDeg": 0.0,
                "scale": 0.36,
                "seed": int(seed_base + 503),
                "warmupS": 2.0,
                "reducedMotion": "off",
                "user": {"SpawnRate": 7.5, "Lifetime Min": 0.45, "Lifetime Max": 0.90},
            }
        )

    # 4. Atmospheric chimney / industrial / steam smoke on north flank
    if theme.get("smoke") or theme.get("fireSmoke"):
        sys_path = FX_SMOKE_SOHO if theme.get("smoke") else FX_FIRE_SMOKE
        fx_add.append(
            {
                "id": "cp-smoke-north",
                "system": sys_path,
                "loc": [round(240.0 * scale_x, 1), round(-485.0 * scale_y, 1), 165.0],
                "yawDeg": 0.0,
                "scale": 0.85,
                "seed": int(seed_base + 709),
                "warmupS": 3.5,
                "reducedMotion": "off",
            }
        )

    # 5. River / canal / harbor / jungle mist spray outside south or flank margins
    if theme.get("spraySouth"):
        fx_add.append(
            {
                "id": "cp-spray-south",
                "system": FX_SPRAY,
                "loc": [0.0, round(415.0 * scale_y, 1), 8.0],
                "yawDeg": 0.0,
                "scale": 0.36,
                "seed": int(seed_base + 907),
                "warmupS": 2.5,
                "reducedMotion": "off",
            }
        )
    if theme.get("sprayFlanks"):
        for idx, (side, sx) in enumerate((("w", -600.0 * scale_x), ("e", 600.0 * scale_x))):
            fx_add.append(
                {
                    "id": f"cp-spray-{side}",
                    "system": FX_SPRAY,
                    "loc": [round(sx, 1), round(-110.0 * scale_y, 1), 18.0],
                    "yawDeg": 0.0,
                    "scale": 0.30,
                    "seed": int(seed_base + 1103 + idx * 59),
                    "warmupS": 2.5,
                    "reducedMotion": "off",
                }
            )

    overlay = {
        "schema": "unmatched.env-layout-overlay/1",
        "map": map_key,
        "variant": "concept",
        "boardId": board_id,
        "props": {"remove": base_prop_ids, "add": []},
        "fx": {"remove": base_fx_ids, "add": fx_add},
        "notes": f"C0-locked ConceptPaste diorama surround for {slug}: removes conflicting base props ({len(base_prop_ids)}) "
        f"and base fx ({len(base_fx_ids)}), adding {len(fx_add)} live frame-safe Niagara FX.",
    }
    return overlay, errs


def build_plan(out_root: Path, slugs: list[str] | None, all_ready: bool) -> dict:
    """Verify every sheet FBX, baked texture PNG, conceptPaste block, and layout overlay offline."""
    plan = {"ok": True, "errors": [], "sheets": {}, "maps": {}}

    sheets_rep_path = out_root / "reports" / "sheets-build-report.json"
    sheets_by_class: dict[str, dict] = {}
    if not sheets_rep_path.is_file():
        plan["ok"] = False
        plan["errors"].append(f"missing {rel_repo(sheets_rep_path)} (run build_universal_concept_paste.py sheets)")
    else:
        srep = json.loads(sheets_rep_path.read_text(encoding="utf-8"))
        for e in srep.get("exports", []):
            fbx = REPO / e["fbx"]
            got = sha256_file(fbx) if fbx.is_file() else None
            verified = got == e["sha256"] and all(e.get("checks", {}).values())
            item = {
                "sizeClass": e["sizeClass"],
                "name": e["name"],
                "source": fbx.as_posix(),
                "sha256": got,
                "sha256Report": e["sha256"],
                "boundsUU": e["boundsUeLocalUU"],
                "triangles": e["triangles"],
                "verified": verified,
            }
            if not verified:
                plan["ok"] = False
                plan["errors"].append(f"sheet {e['name']}: missing/sha256 mismatch or failed checks")
            plan["sheets"][e["sizeClass"]] = item
            sheets_by_class[e["sizeClass"]] = item

    profiles_doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    boards_by_id = {b["id"]: b for b in profiles_doc.get("boards", [])}
    lp_points = {k: len(v.get("points", [])) for k, v in profiles_doc.get("lightProfiles", {}).items()}

    rep_files = sorted((out_root / "reports").glob("*.concept-paste.report.json"))
    if slugs:
        want = set(slugs)
        rep_files = [p for p in rep_files if p.name.split(".")[0] in want]
        found = {p.name.split(".")[0] for p in rep_files}
        for missing_slug in sorted(want - found):
            plan["ok"] = False
            plan["errors"].append(f"missing bake report for slug '{missing_slug}'")

    for rp in rep_files:
        rep = json.loads(rp.read_text(encoding="utf-8"))
        slug = rep["slug"]
        binfo = rep["board"]
        pid = binfo["profileId"]
        if pid in ANCHOR_PROFILES:
            continue
        if all_ready and not rep.get("checksPassed"):
            continue
        name = binfo["name"]
        map_key = binfo["mapKey"]
        size_class = rep["sizeClass"]
        entry = {
            "slug": slug,
            "profileId": pid,
            "name": name,
            "mapKey": map_key,
            "sizeClass": size_class,
            "ok": bool(rep.get("checksPassed")),
            "textures": {},
            "mesh": {},
            "conceptPasteBlock": rep["conceptPasteBlock"],
            "errors": [],
        }
        if not rep.get("checksPassed"):
            entry["errors"].append(f"bake checks failed: {[k for k, v in rep.get('checks', {}).items() if not v]}")

        # Verify textures
        for tkey, tmeta in rep.get("outputs", {}).items():
            src = REPO / tmeta["file"]
            got = sha256_file(src) if src.is_file() else None
            verified = got == tmeta["sha256"]
            entry["textures"][tkey] = {
                "key": tkey,
                "source": src.as_posix(),
                "asset": tmeta["asset"],
                "size": tmeta["size"],
                "linear": bool(tmeta["linear"]),
                "sha256": got,
                "sha256Report": tmeta["sha256"],
                "verified": verified,
            }
            if not verified:
                entry["ok"] = False
                entry["errors"].append(f"{tkey}: missing or sha256 mismatch ({src})")

        # Verify shared sheet FBX for this map's class
        sheet_item = sheets_by_class.get(size_class)
        if sheet_item is None or not sheet_item["verified"]:
            entry["ok"] = False
            entry["errors"].append(f"sheet mesh for sizeClass '{size_class}' missing or unverified")
        else:
            entry["mesh"] = {
                "source": sheet_item["source"],
                "asset": f"/Game/EnvMaps/{name}/ConceptPaste/SM_{name}_ConceptSheet",
                "sha256": sheet_item["sha256"],
                "boundsUU": sheet_item["boundsUU"],
                "verified": True,
            }

        # Validate conceptPasteBlock against C++ rules & profile light budget
        board_row = boards_by_id.get(pid)
        if board_row is None:
            entry["ok"] = False
            entry["errors"].append(f"profileId {pid!r} not found in S08ArtBoardProfiles.json")
        else:
            pts = lp_points.get(board_row.get("light", ""), 1)
            verrs = validate_concept_paste_block(rep["conceptPasteBlock"], pts, pid)
            if verrs:
                entry["ok"] = False
                entry["errors"].extend(verrs)

        # Validate overlay build against base EnvLayouts/<mapKey>.layout.json
        base_layout = ENV_LAYOUTS_DIR / f"{map_key}.layout.json"
        overlay, oerrs = build_concept_overlay(
            slug, map_key, size_class, base_layout, lights=rep["conceptPasteBlock"].get("lights")
        )
        if oerrs:
            entry["ok"] = False
            entry["errors"].extend(oerrs)
        entry["overlayPath"] = (ENV_LAYOUTS_DIR / f"{map_key}.concept.layout.json").as_posix()
        entry["overlay"] = overlay

        plan["maps"][slug] = entry
        if not entry["ok"]:
            plan["ok"] = False
            plan["errors"].extend(f"{slug}: {e}" for e in entry["errors"])

    return plan


# --------------------------------------------------------------------------- Config writers (explicit opt-in)
def apply_config_writes(plan: dict) -> dict:
    """Write EnvLayouts/<mapKey>.concept.layout.json overlays and update S08ArtBoardProfiles.json."""
    written_overlays = []
    updated_boards = []

    for slug, entry in plan["maps"].items():
        if not entry["ok"]:
            continue
        ov_path = Path(entry["overlayPath"])
        write_json_lf(ov_path, entry["overlay"])
        written_overlays.append(rel_repo(ov_path))

    doc = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    by_pid = {entry["profileId"]: entry for entry in plan["maps"].values() if entry["ok"]}
    for board in doc.get("boards", []):
        pid = board.get("id")
        if pid in ANCHOR_PROFILES or pid not in by_pid:
            continue
        entry = by_pid[pid]
        board["conceptPaste"] = entry["conceptPasteBlock"]
        # Remove backdrop cleanly (S08BoardArtTests.cpp: B.ConceptPaste.bSet && !B.Backdrop.bSet)
        board.pop("backdrop", None)
        updated_boards.append(pid)

    if updated_boards:
        write_json_lf(PROFILES_PATH, doc)

    return {"overlaysWritten": written_overlays, "boardsUpdated": updated_boards}


# --------------------------------------------------------------------------- UE 5.9 headless import
def _texture_settings(linear: bool, use_bc7: bool = False) -> dict:
    tcs, mips, grp = u.TextureCompressionSettings, u.TextureMipGenSettings, u.TextureGroup
    if linear:
        wanted = {"compression_settings": tcs.TC_MASKS, "srgb": False}
    else:
        wanted = {"compression_settings": tcs.TC_BC7 if use_bc7 else tcs.TC_DEFAULT, "srgb": True}
    wanted.update(
        {
            "mip_gen_settings": mips.TMGS_FROM_TEXTURE_GROUP,
            "lod_group": grp.TEXTUREGROUP_WORLD,
            "never_stream": False,
            "address_x": u.TextureAddress.TA_CLAMP,
            "address_y": u.TextureAddress.TA_CLAMP,
        }
    )
    return wanted


def _settings_match(obj, wanted: dict) -> bool:
    return all(obj.get_editor_property(k) == v for k, v in wanted.items())


def _import_texture_ue(item: dict, force: bool, use_bc7: bool) -> dict:
    eal = u.EditorAssetLibrary
    path = item["asset"]
    wanted = _texture_settings(item["linear"], use_bc7=use_bc7)
    tex = u.load_asset(path) if eal.does_asset_exist(path) else None
    if tex is not None and not force and eal.get_metadata_tag(tex, SHA_TAG) == item["sha256"] and _settings_match(tex, wanted):
        return {"action": "unchanged", "sizeX": int(tex.blueprint_get_size_x()), "sizeY": int(tex.blueprint_get_size_y())}
    action = "reimported" if tex is not None else "imported"
    folder, leaf = path.rsplit("/", 1)
    task = u.AssetImportTask()
    task.filename = item["source"]
    task.destination_path = folder
    task.destination_name = leaf
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = u.load_asset(path)
    if tex is None or not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"import failed for {path} from {item['source']}")
    for k, v in wanted.items():
        tex.set_editor_property(k, v)
    eal.set_metadata_tag(tex, SHA_TAG, item["sha256"])
    if not eal.save_loaded_asset(tex, False):
        raise RuntimeError(f"could not save {path}")
    sx, sy = int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())
    if [sx, sy] != list(item["size"]):
        raise RuntimeError(f"{path}: size {sx}x{sy} != expected {item['size']}")
    return {"action": action, "sizeX": sx, "sizeY": sy, "srgb": bool(tex.get_editor_property("srgb"))}


def _import_sheet_mesh_ue(item: dict, force: bool) -> dict:
    eal = u.EditorAssetLibrary
    sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))
    import ue_import_env_kit as K  # noqa: E402

    path = item["asset"]
    mesh = u.load_asset(path) if eal.does_asset_exist(path) else None
    action = "unchanged"
    if mesh is None or force or eal.get_metadata_tag(mesh, SHA_TAG) != item["sha256"]:
        action = "reimported" if mesh is not None else "imported"
        K.import_mesh({"abs": item["source"], "path": rel_repo(Path(item["source"]))}, path, 1.0)
        mesh = u.load_asset(path)
        if mesh is None or not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"import failed for static mesh {path}")
        eal.set_metadata_tag(mesh, SHA_TAG, item["sha256"])

    changes = []
    nanite = mesh.get_editor_property("nanite_settings")
    if nanite is not None and bool(nanite.get_editor_property("enabled")):
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        changes.append("nanite off")

    sms = K.sm_api()
    if sms.get_simple_collision_count(mesh) > 0:
        sms.remove_collisions(mesh)
        changes.append("simple collision removed")
    try:
        body = mesh.get_editor_property("body_setup")
        flag = u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
        if body is not None and body.get_editor_property("collision_trace_flag") != flag:
            body.set_editor_property("collision_trace_flag", flag)
            changes.append("no-collision trace flag")
    except Exception:
        pass

    # Assign MI_ConceptPaste_Anim (preferred) or M_ConceptPaste
    mat_path = ANIM_MI_PATH if eal.does_asset_exist(ANIM_MI_PATH) else MATERIAL_PATH
    mat = u.load_asset(mat_path) if eal.does_asset_exist(mat_path) else None
    slots = len(mesh.get_editor_property("static_materials"))
    if mat is not None:
        for i in range(slots):
            cur = mesh.get_material(i)
            if cur is None or cur.get_path_name() != mat.get_path_name():
                mesh.set_material(i, mat)
                changes.append(f"slot {i} -> {mat.get_name()}")
    if changes or action != "unchanged":
        if not eal.save_loaded_asset(mesh, False):
            raise RuntimeError(f"could not save {path}")

    box = mesh.get_bounding_box()
    got = [round(box.min.x, 2), round(box.min.y, 2), round(box.min.z, 2), round(box.max.x, 2), round(box.max.y, 2), round(box.max.z, 2)]
    want = item["boundsUU"]["min"] + item["boundsUU"]["max"]
    err = max(abs(a - b) for a, b in zip(got, want))
    if err > 0.5:
        raise RuntimeError(f"{path}: bounds {got} differ from report {want} by {err:.2f}uu")
    return {"action": action, "material": mat_path if mat is not None else None, "changes": changes, "boundsErrUU": round(err, 3)}


def run_ue_import(plan: dict, force: bool, use_bc7: bool, only_masks: bool = False) -> bool:
    ok = True
    for slug, entry in plan["maps"].items():
        entry["ue"] = {}
        if not entry["ok"]:
            entry["ue"]["skipped"] = "pre-check failed"
            ok = False
            continue
        for tkey, item in entry["textures"].items():
            if only_masks and tkey not in ("Anim", "Water"):
                entry["ue"][tkey] = {"action": "skipped-only-masks"}
                continue
            try:
                entry["ue"][tkey] = _import_texture_ue(item, force=force, use_bc7=use_bc7)
            except Exception as exc:
                entry["ue"][tkey] = {"action": "failed", "error": str(exc)}
                ok = False
        if only_masks:
            entry["ue"]["Sheet"] = {"action": "skipped-only-masks"}
        else:
            try:
                entry["ue"]["Sheet"] = _import_sheet_mesh_ue(entry["mesh"], force=force)
            except Exception as exc:
                entry["ue"]["Sheet"] = {"action": "failed", "error": str(exc)}
                ok = False
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Universal 29-Map ConceptPaste UE5 Importer & Config Updater")
    ap.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    ap.add_argument("--slugs", default=None, help="Comma-separated slugs to process (default: all reports found)")
    ap.add_argument("--all-ready", action="store_true", help="Only process maps whose bake report has checksPassed=true")
    ap.add_argument("--check", action="store_true", help="Offline verification only (never runs UE import or writes configs)")
    ap.add_argument("--write-configs", action="store_true", help="Write EnvLayouts/*.concept.layout.json & S08ArtBoardProfiles.json")
    ap.add_argument("--only-masks", action="store_true", help="Import ONLY ConceptAnim and ConceptWater textures (preserve PlateA/PlateB/Sheet and configs)")
    ap.add_argument("--force", action="store_true", help="Force re-import even when EnvMapsConceptSha256 matches")
    ap.add_argument("--bc7", action="store_true", help="Use TC_BC7 instead of TC_Default for PlateA/PlateB")
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args(argv)

    t0 = time.time()
    slugs = [s.strip() for s in args.slugs.split(",") if s.strip()] if args.slugs else None
    plan = build_plan(args.out_root, slugs=slugs, all_ready=args.all_ready)
    ok = plan["ok"]
    mode = "check" if (args.check or u is None) else "import"

    report = {
        "schema": "unmatched.universal-concept-paste-ue-import/1",
        "mode": mode,
        "mapsCount": len(plan["maps"]),
        "ok": ok,
        "errors": list(plan["errors"]),
        "sheets": plan["sheets"],
        "maps": {
            slug: {k: v for k, v in e.items() if k not in ("overlay", "conceptPasteBlock")}
            for slug, e in plan["maps"].items()
        },
    }

    if mode == "import":
        ok = run_ue_import(plan, force=args.force, use_bc7=args.bc7, only_masks=args.only_masks) and ok
        for slug, e in plan["maps"].items():
            report["maps"][slug]["ue"] = e.get("ue")
            for k, v in (e.get("ue") or {}).items():
                if isinstance(v, dict) and v.get("action") == "failed":
                    report["errors"].append(f"{slug}.{k}: {v.get('error')}")
        report["engine"] = str(u.SystemLibrary.get_engine_version())

    if args.write_configs and not args.check:
        if ok:
            report["configWrites"] = apply_config_writes(plan)
        else:
            report["configWrites"] = {"skipped": "plan or UE import had errors"}

    report["ok"] = ok
    report["seconds"] = round(time.time() - t0, 2)
    rp = args.report or (
        Path(u.Paths.project_saved_dir()) / "EnvMaps" / "universal-concept-paste-import-report.json"
        if u is not None
        else None
    )
    if rp is not None:
        write_json_lf(rp, report)
        report["reportPath"] = rp.as_posix()

    print(
        f"UNIV-CP-IMPORT-RESULT {'ok' if ok else 'failed'} mode={mode} maps={len(plan['maps'])} "
        f"errors={len(report['errors'])} time={report['seconds']}s"
    )
    if report["errors"]:
        for err in report["errors"]:
            print("  ERR:", err)
    return 0 if ok else 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    if u is None:
        sys.exit(code)
    elif code != 0:
        raise RuntimeError("universal concept-paste UE5 import failed")
