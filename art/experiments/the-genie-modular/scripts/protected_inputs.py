"""Recognize clean text checkouts while keeping the UE before/after test byte-exact."""

import hashlib
import json
from pathlib import Path

PROJECT = "unreal/Unmatched/Unmatched.uproject"
HELPER = ".agents/skills/character-model-polish/scripts/modular_common_ue5.py"
ARENA = "unreal/Unmatched/Content/S08/S08Arena.umap"


def inspect(root, expected, *, checkout=False):
    if set(expected) != {PROJECT, HELPER, ARENA}:
        raise ValueError("Incomplete protection manifest")
    actual = {}
    for name, reference in expected.items():
        data = (root / name).read_bytes()
        actual[name] = hashlib.sha256(data).hexdigest()
        if actual[name] == reference:
            continue
        if checkout and name in (PROJECT, HELPER):
            # Only accept a *uniform* LF/CRLF conversion. Never normalize
            # the protected files, the binary map or a running build.
            lf = data.replace(b"\r\n", b"\n")
            crlf = lf.replace(b"\n", b"\r\n")
            if b"\r" not in lf and data in (lf, crlf):
                other = crlf if data == lf else lf
                if hashlib.sha256(other).hexdigest() == reference:
                    continue
        raise ValueError("Protected file changed: " + name)
    return actual


def begin():
    base = Path(__file__).resolve().parents[1]
    before = base / "work/protected_before.json"
    expected = json.loads(before.read_bytes())
    actual = inspect(base.parents[2], expected, checkout=True)
    if actual != expected:
        # Step 07 compares the exact raw SHA-256 of this checkout against
        # this record. This action runs once, before step 00 opens UE.
        before.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf-8")
    print("TheGenie protected inputs verified", len(actual))


if __name__ == "__main__":
    begin()
