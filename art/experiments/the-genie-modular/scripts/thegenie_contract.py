"""Shared data contract for UE import, runtime registration and verification."""

from pathlib import Path
import json

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
REGISTRY = ROOT / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json"
UE = "/Game/Experiments/TheGenieModular"
UE_LEVEL = UE + "/L_TheGenieModularShowcase"
MESHES, ANIMS, MIS = UE + "/Meshes", UE + "/Animations", UE + "/Materials/Skins"
SPEC = json.loads((BASE / "contract/character_breakdown.json").read_text())
PALETTE = json.loads((BASE / "contract/lookdev_bible.json").read_text())
WORK = BASE / "work"
BLEND = json.loads((WORK / "blend_qa_audit.json").read_text())
RENDERS = {
    "01_turnaround_4views.png": [1920, 1080],
    "02_closeup_head_hands.png": [1920, 1920],
    "03_animations_strip.png": [2048, 620],
    "04_skins_strip.png": [1920, 1080],
    "05_combat_vfx_hittint_dissolve.png": [1920, 1080],
    "06_marmoreal_board_55deg.png": [1920, 1080],
}


SLOT_ORDER = WORK / "ue5_material_order.json"


def slot_ids(part, index):
    if part == "Body":
        return ["Head", "Body", "Body", "Eye", "InvisibleMask", "Eyelashes"]
    if part in ("Topknot", "CourtHair"):
        return ["Hair"]
    if part == "Beard":
        return ["Hair", "Brows"]
    name = next(m["mesh"] for m in SPEC["modules"] if m["id"] == part)
    authored = BLEND["meshes"][name]["slots"]
    if SLOT_ORDER.is_file():
        imported = json.loads(SLOT_ORDER.read_text()).get(name, [])
        if sorted(imported) == sorted(authored):
            return imported
    return authored


def block():
    if BLEND["status"] != "PASS" or BLEND["p0_count"] != 0:
        raise RuntimeError("Blender gate is closed")
    parts, props, skins = [], [], []
    for m in SPEC["modules"]:
        entry = {"id": m["id"], "meshPath": MESHES + "/" + m["mesh"]}
        if m["mode"] == "skinned":
            parts.append(entry)
        elif m["mode"] == "socket":
            props.append(dict(entry, socketName=m["socket"]))
    for i, skin in enumerate(SPEC["skins"]):
        materials = {}
        for m in SPEC["modules"]:
            pid = m["id"]
            prefix = (
                "Shared"
                if pid == "Pedestal" or (i == 0 and pid in ("Body", "Topknot", "CourtHair", "Beard"))
                else skin["id"]
            )
            materials[pid] = [
                f"{MIS}/MI_TheGenie_{v}_"
                + ("Shared" if v in ("Eye", "InvisibleMask", "Eyelashes") else prefix)
                for v in slot_ids(pid, i)
            ]
        skins.append(dict(skin, materials=materials))
    clips = {
        ("Walk" if k == "WalkCycle" else k): ANIMS + "/Anim_TheGenie_" + k
        for k in SPEC["animation_library"]["clips"]
    }
    top = BLEND["bounds_top_uu"]
    return dict(
        enabled=True,
        bodyMeshPath=MESHES + "/SK_TheGenie_Body",
        pedestalMeshPath=MESHES + "/SM_TheGenie_Pedestal",
        defaultSkin="classic",
        figureTopUU=top,
        boundsTopUU=top,
        lungeContactFrame=7,
        parts=parts,
        props=props,
        clips=clips,
        skins=skins,
    )


def refs(modular):
    paths = [modular[k] for k in ["bodyMeshPath", "pedestalMeshPath"]]
    paths.extend(p["meshPath"] for p in modular["parts"] + modular["props"])
    paths.extend(modular["clips"].values())
    paths.extend(path for skin in modular["skins"] for slots in skin["materials"].values() for path in slots)
    if not all(p.startswith(UE + "/") and ".." not in p for p in paths):
        raise RuntimeError("External character dependency")
    return sorted(set(paths))


BOARD = UE + "/Board"
GAME_MESHES = {m["id"]: BOARD + "/" + m["mesh"] + "_Board" for m in SPEC["modules"]}


def board_block():
    mod = block()
    mod["bodyMeshPath"] = GAME_MESHES["Body"]
    mod["pedestalMeshPath"] = GAME_MESHES["Pedestal"]
    for item in mod["parts"] + mod["props"]:
        item["meshPath"] = GAME_MESHES[item["id"]]
    return mod


def studio_packages():
    """Tie the video and static evidence to the same on-disk character."""
    import hashlib

    root = ROOT / "unreal/Unmatched/Content" / UE.removeprefix("/Game/")
    packages = sorted(
        p
        for p in root.rglob("*")
        if p.suffix in (".uasset", ".umap") and p.is_file() and p.parent != root / "Board"
    )
    level = root / (UE_LEVEL.rsplit("/", 1)[1] + ".umap")
    if [p for p in packages if p.suffix == ".umap"] != [level]:
        raise ValueError("Expected one local TheGenie showcase")
    summary = hashlib.sha256()
    total_bytes = 0
    for package in packages:
        if not package.resolve().is_relative_to(root.resolve()):
            raise ValueError(package)
        summary.update(package.relative_to(root).as_posix().encode("utf-8") + b"\0")
        total_bytes += package.stat().st_size
        entry = hashlib.sha256()
        with package.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1048576), b""):
                entry.update(chunk)
        summary.update(entry.digest())
    return dict(files=len(packages), bytes=total_bytes, sha256=summary.hexdigest())


def runtime_skin(mod, index, load):
    s = mod["skins"][index]
    return {
        "id": s["id"],
        "hidden_parts": s["hiddenParts"],
        "props": [
            (p["id"], p["meshPath"].split("/")[-1], p["socketName"])
            for p in mod["props"]
            if p["id"] not in s["hiddenProps"]
        ],
        "materials": {k: [load(p) for p in paths] for k, paths in s["materials"].items()},
    }


def board_packages():
    """Bind readback to the shipped assets including skin overrides, animations and rig."""
    import hashlib

    root = ROOT / "unreal/Unmatched/Content" / UE.removeprefix("/Game/")
    files = {}
    for item in sorted(root.rglob("*.uasset")):
        if item.parent == root / "Meshes" and item.stem not in (
            "SK_TheGenie_Body_Skeleton",
            "SK_TheGenie_Body_PhysicsAsset",
        ):
            continue
        files[item.relative_to(root).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    assert {p.split("/")[-1][:-7] for p in files if p.startswith("Board/")} == {
        p.split("/")[-1] for p in GAME_MESHES.values()
    }
    return files
