"""UE static mesh import (lane K waterfall/sea meshes) and full ground import orchestration."""
from __future__ import annotations

from .config import (
    FALL_MATERIAL_PATH,
    KEYS,
    MAPS,
    MATERIAL_PATH,
    MESH_SHA_TAG,
    MESH_VC_TAG,
    PACK_TEXTURES,
    RIPPLE_SET,
    ROOT,
    SEA_MATERIAL_PATH,
    T2B_MI_PREFIX,
    fall_mi_asset,
    has_falls,
    has_sea,
    mi_asset,
    pack_asset,
    planned_assets,
    sea_mi_asset,
    split,
    u,
)
from .mi_params import compare_mesh, fall_mi_want, mi_want, sea_mi_want
from .ue_materials import (
    build_material,
    build_sea_material,
    build_waterfall_material,
    ensure_instance,
    import_texture,
    load_pack,
)


def sm_api():
    """StaticMeshEditorSubsystem (the module is not loaded by -run=pythonscript until asked; UE 5.8)."""
    sms = None
    try:
        u.load_module("StaticMeshEditor")
        sms = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    except Exception:  # noqa: BLE001 - engine / commandlet dependent
        sms = None
    if sms is None and hasattr(u, "EditorStaticMeshLibrary"):
        sms = u.EditorStaticMeshLibrary
    if sms is None:
        raise RuntimeError("StaticMeshEditorSubsystem unavailable (run inside UnrealEditor-Cmd -run=pythonscript)")
    return sms


def _setp(obj, prop: str, value) -> bool:
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception:  # noqa: BLE001 - optional property (engine version)
        return False


def import_static_mesh(source: str, asset: str, vertex_colors: str = "ignore", scale: float = 1.0) -> dict:
    """One FBX -> one static mesh (combine meshes, normals imported, no materials / textures / collision / Nanite);
    vertex_colors 'replace' keeps the FBX Col layer (lane K masks), 'ignore' drops it."""
    folder, leaf = split(asset)
    o = u.FbxImportUI()
    o.set_editor_property("automated_import_should_detect_type", False)
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    o.set_editor_property("original_import_type", u.FBXImportType.FBXIT_STATIC_MESH)
    o.set_editor_property("import_materials", False)
    o.set_editor_property("import_textures", False)
    o.set_editor_property("import_animations", False)
    d = o.get_editor_property("static_mesh_import_data")
    d.set_editor_property("combine_meshes", True)
    vco = u.VertexColorImportOption
    d.set_editor_property("vertex_color_import_option", vco.REPLACE if vertex_colors == "replace" else vco.IGNORE)
    d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    d.set_editor_property("import_uniform_scale", float(scale))
    res = {"factory": "FbxFactory", "vertexColors": vertex_colors, "importUniformScale": float(scale),
           "autoGenerateCollisionOff": _setp(d, "auto_generate_collision", False),
           "buildNaniteOff": _setp(d, "build_nanite", False)}
    t = u.AssetImportTask()
    t.set_editor_property("filename", source)
    t.set_editor_property("destination_path", folder)
    t.set_editor_property("destination_name", leaf)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    t.set_editor_property("factory", u.FbxFactory())
    t.set_editor_property("options", o)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    res["imported"] = [str(x) for x in t.get_editor_property("imported_object_paths")]
    if not res["imported"]:
        raise RuntimeError(f"the import of {source} produced no assets")
    return res


def ensure_decor_mesh(mesh, slot_material) -> list:
    """Nanite off, no simple collision + simple-as-complex (no collision data), every slot -> slot_material (None =
    leave the slots). Returns the changes."""
    sms = sm_api()
    changes = []
    nanite = mesh.get_editor_property("nanite_settings")
    if nanite.get_editor_property("enabled"):
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        changes.append("nanite off")
    if sms.get_simple_collision_count(mesh) > 0:
        sms.remove_collisions(mesh)
        changes.append("simple collision removed")
    try:
        body = mesh.get_editor_property("body_setup")
        flag = u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
        if body is not None and body.get_editor_property("collision_trace_flag") != flag:
            body.set_editor_property("collision_trace_flag", flag)
            changes.append("collision trace simple-as-complex")
    except Exception as exc:  # noqa: BLE001 - optional hardening
        changes.append(f"collision trace flag not set ({type(exc).__name__}: {exc})")
    if slot_material is not None:
        for index in range(len(mesh.get_editor_property("static_materials"))):
            current = mesh.get_material(index)
            if current is None or current.get_path_name() != slot_material.get_path_name():
                mesh.set_material(index, slot_material)
                changes.append(f"slot {index} -> {slot_material.get_name()}")
    return changes


