"""Export native UE 5.9 MetaHuman Lookdev_UHM skin pore, micro-normal, cavity, freckle & hand-region textures
into art/experiments/alice-swarm/contract/metahuman_export/textures/ (isolated temp project, Unmatched untouched).
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\alice-swarm\contract\metahuman_export")
TEX_DIR = OUT_DIR / "textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)


def export_tex(tex_obj, out_path: Path):
    task = u.AssetExportTask()
    task.object = tex_obj
    task.filename = str(out_path)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = bool(u.Exporter.run_asset_export_task(task))
    return {
        "ok": ok,
        "exists": out_path.is_file(),
        "size_kb": round(out_path.stat().st_size / 1024.0, 1) if out_path.is_file() else 0.0,
        "src": tex_obj.get_path_name(),
    }


def main():
    native_paths = {
        "MH_Pores_Neutral_N": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Neutral_N",
        "MH_Pores_Nose_N": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_Nose_N",
        "MH_Pores_FlowMap": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Scalable_Normals/T_Pores_FlowMap",
        "MH_SkinMicro3_N": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicro3_N",
        "MH_SkinMicro3_CAV": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_skinMicro3_CAV",
        "MH_Freckles_001": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_Freckles_001",
        "MH_Freckles_002": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_Freckles_002",
        "MH_SkinAccentRegions_001": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinAccentRegions_001",
        "MH_HandAdjustment_Region": "/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/Skin_Regions/T_HandAdjustment_Region",
    }
    report = {"native_lookdev_textures": {}}
    for name, asset_path in native_paths.items():
        t = u.EditorAssetLibrary.load_asset(asset_path)
        if t is not None:
            report["native_lookdev_textures"][name] = export_tex(t, TEX_DIR / f"{name}.tga")
        else:
            report["native_lookdev_textures"][name] = "missing"
    (OUT_DIR / "metahuman_skin_export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[ALICE_MH_LOOKDEV_EXPORT] DONE:", sum(1 for v in report["native_lookdev_textures"].values() if isinstance(v, dict) and v.get("exists")))


if __name__ == "__main__":
    main()
