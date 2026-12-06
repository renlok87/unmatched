"""Helmet V2 AAA Refit: refit 4K Tripo-baked SK_Helmet (7,500 tris) onto frozen UE 5.9 MetaHuman head.
Preserves UVMap & 4K baked textures 1:1, updates UVTile to real meters, polishes iron vs gold shader
contrast (fixes V1 P1 chrome iron), binds 100% to 'head', writes export/Helmet.blend & manifest.json.
"""
import bpy, bmesh, sys, os, json, math, hashlib
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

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
landmarks = json.load(open(HD + r"\contract\landmarks.json", encoding="utf-8"))

# V1 fit stored in work/helmet_bake_src.blend
V1_S = np.array([0.31, 0.34, 0.27], dtype=np.float64)
V1_T = np.array([0.0, -0.0665, 1.6892], dtype=np.float64)

# V2 MetaHuman fit (from fit_v2_search.py):
# - Brow arch lower rim at z = 1.8030 (eye_mid.z + 0.0189, cleanly above overhanging brow ridge)
# - Nasal guard ~7.0 mm clear in front of nose_tip, ends at z = 1.7457 (at nose_tip.z = 1.7452)
# - Cheekplates >= 9.0 mm clear of square MetaHuman jaw/cheeks
# - 0.0 mm penetration into Head_Layer_1_HairHelm (+4.8 mm min clearance) & rests cleanly on Head_Layer_2_HelmetInner
V2_S = np.array([0.335, 0.355, 0.270], dtype=np.float64)
V2_T = np.array([0.0, -0.0420, 1.6801], dtype=np.float64)

bpy.ops.wm.open_mainfile(filepath=WORK + r"\helmet_bake_src.blend")
lp = bpy.data.objects["SK_Helmet"]
for o in list(bpy.data.objects):
    if o is not lp:
        bpy.data.objects.remove(o, do_unlink=True)

for flag in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
    setattr(lp, flag, True)

# Apply exact V1 -> V2 refit directly in mesh space
me = lp.data
n = len(me.vertices)
co = np.empty(n * 3, dtype=np.float64)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
co_raw = (co - V1_T) / V1_S
co_v2 = co_raw * V2_S + V2_T
me.vertices.foreach_set("co", co_v2.astype(np.float32).ravel())
lp.location = (0.0, 0.0, 0.0)
lp.rotation_euler = (0.0, 0.0, 0.0)
lp.scale = (1.0, 1.0, 1.0)
me.update()

# Audit clearances against frozen V2 MetaHuman mannequin & clearance shells
with bpy.data.libraries.load(HD + r"\contract\mannequin_canonical.blend", link=False) as (df, dt):
    dt.objects = ["Head_Layer_1_HairHelm", "Head_Layer_2_HelmetInner", "Mannequin_Body"]
objs_ref = {o.name: o for o in dt.objects if o is not None}

