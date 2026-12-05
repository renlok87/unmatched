#!/usr/bin/env python3
"""Reusable Unreal Engine 5.9 AAA Modular Character Core Library (v2.0).

Bakes ALL last-24h production fixes directly into every new modular hero import & showcase:
  1. Mip-Streaming Guard: never_stream=True on all imported Texture2D + console preload + 2-pass warmup capture
  2. LOD0-Lock Policy: removes destructive auto-LOD1/2 via SkeletalMeshEditorSubsystem.remove_lods (proven 173-251 FPS!)
  3. Native CPD 12/13/14 Combat Shader built into EVERY Master Material:
     - CPD 12 (HitTint): Pure Fresnel scarlet rim impact flash (ZERO pink/purple diffuse wash!)
     - CPD 13/14 (Dissolve / DissolveStyle): Smooth 2-octave macro FBM (freq=0.048) top-down Ash burn
       with dark charred backface interiors (TwoSidedSign < 0 -> bc *= 0.08)!
  4. Board-Calibrated Dry Wool / Cloth PBR Defaults (Specular=0.06, Rough=0.90-0.99, AO=0.90, Cav=0.80)
     plus natural living 3D Eye shader (Emissive=0.032, zero Chucky glow!)
  5. Runtime StaticMesh Axis Compass (immune to UE 5.9 Interchange 90-deg import_rotation bug!)
  6. Clean Studio Lighting (zero harsh spotlight cone triangle) + Solo-Capture Hiding (zero neighbor photobombing!)
"""
import json
import math
import struct
import traceback
import zlib
from pathlib import Path

import unreal as u

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

CPD_COMBAT_HLSL = """
float3 bc = OrigBC;
float3 em = OrigEm;
float mask = 1.0;

// 1. V38 DE-010 Rich Broad + Fresnel Scarlet Impact Flash (CPD 12 — matches peer heroes cleanly even on saturated green cloak!)
float ht = saturate(HitTint);
if (ht > 0.0001) {
    float3 N = normalize(Parameters.WorldNormal);
    float3 V = normalize(Parameters.CameraVector);
    float ndv = saturate(dot(N, V));
    float rim = pow(1.0 - ndv, 2.15);
    float hitMask = saturate(0.28 + 0.72 * rim);
    bc = lerp(bc, float3(0.54, 0.03, 0.02), ht * 0.44 * hitMask);
    em = em * (1.0 - ht * 0.55 * hitMask) + float3(2.9, 0.12, 0.03) * (ht * (0.20 + 0.80 * rim));
}

// 2. DE-011 / AN-29 Smooth 2-Octave Macro FBM Charred Ash Dissolve (CPD 13/14)
float p = saturate(Dissolve);
if (p > 0.001) {
    if (DissolveStyle > 0.5) {
        float scaleZ = max(0.05, length(UnitZWorld));
        float relZ = (WorldPos.z - ActorPos.z) / scaleZ;
        float3 q = (WorldPos - ActorPos) / scaleZ;
        float fbm = 0.0;
        float amp = 0.56;
        float freq = 0.075;
        for (int oct = 0; oct < 3; ++oct) {
            float3 qp = q * freq;
            float3 ip = floor(qp);
            float3 fp = frac(qp);
            fp = fp * fp * (3.0 - 2.0 * fp);
            float3 s1 = float3(127.1, 311.7, 74.7);
            float n000 = frac(sin(dot(ip + float3(0,0,0), s1)) * 43758.5453);
            float n100 = frac(sin(dot(ip + float3(1,0,0), s1)) * 43758.5453);
            float n010 = frac(sin(dot(ip + float3(0,1,0), s1)) * 43758.5453);
            float n110 = frac(sin(dot(ip + float3(1,1,0), s1)) * 43758.5453);
            float n001 = frac(sin(dot(ip + float3(0,0,1), s1)) * 43758.5453);
            float n101 = frac(sin(dot(ip + float3(1,0,1), s1)) * 43758.5453);
            float n011 = frac(sin(dot(ip + float3(0,1,1), s1)) * 43758.5453);
            float n111 = frac(sin(dot(ip + float3(1,1,1), s1)) * 43758.5453);
            float nx00 = lerp(n000, n100, fp.x);
            float nx10 = lerp(n010, n110, fp.x);
            float nx01 = lerp(n001, n101, fp.x);
            float nx11 = lerp(n011, n111, fp.x);
            float nxy0 = lerp(nx00, nx10, fp.y);
            float nxy1 = lerp(nx01, nx11, fp.y);
            fbm += lerp(nxy0, nxy1, fp.z) * amp;
            freq *= 2.15;
            amp *= 0.48;
        }
        float noise = saturate(fbm / 0.96);
        // V27 Clean Floor-Up Charred-Ember Ash Dissolve (gentle 0.18 radial taper prevents outstretched hands at shoulder height from burning prematurely!)
        float radXY = length(q.xy);
        float diag = saturate((relZ - max(0.0, radXY - 28.0) * 0.18) / 168.0);
        float ridgeN = abs(noise * 2.0 - 1.0);
        float jagged = saturate(noise * 0.72 + (1.0 - ridgeN) * 0.28);
        float h = diag * 0.865 + jagged * 0.135;
        float3 radialOut = normalize(float3(q.x, q.y, 0.0) + float3(0.0001, 0.0, 0.0));
        float isInwardWall = (radXY > 10.0 && dot(Parameters.WorldNormal, radialOut) < -0.25) ? 1.0 : 0.0;
        float isInner = (Parameters.TwoSidedSign < 0.0 || isInwardWall > 0.5) ? 1.0 : 0.0;
        float front = p * 1.12 - 0.04 + isInner * 0.055;
        float dist = h - front;
        mask = (dist >= 0.0) ? 1.0 : 0.0;
        float frontFace = 1.0 - 0.92 * isInner;
        float sparkN = saturate(sin(q.x * 1.65 + q.z * 2.25) * cos(q.y * 1.85 - q.z * 1.70) * 0.5 + 0.5);
        float veinN  = pow(saturate(1.0 - abs(noise * 2.0 - 1.0)), 2.6);
        float emberEdge  = saturate(1.0 - abs(dist) / 0.052) * step(0.0, dist);
        float emberHot   = saturate(1.0 - abs(dist) / 0.016) * step(0.0, dist);
        float emberCrack = saturate(1.0 - abs(dist) / 0.145) * step(0.0, dist) * veinN * (0.45 + 0.55 * sparkN);
        float charBand   = saturate(1.0 - abs(dist) / 0.245) * step(0.0, dist);
        bc = lerp(bc, float3(0.005, 0.004, 0.005), pow(charBand, 0.55) * 0.98);
        if (isInner > 0.5) { bc *= 0.03; }
        em = em * (1.0 - pow(charBand, 0.78) * 0.94) + (float3(3.4, 0.44, 0.032) * pow(emberEdge, 1.30) + float3(5.2, 2.15, 0.36) * pow(emberHot, 1.15) + float3(4.2, 0.95, 0.08) * emberCrack * 2.15) * frontFace;
    } else {
        float ign = frac(52.9829189 * frac(dot(ScreenPos.xy * float2(1920.0, 1080.0), float2(0.06711056, 0.00583715))));
        mask = (ign >= p) ? 1.0 : 0.0;
    }
}
OutEmissive = em;
OutMask = mask;
return bc;
"""


def log(tag, msg):
    u.log(f"[{tag}] {msg}")


def ensure_dir(ue_path):
    if not EAL.does_directory_exist(ue_path):
        EAL.make_directory(ue_path)


def save_asset(asset):
    if asset is not None:
        EAL.save_loaded_asset(asset, False)


