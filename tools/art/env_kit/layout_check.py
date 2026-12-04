#!/usr/bin/env python3
"""Validate the perimeter environment layouts of the original-map boards (ENV-MAPS track E, P1b).

Contract: unreal/Unmatched/Config/ArtBoards/EnvLayouts/<map>.layout.json, schema
`unmatched.env-layout/1` (map = marmoreal | sarpedon). CPU only (numpy; PIL for the optional debug
images) - no UE, Blender or GPU.

Board-actor space (uu): origin = map centre, +X right on the K1 screen, +Y towards the K1 camera
(near side), Z up, map plane Z ~ 0 (the image lies at Z = -0.5), stone tray top Z = -3.
The map is 1337 x 866 px at 2/3 uu per px (891.333 x 577.333 uu); the wooden frame adds 24 uu, so
the frame's outer rectangle is |X| <= 469.667, |Y| <= 312.667.

Prop convention (= the processed meshes of tools/art/env_kit/env_kit_build.py, UM_FBX_v1):
- pivot = base centre; the processed mesh already has its target size (KIT below): height unless
  the target says length / diameter (= the longest horizontal extent);
- mesh local axes: +X = FRONT (the Tripo 'front' reference view, glTF +Z), Y = width, Z = up;
- yawDeg = the UE actor yaw about +Z (+yaw turns +X towards +Y). yaw 90 turns the front to the K1
  camera (+Y, near side) with the width along X; 180 faces -X (west), 0 faces +X (east), -90 faces -Y
  (far side);
- scale multiplies the processed mesh uniformly.

Checks (every one is an error unless marked warn):
 1. schema: keys, types, map / boardId, mesh paths /Game/EnvKit/<Kit>/SM_Env_<Name> with Name from
    the fixed set and the kit folder that owns it, unique ids, <= 6 point lights without shadows;
 2. tray / apron: tray.halfX = frameHalfX + max(apron.w, apron.e), tray.halfY = frameHalfY +
    (apron.n + apron.s) / 2, tray.offsetY = (apron.s - apron.n) / 2 (tray centre Y; negative = shifted
    to the far side); the tray IS the one shared stone tray T2 of both maps (TRAY_T2: SM_TableBase_T2 at scale 1,
    ENV-U10 'единая каменная подложка'); every prop's base footprint lies on the tray (LIP_UU inside its edge),
    warn when it reaches into the rocky lip band (RIM_UU inside the edge, where T2 rocks rise up to Z +2);
 3. frame: no prop's full oriented footprint enters the frame rectangle (+ FRAME_GAP_UU), and the axis-aligned
    box of the rotated prop box stays off the map rectangle (= S08EnvLayout.cpp BoxOverlapsMap, the UE
    'intrusions' counter);
 4. near band (Y > frameHalfY, |X| < frameHalfX, i.e. between the map and the camera): props there
    are at most NEAR_MAX_H_UU tall;
 5. base footprints of props do not overlap (tree crowns may; two wall modules - MODULAR - may
    interpenetrate by <= JOINT_TOL_UU at a joint);
 6. occlusion: every prop's oriented bounding box (processed size x scale; tall tops included) is
    projected with the K1 camera model (tools/art/map_surface/k1_mock.py: HFOV 35, pitch -55,
    yaw -90, 1920 x 1080) at the K1 overview D0 = the fit s08_fit_distance(map half extents) (~1872 uu) x the
    board profile's k1DistanceMul (ENV-U9, S08ArtBoardProfiles.json: 1.25 -> ~2340 uu) and every distance the
    mouse wheel can settle on (wheel_zooms: notches of x1.25 clamped to [300 uu, fit / 0.65 = ~2880 uu], i.e. zoom
    0.8125x .. 7.80x of D0, FS08CameraZoomConfig defaults + FS08CameraZoom::MaxDistance) plus 1.2x / 1.6x of D0,
    looking at the board centre and - from 1.2x of D0 on (follow mode, focus = space centre + 28 uu Z, as
    AS08FlowGameMode::UpdateBoardCamera) - at every space. The convex hull of the projected box must
    stay MARGIN_PX (4 px at 1080p) away from every space circle's projected disk (radius =
    spaceRadiusPx + 0.5 px painted ring). A prop point above the ground whose projection falls inside a
    circle's disk is always in front of that circle, so screen overlap = occlusion;
 7. shadows: the key light of the art profiles (k1_mock.KEY_LIGHT_ROT = (-55, 30, 0), travelling
    towards +X / +Y) projects every castShadow prop's box onto Z = 0; the shadow must not touch any
    space circle (warn below SHADOW_WARN_UU);
 8. warn: 10..72 props (PROPS_RANGE); tall props (> TALL_H_UU) in the near half (Y > 0) whose footprint reaches the frame's X
    columns (+ TALL_SIDE_UU; a tall prop wholly beside the frame leans outwards in the K1 perspective and check 6
    measures it exactly); crowns overhanging the tray edge by > 60 uu; lights inside the frame rectangle or off the tray.
 9. ground (ENV-U10, optional section - warn when absent; validate_ground, = S08EnvGround.cpp): mode 'runtime',
    material /Game/EnvKit/Ground/MI_EnvGround_<Kit>, z in (-3, -0.5), frameOverlapUU in [0, 20], insetUU in
    [0, 200], splatRect [minX, minY, maxX, maxY] covering the tray top - inset, the tray top minus the frame hole =
    4 strips (S08EnvGround::Strips), and the splat PNG (tools/art/env_kit/ground_splat.py) present with the
    recorded splatSha256.
10. K1 framing (P4, concept review gap 4): every prop of K1_FRAMED[<map>] has its whole oriented box inside the K1
    overview frame (D0, 1920 x 1080, >= K1_FRAME_MARGIN_PX from the edge); every prop's in-frame share of its projected
    box is reported (column 'K1 in frame', * = K1_FRAMED).
11. Fab duplicates (P5c track F): /Game/EnvKit/Fab/<Kit>/SM_EnvFab_<Name> of the pick file FAB_PICKS
    (art/pipeline-candidates/ASSET-ENV-KIT-001/20261001-fab-p5c/scripts/fab-picks.json, written for
    tools/art/env_kit/ue_import_fab_picks.py). Their pivot is the pack pivot, not the base centre: the box is the pack
    bounds (bboxMin / bboxMax at scale 1) x scale, rotated about the pivot; the base footprint of check 5 is the pick's
    'base' box (tree trunk / bush root) or the whole bounds footprint; the scale must lie in the pick's scaleRange.
    A Fab prop whose loc z is above the tray top (+ MOUNT_DZ_UU) is 'mounted' (vines on walls / palisades, flowers in
    urns): it skips the base-overlap check 5 and the z warning; every other check applies. A path into a pack folder
    (the duplicates are the only way in) is an error, a NoAI pack path (Megaplant_Library, StyleHex_Studio) names the
    rule: NoAI assets only in the user's layout variant overlay, never in <map>.layout.json. The report adds the
    instance triangles per map (ENVKIT_TRIS / the picks' LOD0 'tris').

12. P8 scene variant (ENV-MAPS P8 path 1, check_scene / --scene): the overlay EnvLayouts/sarpedon.scene.layout.json
    merged on sarpedon.layout.json (Python twin of S08EnvLayout MergeOverlay: no lights / ground / tray / apron in an
    overlay). The new baked meshes /Game/EnvMaps/Sarpedon/Scene/SM_Env_S_<Name> (island, ship, fort, palisade, piles,
    banner; vertices authored in board space -> yaw 0, scale 1 at their pivot) are measured by their geometry, not a
    box: tools/art/concept_scene/scene-proxies.sarpedon.json holds, per mesh, the 3D convex hulls of its vertices ABOVE
    the map plane clustered in cells (nothing below Z 0 outside the map can cover a circle or cast a shadow onto it).
    Rule 6 (cell occlusion, MARGIN_PX at every camera pose of camera_set) and rule 7 (key-light shadow on Z 0 off
    every circle) run on every prop of the merged layout: kit / Fab / ConceptPaste props by their oriented box (ENVCP
    sizes for /Game/EnvKit/ConceptPaste/SM_EnvCP_*), the scene meshes by their cluster hulls; trees / bushes within
    SCENE_TREE_NO_SHADOW_UU of the frame must not cast shadows (task R5); Fab scale ranges and NoAI as rule 11.
    The tray / apron / near-band rules 2 / 4 do not apply (the tray is hidden in the scene mode, the island replaces it).
    P9: the frame band, the procedural ship and the cascade (SM_Env_S_FrameBand / Ship / Cascade / CascadeFoam) are
    scene meshes like the others (same proxies, rules 6 / 7); in addition no scene-mesh geometry above Z 0 may lie over
    frame-002 or the map field (|X| < 469.667 and |Y| < 312.667): the frame band wraps frame-002, it never covers it.

Usage:
  python -B tools/art/env_kit/layout_check.py                       # both maps, text report
  python -B tools/art/env_kit/layout_check.py --scene               # + the P8 scene overlay of Sarpedon (rule 12)
  python -B tools/art/env_kit/layout_check.py --maps sarpedon --images C:/tmp/envmaps-research/p1b/layout
  python -B tools/art/env_kit/layout_check.py --json report.json
  python -B tools/art/env_kit/layout_check.py --selftest            # synthetic cases (27)
Prop sizes come from the env kit build reports (--build-reports, reports/assets/SM_Env_<Name>.build.json:
UE X = depth, Y = width, Z = height; the P5 props from EXTRA_BUILD_REPORTS, the Blender back-wall modules from the
lane-K build report BACKWALL_REPORT) when present, else from the KIT table; the run prints whether they agree.
Debug images (--images DIR, CPU / PIL only): <map>-top.png (orthographic top view, footprints, lights,
K1 / zoom-out ground frusta) and <map>-k1.png (K1 overview, D0), plus <map>-out.png (the zoom-out limit
fit / 0.65) and <map>-wide.png (the concept camera, fit x 1.45). They draw the flat map illustration (out of git, ENV-U3:
--map-images) and, when the Tripo source GLBs are present (--glb-dir, out of git), flat-shaded
previews of the real meshes; otherwise shaded boxes. Exit code 1 on any error.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/art/map_surface"))
from _common import repo_root  # noqa: E402
import k1_mock  # noqa: E402  (HFOV 35 / pitch -55 / yaw -90 pinhole, s08_fit_distance)

MAIN = repo_root(Path(__file__))  # main checkout (out-of-git inputs)
SCHEMA = "unmatched.env-layout/1"
MAPS = {"marmoreal": {"boardId": "c121b47f8d6eb28daccb76d05", "kit": "Marmoreal"},
        "sarpedon": {"boardId": "c7fa64a26c29a0835f2383e63", "kit": "Sarpedon"}}
SRC_W, SRC_H, UU_PER_PX = 1337, 866, 2.0 / 3.0
MAP_HX, MAP_HY = SRC_W * UU_PER_PX / 2, SRC_H * UU_PER_PX / 2  # 445.667 x 288.667
FRAME_UU = 24.0
FRAME_HX, FRAME_HY = MAP_HX + FRAME_UU, MAP_HY + FRAME_UU  # 469.667 x 312.667
TRAY_TOP_Z = -3.0
RING_EXTRA_PX = 0.5          # painted ring outer edge 63.43 px vs spaceRadiusPx 63
MARGIN_PX = 4.0              # clearance around every circle at 1080p
SCREEN = (1920, 1080)
# FS08CameraZoomConfig defaults (S08ArtHud.h): D0 = the K1 overview = fit x k1DistanceMul (ENV-U9, read from the board
# profile), farthest = max(D0, fit / OverviewOutRatio) (the far limit stays with the fit: 2880 uu = 0.8125x of the map
# boards' 2340 uu D0), nearest = MinDistanceUU (absolute), one wheel notch = x / WheelStepFactor, follow-selection
# from FollowFromZoom of D0. The wheel steps are computed in camera_set().
ZOOM_OUT = 0.65              # OverviewOutRatio (of the fit)
WHEEL_STEP = 1.25            # WheelStepFactor
MIN_DIST_UU = 300.0          # MinDistanceUU
FOLLOW_FROM = 1.2            # FollowFromZoom
ZOOMS_FIXED = (1.2, 1.6)     # the follow threshold and the 03 §2 K2 zoom (FocusZoom), besides the wheel steps
FOLLOW_Z = 28.0              # UpdateBoardCamera: focus = CellToWorld + (0, 0, 28)
NEAR_UU = 10.0               # UE near clip plane (GNearClippingPlane): nothing nearer to the camera is drawn
LIP_UU = 8.0                 # base footprint stays this far inside the tray edge
# ENV-U10 (track TRAY, 2026-10-01): the ONE shared stone tray of both map boards = the flat top of SM_TableBase_T2
# (art/pipeline-candidates/ASSET-TABLE-BASE-001/20261001-tray-t2, placed at scale 1 at (0, offsetY); the ground
# track reads the same numbers from C:/tmp/envmaps-research/p2/tray-extents.json). Both layouts carry exactly this.
TRAY_T2 = {"halfX": 780.0, "halfY": 470.0, "offsetY": -45.0}
# Large Co-op 1637x1131 boards (mcminnville-or, point-pleasant): T2-LG tray + ASSET-MAP-FRAME-002-LG
TRAY_T2_LG = {"halfX": 880.0, "halfY": 570.0, "offsetY": -50.0}
LARGE_COOP_MAPS = frozenset({"mcminnvilleor", "pointpleasant"})
RIM_UU = 20.0                # rocky lip band of T2 inside the tray edge (rock tops up to Z +2 there): warn for props
FRAME_GAP_UU = 2.0
NEAR_MAX_H_UU = 25.0
TALL_H_UU = 120.0
TALL_SIDE_UU = 60.0          # 8.: a near-half tall prop warns only when its footprint reaches |X| < FRAME_HX + this
# 10. props whose whole box must lie in the K1 overview frame (concept review gap 4: the Sarpedon hull read as a sliver
# in the top-right corner of K1)
K1_FRAMED = {"sarpedon": ("hull-e1", "hull-e2")}
K1_FRAME_MARGIN_PX = 0.0
MAX_POINT_LIGHTS = 6
# P5 track A (2026-10-01): 28 -> 48 (WARN guide only; every error rule is unchanged). P5 dresses both maps with the new
# small props of concept-review gaps 4 / 6 / 7 / 12: Marmoreal 21 -> 41 (5 back-wall modules, 12 balustrade segments,
# 3 hedge beds), Sarpedon 24 -> 42 (8 barrels / crates, 3 lantern posts, 2 banners, 5 rock outcrops). The new meshes
# are 4.3k-7.8k triangles (back wall 9.4k-9.7k), no collision, no new light; the environment cost has to be re-measured
# with tools/art/render/render_bench.py at the next packaged run (not done in this CREATE stage).
# P4 (2026-10-01): 18 -> 28. The P3 packaged bench (docs/game-design/evidence/ENV-MAPS/p3-packaged-2026-10-01/bench)
# measured the whole environment at +0.4-0.46 ms GPU at K1, mostly the point lights and Lumen; the props are decor
# meshes of <= 12k triangles without collision, so a few more instances stay far inside the budget (perf was NOT
# re-measured in P4: re-measure with tools/art/render/render_bench.py at the next packaged run).
# P5c track F (2026-10-01): 48 -> 72 (WARN guide only). The Fab vines / flower clumps are tiny instances (20-600
# triangles, the vines mounted on walls), so the prop count grows faster than the cost; the per-map instance triangles
# are reported instead (tris_report) and are what the integrate stage re-measures with render_bench.py.
PROPS_RANGE = (10, 72)
CROWN_OVERHANG_WARN_UU = 60.0
SHADOW_WARN_UU = 10.0
MODULAR = {"ArcadeBay", "Portal", "Palisade", "Hull", "Balustrade",  # wall modules may interpenetrate at a joint
           "BackWall_BayDoor", "BackWall_BayWindows", "BackWall_Centre"}
JOINT_TOL_UU = 8.0

# name -> (kit folder, Tripo asset, GLB extent (x width, y up, z depth=front), target (kind, uu),
#          base footprint fraction of (w, d) or None = the whole box)
# Extents: POSITION min/max of art/pipeline-candidates/ASSET-ENV-KIT-001/20260930-tripo-h31/source/*.glb
# (base at y = 0, centred in x / z). Targets: the P1 proposal (uu = cm).
KIT = {
    "ArcadeBay": ("Marmoreal", "ENV-M-ARCADE-BAY", (0.7893, 0.9765, 0.2312), ("height", 130.0), None),
    "Portal": ("Marmoreal", "ENV-M-PORTAL", (0.8373, 0.9791, 0.3238), ("height", 150.0), None),
    "Cherry": ("Marmoreal", "ENV-M-CHERRY", (0.9779, 0.9588, 0.7559), ("height", 180.0), (0.40, 0.40)),
    "PlinthBall": ("Marmoreal", "ENV-M-PLINTH-BALL", (0.4190, 0.9778, 0.4190), ("height", 60.0), None),
    "LanternPlinth": ("Marmoreal", "ENV-M-LANTERN-PLINTH", (0.3515, 0.9816, 0.3515), ("height", 70.0), None),
    "Urn": ("Marmoreal", "ENV-M-URN", (0.9541, 0.9731, 0.6570), ("height", 35.0), (0.55, 0.60)),
    "Cypress": ("Marmoreal", "ENV-M-CYPRESS", (0.3122, 0.9787, 0.2816), ("height", 110.0), (0.60, 0.60)),
    "FortRuin": ("Sarpedon", "ENV-S-FORT-RUIN", (0.9787, 0.6569, 0.3045), ("height", 110.0), None),
    "Tree": ("Sarpedon", "ENV-S-TREE", (0.9773, 0.9353, 0.7134), ("height", 190.0), (0.40, 0.40)),
    "Hull": ("Sarpedon", "ENV-S-HULL", (0.9770, 0.8349, 0.2092), ("length", 300.0), None),
    "Cannon": ("Sarpedon", "ENV-S-CANNON", (0.6842, 0.5807, 0.9735), ("length", 45.0), None),
    "Campfire": ("Sarpedon", "ENV-S-CAMPFIRE", (0.9741, 0.4114, 0.9779), ("diameter", 40.0), None),
    "Palisade": ("Sarpedon", "ENV-S-PALISADE", (0.9770, 0.9426, 0.1969), ("height", 70.0), None),
    "Rope": ("Sarpedon", "ENV-S-ROPE", (0.9789, 0.4655, 0.9483), ("diameter", 22.0), None),
    # P5 (art/pipeline-candidates/ASSET-ENV-KIT-001/20261001-tripo-h31-p5/source/*.glb; ENV-M-CHERRY-V2 not used: ENV-U13)
    "Barrel": ("Sarpedon", "ENV-S-BARREL", (0.7480, 0.9776, 0.7480), ("height", 28.0), None),
    "CrateStack": ("Sarpedon", "ENV-S-CRATE-STACK", (0.9779, 0.8937, 0.4382), ("height", 45.0), None),
    "LanternPost": ("Sarpedon", "ENV-S-LANTERN-POST", (0.5832, 0.9771, 0.2581), ("height", 95.0), None),
    "Banner": ("Sarpedon", "ENV-S-BANNER", (0.4643, 0.9764, 0.1586), ("height", 120.0), None),
    "RockOutcrop": ("Sarpedon", "ENV-S-ROCK-OUTCROP", (0.9783, 0.8501, 0.7448), ("height", 70.0), None),
    "Balustrade": ("Marmoreal", "ENV-M-BALUSTRADE", (0.9795, 0.3009, 0.0939), ("length", 150.0), None),
    "HedgeBed": ("Marmoreal", "ENV-M-HEDGE-BED", (0.9782, 0.2967, 0.1742), ("length", 150.0), None),
    # Blender lane K (ASSET-ENV-M-BACKWALL-001, no GLB): extents = the module bounds in uu (width, height, depth), so the
    # target height gives scale 1; the pivot is the back face, see LOCAL_CENTRE_X
    "BackWall_BayDoor": ("Marmoreal", "ENV-M-BACKWALL", (152.3, 235.0, 30.792), ("height", 235.0), None),
    "BackWall_BayWindows": ("Marmoreal", "ENV-M-BACKWALL", (152.3, 235.0, 30.792), ("height", 235.0), None),
    "BackWall_Centre": ("Marmoreal", "ENV-M-BACKWALL", (186.0, 255.0, 25.345), ("height", 255.0), None),
}
# local X (depth, front = +X) of the bounds centre at scale 1 when the pivot is not the base centre: the back-wall
# modules span x -16 .. +14.792 (bays) / +9.345 (centre) (lane-K build report boundsUeLocalUU)
LOCAL_CENTRE_X = {"BackWall_BayDoor": -0.604, "BackWall_BayWindows": -0.604, "BackWall_Centre": -3.3275}
BUILD_REPORTS = ROOT / "art/pipeline-candidates/ASSET-ENV-KIT-001/20260930-tripo-h31/reports/assets"
P5_RUN = ROOT / "art/pipeline-candidates/ASSET-ENV-KIT-001/20261001-tripo-h31-p5"
EXTRA_BUILD_REPORTS = (P5_RUN / "reports/assets",)  # searched after --build-reports for SM_Env_<Name>.build.json
BACKWALL_REPORT = ROOT / "art/pipeline-candidates/ASSET-ENV-M-BACKWALL-001/20261001-backwall-v1/reports/build-report.json"
GLB_DIR_OF = {n: P5_RUN / "source" for n in ("Barrel", "CrateStack", "LanternPost", "Banner", "RockOutcrop",
                                             "Balustrade", "HedgeBed")}  # debug-image meshes (out of git)
PROCESSED: dict[str, tuple[float, float, float]] = {}  # name -> (w, d, h) at scale 1 from the build reports
TURNS: dict[str, float] = {}  # name -> yaw the processing track applied to the raw mesh (.blend +Z, deg)
MESH_RE = re.compile(r"^/Game/EnvKit/(Marmoreal|Sarpedon)/SM_Env_([A-Za-z]+(?:_[A-Za-z]+)?)$")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
# 11. P5c track F: the Fab duplicates (tools/art/env_kit/ue_import_fab_picks.py); mesh_name() gives FAB_PREFIX + Name
FAB_PICKS = ROOT / "art/pipeline-candidates/ASSET-ENV-KIT-001/20261001-fab-p5c/scripts/fab-picks.json"
FAB_MESH_RE = re.compile(r"^/Game/EnvKit/Fab/(Marmoreal|Sarpedon)/SM_EnvFab_([A-Za-z0-9]+)$")
FAB_PREFIX = "Fab_"
MOUNT_DZ_UU = 1.0            # a Fab prop with loc z > TRAY_TOP_Z + this hangs on / stands in another prop
FAB_MIN_THICK_UU = 1.0       # flat vine cards (0-uu bounds) get this footprint thickness
PACK_ROOTS = ("StylizedForest", "Fantasy_Forest", "Vine_Plants", "Flowers_Pots", "Stylish_Fire_VFX",
              "FreeParticle_SoftTofu", "Particles_Wind_Control_System", "WaterMaterials")
NOAI_ROOTS = ("Megaplant_Library", "StyleHex_Studio")  # ENV-U14: only the user's variant overlay, never here
# 12. P8 scene variant (tools/art/concept_scene): baked meshes measured by cluster hulls of their geometry above Z 0
SCENE_DIR = ROOT / "tools/art/concept_scene"
SCENE_PROXIES = SCENE_DIR / "scene-proxies.sarpedon.json"
SCENE_LAYOUT = ROOT / "unreal/Unmatched/Config/ArtBoards/EnvLayouts/sarpedon.scene.layout.json"
SCENE_MESH_RE = re.compile(r"^/Game/EnvMaps/Sarpedon/Scene/SM_Env_S_([A-Za-z]+)$")
SCENE_TREE_NO_SHADOW_UU = 60.0
ENVCP_MESH_RE = re.compile(r"^/Game/EnvKit/ConceptPaste/SM_EnvCP_([A-Za-z]+)$")
# P7 ConceptPaste details (art/pipeline-candidates/ASSET-ENV-CONCEPT-PASTE-001/20261001-p7/reports/build-report.json
# boundsUeLocalUU (x depth, y width, z height) at scale 1, pivot = base centre); the cannon copy = the kit cannon
ENVCP = {"LanternHead": (15.431, 18.591, 38.112), "Cannon": (45.0, 31.624, 26.841), "BannerCloth": (94.247, 129.198, 97.455)}
# Starter CC0 MapKitLibrary assets (docs/art-pipeline/map-kits/starter-cc0-ue5-import-report.json)
STARTER_CC0_REPORT = ROOT / "docs/art-pipeline/map-kits/starter-cc0-ue5-import-report.json"
STARTER_CC0_MESH_RE = re.compile(
    r"^/Game/EnvKit/MapKitLibrary/StarterCC0/Models/([A-Za-z0-9_-]+)/(SM_MK_[A-Za-z0-9_]+)$"
)
STARTER_CC0_FOLIAGE_TOKENS = ("tree", "pine", "shrub", "fern")


def load_starter_cc0(path: Path = STARTER_CC0_REPORT) -> dict[str, dict]:
    """Package path -> bounds/tris metadata from starter-cc0-ue5-import-report.json ({} if absent)."""
    if not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for m in data.get("models", []):
        pkg = m.get("package")
        if pkg and m.get("boundsMinUU") and m.get("boundsMaxUU"):
            out[pkg] = {
                "slug": str(m.get("slug", "")),
                "boundsMinUU": [float(v) for v in m["boundsMinUU"]],
                "boundsMaxUU": [float(v) for v in m["boundsMaxUU"]],
                "boundsSizeUU": [float(v) for v in m.get("boundsSizeUU", [0.0, 0.0, 0.0])],
                "tris": int(m.get("trianglesLod0", 0)),
            }
    return out


STARTER_CC0: dict[str, dict] = load_starter_cc0()
# Wave12 / Wave34 MapKitLibrary assets (docs/art-pipeline/map-kits/wave{12,34}-ue5-import-report.json)
WAVE12_REPORT = ROOT / "docs/art-pipeline/map-kits/wave12-ue5-import-report.json"
WAVE34_REPORT = ROOT / "docs/art-pipeline/map-kits/wave34-ue5-import-report.json"
WAVE_MESH_RE = re.compile(
    r"^/Game/EnvKit/MapKitLibrary/(Wave12|Wave34)/(?:(?:Hero|HeroProps)/|Models/([A-Za-z0-9_-]+)/)(SM_(?:W12|W34|MK)_[A-Za-z0-9_]+)$"
)


def load_wave_kits(
    reports: tuple[tuple[Path, str], ...] = (
        (WAVE12_REPORT, "wave12Assets"),
        (WAVE34_REPORT, "wave34Assets"),
    ),
) -> dict[str, dict]:
    """Package path -> bounds metadata from wave12/wave34-ue5-import-report.json ({} if absent)."""
    out: dict[str, dict] = {}
    for path, section in reports:
        if not Path(path).is_file():
            continue
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assets = data.get(section, {}).get("assets", {})
        if not isinstance(assets, dict):
            continue
        for key, m in assets.items():
            if not isinstance(m, dict):
                continue
            pkg = m.get("asset")
            if not pkg:
                continue
            bmin = m.get("boundsMinUU")
            bmax = m.get("boundsMaxUU")
            bsize = m.get("boundsSizeUU")
            if bmin and bmax:
                min_uu = [float(v) for v in bmin]
                max_uu = [float(v) for v in bmax]
                size_uu = [float(v) for v in bsize] if bsize else [max_uu[i] - min_uu[i] for i in range(3)]
            elif bsize and len(bsize) == 3:
                sx, sy, sz = (float(v) for v in bsize)
                min_uu = [-sx / 2.0, -sy / 2.0, 0.0]
                max_uu = [sx / 2.0, sy / 2.0, sz]
                size_uu = [sx, sy, sz]
            else:
                continue
            out[pkg] = {
                "slug": str(key),
                "kind": str(m.get("kind", "")),
                "boundsMinUU": min_uu,
                "boundsMaxUU": max_uu,
                "boundsSizeUU": size_uu,
            }
    return out


WAVE_KITS: dict[str, dict] = load_wave_kits()


def load_fab(path: Path = FAB_PICKS) -> dict:
    """Name -> pick entry (map, kind, bboxMin / bboxMax at scale 1, base, scaleRange, tris) of the Fab pick file;
    {} without the file (then every Fab path is an 'unknown Fab mesh' error)."""
    if not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {name: e for name, e in data.get("meshes", {}).items()}


FAB: dict[str, dict] = load_fab()
# LOD0 triangles of the env-kit meshes (UE 5.8 inventory of the P5c scout, C:/tmp/envmaps-research/p5c/scout/
# envkit_bounds.json; the Tripo props are <= 12k by contract, the lane-K back wall 9.4k-9.7k) - the per-map instance
# triangle report (tris_report); Fab meshes carry theirs in FAB_PICKS
ENVKIT_TRIS = {"ArcadeBay": 6460, "BackWall_BayDoor": 9674, "BackWall_BayWindows": 9694, "BackWall_Centre": 9404,
               "Balustrade": 7791, "Cherry": 10039, "Cypress": 3617, "HedgeBed": 6990, "LanternPlinth": 3892,
               "PlinthBall": 2195, "Portal": 7797, "Urn": 3898, "Banner": 4637, "Barrel": 4267, "Campfire": 4060,
               "Cannon": 5046, "CrateStack": 6200, "FortRuin": 6896, "Hull": 8312, "LanternPost": 6722,
               "Palisade": 5373, "RockOutcrop": 5909, "Rope": 2768, "Tree": 7791}


def fab_entry(name: str) -> dict | None:
    """The pick entry of a mesh_name() 'Fab_<Name>' (None for kit meshes / unknown picks)."""
    return FAB.get(name[len(FAB_PREFIX):]) if name.startswith(FAB_PREFIX) else None


def is_mounted(p: dict) -> bool:
    """11. A Fab prop above the tray top hangs on a wall / palisade or stands in an urn."""
    return (fab_entry(mesh_name(p)) is not None and isinstance(p.get("loc"), list) and len(p["loc"]) == 3
            and float(p["loc"][2]) > TRAY_TOP_Z + MOUNT_DZ_UU)


def prop_tris(p: dict) -> int:
    """LOD0 triangles of one prop instance (0 when unknown)."""
    name = mesh_name(p)
    fab = fab_entry(name)
    return int(fab["tris"]) if fab else int(ENVKIT_TRIS.get(name, 0))


def tris_report(layout: dict) -> dict:
    """Instance triangles of a layout: total, the Fab share, per mesh name (count, triangles)."""
    per: dict[str, list] = {}
    for p in layout.get("props", []):
        name = mesh_name(p) or "?"
        e = per.setdefault(name, [0, 0])
        e[0] += 1
        e[1] += prop_tris(p)
    total = sum(v[1] for v in per.values())
    fab = sum(v[1] for k, v in per.items() if k.startswith(FAB_PREFIX))
    return {"total": total, "fab": fab, "props": len(layout.get("props", [])),
            "perMesh": {k: {"count": v[0], "tris": v[1]} for k, v in sorted(per.items())}}


# ------------------------------------------------------------------ geometry
def dims(name: str, scale: float = 1.0) -> tuple[float, float, float]:
    """Processed size (w = width along local Y, d = depth along local X = front, h) x scale, uu: from the
    processing track's build report when loaded (kit_crosscheck), else from the KIT table; Fab picks: the pack
    bounds x scale."""
    fab = fab_entry(name)
    if fab is not None:
        (x0, y0, z0), (x1, y1, z1) = fab["bboxMin"], fab["bboxMax"]
        return (y1 - y0) * scale, (x1 - x0) * scale, (z1 - z0) * scale
    if name in PROCESSED:
        return tuple(v * scale for v in PROCESSED[name])
    _, _, (ex, ey, ez), (kind, val), _ = KIT[name]
    ref = ey if kind == "height" else max(ex, ez)
    k = val / ref * scale
    return ex * k, ez * k, ey * k


def _rot(yaw_deg: float) -> np.ndarray:
    a = math.radians(yaw_deg)
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def footprint(p: dict, base: bool = False) -> np.ndarray:
    """Oriented footprint (4, 2) in board XY; base=True uses the base fraction (tree trunks). Fab picks: the pack
    bounds (or the pick's 'base' box) about the pack pivot, cards at least FAB_MIN_THICK_UU thick."""
    name = mesh_name(p)
    fab = fab_entry(name)
    if fab is not None:
        s = float(p["scale"])
        if base and fab.get("base"):
            x0, y0, x1, y1 = (float(v) * s for v in fab["base"])
        else:
            x0, y0, x1, y1 = (fab["bboxMin"][0] * s, fab["bboxMin"][1] * s, fab["bboxMax"][0] * s,
                              fab["bboxMax"][1] * s)
        if x1 - x0 < FAB_MIN_THICK_UU:
            x0, x1 = (x0 + x1 - FAB_MIN_THICK_UU) / 2, (x0 + x1 + FAB_MIN_THICK_UU) / 2
        if y1 - y0 < FAB_MIN_THICK_UU:
            y0, y1 = (y0 + y1 - FAB_MIN_THICK_UU) / 2, (y0 + y1 + FAB_MIN_THICK_UU) / 2
        c = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        return c @ _rot(p["yawDeg"]).T + np.array(p["loc"][:2], float)
    w, d, _ = dims(name, p["scale"])
    frac = KIT[name][4] if base else None
    if frac:
        w, d = w * frac[0], d * frac[1]
    loc = np.array(p["loc"][:2], float)
    c = np.array([[-d / 2, -w / 2], [d / 2, -w / 2], [d / 2, w / 2], [-d / 2, w / 2]])  # local X = depth
    c[:, 0] += LOCAL_CENTRE_X.get(name, 0.0) * p["scale"]  # pivot off the bounds centre (back-wall modules)
    return c @ _rot(p["yawDeg"]).T + loc


def box_corners(p: dict) -> np.ndarray:
    """8 corners (8, 3) of the prop's oriented bounding box in board space (Fab picks: pack bounds z0 .. z1 x scale
    above the pivot - a hanging vine card reaches below it)."""
    name = mesh_name(p)
    _, _, h = dims(name, p["scale"])
    fp = footprint(p)
    z0 = float(p["loc"][2])
    fab = fab_entry(name)
    if fab is not None:
        z0 += float(fab["bboxMin"][2]) * float(p["scale"])
    return np.vstack([np.c_[fp, np.full(4, z0)], np.c_[fp, np.full(4, z0 + h)]])


def mesh_name(p: dict) -> str:
    """'<Name>' of /Game/EnvKit/<Kit>/SM_Env_<Name>, FAB_PREFIX + '<Name>' of /Game/EnvKit/Fab/<Kit>/SM_EnvFab_<Name>,
    '' otherwise."""
    mesh = p.get("mesh", "") if isinstance(p.get("mesh"), str) else ""
    m = MESH_RE.match(mesh)
    if m:
        return m.group(2)
    m = FAB_MESH_RE.match(mesh)
    return FAB_PREFIX + m.group(2) if m else ""


def convex_hull(pts: np.ndarray) -> np.ndarray:
    """Monotone chain, CCW in a y-up sense (orientation is irrelevant for the tests below)."""
    P = sorted(set(map(tuple, np.round(pts, 6))))
    if len(P) <= 2:
        return np.array(P)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for q in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(P):
        while len(up) >= 2 and cross(up[-2], up[-1], q) <= 0:
            up.pop()
        up.append(q)
    return np.array(lo[:-1] + up[:-1])


def _axes(poly: np.ndarray) -> np.ndarray:
    e = np.roll(poly, -1, axis=0) - poly
    n = np.c_[-e[:, 1], e[:, 0]]
    ln = np.linalg.norm(n, axis=1)
    return n[ln > 1e-9] / ln[ln > 1e-9, None]


def _seg_dist(pts: np.ndarray, poly: np.ndarray) -> float:
    a, b = poly, np.roll(poly, -1, axis=0)
    ab = b - a
    ap = pts[:, None, :] - a[None]
    t = np.clip((ap * ab[None]).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12)[None], 0, 1)
    q = a[None] + t[..., None] * ab[None]
    return float(np.sqrt(((pts[:, None, :] - q) ** 2).sum(-1)).min())


