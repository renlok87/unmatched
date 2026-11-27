"""Compare Soho's author graph, fixture, and optional captured Board/match data."""
import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
GRAPH = REPO / "docs/art-pipeline/map-kits/soho/soho.graph.json"
FIXTURE = REPO / "backend/prisma/fixtures/boards/soho.topology.json"
ROUTES = {
    "market": "SO01 SO10 SO11 SO12 SO13 SO14 SO15 SO16 SO29".split(),
    "warehouse": "SO01 SO02 SO03 SO04 SO05 SO06 SO07 SO08 SO09 SO29".split(),
    "quay": "SO01 SO17 SO18 SO19 SO20 SO21 SO22 SO23 SO24 SO25 SO29".split(),
}


def normalized(lattice, spaces, edges):
    return {
        "lattice": [lattice["width"], lattice["height"]],
        "spaces": sorted(
            [s["id"], s["x"], s["y"], [s["layout"]["x"], s["layout"]["y"]], sorted(s["zones"]), s.get("start")]
            for s in spaces
        ),
        "edges": sorted(sorted(edge) for edge in edges),
    }


def from_cells(board):
    cells = board["cells"]
    if cells and isinstance(cells[0], list):
        cells = [cell for row in cells for cell in row]
    playable = [cell for cell in cells if cell.get("spaceId")]
    by_xy = {(cell["x"], cell["y"]): cell["spaceId"] for cell in playable}
    if len(by_xy) != len(playable):
        raise ValueError("Duplicate playable position")
    edges = set()
    for cell in playable:
        a = cell["spaceId"]
        for link in cell["links"]:
            b = by_xy[link["x"], link["y"]]
            if (a, b) in edges:
                raise ValueError(f"Duplicate link {a} → {b}")
            edges.add((a, b))
    if edges != {(b, a) for a, b in edges}:
        raise ValueError("Asymmetric links")
    return normalized(board, [dict(cell, id=cell["spaceId"]) for cell in playable],
                      [(a, b) for a, b in edges if a < b])


def route_checks(data):
    links = {s[0]: set() for s in data["spaces"]}
    for a, b in data["edges"]:
        links[a].add(b)
        links[b].add(a)
    assert len(links) == 29 and len(data["edges"]) == 36

    def shortest(start, blocked=None):
        paths = {start: [[start]]}
        todo = deque([start])
        while todo:
            a = todo.popleft()
            for b in sorted(links[a] - {blocked}):
                if b not in paths:
                    paths[b] = []
                    todo.append(b)
                if not paths[b] or len(paths[b][0]) == len(paths[a][0]) + 1:
                    paths[b].extend(p + [b] for p in paths[a])
        return paths

    home, away = shortest("SO01"), shortest("SO29")
    assert home["SO29"] == [ROUTES["market"]]
    assert shortest("SO01", "SO13")["SO29"] == [ROUTES["warehouse"]]
    lengths = {}
    for name, route in ROUTES.items():
        assert all(b in links[a] for a, b in zip(route, route[1:]))
        lengths[name] = len(route) - 1
    assert lengths == {"market": 8, "warehouse": 9, "quay": 10}
    for outlet in (home, away):
        assert len(outlet["SO13"][0]) - 1 == 4
        assert len(outlet["SO21"][0]) - 1 == 5
        assert sum(2 <= len(path[0]) <= 3 for path in outlet.values()) == 6
    control = shortest("SO26")
    assert control["SO12"] == [["SO26", "SO12"]]
    assert control["SO11"] == [["SO26", "SO12", "SO11"]]
    return {"routeLengths": lengths, "blockedCrossing": 9, "crossingFromStarts": [4, 4],
            "wharfFromStarts": [5, 5], "reachableWithinTwo": [6, 6], "diagonalControl": [1, 2]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path)
    parser.add_argument("--match", type=Path, action="append", default=[])
    args = parser.parse_args()
    graph = json.loads(GRAPH.read_bytes())
    fixture = json.loads(FIXTURE.read_bytes())
    data = normalized(graph["lattice"], graph["spaces"], graph["edges"])
    assert data == normalized(fixture["lattice"], fixture["spaces"], fixture["edges"])
    assert data == from_cells({**fixture["lattice"], "cells": fixture["cells"]})
    compared = ["source", "fixture-spaces", "fixture-cells"]
    for path in ([args.board] if args.board else []) + args.match:
        item = json.loads(path.read_bytes())
        assert data == from_cells(item), f"{path}: graph drift"
        compared.append(path.name)
    print(json.dumps({
        "sourceSha256": sha256(GRAPH.read_bytes()).hexdigest(),
        "fixtureSha256": sha256(FIXTURE.read_bytes()).hexdigest(),
        "normalizedGameplaySha256": sha256(json.dumps(data, separators=(",", ":"), sort_keys=True).encode()).hexdigest(),
        "compared": compared,
        **route_checks(data),
    }, indent=2))


if __name__ == "__main__":
    main()
