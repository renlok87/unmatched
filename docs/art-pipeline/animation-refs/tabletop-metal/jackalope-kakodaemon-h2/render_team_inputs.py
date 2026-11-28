"""Render the queue inputs with the verified tabletop team-band shaders in Blender."""

from pathlib import Path
import sys


SILVER = (0.62, 0.63, 0.64, 1.0)
TEAM_TINT = {"P1": (0.8070, 0.5271, 0.1441, 1.0), "P2": (0.1022, 0.2122, 0.3467, 1.0)}


def paint_pedestal(material, meshes, team):
    """Shade the existing FBX surface using the same radial mask and tint as the Unreal instances."""
    from math import pi
    from mathutils import Vector

    points = [mesh.matrix_world @ Vector(corner) for mesh in meshes for corner in mesh.bound_box]
    mins = [min(point[axis] for point in points) for axis in range(2)]
    maxs = [max(point[axis] for point in points) for axis in range(2)]
    radius = (maxs[0] - mins[0]) / 2
    if radius <= 0 or abs(maxs[1] - mins[1] - 2 * radius) > 1e-4 * radius:
        raise ValueError("Expected one round tabletop pedestal")

    tree = material.node_tree
    nodes = tree.nodes
    connect = tree.links.new
    shader = nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = 1.0
    shader.inputs["Roughness"].default_value = 0.43

    def math(operation, *inputs):
        node = nodes.new("ShaderNodeMath")
        node.operation = operation
        for value, socket in zip(inputs, node.inputs):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                connect(value, socket)
        return node.outputs[0]

    def smoothstep(value, lower, upper):
        node = nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        connect(value, node.inputs["Value"])
        node.inputs["From Min"].default_value = lower
        node.inputs["From Max"].default_value = upper
        return node.outputs["Result"]

    coords = nodes.new("ShaderNodeSeparateXYZ")
    connect(nodes.new("ShaderNodeNewGeometry").outputs["Position"], coords.inputs[0])
    x, y = (math("DIVIDE", math("SUBTRACT", coords.outputs[axis], (lo + hi) / 2), radius)
            for axis, lo, hi in zip("XY", mins, maxs, strict=True))
    r = math("SQRT", math("ADD", math("MULTIPLY", x, x), math("MULTIPLY", y, y)))
    ring = math("MULTIPLY", smoothstep(r, 0.75, 0.77), math("SUBTRACT", 1, smoothstep(r, 0.94, 0.96)))
    if team == "P2":
        sector = math("ABSOLUTE", math("SUBTRACT", math("FRACT", math("MULTIPLY", math("ARCTAN2", y, x), 3 / pi)), 0.5))
        ring = math("MULTIPLY", ring, math("SUBTRACT", 1, smoothstep(sector, 0.44, 0.46)))

    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = SILVER
    mix.inputs[2].default_value = TEAM_TINT[team]
    connect(ring, mix.inputs[0])
    connect(mix.outputs[0], shader.inputs["Base Color"])


def main():
    flags = sys.argv.index("--") + 1
    if sys.argv[flags] != "--stock-renderer":
        raise ValueError("Provide --stock-renderer <render_tabletop_gemini_input.py>, then the stock options")
    stock = Path(sys.argv[flags + 1]).resolve()
    del sys.argv[flags:flags + 2]
    source = stock.read_text(encoding="utf-8")
    base_loaded = '    base = load_geometry(route["base"], roots[route["root"]], base_surface)\n'
    receipt_info = '        "bodySha256": route["body"]["sha256"],\n'
    if source.count(base_loaded) != 1 or source.count(receipt_info) != 1:
        raise RuntimeError("Stock render entry points changed")
    source = source.replace(base_loaded, base_loaded + '    paint_pedestal(base_surface, base, figure["input"]["teamLook"])\n')
    source = source.replace(receipt_info, receipt_info + '        "teamLook": figure["input"]["teamLook"],\n')
    exec(compile(source, str(stock), "exec"), {"__file__": str(stock), "paint_pedestal": paint_pedestal})


if __name__ == "__main__":
    main()
