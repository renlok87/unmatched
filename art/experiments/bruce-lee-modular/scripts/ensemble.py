"""A single ordered material contract for Blender, UE previews and the runtime registry."""

import hashlib
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_DATA = json.loads((ROOT / "contract/character_breakdown.json").read_text(encoding="utf8"))
UE_ROOT = "/Game/Experiments/BruceLeeModular"
MESHES = UE_ROOT + "/Meshes"
MATS = UE_ROOT + "/Materials"
MIS = MATS + "/Skins"
ANIM = UE_ROOT + "/Animations"
TEXTURES = UE_ROOT + "/Textures"
LEVEL = UE_ROOT + "/L_BruceLeeModularShowcase"
PARTS = [m["id"] for m in CONTRACT_DATA["modules"] if m["id"] not in ("Body", "Pedestal")]
OUTFITS = {
    s["id"]: {**s, "parts": [p for p in PARTS if p not in s["hiddenParts"]]} for s in CONTRACT_DATA["skins"]
}
SPEC = {**CONTRACT_DATA, "skins": OUTFITS}
CLIPS = list(SPEC["animation_library"]["clips"])
SKINS = list(SPEC["skins"])
SHOTS = {
    "01_turnaround_4views.png": (1920, 1080),
    "02_closeup_head_hands.png": (1920, 1920),
    "03_animations_strip.png": (2048, 620),
    "04_skins_strip.png": (1920, 1080),
    "05_combat_vfx_hittint_dissolve.png": (1920, 1080),
    "06_marmoreal_board_55deg.png": (1920, 1080),
}


def fitting(blender):
    """Stop before UE import if the reopened assembly or FBX layer checks are stale."""
    work = ROOT / "work"

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    preview = json.loads((work / "preview_qa.json").read_bytes())
    require(
        preview["reopened"]
        and preview["file"] == "bruce_lee_dressed.blend"
        and preview["blend_audit_sha256"]
        == hashlib.sha256((work / "blend_qa_audit.json").read_bytes()).hexdigest()
        and preview["sha256"] == hashlib.sha256((work / preview["file"]).read_bytes()).hexdigest(),
        "Reopen and test the Blender scene",
    )
    panels = json.loads((work / "panel_qa.json").read_bytes())
    maps = preview["maps"]
    require(
        {
            f"T_BruceLee_{key}_BC"
            for key in (
                "Body",
                "BodyScar",
                "Head",
                "Eye",
                "Hair",
                "Lashes",
                "Tracksuit",
                "Sash",
                "MandarinShirt",
                "KungFuPants",
            )
        }
        <= maps.keys()
        and all(blender["texture_sha256"].get(k) == value for k, value in maps.items()),
        "Missing or stale map on a Blender material",
    )
    require(
        not blender["collision_frames"]
        and blender["skin_grid"]["triangles"] > 30000
        and blender["skin_grid"]["rest_pairs"] == 0
        and blender["skin_grid"]["samples"] == 1 + sum(v["shoe_samples"] for v in blender["clips"].values())
        and set(blender["clips"]) == set(CLIPS)
        and all(
            clip["frames"] == SPEC["animation_library"]["clips"][k]["frames"]
            and clip["bvh_samples"] == clip["frames"] + 1
            and clip["interpolated_bvh_samples"] == 3 * clip["frames"]
            and clip["shoe_samples"] == 4 * clip["frames"] + 1
            for k, clip in blender["clips"].items()
        ),
        "Missing 96 Hz fit checks for the animated outfits",
    )
    samples = {k: 2 * blender["clips"][k]["frames"] + 1 for k in CLIPS}
    require(
        panels["status"] == "PASS"
        and panels["hero"] == SPEC["hero_key"]
        and not panels["contacts"]
        and panels["blend_sha256"] == preview["sha256"]
        and panels["frames"] == samples
        and panels["pair_tests"] == ["outer-outer", "inner-inner", "outer-inner"]
        and panels["samples"] == 1 + sum(samples.values())
        and panels["zipper_pull"]["outer_tests"] == panels["samples"]
        and panels["zipper_pull"]["triangles"] == 2 * panels["zipper_pull"]["vertices"] > 0
        and set(panels["panels"]) == {"Tracksuit", "KungFuPants", "MandarinShirt"},
        "Run panel_integrity.py against the current export",
    )
    for part, entry in panels["panels"].items():
        sides = entry["triangles_per_layer"]
        n = blender["clearance"][part]["verified_vertices"]
        require(
            entry["fbx_sha256"] == blender["fbx_sha256"]["SK_BruceLee_" + part]
            and entry["vertices_per_layer"] == n
            and sides["outer"] == sides["inner"] > n,
            part + " inner and outer sheets",
        )
    return preview


