"""Offline regression checks for the committed Huntsman evidence, independent of the DCC tools."""

import copy
import hashlib
import importlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sync = importlib.import_module("06_sync_s08_heroes_v2")
read = sync.read_json
doc = read("contract/ue_manifest.json")
blender = read("work/blend_qa_audit.json")
live = read("work/ue5_qa_audit.json")


class HuntsmanRelease(unittest.TestCase):
    def test_identity_and_isolation(self):
        data = sync.DATA
        self.assertEqual(
            (doc["assetId"], doc["key"], data["ownerHeroSlug"], data["role"]),
            ("ASSET-HUNTSMAN-001", "Huntsman", "little-red", "sidekick"),
        )
        self.assertFalse(data["isHero"])
        self.assertEqual((data["WEAPON_HAND"], data["hitType"]), ("right", "BLADE"))
        for p in set(sync.paths_in(doc)) - {sync.ROOT}:
            self.assertTrue(p.startswith(sync.ROOT + "/") and ".." not in p, p)
        self.assertEqual(live["dependencies"]["foreign_game_references"], [])
        self.assertEqual(live["missing"], 0)
        self.assertTrue(live["git_hygiene"]["protected_clean"])
        self.assertEqual(live["git_hygiene"]["sha256"], read("contract/protected_sha256.json"))

    def test_anatomy_and_wardrobe(self):
        for a in (blender, live):
            self.assertEqual((a["status"], a["p0"], a["blockers"]), ("PASS", 0, []))
        self.assertEqual(blender["armature_name"], "ARM_Hero_Master")
        self.assertEqual((blender["bones_count"], live["bone_count"]), (69, 69))
        seam = blender["seam"]
        self.assertEqual(
            (seam["vertices"], seam["edges"], seam["open_edges"], seam["non_manifold"]), (92, 92, 0, 0)
        )
        self.assertAlmostEqual(blender["anatomy_height_m"], 1.84, delta=0.015)
        self.assertFalse(blender["cloth"]["post_clamp_smoothing"])
        self.assertGreater(min(blender["cloth"]["min_idle_body_clearance_mm"]), 0.0)
        expected = {"classic", "winter_wolf", "camp_hatless"}
        master = read("work/master_readback.json")
        self.assertEqual(set(master["scenes"]), expected)
        self.assertEqual(set(blender["scaled_top_uu"]), expected)
        wardrobe = live["live_skin_and_cpd_runtime_verified"]["skins_tested"]
        self.assertEqual(set(wardrobe), expected)
        for name in expected:
            self.assertTrue(67.199 <= blender["scaled_top_uu"][name] <= 73.599)
            shown = set(doc["meshes"]) - set(sync.DATA["skins"][name]["hiddenParts"])
            self.assertEqual(set(wardrobe[name]["visible"]), shown)
            self.assertEqual(set(master["scenes"][name]["visible"]), shown)
            self.assertEqual(sum(x in shown for x in ["HairUnderCap", "HairBare"]), 1)
            self.assertEqual(sum(x in shown for x in ["Coat", "ShirtVest"]), 1)

    def test_native_sources_and_shaders(self):
        mh = read("contract/metahuman_export/metahuman_export_report.json")
        self.assertEqual(mh["project"], "TempHuntsmanMH.uproject")
        self.assertTrue(mh["engine"].startswith("5.9"))
        self.assertEqual(mh["applied_constraints"], sync.DATA["anatomy"]["metahuman_constraints"])
        self.assertTrue(all(item["ok"] and item["exists"] for item in mh["exported_fbx"].values()))
        self.assertTrue(all(item["ok"] and item["exists"] for item in mh["native_lookdev_textures"].values()))
        groom = read("work/groom_metrics.json")
        self.assertEqual(groom["atlas"], [2048, 2048])
        self.assertEqual(groom["library"], "procedural_hair_node_assets.blend")
        self.assertEqual(groom["nodes"], ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"])
        self.assertGreater(min(groom["guides"].values()), 0)
        for key in ("HairBare", "HairUnderCap", "moustache", "beard", "brows", "upper_lashes"):
            self.assertGreater(groom["cards"][key], 0)
        for data in read("work/fur_metrics.json").values():
            self.assertGreater(min(data["guides"], data["cards"]), 0)
        occlusion = read("work/wardrobe_ao.json")
        self.assertEqual((occlusion["engine"], occlusion["device"], occlusion["channel"]), ("CYCLES", "OPTIX", 2))
        self.assertTrue(all(p["corners"] > 0 and 0 < p["mean"] < 1 for p in occlusion["parts"].values()))
        mats = live["materials"]
        self.assertEqual(mats["burley_profile"], "SSP_Huntsman_Skin")
        self.assertEqual(mats["shading_model"], "MSM_SUBSURFACE_PROFILE")
        self.assertEqual(mats["surface_parameters"]["Eye"]["shadow_lift"], 0)
        self.assertEqual(mats["texture_size"]["SkinDetail_Normal_DX"], [4096, 4096])
        self.assertEqual(mats["textures_never_stream_verified"], len(doc["textures"]))
        for graph in mats["master_graphs"].values():
            self.assertTrue(graph["verified_by_graph"])
            self.assertEqual(graph["cpd_indices"], {"CPD_HitTint": 12, "CPD_Dissolve": 13, "CPD_DissolveStyle": 14})

    def test_saved_wardrobe_contacts(self):
        data = read("work/prop_clearance.json")
        self.assertEqual(sync.check_clearance(), read("work/master_readback.json")["sha256"])
        self.assertEqual(sum(data["samples"].values()), 423)
        self.assertEqual(data["interpolated_midpoints"], {k: v["frames"] for k, v in blender["actions"].items()})
        rejected = copy.deepcopy(data)
        rejected["master_sha256"] = "0" * 64
        with patch.object(
            sync, "read_json", side_effect=lambda p: rejected if p == "work/prop_clearance.json" else read(p)
        ):
            with self.assertRaises(RuntimeError):
                sync.check_clearance()

    def test_motion_across_all_samples(self):
        clips = live["clips"]
        self.assertEqual(
            set(clips), {"Idle", "WalkCycle", "LungeAttack", "DefenseBlock", "HitReact", "DeathSettle", "Victory"}
        )
        self.assertEqual(clips["Idle"]["frames"], 56)
        motion = read("work/animation_metrics.json")
        for name, a in clips.items():
            b = blender["actions"][name]
            self.assertEqual((a["fps"], a["keys"], b["samples"]), (24, b["frames"] + 1, b["frames"] + 1))
            self.assertAlmostEqual(a["seconds"], b["frames"] / 24, places=5)
            self.assertIn(motion["clips"][name]["source"], motion["source"])
            for mode, tolerance in (("raw", 0.001), ("compressed", 0.02)):
                self.assertEqual(a[mode]["keys"], b["samples"])
                self.assertLess(a[mode]["sole_plane_error_cm"], tolerance)
                self.assertEqual(a[mode]["half_frames"], b["frames"])
                self.assertLess(a[mode]["interpolated_sole_error_cm"], 0.10)
                self.assertGreater(a[mode]["right_wrist_excursion_cm"], 0.02)
            self.assertGreaterEqual(b["min_grounded_vertices_per_boot"], 6)
            if name in ("LungeAttack", "WalkCycle", "DeathSettle"):
                self.assertGreater(a["compressed"]["max_heel_lift_cm"], 2.0)
            self.assertEqual(b["half_frames_checked"], a["frames"])
            self.assertLess(b["max_half_step_deg_bone_frame"][0], 25.0)
            self.assertLessEqual(b["max_sole_radius_cm"], 51.3)
            self.assertGreaterEqual(b["grip_edge_clearance_mm"], 0)
            self.assertLess(blender["animations"][name]["max_prop_drift_cm"], 0.001)
            for z in b["sole_min_cm"] + b["sole_max_cm"]:
                self.assertAlmostEqual(z, 21.0, delta=0.01)
            self.assertEqual(len(b["triangle_intersections"]), 5)
            self.assertFalse(any(b["triangle_intersections"].values()))
        hit = clips["LungeAttack"]
        self.assertEqual((hit["notify_class"], hit["contact_frame"]), ("S08ContactAnimNotify", 7))
        self.assertAlmostEqual(hit["contact_time_s"], 7 / 24, places=5)
        self.assertEqual(
            live["socket_readback"]["sockets"]["Socket_HandR_Axe"],
            {"parent_bone": "hand_r", "live_readback_error_cm": 0.0},
        )

    def test_map_and_plates(self):
        board = live["board"]
        self.assertEqual(board["board"], "Marmoreal")
        self.assertAlmostEqual(board["elevation_deg"], 55.0)
        self.assertAlmostEqual(board["board_height_uu"], 71.999, places=3)
        self.assertFalse(board["saved_s08_arena"])
        self.assertEqual(board["map_sha256_before"], board["map_sha256_after"])
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (sync.BASE / "renders").glob("*.png")}
        self.assertEqual(len(hashes), 6)
        self.assertEqual(hashes, live["sha256"])
        macro = read("work/macro_qa.json")
        self.assertEqual(macro["sha256"], hashes)
        self.assertEqual(set(x["source"] for x in macro["crops"].values()), set(hashes))
        for crop in macro["crops"].values():
            self.assertEqual((crop["sha256"], crop["zoom"]), (hashes[crop["source"]], 2))

    def test_preview_uses_the_reviewed_rig(self):
        motion = read("work/motion_preview.json")
        self.assertEqual(motion["status"], "OK")
        self.assertEqual(motion["master_sha256"], sync.check_clearance())
        self.assertEqual(set(motion["skins"]), set(sync.DATA["skins"]))
        self.assertLessEqual(motion["max_attachment_error_cm"], 0.001)
        self.assertEqual(motion["count"], sum(c["keys"] for c in live["clips"].values()))
        self.assertEqual(set(motion["clips"]), set(live["clips"]))
        self.assertEqual([part["name"] for part in motion["timeline"]], motion["clips"])
        count = 0
        for cut in motion["timeline"]:
            self.assertEqual(cut["from_frame"], count)
            self.assertEqual(cut["captured"], live["clips"][cut["name"]]["keys"])
            self.assertGreater(cut["distinct"], 0.6 * cut["captured"])
            count += cut["duration"]
        stream = motion["stream"]
        self.assertEqual((stream["width"], stream["height"], stream["avg_frame_rate"]), (1920, 1080, "24/1"))
        self.assertEqual(int(stream["nb_read_frames"]), count)
        # The optional full local drop is outside the tracked source/evidence tree.
        if (sync.BASE / "export/fbx").is_dir():
            exports = {p.stem for p in (sync.BASE / "export/fbx").glob("*.fbx")}
            self.assertEqual(
                exports,
                {e["mesh"] for e in sync.DATA["modules"]} | {"Anim_Huntsman_" + name for name in motion["clips"]},
            )
            for path, expected in (
                (sync.BASE / "export" / motion["movie"], motion["sha256"]),
                (sync.BASE / "export/huntsman_dressed_master.blend", motion["master_sha256"]),
            ):
                with path.open("rb") as f:
                    self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), expected)

    def test_local_release_and_hub(self):
        hub = read("work/art_hub.json")
        self.assertEqual((hub["fighterKey"], hub["role"], hub["approved"]), ("Huntsman", "sidekick", "approved"))
        for field in ("validated", "eligible", "wired", "masterExists", "thumb"):
            self.assertTrue(hub[field])
        self.assertFalse(hub["default"])
        self.assertEqual((hub["previews"], hub["fbx"], len(hub["skins"])), (6, 22, 3))
        self.assertEqual((hub["relevantWarnings"], hub["problems"]), ([], []))
        self.assertEqual(live["delivery"]["fbx"]["count"], hub["fbx"])
        self.assertEqual(live["delivery"]["ue"]["count"], live["dependencies"]["packages"])
        if (sync.BASE / "export/fbx").is_dir():
            self.assertEqual(sync.delivery_checksums(), live["delivery"])
            with (sync.GAME / "Content" / (doc["level"].removeprefix("/Game/") + ".umap")).open("rb") as f:
                self.assertEqual(
                    hashlib.file_digest(f, "sha256").hexdigest(),
                    read("work/motion_preview.json")["showcase_sha256"],
                )

    def test_registry_preserves_other_fighters_and_line_endings(self):
        text = sync.REGISTRY.read_bytes().decode("utf-8-sig")
        self.assertEqual(sync.registered(text, doc), text)
        before = json.loads(text)
        our = next(row for row in before["fighters"] if row["key"] == sync.KEY)
        our.pop("modular")
        other = next(row for row in before["fighters"] if row["key"] != sync.KEY)
        other["parallel_change"] = "сохранить"
        current = json.dumps(before, indent=2, ensure_ascii=False).replace("\n", "\r\n")
        actual = sync.registered(current, doc)
        our["modular"] = sync.runtime(doc)
        self.assertEqual(json.loads(actual), before)
        self.assertNotIn("\n", actual.replace("\r\n", ""))
        self.assertEqual(sync.registered(actual, doc), actual)

    def test_catalogue_requires_the_exact_reviewed_images(self):
        row = sync.approval(doc)
        text = sync.CATALOG.read_bytes().decode("utf-8-sig")
        self.assertEqual(sync.catalogued(text, row), text)
        self.assertEqual([r for r in json.loads(text)["models"] if r.get("fighterKey") == sync.KEY], [row])
        review = read("work/blind_qa.json")
        for field, bad_value in (("sha256", {}), ("score", 0.0), ("p0", 1), ("verdict", "REWORK")):
            with self.subTest(field=field):
                rejected = copy.deepcopy(review)
                rejected[field] = bad_value
                with patch.object(
                    sync, "read_json", side_effect=lambda p: rejected if p == "work/blind_qa.json" else read(p)
                ):
                    with self.assertRaises(RuntimeError):
                        sync.approval(doc)


if __name__ == "__main__":
    unittest.main()
