"""Read and pose the Bruce Lee assets in the editor. Loading a level is the caller's responsibility."""

from pathlib import Path
import json
import hashlib
import math
import unreal as u
import modular_common_ue5 as mc
from ensemble import ROOT, MESHES, ANIM, CLIPS, MATS, SPEC, dragon_wraps, mesh_index, fitting

WORK = ROOT / "work"
RENDERS = ROOT / "renders"
FBX = ROOT / "export/fbx"
REPO = ROOT.parents[2]
GAME = REPO / "unreal/Unmatched"
ARENA = "/Game/S08/S08Arena"
V = u.Vector
R = u.Rotator


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def require(value, label):
    if not value:
        raise RuntimeError(label)
    return value


def asset(path, cls=None):
    obj = require(u.load_asset(path), "Missing " + path)
    if cls:
        require(isinstance(obj, cls), f"{path}: {obj.get_class().get_name()}")
    return obj


def state():
    result = json.loads((WORK / "blend_qa_audit.json").read_text(encoding="utf8"))
    require(result["status"] == "PASS" and result["p0"] == 0, "Blender audit failed")
    fitting(result)
    return mesh_index(result)


def project():
    path = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    require(
        path == GAME / "Unmatched.uproject" and u.SystemLibrary.get_engine_version().startswith("5.9."),
        "Wrong game/engine " + str(path),
    )


def protect():
    items = (
        GAME / "Unmatched.uproject",
        GAME / "Content/S08/S08Arena.umap",
        REPO / ".agents/skills/character-model-polish/scripts/modular_common_ue5.py",
    )
    return {p.relative_to(REPO).as_posix(): digest(p) for p in items}


def actor(cls, loc, yaw=0):
    return u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
        cls, V(*loc), R(pitch=0, yaw=yaw, roll=0)
    )


def static(name, model, loc, yaw=0, scale=1.0):
    a = actor(u.StaticMeshActor, loc, yaw)
    a.set_actor_label(name)
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(model)
    a.set_actor_scale3d(V(scale, scale, scale))
    return a


def foot_pad(component, side):
    ankle = component.get_socket_location(u.Name("foot_" + side))
    ball = component.get_socket_location(u.Name("ball_" + side))
    heading = V(ball.x - ankle.x, ball.y - ankle.y, 0).normal()
    return ankle, heading


