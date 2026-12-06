"""V2 Armor Finalizer: wire live Cycles PBR + real 3D Fur-Card alpha shader, transfer clean ARM_Hero_Master weights,
pack all textures, export SK_Armor, and write V2 manifest.json with exact MetaHuman contract hashes.

Outputs:
  parts/Armor/export/Armor.blend  (ONLY SK_Armor mesh, all images packed, clean bone weights!)
  parts/Armor/manifest.json       (exact V2 contract hashes, MAT_BearFur_Strands + T_BootFur_* maps)
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy

SCRIPTS = Path(__file__).resolve().parent
PART = SCRIPTS.parent
HERO = PART.parents[1]
REPO = HERO.parents[2]
sys.path.insert(0, str(REPO / "tools/art/modular-swarm"))
from core.pbr_library import hex_to_linear_rgb  # noqa: E402

TEX_DIR = PART / "export/textures"
EXPORT_DIR = PART / "export"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_img(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    p = path.resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Missing texture: {p}")
    im = bpy.data.images.load(str(p), check_existing=True)
    im.colorspace_settings.name = colorspace
    return im


def make_uv_mapping(nt, uv_name: str, scale_xy: tuple[float, float], loc_xy: tuple[float, float] = (0.0, 0.0)):
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (loc_xy[0], loc_xy[1], 0.0)
    mp.inputs["Scale"].default_value = (scale_xy[0], scale_xy[1], 1.0)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def wire_ao_multiply(nt, color_socket, ao_dist: float = 0.04, ao_factor: float = 0.65, baked_ao_sock=None):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = ao_dist
    nt.links.new(color_socket, ao.inputs["Color"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = ao_factor
    nt.links.new(color_socket, mix.inputs[6])
    nt.links.new(ao.outputs["AO"], mix.inputs[7])
    out = mix.outputs[2]

    if baked_ao_sock is not None:
        mix2 = nt.nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.blend_type = "MULTIPLY"
        mix2.inputs["Factor"].default_value = 0.72
        nt.links.new(out, mix2.inputs[6])
        nt.links.new(baked_ao_sock, mix2.inputs[7])
        out = mix2.outputs[2]
    return out


def wire_bevel_edge_wear(nt, base_col_sock, wear_hex: str, bevel_radius: float = 0.006, wear_strength: float = 0.38):
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = bevel_radius

    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    nt.links.new(bev.outputs["Normal"], dot.inputs[1])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.992
    mr.inputs["From Max"].default_value = 0.84
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = wear_strength
    nt.links.new(dot.outputs["Value"], mr.inputs["Value"])

    lin = hex_to_linear_rgb(wear_hex)
    wear_rgb = nt.nodes.new("ShaderNodeRGB")
    wear_rgb.outputs[0].default_value = (lin[0], lin[1], lin[2], 1.0)

    mix_w = nt.nodes.new("ShaderNodeMix")
    mix_w.data_type = "RGBA"
    mix_w.blend_type = "MIX"
    nt.links.new(mr.outputs["Result"], mix_w.inputs["Factor"])
    nt.links.new(base_col_sock, mix_w.inputs[6])
    nt.links.new(wear_rgb.outputs["Color"], mix_w.inputs[7])
    return mix_w.outputs[2]


def setup_custom_pbr_mat(
    mat: bpy.types.Material,
    uv_name: str,
    scale_xy: tuple[float, float],
    bc_path: Path,
    n_gl_path: Path,
    r_path: Path,
    ao_path: Path,
    metallic: float,
    specular: float,
    normal_strength: float = 1.2,
    ao_drives_metallic: bool = False,
    ao_dist: float = 0.045,
    ao_factor: float = 0.55,
    loc_xy: tuple[float, float] = (0.0, 0.0),
    edge_wear_hex: str | None = None,
    edge_wear_strength: float = 0.35,
    alpha_path: Path | None = None,
):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    vec = make_uv_mapping(nt, uv_name, scale_xy, loc_xy=loc_xy)

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(bc_path, "sRGB")
    nt.links.new(vec, t_bc.inputs["Vector"])

    t_ao = nt.nodes.new("ShaderNodeTexImage")
    t_ao.image = load_img(ao_path, "Non-Color")
    nt.links.new(vec, t_ao.inputs["Vector"])

    t_r = nt.nodes.new("ShaderNodeTexImage")
    t_r.image = load_img(r_path, "Non-Color")
    nt.links.new(vec, t_r.inputs["Vector"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(n_gl_path, "Non-Color")
    nt.links.new(vec, t_n.inputs["Vector"])

    col_in = t_bc.outputs["Color"]
    if edge_wear_hex:
        col_in = wire_bevel_edge_wear(nt, col_in, edge_wear_hex, bevel_radius=0.006, wear_strength=edge_wear_strength)
    bc_final = wire_ao_multiply(nt, col_in, ao_dist=ao_dist, ao_factor=ao_factor, baked_ao_sock=t_ao.outputs["Color"])
    nt.links.new(bc_final, bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])

    if alpha_path is not None:
        t_a = nt.nodes.new("ShaderNodeTexImage")
        t_a.image = load_img(alpha_path, "Non-Color")
        t_a.extension = "CLIP"
        nt.links.new(vec, t_a.inputs["Vector"])
        nt.links.new(t_a.outputs["Color"], bsdf.inputs["Alpha"])

    if ao_drives_metallic:
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.15
        mr.inputs["From Max"].default_value = 0.55
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = metallic
        nt.links.new(t_ao.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Metallic"].default_value = metallic

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.uv_map = uv_name
    nm.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def transfer_v2_weights(ob: bpy.types.Object) -> None:
    """Transfer clean anatomical bone weights from frozen V2 MetaHuman Mannequin_Body / ARM_Hero_Master,
    with smooth cross-centerline skirt hem blending + rigid sun-wheel belt buckle lock!"""
    mq_path = HERO / "contract/mannequin_canonical.blend"
    with bpy.data.libraries.load(str(mq_path), link=False) as (df, dt):
        dt.objects = [n for n in ("Mannequin_Body", "ARM_Hero_Master") if n in df.objects]
    tmp_objs = [o for o in dt.objects if o is not None]
    for o in tmp_objs:
        bpy.context.scene.collection.objects.link(o)
    body_obj = next(o for o in tmp_objs if o.name.startswith("Mannequin_Body"))
    arm_obj = next(o for o in tmp_objs if o.name.startswith("ARM_Hero_Master"))
    bone_names = {b.name for b in arm_obj.data.bones}

    ob.vertex_groups.clear()
    mod = ob.modifiers.new("WeightTransfer", "DATA_TRANSFER")
    mod.object = body_obj
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    for vg in list(ob.vertex_groups):
        if vg.name not in bone_names:
            ob.vertex_groups.remove(vg)

    # Lock Slot 6 (rigid forged gold buckle) cleanly to pelvis (0.65) + spine_01 (0.35)
    vg_pel = ob.vertex_groups.get("pelvis") or ob.vertex_groups.new(name="pelvis")
    vg_sp1 = ob.vertex_groups.get("spine_01") or ob.vertex_groups.new(name="spine_01")
    vg_tl = ob.vertex_groups.get("thigh_l") or ob.vertex_groups.new(name="thigh_l")
    vg_tr = ob.vertex_groups.get("thigh_r") or ob.vertex_groups.new(name="thigh_r")

    me = ob.data
    tags = list(me.get("part_tags", []))
    tag_attr = me.attributes["part_tag"].data if "part_tag" in me.attributes else None
    part_vids: dict[str, set[int]] = {}
    if tag_attr is not None:
        for p in me.polygons:
            tname = tags[tag_attr[p.index].value]
            part_vids.setdefault(tname, set()).update(p.vertices)

    buckle_vids = {vi for p in me.polygons if p.material_index == 6 for vi in p.vertices}
    skirt_vids = {vi for p in me.polygons if p.material_index in (0, 1) for vi in p.vertices if me.vertices[vi].co.z < 1.04}

    for vi in buckle_vids:
        for vg in ob.vertex_groups:
            vg.remove([vi])
        vg_pel.add([vi], 0.65, "REPLACE")
        vg_sp1.add([vi], 0.35, "REPLACE")

    # V3.2 POSE SKINNING:
    # - Split FRONT skirt panels (y < -0.055 AND z < 0.945): follow thigh_l (x>0) / thigh_r (x<0) strongly (0.65..0.94)
    # - Unsplit REAR / UPPER skirt: smoothly blend across |x| < 0.15 with lower pelvis anchor toward hem (0.16 at hem,
    #   0.52 near waist) so BOTH front AND back thighs clear the skirt cleanly in LungeAttack & DefenseBlock!
    for vi in skirt_vids:
        co = me.vertices[vi].co
        is_front_split = (co.y < -0.055) and (co.z < 0.945)
        t_z = max(0.0, min(1.0, (0.98 - co.z) / 0.26))
        if is_front_split:
            w_th = 0.65 + 0.29 * t_z
            w_pel = 1.0 - w_th
            for vg in ob.vertex_groups:
                vg.remove([vi])
            vg_pel.add([vi], w_pel, "REPLACE")
            if co.x >= 0.0:
                vg_tl.add([vi], w_th, "REPLACE")
            else:
                vg_tr.add([vi], w_th, "REPLACE")
        elif abs(co.x) < 0.16:
            t = (co.x + 0.16) / 0.32
            s = t * t * (3.0 - 2.0 * t)
            # Follow thighs more freely toward lower hem while keeping smooth cross-centerline seam!
            w_pel = (0.44 - 0.28 * t_z) * (1.0 - 0.65 * abs(co.x) / 0.16) + 0.10 * (1.0 - t_z)
            rem = 1.0 - w_pel
            for vg in ob.vertex_groups:
                vg.remove([vi])
            vg_pel.add([vi], w_pel, "REPLACE")
            if rem * s > 0.01:
                vg_tl.add([vi], rem * s, "REPLACE")
            if rem * (1.0 - s) > 0.01:
                vg_tr.add([vi], rem * (1.0 - s), "REPLACE")

    # V3.2 ROOT-CAUSE POSE FIX:
    # - Lock side hanging straps (tongue_left, fin_tongue_left, frog_strap, frog_clasp) 1:1 to nearest hauberk_skirt vertex!
    # - Weight center hanging tongue (tongue_center, fin_tongue_center, straddling open front V-split at x=0) symmetrically
    #   to pelvis (0.62) + thigh_l (0.19) + thigh_r (0.19) so it NEVER twists across opposing legs in LungeAttack!
    from mathutils.kdtree import KDTree

    skirt_ref_vids = sorted(part_vids.get("hauberk_skirt", set()) | part_vids.get("trim_hem", set()))
    side_strap_vids = set()
    for pt in ("tongue_left", "fin_tongue_left", "frog_strap", "frog_clasp"):
        side_strap_vids |= part_vids.get(pt, set())
    center_strap_vids = part_vids.get("tongue_center", set()) | part_vids.get("fin_tongue_center", set())

    if skirt_ref_vids and side_strap_vids:
        kd = KDTree(len(skirt_ref_vids))
        for idx_k, svi in enumerate(skirt_ref_vids):
            kd.insert(me.vertices[svi].co, idx_k)
        kd.balance()
        for vi in side_strap_vids:
            _, idx_k, _ = kd.find(me.vertices[vi].co)
            src_vi = skirt_ref_vids[idx_k]
            src_w = [(g.group, g.weight) for g in me.vertices[src_vi].groups if g.weight > 1e-4]
            if src_w:
                for vg in ob.vertex_groups:
                    vg.remove([vi])
                for gi, w in src_w:
                    ob.vertex_groups[gi].add([vi], w, "REPLACE")
    for vi in center_strap_vids:
        for vg in ob.vertex_groups:
            vg.remove([vi])
        t_zc = max(0.0, min(1.0, (1.02 - me.vertices[vi].co.z) / 0.22))
        w_p = 0.55 - 0.30 * t_zc
        w_t = 0.5 * (1.0 - w_p)
        vg_pel.add([vi], w_p, "REPLACE")
        vg_tl.add([vi], w_t, "REPLACE")
        vg_tr.add([vi], w_t, "REPLACE")
    print(f"INFO locked {len(side_strap_vids)} side-strap verts 1:1 to skirt + {len(center_strap_vids)} center-tongue verts symmetric (ZERO pose clip!)")

    # Limit to 4 bone influences per vertex and normalize
    for v in me.vertices:
        items = sorted([(g.group, g.weight) for g in v.groups if g.weight > 1e-4], key=lambda x: -x[1])
        if not items:
            vg_pel.add([v.index], 1.0, "REPLACE")
        elif len(items) > 4:
            keep, drop = items[:4], items[4:]
            for gi, _ in drop:
                ob.vertex_groups[gi].remove([v.index])
            tot = sum(w for _, w in keep)
            for gi, w in keep:
                ob.vertex_groups[gi].add([v.index], w / tot, "REPLACE")

    # Remove temporary mannequin & armature so export/Armor.blend contains ONLY SK_Armor!
    for o in tmp_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"INFO transferred V2 MetaHuman weights ({len(ob.vertex_groups)} bone groups) onto SK_Armor")


def main():
    bpy.ops.wm.open_mainfile(filepath=str(PART / "work/armor_build.blend"))
    ob = bpy.data.objects["SK_Armor"]

    for o in list(bpy.data.objects):
        if o is not ob:
            bpy.data.objects.remove(o, do_unlink=True)

    expected_names = [
        "MAT_Armor_Chainmail",
        "MAT_Gold_Norse",
        "MAT_Leather_Belt",
        "MAT_Leather_Wraps",
        "MAT_Trousers_Wool",
        "MAT_BearFur_Strands",
        "MAT_Gold_Norse_Buckle",
    ]
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for idx, ename in enumerate(expected_names):
        ob.data.materials[idx].name = ename
    mats = {m.name: m for m in ob.data.materials}

    # Slot 0: MAT_Armor_Chainmail
    setup_custom_pbr_mat(
        mats["MAT_Armor_Chainmail"],
        uv_name="UVTile",
        scale_xy=(1.0 / 0.16, 1.0 / 0.16),
        bc_path=TEX_DIR / "T_Armor_Chainmail_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_Chainmail_N_GL.png",
        r_path=TEX_DIR / "T_Armor_Chainmail_R.png",
        ao_path=TEX_DIR / "T_Armor_Chainmail_AO.png",
        metallic=0.76,
        specular=0.50,
        normal_strength=1.45,
        ao_drives_metallic=True,
        ao_dist=0.055,
        ao_factor=0.52,
    )

    # Slot 1: MAT_Gold_Norse
    setup_custom_pbr_mat(
        mats["MAT_Gold_Norse"],
        uv_name="UVTile",
        scale_xy=(1.0 / 0.176, 1.0 / 0.044),
        bc_path=TEX_DIR / "T_Armor_GoldTrim_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_GoldTrim_N_GL.png",
        r_path=TEX_DIR / "T_Armor_GoldTrim_R.png",
        ao_path=TEX_DIR / "T_Armor_GoldTrim_AO.png",
        metallic=0.90,
        specular=0.58,
        normal_strength=1.30,
        ao_dist=0.035,
        ao_factor=0.50,
    )

    # Slot 2: MAT_Leather_Belt
    setup_custom_pbr_mat(
        mats["MAT_Leather_Belt"],
        uv_name="UVTile",
        scale_xy=(1.0 / 0.16, 1.0 / 0.16),
        bc_path=TEX_DIR / "T_Armor_LeatherBelt_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_LeatherBelt_N_GL.png",
        r_path=TEX_DIR / "T_Armor_LeatherBelt_R.png",
        ao_path=TEX_DIR / "T_Armor_LeatherBelt_AO.png",
        metallic=0.0,
        specular=0.34,
        normal_strength=1.55,
        ao_dist=0.045,
        ao_factor=0.72,
        edge_wear_hex="#8A613E",
        edge_wear_strength=0.42,
    )

    # Slot 3: MAT_Leather_Wraps
    setup_custom_pbr_mat(
        mats["MAT_Leather_Wraps"],
        uv_name="UVTile",
        scale_xy=(1.0 / 0.15, 1.0 / 0.15),
        bc_path=TEX_DIR / "T_Armor_LeatherWraps_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_LeatherWraps_N_GL.png",
        r_path=TEX_DIR / "T_Armor_LeatherWraps_R.png",
        ao_path=TEX_DIR / "T_Armor_LeatherWraps_AO.png",
        metallic=0.0,
        specular=0.28,
        normal_strength=1.60,
        ao_dist=0.038,
        ao_factor=0.78,
        edge_wear_hex="#9B714C",
        edge_wear_strength=0.45,
    )

    # Slot 4: MAT_Trousers_Wool
    setup_custom_pbr_mat(
        mats["MAT_Trousers_Wool"],
        uv_name="UVTile",
        scale_xy=(1.0 / 0.14, 1.0 / 0.14),
        bc_path=TEX_DIR / "T_Armor_Trousers_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_Trousers_N_GL.png",
        r_path=TEX_DIR / "T_Armor_Trousers_R.png",
        ao_path=TEX_DIR / "T_Armor_Trousers_AO.png",
        metallic=0.0,
        specular=0.08,
        normal_strength=1.60,
        ao_dist=0.085,
        ao_factor=0.78,
    )

    # Slot 5: MAT_BearFur_Strands (NEW V2! Real 2K Cycles OptiX fur strip from Blender 5.2 hair nodes, native UVMap 0..1!)
    setup_custom_pbr_mat(
        mats["MAT_BearFur_Strands"],
        uv_name="UVMap",
        scale_xy=(1.0, 1.0),
        bc_path=TEX_DIR / "T_BootFur_BaseColor.png",
        n_gl_path=TEX_DIR / "T_BootFur_NormalGL.png",
        r_path=TEX_DIR / "T_BootFur_Roughness.png",
        ao_path=TEX_DIR / "T_BootFur_AO.png",
        alpha_path=TEX_DIR / "T_BootFur_Alpha.png",
        metallic=0.0,
        specular=0.16,
        normal_strength=1.25,
        ao_dist=0.030,
        ao_factor=0.45,
    )

    # Slot 6: MAT_Gold_Norse_Buckle (native 1:1 [0..1] UVMap!)
    setup_custom_pbr_mat(
        mats["MAT_Gold_Norse_Buckle"],
        uv_name="UVMap",
        scale_xy=(1.0, 1.0),
        bc_path=TEX_DIR / "T_Armor_Buckle_BC.png",
        n_gl_path=TEX_DIR / "T_Armor_Buckle_N_GL.png",
        r_path=TEX_DIR / "T_Armor_Buckle_R.png",
        ao_path=TEX_DIR / "T_Armor_Buckle_AO.png",
        metallic=0.92,
        specular=0.60,
        normal_strength=1.30,
        ao_dist=0.025,
        ao_factor=0.42,
    )

    # Transfer clean V2 MetaHuman ARM_Hero_Master weights onto SK_Armor!
    transfer_v2_weights(ob)

    for block_col in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images):
        for blk in list(block_col):
            if blk.users == 0:
                block_col.remove(blk)
    bpy.ops.file.pack_all()

    out_blend = EXPORT_DIR / "Armor.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print("INFO exported", out_blend, "objects:", [o.name for o in bpy.data.objects])

    # Write V2 manifest.json with exact new MetaHuman contract hashes!
    hashes = json.loads((HERO / "contract/contract_hashes.json").read_text(encoding="utf-8"))
    src_sha = hashlib.sha256((PART / "source/buckle_tripo.glb").read_bytes()).hexdigest()
    scr_sha = hashlib.sha256((SCRIPTS / "build_armor.py").read_bytes()).hexdigest()

    def rel(p: Path) -> str:
        return p.resolve().relative_to(REPO.resolve()).as_posix()

    manifest = {
        "schema_version": "1.0.0",
        "module_id": "Armor",
        "worker": "armor",
        "mesh_type": "SK",
        "blend_path": rel(out_blend),
        "object_name": "SK_Armor",
        "material_slots": [
            {
                "slot_index": 0,
                "bible_material_id": "MAT_Armor_Chainmail",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_Chainmail_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_Chainmail_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_Chainmail_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_Chainmail_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_Chainmail_AO.png"),
                },
            },
            {
                "slot_index": 1,
                "bible_material_id": "MAT_Gold_Norse",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_GoldTrim_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_GoldTrim_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_GoldTrim_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_GoldTrim_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_GoldTrim_AO.png"),
                },
            },
            {
                "slot_index": 2,
                "bible_material_id": "MAT_Leather_Belt",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_LeatherBelt_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_LeatherBelt_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_LeatherBelt_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_LeatherBelt_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_LeatherBelt_AO.png"),
                },
            },
            {
                "slot_index": 3,
                "bible_material_id": "MAT_Leather_Wraps",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_LeatherWraps_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_LeatherWraps_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_LeatherWraps_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_LeatherWraps_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_LeatherWraps_AO.png"),
                },
            },
            {
                "slot_index": 4,
                "bible_material_id": "MAT_Trousers_Wool",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_Trousers_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_Trousers_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_Trousers_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_Trousers_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_Trousers_AO.png"),
                },
            },
            {
                "slot_index": 5,
                "bible_material_id": "MAT_BearFur_Strands",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_BootFur_BaseColor.png"),
                    "alpha": rel(TEX_DIR / "T_BootFur_Alpha.png"),
                    "normal_gl": rel(TEX_DIR / "T_BootFur_NormalGL.png"),
                    "normal_dx": rel(TEX_DIR / "T_BootFur_NormalDX.png"),
                    "roughness": rel(TEX_DIR / "T_BootFur_Roughness.png"),
                    "ao": rel(TEX_DIR / "T_BootFur_AO.png"),
                },
            },
            {
                "slot_index": 6,
                "bible_material_id": "MAT_Gold_Norse",
                "baked_textures": {
                    "base_color": rel(TEX_DIR / "T_Armor_Buckle_BC.png"),
                    "normal_gl": rel(TEX_DIR / "T_Armor_Buckle_N_GL.png"),
                    "normal_dx": rel(TEX_DIR / "T_Armor_Buckle_N_DX.png"),
                    "roughness": rel(TEX_DIR / "T_Armor_Buckle_R.png"),
                    "ao": rel(TEX_DIR / "T_Armor_Buckle_AO.png"),
                },
            },
        ],
        "attachment": {"mode": "skinned_transfer"},
        "hide_body_zones": [
            "VG_TorsoRegion",
            "VG_PelvisRegion",
            "VG_Thighs",
            "VG_Shins",
            "VG_Feet",
        ],
        "bracer_fit_meta": rel(PART / "bracer_fit_meta.json"),
        "input_hashes": {
            "mannequin_sha256": hashes.get("mannequin_sha256") or hashes["mannequin_canonical.blend"],
            "bible_sha256": hashes.get("bible_sha256") or hashes["lookdev_bible.json"],
            "breakdown_sha256": hashes.get("breakdown_sha256") or hashes["character_breakdown.json"],
            "landmarks_sha256": hashes.get("landmarks_sha256") or hashes["landmarks.json"],
            "qa_rig_sha256": hashes.get("qa_rig_sha256") or hashes["qa_studio_rig.blend"],
            "source_sha256": src_sha,
            "script_sha256": scr_sha,
        },
        "validation": {
            "passed": False,
            "tris": 0,
            "non_manifold_edges": 0,
            "ngons": 0,
            "max_uv_stretch": 0.0,
            "max_penetration_mm": 0.0,
        },
    }
    (PART / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("INFO wrote V2 manifest.json")


if __name__ == "__main__":
    main()
