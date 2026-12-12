"""Read back the cold UE 5.9 packages with -NullRHI. Missing evidence is fatal."""

import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import traceback

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".agents/skills/character-model-polish/scripts"))
from ensemble import (
    ROOT,
    UE_ROOT,
    TEXTURES,
    MESHES,
    MATS,
    MIS,
    LEVEL,
    CLIPS,
    PARTS,
    SHOTS,
    SKINS,
    SPEC,
    instance,
    modular,
    dragon_wraps,
    triangle_budget,
)
from live import (
    WORK,
    GAME,
    REPO,
    ARENA,
    RENDERS,
    FBX,
    V,
    project,
    protect,
    actor,
    asset,
    require,
    state,
    digest,
)
from ue_materials import PBR, SKIN, PROFILE

AUDIT = WORK / "ue5_qa_audit.json"
CONTENT = GAME / "Content"
CPD = {"CPD_HitTint": 12, "CPD_Dissolve": 13, "CPD_DissolveStyle": 14}
MEL = u.MaterialEditingLibrary


def read(path):
    return json.loads(path.read_bytes())


def native_graph(master):
    """Verify serialized native scalar bindings, rather than inferring CPD from parameter names."""
    names = set(map(str, MEL.get_scalar_parameter_names(master)))
    extras = {"ForceInvisible", "HitTintWeight", "DissolveWeight", "AlphaMaskWeight", "EyeCorneaMode"}
    require(set(CPD).union(extras) <= names, "Incomplete material " + master.get_name())
    count = MEL.get_num_material_expressions(master)
    require(count >= 30, "Incomplete graph")
    temp = ROOT / "scratch" / (master.get_name() + ".t3d")
    temp.unlink(missing_ok=True)
    task = u.AssetExportTask()
    task.object, task.filename = master, str(temp)
    task.prompt = False
    task.automated = task.replace_identical = True
    try:
        require(u.Exporter.run_asset_export_task(task) and temp.exists(), "No T3D graph")
        data = temp.read_bytes()
        text = data.decode("utf16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf8")
    finally:
        temp.unlink(missing_ok=True)
    require(
        "Bruce Lee contact and ash" in text and "MaterialExpressionCustom" in text, "Missing combat output"
    )
    pins = {}
    for chunk in re.split(r"(?m)^\s*Begin Object\b", text):
        if "MaterialExpressionScalarParameter" not in chunk[:240]:
            continue
        node = chunk.partition("End Object")[0]
        name = re.search(r'ParameterName="(CPD_\w+)"', node)
        if name:
            require("bUseCustomPrimitiveData=True" in node, name.group(1) + " does not use native CPD")
            index = require(re.search(r"PrimitiveDataIndex=(\d+)", node), "Unbound CPD pin")
            pins[name.group(1)] = int(index.group(1))
    require(pins == CPD, f"Wrong CPD bindings {pins}")
    return {"expressions": count, "cpd_indices": pins, "verified_by_graph": True}


def verify_socket(body, smc):
    specs = read(FBX / "sockets_ue5.json")
    require(set(specs) == {"hand.R"} and body.num_sockets() == 1, "Unexpected sockets")

    def point(name):
        return smc.get_socket_location(u.Name(name))

    mid = (point("eye_l") + point("eye_r")) * 0.5 - point("head")
    lateral = point("eye_l") - point("eye_r")
    require(4 < lateral.length() < 8 and mid.length() > 1, "Facial axes")
    front = V(mid.x, mid.y, 0).normal()
    left = V(lateral.x, lateral.y, 0).normal()
    results = {}
    for key, info in specs.items():
        socket = require(body.find_socket(key), "Missing live socket " + key)
        parent = str(socket.get_editor_property("bone_name"))
        require(parent == info["parent_bone"] == "hand_r", "Socket parent")
        bx, by, bz = info["world_rest_pos_m"]
        expected = front * (-100 * by) + left * (100 * bx) + V(0, 0, 100 * bz)
        transform = smc.get_socket_transform(u.Name(key), u.RelativeTransformSpace.RTS_COMPONENT)
        error = (transform.translation - expected).length()
        require(error <= 0.05, f"{key} socket error {error} cm")
        results[key] = {"parent_bone": parent, "live_readback_error_cm": round(error, 4)}
    return results


