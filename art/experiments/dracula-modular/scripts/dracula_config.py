"""Parametric configuration for AAA Modular Dracula (Unmatched: Cobble & Fog, Pipeline v2.0)."""
from pathlib import Path
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
EXP_ROOT = REPO_ROOT / "art" / "experiments" / "dracula-modular"
WORK_DIR = EXP_ROOT / "work"
TEX_DIR = EXP_ROOT / "textures"
BAKED_DIR = TEX_DIR / "baked"
FABRIC_DIR = TEX_DIR / "fabrics"
EXPORT_DIR = EXP_ROOT / "export"
FBX_DIR = EXPORT_DIR / "fbx"
RENDER_DIR = EXP_ROOT / "renders"
UE_RENDER_DIR = RENDER_DIR / "ue5"

RAW_GLB = REPO_ROOT / "art/pipeline-candidates/ASSET-DRACULA-001/20261127-h2-tripo/source/dracula-h2-tripo-629e3e8b-parts12.glb"
CONCEPT_FRONT = REPO_ROOT / "art/imagegen/concept-dracula-codex/design/dracula-front.png"

# Empirically measured from dracula-h2-tripo-629e3e8b-parts12.glb -> 1.82m tall aristocratic vampire
RAW_CENTER_X = 0.0000
RAW_CENTER_Y = -0.0057
RAW_FLOOR_Z = 0.0511
SCALE = 1.9181

# V45 CC0 Studio Realistic Male Head calibrated 1:1 to dracula-front.png (concept_grid_dracula.png)
FACE_LANDMARKS = {
    "neck_base":    Vector(( 0.000,  0.004, 1.485)),
    "head_pivot":   Vector(( 0.000,  0.004, 1.568)),
    "head_top":     Vector(( 0.000,  0.004, 1.772)),
    "jaw_pivot":    Vector(( 0.000, -0.042, 1.596)),
    "nose_tip":     Vector(( 0.000, -0.098, 1.648)),
    "mouth_center": Vector(( 0.000, -0.080, 1.6114)),
    "eye_l":        Vector(( 0.0283, -0.0628, 1.6772)),
    "eye_r":        Vector((-0.0283, -0.0628, 1.6772)),
}

# V46 Pixel-verified 1:1 from dracula_head_grid.png (1086x1448, bottom-up Y: pupils x=517/563 y=1320, brow y=1332, nose y=1292, mouth y=1273, chin y=1246)
# Locked to CC0_Head_Male at scale_xyz=(0.88, 0.82, 0.84) with lengthened aquiline nose -> <1px alignment across brow, eyes, nostrils, lips & chin!
PROJ_CALIB = {
    "cx": 540.0,
    "cy_eye": 1320.0,
    "sx": 795.0,
    "sz": 813.0,
}


def ensure_dirs():
    for d in (WORK_DIR, BAKED_DIR, FABRIC_DIR, EXPORT_DIR, FBX_DIR, RENDER_DIR, UE_RENDER_DIR):
        d.mkdir(parents=True, exist_ok=True)


def apose_arm_chain(side: int):
    """Symmetric 45-degree A-Pose arm chain (+1 = Left/+X, -1 = Right/-X) for 1.82m Dracula."""
    s = float(side)
    clav = Vector((s * 0.048,  0.008, 1.448))
    sh   = Vector((s * 0.186,  0.010, 1.430))
    elb  = Vector((s * 0.402,  0.022, 1.215))
    wri  = Vector((s * 0.600,  0.014, 1.018))
    hy = (wri - elb).normalized()
    hx = Vector((0.0, -1.0, 0.0))  # +thumb forward (-Y)
    hz = hx.cross(hy).normalized()
    if hz.z < 0.0:
        hz = -hz
    hx = hy.cross(hz).normalized()
    if hx.y > 0.0:
        hx = -hx
    # Ensure palm faces inward/downward (-hz)
    palm_grip = wri + hy * 0.056 - hz * 0.026
    return {
        "clav": clav, "shoulder": sh, "elbow": elb, "wrist": wri,
        "hx_thumb": hx, "hy_distal": hy, "hz_dorsal": hz,
        "palm_grip": palm_grip,
    }


def apose_leg_chain(side: int):
    """Symmetric standing leg chain matching Tripo shoes (X=+-0.21, grounded at Z=0.0)."""
    s = float(side)
    return {
        "hip":   Vector((s * 0.102,  0.002, 0.905)),
        "knee":  Vector((s * 0.155, -0.010, 0.490)),
        "ankle": Vector((s * 0.210,  0.010, 0.088)),
        "ball":  Vector((s * 0.228, -0.105, 0.026)),
        "toe":   Vector((s * 0.236, -0.175, 0.020)),
    }
