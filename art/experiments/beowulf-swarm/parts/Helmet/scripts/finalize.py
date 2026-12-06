"""Helmet stage C: live Cycles material (baked maps + real CC0 iron_worn/gold_ornate), export Helmet.blend with ONLY SK_Helmet,
write manifest.json.
"""
import bpy, sys, os, json, hashlib

REPO = r"c:\Users\ren\WebstormProjects\unmached\unmached"
sys.path.insert(0, REPO + r"\tools\art\modular-swarm")
from core.pbr_library import resolve_cc0_pbr, hex_to_linear_rgb

HD_REL = "art/experiments/beowulf-swarm"
HD = REPO + "\\" + HD_REL.replace("/", "\\")
PART_REL = HD_REL + "/parts/Helmet"
WORK = HD + r"\parts\Helmet\work"
EXPORT = HD + r"\parts\Helmet\export"
TEX = EXPORT + r"\textures"
bible = json.load(open(HD + r"\contract\lookdev_bible.json", encoding="utf-8"))
hashes = json.load(open(HD + r"\contract\contract_hashes.json", encoding="utf-8"))

bpy.ops.wm.open_mainfile(filepath=WORK + r"\helmet_bake_src.blend")
lp = bpy.data.objects["SK_Helmet"]
for o in list(bpy.data.objects):
    if o is not lp: bpy.data.objects.remove(o, do_unlink=True)
for o in [lp]:
    for flag in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
        setattr(o, flag, True)

def img(path, noncolor):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    return im

T = {k: os.path.join(TEX, f"T_Helmet_{k}.png") for k in ("BaseColor", "NormalGL", "NormalDX", "AO", "Roughness", "GoldMask")}

