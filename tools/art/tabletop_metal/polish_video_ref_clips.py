"""Polish 33 gameplay animation clips across 16 TabletopMetal figures using blind-review video-ref cues.

Run with Blender 5.2:
    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 \
        --python tools/art/tabletop_metal/polish_video_ref_clips.py -- <output-dir>

Reads the exact verified source casts and landmarks from the existing tabletop-metal authoring scripts,
applies dual-reviewer timing/direction cues from docs/art-pipeline/animation-refs/tabletop-metal/
flow-continuation/non-audio-triage.json (overlapping head/forearm follow-through, staggered head-lead
death bow, 1-frame head-lag recoil, anticipation coil and frame-7 impact follow-through), verifies
half-frame board radius (<= 33.6 UU), support lock (<= 0.05 UU), and edge stretch (P99 <= 1.38),
and exports deterministic FBX clips for animation-only UE5 re-import.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools/tripo-pipeline/blender"))

from author_cobble_and_fog_casts import (  # noqa: E402
    FPS,
    IDENTITY,
    LANDMARKS as COBBLE_LANDMARKS,
    MOTIONS as COBBLE_MOTIONS,
    author as author_cast,
    authored_mesh,
    checked_file,
    core,
    export_motion,
    make_skin,
    rotations,
    sample,
    set_pose,
)
from author_jekyll_yennenga_casts import (  # noqa: E402
    CAST_SOURCES as JY_SOURCES,
    MOTIONS as JY_MOTIONS,
)
from author_roster_casts import (  # noqa: E402
    FIGURES as ROSTER_FIGURES,
    POSES as ROSTER_POSES,
    clips_for as roster_clips_for,
    lock_anchors as roster_lock_anchors,
)
from author_sinbad_combat import (  # noqa: E402
    RIG as SINBAD_RIG,
    SHOTS as SINBAD_SHOTS,
    author as author_sinbad,
    check_motion as check_sinbad_motion,
)
from author_stage_magic_casts import (  # noqa: E402
    MOTIONS as STAGE_MOTIONS,
    SOURCES as STAGE_SOURCES,
    wukong_staff_lock,
)
from rig_probe_common import digest, import_geometry, mesh_points  # noqa: E402

CASTS = ROOT / "docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27"


def _lerp_pose(a: tuple[float, ...], b: tuple[float, ...], t: float) -> tuple[float, ...]:
    return tuple(round(x + (y - x) * t, 3) for x, y in zip(a, b))


def _mix_parts(
    chest_src: tuple[float, ...],
    head_src: tuple[float, ...],
    arms_src: tuple[float, ...],
    chest_s: float = 1.0,
    head_s: float = 1.0,
    arms_s: float = 1.0,
) -> tuple[float, ...]:
    """Combine (chest[0:3], head[3:5], forearms[5:7]) with independent secondary-motion scales."""
    return (
        round(chest_src[0] * chest_s, 3),
        round(chest_src[1] * chest_s, 3),
        round(chest_src[2] * chest_s, 3),
        round(head_src[3] * head_s, 3),
        round(head_src[4] * head_s, 3),
        round(arms_src[5] * arms_s, 3),
        round(arms_src[6] * arms_s, 3),
    )


def polish_idle(base_keys: dict[int, tuple[float, ...]]) -> dict[int, tuple[float, ...]]:
    """Apply smooth poise breathing with 3-frame head/forearm secondary follow-through."""
    frames = sorted(f for f in base_keys if f != 56)
    f1, f2 = frames[0], frames[1]
    p1, p2 = base_keys[f1], base_keys[f2]
    return {
        f1 - 3: _mix_parts(p1, p1, p1, chest_s=0.92, head_s=0.68, arms_s=0.72),
        f1 + 2: _mix_parts(p1, p1, p1, chest_s=0.96, head_s=1.02, arms_s=1.0),
        (f1 + f2) // 2: _lerp_pose(p1, p2, 0.48),
        f2 - 3: _mix_parts(p2, p2, p2, chest_s=0.92, head_s=0.68, arms_s=0.72),
        f2 + 2: _mix_parts(p2, p2, p2, chest_s=0.96, head_s=1.02, arms_s=1.0),
        50: _mix_parts(p2, p2, p2, chest_s=0.18, head_s=0.30, arms_s=0.26),
        56: IDENTITY,
    }


def polish_lunge(base_keys: dict[int, tuple[float, ...]], *, little_red: bool = False) -> dict[int, tuple[float, ...]]:
    """Crisp anticipation coil -> exact frame-7 contact -> 1-frame arm follow-through -> eased recovery."""
    wind = base_keys[3]
    peak = base_keys[7]
    # Chest coils slightly ahead of head/weapon on windup (f2 -> f4),
    # all axes hit peak cleanly at contact frame 7, arms hold 1-frame follow-through at f8 while chest begins return.
    if little_red:
        # Preserve Little Red's tight hatchet envelope: head turns toward target first, then inward strike peaks on f7.
        return {
            2: _mix_parts(wind, wind, wind, chest_s=0.8, head_s=0.95, arms_s=0.5),
            4: _mix_parts(wind, wind, peak, chest_s=1.0, head_s=1.0, arms_s=0.22),
            7: peak,
            8: _mix_parts(peak, peak, peak, chest_s=0.84, head_s=0.92, arms_s=0.96),
            11: _mix_parts(peak, peak, peak, chest_s=0.26, head_s=0.38, arms_s=0.40),
            14: IDENTITY,
        }
    return {
        2: _mix_parts(wind, wind, wind, chest_s=0.82, head_s=0.55, arms_s=0.65),
        4: _mix_parts(wind, wind, wind, chest_s=0.96, head_s=0.95, arms_s=0.92),
        7: peak,
        8: _mix_parts(peak, peak, peak, chest_s=0.86, head_s=0.96, arms_s=0.98),
        11: _mix_parts(peak, peak, peak, chest_s=0.28, head_s=0.42, arms_s=0.38),
        14: IDENTITY,
    }


def polish_hit_react(base_keys: dict[int, tuple[float, ...]]) -> dict[int, tuple[float, ...]]:
    """Compact chest/shoulder impact flinch on f2 + 1-frame head-lag snap on f3 + staggered recovery."""
    hit = base_keys[2]
    return {
        2: _mix_parts(hit, hit, hit, chest_s=1.0, head_s=0.68, arms_s=0.92),
        3: _mix_parts(hit, hit, hit, chest_s=0.84, head_s=1.02, arms_s=0.96),
        6: _mix_parts(hit, hit, hit, chest_s=0.24, head_s=0.40, arms_s=0.34),
        8: _mix_parts(hit, hit, hit, chest_s=0.05, head_s=0.11, arms_s=0.08),
        10: IDENTITY,
    }


def polish_death_settle(base_keys: dict[int, tuple[float, ...]]) -> dict[int, tuple[float, ...]]:
    """Brief stunned catch (f3) -> unanimous blind-review head-bow lead (f8) -> chest slump (f13) -> settled hold (f18-21)."""
    catch = base_keys.get(3, base_keys.get(4, IDENTITY))
    mid = base_keys.get(13, base_keys.get(12, base_keys[18]))
    final = base_keys[21]
    return {
        3: _mix_parts(catch, catch, catch, chest_s=0.95, head_s=0.78, arms_s=0.90),
        8: _mix_parts(mid, final, mid, chest_s=0.34, head_s=0.58, arms_s=0.36),
        13: _mix_parts(mid, final, mid, chest_s=0.92, head_s=0.94, arms_s=0.86),
        17: _mix_parts(final, final, final, chest_s=0.98, head_s=1.02, arms_s=1.00),
        19: final,
        21: final,
    }


# Exact mapping of video-ref tier2 cues from non-audio-triage.json to playable cast figures
CAST_POLISH_PLAN: list[dict[str, object]] = [
    {
        "key": "SunWukong",
        "batch": STAGE_SOURCES["SunWukong"][0],
        "landmarks": STAGE_SOURCES["SunWukong"][1],
        "base_motions": STAGE_MOTIONS["SunWukong"],
        "root_lock": wukong_staff_lock,
        "clips": {
            "HitReact": "non-audio-triage: SunWukong-HitReact pref=A direction_cue_only (compact torso/shoulder flinch, vertical staff anchored)",
            "DeathSettle": "non-audio-triage: SunWukong-DeathSettle pref=B direction_cue_only (forward head/shoulder bow lead, vertical staff anchored)",
        },
        "clone_to": "SunWukongClone",
    },
    {
        "key": "Yennenga",
        "batch": JY_SOURCES["Yennenga"][0],
        "landmarks": JY_SOURCES["Yennenga"][1],
        "base_motions": JY_MOTIONS["Yennenga"],
        "root_lock": None,
        "clips": {
            "LungeAttack": "non-audio-triage: Yennenga-LungeAttack pref=B direction_cue_only (forward-right strike beat + clean tail hold)",
            "DeathSettle": "non-audio-triage: Yennenga-DeathSettle pref=A direction_cue_only (downward head-bow + shoulder-slump onset, vertical spear)",
        },
    },
    {
        "key": "Dracula",
        "batch": "batch-09",
        "landmarks": COBBLE_LANDMARKS["Dracula"],
        "base_motions": COBBLE_MOTIONS["Dracula"],
        "root_lock": None,
        "clips": {
            "Idle": "non-audio-triage: Dracula-Idle pref=B (restrained cape-locked upper-body poise)",
        },
    },
    {
        "key": "InvisibleMan",
        "batch": "batch-09",
        "landmarks": COBBLE_LANDMARKS["InvisibleMan"],
        "base_motions": COBBLE_MOTIONS["InvisibleMan"],
        "root_lock": None,
        "clips": {
            "DeathSettle": "non-audio-triage: InvisibleMan-DeathSettle tier2 (staggered head-bow lead into trenchcoat settle)",
        },
    },
    {
        "key": "DrJekyll",
        "batch": JY_SOURCES["DrJekyll"][0],
        "landmarks": JY_SOURCES["DrJekyll"][1],
        "base_motions": JY_MOTIONS["DrJekyll"],
        "root_lock": None,
        "clips": {
            "Idle": "non-audio-triage: DrJekyll-Idle tier2 (composed upper-body breathing cadence)",
        },
    },
    {
        "key": "MrHyde",
        "batch": JY_SOURCES["MrHyde"][0],
        "landmarks": JY_SOURCES["MrHyde"][1],
        "base_motions": JY_MOTIONS["MrHyde"],
        "root_lock": None,
        "clips": {
            "Idle": "non-audio-triage: MrHyde-Idle tier2 (heavy brooding sway with delayed arm weight)",
            "LungeAttack": "non-audio-triage: MrHyde-LungeAttack tier2 (coiled anticipation + frame-7 follow-through)",
        },
    },
    {
        "key": "SherlockHolmes",
        "batch": f"batch-{ROSTER_FIGURES['SherlockHolmes'][0]:02d}",
        "landmarks": ROSTER_FIGURES["SherlockHolmes"][1:],
        "base_motions": roster_clips_for("SherlockHolmes", 1.0),
        "root_lock": lambda p: roster_lock_anchors("SherlockHolmes", p),
        "clips": {
            "Idle": "non-audio-triage: SherlockHolmes-Idle onset_cue_only (restrained onset before upper-body yaw)",
            "LungeAttack": "non-audio-triage: SherlockHolmes-LungeAttack onset_cue_only (crisp magnifier-safe strike + ease)",
            "HitReact": "non-audio-triage: SherlockHolmes-HitReact onset_cue_only (initial reaction head-lag over locked support)",
            "DeathSettle": "non-audio-triage: SherlockHolmes-DeathSettle direction_cue_only (restrained downward head/chest bow)",
        },
    },
    {
        "key": "ThePorter",
        "batch": f"batch-{ROSTER_FIGURES['ThePorter'][0]:02d}",
        "landmarks": ROSTER_FIGURES["ThePorter"][1:],
        "base_motions": roster_clips_for("ThePorter", 1.0),
        "root_lock": lambda p: roster_lock_anchors("ThePorter", p),
        "clips": {
            "Idle": "non-audio-triage: ThePorter-Idle onset_cue_only (eased subtle nod and chest yield)",
            "LungeAttack": "non-audio-triage: ThePorter-LungeAttack direction_cue_only (right shoulder/chest prep keeping club low)",
            "HitReact": "non-audio-triage: ThePorter-HitReact onset_cue_only (early upper-body recoil before free hand crosses)",
            "DeathSettle": "non-audio-triage: ThePorter-DeathSettle direction_cue_only (small head/chest incline keeping wicker load attached)",
        },
    },
    {
        "key": "Patroclus",
        "batch": f"batch-{ROSTER_FIGURES['Patroclus'][0]:02d}",
        "landmarks": ROSTER_FIGURES["Patroclus"][1:],
        "base_motions": roster_clips_for("Patroclus", 1.0),
        "root_lock": lambda p: roster_lock_anchors("Patroclus", p),
        "clips": {
            "HitReact": "non-audio-triage: Patroclus-HitReact onset_cue_only (crisp reaction recoil + smooth return)",
            "DeathSettle": "non-audio-triage: Patroclus-DeathSettle direction_cue_only (downward chin and crest bow lead)",
        },
    },
    {
        "key": "Huntsman",
        "batch": f"batch-{ROSTER_FIGURES['Huntsman'][0]:02d}",
        "landmarks": ROSTER_FIGURES["Huntsman"][1:],
        "base_motions": roster_clips_for("Huntsman", 1.0),
        "root_lock": lambda p: roster_lock_anchors("Huntsman", p),
        "clips": {
            "DeathSettle": "non-audio-triage: Huntsman-DeathSettle direction_cue_only (eased head/chest downward bow over locked axe shaft)",
        },
    },
    {
        "key": "BloodyMary",
        "batch": f"batch-{ROSTER_FIGURES['BloodyMary'][0]:02d}",
        "landmarks": ROSTER_FIGURES["BloodyMary"][1:],
        "base_motions": roster_clips_for("BloodyMary", 1.0),
        "root_lock": lambda p: roster_lock_anchors("BloodyMary", p),
        "clips": {
            "HitReact": "non-audio-triage: BloodyMary-HitReact direction_cue_only (compact two-handed vertical guard recoil + head-lag)",
            "DeathSettle": "non-audio-triage: BloodyMary-DeathSettle direction_cue_only (restrained downward head/chest settle)",
        },
    },
    {
        "key": "LittleRed",
        "batch": f"batch-{ROSTER_FIGURES['LittleRed'][0]:02d}",
        "landmarks": ROSTER_FIGURES["LittleRed"][1:],
        "base_motions": roster_clips_for("LittleRed", 1.0),
        "root_lock": lambda p: roster_lock_anchors("LittleRed", p),
        "little_red": True,
        "clips": {
            "LungeAttack": "non-audio-triage: LittleRed-LungeAttack direction_cue_only (right-arm hatchet wind-up + inward forward strike arc)",
        },
    },
    {
        "key": "LittleJohn",
        "batch": f"batch-{ROSTER_FIGURES['LittleJohn'][0]:02d}",
        "landmarks": ROSTER_FIGURES["LittleJohn"][1:],
        "base_motions": roster_clips_for("LittleJohn", 1.0),
        "root_lock": lambda p: roster_lock_anchors("LittleJohn", p),
        "clips": {
            "LungeAttack": "non-audio-triage: LittleJohn-LungeAttack tier2 (anticipation coil + frame-7 follow-through over locked staff)",
        },
    },
    {
        "key": "Wiglaf",
        "batch": f"batch-{ROSTER_FIGURES['Wiglaf'][0]:02d}",
        "landmarks": ROSTER_FIGURES["Wiglaf"][1:],
        "base_motions": roster_clips_for("Wiglaf", 1.0),
        "root_lock": lambda p: roster_lock_anchors("Wiglaf", p),
        "clips": {
            "LungeAttack": "non-audio-triage: Wiglaf-LungeAttack tier2 (anticipation coil + frame-7 follow-through)",
        },
    },
]


def _scale_sinbad_pose(d: dict[str, tuple[float, float, float]], s: float) -> dict[str, tuple[float, float, float]]:
    return {k: tuple(round(v * s, 3) for v in xyz) for k, xyz in d.items()}


def _polished_sinbad_shots() -> dict[str, tuple[dict[int, dict[str, tuple[float, float, float]]], str]]:
    idle16 = SINBAD_SHOTS["Idle"][16]
    idle37 = SINBAD_SHOTS["Idle"][37]
    lunge3 = SINBAD_SHOTS["LungeAttack"][3]
    lunge7 = SINBAD_SHOTS["LungeAttack"][7]
    hit2 = SINBAD_SHOTS["HitReact"][2]
    d3 = SINBAD_SHOTS["DeathSettle"][3]
    d13 = SINBAD_SHOTS["DeathSettle"][13]
    d18 = SINBAD_SHOTS["DeathSettle"][18]

    return {
        "Idle": (
            {
                13: {"spine": (0, 0, 2.7), "head": (0, -2.8, 4.2), "arm_lower.R": (0, -1.4, 0)},
                18: {**idle16, "head": (0, -4.1, 6.2)},
                28: {"spine": (0, 0, 1.0), "head": (0, -0.5, 0.5), "arm_upper.L": (0, 1.4, 0)},
                35: {"head": (0, 2.2, -4.4), "arm_upper.L": (0, 3.6, 0)},
                39: {**idle37, "head": (0, 3.1, -6.1)},
                50: {"head": (0, 0.9, -1.6), "arm_upper.L": (0, 1.0, 0)},
                56: {},
            },
            "non-audio-triage: Sinbad-Idle onset_cue_only (restrained head-and-upper-chest turn with delayed follow-through)",
        ),
        "LungeAttack": (
            {
                2: {"spine": (0, 0, -4.0), "head": (0, 0, -3.5), "arm_lower.R": (0, -2.5, 0)},
                4: {**lunge3, "arm_lower.R": (0, -4.2, 0)},
                7: lunge7,
                8: {
                    "spine": (0, 0, 7.6),
                    "head": (0, -3.8, -2.8),
                    "arm_upper.R": (-6.6, 0, 0),
                    "arm_lower.R": (0, -10.8, 0),
                    "hand.R": (0, 0, 5.8),
                    "arm_upper.L": (0, 7.6, 0),
                },
                11: _scale_sinbad_pose(lunge7, 0.34),
                14: {},
            },
            "non-audio-triage: Sinbad-LungeAttack direction_cue_only (compact bent-elbow right forearm/shoulder lift into f7 scimitar contact)",
        ),
        "HitReact": (
            {
                2: {"spine": (-5.0, 0, -5.0), "head": (-4.0, 0, 2.0), "arm_lower.R": (0, -3.6, 0), "arm_upper.L": (0, 5.5, 0)},
                3: {"spine": (-4.2, 0, -4.2), "head": (-6.2, 0, 3.1), "arm_lower.R": (0, -4.0, 0), "arm_upper.L": (0, 6.0, 0)},
                6: _scale_sinbad_pose(hit2, 0.34),
                8: _scale_sinbad_pose(hit2, 0.10),
                10: {},
            },
            "non-audio-triage: Sinbad-HitReact onset_cue_only (crisp upper-body recoil with 1-frame head-lag)",
        ),
        "DeathSettle": (
            {
                3: d3,
                8: {"spine": (0, 0, 2.6), "head": (9.5, -2.6, -2.4), "arm_upper.R": (-2.0, 0, 0), "arm_lower.R": (0, -4.2, 0), "hand.R": (0, 0, 1.8), "arm_upper.L": (0, 2.2, 0)},
                13: {**d13, "head": (17.5, -4.4, -4.4)},
                17: {**d18, "head": (22.4, -5.1, -5.1)},
                19: d18,
                21: d18,
            },
            "non-audio-triage: Sinbad-DeathSettle direction_cue_only (early mild head/chest flex with small forearm turn into f21 hold)",
        ),
    }


def polish_cast_entry(entry: dict[str, object], out_root: Path, cast_scale: dict[str, float]) -> dict[str, object]:
    key = str(entry["key"])
    batch = str(entry["batch"])
    landmarks = entry["landmarks"]
    base_motions = entry["base_motions"]
    root_lock = entry["root_lock"]
    target_clips: dict[str, str] = entry["clips"]  # type: ignore[assignment]
    is_little_red = bool(entry.get("little_red", False))

    out = out_root / key
    out.mkdir(parents=True, exist_ok=True)
    source = CASTS / batch / "exports" / key

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    rotation = core.export_rotation(preset)
    contract = json.loads((source / "build-report.json").read_text(encoding="utf-8"))["ue_import_contract"]
    body, old_arm = import_geometry(checked_file(source, contract["body"]))
    base, _ = import_geometry(checked_file(source, contract["base"]))
    authored_mesh(body, rotation.inverted())
    authored_mesh(base, rotation.inverted())
    bpy.data.objects.remove(old_arm, do_unlink=True)
    body.modifiers.clear()
    body.vertex_groups.clear()
    arm = make_skin(scene, body, key, landmarks, root_lock)

    rest = np.asarray(mesh_points(body))
    support = rest[:, 2] < contract["base"]["top_uu"] + 0.25
    edges = np.array([tuple(edge.vertices) for edge in body.data.edges], dtype=int)
    scale = cast_scale[key]
    radius_limit = 33.6 / scale

    polished_keys: dict[str, dict[int, tuple[float, ...]]] = {}
    for clip_name in target_clips:
        bkeys = base_motions[clip_name]
        if clip_name == "Idle":
            polished_keys[clip_name] = polish_idle(bkeys)
        elif clip_name == "LungeAttack":
            polished_keys[clip_name] = polish_lunge(bkeys, little_red=is_little_red)
        elif clip_name == "HitReact":
            polished_keys[clip_name] = polish_hit_react(bkeys)
        elif clip_name == "DeathSettle":
            polished_keys[clip_name] = polish_death_settle(bkeys)
        else:
            raise ValueError(f"Unsupported clip {clip_name}")

    reports = {}
    for clip_name, keys in polished_keys.items():
        author_cast(scene, arm, clip_name, keys)
        metrics = sample(scene, body, rest, support, radius_limit, edges, samples_per_frame=2)
        metrics["maxBoardRadiusUU"] = round(metrics["maxRadiusUU"] * scale, 4)
        metrics["videoRefCue"] = target_clips[clip_name]
        reports[clip_name] = metrics
        print(
            f"OK {key:15s} {clip_name:12s} boardR={metrics['maxBoardRadiusUU']:6.3f}/33.6 "
            f"drift={metrics['supportDriftUU']:.4f} disp={metrics['maxDisplacementUU']:5.2f} "
            f"p99={metrics['edgeRatioP99']:.4f}",
            flush=True,
        )

    # Export clips in FBX transform space
    actions = {}
    for clip_name, keys in polished_keys.items():
        author_cast(scene, arm, clip_name, keys)
        actions[clip_name] = (arm.animation_data.action, arm.animation_data.action_slot)
    arm.animation_data.action = None
    set_pose(arm, rotations(IDENTITY))
    core.transform_for_fbx(scene, arm, (body,), Matrix.Scale(preset["temporary_data_scale"], 4) @ rotation)

    for clip_name, (action, slot) in actions.items():
        arm.animation_data.action = action
        arm.animation_data.action_slot = slot
        scene.frame_end = max(polished_keys[clip_name]) + 1
        scene.frame_set(1)
        fbx_path = out / f"AM_{key}_{clip_name}.fbx"
        export_motion(scene, arm, body, preset, fbx_path)
        reports[clip_name]["sha256"] = digest(fbx_path)

    bones = {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}
    fig_report = {"key": key, "bones": bones, "clips": reports}
    (out / "motion-report.json").write_text(json.dumps(fig_report, indent=2) + "\n", encoding="utf-8")
    return fig_report


def polish_sinbad(out_root: Path, cast_scale: dict[str, float]) -> dict[str, object]:
    key = "Sinbad"
    out = out_root / key
    out.mkdir(parents=True, exist_ok=True)
    scale = cast_scale[key]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    body, arm = import_geometry(SINBAD_RIG)
    rest = np.asarray(mesh_points(body))
    edges = np.array([tuple(edge.vertices) for edge in body.data.edges], dtype=int)
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")

    shots = _polished_sinbad_shots()
    reports = {}
    for clip_name, (keys, cue) in shots.items():
        author_sinbad(scene, arm, keys)
        metrics = check_sinbad_motion(scene, body, rest, scale, edges)
        metrics["videoRefCue"] = cue
        fbx_path = out / f"AM_Sinbad_{clip_name}.fbx"
        scene.frame_set(1)
        unit_scale = arm.scale.copy()
        arm.scale = unit_scale * 100
        try:
            export_motion(scene, arm, body, preset, fbx_path)
        finally:
            arm.scale = unit_scale
        metrics["sha256"] = digest(fbx_path)
        reports[clip_name] = metrics
        print(
            f"OK {key:15s} {clip_name:12s} boardR={metrics['maxBoardRadiusUU']:6.3f}/33.6 "
            f"drift={metrics['supportDriftUU']:.4f} disp={metrics['maxDisplacementUU']:5.2f} "
            f"p99={metrics['edgeRatioP99']:.4f}",
            flush=True,
        )

    bones = {bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones}
    unreal_bones = [bone.name.replace(".", "_") for bone in arm.data.bones]
    fig_report = {"key": key, "bones": bones, "unrealBones": unreal_bones, "clips": reports}
    (out / "motion-report.json").write_text(json.dumps(fig_report, indent=2) + "\n", encoding="utf-8")
    return fig_report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.output.mkdir(parents=True, exist_ok=True)

    registry = json.loads((ROOT / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json").read_text(encoding="utf-8"))
    cast_scale = {row["key"]: row["budgetUU"] / row["figureTopUU"] for row in registry["fighters"]}

    summary: dict[str, object] = {}
    total_clips = 0

    for entry in CAST_POLISH_PLAN:
        rep = polish_cast_entry(entry, args.output, cast_scale)
        summary[str(entry["key"])] = rep
        total_clips += len(rep["clips"])  # type: ignore[arg-type]

        clone_key = entry.get("clone_to")
        if clone_key:
            ckey = str(clone_key)
            cdir = args.output / ckey
            cdir.mkdir(parents=True, exist_ok=True)
            sdir = args.output / str(entry["key"])
            c_clips = {}
            for cname, cdata in rep["clips"].items():  # type: ignore[union-attr]
                src_fbx = sdir / f"AM_{entry['key']}_{cname}.fbx"
                dst_fbx = cdir / f"AM_{ckey}_{cname}.fbx"
                shutil.copyfile(src_fbx, dst_fbx)
                c_clips[cname] = {**cdata, "sha256": digest(dst_fbx)}
            crep = {"key": ckey, "bones": rep["bones"], "sharedSkeletonOf": entry["key"], "clips": c_clips}
            (cdir / "motion-report.json").write_text(json.dumps(crep, indent=2) + "\n", encoding="utf-8")
            summary[ckey] = crep
            total_clips += len(c_clips)
            print(f"OK {ckey:15s} mirrored {len(c_clips)} clips from {entry['key']}", flush=True)

    srep = polish_sinbad(args.output, cast_scale)
    summary["Sinbad"] = srep
    total_clips += len(srep["clips"])  # type: ignore[arg-type]

    manifest = {
        "schema": "unmatched.video-ref-anim-polish/1",
        "date": "2026-11-30",
        "triageSource": "docs/art-pipeline/animation-refs/tabletop-metal/flow-continuation/non-audio-triage.json",
        "figureCount": len(summary),
        "clipCount": total_clips,
        "figures": summary,
    }
    (args.output / "polish-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nDONE: {total_clips} polished clips across {len(summary)} figures -> {args.output / 'polish-manifest.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