def measure_mesh(mesh, item: dict) -> dict:
    sms = sm_api()
    box = mesh.get_bounding_box()
    mn, mx = box.min, box.max
    out = {"boundsMin": [round(mn.x, 3), round(mn.y, 3), round(mn.z, 3)],
           "boundsMax": [round(mx.x, 3), round(mx.y, 3), round(mx.z, 3)],
           "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
           "simpleCollision": int(sms.get_simple_collision_count(mesh)),
           "slots": [mesh.get_material(i).get_path_name() if mesh.get_material(i) else None
                     for i in range(len(mesh.get_editor_property("static_materials")))]}
    try:
        out["trianglesLod0"] = int(mesh.get_num_triangles(0))
    except Exception:  # noqa: BLE001 - not exposed in every engine version
        out["trianglesLod0"] = None
    try:
        out["hasVertexColors"] = bool(sms.has_vertex_colors(mesh))
    except Exception as exc:  # noqa: BLE001 - measurement only
        out["hasVertexColors"] = f"n/a ({type(exc).__name__})"
    try:  # P5c: M_EnvSea graph 2 reads the sea ring's UV1 (distance from the inner edge) for the surf
        out["uvChannels"] = int(sms.get_num_uv_channels(mesh, 0))
    except Exception as exc:  # noqa: BLE001 - measurement only
        out["uvChannels"] = f"n/a ({type(exc).__name__})"
    out.update(compare_mesh(out, item))
    return out


def import_env_meshes(key: str, items: dict, materials: dict, force: bool) -> tuple[dict, bool]:
    """Imports / updates the lane K meshes of one map (plan_meshes items) and binds their slots (materials = {part:
    material or None}). Idempotent: MESH_SHA_TAG / MESH_VC_TAG per mesh."""
    eal = u.EditorAssetLibrary
    out, ok = {}, True
    for part, it in items.items():
        r = {"asset": it["asset"]}
        out[part] = r
        if not it.get("ok"):
            r.update(action="skipped", error=it.get("error"))
            ok = False
            continue
        try:
            mesh = u.load_asset(it["asset"]) if eal.does_asset_exist(it["asset"]) else None
            if (mesh is not None and not force and eal.get_metadata_tag(mesh, MESH_SHA_TAG) == it["sha256"]
                    and eal.get_metadata_tag(mesh, MESH_VC_TAG) == it["vertexColors"]):
                r["action"] = "unchanged"
            else:
                r.update(import_static_mesh(it["source"], it["asset"], it["vertexColors"]),
                         action="reimported" if mesh is not None else "imported")
                mesh = u.load_asset(it["asset"])
                if mesh is None or not isinstance(mesh, u.StaticMesh):
                    raise RuntimeError(f"{it['asset']} is not a static mesh after the import")
                eal.set_metadata_tag(mesh, MESH_SHA_TAG, it["sha256"])
                eal.set_metadata_tag(mesh, MESH_VC_TAG, it["vertexColors"])
            material = materials.get(part)
            if material is None:
                r["warning"] = f"no material for the {part} slots (left as imported)"
            r["changes"] = ensure_decor_mesh(mesh, material)
            if r["changes"] or r["action"] != "unchanged":
                if not eal.save_loaded_asset(mesh, False):
                    raise RuntimeError(f"could not save {it['asset']}")
            m = r["measure"] = measure_mesh(mesh, it)
            problems = []
            if m["nanite"]:
                problems.append("nanite still on")
            if m["simpleCollision"]:
                problems.append("simple collision left")
            if not (m.get("bounds") or {}).get("ok", True):
                problems.append(f"bounds differ from the build: {m.get('bounds')}")
            if (m.get("triangles") or {}).get("ok") is False:
                problems.append(f"triangles differ from the build: {m.get('triangles')}")
            if it["vertexColors"] == "replace" and m.get("hasVertexColors") is False:
                problems.append("vertex colours missing (REPLACE)")
            if part == "sea" and isinstance(m.get("uvChannels"), int) and m["uvChannels"] < 2:
                problems.append("sea ring without UV1 (the M_EnvSea surf distance): re-import")
            if len(m["slots"]) != it.get("slots", len(m["slots"])):
                problems.append(f"{len(m['slots'])} slots, the build has {it.get('slots')}")
            r["problems"] = problems
            ok = ok and not problems
        except Exception as exc:  # noqa: BLE001 - report and continue
            r["error"] = f"{type(exc).__name__}: {exc}"
            ok = False
    return out, ok


