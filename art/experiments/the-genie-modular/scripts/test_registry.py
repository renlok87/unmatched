"""Run with python scripts/test_registry.py. These tests never write the real registry."""

import hashlib
import importlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import thegenie_contract as pc
import protected_inputs as protected

updated = importlib.import_module("06_sync_s08_heroes_v2").updated


def record():
    return {
        "key": "TheGenie",
        "isHero": True,
        "ownerHeroSlug": "the-genie",
        "artHubAssetId": "ASSET-THE-GENIE-001",
        "hitType": "MAGIC",
        "budgetUU": 87.999,
        "lungeContactFrame": 7,
        "idleSeconds": 2.5,
    }


class Registration(unittest.TestCase):
    def test_preserve_adjacent_bytes(self):
        mod = {"bodyMeshPath": pc.MESHES + "/SK_TheGenie_Body", "enabled": True}
        for eol in ("\n", "\r\n"):
            with self.subTest(eol=repr(eol)):
                prefix = '{"fighters": [  { "key":"First", "note":"Сосед {до}" },' + eol
                suffix = ',  {"key":"Last","modular": { "enabled" : false }} ]}' + eol
                for previous in (None, {**mod, "enabled": False}):
                    old = record()
                    if previous is not None:
                        old["modular"] = previous
                    source = (prefix + json.dumps(old, indent=2).replace("\n", eol) + suffix).encode()
                    target = updated(source, mod)
                    self.assertNotEqual(source, target)
                    self.assertTrue(target.startswith(prefix.encode()))
                    self.assertTrue(target.endswith(suffix.encode()))
                    self.assertEqual(json.loads(target)["fighters"][1], {**record(), "modular": mod})
                    self.assertEqual(target, updated(target, mod))
                    if eol == "\r\n":
                        self.assertNotIn(b"\n", target.replace(b"\r\n", b""))

    def test_reject_mismatched_rows(self):
        for field, value in [
            ("ownerHeroSlug", "other"),
            ("isHero", False),
            ("artHubAssetId", "other"),
            ("lungeContactFrame", 8),
            ("idleSeconds", 2),
            ("budgetUU", 88),
            ("hitType", "other"),
            ("modular", {"bodyMeshPath": "/Game/Other/SK_Body"}),
        ]:
            with self.subTest(field=field), self.assertRaises((ValueError, AssertionError)):
                updated(json.dumps({"fighters": [{**record(), field: value}]}).encode(), {"enabled": True})

    def test_reject_ambiguous_registry(self):
        for rows in ([], [record(), record()]):
            with self.subTest(matches=len(rows)), self.assertRaises(ValueError):
                updated(json.dumps({"fighters": rows}).encode(), {"enabled": True})

    def test_isolation(self):
        minimal = {
            "parts": [],
            "props": [],
            "clips": {},
            "skins": [],
            "pedestalMeshPath": pc.MESHES + "/SM_TheGenie_Pedestal",
        }
        for path in ("/Game/Other/SK_Body", pc.UE + "Extra/SK_Body", pc.UE + "/../Other/SK_Body"):
            with self.subTest(path=path), self.assertRaises(RuntimeError):
                pc.refs({**minimal, "bodyMeshPath": path})


class Protection(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.lf = b"version 1\nline 2\n"
        self.crlf = self.lf.replace(b"\n", b"\r\n")
        self.before = {}
        for name in (protected.HELPER, protected.PROJECT, protected.ARENA):
            file = self.root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(self.lf)
            self.before[name] = hashlib.sha256(self.lf).hexdigest()

    def test_checkout_does_not_relax_live_byte_check(self):
        helper = self.root / protected.HELPER
        helper.write_bytes(self.crlf)
        snapshot = protected.inspect(self.root, self.before, checkout=True)
        self.assertNotEqual(snapshot, self.before)
        self.assertEqual(helper.read_bytes(), self.crlf)
        self.assertEqual(protected.inspect(self.root, snapshot), snapshot)
        helper.write_bytes(self.lf)
        with self.assertRaises(ValueError):
            protected.inspect(self.root, snapshot)
        self.assertEqual(protected.inspect(self.root, snapshot, checkout=True), self.before)

    def test_map_bytes_text_edits_and_mixed_endings_fail(self):
        for name, data in [
            (protected.ARENA, self.crlf),
            (protected.HELPER, b"version 1\nline 2\r\n"),
            (protected.PROJECT, b"version 2\r\nline 2\r\n"),
        ]:
            with self.subTest(name=name):
                (self.root / name).write_bytes(data)
                with self.assertRaises(ValueError):
                    protected.inspect(self.root, self.before, checkout=True)
                (self.root / name).write_bytes(self.lf)
        with self.assertRaises(ValueError):
            protected.inspect(self.root, {}, checkout=True)


if __name__ == "__main__":
    unittest.main()
