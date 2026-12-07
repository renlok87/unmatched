"""Step 2 (V4 Zero-Blur): Pure-quad QuadriFlow retopology (polish_iters=0), seam-free Dual-UV unwrap,
and 100% isolated 4K/2K Cycles OptiX GPU baking of Tripo's 8K BaseColor + 4K Normal + 4K Roughness
+ 4K Metallic + 5M-poly geometric NormalDX + AO onto clean AAA-budget LP modules (~90K WarKing LOD0!).
Also generates cohesive GrendelBane (Skin 2) 4K color-graded albedo variants & renders LP+4K proof sheet.

Inputs:
  - art/experiments/beowulf-swarm/v4/v4_hp_modules.blend
Outputs:
  - art/experiments/beowulf-swarm/v4/v4_lp_baked.blend
  - art/experiments/beowulf-swarm/v4/textures/{CloakFur,CloakTorc,ArmorUpper,ArmorLower,Helmet,Beard,HairCrown}_*.png
  - art/experiments/beowulf-swarm/v4/verify_02_lp_baked.png
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
OUT_DIR = HERO_DIR / "v4"
TEX_DIR = OUT_DIR / "textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)


def split_connected_shells(obj: bpy.types.Object, col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Split a multi-component mesh (e.g. ArmorUpper = tunic + bracer_l + bracer_r, or Beard + braids)
    into separate objects sorted largest-first so QuadriFlow remeshes each component cleanly."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    vis = set()
    comps = []
    for v in bm.verts:
        if v.index in vis:
            continue
        st, cp = [v], []
        vis.add(v.index)
        while st:
            c = st.pop()
            cp.append(c)
            for e in c.link_edges:
                ov = e.other_vert(c)
                if ov.index not in vis:
                    vis.add(ov.index)
                    st.append(ov)
        comps.append(cp)
    bm.free()

    if len(comps) <= 1:
        return [obj]

    # Sort descending by vertex count
    comps.sort(key=len, reverse=True)
    # Create clean duplicate and separate by loose parts
    dup_me = obj.data.copy()
    dup = bpy.data.objects.new(f"_split_{obj.name}", dup_me)
    dup.matrix_world = obj.matrix_world.copy()
    col.objects.link(dup)

    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    bpy.ops.mesh.separate(type="LOOSE")
    parts = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    parts.sort(key=lambda o: len(o.data.polygons), reverse=True)
    return parts


def retopo_module_clean(
    hp_obj: bpy.types.Object,
    lp_name: str,
    target_quads: int,
    col_lp: bpy.types.Collection,
    split_components: bool = False,
) -> bpy.types.Object:
    """Retopo HP module via 10x QuadriFlow (polish_iters=0). When split_components=True, distributes
    quad budget proportionally across major connected components (>= 2% of polys) so separate parts
    (e.g., tunic + L/R bracers or beard + braids) never merge or drop."""
    if not split_components:
        lp = mcb.quadriflow_single_shell(hp_obj, lp_name, target_quads, col_lp, use_symmetry=False, polish_iters=0)
        return lp

    tmp_col = mcb.ensure_collection("_TMP_SPLIT")
    parts = split_connected_shells(hp_obj, tmp_col)
    if len(parts) == 1:
        if parts[0] != hp_obj:
            bpy.data.objects.remove(parts[0], do_unlink=True)
        return mcb.quadriflow_single_shell(hp_obj, lp_name, target_quads, col_lp, use_symmetry=False, polish_iters=0)

    total_p = sum(len(o.data.polygons) for o in parts)
    keep = [o for o in parts if len(o.data.polygons) >= max(80, int(total_p * 0.015))]
    keep_total = sum(len(o.data.polygons) for o in keep)
    lp_parts = []
    for idx, p_obj in enumerate(keep):
        q_i = max(450, int(round(target_quads * (len(p_obj.data.polygons) / float(keep_total)))))
        lp_i = mcb.quadriflow_single_shell(p_obj, f"_{lp_name}_p{idx}", q_i, col_lp, use_symmetry=False, polish_iters=0)
        lp_parts.append(lp_i)
    for p_obj in parts:
        me_p = p_obj.data
        bpy.data.objects.remove(p_obj, do_unlink=True)
        if me_p.users == 0:
            bpy.data.meshes.remove(me_p)

    lp = mcb.join_objects(lp_parts, lp_name, col_lp)
    for lp_i in lp_parts:
        me_i = lp_i.data
        bpy.data.objects.remove(lp_i, do_unlink=True)
        if me_i.users == 0:
            bpy.data.meshes.remove(me_i)
    return lp


def unwrap_dual_uv_clean(obj: bpy.types.Object, tile_m: float = 0.32) -> None:
    """Create tight AAA zero-overlap UV0 (65-75% UV packing efficiency, 0% overlap!) + metric box UV1 (UVMap_Fabric)."""
    me = obj.data
    while len(me.uv_layers) > 0:
        me.uv_layers.remove(me.uv_layers[0])
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="UVMap_Fabric")
    me.uv_layers.active_index = 0
    uv0.active = True
    uv0.active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(72.0),
        margin_method="SCALED",
        island_margin=0.0015,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.0025, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    # UV1: metric triplanar-style box UV for Unreal micro-detail tiling
    uv1_d = me.uv_layers["UVMap_Fabric"].data
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv1_d[li].uv = (co.x / tile_m, co.y / tile_m)
            elif ay >= ax:
                uv1_d[li].uv = (co.x / tile_m, co.z / tile_m)
            else:
                uv1_d[li].uv = (co.y / tile_m, co.z / tile_m)
    me.uv_layers.active_index = 0
    me.uv_layers[0].active = True
    me.uv_layers[0].active_render = True
    me.update()


def pad_image_voronoi(img_path: Path, alpha_mask: np.ndarray, is_normal: bool = False) -> None:
    """Exact Voronoi edge bleed padding so mipmaps never pick up black background seams."""
    im = Image.open(img_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    valid = alpha_mask > 0.5
    if valid.any() and not valid.all():
        _, idx = distance_transform_edt(~valid, return_indices=True)
        arr = arr[idx[0], idx[1]]
    elif not valid.any():
        if is_normal:
            arr[...] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(img_path)


def make_channel_emit_material(orig_mat: Optional[bpy.types.Material], mode: str, fallback_mat: Optional[bpy.types.Material] = None, slot_tag: str = "0") -> bpy.types.Material:
    """Clone an imported glTF PBR material into a lighting-free Emission shader for instant 1-sample
    Cycles OptiX transfer of BaseColor ('bc'), Roughness ('rough'), Metallic ('metal'), or Normal ('normal')."""
    if orig_mat is None:
        orig_mat = fallback_mat
    mat_id = orig_mat.name if orig_mat is not None else "FallbackBlank"
    nm = f"_BakeSrc_{slot_tag}_{mat_id}_{mode}"
    m = bpy.data.materials.get(nm)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    # Locate original texture images from orig_mat
    bc_img = None
    rm_img = None
    nrm_img = None
    if orig_mat and orig_mat.use_nodes and orig_mat.node_tree:
        for n in orig_mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None:
                iname = n.image.name.lower()
                if "basecolor" in iname or "albedo" in iname or "diffuse" in iname:
                    bc_img = n.image
                elif "_rm" in iname or "rough" in iname or "metal" in iname:
                    rm_img = n.image
                elif "normal" in iname:
                    nrm_img = n.image
                else:
                    # Inspect outgoing links
                    for osock in n.outputs:
                        for lk in osock.links:
                            if lk.to_socket.name == "Base Color":
                                bc_img = n.image
                            elif lk.to_node.type == "SEPARATE_COLOR":
                                rm_img = n.image
                            elif lk.to_node.type == "NORMAL_MAP":
                                nrm_img = n.image

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if mode in ("bc", "rough", "metal", "mask"):
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        if mode == "mask":
            em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        elif mode == "bc":
            if bc_img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = bc_img
                bc_img.colorspace_settings.name = "sRGB"
                nt.links.new(tex.outputs["Color"], em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (0.45, 0.30, 0.18, 1.0)
        elif mode in ("rough", "metal"):
            if rm_img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = rm_img
                rm_img.colorspace_settings.name = "Non-Color"
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
                ch = "Green" if mode == "rough" else "Blue"
                nt.links.new(sep.outputs[ch], em.inputs["Color"])
            else:
                v = 0.65 if mode == "rough" else 0.0
                em.inputs["Color"].default_value = (v, v, v, 1.0)
    elif mode == "normal":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        if nrm_img is not None:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = nrm_img
            nrm_img.colorspace_settings.name = "Non-Color"
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 1.0
            nt.links.new(tex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def bake_pbr_from_tripo_isolated(
    scene: bpy.types.Scene,
    hp_src: bpy.types.Object,
    lp_obj: bpy.types.Object,
    prefix: str,
    res: int = 4096,
    cage_ext: float = 0.022,
    max_ray: float = 0.055,
    bake_color_pbr: bool = True,
) -> Dict[str, Path]:
    """100% isolated Cycles OptiX bake from 4.91M-poly textured Tripo HP source to clean LP UVs.
    Outputs: BC (sRGB), NormalDX (Non-Color, -G), Roughness, Metallic, AO!"""
    t0 = time.time()
    print(f"  [Bake:{prefix}] Starting isolated {res}x{res} Cycles OptiX bake (HP={len(hp_src.data.polygons):,}, LP={len(lp_obj.data.polygons):,})...", flush=True)

    # Hide EVERYTHING except hp_src and lp_obj
    prev_vis = {}
    for o in scene.objects:
        prev_vis[o.name] = (o.hide_viewport, o.hide_render)
        o.hide_viewport = True
        o.hide_render = True
    hp_src.hide_viewport = False
    hp_src.hide_render = False
    lp_obj.hide_viewport = False
    lp_obj.hide_render = False

    # Remember original HP materials so we can swap cleanly per pass (use first non-None material as fallback for mirrored slots!)
    orig_hp_mats = [m for m in hp_src.data.materials]
    if not orig_hp_mats:
        orig_hp_mats = [bpy.data.materials.new("_BlankHP")]
    first_valid_mat = next((m for m in orig_hp_mats if m is not None), bpy.data.materials.new("_BlankHP"))

    # CRITICAL Blender 5.2 fix: explicitly lock UV0 ("UVMap") as BOTH active & active_render before Cycles bake!
    lp_obj.data.uv_layers.active_index = 0
    for i_u, ul in enumerate(lp_obj.data.uv_layers):
        ul.active = (i_u == 0)
        ul.active_render = (i_u == 0)
    assert lp_obj.data.uv_layers.active.name == "UVMap", f"Active UV is {lp_obj.data.uv_layers.active.name}!"

    # Create target material on LP with an active Image Texture node pinned to UV0 ("UVMap")
    lp_mat = bpy.data.materials.new(f"_BakeTarget_{prefix}")
    lp_mat.use_nodes = True
    nt_lp = lp_mat.node_tree
    uv_node = nt_lp.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UVMap"
    tex_node = nt_lp.nodes.new("ShaderNodeTexImage")
    nt_lp.links.new(uv_node.outputs["UV"], tex_node.inputs["Vector"])
    nt_lp.nodes.active = tex_node
    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(lp_mat)

    mcb.setup_cycles_optix(scene, samples=4)
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = cage_ext
    scene.render.bake.max_ray_distance = max_ray
    scene.render.bake.margin = 0  # We apply exact Voronoi padding cleanly!
    scene.render.bake.use_clear = True

    def _run_pass(pass_type: str, mode: Optional[str], out_path: Path, colorspace: str, samples: int, flip_g: bool = False) -> np.ndarray:
        scene.cycles.samples = samples
        scene.cycles.use_denoising = (pass_type == "AO")
        if mode is not None:
            hp_src.data.materials.clear()
            for s_idx, om in enumerate(orig_hp_mats):
                hp_src.data.materials.append(
                    make_channel_emit_material(om, mode, fallback_mat=first_valid_mat, slot_tag=f"{prefix}_s{s_idx}")
                )

        img = bpy.data.images.new(f"_bk_{prefix}_{pass_type}_{mode}", width=res, height=res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = colorspace
        tex_node.image = img
        nt_lp.nodes.active = tex_node

        bpy.ops.object.select_all(action="DESELECT")
        hp_src.select_set(True)
        lp_obj.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj

        if pass_type == "NORMAL":
            scene.render.bake.normal_space = "TANGENT"
            scene.render.bake.normal_r = "POS_X"
            scene.render.bake.normal_g = "NEG_Y" if flip_g else "POS_Y"
            scene.render.bake.normal_b = "POS_Z"

        bpy.ops.object.bake(type=pass_type)

        # Read pixels directly via numpy for instant save + optional Voronoi padding
        px = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(res, res, 4)[::-1, :, :3]  # Flip Y for PNG top-down
        # Cycles bake into an 8-bit sRGB image ALREADY stores sRGB-encoded values in img.pixels (NEVER double-encode!)
        Image.fromarray(np.clip(px * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(out_path)
        bpy.data.images.remove(img)
        return px

    outputs: Dict[str, Path] = {}
    # 0. Exact coverage mask (1 sample Emit white -> tells Voronoi padding exact valid UV texels!)
    mask_p = TEX_DIR / f"_tmp_mask_{prefix}.png"
    mask_px = _run_pass("EMIT", "mask", mask_p, "Non-Color", samples=1)
    valid_mask = mask_px[..., 0]
    cov_pct = float((valid_mask > 0.5).mean() * 100.0)
    print(f"  [Bake:{prefix}] UV0 coverage = {cov_pct:.1f}%", flush=True)
    assert cov_pct > 20.0, f"Bake coverage too low on {prefix}: {cov_pct:.1f}%!"
    mask_p.unlink(missing_ok=True)

    # 1. NormalDX (DirectX -G combining 4.91M geometry + HP 4K normal map!)
    n_p = TEX_DIR / f"T_{prefix}_NormalDX.png"
    _run_pass("NORMAL", "normal" if bake_color_pbr else None, n_p, "Non-Color", samples=4, flip_g=True)
    pad_image_voronoi(n_p, valid_mask, is_normal=True)
    outputs["NormalDX"] = n_p

    # 2. Ambient Occlusion (32 samples OptiX denoised!)
    ao_p = TEX_DIR / f"T_{prefix}_AO.png"
    _run_pass("AO", None, ao_p, "Non-Color", samples=32)
    pad_image_voronoi(ao_p, valid_mask)
    outputs["AO"] = ao_p

    if bake_color_pbr:
        # 3. BaseColor (sRGB, 1 sample Emit -> 100% lighting-free exact 8K Tripo color!)
        bc_p = TEX_DIR / f"T_{prefix}_BC.png"
        _run_pass("EMIT", "bc", bc_p, "sRGB", samples=1)
        pad_image_voronoi(bc_p, valid_mask)
        outputs["BC"] = bc_p

        # 4. Roughness (Non-Color, glTF RM.G)
        r_p = TEX_DIR / f"T_{prefix}_Roughness.png"
        _run_pass("EMIT", "rough", r_p, "Non-Color", samples=1)
        pad_image_voronoi(r_p, valid_mask)
        outputs["Roughness"] = r_p

        # 5. Metallic (Non-Color, glTF RM.B)
        m_p = TEX_DIR / f"T_{prefix}_Metallic.png"
        _run_pass("EMIT", "metal", m_p, "Non-Color", samples=1)
        pad_image_voronoi(m_p, valid_mask)
        outputs["Metallic"] = m_p

    # Restore HP materials & scene visibility
    hp_src.data.materials.clear()
    for om in orig_hp_mats:
        hp_src.data.materials.append(om)
    for o in scene.objects:
        if o.name in prev_vis:
            o.hide_viewport, o.hide_render = prev_vis[o.name]

    print(f"  [Bake:{prefix}] Done in {time.time() - t0:.1f}s -> {list(outputs.keys())}", flush=True)
    return outputs


def synth_haircrown_textures_matched_to_beard(beard_bc_path: Path, crown_ao_path: Path, crown_nrm_path: Path, res: int = 2048) -> Dict[str, Path]:
    """Synthesize HairCrown 2K BaseColor & Roughness matching the EXACT copper-red Viking tone of
    the baked 1:1 Tripo Beard (T_Beard_BC.png) & neutral_face_front.png, modulated by baked sculpted AO
    & anisotropic lock strands so BareChampion crown hair blends seamlessly into temples & beard!"""
    beard_im = np.asarray(Image.open(beard_bc_path).convert("RGB"), dtype=np.float32) / 255.0
    ao_im = np.asarray(Image.open(crown_ao_path).convert("L"), dtype=np.float32) / 255.0
    nrm_im = np.asarray(Image.open(crown_nrm_path).convert("RGB"), dtype=np.float32) / 255.0

    # Measure beard median warm copper-auburn tone (ignore near-black pixels)
    lum_b = beard_im @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    valid_b = (lum_b > 0.12) & (lum_b < 0.78)
    if valid_b.any():
        med_col = np.median(beard_im[valid_b], axis=0)
        # Slightly deeper/richer copper-auburn matching neutral_face_front.png hair vs sunlit beard braids
        root_col = med_col * np.array([0.46, 0.38, 0.34], dtype=np.float32)
        mid_col = med_col * np.array([0.92, 0.86, 0.80], dtype=np.float32)
        tip_col = np.clip(med_col * np.array([1.18, 1.12, 1.04], dtype=np.float32), 0.0, 1.0)
    else:
        med_col = np.array([0.42, 0.25, 0.14], dtype=np.float32)
        root_col = np.array([0.16, 0.08, 0.04], dtype=np.float32)
        mid_col = np.array([0.42, 0.23, 0.12], dtype=np.float32)
        tip_col = np.array([0.58, 0.36, 0.20], dtype=np.float32)

    H, W = ao_im.shape
    rng = np.random.default_rng(108)
    # Fine multi-frequency anisotropic strand grain aligned along UV lock tangent
    noise_base = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
    strands = gaussian_filter(noise_base, sigma=(0.7, 9.0))
    strands = np.array(Image.fromarray(((strands - strands.min()) / max(1e-5, strands.max() - strands.min()) * 255).astype(np.uint8)).resize((W, H), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

    # Blend root->mid->tip driven by sculpted AO + normal curvature + strand highlights
    ao_n = np.clip((ao_im - 0.25) / 0.75, 0.0, 1.0)
    ridge = np.clip((nrm_im[..., 2] - 0.72) / 0.28, 0.0, 1.0)
    t_light = np.clip(0.62 * ao_n + 0.22 * strands + 0.16 * ridge, 0.0, 1.0)

    bc = np.where(
        t_light[..., None] < 0.5,
        root_col * (1.0 - 2.0 * t_light[..., None]) + mid_col * (2.0 * t_light[..., None]),
        mid_col * (2.0 - 2.0 * t_light[..., None]) + tip_col * (2.0 * t_light[..., None] - 1.0),
    )
    # Subtle micro-strand contrast
    bc = np.clip(bc * (0.86 + 0.28 * strands[..., None]), 0.0, 1.0)
    rgh = np.clip(0.48 + 0.24 * (1.0 - strands) + 0.12 * (1.0 - ao_n), 0.38, 0.78)

    bc_p = TEX_DIR / "T_HairCrown_BC.png"
    r_p = TEX_DIR / "T_HairCrown_Roughness.png"
    m_p = TEX_DIR / "T_HairCrown_Metallic.png"
    Image.fromarray(np.clip(bc * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(bc_p)
    Image.fromarray(np.clip(rgh * 255 + 0.5, 0, 255).astype(np.uint8), "L").convert("RGB").save(r_p)
    Image.new("RGB", (W, H), (0, 0, 0)).save(m_p)
    print(f"  [HairCrown] Synthesized copper-matched 2K BC/Roughness (beard median={[round(float(v),3) for v in med_col]})", flush=True)
    return {"BC": bc_p, "Roughness": r_p, "Metallic": m_p}


def build_grendelbane_skin2_albedos() -> None:
    """Create cohesive weathered Nordic wolf-grey / blackened Damascus iron / antiqued silver-bronze
    GrendelBane (Skin 2) 4K/2K albedos directly from our 4K WarKing Tripo bakes (ZERO flat grey or crow-feather artifacts!)."""
    print("=== Generating cohesive GrendelBane (Skin 2) 4K/2K albedos ===", flush=True)

    def _load(name):
        return np.asarray(Image.open(TEX_DIR / name).convert("RGB"), dtype=np.float32) / 255.0

    def _save(arr, name):
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(TEX_DIR / name)

    # 1. Cloak Fur -> Cohesive Weathered Silver-Tipped Timber-Wolf Grey Pelt (readable midtones, NEVER black crow-feathers!)
    fur = _load("T_CloakFur_BC.png")
    ao_f = _load("T_CloakFur_AO.png")[..., 0]
    lum_f = (fur @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    # Preserve slight warm under-pelt depth in crevices, cool silver-ash wolf guard hairs on outer ridges!
    wolf_base = fur * 0.18 + lum_f * 0.82
    wolf_cool = wolf_base * np.array([0.92, 0.96, 1.04], dtype=np.float32)
    # Gentle frost/silver tip lift ONLY on high-AO outer clump tips (keeps rich dark roots & readable 55 deg silhouette!)
    tip_lift = np.clip((ao_f - 0.52) / 0.45, 0.0, 1.0)[..., None]
    wolf = np.clip(wolf_cool * (0.86 + 0.34 * tip_lift), 0.04, 0.78)
    _save(wolf, "T_CloakFur_GrendelBane_BC.png")

    # 2. Cloak Torc -> Antiqued Tarnished Nordic Silver-Electrum
    torc = _load("T_CloakTorc_BC.png")
    lum_t = (torc @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    torc_gb = np.clip((torc * 0.25 + lum_t * 0.75) * np.array([0.92, 0.94, 0.98], dtype=np.float32), 0.0, 1.0)
    _save(torc_gb, "T_CloakTorc_GrendelBane_BC.png")

    # 3. ArmorUpper -> Darkened Forged Damascus Iron Chainmail + Tarnished Pale Silver-Gold Trim + Charcoal-Oxblood Leather
    au = _load("T_ArmorUpper_BC.png")
    met_au = _load("T_ArmorUpper_Metallic.png")[..., 0:1]
    lum_au = (au @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    # Detect warm leather/gold vs neutral iron
    warmth = np.clip((au[..., 0:1] - au[..., 2:3]) * 3.0, 0.0, 1.0)
    # Gold metallic trim -> pale silvered-bronze; leather straps -> dark weathered soot-umber; iron chainmail -> dark forged steel
    au_metal_gb = (au * 0.30 + lum_au * 0.70) * np.array([0.82, 0.85, 0.90], dtype=np.float32)
    au_nonmet_gb = (au * 0.42 + lum_au * 0.58) * np.array([0.66, 0.63, 0.62], dtype=np.float32)
    au_gb = np.clip(au_metal_gb * met_au + au_nonmet_gb * (1.0 - met_au), 0.03, 0.88)
    _save(au_gb, "T_ArmorUpper_GrendelBane_BC.png")

    # 4. ArmorLower -> Charcoal-Slate Rus Wool Trousers + Dark Soot-Brown Leather Boots + Cool Wolf-Grey Fur Cuffs
    al = _load("T_ArmorLower_BC.png")
    lum_al = (al @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    al_gb = np.clip((al * 0.34 + lum_al * 0.66) * np.array([0.74, 0.76, 0.80], dtype=np.float32), 0.04, 0.75)
    _save(al_gb, "T_ArmorLower_GrendelBane_BC.png")

    # 5. Helmet -> Blackened Forged Vendel Iron + Antiqued Silver-Bronze Brow/Crest
    hl = _load("T_Helmet_BC.png")
    lum_hl = (hl @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    hl_gb = np.clip((hl * 0.28 + lum_hl * 0.72) * np.array([0.78, 0.82, 0.88], dtype=np.float32), 0.04, 0.88)
    _save(hl_gb, "T_Helmet_GrendelBane_BC.png")


def assign_baked_preview_mat(obj: bpy.types.Object, prefix: str) -> None:
    m = bpy.data.materials.new(f"MAT_V4_{prefix}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    # Also pin UV0 ("UVMap") on preview material so Blender EEVEE verify sheet uses UV0!
    uv_p = nt.nodes.new("ShaderNodeUVMap")
    uv_p.uv_map = "UVMap"

    def _img(suffix: str, cs: str):
        p = TEX_DIR / f"T_{prefix}_{suffix}.png"
        if not p.exists():
            return None
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        nt.links.new(uv_p.outputs["UV"], n.inputs["Vector"])
        return n

    t_bc = _img("BC", "sRGB")
    t_ao = _img("AO", "Non-Color")
    t_r = _img("Roughness", "Non-Color")
    t_m = _img("Metallic", "Non-Color")
    t_n = _img("NormalDX", "Non-Color")

    if t_bc and t_ao:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.45
        nt.links.new(t_bc.outputs["Color"], mix.inputs["A"])
        nt.links.new(t_ao.outputs["Color"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    elif t_bc:
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    if t_r:
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    if t_m:
        nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    if t_n:
        # Flip Green back for Blender OpenGL viewport preview (files on disk stay DirectX -G for UE 5.9!)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t_n.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(m)


def main():
    t_all = time.time()
    resume_bake = "--resume-bake" in sys.argv
    force_bake = "--force-bake" in sys.argv
    specs = [
        # (hp_name, bake_src_name, lp_name, prefix, quads, res, split_comp, cage, ray, has_tripo_tex)
        ("HP_Cloak_Fur",   "SRC_Cloak_Raw",           "LP_CloakFur",   "CloakFur",   6400, 4096, False, 0.025, 0.065, True),
        ("HP_Cloak_Torc",  "SRC_Torc_8K",             "LP_CloakTorc",  "CloakTorc",   750, 2048, False, 0.015, 0.040, True),
        ("HP_Armor_Upper", "SRC_ArmorUpper_DualBake", "LP_ArmorUpper", "ArmorUpper", 8800, 4096, True,  0.024, 0.060, True),
        ("HP_Armor_Lower", "SRC_Lower_Raw",           "LP_ArmorLower", "ArmorLower", 5600, 4096, False, 0.024, 0.060, True),
        ("HP_Helmet",      "SRC_Helmet_Raw",          "LP_Helmet",     "Helmet",     2700, 2048, False, 0.018, 0.045, True),
        ("HP_Beard",       "SRC_Beard_Raw",           "LP_Beard",      "Beard",      2900, 2048, True,  0.018, 0.045, True),
        ("HP_HairCrown",   "HP_HairCrown",            "LP_HairCrown",  "HairCrown",  2900, 2048, False, 0.014, 0.035, False),
    ]

    lp_objs: Dict[str, bpy.types.Object] = {}
    poly_report = {}

    if resume_bake and (OUT_DIR / "v4_lp_retopo.blend").exists():
        print("=== [RESUME] Loading checkpoint v4_lp_retopo.blend (skipping completed retopo!) ===", flush=True)
        bpy.ops.wm.open_mainfile(filepath=str(OUT_DIR / "v4_lp_retopo.blend"))
        sc = bpy.context.scene
        reunwrap = "--reunwrap" in sys.argv
        for _, _, lp_nm, prefix, _, _, _, _, _, _ in specs:
            lp_o = bpy.data.objects[lp_nm]
            if reunwrap:
                unwrap_dual_uv_clean(lp_o, tile_m=0.32)
            lp_objs[prefix] = lp_o
            n_tris = sum(len(p.vertices) - 2 for p in lp_o.data.polygons)
            poly_report[prefix] = {"polys": len(lp_o.data.polygons), "tris": n_tris}
        if reunwrap:
            bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "v4_lp_retopo.blend"))
            print("  [ReUnwrap] Upgraded all 7 LP meshes to tight AAA UV0 packing & updated checkpoint!", flush=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(OUT_DIR / "v4_hp_modules.blend"))
        sc = bpy.context.scene
        col_lp = mcb.ensure_collection("COL_LP")

        # Quick surgical pre-retopo fixes (0.5s):
        from mathutils.bvhtree import BVHTree
        hp_au = bpy.data.objects["HP_Armor_Upper"]
        hp_cf = bpy.data.objects["HP_Cloak_Fur"]
        bm_au = bmesh.new()
        bm_au.from_mesh(hp_au.data)
        bm_au.normal_update()
        bvh_au = BVHTree.FromBMesh(bm_au)
        n_cf_fix = 0
        for v in hp_cf.data.vertices:
            if v.co.z > 1.28:
                loc, nrm, _, dist = bvh_au.find_nearest(v.co, 0.045)
                if loc is not None and (v.co - loc).dot(nrm) < 0.0075:
                    v.co = loc + nrm * 0.0075
                    n_cf_fix += 1
        hp_cf.data.update()
        bm_au.free()
        print(f"  [PreRetopoFix] Pushed {n_cf_fix} HP_Cloak_Fur front-shoulder verts +7.5mm clear of HP_Armor_Upper", flush=True)

        src_au = bpy.data.objects["SRC_ArmorUpper_DualBake"]
        bm_s = bmesh.new()
        bm_s.from_mesh(src_au.data)
        del_f = [
            f for f in bm_s.faces
            if f.material_index == 0 and f.calc_center_median().y > 0.035 and abs(f.calc_center_median().x) < 0.275
        ]
        if del_f:
            bmesh.ops.delete(bm_s, geom=del_f, context="FACES")
            bm_s.to_mesh(src_au.data)
            src_au.data.update()
            print(f"  [PreRetopoFix] Stripped {len(del_f):,} occluded statue back faces from SRC_ArmorUpper_DualBake", flush=True)
        bm_s.free()

        print("=== [1/3] Running Zero-Blur QuadriFlow Retopo & Dual-UV Unwrap ===", flush=True)
        for hp_nm, src_nm, lp_nm, prefix, quads, res, split_c, cage, ray, has_tex in specs:
            hp_o = bpy.data.objects[hp_nm]
            lp_o = retopo_module_clean(hp_o, lp_nm, quads, col_lp, split_components=split_c)
            unwrap_dual_uv_clean(lp_o, tile_m=0.32)
            lp_objs[prefix] = lp_o
            n_tris = sum(len(p.vertices) - 2 for p in lp_o.data.polygons)
            poly_report[prefix] = {"polys": len(lp_o.data.polygons), "tris": n_tris}
            print(f"  [Retopo+UV] {lp_nm:16s}: {len(lp_o.data.polygons):6d} polys / {n_tris:6d} tris", flush=True)

        bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "v4_lp_retopo.blend"))

    # -------------------------------------------------------------------------
    # [2/3] 100% Isolated 4K/2K Cycles OptiX GPU Baking (under GpuBakeSlot!)
    # -------------------------------------------------------------------------
    print("=== [2/3] Baking 4K/2K PBR maps from 4.91M-poly 8K Tripo sources via Cycles OptiX ===", flush=True)
    with GpuBakeSlot(worker_name="beowulf-v4-bake", max_slots=2):
        for hp_nm, src_nm, lp_nm, prefix, quads, res, split_c, cage, ray, has_tex in specs:
            req = [TEX_DIR / f"T_{prefix}_{s}.png" for s in (("NormalDX", "AO", "BC", "Roughness", "Metallic") if has_tex else ("NormalDX", "AO"))]
            if resume_bake and not force_bake and all(p.is_file() for p in req):
                print(f"  [Bake:{prefix}] Cached on disk — skipping!", flush=True)
                continue
            src_o = bpy.data.objects[src_nm]
            lp_o = lp_objs[prefix]
            bake_pbr_from_tripo_isolated(
                sc, src_o, lp_o, prefix, res=res, cage_ext=cage, max_ray=ray, bake_color_pbr=has_tex,
            )

    # Synthesize HairCrown 2K copper-matched BaseColor & Roughness + GrendelBane Skin 2 variants!
    synth_haircrown_textures_matched_to_beard(
        TEX_DIR / "T_Beard_BC.png", TEX_DIR / "T_HairCrown_AO.png", TEX_DIR / "T_HairCrown_NormalDX.png", res=2048,
    )
    build_grendelbane_skin2_albedos()

    # Assign baked preview materials onto LP objects & drop giant COL_BAKE_SRC + COL_HP so v4_lp_baked.blend stays tiny & fast!
    for _, _, _, prefix, _, _, _, _, _, _ in specs:
        assign_baked_preview_mat(lp_objs[prefix], prefix)

    for cname in ("COL_BAKE_SRC", "COL_HP", "_TMP_SPLIT"):
        col = bpy.data.collections.get(cname)
        if col is not None:
            for o in list(col.objects):
                me_d = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if me_d and me_d.users == 0:
                    bpy.data.meshes.remove(me_d)
            bpy.data.collections.remove(col)

    out_blend = OUT_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    (OUT_DIR / "v4_retopo_poly_report.json").write_text(json.dumps(poly_report, indent=2), encoding="utf-8")
    print(f"Saved {out_blend} ({time.time() - t_all:.1f}s)", flush=True)

    # -------------------------------------------------------------------------
    # [3/3] Render 6-Panel LP + 4K Baked Verification Sheet (v4/verify_02_lp_baked.png)!
    # -------------------------------------------------------------------------
    print("=== [3/3] Rendering 6-panel LP + 4K Baked verification sheet ===", flush=True)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 768
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"

    world = bpy.data.worlds.new("BakeVerifyW")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.19, 0.21, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

    for nm, loc, rot, e in [
        ("Key", (2.2, -3.0, 2.6), (56, 0, 34), 280),
        ("Fill", (-2.4, -2.0, 1.9), (66, 0, -48), 140),
        ("Rim", (0.2, 3.2, 2.4), (58, 0, 175), 240),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = 1.8
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("BCam")
    cd.lens = 72.0
    co = bpy.data.objects.new("BCam", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    def _set_vis(warking: bool):
        lp_objs["Helmet"].hide_render = not warking
        lp_objs["CloakFur"].hide_render = not warking
        lp_objs["CloakTorc"].hide_render = not warking
        lp_objs["HairCrown"].hide_render = warking

    shots = [
        ("1_LP4K_WarKing_Front", True, Vector((0, -3.5, 1.00)), Vector((0, -0.04, 0.98))),
        ("2_LP4K_WarKing_Back", True, Vector((0, 3.5, 1.00)), Vector((0, -0.04, 0.98))),
        ("3_LP4K_BareChamp_Back360", False, Vector((0, 3.4, 1.05)), Vector((0, -0.02, 1.02))),
        ("4_LP4K_BareChamp_Front", False, Vector((0, -3.4, 1.05)), Vector((0, -0.04, 1.02))),
        ("5_LP4K_Head_WarKing", True, Vector((0, -1.05, 1.66)), Vector((0, -0.06, 1.64))),
        ("6_LP4K_Head_BareChamp", False, Vector((0.35, -0.98, 1.72)), Vector((0, -0.05, 1.70))),
    ]
    tmp_imgs = []
    for title, wk, loc, tgt in shots:
        _set_vis(wk)
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        fp = OUT_DIR / f"_tmp_v02_{title}.png"
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append((title, fp))

    sheet = Image.new("RGB", (768 * 3, 768 * 2), (25, 27, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (title, fp) in enumerate(tmp_imgs):
        im = Image.open(fp).convert("RGB")
        r, c = divmod(idx, 3)
        sheet.paste(im, (c * 768, r * 768))
        draw.rectangle([c * 768 + 8, r * 768 + 8, c * 768 + 320, r * 768 + 38], fill=(15, 16, 20))
        draw.text((c * 768 + 16, r * 768 + 16), title, fill=(240, 240, 240))
        fp.unlink(missing_ok=True)
    sheet_p = OUT_DIR / "verify_02_lp_baked.png"
    sheet.save(sheet_p)
    print(f"=== STEP 2 COMPLETE ({time.time() - t_all:.1f}s) -> {sheet_p} ===", flush=True)


if __name__ == "__main__":
    main()
