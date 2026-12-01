"""Shared Unreal Engine MCP helpers: paths, plans, UM masters, FBX import, and bounds matching."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .constants import (
    AXIS_MAPS,
    AXIS_NAMES,
    CANDIDATE,
    EXIT_USAGE,
    PipelineError,
    SKELETAL_ADOPT,
    SKELETAL_KINDS,
    STATIC,
    TOOL_DIR,
    UE_ALLOWED_ROOT,
    UE_CANDIDATE_LOGIC_VERSION,
    UE_DELETE_RANK,
    UE_IMPORT_LOGIC_VERSION,
    UE_MATERIAL_ROUTES,
    UE_NORMAL_IMPORT_METHOD,
    UE_PY_IMPORT_FBX,
    UE_SKELETAL_ADOPT_LOGIC_VERSION,
    UE_STATIC_LOGIC_VERSION,
)
from .context import Context
from .io_utils import load_json, repo_root, sha256_file
from .spec import load_build_profile, run_profile
from .stages_blender import fbx_rel, stage_output_sha


def ue_safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def ue_package(ref) -> str:
    """'/Game/A/B.B', "StaticMesh'/Game/A/B.B'", {'refPath': ...} -> '/Game/A/B'."""
    if isinstance(ref, dict):
        ref = ref.get("refPath", "")
    ref = str(ref).strip()
    quoted = re.search(r"'(/[^']+)'", ref)
    if quoted:
        ref = quoted.group(1)
    return ref.split(":")[0].split(".")[0]


def ue_object_path(package: str) -> str:
    return "%s.%s" % (package, package.rsplit("/", 1)[-1])


def ue_obj(package: str) -> dict:
    return {"refPath": ue_object_path(package)}


def ue_bone_name(bone: str) -> str:
    """Blender bone name -> UE bone name: the FBX import turns '.' into '_' (foot.R -> foot_R; measured live on the
    Harpy candidate 2026-09-28: add_socket on "foot.R" failed with 'Bone "foot.R" not found')."""
    return bone.replace(".", "_")


def default_ue_folder(manifest: dict) -> str:
    parts = manifest["asset_id"].split("-")
    short = parts[1].title() if len(parts) >= 3 else ue_safe(manifest["asset_id"])
    return "%s%s/%s" % (UE_ALLOWED_ROOT, ue_safe(short), ue_safe(manifest["run_id"]))


def ue_listing(ue, folder: str) -> list:
    found = ue.call("asset", "find_assets", {"folder_path": folder, "name": "", "recursive": True}) or []
    return sorted(ue_package(a) for a in found)


def target_skeleton_of(u: dict, folder: str):
    """ue.target_skeleton of a skeletal-adopt profile (0.8.0): the canonical skeleton of the hero, e.g.
    /Game/PipelineCandidates/<Hero>/Rig/SK_<Hero>_Skeleton. It must lie under UE_ALLOWED_ROOT and OUTSIDE the run
    folder (the run deletes and re-creates everything in its folder; a shared skeleton must survive a reimport)."""
    path = u.get("target_skeleton")
    if not path:
        return None
    path = ue_package(path)
    if not (path + "/").startswith(UE_ALLOWED_ROOT) or ".." in path:
        raise PipelineError("ue.target_skeleton must be inside %s: %s" % (UE_ALLOWED_ROOT, path), EXIT_USAGE)
    if (path + "/").startswith(folder.rstrip("/") + "/"):
        raise PipelineError("ue.target_skeleton must lie outside the run folder %s (the run deletes its folder "
                            "content on reimport): %s" % (folder, path), EXIT_USAGE)
    return path


def ue_plan(ctx: Context) -> dict:
    m = ctx.manifest
    cfg = m["config"].get("ue")
    if not cfg:
        raise PipelineError("UE stage is not configured; run `ue-import` once with --ue-folder", EXIT_USAGE)
    folder = cfg["folder"].rstrip("/")
    if not (folder + "/").startswith(UE_ALLOWED_ROOT) or ".." in folder:
        raise PipelineError("UE folder must be inside %s (never /Game/ART004 or /Game/ArtPreview): %s"
                            % (UE_ALLOWED_ROOT, folder), EXIT_USAGE)
    if run_profile(m) == STATIC:
        profile, _ = load_build_profile(ctx)
        u = profile["ue"]
        names = {"static": "%s/Meshes/%s" % (folder, u["static_asset"]),
                 "material": "%s/Materials/%s" % (folder, u["material"]),
                 "instance": "%s/Materials/%s" % (folder, u["instance"])}
        for key, tex in u["textures"].items():
            names["texture:" + key] = "%s/Textures/%s" % (folder, tex["asset"])
        return {"folder": folder, "name": u["static_asset"], "kind": STATIC, "primary": names["static"],
                "names": names, "profile": profile}
    if run_profile(m) in SKELETAL_KINDS:
        profile, _ = load_build_profile(ctx)
        u = profile["ue"]
        names = {"skeletal": "%s/Meshes/%s" % (folder, u["skeletal_asset"]),
                 "skeleton": "%s/Meshes/%s_Skeleton" % (folder, u["skeletal_asset"]),
                 "base": "%s/Meshes/%s" % (folder, u["base_asset"])}
        target_skeleton = target_skeleton_of(u, folder)
        if target_skeleton:
            # 0.8.0: the mesh goes onto an existing canonical skeleton outside the run folder; the run never creates,
            # owns or deletes a Skeleton asset
            del names["skeleton"]
        if material_route(u) == "um-master":
            # 0.6.0 (W4-B): one MI per asset for the figure (parent M_UM_Figure) and one for the base (parent
            # M_UM_BaseMarker), team MIs as their children; no own Material in the run folder
            names["figure_instance"] = "%s/Materials/%s" % (folder, u["figure_instance"])
            names["base_instance"] = "%s/Materials/%s" % (folder, u["base_instance"])
            for team in u["teams"]:
                for part in ("figure", "base"):
                    names["team:%s:%s" % (part, team)] = "%s/Materials/%s" % (
                        folder, u["team_instances"][part].format(team=team))
            for extra in u.get("extra_instances") or []:
                # LD-merlin-ue: further MIs under the figure/base MI (neutral = no dye, debug views of M_UM_Figure_v2)
                names["extra:" + extra["asset"]] = "%s/Materials/%s" % (folder, extra["asset"])
        else:
            names["material"] = "%s/Materials/%s" % (folder, u["material"])
            if u.get("base_material_mode", "atlas-instance") == "vertex-mask":
                names["base_material"] = "%s/Materials/%s" % (folder, u["base_material"])
            for name in u["instances"]:
                names["instance:" + name] = "%s/Materials/%s" % (folder, name)
        if run_profile(m) == SKELETAL_ADOPT:
            # every texture of the adopted candidate is pinned by adopt (candidate.textures)
            atlas_files = {k: {"file": v} for k, v in profile["candidate"]["textures"].items()}
            atlas_files.update({k: {"file": v["path"]} for k, v in
                                (profile["candidate"].get("library_inputs") or {}).items()})
        else:
            atlas_path = ctx.run_path("reports/atlas-report.json")
            atlas_files = load_json(atlas_path)["files"] if atlas_path.is_file() else {}
        for key, tex in u["textures"].items():
            if tex.get("optional") and tex["file_key"] not in atlas_files:
                continue  # optional input the atlas stage did not produce (e.g. no team_color.mask)
            names["texture:" + key] = "%s/Textures/%s" % (folder, tex["asset"])
        return {"folder": folder, "name": u["skeletal_asset"], "kind": "skeletal", "primary": names["skeletal"],
                "names": names, "profile": profile, "target_skeleton": target_skeleton}
    export_report = load_json(ctx.run_path("reports/export-report.json"))
    kind = "skeletal" if export_report["roundtrip_reimport"]["armatures"] else "static"
    name = cfg.get("asset_name") or "%s_%s" % ("SK" if kind == "skeletal" else "SM",
                                               ue_safe(m["config"]["export_basename"]))
    return {"folder": folder, "name": name, "kind": kind, "primary": "%s/%s" % (folder, name),
            "export_report": export_report}


def fp_ue_import(ctx: Context) -> dict:
    m = ctx.manifest
    if run_profile(m) == STATIC:
        _, ppath = load_build_profile(ctx)
        return {"logic": UE_STATIC_LOGIC_VERSION, "backend": ctx.backend, "ue": m["config"].get("ue"),
                "profile_sha256": sha256_file(ppath),
                "adopt_report": stage_output_sha(m, "adopt", "reports/adopt-report.json")}
    if run_profile(m) == SKELETAL_ADOPT:
        _, ppath = load_build_profile(ctx)
        return {"logic": UE_SKELETAL_ADOPT_LOGIC_VERSION, "candidate_logic": UE_CANDIDATE_LOGIC_VERSION,
                "backend": ctx.backend, "ue": m["config"].get("ue"), "profile_sha256": sha256_file(ppath),
                "adopt_report": stage_output_sha(m, "adopt", "reports/adopt-report.json")}
    if run_profile(m) == CANDIDATE:
        profile, ppath = load_build_profile(ctx)
        outs = {}
        for stage in ("atlas", "build"):
            outs.update({k: v["sha256"] for k, v in ((m["stages"].get(stage) or {}).get("outputs") or {}).items()
                         if not k.startswith("work/")})
        return {"logic": UE_CANDIDATE_LOGIC_VERSION, "backend": ctx.backend, "ue": m["config"].get("ue"),
                "profile_sha256": sha256_file(ppath), "inputs": dict(sorted(outs.items()))}
    return {"logic": UE_IMPORT_LOGIC_VERSION, "backend": ctx.backend, "ue": m["config"].get("ue"),
            "fbx": stage_output_sha(m, "export", fbx_rel(m)),
            "export_report": stage_output_sha(m, "export", "reports/export-report.json")}


def probe_ue_import(ctx: Context, rec: dict) -> bool:
    """A completed UE stage is only up to date if the editor still has exactly our assets."""
    ue = ctx.unreal()
    plan = ue_plan(ctx)
    owned = sorted(rec.get("ue_owned_assets") or [])
    listing = ue_listing(ue, plan["folder"])
    intact = bool(ue.call("asset", "exists", {"path": plan["primary"]})) and listing == owned
    if not intact:
        ctx.journal("ue_probe_mismatch", expected=owned, found=listing)
    return intact


def within(measured, expected, tolerance) -> bool:
    return expected is not None and measured is not None and abs(measured - expected) <= abs(expected) * tolerance


def material_route(u: dict) -> str:
    route = u.get("material_route", "own-material")
    if route not in UE_MATERIAL_ROUTES:
        raise PipelineError("ue.material_route must be one of %s" % (UE_MATERIAL_ROUTES,), EXIT_USAGE)
    return route


def um_masters():
    """tools/tripo-pipeline/um_masters.py (spec, graphs, FromSRGBColor); imported on use."""
    if str(TOOL_DIR) not in sys.path:
        sys.path.insert(0, str(TOOL_DIR))
    import um_masters as module
    return module


def team_linear(value) -> list:
    """Profile team colour ('#RRGGBB' sRGB or {"linear": [...]}) -> linear RGBA (FLinearColor::FromSRGBColor)."""
    try:
        return um_masters().colour_value(value)
    except ValueError as exc:
        raise PipelineError(str(exc), EXIT_USAGE)


def um_master_instances(ue, u, names, textures, tex_path, team_mode, base_mode, track) -> dict:
    """Route um-master: MI of the figure (parent M_UM_Figure: BC/N/ORM + TeamMask per team_color_mode + scalar
    knobs), MI of the base (parent M_UM_BaseMarker: atlas textures or flat colour, band/pip parameters) and one team MI
    per team under each (TeamColor = FromSRGBColor(hex)). Nothing is built in the run folder but these MIs."""
    um = um_masters()
    spec, _ = um.load_spec(repo_root(TOOL_DIR))
    masters = u.get("masters") or {}
    fig_master = masters.get("figure") or um.master_path(spec, "figure")
    base_master = masters.get("base") or um.master_path(spec, "base_marker")
    for m in (fig_master, base_master):
        if not ue.call("asset", "exists", {"path": m}):
            raise PipelineError("master %s is missing: build it first (python tools/tripo-pipeline/um_masters.py "
                                "--backend mcp build --report ...)" % m)
    plan = {"figure_master": fig_master, "base_master": base_master, "instances": {}}

    def create(key, parent_pkg):
        pkg = names[key]
        track(ue.call("instance", "create", {"folder_path": pkg.rsplit("/", 1)[0], "asset_name": pkg.rsplit("/", 1)[1],
                                             "parent": ue_obj(parent_pkg)}))
        plan["instances"][key] = {"asset": pkg, "parent": parent_pkg, "textures": {}, "scalars": {}, "vectors": {},
                                  "switches": {}}
        return ue_obj(pkg)

    def set_tex(key, name, tex_pkg):
        ue.call("instance", "set_texture_parameter", {"instance": ue_obj(names[key]), "name": name,
                                                      "value": {"refPath": ue_object_path(tex_pkg)}})
        plan["instances"][key]["textures"][name] = tex_pkg

    def set_scalar(key, name, value):
        ue.call("instance", "set_scalar_parameter", {"instance": ue_obj(names[key]), "name": name, "value": float(value)})
        plan["instances"][key]["scalars"][name] = float(value)

    def set_vector(key, name, lin):
        ue.call("instance", "set_vector_parameter", {"instance": ue_obj(names[key]), "name": name,
                                                     "value": dict(zip("rgba", lin))})
        plan["instances"][key]["vectors"][name] = [round(v, 6) for v in lin]

    tex_pkg = {k: names["texture:" + k] for k in textures}
    # figure
    create("figure_instance", fig_master)
    for key, pname in (("BC", "BaseColorTexture"), ("N", "NormalTexture"), ("ORM", "ORMTexture")):
        set_tex("figure_instance", pname, tex_pkg[key])
    mask_tex = {"multiply": um.texture_path(spec, "TeamMask"), "none": um.texture_path(spec, "TeamMaskNone")}.get(team_mode)
    if team_mode == "mask":
        if "TeamMask" not in textures:
            raise PipelineError("ue.team_color_mode mask needs the TeamMask texture (team_color.mask of the atlas stage "
                                "and ue.textures.TeamMask)")
        mask_tex = tex_pkg["TeamMask"]
    set_tex("figure_instance", "TeamMaskTexture", mask_tex)
    for name, value in sorted((u.get("figure_parameters") or {}).items()):
        set_scalar("figure_instance", name, value)
    # LD-merlin-ue (M_UM_Figure_v2): extra texture parameters of the figure MI (MatIDTexture, MatLUT, EdgeMaskTexture ->
    # profile texture keys) and static switches (UseUV1Metres)
    for pname, key in sorted((u.get("figure_textures") or {}).items()):
        set_tex("figure_instance", pname, tex_pkg[key])
    for name, value in sorted((u.get("figure_static_switches") or {}).items()):
        ue.call("instance", "set_static_switch_parameter", {"instance": ue_obj(names["figure_instance"]), "name": name,
                                                            "value": bool(value)})
        plan["instances"]["figure_instance"]["switches"][name] = bool(value)
    # base
    bcfg = u.get("base_marker") or {}
    create("base_instance", base_master)
    if bcfg.get("textures", base_mode != "vertex-mask"):
        # look-dev C (Harpy): a base with its own texture set names the profile texture keys per parameter
        # (ue.base_marker.texture_keys); default = the figure atlas (BC / N / ORM)
        keys = bcfg.get("texture_keys") or {"BaseColorTexture": "BC", "NormalTexture": "N", "ORMTexture": "ORM"}
        for pname, key in sorted(keys.items()):
            set_tex("base_instance", pname, tex_pkg[key])
    for name, value in sorted((bcfg.get("parameters") or {}).items()):
        set_scalar("base_instance", name, value)
    for name, value in sorted((bcfg.get("vectors") or {}).items()):
        set_vector("base_instance", name, team_linear(value))
    # teams
    for team, colour in sorted(u["teams"].items()):
        lin = team_linear(colour)
        for part, parent_key in (("figure", "figure_instance"), ("base", "base_instance")):
            key = "team:%s:%s" % (part, team)
            create(key, names[parent_key])
            set_vector(key, "TeamColor", lin)
            plan["instances"][key]["team_hex"] = colour if isinstance(colour, str) else None
    for extra in u.get("extra_instances") or []:
        key = "extra:" + extra["asset"]
        create(key, names[extra.get("parent", "figure_instance")])
        for pname, tkey in sorted((extra.get("textures") or {}).items()):
            set_tex(key, pname, tex_pkg[tkey])
        for name, value in sorted((extra.get("scalars") or {}).items()):
            set_scalar(key, name, value)
        for name, value in sorted((extra.get("vectors") or {}).items()):
            set_vector(key, name, team_linear(value))
    return plan


def um_master_checks(ue, u, names, um_plan, getp, check, measured) -> None:
    """Checks of the um-master route: masters current (parameters of the spec present, Opaque, one-sided, no WPO),
    each MI's parent, texture, scalar and vector values read back from the editor."""
    um = um_masters()
    spec, _ = um.load_spec(repo_root(TOOL_DIR))
    masters = {}
    for role, pkg in (("figure", um_plan["figure_master"]), ("base_marker", um_plan["base_master"])):
        params = ue.call("instance", "list_parameters", {"material": ue_obj(pkg)}) or []
        have = sorted(p.get("name") for p in params if isinstance(p, dict))
        want = sorted(um.expected_parameters(spec, role))
        props = getp(ue_obj(pkg), ["BlendMode", "TwoSided", "ShadingModel"])
        wpo = (ue.call("material", "get_property_input", {"material": ue_obj(pkg),
                                                          "material_property": "MP_WorldPositionOffset"}) or {})
        wpo_ref = wpo.get("expression")
        wpo_ref = wpo_ref.get("refPath") if isinstance(wpo_ref, dict) else wpo_ref
        masters[role] = {"asset": pkg, "missing_parameters": [p for p in want if p not in have],
                         "properties": props, "wpo": None if wpo_ref in (None, "", "None") else wpo_ref,
                         "graph_signature_planned": um.graph_signature(spec, role)}
        masters[role]["ok"] = (not masters[role]["missing_parameters"] and props.get("BlendMode") == "BLEND_Opaque"
                               and props.get("TwoSided") is False and masters[role]["wpo"] is None)
    measured["um_masters"] = masters
    check("um_masters_current", all(m["ok"] for m in masters.values()), masters,
          note="parameters of art/um-materials/um-masters.json present, Opaque, one-sided, no World Position Offset "
               "(graph node by node: um_masters.py verify)")
    inst = {}
    for key, want in sorted(um_plan["instances"].items()):
        ref = ue_obj(want["asset"])
        parent = getp(ref, ["Parent"]).get("Parent")
        parent = parent.get("refPath") if isinstance(parent, dict) else parent
        got = {"parent": ue_package(parent or ""), "textures": {}, "scalars": {}, "vectors": {}, "switches": {}}
        for name in want["textures"]:
            got["textures"][name] = ue_package(ue.call("instance", "get_texture_parameter",
                                                       {"instance": ref, "name": name}) or "")
        for name in want["scalars"]:
            got["scalars"][name] = round(float(ue.call("instance", "get_scalar_parameter",
                                                       {"instance": ref, "name": name}) or 0.0), 5)
        for name in want["vectors"]:
            v = ue.call("instance", "get_vector_parameter", {"instance": ref, "name": name}) or {}
            got["vectors"][name] = [round(float(v.get(k, -1)), 6) for k in "rgba"]
        for name in want.get("switches") or {}:
            got["switches"][name] = bool(ue.call("instance", "get_static_switch_parameter",
                                                 {"instance": ref, "name": name}))
        ok = (got["parent"] == want["parent"]
              and all(got["textures"][n] == ue_package(t) for n, t in want["textures"].items())
              and all(abs(got["scalars"][n] - v) < 1e-4 for n, v in want["scalars"].items())
              and all(max(abs(a - b) for a, b in zip(got["vectors"][n], v)) < 1e-4 for n, v in want["vectors"].items())
              and all(got["switches"][n] == v for n, v in (want.get("switches") or {}).items()))
        inst[key] = {"planned": want, "read_back": got, "ok": ok}
    measured["um_instances"] = inst
    check("um_instances_parent_textures_values", all(i["ok"] for i in inst.values()),
          {k: {"ok": v["ok"], "parent": v["read_back"]["parent"]} for k, v in inst.items()},
          note="figure MI -> %s, base MI -> %s, team MIs -> their asset MI; TeamColor = FLinearColor::FromSRGBColor of "
               "the profile hex (AD-OPEN-39 rule), +-1e-4" % (um_plan["figure_master"], um_plan["base_master"]))


