"""Finalize Sinbad's base Skin-1 mesh material bindings + all 7 Sinbad CPD masters + all 4 translucent Ash-height CPD masters."""
import json
import sys
import traceback
from pathlib import Path
import unreal as u

MOD_DIR = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\tools\art\modular")
sys.path.insert(0, str(MOD_DIR))

import upgrade_modular_materials_cpd as cpd_mod
import setup_modular_combat_and_retarget as ret_mod

OUT_REPORT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\sherlock-holmes-modular\work\ue5_finalize_sinbad_cpd_report.json")


def rebuild_flask_liquid_masked():
    """M_Mod_FlaskLiquid was originally BLEND_OPAQUE (not translucent), so rebuild its 3 original parameters
    (LiquidColor, EmissiveStrength, Roughness) cleanly and upgrade via upgrade_opaque_master -> BLEND_MASKED!"""
    mat_path = "/Game/Experiments/DrJekyllModular/Materials/M_Mod_FlaskLiquid"
    mat = u.load_asset(mat_path)
    if mat is None:
        return {"status": "MISSING"}
    mel = u.MaterialEditingLibrary
    mp = u.MaterialProperty
    existing_scalars = [str(s) for s in mel.get_scalar_parameter_names(mat)]
    if mat.get_editor_property("blend_mode") == u.BlendMode.BLEND_MASKED and "CPD_HitTint" in existing_scalars and "CPD_Dissolve" in existing_scalars:
        return {"status": "ALREADY_UPGRADED"}

    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    lc = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter, -420, -120)
    lc.set_editor_property("parameter_name", "LiquidColor")
    lc.set_editor_property("default_value", u.LinearColor(0.14, 0.94, 0.16, 1.0))

    le = mel.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, 60)
    le.set_editor_property("parameter_name", "EmissiveStrength")
    le.set_editor_property("default_value", 5.0)

    lr = mel.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, 180)
    lr.set_editor_property("parameter_name", "Roughness")
    lr.set_editor_property("default_value", 0.08)

    mul = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -180, -40)
    mel.connect_material_expressions(lc, "RGB", mul, "A")
    mel.connect_material_expressions(le, "", mul, "B")

    mel.connect_material_property(lc, "RGB", mp.MP_BASE_COLOR)
    mel.connect_material_property(lr, "", mp.MP_ROUGHNESS)
    mel.connect_material_property(mul, "", mp.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    return cpd_mod.upgrade_opaque_master(mat_path)


def main():
    report = {"status": "RUNNING", "flask_liquid": {}, "opaque": {}, "translucent": {}, "sinbad_base_binds": {}, "porter_base_binds": {}}
    try:
        # 0. Rebuild M_Mod_FlaskLiquid cleanly as BLEND_MASKED + full CPD Ash/HitTint
        report["flask_liquid"] = rebuild_flask_liquid_masked()

        # 1. Upgrade any remaining opaque masters (26/26) & translucent Ash-wave masters (3/3)
        for mp_path in cpd_mod.OPAQUE_MASTERS:
            report["opaque"][mp_path] = cpd_mod.upgrade_opaque_master(mp_path)
        for mp_path in cpd_mod.TRANSLUCENT_MASTERS:
            report["translucent"][mp_path] = cpd_mod.upgrade_translucent_master(mp_path)

        # 2. Bind default Skin 1 MI_* onto Sinbad's 12 base .uasset meshes AND The Porter's 12 base .uasset meshes
        hero_bindings = {
            "sinbad_base_binds": (
                "/Game/Experiments/SinbadModular/Meshes",
                "/Game/Experiments/SinbadModular/Materials/Skins",
                {
                    "SK_Sinbad_Body":          ["MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"],
                    "SK_Sinbad_Turban":        ["MI_Skin1_TurbanWrap", "MI_Skin1_TurbanBand"],
                    "SK_Sinbad_Vest":          ["MI_Skin1_Vest"],
                    "SK_Sinbad_Shirt":         ["MI_Skin1_Shirt"],
                    "SK_Sinbad_SashBelt":      ["MI_Skin1_Sash", "MI_Skin1_Baldric", "MI_Skin1_Metal_Brass"],
                    "SK_Sinbad_Trousers":      ["MI_Skin1_Trousers"],
                    "SK_Sinbad_Bracers":       ["MI_Skin1_Bracers", "MI_Skin1_Metal_Brass"],
                    "SK_Sinbad_Shoes":         ["MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"],
                    "SM_Sinbad_Prop_Scimitar": ["MI_Sinbad_Scimitar_Damascus", "MI_Skin1_Scimitar_Guard", "MI_Skin1_ScimGrip"],
                    "SM_Sinbad_Prop_Scabbard": ["MI_Skin1_Scabbard", "MI_Skin1_Metal_Brass"],
                    "SM_Sinbad_Acc_Plume":     ["MI_Skin2_Metal_Silver", "MI_Skin2_Plume_Ruby", "MI_Skin2_PlumeFeather"],
                    "SM_Sinbad_Pedestal":      ["MI_Sinbad_Pedestal_Shared"],
                },
            ),
            "porter_base_binds": (
                "/Game/Experiments/ThePorterModular/Meshes",
                "/Game/Experiments/ThePorterModular/Materials/Skins",
                {
                    "SK_Porter_Body":          ["MI_Porter_Body_Shared", "MI_Porter_Eye_Shared"],
                    "SK_Porter_Headcloth":     ["MI_Skin1_Headcloth"],
                    "SK_Porter_Tunic":         ["MI_Skin1_Tunic", "MI_Skin1_Undershirt"],
                    "SK_Porter_SashBelt":      ["MI_Skin1_Sash", "MI_Skin1_Strap", "MI_Skin1_Metal_Brass"],
                    "SK_Porter_Trousers":      ["MI_Skin1_Trousers"],
                    "SK_Porter_LegWraps":      ["MI_Skin1_LegWraps"],
                    "SK_Porter_Shoes":         ["MI_Skin1_ShoeUpper", "MI_Skin1_ShoeSole"],
                    "SM_Porter_Prop_Club":     ["MI_Skin1_ClubWood", "MI_Skin1_ClubRope", "MI_Skin1_Metal_Brass"],
                    "SM_Porter_Prop_Basket":   ["MI_Skin1_BasketWicker", "MI_Skin1_BasketRope", "MI_Skin1_BasketSacks"],
                    "SM_Porter_Prop_Pouch":    ["MI_Skin1_Pouch", "MI_Skin1_Metal_Brass"],
                    "SM_Porter_Acc_Lantern":   ["MI_Skin2_Metal_GoldBrass", "MI_Skin2_LanternGlass"],
                    "SM_Porter_Pedestal":      ["MI_Porter_Pedestal_Shared"],
                },
            ),
        }
        for rkey, (mesh_dir, mi_dir, mapping) in hero_bindings.items():
            for mname, mi_names in mapping.items():
                asset = u.load_asset(f"{mesh_dir}/{mname}")
                mis = [u.load_asset(f"{mi_dir}/{mn}") for mn in mi_names]
                if isinstance(asset, u.SkeletalMesh):
                    mats = list(asset.get_editor_property("materials"))
                    for i, mi in enumerate(mis):
                        if i < len(mats) and mi is not None:
                            mats[i].set_editor_property("material_interface", mi)
                    asset.set_editor_property("materials", mats)
                elif isinstance(asset, u.StaticMesh):
                    for i, mi in enumerate(mis):
                        if mi is not None:
                            asset.set_material(i, mi)
                saved = bool(u.EditorAssetLibrary.save_loaded_asset(asset, False))
                report[rkey][mname] = {"saved": saved, "materials": mi_names}

        all_saved = (
            report["flask_liquid"].get("status") in ("UPGRADED", "ALREADY_UPGRADED")
            and all(v.get("status") in ("UPGRADED", "ALREADY_UPGRADED") for v in report["opaque"].values())
            and all(v.get("status") in ("UPGRADED", "ALREADY_UPGRADED") for v in report["translucent"].values())
            and all(v["saved"] for v in report["sinbad_base_binds"].values())
            and all(v["saved"] for v in report["porter_base_binds"].values())
        )
        report["status"] = "PASS" if all_saved else "PARTIAL"
        u.log(f"[FINALIZE_SINBAD_CPD] status={report['status']}")
    except Exception:
        report["status"] = "FAILED"
        report["error"] = traceback.format_exc()
        u.log_error(report["error"])

    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
