"""Fetch the CC0 models used by the two board scenes and verify provider checksums."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIBRARY = ROOT / "art/pipeline-candidates/ASSET-MAPKIT-CC0/20261127-polyhaven"
CATALOG = HERE / "mapkit_polyhaven.json"
LIBRARY_ASSETS = {
    "baskerville-manor": (
        "GothicCabinet_01", "GothicCommode_01", "wooden_bookshelf_worn",
        "gothic_coffee_table", "Chandelier_03", "fancy_picture_frame_02", "large_iron_gate", "ArmChair_01",
        "ClassicConsole_01", "arched_entry_door", "sofa_03", "WoodenChair_01", "vintage_grandfather_clock_01",
        "stone_garden_fountain",
    ),
    "sherwood-forest": (
        "tree_small_02", "fern_02", "shrub_02", "dead_tree_trunk_02", "tree_stump_01",
        "rock_moss_set_01", "stone_fire_pit", "wooden_crate_02", "pine_roots", "root_cluster_02",
        "rock_face_02", "grass_medium_02", "moss_01",
    ),
}
EMBEDDED_ASSETS = {
    "arched_entry_door": (
        "https://www.innerscene.com/tools/library/3d-parts/arch-arched-entry-door-1c4aca9b",
        "https://files.innerscene.com/library/arch-arched-entry-door-1c4aca9b/0f76749c54d7e5e5bff1/arched-entry-door.glb",
        "arched-entry-door.glb", "361f85640de25d441c04f5075694bbff", 991588,
    ),
    "stone_garden_fountain": (
        "https://mint.gg/free-3d-models/stone-garden-fountain",
        "https://cdn.mint.gg/owned-artifacts/27f47c5ad78a138bd48c16f0c6d3c4dab7b22b1e46e916f840cc876d43daf695",
        "stone-garden-fountain.glb", "72908b4d01e6a821b9ca9d59d8d69c80", 4416480,
    ),
}
ALPHA_MAPS = dict.fromkeys(("fern_02", "shrub_02", "grass_medium_02", "moss_01"), "Alpha")
ALPHA_MAPS["tree_small_02"] = "leaves_alpha"
ALPHA_MAPS["sofa_03"] = "opacity"
ALPHA_MAPS["vintage_grandfather_clock_01"] = "Alpha"


def request(url):
    return urlopen(Request(url, headers={"User-Agent": "Unmatched local CC0 art import"}), timeout=45)


def source_record(pair):
    slug, board = pair
    if slug in EMBEDDED_ASSETS:
        page, url, file, checksum, size = EMBEDDED_ASSETS[slug]
        return slug, dict(board=board, asset=page, resolution="embedded", gltf=file,
                          files={file: dict(url=url, md5=checksum, size=size)})
    with request(f"https://api.polyhaven.com/files/{slug}") as response:
        metadata = json.load(response)
    level = "1k" if slug in {"tree_small_02", "shrub_02", "fern_02", "grass_medium_02", "moss_01"} else "2k"
    model = metadata["gltf"][level]["gltf"]
    entry = dict(url=model["url"], md5=model["md5"], size=model["size"])
    files = {Path(urlsplit(model["url"]).path).name: entry}
    files.update({name: {k: value[k] for k in ("url", "md5", "size")}
                  for name, value in model.get("include", {}).items()})
    if slug == "tree_small_02":
        blend = metadata["blend"][level]["blend"]
        files[Path(urlsplit(blend["url"]).path).name] = {k: blend[k] for k in ("url", "md5", "size")}
    record = dict(board=board, asset=f"https://polyhaven.com/a/{slug}", resolution=level,
                  gltf=next(iter(files)), files=files)
    if slug in ALPHA_MAPS:
        alpha = metadata[ALPHA_MAPS[slug]][level]["png"]
        name = f"textures/{Path(urlsplit(alpha['url']).path).name}"
        files[name] = {k: alpha[k] for k in ("url", "md5", "size")}
        record["alpha"] = name
    return slug, record


def acquire(item):
    slug, name, record = item
    path = LIBRARY / "source" / slug / name
    source_root = (LIBRARY / "source" / slug).resolve()
    if slug in EMBEDDED_ASSETS:
        approved_url = record["url"] == EMBEDDED_ASSETS[slug][1]
    else:
        approved_url = urlsplit(record["url"]).hostname == "dl.polyhaven.org"
    if not path.resolve().is_relative_to(source_root) or not approved_url:
        raise ValueError(f"Unexpected source for {slug}/{name}")
    if path.is_file() and md5(path.read_bytes()).hexdigest() == record["md5"]:
        return
    with request(record["url"]) as response:
        data = response.read()
    if len(data) != record["size"] or md5(data).hexdigest() != record["md5"]:
        raise ValueError(f"Download checksum mismatch: {slug}/{name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(path.suffix + ".download")
    staging.write_bytes(data)
    staging.replace(path)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="record the current official files before downloading")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=6) as pool:
        if args.record:
            records = dict(pool.map(source_record, ((slug, board) for board, slugs in LIBRARY_ASSETS.items() for slug in slugs)))
            head = '{\n "license": "CC0-1.0",\n "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",\n "assets": {\n'
            lines = ("  " + json.dumps(slug) + ": " + json.dumps(record) for slug, record in records.items())
            CATALOG.write_text(head + ",\n".join(lines) + "\n }\n}\n", encoding="utf8", newline="\n")
        else:
            records = json.loads(CATALOG.read_text(encoding="utf8"))["assets"]
        files = [(slug, name, entry) for slug, record in records.items() for name, entry in record["files"].items()]
        for _ in pool.map(acquire, files):
            pass
    print(f"Verified {len(files)} files for {len(records)} CC0 models")


if __name__ == "__main__":
    run()