def poly_clearance(A: np.ndarray, B: np.ndarray) -> float:
    """Signed clearance between two convex polygons: distance if disjoint, else -penetration (SAT)."""
    best_pen = math.inf
    for ax in np.vstack([_axes(A), _axes(B)]):
        pa, pb = A @ ax, B @ ax
        gap = max(pb.min() - pa.max(), pa.min() - pb.max())
        if gap > 0:
            return min(_seg_dist(A, B), _seg_dist(B, A))
        best_pen = min(best_pen, -gap)
    return -best_pen


def rects_overlap(A: np.ndarray, B: np.ndarray, eps: float = 0.0) -> bool:
    return poly_clearance(A, B) < -eps


def kit_crosscheck(reports_dir: Path | None) -> list[str]:
    """Load the processed sizes (UE X = depth, Y = width, Z = height) and applied turns from
    reports/assets/SM_Env_<Name>.build.json of tools/art/env_kit/env_kit_build.py and compare with KIT."""
    PROCESSED.clear()
    TURNS.clear()
    if not reports_dir or not Path(reports_dir).exists():
        return [f"kit: no build reports at {reports_dir} - sizes from the KIT table (GLB bounds x target)"]
    msgs, ok = [], 0
    backwall = {}
    if BACKWALL_REPORT.is_file():  # the lane-K report: exports[].boundsUeLocalUU.size = (X depth, Y width, Z height)
        bw = json.loads(BACKWALL_REPORT.read_text(encoding="utf-8"))
        backwall = {ex["name"][len("SM_Env_"):]: ex["boundsUeLocalUU"]["size"] for ex in bw.get("exports", [])}
    for name in KIT:
        f = next((d / f"SM_Env_{name}.build.json" for d in (Path(reports_dir), *EXTRA_BUILD_REPORTS)
                  if (d / f"SM_Env_{name}.build.json").exists()), Path(reports_dir) / f"SM_Env_{name}.build.json")
        if name in backwall:
            b = {"scale_pivot": {"dimensions_uu_ue_xyz": backwall[name]}}
        elif not f.exists():
            msgs.append(f"kit: {f.name} missing - KIT table size used")
            continue
        else:
            b = json.loads(f.read_text(encoding="utf-8"))
        X, Y, Z = (float(v) for v in b["scale_pivot"]["dimensions_uu_ue_xyz"])
        want = dims(name, 1.0)
        PROCESSED[name] = (Y, X, Z)
        TURNS[name] = float(b.get("orientation", {}).get("yaw_deg_about_plus_z_applied", 0.0))
        bad = [f"{a} {got:.1f} vs KIT {exp:.1f}" for a, got, exp in (("width Y", Y, want[0]), ("depth X", X, want[1]),
                                                                     ("height Z", Z, want[2]))
               if abs(got - exp) > 0.01 * max(exp, 1.0)]
        if TURNS[name]:
            bad.append(f"raw mesh turned {TURNS[name]:+.0f} deg")
        if bad:
            msgs.append(f"kit: SM_Env_{name}: {'; '.join(bad)} (the build report wins)")
        else:
            ok += 1
    msgs.insert(0, f"kit: {ok}/{len(KIT)} build reports equal the KIT sizes (1 %) and keep the Tripo front "
                   f"({Path(reports_dir).as_posix()})")
    return msgs