def ue_import_fbx(ue, staging: Path, key: str, args: dict) -> dict:
    """Run UE_PY_IMPORT_FBX in the live editor for one mesh (see its docstring); raises on an editor-side error."""
    script = staging / "ue_import_fbx.py"
    if not script.exists():
        script.write_text(UE_PY_IMPORT_FBX, encoding="utf-8", newline="\n")
    args_path, out_path = staging / ("ue_import_%s.args.json" % key), staging / ("ue_import_%s.out.json" % key)
    args_path.write_text(json.dumps(dict(args, out=out_path.as_posix()), indent=1), encoding="utf-8")
    res = ue.editor_python(script, args_path, out_path)
    ue.calls.append({"editor_python": script.name, "args": args, "result": res})
    if res.get("error"):
        raise PipelineError("%s import failed in the editor: %s" % (key, res["error"]))
    return res


def ue_editor_measure(ue, staging: Path, key: str, source: str, args: dict) -> dict:
    """Run a read-only editor-Python measurement (e.g. UE_PY_MEASURE_SKELETAL); the result dict carries "error" on an
    editor-side failure instead of raising (a measurement never blocks the import itself)."""
    script = staging / ("ue_measure_%s.py" % key)
    script.write_text(source, encoding="utf-8", newline="\n")
    args_path, out_path = staging / ("ue_measure_%s.args.json" % key), staging / ("ue_measure_%s.out.json" % key)
    args_path.write_text(json.dumps(dict(args, out=out_path.as_posix()), indent=1), encoding="utf-8")
    try:
        res = ue.editor_python(script, args_path, out_path)
    except PipelineError as exc:
        res = {"error": str(exc)}
    ue.calls.append({"editor_python": script.name, "args": args, "result": res})
    return res


