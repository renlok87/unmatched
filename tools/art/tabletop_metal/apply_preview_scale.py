"""Write a separate tabletop preview registry and prove its radial footprint."""

import argparse
import json
import math
import struct
from pathlib import Path

import sys
_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402


TABLETOP_STAGE = "TabletopMetal"
CELL_RADII_UU = {"marmoreal": 42.0, "sarpedon": 42.0}
CELL_FRACTION = 0.80
MAX_SCALE_MULTIPLIER = 1.60
BUDGET_PRECISION = 1000


def positive_number(value, field):
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{field} must be positive and finite")
    return float(value)


def engine_float(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def engine_scale(budget, figure_top):
    budget = engine_float(budget)
    figure_top = engine_float(figure_top)
    if not (math.isfinite(budget) and math.isfinite(figure_top) and budget > 0 and figure_top > 0):
        raise ValueError("budgetUU and figureTopUU must be positive finite engine floats")
    return min(2.0, max(0.5, engine_float(budget / figure_top)))


def text_field(row, name):
    value = row.get(name)
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be a nonempty string without surrounding whitespace")
    return value


def indexed_rows(rows):
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON list of fighter rows")
    by_key = {}
    names = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Fighter rows must be objects")
        key = text_field(row, "key")
        name = text_field(row, "fighterName").casefold()
        text_field(row, "stage")
        if key.casefold() in by_key or name in names:
            raise ValueError(f"Duplicate fighter key or name for {key}")
        by_key[key.casefold()] = row.copy()
        names.add(name)
    return by_key


def scale_row(row, measurement):
    key = row["key"]
    if not isinstance(measurement, dict):
        raise ValueError(f"{key} measurements must be an object")
    if "fighterName" in measurement and measurement["fighterName"] != row["fighterName"]:
        raise ValueError(f"{key} measurement fighterName does not match the registry")
    body = positive_number(measurement.get("bodyRadiusUU"), f"{key}.bodyRadiusUU")
    pedestal = positive_number(measurement.get("pedestalRadiusUU"), f"{key}.pedestalRadiusUU")
    animated_body = positive_number(measurement.get("animatedBodyRadiusUU", body), f"{key}.animatedBodyRadiusUU")
    reviewed_scale = positive_number(measurement.get("maxReviewedEngineScale", 2.0), f"{key}.maxReviewedEngineScale")
    top = positive_number(row.get("figureTopUU"), f"{key}.figureTopUU")
    budget = positive_number(row.get("budgetUU"), f"{key}.budgetUU")
    low = positive_number(row.get("budgetMinUU"), f"{key}.budgetMinUU")
    high = positive_number(row.get("budgetMaxUU"), f"{key}.budgetMaxUU")
    if not low <= budget <= high:
        raise ValueError(f"{key} budgetUU falls outside its original range")

    original = engine_scale(budget, top)
    radius = max(body, animated_body, pedestal)
    limit = CELL_FRACTION * min(CELL_RADII_UU.values())
    scale_limit = min(MAX_SCALE_MULTIPLIER * original, limit / radius, reviewed_scale, 2.0)
    if scale_limit < 0.5:
        raise ValueError(f"{key} cannot fit within {limit} UU at the engine's minimum scale")
    # Round the nominal budget down, then check the engine's float32 division.
    ticks = math.floor(scale_limit * engine_float(top) * BUDGET_PRECISION)
    adjusted = ticks / BUDGET_PRECISION
    if adjusted > 0 and engine_scale(adjusted, top) > scale_limit:
        adjusted = (ticks - 1) / BUDGET_PRECISION
    if adjusted <= 0:
        raise ValueError(f"{key} cannot fit at the requested budget precision")
    actual = engine_scale(adjusted, top)
    if actual > scale_limit or radius * actual > limit:
        raise ValueError(f"{key} cannot fit after engine scale rounding")

    budget_multiplier = adjusted / budget
    scaled_low = round(low * budget_multiplier, 3)
    scaled_high = round(high * budget_multiplier, 3)
    if not 0 < scaled_low <= adjusted <= scaled_high or not math.isfinite(scaled_high):
        raise ValueError(f"{key} cannot preserve its budget range at the requested precision")
    scaled = {**row, "budgetUU": adjusted, "budgetMinUU": scaled_low, "budgetMaxUU": scaled_high}
    proof = {
        "fighterName": row["fighterName"],
        "figureTopUU": top,
        "originalBudgetUU": budget,
        "budgetUU": adjusted,
        "budgetMinUU": scaled_low,
        "budgetMaxUU": scaled_high,
        "originalEngineScale": original,
        "engineScale": actual,
        "scaleMultiplier": actual / original,
        "bodyRadiusUU": body,
        "pedestalRadiusUU": pedestal,
        "scaledBodyRadiusUU": body * actual,
        "scaledPedestalRadiusUU": pedestal * actual,
        "footprintRadiusUU": radius * actual,
    }
    if "animatedBodyRadiusUU" in measurement:
        proof["animatedBodyRadiusUU"] = animated_body
        proof["scaledAnimatedBodyRadiusUU"] = animated_body * actual
    if "maxReviewedEngineScale" in measurement:
        proof["maxReviewedEngineScale"] = reviewed_scale
    return scaled, proof


def build_registry(registry, overlays, measurements, stage_switch_keys=()):
    if not isinstance(registry, dict) or registry.get("schemaVersion") != 1:
        raise ValueError("Expected a schemaVersion 1 fighter registry")
    if not isinstance(measurements, dict):
        raise ValueError("Expected measurements keyed by the exact fighter key")
    rows = indexed_rows(registry.get("fighters"))
    additions = indexed_rows(overlays)
    approved = set(stage_switch_keys)
    for key in approved:
        if key.casefold() not in rows or rows[key.casefold()]["key"] != key:
            raise ValueError(f"Unknown stage-switch fighter key {key}")
    targets = set(approved)
    for folded_key, row in additions.items():
        key = row["key"]
        if row["stage"] != TABLETOP_STAGE:
            raise ValueError(f"{key} overlay stage must be {TABLETOP_STAGE}")
        previous = rows.get(folded_key)
        if previous:
            if (previous["key"], previous["fighterName"], previous.get("isHero")) != (
                key, row["fighterName"], row.get("isHero")
            ):
                raise ValueError(f"{key} overlay changes an existing fighter's identity")
            if previous["stage"] != TABLETOP_STAGE and key not in approved:
                raise ValueError(f"{key} needs an approved stage switch")
        rows[folded_key] = row
        targets.add(key)
    for key in approved:
        rows[key.casefold()]["stage"] = TABLETOP_STAGE
    for key in measurements:
        row = rows.get(key.casefold())
        if not row or row["key"] != key or row["stage"] != TABLETOP_STAGE:
            raise ValueError(f"Measurement for unknown or non-tabletop fighter {key}")
        targets.add(key)
    if not targets:
        raise ValueError("No tabletop figures selected")
    for key in sorted(targets - measurements.keys()):
        raise ValueError(f"No measurements provided for {key}")

    indexed_rows(list(rows.values()))  # Detect display-name conflicts after appending new keys.
    proof = {}
    for key in sorted(targets):
        rows[key.casefold()], proof[key] = scale_row(rows[key.casefold()], measurements[key])
    return {**registry, "fighters": list(rows.values())}, {
        "cellRadiusUU": CELL_RADII_UU.copy(),
        "maxCellFraction": CELL_FRACTION,
        "maxFootprintRadiusUU": CELL_FRACTION * min(CELL_RADII_UU.values()),
        "maxScaleMultiplier": MAX_SCALE_MULTIPLIER,
        "fighters": proof,
    }


def read_json(path):
    return _common_load_json(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--overlay", type=Path, action="append", default=[], help="JSON list of tabletop rows")
    parser.add_argument("--measurements", type=Path, required=True, help="JSON measurements keyed by fighter key")
    parser.add_argument("--switch-key", action="append", default=[], help="Approve switching an existing row to TabletopMetal")
    parser.add_argument("--output", type=Path, required=True, help="New preview registry path")
    parser.add_argument("--proof", type=Path, required=True, help="New calculation receipt path")
    args = parser.parse_args()
    try:
        outputs = [path.resolve() for path in (args.output, args.proof)]
        inputs = {path.resolve() for path in (args.registry, *args.overlay, args.measurements)}
        if outputs[0] == outputs[1] or inputs.intersection(outputs):
            raise ValueError("Provide distinct registry output and proof paths that differ from all inputs")
        for path in outputs:
            if path.exists() or not path.parent.is_dir():
                raise ValueError(f"Expected a new file in an existing directory: {path}")
        overlays = []
        for path in args.overlay:
            batch = read_json(path)
            if not isinstance(batch, list):
                raise ValueError(f"Expected a JSON list in {path}")
            overlays.extend(batch)
        result, proof = build_registry(read_json(args.registry), overlays, read_json(args.measurements), args.switch_key)
        for path, value in zip(outputs, (result, proof)):
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write("\n")
    except (OSError, OverflowError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