# ------------------------------------------------------------------ cameras
def make_camera(distance: float, focus=(0.0, 0.0, 0.0), size=SCREEN) -> k1_mock.Camera:
    """k1_mock.Camera looking at `focus` (UpdateBoardCamera: location = focus + (0, D cos55, D sin55))."""
    cam = k1_mock.Camera(distance, *size)
    cam.pos = cam.pos + np.asarray(focus, float)
    return cam


def clip_front(cam: k1_mock.Camera, pts: np.ndarray, closed: bool = False) -> np.ndarray:
    """The part of a convex point set in front of the near plane (depth >= NEAR_UU), so that the pinhole projection
    stays valid at the close wheel zooms (D down to 300 uu: props and circles on the near side end up behind the
    camera). closed=True: `pts` is an ordered planar polygon (Sutherland-Hodgman, order kept); otherwise the vertices
    of a convex solid (front vertices + the crossing of every front / behind pair; their hull is the clipped solid).
    Returns (0, 3) when everything is behind the camera."""
    depth = (pts - cam.pos) @ cam.fwd - NEAR_UU
    if (depth >= 0).all():
        return pts
    if closed:
        out = []
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            if depth[i] >= 0:
                out.append(pts[i])
            if (depth[i] >= 0) != (depth[j] >= 0):
                out.append(pts[i] + (pts[j] - pts[i]) * (depth[i] / (depth[i] - depth[j])))
        return np.array(out, float).reshape(-1, 3)
    front, dfront = pts[depth >= 0], depth[depth >= 0]
    back, dback = pts[depth < 0], depth[depth < 0]
    cross = [f + (b - f) * (a / (a - c)) for f, a in zip(front, dfront) for b, c in zip(back, dback)]
    return np.vstack([front, *cross]) if cross else front.reshape(-1, 3)


def k1_rig(board_id: str) -> tuple[float, float, float]:
    """(fit, D0, far) of a map board's camera rig (AS08FlowGameMode::SetupCameraForBoard + FS08CameraZoom): the fit
    s08_fit_distance of the map canvas (~1872.2 uu), the K1 overview D0 = fit x the board profile's k1DistanceMul
    (ENV-U9, S08ArtBoardProfiles.json via k1_mock.k1_distance_mul: 1.25 -> ~2340.2 uu) and the far wheel limit
    max(D0, fit / ZOOM_OUT) (~2880.2 uu = 0.8125x of D0: the far limit stays with the fit)."""
    fit = k1_mock.s08_fit_distance(MAP_HX, MAP_HY)
    d0 = k1_mock.s08_overview_distance(MAP_HX, MAP_HY, k1_mock.k1_distance_mul(board_id))
    return fit, d0, max(d0, fit / ZOOM_OUT)


def layout_board_id(layout: dict) -> str:
    """The board id the game plays this layout on (MAPS; the layout's own boardId is checked by validate())."""
    return MAPS.get(layout.get("map"), {}).get("boardId") or layout.get("boardId", "")


def wheel_zooms(d0: float, far: float | None = None) -> list[float]:
    """Every zoom (D0 / D) the wheel can settle on. FS08CameraZoom::Wheel divides / multiplies the TARGET distance
    by WHEEL_STEP and clamps it to [min(MIN_DIST_UU, D0), far] (far = FS08CameraZoom::MaxDistance, default
    D0 / ZOOM_OUT = the rig with D0 = the fit), so the settled distances are the closure of D0 under those two moves:
    D0 * 1.25^k and, after hitting a limit, MinDistance * 1.25^m / far / 1.25^n (Marmoreal / Sarpedon, ENV-U9
    D0 = 2340.2, far = 2880.2: 1.25 (= the fit) .. 7.45 and 7.80 = D0 / 300 from the overview, 0.8125 out, plus both
    clamp lattices; the settle distances are the same set as before ENV-U9, only D0 moved one notch out)."""
    lo, hi = min(MIN_DIST_UU, d0), (d0 / ZOOM_OUT if far is None else far)
    seen: dict[float, float] = {}
    todo = [d0]
    while todo:
        d = todo.pop()
        if round(d, 3) in seen:
            continue
        seen[round(d, 3)] = d
        todo += [min(max(d / WHEEL_STEP, lo), hi), min(max(d * WHEEL_STEP, lo), hi)]
    return sorted({round(d0 / d, 4) for d in seen.values()})


def camera_set(spaces: list[dict], board_id: str) -> list[tuple[str, float, tuple]]:
    """K1 (D0 of k1_rig), every wheel zoom (centred) and ZOOMS_FIXED, all as zooms of D0; from FOLLOW_FROM x D0 on
    also following every space."""
    _, d0, far = k1_rig(board_id)
    out = []
    for z in sorted(set(wheel_zooms(d0, far)) | set(ZOOMS_FIXED)):
        if z == 1.0:
            out.append(("K1", d0, (0.0, 0.0, 0.0)))
            continue
        if z < 1.0:
            out.append((f"out{z:g}", d0 / z, (0.0, 0.0, 0.0)))
            continue
        out.append((f"in{z:g}@centre", d0 / z, (0.0, 0.0, 0.0)))
        if z < FOLLOW_FROM - 1e-6:
            continue
        for s in spaces:
            fx = min(max(s["X"], -MAP_HX), MAP_HX)
            fy = min(max(s["Y"], -MAP_HY), MAP_HY)
            out.append((f"in{z}@{s['id']}", d0 / z, (fx, fy, FOLLOW_Z)))
    return out


def load_spaces(topo: dict) -> list[dict]:
    uu = float(topo["uuPerPx"])
    r = (float(topo["spaceRadiusPx"]) + RING_EXTRA_PX) * uu
    out = []
    for s in topo["spaces"]:
        x, y = s["layout"]["x"], s["layout"]["y"]
        out.append({"id": s["id"], "X": (x / SRC_W - 0.5) * 2 * MAP_HX, "Y": (y / SRC_H - 0.5) * 2 * MAP_HY,
                    "R": r, "zones": s["zones"], "start": s.get("start")})
    return out


def circle_pts(s: dict, n: int = 48) -> np.ndarray:
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[s["X"] + s["R"] * np.cos(a), s["Y"] + s["R"] * np.sin(a), np.zeros(n)]


def occlusion(layout: dict, spaces: list[dict]) -> dict:
    """Per prop: worst (minimum) screen clearance in px over all cameras and circles."""
    props = layout["props"]
    boxes = [box_corners(p) for p in props]
    circ = [circle_pts(s) for s in spaces]
    worst = {p["id"]: {"px": math.inf, "camera": "", "space": ""} for p in props}
    for label, dist, focus in camera_set(spaces, layout_board_id(layout)):
        cam = make_camera(dist, focus)
        vis, cpolys = [], []  # circles (partly) in front of the camera; the rest cannot be covered
        for i, c in enumerate(circ):
            f = clip_front(cam, c, closed=True)
            if len(f) >= 3:
                vis.append(i)
                cpolys.append(cam.project(f))
        if not vis:
            continue
        cbb = np.array([[c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()] for c in cpolys])
        for p, b in zip(props, boxes):
            f = clip_front(cam, b)
            if len(f) < 3:
                continue  # entirely behind the camera
            hull = convex_hull(cam.project(f))
            bb = np.array([hull[:, 0].min(), hull[:, 1].min(), hull[:, 0].max(), hull[:, 1].max()])
            gx = np.maximum(0, np.maximum(cbb[:, 0] - bb[2], bb[0] - cbb[:, 2]))
            gy = np.maximum(0, np.maximum(cbb[:, 1] - bb[3], bb[1] - cbb[:, 3]))
            gap = np.hypot(gx, gy)  # lower bound of the exact clearance
            w = worst[p["id"]]
            for k in np.argsort(gap):
                if gap[k] >= w["px"]:
                    break
                c = poly_clearance(hull, cpolys[k])
                if c < w["px"]:
                    w.update(px=c, camera=label, space=spaces[vis[k]]["id"])
    return worst