def mesh_index(audit):
    """The budget tool indexes by asset name. Runtime equipment uses the stable part IDs."""
    result = {}
    for name, rec in audit["meshes"].items():
        if not name.startswith(("SK_BruceLee_", "SM_BruceLee_")) or rec["name"] != name:
            raise ValueError(name)
        key = name.split("_", 2)[2]
        if key in result:
            raise ValueError(key)
        result[key] = rec
    return {**audit, "meshes": result}


def triangle_budget(meshes):
    tool = ROOT.parents[2] / "tools/art/acceptance/metahuman_budget.py"
    evaluate = runpy.run_path(str(tool))["evaluate"]
    budget = evaluate(CONTRACT_DATA, meshes)
    dragon = OUTFITS["enter_the_dragon"]
    with_wraps = {
        **dragon,
        "id": "dragon_wraps",
        "hiddenParts": [key for key in dragon["hiddenParts"] if key != "WristWraps"],
    }
    extra = evaluate({**CONTRACT_DATA, "skins": [with_wraps]}, meshes)
    budget["optional_dragon_wraps"] = extra["peak"]
    return budget


def resolve(slot, skin):
    dragon = skin == "enter_the_dragon"
    if slot in ("Legs", "Shell"):
        return "InvisibleMask"
    if slot == "Shoulder":
        return "Head" if dragon else "InvisibleMask"
    if slot == "Chest":
        return "BodyScar" if dragon else "InvisibleMask"
    if slot == "UpperArm":
        return "Body" if dragon else "InvisibleMask"
    if slot in ("Wrist", "InnerSleeve"):
        return "InvisibleMask" if skin == "fist_of_fury" else "Body"
    return slot


def instance(key):
    return (
        MIS + "/MI_BruceLee_" + key + ("_Shared" if key in ("Eye", "Head", "Body", "Lashes", "Hair") else "")
    )


def dragon_wraps(skin, body_slots):
    """Opt-in dressing of the same Enter the Dragon skin. Keep enum and registry at three skins."""
    if skin["id"] != "enter_the_dragon" or "WristWraps" not in skin["hiddenParts"]:
        raise ValueError("The wrap option requires the bare-armed Enter the Dragon skin")
    result = {**skin, "materials": dict(skin["materials"])}
    result["hiddenParts"] = [part for part in skin["hiddenParts"] if part != "WristWraps"]
    parts = list(skin["materials"]["Body"])
    parts[body_slots.index("Wrist")] = instance("InvisibleMask")
    result["materials"]["Body"] = parts
    return result


def modular(audit):
    measured = audit["bounds_top_uu"]
    out = {
        "enabled": True,
        "bodyMeshPath": MESHES + "/SK_BruceLee_Body",
        "pedestalMeshPath": MESHES + "/SM_BruceLee_Pedestal",
        "defaultSkin": "classic",
        "figureTopUU": measured,
        "boundsTopUU": measured,
        "lungeContactFrame": 7,
        "parts": [{"id": p, "meshPath": MESHES + "/SK_BruceLee_" + p} for p in PARTS],
        "props": [],
        "clips": {("Walk" if k == "WalkCycle" else k): ANIM + "/Anim_BruceLee_" + k for k in CLIPS},
        "skins": [],
    }
    for key, entry in SPEC["skins"].items():
        hidden = list(entry["hiddenParts"])
        mats = {
            k: [instance(resolve(s, key)) for s in audit["meshes"][k]["slots"]]
            for k in ["Body", *PARTS, "Pedestal"]
        }
        out["skins"].append(
            {
                "id": key,
                "displayName": entry["label"],
                "hiddenParts": hidden,
                "hiddenProps": [],
                "materials": mats,
            }
        )
    return out