def exercise(sk, plinth, config, mats):
    probes = []
    try:
        components = {}
        for key, mesh in sk.items():
            a = actor(u.SkeletalMeshActor, (0, 0, 0))
            probes.append(a)
            c = a.skeletal_mesh_component
            c.set_skeletal_mesh_asset(mesh)
            c.set_forced_lod(1)
            require(
                c.get_num_bones() == 69 and str(c.get_bone_name(0)) == "root",
                f"{key} bone count {c.get_num_bones()}",
            )
            components[key] = c
            if key != "Body":
                c.set_leader_pose_component(components["Body"], True)
        body = components["Body"]
        for side in ("l", "r"):
            for digit in ("thumb", "index", "middle", "ring", "pinky"):
                for i in range(1, 4):
                    require(body.get_bone_index(u.Name(f"{digit}_0{i}_{side}")) >= 0, "Missing finger joint")
        sock = verify_socket(sk["Body"], body)
        base = actor(u.StaticMeshActor, (0, 0, 0))
        probes.append(base)
        base.static_mesh_component.set_static_mesh(plinth)
        components["Pedestal"] = base.static_mesh_component
        result = {}
        wrapped = dragon_wraps(
            next(s for s in config["skins"] if s["id"] == "enter_the_dragon"),
            [
                str(m.get_editor_property("material_slot_name")).removeprefix("BL_")
                for m in sk["Body"].get_editor_property("materials")
            ],
        )
        for skin in [*config["skins"], wrapped]:
            key = skin["id"]
            parts = set(PARTS) - set(skin["hiddenParts"])
            expected_parts = set(SPEC["skins"][key]["parts"])
            if skin is wrapped:
                expected_parts.add("WristWraps")
            require(
                parts == expected_parts and not skin["hiddenProps"],
                "Module visibility " + key,
            )
            count = 0
            for name, c in components.items():
                visible = name in {"Body", "Pedestal"} or name in parts
                c.set_visibility(visible)
                require(c.is_visible() == visible, "Visibility readback " + name)
                assignments = skin["materials"][name]
                require(len(assignments) == c.get_num_materials(), key + " slot count " + name)
                for i, path in enumerate(assignments):
                    c.set_material(i, mats[path])
                    require(c.get_material(i) == mats[path], key + " unbound " + name)
                    count += 1
                for slot, value in [(12, 1.0), (13, 0.39), (14, 1.0), (12, 0.0), (13, 0.0), (14, 0.0)]:
                    c.set_custom_primitive_data_float(slot, value)
            result["dragon_wraps" if skin is wrapped else key] = {
                "visible_parts": sorted(parts),
                "slots_bound": count,
            }
        return {
            "bones": body.get_num_bones(),
            "sockets": sock,
            "optional_dragon_wraps": result.pop("dragon_wraps"),
            "skins_tested": result,
            "cpd_12_13_14_written": True,
        }
    finally:
        for a in reversed(probes):
            a.destroy_actor()


def verify_animation(seq, key, meta, rig, body):
    import motion_readback

    seconds = float(seq.get_play_length())
    require(seq.get_editor_property("skeleton") == rig, key + " skeleton")
    require(abs(seconds - meta["frames"] / 24) < 0.0005, f"{key} wrong length {seconds}")
    intervals = int(u.AnimationLibrary.get_num_frames(seq))
    require(intervals == meta["frames"] and abs(intervals / seconds - 24) < 0.001, f"{key} wrong sample rate")
    result = {"frames": intervals, "rate": round(intervals / seconds, 4), "duration": round(seconds, 6)}
    result["playback"] = motion_readback.verify(seq, body, key, meta)
    if key == "LungeAttack":
        events = [
            ev
            for ev in u.AnimationLibrary.get_animation_notify_events(seq)
            if "Contact" in str(ev.notify_name)
        ]
        require(len(events) == 1, "Expected one Contact event")
        ev = events[0]
        event_text = ev.export_text()
        require("S08ContactAnimNotify" in event_text, "Wrong notify class")
        if hasattr(u.AnimationLibrary, "get_animation_notify_event_trigger_time"):
            time = float(u.AnimationLibrary.get_animation_notify_event_trigger_time(ev))
        else:
            value = require(
                re.search(r"(?:LinkValue|TriggerTime)\s*=\s*([\d.]+)", event_text), "No notify time"
            )
            time = float(value.group(1))
        require(abs(time - 7 / 24) < 0.0001, f"Contact fired at {time}")
        result.update(
            contact_frame=round(time * 24), contact_s=round(time, 7), notify="US08ContactAnimNotify"
        )
    return result


