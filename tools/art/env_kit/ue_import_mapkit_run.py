"""Import a map kit from a verified EnvKit build report with standard project settings."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
tool_dir = str(Path(__file__).resolve().parent)
if tool_dir not in sys.path:
    sys.path.insert(0, tool_dir)

import ue_import_env_kit as env_kit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path, help="Directory containing export/ and reports/build-report.json")
    parser.add_argument("--mesh", action="append", default=[], help="Import only the named SM_Env_ mesh packages")
    parser.add_argument("--report", type=Path, help="Write the check or import result here")
    parser.add_argument("--check", action="store_true", help="Check source bytes without opening Unreal")
    args = parser.parse_args(argv)
    run = args.run.resolve()
    report = json.loads((run / "reports/build-report.json").read_text(encoding="utf-8"))
    if report.get("schema") != env_kit.REPORT_SCHEMA or not report.get("assets"):
        raise ValueError("Expected a non-empty EnvKit build report")

    assets = report["assets"]
    if args.mesh:
        wanted = set(args.mesh)
        assets = {ident: item for ident, item in assets.items() if item["ue"]["mesh"] in wanted}
        missing = wanted - {item["ue"]["mesh"] for item in assets.values()}
        if missing:
            raise ValueError(f"No build report entries for: {', '.join(sorted(missing))}")

    kit = {}
    two_sided = set()
    for asset_id, asset in assets.items():
        ue = asset["ue"]
        folder = ue["folder"].removesuffix("/")
        name = ue["mesh"].removeprefix("SM_Env_")
        if not re.fullmatch(r"/Game/EnvKit/[A-Za-z0-9_]+", folder):
            raise ValueError(f"{asset_id}: expected a board folder under /Game/EnvKit")
        if (not re.fullmatch(r"[A-Za-z0-9_]+", name) or ue["mesh"] != f"SM_Env_{name}"
                or ue["material_instance"] != f"MI_Env_{name}" or name in kit):
            raise ValueError(f"{asset_id}: invalid or duplicate EnvKit asset name")
        target = asset["target"]
        kit[name] = (folder.rsplit("/", 1)[-1], asset_id, (target["dimension"], target["uu"]))
        if asset.get("two_sided"):
            two_sided.add(name)

    env_kit.KIT = kit
    env_kit.MATERIAL_OF = {}
    env_kit.TEXTURE_KEYS_OF = {}
    env_kit.TWO_SIDED = two_sided
    options = ["--run", str(run), "--no-look", "--require-verified"]
    if args.report:
        options.extend(("--report", str(args.report.resolve())))
    if args.check:
        options.append("--check")
    return env_kit.main(options)


if __name__ == "__main__":
    if main():
        raise RuntimeError("Map kit import did not pass. Inspect the EnvKit import report.")