# ------------------------------------------------------------------ validation
def validate(layout: dict, key: str, spaces: list[dict]) -> tuple[list[str], list[str], dict]:
    """Schema and geometry checks 1-5, 7. info['parsed'] is True when every prop parsed (occlusion can run)."""
    err, warn = [], []
    info: dict = {"props": {}, "lights": len(layout.get("lights", [])), "parsed": False}
    need = {"schema": str, "map": str, "boardId": str, "tray": dict, "apron": dict, "props": list,
            "lights": list, "notes": str}
    for k, t in need.items():
        if not isinstance(layout.get(k), t):
            err.append(f"key '{k}' missing or not {t.__name__}")
    # 'ground' is optional (check 9, validate_ground); 'fx' (P5c track V: Niagara placements, S08EnvLayout) is
    # validated by its own generator / the C++ parser
    extra = set(layout) - set(need) - {"ground", "fx"}
    if extra:
        warn.append(f"unknown top-level keys {sorted(extra)}")
    if err:
        return err, warn, info
    if layout["schema"] != SCHEMA:
        err.append(f"schema {layout['schema']!r} != {SCHEMA!r}")
    if layout["map"] != key:
        err.append(f"map {layout['map']!r} != {key!r}")
    if layout["boardId"] != MAPS[key]["boardId"]:
        err.append(f"boardId {layout['boardId']!r} != {MAPS[key]['boardId']!r}")

    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    tray, apron = layout["tray"], layout["apron"]
    for k in ("halfX", "halfY", "offsetY"):
        if not num(tray.get(k)):
            err.append(f"tray.{k} missing / not a number")
    for k in ("n", "s", "w", "e"):
        if not num(apron.get(k)) or apron.get(k) < 0:
            err.append(f"apron.{k} missing / negative")
    if err:
        return err, warn, info
    want = {"halfX": FRAME_HX + max(apron["w"], apron["e"]),
            "halfY": FRAME_HY + (apron["n"] + apron["s"]) / 2, "offsetY": (apron["s"] - apron["n"]) / 2}
    for k, v in want.items():
        if abs(tray[k] - v) > 0.5:
            err.append(f"tray.{k} = {tray[k]} but the apron gives {v:.2f}")
    if apron["w"] != apron["e"]:
        warn.append("apron w != e: the tray has no X offset, the narrower side gets the extra stone")
    off_t2 = {k: tray[k] for k, v in TRAY_T2.items() if abs(tray[k] - v) > 0.5}
    if off_t2:
        err.append(f"tray {off_t2} is not the shared T2 tray {TRAY_T2} (ENV-U10: one stone tray SM_TableBase_T2 "
                   f"for both maps, placed at scale 1 - a different tray would need a stretch)")
    t_x0, t_x1 = -tray["halfX"], tray["halfX"]
    t_y0, t_y1 = tray["offsetY"] - tray["halfY"], tray["offsetY"] + tray["halfY"]
    info["tray"] = {"x": [round(t_x0, 2), round(t_x1, 2)], "y": [round(t_y0, 2), round(t_y1, 2)]}

    ids, props = set(), layout["props"]
    gx, gy = FRAME_HX + FRAME_GAP_UU, FRAME_HY + FRAME_GAP_UU
    frame = np.array([[-gx, -gy], [gx, -gy], [gx, gy], [-gx, gy]])
    near = np.array([[-FRAME_HX, FRAME_HY], [FRAME_HX, FRAME_HY], [FRAME_HX, t_y1 + 1e3], [-FRAME_HX, t_y1 + 1e3]])
    ok_props = []
    for i, p in enumerate(props):
        pid = p.get("id", f"#{i}")
        if not isinstance(p.get("id"), str) or not p["id"]:
            err.append(f"prop #{i}: id missing")
        elif pid in ids:
            err.append(f"prop {pid}: duplicate id")
        ids.add(pid)
        mesh = p.get("mesh", "") if isinstance(p.get("mesh"), str) else ""
        m, fm = MESH_RE.match(mesh), FAB_MESH_RE.match(mesh)
        pack = mesh.split("/")[2] if mesh.startswith("/Game/") and mesh.count("/") >= 3 else ""
        if pack in NOAI_ROOTS:
            err.append(f"prop {pid}: mesh {mesh!r} is a NoAI pack asset (ENV-U14) - only the user's layout variant "
                       f"overlay may place it, never <map>.layout.json")
            continue
        if pack in PACK_ROOTS:
            err.append(f"prop {pid}: mesh {mesh!r} points into the pack folder - place the duplicate "
                       f"/Game/EnvKit/Fab/<Kit>/SM_EnvFab_<Name> (tools/art/env_kit/ue_import_fab_picks.py)")
            continue
        if fm:
            fab = FAB.get(fm.group(2))
            if fab is None:
                err.append(f"prop {pid}: SM_EnvFab_{fm.group(2)} is not in the Fab pick file {FAB_PICKS.name}")
                continue
            if fab["map"] != fm.group(1):
                err.append(f"prop {pid}: SM_EnvFab_{fm.group(2)} lives in /Game/EnvKit/Fab/{fab['map']}/, "
                           f"not {fm.group(1)}")
                continue
            kit_folder, lo_hi = fm.group(1), tuple(float(v) for v in fab.get("scaleRange", (0.05, 3.0)))
        elif not m or m.group(2) not in KIT:
            err.append(f"prop {pid}: mesh {p.get('mesh')!r} is not /Game/EnvKit/<Kit>/SM_Env_<Name> of the kit")
            continue
        elif KIT[m.group(2)][0] != m.group(1):
            err.append(f"prop {pid}: SM_Env_{m.group(2)} lives in /Game/EnvKit/{KIT[m.group(2)][0]}/, not {m.group(1)}")
            continue
        else:
            kit_folder, lo_hi = m.group(1), (0.2, 3.0)
        name = mesh_name(p)
        if kit_folder != MAPS[key]["kit"]:
            warn.append(f"prop {pid}: uses the {kit_folder} kit on {key}")
        if not (isinstance(p.get("loc"), list) and len(p["loc"]) == 3 and all(num(v) for v in p["loc"])):
            err.append(f"prop {pid}: loc must be [x, y, z]")
            continue
        if not num(p.get("yawDeg")):
            err.append(f"prop {pid}: yawDeg missing")
            continue
        if not num(p.get("scale")) or not (lo_hi[0] <= p["scale"] <= lo_hi[1]):
            err.append(f"prop {pid}: scale must be a number in {lo_hi[0]:g}..{lo_hi[1]:g}")
            continue
        if not isinstance(p.get("castShadow"), bool):
            err.append(f"prop {pid}: castShadow must be a bool")
        if abs(p["loc"][2] - TRAY_TOP_Z) > 0.01 and not is_mounted(p):
            warn.append(f"prop {pid}: z {p['loc'][2]} is not the tray top {TRAY_TOP_Z}")
        ok_props.append(p)
        w, d, h = dims(name, p["scale"])
        full, base = footprint(p), footprint(p, base=True)
        info["props"][pid] = {"mesh": name, "size_uu": [round(w, 1), round(d, 1), round(h, 1)],
                              "tris": prop_tris(p)}
        if is_mounted(p):
            info["props"][pid]["mounted"] = True
        # 2. on the tray
        bx0, by0 = base.min(0)
        bx1, by1 = base.max(0)
        edge_gap = min(bx0 - t_x0, t_x1 - bx1, by0 - t_y0, t_y1 - by1)
        info["props"][pid]["edge_gap_uu"] = round(edge_gap, 1)
        if edge_gap < LIP_UU:
            err.append(f"prop {pid}: base footprint x[{bx0:.0f},{bx1:.0f}] y[{by0:.0f},{by1:.0f}] leaves the tray "
                       f"x[{t_x0:.0f},{t_x1:.0f}] y[{t_y0:.0f},{t_y1:.0f}] (lip {LIP_UU})")
        elif edge_gap < RIM_UU:
            warn.append(f"prop {pid}: base footprint {edge_gap:.0f} uu from the tray edge, inside the T2 rocky lip "
                        f"band ({RIM_UU:.0f} uu: rock tops up to Z +2 there)")
        fx0, fy0 = full.min(0)
        fx1, fy1 = full.max(0)
        over = max(t_x0 - fx0, fx1 - t_x1, t_y0 - fy0, fy1 - t_y1)
        if over > CROWN_OVERHANG_WARN_UU:
            warn.append(f"prop {pid}: bounding box overhangs the tray edge by {over:.0f} uu")
        # 3. frame
        if rects_overlap(full, frame):
            err.append(f"prop {pid}: footprint enters the map frame "
                       f"(|X|<={FRAME_HX:.1f}, |Y|<={FRAME_HY:.1f} + {FRAME_GAP_UU})")
        elif fx0 < MAP_HX and fx1 > -MAP_HX and fy0 < MAP_HY and fy1 > -MAP_HY:
            err.append(f"prop {pid}: axis-aligned bounds overlap the map (UE S08EnvLayout counts an intrusion)")
        # 4. near band
        if rects_overlap(full, near) and h > NEAR_MAX_H_UU:
            err.append(f"prop {pid}: {h:.0f} uu tall in the near band (max {NEAR_MAX_H_UU})")
        # 8. tall props in the near half, in front of or at the corners of the map (not wholly beside the frame)
        x_gap = 0.0 if fx0 < 0.0 < fx1 else min(abs(fx0), abs(fx1))  # nearest |X| of the footprint
        if h > TALL_H_UU and float(p["loc"][1]) > 0 and x_gap < FRAME_HX + TALL_SIDE_UU:
            warn.append(f"prop {pid}: {h:.0f} uu tall in the near half (Y {p['loc'][1]:.0f} > 0) and within "
                        f"{TALL_SIDE_UU:.0f} uu of the frame's X columns")
    n = len(props)
    info["parsed"] = len(ok_props) == n
    if not PROPS_RANGE[0] <= n <= PROPS_RANGE[1]:
        warn.append(f"{n} props (guide {PROPS_RANGE[0]}..{PROPS_RANGE[1]})")
    # 5. base overlaps (11: mounted Fab props hang on / stand in another prop - not a base)
    grounded = [p for p in ok_props if not is_mounted(p)]
    for i in range(len(grounded)):
        for j in range(i + 1, len(grounded)):
            a, b = grounded[i], grounded[j]
            tol = JOINT_TOL_UU if {mesh_name(a), mesh_name(b)} <= MODULAR else 0.5
            pen = -poly_clearance(footprint(a, True), footprint(b, True))
            if pen > tol:
                err.append(f"props {a['id']} / {b['id']}: base footprints overlap by {pen:.1f} uu (allowed {tol})")
    # lights
    lights = layout["lights"]
    pts = [lt for lt in lights if isinstance(lt, dict) and lt.get("type") == "point"]
    if len(pts) > MAX_POINT_LIGHTS:
        err.append(f"{len(pts)} point lights > {MAX_POINT_LIGHTS}")
    lid = set()
    for i, lt in enumerate(lights):
        tag = lt.get("id", f"#{i}") if isinstance(lt, dict) else f"#{i}"
        if not isinstance(lt, dict):
            err.append(f"light {tag}: not an object")
            continue
        if not isinstance(lt.get("id"), str) or lt["id"] in lid:
            err.append(f"light {tag}: id missing / duplicate")
        lid.add(lt.get("id"))
        if lt.get("type") != "point":
            err.append(f"light {tag}: type must be 'point' (the key light stays in the art profile)")
        if not (isinstance(lt.get("loc"), list) and len(lt["loc"]) == 3 and all(num(v) for v in lt["loc"])):
            err.append(f"light {tag}: loc must be [x, y, z]")
            continue
        if not isinstance(lt.get("colorSrgb"), str) or not HEX_RE.match(lt["colorSrgb"]):
            err.append(f"light {tag}: colorSrgb must be #RRGGBB")
        if not num(lt.get("intensityCd")) or not (0 < lt["intensityCd"] <= 500):
            err.append(f"light {tag}: intensityCd must be in (0, 500]")
        if not num(lt.get("radius")) or not (50 <= lt["radius"] <= 1500):
            err.append(f"light {tag}: radius must be in [50, 1500] uu")
        if lt.get("castShadow") is not False:
            err.append(f"light {tag}: point lights cast no shadows (castShadow false)")
        x, y, z = lt["loc"]
        if abs(x) < FRAME_HX and abs(y) < FRAME_HY:
            warn.append(f"light {tag}: above the map/frame - keep warm pools off the spaces")
        if not (t_x0 <= x <= t_x1 and t_y0 <= y <= t_y1) or not (0 < z <= 400):
            warn.append(f"light {tag}: off the tray or z outside (0, 400]")
    # 9. the themed ground (ENV-U10)
    g_err, g_warn, info["ground"] = validate_ground(layout, key, (t_x0, t_y0, t_x1, t_y1))
    err += g_err
    warn += g_warn
    return err, warn, info


# ------------------------------------------------------------------ 9. ground (ENV-U10, S08EnvGround.h)
GROUND_Z = (-3.0, -0.5)          # exclusive: above the tray top, below the map plane (S08EnvGroundSpec)
GROUND_MAX_OVERLAP_UU = 20.0     # S08EnvGroundSpec::MaxFrameOverlapUU
GROUND_MAX_INSET_UU = 200.0      # S08EnvGroundSpec::MaxInsetUU
GROUND_MIN_STRIP_UU = 0.5        # S08EnvGroundSpec::MinStripUU


def ground_strips(outer: tuple, hole: tuple) -> list[tuple]:
    """S08EnvGround::Strips: outer minus the hole as <= 4 disjoint rectangles (x0, y0, x1, y1): N, S, W, E."""
    ox0, oy0, ox1, oy1 = outer
    if ox1 - ox0 <= GROUND_MIN_STRIP_UU or oy1 - oy0 <= GROUND_MIN_STRIP_UU:
        return []
    hx0, hy0, hx1, hy1 = hole
    if hx1 <= ox0 or hx0 >= ox1 or hy1 <= oy0 or hy0 >= oy1:
        return [outer]
    hx0, hx1, hy0, hy1 = max(hx0, ox0), min(hx1, ox1), max(hy0, oy0), min(hy1, oy1)
    cand = [(ox0, oy0, ox1, hy0), (ox0, hy1, ox1, oy1), (ox0, hy0, hx0, hy1), (hx1, hy0, ox1, hy1)]
    return [r for r in cand if r[2] - r[0] > GROUND_MIN_STRIP_UU and r[3] - r[1] > GROUND_MIN_STRIP_UU]


def validate_ground(layout: dict, key: str, tray_rect: tuple) -> tuple[list[str], list[str], dict]:
    err, warn, info = [], [], {}
    g = layout.get("ground")
    if g is None:
        return [], ["no 'ground' section (ENV-U10 themed ground: tools/art/env_kit/ground_splat.py --write-layouts)"], info
    if not isinstance(g, dict):
        return ["ground is not an object"], [], info

    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if g.get("mode") != "runtime":
        err.append(f"ground: mode {g.get('mode')!r} is not 'runtime' (S08EnvGround: four engine-plane strips)")
    want_mat = f"/Game/EnvKit/Ground/MI_EnvGround_{MAPS[key]['kit']}"
    if g.get("material") not in (want_mat, f"{want_mat}.MI_EnvGround_{MAPS[key]['kit']}"):
        err.append(f"ground: material {g.get('material')!r} is not {want_mat} (tools/art/env_kit/ue_import_env_ground.py)")
    z = g.get("z", -1.0)
    if not num(z) or not GROUND_Z[0] < z < GROUND_Z[1]:
        err.append(f"ground: z {z!r} not in ({GROUND_Z[0]}, {GROUND_Z[1]}) - above the tray top, below the map plane")
    ov = g.get("frameOverlapUU", 2.0)
    if not num(ov) or not 0.0 <= ov <= GROUND_MAX_OVERLAP_UU:
        err.append(f"ground: frameOverlapUU {ov!r} not in [0, {GROUND_MAX_OVERLAP_UU:g}]")
        ov = 2.0
    inset = g.get("insetUU", 0.0)
    if not num(inset) or not 0.0 <= inset <= GROUND_MAX_INSET_UU:
        err.append(f"ground: insetUU {inset!r} not in [0, {GROUND_MAX_INSET_UU:g}]")
        inset = 0.0
    tx0, ty0, tx1, ty1 = tray_rect
    outer = (tx0 + inset, ty0 + inset, tx1 - inset, ty1 - inset)
    strips = ground_strips(outer, (-FRAME_HX + ov, -FRAME_HY + ov, FRAME_HX - ov, FRAME_HY - ov))
    info["strips"] = len(strips)
    info["areaUU2"] = round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in strips), 1)
    if len(strips) != 4:
        err.append(f"ground: the tray top {outer} minus the frame gives {len(strips)} strips, not 4")
    rect = g.get("splatRect")
    if rect is not None:
        if not (isinstance(rect, list) and len(rect) == 4 and all(num(v) for v in rect) and rect[2] > rect[0]
                and rect[3] > rect[1]):
            err.append("ground: splatRect must be [minX, minY, maxX, maxY] numbers with max > min")
        else:
            info["splatRect"] = rect
            if not (rect[0] <= outer[0] and rect[1] <= outer[1] and rect[2] >= outer[2] and rect[3] >= outer[3]):
                err.append(f"ground: splatRect {rect} does not cover the ground {outer} (re-run ground_splat.py)")
    else:
        warn.append("ground: no splatRect - the MI's SplatRect is used as is")
    png = g.get("splat")
    if isinstance(png, str):
        path = ROOT / png
        if not path.is_file():
            warn.append(f"ground: splat {png} missing (tools/art/env_kit/ground_splat.py)")
        else:
            import hashlib
            got = hashlib.sha256(path.read_bytes()).hexdigest()
            info["splatSha256"] = got
            if g.get("splatSha256") not in (None, got):
                err.append(f"ground: {png} sha256 {got[:12]} != splatSha256 {str(g.get('splatSha256'))[:12]} "
                           f"(ground_splat.py --write-layouts)")
    return err, warn, info