class Player:
    def __init__(self, block, forward):
        self.forward = forward
        self.body = asset(block["bodyMeshPath"], u.SkeletalMesh)
        self.parts = {p["id"]: asset(p["meshPath"], u.SkeletalMesh) for p in block["parts"]}
        self.pedestal = asset(block["pedestalMeshPath"], u.StaticMesh)
        self.clips = {k: asset(ANIM + "/Anim_BruceLee_" + k, u.AnimSequence) for k in CLIPS}
        self.skins = {s["id"]: self.outfit(s) for s in block["skins"]}
        self.dragon = next(s for s in block["skins"] if s["id"] == "enter_the_dragon")
        self.impact = asset(MESHES + "/SM_BruceLee_Impact", u.StaticMesh)
        self.embers = asset(MESHES + "/SM_BruceLee_Embers", u.StaticMesh)

    @staticmethod
    def outfit(s):
        return {
            "hidden_parts": s["hiddenParts"],
            "props": [],
            "materials": {
                p: [asset(m, u.MaterialInstanceConstant) for m in slot] for p, slot in s["materials"].items()
            },
        }

    def spawn(
        self,
        label,
        loc=(0, 0, 0),
        yaw=0,
        skin="classic",
        clip="Idle",
        frame=15,
        scale=1.0,
        fx=None,
        plinth=True,
        wraps=False,
    ):
        cfg = self.skins[skin]
        if wraps:
            require(skin == "enter_the_dragon", "Wrap option is only needed for Enter the Dragon")
            slots = [
                str(m.get_editor_property("material_slot_name")).removeprefix("BL_")
                for m in self.body.get_editor_property("materials")
            ]
            cfg = self.outfit(dragon_wraps(self.dragon, slots))
        comp, actors = mc.spawn_modular_character(
            label,
            V(*loc),
            R(yaw=yaw - self.forward, pitch=0, roll=0),
            self.body,
            self.parts,
            {},
            cfg,
            self.clips[clip],
            frame / 24,
            self.pedestal if plinth else None,
            cfg["materials"]["Pedestal"][0] if plinth else None,
        )
        actors[0].set_actor_scale3d(V(scale, scale, scale))
        if plinth:
            ped = actors[-1]
            ped.set_actor_scale3d(V(scale, scale, scale))
            mc.apply_mats_to_smc(ped.static_mesh_component, cfg["materials"]["Pedestal"])
        for a in actors:
            if isinstance(a, u.SkeletalMeshActor):
                c = a.skeletal_mesh_component
                for index, value in [
                    (12, 1.0 if fx == "hit" else 0.0),
                    (13, 0.49 if fx == "ash" else 0.0),
                    (14, 1.0 if fx == "ash" else 0.0),
                ]:
                    c.set_custom_primitive_data_float(index, value)
        if fx == "strike":
            wrist = comp.get_socket_location(u.Name("hand_r"))
            middle = comp.get_socket_location(u.Name("middle_01_r"))
            point = middle + (middle - wrist).normal() * scale * 3.4
            a = static(label + "_Contact", self.impact, (point.x, point.y, point.z), yaw, scale)
            a.static_mesh_component.set_cast_shadow(False)
            actors.append(a)
        elif fx == "ash":
            a = static(label + "_Cinders", self.embers, loc, yaw, scale)
            a.static_mesh_component.set_cast_shadow(False)
            actors.append(a)
        if fx in ("strike", "ash"):
            # A local flash catches the fingertips or the slate. The plinth never receives dissolve CPD.
            spot = point + V(0, 0, 5 * scale) if fx == "strike" else V(*loc) + V(0, 0, 31 * scale)
            flash = actor(u.PointLight, (spot.x, spot.y, spot.z))
            flash.set_actor_label(label + "_Bounce")
            light = flash.light_component
            light.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
            light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            light.set_editor_property("source_radius", 4 * scale)
            light.set_editor_property("attenuation_radius", 39 * scale)
            light.set_editor_property("cast_shadows", False)
            light.set_editor_property("light_color", u.Color(255, 138 if fx == "strike" else 80, 28, 255))
            light.set_editor_property("intensity", (0.18 if fx == "strike" else 0.47) * scale * scale)
            actors.append(flash)
        if plinth and fx != "ash":
            # Soft occlusion directly below each sole on the showcase slate. Use
            # the live foot and ball bones to rotate the contact with the stance.
            shadow = asset(MATS + "/M_BruceLee_TableContact", u.Material)
            plane = asset("/Engine/BasicShapes/Plane", u.StaticMesh)
            z = loc[2] + (100 * SPEC["anatomy"]["pedestal_height_m"] + 0.042) * scale
            for side in ("r", "l"):
                ankle, forward = foot_pad(comp, side)
                toe = comp.get_socket_location(u.Name("ball_" + side))
                # When a foot swings clear of the board its light casts the only
                # shadow. With the heel raised, narrow the contact to the toe pad.
                if toe.z - z > 3.0 * scale:
                    continue
                roll = min(1.0, max(0.0, ((ankle.z - z) / scale - 8.106) / 8.36))
                pad = (ankle + forward * (6.1 * scale)) * (1 - roll) + toe * roll
                direction = math.degrees(math.atan2(forward.y, forward.x))
                a = static(label + "_Ground_" + side, plane, (pad.x, pad.y, z), direction)
                a.set_actor_scale3d(V((0.376 - 0.214 * roll) * scale, 0.154 * scale, 1))
                a.static_mesh_component.set_cast_shadow(False)
                a.static_mesh_component.set_material(0, shadow)
                actors.append(a)
        return comp, actors
