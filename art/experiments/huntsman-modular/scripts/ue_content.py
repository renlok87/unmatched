"""Isolated editor import and manifest for the Huntsman skeleton, poses and wardrobe."""

import hashlib
import json
import re

import unreal as u
import modular_common_ue5 as mcu
from lookdev import BASE, DATA
from ue_materials import build_huntsman_pbr_master, build_skins

ROOT = "/Game/Experiments/HuntsmanModular"
SK = ROOT + "/Meshes"
AN = ROOT + "/Animations"
MT = ROOT + "/Materials"
TX = ROOT + "/Textures"
LEVEL = ROOT + "/L_HuntsmanModularShowcase"
FBX = BASE / "export/fbx"
FILE = BASE / "contract/ue_manifest.json"
EAL = u.EditorAssetLibrary
SOCKET = "Socket_HandR_Axe"
CLIPS = list(DATA["animation_library"]["clips"])
MODULES = {entry["id"]: entry["mesh"] for entry in DATA["modules"]}
TAG = "HUNTSMAN_UE"


def checked(path):
    asset = u.load_asset(path)
    if asset is None:
        raise RuntimeError(f"Missing UE content {path}")
    return asset


def package(asset):
    path = asset.get_path_name().split(".")[0]
    if not path.startswith(ROOT + "/"):
        raise RuntimeError(f"Illegal asset dependency: {path}")
    return path


def imported_textures():
    textures = {}
    stamp = BASE / "scratch/ue_texture_cache.json"
    known = json.loads(stamp.read_text()) if stamp.exists() else {}
    for path in sorted((BASE / "textures").glob("T_Huntsman_*.png")):
        key = path.stem.removeprefix("T_Huntsman_")
        if key.endswith("_RGBA") or key == "Eyelashes_BC":
            continue
        kind = (
            "BC"
            if key.endswith("_BC") or key == "White"
            else "NORMAL_DX"
            if key.endswith(("Normal_DX", "FlatNormal"))
            else "MASK"
        )
        pkg = TX + "/" + path.stem
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if known.get(key) == digest and EAL.does_asset_exist(pkg):
            asset = checked(pkg)
        else:
            asset = mcu.import_texture(path, TX, path.stem, kind)
        if key.startswith(("Head_", "Body_", "Strand_", "Eye_", "Eyelashes_")):
            for prop in ("address_x", "address_y"):
                asset.set_editor_property(prop, u.TextureAddress.TA_CLAMP)
            mcu.save_asset(asset)
        if not asset.get_editor_property("never_stream"):
            raise RuntimeError(key + " streaming")
        known[key] = digest
        textures[key] = asset
    stamp.write_text(json.dumps(known, indent=2))
    mcu.log(TAG, f"Imported {len(textures)} textures")
    return textures


def slot_order(ob, expected, *, trim_unreferenced=False):
    name = ob.get_name()
    prop = "materials" if isinstance(ob, u.SkeletalMesh) else "static_materials"
    slots = list(ob.get_editor_property(prop))
    keys = []
    for s in slots:
        label = str(s.get_editor_property("material_slot_name"))
        key = re.sub(r"[_\.]\d{3}$", "", label.split("MAT_Huntsman_")[-1])
        keys.append(key)
    # Interchange keeps removed slots on a reimport. Only trim a verified,
    # unreferenced suffix. Never reorder a material index used by a live section.
    if trim_unreferenced and isinstance(ob, u.SkeletalMesh) and len(keys) > len(expected):
        sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        used = {sub.get_lod_material_slot(ob, 0, i) for i in range(sub.get_num_sections(ob, 0))}
        if used == set(range(len(expected))) and set(keys[: len(expected)]) == set(expected):
            mcu.log(TAG, f"{name}: dropping unreferenced suffix {keys[len(expected) :]}")
            ob.set_editor_property(prop, slots[: len(expected)])
            mcu.save_asset(ob)
            if len(ob.get_editor_property(prop)) != len(expected):
                raise RuntimeError(name + " stale slot survived")
            keys = keys[: len(expected)]
        else:
            raise RuntimeError(f"{name} slot mismatch {keys} vs {expected}, used {used}")
    mcu.log(TAG, f"{name}: {keys}")
    if len(set(keys)) != len(keys) or set(keys) != set(expected):
        raise RuntimeError(f"{name} invalid material slots {keys}, expected {expected}")
    return keys