def import_contract_checks(ue, imports, sk, base, getp, check, measured, vertex_mask_base=False) -> None:
    """Engine gate memo §1 item 5 (W4-B): legacy FbxFactory, the normal import method and Nanite off, read back."""
    contract = {}
    for key, mesh, kind in (("skeletal", sk, "skeletal"), ("base", base, "static")):
        res = imports.get(key) or {}
        aid = getp(mesh, ["AssetImportData"]).get("AssetImportData")
        aid = aid if isinstance(aid, dict) else {"refPath": aid}
        read = getp(aid, ["NormalImportMethod", "VertexColorImportOption"]) if aid.get("refPath") else {}
        if kind == "static":
            nanite = ue.call("static", "is_nanite_enabled", {"mesh": mesh})
        else:
            ns = getp(mesh, ["NaniteSettings"]).get("NaniteSettings")
            nanite = (ns or {}).get("bEnabled") if isinstance(ns, dict) else ns
        contract[key] = {"factory": res.get("factory"), "asset_import_data_class": res.get("asset_import_data_class"),
                         "asset_import_data": aid.get("refPath"),
                         "normal_import_method": read.get("NormalImportMethod"),
                         "vertex_color_import_option": read.get("VertexColorImportOption"),
                         "nanite_enabled": nanite}
    measured["import_contract"] = contract
    want_method = {"FBXNIM_IMPORT_NORMALS": "FBXNIM_ImportNormals"}.get(UE_NORMAL_IMPORT_METHOD, UE_NORMAL_IMPORT_METHOD)
    check("import_legacy_fbx_factory", all(c["factory"] == "FbxFactory" and str(c["asset_import_data_class"] or "")
                                           .startswith("Fbx") for c in contract.values()), contract,
          {"factory": "FbxFactory", "asset_import_data_class": "Fbx*ImportData"},
          "explicit task.factory = FbxFactory: AssetTools does not route to Interchange (memo, importer topic)")
    check("normal_import_method", all(c["normal_import_method"] == want_method for c in contract.values()),
          {k: c["normal_import_method"] for k, c in contract.items()}, want_method,
          "UM_FBX_v1 FBX carry normals, no tangents (use_tspace off): ImportNormals + MikkTSpace tangents in UE")
    check("nanite_disabled", all(c["nanite_enabled"] in (False, None) for c in contract.values()) and
          contract["base"]["nanite_enabled"] is False, {k: c["nanite_enabled"] for k, c in contract.items()}, False,
          "nanite == false (engine gate: Nanite not enabled, D-07); skeletal read from NaniteSettings.bEnabled")
    if vertex_mask_base:
        vc = contract["base"]["vertex_color_import_option"]
        check("base_vertex_colors_imported_for_mask", vc == "VCIO_Replace" or vc == "Replace", vc, "Replace",
              "the vertex-mask base material reads the base's vertex colours (AssetImportData of the base)")