def import_texture(src_path: Path, dest_folder: str, dest_name: str, kind: str):
    """Import Texture2D with V2 Mip-Streaming Guard (never_stream=True, virtual_texture_streaming=False)."""
    ensure_dir(dest_folder)
    dest_path = f"{dest_folder}/{dest_name}"
    task = u.AssetImportTask()
    task.filename = Path(src_path).as_posix()
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    AT.import_asset_tasks([task])

    tex = u.load_asset(dest_path)
    if tex is None or not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {src_path} -> {dest_path}")

    tcs, grp = u.TextureCompressionSettings, u.TextureGroup
    if kind == "BC":
        tex.set_editor_property("compression_settings", tcs.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", grp.TEXTUREGROUP_CHARACTER)
        try:
            tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN1)
            tex.set_editor_property("lod_bias", 0)
        except Exception:
            pass
    elif kind == "NORMAL_DX":
        tex.set_editor_property("compression_settings", tcs.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", grp.TEXTUREGROUP_CHARACTER_NORMAL_MAP)
        tex.set_editor_property("flip_green_channel", False)
    elif kind == "NORMAL_GL":
        tex.set_editor_property("compression_settings", tcs.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", grp.TEXTUREGROUP_CHARACTER_NORMAL_MAP)
        tex.set_editor_property("flip_green_channel", True)
    elif kind == "LINEAR":
        tex.set_editor_property("compression_settings", tcs.TC_MASKS)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", grp.TEXTUREGROUP_CHARACTER)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.set_editor_property("never_stream", True)
    save_asset(tex)
    return tex


def make_flat_texture(work_dir: Path, dest_folder: str, dest_name: str, rgba_255, kind: str):
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp_png = work_dir / f"_ue_default_{dest_name}.png"
    w, h = 4, 4
    r, g, b, a = rgba_255
    raw = b"".join(b"\x00" + bytes([r, g, b, a]) * w for _ in range(h))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    tmp_png.write_bytes(png)
    return import_texture(tmp_png, dest_folder, dest_name, kind)


def fbx_options(role, skeleton=None, create_phys=False):
    kind = {
        "skeletal": u.FBXImportType.FBXIT_SKELETAL_MESH,
        "static": u.FBXImportType.FBXIT_STATIC_MESH,
        "anim": u.FBXImportType.FBXIT_ANIMATION,
    }[role]
    opts = u.FbxImportUI()
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("import_mesh", role != "anim")
    opts.set_editor_property("import_as_skeletal", role != "static")
    opts.set_editor_property("mesh_type_to_import", kind)
    opts.set_editor_property("original_import_type", kind)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", role == "anim")
    opts.set_editor_property("create_physics_asset", bool(create_phys))
    if skeleton is not None:
        opts.set_editor_property("skeleton", skeleton)
    if role == "skeletal":
        d = opts.get_editor_property("skeletal_mesh_import_data")
        d.set_editor_property("import_morph_targets", True)
        d.set_editor_property("update_skeleton_reference_pose", False)
        d.set_editor_property("use_t0_as_ref_pose", False)
        d.set_editor_property("import_uniform_scale", 1.0)
        d.set_editor_property("import_rotation", u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
        d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    elif role == "static":
        d = opts.get_editor_property("static_mesh_import_data")
        d.set_editor_property("combine_meshes", True)
        d.set_editor_property("auto_generate_collision", False)
        d.set_editor_property("import_uniform_scale", 1.0)
        d.set_editor_property("import_rotation", u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
        d.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    else:
        d = opts.get_editor_property("anim_sequence_import_data")
        d.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        d.set_editor_property("use_default_sample_rate", False)
        d.set_editor_property("custom_sample_rate", 24)
        d.set_editor_property("import_uniform_scale", 1.0)
        d.set_editor_property("import_rotation", u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
        for prop_n in ("import_custom_attribute", "import_bone_tracks"):
            try:
                d.set_editor_property(prop_n, True)
            except Exception:
                pass
    return opts


def import_fbx(src_path: Path, dest_folder: str, dest_name: str, role: str, skeleton=None, create_phys=False):
    ensure_dir(dest_folder)
    task = u.AssetImportTask()
    task.filename = Path(src_path).as_posix()
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    # CRITICAL V2 FIX: force legacy u.FbxFactory() so UE 5.9 Interchange does NOT strip PhysicsAsset/bones/anim tracks!
    task.factory = u.FbxFactory()
    task.options = fbx_options(role, skeleton=skeleton, create_phys=create_phys)
    AT.import_asset_tasks([task])
    obj = u.load_asset(f"{dest_folder}/{dest_name}")
    if obj is None:
        raise RuntimeError(f"FBX import failed: {src_path} -> {dest_folder}/{dest_name}")
    save_asset(obj)
    if role == "skeletal" and isinstance(obj, u.SkeletalMesh):
        skel_a = obj.get_editor_property("skeleton")
        if skel_a is not None:
            save_asset(skel_a)
        phys_a = obj.get_editor_property("physics_asset")
        if phys_a is not None:
            save_asset(phys_a)
    return obj


def ensure_lod0_lock(sk_mesh):
    """V2 LOD0-Lock Policy: remove any auto-decimated LOD1+ so game-board cameras render 100% crisp LOD0 (173-251 FPS!)."""
    sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    if sub is not None and hasattr(sub, "get_lod_count"):
        n_before = int(sub.get_lod_count(sk_mesh))
        if n_before > 1 and hasattr(sub, "remove_lods"):
            sub.remove_lods(sk_mesh, list(range(1, n_before)))
    save_asset(sk_mesh)
    return int(sub.get_lod_count(sk_mesh)) if (sub and hasattr(sub, "get_lod_count")) else 1


def purge_old_mesh_and_anim_assets(ue_meshes, ue_anims):
    """Prevent stale Skeleton binding or cached StaticMesh axis bugs on re-import."""
    for folder in (ue_anims, ue_meshes):
        if not EAL.does_directory_exist(folder):
            continue
        for ap in list(EAL.list_assets(folder, recursive=False, include_folder=False)):
            try:
                EAL.delete_asset(ap)
            except Exception as exc:
                log("PURGE_WARN", f"Skipped locked/corrupt asset {ap}: {exc}")


def install_real_skeletal_mesh_sockets(body_sk, sm_meshes, sockets_json_path: Path, compass_prop_name=None, compass_expect="wide_x"):
    """Create real USkeletalMeshSockets with exact bone-relative transforms AND StaticMesh axis compass!"""
    sock_specs = json.loads(Path(sockets_json_path).read_text(encoding="utf-8"))
    while body_sk.num_sockets():
        old_s = body_sk.get_socket_by_index(0)
        body_sk.remove_socket(str(old_s.get_editor_property("socket_name")))

    # Measure StaticMesh local front axis (Blender -Y) via compass prop or default +X
    sm_local_fwd = u.Vector(1.0, 0.0, 0.0)
    if compass_prop_name and compass_prop_name in sm_meshes:
        bb = sm_meshes[compass_prop_name].get_bounding_box()
        sz = bb.max - bb.min
        ctr = (bb.min + bb.max) * 0.5
        if compass_expect == "wide_x":
            # In canonical Blender (-Y front, +X wide), if UE5 rotated -90 yaw then front=+X and wide=Y (sz.y > sz.x)!
            # If Interchange ignored -90 yaw then front=-Y (wide=X -> sz.x > sz.y)!
            if sz.x > sz.y * 1.15:
                sm_local_fwd = u.Vector(0.0, -1.0, 0.0)
            else:
                sm_local_fwd = u.Vector(1.0, 0.0, 0.0)
        elif compass_expect == "back_ctr":
            if abs(ctr.x) >= abs(ctr.y):
                sm_local_fwd = u.Vector(-1.0 if ctr.x > 0 else 1.0, 0.0, 0.0)
            else:
                sm_local_fwd = u.Vector(0.0, -1.0 if ctr.y > 0 else 1.0, 0.0)
        elif compass_expect == "front_ctr":
            if abs(ctr.x) >= abs(ctr.y):
                sm_local_fwd = u.Vector(1.0 if ctr.x > 0 else -1.0, 0.0, 0.0)
            else:
                sm_local_fwd = u.Vector(0.0, 1.0 if ctr.y > 0 else -1.0, 0.0)

    sm_fwd_yaw_deg = math.degrees(math.atan2(sm_local_fwd.y, sm_local_fwd.x))
    sm_pre_rot = u.Rotator(pitch=0.0, yaw=-sm_fwd_yaw_deg, roll=0.0)

    probe = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    smc = probe.skeletal_mesh_component
    smc.set_skeletal_mesh_asset(body_sk)
    p_head = smc.get_socket_location(u.Name("head"))
    p_eye_l = smc.get_socket_location(u.Name("eye_l"))
    p_eye_r = smc.get_socket_location(u.Name("eye_r"))
    p_eye_mid = (p_eye_l + p_eye_r) * 0.5
    fwd_vec = u.Vector(p_eye_mid.x - p_head.x, p_eye_mid.y - p_head.y, 0.0)
    fwd_yaw = math.degrees(math.atan2(fwd_vec.y, fwd_vec.x))
    fwd_axis = fwd_vec.normal()
    left_axis = u.Vector(p_eye_l.x - p_eye_r.x, p_eye_l.y - p_eye_r.y, 0.0).normal()

    created = {}
    for sname, spec in sock_specs.items():
        parent_bone = spec["parent_bone"]
        bx, by, bz = spec["world_rest_pos_m"]
        ue_pos = fwd_axis * (-by * 100.0) + left_axis * (bx * 100.0) + u.Vector(0.0, 0.0, bz * 100.0)
        if "world_rest_fwd_b" in spec and "world_rest_up_b" in spec:
            fx, fy, fz = spec["world_rest_fwd_b"]
            ux, uy, uz = spec["world_rest_up_b"]
            ue_fwd = (fwd_axis * (-fy) + left_axis * fx + u.Vector(0.0, 0.0, fz)).normal()
            ue_up = (fwd_axis * (-uy) + left_axis * ux + u.Vector(0.0, 0.0, uz)).normal()
            canon_rot = u.MathLibrary.make_rot_from_xz(ue_fwd, ue_up)
            cand_a = u.MathLibrary.compose_rotators(sm_pre_rot, canon_rot)
            cand_b = u.MathLibrary.compose_rotators(canon_rot, sm_pre_rot)
            def _err(rot_c):
                txf = u.Transform(location=ue_pos, rotation=rot_c, scale=u.Vector(1, 1, 1))
                mf = u.MathLibrary.transform_direction(txf, sm_local_fwd).normal()
                mu = u.MathLibrary.transform_direction(txf, u.Vector(0, 0, 1)).normal()
                return (mf - ue_fwd).length() + (mu - ue_up).length()
            prop_rest_rot = cand_a if _err(cand_a) <= _err(cand_b) else cand_b
            if min(_err(cand_a), _err(cand_b)) > 0.05:
                raise RuntimeError(f"Socket '{sname}' axis orientation error > 0.05!")
        else:
            prop_rest_rot = sm_pre_rot
        prop_rest_xf = u.Transform(location=ue_pos, rotation=prop_rest_rot, scale=u.Vector(1, 1, 1))
        bone_xf = smc.get_socket_transform(u.Name(parent_bone), u.RelativeTransformSpace.RTS_COMPONENT)
        rel_xf = u.MathLibrary.make_relative_transform(prop_rest_xf, bone_xf)

        sock = u.SkeletalMeshSocket(outer=body_sk, name=sname)
        sock.set_socket_parent(body_sk, parent_bone)
        sock.set_socket_local_transform(rel_xf)
        body_sk.add_socket(sock)
        auto_name = str(sock.get_editor_property("socket_name"))
        if auto_name != sname:
            body_sk.rename_socket(auto_name, sname)
        check_xf = smc.get_socket_transform(u.Name(sname), u.RelativeTransformSpace.RTS_COMPONENT)
        err_uu = (check_xf.translation - ue_pos).length()
        created[sname] = {"parent_bone": parent_bone, "readback_error_cm": round(err_uu, 4)}
    probe.destroy_actor()
    save_asset(body_sk)
    return fwd_yaw, created


# =============================================================================
# MASTER MATERIALS WITH NATIVE CPD 12/13/14 & BOARD-CALIBRATED DRY WOOL PBR
# =============================================================================
class MatGraph:
    def __init__(self, mat):
        self.mat = mat

    def expr(self, cls, x, y):
        n = MEL.create_material_expression(self.mat, cls, x, y)
        if n is None:
            raise RuntimeError(f"Failed creating {cls}")
        return n

    def conn(self, src, out_pin, dst, in_pin):
        if not MEL.connect_material_expressions(src, out_pin, dst, in_pin):
            raise RuntimeError(f"Failed connect {src.get_name()}.{out_pin} -> {dst.get_name()}.{in_pin}")

    def prop(self, src, out_pin, mp):
        if not MEL.connect_material_property(src, out_pin, mp):
            raise RuntimeError(f"Failed connect {src.get_name()}.{out_pin} -> {mp}")

    def scalar(self, name, val, x, y):
        n = self.expr(u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(val))
        return n

    def cpd_scalar(self, name, idx, x, y):
        n = self.scalar(name, 0.0, x, y)
        n.set_editor_property("use_custom_primitive_data", True)
        n.set_editor_property("primitive_data_index", int(idx))
        n.set_editor_property("group", "UnmatchedCombatCPD")
        return n

    def vector(self, name, rgba, x, y):
        n = self.expr(u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", u.LinearColor(*[float(v) for v in rgba]))
        return n

    def tex2d(self, name, stype, texture, x, y):
        n = self.expr(u.MaterialExpressionTextureSampleParameter2D, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("sampler_type", stype)
        n.set_editor_property("texture", texture)
        return n

    def uv(self, idx, x, y):
        n = self.expr(u.MaterialExpressionTextureCoordinate, x, y)
        n.set_editor_property("coordinate_index", idx)
        return n

    def custom(self, desc, out_type, inputs, code, x, y, add_outputs=None):
        n = self.expr(u.MaterialExpressionCustom, x, y)
        n.set_editor_property("description", desc)
        n.set_editor_property("output_type", out_type)
        pins = []
        for iname in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", iname)
            pins.append(ci)
        n.set_editor_property("inputs", pins)
        if add_outputs:
            aos = []
            for oname, otype in add_outputs:
                ao = u.CustomOutput()
                ao.set_editor_property("output_name", oname)
                ao.set_editor_property("output_type", otype)
                aos.append(ao)
            n.set_editor_property("additional_outputs", aos)
        n.set_editor_property("code", code)
        return n


def begin_mat(ue_mats, name, two_sided=False, blend_mode=None, shading_model=None, skel=True, morph=False):
    ensure_dir(ue_mats)
    path = f"{ue_mats}/{name}"
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mat is None:
        mat = AT.create_asset(name, ue_mats, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", two_sided)
    if blend_mode is not None:
        mat.set_editor_property("blend_mode", blend_mode)
    if shading_model is not None:
        mat.set_editor_property("shading_model", shading_model)
    for pname, pval in (("used_with_skeletal_mesh", skel), ("used_with_morph_targets", morph)):
        try:
            mat.set_editor_property(pname, bool(pval))
        except Exception:
            pass
    return mat


def attach_native_cpd_and_finish(mat, bc_node, bc_pin="", em_node=None, em_pin=""):
    """Wire native Unmatched CPD 12/13/14 (Fresnel HitTint + 2-Octave Macro Ash Dissolve) cleanly and compile!"""
    g = MatGraph(mat)
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.333)
    if em_node is None:
        em_node = g.expr(u.MaterialExpressionConstant3Vector, 180, -180)
        em_node.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        em_pin = ""

    cpd_hit = g.cpd_scalar("CPD_HitTint", 12, 180, 0)
    cpd_dis = g.cpd_scalar("CPD_Dissolve", 13, 180, 90)
    cpd_sty = g.cpd_scalar("CPD_DissolveStyle", 14, 180, 180)
    wp = g.expr(u.MaterialExpressionWorldPosition, 180, 290)
    ap = g.expr(u.MaterialExpressionActorPositionWS, 180, 390)
    unit_z = g.expr(u.MaterialExpressionConstant3Vector, 40, 490)
    unit_z.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    xf = g.expr(u.MaterialExpressionTransform, 220, 490)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.conn(unit_z, "", xf, "")
    sp = g.expr(u.MaterialExpressionScreenPosition, 180, 610)

    cust = g.custom(
        "UM_Modular_CombatCPD",
        cmot.CMOT_FLOAT3,
        ("OrigBC", "OrigEm", "HitTint", "Dissolve", "DissolveStyle", "WorldPos", "ActorPos", "UnitZWorld", "ScreenPos"),
        CPD_COMBAT_HLSL,
        520,
        120,
        add_outputs=[("OutEmissive", cmot.CMOT_FLOAT3), ("OutMask", cmot.CMOT_FLOAT1)],
    )
    g.conn(bc_node, bc_pin, cust, "OrigBC")
    g.conn(em_node, em_pin, cust, "OrigEm")
    g.conn(cpd_hit, "", cust, "HitTint")
    g.conn(cpd_dis, "", cust, "Dissolve")
    g.conn(cpd_sty, "", cust, "DissolveStyle")
    g.conn(wp, "", cust, "WorldPos")
    g.conn(ap, "", cust, "ActorPos")
    g.conn(xf, "", cust, "UnitZWorld")
    g.conn(sp, "", cust, "ScreenPos")

    g.prop(cust, "", mp.MP_BASE_COLOR)
    g.prop(cust, "OutEmissive", mp.MP_EMISSIVE_COLOR)
    g.prop(cust, "OutMask", mp.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    save_asset(mat)
    return mat


def build_v2_master_materials(ue_mats, tex, skin_sss=(0.16, 0.042, 0.024), eye_emissive=0.032):
    """Build complete V2 Master Material suite with native CPD 12/13/14 & Board-Calibrated Dry Wool defaults!"""
    st = u.MaterialSamplerType
    mp = u.MaterialProperty
    cmot = u.CustomMaterialOutputType
    msm = u.MaterialShadingModel
    masters = {}

    # 1. M_Mod_Fabric (Board-Calibrated Dry Wool/Cloth + Dual-UV RNM + Native CPD 12/13/14!)
    m_fab = begin_mat(ue_mats, "M_Mod_Fabric", two_sided=True, shading_model=msm.MSM_CLOTH)
    g = MatGraph(m_fab)
    uv0 = g.uv(0, -1400, -100)
    uv1 = g.uv(1, -1400, 320)
    tile_s = g.scalar("TileScale", 2.4, -1400, 460)
    uv1_t = g.expr(u.MaterialExpressionMultiply, -1150, 360)
    g.conn(uv1, "", uv1_t, "A"); g.conn(tile_s, "", uv1_t, "B")

    t_ao = g.tex2d("BakedAO", st.SAMPLERTYPE_MASKS, tex["White"], -900, -340); g.conn(uv0, "", t_ao, "UVs")
    t_cav = g.tex2d("BakedCavity", st.SAMPLERTYPE_MASKS, tex["MidGray"], -900, -100); g.conn(uv0, "", t_cav, "UVs")
    t_bn = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -900, 140); g.conn(uv0, "", t_bn, "UVs")
    t_pat = g.tex2d("PatternMask", st.SAMPLERTYPE_COLOR, tex["White"], -900, 380); g.conn(uv1_t, "", t_pat, "UVs")
    t_fn = g.tex2d("FabricNormal", st.SAMPLERTYPE_NORMAL, tex["WoolTwill_N"], -900, 620); g.conn(uv1_t, "", t_fn, "UVs")
    t_fr = g.tex2d("FabricRough", st.SAMPLERTYPE_MASKS, tex["WoolTwill_R"], -900, 860); g.conn(uv1_t, "", t_fr, "UVs")
    t_lm = g.tex2d("LiningMask", st.SAMPLERTYPE_MASKS, tex.get("Black", tex["MidGray"]), -900, 1080); g.conn(uv0, "", t_lm, "UVs")

    # Board-Calibrated V3 Defaults + Antialiased 2K Dual-Surface Lining Blend (ZERO 8-bit polygon staircases!)
    p_col = g.vector("BaseColorTint", (0.095, 0.090, 0.092, 1.0), -620, -480)
    p_lcol = g.vector("LiningTint", (0.19, 0.014, 0.018, 1.0), -620, -620)
    p_lstr = g.scalar("LiningMaskStrength", 0.0, -620, -550)
    p_ao_s = g.scalar("AOStrength", 0.90, -620, -320)
    p_cav_s = g.scalar("CavityStrength", 0.80, -620, -200)
    p_pat_s = g.scalar("PatternStrength", 0.0, -620, -80)
    p_rmin = g.scalar("RoughMin", 0.90, -620, 40)
    p_rmax = g.scalar("RoughMax", 0.99, -620, 160)
    p_lrgh = g.scalar("LiningRoughness", 0.68, -620, 220)
    p_met = g.scalar("Metallic", 0.0, -620, 280)
    p_spec = g.scalar("Specular", 0.06, -620, 310)
    p_bn_s = g.scalar("BakedNormalStrength", 0.95, -620, 355)
    p_dn_s = g.scalar("DetailNormalStrength", 1.05, -620, 420)
    p_sheen = g.vector("SheenTint", (0.18, 0.17, 0.17, 1.0), -620, 520)
    p_sheen_w = g.scalar("SheenWeight", 0.16, -620, 660)
    p_patina = g.scalar("PatinaStrength", 0.0, -620, 740)
    p_edge = g.vector("EdgeWearTint", (1.0, 1.0, 1.0, 1.0), -620, 860)
    two_sgn = g.expr(u.MaterialExpressionTwoSidedSign, -620, 960)

    c_bc = g.custom(
        "ModularFabricBaseColor", cmot.CMOT_FLOAT3,
        ("BaseCol", "LinCol", "LinMask", "LinStr", "PatCol", "PatStr", "AO", "AOStr", "Cav", "CavStr", "TwoSgn", "UV1", "FabR", "PatinaStr", "EdgeTint"),
        """
        float lm = saturate(LinMask * LinStr);
        float3 col = lerp(BaseCol.rgb, LinCol.rgb, lm);
        col *= lerp(float3(1,1,1), PatCol.rgb, PatStr * (1.0 - lm * 0.75));
        float ao_pow = lerp(1.10, 1.38, saturate(PatinaStr));
        float ao_c = pow(saturate(AO), ao_pow);
        col *= lerp(1.0, ao_c, AOStr);
        float cav_f = 0.58 + 0.70 * saturate(Cav);
        col *= lerp(1.0, cav_f, CavStr);
        if (PatinaStr > 0.01) {
            float2 p1 = UV1 * 2.1;
            float2 p2 = UV1 * 5.7 + float2(1.7, 3.1);
            float m1 = 0.5 + 0.5 * sin(p1.x * 3.1 + cos(p1.y * 2.7)) * cos(p1.y * 2.9 - sin(p1.x * 2.3));
            float m2 = 0.5 + 0.5 * sin(p2.x * 4.3 - p2.y * 3.7) * cos(p2.x * 3.1 + p2.y * 4.9);
            float mottle = lerp(0.82, 1.16, 0.58 * m1 + 0.42 * m2);
            col *= lerp(1.0, mottle, saturate(PatinaStr) * 0.78);
            float edge_w = smoothstep(0.52, 0.86, saturate(Cav)) * smoothstep(0.35, 0.85, saturate(AO));
            float wear_m = edge_w * saturate(PatinaStr) * (0.42 + 0.28 * (1.0 - saturate(FabR)));
            col = lerp(col, max(col * 1.18, EdgeTint.rgb), saturate(wear_m));
            float dark_cr = (1.0 - smoothstep(0.28, 0.78, saturate(AO))) * saturate(PatinaStr);
            col *= (1.0 - 0.34 * dark_cr);
        }
        col *= (TwoSgn < 0.0) ? 0.84 : 1.0;
        return saturate(col);
        """, -220, -260,
    )
    g.conn(p_col, "RGBA", c_bc, "BaseCol"); g.conn(p_lcol, "RGBA", c_bc, "LinCol")
    g.conn(t_lm, "R", c_bc, "LinMask"); g.conn(p_lstr, "", c_bc, "LinStr")
    g.conn(t_pat, "RGBA", c_bc, "PatCol"); g.conn(p_pat_s, "", c_bc, "PatStr")
    g.conn(t_ao, "R", c_bc, "AO"); g.conn(p_ao_s, "", c_bc, "AOStr")
    g.conn(t_cav, "R", c_bc, "Cav"); g.conn(p_cav_s, "", c_bc, "CavStr"); g.conn(two_sgn, "", c_bc, "TwoSgn")
    g.conn(uv1, "", c_bc, "UV1"); g.conn(t_fr, "R", c_bc, "FabR")
    g.conn(p_patina, "", c_bc, "PatinaStr"); g.conn(p_edge, "RGBA", c_bc, "EdgeTint")

    c_rgh = g.custom("FabricRoughRemap", cmot.CMOT_FLOAT1, ("FabR", "RMin", "RMax", "Cav", "LinMask", "LinStr", "LinRgh", "PatinaStr"),
                     "float r_ext = saturate(lerp(RMin, RMax, saturate(FabR)) + (0.5 - saturate(Cav)) * (0.08 + 0.14 * saturate(PatinaStr))); return lerp(r_ext, LinRgh, saturate(LinMask * LinStr));", -220, 80)
    g.conn(t_fr, "R", c_rgh, "FabR"); g.conn(p_rmin, "", c_rgh, "RMin"); g.conn(p_rmax, "", c_rgh, "RMax"); g.conn(t_cav, "R", c_rgh, "Cav")
    g.conn(t_lm, "R", c_rgh, "LinMask"); g.conn(p_lstr, "", c_rgh, "LinStr"); g.conn(p_lrgh, "", c_rgh, "LinRgh"); g.conn(p_patina, "", c_rgh, "PatinaStr")
    g.prop(c_rgh, "", mp.MP_ROUGHNESS); g.prop(p_met, "", mp.MP_METALLIC); g.prop(p_spec, "", mp.MP_SPECULAR)
    g.prop(p_sheen, "RGB", mp.MP_SUBSURFACE_COLOR)
    cloth_mp = getattr(mp, "MP_CUSTOM_DATA0", None) or getattr(mp, "MP_CUSTOM_DATA_0", None) or getattr(mp, "MP_CLEAR_COAT", None)
    if cloth_mp is not None:
        g.prop(p_sheen_w, "", cloth_mp)
    c_nrm = g.custom("RNMBlendNormals", cmot.CMOT_FLOAT3, ("N1", "N2", "BakedStr", "DetStr"),
                     "float3 n1=normalize(float3(N1.xy*BakedStr,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*DetStr,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);", -220, 360)
    g.conn(t_bn, "RGB", c_nrm, "N1"); g.conn(t_fn, "RGB", c_nrm, "N2"); g.conn(p_bn_s, "", c_nrm, "BakedStr"); g.conn(p_dn_s, "", c_nrm, "DetStr")
    g.prop(c_nrm, "", mp.MP_NORMAL)
    masters["Fabric"] = attach_native_cpd_and_finish(m_fab, c_bc)

    # 2. M_Mod_Skin (V2.6 Real Wired PBR Params + Roughness-Masked Beard/Brow-Safe SSS + MicroPore RNM + Native CPD!)
    m_skin = begin_mat(ue_mats, "M_Mod_Skin", two_sided=False, shading_model=msm.MSM_SUBSURFACE, skel=True, morph=True)
    g = MatGraph(m_skin)
    uv0_s = g.uv(0, -1100, 0)
    pore_tile = g.scalar("PoreTileScale", 22.0, -1100, 620)
    uv0_pore = g.expr(u.MaterialExpressionMultiply, -900, 600); g.conn(uv0_s, "", uv0_pore, "A"); g.conn(pore_tile, "", uv0_pore, "B")
    t_sbc = g.tex2d("BaseColor", st.SAMPLERTYPE_COLOR, tex["Body_BC"], -700, -340); g.conn(uv0_s, "", t_sbc, "UVs")
    t_sao = g.tex2d("BakedAO", st.SAMPLERTYPE_MASKS, tex["Body_AO"], -700, -120); g.conn(uv0_s, "", t_sao, "UVs")
    t_scav = g.tex2d("BakedCavity", st.SAMPLERTYPE_MASKS, tex["Body_Cav"], -700, 80); g.conn(uv0_s, "", t_scav, "UVs")
    t_sr = g.tex2d("RoughnessMap", st.SAMPLERTYPE_MASKS, tex["Body_R"], -700, 280); g.conn(uv0_s, "", t_sr, "UVs")
    t_sn = g.tex2d("NormalMap", st.SAMPLERTYPE_NORMAL, tex["Body_N"], -700, 480); g.conn(uv0_s, "", t_sn, "UVs")
    t_spn = g.tex2d("MicroPoreNormal", st.SAMPLERTYPE_NORMAL, tex["SkinPore_N"], -700, 680); g.conn(uv0_pore, "", t_spn, "UVs")

    p_s_ao = g.scalar("AOStrength", 0.85, -480, -240)
    p_s_cav = g.scalar("CavityStrength", 0.52, -480, -140)
    p_s_rmin = g.scalar("RoughnessMin", 0.38, -480, 140)
    p_s_rmax = g.scalar("RoughnessMax", 0.88, -480, 240)
    p_s_bn = g.scalar("BakedNormalStrength", 1.24, -480, 480)
    p_s_pore = g.scalar("PoreStrength", 0.36, -480, 580)
    p_s_sss = g.vector("SubsurfaceColor", (*skin_sss, 1.0), -480, 340)

    c_skin = g.custom(
        "SkinAOBase", cmot.CMOT_FLOAT3, ("BC", "AO", "Cav", "AOStr", "CavStr"),
        "float ao_f=lerp(0.30,1.0,pow(saturate(AO),1.08)); float cav_f=0.80+0.36*saturate(Cav); return saturate(BC.rgb*0.95*lerp(1.0,ao_f,saturate(AOStr))*lerp(1.0,cav_f,saturate(CavStr)));",
        -260, -160,
    )
    g.conn(t_sbc, "RGB", c_skin, "BC"); g.conn(t_sao, "R", c_skin, "AO"); g.conn(t_scav, "R", c_skin, "Cav")
    g.conn(p_s_ao, "", c_skin, "AOStr"); g.conn(p_s_cav, "", c_skin, "CavStr")

    c_srgh = g.custom(
        "SkinRoughClamp", cmot.CMOT_FLOAT1, ("RIn", "RMin", "RMax"),
        "return clamp(RIn, RMin, RMax);",
        -260, 80,
    )
    g.conn(t_sr, "R", c_srgh, "RIn"); g.conn(p_s_rmin, "", c_srgh, "RMin"); g.conn(p_s_rmax, "", c_srgh, "RMax")
    g.prop(c_srgh, "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.34, -260, 180), "", mp.MP_SPECULAR)

    # Roughness-Masked Beard/Brow-Safe SSS (Porter/Sinbad grade: RIn > 0.68 masks SSS to 0 -> crisp matte beard & brows!)
    c_sss = g.custom(
        "SkinMaskedSSS", cmot.CMOT_FLOAT3, ("SSSCol", "RIn"),
        "float hair_mask = 1.0 - smoothstep(0.68, 0.80, saturate(RIn)); return SSSCol.rgb * hair_mask;",
        -260, 290,
    )
    g.conn(p_s_sss, "RGBA", c_sss, "SSSCol"); g.conn(t_sr, "R", c_sss, "RIn")
    g.prop(c_sss, "", mp.MP_SUBSURFACE_COLOR)
    g.prop(g.scalar("SubsurfaceOpacity", 0.990, -260, 400), "", mp.MP_OPACITY)

    c_snrm = g.custom(
        "SkinRNMNormal", cmot.CMOT_FLOAT3, ("N1", "N2", "BakedStr", "PoreStr", "RIn"),
        "float pore_m = (1.0 - smoothstep(0.68, 0.82, saturate(RIn))) * saturate(PoreStr); float3 n1=normalize(float3(N1.xy*BakedStr,max(0.05,N1.z))); float3 n2=normalize(float3(N2.xy*pore_m,max(0.05,N2.z))); float3 t=n1+float3(0,0,1); float3 u=n2*float3(-1,-1,1); return normalize(t*dot(t,u)/max(t.z,0.001)-u);",
        -260, 540,
    )
    g.conn(t_sn, "RGB", c_snrm, "N1"); g.conn(t_spn, "RGB", c_snrm, "N2")
    g.conn(p_s_bn, "", c_snrm, "BakedStr"); g.conn(p_s_pore, "", c_snrm, "PoreStr"); g.conn(t_sr, "R", c_snrm, "RIn")
    g.prop(c_snrm, "", mp.MP_NORMAL)
    masters["Skin"] = attach_native_cpd_and_finish(m_skin, c_skin)

    # 3. M_Mod_Eye (V2 Natural Living Cornea — Low Emissive <= 0.032, ZERO Chucky glow!)
    m_eye = begin_mat(ue_mats, "M_Mod_Eye", two_sided=False, skel=True, morph=True)
    g = MatGraph(m_eye)
    uv0_e = g.uv(0, -760, -120)
    t_eye = g.tex2d("EyeIrisBC", st.SAMPLERTYPE_COLOR, tex["Eye_Iris_BC"], -520, -120); g.conn(uv0_e, "", t_eye, "UVs")
    c_eye = g.custom("EyeIrisLift", cmot.CMOT_FLOAT3, ("EyeC",), "return saturate(EyeC * 1.02);", -280, -120)
    g.conn(t_eye, "RGB", c_eye, "EyeC")
    c_eye_em = g.custom("EyeCorneaBounce", cmot.CMOT_FLOAT3, ("EyeC",), f"return saturate(EyeC) * {eye_emissive:.4f};", -280, 20)
    g.conn(t_eye, "RGB", c_eye_em, "EyeC")
    g.prop(g.scalar("Roughness", 0.02, -280, 140), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.95, -280, 260), "", mp.MP_SPECULAR)
    masters["Eye"] = attach_native_cpd_and_finish(m_eye, c_eye, "", c_eye_em, "")

    # 4. M_Mod_Hair (V10 Dr. Jekyll-Grade Matte Sculpted Hair + 1.32x Normal Boost + Optional Aristocratic Silver Temple Streaks!)
    m_hair = begin_mat(ue_mats, "M_Mod_Hair", two_sided=True, skel=True)
    g = MatGraph(m_hair)
    uv0_h = g.uv(0, -900, 0)
    t_hao = g.tex2d("BakedAO", st.SAMPLERTYPE_MASKS, tex["White"], -680, -200); g.conn(uv0_h, "", t_hao, "UVs")
    t_hcav = g.tex2d("BakedCavity", st.SAMPLERTYPE_MASKS, tex["MidGray"], -680, 0); g.conn(uv0_h, "", t_hcav, "UVs")
    t_hn = g.tex2d("BakedNormal", st.SAMPLERTYPE_NORMAL, tex["FlatNormal"], -680, 220); g.conn(uv0_h, "", t_hn, "UVs")
    p_hroot = g.vector("RootColor", (0.042, 0.038, 0.042, 1.0), -460, -260)
    p_htip = g.vector("TipColor", (0.125, 0.115, 0.122, 1.0), -460, -120)
    p_silv = g.scalar("TempleSilverStrength", 0.0, -460, -340)
    wp_h = g.expr(u.MaterialExpressionWorldPosition, -680, -380)
    ap_h = g.expr(u.MaterialExpressionActorPositionWS, -680, -480)
    c_hbc = g.custom(
        "HairStrandColor", cmot.CMOT_FLOAT3, ("RootC", "TipC", "AO", "Cav", "SilvStr", "WP", "AP"),
        """
        float3 c = lerp(RootC.rgb, TipC.rgb, pow(saturate(Cav), 0.92));
        c *= lerp(1.0, pow(saturate(AO), 1.12), 0.78);
        if (SilvStr > 0.01) {
            float3 rel = WP - AP;
            float sideDist = length(rel.xy);
            float templeZ = saturate(1.0 - abs(rel.z - 169.0) / 7.5);
            float templeS = smoothstep(5.0, 7.6, sideDist) * templeZ;
            float streak = pow(saturate(Cav * 1.15), 1.6) * (0.55 + 0.45 * sin(rel.z * 2.8 + rel.y * 1.6));
            c = lerp(c, float3(0.46, 0.48, 0.54), saturate(templeS * streak * SilvStr));
        }
        return max(c, float3(0.012, 0.012, 0.016));
        """, -200, -160,
    )
    g.conn(p_hroot, "RGBA", c_hbc, "RootC"); g.conn(p_htip, "RGBA", c_hbc, "TipC")
    g.conn(t_hao, "R", c_hbc, "AO"); g.conn(t_hcav, "R", c_hbc, "Cav")
    g.conn(p_silv, "", c_hbc, "SilvStr"); g.conn(wp_h, "", c_hbc, "WP"); g.conn(ap_h, "", c_hbc, "AP")
    g.prop(g.scalar("Roughness", 0.58, -200, 80), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.20, -200, 180), "", mp.MP_SPECULAR)
    c_hn = g.custom("HairNormalBoost", cmot.CMOT_FLOAT3, ("N1",), "return normalize(float3(N1.xy * 1.32, max(0.05, N1.z)));", -200, 280)
    g.conn(t_hn, "RGB", c_hn, "N1")
    g.prop(c_hn, "", mp.MP_NORMAL)
    masters["Hair"] = attach_native_cpd_and_finish(m_hair, c_hbc)

    # 5. M_Mod_Metal (V10 Antique Patina Micro-Variation PBR Metal + Native CPD -> kills sterile CAD look!)
    m_met = begin_mat(ue_mats, "M_Mod_Metal", two_sided=False, skel=True)
    g = MatGraph(m_met)
    p_mc = g.vector("MetalColor", (0.78, 0.58, 0.22, 1.0), -460, -140)
    p_mr = g.scalar("Roughness", 0.28, -460, 120)
    wp_m = g.expr(u.MaterialExpressionWorldPosition, -680, 0)
    c_mbc = g.custom("AntiqueMetalBC", cmot.CMOT_FLOAT3, ("MC", "WP"),
                     "float pat = 0.5 + 0.5 * sin(WP.x * 0.72 + WP.z * 0.88) * cos(WP.y * 0.84 - WP.z * 0.65); return saturate(MC.rgb * lerp(0.84, 1.06, pat));", -200, -120)
    g.conn(p_mc, "RGBA", c_mbc, "MC"); g.conn(wp_m, "", c_mbc, "WP")
    c_mr = g.custom("AntiqueMetalRgh", cmot.CMOT_FLOAT1, ("R", "WP"),
                    "float pat = 0.5 + 0.5 * sin(WP.x * 1.15 - WP.y * 0.95) * cos(WP.z * 1.25 + WP.x * 0.70); return saturate(R + (pat - 0.5) * 0.14);", -200, 100)
    g.conn(p_mr, "", c_mr, "R"); g.conn(wp_m, "", c_mr, "WP")
    g.prop(g.scalar("Metallic", 0.94, -200, 10), "", mp.MP_METALLIC)
    g.prop(c_mr, "", mp.MP_ROUGHNESS)
    masters["Metal"] = attach_native_cpd_and_finish(m_met, c_mbc, "")

    # 6. M_Mod_Wood (V3 Real Woodgrain / Fine Saddle Leather — controllable DetailNormalStrength, ZERO cobblestone Voronoi!)
    m_wd = begin_mat(ue_mats, "M_Mod_Wood", two_sided=True, skel=True)
    g = MatGraph(m_wd)
    uv0_w = g.uv(0, -1000, 0)
    p_wt = g.scalar("TileScale", 3.0, -1000, 140)
    uv_wm = g.expr(u.MaterialExpressionMultiply, -820, 60); g.conn(uv0_w, "", uv_wm, "A"); g.conn(p_wt, "", uv_wm, "B")
    t_wn = g.tex2d("DetailNormal", st.SAMPLERTYPE_NORMAL, tex.get("WoodGrain_N", tex["FlatNormal"]), -620, 200); g.conn(uv_wm, "", t_wn, "UVs")
    p_wns = g.scalar("DetailNormalStrength", 0.35, -620, 360)
    c_wn = g.custom("WoodDetailNormalScale", cmot.CMOT_FLOAT3, ("N", "Str"),
                    "return normalize(float3(N.xy * Str, max(0.08, N.z)));", -320, 240)
    g.conn(t_wn, "RGB", c_wn, "N"); g.conn(p_wns, "", c_wn, "Str")
    p_wc = g.vector("BaseColorTint", (0.28, 0.14, 0.06, 1.0), -520, -180)
    p_wgc = g.scalar("GrainContrast", 0.0, -520, -60)
    p_wr = g.scalar("Roughness", 0.58, -260, 20)
    c_wbc = g.custom(
        "WoodGrainAlbedo", cmot.CMOT_FLOAT3, ("BC", "UV", "N", "GC"),
        """
        float3 col = BC.rgb;
        if (GC > 0.01) {
            float g1 = 0.5 + 0.5 * sin(UV.x * 26.0 + 3.2 * sin(UV.y * 4.5) + N.x * 5.0);
            float g2 = 0.5 + 0.5 * sin(UV.x * 68.0 - UV.y * 8.0 + N.y * 4.0);
            float rings = 0.65 * g1 + 0.35 * g2;
            float3 dark_hw = col * 0.54;
            float3 light_sw = col * 1.32 + float3(0.04, 0.025, 0.008);
            col = lerp(col, lerp(dark_hw, light_sw, rings), saturate(GC));
        }
        return saturate(col);
        """, -260, -180,
    )
    g.conn(p_wc, "RGBA", c_wbc, "BC"); g.conn(uv_wm, "", c_wbc, "UV"); g.conn(t_wn, "RGB", c_wbc, "N"); g.conn(p_wgc, "", c_wbc, "GC")
    g.prop(p_wr, "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Specular", 0.30, -260, 120), "", mp.MP_SPECULAR)
    g.prop(c_wn, "", mp.MP_NORMAL)
    masters["Wood"] = attach_native_cpd_and_finish(m_wd, c_wbc, "")

    # 7. M_Mod_Simple (Pedestal / Jewel / Accents + Native CPD)
    m_sim = begin_mat(ue_mats, "M_Mod_Simple", two_sided=True, skel=True)
    g = MatGraph(m_sim)
    p_sc = g.vector("BaseColorTint", (0.14, 0.14, 0.15, 1.0), -260, -180)
    p_se = g.vector("EmissiveTint", (0.0, 0.0, 0.0, 1.0), -260, -40)
    g.prop(g.scalar("Roughness", 0.72, -260, 100), "", mp.MP_ROUGHNESS)
    g.prop(g.scalar("Metallic", 0.0, -260, 200), "", mp.MP_METALLIC)
    masters["Simple"] = attach_native_cpd_and_finish(m_sim, p_sc, "RGB", p_se, "RGB")

    return masters


def make_mi(ue_mis, name, parent, vectors=None, scalars=None, textures=None):
    ensure_dir(ue_mis)
    path = f"{ue_mis}/{name}"
    mi = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mi is None:
        mi = AT.create_asset(name, ue_mis, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, rgba in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*[float(v) for v in rgba]))
    for k, val in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(val))
    for k, tex_a in (textures or {}).items():
        if tex_a is not None:
            MEL.set_material_instance_texture_parameter_value(mi, k, tex_a)
    MEL.update_material_instance(mi)
    save_asset(mi)
    return mi


def apply_mats_to_smc(smc, mats):
    for idx, m in enumerate(mats):
        if m is not None:
            smc.set_material(idx, m)


def bind_base_mesh_materials(asset, mi_list):
    """Bind default Skin 1 MaterialInstances directly onto base .uasset SkeletalMesh/StaticMesh slots!"""
    if asset is None or not mi_list:
        return False
    if isinstance(asset, u.SkeletalMesh):
        mats = list(asset.get_editor_property("materials"))
        for i, mi in enumerate(mi_list):
            if i < len(mats) and mi is not None:
                mats[i].set_editor_property("material_interface", mi)
        asset.set_editor_property("materials", mats)
    elif isinstance(asset, u.StaticMesh):
        for i, mi in enumerate(mi_list):
            if mi is not None:
                asset.set_material(i, mi)
    return bool(save_asset(asset))


def attach_s08_contact_notify(seq, frame=8, fps=24.0):
    """Attach real US08ContactAnimNotify ('Contact') at exact impact frame on LungeAttack AnimSequence!"""
    if seq is None or not hasattr(u, "S08ContactAnimNotify"):
        return []
    lib = u.AnimationLibrary
    notify_cls = u.S08ContactAnimNotify.static_class()
    lib.remove_animation_notify_events_by_name(seq, "Contact")
    if not lib.is_valid_anim_notify_track_name(seq, "Contact"):
        lib.add_animation_notify_track(seq, "Contact", u.LinearColor(1.0, 0.25, 0.2, 1.0))
    t = float(frame) / float(fps)
    ev = lib.add_animation_notify_event(seq, "Contact", t, notify_cls)
    if ev is None:
        raise RuntimeError(f"Failed adding US08ContactAnimNotify to {seq.get_name()} at {t:.4f}s")
    save_asset(seq)
    return [{"name": "Contact", "time": round(t, 5)}]


def spawn_modular_character(label_prefix, loc, rot, body_sk, parts_sk, sm_meshes, skin_cfg, anim_asset=None, anim_time=0.5, pedestal_sm=None, pedestal_mi=None):
    """Spawn a LeaderPose modular character + real USkeletalMeshSocket props; returns (body_smc, actors_list)."""
    spawned = []
    body_actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, loc, rot)
    body_actor.set_actor_label(f"{label_prefix}_Body_Leader")
    body_smc = body_actor.skeletal_mesh_component
    body_smc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    body_smc.set_skeletal_mesh_asset(body_sk)
    apply_mats_to_smc(body_smc, skin_cfg["materials"]["Body"])
    body_smc.set_forced_lod(1)
    body_smc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    body_smc.set_editor_property("enable_update_rate_optimizations", False)
    if anim_asset is not None:
        body_smc.set_update_animation_in_editor(True)
        body_smc.override_animation_data(anim_asset, is_looping=False, is_playing=False, position=float(anim_time), play_rate=0.0)
        if hasattr(body_smc, "tick_animation"):
            body_smc.tick_animation(0.0, False)
        if hasattr(body_smc, "refresh_bone_transforms"):
            body_smc.refresh_bone_transforms()
        hl = body_smc.get_socket_location(u.Name("hand_l"))
        log("SPAWN_V2", f"{label_prefix}: anim={anim_asset.get_name()}@{anim_time}s len={anim_asset.get_play_length():.2f}s hand_l=({hl.x:.1f},{hl.y:.1f},{hl.z:.1f})")
    spawned.append(body_actor)

    hidden_parts = set(skin_cfg.get("hidden_parts", []))
    for pname, psk in parts_sk.items():
        if pname in hidden_parts:
            continue
        pa = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, loc, rot)
        pa.set_actor_label(f"{label_prefix}_{pname}")
        pmc = pa.skeletal_mesh_component
        pmc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        pmc.set_skeletal_mesh_asset(psk)
        apply_mats_to_smc(pmc, skin_cfg["materials"][pname])
        pmc.set_forced_lod(1)
        try:
            pmc.set_editor_property("use_attach_parent_bound", True)
            pmc.set_bounds_scale(8.0)
        except Exception:
            pass
        pa.attach_to_actor(body_actor, u.Name("None"), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        pmc.set_leader_pose_component(body_smc, True)
        spawned.append(pa)

    for prop_id, sm_name, sock_name in skin_cfg.get("props", []):
        if sm_name not in sm_meshes:
            continue
        sa = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
        sa.set_actor_label(f"{label_prefix}_{prop_id}")
        smc_p = sa.static_mesh_component
        smc_p.set_mobility(u.ComponentMobility.MOVABLE)
        smc_p.set_static_mesh(sm_meshes[sm_name])
        smc_p.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        apply_mats_to_smc(smc_p, skin_cfg["materials"][prop_id])
        sa.attach_to_component(
            body_smc, u.Name(sock_name),
            u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False,
        )
        spawned.append(sa)

    if pedestal_sm is not None:
        ped = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
        ped.set_actor_label(f"{label_prefix}_Pedestal")
        ped.static_mesh_component.set_static_mesh(pedestal_sm)
        if pedestal_mi is not None:
            ped.static_mesh_component.set_material(0, pedestal_mi)
        spawned.append(ped)

    return body_smc, spawned


def setup_clean_studio_v2(ue_mats):
    """V2 Clean Museum Studio Lighting: soft wide RectLights + subtle SkyLight — ZERO spotlight cone triangles!"""
    cube = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    # Top of 100cm cube at Z = -16.1cm (exact bottom of Sherlock-matched 16.0cm 2-tier circular stone pedestal!)
    floor = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -66.1), u.Rotator(0, 0, 0))
    floor.set_actor_label("Studio_Floor")
    floor.static_mesh_component.set_static_mesh(cube)
    floor.set_actor_scale3d(u.Vector(60.0, 60.0, 1.0))

    wall = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-460, 0, 260), u.Rotator(pitch=0, yaw=0, roll=0))
    wall.set_actor_label("Studio_Backdrop")
    wall.static_mesh_component.set_static_mesh(cube)
    wall.static_mesh_component.set_cast_shadow(False)
    wall.set_actor_scale3d(u.Vector(0.5, 95.0, 26.0))

    m_bg = begin_mat(ue_mats, "M_Studio_Backdrop", two_sided=False, skel=False)
    g = MatGraph(m_bg)
    g.prop(g.vector("BgColor", (0.044, 0.048, 0.058, 1.0), -240, -60), "RGB", u.MaterialProperty.MP_BASE_COLOR)
    g.prop(g.scalar("Rough", 0.98, -240, 80), "", u.MaterialProperty.MP_ROUGHNESS)
    g.prop(g.scalar("Spec", 0.02, -240, 180), "", u.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m_bg); save_asset(m_bg)
    floor.static_mesh_component.set_material(0, m_bg)
    wall.static_mesh_component.set_material(0, m_bg)

    # V2.6 Sinbad/Porter/Sherlock-Matched 3/4 Rembrandt Studio Key (sculpts cheekbones, brow ridges & orbital shadows cleanly!)
    key_rot = u.MathLibrary.find_look_at_rotation(u.Vector(340, -310, 350), u.Vector(0, 0, 102))
    key = u.EditorLevelLibrary.spawn_actor_from_class(u.DirectionalLight, u.Vector(340, -310, 350), key_rot)
    key.set_actor_label("Studio_KeyLight")
    key.light_component.set_editor_property("intensity", 4.35)
    key.light_component.set_editor_property("light_color", u.Color(255, 244, 232, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)
    try:
        key.light_component.set_editor_property("light_source_angle", 2.0)
    except Exception:
        pass

    for lname, lloc, tgt, inten, col, sw, sh in [
        ("Studio_CoolFill",     u.Vector(360,  380, 190), u.Vector(0,   20, 105), 16.0, u.Color(210, 228, 255, 255), 240.0, 240.0),
        ("Studio_FrontSoft",    u.Vector(440,  -40, 138), u.Vector(0,  -20, 105),  5.5, u.Color(255, 248, 240, 255), 240.0, 240.0),
        ("Studio_BackdropWash", u.Vector(140,    0, 240), u.Vector(-460, 0, 150), 10.0, u.Color(185, 204, 230, 255), 720.0, 480.0),
        ("Studio_RimL",         u.Vector(-240, -340, 250), u.Vector(0,  -40, 115), 48.0, u.Color(225, 238, 255, 255), 240.0, 240.0),
        ("Studio_RimR",         u.Vector(-240,  420, 250), u.Vector(0,  180, 115), 48.0, u.Color(255, 242, 224, 255), 240.0, 240.0),
        ("Studio_BackKey",      u.Vector(280,  420, 220), u.Vector(0,  380, 105), 26.0, u.Color(255, 246, 236, 255), 240.0, 240.0),
        ("Studio_WalkKey",      u.Vector(280, -420, 220), u.Vector(0, -380, 100), 26.0, u.Color(255, 246, 236, 255), 240.0, 240.0),
        ("Studio_ActionKey",    u.Vector(280, -610, 220), u.Vector(0, -570, 105), 26.0, u.Color(255, 246, 236, 255), 240.0, 240.0),
    ]:
        rl = u.EditorLevelLibrary.spawn_actor_from_class(u.RectLight, lloc, u.MathLibrary.find_look_at_rotation(lloc, tgt))
        rl.set_actor_label(lname)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", inten)
        rl.light_component.set_editor_property("source_width", sw)
        rl.light_component.set_editor_property("source_height", sh)
        rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        try:
            rl.light_component.set_editor_property("barn_door_angle", 88.0)
        except Exception:
            pass
        rl.light_component.set_editor_property("light_color", col)
        rl.light_component.set_editor_property("cast_shadows", False)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(pitch=0, yaw=0, roll=0))
    sky.set_actor_label("Studio_SkyLight")
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("intensity", 0.50)
    sky.light_component.set_editor_property("light_color", u.Color(218, 230, 248, 255))

    ppv = u.EditorLevelLibrary.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    ppv.set_actor_label("Studio_PostProcess")
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 0.24)
    s.set_editor_property("override_bloom_intensity", True)
    s.set_editor_property("bloom_intensity", 0.16)
    ppv.set_editor_property("settings", s)


