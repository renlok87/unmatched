"""Render H2 gameplay frames zero and 21 in the existing Flow studio."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view

workspace = Path.cwd()
team = workspace / "docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2"
source_blend = team / "runs/Kakodaemon/DeathSettle/h2-trial/AM_Kakodaemon_DeathSettle_FlowCueTrial.blend"
blender_receipt = json.loads(source_blend.with_name("run.json").read_text(encoding="utf-8"))
stock = workspace / "tools/art/render_tabletop_gemini_input.py"
adapter = team / "render_team_inputs.py"
reference = team / "inputs/Kakodaemon/gemini-landscape.png"
output = Path(__file__).resolve().parent
action_name = source_blend.stem


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_replace(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"Unexpected stock rendering code around {old}")
    return text.replace(old, new)


def projected(scene, camera, points):
    pixel_coordinates = []
    for point in points:
        uv = world_to_camera_view(scene, camera, point)
        pixel_coordinates.append((uv.x * scene.render.resolution_x, (1 - uv.y) * scene.render.resolution_y))
    return pixel_coordinates


def project_vertices(scene, camera, geometries, selected=None):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    positions = []
    for geometry in geometries:
        mesh = geometry.evaluated_get(depsgraph)
        vertices = mesh.data.vertices
        world = mesh.matrix_world
        indices = range(len(vertices)) if selected is None else selected
        positions.extend(world @ vertices[index].co for index in indices)
    return projected(scene, camera, positions)


def project_bones(scene, camera, rig):
    return projected(scene, camera, [rig.matrix_world @ rig.pose.bones[name].head
                                     for name in ("root", "smoke", "spine", "head", "hand.R", "hand.L")])


def max_delta(first, last):
    from math import hypot
    return max(hypot(x1 - x0, y1 - y0) for ((x0, y0), (x1, y1)) in zip(first, last, strict=True))


def transform(obj):
    return [list(row) for row in obj.matrix_world]


def camera_fingerprint(camera, scene):
    return {
        "worldMatrix": transform(camera), "orthoScale": camera.data.ortho_scale,
        "clipStart": camera.data.clip_start, "clipEnd": camera.data.clip_end,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "resolutionPercentage": scene.render.resolution_percentage,
    }


def render_pair(scene, camera, direction, destination, body, base):
    if digest(source_blend) != blender_receipt["files"][source_blend.name]["sha256"]:
        raise RuntimeError("Unexpected verified action file hash")
    source_fbx = source_blend.with_suffix(".fbx")
    if digest(source_fbx) != blender_receipt["files"][source_fbx.name]["sha256"]:
        raise RuntimeError("Unexpected verified action FBX hash")
    if destination != output / "Start.png" or len(body) != 1 or len(base) != 1:
        raise RuntimeError("Expected the isolated Kakodaemon body/base")
    mesh = body[0]
    rig = mesh.parent
    if not rig or rig.type != "ARMATURE" or len(rig.pose.bones) != 10 or rig.data.pose_position != "REST":
        raise RuntimeError("Expected unposed source body on verified 10-bone armature")
    names = [group.name for group in mesh.vertex_groups]
    lower_smoke = [
        vertex.index for vertex in mesh.data.vertices
        if any(weight.weight > 0 for weight in vertex.groups)
        and all(names[weight.group] in {"root", "smoke"}
                for weight in vertex.groups if weight.weight > 0)
    ]
    if not lower_smoke:
        raise RuntimeError("Expected full-weight root/smoke vertices")
    bpy.context.view_layer.update()
    locked = camera_fingerprint(camera, scene)
    rest = {
        "body": project_vertices(scene, camera, body),
        "base": project_vertices(scene, camera, base),
        "lowerSmoke": project_vertices(scene, camera, body, lower_smoke),
    }
    with bpy.data.libraries.load(str(source_blend), link=False) as (before, after):
        if action_name not in before.actions:
            raise RuntimeError(f"Missing checked Action {action_name}")
        after.actions = [action_name]
    action = after.actions[0]
    if list(action.frame_range) != [1, 22] or len(action.slots) != 1:
        raise RuntimeError("Unexpected checked action key range/slots")
    animation = rig.animation_data_create()
    animation.action = action
    animation.action_slot = action.slots[0]
    rig.data.pose_position = "POSE"
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    data = {
        "source": {
            "blend": str(source_blend), "blendSHA256": digest(source_blend),
            "fbx": str(source_fbx), "fbxSHA256": digest(source_fbx),
            "action": action.name, "sourceStudioStart": str(reference), "sourceStudioStartSHA256": digest(reference),
            "blenderVersion": bpy.app.version_string,
            "stockRendererSHA256": digest(stock), "teamAdapterSHA256": digest(adapter),
        },
        "studio": {
            "engine": scene.render.engine, "device": scene.cycles.device, "samples": scene.cycles.samples,
            "denoising": scene.cycles.use_denoising, "seed": scene.cycles.seed,
            "animatedSeed": scene.cycles.use_animated_seed, "teamLook": "P2",
            "direction": list(direction), "camera": locked,
        },
        "command": {
            "cwd": str(workspace),
            "argv": [str(Path(bpy.app.binary_path)), "-b", "--factory-startup", "--python-exit-code", "1",
                     "--python", str(Path(__file__).resolve()), "--", *sys.argv[sys.argv.index("--")+1:]],
        },
        "frames": {},
        "measurement": {
            "coordinateSystem": "top-left 1536x864 projected mesh vertices; world_to_camera_view",
            "baseVertices": len(rest["base"]), "lowerSmokeWeightsOnlyRootOrSmokeVertices": len(lower_smoke),
            "cameraMaxMatrixElementDelta": 0, "cameraMaxOrthoScaleDelta": 0,
        },
    }
    poses = {}
    for phase, frame, filename in [("neutral", 1, "Start.png"), ("terminal", 22, "End.png")]:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        if camera_fingerprint(camera, scene) != locked:
            raise RuntimeError("Camera changed after action evaluation")
        poses[phase] = {
            "body": project_vertices(scene, camera, body),
            "base": project_vertices(scene, camera, base),
            "lowerSmoke": project_vertices(scene, camera, body, lower_smoke),
            "bones": project_bones(scene, camera, rig),
        }
        target = output / filename
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        data["frames"][phase] = {
            "blenderFrame": frame, "gameFrame": frame - 1, "seconds": (frame - 1) / 24,
            "path": filename, "sha256": digest(target), "bytes": target.stat().st_size,
        }
    eyes = data["measurement"]
    eyes["maxNeutralBodyDriftFromStudioRestPx"] = max_delta(rest["body"], poses["neutral"]["body"])
    eyes["maxBaseVertexDeltaPx"] = max_delta(poses["neutral"]["base"], poses["terminal"]["base"])
    eyes["maxFixedLowerSmokeVertexDeltaPx"] = max_delta(poses["neutral"]["lowerSmoke"], poses["terminal"]["lowerSmoke"])
    eyes["maxBodyVertexDeltaPx"] = max_delta(poses["neutral"]["body"], poses["terminal"]["body"])
    eyes["bonesTerminalMinusNeutralPx"] = {
        name: [b[0] - a[0], b[1] - a[1]] for name, a, b
        in zip(("root", "smoke", "spine", "head", "hand.R", "hand.L"),
               poses["neutral"]["bones"], poses["terminal"]["bones"], strict=True)
    }
    eyes["checkedPriorHandSmokeClearanceUU"] = blender_receipt["blender"]["minimumMaskHandSmokeClearanceUU"]
    eyes["checkedPriorHandSmokeClearanceBasis"] = "existing checked H2 sweep report, not deduced from the silhouette"
    eyes["bboxFromBasePx"] = [min(p[0] for p in rest["base"]), min(p[1] for p in rest["base"]),
                             max(p[0] for p in rest["base"]), max(p[1] for p in rest["base"])]
    if (eyes["maxNeutralBodyDriftFromStudioRestPx"] > 0.01 or eyes["maxBaseVertexDeltaPx"] != 0
            or eyes["maxFixedLowerSmokeVertexDeltaPx"] > 0.01 or eyes["maxBodyVertexDeltaPx"] < 1):
        raise RuntimeError(f"Unexpected projected anchors or ineffective action: {eyes}")
    (output / "control-pair.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("CONTROL_RENDER_DONE", json.dumps(eyes), flush=True)


source = stock.read_text(encoding="utf-8")
source = checked_replace(source,
    '        anchor = anchor.with_name("gemini-landscape.png")',
    '        anchor = output / "Start.png"')
source = checked_replace(source,
    '    base = load_geometry(route["base"], roots[route["root"]], base_surface)',
    '    base = load_geometry(route["base"], roots[route["root"]], base_surface)\n'
    '    paint_pedestal(base_surface, base, figure["input"]["teamLook"])')
source = checked_replace(source,
    'def render(scene, camera, points, direction, destination):',
    'def render(scene, camera, points, direction, destination, body, base):')
source = checked_replace(source,
    '    destination.parent.mkdir(parents=True, exist_ok=True)\n'
    '    incoming = pending_frame(destination)\n'
    '    scene.render.filepath = str(incoming)\n'
    '    bpy.ops.render.render(write_still=True)',
    '    render_pair(scene, camera, direction, destination, body, base)')
source = checked_replace(source,
    '    render(scene, camera, points, front_axis, anchor)',
    '    render(scene, camera, points, front_axis, anchor, body, base)\n    break')
if sys.argv[sys.argv.index("--")+1:] != [
        "--plan", "docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2/video-plan.json",
        "--keys", "Kakodaemon", "--landscape"]:
    raise RuntimeError("Use --plan <tracked team video-plan.json> --keys Kakodaemon --landscape from the repository root")
exec(compile(source, str(stock), "exec"), {
    "__file__": str(stock), "paint_pedestal": runpy.run_path(str(adapter))["paint_pedestal"],
    "render_pair": render_pair, "output": output,
})