def ue_delete_owned(ue, assets, folder=None, keep=()) -> list:
    """Delete this run's previous assets, referencers first (UE 5.8 MCP `delete` force-deletes and
    nulls references, so the order only avoids transient dangling references).

    0.8.0: with `folder`, only assets inside that folder are deleted, and never an asset in `keep` (the canonical
    target skeleton of a skeletal-adopt profile), even if an older manifest listed it as owned."""
    ranked = []
    if folder is not None:
        root = folder.rstrip("/") + "/"
        assets = [a for a in assets if a.startswith(root)]
    keep = set(keep)
    assets = [a for a in assets if a not in keep]
    for asset in assets:
        try:
            cls = str(ue.call("asset", "get_asset_class", {"asset_path": asset})).rsplit(".", 1)[-1]
        except PipelineError:
            cls = "?"
        ranked.append((UE_DELETE_RANK.get(cls, 1), asset))
    deleted = []
    for _rank, asset in sorted(ranked):
        if not ue.call("asset", "delete", {"path": asset}):
            raise PipelineError("UE refused to delete our previous asset %s" % asset)
        deleted.append(asset)
    return deleted


def candidate_socket_plan(profile: dict, build: dict) -> list:
    """Sockets for UE: [{"name", "bone", "ue_bone", "location_uu", "source"}]. `bone` is the profile (Blender) name,
    `ue_bone` the UE name the socket is attached to. Location = profile sockets[].location_uu when given, else the
    build report's UE bone-space prediction (sockets[].location_uu_for_ue: the Blender bone-local target with y
    negated, the UE FBX import mirrors Y)."""
    from_build = {s["name"]: s for s in build.get("sockets") or []}
    plan = []
    for sock in profile["sockets"]:
        loc = sock.get("location_uu")
        if isinstance(loc, list):
            plan.append({"name": sock["name"], "bone": sock["bone"], "ue_bone": ue_bone_name(sock["bone"]),
                         "location_uu": list(loc), "source": "profile"})
            continue
        predicted = from_build.get(sock["name"])
        if not predicted or not isinstance(predicted.get("location_uu_for_ue"), list):
            raise PipelineError("socket %s has no location_uu in the profile and the build report predicts none "
                                "(rebuild with tool >= 0.5.0)" % sock["name"])
        plan.append({"name": sock["name"], "bone": sock["bone"], "ue_bone": ue_bone_name(sock["bone"]),
                     "location_uu": list(predicted["location_uu_for_ue"]),
                     "source": "build prediction", "target_ue_component_uu": predicted.get("target_ue_component_uu"),
                     "offset_blender_bone_local_uu": predicted.get("offset_blender_bone_local_uu")})
    return plan


