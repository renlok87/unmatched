"""Compile authored map graphs and export their gameplay surface layers.

Edit lattice, zones, spaces and edges in the topology JSON, or supply --map KEY --graph PATH.
Use --check for validation only. To rebuild, render scene-field.png with build_mapkit_scenes.py,
then run this script and import with ue_import_map_surface.py --maps baskerville-manor,sherwood-forest.
Use --markers-only to render the same committed graph on transparent 4K textures for 3D terrain.
"""
import argparse
from collections import Counter, deque
from itertools import combinations
from hashlib import sha256
import json
from pathlib import Path
from math import cos, hypot, isfinite, radians, sin
import re

import numpy as np
from PIL import Image, ImageDraw

from build_map_textures import SRC_W, SRC_H, TEX, make_layers, png16
from paint_mapkit_surrounds import paint

import sys
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import write_json_atomic as _common_write_json_atomic  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
RADIUS = 51
RING_RADIUS = RADIUS + 5
START_RADIUS = RADIUS + 15
MAPS = {
    "baskerville-manor": {
        "asset": "BaskervilleManor", "title": "Baskerville Manor", "set": "cobble-and-fog",
        "grade": {"ev": -0.24, "saturation": 0.90, "lift": 1.25, "tint_lin": [1.04, 1.0, 0.95]},
    },
    "sherwood-forest": {
        "asset": "SherwoodForest", "title": "Sherwood Forest", "set": "robin-hood-vs-bigfoot",
        "grade": {"ev": -0.10, "saturation": 0.93, "lift": 1.16, "tint_lin": [1.0, 1.02, 0.93]},
    },
    "soho": {
        "asset": "Soho", "title": "Soho", "set": "cobble-and-fog",
        "grade": {"ev": -0.16, "saturation": 0.94, "lift": 1.20, "tint_lin": [1.03, 1.0, 0.97]},
    },
}
DEFAULT_MAPS = ("baskerville-manor", "sherwood-forest")


def fixture_path(key):
    return REPO / f"backend/prisma/fixtures/boards/{key}.topology.json"


def write_json(path, obj):
    _common_write_json_atomic(path, obj, indent=1, ensure_ascii=False)