def shadows(layout: dict, spaces: list[dict]) -> dict:
    """Per castShadow prop: world clearance (uu) between its key-light shadow on Z = 0 and the nearest circle."""
    L = k1_mock._light_dir(k1_mock.KEY_LIGHT_ROT)  # travel direction (z < 0)
    disks = [circle_pts(s)[:, :2] for s in spaces]
    out = {}
    for p in layout["props"]:
        if not p.get("castShadow"):
            continue
        b = box_corners(p)
        t = -b[:, 2] / L[2]
        sh = convex_hull(b[:, :2] + t[:, None] * L[None, :2])
        best = (math.inf, "")
        for s, d in zip(spaces, disks):
            if np.hypot(*(sh.mean(0) - (s["X"], s["Y"]))) > best[0] + 1000:
                continue
            c = poly_clearance(sh, d)
            if c < best[0]:
                best = (c, s["id"])
        out[p["id"]] = {"uu": best[0], "space": best[1]}
    return out


def _clip_rect(poly: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    """Sutherland-Hodgman clip of a convex polygon (n, 2) to an axis-aligned rectangle."""
    out = [tuple(q) for q in poly]
    for axis, bound, keep_ge in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        src, out = out, []
        for i in range(len(src)):
            a, b = src[i], src[(i + 1) % len(src)]
            ina = a[axis] >= bound if keep_ge else a[axis] <= bound
            inb = b[axis] >= bound if keep_ge else b[axis] <= bound
            if ina:
                out.append(a)
            if ina != inb:
                t = (bound - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        if not out:
            return np.zeros((0, 2))
    return np.array(out, float)


def _area(poly: np.ndarray) -> float:
    if len(poly) < 3:
        return 0.0
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def k1_framing(layout: dict, key: str, framed: tuple | None = None) -> tuple[list[str], dict]:
    """10. Per prop at the K1 overview (D0, looking at the centre): the share of its projected box hull inside the
    1920 x 1080 frame and the smallest distance of a box corner to the frame edge (px, < 0 = outside); K1_FRAMED props
    must be wholly inside (>= K1_FRAME_MARGIN_PX); `framed` overrides K1_FRAMED[key] (selftest)."""
    _, d0, _ = k1_rig(layout_board_id(layout))
    cam = make_camera(d0)
    W, H = SCREEN
    err, info = [], {}
    for p in layout["props"]:
        b = box_corners(p)
        if (((b - cam.pos) @ cam.fwd) < NEAR_UU).any():
            info[p["id"]] = {"inFrame": 0.0, "edgePx": -math.inf}
            continue
        scr = cam.project(b)
        hull = convex_hull(scr)
        full = _area(hull)
        share = _area(_clip_rect(hull, 0.0, 0.0, float(W), float(H))) / full if full > 0 else 0.0
        edge = float(min(scr[:, 0].min(), scr[:, 1].min(), W - scr[:, 0].max(), H - scr[:, 1].max()))
        info[p["id"]] = {"inFrame": round(share, 3), "edgePx": round(edge, 1)}
    for pid in (K1_FRAMED.get(key, ()) if framed is None else framed):
        got = info.get(pid)
        if got is None:
            err.append(f"prop {pid}: listed in K1_FRAMED but not in the layout")
        elif got["edgePx"] < K1_FRAME_MARGIN_PX:
            err.append(f"prop {pid}: box leaves the K1 frame ({-got['edgePx']:.0f} px past the edge, "
                       f"{got['inFrame']:.0%} in frame) - K1_FRAMED props must be wholly visible at the K1 overview")
    return err, info


def check(key: str, layout_path: Path, topo_path: Path) -> dict:
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    topo = json.loads(topo_path.read_text(encoding="utf-8"))
    spaces = load_spaces(topo)
    err, warn, info = validate(layout, key, spaces)
    occ = {}
    if info.get("parsed"):
        occ = occlusion(layout, spaces)
        for pid, w in occ.items():
            info["props"][pid]["clearance_px"] = round(w["px"], 1)
            info["props"][pid]["worst"] = f"{w['camera']} / {w['space']}"
            if w["px"] < MARGIN_PX:
                err.append(f"prop {pid}: covers / grazes space {w['space']} at camera {w['camera']} "
                           f"(clearance {w['px']:.1f} px < {MARGIN_PX} px)")
        for pid, sh in shadows(layout, spaces).items():
            info["props"][pid]["shadow_uu"] = round(sh["uu"], 1)
            if sh["uu"] < 0:
                err.append(f"prop {pid}: key-light shadow falls on space {sh['space']} ({-sh['uu']:.1f} uu deep) - "
                           f"move it out or set castShadow false")
            elif sh["uu"] < SHADOW_WARN_UU:
                warn.append(f"prop {pid}: key-light shadow {sh['uu']:.1f} uu from space {sh['space']}")
        k_err, k_info = k1_framing(layout, key)
        err += k_err
        for pid, k in k_info.items():
            info["props"][pid]["k1_in_frame"] = k["inFrame"]
            info["props"][pid]["k1_edge_px"] = k["edgePx"]
    return {"map": key, "layout": layout, "spaces": spaces, "errors": err, "warnings": warn, "info": info,
            "occlusion": occ,
            "cameras": len(camera_set(spaces, layout_board_id(layout))) if info.get("parsed") else 0}


# ------------------------------------------------------------------ 12. P8 scene variant
def merge_overlay(base: dict, overlay: dict) -> dict:
    """Python twin of S08EnvLayout MergeOverlay (props / fx: remove, replace, add; fx anchored on a removed prop go with
    it); an overlay may not carry lights / ground / tray / apron."""
    import copy
    out = copy.deepcopy(base)
    for fixed in ("lights", "ground", "tray", "apron"):
        if fixed in overlay:
            raise ValueError(f"overlay cannot change '{fixed}'")
    removed: list[str] = []
    for section in ("props", "fx"):
        ops = overlay.get(section, {})
        items = out.get(section, [])
        dropped = []
        if section == "fx" and removed:
            dropped = [f["id"] for f in items if f.get("anchor") in removed]
            items = [f for f in items if f.get("anchor") not in removed]
        for rid in ops.get("remove", []):
            idx = [i for i, x in enumerate(items) if x["id"] == rid]
            if not idx:
                if rid in dropped:
                    continue
                raise ValueError(f"{section}.remove: {rid} not in the base")
            items.pop(idx[0])
            if section == "props":
                removed.append(rid)
        for rep in ops.get("replace", []):
            idx = [i for i, x in enumerate(items) if x["id"] == rep["id"]]
            if not idx:
                raise ValueError(f"{section}.replace: {rep['id']} not in the base")
            items[idx[0]].update({k: v for k, v in rep.items() if k != "id"})
        for add in ops.get("add", []):
            if any(x["id"] == add["id"] for x in items):
                raise ValueError(f"{section}.add: {add['id']} exists")
            items.append(add)
        out[section] = items
    return out


def load_scene_proxies(path: Path = SCENE_PROXIES) -> dict:
    """Name -> {"pivot", "clusters": [[[x, y, z] local to the pivot, ...], ...]} ({} without the file)."""
    if not Path(path).is_file():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8")).get("meshes", {})


def envcp_box(p: dict) -> np.ndarray:
    m = ENVCP_MESH_RE.match(p["mesh"])
    d, w, h = (v * float(p.get("scale", 1.0)) for v in ENVCP[m.group(1)])
    c = np.array([[-d / 2, -w / 2], [d / 2, -w / 2], [d / 2, w / 2], [-d / 2, w / 2]]) @ _rot(p.get("yawDeg", 0.0)).T
    c = c + np.array(p["loc"][:2], float)
    z0 = float(p["loc"][2])
    return np.vstack([np.c_[c, np.full(4, z0)], np.c_[c, np.full(4, z0 + h)]])


def starter_cc0_box(p: dict, entry: dict) -> np.ndarray:
    """8 corners (8, 3) of a MapKitLibrary (StarterCC0 / Wave12 / Wave34) StaticMesh OBB in board space."""
    s = float(p.get("scale", 1.0))
    (x0, y0, z0), (x1, y1, z1) = entry["boundsMinUU"], entry["boundsMaxUU"]
    c = np.array([[x0 * s, y0 * s], [x1 * s, y0 * s], [x1 * s, y1 * s], [x0 * s, y1 * s]])
    c = c @ _rot(float(p.get("yawDeg", 0.0))).T + np.array(p["loc"][:2], float)
    loc_z = float(p["loc"][2])
    return np.vstack([np.c_[c, np.full(4, loc_z + z0 * s)], np.c_[c, np.full(4, loc_z + z1 * s)]])


def prop_shapes(p: dict, proxies: dict) -> tuple[list[np.ndarray], str]:
    """Convex 3D point sets of a prop for rules 6 / 7 of the scene check, and an error ('' if fine)."""
    mesh = p.get("mesh", "")
    m = SCENE_MESH_RE.match(mesh)
    if m:
        e = proxies.get(m.group(1))
        if e is None:
            return [], f"prop {p['id']}: scene mesh SM_Env_S_{m.group(1)} has no proxy (scene_layout.py)"
        loc = np.array(p["loc"], float)
        yaw, s = float(p.get("yawDeg", 0.0)), float(p.get("scale", 1.0))
        R = np.eye(3)
        R[:2, :2] = _rot(yaw)
        return [np.asarray(c, float) * s @ R.T + loc for c in e["clusters"]], ""
    m2 = ENVCP_MESH_RE.match(mesh)
    if m2:
        if m2.group(1) not in ENVCP:
            return [], f"prop {p['id']}: unknown ConceptPaste mesh {mesh}"
        return [envcp_box(p)], ""
    m3 = STARTER_CC0_MESH_RE.match(mesh)
    if m3:
        entry = STARTER_CC0.get(mesh)
        if entry is None:
            return [], f"prop {p['id']}: unknown StarterCC0 mesh {mesh}"
        sc = p.get("scale", 1.0)
        if not isinstance(sc, (int, float)) or isinstance(sc, bool) or not math.isfinite(sc) or sc <= 0:
            return [], f"prop {p['id']}: invalid StarterCC0 scale {sc!r}"
        return [starter_cc0_box(p, entry)], ""
    m4 = WAVE_MESH_RE.match(mesh)
    if m4:
        entry = WAVE_KITS.get(mesh)
        if entry is None:
            return [], f"prop {p['id']}: unknown {m4.group(1)} mesh {mesh}"
        sc = p.get("scale", 1.0)
        if not isinstance(sc, (int, float)) or isinstance(sc, bool) or not math.isfinite(sc) or sc <= 0:
            return [], f"prop {p['id']}: invalid {m4.group(1)} scale {sc!r}"
        return [starter_cc0_box(p, entry)], ""
    name = mesh_name(p)
    if not name or (name not in KIT and fab_entry(name) is None):
        return [], f"prop {p['id']}: mesh {mesh} is neither kit / Fab / ConceptPaste / StarterCC0 / Wave12 / Wave34 nor a scene mesh"
    return [box_corners(p)], ""


def clip_above_plane(pts: np.ndarray, z0: float = 0.0) -> np.ndarray:
    """The part of a convex point set with Z >= z0 (vertices above + the crossings of every above / below pair)."""
    up = pts[:, 2] >= z0
    if up.all() or not up.any():
        return pts if up.all() else pts[:0]
    a, b = pts[up], pts[~up]
    t = (z0 - b[None, :, 2] + 0.0) / (a[:, None, 2] - b[None, :, 2])
    cross = b[None, :, :] + (a[:, None, :] - b[None, :, :]) * t[..., None]
    return np.vstack([a, cross.reshape(-1, 3)])


def occlusion_shapes(props: list[dict], shapes: dict, spaces: list[dict], board_id: str) -> dict:
    """occlusion() over arbitrary convex point sets per prop (worst screen clearance in px). Only the part of a shape
    above the map plane (Z >= 0) is projected: the cameras are above Z 0, so a point below the plane whose projection
    falls inside a circle's disk lies BEHIND that disk (the camera ray meets the disk first) and cannot cover it."""
    circ = [circle_pts(s) for s in spaces]
    worst = {p["id"]: {"px": math.inf, "camera": "", "space": ""} for p in props}
    flat = [(p["id"], c) for p in props for sh in shapes[p["id"]] for c in (clip_above_plane(sh),) if len(c) >= 1]
    for label, dist, focus in camera_set(spaces, board_id):
        cam = make_camera(dist, focus)
        vis, cpolys = [], []
        for i, c in enumerate(circ):
            f = clip_front(cam, c, closed=True)
            if len(f) >= 3:
                vis.append(i)
                cpolys.append(cam.project(f))
        if not vis:
            continue
        cbb = np.array([[c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()] for c in cpolys])
        for pid, b in flat:
            f = clip_front(cam, b)
            if len(f) < 3:
                continue
            pr = cam.project(f)
            bb = np.array([pr[:, 0].min(), pr[:, 1].min(), pr[:, 0].max(), pr[:, 1].max()])
            gx = np.maximum(0, np.maximum(cbb[:, 0] - bb[2], bb[0] - cbb[:, 2]))
            gy = np.maximum(0, np.maximum(cbb[:, 1] - bb[3], bb[1] - cbb[:, 3]))
            gap = np.hypot(gx, gy)
            w = worst[pid]
            if gap.min() >= w["px"]:
                continue
            hull = convex_hull(pr)
            for k in np.argsort(gap):
                if gap[k] >= w["px"]:
                    break
                c = poly_clearance(hull, cpolys[k])
                if c < w["px"]:
                    w.update(px=c, camera=label, space=spaces[vis[k]]["id"])
    return worst


def shadows_shapes(props: list[dict], shapes: dict, spaces: list[dict]) -> dict:
    """shadows() over convex point sets: the key-light shadow of each castShadow prop on Z = 0 vs the circles (uu);
    only the part above Z 0 casts onto the map plane."""
    L = k1_mock._light_dir(k1_mock.KEY_LIGHT_ROT)
    disks = [circle_pts(s)[:, :2] for s in spaces]
    out = {}
    for p in props:
        if not p.get("castShadow"):
            continue
        best = (math.inf, "")
        for b in shapes[p["id"]]:
            b = b[b[:, 2] > 0.0]
            if len(b) < 1:
                continue
            t = -b[:, 2] / L[2]
            pts = b[:, :2] + t[:, None] * L[None, :2]
            sh = convex_hull(np.vstack([pts, b[:, :2]]))
            for s, d in zip(spaces, disks):
                if np.hypot(*(sh.mean(0) - (s["X"], s["Y"]))) > best[0] + 1500:
                    continue
                c = poly_clearance(sh, d) if len(sh) >= 3 else float(
                    np.min(np.hypot(sh[:, 0] - s["X"], sh[:, 1] - s["Y"])) - s["R"])
                if c < best[0]:
                    best = (c, s["id"])
        out[p["id"]] = {"uu": best[0], "space": best[1]}
    return out


def frame_dist(x: float, y: float) -> float:
    dx, dy = abs(x) - FRAME_HX, abs(y) - FRAME_HY
    return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0)


def check_scene(key: str = "sarpedon", overlay_path: Path | None = None, overlay: dict | None = None,
                layouts: Path | None = None, topology: Path | None = None, proxies: dict | None = None) -> dict:
    """12. The P8 scene overlay merged on the base layout: rule 6 (occlusion) and rule 7 (shadows) on every prop."""
    layouts = Path(layouts) if layouts else ROOT / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"
    topology = Path(topology) if topology else ROOT / "backend/prisma/fixtures/boards"
    base = json.loads((layouts / f"{key}.layout.json").read_text(encoding="utf-8"))
    if overlay is None:
        overlay = json.loads(Path(overlay_path or SCENE_LAYOUT).read_text(encoding="utf-8"))
    spaces = load_spaces(json.loads((topology / f"{key}.topology.json").read_text(encoding="utf-8")))
    proxies = load_scene_proxies() if proxies is None else proxies
    err, warn, info = [], [], {}
    if overlay.get("variant") != "scene":
        err.append(f"variant {overlay.get('variant')!r} != 'scene'")
    try:
        merged = merge_overlay(base, overlay)
    except ValueError as exc:
        return {"errors": [f"merge: {exc}"], "warnings": [], "info": {}, "layout": None}
    props = merged["props"]
    shapes = {}
    for p in props:
        sh, e = prop_shapes(p, proxies)
        if e:
            err.append(e)
        shapes[p["id"]] = sh
        if any(n in p.get("mesh", "") for n in NOAI_ROOTS):
            err.append(f"prop {p['id']}: NoAI pack mesh (ENV-U14: only the user's variant overlay)")
        fe = fab_entry(mesh_name(p))
        if fe and not (fe["scaleRange"][0] - 1e-6 <= float(p["scale"]) <= fe["scaleRange"][1] + 1e-6):
            err.append(f"prop {p['id']}: scale {p['scale']} outside the Fab pick range {fe['scaleRange']}")
        m = SCENE_MESH_RE.match(p.get("mesh", ""))
        if m and m.group(1) != "Banner" and (abs(float(p.get("yawDeg", 0))) > 1e-6 or abs(float(p.get("scale", 1)) - 1) > 1e-6):
            err.append(f"prop {p['id']}: scene meshes are authored in board space (yaw 0, scale 1)")
        if m and sh:
            # P9 (frame band, ship, cascade): no scene-mesh geometry above the map plane over frame-002 or the map field
            pts = np.vstack(sh)
            over = (pts[:, 2] > 0.0) & (np.abs(pts[:, 0]) < FRAME_HX) & (np.abs(pts[:, 1]) < FRAME_HY)
            if over.any():
                err.append(f"prop {p['id']}: scene mesh geometry above Z 0 over frame-002 / the map field "
                           f"({int(over.sum())} proxy points)")
        if fe and fe["kind"] in ("tree", "bush") and p.get("castShadow") and \
                frame_dist(*p["loc"][:2]) < SCENE_TREE_NO_SHADOW_UU:
            err.append(f"prop {p['id']}: tree within {SCENE_TREE_NO_SHADOW_UU:g} uu of the frame casts a shadow (R5)")
        sc0 = STARTER_CC0.get(p.get("mesh", ""))
        if sc0 and p.get("castShadow") and any(tok in sc0["slug"].lower() for tok in STARTER_CC0_FOLIAGE_TOKENS) and \
                frame_dist(*p["loc"][:2]) < SCENE_TREE_NO_SHADOW_UU:
            err.append(f"prop {p['id']}: StarterCC0 foliage within {SCENE_TREE_NO_SHADOW_UU:g} uu of the frame casts a shadow (R5)")
        wk = WAVE_KITS.get(p.get("mesh", ""))
        if wk and p.get("castShadow") and any(tok in wk["slug"].lower() for tok in STARTER_CC0_FOLIAGE_TOKENS) and \
                frame_dist(*p["loc"][:2]) < SCENE_TREE_NO_SHADOW_UU:
            err.append(f"prop {p['id']}: Wave kit foliage within {SCENE_TREE_NO_SHADOW_UU:g} uu of the frame casts a shadow (R5)")
        info[p["id"]] = {"mesh": p["mesh"].rsplit("/", 1)[-1], "shapes": len(sh)}
    if err:
        return {"errors": err, "warnings": warn, "info": info, "layout": merged}
    occ = occlusion_shapes(props, shapes, spaces, layout_board_id(merged))
    for pid, w in occ.items():
        info[pid]["clearance_px"] = round(w["px"], 1) if math.isfinite(w["px"]) else None
        if w["px"] < MARGIN_PX:
            err.append(f"prop {pid}: covers / grazes space {w['space']} at camera {w['camera']} "
                       f"(clearance {w['px']:.1f} px < {MARGIN_PX} px)")
    for pid, sh in shadows_shapes(props, shapes, spaces).items():
        info[pid]["shadow_uu"] = round(sh["uu"], 1) if math.isfinite(sh["uu"]) else None
        if sh["uu"] < 0:
            err.append(f"prop {pid}: key-light shadow falls on space {sh['space']} ({-sh['uu']:.1f} uu deep)")
        elif sh["uu"] < SHADOW_WARN_UU:
            warn.append(f"prop {pid}: key-light shadow {sh['uu']:.1f} uu from space {sh['space']}")
    return {"errors": err, "warnings": warn, "info": info, "layout": merged,
            "cameras": len(camera_set(spaces, layout_board_id(merged))), "props": len(props)}


# ------------------------------------------------------------------ debug images (CPU / PIL)
def _glb_preview(path: Path, cache_dir: Path | None, tex: int = 256):
    """Vertices (glTF axes), faces and per-face sRGB colour of a Tripo GLB (one primitive)."""
    st = path.stat()
    cache = cache_dir / f"{path.stem}-{st.st_size}-{int(st.st_mtime)}.npz" if cache_dir else None
    if cache and cache.exists():
        z = np.load(cache)
        return z["v"], z["f"], z["c"]
    from PIL import Image
    import io
    b = path.read_bytes()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    bin0 = 20 + jl + 8
    comp = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        off = bin0 + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = a["count"] * ncomp[a["type"]]
        return np.frombuffer(b, comp[a["componentType"]], n, off).reshape(a["count"], -1)
    prim = j["meshes"][0]["primitives"][0]
    v = acc(prim["attributes"]["POSITION"]).astype(np.float32)
    uv = acc(prim["attributes"]["TEXCOORD_0"]).astype(np.float32)
    f = acc(prim["indices"]).reshape(-1, 3).astype(np.int32)
    tex_i = j["materials"][prim["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    img = j["images"][j["textures"][tex_i]["source"]]
    bv = j["bufferViews"][img["bufferView"]]
    raw = b[bin0 + bv.get("byteOffset", 0): bin0 + bv.get("byteOffset", 0) + bv["byteLength"]]
    t = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB").resize((tex, tex), Image.BILINEAR), np.float32) / 255
    fuv = uv[f].mean(axis=1)
    ix = np.clip((fuv[:, 0] % 1.0) * tex, 0, tex - 1).astype(int)
    iy = np.clip((fuv[:, 1] % 1.0) * tex, 0, tex - 1).astype(int)  # glTF uv: v down from the image top
    c = t[iy, ix]
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, v=v, f=f, c=c)
    return v, f, c


def _prop_tris(p: dict, glb_dir: Path | None, cache_dir: Path | None):
    """World triangles (F, 3, 3) and sRGB colours (F, 3) of a prop (real mesh or its box)."""
    name = mesh_name(p)
    glb = None
    if name in KIT:  # Fab picks (11.) are drawn as their boxes
        kit, src, (ex, ey, ez), (kind, val), _ = KIT[name]
        ref = ey if kind == "height" else max(ex, ez)
        k = val / ref * p["scale"]
        glb = (GLB_DIR_OF.get(name, glb_dir) / f"{src}.glb") if glb_dir else None
    R = _rot(p["yawDeg"])
    loc = np.asarray(p["loc"], float)
    if glb and glb.exists():
        v, f, c = _glb_preview(glb, cache_dir)
        # glTF -> .blend (x, -z, y), the processing turn about .blend +Z, then .blend -> UM_FBX_v1 local
        # (front .blend -Y -> UE +X): UE = (-by, -bx, bz); with no turn this is (gz, -gx, gy)
        b = np.c_[v[:, 0], -v[:, 2], v[:, 1]].astype(np.float64)
        t = math.radians(TURNS.get(name, 0.0))
        b = np.c_[b[:, 0] * math.cos(t) - b[:, 1] * math.sin(t), b[:, 0] * math.sin(t) + b[:, 1] * math.cos(t), b[:, 2]]
        if name in PROCESSED:  # scale to the processed height exactly
            k = PROCESSED[name][2] * p["scale"] / max(float(b[:, 2].max() - b[:, 2].min()), 1e-9)
        loc_v = np.c_[-b[:, 1], -b[:, 0], b[:, 2]] * k
        xy = loc_v[:, :2] @ R.T
        w = np.c_[xy, loc_v[:, 2]] + loc
        return w[f], c, True
    corners = box_corners(p)
    quads = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    tris = []
    for q in quads:
        tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    tri = corners[np.array(tris)]
    col = np.tile(np.array(_KIND_COL.get(name, (0.7, 0.7, 0.7))), (len(tri), 1))
    return tri, col, False


_KIND_COL = {"ArcadeBay": (0.85, 0.83, 0.80), "Portal": (0.9, 0.85, 0.75), "Cherry": (0.95, 0.55, 0.75),
             "PlinthBall": (0.8, 0.8, 0.82), "LanternPlinth": (1.0, 0.8, 0.5), "Urn": (0.85, 0.7, 0.75),
             "Cypress": (0.25, 0.5, 0.3), "FortRuin": (0.6, 0.6, 0.55), "Tree": (0.3, 0.55, 0.3),
             "Hull": (0.55, 0.25, 0.2), "Cannon": (0.3, 0.3, 0.3), "Campfire": (1.0, 0.5, 0.2),
             "Palisade": (0.5, 0.35, 0.2), "Rope": (0.8, 0.7, 0.45), "Barrel": (0.6, 0.4, 0.22),
             "CrateStack": (0.55, 0.42, 0.28), "LanternPost": (1.0, 0.75, 0.4), "Banner": (0.75, 0.12, 0.15),
             "RockOutcrop": (0.5, 0.5, 0.47), "Balustrade": (0.88, 0.86, 0.82), "HedgeBed": (0.25, 0.45, 0.25),
             "BackWall_BayDoor": (0.9, 0.87, 0.8), "BackWall_BayWindows": (0.9, 0.87, 0.8),
             "BackWall_Centre": (0.9, 0.87, 0.8)}


def _shade(tri: np.ndarray, col: np.ndarray, view_from=None):
    # glTF (right-handed) -> UE local (left-handed) has det -1: the glTF winding's cross product points inwards
    n = -np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 1e-12
    n[ok] /= ln[ok, None]
    L = -k1_mock._light_dir(k1_mock.KEY_LIGHT_ROT)
    lam = np.clip(n @ L, 0, 1)
    sh = col * (0.42 + 0.58 * lam)[:, None]
    vis = ok.copy()
    if view_from is not None:
        cen = tri.mean(axis=1)
        vis &= ((view_from - cen) * n).sum(1) > 0
    return np.clip(sh, 0, 1), vis


def _font(size):
    from PIL import ImageFont
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _homography(src: np.ndarray, dst: np.ndarray) -> list[float]:
    """Coefficients for PIL PERSPECTIVE: maps output (dst) to input (src)."""
    A, bb = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); bb.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); bb.append(v)
    return list(np.linalg.solve(np.array(A, float), np.array(bb, float)))