def files(qa, creation, board):
    before = creation["protected_before"]
    require(
        before
        == creation["protected_after"]
        == board["protected_before"]
        == board["protected_after"]
        == protect(),
        "Map, project or shared tools changed",
    )
    baseline = ROOT / "scratch/protected.json"
    if baseline.exists():
        require(
            before == {x["path"]: x["sha256"].lower() for x in read(baseline)}, "Initial file hashes changed"
        )
    git = subprocess.run(
        ["git", "status", "--porcelain", "--", *before],
        cwd=REPO,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=True,
        capture_output=True,
    )
    require(not git.stdout.strip(), "Tracked changes to protected paths")
    require(
        board["arena"] == ARENA and not board["saved_s08_arena"] and board["board"] == "Marmoreal", "Board"
    )
    require(
        set(board["neighbors"]) == {"KingArthur", "Medusa"} and abs(board["pitch_deg"] - 55) < 0.001,
        "Board neighbors or angle",
    )
    require(
        abs(qa["scale"] - board["scale"]) < 1e-6
        and abs(qa["bounds_top_uu"] * board["scale"] - 87.999) < 1e-5,
        "Table scale",
    )
    require(
        creation["status"] == board["status"] == "OK"
        and board["import_sha256"] == digest(WORK / "ue5_import_audit.json")
        and creation["blend_sha256"] == digest(WORK / "blend_qa_audit.json"),
        "Stale audit",
    )
    poses = creation["native_bind_poses"]
    require(
        poses.keys() == {"SK_BruceLee_" + k for k in ("Body", *PARTS)} == qa["bind_pose"].keys()
        and all(
            pose.startswith(mesh) and qa["bind_pose"][mesh]["rigid_clusters"] == 69
            for mesh, pose in poses.items()
        ),
        "Rest pose or bone count changed on import",
    )
    plates = {}
    hashes = {**creation["plate_sha256"], **board["plate_sha256"]}
    for name, dims in SHOTS.items():
        path = RENDERS / name
        data = path.read_bytes()
        require(
            data.startswith(b"\x89PNG\r\n\x1a\n")
            and struct.unpack(">II", data[16:24]) == dims
            and len(data) > 30000
            and digest(path) == hashes[name],
            "Wrong plate " + name,
        )
        plates[name] = {"dimensions": dims, "bytes": len(data), "sha256": hashes[name]}
    return {
        "git_hygiene": {"protected_clean": True, "sha256": before},
        "native_bind_poses": poses,
        "renders": plates,
        "board": {
            "arena": ARENA,
            "pitch_deg": board["pitch_deg"],
            "scale": board["scale"],
            "neighbors": sorted(board["neighbors"]),
            "saved": board["saved_s08_arena"],
        },
    }