def build_material(name):
    spec_iron = bible["materials"]["MAT_Helmet_Iron"]; spec_gold = bible["materials"]["MAT_Gold_Norse"]
    iron = resolve_cc0_pbr(spec_iron["cc0_pbr_id"]); gold = resolve_cc0_pbr(spec_gold["cc0_pbr_id"])
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        if n.type != "OUTPUT_MATERIAL": N.remove(n)
    out = [n for n in N if n.type == "OUTPUT_MATERIAL"][0]; out.location = (1600, 0)
    bsdf = N.new("ShaderNodeBsdfPrincipled"); bsdf.location = (1300, 0)
    L.new(bsdf.outputs[0], out.inputs[0])
    uv0 = N.new("ShaderNodeUVMap"); uv0.uv_map = "UVMap"; uv0.location = (-1400, 300)
    uvt = N.new("ShaderNodeUVMap"); uvt.uv_map = "UVTile"; uvt.location = (-1400, -500)

    def tex(path, noncolor, x, y, vec):
        t = N.new("ShaderNodeTexImage"); t.image = img(str(path), noncolor); t.location = (x, y)
        L.new(vec, t.inputs[0]); return t

    def tile_vec(scale_m, y):
        mp = N.new("ShaderNodeMapping"); mp.location = (-1150, y)
        s = 1.0 / scale_m; mp.inputs["Scale"].default_value = (s, s, s)
        L.new(uvt.outputs[0], mp.inputs[0]); return mp.outputs[0]

    bc = tex(T["BaseColor"], False, -900, 500, uv0.outputs[0])
    nm = tex(T["NormalGL"], True, -900, 200, uv0.outputs[0])
    ao = tex(T["AO"], True, -900, -100, uv0.outputs[0])
    rg = tex(T["Roughness"], True, -900, 0, uv0.outputs[0])
    gm = tex(T["GoldMask"], True, -900, -250, uv0.outputs[0])
    vi = tile_vec(spec_iron["tile_scale_m"], -500); vg = tile_vec(spec_gold["tile_scale_m"], -800)
    ic = tex(iron["color"], False, -900, -450, vi); ir = tex(iron["roughness"], True, -900, -600, vi)
    gc = tex(gold["color"], False, -900, -800, vg); gr = tex(gold["roughness"], True, -900, -950, vg)

    # gold mask (soft)
    mask = N.new("ShaderNodeMapRange"); mask.location = (-600, -250)
    mask.inputs["From Min"].default_value = 0.15; mask.inputs["From Max"].default_value = 0.85
    L.new(gm.outputs[0], mask.inputs["Value"])

    # palette tints (bible): dark forged iron #5E6266 vs antique gold #C99A35
    tint = N.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.location = (-300, -350)
    tint.inputs[6].default_value = (*hex_to_linear_rgb(spec_iron["base_tint_hex"]), 1)
    tint.inputs[7].default_value = (*hex_to_linear_rgb(spec_gold["base_tint_hex"]), 1)
    L.new(mask.outputs[0], tint.inputs[0])
    # CC0 micro detail (luminance only), per metal
    dmix = N.new("ShaderNodeMix"); dmix.data_type = "RGBA"; dmix.location = (-300, -600)
    L.new(mask.outputs[0], dmix.inputs[0]); L.new(ic.outputs[0], dmix.inputs[6]); L.new(gc.outputs[0], dmix.inputs[7])
    dbw = N.new("ShaderNodeRGBToBW"); dbw.location = (-100, -600); L.new(dmix.outputs[2], dbw.inputs[0])

    # base = baked albedo, nudged 25% toward bible tint, CC0 overlay 30%, AO multiply 40%
    c1 = N.new("ShaderNodeMix"); c1.data_type = "RGBA"; c1.blend_type = "MIX"; c1.location = (0, 300)
    tf = N.new("ShaderNodeMapRange"); tf.location = (-150, 450)
    tf.inputs["To Min"].default_value = 0.42; tf.inputs["To Max"].default_value = 0.18  # iron darker, gold keeps sculpt hue
    L.new(mask.outputs[0], tf.inputs["Value"]); L.new(tf.outputs[0], c1.inputs[0])
    L.new(bc.outputs[0], c1.inputs[6]); L.new(tint.outputs[2], c1.inputs[7])
    c2 = N.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.blend_type = "OVERLAY"; c2.location = (250, 300)
    c2.inputs[0].default_value = 0.30; L.new(c1.outputs[2], c2.inputs[6]); L.new(dbw.outputs[0], c2.inputs[7])
    c3 = N.new("ShaderNodeMix"); c3.data_type = "RGBA"; c3.blend_type = "MULTIPLY"; c3.location = (500, 300)
    c3.inputs[0].default_value = 0.40; L.new(c2.outputs[2], c3.inputs[6]); L.new(ao.outputs[0], c3.inputs[7])
    L.new(c3.outputs[2], bsdf.inputs["Base Color"])

    # metallic per metal
    met = N.new("ShaderNodeMapRange"); met.location = (500, 0)
    met.inputs["To Min"].default_value = spec_iron["metallic"]; met.inputs["To Max"].default_value = spec_gold["metallic"]
    L.new(mask.outputs[0], met.inputs["Value"]); L.new(met.outputs[0], bsdf.inputs["Metallic"])

    # roughness: baked sculpt roughness remapped into each metal's bible range, modulated by CC0 roughness
    r_i = N.new("ShaderNodeMapRange"); r_i.location = (-300, 0)
    r_i.inputs["To Min"].default_value, r_i.inputs["To Max"].default_value = spec_iron["roughness_range"]
    r_g = N.new("ShaderNodeMapRange"); r_g.location = (-300, -150)
    r_g.inputs["To Min"].default_value, r_g.inputs["To Max"].default_value = spec_gold["roughness_range"]
    L.new(rg.outputs[0], r_i.inputs["Value"]); L.new(rg.outputs[0], r_g.inputs["Value"])
    rmix = N.new("ShaderNodeMix"); rmix.location = (0, 0); L.new(mask.outputs[0], rmix.inputs[0])
    L.new(r_i.outputs[0], rmix.inputs[2]); L.new(r_g.outputs[0], rmix.inputs[3])
    crough = N.new("ShaderNodeMix"); crough.location = (0, -150); L.new(mask.outputs[0], crough.inputs[0])
    L.new(ir.outputs[0], crough.inputs[2]); L.new(gr.outputs[0], crough.inputs[3])
    rmul = N.new("ShaderNodeMath"); rmul.operation = "MULTIPLY_ADD"; rmul.location = (250, -50)
    # rough * (0.8 + 0.4*cc0)  -> implemented as: cc0*0.4 + 0.8 then * rough
    madd = N.new("ShaderNodeMath"); madd.operation = "MULTIPLY_ADD"; madd.location = (250, -200)
    madd.inputs[1].default_value = 0.4; madd.inputs[2].default_value = 0.8; L.new(crough.outputs[0], madd.inputs[0])
    rmul.operation = "MULTIPLY"; L.new(rmix.outputs[0], rmul.inputs[0]); L.new(madd.outputs[0], rmul.inputs[1])
    L.new(rmul.outputs[0], bsdf.inputs["Roughness"])

    nmap = N.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.location = (500, -350)
    nmap.inputs["Strength"].default_value = 1.0
    L.new(nm.outputs[0], nmap.inputs["Color"]); L.new(nmap.outputs[0], bsdf.inputs["Normal"])
    try:
        bsdf.inputs["Specular IOR Level"].default_value = spec_iron["specular"]
    except KeyError:
        pass
    m["bible_material_id"] = name
    return m, iron, gold

