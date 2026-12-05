"""Parametric configuration for AAA Modular Robin Hood (Unmatched: Robin Hood vs Bigfoot, Pipeline v2.0)."""
from pathlib import Path
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
EXP_ROOT = REPO_ROOT / "art" / "experiments" / "robin-hood-modular"
WORK_DIR = EXP_ROOT / "work"
TEX_DIR = EXP_ROOT / "textures"
BAKED_DIR = TEX_DIR / "baked"
FABRIC_DIR = TEX_DIR / "fabrics"
EXPORT_DIR = EXP_ROOT / "export"
FBX_DIR = EXPORT_DIR / "fbx"
RENDER_DIR = EXP_ROOT / "renders"
UE_RENDER_DIR = RENDER_DIR / "ue5"

RAW_GLB = REPO_ROOT / "art/pipeline-candidates/ASSET-ROBIN-HOOD-001/20261127-h2-tripo/source/robin-hood-h2-tripo-9b24d073-parts16.glb"
CONCEPT_FRONT = REPO_ROOT / "art/imagegen/concept-robin-hood-codex/design/robin-hood-front.png"

# Empirically measured from robin-hood-h2-tripo-9b24d073-parts16.glb (centered strictly on body midline X!)
RAW_CENTER_X = -0.0304
RAW_CENTER_Y = -0.0040
RAW_FLOOR_Z = 0.0534
SCALE = 1.9071

# V21b Midline-profile verified from tripo_part_13 (nose_tip=1.608, mustache_ridge=1.591, actual mouth_part=1.580, mentolabial=1.568, chin=1.536!)
FACE_LANDMARKS = {
    "neck_base":    Vector(( 0.000, -0.002, 1.438)),
    "head_pivot":   Vector(( 0.000, -0.004, 1.528)),
    "head_top":     Vector(( 0.000, -0.004, 1.745)),
    "jaw_pivot":    Vector(( 0.000, -0.018, 1.552)),
    "nose_tip":     Vector(( 0.000, -0.115, 1.608)),
    "mouth_center": Vector(( 0.000, -0.095, 1.580)),
    "eye_l":        Vector(( 0.0305, -0.0642, 1.6352)),
    "eye_r":        Vector((-0.0305, -0.0642, 1.6352)),
}

# V31 Exact 7-landmark verified against robin-hood-front.png (chin pixel matched 1:1 -> sz=768.0!)
PROJ_CALIB = {
    "cx": 529.0,
    "cy_eye": 1289.0,
    "sx": 722.0,
    "sz": 768.0,
}


def ensure_dirs():
    for d in (WORK_DIR, BAKED_DIR, FABRIC_DIR, EXPORT_DIR, FBX_DIR, RENDER_DIR, UE_RENDER_DIR):
        d.mkdir(parents=True, exist_ok=True)


def apose_arm_chain(side: int):
    """Symmetric 45-degree A-Pose arm chain (+1 = Left/+X bow hand, -1 = Right/-X draw hand)."""
    s = float(side)
    clav = Vector((s * 0.048,  0.004, 1.398))
    sh   = Vector((s * 0.188,  0.004, 1.380))
    elb  = Vector((s * 0.402,  0.016, 1.168))
    wri  = Vector((s * 0.600,  0.008, 0.972))
    hy = (wri - elb).normalized()
    hx = Vector((0.0, -1.0, 0.0))
    hz = hx.cross(hy).normalized()
    if hz.z < 0.0:
        hz = -hz
    hx = hy.cross(hz).normalized()
    if hx.y > 0.0:
        hx = -hx
    palm_grip = wri + hy * 0.056 - hz * 0.026
    return {
        "clav": clav, "shoulder": sh, "elbow": elb, "wrist": wri,
        "hx_thumb": hx, "hy_distal": hy, "hz_dorsal": hz,
        "palm_grip": palm_grip,
    }


def apose_leg_chain(side: int):
    """Symmetric standing leg chain matching Robin Hood's cuffed ranger boots (X=+-0.22)."""
    s = float(side)
    return {
        "hip":   Vector((s * 0.104,  0.000, 0.875)),
        "knee":  Vector((s * 0.165, -0.012, 0.470)),
        "ankle": Vector((s * 0.220,  0.006, 0.092)),
        "ball":  Vector((s * 0.236, -0.108, 0.028)),
        "toe":   Vector((s * 0.244, -0.180, 0.022)),
    }
