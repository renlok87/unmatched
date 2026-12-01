"""UE import stage for skeletal-candidate and skeletal-adopt profiles."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .constants import (
    DEFAULT_UE_DIMENSION_TOLERANCE,
    EXIT_CONFLICT,
    EXIT_USAGE,
    PipelineError,
    SKELETAL_ADOPT,
    StageResult,
    UE_BASE_MATERIAL_MODES,
    UE_CANDIDATE_LOGIC_VERSION,
    UE_NORMAL_IMPORT_METHOD,
    UE_PY_IMPORT_FBX,
    UE_PY_MEASURE_SKELETAL,
    UE_SKELETAL_ADOPT_LOGIC_VERSION,
    UE_STAGE,
    UE_TEAM_COLOR_MODES,
)
from .context import Context
from .io_utils import dump_json, load_json, sha256_file
from .spec import candidate_export_rels, run_profile, skeletal_adopt
from .stages_adopt import adopted_skeletal_inputs
from .ue_common import (
    candidate_socket_plan,
    import_contract_checks,
    match_axis_map,
    match_xy_map,
    material_route,
    ue_delete_owned,
    ue_editor_measure,
    ue_import_fbx,
    ue_listing,
    ue_minmax,
    ue_obj,
    ue_object_path,
    ue_package,
    ue_plan,
    um_master_checks,
    um_master_instances,
)


def exec_ue_candidate(ctx: Context, staging: Path) -> StageResult:
    m = ctx.manifest
    ue = ctx.unreal()
    rec = m["stages"][UE_STAGE]
    plan = ue_plan(ctx)
    profile, names, folder = plan["profile"], plan["names"], plan["folder"]
    u = profile["ue"]
    adopted = run_profile(m) == SKELETAL_ADOPT
    if adopted:
        # skeletal-adopt (0.7.0): the H2 bake pinned by adopt; its reports normalised into build/atlas views
        build, atlas, inputs, src_paths = adopted_skeletal_inputs(ctx)
    else:
        build = load_json(ctx.run_path("reports/build-report.json"))
        atlas = load_json(ctx.run_path("reports/atlas-report.json"))
        rels = candidate_export_rels(profile)
        inputs = {}
        for stage in ("atlas", "build"):
            for rel, info in ((m["stages"].get(stage) or {}).get("outputs") or {}).items():
                if rel.startswith("work/"):
                    continue
                path = ctx.run_path(rel)
                if not path.is_file() or sha256_file(path) != info["sha256"]:
                    raise PipelineError("%s output missing or changed since the %s stage: %s" % (stage, stage, rel))
                inputs[rel] = info["sha256"]
        src_paths = {"skeletal": ctx.run_path(rels["skeletal"]), "base": ctx.run_path(rels["base"])}
        src_paths.update({"texture:" + k: ctx.run_path("textures/" + v["file"]) for k, v in atlas["files"].items()})

    target_skeleton = plan.get("target_skeleton")
    if target_skeleton:
        skel_class = None
        if ue.call("asset", "exists", {"path": target_skeleton}):
            skel_class = str(ue.call("asset", "get_asset_class", {"asset_path": target_skeleton})).rsplit(".", 1)[-1]
        if skel_class != "Skeleton":
            raise PipelineError("ue.target_skeleton %s does not exist as a Skeleton (class %s); create the canonical "
                                "skeleton first (review/ue_py/canonical_skeleton.py)" % (target_skeleton, skel_class),
                                EXIT_CONFLICT)
    owned = set(rec.get("ue_owned_assets") or [])
    before = ue_listing(ue, folder)
    foreign = [a for a in before if a not in owned]
    if foreign:
        raise PipelineError("UE folder %s holds assets this run did not create: %s; refusing to delete or "
                            "import next to them (use another --ue-folder)" % (folder, foreign[:10]), EXIT_CONFLICT)
    deleted = ue_delete_owned(ue, before, folder=folder, keep=[target_skeleton] if target_skeleton else [])
    rec["ue_owned_assets"] = []
    ctx.save()
    try:
        log_before = len(ue.call("logs", "GetLogEntries", {"category": "LogFbx", "pattern": "", "maxEntries": 0}) or [])
    except PipelineError:
        log_before = None
    created = []

    def track(result):
        # ownership is persisted at once (0.6.0): a failure half way (e.g. a lost console command, 2026-09-29) leaves
        # only assets the manifest owns, so the next attempt deletes them instead of refusing a "foreign" folder
        items = result if isinstance(result, list) else [result]
        created.extend(ue_package(x) for x in items if x)
        rec["ue_owned_assets"] = sorted(set(created))
        ctx.save()

    def setp(ref, props):
        return ue.call("object", "set_properties", {"instance": ref, "values": json.dumps(props)})

    def getp(ref, props):
        raw = ue.call("object", "get_properties", {"instance": ref, "properties": props})
        return json.loads(raw) if isinstance(raw, str) else raw

    # textures (the DirectX normal and linear ORM are imported from the atlas stage files; an optional texture such
    # as the TeamMask of team_color.mask only when the atlas stage produced it, see ue_plan)
    textures = {k: t for k, t in u["textures"].items() if "texture:" + k in names}
    for key, tcfg in sorted(textures.items()):
        pkg = names["texture:" + key]
        track(ue.call("texture", "import_file", {"folder_path": pkg.rsplit("/", 1)[0], "asset_name": tcfg["asset"],
                                                 "source_file": str(src_paths["texture:" + tcfg["file_key"]])}))
        props = {"SRGB": tcfg["srgb"], "CompressionSettings": tcfg["compression"]}
        if "flip_green" in tcfg:
            props["bFlipGreenChannel"] = tcfg["flip_green"]
        # LD-merlin-ue: further UTexture properties of the profile (Filter, MipGenSettings, NeverStream, ... for the
        # MatID / LUT inputs of M_UM_Figure_v2: point sampled, no mips, never streamed)
        props.update(tcfg.get("properties") or {})
        setp(ue_obj(pkg), props)
    team_mode = u.get("team_color_mode", "multiply")
    base_mode = u.get("base_material_mode", "atlas-instance")
    if team_mode not in UE_TEAM_COLOR_MODES:
        raise PipelineError("ue.team_color_mode must be one of %s" % (UE_TEAM_COLOR_MODES,), EXIT_USAGE)
    if base_mode not in UE_BASE_MATERIAL_MODES:
        raise PipelineError("ue.base_material_mode must be one of %s" % (UE_BASE_MATERIAL_MODES,), EXIT_USAGE)
    route = material_route(u)
    mat = bmat = mat_pkg = None
    wiring, base_wiring, samplers_used, um = {}, {}, {}, None
    tex_path = {k: ue_object_path(names["texture:" + k]) for k in textures}
    if route == "um-master":
        um = um_master_instances(ue, u, names, textures, tex_path, team_mode, base_mode, track)
    else:
        # material: BC [x TeamColor per ue.team_color_mode], DirectX normal, ORM (R AO, G roughness, B metallic)
        mat_pkg = names["material"]
        track(ue.call("material", "create_material", {"folder_path": mat_pkg.rsplit("/", 1)[0], "asset_name": u["material"]}))
        mat = ue_obj(mat_pkg)

        def expr_in(material, cls, x, y, props=None):
            ref = ue.call("material", "add_expression", {"material_or_function": material, "x": x, "y": y,
                                                         "expression_class": {"refPath": "/Script/Engine." + cls}})
            if props:
                setp(ref, props)
            return ref

        def expr(cls, x, y, props=None):
            return expr_in(mat, cls, x, y, props)

        def link(src, out, dst, inp):
            ue.call("material", "connect_expressions", {"from_expression": src, "from_output_name": out,
                                                        "to_expression": dst, "to_input_name": inp})

        bc = expr("MaterialExpressionTextureSampleParameter2D", -800, 0,
                  {"ParameterName": "BaseColorTexture", "Texture": tex_path["BC"], "SamplerType": "SAMPLERTYPE_Color"})
        nrm = expr("MaterialExpressionTextureSampleParameter2D", -800, 420,
                   {"ParameterName": "NormalTexture", "Texture": tex_path["N"], "SamplerType": "SAMPLERTYPE_Normal"})
        orm = expr("MaterialExpressionTextureSampleParameter2D", -800, 680,
                   {"ParameterName": "ORMTexture", "Texture": tex_path["ORM"], "SamplerType": "SAMPLERTYPE_Masks"})
        samplers_used = {"BC": bc, "N": nrm, "ORM": orm}
        if team_mode == "none":
            base_colour = (bc, "RGB")
        else:
            team = expr("MaterialExpressionVectorParameter", -800, 220,
                        {"ParameterName": "TeamColor", "DefaultValue": {"R": 1, "G": 1, "B": 1, "A": 1}})
            mul = expr("MaterialExpressionMultiply", -480, 60)
            link(bc, "RGB", mul, "A")
            link(team, "", mul, "B")
            base_colour = (mul, "")
            if team_mode == "mask":
                if "TeamMask" not in textures:
                    raise PipelineError("ue.team_color_mode mask needs the TeamMask texture (team_color.mask of the atlas "
                                        "stage and ue.textures.TeamMask)")
                mask = expr("MaterialExpressionTextureSampleParameter2D", -800, 900,
                            {"ParameterName": "TeamMaskTexture", "Texture": tex_path["TeamMask"],
                             "SamplerType": "SAMPLERTYPE_LinearGrayscale"})
                samplers_used["TeamMask"] = mask
                lerp = expr("MaterialExpressionLinearInterpolate", -240, 60)
                link(bc, "RGB", lerp, "A")
                link(mul, "", lerp, "B")
                link(mask, "R", lerp, "Alpha")
                base_colour = (lerp, "")
        wiring = {"MP_BaseColor": base_colour, "MP_Normal": (nrm, "RGB"), "MP_AmbientOcclusion": (orm, "R"),
                  "MP_Roughness": (orm, "G"), "MP_Metallic": (orm, "B")}
        for prop, (ref, out) in wiring.items():
            ue.call("material", "connect_to_output", {"expression": ref, "output_name": out, "material_property": prop})
        setp(mat, {"bUsedWithSkeletalMesh": True})
        ue.call("material", "recompile", {"material_or_function": mat})
        # base material (ue.base_material_mode vertex-mask): the parametric base's vertex-colour mask
        # (R team band, G centre pips, B outer pips; pips lit by InstanceIndex 1: G, 2: B, 3: G + B)
        bmat, base_wiring = None, {}
        if base_mode == "vertex-mask":
            bpar = u.get("base_material_parameters") or {}
            bmat_pkg = names["base_material"]
            track(ue.call("material", "create_material", {"folder_path": bmat_pkg.rsplit("/", 1)[0],
                                                          "asset_name": u["base_material"]}))
            bmat = ue_obj(bmat_pkg)

            def bexpr(cls, x, y, props=None):
                return expr_in(bmat, cls, x, y, props)

            def rgba(values):
                return dict(zip("RGBA", list(values) + [1.0] * (4 - len(values))))

            vc = bexpr("MaterialExpressionVertexColor", -1200, 0)
            base_col = bexpr("MaterialExpressionVectorParameter", -1200, 200,
                             {"ParameterName": "BaseColor", "DefaultValue": rgba(bpar.get("BaseColor", [0.03, 0.026, 0.023]))})
            team_b = bexpr("MaterialExpressionVectorParameter", -1200, 400,
                           {"ParameterName": "TeamColor", "DefaultValue": {"R": 1, "G": 1, "B": 1, "A": 1}})
            pip = bexpr("MaterialExpressionVectorParameter", -1200, 600,
                        {"ParameterName": "PipColor", "DefaultValue": rgba(bpar.get("PipColor", [0.78, 0.74, 0.64]))})
            index = bexpr("MaterialExpressionScalarParameter", -1200, 800,
                          {"ParameterName": "InstanceIndex", "DefaultValue": 3.0})
            emissive = bexpr("MaterialExpressionScalarParameter", -1200, 1000,
                             {"ParameterName": "PipEmissive", "DefaultValue": float(bpar.get("PipEmissive", 0.35))})
            # centre pips lit for |Index - 2| > 0.5, outer pips for Index > 1.5 (steep saturated ramps, no If node)
            d2 = bexpr("MaterialExpressionSubtract", -900, 800, {"ConstB": 2.0})
            link(index, "", d2, "A")
            a2 = bexpr("MaterialExpressionAbs", -760, 800)
            link(d2, "", a2, "")
            c_off = bexpr("MaterialExpressionSubtract", -620, 800, {"ConstB": 0.5})
            link(a2, "", c_off, "A")
            c_k = bexpr("MaterialExpressionMultiply", -480, 800, {"ConstB": 1000.0})
            link(c_off, "", c_k, "A")
            centre_on = bexpr("MaterialExpressionSaturate", -340, 800)
            link(c_k, "", centre_on, "")
            o_off = bexpr("MaterialExpressionSubtract", -900, 950, {"ConstB": 1.5})
            link(index, "", o_off, "A")
            o_k = bexpr("MaterialExpressionMultiply", -760, 950, {"ConstB": 1000.0})
            link(o_off, "", o_k, "A")
            outer_on = bexpr("MaterialExpressionSaturate", -620, 950)
            link(o_k, "", outer_on, "")
            g_lit = bexpr("MaterialExpressionMultiply", -200, 700)
            link(vc, "G", g_lit, "A")
            link(centre_on, "", g_lit, "B")
            b_lit = bexpr("MaterialExpressionMultiply", -200, 900)
            link(vc, "B", b_lit, "A")
            link(outer_on, "", b_lit, "B")
            lit_sum = bexpr("MaterialExpressionAdd", -60, 800)
            link(g_lit, "", lit_sum, "A")
            link(b_lit, "", lit_sum, "B")
            lit = bexpr("MaterialExpressionSaturate", 80, 800)
            link(lit_sum, "", lit, "")
            band = bexpr("MaterialExpressionLinearInterpolate", -900, 300)
            link(base_col, "", band, "A")
            link(team_b, "", band, "B")
            link(vc, "R", band, "Alpha")
            colour = bexpr("MaterialExpressionLinearInterpolate", 220, 300)
            link(band, "", colour, "A")
            link(pip, "", colour, "B")
            link(lit, "", colour, "Alpha")
            glow = bexpr("MaterialExpressionMultiply", 220, 600)
            link(pip, "", glow, "A")
            link(lit, "", glow, "B")
            glow_k = bexpr("MaterialExpressionMultiply", 360, 600)
            link(glow, "", glow_k, "A")
            link(emissive, "", glow_k, "B")
            rough = bexpr("MaterialExpressionConstant", 220, 1000, {"R": float(bpar.get("Roughness", 0.6))})
            base_wiring = {"MP_BaseColor": (colour, ""), "MP_EmissiveColor": (glow_k, ""), "MP_Roughness": (rough, "")}
            for prop, (ref, out) in base_wiring.items():
                ue.call("material", "connect_to_output", {"expression": ref, "output_name": out, "material_property": prop})
            ue.call("material", "recompile", {"material_or_function": bmat})
        # team colour instances: children of the atlas material, or of the base material when the team colour lives on
        # the base (vertex-mask); the default instance goes on the base, and on the figure unless it is a base child
        instances_parent_pkg = names["base_material"] if bmat else mat_pkg
        for name, color in sorted(u["instances"].items()):
            pkg = names["instance:" + name]
            track(ue.call("instance", "create", {"folder_path": pkg.rsplit("/", 1)[0], "asset_name": name,
                                                 "parent": bmat or mat}))
            ue.call("instance", "set_vector_parameter", {"instance": ue_obj(pkg), "name": "TeamColor",
                                                         "value": dict(zip("rgba", color))})
    # meshes: editor Python with an explicit legacy FbxFactory (UE_PY_IMPORT_FBX): normal import method pinned, Nanite
    # off, vertex colours only for a vertex-mask base (the MCP import_file takes neither option; T3.1, W4-B)
    sk_pkg, base_pkg = names["skeletal"], names["base"]
    vertex_mask_base = base_mode == "vertex-mask"
    imports = {}
    for key, pkg, asset, kind, vc in (("skeletal", sk_pkg, u["skeletal_asset"], "skeletal", "ignore"),
                                      ("base", base_pkg, u["base_asset"], "static",
                                       "replace" if vertex_mask_base else "ignore")):
        import_args = {
            "kind": kind, "folder_path": pkg.rsplit("/", 1)[0], "asset_name": asset,
            "source_file": str(src_paths[key]), "import_materials": False, "import_textures": False,
            "combine_meshes": True, "vertex_colors": vc, "normal_import_method": UE_NORMAL_IMPORT_METHOD}
        if key == "skeletal" and target_skeleton:
            import_args["skeleton"] = ue_object_path(target_skeleton)
        if key == "base" and u.get("base_generate_lightmap_uvs") is not None:
            import_args["generate_lightmap_uvs"] = bool(u["base_generate_lightmap_uvs"])
        res = ue_import_fbx(ue, staging, key, import_args)
        track([{"refPath": x} for x in res.get("imported") or []
               if not target_skeleton or ue_package(x) != target_skeleton])
        imports[key] = res
    base_vc = None
    if vertex_mask_base:
        base_vc = {"import": "editor Python FbxImportUI (VertexColorImportOption Replace) through the MCP console",
                   "script_sha256": hashlib.sha256(UE_PY_IMPORT_FBX.encode("utf-8")).hexdigest()}
    fbx_log = []
    if log_before is not None:
        try:
            entries = ue.call("logs", "GetLogEntries", {"category": "LogFbx", "pattern": "", "maxEntries": 0}) or []
            fbx_log = [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", e) for e in entries[log_before:]]
        except PipelineError:
            fbx_log = None
    sk, base = ue_obj(sk_pkg), ue_obj(base_pkg)
    if um:
        # um-master: the figure shows the default team MI of the figure, the base the default team MI of the base
        sk_material_pkg = names["team:figure:" + u["default_team"]]
        default_mi_pkg = names["team:base:" + u["default_team"]]
    else:
        default_mi_pkg = names["instance:" + u["default_instance"]]
        # the figure shows the default team instance, or the atlas material itself when the instances belong to the base
        sk_material_pkg = mat_pkg if bmat else default_mi_pkg
    default_mi = ue_obj(default_mi_pkg)
    sk_slots = ue.call("skeletal", "get_material_slots", {"mesh": sk}) or []
    for slot in sk_slots:
        ue.call("skeletal", "set_material", {"mesh": sk, "slot_name": slot, "material": ue_obj(sk_material_pkg)})
    base_slots = ue.call("static", "get_material_slots", {"mesh": base}) or []
    for slot in base_slots:
        ue.call("static", "set_material", {"mesh": base, "slot_name": slot, "material": default_mi})
    for sock in ue.call("skeletal", "get_socket_names", {"mesh": sk}) or []:
        ue.call("skeletal", "remove_socket", {"mesh": sk, "socket_name": sock})
    planned_sockets = candidate_socket_plan(profile, build)
    for sock in planned_sockets:
        ue.call("skeletal", "add_socket", {"mesh": sk, "socket_name": sock["name"], "bone_name": sock["ue_bone"]})
        x, y, z = sock["location_uu"]
        ue.call("skeletal", "set_socket_transform", {"mesh": sk, "socket_name": sock["name"], "transform": {
            "location": {"x": x, "y": y, "z": z}, "rotation": {"pitch": 0, "yaw": 0, "roll": 0},
            "scale": {"x": 1, "y": 1, "z": 1}}})
    # UE 5.9's asset listing can omit newly created packages until they are saved.
    # Save the packages returned by this import before checking the folder contents.
    saved = ue.call("asset", "save_assets", {"asset_paths": sorted(set(created))})
    after = ue_listing(ue, folder)
    rec["ue_owned_assets"] = sorted(set(after) | set(created))
    ctx.save()
    ctx.journal("ue_assets_owned", assets=rec["ue_owned_assets"], deleted_previous=deleted)

    # ---------------------------------------------------------------- measurements
    checks, measured, proposals = {}, {}, {}

    def check(name, passed, value=None, expected=None, note=None):
        item = {"passed": bool(passed), "measured": value}
        if expected is not None:
            item["expected"] = expected
        if note:
            item["note"] = note
        checks[name] = item

    expected_assets = sorted(names.values())
    check("assets_exactly_as_planned", sorted(after) == expected_assets, after, expected_assets,
          "no stale assets, no extra imports")
    dupes = [a for a in after if re.search(r"_\d+$", a) and re.sub(r"_\d+$", "", a) in expected_assets]
    check("no_numbered_duplicates", not dupes, dupes)
    classes = {}
    for key, pkg in sorted(names.items()):
        classes[key] = str(ue.call("asset", "get_asset_class", {"asset_path": pkg})).rsplit(".", 1)[-1]
    want = {"skeletal": "SkeletalMesh", "base": "StaticMesh"}
    if "skeleton" in names:
        want["skeleton"] = "Skeleton"
    if "material" in names:
        want["material"] = "Material"
    if "base_material" in names:
        want["base_material"] = "Material"
    want.update({k: "MaterialInstanceConstant" for k in names if k.startswith(("instance:", "team:", "extra:"))
                 or k in ("figure_instance", "base_instance")})
    want.update({k: "Texture2D" for k in names if k.startswith("texture:")})
    check("asset_classes", classes == want, classes, want)
    tex = {}
    for key, tcfg in sorted(textures.items()):
        ref = ue_obj(names["texture:" + key])
        size = ue.call("texture", "get_size", {"texture": ref}) or {}
        extra_p = tcfg.get("properties") or {}
        props = getp(ref, ["SRGB", "CompressionSettings", "bFlipGreenChannel"] + sorted(extra_p))
        tex[key] = {"size": [size.get("x"), size.get("y")], "properties": props}
        want_p = {"SRGB": tcfg["srgb"], "CompressionSettings": tcfg["compression"]}
        if "flip_green" in tcfg:
            want_p["bFlipGreenChannel"] = tcfg["flip_green"]
        want_p.update(extra_p)
        # LD-merlin-ue: a non-atlas input (the 16 x 16 class LUT) names its own size (ue.textures.<key>.px)
        tex[key]["ok"] = (tex[key]["size"] == (tcfg.get("px") or [atlas["size"]] * 2) and
                          all(props.get(k) == v for k, v in want_p.items()))
    measured["textures"] = tex
    check("textures_size_colour_space_compression", all(t["ok"] for t in tex.values()), tex,
          {k: {"size": [atlas["size"]] * 2, "SRGB": c["srgb"], "CompressionSettings": c["compression"]}
           for k, c in textures.items()})
    if um:
        um_master_checks(ue, u, names, um, getp, check, measured)
    else:
        graph = {}
        for prop, (ref, out) in wiring.items():
            src = ue.call("material", "get_property_input", {"material": mat, "material_property": prop}) or {}
            graph[prop] = {"expression": (src.get("expression") or {}).get("refPath", "").rsplit(":", 1)[-1],
                           "output": src.get("output_name"),
                           "ok": (src.get("expression") or {}).get("refPath") == ref.get("refPath") and
                                 (src.get("output_name") or "") == out}
        samplers = {k: getp(v, ["ParameterName", "Texture", "SamplerType"]) for k, v in sorted(samplers_used.items())}
        mat_props = getp(mat, ["bUsedWithSkeletalMesh", "TwoSided", "BlendMode", "ShadingModel"])
        measured["material"] = {"team_color_mode": team_mode, "outputs": graph, "samplers": samplers, "properties": mat_props}
        check("material_graph_bc_teamcolor_normal_orm", all(g["ok"] for g in graph.values()) and
              mat_props.get("bUsedWithSkeletalMesh") is True and mat_props.get("BlendMode") == "BLEND_Opaque",
              measured["material"], note="BaseColor per ue.team_color_mode %s (%s)" % (team_mode, {
                  "multiply": "BC x TeamColor", "mask": "lerp(BC, BC x TeamColor, TeamMask.R)", "none": "BC"}[team_mode]))
        if bmat:
            bgraph = {}
            for prop, (ref, out) in base_wiring.items():
                src = ue.call("material", "get_property_input", {"material": bmat, "material_property": prop}) or {}
                bgraph[prop] = {"expression": (src.get("expression") or {}).get("refPath", "").rsplit(":", 1)[-1],
                                "output": src.get("output_name"),
                                "ok": (src.get("expression") or {}).get("refPath") == ref.get("refPath") and
                                      (src.get("output_name") or "") == out}
            bprops = getp(bmat, ["BlendMode", "ShadingModel", "TwoSided"])
            measured["base_material"] = {"mode": base_mode, "outputs": bgraph, "properties": bprops,
                                         "parameters": ["BaseColor", "TeamColor", "PipColor", "InstanceIndex", "PipEmissive"]}
            check("base_material_graph_vertex_mask", all(g["ok"] for g in bgraph.values())
                  and bprops.get("BlendMode") in (None, "BLEND_Opaque"), measured["base_material"],
                  note="BaseColor = lerp(lerp(BaseColor, TeamColor, VertexColor.R), PipColor, lit), Emissive = PipColor x "
                       "lit x PipEmissive, lit = saturate(G x [|InstanceIndex - 2| > 0.5] + B x [InstanceIndex > 1.5]) "
                       "(base_parametric.mask; live frames: P17 control scene, stage 3 T3.1)")
            aid = getp(base, ["AssetImportData"]).get("AssetImportData")
            aid = aid if isinstance(aid, dict) else {"refPath": aid}
            base_vc = dict(base_vc or {}, asset_import_option=getp(aid, ["VertexColorImportOption"]).get(
                "VertexColorImportOption") if aid.get("refPath") else None)
            measured["base_vertex_colors"] = base_vc
            check("base_vertex_colors_imported", base_vc.get("asset_import_option") == "Replace", base_vc,
                  {"asset_import_option": "Replace"},
                  "the vertex-mask material needs the base's vertex colours (AssetImportData of the base)")
        inst = {}
        for name, color in sorted(u["instances"].items()):
            ref = ue_obj(names["instance:" + name])
            value = ue.call("instance", "get_vector_parameter", {"instance": ref, "name": "TeamColor"}) or {}
            parent = getp(ref, ["Parent"]).get("Parent")
            parent = parent.get("refPath") if isinstance(parent, dict) else parent
            inst[name] = {"TeamColor": {k: round(float(value.get(k, -1)), 4) for k in "rgba"},
                          "parent": parent, "ok": all(abs(float(value.get(k, -1)) - c) < 1e-3 for k, c in zip("rgba", color))
                          and ue_package(parent or "") == instances_parent_pkg}
        check("team_color_instances", all(i["ok"] for i in inst.values()), inst, {"parent": instances_parent_pkg})

    if target_skeleton:
        read_back = ue_package((imports.get("skeletal") or {}).get("skeleton_read_back") or "")
        measured["target_skeleton"] = {"planned": target_skeleton, "read_back": read_back,
                                       "owned_by_run": target_skeleton in (rec.get("ue_owned_assets") or [])}
        check("skeleton_is_canonical_target", read_back == target_skeleton and
              not measured["target_skeleton"]["owned_by_run"], measured["target_skeleton"], target_skeleton,
              "0.8.0: the mesh is imported onto the existing canonical skeleton (ue.target_skeleton); no "
              "<asset>_Skeleton is created, the skeleton is not owned (a reimport never deletes it)")
    bones = ue.call("skeletal", "get_bone_names", {"mesh": sk}) or []
    want_bones = [b[0].replace(".", "_") for b in profile["armature"]["bones"]]
    extra = [b for b in bones if b not in want_bones]
    parents = {b: ue.call("skeletal", "get_bone_parent", {"mesh": sk, "bone_name": b}) for b in bones}
    want_parent = {b[0].replace(".", "_"): (b[1] or "").replace(".", "_") for b in profile["armature"]["bones"]}
    armature_node = profile["armature"]["object"]
    root = profile["armature"]["bones"][0][0]
    hierarchy_ok = all(parents.get(b) == p for b, p in want_parent.items() if b != root)
    root_parent = parents.get(root)
    measured["skeleton"] = {"bones_in_order": bones, "count": len(bones), "bone0": bones[0] if bones else None,
                            "root_parent": root_parent, "extra_bones": extra}
    check("bones_profile_17_present_with_hierarchy", all(b in bones for b in want_bones) and hierarchy_ok,
          {"profile_bones_found": sum(b in bones for b in want_bones), "hierarchy_ok": hierarchy_ok},
          len(want_bones))
    check("bone0_is_armature_object_node", bones[:1] == [armature_node] and extra == [armature_node]
          and root_parent == armature_node, measured["skeleton"],
          {"bone0": armature_node, "total": len(want_bones) + 1},
          "legacy FBX importer turns the Blender armature object into bone 0 (same as /Game/ART004 and v2 imports); "
          "root motion is read from this bone (ue-pipeline-traps)")
    sk_bounds = ue.call("skeletal", "get_bounds", {"mesh": sk}) or {}
    lo_u, hi_u = ue_minmax(sk_bounds)
    exp_b = build["expected_ue_bounds_uu_at_import_scale_1"]["skeletal_blender_axes"]
    tol = m["config"]["ue"].get("dimension_tolerance") or DEFAULT_UE_DIMENSION_TOLERANCE
    tol_uu = max(0.05, tol)  # absolute uu; bounds are exact copies of the FBX data
    maps = match_axis_map(exp_b["min"], exp_b["max"], lo_u, hi_u, tol_uu) if lo_u else []
    measured["skeletal_bounds_uu"] = {"min": [round(v, 4) for v in lo_u], "max": [round(v, 4) for v in hi_u]} if lo_u else None
    measured["axis_mapping"] = maps
    fronts = sorted({mp["blender_front_minus_y_becomes"] for mp in maps})
    # opt-in axes.front_from_best_bound_fit (pilot 2026-10-14, Ancient Leshen): a figure whose front/back depth is
    # symmetric within the tolerance matches a map and its front/back mirror; keep only the maps within 5x the best
    # error (true map 0.0005 uu vs mirror 0.0315 uu). Off by default: every existing profile keeps the old check.
    if len(fronts) > 1 and (profile.get("axes") or {}).get("front_from_best_bound_fit"):
        best = min(mp["max_error_uu"] for mp in maps)
        keep = [mp for mp in maps if mp["max_error_uu"] <= max(5.0 * best, 0.005)]
        measured["axis_mapping_rejected_by_best_fit"] = [mp for mp in maps if mp not in keep]
        maps = keep
        fronts = sorted({mp["blender_front_minus_y_becomes"] for mp in maps})
    check("skeletal_bounds_match_build_front_unambiguous", len(maps) >= 1 and len(fronts) == 1,
          {"maps": maps, "fronts": fronts},
          note="authored Blender bounds from the build report (cm, front -Y) mapped onto UE bounds, tolerance "
               "%.2f uu. A figure symmetric left/right within the tolerance (Harpy's wings) matches a map and its "
               "mirror; bounds cannot tell them apart, but every matching map must send the front to one axis" % tol_uu)
    front = fronts[0] if len(fronts) == 1 else None
    axes_cfg = profile.get("axes") or {}
    want_front = axes_cfg.get("expected_ue_front")
    check("front_axis_as_fbx_preset", want_front is not None and front == want_front,
          {"authored_front_minus_y_becomes": front}, want_front,
          axes_cfg.get("expected_ue_front_source") or "profile axes.expected_ue_front")
    predicted = build["expected_ue_bounds_uu_at_import_scale_1"].get("skeletal_ue_predicted")
    check("skeletal_bounds_equal_um_fbx_v1_prediction", bool(predicted and lo_u) and
          all(abs(a - b) <= tol_uu for a, b in zip(predicted["min"] + predicted["max"], lo_u + hi_u)),
          measured["skeletal_bounds_uu"], predicted,
          "build report: export-frame bounds mapped as UE (x, -y, z) (ART-001); tolerance %.2f uu" % tol_uu)
    # height by profile: the UE bounds top is the skeletal top of the build (a weapon or a crystal may reach above
    # the figure); the figure top (scale.top_part) is checked against scale.figure_height_m from the build report
    height_uu = profile["scale"]["figure_height_m"] * 100.0
    figure = build.get("figure") or {}
    skeletal_top_uu = exp_b["max"][2]
    figure_top_uu = round(figure["figure_top_m"] * 100.0, 4) if figure.get("figure_top_m") is not None else skeletal_top_uu
    measured["height"] = {"ue_skeletal_top_uu": round(hi_u[2], 4) if hi_u else None,
                          "build_skeletal_top_uu": skeletal_top_uu, "build_figure_top_uu": figure_top_uu,
                          "top_part": figure.get("top_part"), "profile_figure_height_uu": height_uu}
    check("skeletal_top_as_build", hi_u is not None and abs(hi_u[2] - skeletal_top_uu) <= tol_uu,
          measured["height"], skeletal_top_uu,
          "UE bounds top = highest skeletal vertex of the build (body and weapon), tolerance %.2f uu" % tol_uu)
    check("figure_height_as_profile", abs(figure_top_uu - height_uu) <= tol_uu, measured["height"], height_uu,
          "figure top (profile scale.top_part %s; whole-figure flow: the skeletal top) = scale.figure_height_m"
          % figure.get("top_part"))
    ref_cfg = u.get("reference_skeletal_for_axes")
    if isinstance(ref_cfg, str):
        ref_cfg = {"asset": ref_cfg}
    if ref_cfg:
        ref_asset = ref_cfg["asset"]
        try:
            present = bool(ue.call("asset", "exists", {"path": ref_asset}))
            r_lo, r_hi = ue_minmax(ue.call("skeletal", "get_bounds", {"mesh": ue_obj(ref_asset)}) or {}) \
                if present else (None, None)
            relation = match_xy_map(r_lo, r_hi, lo_u, hi_u, tol_uu) if (r_lo and lo_u) else []
            ref_front = ref_cfg.get("ue_front")
            ref_front_in_candidate = [rel["maps_axis"].get(ref_front) for rel in relation] if ref_front else []
            measured["reference"] = {"asset": ref_asset, "present": present,
                                     "min": [round(v, 4) for v in r_lo] if r_lo else None,
                                     "max": [round(v, 4) for v in r_hi] if r_hi else None,
                                     "reference_ue_front": ref_front, "maps_reference_onto_candidate": relation,
                                     "reference_front_lands_on": ref_front_in_candidate}
            check("reference_front_lands_on_candidate_front",
                  present and len(relation) == 1 and ref_front_in_candidate == [want_front], measured["reference"],
                  {"unique_map": True, "reference_front_lands_on": want_front},
                  "read-only get_bounds of %s (same Tripo geometry; its front %s is %s)"
                  % (ref_asset, ref_front, ref_cfg.get("ue_front_status") or "measured"))
        except PipelineError as exc:
            measured["reference"] = {"asset": ref_asset, "error": str(exc)[:300]}
            check("reference_front_lands_on_candidate_front", False, measured["reference"])
    slot_mats = {s: ue_package(ue.call("skeletal", "get_material", {"mesh": sk, "slot_name": s}) or "")
                 for s in sk_slots}
    want_slots = build["checks"]["roundtrip_material_slots"]["measured"]["skeletal_unique"]
    check("skeletal_material_slots", sorted(sk_slots) == sorted(want_slots) and
          all(v == sk_material_pkg for v in slot_mats.values()),
          {"slots": sk_slots, "assigned": slot_mats}, {"slots": want_slots, "material": sk_material_pkg})
    measured["skeletal_lod0"] = {"sections": ue.call("skeletal", "get_section_count", {"mesh": sk, "lod_index": 0}),
                                 "vertices": ue.call("skeletal", "get_vertex_count", {"mesh": sk, "lod_index": 0}),
                                 "lods": ue.call("skeletal", "get_lod_count", {"mesh": sk}),
                                 "triangles": "not measured: SkeletalMeshTools has no triangle count"}
    if u.get("measure_skeletal_triangles"):
        # 0.7.0: triangles per LOD read in the editor (GeometryScript), compared with the build's round trip
        lods = measured["skeletal_lod0"]["lods"]
        tri = ue_editor_measure(ue, staging, "skeletal_triangles", UE_PY_MEASURE_SKELETAL,
                                {"mesh": ue_object_path(sk_pkg), "lods": lods})
        measured["skeletal_lod0"]["triangles"] = (tri.get("triangles") or [None])[0] if not tri.get("error") \
            else "not measured: %s" % tri["error"]
        measured["skeletal_lods"] = tri
        band = skeletal_adopt().expected_skeletal_triangles(build)
        t0 = measured["skeletal_lod0"]["triangles"]
        check("skeletal_triangles_lod0_as_build", isinstance(t0, int) and band["min"] <= t0 <= band["max"],
              t0, band, "Blender round trip %d (%s); UE's mesh build may drop the near-degenerate slivers the build "
                        "counted" % (band["max"], " + ".join(band["meshes"])))
        want_lods = (profile.get("expectations") or {}).get("skeletal_lods")
        if want_lods is not None:
            check("skeletal_lod_count", lods == want_lods and len(tri.get("triangles") or []) == want_lods,
                  {"mcp_get_lod_count": lods, "geometry_script_lods": len(tri.get("triangles") or [])}, want_lods,
                  "the FBX carries LOD0 only; no LODs are generated at import (proposal: LODs are a later decision)")
    sockets = ue.call("skeletal", "get_socket_names", {"mesh": sk}) or []
    sock_detail = {}
    for s in sockets:
        sock_detail[s] = {"bone": ue.call("skeletal", "get_socket_bone", {"mesh": sk, "socket_name": s}),
                          "transform": ue.call("skeletal", "get_socket_transform", {"mesh": sk, "socket_name": s})}
    sock_ok = sockets == [s["name"] for s in planned_sockets] and all(
        sock_detail[s["name"]]["bone"] == s["ue_bone"] and
        all(abs(sock_detail[s["name"]]["transform"]["location"][k] - v) < 1e-4
            for k, v in zip("xyz", s["location_uu"])) for s in planned_sockets)
    measured["sockets_plan"] = planned_sockets
    check("sockets_weapon_head", sock_ok, sock_detail, {s["name"]: s for s in planned_sockets},
          "location per socket: profile location_uu, else the build's UE bone-space prediction "
          "(sockets[].location_uu_for_ue); world placement against target_ue_component_uu needs a live frame")
    base_tris = ue.call("static", "get_triangle_count", {"mesh": base, "lod_index": 0})
    base_bounds = ue.call("static", "get_bounds", {"mesh": base}) or {}
    b_lo, b_hi = ue_minmax(base_bounds)
    fx, fy, fz = [v * 100.0 for v in profile["meshes"]["base"]["footprint_m"]]
    base_name = profile["meshes"]["base"]["object"]
    base_pre = build["meshes_pre_export_m"][base_name]
    source_base_tris = base_pre["triangles"]
    near_degenerate_base_tris = base_pre.get("near_degenerate_triangles", 0)
    min_base_tris = source_base_tris - near_degenerate_base_tris
    base_mat = {s: ue_package(ue.call("static", "get_material", {"mesh": base, "slot_name": s}) or "") for s in base_slots}
    measured["base"] = {"triangles_lod0": base_tris, "min": [round(v, 4) for v in b_lo] if b_lo else None,
                        "max": [round(v, 4) for v in b_hi] if b_hi else None, "slots": base_mat,
                        "vertices_lod0": ue.call("static", "get_vertex_count", {"mesh": base, "lod_index": 0})}
    check("base_triangles", min_base_tris <= base_tris <= source_base_tris, base_tris,
          {"min": min_base_tris, "max": source_base_tris},
          "UE may remove up to %d near-degenerate slivers (area < %s cm2)"
          % (near_degenerate_base_tris, base_pre.get("near_degenerate_area_cm2_below")))
    check("base_footprint_pivot", b_lo is not None and
          all(abs(a - b) <= tol_uu for a, b in zip(b_lo + b_hi, [-fx / 2, -fy / 2, 0, fx / 2, fy / 2, fz])),
          measured["base"], {"min": [-fx / 2, -fy / 2, 0], "max": [fx / 2, fy / 2, fz]})
    check("base_material_slot", len(base_slots) == profile["expectations"]["base_material_slots"] and
          all(v == default_mi_pkg for v in base_mat.values()), base_mat, default_mi_pkg)
    import_contract_checks(ue, imports, sk, base, getp, check, measured, vertex_mask_base)
    want_uv = u.get("expect_uv_channels")
    if want_uv is not None:
        # 0.9.0: UV0 atlas + UV1 in metres (M_UM_Figure_v2 UseUV1Metres) survive the import on both meshes
        uv = {"skeletal_lods_uv_sets": (measured.get("skeletal_lods") or {}).get("uv_sets"),
              "skeletal_uv_error": (measured.get("skeletal_lods") or {}).get("uv_sets_error"),
              "base_uv_channels_lod0": (imports.get("base") or {}).get("uv_channels_lod0"),
              "base_build_generate_lightmap_uvs": (imports.get("base") or {}).get("build_generate_lightmap_uvs"),
              "base_uv_error": (imports.get("base") or {}).get("uv_read_back_error")}
        measured["uv_channels"] = uv
        check("uv_channels_as_profile", (uv["skeletal_lods_uv_sets"] or [None])[0] == want_uv and
              uv["base_uv_channels_lod0"] == want_uv and uv["base_build_generate_lightmap_uvs"] is False, uv,
              {"uv_channels": want_uv, "base_generate_lightmap_uvs": False},
              "UV0 atlas + UV1 in metres; the base must not generate lightmap UVs into UV1")
    dirty = {a: ue.call("asset", "is_dirty", {"asset_path": a}) for a in after}
    check("assets_saved", bool(saved) and not any(dirty.values()), {"save_assets": saved, "dirty": dirty})
    measured["fbx_import_log"] = fbx_log

    # comparisons with proposals (never pass/fail the stage; GD-058 is open)
    lim = profile.get("proposed_limits_for_comparison_only") or {}
    sk_tris = sum(build["roundtrip"]["skeletal"]["meshes"][n]["triangles"] for n in build["roundtrip"]["skeletal"]["meshes"])
    all_tris = sk_tris + (base_tris or 0)
    tri_key = next((k for k in ("hero_triangles", "sidekick_triangles") if lim.get(k)), "hero_triangles")
    proposals = {
        "source": lim.get("source"),
        "hero_triangles": {"measured_skeletal": sk_tris, "measured_with_base": all_tris,
                           "proposed": lim.get(tri_key), "proposed_key": tri_key,
                           "within": bool(lim.get(tri_key)) and lim[tri_key][0] <= all_tris <= lim[tri_key][1]},
        "material_slots": {"measured_skeletal": len(sk_slots), "measured_base": len(base_slots),
                           "proposed_max": lim.get("material_slots_max"),
                           "within": len(sk_slots) <= lim.get("material_slots_max", 99)},
        "texture_px": {"measured": atlas["size"], "proposed": lim.get("texture_px")},
        "height_uu": {"measured_figure_top": figure_top_uu, "measured_skeletal_top": round(hi_u[2], 3) if hi_u else None,
                      "proposed": lim.get("height_uu"),
                      "within": lim.get("height_uu", [0, 0])[0] <= figure_top_uu <= lim.get("height_uu", [0, 0])[1]},
        "base_uu": {"measured": [round(fx, 3), round(fy, 3), round(fz, 3)],
                    "proposed_diameter": lim.get("base_diameter_uu"), "proposed_height": lim.get("base_height_uu")},
    }
    passed = all(c["passed"] for c in checks.values())
    report = {
        "stage": UE_STAGE, "logic": UE_SKELETAL_ADOPT_LOGIC_VERSION if adopted else UE_CANDIDATE_LOGIC_VERSION,
        "candidate_logic": UE_CANDIDATE_LOGIC_VERSION, "profile": profile["profile_id"], "kind": run_profile(m),
        "backend": ue.describe(), "status": "technically_imported" if passed else "failed",
        "inputs": dict(sorted(inputs.items())),
        "destination": {"folder": folder, "assets": names},
        "previous_assets_deleted": deleted, "assets": after,
        "measured": measured, "checks": checks, "passed": passed,
        "comparison_with_proposals_not_budgets": proposals,
        "tool_name_style": ue.tool_name_style,
        "not_checked": [
            "art acceptance, silhouette, lighting, K1/K2/K3 with HUD and boardState (art track)",
            "animation clips and deformation (no clips are imported by this stage)",
            ("skeletal triangle count inside UE: measured through GeometryScript (check skeletal_triangles_lod0_as_build)"
             if u.get("measure_skeletal_triangles") else
             "skeletal triangle count inside UE (no MCP tool); Blender round trip is authoritative"),
            "packaged build / cook of the candidate folder",
            "selection collision capsule (04 §3.1 proposal)",
            ("M_UM_* graphs: verified by tools/tripo-pipeline/um_masters.py verify (graph signature, CPD layout); this "
             "stage checks the parents, parameters and texture/colour values of the MIs") if um else
            ("shared master material (04 §1): the candidate keeps its own %s, like the production import; deviation "
             "recorded (route own-material; the um-master route uses M_UM_Figure / M_UM_BaseMarker)" % u["material"]),
        ],
    }
    out = staging / "ue-import-report.json"
    out.write_text(dump_json(report), encoding="utf-8")
    calls = staging / "ue-mcp-calls.json"
    calls.write_text(dump_json(ue.calls), encoding="utf-8")
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    return StageResult({"reports/ue-import-report.json": out, "reports/ue-mcp-calls.json": calls},
                       {"passed": passed, "failed_checks": failed, "primary_asset": plan["primary"],
                        "kind": run_profile(m), "assets": len(after)},
                       passed, None if passed else "ue-import failed: %s" % ", ".join(failed))