mat_iron, iron, gold = build_material("MAT_Helmet_Iron")
mat_gold, _, _ = build_material("MAT_Gold_Norse")
lp.data.materials.clear(); lp.data.materials.append(mat_iron); lp.data.materials.append(mat_gold)

# slot split: faces whose UV-sampled gold mask is mostly gold -> MAT_Gold_Norse (enables skin overrides of iron only)
import numpy as np
gimg = bpy.data.images.load(T["GoldMask"], check_existing=True)
W, H = gimg.size
gpx = np.empty(W * H * 4, np.float32); gimg.pixels.foreach_get(gpx); gpx = gpx.reshape(H, W, 4)[..., 0]
uvl = lp.data.uv_layers["UVMap"].data
n_gold = 0
for p in lp.data.polygons:
    vals = []
    for li in p.loop_indices:
        u, v = uvl[li].uv
        vals.append(gpx[min(H - 1, max(0, int(v * H))), min(W - 1, max(0, int(u * W)))])
    cu = sum(uvl[li].uv[0] for li in p.loop_indices) / p.loop_total
    cv = sum(uvl[li].uv[1] for li in p.loop_indices) / p.loop_total
    vals.append(gpx[min(H - 1, max(0, int(cv * H))), min(W - 1, max(0, int(cu * W)))])
    p.material_index = 1 if (sum(vals) / len(vals)) > 0.6 else 0
    n_gold += p.material_index
print("gold slot faces", n_gold, "of", len(lp.data.polygons))

bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
os.makedirs(EXPORT, exist_ok=True)
blend_out = EXPORT + r"\Helmet.blend"
bpy.ops.wm.save_as_mainfile(filepath=blend_out, relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_mainfile()
print("objects in export:", [o.name for o in bpy.data.objects])

def sha(p):
    h = hashlib.sha256(); h.update(open(p, "rb").read()); return h.hexdigest()

tex_rel = lambda k: f"{PART_REL}/export/textures/T_Helmet_{k}.png"
baked = {"base_color": tex_rel("BaseColor"), "normal_gl": tex_rel("NormalGL"), "normal_dx": tex_rel("NormalDX"),
         "ao": tex_rel("AO"), "roughness": tex_rel("Roughness"), "gold_mask": tex_rel("GoldMask")}
mpath = HD + r"\parts\Helmet\manifest.json"
old = json.load(open(mpath, encoding="utf-8")) if os.path.isfile(mpath) else {}
manifest = {
    "schema_version": "1.0.0",
    "module_id": "Helmet",
    "worker": "helmet",
    "mesh_type": "SK",
    "blend_path": f"{PART_REL}/export/Helmet.blend",
    "object_name": "SK_Helmet",
    "material_slots": [
        {"slot_index": 0, "bible_material_id": "MAT_Helmet_Iron", "cc0_pbr": str(iron["folder"].name), "baked_textures": baked},
        {"slot_index": 1, "bible_material_id": "MAT_Gold_Norse", "cc0_pbr": str(gold["folder"].name), "baked_textures": baked},
    ],
    "attachment": {"mode": "rigid_bone", "bone_name": "head", "local_offset_m": [0.0, 0.0, 0.0]},
    "hide_body_zones": [],
    "input_hashes": {
        "mannequin_sha256": hashes["mannequin_sha256"],
        "bible_sha256": hashes["bible_sha256"],
        "breakdown_sha256": hashes["breakdown_sha256"],
        "landmarks_sha256": hashes["landmarks_sha256"],
        "source_sha256": sha(HD + r"\parts\Helmet\source\helmet_tripo.glb"),
        "script_sha256": sha(HD + r"\parts\Helmet\scripts\build_lp.py"),
    },
    "source": {
        "strategy": "tripo_isolated_part",
        "tripo_glb": f"{PART_REL}/source/helmet_tripo.glb",
        "hp_faces": 4972202,
        "fit_world": {"scale_xyz": [0.31, 0.34, 0.27], "translate_xyz": [0.0, -0.0665, 1.6892]},
        "retopo": "voxel remesh 1.5mm (watertight) -> collapse decimate -> clearance push vs Head_Layer_1_HairHelm",
        "bake": "Cycles OptiX 4K selected-to-active, cage 3mm / ray 9mm, GpuBakeSlot(helmet, 2)",
    },
    "validation": old.get("validation", {"passed": False, "tris": 0, "non_manifold_edges": 0, "ngons": 0,
                                           "max_uv_stretch": 0.0, "max_penetration_mm": 0.0}),
}
json.dump(manifest, open(mpath, "w", encoding="utf-8"), indent=2)
print("manifest written", mpath)
