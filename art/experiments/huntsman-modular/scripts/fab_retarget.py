"""T/A-space registration, sampled joint deltas and constrained limb IK."""

import math
from mathutils import Matrix, Quaternion, Vector, Euler
from surfaces import X, Y, Z, lerp, sat

BODY = {
    "pelvis": "Hips",
    "spine_01": "Spine1",
    "spine_02": "Spine2",
    "spine_03": "Chest",
    "neck_01": "Neck1",
    "head": "Head",
}
CHAINS = {}
for side, title in (("l", "Left"), ("r", "Right")):
    for key, src in (
        ("clavicle", "Shoulder"),
        ("upperarm", "Arm"),
        ("lowerarm", "ForeArm"),
        ("hand", "Hand"),
        ("thigh", "Leg"),
        ("calf", "Shin"),
        ("foot", "Foot"),
        ("ball", "ToeBase"),
    ):
        BODY[key + "_" + side] = title + src
    for a, b in (
        ("upperarm", "lowerarm"),
        ("lowerarm", "hand"),
        ("thigh", "calf"),
        ("calf", "foot"),
        ("foot", "ball"),
    ):
        CHAINS[a + "_" + side] = b + "_" + side


def rot(x=0, y=0, z=0):
    return Euler(tuple(math.radians(v) for v in (x, y, z)), "XYZ").to_matrix()


def basis(a, b):
    x = a.normalized()
    z = x.cross(b).normalized()
    if z.length < 0.5:
        raise ValueError("Collinear joint frame")
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def slerp(a, b, u):
    return a.to_quaternion().slerp(b.to_quaternion(), sat(u)).to_matrix()


class Fab:
    """Track a Fab skeleton relative to a neutral calibration frame in avatar space."""

    def __init__(self, data, rest, calibration=0):
        names = list(data["names"])
        free = "pelvis" in names
        bone_map = {k: (k if free else src) for k, src in BODY.items()}
        if free:
            bone_map.update(spine_02="spine_03", spine_03="spine_05")
        if not free and "Hips" not in names:
            bone_map["pelvis"] = "Spine1"
        self.index = {k: names.index(src) for k, src in bone_map.items()}
        self.length = len(data["positions"]) - 1
        self.data = data
        p = {k: Vector(data["rest"][i]) for k, i in self.index.items()}
        axis = p["thigh_l"] - p["thigh_r"]
        self.view = basis(X, Z) @ basis(axis, p["head"] - p["pelvis"]).transposed()
        self.scale = (rest["head"] - rest["pelvis"]).length / (p["head"] - p["pelvis"]).length
        self.offset = {}
        self.rest = rest
        for k, b in CHAINS.items():
            canonical = rest[b] - rest[k]
            source = self.view @ (p[b] - p[k])
            self.offset[k] = canonical.rotation_difference(source).to_matrix()
        self.inv = {k: Quaternion(data["rotation"][i]).inverted().to_matrix() for k, i in self.index.items()}
        self.base = self.sample(calibration)
        self.base_end = self.sample(1)

    def sample(self, t):
        x = sat(t) * self.length
        i = min(self.length - 1, int(x))
        u = x - i
        q, p = self.data["quats"], self.data["positions"]
        out = {}
        for k, j in self.index.items():
            r = Quaternion(q[i, j]).slerp(Quaternion(q[i + 1, j]), u).to_matrix()
            delta = self.view @ r @ self.inv[k] @ self.view.transposed()
            if k in self.offset:
                # Convert each source anatomical segment, including the T to A rest rotation.
                delta = delta @ self.offset[k]
            out[k] = delta
        out["location"] = (
            self.view @ Vector(lerp(p[i, self.index["pelvis"]], p[i + 1, self.index["pelvis"]], u)) * self.scale
        )
        for k, b in CHAINS.items():
            out["tip_" + k] = out[k] @ (self.rest[b] - self.rest[k])
        return out

    def motion(self, t, loop=False, phase=0.0):
        out = self.sample(t)
        for k, v in out.items():
            ref = self.base[k]
            if isinstance(v, Matrix):
                if loop:
                    ref = slerp(ref, self.base_end[k], phase)
                out[k] = v @ ref.transposed()
            else:
                if loop:
                    ref = lerp(ref, self.base_end[k], phase)
                out[k] = v - ref
        return out


def solve_chain(rest, a, b, c, start, target, pole, limb, roll=0):
    first = rest[b] - rest[a]
    second = rest[c] - rest[b]
    length, distal = first.length, second.length
    d = target - start
    reach = max(abs(length - distal) + 0.012, min(d.length, length + distal - 0.001))
    along = d.normalized()
    lateral = pole - start
    lateral = (lateral - along * lateral.dot(along)).normalized()
    travel = (length * length + reach * reach - distal * distal) / (2 * reach)
    joint = start + travel * along + math.sqrt(max(0, length**2 - travel**2)) * lateral
    end = start + reach * along
    # The thigh and shin of the rest mesh are almost straight. Resolve their roll
    # from the anatomical anterior plane, independent of the imported FBX bone stubs.
    if limb == "leg":
        ref = basis(rest[c] - rest[a], -Y)
        roll_ref = Matrix.Rotation(math.radians(roll), 3, along) @ basis(along, lateral) @ ref.transposed()
        ra = (roll_ref @ first).rotation_difference(joint - start).to_matrix() @ roll_ref
        rb = (roll_ref @ second).rotation_difference(end - joint).to_matrix() @ roll_ref
    else:
        ra = basis(joint - start, end - joint) @ basis(first, second).transposed()
        rb = basis(end - joint, start - joint) @ basis(second, -first).transposed()
    return {a: ra, b: rb}, joint, end


def apply_pose(arm, delta, location, last):
    """World delta to parent-local quaternion. Maintain sign continuity on dense keys."""
    bones = arm.data.bones
    current = {}
    for b in bones:
        parent = current[b.parent.name] if b.parent else Matrix.Identity(3)
        target = delta.get(b.name, parent)
        current[b.name] = target
        rest = b.matrix_local.to_3x3()
        q = (rest.transposed() @ parent.transposed() @ target @ rest).to_quaternion().normalized()
        if b.name in last and q.dot(last[b.name]) < 0:
            q.negate()
        last[b.name] = q.copy()
        pb = arm.pose.bones[b.name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q
        pb.location = (rest.transposed() @ location) if b.name == "pelvis" else (0, 0, 0)
        pb.scale = (1.0, 1.0, 1.0)