def _find_map_image(key: str, map_dir: Path | None):
    """The logo-free 4K BC of the map surface track if present, else the source illustration."""
    name = key.capitalize()
    cands = [d / f"{key}{ext}" for d in ([map_dir] if map_dir else []) for ext in (".png", ".webp")]
    for base in (ROOT, MAIN):
        cands.append(base / f"scraped-data/derived/maps/{key}/T_{name}_Map_BC_4K.png")
        cands += [base / f"scraped-data/images/maps/{key}{ext}" for ext in (".png", ".webp")]
    return next((p for p in cands if p.exists()), None)


def render_view(res: dict, dist: float, focus, out: Path, title: str, glb_dir, cache_dir, map_img, ss: int = 2):
    from PIL import Image, ImageDraw
    lay, spaces = res["layout"], res["spaces"]
    cam = make_camera(dist, focus)
    W, H = cam.w, cam.h
    big = make_camera(dist, focus, (W * ss, H * ss))
    img = Image.new("RGB", (W * ss, H * ss), (12, 15, 26))
    dr = ImageDraw.Draw(img)
    tr = lay["tray"]
    ty0, ty1 = tr["offsetY"] - tr["halfY"], tr["offsetY"] + tr["halfY"]
    tx = tr["halfX"]
    th = 150.0

    def P(pts):
        return [tuple(q) for q in big.project(np.asarray(pts, float))]
    z0, z1 = TRAY_TOP_Z, TRAY_TOP_Z - th
    dr.polygon(P([[-tx, ty1, z0], [tx, ty1, z0], [tx, ty1, z1], [-tx, ty1, z1]]), fill=(38, 36, 36))  # near wall
    dr.polygon(P([[-tx, ty0, z0], [tx, ty0, z0], [tx, ty1, z0], [-tx, ty1, z0]]), fill=(62, 60, 58))  # tray top
    # apron / walkway hint (frame + 60 uu)
    dr.polygon(P([[-FRAME_HX - 60, -FRAME_HY - 60, TRAY_TOP_Z], [FRAME_HX + 60, -FRAME_HY - 60, TRAY_TOP_Z],
                  [FRAME_HX + 60, FRAME_HY + 60, TRAY_TOP_Z], [-FRAME_HX - 60, FRAME_HY + 60, TRAY_TOP_Z]]),
               fill=(74, 72, 70))
    dr.polygon(P([[-FRAME_HX, -FRAME_HY, 0], [FRAME_HX, -FRAME_HY, 0], [FRAME_HX, FRAME_HY, 0], [-FRAME_HX, FRAME_HY, 0]]),
               fill=(58, 38, 24))
    corners = np.array([[-MAP_HX, -MAP_HY, 0], [MAP_HX, -MAP_HY, 0], [MAP_HX, MAP_HY, 0], [-MAP_HX, MAP_HY, 0]])
    scr = big.project(corners)
    if map_img is not None:
        m = Image.open(map_img).convert("RGB").resize((2 * SRC_W, 2 * SRC_H), Image.LANCZOS)
        sw, sh_ = m.size
        coef = _homography(np.array([[0, 0], [sw, 0], [sw, sh_], [0, sh_]], float), scr)
        warped = m.transform(img.size, Image.PERSPECTIVE, coef, Image.BILINEAR)
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).polygon([tuple(q) for q in scr], fill=255)
        img.paste(warped, (0, 0), mask)
    else:
        dr.polygon([tuple(q) for q in scr], fill=(70, 90, 70))
    bad = {e.split("space ")[1].split(" ")[0] for e in res["errors"] if "covers / grazes space" in e}
    for s in spaces:
        pts = big.project(circle_pts(s, 64))
        colr = (255, 60, 60) if s["id"] in bad else (0, 230, 255)
        dr.line([tuple(q) for q in pts] + [tuple(pts[0])], fill=colr, width=ss)
    # props: painter's algorithm over every triangle
    T, C = [], []
    for p in lay["props"]:
        tri, col, _ = _prop_tris(p, glb_dir, cache_dir)
        sh, vis = _shade(tri, col, big.pos)
        T.append(tri[vis]); C.append(sh[vis])
    if T:
        T = np.concatenate(T); C = np.concatenate(C)
        depth = np.linalg.norm(T.mean(axis=1) - big.pos, axis=1)
        order = np.argsort(-depth)
        S = big.project(T.reshape(-1, 3)).reshape(-1, 3, 2)
        cols = (np.round(C * 255)).astype(int)
        for i in order:
            dr.polygon([tuple(S[i, 0]), tuple(S[i, 1]), tuple(S[i, 2])], fill=tuple(cols[i]))
    img = img.resize((W, H), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    f = _font(13)
    occ = res["occlusion"]
    for p in lay["props"]:
        b = cam.project(box_corners(p))
        hull = convex_hull(b)
        ok = occ.get(p["id"], {}).get("px", math.inf) >= MARGIN_PX
        dr.line([tuple(q) for q in hull] + [tuple(hull[0])], fill=(90, 255, 120) if ok else (255, 40, 40), width=1)
        top = b[4:].mean(0)
        dr.text((top[0] - 20, top[1] - 16), p["id"], fill=(255, 255, 160), font=f)
    for lt in lay["lights"]:
        q = cam.project([lt["loc"]])[0]
        dr.ellipse([q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5], outline=(255, 200, 80), width=2)
    dr.text((10, 8), title, fill=(255, 255, 255), font=_font(18))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)


