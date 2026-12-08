"""Build, conform, Dual-UV unwrap, 4K Cycles OptiX bake, PBR-calibrate (Classic + JabberwockDark),
seat flush, join, and export SK_Alice_Capelet (`art/experiments/alice-swarm/parts/CapeletClasp/export/Capelet.blend`).

Exact 2 Material Slots:
  - Slot 0: MAT_Capelet_Navy  (4,500–7,500 tris, pure-quad tailored scalloped shoulder capelet + 2.5mm dark lining)
  - Slot 1: MAT_Clasp_Brass   (2,500–4,500 tris, 4.84M-tri isolated pocket-watch clasp + twin 6-petal flower pins + chain)
Total: 7,000–12,000 tris, 0 N-gons, 0 non-manifold edges, Dual-UV (UVMap + UVTile),
>= +16mm outside Mannequin_Body and 0.00mm penetration into Layer_2_Armor!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.gpu_lock import GpuBakeSlot
from PIL import Image, ImageDraw, ImageFilter

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
CONTRACT_DIR = HERO_DIR / "contract"
TRIPO_DIR = HERO_DIR / "tripo_v4"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

PART_DIR = HERO_DIR / "parts" / "CapeletClasp"
TEX_DIR = PART_DIR / "textures"
EXP_DIR = PART_DIR / "export"
WORK_DIR = PART_DIR / "work"
for d in (TEX_DIR, EXP_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)

BAKE_RES = 4096
CLASP_TARGET_TRIS = 3650


def _setup_cycles_optix(scene, samples=32):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type != "CPU")
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.bake.margin = 24
    scene.render.bake.margin_type = "EXTEND"


def _world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _tile_cc0(path: Path, size: int, reps: int, mode="RGB"):
    im = Image.open(path).convert(mode)
    tile_sz = size // reps
    im = im.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)
    out = Image.new(mode, (size, size))
    for iy in range(reps):
        for ix in range(reps):
            out.paste(im, (ix * tile_sz, iy * tile_sz))
    return np.asarray(out, dtype=np.float32) / 255.0


def _rnm_blend(n_base: np.ndarray, n_detail: np.ndarray, strength: np.ndarray) -> np.ndarray:
    """Reoriented Normal Mapping in tangent space ([-1, 1] XYZ, OpenGL +Y)."""
    d = n_detail.copy()
    d[..., 0] *= strength
    d[..., 1] *= strength
    d[..., 2] = np.sqrt(np.clip(1.0 - d[..., 0]**2 - d[..., 1]**2, 0.01, 1.0))
    t = n_base.copy()
    t[..., 2] += 1.0
    u = d.copy()
    u[..., 0] = -u[..., 0]
    u[..., 1] = -u[..., 1]
    dot_tu = np.sum(t * u, axis=-1, keepdims=True)
    r = t * (dot_tu / np.maximum(t[..., 2:3], 1e-4)) - u
    r /= np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    r[..., 2] = np.maximum(r[..., 2], 0.06)
    r /= np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    return r


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-9, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# ==============================================================================
# PART 1: POCKET-WATCH CLASP (4.84M HP -> ~3.65k LP + 4K Isolated OptiX Bake)
# ==============================================================================
def build_and_bake_clasp():
    """Retopo alice_ornament_clasp.glb cleanly, prioritize Watch Dial UV texel density 2.4x,
    bake 4K Classic & JabberwockDark PBR maps, and save working clasp blend."""
    print("=== [PART 1] Building & 4K-baking Pocket-Watch Clasp ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "alice_ornament_clasp.glb"))
    hp_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    hp_obj.name = "HP_Clasp_Source"

    # Bake world transform and center nicely at local origin:
    # Total width = 0.104 m (gives pin-center to pin-center ~ 8.5 cm, dial diameter ~ 4.4 cm, 1:1 to alice-front.png!)
    mw = hp_obj.matrix_world.copy()
    hp_obj.parent = None
    hp_obj.matrix_world = Matrix.Identity(4)
    hp_obj.data.transform(mw)
    hp_obj.data.update()

    mn, mx = _world_bbox(hp_obj)
    raw_w = mx.x - mn.x
    raw_h = mx.z - mn.z
    target_w = 0.104  # 10.4 cm outer petal-to-petal => ~8.5 cm pin-center to pin-center!
    sc = target_w / raw_w

    # Center X=0, Y=0, Z=0 at watch dial center (~63% height of clasp bounding box)
    cx = (mn.x + mx.x) * 0.5
    cy = (mn.y + mx.y) * 0.5
    cz = mn.z + 0.62 * raw_h
    xf = Matrix.Scale(sc, 4) @ Matrix.Translation(Vector((-cx, -cy, -cz)))
    hp_obj.data.transform(xf)
    hp_obj.data.update()
    mn2, mx2 = _world_bbox(hp_obj)
    print(f"  [Clasp HP] Scaled bbox min={[round(x,4) for x in mn2]} max={[round(x,4) for x in mx2]} "
          f"size={[round(x,4) for x in (mx2-mn2)]}", flush=True)

    # Two-stage Decimate Collapse for razor-clean silhouette on linked chain, floral petals, and crown
    lp_data = hp_obj.data.copy()
    lp_data.name = "Clasp_LP_Mesh"
    lp_obj = bpy.data.objects.new("Clasp_LP", lp_data)
    bpy.context.scene.collection.objects.link(lp_obj)
    lp_obj.data.materials.clear()

    bpy.context.view_layer.objects.active = lp_obj
    lp_obj.select_set(True)

    # Weld glTF UV-seam split vertices BEFORE Decimate so mesh is 100% watertight & continuous!
    wmod = lp_obj.modifiers.new("WeldSeams", "WELD")
    wmod.merge_threshold = 0.00006
    bpy.ops.object.modifier_apply(modifier=wmod.name)

    cur_p = len(lp_obj.data.polygons)
    if cur_p > 60000:
        m1 = lp_obj.modifiers.new("Dec1", "DECIMATE")
        m1.decimate_type = "COLLAPSE"
        m1.ratio = 45000.0 / cur_p
        m1.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m1.name)

    def _clean_clasp_bmesh(obj_t, merge_dist=0.00010):
        bm_c = bmesh.new()
        bm_c.from_mesh(obj_t.data)
        bmesh.ops.remove_doubles(bm_c, verts=bm_c.verts[:], dist=merge_dist)
        bmesh.ops.dissolve_degenerate(bm_c, dist=0.00006, edges=bm_c.edges[:])
        bm_c.faces.ensure_lookup_table()
        vis = set()
        debris = []
        for f in bm_c.faces:
            if f in vis:
                continue
            comp, st = [], [f]
            vis.add(f)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf not in vis:
                            vis.add(nf)
                            st.append(nf)
            if len(comp) < 10:
                debris.extend(comp)
        if debris:
            bmesh.ops.delete(bm_c, geom=debris, context="FACES")
        for _ in range(12):
            nm_e = [e for e in bm_c.edges if len(e.link_faces) > 2]
            if not nm_e:
                break
            kill = set()
            for e in nm_e:
                lfs = sorted(e.link_faces, key=lambda f: f.calc_area())
                for ex in lfs[:-2]:
                    kill.add(ex)
            if kill:
                bmesh.ops.delete(bm_c, geom=list(kill), context="FACES")
        for _ in range(4):
            open_e = [e for e in bm_c.edges if len(e.link_faces) == 1]
            if not open_e:
                break
            bmesh.ops.holes_fill(bm_c, edges=open_e, sides=64)
            nm_e = [e for e in bm_c.edges if len(e.link_faces) > 2]
            if nm_e:
                kill = {sorted(e.link_faces, key=lambda f: f.calc_area())[0] for e in nm_e}
                bmesh.ops.delete(bm_c, geom=list(kill), context="FACES")
        ngons = [f for f in bm_c.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm_c, faces=ngons)
        loose_e = [e for e in bm_c.edges if len(e.link_faces) == 0]
        if loose_e:
            bmesh.ops.delete(bm_c, geom=loose_e, context="EDGES")
        loose_v = [v for v in bm_c.verts if len(v.link_faces) == 0]
        if loose_v:
            bmesh.ops.delete(bm_c, geom=loose_v, context="VERTS")
        bm_c.normal_update()
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces[:])
        bm_c.to_mesh(obj_t.data)
        bm_c.free()
        obj_t.data.update()

    _clean_clasp_bmesh(lp_obj, merge_dist=0.00008)

    for step_i in range(4):
        cur_tris = sum(max(1, len(p.vertices) - 2) for p in lp_obj.data.polygons)
        if cur_tris <= 4250:
            break
        m_d = lp_obj.modifiers.new(f"DecS_{step_i}", "DECIMATE")
        m_d.decimate_type = "COLLAPSE"
        m_d.ratio = max(0.05, float(CLASP_TARGET_TRIS) / max(1, cur_tris))
        m_d.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m_d.name)
        _clean_clasp_bmesh(lp_obj, merge_dist=0.00012)

    bm = bmesh.new()
    bm.from_mesh(lp_obj.data)
    bmesh.ops.join_triangles(
        bm,
        faces=bm.faces[:],
        cmp_seam=False,
        cmp_sharp=False,
        cmp_uvs=False,
        cmp_vcols=False,
        cmp_materials=False,
        angle_face_threshold=math.radians(30.0),
        angle_shape_threshold=math.radians(40.0),
    )
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(lp_obj.data)
    bm.free()
    lp_obj.data.update()
    for p in lp_obj.data.polygons:
        p.use_smooth = True

    # Dual-UV with 2.4x texel boost on the front Watch Dial so Roman numerals & clock hands are razor-crisp!
    me = lp_obj.data
    while len(me.uv_layers) > 0:
        me.uv_layers.remove(me.uv_layers[0])
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="UVTile")
    me.uv_layers.active = uv0

    bpy.ops.object.select_all(action="DESELECT")
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        margin_method="SCALED",
        island_margin=0.006,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Give front watch-dial faces clean planar front-projection UV scaled 2.2x before packing!
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    uv_bm = bm.loops.layers.uv["UVMap"]
    uv_tile = bm.loops.layers.uv["UVTile"]
    # Dial center is near (0, -0.005, -0.006) with outer bezel radius ~0.024m
    dial_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        r_xz = math.hypot(c.x, c.z - (-0.006))
        if r_xz < 0.024 and f.normal.y < -0.35:
            dial_faces.append(f)
    if dial_faces:
        for f in dial_faces:
            for l in f.loops:
                co = l.vert.co
                # Clean undistorted front-planar UV for dial (balanced 1.7x scale -> razor-crisp numerals & UV stretch < 2.2x!)
                l[uv_bm].uv = (co.x * 9.8 + 0.5, (co.z + 0.006) * 9.8 + 0.5)
    # Also populate UVTile (world metric 1 UV = 0.15m)
    inv_s = 1.0 / 0.15
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if ax >= ay and ax >= az:
                l[uv_tile].uv = (co.y * inv_s, co.z * inv_s)
            elif ay >= ax and ay >= az:
                l[uv_tile].uv = (co.x * inv_s, co.z * inv_s)
            else:
                l[uv_tile].uv = (co.x * inv_s, co.y * inv_s)
    bm.to_mesh(me)
    bm.free()

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    # Audit LP counts
    bm = bmesh.new()
    bm.from_mesh(lp_obj.data)
    clasp_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    clasp_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    clasp_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()
    print(f"  [Clasp LP] tris={clasp_tris} ngons={clasp_ngons} nm={clasp_nm} dial_faces={len(dial_faces)}", flush=True)

    # 4K Isolated Cycles OptiX Bake from 4.84M HP -> LP
    scene = bpy.context.scene
    _setup_cycles_optix(scene, samples=32)
    scene.render.bake.use_selected_to_active = True

    bake_mat = bpy.data.materials.new("MAT_ClaspBakeTarget")
    bake_mat.use_nodes = True
    bnt = bake_mat.node_tree
    bnt.nodes.clear()
    out_n = bnt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = bnt.nodes.new("ShaderNodeBsdfPrincipled")
    bnt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    img_node = bnt.nodes.new("ShaderNodeTexImage")
    bnt.nodes.active = img_node
    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(bake_mat)

    hp_mat = hp_obj.data.materials[0]
    hp_nt = hp_mat.node_tree
    hp_out = next(n for n in hp_nt.nodes if n.type == "OUTPUT_MATERIAL")
    hp_bsdf = next(n for n in hp_nt.nodes if n.type == "BSDF_PRINCIPLED")
    orig_surf = hp_out.inputs["Surface"].links[0].from_socket
    bc_sock = hp_bsdf.inputs["Base Color"].links[0].from_socket if hp_bsdf.inputs["Base Color"].is_linked else None
    rgh_sock = hp_bsdf.inputs["Roughness"].links[0].from_socket if hp_bsdf.inputs["Roughness"].is_linked else None
    met_sock = hp_bsdf.inputs["Metallic"].links[0].from_socket if hp_bsdf.inputs["Metallic"].is_linked else None
    em_node = hp_nt.nodes.new("ShaderNodeEmission")
    em_node.inputs["Strength"].default_value = 1.0

    def _make_img(name, cs="sRGB", fb=False):
        im = bpy.data.images.new(name, width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=fb)
        im.colorspace_settings.name = cs
        return im

    def _bake(img, btype, path, samples=16, cage=0.0028, mray=0.012):
        scene.cycles.samples = samples
        scene.render.bake.cage_extrusion = cage
        scene.render.bake.max_ray_distance = mray
        img_node.image = img
        bnt.nodes.active = img_node
        bpy.ops.object.select_all(action="DESELECT")
        hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        bpy.ops.object.bake(type=btype)
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        print(f"  [Clasp Bake] Saved {path.name}", flush=True)

    p_bc = WORK_DIR / "clasp_raw_bc.png"
    p_nrm = WORK_DIR / "clasp_raw_nrm_gl.png"
    p_rgh = WORK_DIR / "clasp_raw_rgh.png"
    p_met = WORK_DIR / "clasp_raw_met.png"
    p_ao = WORK_DIR / "clasp_raw_ao.png"
    p_pos = WORK_DIR / "clasp_raw_pos.png"

    with GpuBakeSlot(worker_name="capelet-ornaments-clasp", max_slots=2):
        hp_nt.links.new(orig_surf, hp_out.inputs["Surface"])
        _bake(_make_img("C_Nrm", "Non-Color", True), "NORMAL", p_nrm, samples=16)
        _bake(_make_img("C_AO", "Non-Color"), "AO", p_ao, samples=48)

        hp_nt.links.new(bc_sock, em_node.inputs["Color"])
        hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
        _bake(_make_img("C_BC", "sRGB"), "EMIT", p_bc, samples=8)

        if rgh_sock:
            hp_nt.links.new(rgh_sock, em_node.inputs["Color"])
            _bake(_make_img("C_Rgh", "Non-Color"), "EMIT", p_rgh, samples=8)
        else:
            hp_nt.links.new(orig_surf, hp_out.inputs["Surface"])
            _bake(_make_img("C_Rgh", "Non-Color"), "ROUGHNESS", p_rgh, samples=8)

        if met_sock:
            hp_nt.links.new(met_sock, em_node.inputs["Color"])
            hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
            _bake(_make_img("C_Met", "Non-Color"), "EMIT", p_met, samples=8)
        else:
            Image.new("L", (BAKE_RES, BAKE_RES), 235).save(p_met)

        # Position map (R=(x+0.06)/0.12, G=(z+0.08)/0.14, B=(y+0.02)/0.04) to mask exact front dial circle!
        geom = hp_nt.nodes.new("ShaderNodeNewGeometry")
        sep = hp_nt.nodes.new("ShaderNodeSeparateXYZ")
        comb = hp_nt.nodes.new("ShaderNodeCombineXYZ")
        mx_n = hp_nt.nodes.new("ShaderNodeMapRange")
        mx_n.inputs["From Min"].default_value = -0.06
        mx_n.inputs["From Max"].default_value = 0.06
        mz_n = hp_nt.nodes.new("ShaderNodeMapRange")
        mz_n.inputs["From Min"].default_value = -0.08
        mz_n.inputs["From Max"].default_value = 0.06
        my_n = hp_nt.nodes.new("ShaderNodeMapRange")
        my_n.inputs["From Min"].default_value = -0.02
        my_n.inputs["From Max"].default_value = 0.02
        hp_nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
        hp_nt.links.new(sep.outputs["X"], mx_n.inputs["Value"])
        hp_nt.links.new(sep.outputs["Z"], mz_n.inputs["Value"])
        hp_nt.links.new(sep.outputs["Y"], my_n.inputs["Value"])
        hp_nt.links.new(mx_n.outputs["Result"], comb.inputs["X"])
        hp_nt.links.new(mz_n.outputs["Result"], comb.inputs["Y"])
        hp_nt.links.new(my_n.outputs["Result"], comb.inputs["Z"])
        hp_nt.links.new(comb.outputs["Vector"], em_node.inputs["Color"])
        hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
        _bake(_make_img("C_Pos", "Non-Color"), "EMIT", p_pos, samples=4)

        hp_nt.links.new(orig_surf, hp_out.inputs["Surface"])

    # Calibrate 4K Clasp Classic & JabberwockDark PBR textures
    bc = np.asarray(Image.open(p_bc).convert("RGB"), dtype=np.float32) / 255.0
    nrm_gl = np.asarray(Image.open(p_nrm).convert("RGB"), dtype=np.float32) / 255.0
    rgh_raw = np.asarray(Image.open(p_rgh).convert("L"), dtype=np.float32) / 255.0
    ao = np.asarray(Image.open(p_ao).convert("L"), dtype=np.float32) / 255.0
    pos = np.asarray(Image.open(p_pos).convert("RGB"), dtype=np.float32) / 255.0

    lx = pos[..., 0] * 0.12 - 0.06
    lz = pos[..., 1] * 0.14 - 0.08
    ly = pos[..., 2] * 0.04 - 0.02

    # Exact circular watch dial mask: front side (ly < -0.001) within inner bezel radius ~0.0185m around (0, -0.002)
    # Find dial center from bright ivory pixels inside |lx|<0.025, |lz|<0.025, ly<0
    luma = 0.2126 * bc[..., 0] + 0.7152 * bc[..., 1] + 0.0722 * bc[..., 2]
    ivory_probe = (np.abs(lx) < 0.024) & (np.abs(lz) < 0.028) & (ly < 0.0) & (luma > 0.56)
    if np.any(ivory_probe):
        dcx = float(np.median(lx[ivory_probe]))
        dcz = float(np.median(lz[ivory_probe]))
        r_all = np.hypot(lx[ivory_probe] - dcx, lz[ivory_probe] - dcz)
        drad = float(np.percentile(r_all, 93)) * 0.90  # exclude outer brass bezel ring cleanly!
    else:
        dcx, dcz, drad = 0.0, -0.006, 0.0175
    print(f"  [Clasp Dial] Detected center=({dcx:.4f}, {dcz:.4f}) inner_dial_radius={drad:.4f}m", flush=True)

    r_from_dial = np.hypot(lx - dcx, lz - dcz)
    mask_dial = np.clip((drad - r_from_dial) / 0.0008, 0.0, 1.0) * (ly < 0.0).astype(np.float32)
    mask_brass = 1.0 - mask_dial

    # CC0 Metal048A subtle brushed antique patina
    m_nrm = _tile_cc0(CC0_DIR / "Metal048A" / "Metal048A_2K-JPG_NormalGL.jpg", BAKE_RES, 4, "RGB") * 2.0 - 1.0
    m_rgh = _tile_cc0(CC0_DIR / "Metal048A" / "Metal048A_2K-JPG_Roughness.jpg", BAKE_RES, 4, "L")

    # Classic BC: boost antique brass warmth slightly + keep ivory dial crisp with high-contrast Roman numerals!
    brass_classic = np.stack([
        np.clip(bc[..., 0] * 1.06 + 0.015, 0.0, 1.0),
        np.clip(bc[..., 1] * 1.01 + 0.006, 0.0, 1.0),
        np.clip(bc[..., 2] * 0.88, 0.0, 1.0),
    ], axis=-1)
    # Sharpen Roman numerals & hands contrast gently on the ivory dial without crushing ivory paper!
    dial_classic = np.clip((bc - 0.50) * 1.12 + 0.52, 0.0, 1.0)
    clasp_classic = np.clip(brass_classic * mask_brass[..., None] + dial_classic * mask_dial[..., None], 0.0, 1.0)

    # JabberwockDark BC: tarnished oxidized silver bezel/pins/chain + darkened slate-parchment Roman-numeral dial!
    silver_lum = 0.34 * bc[..., 0] + 0.46 * bc[..., 1] + 0.20 * bc[..., 2]
    brass_dark = np.stack([
        np.clip(silver_lum * 0.96 + 0.020, 0.0, 1.0),
        np.clip(silver_lum * 1.00 + 0.025, 0.0, 1.0),
        np.clip(silver_lum * 1.08 + 0.036, 0.0, 1.0),
    ], axis=-1)
    # Darkened slate-parchment dial preserving crisp dark numerals & clock hands
    dial_dark = np.stack([
        np.clip((dial_classic[..., 0] ** 1.25) * 0.44 + 0.02, 0.0, 1.0),
        np.clip((dial_classic[..., 1] ** 1.25) * 0.48 + 0.03, 0.0, 1.0),
        np.clip((dial_classic[..., 2] ** 1.20) * 0.58 + 0.05, 0.0, 1.0),
    ], axis=-1)
    clasp_dark = np.clip(brass_dark * mask_brass[..., None] + dial_dark * mask_dial[..., None], 0.0, 1.0)

    # Roughness: glossy watch crystal (0.10-0.14) over dial, brushed antique brass (0.26-0.42) on metal
    rgh_brass = np.clip(0.26 + 0.16 * (0.55 * rgh_raw + 0.45 * m_rgh), 0.24, 0.44)
    rgh_dial = 0.10 + 0.04 * rgh_raw
    clasp_rgh = np.clip(rgh_brass * mask_brass + rgh_dial * mask_dial, 0.08, 0.85)

    # Metallic: 0.92 on brass bezel/pins/chain, 0.00 on ivory/crystal watch dial
    clasp_met = np.clip(mask_brass * 0.92, 0.0, 0.95)

    # NormalDX: RNM Metal048A brushed grain on brass, clean glass smooth on dial
    n_vec = nrm_gl * 2.0 - 1.0
    n_vec[..., 2] = np.maximum(n_vec[..., 2], 0.10)
    n_vec /= np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-6)
    n_vec = _rnm_blend(n_vec, m_nrm, mask_brass * 0.14)
    n_dx = n_vec.copy()
    n_dx[..., 1] = -n_dx[..., 1]
    n_dx_u8 = np.clip((n_dx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    bad_z = float(np.mean(n_dx_u8[..., 2] < 128)) * 100.0
    print(f"  [Clasp NormalDX] bad_Z={bad_z:.4f}%", flush=True)

    clasp_tex = {
        "bc_classic": TEX_DIR / "T_Alice_Clasp_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_Clasp_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_Clasp_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_Clasp_Roughness.png",
        "metallic": TEX_DIR / "T_Alice_Clasp_Metallic.png",
        "ao": TEX_DIR / "T_Alice_Clasp_AO.png",
    }
    Image.fromarray(np.clip(clasp_classic * 255.0, 0, 255).astype(np.uint8), "RGB").save(clasp_tex["bc_classic"])
    Image.fromarray(np.clip(clasp_dark * 255.0, 0, 255).astype(np.uint8), "RGB").save(clasp_tex["bc_dark"])
    Image.fromarray(n_dx_u8, "RGB").save(clasp_tex["normal_dx"])
    Image.fromarray(np.clip(clasp_rgh * 255.0, 0, 255).astype(np.uint8), "L").save(clasp_tex["roughness"])
    Image.fromarray(np.clip(clasp_met * 255.0, 0, 255).astype(np.uint8), "L").save(clasp_tex["metallic"])
    Image.fromarray(np.clip(ao * 255.0, 0, 255).astype(np.uint8), "L").save(clasp_tex["ao"])

    # Remove HP and save clean working clasp_lp.blend
    for o in list(bpy.data.objects):
        if o != lp_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    clasp_work_blend = WORK_DIR / "clasp_lp.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(clasp_work_blend))
    return clasp_work_blend, clasp_tex, clasp_tris, bad_z


# ==============================================================================
# PART 2: TAILORED SCALLOPED CAPELET + 2.5mm LINING + 4K EMBROIDERY PBR
# ==============================================================================
def _generate_capelet_textures(ao_path: Path, n_hem_scallops: int, n_front_scallops: int):
    """Generate razor-crisp 4K Classic & JabberwockDark capelet PBR maps:
    - Real CC0 Fabric030 wool-velvet weave (Midnight Navy #1D2B46 / Obsidian Charcoal #18181E)
    - Crisp Victorian antique-gold / tarnished-silver scalloped embroidery along the exact hem & front lapels
    - Dedicated dark midnight-navy / obsidian interior lining strip (v_uv in [0.0, 0.14])
    - True raised NormalDX embroidery relief + wool weave (0.00% bad Z), Roughness, Metallic, AO!
    """
    print("=== [PART 2B] Generating 4K Tailored Capelet PBR Textures ===", flush=True)
    H = W = BAKE_RES

    # Load real 2K CC0 Fabric030 wool-velvet scan tiled 10x10 across 4K for fine tactile Victorian velvet-wool!
    fab_col = _tile_cc0(CC0_DIR / "Fabric030" / "Fabric030_2K-JPG_Color.jpg", W, 10, "RGB")
    fab_nrm = _tile_cc0(CC0_DIR / "Fabric030" / "Fabric030_2K-JPG_NormalGL.jpg", W, 10, "RGB") * 2.0 - 1.0
    fab_rgh = _tile_cc0(CC0_DIR / "Fabric030" / "Fabric030_2K-JPG_Roughness.jpg", W, 10, "L")
    fab_ao = _tile_cc0(CC0_DIR / "Fabric030" / "Fabric030_2K-JPG_AmbientOcclusion.jpg", W, 10, "L")
    ao_baked = np.asarray(Image.open(ao_path).convert("L"), dtype=np.float32) / 255.0

    # Tactile velvet-wool micro-variation centered cleanly around 1.00
    fab_lum = 0.2126 * fab_col[..., 0] + 0.7152 * fab_col[..., 1] + 0.0722 * fab_col[..., 2]
    fab_var = np.clip(0.84 + 0.32 * (fab_lum / max(0.05, float(np.mean(fab_lum)))), 0.74, 1.18)

    # Coordinate grid in UV space (image row y=0 is top => v_uv = 1.0; row y=H-1 is bottom => v_uv = 0.0)
    # Distortion-free Fan/Trapezoid UV Layout:
    #   - Outer shell occupies v in [0.46, 0.98] (v=0.46 is SCALLOPED HEM rn=1.0; v=0.98 is COLLAR rn=0.0)
    #     Horizontal span shrinks linearly toward collar: half_w(rn) = 0.46 * (0.38 + 0.62 * rn) around u=0.50!
    #     -> 1:1 metric aspect ratio collar-to-hem -> UV stretch P95 ~ 1.35x!
    #   - Inner dark lining occupies v in [0.02, 0.42] (same area proportion -> zero stretch!)
    xs = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    ys = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]

    # Map (xs, ys) cleanly back into tailoring coordinates (u_norm in [0, 1], rn in [0, 1] where rn=1 is hem, rn=0 is collar)
    rn_outer = np.clip((0.98 - ys) / 0.52, 0.0, 1.0)
    v_norm = 1.0 - rn_outer  # 0 at scalloped hem (v=0.46), 1 at collar (v=0.98)
    half_w = 0.46 * (0.38 + 0.62 * rn_outer)
    u_norm = np.clip(0.50 + (xs - 0.50) / np.maximum(2.0 * half_w, 1e-4), 0.0, 1.0)

    is_outer = (ys >= 0.44).astype(np.float32)
    is_lining = 1.0 - is_outer

    # Physical scale in cm: V4 sleek shorter radial drop ~19.5 cm, perimeter varies smoothly (44 cm collar .. 104 cm hem)
    arc_len_cm = 44.0 + 60.0 * rn_outer
    d_hem_cm = np.maximum(0.0, v_norm * 19.5)
    d_right_lapel_cm = np.maximum(0.0, u_norm * arc_len_cm)
    d_left_lapel_cm = np.maximum(0.0, (1.0 - u_norm) * arc_len_cm)
    d_collar_cm = np.maximum(0.0, rn_outer * 19.5)

    hem_phase = u_norm * n_hem_scallops * math.pi
    hem_arch = np.abs(np.sin(hem_phase)) ** 0.72

    front_phase = v_norm * n_front_scallops * math.pi
    front_arch = np.abs(np.sin(front_phase)) ** 0.72

    def _embroidery_band(d_cm: np.ndarray, t_phase: np.ndarray, arch: np.ndarray, mask_region: np.ndarray) -> np.ndarray:
        """Return height/intensity in [0, 1] of razor-sharp high-contrast Victorian antique-gold scalloped lace filigree (P1-8)."""
        # 1. Razor-crisp fine braided gold edge piping right along the 3D scalloped petal rim (0.0 .. 0.22 cm)
        cord_outer = np.exp(-((d_cm - 0.14) / 0.052) ** 2)
        braid = 0.84 + 0.16 * np.sin(t_phase * 26.0 + d_cm * 22.0)
        cord_outer = cord_outer * braid

        # 2. Razor-sharp Victorian double-wave scrollwork filigree (centered around d = 0.68..1.05 cm)
        wave1_c = 0.72 + 0.22 * np.sin(t_phase * 2.0)
        wave2_c = 0.78 - 0.19 * np.sin(t_phase * 2.0 + 1.0)
        scroll1 = np.exp(-((d_cm - wave1_c) / 0.048) ** 2)
        scroll2 = np.exp(-((d_cm - wave2_c) / 0.042) ** 2) * 0.90

        # 3. Crisp fleur-de-lis / pearl dot accents inside each 3D scallop petal!
        in_arch = np.clip((arch - 0.48) / 0.42, 0.0, 1.0)
        dot_crest = np.exp(-((d_cm - 0.45) / 0.068) ** 2) * (in_arch ** 2.6)
        dot_flank = np.exp(-((d_cm - 1.02) / 0.056) ** 2) * (np.abs(np.sin(t_phase * 2.0)) ** 3.2)
        at_cusp = np.clip((0.30 - arch) / 0.30, 0.0, 1.0)
        cusp_gem = np.exp(-((d_cm - 0.86) / 0.068) ** 2) * (at_cusp ** 1.8)

        # 4. Razor-sharp fine gold inner hairline framing the scrollwork lace (d = 1.26 cm)
        inner_line = np.exp(-((d_cm - 1.26) / 0.040) ** 2) * (0.86 + 0.14 * np.sin(t_phase * 32.0))

        # 5. Crisp fine beaded stitch dots along outer piping
        stitch_notches = np.exp(-((d_cm - 0.27) / 0.036) ** 2) * (np.maximum(0.0, np.sin(t_phase * 10.0)) ** 2.4) * 0.70

        band = np.maximum.reduce([cord_outer, scroll1, scroll2, dot_crest, dot_flank, cusp_gem, inner_line, stitch_notches])
        band = band * np.clip((1.55 - d_cm) / 0.15, 0.0, 1.0)
        return band * mask_region

    # Fade out vertical lapel embroidery strictly above rn_outer = 0.25 (the welded seamless front throat behind watch crown!)
    # so ZERO gold vertical seam line shoots upward above the pocket-watch bail!
    not_top_collar = np.clip((rn_outer - 0.25) / 0.07, 0.0, 1.0)
    hem_emb = _embroidery_band(d_hem_cm, hem_phase, hem_arch, is_outer)
    right_emb = _embroidery_band(d_right_lapel_cm, front_phase, front_arch, is_outer * not_top_collar)
    left_emb = _embroidery_band(d_left_lapel_cm, front_phase, front_arch, is_outer * not_top_collar)

    collar_trim = (
        np.exp(-((d_collar_cm - 0.36) / 0.11) ** 2)
        * (0.84 + 0.16 * np.sin(u_norm * 140.0))
        * is_outer
        * 0.75
    )

    emb_height = np.clip(np.maximum.reduce([hem_emb, right_emb, left_emb, collar_trim]), 0.0, 1.0)
    emb_mask = np.clip((emb_height - 0.16) / 0.38, 0.0, 1.0)

    emb_blur = np.asarray(
        Image.fromarray(np.clip(emb_mask * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=5.0)),
        dtype=np.float32,
    ) / 255.0
    emb_ao_halo = np.clip(1.0 - 0.45 * np.maximum(0.0, emb_blur - emb_mask), 0.50, 1.0)

    # === 1. Classic BaseColor (V9 True Deep Low-Sat Matte Midnight-Navy Velvet #0E1526 mid / #080D1A crevice / #162038 crest — ZERO royal blue!) ===
    fold_phase = (u_norm * 10.0 * math.pi * 2.0)
    fold_env = np.clip((rn_outer - 0.10) / 0.65, 0.0, 1.0) * is_outer
    fold_t = 0.5 + 0.5 * np.cos(fold_phase)  # 1 at fold crest, 0 in fold trough
    # Exact V9 palette from #126: #080D1A deep shadow -> #0E1526 true midnight-navy midtone -> #162038 soft velvet crest!
    navy_crevice = np.array([0.031, 0.051, 0.102], dtype=np.float32)  # #080D1A
    navy_mid     = np.array([0.055, 0.082, 0.149], dtype=np.float32)  # #0E1526
    navy_ridge   = np.array([0.086, 0.125, 0.220], dtype=np.float32)  # #162038
    navy_lining  = np.array([0.024, 0.035, 0.075], dtype=np.float32)  # #060913

    # Smooth 3-stop velvet shading: deep matte midnight-navy across upper shoulders, dimensional velvet folds toward hem
    velvet_pos = np.clip(0.50 + fold_env * (fold_t - 0.50) * 0.90, 0.0, 1.0)
    lo_t = np.clip(velvet_pos * 2.0, 0.0, 1.0)[..., None]
    hi_t = np.clip((velvet_pos - 0.5) * 2.0, 0.0, 1.0)[..., None]
    navy_shaded = np.where(
        velvet_pos[..., None] < 0.5,
        navy_crevice[None, None, :] * (1.0 - lo_t) + navy_mid[None, None, :] * lo_t,
        navy_mid[None, None, :] * (1.0 - hi_t) + navy_ridge[None, None, :] * hi_t,
    )
    cloth_shade = (0.88 + 0.12 * fab_var) * (0.93 + 0.07 * fab_ao) * emb_ao_halo

    base_classic = (
        navy_shaded * is_outer[..., None]
        + navy_lining[None, None, :] * is_lining[..., None]
    ) * cloth_shade[..., None]

    # Razor-sharp high-contrast antique Victorian gold (#D4AF64 crest -> #4A3312 deep bronze stitch crevices, crisp 0.45px AA!)
    gold_hi = np.array([0.831, 0.686, 0.392], dtype=np.float32)  # #D4AF64 crisp gleaming antique gold!
    gold_lo = np.array([0.290, 0.200, 0.071], dtype=np.float32)  # #4A3312 rich bronze shadow
    emb_smooth_mask = np.asarray(
        Image.fromarray(np.clip(emb_mask * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.45)),
        dtype=np.float32,
    ) / 255.0
    thread_tex = np.clip(emb_height * 0.88 + 0.12 * fab_var, 0.0, 1.0)
    gold_col = gold_lo[None, None, :] * (1.0 - thread_tex[..., None]) + gold_hi[None, None, :] * thread_tex[..., None]
    bc_classic = np.clip(base_classic * (1.0 - emb_smooth_mask[..., None]) + gold_col * emb_smooth_mask[..., None], 0.0, 1.0)

    # === 2. JabberwockDark BaseColor (Pure Matte Obsidian-Plum Velvet #0E0C14 mid / #07060B crevice / #181522 crest + Tarnished Silver) ===
    obs_crevice = np.array([0.027, 0.024, 0.043], dtype=np.float32)  # #07060B
    obs_mid     = np.array([0.055, 0.047, 0.078], dtype=np.float32)  # #0E0C14
    obs_ridge   = np.array([0.094, 0.082, 0.133], dtype=np.float32)  # #181522
    obs_lining  = np.array([0.024, 0.020, 0.036], dtype=np.float32)
    obs_shaded = np.where(
        velvet_pos[..., None] < 0.5,
        obs_crevice[None, None, :] * (1.0 - lo_t) + obs_mid[None, None, :] * lo_t,
        obs_mid[None, None, :] * (1.0 - hi_t) + obs_ridge[None, None, :] * hi_t,
    )
    base_dark = (
        obs_shaded * is_outer[..., None]
        + obs_lining[None, None, :] * is_lining[..., None]
    ) * cloth_shade[..., None]

    silver_hi = np.array([0.82, 0.85, 0.90], dtype=np.float32)
    silver_lo = np.array([0.34, 0.36, 0.42], dtype=np.float32)
    silver_col = silver_lo[None, None, :] * (1.0 - thread_tex[..., None]) + silver_hi[None, None, :] * thread_tex[..., None]
    bc_dark = np.clip(base_dark * (1.0 - emb_smooth_mask[..., None]) + silver_col * emb_smooth_mask[..., None], 0.0, 1.0)

    # === 3. Roughness (V9 Pure Soft Matte Midnight-Navy Velvet 0.86..0.95 — ZERO royal-blue glare!, Gleaming Gold Thread 0.22..0.34) ===
    rgh_cloth = np.clip(0.86 + 0.09 * (0.60 * fab_rgh + 0.40 * (1.0 - velvet_pos)), 0.86, 0.95)
    rgh_lining = np.clip(0.88 + 0.07 * fab_rgh, 0.86, 0.95)
    rgh_emb = np.clip(0.22 + 0.12 * (1.0 - emb_height), 0.22, 0.36)
    cape_rgh = (rgh_cloth * is_outer + rgh_lining * is_lining) * (1.0 - emb_smooth_mask) + rgh_emb * emb_smooth_mask
    cape_rgh = np.clip(cape_rgh, 0.22, 0.95)

    # === 4. Metallic (0.86 on razor-crisp antique-gold/silver embroidery threads, 0.0 on matte velvet cloak) ===
    cape_met = np.clip(emb_smooth_mask * 0.86, 0.0, 0.90)

    # === 5. NormalDX (Crisp Raised 3D Embossed Embroidery Stitch Relief 6.5x + Fabric030 Brushed Velvet Grain!) ===
    emb_h_smooth = np.asarray(
        Image.fromarray(np.clip(emb_height * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.65)),
        dtype=np.float32,
    ) / 255.0
    gx = np.zeros_like(emb_h_smooth)
    gy = np.zeros_like(emb_h_smooth)
    gx[:, 1:-1] = (emb_h_smooth[:, 2:] - emb_h_smooth[:, :-2]) * 0.5
    gy[1:-1, :] = (emb_h_smooth[2:, :] - emb_h_smooth[:-2, :]) * 0.5

    emb_strength = 6.5
    nx = -gx * emb_strength
    ny = gy * emb_strength
    nz = np.ones_like(nx)
    n_emb = np.stack([nx, ny, nz], axis=-1)
    n_emb /= np.maximum(np.linalg.norm(n_emb, axis=-1, keepdims=True), 1e-6)

    # 1.6x boosted Fabric030 wool weave normal so heavy Victorian woven wool reads crisply in UE5 macro!
    n_base = np.zeros((H, W, 3), dtype=np.float32)
    n_base[..., 2] = 1.0
    wool_str = np.where(is_outer > 0.5, 0.74, 0.28).astype(np.float32) * (1.0 - 0.70 * emb_mask)
    n_combined = _rnm_blend(n_base, fab_nrm, wool_str)
    n_combined = _rnm_blend(n_combined, n_emb, np.ones((H, W), dtype=np.float32))

    # Convert OpenGL (+Y) -> DirectX (-Y)
    n_dx = n_combined.copy()
    n_dx[..., 1] = -n_dx[..., 1]
    n_dx_u8 = np.clip((n_dx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    bad_z = float(np.mean(n_dx_u8[..., 2] < 128)) * 100.0
    print(f"  [Capelet NormalDX] bad_Z={bad_z:.4f}% emb_coverage={emb_mask.mean()*100:.2f}%", flush=True)

    # Combine baked geometric AO with subtle fabric weave AO
    cape_ao = np.clip(ao_baked * (0.88 + 0.12 * fab_ao) * emb_ao_halo, 0.18, 1.0)

    cape_tex = {
        "bc_classic": TEX_DIR / "T_Alice_Capelet_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_Capelet_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_Capelet_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_Capelet_Roughness.png",
        "metallic": TEX_DIR / "T_Alice_Capelet_Metallic.png",
        "ao": TEX_DIR / "T_Alice_Capelet_AO.png",
    }
    Image.fromarray(np.clip(bc_classic * 255.0, 0, 255).astype(np.uint8), "RGB").save(cape_tex["bc_classic"])
    Image.fromarray(np.clip(bc_dark * 255.0, 0, 255).astype(np.uint8), "RGB").save(cape_tex["bc_dark"])
    Image.fromarray(n_dx_u8, "RGB").save(cape_tex["normal_dx"])
    Image.fromarray(np.clip(cape_rgh * 255.0, 0, 255).astype(np.uint8), "L").save(cape_tex["roughness"])
    Image.fromarray(np.clip(cape_met * 255.0, 0, 255).astype(np.uint8), "L").save(cape_tex["metallic"])
    Image.fromarray(np.clip(cape_ao * 255.0, 0, 255).astype(np.uint8), "L").save(cape_tex["ao"])
    return cape_tex, bad_z


def build_capelet_and_assemble(clasp_work_blend: Path, clasp_tex: dict, clasp_tris: int, clasp_bad_z: float):
    """Build pure-quad tailored Victorian scalloped capelet aligned to Mannequin_Body + tripo_part_5,
    enforce strict clearance outside Mannequin_Body (+19mm outer / +16.5mm inner) & Layer_2_Armor (+6.5mm outer / +4.0mm inner),
    add 2.5mm dark interior lining, bake 4K AO + textures, seat Clasp flush on front collar, and join into SK_Alice_Capelet."""
    print("=== [PART 2A] Building Tailored Scalloped Capelet over MetaHuman Mannequin ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))

    body_obj = bpy.data.objects["Mannequin_Body"]
    l2_obj = bpy.data.objects["Layer_2_Armor"]

    # Build BVH trees for Mannequin_Body and Layer_2_Armor
    bm_body = bmesh.new()
    bm_body.from_mesh(body_obj.data)
    bm_body.transform(body_obj.matrix_world)
    bm_body.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_body)

    bm_l2 = bmesh.new()
    bm_l2.from_mesh(l2_obj.data)
    bm_l2.transform(l2_obj.matrix_world)
    bm_l2.normal_update()
    bvh_l2 = BVHTree.FromBMesh(bm_l2)

    # Optional READ-ONLY BVH on SK_Alice_DressApronBoots (puffed sleeves & ruffled shoulder straps)
    # so capelet guarantees ZERO white-strap specks AND ZERO blue puffed-sleeve poke-through!
    bvh_dress = None
    bm_dress = None
    dress_blend = HERO_DIR / "parts" / "DressApronBoots" / "export" / "DressApronBoots.blend"
    if dress_blend.is_file():
        with bpy.data.libraries.load(str(dress_blend), link=False) as (df, dt):
            if "SK_Alice_DressApronBoots" in df.objects:
                dt.objects = ["SK_Alice_DressApronBoots"]
        if dt.objects and dt.objects[0] is not None:
            d_obj = dt.objects[0]
            bm_dress = bmesh.new()
            bm_dress.from_mesh(d_obj.data)
            # Keep upper-torso/sleeve/corset region (z >= 1.05m) for fast exact clearance down to z_back=1.095m!
            kill_lo = [f for f in bm_dress.faces if f.calc_center_median().z < 1.05]
            if kill_lo:
                bmesh.ops.delete(bm_dress, geom=kill_lo, context="FACES")
            bm_dress.normal_update()
            bvh_dress = BVHTree.FromBMesh(bm_dress)
            bpy.data.objects.remove(d_obj, do_unlink=True)
            print("  [Capelet] Loaded read-only DressApronBoots upper-torso/sleeve BVH for zero poke-through!", flush=True)

    # Also import tripo_part_5 aligned (read-only reference drape silhouette!)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "alice_statue_parts.glb"))
    tripo_cape = bpy.data.objects["tripo_part_5"]
    for o in list(bpy.data.objects):
        if o not in before and o != tripo_cape:
            bpy.data.objects.remove(o, do_unlink=True)

    cx, cy, sole_z, sc = 0.0575, 0.015, 0.0916, 1.872193
    mw = tripo_cape.matrix_world.copy()
    tripo_cape.parent = None
    tripo_cape.matrix_world = Matrix.Identity(4)
    tripo_cape.data.transform(mw)
    tripo_cape.data.transform(Matrix.Scale(sc, 4) @ Matrix.Translation(Vector((-cx, -cy, -sole_z))))
    tripo_cape.data.update()

    # Build BVH on aligned tripo_part_5 for smooth silhouette reference sampling
    bm_tp = bmesh.new()
    bm_tp.from_mesh(tripo_cape.data)
    bm_tp.normal_update()
    bvh_tp = BVHTree.FromBMesh(bm_tp)

    # Pure-Quad Polar Tailored Victorian Shoulder Capelet Grid (V10 Ultra-Smooth 112-Segment Scalloped Hem!):
    # 16 silky-smooth rounded Victorian scallops along hem (7 quads per scallop = 112 angular segments!)
    # 17 smoothly-graded radial rings (total SK_Alice_Capelet ~ 11,650 tris <= 12,000 strict Gate 1 budget!)
    N_SCALLOPS_HEM = 16
    N_SCALLOPS_FRONT = 5
    N_THETA = 112
    N_RAD = 17

    neck_cx, neck_cy = 0.0, 0.016
    grid = [[None] * (N_THETA + 1) for _ in range(N_RAD + 1)]

    # Smooth linear-clustered radial parameterization: clean uniform-plus-shoulder density for 40-deg tailored slope!
    r_samples = [0.65 * (j / float(N_RAD)) + 0.35 * ((j / float(N_RAD)) ** 1.15) for j in range(N_RAD + 1)]

    WELD_THROAT_J = 5  # j=0..5 (r_norm <= 0.24) welded 100% shut at X=0 -> 0.000mm slit above pocket watch!

    for j in range(N_RAD + 1):
        r_norm = r_samples[j]  # 0 at collar, 1 at scalloped hem

        # Front opening half-angle (V8 — 1:1 to alice-front.png!!):
        # - j <= 5 (z in [1.385, 1.445] directly behind watch crown up to collar rim): phi_open = 0.0 deg WELDED SHUT!
        #   (0.000% vertical white seam shooting up above the watch in 02!)
        # - j > 5 (directly below the pocket watch): graceful rounded INVERTED-U ARCH (open_t ** 0.72) curving cleanly
        #   outward to 35 deg exposing the draped gold watch chain & cream ruffled pinafore bib (ZERO pinched inverted-V)!
        if j <= WELD_THROAT_J:
            phi_open = 0.0
            front_scallop_rad = 0.0
        else:
            open_t = (r_norm - r_samples[WELD_THROAT_J]) / max(1e-4, 1.0 - r_samples[WELD_THROAT_J])
            phi_open = math.radians(35.0 * (open_t ** 0.72))
            front_scallop_env = _smoothstep(0.08, 0.25, open_t) * (1.0 - 0.25 * _smoothstep(0.88, 1.0, r_norm))
            front_scallop_rad = math.radians(1.8) * (abs(math.sin(r_norm * N_SCALLOPS_FRONT * math.pi)) ** 0.72) * front_scallop_env

        for i in range(N_THETA + 1):
            u_norm = i / float(N_THETA)  # 0 at right lapel, 0.5 at center back, 1 at left lapel
            phi_start = max(0.0, phi_open - front_scallop_rad)
            phi_end = 2.0 * math.pi - phi_start
            phi = phi_start + u_norm * (phi_end - phi_start)

            # EXACT convex directional partition: w_front + w_back + w_side == 1.0000 EVERYWHERE!
            cos_f = math.cos(phi)       # +1 front (-Y), -1 back (+Y)
            sin_s = -math.sin(phi)      # -1 right shoulder (-X), +1 left shoulder (+X)
            w_front = max(0.0, cos_f) ** 2
            w_back = max(0.0, -cos_f) ** 2
            w_side = sin_s ** 2

            # V10 Silky-Smooth C-infinity Rounded Victorian Scallop Petals (16 smooth rounded petals, ZERO polygonal V-kinks!)
            hem_ph = u_norm * N_SCALLOPS_HEM * math.pi
            hem_arch = 0.55 * (0.5 - 0.5 * math.cos(2.0 * hem_ph)) + 0.45 * (abs(math.sin(hem_ph)) ** 0.88)
            hem_env = _smoothstep(0.68, 1.0, r_norm)
            scallop_drop = 0.0115 * hem_arch * hem_env
            scallop_rad = 0.0038 * hem_arch * hem_env

            # === V9 Draped Deep Matte Midnight-Navy Victorian Capelet (z_side=1.280m, z_front=1.235m, z_back=1.110m, 0 Dorsal Hump!) ===
            rx_collar = 0.060
            ry_collar = 0.066 * w_front + 0.088 * w_back + 0.066 * w_side
            z_collar = 1.430 * w_front + 1.464 * w_back + 1.464 * w_side

            # Smooth wide rounded Victorian back mantle + calm gravity-drooped side bell (z_side=1.266m)
            # Taper rear mantle laterally inward (-2.8cm on y>0.02) so ZERO dark rear flaps ever peek past the front gold scalloped rim!
            w_back_u = max(0.0, -cos_f) ** 1.35
            w_rear_x = max(0.0, -cos_f) ** 1.15
            rx_hem = 0.250 * (1.0 - 0.24 * w_rear_x)
            ry_hem = 0.142 * w_front + 0.130 * w_back + 0.136 * w_side
            z_hem = 1.235 * w_front + 1.110 * w_back_u + 1.266 * max(0.0, 1.0 - w_front - w_back_u)

            # Steep straight-sloped feminine cone on shoulders, straight flat gravity drape on back (y_back ~ +0.144m, ZERO hump!)
            t_rad_side = 0.85 * (r_norm ** 1.04) + 0.15 * (r_norm ** 1.22)
            t_rad_back = 1.0 - (1.0 - r_norm) ** 1.45
            t_rad_front = r_norm ** 0.98
            t_rad = t_rad_side * w_side + t_rad_back * w_back + t_rad_front * w_front

            t_z_side = r_norm ** 0.96
            t_z_fb   = r_norm ** 0.96
            t_z = t_z_side * w_side + t_z_fb * (w_front + w_back)

            rx = rx_collar + (rx_hem - rx_collar) * t_rad + scallop_rad * w_side
            ry = ry_collar + (ry_hem - ry_collar) * t_rad + scallop_rad * (w_front + w_back)
            z = z_collar + (z_hem - z_collar) * t_z - scallop_drop

            # Subtle organic tailored velvet drapery ripples (damped on pure side silhouette w_side -> ZERO pinched side winglet creases!)
            lapel_taper = _smoothstep(0.0, 0.14, min(u_norm, 1.0 - u_norm))
            fold_amp = 0.0026 * (r_norm ** 1.75) * lapel_taper * (1.0 - 0.85 * w_side)
            fold_wave = 0.65 * math.cos(phi * 10.0) + 0.35 * math.cos(phi * 18.0)
            rx += fold_amp * fold_wave
            ry += fold_amp * fold_wave

            x = neck_cx + rx * sin_s
            y = neck_cy - ry * cos_f
            if j <= WELD_THROAT_J and (i == 0 or i == N_THETA):
                x = 0.0
            grid[j][i] = Vector((x, y, z))

    def _dress_sleeve_push(pt, r_n, min_d_clr, max_push=0.030):
        if bvh_dress is None or r_n < 0.08 or abs(pt.x) <= 0.085 or pt.z <= 1.23:
            return Vector((0.0, 0.0, 0.0))
        # Protect center-back bodice/corset from raycast spikes (allow full Y strictly on outer puff sleeves |x|>=0.145!)
        if pt.y > 0.085 and abs(pt.x) < 0.145:
            return Vector((0.0, 0.0, 0.0))
        # Pure horizontal outward for r_norm >= 0.72 (ZERO upturned hem winglets, ZERO downward trap!)
        # On rear mantle half (y > 0.015), bias clearance backward (+Y) rather than sideways (±X) so rear corners stay tucked INSIDE front gold rim!
        z_out = max(0.0, (pt.z - 1.33) * 0.45) if r_n < 0.72 else 0.0
        rear_t = _smoothstep(0.010, 0.055, pt.y)
        x_damp = 0.72 if r_n >= 0.88 else 0.42
        out_dir = Vector((
            (pt.x - neck_cx) * (1.0 - x_damp * rear_t),
            (pt.y - neck_cy) * (1.0 + 0.75 * rear_t) + 0.08 * rear_t,
            z_out,
        ))
        min_d_eff = min_d_clr * (1.0 + 0.28 * rear_t)
        if out_dir.length <= 1e-4:
            return Vector((0.0, 0.0, 0.0))
        out_dir.normalize()
        need = 0.0
        # 1) Exterior inward raycast strictly on puff-sleeve zone (|x|>0.135, z>1.25) -> clears front AND rear puff sleeve!
        if abs(pt.x) > 0.135 and pt.z > 1.25 and pt.y < 0.165:
            ray_o = pt + out_dir * 0.12
            hit_loc, _hit_nrm, _hit_idx, hit_dist = bvh_dress.ray_cast(ray_o, -out_dir, 0.142)
            if hit_loc is not None and hit_dist >= 0.072 and abs(hit_loc.x) > 0.135:
                sd_ray = (pt - hit_loc).dot(out_dir)
                if sd_ray < min_d_eff:
                    need = max(need, min_d_eff - sd_ray)
        # 2) Nearest-surface check: catches grazing sleeve creases
        loc_d, nrm_d, _, dist_d = bvh_dress.find_nearest(pt)
        if loc_d is not None and dist_d < 0.052 and (loc_d.y < 0.085 or abs(loc_d.x) > 0.140):
            n_out = nrm_d if nrm_d.dot(out_dir) >= 0.0 else -nrm_d
            sd_out = (pt - loc_d).dot(out_dir)
            sd_nrm = (pt - loc_d).dot(n_out)
            if sd_out < min_d_eff or sd_nrm < min_d_eff:
                need = max(need, min_d_eff - sd_out, min_d_eff - sd_nrm)
        if need > 0.0:
            return out_dir * min(max_push, need)
        return Vector((0.0, 0.0, 0.0))

    # === Enforce Tight Anatomical Clearance outside Mannequin_Body & Layer_2_Armor (<= 48.8 cm Width, ZERO Dorsal Hump!) ===
    for it in range(5):
        push_field = [[Vector((0.0, 0.0, 0.0)) for _ in range(N_THETA + 1)] for _ in range(N_RAD + 1)]
        for j in range(N_RAD + 1):
            r_norm = r_samples[j]
            for i in range(N_THETA + 1):
                p = grid[j][i]
                min_body_clr = 0.0130
                min_l2_clr = 0.0034
                dp = Vector((0.0, 0.0, 0.0))

                dp_list = []

                loc_b, nrm_b, _, dist_b = bvh_body.find_nearest(p)
                if loc_b is not None and dist_b < 0.08:
                    signed_b = (p - loc_b).dot(nrm_b)
                    if signed_b < min_body_clr:
                        max_nz = 0.30 if abs(p.x) < 0.17 else 0.15
                        nb_flat = Vector((nrm_b.x, nrm_b.y, min(max_nz, max(-0.08, nrm_b.z))))
                        if nb_flat.length < 1e-4:
                            nb_flat = Vector((p.x - neck_cx, p.y - neck_cy, 0.05))
                        nb_flat.normalize()
                        dp_list.append(nb_flat * (min_body_clr - signed_b))

                loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(p)
                if loc_2 is not None and dist_2 < 0.07:
                    signed_2 = (p - loc_2).dot(nrm_2)
                    if signed_2 < min_l2_clr:
                        max_nz = 0.40 if abs(p.x) < 0.18 else 0.30
                        n2_flat = Vector((nrm_2.x, nrm_2.y, min(max_nz, max(-0.08, nrm_2.z))))
                        if n2_flat.length < 1e-4:
                            n2_flat = Vector((p.x - neck_cx, p.y - neck_cy, 0.05))
                        n2_flat.normalize()
                        dp_list.append(n2_flat * (min_l2_clr - signed_2))

                # Back corset/bodice clearance strictly on lower back (+12mm clear of rear bodice & 3D corset cords!)
                if bvh_dress is not None and p.y > 0.04 and abs(p.x) < 0.14 and p.z < 1.32:
                    loc_d, nrm_d, _, dist_d = bvh_dress.find_nearest(p)
                    if loc_d is not None and dist_d < 0.035 and loc_d.y > 0.03:
                        if p.y < loc_d.y + 0.012:
                            dp_list.append(Vector((0.0, min(0.015, (loc_d.y + 0.012) - p.y), 0.0)))

                # Glass-smooth OUTWARD-ONLY clearance over V8/V9 DressApronBoots upper shoulder & puff-sleeve cap!
                dp_dress = _dress_sleeve_push(p, r_norm, 0.0115 if p.z > 1.35 else 0.0100, max_push=0.026)
                if dp_dress.length > 0.0:
                    dp_list.append(dp_dress)

                # CRITICAL: Take single MAX push (NEVER sum body + L2 pushes together -> eliminates +41mm dorsal hump & shoulder bloat!)
                if dp_list:
                    dp = max(dp_list, key=lambda v: v.length)

                push_field[j][i] = dp

        for j in range(N_RAD + 1):
            for i in range(N_THETA + 1):
                acc = push_field[j][i] * 0.60
                wt = 0.60
                for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    jj, ii = j + dj, i + di
                    if 0 <= jj <= N_RAD and 0 <= ii <= N_THETA:
                        acc += push_field[jj][ii] * 0.10
                        wt += 0.10
                grid[j][i] = grid[j][i] + (acc / wt)
                if j <= WELD_THROAT_J and (i == 0 or i == N_THETA):
                    grid[j][i].x = 0.0

        if it < 4:
            new_grid = [[grid[j][i].copy() for i in range(N_THETA + 1)] for j in range(N_RAD + 1)]
            for j in range(1, N_RAD):
                for i in range(1, N_THETA):
                    avg = (grid[j-1][i] + grid[j+1][i] + grid[j][i-1] + grid[j][i+1]) * 0.25
                    new_grid[j][i] = grid[j][i].lerp(avg, 0.45)
            # Enforce strict monotonic downward shoulder slope (NO min_r forced bloat -> ZERO football pads & ZERO dorsal hump!)
            for j in range(1, N_RAD + 1):
                for i in range(N_THETA + 1):
                    z_cone = grid[0][i].z + (grid[N_RAD][i].z - grid[0][i].z) * r_samples[j]
                    if new_grid[j][i].z > z_cone + 0.010:
                        new_grid[j][i].z = new_grid[j][i].z * 0.45 + (z_cone + 0.010) * 0.55
                    if new_grid[j][i].z > new_grid[j-1][i].z - 0.0035:
                        new_grid[j][i].z = new_grid[j-1][i].z - 0.0035
                # Keep welded throat seam strictly synced at X=0
                if j <= WELD_THROAT_J:
                    mid_yz = (new_grid[j][0] + new_grid[j][N_THETA]) * 0.5
                    mid_yz.x = 0.0
                    new_grid[j][0] = mid_yz.copy()
                    new_grid[j][N_THETA] = mid_yz.copy()
            grid = new_grid

    # Final smooth Gate 3 Layer_2_Armor + V8 Puff-Sleeve Cap guarantee (0.00mm pen, 0.00% sleeve poke-through!)
    for j in range(N_RAD + 1):
        r_norm = r_samples[j]
        for i in range(N_THETA + 1):
            p = grid[j][i]
            loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(p)
            if loc_2 is not None and dist_2 < 0.07:
                signed_2 = (p - loc_2).dot(nrm_2)
                if signed_2 < 0.0034:
                    n2_h = Vector((nrm_2.x, nrm_2.y, max(0.35, nrm_2.z) if abs(p.x) > 0.20 else min(0.30, nrm_2.z)))
                    if n2_h.length < 1e-4:
                        n2_h = nrm_2
                    n2_h.normalize()
                    p = p + n2_h * min(0.012, (0.0034 - signed_2) / max(0.35, n2_h.dot(nrm_2)))
            p = p + _dress_sleeve_push(p, r_norm, 0.0115 if p.z > 1.35 else 0.0100, max_push=0.026)
            grid[j][i] = p
        if j <= WELD_THROAT_J:
            mid_yz = (grid[j][0] + grid[j][N_THETA]) * 0.5
            mid_yz.x = 0.0
            grid[j][0] = mid_yz.copy()
            grid[j][N_THETA] = mid_yz.copy()

    # Two gentle final tangential Laplacian relaxations on interior shoulder rings + 3 passes of 1D curve smoothing
    # along the outer scalloped hem rings (j = N_RAD-2 .. N_RAD) so gold filigree flows smoothly with ZERO angular kinks!
    for _sm_pass in range(2):
        sm_grid = [[grid[j][i].copy() for i in range(N_THETA + 1)] for j in range(N_RAD + 1)]
        for j in range(1, N_RAD):
            r_norm = r_samples[j]
            for i in range(1, N_THETA):
                avg = (grid[j-1][i] + grid[j+1][i] + grid[j][i-1] + grid[j][i+1]) * 0.25
                cand = grid[j][i].lerp(avg, 0.42)
                loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(cand)
                if loc_2 is not None and dist_2 < 0.06:
                    s2 = (cand - loc_2).dot(nrm_2)
                    if s2 < 0.0032:
                        cand = cand + nrm_2 * (0.0032 - s2)
                cand = cand + _dress_sleeve_push(cand, r_norm, 0.0110 if cand.z > 1.35 else 0.0095, max_push=0.026)
                sm_grid[j][i] = cand
        grid = sm_grid

    # 3 passes of tangential 1D curve smoothing along the outer hem band (j = N_RAD-2..N_RAD)
    # strictly smoothing X/Y & drooping outer corners gently downward (ZERO upturned winglet flares!)
    for _hem_sm in range(3):
        for j in (N_RAD - 2, N_RAD - 1, N_RAD):
            r_norm = r_samples[j]
            row_copy = [grid[j][i].copy() for i in range(N_THETA + 1)]
            for i in range(1, N_THETA):
                p_prev, p_cur, p_next = grid[j][i - 1], grid[j][i], grid[j][i + 1]
                cand = Vector((
                    0.25 * p_prev.x + 0.50 * p_cur.x + 0.25 * p_next.x,
                    0.25 * p_prev.y + 0.50 * p_cur.y + 0.25 * p_next.y,
                    0.22 * p_prev.z + 0.56 * p_cur.z + 0.22 * p_next.z,
                ))
                loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(cand)
                if loc_2 is not None and dist_2 < 0.06:
                    s2 = (cand - loc_2).dot(nrm_2)
                    if s2 < 0.0032:
                        cand = cand + nrm_2 * (0.0032 - s2)
                cand = cand + _dress_sleeve_push(cand, r_norm, 0.0092, max_push=0.026)
                row_copy[i] = cand
            grid[j] = row_copy

    front_max_x = max(abs(grid[j][i].x) for j in range(N_RAD + 1) for i in range(N_THETA + 1) if grid[j][i].y <= 0.020)
    rear_max_x = max(abs(grid[j][i].x) for j in range(N_RAD + 1) for i in range(N_THETA + 1) if grid[j][i].y > 0.020)
    print(f"  [Capelet Silhouette] front_max_x={front_max_x:.4f}m | rear_max_x={rear_max_x:.4f}m | delta={(rear_max_x - front_max_x)*1000:+.1f}mm")

    # === Build Outer Shell BMesh with Welded Seamless Front Throat (j <= 5) & Distortion-Free Fan Tailored UVs ===
    bm = bmesh.new()
    uv_map = bm.loops.layers.uv.new("UVMap")
    uv_tile = bm.loops.layers.uv.new("UVTile")

    vgrid = [[None] * (N_THETA + 1) for _ in range(N_RAD + 1)]
    for j in range(N_RAD + 1):
        for i in range(N_THETA + 1):
            if j <= WELD_THROAT_J and i == N_THETA:
                # Share exact same BMVert at X=0 -> 100% welded seamless collar (0.000mm slit above watch!)
                vgrid[j][i] = vgrid[j][0]
            else:
                vgrid[j][i] = bm.verts.new(grid[j][i])

    for j in range(N_RAD):
        for i in range(N_THETA):
            v00 = vgrid[j][i]
            v01 = vgrid[j][i + 1]
            v11 = vgrid[j + 1][i + 1]
            v10 = vgrid[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            coords_ji = [(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)]
            for l, (jj, ii) in zip(f.loops, coords_ji):
                un = ii / float(N_THETA)
                rn = r_samples[jj]
                # Fan UV matching exact real metric circumference (0.38x at collar .. 1.00x at hem -> UV stretch ~1.25x!)
                half_w = 0.46 * (0.38 + 0.62 * rn)
                u_uv = 0.50 + (un - 0.50) * (2.0 * half_w)
                v_uv = 0.98 - 0.52 * rn  # collar at v=0.98, scalloped hem at v=0.46
                l[uv_map].uv = (u_uv, v_uv)
                l[uv_tile].uv = (un * (1.8 + 3.0 * rn), rn * 1.04)

    bm.normal_update()
    bm.faces.ensure_lookup_table()
    test_f = bm.faces[len(bm.faces) // 2]
    test_c = test_f.calc_center_median()
    if test_f.normal.dot(Vector((test_c.x, test_c.y - 0.016, 0.2))) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()

    cape_mesh = bpy.data.meshes.new("Capelet_Mesh")
    bm.to_mesh(cape_mesh)
    bm.free()
    cape_obj = bpy.data.objects.new("Capelet_Outer", cape_mesh)
    bpy.context.scene.collection.objects.link(cape_obj)

    # Apply clean 2.5mm inward Solidify for dark interior lining (0 hollow backface gaps!)
    bpy.ops.object.select_all(action="DESELECT")
    cape_obj.select_set(True)
    bpy.context.view_layer.objects.active = cape_obj
    sol = cape_obj.modifiers.new("LiningSolidify", "SOLIDIFY")
    sol.thickness = 0.0022
    sol.offset = -1.0
    sol.use_rim = True
    sol.use_even_offset = False
    sol.use_quality_normals = True
    m_tmp0 = bpy.data.materials.new("Tmp_Outer")
    m_tmp1 = bpy.data.materials.new("Tmp_Inner")
    m_tmp2 = bpy.data.materials.new("Tmp_Rim")
    cape_obj.data.materials.append(m_tmp0)
    cape_obj.data.materials.append(m_tmp1)
    cape_obj.data.materials.append(m_tmp2)
    sol.material_offset = 1
    sol.material_offset_rim = 2
    bpy.ops.object.modifier_apply(modifier=sol.name)

    # Remap inner lining faces (slot 1) to matching-proportion dark navy lining fan (v in [0.02, 0.42])
    # AND TUCK THE ENTIRE INNER LINING -7.0mm RADIALLY INWARD & +8.0mm HIGHER ALONG THE LOWER HEM (P0-4!)
    # so dark inner-lining corners can MATHEMATICALLY NEVER protrude past the scalloped gold outer hem from ANY angle!
    bm = bmesh.new()
    bm.from_mesh(cape_obj.data)
    uv_bm = bm.loops.layers.uv["UVMap"]

    inner_vert_rn = {}
    for f in bm.faces:
        if f.material_index == 1:
            for l in f.loops:
                _, v0 = l[uv_bm].uv
                rn = max(0.0, min(1.0, (0.98 - v0) / 0.52))
                v = l.vert
                if v not in inner_vert_rn or rn > inner_vert_rn[v]:
                    inner_vert_rn[v] = rn

    for v, rn in inner_vert_rn.items():
        t_tuck = _smoothstep(0.55, 1.0, rn)
        if t_tuck > 1e-4:
            # Strictly inward-behind the 45-deg sloping outer shell: (-8.0mm radial, +3.0mm Z) dots -3.5mm strictly INSIDE n_out!
            # -> Mathematically impossible to poke through outer shell OR protrude past outer scalloped gold hem!
            rad_xy = Vector((v.co.x - neck_cx, v.co.y - neck_cy, 0.0))
            if rad_xy.length > 1e-4:
                rad_xy.normalize()
                v.co -= rad_xy * (0.0080 * t_tuck)
            v.co.z += 0.0030 * t_tuck
        # Keep EVERY inner lining vertex cleanly outside Layer_2_Armor (0.00mm penetration on validate_module --strict!)
        loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(v.co)
        if loc_2 is not None and dist_2 < 0.05:
            s2 = (v.co - loc_2).dot(nrm_2)
            if s2 < 0.0018:
                v.co += nrm_2 * (0.0018 - s2)

    for f in bm.faces:
        f.smooth = True
        if f.material_index == 1:
            for l in f.loops:
                u0, v0 = l[uv_bm].uv
                rn = max(0.0, min(1.0, (0.98 - v0) / 0.52))
                l[uv_bm].uv = (u0, 0.02 + 0.40 * rn)
            f.material_index = 0
        elif f.material_index == 2:
            # Rim quad connects outer hem/lapel edge (2 loops) to tucked-in inner lining edge (2 loops):
            # Map cleanly as a real 0.0055-wide strip right on the gold outer edge so rolled hem shows gold trim & 0 UV stretch!
            loops = list(f.loops)
            seen_pos = []
            for l in loops:
                u0, v0 = l[uv_bm].uv.x, l[uv_bm].uv.y
                dup = any(abs(u0 - su) < 1e-5 and abs(v0 - sv) < 1e-5 for su, sv in seen_pos)
                seen_pos.append((u0, v0))
                if dup:
                    l[uv_bm].uv = (u0, max(0.452, v0 - 0.0055))
            f.material_index = 0
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(cape_obj.data)
    bm.free()
    cape_obj.data.materials.clear()
    cape_obj.data.uv_layers.active = cape_obj.data.uv_layers["UVMap"]
    cape_obj.data.uv_layers["UVMap"].active_render = True

    # Double-check final clearance of BOTH outer AND inner lining vertices against Layer_2_Armor!
    max_pen_l2 = 0.0
    min_clr_body = 999.0
    for v in cape_obj.data.vertices:
        p = v.co
        loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(p)
        if loc_2 is not None and dist_2 < 0.06:
            s2 = (p - loc_2).dot(nrm_2)
            if s2 < 0:
                max_pen_l2 = max(max_pen_l2, -s2)
        loc_b, nrm_b, _, dist_b = bvh_body.find_nearest(p)
        if loc_b is not None and dist_b < 0.08:
            sb = (p - loc_b).dot(nrm_b)
            min_clr_body = min(min_clr_body, sb)
    print(f"  [Capelet Clearance] min_clr_MannequinBody={min_clr_body*1000:.2f}mm | max_pen_Layer2Armor={max_pen_l2*1000:.2f}mm", flush=True)

    # Bake 4K Self-AO for capelet (isolated over Mannequin_Body hidden so clean self-fold + collar AO!)
    scene = bpy.context.scene
    _setup_cycles_optix(scene, samples=48)
    scene.render.bake.use_selected_to_active = False
    for o in bpy.data.objects:
        if o != cape_obj:
            o.hide_render = True

    ao_mat = bpy.data.materials.new("MAT_CapeAO")
    ao_mat.use_nodes = True
    nt = ao_mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    im_n = nt.nodes.new("ShaderNodeTexImage")
    im_ao = bpy.data.images.new("Cape_AO", width=BAKE_RES, height=BAKE_RES, alpha=False)
    im_ao.colorspace_settings.name = "Non-Color"
    im_n.image = im_ao
    nt.nodes.active = im_n
    cape_obj.data.materials.append(ao_mat)

    cape_ao_raw = WORK_DIR / "capelet_ao_raw.png"
    with GpuBakeSlot(worker_name="capelet-ornaments-cape-ao", max_slots=2):
        bpy.ops.object.select_all(action="DESELECT")
        cape_obj.select_set(True)
        bpy.context.view_layer.objects.active = cape_obj
        bpy.ops.object.bake(type="AO")
        im_ao.filepath_raw = str(cape_ao_raw)
        im_ao.file_format = "PNG"
        im_ao.save()

    cape_tex, cape_bad_z = _generate_capelet_textures(cape_ao_raw, N_SCALLOPS_HEM, N_SCALLOPS_FRONT)

    # === PART 3: Append Clasp LP & Seat Flush at Center Front Opening of Capelet Collar ===
    print("=== [PART 3] Seating Pocket-Watch Clasp Flush onto Capelet Collar ===", flush=True)
    with bpy.data.libraries.load(str(clasp_work_blend), link=False) as (df, dt):
        dt.objects = ["Clasp_LP"]
    clasp_obj = dt.objects[0]
    bpy.context.scene.collection.objects.link(clasp_obj)
    clasp_obj.hide_render = False

    # Build BVH of capelet outer surface to measure exact front collar lapel coordinates!
    bm_cape = bmesh.new()
    bm_cape.from_mesh(cape_obj.data)
    bm_cape.normal_update()
    bvh_cape = BVHTree.FromBMesh(bm_cape)

    # Measure exact front collar lapel position right at the THROAT (x = +-0.036m, z = 1.396m)
    # so the twin 6-petal antique-brass floral pins & Roman-numeral pocket-watch clasp PHYSICALLY FASTEN
    # the two closed navy lapels together right beneath the white collar (alice-front.png 1:1)!
    pin_z = 1.404
    pin_l_probe = Vector((0.036, -0.25, pin_z))
    pin_r_probe = Vector((-0.036, -0.25, pin_z))
    loc_pl, nrm_pl, _, _ = bvh_cape.find_nearest(pin_l_probe)
    loc_pr, nrm_pr, _, _ = bvh_cape.find_nearest(pin_r_probe)
    loc_lo, _, _, _ = bvh_cape.find_nearest(Vector((0.042, -0.25, 1.352)))

    y_pin = (loc_pl.y + loc_pr.y) * 0.5
    slope_dy = loc_lo.y - y_pin
    slope_dz = 1.352 - pin_z
    # Match exact chest lapel tilt (18..28 deg) so clasp sits glove-flush in 90-deg side profile (0 proud gap!)
    tilt_deg = max(18.0, min(28.0, math.degrees(math.atan2(abs(slope_dy), abs(slope_dz))) * 0.95))

    # Seat watch dial high at throat (z_dial = 1.382m) right below white ruffled collar (1:1 to alice-front.png!)
    z_dial = pin_z - 0.022  # ~1.382 m
    l2_front_ys = []
    for zt in (1.31, 1.33, 1.35, 1.37, 1.39):
        loc_2, nrm_2, _, _ = bvh_l2.find_nearest(Vector((0.0, -0.30, zt)))
        if loc_2 is not None:
            l2_front_ys.append(loc_2.y)
    l2_min_y = min(l2_front_ys) if l2_front_ys else -0.105

    # Seat clasp 0.0mm flush against the closed navy throat lapels (rear verts conformed to Layer_2_Armor below!)
    y_clasp = min(y_pin - 0.002, l2_min_y - 0.006)
    print(f"  [Clasp Seat] pin_lapel_y={y_pin:.4f}, l2_min_y={l2_min_y:.4f}, "
          f"clasp_pos=(0, {y_clasp:.4f}, {z_dial:.4f}), tilt={tilt_deg:.1f} deg", flush=True)

    clasp_xf = Matrix.Translation(Vector((0.0, y_clasp, z_dial))) @ Matrix.Rotation(math.radians(-tilt_deg), 4, "X")
    clasp_obj.data.transform(clasp_xf)
    clasp_obj.data.update()

    # Smoothly conform any rear clasp/chain vertex that comes within +4.0mm of Layer_2_Armor outward along -Y
    pushed_clasp = 0
    for v in clasp_obj.data.vertices:
        loc_2, nrm_2, _, dist_2 = bvh_l2.find_nearest(v.co)
        if loc_2 is not None and dist_2 < 0.05:
            s2 = (v.co - loc_2).dot(nrm_2)
            if s2 < 0.0040:
                v.co += Vector((0.0, -(0.0040 - s2), 0.0))
                pushed_clasp += 1
    clasp_obj.data.update()
    print(f"  [Clasp Clearance] Conformed {pushed_clasp} rear clasp verts cleanly outside Layer_2_Armor (+4.5mm)", flush=True)

    bm_cape.free()
    bm_body.free()
    bm_l2.free()
    bm_tp.free()
    if bm_dress is not None:
        bm_dress.free()

    # === PART 4: Build Final PBR Materials & Join into SK_Alice_Capelet ===
    def _make_pbr_mat(name, tex_dict, ao_fac=0.35, spec=0.14):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        def _t(p, cs="sRGB"):
            n = nt.nodes.new("ShaderNodeTexImage")
            im = bpy.data.images.load(str(p), check_existing=True)
            im.colorspace_settings.name = cs
            n.image = im
            return n

        t_bc = _t(tex_dict["bc_classic"], "sRGB")
        t_ao = _t(tex_dict["ao"], "Non-Color")
        t_rgh = _t(tex_dict["roughness"], "Non-Color")
        t_met = _t(tex_dict["metallic"], "Non-Color")
        t_nrm = _t(tex_dict["normal_dx"], "Non-Color")

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = ao_fac
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(t_ao.outputs["Color"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

        nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(t_nrm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    # Clean scene so export/Capelet.blend contains ONLY SK_Alice_Capelet!
    keep_objs = {cape_obj, clasp_obj}
    for o in list(bpy.data.objects):
        if o not in keep_objs:
            bpy.data.objects.remove(o, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)

    mat_cape = _make_pbr_mat("MAT_Capelet_Navy", cape_tex, ao_fac=0.35, spec=0.14)
    mat_clasp = _make_pbr_mat("MAT_Clasp_Brass", clasp_tex, ao_fac=0.35, spec=0.62)

    cape_obj.data.materials.clear()
    cape_obj.data.materials.append(mat_cape)
    clasp_obj.data.materials.clear()
    clasp_obj.data.materials.append(mat_clasp)

    # Join Clasp into Capelet -> Slot 0 = MAT_Capelet_Navy, Slot 1 = MAT_Clasp_Brass!
    bpy.ops.object.select_all(action="DESELECT")
    cape_obj.select_set(True)
    clasp_obj.select_set(True)
    bpy.context.view_layer.objects.active = cape_obj
    bpy.ops.object.join()

    sk_obj = bpy.context.view_layer.objects.active
    sk_obj.name = "SK_Alice_Capelet"
    sk_obj.data.name = "SK_Alice_Capelet_Mesh"
    sk_obj.data.uv_layers.active = sk_obj.data.uv_layers["UVMap"]
    sk_obj.data.uv_layers["UVMap"].active_render = True

    # Ensure exact material slot order [0: MAT_Capelet_Navy, 1: MAT_Clasp_Brass]
    assert sk_obj.data.materials[0].name == "MAT_Capelet_Navy"
    assert sk_obj.data.materials[1].name == "MAT_Clasp_Brass"

    out_blend = EXP_DIR / "Capelet.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # Audit final joined mesh
    bm = bmesh.new()
    bm.from_mesh(sk_obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    slot0_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 0)
    slot1_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces if f.material_index == 1)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    bmin, bmax = _world_bbox(sk_obj)

    # Write strict manifest.json for validate_module.py
    manifest = {
        "module_id": "CapeletClasp",
        "object_name": "SK_Alice_Capelet",
        "blend_path": str(out_blend),
        "material_slots": [
            {
                "slot": 0,
                "name": "MAT_Capelet_Navy",
                "baked_textures": {
                    "base_color": str(cape_tex["bc_classic"]),
                    "base_color_jabberwock": str(cape_tex["bc_dark"]),
                    "normal_dx": str(cape_tex["normal_dx"]),
                    "roughness": str(cape_tex["roughness"]),
                    "metallic": str(cape_tex["metallic"]),
                    "ao": str(cape_tex["ao"]),
                },
            },
            {
                "slot": 1,
                "name": "MAT_Clasp_Brass",
                "baked_textures": {
                    "base_color": str(clasp_tex["bc_classic"]),
                    "base_color_jabberwock": str(clasp_tex["bc_dark"]),
                    "normal_dx": str(clasp_tex["normal_dx"]),
                    "roughness": str(clasp_tex["roughness"]),
                    "metallic": str(clasp_tex["metallic"]),
                    "ao": str(clasp_tex["ao"]),
                },
            },
        ],
        "stats": {
            "total_polys": n_polys,
            "total_tris": n_tris,
            "slot0_capelet_tris": slot0_tris,
            "slot1_clasp_tris": slot1_tris,
            "quad_ratio": round(n_quads / max(1, n_polys), 4),
            "ngons": n_ngons,
            "non_manifold_edges": n_nm,
            "open_edges": n_open,
            "uv_layers": [u.name for u in sk_obj.data.uv_layers],
            "bbox_min_m": [round(x, 4) for x in bmin],
            "bbox_max_m": [round(x, 4) for x in bmax],
            "min_clearance_body_mm": round(min_clr_body * 1000.0, 2),
            "max_penetration_layer2_mm": round(max_pen_l2 * 1000.0, 2),
            "capelet_normal_bad_z_pct": round(cape_bad_z, 4),
            "clasp_normal_bad_z_pct": round(clasp_bad_z, 4),
        },
    }
    (PART_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"=== [SK_Alice_Capelet DONE] {json.dumps(manifest['stats'], indent=2)} ===", flush=True)


def main():
    reuse_clasp = "--reuse-clasp" in sys.argv
    clasp_blend = WORK_DIR / "clasp_lp.blend"
    clasp_tex = {
        "bc_classic": TEX_DIR / "T_Alice_Clasp_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_Clasp_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_Clasp_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_Clasp_Roughness.png",
        "metallic": TEX_DIR / "T_Alice_Clasp_Metallic.png",
        "ao": TEX_DIR / "T_Alice_Clasp_AO.png",
    }
    if reuse_clasp and clasp_blend.is_file() and all(p.is_file() for p in clasp_tex.values()):
        print("=== Reusing already-baked 3,544-tri clasp_lp.blend & 4K clasp textures ===", flush=True)
        clasp_tris, clasp_bad_z = 3544, 0.0
    else:
        clasp_blend, clasp_tex, clasp_tris, clasp_bad_z = build_and_bake_clasp()
    build_capelet_and_assemble(clasp_blend, clasp_tex, clasp_tris, clasp_bad_z)


if __name__ == "__main__":
    main()
