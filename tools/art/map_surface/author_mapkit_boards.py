"""Author the Baskerville and Sherwood art previews and their offline display fixtures.

Render scene-field.png with build_mapkit_scenes.py first. Then, using Pillow, NumPy and SciPy: python -B tools/art/map_surface/author_mapkit_boards.py
Then import with ue_import_map_surface.py --maps baskerville-manor,sherwood-forest.
"""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
from math import cos, sin, radians

import numpy as np
from PIL import Image, ImageDraw

from build_map_textures import SRC_W, SRC_H, TEX, make_layers, png16
from paint_mapkit_surrounds import paint

REPO = Path(__file__).resolve().parents[3]
RADIUS = 51
ZONES = {
    "yellow": "#DBBB6A", "violet": "#AA87CC", "blue": "#6AADD2",
    "green": "#7BB276", "brown": "#C48764", "orange": "#E99742",
}
MAPS = {
    "baskerville-manor": {
        "asset": "BaskervilleManor", "title": "Baskerville Manor", "set": "cobble-and-fog",
        "rows": ("AABBCD", "AA.BCD", "A.EECD", "FF.EGG", ".FFFFG"),
        "x": (122, 339, 552, 775, 990, 1211),
        "y": (112, 274, 433, 592, 754),
        "zones": {"A": ["yellow"], "B": ["yellow", "blue"], "C": ["violet"],
                  "D": ["violet", "brown"], "E": ["blue"], "F": ["green"], "G": ["brown"]},
        "chains": (
            "00 10 20 30 40 50", "01 11", "31 41 51", "02", "22 32 42 52",
            "03 13", "33 43 53", "14 24 34 44 54",
            "00 01 02 03", "10 11", "30 31 32 33 34", "40 41 42",
            "50 51 52 53 54", "13 14", "43 44",
        ),
        "starts": ("01", "52"),
        "grade": {"ev": -0.24, "saturation": 0.90, "lift": 1.25, "tint_lin": [1.04, 1.0, 0.95]},
    },
    "sherwood-forest": {
        "asset": "SherwoodForest", "title": "Sherwood Forest", "set": "robin-hood-vs-bigfoot",
        "rows": (".AAB..", "AAABBB", "AC..DB", "CC.DDE", ".CCDEE"),
        "x": (121, 319, 544, 766, 975, 1191),
        "y": (103, 265, 430, 596, 759),
        "zones": {"A": ["green"], "B": ["yellow"], "C": ["brown"], "D": ["green", "orange"], "E": ["orange"]},
        "chains": (
            "10 20 30 41 51", "01 11 21 31 41", "02 12", "42 52",
            "03 13", "33 43 53", "14 24 34 44 54", "01 02 03",
            "10 11", "20 21", "30 31", "02 13 14", "31 42 43",
            "51 52 53 54", "33 34", "43 44", "12 13",
        ),
        "starts": ("01", "54"), "jitter": True,
        "grade": {"ev": -0.10, "saturation": 0.93, "lift": 1.16, "tint_lin": [1.0, 1.02, 0.93]},
    },
}


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def preview_graph(key, spec):
    """Lay out marks for offline camera tests while gameplay uses verified board data."""
    coords = {}
    for y, row in enumerate(spec["rows"]):
        for x, role in enumerate(row):
            if role == ".":
                continue
            jx = (18, -12, 31, -16, 6)[(2 * x + y) % 5] if spec.get("jitter") else 0
            jy = (-11, 11, -24, 15, 0)[(x + 2 * y) % 5] if spec.get("jitter") else 0
            coords[f"{x}{y}"] = dict(x=x, y=y, layout=dict(x=spec["x"][x] + jx, y=spec["y"][y] + jy),
                                     zones=spec["zones"][role])
    seen = defaultdict(set)
    links = set()
    for chain in spec["chains"]:
        for a, b in pairwise(chain.split()):
            assert a in coords and b in coords and a != b
            links.add(tuple(sorted((a, b))))
            seen[a].add(b)
            seen[b].add(a)
    queue = deque([spec["starts"][0]])
    connected = set(queue)
    while queue:
        for b in seen[queue.popleft()] - connected:
            connected.add(b)
            queue.append(b)
    assert connected == coords.keys(), f"{key}: isolated nodes {coords.keys() - connected}"
    start = {p: i for i, p in enumerate(spec["starts"], 1)}
    # IDs sort in the same order as the encoded space-ID texture.
    ids = {p: f"{spec['asset'][0]}{i:02}" for i, p in enumerate(coords, 1)}
    spaces = [dict(id=ids[p], **c, start=start.get(p), links=sorted(ids[q] for q in seen[p]))
              for p, c in coords.items()]
    edges = sorted(sorted((ids[a], ids[b])) for a, b in links)
    cells = []
    for y, row in enumerate(spec["rows"]):
        for x, role in enumerate(row):
            p = f"{x}{y}"
            if role == ".":
                cells.append(dict(x=x, y=y, isObstacle=True))
                continue
            cell = {**coords[p], "spaceId": ids[p]}
            if p in start:
                cell["start"] = start[p]
            cell["links"] = [dict(x=coords[q]["x"], y=coords[q]["y"]) for q in sorted(seen[p], key=ids.get)]
            cells.append(cell)
    counts = Counter(z for s in spaces for z in s["zones"])
    board_id = "c" + sha256(f"unmatched-board-topology:{key}:v1".encode()).hexdigest()[:24]
    return dict(schema="unmatched.board-topology/1", map=key, name=spec["title"], set=spec["set"],
                boardId=board_id, status="art-preview-only", uuPerPx=2/3, spaceRadiusPx=RADIUS,
                lattice=dict(width=len(spec["rows"][0]), height=len(spec["rows"])),
                zones=[dict(key=z, color=ZONES[z]) for z in sorted(counts)],
                spaces=spaces, edges=edges, cells=cells,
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


def art(key, topo):
    forest = key == "sherwood-forest"
    source = REPO / "scraped-data/derived/maps" / key / "scene-field.png"
    with Image.open(source) as rendered:
        image = rendered.convert("RGB").resize((SRC_W, SRC_H), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    ink = Image.new("L",image.size)
    wear = ImageDraw.Draw(ink)

    positions = {s["id"]: tuple(s["layout"].values()) for s in topo["spaces"]}
    vec = dict(ring=dict(r_center_px=RADIUS, r_outer_px=RADIUS+4, width_fwhm_px=7),
               spaces=[], dividers={}, connections={}, start_diamonds=[],
               line_width=dict(core_fwhm_px=8))
    for a, b in topo["edges"]:
        p, q = positions[a], positions[b]
        vec["connections"][f"{a}-{b}"] = dict(kind="straight", polyline_px=[p, q])
        if forest:
            draw.line((p,q), fill="#53523A", width=43)
            draw.line((p,q), fill="#696049", width=23)
        draw.line((p,q), fill="#211F1D", width=16)
        draw.line((p,q), fill="#DAC6A4" if forest else "#D5B692", width=8)
    for space in topo["spaces"]:
        sid = space["id"]
        x, y = positions[sid]
        vec["spaces"].append(dict(id=sid, painted_px=(x, y)))
        if space["start"]:
            rr = RADIUS+15
            draw.polygon([(x-rr,y), (x,y-rr), (x+rr,y), (x,y+rr)],
                         fill="#262525", outline="#F1DDAD", width=5)
            vec["start_diamonds"].append(dict(center_px=(x,y), half_diagonal_px=rr))
        def box(r):
            return x-r, y-r, x+r, y+r
        draw.ellipse(box(RADIUS+5), fill="#211D1C", outline="#181617", width=2)
        wear.ellipse(box(RADIUS-5),fill=255)
        zones = space["zones"]
        for index, zone in enumerate(zones):
            a, b = -90 + 360*index/len(zones), -90 + 360*(index+1)/len(zones)
            if len(zones) == 1:
                draw.ellipse(box(RADIUS-2), fill=ZONES[zone])
            else:
                draw.pieslice(box(RADIUS-2), a, b, fill=ZONES[zone])
                ray = (x + (RADIUS-2)*cos(radians(a)), y + (RADIUS-2)*sin(radians(a)))
                vec["dividers"].setdefault(sid, []).append(dict(apex_px=(x,y), end_px=ray))
        for ray in vec["dividers"].get(sid, []):
            draw.line((ray["apex_px"], ray["end_px"]), fill="#3E3731", width=4)
            wear.line((ray["apex_px"],ray["end_px"]),fill=0,width=7)
        draw.ellipse(box(RADIUS-2), outline="#E7CD9E", width=3)
        if space["start"]:
            draw.text((x, y+2), str(space["start"]), fill="#252020", anchor="mm", font_size=33, stroke_width=1)
            wear.ellipse((x-13,y-14,x+13,y+18),fill=0)
    return wear_markers(image,ink,forest), vec


def build(key, spec):
    topo = preview_graph(key, spec)
    image, vec = art(key, topo)
    source_rel = f"scraped-data/derived/maps/{key}/authored-field.png"
    source = REPO / source_rel
    source.parent.mkdir(parents=True, exist_ok=True)
    image.save(source)
    image.resize((384, 249), Image.Resampling.LANCZOS).save(source.with_name("authored-thumb.png"))
    paint(key, source.with_name("authored-surround.png"))
    topo["source"] = dict(image=source_rel, sha256=sha256(source.read_bytes()).hexdigest(),
                          size=[SRC_W, SRC_H], provenance={"kind": "authored"})
    write_json(REPO / f"backend/prisma/fixtures/boards/{key}.topology.json", topo)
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
    print(f"{key}: {topo['boardId']} ({len(topo['spaces'])} spaces, {len(topo['edges'])} edges)", flush=True)


if __name__ == "__main__":
    for key, spec in MAPS.items():
        build(key, spec)
