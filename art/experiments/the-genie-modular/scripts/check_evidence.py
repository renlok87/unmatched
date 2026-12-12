"""Check saved audits and their exact inputs without opening Blender or Unreal."""

import argparse
import sys
from decimal import Decimal
import hashlib
import importlib
import json
import os
import struct
from pathlib import Path
import zipfile

import thegenie_contract as pc
import protected_inputs

CATEGORIES = {
    "face_hair": 25,
    "body_skin_plinth": 20,
    "gear_hands": 15,
    "animations": 15,
    "skins": 10,
    "vfx_board": 15,
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(name):
    return json.loads((pc.WORK / (name + ".json")).read_bytes())


def concepts():
    images = pc.ROOT / "art/imagegen"
    metal = images / "concept-the-genie-tabletop-metal-codex"
    return [
        images / "concept-the-genie-codex/design/the-genie-front.png",
        metal / "sheet-the-genie.png",
        metal / "the-genie-side.png",
        metal / "the-genie-back.png",
    ]


def inputs():
    pics = concepts()
    pics += [pc.BASE / "renders" / file for file in pc.RENDERS]
    return {p.name: digest(p) for p in pics}


def check_reviews(hashes):
    data = report("blind_review")
    assert data["inputs"] == hashes
    assert {r["effort"] for r in data["reviews"]} == {"xhigh", "high"}
    assert len(data["reviews"]) == 2
    for r in data["reviews"]:
        assert r["verdict"] == "SHIP" and r["p0_count"] == 0
        assert set(r["scores"]) == set(CATEGORIES)
        assert all(0 <= v <= 10 for v in r["scores"].values())
        total = sum(Decimal(str(r["scores"][k])) * weight for k, weight in CATEGORIES.items()) / 100
        assert total == Decimal(str(r["weighted_score"])) and total >= Decimal("8.80"), total
    catalog = json.loads((pc.ROOT / "docs/art-pipeline/modular-next-level.json").read_bytes())
    (entry,) = [r for r in catalog["models"] if r["assetId"] == pc.SPEC["asset_id"]]
    assert entry["reviewStatus"] == "approved" and entry["role"] == "hero"
    assert entry["ueRoot"] == pc.UE and entry["ueLevel"] == pc.UE_LEVEL and entry["fighterKey"] == "TheGenie"


def check_sources():
    """Check the seven archive members and shared material scans before a rebuild."""
    assert Path(pc.SPEC["hair_library"]["asset_blend"]).is_file(), "Missing Blender Essentials"
    for item in concepts():
        assert item.is_file(), item
    assert set(report("animation_metrics")) == set(pc.SPEC["animation_library"]["clips"])
    assert set(report("materials")) >= set(pc.PALETTE["sources"]) - {"library"}
    fab = Path(os.environ.get("THEGENIE_FAB", Path.home() / "Downloads"))
    for entry in report("animation_metrics").values():
        with zipfile.ZipFile(fab / entry["archive"]) as archive:
            assert hashlib.sha256(archive.read(entry["source"])).hexdigest() == entry["sha256"]
    source = pc.ROOT / pc.PALETTE["sources"]["library"]
    for name, entry in report("materials").items():
        if name == "Mist":
            continue
        assert pc.PALETTE["sources"][name] == entry["source"]
        for key in ("Color", "NormalDX", "Roughness"):
            (path,) = (source / entry["source"]).glob("*_" + key + ".jpg")
            assert digest(path) == entry[key]


def check_local():
    temp = pc.BASE / "contract/metahuman_export"
    exported = json.loads((temp / "metahuman_export_report.json").read_bytes())
    assert exported["project"] == "TempTheGenieMH.uproject" and exported["engine"].startswith("5.9.")
    assert exported["applied_constraints"] == pc.SPEC["anatomy"]["metahuman_constraints"]
    for file, entry in exported["exported_fbx"].items():
        assert entry["ok"] and (temp / file).stat().st_size > 1024
    for name, entry in exported["native_lookdev_textures"].items():
        assert entry["ok"] and digest(temp / "textures" / (name + ".tga")) == entry["sha256"]
    assert set(exported["native_dermis_4k"]) == {"MF_skin_microSkinDetails", "MF_Skin_ScalableNormals"}
    for name, entry in exported["native_dermis_4k"].items():
        assert entry["width_height"] == [4096, 4096] and entry["src"].startswith(
            "/MetaHumanCharacter/Lookdev_UHM/"
        )
        assert digest(temp / "textures" / (name + "_4K.png")) == entry["sha256"]
    check_sources()
    exports = report("portable_qa_audit")["sha256"]
    assert len(exports) == len(pc.BLEND["meshes"]) + 9 and "export/TheGenie.blend" in exports
    for path, expected in exports.items():
        assert path.startswith("export/") and digest(pc.BASE / path) == expected, path
    assert (pc.BASE / "export/TheGenie.blend").stat().st_size > 1_000_000
    assert len(list((pc.BASE / "export/fbx").glob("*.fbx"))) == len(pc.BLEND["meshes"]) + 7
    for path in pc.refs(pc.block()):
        assert (pc.ROOT / "unreal/Unmatched/Content" / (path.removeprefix("/Game/") + ".uasset")).is_file()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--local", action="store_true", help="Also check licensed source libraries and generated assets."
    )
    cli.add_argument(
        "--approved", action="store_true", help="Require both blind reviews and the catalog entry."
    )
    cli.add_argument("--preview", action="store_true", help="Check the optional three-angle motion reel.")
    cli.add_argument(
        "--sources-only", action="store_true", help="Verify library inputs before opening UE or Blender."
    )
    args = cli.parse_args()
    if not __debug__:
        raise RuntimeError("Validation requires assertions")
    if args.sources_only:
        if args.local or args.preview or args.approved:
            cli.error("--sources-only is a separate preflight")
        check_sources()
        print("PASS TheGenie input libraries")
        return
    b, ue = pc.BLEND, report("ue5_qa_audit")
    assert b["status"] == ue["status"] == "PASS" and b["p0_count"] == ue["p0_count"] == 0
    assert b["hero"] == ue["hero"] == "TheGenie" and b["asset_id"] == ue["asset_id"] == pc.SPEC["asset_id"]
    assert b["bones"] == ue["bone_count"] == 69 and ue["root_bone"] == "root"
    assert all(
        n["welded"] == n["body_ring"] == n["head_ring"] and not n["open_edges"] for n in b["neck"].values()
    )
    assert len(b["neck"]) == 2 and b["neck"] == report("weld")
    sys.path.insert(0, str(pc.ROOT / "tools/art/acceptance"))
    import metahuman_budget

    assert b["budget"] == metahuman_budget.evaluate(pc.SPEC, b["meshes"])
    assert b["triangles_by_skin"] == b["budget"]["triangles_by_skin"]
    assert b["support"]["deck_cm"] == 21 and b["support"]["lamp_to_plume_faces"] > 0
    counts = ue["lod0_mesh_counts"]
    assert {k: r["path"] for k, r in counts.items()} == {
        m["id"]: pc.MESHES + "/" + m["mesh"] for m in pc.SPEC["modules"]
    }
    assert metahuman_budget.evaluate(pc.SPEC, counts) == ue["runtime_budget"]
    assert ue["combat_fx_slots"] == {"Pulse": ["Aura", "Pulse"], "Ash": ["Ash"]}
    assert b["armature"] == {"deform_bone_count": 69, "root_bones": ["root"]}
    assert b["finger_bones"] == 30
    assert b["meshes"]["SM_TheGenie_Pedestal"]["tris"] <= 2500
    assert len(b["relief"]) >= 7 and all(
        v["layer"] == "Relief" and v["rays"] == 48 for v in b["relief"].values()
    )
    assert not b["missing_fbx"] and len(ue["lod0_locked_meshes"]) == len(b["meshes"])
    for mesh in b["meshes"].values():
        assert not any(mesh[k] for k in ("ngons", "nan", "zero_weight", "invalid"))
    skin = report("dermal_qa")
    assert skin["valid_texels"] > 2_000_000 and skin["underarm_texels"] > 1000
    assert skin["grazing_after_projection"] < skin["grazing_before"] and skin["grazing_after_padding"] == 0
    assert skin["underarm_min_z_encoded"] >= 0.995 and skin["underarm_min_ao"] >= 0.819
    regions = skin["hand_and_foot_regions"]
    assert set(regions) == {"palms", "fingernails", "soles", "toenails"} and min(regions.values()) > 1000
    hair = report("hair")
    assert (
        hair["curves"] > 500
        and hair["library"] == "procedural_hair_node_assets.blend"
        and hair["atlas"] == 2048
    )
    for name in ("Topknot", "CourtHair", "Beard"):
        part = hair["SK_TheGenie_" + name]
        assert part["locks"] >= 300 and part["fibre_depth"]["channel"] == "FibreDepth"
        if name == "Beard":
            assert part["brow_and_lash_faces"] > 1400
    spec = pc.SPEC["animation_library"]["clips"]
    assert set(b["deck"]) == set(spec) == set(report("animation_metrics"))
    assert ue["frames_at_24fps"] == {
        ("Walk" if k == "WalkCycle" else k): v["frames"] for k, v in spec.items()
    }
    for name, source in report("animation_metrics").items():
        assert source["source"].split("/")[-1] == spec[name]["source"]
        assert source["intervals"] == spec[name]["frames"] == b["deck"][name]["samples"] - 1
    assert sum(entry["samples"] for entry in b["deck"].values()) == sum(
        v["frames"] + 1 for v in spec.values()
    )
    motion = ue["motion_readback"]
    assert motion["samples"] == sum(v["frames"] + 1 for v in spec.values()) and set(motion["clips"]) == set(
        ue["frames_at_24fps"]
    )
    for clip, row in motion["clips"].items():
        assert row["joint_count"] == 69 and row["samples"] == ue["frames_at_24fps"][clip] + 1
        assert row["max_error_cm"] < 0.12 and max(row["max_wrist_error_cm"], row["max_foot_error_cm"]) < 0.05
    assert motion["clips"]["LungeAttack"]["peak_forward_frame"] == 7
    if args.local:
        assert digest(pc.WORK / "pose_reference_cm.dat") == motion["sha256"]
    for row in b["deck"].values():
        assert row["max_prop_drift_cm"] < 0.05 and row["spout_gap_mm"] < 3
        assert row["hands_head_intersections"] == row["fork_upper_body_intersections"] == 0
        assert row["sash_intersections"] == row["vest_smoke_intersections"] == 0
        assert row["tassels_smoke_intersections"] == row["mantle_smoke_intersections"] == 0
    assert b["cloth"] == report("cloth") and b["cloth"]["moved"] > 100
    assert b["deck"]["Idle"]["clearance_mm"] > 7
    assert ue["lamp_socket_verified"] and set(ue["props_verified"]) == {"Lamp", "Jewels"}
    assert ue["textures_never_stream_verified"] >= 40
    assert report("portable_qa_audit")["status"] == "PASS"
    assert ue["git_hygiene"]["protected_clean"] and ue["uasset_refs_missing"] == 0
    assert ue["lunge_contact_notify_class"] == "S08ContactAnimNotify" and ue["lunge_contact_notify_sec"] == [
        0.2917
    ]
    assert ue["relief_finish_instances"] == 12 and min(ue["prop_uv_channels"].values()) >= 3
    assert ue["scaled_height_uu"] == pc.SPEC["budgetUU"] == 87.999
    assert ue["burley_enabled"] and ue["max_socket_readback_error_cm"] <= 0.05
    for graph in ("cpd_skin", "cpd_bindings"):
        assert set(ue[graph]["cpd_indices"].values()) == {12, 13, 14}
    assert [s["id"] for s in ue["skins_verified"]] == [s["id"] for s in pc.SPEC["skins"]]
    meta = json.loads((pc.BASE / "contract/metahuman_export/metahuman_export_report.json").read_bytes())
    assert ue["lookdev_uhm_4k"] == {k: v["sha256"] for k, v in meta["native_dermis_4k"].items()}
    assert set(ue["skin_4k_bindings"]) == {"Body", "Head"}
    board = report("marmoreal_board_audit")
    assert board["status"] == "OK" and not board["saved_s08_arena"]
    assert board["board_material"].split(".")[0] == "/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard"
    assert board["world"].split(".")[0] == board["level"]
    assert board["level"] in ("/Game/S08/S08Arena", "/Game/S08/Maps/S08Arena")
    assert board["scale_neighbors_ro"] == ["KingArthur", "Medusa"] and board["camera_deg"] == 55
    diameters = board["measured_plinth_diameter_uu"]
    budgets = board["registry_budgets_uu"]
    assert budgets["TheGenie"] == ue["scaled_height_uu"]
    for neighbor in ("KingArthur", "Medusa"):
        assert (
            abs(diameters["TheGenie"] / diameters[neighbor] - budgets["TheGenie"] / budgets[neighbor])
            < 0.0001
        )
    assert board["map_sha256_before"] == board["map_sha256_after"] and board["camera"]["res"] == [3840, 2160]
    before = report("protected_before")
    assert before == ue["git_hygiene"]["checked"]
    protected_inputs.inspect(pc.ROOT, before, checkout=not args.local)
    registry = pc.REGISTRY.read_bytes()
    assert importlib.import_module("06_sync_s08_heroes_v2").updated(registry, pc.board_block()) == registry
    hashes = inputs()
    for k in pc.RENDERS:
        assert hashes[k] == ue["renders_verified"][k]["sha256"], k
        assert digest(pc.BASE / "renders/ue5" / k) == hashes[k], k
    cover = ue["art_hub_cover"]
    assert digest(pc.BASE / cover["path"]) == cover["sha256"]
    assert ue["packages"]["files"] >= ue["dependencies_inspected"] and ue["packages"]["bytes"] > 0
    if args.local:
        check_local()
        assert pc.studio_packages() == ue["packages"]
    if args.preview:
        info = report("motion_preview_audit")
        assert info["status"] == "OK" and info["studio_unchanged"]
        assert info["pose_reference_sha256"] == motion["sha256"]
        assert info["packages_sha256"] == ue["packages"]["sha256"]
        assert info["skins"] == [s["id"] for s in pc.SPEC["skins"]]
        assert info["frames"] == sum(ue["frames_at_24fps"].values()) == int(info["video"]["nb_read_frames"])
        assert info["clips"] == ue["frames_at_24fps"] and info["max_error_cm"] <= 0.15
        assert info["video"]["r_frame_rate"] == "24/1" and info["fps"] == 24
        if args.local:
            assert digest(pc.BASE / info["path"]) == info["sha256"]
    if args.approved:
        check_reviews(hashes)
        if args.local:
            macro = pc.BASE / "scratch/macro"
            manifest = json.loads((macro / "manifest.json").read_bytes())
            assert set(manifest) == set(pc.RENDERS)
            for k, v in manifest.items():
                assert v["sha256"] == hashes[k]
                for region, box in v["crops_2x"].items():
                    raw = (macro / (region + ".png")).read_bytes()
                    assert struct.unpack_from(">II", raw, 16) == (
                        2 * (box[2] - box[0]),
                        2 * (box[3] - box[1]),
                    )
    print(
        "PASS", pc.SPEC["asset_id"], len(pc.RENDERS), "renders, local", args.local, "approved", args.approved
    )


if __name__ == "__main__":
    main()
