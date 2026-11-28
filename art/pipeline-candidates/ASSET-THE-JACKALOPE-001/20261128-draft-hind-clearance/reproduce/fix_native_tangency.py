"""Remove a native two-sheet tangency under the front of the cast."""
import argparse
from pathlib import Path

import numpy as np

from restore_front import read_only_primitive, save_glb

# Native glTF axes: X, Z-up in the Y column, forward along +Z.
NATIVE_FOLDED_TRIANGLE = np.array([
    [-0.08335147053003311, 0.08885429799556732, 0.2716376483440399],
    [-0.08349157124757767, 0.08879203349351883, 0.2718867063522339],
    [-0.08352270722389221, 0.08891656249761581, 0.2719489634037018],
], dtype=np.float32)


def fix_native_tangency(positions, faces):
    corner_ids = [np.flatnonzero(np.all(positions == point, axis=1)) for point in NATIVE_FOLDED_TRIANGLE]
    if tuple(len(ids) for ids in corner_ids) != (1, 2, 2):
        raise ValueError("The native foreplate cluster differs")
    match, = np.flatnonzero(np.logical_and.reduce(
        [np.isin(faces, ids).any(axis=1) for ids in corner_ids]
    ))
    original = faces[match].copy()
    if not np.array_equal(positions[original], NATIVE_FOLDED_TRIANGLE):
        raise ValueError("The native fold winding differs")
    moved = original[1:]
    new_positions = positions.copy()
    new_positions[moved, 1] -= 0.000005
    new_faces = faces.copy()
    new_faces[match] = original[[0, 2, 1]]
    return new_positions, new_faces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        raise ValueError("Output must be distinct")
    metadata, positions, normals, faces = read_only_primitive(args.input)
    positions, faces = fix_native_tangency(positions, faces)
    save_glb(args.output, metadata, positions, normals, faces)
    print("Corrected one native face winding and lowered two tangency vertices by 5 micrometres")


if __name__ == "__main__":
    main()