def render_top(res: dict, out: Path, glb_dir, cache_dir, map_img, px_per_uu: float = 1.0):
    from PIL import Image, ImageDraw
    lay, spaces = res["layout"], res["spaces"]
    tr = lay["tray"]
    ty0, ty1 = tr["offsetY"] - tr["halfY"], tr["offsetY"] + tr["halfY"]
    tx = tr["halfX"]
    pad = 90
    x0, y0 = -tx - pad, ty0 - pad
    Wp, Hp = int((2 * tx + 2 * pad) * px_per_uu), int((ty1 - ty0 + 2 * pad) * px_per_uu)
    img = Image.new("RGB", (Wp, Hp), (14, 16, 24))
    dr = ImageDraw.Draw(img)

    def Q(pts):
        pts = np.asarray(pts, float)
        return [((x - x0) * px_per_uu, (y - y0) * px_per_uu) for x, y in pts[:, :2]]
    dr.rectangle(Q([[-tx, ty0], [tx, ty1]]), fill=(60, 58, 56))
    ap = lay["apron"]
    dr.rectangle(Q([[-FRAME_HX - ap["w"], -FRAME_HY - ap["n"]], [FRAME_HX + ap["e"], FRAME_HY + ap["s"]]]),
                 outline=(150, 150, 150))
    dr.rectangle(Q([[-FRAME_HX - 60, -FRAME_HY - 60], [FRAME_HX + 60, FRAME_HY + 60]]), fill=(72, 70, 68))
    dr.rectangle(Q([[-FRAME_HX, -FRAME_HY], [FRAME_HX, FRAME_HY]]), fill=(58, 38, 24))
    box = Q([[-MAP_HX, -MAP_HY], [MAP_HX, MAP_HY]])
    if map_img is not None:
        size = (int(box[1][0] - box[0][0]), int(box[1][1] - box[0][1]))
        m = Image.open(map_img).convert("RGB").resize(size, Image.LANCZOS)
        img.paste(m, (int(box[0][0]), int(box[0][1])))
    f = _font(12)
    for s in spaces:
        c = Q([[s["X"] - s["R"], s["Y"] - s["R"]], [s["X"] + s["R"], s["Y"] + s["R"]]])
        dr.ellipse(c, outline=(0, 230, 255), width=2)
        cx, cy = Q([[s["X"], s["Y"]]])[0]
        dr.text((cx - 11, cy - 7), s["id"], fill=(255, 255, 255), font=f)
    # ground footprints of the K1 (D0) and zoom-out limit frusta
    _, d0, far = k1_rig(layout_board_id(lay))
    for dist, colr in ((d0, (255, 255, 255)), (far, (140, 140, 255))):
        cam = make_camera(dist)
        r = cam.rays(0, cam.h)
        cr = np.array([r[0, 0], r[0, -1], r[-1, -1], r[-1, 0]])
        t = -cam.pos[2] / cr[:, 2]
        g = cam.pos[None, :2] + t[:, None] * cr[:, :2]
        pts = Q(g)
        dr.line(pts + [pts[0]], fill=colr, width=1)
    T, C = [], []
    top = np.array([0.0, 0.0, 1e5])
    for p in lay["props"]:
        tri, col, _ = _prop_tris(p, glb_dir, cache_dir)
        sh, vis = _shade(tri, col, None)
        n = -np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        vis &= n[:, 2] > 0
        T.append(tri[vis]); C.append(sh[vis])
    if T:
        T = np.concatenate(T); C = np.concatenate(C)
        order = np.argsort(T[:, :, 2].mean(1))
        cols = (np.round(C * 255)).astype(int)
        for i in order:
            dr.polygon(Q(T[i]), fill=tuple(cols[i]))
    occ = res["occlusion"]
    for p in lay["props"]:
        ok = occ.get(p["id"], {}).get("px", math.inf) >= MARGIN_PX
        full, base = Q(footprint(p)), Q(footprint(p, base=True))
        dr.line(full + [full[0]], fill=(90, 255, 120) if ok else (255, 40, 40), width=1)
        dr.line(base + [base[0]], fill=(255, 255, 0), width=1)
        _, _, h = dims(mesh_name(p), p["scale"])
        cx, cy = Q([p["loc"][:2]])[0]
        dr.text((cx + 4, cy + 2), f"{p['id']} h{h:.0f}", fill=(255, 255, 160), font=f)
    for lt in lay["lights"]:
        x, y, z = lt["loc"]
        rg = math.sqrt(max(lt["radius"] ** 2 - z ** 2, 0))
        c = Q([[x - rg, y - rg], [x + rg, y + rg]])
        dr.ellipse(c, outline=(255, 190, 90), width=1)
        cx, cy = Q([[x, y]])[0]
        dr.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 200, 90))
        dr.text((cx + 6, cy - 14), f"{lt['id']} {lt['intensityCd']}cd", fill=(255, 210, 120), font=f)
    dr.text((8, 6), f"{res['map']} top view - tray x[{-tx:.0f},{tx:.0f}] y[{ty0:.0f},{ty1:.0f}]  "
                    f"apron n{ap['n']} s{ap['s']} w{ap['w']} e{ap['e']}  "
                    f"(white = K1 ground frustum D0 {d0:.0f}, blue = zoom-out limit {far:.0f} = {d0 / far:.4g}x; "
                    f"yellow = base footprint)",
            fill=(255, 255, 255), font=_font(15))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)


def write_images(res: dict, out_dir: Path, glb_dir, map_dir):
    key = res["map"]
    cache = out_dir / "_mesh_cache"
    map_img = _find_map_image(key, map_dir)
    render_top(res, out_dir / f"{key}-top.png", glb_dir, cache, map_img)
    fit, d0, far = k1_rig(layout_board_id(res["layout"]))
    for tag, dist, title in (("k1", d0, f"K1 overview (fit x{d0 / fit:.3g})"),
                             ("out", far, f"zoom-out limit {d0 / far:.4g}x (fit / {ZOOM_OUT:g})"),
                             ("wide", fit * 1.45, "concept camera (fit x1.45)")):
        render_view(res, dist, (0.0, 0.0, 0.0), out_dir / f"{key}-{tag}.png", f"{key} {title}  D={dist:.0f}",
                    glb_dir, cache, map_img)
    return map_img


# ------------------------------------------------------------------ self-test
def selftest() -> int:
    """Synthetic cases on the Marmoreal topology: every rule must fire where it should and stay quiet where
    the geometry says it cannot matter (far / side giants never occlude a circle)."""
    topo = json.loads((ROOT / "backend/prisma/fixtures/boards/marmoreal.topology.json").read_text(encoding="utf-8"))
    spaces = load_spaces(topo)
    tray = dict(TRAY_T2)  # the shared T2 tray and the apron it implies
    ap = {"n": -(tray["offsetY"] - tray["halfY"]) - FRAME_HY, "s": tray["offsetY"] + tray["halfY"] - FRAME_HY,
          "w": tray["halfX"] - FRAME_HX, "e": tray["halfX"] - FRAME_HX}

    def P(pid, name, x, y, yaw=90.0, scale=1.0, shadow=False):
        return {"id": pid, "mesh": f"/Game/EnvKit/{KIT[name][0]}/SM_Env_{name}", "loc": [x, y, TRAY_TOP_Z],
                "yawDeg": yaw, "scale": scale, "castShadow": shadow}

    def Lt(lid, x=-520.0, y=-365.0, z=70.0, shadow=False):
        return {"id": lid, "type": "point", "loc": [x, y, z], "colorSrgb": "#FFB870", "intensityCd": 45,
                "radius": 320, "castShadow": shadow}
    cases = [
        ("tall prop in the near band covers the near spaces", [P("t", "Cypress", 0, 345)], [],
         ["near band", "covers / grazes"], ["frame"]),
        ("25-uu prop in the near band is legal", [P("t", "Urn", 0, 335, scale=0.7)], [], [], ["covers", "near band"]),
        ("prop on the frame", [P("t", "PlinthBall", 460, 0)], [], ["enters the map frame"], []),
        ("prop off the tray", [P("t", "PlinthBall", 900, 0)], [], ["leaves the tray"], []),
        ("far giant never occludes", [P("t", "Portal", 0, -430, 90, 1.6)], [], [], ["covers"]),
        ("side giant never occludes", [P("t", "Cherry", -680, 0, 180, 2.0)], [], [], ["covers", "frame", "near band"]),
        ("W tree shadow falls on the W spaces", [P("t", "Cherry", -600, -80, 180, 1.4, shadow=True)], [],
         ["shadow falls"], ["frame", "covers"]),
        ("wrong kit folder", [dict(P("t", "Urn", 0, -372), mesh="/Game/EnvKit/Sarpedon/SM_Env_Urn")], [],
         ["lives in"], []),
        ("unknown mesh", [dict(P("t", "Urn", 0, -372), mesh="/Game/EnvKit/Marmoreal/SM_Env_Lantern")], [],
         ["is not /Game/EnvKit"], []),
        ("base footprints overlap", [P("a", "Urn", 0, -372), P("b", "Urn", 10, -372)], [],
         ["base footprints overlap"], []),
        ("abutting wall modules are fine",
         [P("a", "ArcadeBay", -76.1, -425, 90, 1.45), P("b", "ArcadeBay", 76.1, -425, 90, 1.45)], [], [], ["overlap"]),
        # P5: modules with an underscore name (lane-K back wall) parse; abutting balustrade segments are a joint, two
        # segments on top of each other are not; the back-wall module box sits on its back-face pivot (LOCAL_CENTRE_X)
        ("back-wall modules abut behind the arcade",
         [P("a", "BackWall_BayWindows", -169.2, -465.866), P("b", "BackWall_Centre", 0.0, -465.866)], [], [],
         ["overlap", "is not /Game/EnvKit"]),
        ("balustrade segments abut, stacked ones overlap",
         [P("a", "Balustrade", -752, -121, 0), P("b", "Balustrade", -752, 29, 0), P("c", "Balustrade", -752, 60, 0)], [],
         ["props b / c: base footprints overlap"], ["props a / b"]),
        ("point light with shadows", [], [Lt("a", shadow=True)], ["cast no shadows"], []),
        ("seven point lights", [], [Lt(f"l{i}", x=-520.0 + 40 * i) for i in range(7)], ["point lights >"], []),
        ("near-corner post behind the close wheel cameras is clipped, not projected",
         [P("t", "PlinthBall", -525, 368)], [], [], ["covers"]),
        ("a tray other than the shared T2 tray", [P("t", "PlinthBall", -525, 368)], [], ["not the shared T2 tray"],
         [], {"halfX": FRAME_HX + 260.0, "halfY": FRAME_HY + 130.0, "offsetY": -40.0},
         {"n": 170.0, "s": 90.0, "w": 260.0, "e": 260.0}),
    ]
    if FAB:  # 11. (P5c track F) the Fab duplicates of the pick file
        def F(pid, name, x, y, yaw=0.0, scale=None, z=TRAY_TOP_Z, shadow=False):
            e = FAB[name]
            return {"id": pid, "mesh": e["dest"], "loc": [x, y, z], "yawDeg": yaw,
                    "scale": scale if scale is not None else sum(e["scaleRange"]) / 2, "castShadow": shadow}
        cases += [
            ("Fab twisted cherry on its pivot, crown along the W apron",
             [F("t", "SakuraTwisted", -650.9, -68.8, 270.0, 0.2, shadow=True)], [], [],
             ["covers", "frame", "shadow", "overlap", "scale"]),
            ("the same tree turned so its crown reaches over the W circles",
             [F("t", "SakuraTwisted", -650.9, -68.8, 0.0, 0.3, shadow=True)], [], ["enters the map frame"], []),
            ("Fab mesh missing from the pick file",
             [dict(F("t", "SakuraBirch", -660, -395), mesh="/Game/EnvKit/Fab/Marmoreal/SM_EnvFab_Nope")], [],
             ["not in the Fab pick file"], []),
            ("Fab duplicate of the other map's folder",
             [dict(F("t", "SakuraBirch", -660, -395), mesh="/Game/EnvKit/Fab/Sarpedon/SM_EnvFab_SakuraBirch")], [],
             ["lives in /Game/EnvKit/Fab/Marmoreal/"], []),
            ("NoAI pack mesh in the main layout",
             [dict(F("t", "SakuraBirch", -660, -395), mesh="/Game/Megaplant_Library/Trees/SM_Tree")], [],
             ["NoAI pack asset"], []),
            ("pack mesh placed directly (not the duplicate)",
             [dict(F("t", "SakuraBirch", -660, -395), mesh=FAB["SakuraBirch"]["source"])], [],
             ["points into the pack folder"], []),
            ("Fab scale outside the pick's range", [F("t", "SakuraTwisted", -650.9, -68.8, 270.0, 1.0)], [],
             ["scale must be a number in"], []),
            ("a vine mounted on the back wall is no base overlap",
             [P("w", "BackWall_BayWindows", -169.2, -465.866),
              F("v", "VineGarland", -162.1, -436.4, 0.0, 0.9, z=205.5)], [], [], ["overlap", "covers"]),
            ("a grounded Fab flower bed on an urn overlaps",
             [P("a", "Urn", 0, -372), F("b", "FlowerBed", 5, -372, 0.0, 0.3)], [], ["base footprints overlap"], []),
        ]
    fails = 0
    for name, props, lights, must, must_not, *own in cases:
        lay = {"schema": SCHEMA, "map": "marmoreal", "boardId": MAPS["marmoreal"]["boardId"],
               "tray": own[0] if own else tray, "apron": own[1] if own else ap, "props": props, "lights": lights,
               "notes": "selftest"}
        err, _, info = validate(lay, "marmoreal", spaces)
        if info.get("parsed") and props:
            for pid, w in occlusion(lay, spaces).items():
                if w["px"] < MARGIN_PX:
                    err.append(f"prop {pid}: covers / grazes space {w['space']} ({w['px']:.1f} px)")
            for pid, sh in shadows(lay, spaces).items():
                if sh["uu"] < 0:
                    err.append(f"prop {pid}: key-light shadow falls on space {sh['space']}")
        text = " | ".join(err)
        ok = all(m in text for m in must) and not any(m in text for m in must_not)
        fails += not ok
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {text or 'no errors'}")
    # 9. the ground section (validate_ground on the shared tray top)
    t_rect = (-tray["halfX"], tray["offsetY"] - tray["halfY"], tray["halfX"], tray["offsetY"] + tray["halfY"])
    good = {"mode": "runtime", "material": "/Game/EnvKit/Ground/MI_EnvGround_Marmoreal", "z": -1.0,
            "frameOverlapUU": 2.0, "insetUU": 0.0, "splatRect": [-820.0, -560.0, 820.0, 470.0]}
    g_cases = [
        ("valid ground: 4 strips round the frame", good, [], ["ground"]),
        ("ground with a mesh mode", dict(good, mode="mesh"), ["ground: mode"], []),
        ("ground material of the other map", dict(good, material="/Game/EnvKit/Ground/MI_EnvGround_Sarpedon"),
         ["ground: material"], []),
        ("ground under the tray top", dict(good, z=-3.5), ["ground: z"], []),
        ("splat rect short of the tray", dict(good, splatRect=[-700.0, -560.0, 820.0, 470.0]), ["does not cover"], []),
        ("inset swallowing the near band", dict(good, insetUU=150.0), ["strips, not 4"], []),
    ]
    for name, ground, must, must_not in g_cases:
        err, _, _ = validate_ground({"ground": ground}, "marmoreal", t_rect)
        text = " | ".join(err)
        ok = all(m in text for m in must) and not any(m in text for m in must_not)
        fails += not ok
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {text or 'no errors'}")
    # 8. / 10. (P4): near-half tall props warn only at the frame's X columns; K1_FRAMED boxes stay in the K1 frame
    w_cases = [
        ("tall tree beside the frame in the near half is quiet", [P("t", "Cherry", -680, 150, 0, 1.0)], "near half",
         False),
        ("tall cypress at the near corner warns", [P("t", "Cypress", -505, 200, 90, 1.3)], "near half", True),
    ]
    for name, props, needle, want in w_cases:
        lay = {"schema": SCHEMA, "map": "marmoreal", "boardId": MAPS["marmoreal"]["boardId"], "tray": tray,
               "apron": ap, "props": props, "lights": [], "notes": "selftest"}
        _, warns, _ = validate(lay, "marmoreal", spaces)
        text = " | ".join(warns)
        ok = (needle in text) == want
        fails += not ok
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {text or 'no warnings'}")
    hull = "/Game/EnvKit/Sarpedon/SM_Env_Hull"
    f_cases = [
        ("hull in the far-right corner leaves the K1 frame", [700.0, -370.0], 152.0, True),
        ("hull along the E frame edge stays in the K1 frame", [590.0, -125.0], 178.0, False),
    ]
    for name, xy, yaw, want in f_cases:
        lay = {"boardId": MAPS["sarpedon"]["boardId"], "map": "sarpedon",
               "props": [{"id": "h", "mesh": hull, "loc": [*xy, TRAY_TOP_Z], "yawDeg": yaw, "scale": 0.85}]}
        err, info = k1_framing(lay, "sarpedon", framed=("h",))
        text = " | ".join(err)
        ok = ("leaves the K1 frame" in text) == want and 0.0 <= info["h"]["inFrame"] <= 1.0
        fails += not ok
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {text or 'in frame'} (share {info['h']['inFrame']:.0%})")
    # AUD-P0-28: T2 tray + prop bounds enforcement across all base maps (including soho)
    t_cases = [
        ("t2-tray-ok", {"map": "soho", "tray": dict(TRAY_T2),
                        "props": [{"id": "p1", "loc": [500, 410, -3]}]}, False),
        ("t2-tray-oversized", {"map": "soho", "tray": {"halfX": 880, "halfY": 560, "offsetY": -45},
                               "props": [{"id": "p1", "loc": [500, 410, -3]}]}, True),
        ("t2-prop-overhang-south", {"map": "soho", "tray": dict(TRAY_T2),
                                    "props": [{"id": "wharf-pilings-w", "loc": [-200, 492, -3]}]}, True),
        ("t2-lg-coop-tray-ok", {"map": "mcminnvilleor", "tray": dict(TRAY_T2_LG),
                                "props": [{"id": "barn-n", "loc": [-65, -528, -3]},
                                          {"id": "south-crate", "loc": [210, 458, -3]}]}, False),
        ("t2-lg-coop-prop-overhang", {"map": "pointpleasant", "tray": dict(TRAY_T2_LG),
                                      "props": [{"id": "bad-s", "loc": [0, 560, -3]}]}, True),
    ]
    for name, lay, want_err in t_cases:
        terr = check_tray_bounds(lay)
        ok = bool(terr) == want_err
        fails += not ok
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {' | '.join(terr) or 'ok'}")
    # Starter CC0 scene overlay prop_shapes support
    s_cases = []
    if STARTER_CC0:
        sample_pkg = next(iter(STARTER_CC0))
        s_cases = [
            ("starter-cc0 valid mesh shape",
             {"id": "sc-ok", "mesh": sample_pkg, "loc": [-600.0, -400.0, 0.0], "yawDeg": 30.0, "scale": 0.4},
             False),
            ("starter-cc0 unknown mesh rejected",
             {"id": "sc-bad", "mesh": "/Game/EnvKit/MapKitLibrary/StarterCC0/Models/nope/SM_MK_Nope",
              "loc": [-600.0, -400.0, 0.0], "yawDeg": 0.0, "scale": 1.0},
             True),
        ]
        for name, prop, want_err in s_cases:
            sh, serr = prop_shapes(prop, {})
            ok = (bool(serr) == want_err) and (want_err or (len(sh) == 1 and sh[0].shape == (8, 3)))
            fails += not ok
            print(f"   {'ok  ' if ok else 'FAIL'} {name}: {serr or 'ok'}")
    # Wave12 / Wave34 scene overlay prop_shapes support
    wk_cases = []
    if WAVE_KITS:
        w12_pkg = next((k for k in WAVE_KITS if "/Wave12/" in k), None)
        w34_pkg = next((k for k in WAVE_KITS if "/Wave34/" in k), None)
        if w12_pkg:
            wk_cases.append((
                "wave12 valid mesh shape",
                {"id": "w12-ok", "mesh": w12_pkg, "loc": [-620.0, -345.0, -12.0], "yawDeg": 25.0, "scale": 0.34},
                False,
            ))
        if w34_pkg:
            wk_cases.append((
                "wave34 valid mesh shape",
                {"id": "w34-ok", "mesh": w34_pkg, "loc": [-600.0, -400.0, 0.0], "yawDeg": 15.0, "scale": 0.25},
                False,
            ))
        wk_cases.append((
            "wave12 unknown mesh rejected",
            {"id": "w12-bad", "mesh": "/Game/EnvKit/MapKitLibrary/Wave12/Hero/SM_W12_DoesNotExist",
             "loc": [-600.0, -400.0, 0.0], "yawDeg": 0.0, "scale": 1.0},
            True,
        ))
        for name, prop, want_err in wk_cases:
            sh, serr = prop_shapes(prop, {})
            ok = (bool(serr) == want_err) and (want_err or (len(sh) == 1 and sh[0].shape == (8, 3)))
            fails += not ok
            print(f"   {'ok  ' if ok else 'FAIL'} {name}: {serr or 'ok'}")
    total = len(cases) + len(g_cases) + len(w_cases) + len(f_cases) + len(t_cases) + len(s_cases) + len(wk_cases)
    print(f"   -> selftest {'FAIL' if fails else 'OK'} ({total - fails}/{total})")
    return 1 if fails else 0