def ue_minmax(bounds: dict):
    if not bounds:
        return None, None
    if "boxExtent" in bounds:
        o, e = bounds["origin"], bounds["boxExtent"]
        return [o[k] - e[k] for k in "xyz"], [o[k] + e[k] for k in "xyz"]
    return [bounds["min"][k] for k in "xyz"], [bounds["max"][k] for k in "xyz"]


def map_xy(mat, x, y):
    return (mat[0][0] * x + mat[0][1] * y, mat[1][0] * x + mat[1][1] * y)


def match_axis_map(lo_b, hi_b, lo_u, hi_u, tol):
    """Which axis map turns the Blender bounds (cm) into the UE bounds (uu)?"""
    found = []
    for mat in AXIS_MAPS:
        pts = [map_xy(mat, x, y) for x in (lo_b[0], hi_b[0]) for y in (lo_b[1], hi_b[1])]
        pred_lo = [min(p[0] for p in pts), min(p[1] for p in pts), lo_b[2]]
        pred_hi = [max(p[0] for p in pts), max(p[1] for p in pts), hi_b[2]]
        err = max(max(abs(a - b) for a, b in zip(pred_lo, lo_u)), max(abs(a - b) for a, b in zip(pred_hi, hi_u)))
        if err <= tol:
            front = map_xy(mat, 0, -1)
            axis = {(1, 0): "+X", (-1, 0): "-X", (0, 1): "+Y", (0, -1): "-Y"}[front]
            found.append({"map": "ue(x,y)=(%+dx%+dy, %+dx%+dy)" % (mat[0][0], mat[0][1], mat[1][0], mat[1][1]),
                          "blender_front_minus_y_becomes": axis, "max_error_uu": round(err, 4)})
    return found


def match_xy_map(lo_a, hi_a, lo_b, hi_b, tol):
    """Which of the 8 axis maps turns bounds A (x, y) into bounds B (both UE, z unchanged)?"""
    found = []
    for mat in AXIS_MAPS:
        pts = [map_xy(mat, x, y) for x in (lo_a[0], hi_a[0]) for y in (lo_a[1], hi_a[1])]
        pred_lo = [min(p[0] for p in pts), min(p[1] for p in pts), lo_a[2]]
        pred_hi = [max(p[0] for p in pts), max(p[1] for p in pts), hi_a[2]]
        err = max(max(abs(a - b) for a, b in zip(pred_lo, lo_b)), max(abs(a - b) for a, b in zip(pred_hi, hi_b)))
        if err <= tol:
            found.append({"map": "b(x,y)=(%+dx%+dy, %+dx%+dy)" % (mat[0][0], mat[0][1], mat[1][0], mat[1][1]),
                          "maps_axis": {name: AXIS_NAMES[map_xy(mat, *vec)] for vec, name in AXIS_NAMES.items()},
                          "max_error_uu": round(err, 4)})
    return found
