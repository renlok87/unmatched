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
from mapkit_scene_data import (
    LIVE_FIELD_SURFACES, MAPS, REFINED_PROPS, RUNS, SURFACES, field_name, field_package,
    prop_package, scene_name, scene_package,
)

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
DECK = ROOT/"scraped-data/derived/maps"
TAG = "MapKitSceneSource"
MAT_ROOT = "/Game/EnvMaps/Scene/MapKit"
SCENE_CLOCK = "/Game/EnvMaps/Scene/MPC_EnvScene"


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


def custom_output(mat, label, code, property, sources, rgb=True):
    node=expression(mat,u.MaterialExpressionCustom,0,0,description=label,code=code,
                    output_type=(u.CustomMaterialOutputType.CMOT_FLOAT3 if rgb else
                                 u.CustomMaterialOutputType.CMOT_FLOAT1))
    pins=[]
    for name in sources:
        pin=u.CustomInput()
        pin.set_editor_property("input_name",name)
        pins.append(pin)
    node.set_editor_property("inputs",pins)
    for name,src in sources.items():
        MEL.connect_material_expressions(src,"",node,name)
    MEL.connect_material_property(node,"",property)


def animated_material(name, revision):
    path=f"{MAT_ROOT}/{name}"
    mat=u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mat is not None and EAL.get_metadata_tag(mat,TAG)==revision:
        return mat,None
    if mat is None:
        mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,MAT_ROOT,u.Material,u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mpc=u.load_asset(SCENE_CLOCK)
    if mpc is None:
        raise RuntimeError(f"Missing shared environment animation collection {SCENE_CLOCK}")
    clock={"Live":expression(mat,u.MaterialExpressionCollectionParameter,-650,290,collection=mpc,parameter_name="Live"),
           "Seconds":expression(mat,u.MaterialExpressionTime,-650,380),
           "Pos":expression(mat,u.MaterialExpressionWorldPosition,-650,470)}
    return mat,clock


def save_animated(mat, revision):
    MEL.recompile_material(mat)
    EAL.set_metadata_tag(mat,TAG,revision)
    if not EAL.save_loaded_asset(mat,False):
        raise RuntimeError(f"Could not save animated material {mat.get_path_name()}")
    return mat


def fountain_water():
    revision="mapkit-water-3"
    mat,clock=animated_material("M_MapKit_FountainWater",revision)
    if clock is None:
        return mat
    mat.set_editor_property("tangent_space_normal",False)
    material=u.MaterialProperty
    custom_output(mat,"Two cross ripples",
                  "float t = Seconds * Live;\n"
                  "float2 p = Pos.xy * 0.117;\n"
                  "return normalize(float3(0.10*sin(p.x+0.64*p.y-3.4*t)+0.045*cos(p.y+2.3*t),"
                  "0.09*cos(p.y-0.43*p.x+2.7*t),1.0));",
                  material.MP_NORMAL,clock)
    custom_output(mat,"Water highlights",
                  "float t = Seconds * Live;\n"
                  "float bands = 0.5+0.5*sin(Pos.x*0.090+Pos.y*0.13-3.1*t);\n"
                  "return float3(0.019,0.067,0.077)*lerp(0.77,1.18,bands);",
                  material.MP_BASE_COLOR,clock)
    for value,prop in ((.36,material.MP_ROUGHNESS),(.48,material.MP_SPECULAR)):
        MEL.connect_material_property(expression(mat,u.MaterialExpressionConstant,-420,550,r=value),"",prop)
    return save_animated(mat,revision)


def oak_breeze():
    revision="mapkit-oak-breeze-1"
    mat,clock=animated_material("M_MapKit_OakBreeze",revision)
    if clock is None:
        return mat
    material=u.MaterialProperty
    base="/Game/EnvKit/Sherwood/T_Env_SherwoodOakTree_"
    for i,(suffix,outputs) in enumerate((
            ("BC",(("RGB",material.MP_BASE_COLOR),)),("N",(("RGB",material.MP_NORMAL),)),
            ("ORM",(("R",material.MP_AMBIENT_OCCLUSION),("G",material.MP_ROUGHNESS),("B",material.MP_METALLIC))))):
        texture=u.load_asset(base+suffix)
        if texture is None:
            raise RuntimeError(f"Missing oak texture {base+suffix}")
        args={"texture":texture}
        if suffix=="N":
            args["sampler_type"]=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif suffix=="ORM":
            args["sampler_type"]=u.MaterialSamplerType.SAMPLERTYPE_MASKS
        node=expression(mat,u.MaterialExpressionTextureSample,-620,i*120,**args)
        for output,prop in outputs:
            MEL.connect_material_property(node,output,prop)
    clock["Center"]=expression(mat,u.MaterialExpressionObjectPositionWS,-650,560)
    custom_output(mat,"Canopy gust, fixed roots",
                  "float weight = saturate((Pos.z-Center.z+22.0)/110.0);\n"
                  "float t = Seconds;\n"
                  "float wind = sin(1.7*t+Pos.x*0.013+Pos.y*0.009) + 0.37*sin(4.3*t+Pos.z*0.057);\n"
                  "return float3(2.5,1.1,0.30)*wind*weight*weight*Live;",
                  material.MP_WORLD_POSITION_OFFSET,clock)
    return save_animated(mat,revision)