def run_import(pl: dict, params: dict, keys: list[str], force: bool) -> tuple[dict, bool]:
    result, ok = {"sets": {}, "maps": {}}, True
    textures = {}
    for set_id, item in pl["sets"].items():
        out = {}
        result["sets"][set_id] = out
        for key, t in item["textures"].items():
            if not t.get("ok"):
                out[key] = {"action": "skipped", "error": t.get("error")}
                ok = False
                continue
            try:
                out[key] = import_texture(t["source"], t["sha256"], t["asset"], key, force)
                textures[(set_id, key)] = u.load_asset(t["asset"])
            except Exception as exc:  # noqa: BLE001 - report and continue
                out[key] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
                ok = False
    ripple = textures.get((RIPPLE_SET, "N"))
    splats, auxes = {}, {}
    for key in keys:
        m = pl["maps"][key]
        out = {}
        result["maps"][key] = out
        if not m.get("ok"):
            out["splat"] = {"action": "skipped", "error": m.get("error")}
            ok = False
            continue
        for kind, src, sha, asset, store in (("splat", "source", "sha256", "splatAsset", splats),
                                             ("aux", "auxSource", "auxSha256", "auxAsset", auxes)):
            try:
                out[kind] = import_texture(m[src], m[sha], m[asset], "Splat" if kind == "splat" else "Aux", force)
                store[key] = u.load_asset(m[asset])
            except Exception as exc:  # noqa: BLE001
                out[kind] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
                ok = False
    ready = [k for k in keys if k in splats and k in auxes and ripple is not None
             and all((lay["set"], kk) in textures for lay in params["maps"][k]["layers"] for kk in KEYS)]
    if not ready:
        result["material"] = {"action": "skipped", "error": "no map has all its textures"}
        return result, False
    first = ready[0]
    defaults = {f"L{i}_{k}": textures[(lay["set"], k)] for i, lay in enumerate(params["maps"][first]["layers"])
                for k in KEYS}
    try:
        result["material"] = build_material(defaults, splats[first], auxes[first], ripple, force)
        material = u.load_asset(MATERIAL_PATH)
    except Exception as exc:  # noqa: BLE001
        result["material"] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
        return result, False
    pack_tex, pack_src = load_pack(ripple)  # P5c: the Water Materials textures (CC BY 4.0) or the stand-ins
    result["pack"] = {param: {"asset": pack_asset(param), "source": pack_src[param],
                              "texture": pack_tex[param].get_path_name() if pack_tex[param] else None}
                      for param in PACK_TEXTURES}
    sea_material = None
    if any(has_sea(params, k) for k in ready):
        try:
            result["seaMaterial"] = build_sea_material(pack_tex, force)
            sea_material = u.load_asset(SEA_MATERIAL_PATH)
        except Exception as exc:  # noqa: BLE001
            result["seaMaterial"] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
            ok = False
    fall_material = None
    if any(has_falls(params, k) for k in ready):
        try:
            result["waterfallMaterial"] = build_waterfall_material(ripple, pack_tex["FallStreakTex"], force)
            fall_material = u.load_asset(FALL_MATERIAL_PATH)
        except Exception as exc:  # noqa: BLE001
            result["waterfallMaterial"] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
            ok = False
    for key in keys:
        if key not in ready:
            result["maps"][key]["materialInstance"] = {"action": "skipped", "error": "textures missing"}
            ok = False
            continue
        try:
            want = mi_want(key, params, textures, splats[key], pl["maps"][key]["splatRect"], auxes[key], ripple)
            result["maps"][key]["materialInstance"] = ensure_instance(mi_asset(key), material, want)
        except Exception as exc:  # noqa: BLE001
            result["maps"][key]["materialInstance"] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
            ok = False
        if has_falls(params, key):
            if fall_material is None:
                result["maps"][key]["waterfallInstance"] = {"action": "skipped", "error": "no M_EnvWaterfall"}
                ok = False
                continue
            try:
                result["maps"][key]["waterfallInstance"] = ensure_instance(
                    fall_mi_asset(key), fall_material,
                    fall_mi_want(key, params, ripple, pack_tex["FallStreakTex"], pack_src["FallStreakTex"]))
            except Exception as exc:  # noqa: BLE001
                result["maps"][key]["waterfallInstance"] = {"action": "failed",
                                                            "error": f"{type(exc).__name__}: {exc}"}
                ok = False
        if has_sea(params, key):
            if sea_material is None:
                result["maps"][key]["seaInstance"] = {"action": "skipped", "error": "no M_EnvSea"}
                ok = False
            else:
                try:
                    result["maps"][key]["seaInstance"] = ensure_instance(
                        sea_mi_asset(key), sea_material, sea_mi_want(key, params, pack_tex, pack_src))
                except Exception as exc:  # noqa: BLE001
                    result["maps"][key]["seaInstance"] = {"action": "failed", "error": f"{type(exc).__name__}: {exc}"}
                    ok = False
        items = pl["maps"][key].get("meshes") or {}
        if items:
            eal = u.EditorAssetLibrary

            def load(path):
                return u.load_asset(path) if eal.does_asset_exist(path) else None
            fall_mi = load(fall_mi_asset(key)) if has_falls(params, key) else None
            mats = {"sheet": fall_mi, "foam": fall_mi, "lip": load(f"{T2B_MI_PREFIX}{MAPS[key]}"),
                    "sea": load(sea_mi_asset(key)) if has_sea(params, key) else None}
            result["maps"][key]["meshes"], meshes_ok = import_env_meshes(key, items, mats, force)
            ok = ok and meshes_ok
    listing = sorted(str(p).split(".")[0] for p in u.EditorAssetLibrary.list_assets(ROOT, recursive=True,
                                                                                      include_folder=False))
    result["folder"] = {"assets": len(listing), "foreign": [a for a in listing if a not in planned_assets(params)]}
    return result, ok