def meshes():
    stamp = BASE / "scratch/ue_mesh_cache.json"
    known = json.loads(stamp.read_text()) if stamp.exists() else {}

    def asset(name, out, kind, skel=None):
        path = FBX / (name + ".fbx")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if known.get(name) == digest and EAL.does_asset_exist(out + "/" + name):
            return checked(out + "/" + name)
        obj = mcu.import_fbx(path, out, name, kind, skeleton=skel, create_phys=name == "SK_Huntsman_Body")
        known[name] = digest
        return obj

    skels, static, clips = {}, {}, {}
    skeleton = None
    for part, name in MODULES.items():
        if name.startswith("SK_"):
            obj = asset(name, SK, "skeletal", skeleton)
            if mcu.ensure_lod0_lock(obj) != 1:
                raise RuntimeError(f"Multiple LODs for {name}")
            if part == "Body":
                skeleton = obj.get_editor_property("skeleton")
            if obj.get_editor_property("skeleton") != skeleton:
                raise RuntimeError(f"Wrong skeleton for {part}")
            skels[part] = obj
        else:
            obj = asset(name, SK, "static")
            sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
            if sub.get_lod_count(obj) > 1:
                sub.remove_lods(obj)
            if sub.get_lod_count(obj) != 1:
                raise RuntimeError(name)
            static[name] = obj
            mcu.save_asset(obj)
    for key in CLIPS:
        clips[key] = asset("Anim_Huntsman_" + key, AN, "anim", skeleton)
    stamp.write_text(json.dumps(known, indent=2))
    return skels, static, clips


def import_assets():
    blend = json.loads((BASE / "work/blend_qa_audit.json").read_text())
    if blend["status"] != "PASS" or blend["p0"] != 0:
        raise RuntimeError("Blender audit required")
    for directory in [ROOT, SK, AN, MT, TX, MT + "/Skins"]:
        if not EAL.does_directory_exist(directory):
            EAL.make_directory(directory)
    textures = imported_textures()
    sk, sm, an = meshes()
    slots = {}
    for key, name in MODULES.items():
        target = sk[key] if key in sk else sm[name]
        slots[key] = slot_order(target, blend["meshes"][name]["materials"], trim_unreferenced=True)
    yaw, sockets = mcu.install_real_skeletal_mesh_sockets(
        sk["Body"], sm, FBX / "sockets_ue5.json", compass_prop_name=MODULES["Axe"], compass_expect="wide_x"
    )
    if sockets[SOCKET]["readback_error_cm"] > 0.0001:
        raise RuntimeError(sockets)
    from ue_grip import check_axes

    spec = json.loads((FBX / "sockets_ue5.json").read_text())
    sockets[SOCKET].update(check_axes(sk["Body"], sm[MODULES["Axe"]], spec[SOCKET], write=True))
    mcu.save_asset(sk["Body"])
    contact = mcu.attach_s08_contact_notify(an["LungeAttack"], frame=7, fps=24.0)
    if not contact:
        raise RuntimeError("US08ContactAnimNotify unavailable")
    pbr, skin = build_huntsman_pbr_master(MT, textures)
    skins = build_skins(pbr, skin, textures, slots)
    for key, name in MODULES.items():
        ob = sk[key] if key in sk else sm[name]
        mcu.bind_base_mesh_materials(ob, skins["classic"]["materials"][key])
    manifest = dict(
        assetId=DATA["asset_id"],
        key=DATA["hero_key"],
        ueRoot=ROOT,
        level=LEVEL,
        meshes={k: package(sk[k] if k in sk else sm[v]) for k, v in MODULES.items()},
        skeleton=package(sk["Body"].get_editor_property("skeleton")),
        clips={k: package(x) for k, x in an.items()},
        sockets=sockets,
        contact=contact,
        slots=slots,
        forward_yaw=yaw,
        materials={
            k: {p: [package(m) for m in mats] for p, mats in cfg["materials"].items()} for k, cfg in skins.items()
        },
        masters=[package(pbr), package(skin)],
        profile=MT + "/SSP_Huntsman_Skin",
        textures={k: package(v) for k, v in textures.items()},
        figureTopUU=blend["bounds_top_uu"],
    )
    FILE.write_text(json.dumps(manifest, indent=2), encoding="utf8")
    return sk, sm, an, skins, manifest


def load_assets(*, board=False):
    doc = json.loads(FILE.read_text(encoding="utf8"))
    if board:
        from importlib import import_module

        doc = import_module("06_sync_s08_heroes_v2").board_contract(doc)
    sk = {k: checked(p) for k, p in doc["meshes"].items() if MODULES[k].startswith("SK_")}
    sm = {MODULES[k]: checked(p) for k, p in doc["meshes"].items() if MODULES[k].startswith("SM_")}
    clips = {k: checked(v) for k, v in doc["clips"].items()}
    skins = {
        k: dict(
            materials={name: [checked(p) for p in paths] for name, paths in slots.items()},
            hidden_parts=DATA["skins"][k]["hiddenParts"],
            props=[("Axe", MODULES["Axe"], SOCKET)],
        )
        for k, slots in doc["materials"].items()
    }
    return sk, sm, clips, skins, doc
