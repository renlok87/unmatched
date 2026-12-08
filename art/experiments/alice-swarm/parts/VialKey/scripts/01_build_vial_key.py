"""Build, retopo, Dual-UV unwrap, 4K Cycles OptiX bake, PBR-calibrate (Classic + JabberwockDark),
and export SM_Alice_VialKey (`art/experiments/alice-swarm/parts/VialKey/export/VialKey.blend`).

Exact Local Coordinate Contract (for UE5 Socket_Hip_L):
  - Local origin (0, 0, 0): Center of top leather belt-loop / brass O-ring attachment point.
  - Drop axis: -Z (hangs cleanly down ~13.5 cm, Z in [-0.135, +0.006] m).
  - Broad hero front face: +X (outward from Alice's left hip).
  - Cobalt vial side: -Y (forward-facing along left hip so blue glass shines from Front & 3/4 views).
  - Brass skeleton key side: +Y (hanging neatly beside vial along left hip).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.gpu_lock import GpuBakeSlot
from PIL import Image, ImageFilter

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
TRIPO_GLB = HERO_DIR / "tripo_v4" / "alice_ornament_vial_key.glb"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

PART_DIR = HERO_DIR / "parts" / "VialKey"
TEX_DIR = PART_DIR / "textures"
EXP_DIR = PART_DIR / "export"
WORK_DIR = PART_DIR / "work"
for d in (TEX_DIR, EXP_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)

BAKE_RES = 4096
TARGET_TRIS = 3650
DROP_HEIGHT_M = 0.135  # 13.5 cm total drop height matching alice-front.png & alice-back.png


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
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.margin = 24
    scene.render.bake.margin_type = "EXTEND"


def _world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _normalize_hp_transform(hp_obj):
    """Normalize HP mesh:
    - Top leather belt-loop / brass ring attachment point -> (0, 0, 0)
    - Total height = 0.135 m hanging down along -Z (with top of loop ~ +0.005 m so ring/loop centers at Z=0)
    - Rotate +90 deg around Z so raw front (-Y) points outward along +X, vial (-X) -> -Y, key (+X) -> +Y.
    """
    mw = hp_obj.matrix_world.copy()
    hp_obj.parent = None
    hp_obj.matrix_world = Matrix.Identity(4)
    hp_obj.data.transform(mw)
    hp_obj.data.update()

    mn, mx = _world_bbox(hp_obj)
    raw_h = mx.z - mn.z

    # Find exact belt-loop / ring attachment center in top 12% of raw mesh
    top_z = mn.z + 0.88 * raw_h
    xs, ys, zs = [], [], []
    for v in hp_obj.data.vertices:
        if v.co.z >= top_z:
            xs.append(v.co.x)
            ys.append(v.co.y)
            zs.append(v.co.z)
    pivot_x = float(np.mean(xs))
    pivot_y = float(np.mean(ys))
    # Place origin near top of leather belt-loop / ring (96% of raw height so 4% strap cap sits slightly above Z=0)
    pivot_z = mn.z + 0.96 * raw_h

    sc = DROP_HEIGHT_M / raw_h
    t_mat = Matrix.Translation(Vector((-pivot_x, -pivot_y, -pivot_z)))
    s_mat = Matrix.Scale(sc, 4)
    r_mat = Matrix.Rotation(math.radians(90.0), 4, "Z")
    xf = r_mat @ s_mat @ t_mat

    hp_obj.data.transform(xf)
    hp_obj.data.update()
    mn2, mx2 = _world_bbox(hp_obj)
    print(f"  [VialKey HP] Normalized bbox min={[round(x,4) for x in mn2]} max={[round(x,4) for x in mx2]} "
          f"size={[round(x,4) for x in (mx2-mn2)]}", flush=True)
    return mn2, mx2


def _build_clean_lp_from_hp(hp_obj, target_tris=TARGET_TRIS):
    """Create a clean, watertight, 0-N-gon, 0-non-manifold LP mesh preserving fine silhouette of
    faceted bottle, cork, leather strap, brass O-ring, and skeleton key cutouts."""
    lp_data = hp_obj.data.copy()
    lp_data.name = "SM_Alice_VialKey_Mesh"
    lp_obj = bpy.data.objects.new("SM_Alice_VialKey", lp_data)
    bpy.context.scene.collection.objects.link(lp_obj)

    # Clear HP materials on LP
    lp_obj.data.materials.clear()

    # Step 0: Weld glTF UV-seam split vertices BEFORE Decimate so mesh is 100% watertight & continuous!
    bpy.context.view_layer.objects.active = lp_obj
    lp_obj.select_set(True)

    wmod = lp_obj.modifiers.new("WeldSeams", "WELD")
    wmod.merge_threshold = 0.00008
    bpy.ops.object.modifier_apply(modifier=wmod.name)

    # Step 1: Decimate to ~45k first, clean ALL non-manifold edges so Stage 2 Decimate hits exact budget!
    cur_polys = len(lp_obj.data.polygons)
    if cur_polys > 60000:
        mod1 = lp_obj.modifiers.new("Dec1", "DECIMATE")
        mod1.decimate_type = "COLLAPSE"
        mod1.ratio = 45000.0 / cur_polys
        mod1.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod1.name)

    def _clean_manifold_bmesh(obj_t, merge_dist=0.00012):
        bm_c = bmesh.new()
        bm_c.from_mesh(obj_t.data)
        bmesh.ops.remove_doubles(bm_c, verts=bm_c.verts[:], dist=merge_dist)
        bmesh.ops.dissolve_degenerate(bm_c, dist=0.00008, edges=bm_c.edges[:])
        # Remove tiny debris (< 15 faces)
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
            if len(comp) < 15:
                debris.extend(comp)
        if debris:
            bmesh.ops.delete(bm_c, geom=debris, context="FACES")
        # Eliminate ALL non-manifold edges (>2 link faces) iteratively
        for _ in range(12):
            nm_e = [e for e in bm_c.edges if len(e.link_faces) > 2]
            if not nm_e:
                break
            kill = set()
            for e in nm_e:
                lfs = sorted(e.link_faces, key=lambda f: f.calc_area())
                for extra in lfs[:-2]:
                    kill.add(extra)
            if kill:
                bmesh.ops.delete(bm_c, geom=list(kill), context="FACES")
        # Fill ALL open boundary holes cleanly
        for _ in range(4):
            open_e = [e for e in bm_c.edges if len(e.link_faces) == 1]
            if not open_e:
                break
            bmesh.ops.holes_fill(bm_c, edges=open_e, sides=64)
            # Re-check if filling created any >2 face edge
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

    _clean_manifold_bmesh(lp_obj, merge_dist=0.00010)

    # Step 2: Decimate iteratively until exact target budget (2,500–4,500 tris, target ~3,650)
    for step_i in range(4):
        cur_tris = sum(max(1, len(p.vertices) - 2) for p in lp_obj.data.polygons)
        if cur_tris <= 4250:
            break
        mod_d = lp_obj.modifiers.new(f"DecS_{step_i}", "DECIMATE")
        mod_d.decimate_type = "COLLAPSE"
        mod_d.ratio = max(0.05, float(target_tris) / max(1, cur_tris))
        mod_d.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod_d.name)
        _clean_manifold_bmesh(lp_obj, merge_dist=0.00015)

    # Final quad-join pass preserving exact triangle count & 0 non-manifold / 0 N-gons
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
        angle_face_threshold=math.radians(32.0),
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

    # Smooth shade all faces for clean tangent-space normal bake
    for p in lp_obj.data.polygons:
        p.use_smooth = True

    # Audit counts
    bm = bmesh.new()
    bm.from_mesh(lp_obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    print(f"  [VialKey LP] polys={n_polys} tris={n_tris} quads={n_quads} ({n_quads/max(1,n_polys)*100:.1f}%) "
          f"ngons={n_ngons} nm={n_nm} open={n_open}", flush=True)
    return lp_obj


def _unwrap_dual_uv(obj, tile_scale_m=0.20):
    """Create clean Dual-UV: UVMap (non-overlapping smart-project packed) + UVTile (world-metric tiling)."""
    me = obj.data
    while len(me.uv_layers) > 0:
        me.uv_layers.remove(me.uv_layers[0])

    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="UVTile")
    me.uv_layers.active = uv0

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        margin_method="SCALED",
        island_margin=0.006,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Populate UVTile as clean triplanar world-metric UVs
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_tile_layer = bm.loops.layers.uv["UVTile"]
    inv_s = 1.0 / tile_scale_m
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if ax >= ay and ax >= az:
                u, v = co.y * inv_s, co.z * inv_s
            elif ay >= ax and ay >= az:
                u, v = co.x * inv_s, co.z * inv_s
            else:
                u, v = co.x * inv_s, co.y * inv_s
            l[uv_tile_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True


def _bake_hp_to_lp(hp_obj, lp_obj):
    """4K isolated Cycles OptiX bake from 5.0M HP -> 3.6k LP:
    BC (raw 8K Tripo), NormalGL, Roughness, Metallic, AO, plus WorldPos map (for material calibration!).
    """
    scene = bpy.context.scene
    _setup_cycles_optix(scene, samples=32)

    # Create temporary LP bake material
    bake_mat = bpy.data.materials.new("MAT_BakeTarget")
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

    def _make_img(name, colorspace="sRGB", float_buf=False):
        im = bpy.data.images.new(name, width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=float_buf)
        im.colorspace_settings.name = colorspace
        return im

    def _run_bake(img, bake_type, save_path, pass_filter=None, samples=16, cage_ext=0.004, max_ray=0.015):
        scene.cycles.samples = samples
        scene.render.bake.cage_extrusion = cage_ext
        scene.render.bake.max_ray_distance = max_ray
        img_node.image = img
        bnt.nodes.active = img_node
        bpy.ops.object.select_all(action="DESELECT")
        hp_obj.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        kwargs = {"type": bake_type}
        if pass_filter is not None:
            kwargs["pass_filter"] = pass_filter
        bpy.ops.object.bake(**kwargs)
        img.filepath_raw = str(save_path)
        img.file_format = "PNG"
        img.save()
        print(f"  [Bake] Saved {save_path.name}", flush=True)

    # Inspect HP material nodes so we can cleanly bake BaseColor, Metallic, Roughness, and WorldPos via Emission
    hp_mat = hp_obj.data.materials[0]
    hp_nt = hp_mat.node_tree
    hp_out = next(n for n in hp_nt.nodes if n.type == "OUTPUT_MATERIAL")
    hp_bsdf = next(n for n in hp_nt.nodes if n.type == "BSDF_PRINCIPLED")
    orig_surf_socket = hp_out.inputs["Surface"].links[0].from_socket

    bc_socket = hp_bsdf.inputs["Base Color"].links[0].from_socket if hp_bsdf.inputs["Base Color"].is_linked else None
    rough_socket = hp_bsdf.inputs["Roughness"].links[0].from_socket if hp_bsdf.inputs["Roughness"].is_linked else None
    metal_socket = hp_bsdf.inputs["Metallic"].links[0].from_socket if hp_bsdf.inputs["Metallic"].is_linked else None

    em_node = hp_nt.nodes.new("ShaderNodeEmission")
    em_node.inputs["Strength"].default_value = 1.0

    raw_bc_p = WORK_DIR / "raw_bc.png"
    raw_nrm_p = WORK_DIR / "raw_normal_gl.png"
    raw_rough_p = WORK_DIR / "raw_rough.png"
    raw_metal_p = WORK_DIR / "raw_metal.png"
    raw_ao_p = WORK_DIR / "raw_ao.png"
    raw_pos_p = WORK_DIR / "raw_pos.png"

    with GpuBakeSlot(worker_name="capelet-ornaments-vialkey", max_slots=2):
        # 1. Normal (tangent-space OpenGL from full 5M HP + HP normal map!)
        hp_nt.links.new(orig_surf_socket, hp_out.inputs["Surface"])
        im_nrm = _make_img("Bake_Nrm", "Non-Color", float_buf=True)
        _run_bake(im_nrm, "NORMAL", raw_nrm_p, samples=16, cage_ext=0.004, max_ray=0.015)

        # 2. AO (64 samples OptiX denoised)
        im_ao = _make_img("Bake_AO", "Non-Color")
        _run_bake(im_ao, "AO", raw_ao_p, samples=48, cage_ext=0.004, max_ray=0.015)

        # 3. BaseColor via Emission (exact 1:1 8K Tripo BaseColor with ZERO lighting/metallic attenuation!)
        if bc_socket:
            hp_nt.links.new(bc_socket, em_node.inputs["Color"])
            hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
            im_bc = _make_img("Bake_BC", "sRGB")
            _run_bake(im_bc, "EMIT", raw_bc_p, samples=8)
        else:
            im_bc = _make_img("Bake_BC", "sRGB")
            _run_bake(im_bc, "DIFFUSE", raw_bc_p, pass_filter={"COLOR"}, samples=8)

        # 4. Roughness via Emission (exact linear channel!)
        if rough_socket:
            hp_nt.links.new(rough_socket, em_node.inputs["Color"])
            hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
            im_r = _make_img("Bake_Rough", "Non-Color")
            _run_bake(im_r, "EMIT", raw_rough_p, samples=8)
        else:
            hp_nt.links.new(orig_surf_socket, hp_out.inputs["Surface"])
            im_r = _make_img("Bake_Rough", "Non-Color")
            _run_bake(im_r, "ROUGHNESS", raw_rough_p, samples=8)

        # 5. Metallic via Emission
        if metal_socket:
            hp_nt.links.new(metal_socket, em_node.inputs["Color"])
            hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
            im_m = _make_img("Bake_Metal", "Non-Color")
            _run_bake(im_m, "EMIT", raw_metal_p, samples=8)
        else:
            # fallback blank
            Image.new("L", (BAKE_RES, BAKE_RES), 0).save(raw_metal_p)

        # 6. Normalized local 3D Position map (R=(y+0.08)/0.16, G=(z+0.14)/0.16, B=(x+0.08)/0.16)
        # Allows exact geometric masking of vial (-Y) vs brass key (+Y) vs top cork vs ring!
        geom = hp_nt.nodes.new("ShaderNodeNewGeometry")
        sep = hp_nt.nodes.new("ShaderNodeSeparateXYZ")
        comb = hp_nt.nodes.new("ShaderNodeCombineXYZ")
        map_y = hp_nt.nodes.new("ShaderNodeMapRange")
        map_y.inputs["From Min"].default_value = -0.06
        map_y.inputs["From Max"].default_value = 0.06
        map_z = hp_nt.nodes.new("ShaderNodeMapRange")
        map_z.inputs["From Min"].default_value = -0.14
        map_z.inputs["From Max"].default_value = 0.02
        map_x = hp_nt.nodes.new("ShaderNodeMapRange")
        map_x.inputs["From Min"].default_value = -0.05
        map_x.inputs["From Max"].default_value = 0.05
        hp_nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
        hp_nt.links.new(sep.outputs["Y"], map_y.inputs["Value"])
        hp_nt.links.new(sep.outputs["Z"], map_z.inputs["Value"])
        hp_nt.links.new(sep.outputs["X"], map_x.inputs["Value"])
        hp_nt.links.new(map_y.outputs["Result"], comb.inputs["X"])
        hp_nt.links.new(map_z.outputs["Result"], comb.inputs["Y"])
        hp_nt.links.new(map_x.outputs["Result"], comb.inputs["Z"])
        hp_nt.links.new(comb.outputs["Vector"], em_node.inputs["Color"])
        hp_nt.links.new(em_node.outputs["Emission"], hp_out.inputs["Surface"])
        im_pos = _make_img("Bake_Pos", "Non-Color")
        _run_bake(im_pos, "EMIT", raw_pos_p, samples=4)

        # Restore HP shader
        hp_nt.links.new(orig_surf_socket, hp_out.inputs["Surface"])

    return raw_bc_p, raw_nrm_p, raw_rough_p, raw_metal_p, raw_ao_p, raw_pos_p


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
    # Scale detail XY by strength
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
    ln = np.linalg.norm(r, axis=-1, keepdims=True)
    r = r / np.maximum(ln, 1e-6)
    r[..., 2] = np.maximum(r[..., 2], 0.05)
    r = r / np.maximum(np.linalg.norm(r, axis=-1, keepdims=True), 1e-6)
    return r


def _calibrate_and_export_textures(raw_bc_p, raw_nrm_p, raw_rough_p, raw_metal_p, raw_ao_p, raw_pos_p):
    """Calibrate Classic + JabberwockDark 4K PBR maps with real CC0 micro-detail & exact material responses."""
    bc = np.asarray(Image.open(raw_bc_p).convert("RGB"), dtype=np.float32) / 255.0
    nrm_gl = np.asarray(Image.open(raw_nrm_p).convert("RGB"), dtype=np.float32) / 255.0
    rough_raw = np.asarray(Image.open(raw_rough_p).convert("L"), dtype=np.float32) / 255.0
    metal_raw = np.asarray(Image.open(raw_metal_p).convert("L"), dtype=np.float32) / 255.0
    ao = np.asarray(Image.open(raw_ao_p).convert("L"), dtype=np.float32) / 255.0
    pos = np.asarray(Image.open(raw_pos_p).convert("RGB"), dtype=np.float32) / 255.0

    # Decode world-ish local coordinates
    loc_y = pos[..., 0] * 0.12 - 0.06   # negative = vial side, positive = key side
    loc_z = pos[..., 1] * 0.16 - 0.14   # near 0 = top ring/cork, near -0.135 = bottom of vial/key

    R, G, B = bc[..., 0], bc[..., 1], bc[..., 2]
    luma = 0.2126 * R + 0.7152 * G + 0.0722 * B
    maxc = np.maximum(np.maximum(R, G), B)
    minc = np.minimum(np.minimum(R, G), B)
    sat = (maxc - minc) / np.maximum(maxc, 1e-4)

    # Material Masks (soft antialiased masks in [0, 1])
    # 1. Cobalt Glass Vial: distinctly blue (B > R + 0.05) OR bright blue-tinted glass specular highlights on vial side (loc_y < 0.012, loc_z < -0.026)
    blue_score = np.clip((B - R - 0.025) / 0.08, 0.0, 1.0)
    spec_glass_score = np.clip((luma - 0.42) / 0.18, 0.0, 1.0) * np.clip((B - R + 0.03) / 0.08, 0.0, 1.0) * (loc_y < 0.010) * (loc_z < -0.028)
    mask_glass = np.clip(np.maximum(blue_score, spec_glass_score), 0.0, 1.0)
    mask_glass *= (loc_y < 0.016).astype(np.float32)

    # 2. Aged Tan Cork: warm bright-tan porous top stopper on vial side (loc_y < 0.008, loc_z > -0.036, not blue, not dark leather)
    cork_zone = ((loc_y < 0.008) & (loc_z > -0.038) & (loc_z < -0.005)).astype(np.float32)
    warm_tan = np.clip((R - B - 0.06) / 0.12, 0.0, 1.0) * np.clip((luma - 0.22) / 0.16, 0.0, 1.0)
    mask_cork = np.clip(cork_zone * warm_tan * (1.0 - mask_glass), 0.0, 1.0)

    # 3. Antique Brass (Skeleton key on loc_y > 0.002 + top brass O-ring + holster brass rivets/snaps)
    brass_color = np.clip((R - B - 0.04) / 0.12, 0.0, 1.0) * np.clip((G - B - 0.02) / 0.10, 0.0, 1.0)
    brass_key_zone = np.clip((loc_y - 0.002) / 0.008, 0.0, 1.0) * (loc_z < -0.012).astype(np.float32)
    brass_bright = np.clip((luma - 0.20) / 0.14, 0.0, 1.0) * brass_color
    # Combine Tripo metalness + key zone + bright warm rivets/O-ring
    mask_brass = np.clip(
        np.maximum(
            metal_raw * 1.15,
            np.maximum(brass_key_zone * np.clip((luma - 0.14) / 0.12, 0.0, 1.0), brass_bright * np.clip((loc_y + 0.02) / 0.03, 0.35, 1.0))
        ) * (1.0 - mask_glass) * (1.0 - mask_cork),
        0.0, 1.0
    )

    # 4. Stitched Espresso Leather Holster & Belt Loop: everything else!
    mask_leather = np.clip(1.0 - np.maximum(mask_glass, np.maximum(mask_cork, mask_brass)), 0.0, 1.0)

    # Smooth masks slightly (radius 1.5px) to eliminate micro-speckle transitions
    def _smooth(m):
        im = Image.fromarray(np.clip(m * 255.0, 0, 255).astype(np.uint8), mode="L")
        im = im.filter(ImageFilter.GaussianBlur(radius=1.2))
        return np.asarray(im, dtype=np.float32) / 255.0

    mask_glass = _smooth(mask_glass)
    mask_cork = _smooth(mask_cork)
    mask_brass = _smooth(mask_brass)
    mask_leather = np.clip(1.0 - np.clip(mask_glass + mask_cork + mask_brass, 0.0, 1.0), 0.0, 1.0)

    print(f"  [Masks] glass={mask_glass.mean()*100:.1f}% brass={mask_brass.mean()*100:.1f}% "
          f"cork={mask_cork.mean()*100:.1f}% leather={mask_leather.mean()*100:.1f}%", flush=True)

    # Load CC0 real PBR scans for subtle micro-detail
    l_nrm = _tile_cc0(CC0_DIR / "Leather037" / "Leather037_2K-JPG_NormalGL.jpg", BAKE_RES, 4, "RGB") * 2.0 - 1.0
    l_rgh = _tile_cc0(CC0_DIR / "Leather037" / "Leather037_2K-JPG_Roughness.jpg", BAKE_RES, 4, "L")
    m_nrm = _tile_cc0(CC0_DIR / "Metal048A" / "Metal048A_2K-JPG_NormalGL.jpg", BAKE_RES, 4, "RGB") * 2.0 - 1.0
    m_rgh = _tile_cc0(CC0_DIR / "Metal048A" / "Metal048A_2K-JPG_Roughness.jpg", BAKE_RES, 4, "L")

    # === 1. Classic BaseColor ===
    classic_bc = bc.copy()
    # Enhance cobalt glass saturation & depth toward rich #1E5CA8 cobalt with crystal highlights
    cobalt_boost = np.stack([
        bc[..., 0] * 0.78,
        bc[..., 1] * 0.96,
        np.clip(bc[..., 2] * 1.18 + 0.03, 0.0, 1.0),
    ], axis=-1)
    classic_bc = classic_bc * (1.0 - mask_glass[..., None]) + cobalt_boost * mask_glass[..., None]

    # Calibrate brass slightly warmer toward antique brass #B8934A
    brass_boost = np.stack([
        np.clip(bc[..., 0] * 1.08 + 0.015, 0.0, 1.0),
        np.clip(bc[..., 1] * 1.03 + 0.008, 0.0, 1.0),
        np.clip(bc[..., 2] * 0.88, 0.0, 1.0),
    ], axis=-1)
    classic_bc = classic_bc * (1.0 - mask_brass[..., None]) + brass_boost * mask_brass[..., None]

    # Calibrate leather slightly richer espresso #422A1B without crushing stitch highlights
    leather_cal = np.stack([
        np.clip(bc[..., 0] * 1.02, 0.0, 1.0),
        np.clip(bc[..., 1] * 0.96, 0.0, 1.0),
        np.clip(bc[..., 2] * 0.90, 0.0, 1.0),
    ], axis=-1)
    classic_bc = classic_bc * (1.0 - mask_leather[..., None]) + leather_cal * mask_leather[..., None]
    classic_bc = np.clip(classic_bc, 0.0, 1.0)

    # === 2. JabberwockDark BaseColor ===
    # Deep ruby-crimson potion vial (#8A1424), blackened obsidian leather (#1C181C), tarnished silver skeleton key!
    dark_bc = classic_bc.copy()
    # Ruby crimson glass: preserve facet luminance & crisp specular highlights, shift hue to rich ruby #8A1424
    g_lum = 0.25 * bc[..., 0] + 0.35 * bc[..., 1] + 0.40 * bc[..., 2]
    g_spec = np.clip((luma - 0.50) / 0.45, 0.0, 1.0)
    ruby_glass = np.stack([
        np.clip(g_lum * 1.45 + 0.04 + g_spec * 0.45, 0.0, 1.0),
        np.clip(g_lum * 0.16 + g_spec * 0.38, 0.0, 1.0),
        np.clip(g_lum * 0.24 + g_spec * 0.40, 0.0, 1.0),
    ], axis=-1)

    # Tarnished oxidized silver key/ring/rivets (cool slate-silver with dark recessed patina)
    b_lum = 0.35 * bc[..., 0] + 0.45 * bc[..., 1] + 0.20 * bc[..., 2]
    tarn_silver = np.stack([
        np.clip(b_lum * 0.98 + 0.02, 0.0, 1.0),
        np.clip(b_lum * 1.01 + 0.025, 0.0, 1.0),
        np.clip(b_lum * 1.08 + 0.035, 0.0, 1.0),
    ], axis=-1)

    # Blackened obsidian leather (keep subtle cool charcoal sheen + visible silver-grey stitching)
    l_lum = luma
    black_leather = np.stack([
        np.clip(l_lum * 0.42 + 0.020, 0.0, 1.0),
        np.clip(l_lum * 0.41 + 0.018, 0.0, 1.0),
        np.clip(l_lum * 0.46 + 0.024, 0.0, 1.0),
    ], axis=-1)

    # Smoked darker cork
    smoked_cork = np.clip(classic_bc * np.array([0.74, 0.70, 0.68], dtype=np.float32), 0.0, 1.0)

    dark_bc = (
        ruby_glass * mask_glass[..., None]
        + tarn_silver * mask_brass[..., None]
        + black_leather * mask_leather[..., None]
        + smoked_cork * mask_cork[..., None]
    )
    dark_bc = np.clip(dark_bc, 0.0, 1.0)

    # === 3. Physically Calibrated Roughness ===
    # Glass facets: 0.08–0.15 | Brass key/ring/rivets: 0.28–0.42 | Leather: 0.55–0.68 | Cork: 0.62–0.70
    r_glass = 0.09 + 0.05 * np.clip(rough_raw, 0.0, 1.0)
    r_brass = np.clip(0.28 + 0.14 * (0.55 * rough_raw + 0.45 * m_rgh), 0.26, 0.44)
    r_leather = np.clip(0.55 + 0.14 * (0.55 * rough_raw + 0.45 * l_rgh), 0.52, 0.72)
    r_cork = np.clip(0.62 + 0.08 * rough_raw, 0.60, 0.72)
    rough = np.clip(
        r_glass * mask_glass + r_brass * mask_brass + r_leather * mask_leather + r_cork * mask_cork,
        0.06, 0.95
    )

    # === 4. Physically Calibrated Metallic ===
    # 0.92 on brass key/rivets/ring, 0.0 on glass/cork/leather
    metal = np.clip(mask_brass * 0.92, 0.0, 0.95)

    # === 5. NormalDX with RNM micro-detail (Leather037 on leather, Metal048A on brass, smooth crisp on glass!) ===
    n_vec = nrm_gl * 2.0 - 1.0
    n_vec[..., 2] = np.maximum(n_vec[..., 2], 0.10)
    n_vec /= np.maximum(np.linalg.norm(n_vec, axis=-1, keepdims=True), 1e-6)
    n_vec = _rnm_blend(n_vec, l_nrm, mask_leather * 0.22)
    n_vec = _rnm_blend(n_vec, m_nrm, mask_brass * 0.14)
    # Convert OpenGL (+Y) -> DirectX (-Y)
    n_dx = n_vec.copy()
    n_dx[..., 1] = -n_dx[..., 1]
    n_dx_u8 = np.clip((n_dx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    bad_z = float(np.mean(n_dx_u8[..., 2] < 128)) * 100.0
    print(f"  [NormalDX] bad_Z={bad_z:.4f}%", flush=True)

    # Save all 4K textures
    paths = {
        "bc_classic": TEX_DIR / "T_Alice_VialKey_BC.png",
        "bc_dark": TEX_DIR / "T_Alice_VialKey_JabberwockDark_BC.png",
        "normal_dx": TEX_DIR / "T_Alice_VialKey_NormalDX.png",
        "roughness": TEX_DIR / "T_Alice_VialKey_Roughness.png",
        "metallic": TEX_DIR / "T_Alice_VialKey_Metallic.png",
        "ao": TEX_DIR / "T_Alice_VialKey_AO.png",
    }
    Image.fromarray(np.clip(classic_bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_classic"])
    Image.fromarray(np.clip(dark_bc * 255.0, 0, 255).astype(np.uint8), "RGB").save(paths["bc_dark"])
    Image.fromarray(n_dx_u8, "RGB").save(paths["normal_dx"])
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), "L").save(paths["roughness"])
    Image.fromarray(np.clip(metal * 255.0, 0, 255).astype(np.uint8), "L").save(paths["metallic"])
    Image.fromarray(np.clip(ao * 255.0, 0, 255).astype(np.uint8), "L").save(paths["ao"])
    return paths, bad_z


def _build_final_material(obj, tex_paths):
    mat = bpy.data.materials.new("MAT_VialKey")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def _tex(path, cs="sRGB"):
        n = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = cs
        n.image = im
        return n

    t_bc = _tex(tex_paths["bc_classic"], "sRGB")
    t_ao = _tex(tex_paths["ao"], "Non-Color")
    t_rgh = _tex(tex_paths["roughness"], "Non-Color")
    t_met = _tex(tex_paths["metallic"], "Non-Color")
    t_nrm = _tex(tex_paths["normal_dx"], "Non-Color")

    # Subtle AO multiply (0.35 strength) into BaseColor for crisp lookdev
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.35
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])

    # DirectX -> OpenGL Green flip for Blender Cycles display (stored texture on disk is pure DirectX!)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)


def main():
    print("=== [SM_Alice_VialKey] Starting build & 4K Cycles OptiX bake ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_GLB))
    hp_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    hp_obj.name = "HP_VialKey_Source"

    mn, mx = _normalize_hp_transform(hp_obj)
    lp_obj = _build_clean_lp_from_hp(hp_obj, target_tris=TARGET_TRIS)
    _unwrap_dual_uv(lp_obj, tile_scale_m=0.20)
    raw_paths = _bake_hp_to_lp(hp_obj, lp_obj)
    tex_paths, bad_z = _calibrate_and_export_textures(*raw_paths)

    # Remove HP and save clean export/VialKey.blend with ONLY SM_Alice_VialKey
    for o in list(bpy.data.objects):
        if o != lp_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m != lp_obj.data:
            bpy.data.meshes.remove(m, do_unlink=True)
    for im in list(bpy.data.images):
        bpy.data.images.remove(im, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

    _build_final_material(lp_obj, tex_paths)

    out_blend = EXP_DIR / "VialKey.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # Write build stats JSON
    bm = bmesh.new()
    bm.from_mesh(lp_obj.data)
    n_polys = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    n_nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_open = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    lmn, lmx = _world_bbox(lp_obj)

    stats = {
        "object_name": lp_obj.name,
        "blend_path": str(out_blend),
        "polys": n_polys,
        "tris": n_tris,
        "quad_ratio": round(n_quads / max(1, n_polys), 4),
        "ngons": n_ngons,
        "non_manifold_edges": n_nm,
        "open_edges": n_open,
        "uv_layers": [u.name for u in lp_obj.data.uv_layers],
        "bbox_min_m": [round(x, 4) for x in lmn],
        "bbox_max_m": [round(x, 4) for x in lmx],
        "size_m": [round(x, 4) for x in (lmx - lmn)],
        "local_axes": {
            "origin": "top leather belt-loop / brass ring attachment center (0, 0, 0)",
            "drop_axis": "-Z (total drop ~13.5 cm)",
            "hero_front_outward": "+X (outward from Alice's left hip Socket_Hip_L)",
            "cobalt_vial_side": "-Y (forward-facing along left hip)",
            "brass_key_side": "+Y (hanging beside vial along left hip)",
        },
        "normal_dx_bad_z_pct": round(bad_z, 4),
        "textures": {k: str(v) for k, v in tex_paths.items()},
    }
    (PART_DIR / "vialkey_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"=== [SM_Alice_VialKey DONE] {json.dumps(stats, indent=2)} ===", flush=True)


if __name__ == "__main__":
    main()
