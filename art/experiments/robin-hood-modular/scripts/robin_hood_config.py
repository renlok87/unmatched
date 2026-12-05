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

# V45 CC0 Studio Realistic Male Head calibrated 1:1 to robin-hood-front.png (concept_grid_robin.png)
FACE_LANDMARKS = {
    "neck_base":    Vector(( 0.000,  0.004, 1.438)),
    "head_pivot":   Vector(( 0.000,  0.004, 1.528)),
    "head_top":     Vector(( 0.000,  0.004, 1.724)),
    "jaw_pivot":    Vector(( 0.000, -0.042, 1.560)),
    "nose_tip":     Vector(( 0.000, -0.099, 1.6075)),
    "mouth_center": Vector(( 0.000, -0.082, 1.5732)),
    "eye_l":        Vector(( 0.0300, -0.0642, 1.6352)),
    "eye_r":        Vector((-0.0300, -0.0642, 1.6352)),
}

# V46 Pixel-verified 1:1 from robin_head_grid.png (1086x1448, bottom-up Y: pupils x=507/549 y=1288, brow y=1297, nose y=1261, mouth y=1243, chin y=1215)
# Locked to CC0_Head_Male at scale_xyz=(0.86, 0.82, 0.84) with lengthened nose -> <0.5px alignment across brow, eyes, nostrils, lips & chin!
PROJ_CALIB = {
    "cx": 528.0,
    "cy_eye": 1285.0,
    "sx": 742.0,
    "sz": 770.0,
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