def check_tray_bounds(layout: dict) -> list[str]:
    """AUD-P0-28: Verify tray matches shared TRAY_T2 (or TRAY_T2_LG for 1637x1131 co-op boards) and prop locs stay inside."""
    errs: list[str] = []
    tray = layout.get("tray")
    if not isinstance(tray, dict):
        return ["missing 'tray' object"]
    is_lg = str(layout.get("map", "")).lower() in LARGE_COOP_MAPS
    ref_tray = TRAY_T2_LG if is_lg else TRAY_T2
    label = "TRAY_T2_LG" if is_lg else "TRAY_T2"
    for k, want in ref_tray.items():
        val = tray.get(k)
        if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
            errs.append(f"tray.{k} missing or not a finite number")
        elif abs(float(val) - want) > 0.5:
            errs.append(f"tray.{k}={val} != {label}.{k}={want} (mismatch {abs(float(val) - want):.1f} uu)")
    min_x, max_x = -ref_tray["halfX"], ref_tray["halfX"]
    min_y = ref_tray["offsetY"] - ref_tray["halfY"]
    max_y = ref_tray["offsetY"] + ref_tray["halfY"]
    for i, prop in enumerate(layout.get("props") or []):
        if not isinstance(prop, dict):
            continue
        pid = prop.get("id", f"#{i}")
        loc = prop.get("loc")
        if not (isinstance(loc, list) and len(loc) >= 2 and all(isinstance(v, (int, float)) for v in loc[:2])):
            errs.append(f"prop {pid}: missing numeric loc [x, y, z]")
            continue
        x, y = float(loc[0]), float(loc[1])
        if x < min_x or x > max_x or y < min_y or y > max_y:
            errs.append(
                f"prop {pid}: loc ({x:.1f}, {y:.1f}) outside {label} tray X[{min_x:.0f}, {max_x:.0f}] Y[{min_y:.0f}, {max_y:.0f}]"
            )
    return errs


def check_all_trays(layouts_dir: Path) -> dict[str, list[str]]:
    """Run check_tray_bounds on every base <map>.layout.json in layouts_dir (excluding overlay files)."""
    out: dict[str, list[str]] = {}
    for path in sorted(Path(layouts_dir).glob("*.layout.json")):
        # Overlays are <map>.<variant>.layout.json (3+ dots); base layouts are <map>.layout.json (2 dots).
        if len(path.name.split(".")) != 3:
            continue
        try:
            lay = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            out[path.name] = [f"invalid JSON: {exc}"]
            continue
        out[path.name] = check_tray_bounds(lay)
    return out


# ------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps", nargs="+", default=list(MAPS), choices=list(MAPS))
    ap.add_argument("--layouts", default=str(ROOT / "unreal/Unmatched/Config/ArtBoards/EnvLayouts"))
    ap.add_argument("--topology", default=str(ROOT / "backend/prisma/fixtures/boards"))
    ap.add_argument("--images", default=None, help="write debug images to this directory (out of git)")
    ap.add_argument("--glb-dir", default=str(BUILD_REPORTS.parents[1] / "source"),
                    help="Tripo source GLBs for the mesh previews (out of git; boxes without them)")
    ap.add_argument("--map-images", default=None, help="directory with <map>.png / .webp (default: scraped-data)")
    ap.add_argument("--build-reports", default=str(BUILD_REPORTS),
                    help="reports/assets of the env kit build (processed sizes); '' = KIT table only")
    ap.add_argument("--json", default=None, help="write the machine-readable report here")
    ap.add_argument("--selftest", action="store_true", help="run the synthetic negative cases and exit")
    ap.add_argument("--scene", action="store_true", help="also check the P8 scene overlay (rule 12)")
    ap.add_argument("--check-tray-all", action="store_true",
                    help="check T2 tray extents and prop bounds on all base EnvLayouts/*.layout.json (AUD-P0-28)")
    a = ap.parse_args(argv)
    if a.check_tray_all:
        res = check_all_trays(Path(a.layouts))
        bad = {k: v for k, v in res.items() if v}
        if a.json:
            Path(a.json).write_text(json.dumps({"ok": not bad, "layouts": res}, indent=2, ensure_ascii=False), encoding="utf-8")
        for fname, errs in res.items():
            print(f"{'FAIL' if errs else 'OK  '} {fname}" + (f": {'; '.join(errs)}" if errs else ""))
        return 1 if bad else 0
    kit_msgs = kit_crosscheck(Path(a.build_reports) if a.build_reports else None)
    if a.selftest:
        return selftest()
    for m in kit_msgs:
        print(m)
    failed = False
    report = {"kit": kit_msgs}
    for key in a.maps:
        res = check(key, Path(a.layouts) / f"{key}.layout.json", Path(a.topology) / f"{key}.topology.json")
        lay = res["layout"]
        print(f"== {key}: {len(lay.get('props', []))} props, {len(lay.get('lights', []))} lights, "
              f"{len(res['spaces'])} spaces, {res['cameras']} camera poses, "
              f"margin {MARGIN_PX} px @ {SCREEN[0]}x{SCREEN[1]}")
        fit, d0, far = k1_rig(layout_board_id(lay) or MAPS[key]["boardId"])
        rig = {"fitUU": round(fit, 3), "k1DistanceMul": round(d0 / fit, 4), "k1UU": round(d0, 3),
               "farUU": round(far, 3), "nearUU": min(MIN_DIST_UU, d0), "zoomRange": [round(d0 / far, 4),
                                                                                    round(d0 / min(MIN_DIST_UU, d0), 4)]}
        print(f"   camera: K1 D0 {d0:.1f} uu = fit {fit:.1f} x k1DistanceMul {d0 / fit:g} (ENV-U9); wheel "
              f"{rig['nearUU']:.0f} .. {far:.1f} uu = zoom {rig['zoomRange'][0]:g}x .. {rig['zoomRange'][1]:g}x of D0; "
              f"follow from {FOLLOW_FROM:g}x = {d0 / FOLLOW_FROM:.1f} uu")
        if "tray" in res["info"]:
            print(f"   tray x{res['info']['tray']['x']} y{res['info']['tray']['y']}  apron {lay['apron']}")
        tr = tris_report(lay)
        print(f"   tris: {tr['total']} LOD0 instance triangles in {tr['props']} props (Fab picks {tr['fab']})")
        if res["info"].get("ground"):
            gi = res["info"]["ground"]
            print(f"   ground: {gi.get('strips')} strips, {gi.get('areaUU2', 0):.0f} uu2, splatRect {gi.get('splatRect')}, "
                  f"splat sha256 {str(gi.get('splatSha256', '-'))[:12]}")
        print(f"   {'prop':<16} {'mesh':<14} {'w x d x h (uu)':<16} {'clear px':>8}  "
              f"{'worst camera / space':<22} {'shadow uu':>9} {'K1 in frame':>11}")
        for pid, inf in res["info"]["props"].items():
            s = "x".join(f"{v:.0f}" for v in inf["size_uu"])
            sh = inf.get("shadow_uu")
            k1 = inf.get("k1_in_frame")
            framed = "*" if pid in K1_FRAMED.get(key, ()) else " "
            print(f"   {pid:<16} {inf['mesh']:<14} {s:<16} {inf.get('clearance_px', float('nan')):>8.1f}  "
                  f"{inf.get('worst', ''):<22} {'-' if sh is None else f'{sh:.1f}':>9} "
                  f"{'-' if k1 is None else f'{k1:.0%}':>10}{framed}")
        for w in res["warnings"]:
            print(f"   WARN  {w}")
        for e in res["errors"]:
            print(f"   ERROR {e}")
        print(f"   -> {'FAIL' if res['errors'] else 'OK'}")
        failed |= bool(res["errors"])
        if a.images:
            glb = Path(a.glb_dir) if a.glb_dir and Path(a.glb_dir).exists() else None
            mi = write_images(res, Path(a.images), glb, Path(a.map_images) if a.map_images else None)
            print(f"   images -> {a.images} ({'meshes' if glb else 'boxes'}, map {'yes' if mi else 'missing'})")
        report[key] = {"errors": res["errors"], "warnings": res["warnings"], "info": res["info"],
                       "cameras": res["cameras"], "camera": rig, "marginPx": MARGIN_PX, "tris": tr}
    if a.scene:
        res = check_scene("sarpedon")
        print(f"== sarpedon scene overlay: {res.get('props', 0)} props, {res.get('cameras', 0)} camera poses")
        for w in res["warnings"]:
            print(f"   WARN  {w}")
        for e in res["errors"]:
            print(f"   ERROR {e}")
        print(f"   -> {'FAIL' if res['errors'] else 'OK'}")
        failed |= bool(res["errors"])
        report["sarpedon-scene"] = {"errors": res["errors"], "warnings": res["warnings"], "info": res["info"]}
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