def compile_graph(key, spec, graph):
    """Take positions and undirected edges as inputs. Derive the server cells and art links."""
    if graph.get("map", key) != key:
        raise ValueError(f"graph is for {graph['map']}, expected {key}")
    status = graph.get("status", "art-preview-only")
    if status not in ("authored", "art-preview-only"):
        raise ValueError(f"invalid approval status {status!r}")
    width, height = graph["lattice"]["width"], graph["lattice"]["height"]
    if any(type(n) is not int or not 2 <= n <= 50 for n in (width, height)):
        raise ValueError("lattice dimensions must be integers from 2 to 50")
    colors = {}
    for zone in graph["zones"]:
        name, color = zone["key"], zone["color"]
        if not isinstance(name, str) or not name or name in colors or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise ValueError(f"invalid or duplicate zone {name!r}")
        colors[name] = color
    spaces_by_id, ids_by_cell, centres = {}, {}, {}
    used_ids, starts = set(), set()
    for space in graph["spaces"]:
        sid, x, y = space["id"], space["x"], space["y"]
        if not isinstance(sid, str) or not sid or sid.strip() != sid or sid.casefold() in used_ids:
            raise ValueError(f"invalid or duplicate space ID {sid!r}")
        used_ids.add(sid.casefold())
        if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"{sid}: lattice position is outside {width}x{height}")
        if (x, y) in ids_by_cell:
            raise ValueError(f"{sid}: lattice position occupied by {ids_by_cell[x, y]}")
        px, py = space["layout"]["x"], space["layout"]["y"]
        if any(type(n) not in (int, float) or not isfinite(n) for n in (px, py)):
            raise ValueError(f"{sid}: expected two finite pixel coordinates")
        zones, start = space["zones"], space.get("start")
        if not isinstance(zones, list) or not zones or len(set(zones)) != len(zones) or any(z not in colors for z in zones):
            raise ValueError(f"{sid}: expected distinct declared zones")
        if start is not None:
            if type(start) is not int or not 1 <= start <= 4 or start in starts:
                raise ValueError(f"{sid}: invalid or duplicate start {start!r}")
            starts.add(start)
        margin = START_RADIUS if start else RING_RADIUS
        if not (margin <= px < SRC_W - margin and margin <= py < SRC_H - margin):
            raise ValueError(f"{sid}: marker extends outside the {SRC_W}x{SRC_H} canvas")
        ids_by_cell[x, y] = sid
        centres[sid] = (px, py)
        spaces_by_id[sid] = dict(id=sid, x=x, y=y, layout=dict(x=px, y=py), zones=zones, start=start)
    if not {1, 2}.issubset(starts):
        raise ValueError("missing duel starts 1 or 2")

    for a, b in combinations(centres, 2):
        ax, ay = centres[a]
        bx, by = centres[b]
        if hypot(ax - bx, ay - by) <= 2 * RING_RADIUS:
            raise ValueError(f"markers {a} and {b} overlap")

    edges = set()
    links = {sid: set() for sid in spaces_by_id}
    for pair in graph["edges"]:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"expected one pair of space IDs, got {pair!r}")
        a, b = pair
        if a not in links or b not in links or a == b:
            raise ValueError(f"invalid edge {a!r} to {b!r}")
        edge = tuple(sorted((a, b)))
        if edge in edges:
            raise ValueError(f"duplicate edge {a!r} to {b!r}")
        ax, ay = centres[a]
        dx, dy = centres[b][0] - ax, centres[b][1] - ay
        length_squared = dx * dx + dy * dy
        for other, (px, py) in centres.items():
            if other in edge:
                continue
            t = ((px - ax) * dx + (py - ay) * dy) / length_squared
            if 0 < t < 1 and hypot(px - ax - t * dx, py - ay - t * dy) < RING_RADIUS:
                raise ValueError(f"edge {a}-{b} passes through marker {other}")
        edges.add(edge)
        links[a].add(b)
        links[b].add(a)
    reached = {next(iter(spaces_by_id))}
    queue = deque(reached)
    while queue:
        for neighbour in links[queue.popleft()] - reached:
            reached.add(neighbour)
            queue.append(neighbour)
    if reached != spaces_by_id.keys():
        raise ValueError(f"spaces outside the connected graph: {', '.join(sorted(spaces_by_id.keys() - reached))}")

    # The game-layer SpaceID texture assigns consecutive numbers by this order.
    spaces = [dict(spaces_by_id[sid], links=sorted(links[sid])) for sid in sorted(spaces_by_id)]
    cells = []
    for y in range(height):
        for x in range(width):
            sid = ids_by_cell.get((x, y))
            if sid is None:
                cells.append(dict(x=x, y=y, isObstacle=True))
                continue
            space = spaces_by_id[sid]
            cell = dict(x=x, y=y, layout=space["layout"], zones=space["zones"], spaceId=sid)
            if space["start"] is not None:
                cell["start"] = space["start"]
            cell["links"] = [dict(x=spaces_by_id[n]["x"], y=spaces_by_id[n]["y"]) for n in sorted(links[sid])]
            cells.append(cell)
    counts = Counter(zone for space in spaces for zone in space["zones"])
    board_id = "c" + sha256(f"unmatched-board-topology:{key}:v1".encode()).hexdigest()[:24]
    return dict(schema="unmatched.board-topology/1", map=key, name=spec["title"], set=spec["set"],
                boardId=board_id, status=status, uuPerPx=2/3, spaceRadiusPx=RADIUS,
                lattice=dict(width=width, height=height), zones=[dict(key=z, color=colors[z]) for z in sorted(colors)],
                spaces=spaces, edges=[list(e) for e in sorted(edges)], cells=cells,
                summary=dict(spaces=len(spaces), edges=len(edges), zoneCellCounts=dict(sorted(counts.items())),
                             multizoneCells=sum(len(s["zones"]) > 1 for s in spaces)))


def wear_markers(image, ink, forest):
    key = "Ground076" if forest else "Fabric030"
    source = REPO / "art/material-library/cc0-raw" / key / f"{key}_2K-JPG_Color.jpg"
    with Image.open(source) as material:
        texture = material.convert("L").resize(image.size, Image.Resampling.LANCZOS)
    values = np.asarray(texture,dtype=np.float32)
    low, high = np.percentile(values,[5,95])
    spread = max(1,high-low)
    detail = np.clip((values-np.median(values))/spread,-.7,.7)
    weight = np.asarray(ink,dtype=np.float32)/255
    multiplier = 1+detail*weight*(.16 if forest else .13)
    colors = np.asarray(image,dtype=np.float32)
    return Image.fromarray(np.rint(colors*multiplier[...,None]).clip(0,255).astype(np.uint8))


