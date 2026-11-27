"""Author the original Baskerville and Sherwood map surfaces and topology fixtures.

Run from a checkout with Pillow, NumPy and SciPy: python -B tools/art/map_surface/author_mapkit_boards.py
Then import with ue_import_map_surface.py --maps baskerville-manor,sherwood-forest.
"""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
from random import Random
from math import cos, sin, radians

from PIL import Image, ImageDraw, ImageFilter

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


def graph(key, spec):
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
                boardId=board_id, status="authored", uuPerPx=2/3, spaceRadiusPx=RADIUS,
                lattice=dict(width=len(spec["rows"][0]), height=len(spec["rows"])),
                zones=[dict(key=z, color=ZONES[z]) for z in sorted(counts)],
                spaces=spaces, edges=edges, cells=cells,
                summary=dict(spaces=len(spaces), edges=len(edges), zoneCellCounts=dict(sorted(counts.items())),
                             multizoneCells=sum(len(s["zones"]) > 1 for s in spaces)))


def manor_floor(draw, rng):
    rooms = [(18, 20, 664, 352, "#4F362F"), (671, 20, 1319, 352, "#49394B"),
             (18, 359, 440, 672, "#443732"), (443, 359, 1319, 672, "#423C40"),
             (18, 678, 1319, 845, "#302F31")]
    draw.rectangle((0, 0, SRC_W, SRC_H), fill="#292326")
    for x0, y0, x1, y1, base in rooms:
        draw.rectangle((x0, y0, x1, y1), fill=base, outline="#130F13", width=11)
        draw.rectangle((x0+9, y0+9, x1-9, y1-9), outline="#8F735D", width=3)
        for row, y in enumerate(range(y0+16, y1-14, 15)):
            for x in range(x0+14, x1-14, 60):
                x = max(x0+14, x-(row % 2)*23)
                end = min(x+56, x1-14)
                tone = rng.randrange(13, 32)
                draw.line((x, y, end, y), fill=(tone+28, tone+16, tone+16), width=2)
                draw.line((end, y, end, min(y+11, y1-14)), fill="#31252A")
    for x0, y0, x1, y1, fill in [(67, 48, 471, 330, "#572F36"), (897, 50, 1271, 318, "#49344F"),
                                 (112, 695, 1225, 819, "#394745")]:
        draw.rounded_rectangle((x0, y0, x1, y1), 22, fill=fill, outline="#977051", width=4)
        draw.rounded_rectangle((x0+9, y0+9, x1-9, y1-9), 16, outline="#795A54", width=2)
        for x in range(x0+28, x1-18, 24):
            for y in (y0+16, y1-16):
                draw.polygon([(x-4,y), (x,y-3), (x+4,y), (x,y+3)], fill="#AD8662")
    for x, y in [(494, 363), (639, 363), (865, 363), (132, 680), (773, 680), (1181, 680)]:
        draw.rectangle((x-35, y-8, x+35, y+8), fill="#766056", outline="#392D2B", width=2)


def forest_floor(draw, rng):
    draw.rectangle((0, 0, SRC_W, SRC_H), fill="#354334")
    for _ in range(920):
        x, y = rng.randrange(SRC_W), rng.randrange(SRC_H)
        r = rng.randrange(5, 25)
        n = rng.randrange(22, 59)
        draw.ellipse((x-r, y-r//2, x+r, y+r//2), fill=(n-1, n+9, n-3))
    stream = [(836, -10), (831, 108), (896, 218), (941, 324), (903, 418), (845, 498), (853, 590),
              (934, 677), (939, 776), (1020, 875)]
    for width, col in [(67, "#464A38"), (50, "#344945"), (32, "#466163"), (14, "#5A7270")]:
        draw.line(stream, col, width=width, joint="curve")
    for x, y in [(443, 419), (634, 446), (666, 409), (683, 467), (1045, 361)]:
        for dx, dy, r, k in [(0,0,35,1), (19,-17,25,2), (-25,18,19,3)]:
            x1, y1 = x+dx, y+dy
            draw.polygon([(x1-r,y1), (x1-r//2,y1-r//2), (x1+r//2,y1-r), (x1+r,y1+4),
                          (x1+r//3,y1+r//2), (x1-r//2,y1+r//3)], fill=("#58604D", "#6D6E56", "#424F40")[k-1])


def art(key, topo):
    forest = key == "sherwood-forest"
    image = Image.new("RGB", (SRC_W, SRC_H))
    draw = ImageDraw.Draw(image)
    rng = Random(204 if forest else 303)
    (forest_floor if forest else manor_floor)(draw, rng)
    image = image.filter(ImageFilter.GaussianBlur(1.15))
    draw = ImageDraw.Draw(image)
    for i in range(10500):
        x, y = rng.randrange(SRC_W), rng.randrange(SRC_H)
        px = image.getpixel((x, y))
        gain = rng.randint(-8, 7)
        draw.point((x, y), fill=tuple(max(0, min(255, c+gain)) for c in px))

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
        draw.ellipse(box(RADIUS-2), outline="#E7CD9E", width=3)
        if space["start"]:
            draw.text((x, y+2), str(space["start"]), fill="#252020", anchor="mm", font_size=33, stroke_width=1)
    return image, vec


def build(key, spec):
    topo = graph(key, spec)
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
