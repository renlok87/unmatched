#!/usr/bin/env python3
"""Sync ONLY the AncientLeshen.modular block inside unreal/Unmatched/Config/Heroes/S08HeroesV2.json.

Preserves all other fighters verbatim! Verifies 100% of referenced .uasset files exist on disk.
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
JSON_PATH = REPO_ROOT / "unreal" / "Unmatched" / "Config" / "Heroes" / "S08HeroesV2.json"
CONTENT_ROOT = REPO_ROOT / "unreal" / "Unmatched" / "Content"

UE_ROOT = "/Game/Experiments/AncientLeshenModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"


def _skin_mats(prefix: str, ped_mi: str = "MI_Leshen_Pedestal_Shared", ped_soil_mi: str = "MI_Skin1_PedestalSoil"):
    return {
        "Body": [
            f"{UE_MIS}/MI_{prefix}_Trunk",
            f"{UE_MIS}/MI_{prefix}_ArmL",
            f"{UE_MIS}/MI_{prefix}_ArmR",
        ],
        "SkullAntlers": [
            f"{UE_MIS}/MI_{prefix}_Skull",
            f"{UE_MIS}/MI_{prefix}_AntlerL",
            f"{UE_MIS}/MI_{prefix}_AntlerR",
        ],
        "Claws": [
            f"{UE_MIS}/MI_{prefix}_ClawL",
            f"{UE_MIS}/MI_{prefix}_ClawR",
        ],
        "MossWraps": [
            f"{UE_MIS}/MI_{prefix}_MossWraps",
        ],
        "ShoulderBranches": [
            f"{UE_MIS}/MI_{prefix}_Branches",
        ],
        "RitualFetishes": [
            f"{UE_MIS}/MI_{prefix}_FetishCord",
            f"{UE_MIS}/MI_{prefix}_Fetishes",
        ],
        "BlightMantle": [
            f"{UE_MIS}/MI_{prefix}_BlightMantle",
        ],
        "FrostCrystals": [
            f"{UE_MIS}/MI_{prefix}_FrostCrystals",
            f"{UE_MIS}/MI_{prefix}_FetishCord",
        ],
        "CrowShoulder": [
            f"{UE_MIS}/MI_{prefix}_Crow",
        ],
        "CrowForearmR": [
            f"{UE_MIS}/MI_{prefix}_CrowArmR",
        ],
        "CrowForearmL": [
            f"{UE_MIS}/MI_{prefix}_CrowArmL",
        ],
        "Pedestal": [
            f"{UE_MIS}/{ped_mi}",
            f"{UE_MIS}/{ped_soil_mi}",
        ],
    }


def build_modular_block():
    s3_mats = _skin_mats("Skin3", ped_mi="MI_Skin3_Pedestal", ped_soil_mi="MI_Skin3_PedestalSoil")
    # F4 FIX: Skin 3 swaps modular silhouette via hiddenParts (hiding MossWraps, ShoulderBranches, FrostCrystals and revealing BlightMantle + RitualFetishes) while keeping all 3 feathered crows with charred-ember iridescence (hiddenProps: []).
    return {
        "enabled": True,
        "bodyMeshPath": f"{UE_MESHES}/SK_AncientLeshen_Body",
        "pedestalMeshPath": f"{UE_MESHES}/SM_AncientLeshen_Pedestal",
        "defaultSkin": "classic",
        "figureTopUU": 191.8,
        "boundsTopUU": 253.38,
        "lungeContactFrame": 8,
        "parts": [
            {"id": "SkullAntlers",     "meshPath": f"{UE_MESHES}/SK_AncientLeshen_SkullAntlers"},
            {"id": "Claws",            "meshPath": f"{UE_MESHES}/SK_AncientLeshen_Claws"},
            {"id": "MossWraps",        "meshPath": f"{UE_MESHES}/SK_AncientLeshen_MossWraps"},
            {"id": "ShoulderBranches", "meshPath": f"{UE_MESHES}/SK_AncientLeshen_ShoulderBranches"},
            {"id": "RitualFetishes",   "meshPath": f"{UE_MESHES}/SK_AncientLeshen_RitualFetishes"},
            {"id": "BlightMantle",     "meshPath": f"{UE_MESHES}/SK_AncientLeshen_BlightMantle"},
            {"id": "FrostCrystals",    "meshPath": f"{UE_MESHES}/SK_AncientLeshen_FrostCrystals"},
        ],
        "props": [
            {"id": "CrowShoulder", "meshPath": f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowShoulder", "socketName": "Socket_ShoulderL_Crow"},
            {"id": "CrowForearmR", "meshPath": f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowForearmR", "socketName": "Socket_ForearmR_Crow"},
            {"id": "CrowForearmL", "meshPath": f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowForearmL", "socketName": "Socket_ForearmL_Crow"},
        ],
        "clips": {
            "Idle":         f"{UE_ANIMS}/Anim_AncientLeshen_Idle",
            "Walk":         f"{UE_ANIMS}/Anim_AncientLeshen_WalkCycle",
            "LungeAttack":  f"{UE_ANIMS}/Anim_AncientLeshen_LungeAttack",
            "HitReact":     f"{UE_ANIMS}/Anim_AncientLeshen_HitReact",
            "DeathSettle":  f"{UE_ANIMS}/Anim_AncientLeshen_DeathSettle",
            "DefenseBlock": f"{UE_ANIMS}/Anim_AncientLeshen_DefenseBlock",
            "Victory":      f"{UE_ANIMS}/Anim_AncientLeshen_Victory",
        },
        "skins": [
            {
                "id": "classic",
                "displayName": "Ancient Forest",
                "hiddenParts": ["RitualFetishes", "BlightMantle", "FrostCrystals"],
                "hiddenProps": [],
                "materials": _skin_mats("Skin1"),
            },
            {
                "id": "frostwood",
                "displayName": "Winter Frostwood",
                "hiddenParts": ["RitualFetishes", "BlightMantle"],
                "hiddenProps": [],
                "materials": _skin_mats("Skin2", ped_mi="MI_Skin2_Pedestal", ped_soil_mi="MI_Skin2_PedestalSoil"),
            },
            {
                "id": "ashen_blight",
                "displayName": "Ashen Blight",
                "hiddenParts": ["MossWraps", "ShoulderBranches", "FrostCrystals"],
                "hiddenProps": [],
                "materials": s3_mats,
            },
        ],
    }


def main():
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    found = False
    mod_block = build_modular_block()
    for f in data["fighters"]:
        if f.get("key") == "AncientLeshen":
            f["modular"] = mod_block
            found = True
            break
    if not found:
        raise RuntimeError("AncientLeshen not found in S08HeroesV2.json!")

    JSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Verify all .uasset paths on disk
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
        f"[SYNC_S08] Updated AncientLeshen.modular in S08HeroesV2.json: "
        f"total_refs={len(refs)} unique={len(set(refs))} missing_on_disk={len(missing)}",
        flush=True,
    )
    if missing:
        print("  NOTE: missing .uasset files (run 02_ue5_import_and_render.py first):", missing[:10], flush=True)


if __name__ == "__main__":
    main()
