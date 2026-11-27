"""Apply or validate the curated placements in the two live scene overlays."""

import argparse
import json

from fetch_mapkit_library import ROOT
from mapkit_library_data import LIVE, PLAYFIELD, asset_package
from mapkit_scene_data import MAPS

LAYOUT_DIR = ROOT / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"


def update(key, layout):
    props = layout["props"]
    groups = {item["id"]: group for group in ("add", "replace") for item in props[group]}
    for placements, on_field in ((LIVE[key], False), (PLAYFIELD[key], True)):
        for name, variant, location, yaw, scale in placements:
            items = props[groups.get(name, "add")]
            # The static export faces +X, while the field layout is drawn facing +Y.
            mesh = variant if variant.startswith("/Game/") else asset_package(variant)
            row = dict(id=name, mesh=mesh, loc=list(location), yawDeg=yaw + 90, scale=scale, castShadow=True)
            if on_field:
                row["onField"] = True
            index = next((i for i, item in enumerate(items) if item["id"] == name), len(items))
            items[index:index + 1] = [row]


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for key in LIVE:
        path = LAYOUT_DIR / f"{MAPS[key]['key']}.scene.layout.json"
        original = json.loads(path.read_text(encoding="utf8"))
        layout = json.loads(path.read_text(encoding="utf8"))
        update(key, layout)
        if original != layout:
            if args.check:
                raise SystemExit(f"CC0 placements diverge in {path.name}")
            path.write_text(json.dumps(layout, indent=1) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    run()
