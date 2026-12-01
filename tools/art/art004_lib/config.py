"""Shared paths, constants, threshold loading, and I/O helpers for ART-004 live K2 tools."""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

_ART_DIR = Path(__file__).resolve().parents[1]
_TOOLS_DIR = Path(__file__).resolve().parents[2]
for _p in (str(_TOOLS_DIR), str(_ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _common import load_json, repo_root, sha256_file, write_json_atomic  # noqa: E402

REPO = repo_root(Path(__file__))
UE_ROOT = Path(os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.9"))
PROJECT_DIR = REPO / "unreal" / "Unmatched"
UPROJECT = PROJECT_DIR / "Unmatched.uproject"
BIN_EXE = PROJECT_DIR / "Binaries" / "Win64" / "Unmatched.exe"
STAGE_ROOT = PROJECT_DIR / "Saved" / "StagedBuilds" / "Windows"
STAGED_ROOT_EXE = STAGE_ROOT / "Unmatched.exe"
STAGED_INNER_EXE = STAGE_ROOT / "Unmatched" / "Binaries" / "Win64" / "Unmatched.exe"
STAGED_LOGS = STAGE_ROOT / "Unmatched" / "Saved" / "Logs"
STAGED_CSV = STAGE_ROOT / "Unmatched" / "Saved" / "Profiling" / "CSV"
# Raw bulk captures (CSV profiler, nvidia-smi pmon) stay outside git (Artifacts/ is ignored); the run dir
# keeps their summaries plus sha256 and path.
RAW_ROOT = PROJECT_DIR / "Artifacts" / "ART004Face" / "t11-raw"
STAGED_GUS = STAGE_ROOT / "Unmatched" / "Saved" / "Config" / "Windows" / "GameUserSettings.ini"
DEFAULT_GUS = PROJECT_DIR / "Config" / "DefaultGameUserSettings.ini"
ASSET_REGISTRY = PROJECT_DIR / "Saved" / "Cooked" / "Windows" / "Unmatched" / "Metadata" / "DevelopmentAssetRegistry.bin"
GAME_DEFS = PROJECT_DIR / "Intermediate" / "Build" / "Win64" / "x64" / "Unmatched" / "Development"
DEMO = REPO / "tools" / "s08" / "run-phase2-demo.ps1"
PACKAGE = REPO / "tools" / "s08" / "package-client.ps1"
# 5c-B2: the demo accounts (S08_DEMO_*) live in the .env of the checkout whose backend serves :3120.
# The main checkout's backend/.env has none, so UNMATCHED_BACKEND_ENV may point at that file (read only).
BACKEND_ENV = Path(os.environ.get("UNMATCHED_BACKEND_ENV") or (REPO / "backend" / ".env"))
# 2026-10-04 (docs/game-design/decisions/2026-10-04-real-boards-only.md): only boards made from real game maps count;
# the default review board is Marmoreal · original map (registry entry marmoreal-original). The former default, the
# Cobble 5x6 review board cmuhgs4b2001mwik4f2b2xtf8, is gone from the client data and the DB; its runs are history.
REVIEW_BOARD_ID = "c121b47f8d6eb28daccb76d05"  # Board row of Marmoreal · original map
# T3.2: every art board is registered in the client's own data file (the two original maps since 2026-10-04);
# run accepts exactly the Board row ids listed there (boards[].match.boardIds).
ART_BOARDS = PROJECT_DIR / "Config" / "ArtBoards" / "S08ArtBoardProfiles.json"
API = "http://localhost:3120/graphql"
MESH = {"face-neck-v2": "SK_Medusa_FaceNeck_v2Candidate", "head-tilt-v3": "SK_Medusa_HeadTilt_v3Candidate"}
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
SIDECAR_SCHEMA = "unmatched.evidence-frame/1"

# Band audit (T1.1 verify, 2026-09-28, checked pixel by pixel on the 5x and 1.6x host frames).
BAND_STATUS_INVALID = "не измерено (невалидно)"
FALLBACK_BAND_AUDIT = {
    "date": "2026-09-28",
    "by": "T1.1 verify (pixel check of the band placement) + T1.1 rework",
    "K2_02": {
        "status": BAND_STATUS_INVALID,
        "bandCovers": {"face-neck-v2": "шея и вырез хитона",
                       "head-tilt-v3": "шея и вырез хитона с тёмной V-полосой P1"},
        "reason": "полоса Head+2..+9 uu (и буквальная Head+2..+6 uu) в экранной проекции лежит ниже лица: сокет Head "
                  "стоит у основания шеи, кроп K2-01 центрирован на груди. Прирост у v3 при 5x даёт тёмная "
                  "V-полоса P1 по вырезу хитона, а не черты лица",
    },
    "K2_03": {
        "status": BAND_STATUS_INVALID,
        "bandCovers": {"face-neck-v2": "венец и змеи",
                       "head-tilt-v3": "лицо (глаза, нос, рот) и нижний край змей"},
        "reason": "полоса Head+10..+18 uu у v3 содержит лицо, у v2 — венец и змей; связные компоненты — фон "
                  "(крупнейшая, ~2970 px при 5x, — чёрная тень справа) и мелкие пятна контраста на змеях, волосах "
                  "и лице, а не сегменты венца; полоса у вариантов содержит разные части головы",
    },
    "consequence": "K2-02/K2-03 из T1.1 не подтверждают и не опровергают v3 >= v2; опорой для workingZoomProposal "
                   "(thresholds.json E1_k2_live) они служить не могут",
    "illustrations": "k2-crops/k2-bands-*-v2-left-v3-right.png",
}
DARK_LUMA = 25.0
DARK_DILATE = 2
OBSERVED_HEAD_ZONE_Z = (9.5, 17.0)
PROPOSED_THRESHOLD_REVISION = {
    "status": "предложено, не применено; владелец thresholds.json — T0, правка только новой записью revisions "
              "до прогонов, к которым она применяется (E3)",
    "K2_01": "центр кропа — экранная проекция Head+12 uu, сторона — 3 x проекция отрезка Head..Head+24 uu (лицо, "
             "венец и змеи целиком), не меньше 96 px",
    "K2_02_K2_03_masks": "маски лица и венца — репроекция ID-маски Blender по той же камере отдельно для каждого "
                         "варианта: наклон головы переставляет лицо и венец, поэтому общая для v2 и v3 полоса в "
                         "экранных координатах их не разделяет",
    "K2_02_K2_03_fallback": "если репроекции нет: полосы от проекции лица и венца (у v3 при 5x лицо ≈ Head+10..+18 uu "
                            "в экранной проекции), подобранные по кадру-оверлею отдельно для каждого варианта и зума и "
                            "зарегистрированные до прогона",
    "placementGate": "K2-02/K2-03 засчитываются, только если оверлей полос (k2-bands-*.png) просмотрен и полоса лежит "
                     "на лице/венце у обоих вариантов; иначе — «не измерено (невалидно)»",
    "K2_02_darkPixels": "энергию K2-02 считать и без окрестности тёмных пикселей (luma < 25, ±2 px): тёмный шов или "
                        "просвет у шеи иначе засчитывается как деталь лица",
}

# Threshold revision rev1-t23 (stage 3, T2.3) constants.
THRESHOLDS_JSON = REPO / "docs" / "art-pipeline" / "evidence" / "s3-baseline-2026-09-28" / "thresholds.json"
THRESHOLD_SET_REGISTERED = "registered"
THRESHOLD_SET_REV1 = "rev1-t23"
# S08FlowGameMode::SetupCameraForBoard / UpdateBoardCamera: horizontal FOV 35, rotation (-55, -90, 0)
UE_BOARD_HFOV_DEG = 35.0
UE_BOARD_ROT = (-55.0, -90.0, 0.0)
# Camera model tolerance: SHOT ctx cam is printed with %.0f (1 uu), SHOT head screen/top/bottom with %.1f,
# SHOT fighter screen with %.0f.
CAM_SHIFT_TOL_UU = 0.87      # |rounding of a 1-uu grid point| <= sqrt(3)/2
CAM_RESIDUAL_TOL_PX = 0.15
CAM_FIGHTER_TOL_PX = 0.6     # SHOT fighter screen is printed with %.0f
SOCKET_TOL_UU = 0.15
ID_CLASSES = (("features", (255, 0, 0)), ("throat", (255, 0, 255)), ("neck_back", (255, 255, 0)),
              ("crown", (0, 255, 0)), ("collar", (0, 255, 255)), ("quiver", (255, 255, 255)),
              ("bow", (0, 0, 255)), ("body", (0, 0, 0)))
CLASS_ID = {name: i + 1 for i, (name, _c) in enumerate(ID_CLASSES)}
GAP_ID = len(ID_CLASSES) + 1  # transparent, enclosed, inside the face x collar junction zone (see-through)
FIGURE_IDS = tuple(range(1, len(ID_CLASSES) + 1))
REV_PENDING = "ожидает проверки размещения (не засчитано)"
REV_MEASURED = "измерено по ревизии (ретроспективно; E3 — не гейт T1.1)"
REV_SMALL = "не измерено (маска меньше минимума)"
REV_PLACEMENT_FAILED = "не измерено (размещение маски не подтверждено проверкой)"


def registered_art_board(board_id: str) -> dict | None:
    doc = load_json(ART_BOARDS)
    for b in doc.get("boards", []):
        if board_id in (b.get("match", {}).get("boardIds") or []):
            return b
    return None


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def write_json(p: Path, doc) -> None:
    write_json_atomic(p, doc)


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def _dig(d, path):
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _zoom_tag(z) -> str:
    z = float(z)
    return f"{int(z)}x" if z.is_integer() else f"{z:g}".replace(".", "p")


def _vec(s: str) -> list[float]:
    return [float(x) for x in str(s).strip("()").split(",")]


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def load_threshold_set(name: str, path: Path | None = None) -> dict:
    """The registered entries, or the revisions[] record with this id (must carry "params")."""
    doc = load_json(Path(path or THRESHOLDS_JSON))
    if name == THRESHOLD_SET_REGISTERED:
        return {"id": name, "E1_k2_live": doc["E1_k2_live"], "perf": doc["perf"]}
    for rev in doc.get("revisions", []):
        if rev.get("id") == name:
            if not isinstance(rev.get("params"), dict):
                raise ValueError(f"revision {name!r} in {path or THRESHOLDS_JSON} has no machine-readable params")
            return rev
    raise KeyError(f"threshold set {name!r} is not in revisions[] of {path or THRESHOLDS_JSON}")


__all__ = [
    "load_json",
    "sha256_file",
    "write_json_atomic",
    "REPO",
    "UE_ROOT",
    "PROJECT_DIR",
    "UPROJECT",
    "BIN_EXE",
    "STAGE_ROOT",
    "STAGED_ROOT_EXE",
    "STAGED_INNER_EXE",
    "STAGED_LOGS",
    "STAGED_CSV",
    "RAW_ROOT",
    "STAGED_GUS",
    "DEFAULT_GUS",
    "ASSET_REGISTRY",
    "GAME_DEFS",
    "DEMO",
    "PACKAGE",
    "BACKEND_ENV",
    "REVIEW_BOARD_ID",
    "ART_BOARDS",
    "API",
    "MESH",
    "NO_WINDOW",
    "SIDECAR_SCHEMA",
    "BAND_STATUS_INVALID",
    "FALLBACK_BAND_AUDIT",
    "DARK_LUMA",
    "DARK_DILATE",
    "OBSERVED_HEAD_ZONE_Z",
    "PROPOSED_THRESHOLD_REVISION",
    "THRESHOLDS_JSON",
    "THRESHOLD_SET_REGISTERED",
    "THRESHOLD_SET_REV1",
    "UE_BOARD_HFOV_DEG",
    "UE_BOARD_ROT",
    "CAM_SHIFT_TOL_UU",
    "CAM_RESIDUAL_TOL_PX",
    "CAM_FIGHTER_TOL_PX",
    "SOCKET_TOL_UU",
    "ID_CLASSES",
    "CLASS_ID",
    "GAP_ID",
    "FIGURE_IDS",
    "REV_PENDING",
    "REV_MEASURED",
    "REV_SMALL",
    "REV_PLACEMENT_FAILED",
    "registered_art_board",
    "now_local",
    "write_json",
    "rel",
    "_dig",
    "_zoom_tag",
    "_vec",
    "_mean",
    "load_threshold_set",
]
