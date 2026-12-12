"""Read-only integrity check tying the supplied sources, technical audits and blind reviews together."""

from decimal import Decimal
import hashlib
from importlib import import_module
import json
from pathlib import Path
from struct import Struct

from ensemble import CLIPS, ROOT, SHOTS, SKINS, SPEC, UE_ROOT, fitting, triangle_budget

sync = import_module("06_sync_s08_heroes_v2")
WORK = ROOT / "work"
REPO = ROOT.parents[2]
CRITERIA = {
    "face_likeness_hair": 25,
    "body_skin_plinth": 20,
    "gear_fabrics_hands": 15,
    "animation_silhouette": 15,
    "modular_skins": 10,
    "vfx_board": 15,
}
THRESHOLD = Decimal("8.80")
CONCEPTS = ["sheet-bruce-lee.png", "bruce-lee-front.png", "bruce-lee-side.png", "bruce-lee-back.png"]


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def package_digest(qa):
    inventory = json.dumps(qa["package_sha256"], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(inventory.encode("utf8")).hexdigest()


def require(condition, name):
    if not condition:
        raise ValueError(name)


def check_files(parent: Path, files):
    for name, sha in files.items():
        path = (parent / name).resolve()
        require(path.is_relative_to(parent.resolve()) and path.is_file(), name)
        require(digest(path) == sha, f"File differs from approved version: {name}")


def check_joint_samples(key, clip):
    """Check the actual joint tracks used by the game-side comparison."""
    path = WORK / "cache" / (key + ".joints")
    names = clip["joint_order"]
    data = path.read_bytes()
    pose = Struct("<" + "fff" * len(names))
    require(len(data) == pose.size * clip["shoe_samples"], key + " playback grid")
    if key in ("Idle", "WalkCycle"):
        start = pose.unpack_from(data)
        end = pose.unpack_from(data, len(data) - pose.size)
        require(max(abs(a - b) for a, b in zip(start, end)) < 0.001, key + " loop seam")
    if key == "LungeAttack":
        # The exported file uses UE centimetres with forward on X.
        x = 3 * names.index("hand_r")
        hand = [sample[x] for sample in pose.iter_unpack(data)]
        require(hand.index(max(hand)) == 4 * 7 and max(hand) > hand[0], "Source contact")


def sources():
    check_files(REPO, SPEC["reference_sha256"])
    base = ROOT / "contract/metahuman_export"
    export = read(base / "metahuman_export_report.json")
    require(export["project"] == "TempBruceLeeMH.uproject" and export["engine"].startswith("5.9."), "Source")
    require(export["applied_constraints"] == SPEC["anatomy"]["metahuman_constraints"], "Constraints")
    for field in ("exported_fbx", "native_lookdev_textures"):
        for item in export[field].values():
            check_files(base, {f["file"]: f["sha256"] for f in item["files"]})
    blender, ue = (read(WORK / f"{app}_qa_audit.json") for app in ("blend", "ue5"))
    for report in (blender, ue):
        require(report["hero"] == SPEC["hero_key"] and report["status"] == "PASS" and report["p0"] == 0, "QA")
    budget = triangle_budget(blender["meshes"])
    require(
        ue["triangle_budget"] == budget
        and ue["lod0_triangles"] == {name: rec["tris"] for name, rec in blender["meshes"].items()},
        "Unreal LOD0 triangle counts",
    )
    require(
        blender["triangle_budget"] == budget and blender["triangles_by_skin"] == budget["triangles_by_skin"],
        "LOD0 triangle counts",
    )
    require(set(blender["clips"]) == set(ue["clips"]) == set(CLIPS), "Clip list")
    require(not blender["collision_frames"] and all(not d["blockers"] for d in (blender, ue)), "Open defects")
    require(blender["skeleton"] == "ARM_Hero_Master" and blender["bones"] == 69, "Hero armature")
    require(blender["groom"] == read(WORK / "groom.json"), "Hair changed after fitting")
    require(
        set(ue["fibre_samplers"]) == {"Hair", "Brows", "UpperLash", "Undercoat", "Lashes"}
        and all(
            len(record) == 6
            and record["AOTex"] == "T_BruceLee_" + ("Lashes" if k == "Lashes" else "Hair") + "_AO"
            for k, record in ue["fibre_samplers"].items()
        ),
        "Hair and lash map bindings",
    )
    require(len(blender["bakes"]) == 6 and len(set(blender["bakes"])) == 6, "Map sources")
    cloth = blender["cloth"]
    require(
        cloth["solver"] == "Blender CLOTH + COLLISION"
        and cloth["pins"] == 44
        and cloth["frames"] == [1, 38]
        and cloth["max_displacement_mm"] > 2.0,
        "Sash simulation",
    )
    for panel in ("Tracksuit", "KungFuPants", "MandarinShirt", "Sash", "WristWraps_l", "WristWraps_r"):
        state = blender["clearance"][panel]
        require(
            state["frame"] == 15
            and state["lbs"]
            and not state["post_clamp_smoothing"]
            and state["min_idle_body_clearance_mm"] > 0
            and len(state["corrections"]) >= 8
            and not state["corrections"][-1],
            "Cloth clearance " + panel,
        )
        if panel in ("Tracksuit", "KungFuPants", "MandarinShirt"):
            require(state["intersections_at_bake"] == 0, "Crossed bake surface " + panel)
        if panel in ("Tracksuit", "MandarinShirt"):
            zones = state["torso_clearance_mm"]
            require(zones["chest"] >= 7.0 and zones["back"] >= 11.5, "Torso clearance " + panel)
        if panel.startswith("WristWraps_"):
            require(state["min_idle_body_clearance_mm"] > 2.4, "Inside of wrap " + panel)
    expected = {name for name in blender["fbx_sha256"] if name.startswith("SK_BruceLee_")}
    native = ue["native_bind_poses"]
    require(
        len(expected) == 9
        and expected == native.keys() == blender["bind_pose"].keys()
        and all(
            native[mesh].startswith(mesh) and blender["bind_pose"][mesh]["rigid_clusters"] == 69
            for mesh in expected
        ),
        "Skeletal bind poses",
    )
    fab = read(WORK / "fab_sources.json")
    motion = read(WORK / "animation_metrics.json")
    require(set(fab) == set(motion["clips"]) == set(CLIPS) and motion["fps"] == 24, "Retarget")
    require(
        {item["archive"] for item in fab.values()} == set(SPEC["animation_library"]["archives"]),
        "Fab archives",
    )
    check_files(WORK / "fab", {item["source"]: item["fbx_sha256"] for item in fab.values()})
    for key, spec in SPEC["animation_library"]["clips"].items():
        c = blender["clips"][key]
        check_files(WORK / "cache", {key + ".joints": c["joint_sha256"]})
        require(len(c["joint_order"]) == len(set(c["joint_order"])) == 69, key + " joint names")
        require(fab[key]["source"] == motion["clips"][key]["source"] == spec["source"], key + " source")
        require(c["checked_samples"] == c["bvh_samples"] == spec["frames"] + 1, key + " coverage")
        require(c["max_planted_shoe_slide_mm"] <= 0.25, key + " foot sliding")
        require(
            c["shoe_samples"] == spec["frames"] * 4 + 1
            and c["minimum_support_vertices"] >= 2
            and motion["clips"][key]["quarter_frame_ball_error_mm"] < 0.025,
            key + " sole support between keys",
        )
        require(c["interpolated_bvh_samples"] == 3 * spec["frames"], key + " quarter-frame BVH coverage")
        check_joint_samples(key, c)
        require(ue["clips"][key]["frames"] == spec["frames"] and ue["clips"][key]["rate"] == 24, key)
        streams = ue["clips"][key]["playback"]
        require(
            set(streams) == {"raw", "compressed"}
            and all(
                values["poses"] == c["shoe_samples"]
                and values["joint_samples"] == 69 * c["shoe_samples"]
                and values["max_key_error_mm"] <= 0.5
                and values["max_joint_error_mm"] <= 1.0
                and values["max_root_mm"] <= 0.01
                and values["max_anchor_shift_mm"] <= 0.25
                and (key != "LungeAttack" or values["furthest_hand_frame"] == 7)
                for values in streams.values()
            ),
            key + " runtime contacts",
        )
    require(ue["clips"]["LungeAttack"]["contact_frame"] == 7, "Contact")
    require(ue["git_hygiene"]["protected_clean"] and not ue["board"]["saved"], "Protected files")
    check_files(REPO, ue["git_hygiene"]["sha256"])
    root = REPO / "unreal/Unmatched/Content" / UE_ROOT.removeprefix("/Game/")
    from match_manifest import studio_inventory

    packages = ue["package_sha256"]
    require(
        ue["verified_packages"] == len(packages)
        and set(packages) == {f.relative_to(root).as_posix() for f in studio_inventory(root)},
        "Unreal package inventory",
    )
    check_files(root, packages)
    check_files(ROOT / "export/fbx", {name + ".fbx": sha for name, sha in blender["fbx_sha256"].items()})
    check_files(ROOT / "textures", {name + ".png": sha for name, sha in blender["texture_sha256"].items()})
    block = sync.verified_block()
    (row,) = (r for r in read(sync.REGISTRY)["fighters"] if r.get("key") == SPEC["hero_key"])
    require(
        row["modular"] == block and ue["registry"]["modular_sha256"] == digest(WORK / "modular.json"),
        "Registry",
    )
    require(set(ue["runtime"]["skins_tested"]) == set(SKINS), "Runtime skins")
    preview = fitting(blender)
    wrapped = set(preview["skins"]["dragon_wraps"]["visible_parts"])
    require(
        wrapped
        == set(ue["runtime"]["optional_dragon_wraps"]["visible_parts"])
        == set(SPEC["skins"]["enter_the_dragon"]["parts"]) | {"WristWraps"},
        "Wrap option",
    )
    for name in SKINS:
        require(
            sorted(preview["skins"][name]["visible_parts"])
            == sorted(ue["runtime"]["skins_tested"][name]["visible_parts"]),
            name + " module mismatch between Blender and Unreal",
        )
    require(
        set(ue["renders"]) == set(SHOTS) == {f.name for f in (ROOT / "renders").glob("*.png")}, "Six plates"
    )
    shots = {name: item["sha256"] for name, item in ue["renders"].items()}
    check_files(ROOT / "renders", shots)
    return shots


def check_review(review):
    scores = review["scores"]
    require(set(scores) == set(CRITERIA), "Rubric")
    total = Decimal(0)
    for key, weight in CRITERIA.items():
        value = Decimal(str(scores[key]))
        require(0 <= value <= 10, key)
        total += value * weight / 100
    require(total == Decimal(str(review["weighted_score"])), "Weighted score arithmetic")
    require(review["p0"] == 0 and total >= THRESHOLD and review["verdict"] == "SHIP", "Blind review gate")
    return total


def check_crops(audit, shots):
    from PIL import Image
    from inspect_plates import CROPS

    folder = ROOT / "scratch/inspection"
    manifest = read(folder / "manifest.json")
    boxes = {name: list(bounds) for name, (_, bounds) in CROPS.items()}
    require(audit["crop_scale"] == 2 and audit["inspected_crops"] == boxes, "Inspection areas")
    require(set(manifest) == set(boxes) and len(boxes) == 17, "Macro inventory")
    for index, file in enumerate(SHOTS, 1):
        with Image.open(ROOT / "renders" / file) as source:
            for name, (view, box) in CROPS.items():
                if view != index:
                    continue
                rec = manifest[name]
                require(
                    rec["source"] == file
                    and rec["source_sha256"] == shots[file]
                    and rec["scale"] == 2
                    and rec["box"] == list(box),
                    "Stale crop " + name,
                )
                sample = source.crop(box)
                expected = sample.resize((2 * sample.width, 2 * sample.height), Image.Resampling.LANCZOS)
                with Image.open(folder / (name + ".png")) as actual:
                    require(
                        expected.size == actual.size
                        and expected.mode == actual.mode
                        and expected.tobytes() == actual.tobytes(),
                        "Inspector pixels " + name,
                    )


def main():
    shots = sources()
    audit = read(WORK / "blind_qa.json")
    require(audit["assetId"] == SPEC["asset_id"] and audit["hero"] == SPEC["hero_key"], "Review subject")
    require(audit["blend_audit_sha256"] == digest(WORK / "blend_qa_audit.json"), "Rebuilt Blender model")
    require(audit["modular_sha256"] == digest(WORK / "modular.json"), "Changed modular configuration")
    require(audit["render_sha256"] == shots and audit["weights_percent"] == CRITERIA, "Review inputs")
    require(set(audit["concept_sha256"]) == set(CONCEPTS), "Concept inputs")
    check_files(REPO / "art/imagegen/concept-bruce-lee-codex", audit["concept_sha256"])
    reviews = audit["reviews"]
    require(len(reviews) == 2 and len({r["context"] for r in reviews}) == 2, "Independent reviews")
    check_crops(audit, shots)
    require({r["effort"] for r in reviews} == {"high", "xhigh"}, "Review efforts")
    for review in reviews:
        require(review["model"] == "gpt-6.3-astra" and review["context"] and review["evidence"], "Profile")
        print(review["model"], review["effort"], check_review(review), review["verdict"])
    require(audit["verdict"] == "SHIP" and audit["p0"] == 0, "Final decision")
    tracker = read(REPO / "docs/art-pipeline/modular-next-level.json")
    (row,) = (r for r in tracker["models"] if r.get("fighterKey") == SPEC["hero_key"])
    require(
        row["reviewStatus"] == "approved" and row["ueRoot"] == UE_ROOT and row["assetId"] == SPEC["asset_id"],
        "Tracker",
    )
    require((WORK / "bench_runtime.json").is_file(), "Missing game capture results")
    bench = read(WORK / "bench_runtime.json")
    qa = read(WORK / "ue5_qa_audit.json")
    require(
        bench["modular_sha256"] == audit["modular_sha256"]
        and bench["package_digest"] == package_digest(qa)
        and bench["fixture"] == "S08BenchMarmoreal-BruceLee.json"
        and bench["fixture_sha256"] == digest(REPO / "unreal/Unmatched/Config/Bench" / bench["fixture"])
        and bench["status"] == "PASS"
        and set(bench["skins"]) == set(SKINS),
        "Stale client bench",
    )
    folder = (ROOT / bench["capture_folder"]).resolve()
    require(folder.is_dir() and folder.is_relative_to((ROOT / "scratch/bench").resolve()), "Bench folder")
    shots_seen = set()
    for name, run in bench["skins"].items():
        require(
            set(run["poses"]) == set(CLIPS)
            and run["skin"] == name
            and run["props"] == 0
            and abs(run["scale"] - qa["board"]["scale"]) < 0.0001
            and run["parts"] == 8,
            "Game actor",
        )
        for clip, shot in run["poses"].items():
            x, y, w, h = shot["actor_rect_px"]
            require(
                x >= 0 and y >= 0 and w > 10 and h > 10 and x + w <= 1920 and y + h <= 1080,
                "Clipped game view " + name + " " + clip,
            )
            require(shot["sha256"] not in shots_seen, "Repeated game view " + name + " " + clip)
            shots_seen.add(shot["sha256"])
            require(
                abs(shot["time"] - shot["frame"] / 24) < 0.001
                and abs(shot["duration"] - qa["clips"][clip]["duration"]) < 0.001
                and abs(shot["root_delta_uu"]) < 0.01
                and (clip != "LungeAttack" or shot["frame"] == 7),
                "Game pose " + name + " " + clip,
            )
        checks = {shot["screenshot"]: shot["sha256"] for shot in run["poses"].values()}
        checks["bench.trace.log"] = run["trace_sha256"]
        check_files(folder / name, checks)
    print("S08 bench verified across all three skin selections")
    print("BruceLee delivery verified")


if __name__ == "__main__":
    main()
