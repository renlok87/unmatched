"""Verify the signed mesh axis at the real hand socket after every FBX import."""

import math
import unreal as u

NAME = "Socket_HandR_Axe"
SPACE = u.RelativeTransformSpace.RTS_COMPONENT


def lateral(mesh):
    """Blender authors the asymmetric ornament on negative X. Interchange can rotate it."""
    box = mesh.get_bounding_box()
    size = box.max - box.min
    centre = (box.min + box.max) * 0.5
    if max(size.x, size.y) < min(size.x, size.y) * 2.1 or max(abs(centre.x), abs(centre.y)) < 3.0:
        raise RuntimeError(f"Ambiguous prop axis {box}")
    if size.x > size.y:
        return u.Vector(math.copysign(1.0, centre.x), 0.0, 0.0)
    return u.Vector(0.0, math.copysign(1.0, centre.y), 0.0)


def check_axes(body_sk, mesh, spec, write=False):
    """Compare two independent vectors in component space. Position is verified separately."""
    actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(), u.Rotator())
    try:
        leader = actor.skeletal_mesh_component
        leader.set_skeletal_mesh_asset(body_sk)
        left = leader.get_socket_location("eye_l")
        right = leader.get_socket_location("eye_r")
        top = leader.get_socket_location("head")
        f = (left + right) * 0.5 - top
        l = left - right
        forward = u.Vector(f.x, f.y, 0.0).normal()
        side = u.Vector(l.x, l.y, 0.0).normal()

        def mapped(v):
            return (side * v[0] - forward * v[1] + u.Vector(0.0, 0.0, v[2])).normal()

        # With a -Y-facing authoring frame the local negative X vector is forward x up.
        a = spec["world_rest_fwd_b"]
        b = spec["world_rest_up_b"]
        expected = mapped((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))
        up = mapped(b)
        # The two live eyes are not perfectly symmetric about the head bone.
        # Project onto the plane perpendicular to the grip before solving a rotation.
        dot = up.x * expected.x + up.y * expected.y + up.z * expected.z
        expected = (expected - up * dot).normal()
        local = lateral(mesh)
        read = lambda: leader.get_socket_transform(u.Name(NAME), SPACE)

        def measure():
            xf = read()
            facing = u.MathLibrary.transform_direction(xf, local).normal()
            vertical = u.MathLibrary.transform_direction(xf, u.Vector(0.0, 0.0, 1.0)).normal()
            return (facing - expected).length(), (vertical - up).length()

        before = measure()
        if write and max(before) > 0.00001:
            # Resolve the sign from the imported bounding box. A width alone admits two solutions.
            target = u.MathLibrary.make_rot_from_xz(expected, up)
            offset = u.Rotator(pitch=0.0, roll=0.0, yaw=-math.degrees(math.atan2(local.y, local.x)))
            final = u.MathLibrary.compose_rotators(offset, target)
            pose = u.Transform(location=read().translation, rotation=final, scale=u.Vector(1.0, 1.0, 1.0))
            bone = leader.get_socket_transform(u.Name("hand_r"), SPACE)
            relative = u.MathLibrary.make_relative_transform(pose, bone)
            body_sk.find_socket(NAME).set_socket_local_transform(relative)
        error = measure()
        if max(error) > 0.00001:
            raise RuntimeError(f"Huntsman axis vectors disagree {error}")
        report = dict(
            imported_axis=[local.x, local.y, local.z],
            direction_error=round(error[0], 7),
            up_error=round(error[1], 7),
        )
        u.log(f"[HUNTSMAN_SOCKET] measured {before}, final {report}")
        return report
    finally:
        actor.destroy_actor()
