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

# Subtle atmospheric peripheral firefly presets for outdoor forest/garden maps (zero conflicting 3D props!)
FIREFLY_FX_SYSTEM = "/Game/EnvKit/FX/NS_Env_FirefliesDot"
FIREFLY_SLUGS = {
    "sherwood-forest": {"color": [3.55, 2.25, 0.35], "rate": 2.5},
    "fayrlund-forest": {"color": [1.80, 3.40, 2.10], "rate": 2.5},
    "hanging-gardens": {"color": [3.40, 2.40, 0.55], "rate": 2.2},
    "baskerville-manor": {"color": [2.20, 2.65, 1.35], "rate": 2.0},
    "azuchi-castle": {"color": [3.60, 2.10, 0.50], "rate": 2.0},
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
    return errs


def build_concept_overlay(slug: str, map_key: str, size_class: str, base_layout_path: Path) -> tuple[dict, list[str]]:
    """Build clean EnvLayouts/<mapKey>.concept.layout.json removing all base props/fx and adding optional FX."""
    errs: list[str] = []
    if not base_layout_path.is_file():
        return {}, [f"base layout missing: {base_layout_path}"]
    base = json.loads(base_layout_path.read_text(encoding="utf-8"))
    if base.get("map") != map_key:
        errs.append(f"{base_layout_path.name}: base map {base.get('map')!r} != {map_key!r}")
    board_id = base.get("boardId", "")
    base_prop_ids = [p["id"] for p in base.get("props", []) if isinstance(p, dict) and p.get("id")]
    base_fx_ids = [f["id"] for f in base.get("fx", []) if isinstance(f, dict) and f.get("id")]

    fx_add: list[dict] = []
    if slug in FIREFLY_SLUGS:
        cfg = FIREFLY_SLUGS[slug]
        scale_x = 1.22 if size_class == "lg" else 1.0
        seed_base = int(hashlib.md5(slug.encode("utf-8")).hexdigest()[:8], 16) % 2000000000
        for side, sx in (("w", -585.0 * scale_x), ("e", 585.0 * scale_x)):
            fx_add.append(
                {
                    "id": f"ambient-fireflies-{side}",
                    "system": FIREFLY_FX_SYSTEM,
                    "loc": [round(sx, 1), 130.0, 38.0],
                    "yawDeg": 0.0,
                    "scale": 1.0,
                    "seed": int(seed_base + (17 if side == "w" else 91)),
                    "warmupS": 3.5,
                    "reducedMotion": "off",
                    "user": {
                        "SpawnRate": float(cfg["rate"]),
                        "Lifetime Min": 4.0,
                        "Lifetime Max": 6.0,
                        "Sphere Radius": 24.0,
                        "Uniform Sprite Size Min": 3.2,
                        "Uniform Sprite Size Max": 4.4,
                        "Noise Strength": 5.5,
                        "Color": cfg["color"],
                    },
                }
            )

    overlay = {
        "schema": "unmatched.env-layout-overlay/1",
        "map": map_key,
        "variant": "concept",
        "boardId": board_id,
        "props": {"remove": base_prop_ids, "add": []},
        "fx": {"remove": base_fx_ids, "add": fx_add},
        "notes": f"Universal ConceptPaste painted 3D-relief diorama surround for {slug}: removes all conflicting "
        f"base props ({len(base_prop_ids)}) and base fx ({len(base_fx_ids)}), keeping optional subtle atmospheric FX only.",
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
        overlay, oerrs = build_concept_overlay(slug, map_key, size_class, base_layout)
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


def run_ue_import(plan: dict, force: bool, use_bc7: bool) -> bool:
    ok = True
    for slug, entry in plan["maps"].items():
        entry["ue"] = {}
        if not entry["ok"]:
            entry["ue"]["skipped"] = "pre-check failed"
            ok = False
            continue
        for tkey, item in entry["textures"].items():
            try:
                entry["ue"][tkey] = _import_texture_ue(item, force=force, use_bc7=use_bc7)
            except Exception as exc:
                entry["ue"][tkey] = {"action": "failed", "error": str(exc)}
                ok = False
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
        ok = run_ue_import(plan, force=args.force, use_bc7=args.bc7) and ok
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