def verify(out):
    project()
    qa = state()
    creation = read(WORK / "ue5_import_audit.json")
    table = read(WORK / "marmoreal_board_audit.json")
    out.update(files(qa, creation, table))
    for key, slots in creation["slots"].items():
        require(sorted(qa["meshes"][key]["slots"]) == sorted(slots), "Slot layout " + key)
        qa["meshes"][key]["slots"] = slots
    fighters = read(GAME / "Config/Heroes/S08HeroesV2.json")["fighters"]
    (row,) = [f for f in fighters if f["key"] == "BruceLee"]
    require(
        row["hitType"] == "CLAW"
        and row["artHubAssetId"] == SPEC["asset_id"]
        and row["ownerHeroSlug"] == "bruce-lee"
        and row["budgetUU"] == 87.999
        and [row["budgetMinUU"], row["budgetMaxUU"]] == SPEC["budgetRangeUU"]
        and row["isHero"]
        and row["lungeContactFrame"] == 7
        and row["idleSeconds"] == 2.5,
        "Fighter identity",
    )
    from match_manifest import MANIFEST, published_board, studio_inventory

    block = read(WORK / "modular.json")
    active = published_board() if MANIFEST.exists() else block
    require(row["modular"] == active and block == modular(qa), "Stale registry or external material")
    require(
        not block["props"]
        and block["defaultSkin"] == "classic"
        and not any(s["hiddenProps"] for s in block["skins"]),
        "Unexpected prop",
    )
    out["registry"] = {
        "key": row["key"],
        "bounds_top_uu": block["boundsTopUU"],
        "budgetUU": row["budgetUU"],
        "modular_sha256": digest(WORK / "modular.json"),
    }
    expected = {}
    for name, record in qa["meshes"].items():
        expected[MESHES + "/" + record["name"]] = u.SkeletalMesh if name in ["Body", *PARTS] else u.StaticMesh
    for path in block["clips"].values():
        expected[path] = u.AnimSequence
    for name in creation["instances"]:
        expected[MIS + "/" + name] = u.MaterialInstanceConstant
    for name in qa["texture_sha256"]:
        expected[TEXTURES + "/" + name] = u.Texture2D
    for name in (PBR, SKIN):
        expected[MATS + "/" + name] = u.Material
    expected[MATS + "/" + PROFILE] = u.SubsurfaceProfile
    expected[MESHES + "/SK_BruceLee_Body_Skeleton"] = u.Skeleton
    expected[MESHES + "/SK_BruceLee_Body_PhysicsAsset"] = u.PhysicsAsset
    expected[MATS + "/M_Studio_Backdrop"] = u.Material
    expected[MATS + "/M_BruceLee_TableContact"] = u.Material
    for studio_piece in ("Wall", "Floor"):
        expected[MATS + "/MI_BruceLee_Studio" + studio_piece] = u.MaterialInstanceConstant
    require(all(p.startswith(UE_ROOT + "/") and ".." not in p for p in expected), "Non-local content")
    missing = [p for p in expected if not (CONTENT / (p.removeprefix("/Game/") + ".uasset")).is_file()]
    if not (CONTENT / (LEVEL.removeprefix("/Game/") + ".umap")).is_file():
        missing.append(LEVEL)
    out.update(missing=len(missing), missing_paths=missing, verified_packages=len(expected) + 1)
    require(not missing, "Missing files " + str(missing))
    root = CONTENT / UE_ROOT.removeprefix("/Game/")
    packages = studio_inventory(root)
    inventory = {
        "/Game/" + f.relative_to(CONTENT).with_suffix("").as_posix()
        for f in packages
        if f.suffix == ".uasset"
    }
    require(
        inventory == set(expected), "Stale or unexpected packages " + str(sorted(inventory ^ set(expected)))
    )
    require(len(packages) == len(expected) + 1, "Unexpected extra files in BruceLeeModular")
    out["package_sha256"] = {f.relative_to(root).as_posix(): digest(f) for f in packages}
    # Packages are rebuilt at stable paths. Query the saved LOD0 tags after a rescan.
    # A newly loaded skeletal mesh can still be compiling and return an older tag.
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([UE_ROOT], force_rescan=True)
    entries = registry.get_assets_by_path(u.Name(MESHES), recursive=False, include_only_on_disk_assets=True)
    saved = {str(ad.asset_name): ad for ad in entries}
    counts = {}
    for record in qa["meshes"].values():
        label = record["name"]
        tag = require(saved[label].get_tag_value("Triangles"), "Missing LOD0 triangle count " + label)
        counts[label] = int(tag)
        require(counts[label] == record["tris"], f"LOD0 geometry changed during import {label}")
    out["lod0_triangles"] = counts
    out["triangle_budget"] = triangle_budget({label: {"tris": n} for label, n in counts.items()})
    require(out["triangle_budget"] == qa["triangle_budget"], "Wrong visible triangle totals")
    loaded = {p: asset(p, cls) for p, cls in expected.items()}
    require(all(obj.get_path_name().split(".")[0] == p for p, obj in loaded.items()), "Unexpected redirector")
    options = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True, include_hard_package_references=True
    )
    dependencies = {
        str(d)
        for path in [*expected, LEVEL]
        for d in registry.get_dependencies(u.Name(path), options) or []
        if str(d).startswith("/Game/")
    }
    require(
        dependencies and dependencies <= set(expected) | {LEVEL},
        "Unexpected package dependencies " + str(dependencies - set(expected) - {LEVEL}),
    )
    out["content_dependencies"] = {"inside_hero_root": len(dependencies), "external_game_packages": []}
    models = {name: loaded[MESHES + "/" + rec["name"]] for name, rec in qa["meshes"].items()}
    sk = {name: mesh for name, mesh in models.items() if isinstance(mesh, u.SkeletalMesh)}
    rig = sk["Body"].get_editor_property("skeleton")
    require(rig and rig.get_path_name().startswith(MESHES + "/") and len(sk) == 9, "Local skin rig")
    out["skeleton"] = rig.get_path_name()
    lod = {}
    for name, mesh in models.items():
        if name in sk:
            require(mesh.get_editor_property("skeleton") == rig, "Different rig " + name)
        editor = u.get_editor_subsystem(
            u.SkeletalMeshEditorSubsystem if name in sk else u.StaticMeshEditorSubsystem
        )
        lod[name] = editor.get_lod_count(mesh)
        require(lod[name] == 1, "Missing LOD0 lock " + name)
        slots = mesh.get_editor_property("materials" if name in sk else "static_materials")
        live_slots = [str(s.get_editor_property("material_slot_name")).removeprefix("BL_") for s in slots]
        require(live_slots == creation["slots"][name], "Incorrect slot order " + name)
        for slot in slots:
            material = slot.get_editor_property("material_interface")
            require(
                material is not None and material.get_path_name().split(".")[0] in loaded,
                "Fallback on " + name,
            )
    out["lod_counts"] = lod
    box = models["Pedestal"].get_bounding_box()
    out["pedestal_z_cm"] = [round(box.min.z, 3), round(box.max.z, 3)]
    require(abs(box.min.z) < 0.01 and abs(box.max.z - 21) < 0.01, "Deck height")
    out["clips"] = {
        k: verify_animation(
            loaded[block["clips"]["Walk" if k == "WalkCycle" else k]], k, qa["clips"][k], rig, sk["Body"]
        )
        for k in CLIPS
    }

    masters = {k: loaded[MATS + "/" + k] for k in (PBR, SKIN)}
    profile = loaded[MATS + "/" + PROFILE]
    require(profile.get_editor_property("settings").get_editor_property("enable_burley"), "Burley disabled")
    require(masters[SKIN].get_editor_property("subsurface_profile") == profile, "Unbound skin profile")
    require(
        masters[SKIN].get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE,
        "Wrong skin model",
    )
    out["burley_profile"] = profile.get_path_name()
    out["masters"] = {k: native_graph(m) for k, m in masters.items()}
    mats = {
        p: o
        for p, o in loaded.items()
        if p.startswith(MIS + "/") and isinstance(o, u.MaterialInstanceConstant)
    }
    for path, obj in mats.items():
        dermal = path in [instance(k) for k in ("Body", "BodyScar", "Head")]
        require(obj.get_editor_property("parent") == masters[SKIN if dermal else PBR], "Wrong parent " + path)
        for param in ["BaseColorTex", "NormalTex", "AOTex", "RoughTex", "DetailNormal"]:
            texture = MEL.get_material_instance_texture_parameter_value(obj, param)
            require(
                texture and texture.get_path_name().split(".")[0] in loaded, "Missing " + path + " " + param
            )
    # Scalp and brow cards share the strand atlas. The original eyelash
    # fans have separate UVs. Verify the actual sampler bindings on disk.
    fibres = {}
    for key in ("Hair", "Brows", "UpperLash", "Undercoat", "Lashes"):
        family = "Lashes" if key == "Lashes" else "Hair"
        samplers = {}
        for param, suffix in {
            "BaseColorTex": "BC",
            "AOTex": "AO",
            "NormalTex": "Normal_DX",
            "DetailNormal": "Normal_DX",
            "RoughTex": "Roughness",
            "AlphaMaskTex": "Opacity",
        }.items():
            name = "T_BruceLee_" + family + "_" + suffix
            source = MEL.get_material_instance_texture_parameter_value(mats[instance(key)], param)
            require(source == loaded[TEXTURES + "/" + name], "Fibre map " + key + " " + param)
            samplers[param] = name
        fibres[key] = samplers
    out["fibre_samplers"] = fibres
    for key, param, expected_value in [
        ("Eye", "ShadowLift", 0.0),
        ("Eye", "EyeCorneaMode", 1.0),
        ("InvisibleMask", "ForceInvisible", 1.0),
        ("Hair", "AlphaMaskWeight", 1.0),
        ("Brows", "AlphaMaskWeight", 1.0),
        ("UpperLash", "AlphaMaskWeight", 1.0),
        ("StoneDeck", "DissolveWeight", 0.0),
        ("StoneEdge", "DissolveWeight", 0.0),
        ("SlateInset", "DissolveWeight", 0.0),
    ]:
        value = MEL.get_material_instance_scalar_parameter_value(mats[instance(key)], param)
        require(abs(value - expected_value) < 1e-5, "Instance mismatch " + key + " " + param)
    out["instances_checked"] = len(mats)
    textures = {}
    for name in qa["texture_sha256"]:
        path = TEXTURES + "/" + name
        tex = loaded[path]
        require(
            tex.get_editor_property("never_stream")
            and not tex.get_editor_property("virtual_texture_streaming"),
            "Streaming " + path,
        )
        if name.startswith(
            ("T_BruceLee_Head_", "T_BruceLee_Body_", "T_BruceLee_BodyScar_", "T_BruceLee_Hair_")
        ):
            for dim in ("address_x", "address_y"):
                require(tex.get_editor_property(dim) == u.TextureAddress.TA_CLAMP, "Repeat " + name)
        source = ROOT / "textures" / (name + ".png")
        require(digest(source) == qa["texture_sha256"][name], "Stale source " + name)
        width, height = struct.unpack(">II", source.read_bytes()[16:24])
        textures[name] = [width, height]
    for label in ("Head_BC", "Body_BC", "BodyScar_BC"):
        require(textures["T_BruceLee_" + label] == [4096, 4096], "Dermal resolution " + label)
    require(len(textures) >= 40, "Texture count")
    out["textures"] = {
        "verified": len(textures),
        "never_stream": len(textures),
        "head_body_clamp": True,
        "dermal_color_resolution": [4096, 4096],
    }
    out["runtime"] = exercise(sk, models["Pedestal"], block, mats)
    require(out["runtime"]["sockets"]["hand.R"]["live_readback_error_cm"] == 0, "Measurable socket error")
    require(set(out["runtime"]["skins_tested"]) == set(SKINS), "Missing outfit")
    require(protect() == out["git_hygiene"]["sha256"], "Protected file changed during verification")


def run():
    report = {
        "hero": "BruceLee",
        "engine": u.SystemLibrary.get_engine_version(),
        "status": "FAIL",
        "p0": 1,
        "blockers": [],
    }
    try:
        verify(report)
        report.update(status="PASS", p0=0)
    except Exception as error:
        report["blockers"].append(str(error))
        u.log_error(traceback.format_exc())
        raise
    finally:
        AUDIT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
        u.log(f"[BruceLee] {report['status']} {report['p0']} P0")


if __name__ == "__main__":
    run()