def art(key, topo, *, technical=False, markers_only=False):
    forest = key == "sherwood-forest"
    if markers_only:
        image = Image.new("RGBA", (SRC_W, SRC_H))
    elif technical:
        image = Image.new("RGB", (SRC_W, SRC_H), "#292D35")
    else:
        source = REPO / "scraped-data/derived/maps" / key / "scene-field.png"
        with Image.open(source) as rendered:
            image = rendered.convert("RGB").resize((SRC_W, SRC_H), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    ink = Image.new("L",image.size)
    wear = ImageDraw.Draw(ink)

    positions = {s["id"]: (s["layout"]["x"], s["layout"]["y"]) for s in topo["spaces"]}
    colors = {zone["key"]: zone["color"] for zone in topo["zones"]}
    vec = dict(ring=dict(r_center_px=RADIUS, r_outer_px=RADIUS+4, width_fwhm_px=7),
               spaces=[], dividers={}, connections={}, start_diamonds=[],
               line_width=dict(core_fwhm_px=8))
    for a, b in topo["edges"]:
        p, q = positions[a], positions[b]
        vec["connections"][f"{a}-{b}"] = dict(kind="straight", polyline_px=[p, q])
        if forest and not markers_only:
            draw.line((p,q), fill="#53523A", width=43)
            draw.line((p,q), fill="#696049", width=23)
        draw.line((p,q), fill="#211F1D", width=16)
        draw.line((p,q), fill="#DAC6A4" if forest else "#D5B692", width=8)
    for space in topo["spaces"]:
        sid = space["id"]
        x, y = positions[sid]
        vec["spaces"].append(dict(id=sid, painted_px=(x, y)))
        if space["start"]:
            rr = START_RADIUS
            draw.polygon([(x-rr,y), (x,y-rr), (x+rr,y), (x,y+rr)],
                         fill="#262525", outline="#F1DDAD", width=5)
            vec["start_diamonds"].append(dict(center_px=(x,y), half_diagonal_px=rr))
        def box(r):
            return x-r, y-r, x+r, y+r
        draw.ellipse(box(RING_RADIUS), fill="#211D1C", outline="#181617", width=2)
        wear.ellipse(box(RADIUS-5),fill=255)
        zones = space["zones"]
        for index, zone in enumerate(zones):
            a, b = -90 + 360*index/len(zones), -90 + 360*(index+1)/len(zones)
            if len(zones) == 1:
                draw.ellipse(box(RADIUS-2), fill=colors[zone])
            else:
                draw.pieslice(box(RADIUS-2), a, b, fill=colors[zone])
                ray = (x + (RADIUS-2)*cos(radians(a)), y + (RADIUS-2)*sin(radians(a)))
                vec["dividers"].setdefault(sid, []).append(dict(apex_px=(x,y), end_px=ray, angle_deg=a))
        for ray in vec["dividers"].get(sid, []):
            draw.line((ray["apex_px"], ray["end_px"]), fill="#3E3731", width=4)
            wear.line((ray["apex_px"],ray["end_px"]),fill=0,width=7)
        draw.ellipse(box(RADIUS-2), outline="#E7CD9E", width=3)
        if space["start"]:
            draw.text((x, y+2), str(space["start"]), fill="#252020", anchor="mm", font_size=33, stroke_width=1)
            wear.ellipse((x-13,y-14,x+13,y+18),fill=0)
    if markers_only:
        colored = wear_markers(image.convert("RGB"), ink, forest)
        colored.putalpha(image.getchannel("A"))
        return colored, vec
    return (image if technical else wear_markers(image, ink, forest)), vec


def build_markers(key, spec, topo, fixture_sha):
    image, _ = art(key, topo, markers_only=True)
    path = REPO / "scraped-data/derived/maps" / key / f"T_{spec['asset']}_Map_Markers_4K.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    image.resize((TEX, TEX), Image.Resampling.LANCZOS).save(path)
    write_json(path.with_suffix(".json"),
               dict(schema="unmatched.map-markers-manifest/1", map=key, fixtureSha256=fixture_sha,
                    sha256=sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size,
                    width=TEX, height=TEX, format="PNG RGBA8 sRGB"))
    print(f"{key}: {path.name} ({len(topo['spaces'])} spaces, {len(topo['edges'])} edges)", flush=True)


def build(key, spec, topo, *, technical=False):
    image, vec = art(key, topo, technical=technical)
    source_rel = f"scraped-data/derived/maps/{key}/authored-field.png"
    source = REPO / source_rel
    source.parent.mkdir(parents=True, exist_ok=True)
    image.save(source)
    image.resize((384, 249), Image.Resampling.LANCZOS).save(source.with_name("authored-thumb.png"))
    if key in DEFAULT_MAPS:
        paint(key, source.with_name("authored-surround.png"))
    topo["source"] = dict(image=source_rel, sha256=sha256(source.read_bytes()).hexdigest(),
                          size=[SRC_W, SRC_H], provenance={"kind": "authored"})
    if technical:
        topo["source"]["provenance"]["stage"] = "technical"
    if key == "soho":
        write_json(source.with_name("soho.vector-layer.json"), vec)
    layers = make_layers(vec)
    images = {"BC": image.resize((TEX, TEX), Image.Resampling.LANCZOS), "GameMask": Image.fromarray(layers["mask8"])}
    outputs = {}
    for layer, suffix, fmt in (("bc", "BC", "RGB8 sRGB"), ("mask", "GameMask", "Gray8 linear"),
                               ("sdf", "GameSDF", "RGBA16 linear"), ("id", "SpaceID", "Gray16 linear")):
        path = source.with_name(f"T_{spec['asset']}_Map_{suffix}_4K.png")
        if suffix in images:
            images[suffix].save(path)
        else:
            path.write_bytes(png16.encode_png(layers["sdf16" if layer == "sdf" else "ids"]))
        outputs[layer] = dict(path=path.relative_to(REPO).as_posix(), sha256=sha256(path.read_bytes()).hexdigest(),
                              bytes=path.stat().st_size, width=TEX, height=TEX, format=f"PNG {fmt}")
    write_json(Path(__file__).with_name(f"manifest.{key}.json"),
               dict(schema="unmatched.map-surface-manifest/1", map=key, inputs={"image": topo["source"]},
                    k1={"grade_b_c": spec["grade"]}, outputs=outputs))
    write_json(fixture_path(key), topo)
    print(f"{key}: {topo['boardId']} ({len(topo['spaces'])} spaces, {len(topo['edges'])} edges)", flush=True)



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", action="append", choices=MAPS, help="map key (default: Baskerville and Sherwood)")
    parser.add_argument("--graph", type=Path, help="read explicit graph values from a JSON file for one selected map")
    parser.add_argument("--check", action="store_true", help="validate graph data without rendering or writing files")
    parser.add_argument("--technical", action="store_true", help="render Soho's technical field without scene artwork")
    parser.add_argument("--markers-only", action="store_true", help="export transparent board markers from committed topology")
    args = parser.parse_args(argv)
    keys = args.map or DEFAULT_MAPS
    if args.technical and (keys != ["soho"] or args.markers_only):
        parser.error("--technical requires --map soho without --markers-only")
    if args.graph and (not args.map or len(args.map) != 1):
        parser.error("--graph requires exactly one --map")
    if args.markers_only and args.graph:
        parser.error("--markers-only reads the committed topology used by GameMask")
    compiled = []
    for key in keys:
        source = args.graph or (
            REPO / "docs/art-pipeline/map-kits/soho/soho.graph.json" if key == "soho" else fixture_path(key)
        )
        try:
            fixture = source.read_bytes()
            graph = json.loads(fixture.decode("utf-8"))
            topo = compile_graph(key, MAPS[key], graph)
            if (args.check or args.markers_only) and not args.graph:
                if key == "soho":
                    fixture = fixture_path(key).read_bytes()
                    graph = json.loads(fixture.decode("utf-8"))
                drift = [field for field, value in topo.items() if graph.get(field) != value]
                if drift:
                    raise ValueError(f"generated fields are out of sync: {', '.join(drift)}")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            parser.error(f"{source}: {exc}")
        compiled.append((key, topo, fixture))
    for key, topo, fixture in compiled:
        if args.check:
            print(f"{key}: {len(topo['spaces'])} spaces, {len(topo['edges'])} edges, graph valid")
        elif args.markers_only:
            build_markers(key, MAPS[key], topo, sha256(fixture).hexdigest())
        else:
            build(key, MAPS[key], topo, technical=args.technical)


if __name__ == "__main__":
    main()
