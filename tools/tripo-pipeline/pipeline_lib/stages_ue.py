"""UE import stage for passthrough and static-candidate profiles, plus unified UE stage dispatch."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .constants import (
    DEFAULT_UE_DIMENSION_TOLERANCE,
    EXIT_CONFLICT,
    IMPORTER_SIDE_PRODUCT_CLASSES,
    PipelineError,
    SKELETAL_KINDS,
    STATIC,
    StageResult,
    TOOL_DIR,
    UE_IMPORT_LOGIC_VERSION,
    UE_STAGE,
    UE_STATIC_LOGIC_VERSION,
)
from .context import Context
from .io_utils import dump_json, load_json, repo_root, sha256_file
from .spec import run_profile
from .stages_adopt import (
    adopted_skeletal_inputs,
    exec_adopt,
    exec_adopt_skeletal,
    fp_adopt,
)
from .stages_blender import fbx_rel, stage_output_sha
from .stages_ue_candidate import exec_ue_candidate
from .ue_common import (
    candidate_socket_plan,
    default_ue_folder,
    fp_ue_import,
    import_contract_checks,
    map_xy,
    match_axis_map,
    match_xy_map,
    material_route,
    probe_ue_import,
    target_skeleton_of,
    team_linear,
    ue_bone_name,
    ue_delete_owned,
    ue_editor_measure,
    ue_import_fbx,
    ue_listing,
    ue_minmax,
    ue_obj,
    ue_object_path,
    ue_package,
    ue_plan,
    ue_safe,
    um_master_checks,
    um_master_instances,
    um_masters,
    within,
)


def exec_ue_import(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    if run_profile(m) in SKELETAL_KINDS:
        return exec_ue_candidate(ctx, staging)
    if run_profile(m) == STATIC:
        return exec_ue_static_candidate(ctx, staging)
    ue = ctx.unreal()
    cfg = m["config"]["ue"]
    rec = m["stages"][UE_STAGE]
    fbx = ctx.run_path(fbx_rel(m))
    fbx_sha = stage_output_sha(m, "export", fbx_rel(m))
    if not fbx.is_file() or sha256_file(fbx) != fbx_sha:
        raise PipelineError("exported FBX missing or changed since the export stage: %s" % fbx)
    plan = ue_plan(ctx)
    folder, primary, kind = plan["folder"], plan["primary"], plan["kind"]
    roundtrip = plan["export_report"]["roundtrip_reimport"]
    owned = set(rec.get("ue_owned_assets") or [])
    before = ue_listing(ue, folder)
    foreign = [a for a in before if a not in owned]
    if foreign:
        raise PipelineError("UE folder %s holds assets this run did not create: %s; refusing to delete or "
                            "import next to them (use another --ue-folder)" % (folder, foreign[:10]), EXIT_CONFLICT)
    # All ours: remove so the re-import cannot collide (UE 5.8 MCP import_file refuses an existing
    # name; other importers create *_1 duplicates) or leave stale leftovers.
    deleted = ue_delete_owned(ue, before)
    rec["ue_owned_assets"] = []
    ctx.save()
    pre_import = ue_listing(ue, folder)
    args = {"folder_path": folder, "asset_name": plan["name"], "source_file": str(fbx),
            "import_materials": bool(cfg.get("import_materials", True)),
            "import_textures": bool(cfg.get("import_textures", True))}
    if kind == "static":
        args["combine_meshes"] = True
    else:
        args.update(import_animations=False, create_physics_asset=False)
    created = sorted({ue_package(r) for r in (ue.call(kind, "import_file", args) or [])})
    after = ue_listing(ue, folder)
    # Persist ownership immediately: a crash after this point is cleaned up by the next attempt.
    rec["ue_owned_assets"] = sorted(set(after) | set(created))
    ctx.save()
    ctx.journal("ue_assets_owned", assets=rec["ue_owned_assets"], deleted_previous=deleted)

    checks = {}

    def check(name, passed, measured=None, expected=None, note=None):
        item = {"passed": bool(passed), "measured": measured}
        if expected is not None:
            item["expected"] = expected
        if note:
            item["note"] = note
        checks[name] = item

    check("primary_asset_created", primary in after, primary)
    dupes = [a for a in after if re.fullmatch(re.escape(primary) + r"_\d+", a)]
    check("no_numbered_duplicates", not dupes, dupes)
    # UE 5.8 MCP import_file returns only the mesh (measured live 2026-09-28, T2.1 barrel passthrough);
    # the materials/textures the importer creates next to it are side products of the same call. The
    # folder was empty right before the call, so everything in it now comes from this import.
    side = sorted(set(after) - set(created))
    side_classes = {a: str(ue.call("asset", "get_asset_class", {"asset_path": a})).rsplit(".", 1)[-1] for a in side}
    check("folder_contains_only_this_import",
          not pre_import and set(created) <= set(after) and
          all(c in IMPORTER_SIDE_PRODUCT_CLASSES for c in side_classes.values()),
          {"folder_before_import": pre_import, "returned_by_import": created, "importer_side_products": side_classes},
          note="no stale assets from earlier attempts: folder empty before the call; extra assets are only "
               "importer side products (%s)" % ", ".join(IMPORTER_SIDE_PRODUCT_CLASSES))
    asset_class = ue.call("asset", "get_asset_class", {"asset_path": primary})
    expected_class = "SkeletalMesh" if kind == "skeletal" else "StaticMesh"
    check("asset_class", str(asset_class).rsplit(".", 1)[-1] == expected_class, asset_class, expected_class)
    mesh_ref = {"mesh": {"refPath": ue_object_path(primary)}}
    measured = {"kind": kind}
    slots = ue.call(kind, "get_material_slots", mesh_ref) or []
    measured["material_slots"] = slots
    check("material_slots_equal_blender_materials", len(slots) == roundtrip["material_count"], len(slots),
          roundtrip["material_count"])
    bounds = ue.call(kind, "get_bounds", mesh_ref) or {}
    if "boxExtent" in bounds:
        size = [2.0 * bounds["boxExtent"][k] for k in ("x", "y", "z")]
    else:
        size = [bounds["max"][k] - bounds["min"][k] for k in ("x", "y", "z")] if bounds else None
    measured["bounds"] = bounds
    measured["size_uu"] = [round(v, 3) for v in size] if size else None
    expected_size = plan["export_report"]["expected_ue_dimensions_uu_at_import_scale_1"]
    tol = cfg.get("dimension_tolerance", DEFAULT_UE_DIMENSION_TOLERANCE)
    if size:
        # The export report gives the size per UE axis (UM_FBX_v1 export frame; UE only flips the sign of Y).
        check("dimensions_match_blender_at_import_scale_1", all(within(a, b, tol) for a, b in zip(size, expected_size)),
              measured["size_uu"], expected_size, "tolerance %.1f%%; per axis X, Y, Z (UM_FBX_v1 export frame)"
              % (tol * 100))
    else:
        check("dimensions_match_blender_at_import_scale_1", False, None, expected_size, "no bounds returned")
    if kind == "static":
        tris = ue.call("static", "get_triangle_count", dict(mesh_ref, lod_index=0))
        measured["triangles_lod0"] = tris
        measured["vertices_lod0"] = ue.call("static", "get_vertex_count", dict(mesh_ref, lod_index=0))
        check("triangles_equal_blender_roundtrip", within(tris, roundtrip["triangles_total"],
                                                          m["config"]["triangle_loss_tolerance"]),
              tris, roundtrip["triangles_total"])
    else:
        measured["bones"] = ue.call("skeletal", "get_bone_names", mesh_ref)
        measured["sockets"] = ue.call("skeletal", "get_socket_names", mesh_ref)
        measured["vertices_lod0"] = ue.call("skeletal", "get_vertex_count", dict(mesh_ref, lod_index=0))
    saved = ue.call("asset", "save_assets", {"asset_paths": after})
    check("assets_saved", saved is True or saved == [True] or bool(saved), saved)
    passed = all(c["passed"] for c in checks.values())
    report = {
        "stage": UE_STAGE,
        "logic": UE_IMPORT_LOGIC_VERSION,
        "backend": ue.describe(),
        "status": "technically_imported" if passed else "failed",
        "fbx": {"path": fbx_rel(m), "sha256": fbx_sha},
        "destination": {"folder": folder, "primary_asset": primary, "kind": kind},
        "previous_assets_deleted": deleted,
        "assets": after,
        "import_args": args,
        "measured": measured,
        "checks": checks,
        "passed": passed,
        "tool_name_style": ue.tool_name_style,
        "not_checked": [
            "art acceptance, silhouette, lighting (art track)",
            "budgets: measured numbers are not budgets until GD-058 is decided",
            "BC/N/ORM material contract: this passthrough imports Tripo materials as-is",
            "facing: this passthrough path has not been imported into the live UE yet (T3/T4 ran only the "
            "skeletal-candidate profile live); the per-axis size check relies on the ART-001 axis mapping",
        ],
    }
    out = staging / "ue-import-report.json"
    out.write_text(dump_json(report), encoding="utf-8")
    calls = staging / "ue-mcp-calls.json"
    calls.write_text(dump_json(ue.calls), encoding="utf-8")
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    return StageResult({"reports/ue-import-report.json": out, "reports/ue-mcp-calls.json": calls},
                       {"passed": passed, "failed_checks": failed, "primary_asset": primary, "kind": kind,
                        "assets": len(after)},
                       passed, None if passed else "ue-import failed: %s" % ", ".join(failed))


def exec_ue_static_candidate(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    ue = ctx.unreal()
    rec = m["stages"][UE_STAGE]
    plan = ue_plan(ctx)
    profile, names, folder = plan["profile"], plan["names"], plan["folder"]
    u = profile["ue"]
    adopt = load_json(ctx.run_path("reports/adopt-report.json"))
    for rel, digest in adopt["inputs"].items():
        path = ctx.repo_path(rel)
        if not path.is_file() or sha256_file(path) != digest:
            raise PipelineError("adopted candidate file missing or changed since adopt: %s" % rel)
    files = adopt["keys"]
    exp = adopt["expectations_for_ue"]
    owned = set(rec.get("ue_owned_assets") or [])
    before = ue_listing(ue, folder)
    foreign = [a for a in before if a not in owned]
    if foreign:
        raise PipelineError("UE folder %s holds assets this run did not create: %s; refusing to delete or "
                            "import next to them (use another --ue-folder)" % (folder, foreign[:10]), EXIT_CONFLICT)
    deleted = ue_delete_owned(ue, before)
    rec["ue_owned_assets"] = []
    ctx.save()
    pre_import = ue_listing(ue, folder)
    created = []

    def track(result):
        items = result if isinstance(result, list) else [result]
        created.extend(ue_package(x) for x in items if x)

    def setp(ref, props):
        return ue.call("object", "set_properties", {"instance": ref, "values": json.dumps(props)})

    def getp(ref, props):
        raw = ue.call("object", "get_properties", {"instance": ref, "properties": props})
        return json.loads(raw) if isinstance(raw, str) else (raw or {})

    # textures: BC sRGB, N TC_Normalmap (DirectX, no green flip), ORM linear TC_Masks
    for key, tcfg in sorted(u["textures"].items()):
        pkg = names["texture:" + key]
        track(ue.call("texture", "import_file", {"folder_path": pkg.rsplit("/", 1)[0], "asset_name": tcfg["asset"],
                                                 "source_file": str(ctx.repo_path(files["texture:" + key]))}))
        props = {"SRGB": tcfg["srgb"], "CompressionSettings": tcfg["compression"]}
        if "flip_green" in tcfg:
            props["bFlipGreenChannel"] = tcfg["flip_green"]
        setp(ue_obj(pkg), props)
    tex_path = {k: ue_object_path(names["texture:" + k]) for k in u["textures"]}
    # material route: the shared master when it exists AND exposes the texture parameters, else own material
    master_cfg = u.get("shared_master") or {}
    master = master_cfg.get("asset")
    route = {"shared_master": master, "used": "own_material"}
    if master:
        try:
            present = bool(ue.call("asset", "exists", {"path": master}))
        except PipelineError:
            present = False
        route["shared_master_exists"] = present
        if present:
            params = ue.call("instance", "list_parameters", {"material": ue_obj(master)}) or []
            have = {p.get("name"): p.get("type") for p in params if isinstance(p, dict)}
            route["shared_master_parameters"] = have
            want = master_cfg.get("texture_parameters") or {}
            route["missing_texture_parameters"] = sorted(v for v in want.values() if v not in have)
            if want and not route["missing_texture_parameters"]:
                route["used"] = "shared_master"
    wiring = {}
    mat_pkg = names["material"]
    inst_pkg = names["instance"]
    if route["used"] == "shared_master":
        parent = ue_obj(master)
        route["deviation"] = None
    else:
        if route.get("shared_master_exists"):
            why = "exists but has no texture parameters %s" % route.get("missing_texture_parameters")
        else:
            why = "is absent" if master else "is not configured"
        route["deviation"] = ("shared master %s %s; the candidate keeps its own %s (BC x TeamColor, DirectX "
                              "normal, ORM) as the parent of %s" % (master, why, u["material"], u["instance"]))
        track(ue.call("material", "create_material", {"folder_path": mat_pkg.rsplit("/", 1)[0],
                                                      "asset_name": u["material"]}))
        mat = ue_obj(mat_pkg)

        def expr(cls, x, y, props=None):
            ref = ue.call("material", "add_expression", {"material_or_function": mat, "x": x, "y": y,
                                                         "expression_class": {"refPath": "/Script/Engine." + cls}})
            if props:
                setp(ref, props)
            return ref

        bc = expr("MaterialExpressionTextureSampleParameter2D", -800, 0,
                  {"ParameterName": "BaseColorTexture", "Texture": tex_path["BC"], "SamplerType": "SAMPLERTYPE_Color"})
        team = expr("MaterialExpressionVectorParameter", -800, 220,
                    {"ParameterName": "TeamColor", "DefaultValue": {"R": 1, "G": 1, "B": 1, "A": 1}})
        mul = expr("MaterialExpressionMultiply", -480, 60)
        nrm = expr("MaterialExpressionTextureSampleParameter2D", -800, 420,
                   {"ParameterName": "NormalTexture", "Texture": tex_path["N"], "SamplerType": "SAMPLERTYPE_Normal"})
        orm = expr("MaterialExpressionTextureSampleParameter2D", -800, 680,
                   {"ParameterName": "ORMTexture", "Texture": tex_path["ORM"], "SamplerType": "SAMPLERTYPE_Masks"})
        ue.call("material", "connect_expressions", {"from_expression": bc, "from_output_name": "RGB",
                                                    "to_expression": mul, "to_input_name": "A"})
        ue.call("material", "connect_expressions", {"from_expression": team, "from_output_name": "",
                                                    "to_expression": mul, "to_input_name": "B"})
        wiring = {"MP_BaseColor": (mul, ""), "MP_Normal": (nrm, "RGB"), "MP_AmbientOcclusion": (orm, "R"),
                  "MP_Roughness": (orm, "G"), "MP_Metallic": (orm, "B")}
        for prop, (ref, out) in wiring.items():
            ue.call("material", "connect_to_output", {"expression": ref, "output_name": out, "material_property": prop})
        setp(mat, {"TwoSided": bool(u.get("two_sided", False))})
        ue.call("material", "recompile", {"material_or_function": mat})
        parent = mat
    track(ue.call("instance", "create", {"folder_path": inst_pkg.rsplit("/", 1)[0], "asset_name": u["instance"],
                                         "parent": parent}))
    inst = ue_obj(inst_pkg)
    if route["used"] == "shared_master":
        for key, pname in sorted(master_cfg["texture_parameters"].items()):
            ue.call("instance", "set_texture_parameter", {"instance": inst, "name": pname,
                                                          "value": {"refPath": tex_path[key]}})
    ue.call("instance", "set_vector_parameter", {"instance": inst, "name": "TeamColor",
                                                 "value": dict(zip("rgba", u.get("team_color", [1, 1, 1, 1])))})
    # mesh: no importer materials/textures; collision removed when the profile asks for none
    sm_pkg = names["static"]
    track(ue.call("static", "import_file", {"folder_path": sm_pkg.rsplit("/", 1)[0], "asset_name": u["static_asset"],
                                            "source_file": str(ctx.repo_path(files["fbx"])),
                                            "import_materials": False, "import_textures": False,
                                            "combine_meshes": True}))
    after_import = ue_listing(ue, folder)
    rec["ue_owned_assets"] = sorted(set(after_import) | set(created))
    ctx.save()
    ctx.journal("ue_assets_owned", assets=rec["ue_owned_assets"], deleted_previous=deleted)
    sm = ue_obj(sm_pkg)

    def collision():
        body = (getp(sm, ["BodySetup"]) or {}).get("BodySetup")
        if not body:
            return {"body_setup": None, "elements": {}, "simple_elements": 0}
        data = getp(body if isinstance(body, dict) else {"refPath": body}, ["AggGeom", "CollisionTraceFlag"])
        agg = data.get("AggGeom") or {}
        counts = {k: len(v) for k, v in agg.items() if isinstance(v, list)}
        return {"body_setup": body.get("refPath") if isinstance(body, dict) else body,
                "elements": counts, "simple_elements": sum(counts.values()),
                "collision_trace_flag": data.get("CollisionTraceFlag")}

    collision_after_import = collision()
    if u.get("collision") == "none":
        ue.call("static", "remove_collisions", {"mesh": sm})
    slots = ue.call("static", "get_material_slots", {"mesh": sm}) or []
    for slot in slots:
        ue.call("static", "set_material", {"mesh": sm, "slot_name": slot, "material": inst})
    after = ue_listing(ue, folder)
    rec["ue_owned_assets"] = sorted(set(after) | set(created))
    ctx.save()
    saved = ue.call("asset", "save_assets", {"asset_paths": after})

    # ---------------------------------------------------------------- measurements
    checks, measured = {}, {"material_route": route, "collision_after_import": collision_after_import}

    def check(name, passed, value=None, expected=None, note=None):
        item = {"passed": bool(passed), "measured": value}
        if expected is not None:
            item["expected"] = expected
        if note:
            item["note"] = note
        checks[name] = item

    planned = {k: v for k, v in names.items() if not (k == "material" and route["used"] == "shared_master")}
    expected_assets = sorted(planned.values())
    check("folder_empty_before_import", not pre_import, pre_import)
    check("assets_exactly_as_planned", sorted(after) == expected_assets, after, expected_assets,
          "no stale assets, no importer side products (import_materials/import_textures false)")
    dupes = [a for a in after if re.search(r"_\d+$", a) and re.sub(r"_\d+$", "", a) in expected_assets]
    check("no_numbered_duplicates", not dupes, dupes)
    classes = {k: str(ue.call("asset", "get_asset_class", {"asset_path": p})).rsplit(".", 1)[-1]
               for k, p in sorted(planned.items())}
    want = {"static": "StaticMesh", "material": "Material", "instance": "MaterialInstanceConstant"}
    want.update({k: "Texture2D" for k in planned if k.startswith("texture:")})
    want = {k: v for k, v in want.items() if k in planned}
    check("asset_classes", classes == want, classes, want)
    tex = {}
    for key, tcfg in sorted(u["textures"].items()):
        ref = ue_obj(names["texture:" + key])
        size = ue.call("texture", "get_size", {"texture": ref}) or {}
        props = getp(ref, ["SRGB", "CompressionSettings", "bFlipGreenChannel"])
        want_p = {"SRGB": tcfg["srgb"], "CompressionSettings": tcfg["compression"]}
        if "flip_green" in tcfg:
            want_p["bFlipGreenChannel"] = tcfg["flip_green"]
        tex[key] = {"size": [size.get("x"), size.get("y")], "properties": props, "expected": want_p,
                    "ok": [size.get("x"), size.get("y")] == [exp["texture_px"]] * 2 and
                    all(props.get(k) == v for k, v in want_p.items())}
    measured["textures"] = tex
    check("textures_size_colour_space_compression", all(t["ok"] for t in tex.values()), tex)
    inst_props = getp(inst, ["Parent", "BasePropertyOverrides"])
    parent_ref = inst_props.get("Parent")
    parent_ref = parent_ref.get("refPath") if isinstance(parent_ref, dict) else parent_ref
    overrides = inst_props.get("BasePropertyOverrides") or {}
    team_value = ue.call("instance", "get_vector_parameter", {"instance": inst, "name": "TeamColor"}) or {}
    team_want = u.get("team_color", [1, 1, 1, 1])
    measured["instance"] = {"parent": parent_ref, "base_property_overrides": overrides,
                            "TeamColor": {k: round(float(team_value.get(k, -1)), 4) for k in "rgba"}}
    two_sided_override = bool(overrides.get("bOverride_TwoSided")) and bool(overrides.get("TwoSided"))
    if route["used"] == "shared_master":
        parent_props = getp(ue_obj(master), ["TwoSided", "BlendMode"])
        tex_params = {k: ue_package(ue.call("instance", "get_texture_parameter", {"instance": inst, "name": p}) or "")
                      for k, p in master_cfg["texture_parameters"].items()}
        measured["instance"]["texture_parameters"] = tex_params
        graph_ok = all(tex_params[k] == names["texture:" + k] for k in tex_params)
    else:
        parent_props = getp(ue_obj(mat_pkg), ["TwoSided", "BlendMode", "ShadingModel"])
        graph = {}
        for prop, (ref, out) in wiring.items():
            src = ue.call("material", "get_property_input",
                          {"material": ue_obj(mat_pkg), "material_property": prop}) or {}
            graph[prop] = {"expression": (src.get("expression") or {}).get("refPath", "").rsplit(":", 1)[-1],
                           "output": src.get("output_name"),
                           "ok": (src.get("expression") or {}).get("refPath") == ref.get("refPath") and
                                 (src.get("output_name") or "") == out}
        measured["material_graph"] = graph
        graph_ok = all(g["ok"] for g in graph.values())
    measured["parent_material"] = parent_props
    check("material_bc_normal_orm_wired", graph_ok, measured.get("material_graph") or
          measured["instance"].get("texture_parameters"))
    check("material_one_sided_opaque", parent_props.get("TwoSided") is bool(u.get("two_sided", False))
          and parent_props.get("BlendMode") == "BLEND_Opaque" and not two_sided_override,
          {"parent": parent_props, "instance_two_sided_override": two_sided_override},
          {"TwoSided": bool(u.get("two_sided", False)), "BlendMode": "BLEND_Opaque"},
          "glTF from Tripo says doubleSided=true; the UE material stays one-sided (prop-barrel-report §5.4)")
    want_parent = ue_package(master) if route["used"] == "shared_master" else mat_pkg
    check("instance_parent_and_neutral_team_color",
          ue_package(parent_ref or "") == want_parent and
          all(abs(float(team_value.get(k, -1)) - c) < 1e-3 for k, c in zip("rgba", team_want)),
          measured["instance"], {"parent": want_parent, "TeamColor": team_want})
    slot_mats = {s: ue_package(ue.call("static", "get_material", {"mesh": sm, "slot_name": s}) or "") for s in slots}
    check("material_slots", len(slots) == exp["material_slots"] and all(v == inst_pkg for v in slot_mats.values()),
          {"slots": slots, "assigned": slot_mats}, {"count": exp["material_slots"], "assigned": inst_pkg})
    tris = ue.call("static", "get_triangle_count", {"mesh": sm, "lod_index": 0})
    measured["lod0"] = {"triangles": tris,
                        "vertices": ue.call("static", "get_vertex_count", {"mesh": sm, "lod_index": 0}),
                        "lods": ue.call("static", "get_lod_count", {"mesh": sm}),
                        "nanite": ue.call("static", "is_nanite_enabled", {"mesh": sm})}
    check("triangles_lod0_equal_candidate", tris == exp["triangles"], tris, exp["triangles"])
    # 0.6.0 (ue-static-candidate/2): import contract read back (engine gate memo §1 item 5)
    check("nanite_disabled", measured["lod0"]["nanite"] is False, measured["lod0"]["nanite"], False,
          "nanite == false (Nanite not enabled; MCP import_file is the legacy FbxFactory without bBuildNanite)")
    aid = getp(sm, ["AssetImportData"]).get("AssetImportData")
    aid = aid if isinstance(aid, dict) else {"refPath": aid}
    nim = getp(aid, ["NormalImportMethod"]).get("NormalImportMethod") if aid.get("refPath") else None
    measured["import_contract"] = {"asset_import_data": aid.get("refPath"), "normal_import_method": nim}
    check("normal_import_method_read_back", nim == "FBXNIM_ImportNormals", measured["import_contract"],
          "FBXNIM_ImportNormals", "MCP StaticMeshTools.import_file takes no normal method: the project default for "
          "static meshes (ImportNormals) is read back and must stay")
    if route["used"] == "shared_master":
        um = um_masters()
        spec, _ = um.load_spec(repo_root(TOOL_DIR))
        role = next((r for r in spec["masters"] if um.master_path(spec, r) == ue_package(master)), None)
        if role:
            want = sorted(um.expected_parameters(spec, role))
            have = sorted((route.get("shared_master_parameters") or {}).keys())
            missing = [p_ for p_ in want if p_ not in have]
            check("shared_master_parameters_current", not missing, {"master": master, "missing": missing},
                  {"parameters": len(want)}, "all parameters of art/um-materials/um-masters.json (%s)" % role)
    lo_u, hi_u = ue_minmax(ue.call("static", "get_bounds", {"mesh": sm}) or {})
    tol = m["config"]["ue"].get("dimension_tolerance") or DEFAULT_UE_DIMENSION_TOLERANCE
    size_uu = [hi_u[i] - lo_u[i] for i in range(3)] if lo_u else None
    measured["bounds_uu"] = {"min": [round(v, 4) for v in lo_u], "max": [round(v, 4) for v in hi_u],
                             "size": [round(v, 4) for v in size_uu]} if lo_u else None
    want_size = exp["size_uu_at_import_scale_1"]
    check("dimensions_match_candidate_at_import_scale_1", bool(size_uu) and
          all(within(a, b, tol) for a, b in zip(size_uu, want_size)), measured["bounds_uu"], want_size,
          "tolerance %.1f%% per axis X, Y, Z; MCP import_file has no import scale (1.0)" % (tol * 100))
    pt = (profile.get("expectations") or {}).get("pivot_tolerance_uu", 0.05)
    pred = exp.get("ue_bounds_uu_predicted")
    check("pivot_base_centre", bool(lo_u) and abs(lo_u[2]) <= pt and abs(lo_u[0] + hi_u[0]) / 2 <= pt and
          abs(lo_u[1] + hi_u[1]) / 2 <= pt, measured["bounds_uu"],
          {"min_z": 0, "centre_xy": [0, 0], "tolerance_uu": pt})
    check("bounds_equal_um_fbx_v1_prediction", bool(pred and lo_u) and
          all(abs(a - b) <= pt for a, b in zip(pred["min"] + pred["max"], lo_u + hi_u)), measured["bounds_uu"], pred,
          "fbx-readback bounds (export frame) as UE (x, -y, z) (ART-001); tolerance %.2f uu" % pt)
    axes = profile.get("axes") or {}
    if axes.get("protrusion_axis_ue") and size_uu:
        longer = "X" if size_uu[0] > size_uu[1] else "Y"
        check("protrusion_axis_by_bounds", longer == axes["protrusion_axis_ue"].lstrip("+-"),
              {"size_x": round(size_uu[0], 4), "size_y": round(size_uu[1], 4), "longer_horizontal_axis": longer},
              axes["protrusion_axis_ue"],
              "axis only (the bung makes that axis longer); the sign (%s) needs a frame" % axes.get("expected_ue_front"))
    coll = collision()
    measured["collision_after_stage"] = coll
    if u.get("collision") == "none":
        check("no_simple_collision", coll["simple_elements"] == 0, coll, 0,
              "UE 5.8 MCP import_file added %s simple element(s); removed with remove_collisions"
              % collision_after_import.get("simple_elements"))
    dirty = {a: ue.call("asset", "is_dirty", {"asset_path": a}) for a in after}
    check("assets_saved", bool(saved) and not any(dirty.values()), {"save_assets": saved, "dirty": dirty})
    passed = all(c["passed"] for c in checks.values())
    report = {
        "stage": UE_STAGE, "logic": UE_STATIC_LOGIC_VERSION, "profile": profile["profile_id"],
        "backend": ue.describe(), "status": "technically_imported" if passed else "failed",
        "inputs": adopt["inputs"], "destination": {"folder": folder, "assets": planned},
        "previous_assets_deleted": deleted, "assets": after, "measured": measured, "checks": checks,
        "passed": passed, "tool_name_style": ue.tool_name_style,
        "deviations": [d for d in [route.get("deviation")] if d],
        "not_checked": [
            "art acceptance, silhouette, lighting, K1/K2/K3 (art track; editor frames are diagnostics only)",
            "front sign of the bung: bounds give the axis only; see the editor frames of the evidence folder",
            "UV seams at mips >= 2 and dark grooves (prop-barrel-report §4.3/§4.4): need K-1/K-2 frames",
            "packaged build / cook of /Game/PipelineCandidates (not in DirectoriesToAlwaysCook)",
        ],
    }
    out = staging / "ue-import-report.json"
    out.write_text(dump_json(report), encoding="utf-8")
    calls = staging / "ue-mcp-calls.json"
    calls.write_text(dump_json(ue.calls), encoding="utf-8")
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    return StageResult({"reports/ue-import-report.json": out, "reports/ue-mcp-calls.json": calls},
                       {"passed": passed, "failed_checks": failed, "primary_asset": plan["primary"],
                        "kind": STATIC, "assets": len(after), "material_route": route["used"]},
                       passed, None if passed else "ue-import failed: %s" % ", ".join(failed))


__all__ = [
    "adopted_skeletal_inputs",
    "candidate_socket_plan",
    "default_ue_folder",
    "exec_adopt",
    "exec_adopt_skeletal",
    "exec_ue_candidate",
    "exec_ue_import",
    "exec_ue_static_candidate",
    "fp_adopt",
    "fp_ue_import",
    "import_contract_checks",
    "map_xy",
    "match_axis_map",
    "match_xy_map",
    "material_route",
    "probe_ue_import",
    "target_skeleton_of",
    "team_linear",
    "ue_bone_name",
    "ue_delete_owned",
    "ue_editor_measure",
    "ue_import_fbx",
    "ue_listing",
    "ue_minmax",
    "ue_obj",
    "ue_object_path",
    "ue_package",
    "ue_plan",
    "ue_safe",
    "um_master_checks",
    "um_master_instances",
    "um_masters",
    "within",
]