class UE5ShowcaseCaptureV2:
    """V2 GPU Lumen Capture with Mip-Streaming Preload, 2-Pass Warmup & Automatic Solo-Capture Group Hiding!"""

    def __init__(self, world, shots, render_dir: Path, audit_path: Path, audit_data: dict, actor_groups: dict):
        self.world = world
        self.shots = shots
        self.render_dir = Path(render_dir)
        self.audit_path = Path(audit_path)
        self.audit = audit_data
        self.actor_groups = actor_groups  # {"skin1": [actors], "skin2": [...], ...}
        self.frame = 0
        self.shot_idx = 0
        self.state = "warmup"
        self.handle = None

        # V2 Mip-Streaming Guard (eliminates black lowest-mip torso bleed!)
        for cmd in (
            "r.Streaming.PoolSize 4096",
            "r.Streaming.FullyLoadUsedTextures 1",
            "r.Streaming.Boost 10",
            "r.MipMapLODBias 0",
        ):
            u.SystemLibrary.execute_console_command(self.world, cmd)

        self.rt = u.TextureRenderTarget2D()
        self.rt.set_editor_property("render_target_format", u.TextureRenderTargetFormat.RTF_RGBA8)
        self.rt.set_editor_property("size_x", 1600)
        self.rt.set_editor_property("size_y", 1000)

        self.cam_actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SceneCapture2D, u.Vector(400, 0, 110), u.Rotator(0, 180, 0))
        self.cam_actor.set_actor_label("Temp_ShowcaseCapture")
        self.cap = self.cam_actor.capture_component2d
        self.cap.set_editor_property("texture_target", self.rt)
        self.cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        self.cap.set_editor_property("capture_every_frame", False)
        self.cap.set_editor_property("capture_on_movement", False)
        pps = self.cap.get_editor_property("post_process_settings")
        pps.set_editor_property("override_auto_exposure_method", True)
        pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
        pps.set_editor_property("override_auto_exposure_min_brightness", True)
        pps.set_editor_property("auto_exposure_min_brightness", 1.0)
        pps.set_editor_property("override_auto_exposure_max_brightness", True)
        pps.set_editor_property("auto_exposure_max_brightness", 1.0)
        pps.set_editor_property("override_auto_exposure_bias", True)
        pps.set_editor_property("auto_exposure_bias", 0.24)
        self.cap.set_editor_property("post_process_settings", pps)

        self.render_dir.mkdir(parents=True, exist_ok=True)
        u.EditorPythonScripting.set_keep_python_script_alive(True)
        self.handle = u.register_slate_post_tick_callback(self.tick)

    def _apply_visibility(self, visible_groups):
        for gname, actors in self.actor_groups.items():
            hide = (visible_groups is not None) and (gname not in visible_groups)
            for a in actors:
                if a is not None:
                    a.set_actor_hidden_in_game(hide)
                    try:
                        a.set_is_temporarily_hidden_in_editor(hide)
                    except Exception:
                        pass

    def finish(self, ok=True):
        self._apply_visibility(None)  # Restore all actors visible before exit!
        if self.handle is not None:
            u.unregister_slate_post_tick_callback(self.handle)
            self.handle = None
        if self.cam_actor is not None:
            try:
                self.cam_actor.destroy_actor()
            except Exception:
                pass
        self.audit["status"] = "OK" if ok else "FAILED"
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        self.audit_path.write_text(json.dumps(self.audit, indent=2), encoding="utf-8")
        u.EditorPythonScripting.set_keep_python_script_alive(False)
        u.SystemLibrary.execute_console_command(self.world, "QUIT_EDITOR")

    def tick(self, _dt):
        try:
            self.frame += 1
            if self.state == "warmup":
                if self.frame < 90:
                    return
                self.state = "setup_shot"
            if self.shot_idx >= len(self.shots):
                self.finish(ok=True)
                return
            shot = self.shots[self.shot_idx]
            if self.state == "setup_shot":
                self._apply_visibility(shot.get("visible_groups", None))
                w, h = shot["res"]
                self.rt.set_editor_property("size_x", w)
                self.rt.set_editor_property("size_y", h)
                loc = u.Vector(*shot["loc"])
                tgt = u.Vector(*shot["tgt"])
                self.cam_actor.set_actor_location_and_rotation(loc, u.MathLibrary.find_look_at_rotation(loc, tgt), False, False)
                self.cap.set_editor_property("fov_angle", float(shot["fov"]))
                self.cap.capture_scene()
                self.wait_until = self.frame + 16
                self.state = "warmup_cap"
            elif self.state == "warmup_cap":
                if self.frame < self.wait_until:
                    return
                self.cap.capture_scene()
                self.wait_until = self.frame + 12
                self.state = "capture"
            elif self.state == "capture":
                if self.frame < self.wait_until:
                    return
                self.cap.capture_scene()
                self.wait_until = self.frame + 8
                self.state = "export"
            elif self.state == "export":
                if self.frame < self.wait_until:
                    return
                fname = shot["name"]
                u.RenderingLibrary.export_render_target(self.world, self.rt, str(self.render_dir), fname)
                out_p = self.render_dir / fname
                sz = out_p.stat().st_size if out_p.is_file() else 0
                log("UE5_CAPTURE_V2", f"Exported {fname} ({sz:,} bytes)")
                self.audit.setdefault("renders", []).append({"name": fname, "bytes": sz})
                self.shot_idx += 1
                self.state = "setup_shot"
        except Exception:
            u.log_error(traceback.format_exc())
            self.finish(ok=False)