def make_bvh(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.transform(obj.matrix_world); bm.normal_update()
    return BVHTree.FromBMesh(bm), bm

bvh1, bm1 = make_bvh(objs_ref["Head_Layer_1_HairHelm"])
bvh2, bm2 = make_bvh(objs_ref["Head_Layer_2_HelmetInner"])
bvhB, bmB = make_bvh(objs_ref["Mannequin_Body"])

# Optional gentle push ONLY if any vertex violates Head_Layer_1_HairHelm (expected 0 verts)
pushed = 0
for v in me.vertices:
    loc, nrm, _, d = bvh1.find_nearest(v.co)
    if loc is not None and d <= 0.06:
        s = (v.co - loc).dot(nrm)
        if s < 0.0010:
            v.co = v.co + nrm * (0.0010 - s)
            pushed += 1
if pushed:
    me.update()
print(f"[V2 FIT] Safety push verts: {pushed}")

# Detailed spatial clearance report
d1 = []; d2 = []
for v in me.vertices:
    loc, nrm, _, d = bvh1.find_nearest(v.co)
    if loc is not None and d <= 0.06:
        d1.append((v.co - loc).dot(nrm) * 1000.0)
    loc2, nrm2, _, dist2 = bvh2.find_nearest(v.co)
    if loc2 is not None and dist2 <= 0.06:
        d2.append((v.co - loc2).dot(nrm2) * 1000.0)

co_final = np.array([v.co for v in me.vertices], dtype=np.float64)
brow_arch = (np.abs(co_raw[:, 0]) > 0.08) & (np.abs(co_raw[:, 0]) < 0.20) & (co_raw[:, 1] < -0.20) & (co_raw[:, 2] > 0.42) & (co_raw[:, 2] < 0.49)
nasal_tip = (np.abs(co_raw[:, 0]) < 0.03) & (co_raw[:, 1] < -0.33) & (co_raw[:, 2] < 0.34)
cheek_low = (np.abs(co_raw[:, 0]) > 0.22) & (co_raw[:, 2] < 0.35)

eye_z = float(landmarks["eye_mid"][2])
nose_y = float(landmarks["nose_tip"][1])
nose_z = float(landmarks["nose_tip"][2])
arch_z = float(co_final[brow_arch, 2].min())
nas_inner_y = float(co_final[nasal_tip, 1].max())
nas_min_z = float(co_final[nasal_tip, 2].min())
nas_clr_mm = (nose_y - nas_inner_y) * 1000.0

chk_d = []
for p in co_final[cheek_low]:
    v = Vector(p)
    loc, nrm, _, d = bvhB.find_nearest(v)
    if loc is not None:
        chk_d.append((v - loc).dot(nrm) * 1000.0)

print(f"[V2 AUDIT] Head_Layer_1_HairHelm min_clr = {min(d1):.2f} mm (pen verts <0: {sum(1 for x in d1 if x < 0)})")
print(f"[V2 AUDIT] Head_Layer_2_HelmetInner min_clr = {min(d2):.2f} mm | p5 = {np.percentile(d2, 5):.2f} mm")
print(f"[V2 AUDIT] Brow arch rim Z = {arch_z:.4f} (eye_mid.z + {(arch_z - eye_z)*1000:.2f} mm; target +15..+22 mm)")
print(f"[V2 AUDIT] Nasal clearance vs nose_tip = {nas_clr_mm:.2f} mm (target >= 5.0 mm) | nasal bottom Z = {nas_min_z:.4f} (nose_tip Z = {nose_z:.4f})")
print(f"[V2 AUDIT] Cheekplate min clearance vs Mannequin_Body = {min(chk_d):.2f} mm (p20={np.percentile(chk_d, 20):.2f} mm; target >= 8.0 mm)")
print(f"[V2 AUDIT] Bounds min={co_final.min(0).round(4)} max={co_final.max(0).round(4)}")

for bm in (bm1, bm2, bmB): bm.free()
for o in objs_ref.values(): bpy.data.objects.remove(o, do_unlink=True)

# Recalculate outward normals & smooth shading
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
for p in me.polygons:
    p.use_smooth = True

# Recompute UVTile in exact real meters (preserving UVMap 1:1!)
uv0 = me.uv_layers["UVMap"]
a3 = sum(p.area for p in me.polygons)
uvs = np.empty(len(me.loops) * 2, np.float32)
uv0.data.foreach_get("uv", uvs)
uvs = uvs.reshape(-1, 2)
auv = 0.0
for p in me.polygons:
    pts = uvs[list(p.loop_indices)]
    auv += 0.5 * abs(np.dot(pts[:, 0], np.roll(pts[:, 1], -1)) - np.dot(pts[:, 1], np.roll(pts[:, 0], -1)))
k = math.sqrt(a3 / max(1e-9, auv))
uvt = me.uv_layers.get("UVTile") or me.uv_layers.new(name="UVTile")
uvt.data.foreach_set("uv", (uvs * k).ravel())
me.uv_layers.active = uv0
uv0.active_render = True
print(f"[V2 UV] area3d={a3:.4f} m2 uv_fill={auv:.4f} UVTile_k={k:.4f}")

# 100% rigid weight to 'head'
lp.vertex_groups.clear()
vg = lp.vertex_groups.new(name="head")
vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")

# --- Build polished live Cycles materials (MAT_Helmet_Iron + MAT_Gold_Norse) ---
def load_img(path, noncolor):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    return im

T = {k: os.path.join(TEX, f"T_Helmet_{k}.png") for k in ("BaseColor", "NormalGL", "NormalDX", "AO", "Roughness", "GoldMask")}

def build_material(name):
    spec_iron = bible["materials"]["MAT_Helmet_Iron"]
    spec_gold = bible["materials"]["MAT_Gold_Norse"]
    iron = resolve_cc0_pbr(spec_iron["cc0_pbr_id"])
    gold = resolve_cc0_pbr(spec_gold["cc0_pbr_id"])

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    for n_old in list(N):
        if n_old.type != "OUTPUT_MATERIAL":
            N.remove(n_old)
    out = [n_x for n_x in N if n_x.type == "OUTPUT_MATERIAL"][0]; out.location = (1600, 0)
    bsdf = N.new("ShaderNodeBsdfPrincipled"); bsdf.location = (1300, 0)
    L.new(bsdf.outputs[0], out.inputs[0])

    uv_main = N.new("ShaderNodeUVMap"); uv_main.uv_map = "UVMap"; uv_main.location = (-1400, 300)
    uv_tile = N.new("ShaderNodeUVMap"); uv_tile.uv_map = "UVTile"; uv_tile.location = (-1400, -500)

    def tex(path, noncolor, x, y, vec):
        t = N.new("ShaderNodeTexImage"); t.image = load_img(str(path), noncolor); t.location = (x, y)
        L.new(vec, t.inputs[0]); return t

    def tile_vec(scale_m, y):
        mp = N.new("ShaderNodeMapping"); mp.location = (-1150, y)
        s = 1.0 / scale_m; mp.inputs["Scale"].default_value = (s, s, s)
        L.new(uv_tile.outputs[0], mp.inputs[0]); return mp.outputs[0]

    bc = tex(T["BaseColor"], False, -900, 500, uv_main.outputs[0])
    nm = tex(T["NormalGL"], True, -900, 200, uv_main.outputs[0])
    ao = tex(T["AO"], True, -900, -100, uv_main.outputs[0])
    rg = tex(T["Roughness"], True, -900, 0, uv_main.outputs[0])
    gm = tex(T["GoldMask"], True, -900, -250, uv_main.outputs[0])
    vi = tile_vec(spec_iron["tile_scale_m"], -500)
    vg_t = tile_vec(spec_gold["tile_scale_m"], -800)
    ic = tex(iron["color"], False, -900, -450, vi); ir = tex(iron["roughness"], True, -900, -600, vi)
    gc = tex(gold["color"], False, -900, -800, vg_t); gr = tex(gold["roughness"], True, -900, -950, vg_t)

    # Soft gold mask
    mask = N.new("ShaderNodeMapRange"); mask.location = (-600, -250)
    mask.inputs["From Min"].default_value = 0.15; mask.inputs["From Max"].default_value = 0.85
    L.new(gm.outputs[0], mask.inputs["Value"])

    # Bible palette tints: dark forged iron #5E6266 vs antique gold #C99A35
    tint = N.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.location = (-300, -350)
    tint.inputs[6].default_value = (*hex_to_linear_rgb(spec_iron["base_tint_hex"]), 1)
    tint.inputs[7].default_value = (*hex_to_linear_rgb(spec_gold["base_tint_hex"]), 1)
    L.new(mask.outputs[0], tint.inputs[0])

    # CC0 micro-detail luminance (tamed to 0.16 overlay so iron stays dark forged, not polished chrome!)
    dmix = N.new("ShaderNodeMix"); dmix.data_type = "RGBA"; dmix.location = (-300, -600)
    L.new(mask.outputs[0], dmix.inputs[0]); L.new(ic.outputs[0], dmix.inputs[6]); L.new(gc.outputs[0], dmix.inputs[7])
    dbw = N.new("ShaderNodeRGBToBW"); dbw.location = (-100, -600); L.new(dmix.outputs[2], dbw.inputs[0])

    c1 = N.new("ShaderNodeMix"); c1.data_type = "RGBA"; c1.blend_type = "MIX"; c1.location = (0, 300)
    tf = N.new("ShaderNodeMapRange"); tf.location = (-150, 450)
    tf.inputs["To Min"].default_value = 0.45; tf.inputs["To Max"].default_value = 0.16
    L.new(mask.outputs[0], tf.inputs["Value"]); L.new(tf.outputs[0], c1.inputs[0])
    L.new(bc.outputs[0], c1.inputs[6]); L.new(tint.outputs[2], c1.inputs[7])

    c2 = N.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.blend_type = "OVERLAY"; c2.location = (250, 300)
    c2.inputs[0].default_value = 0.16
    L.new(c1.outputs[2], c2.inputs[6]); L.new(dbw.outputs[0], c2.inputs[7])

    c3 = N.new("ShaderNodeMix"); c3.data_type = "RGBA"; c3.blend_type = "MULTIPLY"; c3.location = (500, 300)
    c3.inputs[0].default_value = 0.50
    L.new(c2.outputs[2], c3.inputs[6]); L.new(ao.outputs[0], c3.inputs[7])
    L.new(c3.outputs[2], bsdf.inputs["Base Color"])

    # Metallic per metal (bible exact)
    met = N.new("ShaderNodeMapRange"); met.location = (500, 0)
    met.inputs["To Min"].default_value = spec_iron["metallic"]; met.inputs["To Max"].default_value = spec_gold["metallic"]
    L.new(mask.outputs[0], met.inputs["Value"]); L.new(met.outputs[0], bsdf.inputs["Metallic"])

    # Roughness: dark pitted forged iron in [0.42, 0.56] (within bible [0.30, 0.56]), gold in bible [0.22, 0.44]
    r_i = N.new("ShaderNodeMapRange"); r_i.location = (-300, 0)
    r_i.inputs["To Min"].default_value = 0.42
    r_i.inputs["To Max"].default_value = spec_iron["roughness_range"][1]
    r_g = N.new("ShaderNodeMapRange"); r_g.location = (-300, -150)
    r_g.inputs["To Min"].default_value, r_g.inputs["To Max"].default_value = spec_gold["roughness_range"]
    L.new(rg.outputs[0], r_i.inputs["Value"]); L.new(rg.outputs[0], r_g.inputs["Value"])

    rmix = N.new("ShaderNodeMix"); rmix.location = (0, 0); L.new(mask.outputs[0], rmix.inputs[0])
    L.new(r_i.outputs[0], rmix.inputs[2]); L.new(r_g.outputs[0], rmix.inputs[3])
    crough = N.new("ShaderNodeMix"); crough.location = (0, -150); L.new(mask.outputs[0], crough.inputs[0])
    L.new(ir.outputs[0], crough.inputs[2]); L.new(gr.outputs[0], crough.inputs[3])

    madd = N.new("ShaderNodeMath"); madd.operation = "MULTIPLY_ADD"; madd.location = (250, -200)
    madd.inputs[1].default_value = 0.28; madd.inputs[2].default_value = 0.86; L.new(crough.outputs[0], madd.inputs[0])
    rmul = N.new("ShaderNodeMath"); rmul.operation = "MULTIPLY"; rmul.location = (450, -50)
    rmul.use_clamp = True
    L.new(rmix.outputs[0], rmul.inputs[0]); L.new(madd.outputs[0], rmul.inputs[1])
    L.new(rmul.outputs[0], bsdf.inputs["Roughness"])

    nmap = N.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.location = (500, -350)
    nmap.inputs["Strength"].default_value = 0.92
    L.new(nm.outputs[0], nmap.inputs["Color"]); L.new(nmap.outputs[0], bsdf.inputs["Normal"])
    try:
        bsdf.inputs["Specular IOR Level"].default_value = spec_iron["specular"]
    except KeyError:
        pass
    m["bible_material_id"] = name
    return m, iron, gold

mat_iron, iron, gold = build_material("MAT_Helmet_Iron")
mat_gold, _, _ = build_material("MAT_Gold_Norse")
me.materials.clear(); me.materials.append(mat_iron); me.materials.append(mat_gold)

# Assign material slots via 4K GoldMask so skin overrides (e.g. GrendelBane MAT_Helmet_Iron -> BlackenedIron) affect iron only
gimg = bpy.data.images.load(T["GoldMask"], check_existing=True)
W, H = gimg.size
gpx = np.empty(W * H * 4, np.float32); gimg.pixels.foreach_get(gpx); gpx = gpx.reshape(H, W, 4)[..., 0]
uvl = me.uv_layers["UVMap"].data
n_gold = 0
for p in me.polygons:
    vals = []
    for li in p.loop_indices:
        u, v = uvl[li].uv
        vals.append(gpx[min(H - 1, max(0, int(v * H))), min(W - 1, max(0, int(u * W)))])
    cu = sum(uvl[li].uv[0] for li in p.loop_indices) / p.loop_total
    cv = sum(uvl[li].uv[1] for li in p.loop_indices) / p.loop_total
    vals.append(gpx[min(H - 1, max(0, int(cv * H))), min(W - 1, max(0, int(cu * W)))])
    p.material_index = 1 if (sum(vals) / len(vals)) > 0.6 else 0
    n_gold += p.material_index
print(f"[V2 MAT] gold slot faces: {n_gold} / {len(me.polygons)}")

bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
os.makedirs(EXPORT, exist_ok=True)
blend_out = EXPORT + r"\Helmet.blend"
bpy.ops.wm.save_as_mainfile(filepath=blend_out, relative_remap=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_mainfile()
print("[V2 EXPORT] objects:", [o.name for o in bpy.data.objects])

def sha(p):
    h = hashlib.sha256(); h.update(open(p, "rb").read()); return h.hexdigest()

tex_rel = lambda k: f"{PART_REL}/export/textures/T_Helmet_{k}.png"
baked = {
    "base_color": tex_rel("BaseColor"),
    "normal_gl": tex_rel("NormalGL"),
    "normal_dx": tex_rel("NormalDX"),
    "ao": tex_rel("AO"),
    "roughness": tex_rel("Roughness"),
    "gold_mask": tex_rel("GoldMask"),
}
mpath = HD + r"\parts\Helmet\manifest.json"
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
        "mannequin_sha256": hashes.get("mannequin_canonical.blend") or hashes.get("mannequin_sha256"),
        "bible_sha256": hashes.get("lookdev_bible.json") or hashes.get("bible_sha256"),
        "breakdown_sha256": hashes.get("character_breakdown.json") or hashes.get("breakdown_sha256"),
        "landmarks_sha256": hashes.get("landmarks.json") or hashes.get("landmarks_sha256"),
        "source_sha256": sha(HD + r"\parts\Helmet\source\helmet_tripo.glb"),
        "script_sha256": sha(HD + r"\parts\Helmet\scripts\refit_v2.py"),
    },
    "source": {
        "strategy": "tripo_isolated_part",
        "tripo_glb": f"{PART_REL}/source/helmet_tripo.glb",
        "hp_faces": 4972202,
        "fit_world_v2_metahuman": {
            "scale_xyz": [float(x) for x in V2_S],
            "translate_xyz": [float(x) for x in V2_T],
            "brow_arch_z_m": round(arch_z, 4),
            "nasal_clearance_mm": round(nas_clr_mm, 2),
            "cheek_min_clearance_mm": round(min(chk_d), 2),
            "head_layer_1_min_clearance_mm": round(min(d1), 2),
            "head_layer_2_min_clearance_mm": round(min(d2), 2),
        },
        "retopo": "watertight voxel remesh 1.5mm -> collapse decimate (7,500 tris) -> V2 MetaHuman refit",
        "bake": "Cycles OptiX 4K selected-to-active (preserved 1:1 on UVMap, UVTile rescaled to V2 meters)",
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
json.dump(manifest, open(mpath, "w", encoding="utf-8"), indent=2)
print("[V2 MANIFEST] written:", mpath)
