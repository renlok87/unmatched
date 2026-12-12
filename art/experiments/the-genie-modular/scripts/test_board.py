"""Runtime release guards. Run without UE in a source checkout."""

import copy
import unittest
from unittest import mock
import board_check as checks
import thegenie_contract as pc


class BoardTests(unittest.TestCase):
    def test_runtime_changes_only_geometry(self):
        high = pc.block()
        game = pc.board_block()
        assert len(pc.GAME_MESHES) == 17
        for module in pc.SPEC["modules"]:
            path = pc.MESHES + "/" + module["mesh"]
            self.assertIn(path, pc.refs(high))
            self.assertIn(pc.GAME_MESHES[module["id"]], pc.refs(game))
            self.assertNotIn(path, pc.refs(game))
        self.assertEqual(game["clips"], high["clips"])
        self.assertEqual(game["skins"], high["skins"])
        self.assertEqual([p["socketName"] for p in high["props"]], [p["socketName"] for p in game["props"]])

    def test_cook_owns_only_game_directories(self):
        for eol in (b"\n", b"\r\n"):
            row = b'+DirectoriesToAlwaysCook=(Path="/Game/PipelineCandidates/TheGenie/HPLD")'
            before = eol.join([b"other", row, b"end", b""])
            installed = checks.cook_config(before)
            self.assertEqual(installed, checks.cook_config(installed))
            self.assertEqual(4, installed.count(pc.UE.encode()))
            self.assertNotIn(b"TheGenieModular/Meshes", installed)
            self.assertTrue(
                installed.startswith(b"other" + eol + row) and installed.endswith(eol + b"end" + eol)
            )
            with self.assertRaises(AssertionError):
                checks.cook_config(installed.replace(b"Modular/Board", b"Modular/Meshes"))

    def test_reject_stale_geometry(self):
        audit = checks.report("board_unreal")
        build = checks.report("board_build")
        for field in ("runtime_sha256", "board_sha256", "packages", "motion_readback", "skins", "meshes"):
            with self.subTest(field=field):
                row = copy.deepcopy(audit)
                if field == "skins":
                    row[field]["classic"]["figure"] = 1
                elif field == "motion_readback":
                    row[field]["samples"] = 1
                elif field == "meshes":
                    row[field]["Vortex"]["triangles"] = 1
                else:
                    row[field] = "changed"
                reports = {"board_unreal": row, "board_build": build}
                with mock.patch.object(checks, "report", side_effect=reports.get), mock.patch.object(
                    pc, "board_packages", return_value=audit["packages"]
                ), self.assertRaises(AssertionError):
                    checks.gate()

    def test_reject_over_budget_even_if_all_records_match(self):
        audit = checks.report("board_unreal")
        build = checks.report("board_build")
        for key in build["triangles_including_base"]:
            build["triangles_including_base"][key] += 10000
            audit["skins"][key]["figure"] += 10000
            audit["skins"][key]["visible_triangles"] += 10000
        audit["meshes"]["Vortex"]["triangles"] += 10000
        build["meshes"]["Vortex"]["tris"] += 10000
        with mock.patch.object(
            checks, "report", side_effect={"board_unreal": audit, "board_build": build}.get
        ), mock.patch.object(pc, "board_packages", return_value=audit["packages"]), self.assertRaises(
            AssertionError
        ):
            checks.gate()


if __name__ == "__main__":
    unittest.main()
