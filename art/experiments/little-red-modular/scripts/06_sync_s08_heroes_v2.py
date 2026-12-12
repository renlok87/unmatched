"""Register Little Red. --approve additionally requires the signed-off set of render hashes."""

import argparse
import json
from red_registry import REGISTRY, DOCS, apply_one, modular, check_assets, fighter, transform


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    model = modular()
    print("Verified asset paths", check_assets(model))
    if not args.check:
        print("LittleRed.modular", apply_one(REGISTRY))
    if fighter(json.loads(REGISTRY.read_bytes())).get("modular") != model:
        raise ValueError("Little Red modular mismatch")
    if args.approve:
        if not args.check:
            print("Little Red approval", apply_one(DOCS, True))
        current = DOCS.read_bytes()
        if transform(current, True) != current:
            raise ValueError("Little Red approval is missing or out of date")


if __name__ == "__main__":
    main()