def undergrowth_material():
    leaf="MI_MapKit_Undergrowth"
    path=f"{MAT_ROOT}/{leaf}"
    inst=u.load_asset(path) if EAL.does_asset_exist(path) else None
    parent=u.load_asset("/Game/EnvKit/Fab/Sarpedon/MI_EnvFab_BushNight")
    if parent is None:
        raise RuntimeError("Missing the shared Fab undergrowth material")
    if inst is None:
        inst=u.AssetToolsHelpers.get_asset_tools().create_asset(
            leaf,MAT_ROOT,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(inst,parent)
    MEL.set_material_instance_scalar_parameter_value(inst,"NightSaturation",.62)
    MEL.set_material_instance_scalar_parameter_value(inst,"NightValue",.31)
    MEL.set_material_instance_vector_parameter_value(inst,"NightTint",u.LinearColor(.96,1.21,.50,1))
    MEL.update_material_instance(inst)
    if not EAL.save_loaded_asset(inst,False):
        raise RuntimeError(f"Could not save {path}")
    return inst.get_path_name()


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


def import_surface_mesh(path, file, required, materials=None):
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
        if label not in SURFACES:
            raise RuntimeError(f"Unknown imported slot {slot} on {path}")
        assigned = material(label) if materials is None else materials[label]
        mesh.set_material(i, assigned)
        actual[slot] = assigned.get_path_name()
    missing = {f"MapKit_{label}" for label in required} - actual.keys()
    if missing:
        raise RuntimeError(f"{path} lacks required surfaces {missing}")
    EAL.set_metadata_tag(mesh,TAG,digest)
    if not EAL.save_loaded_asset(mesh,False):
        raise RuntimeError(f"Could not save {path}")
    return dict(path=path,slots=actual,sha256=digest)


def import_scene(spec, key, materials):
    required = {"forestfloor", "earth"} if key == "sherwood-forest" else {"oak", "court", "stone"}
    return import_surface_mesh(scene_package(spec), DECK / key / f"{scene_name(spec)}.fbx",
                               required, materials)


def import_live_field(key):
    """Import one live terrain asset without refreshing the baked scenes or props."""
    if Path(u.Paths.project_dir()).resolve() != ROOT / "unreal/Unmatched":
        raise RuntimeError("This script must run in the checkout's editor")
    if key not in LIVE_FIELD_SURFACES:
        raise ValueError(f"{key}: no live field has been authored")
    spec = MAPS[key]
    result = import_surface_mesh(field_package(spec), DECK / key / f"{field_name(spec)}.fbx",
                                 LIVE_FIELD_SURFACES[key])
    u.log(f"MAPKIT-LIVE-FIELD-IMPORT {key} {result}")
    return result


def import_refined_prop(key,spec):
    _,source,name=REFINED_PROPS[key]
    basename=f"SM_Env_{name}"
    path=f"/Game/EnvMaps/{spec['name']}/Scene/{basename}"
    file=DECK/key/f"{basename}.fbx"
    original=u.load_asset(prop_package(spec,source))
    if original is None:
        raise RuntimeError(f"Missing the source mesh for {path}")
    fountain=key=="baskerville-manor"
    materials={"MapKit_Prop":original.get_material(0) if fountain else oak_breeze()}
    if fountain:
        materials["MapKit_Water"]=fountain_water()
    digest=sha256(file.read_bytes()).hexdigest()
    mesh=u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mesh is None or EAL.get_metadata_tag(mesh,TAG)!=digest:
        env.import_mesh(dict(abs=str(file),path=str(file.relative_to(ROOT))),path,1)
        mesh=u.load_asset(path)
    if not isinstance(mesh,u.StaticMesh):
        raise TypeError(f"Expected a static mesh at {path}")
    actual={}
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        name=str(slot.get_editor_property("imported_material_slot_name"))
        if name not in materials:
            raise RuntimeError(f"Unrecognized slot {name} on {path}")
        mesh.set_material(i,materials[name])
        actual[name]=materials[name].get_path_name()
    if actual.keys()!=materials.keys():
        raise RuntimeError(f"Unexpected material layout on {path}: {actual}")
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
    refined={key:import_refined_prop(key,spec) for key,spec in MAPS.items()}
    undergrowth=undergrowth_material()
    report=Path(u.Paths.project_saved_dir())/"EnvMaps/mapkit-lit-scene-import.json"
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(dict(props=props,scenes=scenes,refined=refined,undergrowth=undergrowth),indent=2)+"\n",encoding="utf8")
    u.log(f"MAPKIT-SCENE-IMPORT ok report={report}")


if __name__=="__main__":
    run()
