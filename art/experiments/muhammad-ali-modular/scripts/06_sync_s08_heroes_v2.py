#!/usr/bin/env python3
"""Step 6: Sync ONLY the MuhammadAli.modular block inside unreal/Unmatched/Config/Heroes/S08HeroesV2.json
AND register muhammad-ali-modular inside docs/art-pipeline/modular-next-level.json.

Preserves all other fighters verbatim! Verifies 100% of referenced .uasset files exist on disk.
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
JSON_PATH = REPO_ROOT / "unreal" / "Unmatched" / "Config" / "Heroes" / "S08HeroesV2.json"
NEXT_LEVEL_PATH = REPO_ROOT / "docs" / "art-pipeline" / "modular-next-level.json"
CONTENT_ROOT = REPO_ROOT / "unreal" / "Unmatched" / "Content"

UE_ROOT = "/Game/Experiments/MuhammadAliModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"


def _skin_mats(prefix: str, show_hands: bool = False):
    return {
        "Body": [
            f"{UE_MIS}/MI_Ali_Head_Shared",
            f"{UE_MIS}/MI_Ali_Body_Shared",
            f"{UE_MIS}/MI_Ali_Body_Shared" if show_hands else f"{UE_MIS}/MI_Ali_InvisibleMask",
            f"{UE_MIS}/MI_Ali_InvisibleMask",
            f"{UE_MIS}/MI_Ali_Eye_Shared",
            f"{UE_MIS}/MI_Ali_InvisibleMask",
            f"{UE_MIS}/MI_Ali_Eyelashes_Shared",
        ],
        "Hair": [
            f"{UE_MIS}/MI_Ali_Hair_Strands_Shared",
            f"{UE_MIS}/MI_Ali_Hair_ScalpCap_Shared",
            f"{UE_MIS}/MI_Ali_Hair_Brows_Shared",
        ],
        "Trunks": [
            f"{UE_MIS}/MI_{prefix}_Trunks",
            f"{UE_MIS}/MI_{prefix}_TrunksStripe",
        ],
        "Gloves": [
            f"{UE_MIS}/MI_{prefix}_GloveLeather",
            f"{UE_MIS}/MI_{prefix}_GlovePiping",
        ],
        "Boots": [
            f"{UE_MIS}/MI_{prefix}_BootLeather",
            f"{UE_MIS}/MI_{prefix}_BootLacesSole",
            f"{UE_MIS}/MI_{prefix}_MetalEyelets",
            f"{UE_MIS}/MI_{prefix}_BootSole",
        ],
        "Towel": [
            f"{UE_MIS}/MI_Skin2_Towel",
        ],
        "HandWraps": [
            f"{UE_MIS}/MI_Skin3_HandWraps",
        ],
        "Pedestal": [
            f"{UE_MIS}/MI_{prefix}_PedestalRim",
            f"{UE_MIS}/MI_{prefix}_PedestalTop",
        ],
    }


def build_modular_block():
    qa_p = Path(__file__).resolve().parent.parent / "work" / "blend_qa_audit.json"
    top_uu = round(float(json.loads(qa_p.read_text(encoding="utf-8"))["bounds_top_uu"]), 2) if qa_p.is_file() else 212.80
    return {
        "enabled": True,
        "bodyMeshPath": f"{UE_MESHES}/SK_MuhammadAli_Body",
        "pedestalMeshPath": f"{UE_MESHES}/SM_MuhammadAli_Pedestal",
        "defaultSkin": "classic",
        "figureTopUU": top_uu,
        "boundsTopUU": top_uu,
        "lungeContactFrame": 7,
        "parts": [
            {"id": "Hair",      "meshPath": f"{UE_MESHES}/SK_MuhammadAli_Hair"},
            {"id": "Trunks",    "meshPath": f"{UE_MESHES}/SK_MuhammadAli_Trunks"},
            {"id": "Gloves",    "meshPath": f"{UE_MESHES}/SK_MuhammadAli_Gloves"},
            {"id": "Boots",     "meshPath": f"{UE_MESHES}/SK_MuhammadAli_Boots"},
            {"id": "Towel",     "meshPath": f"{UE_MESHES}/SK_MuhammadAli_Towel"},
            {"id": "HandWraps", "meshPath": f"{UE_MESHES}/SK_MuhammadAli_HandWraps"},
        ],
        "props": [],
        "clips": {
            "Idle":         f"{UE_ANIMS}/Anim_MuhammadAli_Idle",
            "Walk":         f"{UE_ANIMS}/Anim_MuhammadAli_WalkCycle",
            "LungeAttack":  f"{UE_ANIMS}/Anim_MuhammadAli_LungeAttack",
            "HitReact":     f"{UE_ANIMS}/Anim_MuhammadAli_HitReact",
            "DeathSettle":  f"{UE_ANIMS}/Anim_MuhammadAli_DeathSettle",
            "DefenseBlock": f"{UE_ANIMS}/Anim_MuhammadAli_DefenseBlock",
            "Victory":      f"{UE_ANIMS}/Anim_MuhammadAli_Victory",
        },
        "skins": [
            {
                "id": "classic",
                "displayName": "The Greatest (Classic Ring)",
                "hiddenParts": ["Towel", "HandWraps"],
                "hiddenProps": [],
                "materials": _skin_mats("Skin1", show_hands=False),
            },
            {
                "id": "rumble_gold",
                "displayName": "Rumble in the Jungle (Championship Gold)",
                "hiddenParts": ["HandWraps"],
                "hiddenProps": [],
                "materials": _skin_mats("Skin2", show_hands=False),
            },
            {
                "id": "gym_5th_street",
                "displayName": "5th Street Gym (Sparring)",
                "hiddenParts": ["Gloves", "Towel"],
                "hiddenProps": [],
                "materials": _skin_mats("Skin3", show_hands=True),
            },
        ],
    }


def main():
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    found = False
    mod_block = build_modular_block()
    for f in data["fighters"]:
        if f.get("key") == "MuhammadAli":
            f["modular"] = mod_block
            found = True
            break
    if not found:
        raise RuntimeError("MuhammadAli not found in S08HeroesV2.json!")

    JSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Also update docs/art-pipeline/modular-next-level.json preserving all other entries verbatim
    if NEXT_LEVEL_PATH.is_file():
        nl = json.loads(NEXT_LEVEL_PATH.read_text(encoding="utf-8"))
        entry = {
            "id": "muhammad-ali-modular",
            "assetId": "ASSET-MUHAMMAD-ALI-001",
            "heroKey": "muhammad-ali",
            "fighterKey": "MuhammadAli",
            "fighterName": "Muhammad Ali",
            "role": "hero",
            "reviewStatus": "pending-validation",
            "ueRoot": UE_ROOT,
            "ueLevel": f"{UE_ROOT}/L_MuhammadAliModularShowcase",
            "skins": [
                "The Greatest (Classic Ring)",
                "Rumble in the Jungle (Championship Gold)",
                "5th Street Gym (Sparring)",
            ],
            "reviewNote": "Zero-Tripo MetaHuman + Blender 5.2 Procedural Hair Cards + Fab.com Motifect Combat Clips + Cloth-Sim Boxing Trunks & Towel. Blender strict audit PASS (0 P0); undergoing UE5 live verification & blind visual QA.",
        }
        models = [m for m in nl.get("models", []) if m.get("id") != "muhammad-ali-modular"]
        models.append(entry)
        nl["models"] = models
        nl["updatedAt"] = "2026-12-10"
        NEXT_LEVEL_PATH.write_text(json.dumps(nl, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    refs = [mod_block["bodyMeshPath"], mod_block["pedestalMeshPath"]]
    refs += [p["meshPath"] for p in mod_block["parts"]]
    refs += [p["meshPath"] for p in mod_block["props"]]
    refs += list(mod_block["clips"].values())
    for s in mod_block["skins"]:
        for lst in s["materials"].values():
            refs.extend(lst)

    missing = []
    for r in sorted(set(refs)):
        p = CONTENT_ROOT / (r[len("/Game/"):] + ".uasset")
        if not p.is_file():
            missing.append(r)

    print(
        f"[SYNC_S08] Updated MuhammadAli.modular in S08HeroesV2.json + modular-next-level.json: "
        f"total_refs={len(refs)} unique={len(set(refs))} missing_on_disk={len(missing)}",
        flush=True,
    )
    if missing:
        raise RuntimeError(f"Missing .uasset files on disk ({len(missing)}): {missing[:10]}")


if __name__ == "__main__":
    main()
