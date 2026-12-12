"""Offline regression checks for the committed Huntsman evidence, independent of the DCC tools."""

import copy
import hashlib
import importlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sync = importlib.import_module("06_sync_s08_heroes_v2")
cook = importlib.import_module("check_cook")
optimizer = importlib.import_module("prepare_board_opt")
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

    def test_runtime_content_and_cook(self):
        self.assertEqual(sync.delivery_checksums(game_only=True), {"ue": live["delivery"]["ue"]})
        config = (sync.GAME / "Config/DefaultGame.ini").read_text("utf-8-sig").splitlines()
        dirs = {sync.ROOT + "/" + name for name in ("Animations", "Materials", "Board", "Textures")}
        self.assertNotIn(f'+DirectoriesToAlwaysCook=(Path="{sync.ROOT}/Meshes")', config)
        for directory in dirs | {"/Game/Audio"}:
            self.assertEqual(config.count(f'+DirectoriesToAlwaysCook=(Path="{directory}")'), 1)
        pack = sync.runtime(doc)
        self.assertEqual(len(pack["parts"]), 12)
        self.assertAlmostEqual(pack["forwardYawDeg"], 90.0794, places=3)
        self.assertLessEqual(pack["restMaxOffDeg"], 45)
        self.assertLessEqual(pack["keyLightScale"], 4)
        self.assertEqual({s["labelRu"] for s in pack["skins"]}, {"Лес", "Зима", "Привал"})
        self.assertEqual(
            set(pack["clips"]),
            {"Idle", "Walk", "LungeAttack", "HitReact", "DefenseBlock", "DeathSettle", "Victory"},
        )
        for path in set(sync.paths_in(pack)):
            self.assertTrue(any(path.startswith(d + "/") for d in dirs), path)
            asset = sync.GAME / "Content" / (path.removeprefix("/Game/") + ".uasset")
            self.assertTrue(asset.is_file(), asset)

    def test_board_draw_budget_and_sections(self):
        sync.verify_board()
        report = read("work/board_unreal.json")
        meshes = report["meshes"]
        board = sync.board_contract(doc)
        build = read("work/board_build.json")
        self.assertEqual(set(meshes), set(doc["meshes"]))
        self.assertEqual(len(meshes), 15)
        self.assertEqual(report["skeleton"], doc["skeleton"])
        self.assertEqual(report["socket"]["bones_count"], 69)
        self.assertLessEqual(report["socket"]["max_error_cm"], 0.0001)
        self.assertEqual(report["dependencies"]["foreign_game_references"], [])
        self.assertEqual(report["dependencies"]["packages"], live["delivery"]["ue"]["count"] + len(meshes))
        self.assertEqual(sync.runtime(doc)["clips"], sync.runtime(doc, board=False)["clips"])
        for part, m in meshes.items():
            self.assertEqual(m["lods"], 1)
            self.assertLess(m["triangles"], m["original_triangles"])
            self.assertGreaterEqual(m["triangles"], m["blender_triangles"] * 0.975)
            self.assertLessEqual(m["triangles"], m["blender_triangles"])
            self.assertEqual(m["blender_triangles"], build["meshes"][part]["triangles"])
            self.assertEqual(m["sections"], len(board["slots"][part]))
            self.assertEqual(
                board["meshes"][part], sync.ROOT + "/Board/" + Path(doc["meshes"][part]).name + "_Board"
            )
            for skin in board["materials"]:
                expected = [
                    doc["materials"][skin][part][doc["slots"][part].index(mat)] for mat in board["slots"][part]
                ]
                self.assertEqual(board["materials"][skin][part], expected)
        for skin in sync.runtime(doc)["skins"]:
            summary = report["skins"][skin["id"]]
            parts = set(meshes).difference(skin["hiddenParts"]).difference(skin["hiddenProps"])
            self.assertEqual(set(report["wardrobe"]["skins_tested"][skin["id"]]["visible"]), parts)
            total = sum(meshes[name]["triangles"] for name in parts)
            base = meshes["Pedestal"]["triangles"]
            original = sum(meshes[name]["original_triangles"] for name in parts)
            self.assertEqual(total, summary["visible_triangles"])
            self.assertEqual(total - base, summary["figure"])
            self.assertEqual(original, summary["original"])
            self.assertLessEqual(total, 45_000)
            self.assertLessEqual(base, 2_500)
            self.assertGreaterEqual(1 - total / original, 0.90)
            self.assertLessEqual(build["triangles_including_base"][skin["id"]], 45_000)

    def test_optimizer_rejects_changed_sources_before_compile(self):
        with TemporaryDirectory() as tmp, patch.object(optimizer, "ROOT", Path(tmp)):
            cached = Path(tmp) / optimizer.ARCHIVE
            cached.write_bytes(b"wrong source archive")
            with patch.object(optimizer, "toolchain") as compiler, patch.object(optimizer, "urlopen") as fetch:
                for archive in (None, cached):
                    with self.subTest(archive=archive), self.assertRaisesRegex(ValueError, "Wrong meshoptimizer"):
                        optimizer.build(archive)
                compiler.assert_not_called()
                fetch.assert_not_called()

    def test_registration_rejects_damaged_game_data(self):
        """Registration must fail even if the stored PASS and the package names are intact."""
        cases = {
            "contract/board_manifest.json": {
                "permuted face materials": lambda v: v["slots"]["Body"].reverse(),
                "missing slot": lambda v: v["slots"]["Bracers"].pop(),
                "overridden clips": lambda v: v.update(clips={}),
            },
            "work/board_clearance.json": {
                "unverified": lambda v: v.update(status="FAIL"),
                "missing interpolations": lambda v: v["interpolated_midpoints"].clear(),
                "stale mesh": lambda v: v.update(master_sha256="0" * 64),
                "garment penetration": lambda v: v["overlaps"].append("Coat"),
            },
            "work/board_build.json": {
                "missing weights": lambda v: v["meshes"]["Coat"].pop("max_bone_influences"),
                "negative weight error": lambda v: v["meshes"]["Body"].update(maximum_weight_error=-1),
                "UV channel swap": lambda v: v["meshes"]["Boots"]["uv_layers"].reverse(),
                "empty section": lambda v: v["meshes"]["Body"]["sections"].update(
                    dict.fromkeys(v["meshes"]["Body"]["sections"], 0)
                ),
                "floating boot": lambda v: v["actions"]["DeathSettle"].update(sole_min_cm=[23.0, 21.0]),
                "lost frame": lambda v: v["actions"]["WalkCycle"].update(samples=24),
                "missing FBX": lambda v: v["fbx_sha256"].pop("Beard"),
                "garment collision": lambda v: v["actions"]["Idle"]["triangle_intersections"].update(
                    {"Coat-Trousers": 1}
                ),
                "excessive total": lambda v: v["triangles_including_base"].update(classic=60_000),
            },
            "work/board_unreal.json": {
                "old report": lambda v: v.update(board_sha256="0" * 64),
                "wrong slot count": lambda v: v["meshes"]["Body"].update(sections=20),
                "oversized mesh": lambda v: v["meshes"]["Coat"].update(triangles=22567),
                "stale triangle count": lambda v: v["skins"]["winter_wolf"].update(visible_triangles=1000),
                "unbound wardrobe": lambda v: v["wardrobe"]["skins_tested"].clear(),
                "wrong module": lambda v: v["wardrobe"]["skins_tested"]["classic"]["visible"].append("WolfMantle"),
                "wrong socket": lambda v: v["socket"].update(max_error_cm=15.0),
                "wrong skeleton": lambda v: v.update(skeleton="/Game/Other/Body"),
                "wrong bind pose": lambda v: v["reference_pose"].update(max_delta_cm=2.0),
                "foreign dependency": lambda v: v["dependencies"]["foreign_game_references"].append("/Game/Other"),
            },
        }
        for file, scenarios in cases.items():
            for name, edit in scenarios.items():
                changed = read(file)
                edit(changed)
                with (
                    self.subTest(name=name),
                    patch.object(sync, "read_json", side_effect=lambda p: changed if p == file else read(p)),
                ):
                    with self.assertRaises((RuntimeError, ValueError)):
                        sync.verify_board()

    def test_board_deformation_and_contacts(self):
        build = read("work/board_build.json")
        contacts = read("work/board_clearance.json")
        self.assertEqual(build["status"], "PASS")
        self.assertEqual(build["source_sha256"], read("work/master_readback.json")["sha256"])
        self.assertEqual(contacts["master_sha256"], build["board_sha256"])
        self.assertLessEqual(build["max_bind_basis_adjustment"], 0.00002)
        portable = sync.BASE / "work/huntsman_board.blend"
        if portable.is_file():
            with portable.open("rb") as f:
                self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), build["board_sha256"])
        self.assertFalse(list((sync.BASE / "export/board").rglob("*.blend")), "Art Hub must link the studio master")
        self.assertEqual(len(set(build["fbx_sha256"].values())), 15)
        board = read("contract/board_manifest.json")
        self.assertEqual(board["fbx_sha256"], build["fbx_sha256"])
        local = sync.BASE / "export/board/fbx"
        if local.is_dir():
            from board_bind import check_fbx_surface

            for part, name in board["meshes"].items():
                path = local / (Path(name).name + ".fbx")
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), build["fbx_sha256"][part])
                check_fbx_surface(path, build["meshes"][part]["triangles"])
        self.assertEqual(build["bones"], 69)
        self.assertEqual(contacts["status"], "PASS")
        self.assertFalse(contacts["overlaps"])
        self.assertEqual(sum(contacts["samples"].values()), 423)
        self.assertEqual(sum(contacts["interpolated_midpoints"].values()), 208)
        self.assertEqual(set(build["actions"]), set(doc["clips"]))
        for part, row in build["meshes"].items():
            self.assertEqual(row["triangles"], sum(row["sections"].values()))
            self.assertEqual(row.get("zero_weight_verts", 0), 0)
            self.assertEqual(row.get("invalid_bone_groups", 0), 0)
            self.assertLessEqual(row.get("max_bone_influences", 0), 4)
            self.assertEqual(row["nan_verts"] + row["nonfinite_uv"], 0)
            self.assertEqual(row["uv_layers"], blender["meshes"][Path(doc["meshes"][part]).name]["uv_layers"])
        for row in build["actions"].values():
            self.assertFalse(any(row["triangle_intersections"].values()))
            self.assertLessEqual(row["max_sole_radius_cm"], 51.3)
            self.assertTrue(all(abs(z - 21) < 0.01 for z in row["sole_min_cm"] + row["sole_max_cm"]))
            self.assertGreaterEqual(row["min_grounded_vertices_per_boot"], 6)
            self.assertGreaterEqual(row["grip_edge_clearance_mm"], 0)
            self.assertGreater(row["prop_min_z_cm"], 21)
        for skin, height in build["height_uu"].items():
            self.assertTrue(67.199 <= height <= 73.599, skin)

    def test_voice_delivery(self):
        voice = cook.voice_check
        voice.verify()
        report = voice.load(voice.DELIVERY / "client.json")
        self.assertEqual(report["verified_payloads"], 262)
        self.assertEqual(report["provider_history"]["by_voice"], {"Brian": 27, "George": 3, "Harry": 3})
        self.assertEqual(report["provider_history"]["selected"], 24)
        demo = report["dialogue"]
        self.assertEqual(demo["file"], "dialogue.wav")
        self.assertEqual(voice.sha((voice.DELIVERY / demo["file"]).read_bytes()), demo["sha256"])
        self.assertEqual(report["editor_tests"]["failed"], 0)
        self.assertIn("Unmatched.S08.Audio.HuntsmanVoice", report["editor_tests"]["audio"])
        for group in ("voice", "voice_bulk"):
            self.assertEqual(report["cook"][group]["files"], 24)
        self.assertEqual(set(report["languages"]), {"en", "ru"})
        mix = importlib.import_module("check_voice_mix")
        clips = {c["id"]: c for c in voice.load(voice.DELIVERY / "voice-production.json")["clips"]}
        for language, result in report["languages"].items():
            mix.validate(result, language, clips)
            self.assertEqual(result["board"], {"en": "Sarpedon", "ru": "Marmoreal"}[language])
            self.assertGreater(result["tail_seconds"], 0)
            self.assertGreater(result["min_gap_seconds"], 0)
            for key, bad_value in (("at", 0), ("id", mix.CALL), ("correlation", 0.3), ("subtitle", False)):
                with self.subTest(language=language, bad=key), self.assertRaises(ValueError):
                    bad = copy.deepcopy(result)
                    bad["signals"][1][key] = bad_value
                    mix.validate(bad, language, clips)

    def test_voice_rejects_bad_receipts(self):
        voice = cook.voice_check
        report = voice.load(voice.DELIVERY / "voice-production.json")
        ledger = voice.load(voice.DELIVERY / "credits.json")
        casting = voice.load(voice.ROOT / "tools/audio/elevenlabs_cast.json")["voices"]["HUNTSMAN"]
        for field, value in (
            ("voiceId", "other"),
            ("modelId", "other"),
            ("requestId", "unverified"),
            ("seconds", 0),
            ("importedSeconds", 0),
            ("truePeakDb", 0),
            ("pcmSha256", "invalid"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = copy.deepcopy(report)
                bad["clips"][0][field] = value
                voice.verify_receipts(bad, ledger, casting)

    def test_huntsman_audio(self):
        expected = {"CMB-LUNGE-HUNTSMAN": 3, "CMB-HIT-HUNTSMAN": 3, "CMB-BLOCK-HUNTSMAN": 2, "DTH-HUNTSMAN": 2}
        banks = read("work/soundwaves.json")["banks"]
        self.assertEqual({b["id"]: len(b["variants"]) for b in banks}, expected)
        code = (sync.GAME / "Source/Unmatched/S08/S08AudioBankData.inl").read_text("utf-8-sig").splitlines()
        registry = (sync.REPO / "docs/game-design/audio/03-sound-registry.csv").read_text("utf-8-sig").splitlines()
        hashes = set()
        for bank in banks:
            key = bank["id"]
            rows = [x for x in code if f'TEXT("{key}")' in x]
            self.assertEqual(len(rows), 1, key)
            self.assertEqual(sum(x.startswith(key + ",") for x in registry), 1, key)
            for v in bank["variants"]:
                pkg = v["package"]
                self.assertIn(pkg + "." + pkg.rsplit("/", 1)[1], rows[0])
                file = sync.GAME / "Content" / (pkg.removeprefix("/Game/") + ".uasset")
                self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), v["package_sha256"])
                self.assertLessEqual(v["max_delta_lsb"], 1)
                self.assertAlmostEqual(v["samples"] / 48000, v["ue_seconds"], places=5)
                self.assertLessEqual(v["true_peak_4x_db"], -1.0)
                self.assertLessEqual(abs(v["m_max"] - bank["target_m_max"]), 1.0)
                hashes.add(v["ue_pcm_sha256"])
        self.assertEqual(len(hashes), 10)

    def test_packaged_gameplay_evidence(self):
        report = read("gameplay/verification.json")
        shots = read("gameplay/captures.json")
        capture_text = (sync.BASE / "gameplay/captures.json").read_text("utf-8")
        self.assertEqual(hashlib.sha256(capture_text.encode()).hexdigest(), report["captures_json_sha256_lf"])
        self.assertEqual(report["model"], live["delivery"]["ue"])
        self.assertEqual(report["clean_match"]["total_frames"], 33)
        self.assertEqual(report["with_local_scenery"]["total_frames"], 33)
        self.assertEqual(report["clean_match"]["ordinary_model"], "AM_Huntsman_Idle")
        self.assertEqual(report["clean_match"]["fx"], report["with_local_scenery"]["fx"])
        self.assertTrue(report["negative_controls"]["original_capture_without_hash_rejected"])
        self.assertEqual(len(report["negative_controls"]["trace_changes_rejected_in_memory"]), 14)
        self.assertEqual(sum(len(row["frames_bgra_sha256"]) for row in shots.values()), 33)
        self.assertEqual(report["clean_editor_tests"]["failed"], 0)
        self.assertEqual(report["clean_editor_tests"]["notRun"], 0)
        self.assertEqual(report["packaged_soundwaves"], 10)
        # This is the original, pre-voice cook report.
        expected = cook.required_files(sync.GAME, with_voice=False)
        self.assertEqual(len(expected["board_bulk"]), 4)
        for group, paths in expected.items():
            section = report["cook"][group]
            self.assertEqual(section["files"], len(paths), group)
            self.assertGreater(section["compressed_bytes"], 0, group)
            self.assertRegex(section["sha256"], r"^[a-f0-9]{64}$")
        self.assertEqual(set(shots), {"forest", "winter", "hearth", "contact", "ash", "legacy"})
        required = {"Idle", "Walk", "LungeAttack", "HitReact", "DefenseBlock", "DeathSettle", "Victory"}
        for tag in ("forest", "winter"):
            self.assertEqual(set(shots[tag]["poses"]), required)
            self.assertEqual(shots[tag]["poses"]["LungeAttack"], 7)
            self.assertEqual(len(shots[tag]["frames_bgra_sha256"]), 14)
            for key in ("with_local_scenery", "clean_match"):
                board = report[key]["boards"][shots[tag]["board"]]
                self.assertEqual(board["id"], shots[tag]["boardId"])
                self.assertEqual(board["fighters_v2"], 6)
                self.assertEqual(board["loaded_clips"], 7)
                self.assertLess(board["max_root_delta_uu"], 0.01)
            first = shots[tag]["frames_bgra_sha256"]["bench-K1-Idle-f15-1920x1080.png"]
            clean_board = report["clean_match"]["boards"][shots[tag]["board"]]
            self.assertEqual(clean_board["idle_bgra_sha256"], first)
        self.assertEqual(shots["hearth"]["skin"], "camp_hatless")
        self.assertIsNone(shots["legacy"]["skin"])
        self.assertEqual(shots["contact"]["fx"], "hit")
        self.assertEqual(shots["ash"]["fx"], "ash")
        self.assertEqual(
            set(report["images_sha256"]), {"facing.png", "marmoreal.png", "sarpedon.png", "poses.png", "fields.png"}
        )
        self.assertEqual(set(report["media_sha256"]), {"motion.mp4", "cues.wav"})
        for name, expected in (report["images_sha256"] | report["media_sha256"]).items():
            file = sync.BASE / "gameplay" / name
            self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), expected, name)

    def test_board_recording_uses_the_shipped_meshes(self):
        movie = read("work/board_motion.json")
        self.assertEqual(movie["status"], "OK")
        self.assertEqual(movie["count"], 215)
        self.assertEqual(movie["board_meshes"], read("contract/board_manifest.json")["meshes"])
        self.assertEqual(movie["board_packages"], sync.board_checksums())
        self.assertEqual(movie["master_sha256"], read("work/master_readback.json")["sha256"])
        self.assertLessEqual(movie["max_attachment_error_cm"], 0.001)
        self.assertEqual(set(movie["skins"]), set(doc["materials"]))
        self.assertEqual(set(movie["clips"]), set(doc["clips"]))
        self.assertEqual(movie["fps"], 24)
        self.assertEqual(movie["stream"]["avg_frame_rate"], "24/1")
        self.assertEqual(sum(clip["captured"] for clip in movie["timeline"]), movie["count"])
        self.assertEqual(
            sum(clip["duration"] for clip in movie["timeline"]), int(movie["stream"]["nb_read_frames"])
        )
        for clip in movie["timeline"]:
            self.assertGreaterEqual(clip["distinct"], clip["captured"] - 1, clip)
        local = sync.BASE / "export/board" / movie["movie"]
        if local.exists():
            self.assertEqual(hashlib.sha256(local.read_bytes()).hexdigest(), movie["sha256"])

    def test_game_package_has_only_optimized_geometry(self):
        report = read("gameplay/board/verification.json")
        unreal = read("work/board_unreal.json")
        self.assertEqual(report["skins"], unreal["skins"])
        self.assertEqual(report["board_packages"], unreal["delivery"])
        self.assertEqual(report["cook"]["model"]["files"], 192)
        self.assertEqual(report["cook"]["audio_bulk"]["files"], 10)
        self.assertEqual(report["cook"]["boards"]["files"], 7)
        self.assertEqual(report["cook"]["model_bulk"]["files"], 2)
        self.assertEqual(report["cook"]["audio_bulk"], read("gameplay/verification.json")["cook"]["audio_bulk"])
        self.assertFalse(report["studio_meshes_in_game"])
        sizes = report["geometry"]
        for role, paths in (("studio", doc["meshes"]), ("game", read("contract/board_manifest.json")["meshes"])):
            total = sum(
                (sync.GAME / "Content" / (p.removeprefix("/Game/") + ".uasset")).stat().st_size
                for p in paths.values()
            )
            self.assertEqual(sizes[role]["source_bytes"], total)
        for field in ("source_bytes", "cooked_raw_bytes", "cooked_compressed_bytes"):
            self.assertGreater(sizes["game"][field], 0)
            self.assertLess(sizes["game"][field], sizes["studio"][field] * 0.10)
        results = report["clean_editor_tests"]
        self.assertFalse(results["failed"] + results["notRun"] + results["inProcess"])
        self.assertTrue(any(n.startswith("Unmatched.S08.Modular.Huntsman") for n in results["tests"]))
        self.assertIn("Unmatched.S08.Audio.Huntsman", results["tests"])

    def test_gameplay_comparison_and_in_game_failures(self):
        folder = sync.BASE / "gameplay/board"
        report = read("gameplay/board/verification.json")
        self.assertEqual(
            set(report["proof_sha256"]),
            {"fields.png", "scenery.png", "poses.png", "comparison.png", "motion.mp4", "captures.json"},
        )
        for name, checksum in report["proof_sha256"].items():
            path = folder / name
            data = path.read_text(encoding="utf-8").encode() if name.endswith(".json") else path.read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), checksum, name)
        old, new = read("gameplay/captures.json"), read("gameplay/board/captures.json")
        self.assertEqual(set(old), set(new))
        self.assertEqual(sum(len(row["frames_bgra_sha256"]) for row in new.values()), 33)
        for key, row in new.items():
            for field in ("board", "boardId", "skin", "poses", "fx"):
                self.assertEqual(row[field], old[key][field])
            self.assertEqual(set(row["frames_bgra_sha256"]), set(old[key]["frames_bgra_sha256"]))
        for tag in ("forest", "winter", "hearth"):
            entry = report["comparison"][new[tag]["skin"]]
            frame = entry["frame"]
            self.assertEqual(entry["before_bgra"], old[tag]["frames_bgra_sha256"][frame])
            self.assertEqual(entry["after_bgra"], new[tag]["frames_bgra_sha256"][frame])
            self.assertNotEqual(entry["before_bgra"], entry["after_bgra"])
        for run in ("clean_match", "with_local_scenery"):
            payload = report[run]
            self.assertEqual(payload["total_frames"], 33)
            self.assertEqual(payload["ordinary_model"], "AM_Huntsman_Idle")
            self.assertEqual(set(payload["boards"]), {"Marmoreal", "Sarpedon"})
            for board in payload["boards"].values():
                self.assertEqual(board["loaded_clips"], 7)
                self.assertLess(board["max_root_delta_uu"], 0.01)
        cases = report["rejected_trace_changes"]
        self.assertIn("studio_body", cases)
        self.assertIn("missing_physics", cases)
        self.assertEqual(len(set(cases)), 16)

    def test_check_only_is_portable_and_side_effect_free(self):
        # Other artists can update unrelated rows while the UE packages are hashed.
        with TemporaryDirectory() as temp:
            registry, catalog = (Path(temp) / p.name for p in (sync.REGISTRY, sync.CATALOG))
            before = {registry: sync.REGISTRY.read_bytes(), catalog: sync.CATALOG.read_bytes()}
            for path, data in before.items():
                path.write_bytes(data)
            with (
                patch.object(sync, "REGISTRY", registry),
                patch.object(sync, "CATALOG", catalog),
                patch.object(sync, "link_previews", side_effect=AssertionError),
                patch.object(sync, "link_master", side_effect=AssertionError),
                patch.object(sync.tempfile, "NamedTemporaryFile", side_effect=AssertionError),
            ):
                sync.synchronize(check=True, approve=True)
            self.assertEqual({p: p.read_bytes() for p in Path(temp).iterdir()}, before)

    def test_failed_approval_never_updates_registry_or_exports(self):
        with (
            patch.object(sync, "verify_content"),
            patch.object(sync, "verify_local_board"),
            patch.object(sync, "delivery_checksums", return_value=live["delivery"]),
            patch.object(sync, "approval", side_effect=RuntimeError("Unreviewed render")),
            patch.object(sync, "update") as write,
            patch.object(sync, "link_previews") as previews,
            patch.object(sync, "link_master") as master,
        ):
            with self.assertRaisesRegex(RuntimeError, "Unreviewed render"):
                sync.synchronize(check=False, approve=True)
            write.assert_not_called()
            previews.assert_not_called()
            master.assert_not_called()

    def test_game_registration_is_bound_to_the_ordered_ue_readback(self):
        contract = sync.runtime(doc)
        digest = read("work/board_unreal.json")["runtime_sha256"]
        self.assertEqual(sync.board_checks.runtime_hash(contract), digest)
        self.assertEqual(sync.board_checks.runtime_hash(dict(reversed(list(contract.items())))), digest)
        contract["skins"][0]["materials"]["Body"].reverse()
        self.assertNotEqual(sync.board_checks.runtime_hash(contract), digest)

    def test_release_rejects_stale_cooked_model_or_audio(self):
        golden = cook.release_hashes()
        for group in cook.CHARACTER_GROUPS:
            with self.subTest(group=group):
                trial = copy.deepcopy(golden)
                trial[group]["sha256"] = "1" * 64
                with self.assertRaisesRegex(ValueError, group):
                    cook.check_release_hashes(trial, golden)
        # Compression ratios and packages belonging to other fighters do not
        # affect the hashes of the extracted character content.
        trial = copy.deepcopy(golden)
        trial["model"]["compressed_bytes"] += 1024
        trial["registry_sha256"] = "0" * 64
        cook.check_release_hashes(trial, golden)

    def test_required_board_surfaces(self):
        # A board boot can return code 0 with only grey stand-ins if any of these are absent.
        required = cook.board_surfaces(sync.GAME)
        self.assertEqual(len(required), 7)
        for item in required:
            asset = sync.GAME / "Content" / item
            with asset.open("rb") as stream:
                self.assertEqual(stream.read(4), bytes.fromhex("c1832a9e"), item)

    def test_cook_rejects_missing_empty_or_identical_streams(self):
        paths = cook.required_files(sync.GAME)
        rows = [
            dict(
                Filename=cook.MOUNT + name,
                Size="80",
                CompressedSize="40",
                ChunkType="BulkData" if name.endswith(".ubulk") else "ExportBundleData",
                Hash=f"0x{i:040x}",
            )
            for i, name in enumerate(sorted(set().union(*paths.values())), 1)
        ]
        result = cook.inspect_container(rows, paths)
        self.assertEqual(result["audio_bulk"]["files"], 10)
        for group in ("voice", "voice_bulk"):
            self.assertEqual(result[group]["files"], 24)
            missing = next(iter(paths[group]))
            with self.subTest(group=group), self.assertRaisesRegex(ValueError, "Missing 1 cooked"):
                cook.inspect_container([r for r in rows if r["Filename"] != cook.MOUNT + missing], paths)
        streams = [r for r in rows if r["Filename"].removeprefix(cook.MOUNT) in paths["audio_bulk"]]
        board = [r for r in rows if cook.BOARD in r["Filename"] and r["Filename"].endswith(".uasset")]
        with patch.dict(board[0], Hash=board[1]["Hash"]), self.assertRaisesRegex(ValueError, "Duplicate model"):
            cook.inspect_container(rows, paths)
        a, b = streams[:2]
        with self.assertRaisesRegex(ValueError, "Missing 1 cooked"):
            cook.inspect_container([r for r in rows if r is not a], paths)
        for override in (
            {"Size": "0"},
            {"CompressedSize": "0"},
            {"ChunkType": "ExportBundleData"},
            {"Hash": b["Hash"]},
        ):
            with self.subTest(override=override), patch.dict(a, override), self.assertRaises(ValueError):
                cook.inspect_container(rows, paths)
        with self.assertRaisesRegex(ValueError, "Authoring level"):
            cook.inspect_container(rows + [{"Filename": cook.MOUNT + cook.MODEL + "Preview.umap"}], paths)

        with self.assertRaisesRegex(ValueError, "Studio geometry"):
            cook.inspect_container(
                rows + [{"Filename": cook.MOUNT + cook.STUDIO + "SK_Huntsman_Body.uasset"}], paths
            )

    def test_bench_fixtures(self):
        for name in ("Marmoreal", "Sarpedon"):
            path = sync.GAME / "Config/Bench" / f"S08Bench{name}-Huntsman.json"
            fixture = json.loads(path.read_text("utf-8-sig"))
            state = json.loads(fixture["raw"]["data"]["gameState"]["state"])
            fighters = {f["id"]: f for f in state["fighters"]}
            self.assertEqual(len(fighters), 6)
            fighter = fighters["f-1-sk0"]
            owner = fighters["f-1-hero"]
            self.assertEqual(
                (fighter["name"], fighter["heroSlug"], fighter["type"]), ("Huntsman", "little-red", "MINION")
            )
            self.assertIn(fighter["id"], owner["sidekickIds"])
            self.assertEqual(owner["ownerId"], fighter["ownerId"])
            self.assertEqual(owner["name"], "Little Red")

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
