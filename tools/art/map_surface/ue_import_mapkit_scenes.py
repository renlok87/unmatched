"""Import and verify the new lit MapKit scenes in the checkout's Unreal editor."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as u

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent/"env_kit")]
import ue_import_env_kit as env
import ue_import_mapkit_run as importer
sys.path.insert(0,str(HERE.parent/"concept_paste"))
import ue_import_concept_paste as paste
from mapkit_scene_data import MAPS, RUNS, SURFACES, scene_name, scene_package

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
DECK = ROOT/"scraped-data/derived/maps"
TAG = "MapKitSceneSource"
MAT_ROOT = "/Game/EnvMaps/Scene/MapKit"


def verified_props():
    subsets = {r:set() for r in RUNS}
    for spec in MAPS.values():
        for _, run, mesh, *_ in spec["props"] + spec["field"]:
            subsets[run].add("SM_Env_" + mesh)
    out={}
    for group, meshes in subsets.items():
        if not meshes:
            continue
        paths = ["/Game/EnvKit/" + ("Baskerville" if n.startswith("SM_Env_Baskerville") else "Sherwood") + "/" + n
                 for n in sorted(meshes)]
        if not all(EAL.does_asset_exist(p) for p in paths):
            args=["--run", str(ROOT/"art/pipeline-candidates"/RUNS[group])]
            for n in sorted(meshes):
                args += ["--mesh", n]
            result = importer.main(args)
            if result:
                raise RuntimeError(f"Verified import failed for {group}")
        for p in paths:
            mesh=u.load_asset(p)
            if not mesh or not isinstance(mesh,u.StaticMesh) or not mesh.get_material(0):
                raise RuntimeError(f"Missing mesh or material {p}")
        out[group]=paths
    return out


def expression(mat, cls, x, y, **props):
    node=MEL.create_material_expression(mat,cls,x,y)
    for key,value in props.items():
        node.set_editor_property(key,value)
    return node


def texture_set(texset):
    installed=f"/Game/EnvKit/Ground/Sets/T_Ground_{texset}"
    result=[]
    for suffix,postfix in (("BC","Color"),("N","NormalDX")):
        path=installed+"_"+suffix
        asset=u.load_asset(path) if EAL.does_asset_exist(path) else None
        if asset is None:
            source=ROOT/"art/material-library/cc0-raw"/texset/f"{texset}_2K-JPG_{postfix}.jpg"
            path=f"{MAT_ROOT}/T_MapKit_{texset}_{suffix}"
            env.import_texture(dict(abs=str(source),path=str(source.relative_to(ROOT)),
                                    sha256=sha256(source.read_bytes()).hexdigest()),path,suffix,"directx",False)
            asset=u.load_asset(path)
        result.append(asset)
    return result


def material(key):
    texset,tint,rough,_=SURFACES[key]
    name=f"M_MapKit_{key}"
    path=f"{MAT_ROOT}/{name}"
    source=DECK/"sherwood-forest/forest-albedo.png"
    revision=json.dumps((texset,tint,rough,sha256(source.read_bytes()).hexdigest() if key=="forestfloor" else None))
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mat is not None and EAL.get_metadata_tag(mat,TAG)==revision:
        return mat
    if mat is None:
        EAL.make_directory(MAT_ROOT)
        mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,MAT_ROOT,u.Material,u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    col=expression(mat,u.MaterialExpressionConstant3Vector,-570,-110,constant=u.LinearColor(*tint,1))
    if key=="forestfloor":
        bc_path=f"{MAT_ROOT}/T_ForestAlbedo"
        paste.import_texture(dict(source=str(source), asset=bc_path, sha256=sha256(source.read_bytes()).hexdigest(),
                                  linear=False, size=(3072,2336)),False)
        bc=expression(mat,u.MaterialExpressionTextureSample,-570,-440,texture=u.load_asset(bc_path))
        MEL.connect_material_property(bc,"RGB",u.MaterialProperty.MP_BASE_COLOR)
    elif texset:
        color, normal = texture_set(texset)
        bc=expression(mat,u.MaterialExpressionTextureSample,-570,-440,texture=color)
        normal_node=expression(mat,u.MaterialExpressionTextureSample,-570,140,texture=normal,
                               sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mix=expression(mat,u.MaterialExpressionMultiply,-232,-210)
        MEL.connect_material_expressions(bc,"RGB",mix,"A")
        MEL.connect_material_expressions(col,"",mix,"B")
        MEL.connect_material_property(mix,"",u.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(normal_node,"RGB",u.MaterialProperty.MP_NORMAL)
    else:
        MEL.connect_material_property(col,"",u.MaterialProperty.MP_BASE_COLOR)
    roughness=expression(mat,u.MaterialExpressionConstant,-415,436,r=rough)
    MEL.connect_material_property(roughness,"",u.MaterialProperty.MP_ROUGHNESS)
    if key == "brass":
        metal=expression(mat,u.MaterialExpressionConstant,-415,550,r=.65)
        MEL.connect_material_property(metal,"",u.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(mat)
    EAL.set_metadata_tag(mat,TAG,revision)
    if not EAL.save_loaded_asset(mat,False):
        raise RuntimeError(f"Could not save {path}")
    return mat


def import_scene(spec,key,materials):
    path=scene_package(spec)
    file=DECK/key/(scene_name(spec)+".fbx")
    digest=sha256(file.read_bytes()).hexdigest()
    exists=EAL.does_asset_exist(path)
    mesh=u.load_asset(path) if exists else None
    if not exists or EAL.get_metadata_tag(mesh,TAG)!=digest:
        env.import_mesh(dict(abs=str(file),path=str(file.relative_to(ROOT))),path,1)
        mesh=u.load_asset(path)
    if not isinstance(mesh,u.StaticMesh):
        raise TypeError(f"Expected a static mesh at {path}")
    slots=mesh.get_editor_property("static_materials")
    actual={}
    for i,data in enumerate(slots):
        slot=str(data.get_editor_property("imported_material_slot_name"))
        label=slot.removeprefix("MapKit_")
        if label not in materials:
            raise RuntimeError(f"Unknown imported slot {slot} on {path}")
        mesh.set_material(i,materials[label])
        actual[slot]=materials[label].get_path_name()
    required = {"MapKit_forestfloor", "MapKit_earth"} if key=="sherwood-forest" else {"MapKit_oak", "MapKit_court", "MapKit_stone"}
    if not required.issubset(actual):
        raise RuntimeError(f"{path} lacks required surfaces {required-set(actual)}")
    EAL.set_metadata_tag(mesh,TAG,digest)
    if not EAL.save_loaded_asset(mesh,False):
        raise RuntimeError(f"Could not save {path}")
    return dict(path=path,slots=actual,sha256=digest)


def run():
    if Path(u.Paths.project_dir()).resolve()!=ROOT/"unreal/Unmatched":
        raise RuntimeError("This script must run in the checkout's editor")
    props=verified_props()
    materials={k:material(k) for k in SURFACES}
    scenes={key:import_scene(spec,key,materials) for key,spec in MAPS.items()}
    report=Path(u.Paths.project_saved_dir())/"EnvMaps/mapkit-lit-scene-import.json"
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(dict(props=props,scenes=scenes),indent=2)+"\n",encoding="utf8")
    u.log(f"MAPKIT-SCENE-IMPORT ok report={report}")


if __name__=="__main__":
    run()
