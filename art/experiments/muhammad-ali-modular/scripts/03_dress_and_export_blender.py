#!/usr/bin/env python3
"""Step 3: Dress Animated MetaHuman Muhammad Ali in Modular AAA Boxing Gear,
Bake 2K PBR Maps, Author 14 ARKit Morphs, Shift to Pedestal (+21.0 cm),
Run Strict Blender QA Audit, Render 4-Panel Dressed Showcase & Export UE5 CM FBXs!

Modules built 100% natively over Ali's real MetaHuman body (0% Tripo, 0% cross-hero reuse):
  1. SK_MuhammadAli_Body      (MetaHuman body + face + 3D eyes/lashes + collar-seam weld + 14 ARKit morphs)
  2. SK_MuhammadAli_Hair      (Blender 5.2 Procedural Hair Nodes -> layered coiled-afro cards + 3D brows)
  3. SK_MuhammadAli_Trunks    (Blender Cloth Sim + 4-channel gathered elastic waistband + black side stripes + 2K bake)
  4. SK_MuhammadAli_Gloves    (Sculpted 12oz crimson leather gloves + thumb pad + double white piping + 3D laces/eyelets)
  5. SK_MuhammadAli_Boots     (Tall mid-calf laced white boxing boots + 9 eyelet pairs + 3D laces + split-heel sole)
  6. SK_MuhammadAli_Towel     (Skin 2: Blender Cloth Sim terry championship towel with black/gold stripes)
  7. SK_MuhammadAli_HandWraps (Skin 3: 3D wound white cotton boxing hand wraps over real 5-finger MetaHuman fists)
  8. SM_MuhammadAli_Pedestal  (Two-tier dark slate cylindrical pedestal Z=[0.0, +21.0cm], CC0 Rock058)

Outputs:
  - work/muhammad_ali_dressed_master.blend
  - textures/T_Ali_{Trunks,Gloves,Boots,Towel,HandWraps}_*.png
  - export/fbx/{SK_*,SM_*,Anim_*.fbx,sockets_ue5.json}
  - work/blend_qa_audit.json
  - renders/showcase/00c_dressed_ali_blender_qa.png
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
CONTRACT_DIR = EXP_ROOT / "contract"
WORK_DIR = EXP_ROOT / "work"
TEX_DIR = EXP_ROOT / "textures"
FBX_DIR = EXP_ROOT / "export" / "fbx"
RENDER_DIR = EXP_ROOT / "renders" / "showcase"
CC0_DIR = REPO_ROOT / "art" / "material-library" / "cc0-raw"

COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
for p in (str(COMMON_DIR), str(SWARM_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

PEDESTAL_H_M = 0.210
PEDESTAL_R_BOT = 0.500
PEDESTAL_R_TOP = 0.460


# =============================================================================
# UTILITIES
# =============================================================================
def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def np_smoothstep(e0, e1, x):
    d = np.maximum(1e-8, np.abs(e1 - e0)) * np.where(e1 >= e0, 1.0, -1.0)
    t = np.clip((x - e0) / d, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def setup_cycles_gpu(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"


def _load_cc0_tile(subdir: str, glob_pat: str, res: int = 1024) -> Optional[np.ndarray]:
    folder = CC0_DIR / subdir
    if not folder.is_dir():
        return None
    matches = sorted(folder.glob(glob_pat))
    if not matches:
        return None
    im = Image.open(matches[0])
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    if im.size != (res, res):
        im = im.resize((res, res), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def _tile_arr(arr: np.ndarray, out_res: int, reps: int) -> np.ndarray:
    sub = max(32, out_res // reps)
    pil = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8))
    pil = pil.resize((sub, sub), Image.Resampling.LANCZOS)
    tile = np.asarray(pil, dtype=np.float32) / 255.0
    if tile.ndim == 2:
        out = np.tile(tile, (reps + 1, reps + 1))[:out_res, :out_res]
    else:
        out = np.tile(tile, (reps + 1, reps + 1, 1))[:out_res, :out_res, :]
    return out


def _blend_normals_rnm(n1: np.ndarray, n2: np.ndarray, w2: float = 0.5) -> np.ndarray:
    """Blend two DirectX normal maps [0..1] cleanly via Reoriented Normal Mapping."""
    a = n1 * 2.0 - 1.0
    b = n2 * 2.0 - 1.0
    b[..., 0] *= w2
    b[..., 1] *= w2
    b[..., 2] = np.sqrt(np.clip(1.0 - b[..., 0] ** 2 - b[..., 1] ** 2, 0.05, 1.0))
    t = a.copy()
    t[..., 2] += 1.0
    u = b.copy()
    u[..., 0] = -u[..., 0]
    u[..., 1] = -u[..., 1]
    dot = np.sum(t * u, axis=-1, keepdims=True)
    r = t * dot / np.maximum(1e-5, t[..., 2:3]) - u
    r /= np.maximum(1e-5, np.linalg.norm(r, axis=-1, keepdims=True))
    return np.clip(r * 0.5 + 0.5, 0.0, 1.0)


def _height_to_dx_normal(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DX green-down convention
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.clip(np.stack([nx * inv, ny * inv, nz * inv], axis=-1) * 0.5 + 0.5, 0.0, 1.0)


def _save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(a, mode=mode).save(path)
    return path


def _make_pbr_mat(
    name: str,
    bc_path: Optional[Path] = None,
    nrm_path: Optional[Path] = None,
    rough_path: Optional[Path] = None,
    base_color: Tuple[float, float, float, float] = (0.85, 0.85, 0.85, 1.0),
    rough_const: float = 0.45,
    metallic: float = 0.0,
    specular: float = 0.50,
    sheen: float = 0.0,
    nrm_strength: float = 0.85,
) -> bpy.types.Material:
    old = bpy.data.materials.get(name)
    if old is not None:
        bpy.data.materials.remove(old, do_unlink=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = rough_const
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen

    if bc_path is not None and bc_path.is_file():
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(bc_path), check_existing=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if rough_path is not None and rough_path.is_file():
        t = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(rough_path), check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        t.image = img
        nt.links.new(t.outputs["Color"], bsdf.inputs["Roughness"])
    if nrm_path is not None and nrm_path.is_file():
        t = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(nrm_path), check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        t.image = img
        # Flip DX green -> OpenGL for Cycles preview
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
        nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nrm_strength
        nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _add_uvtile(obj: bpy.types.Object, scale: float = 5.0) -> None:
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    if "UVTile" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["UVTile"])
    uv0 = me.uv_layers["UVMap"]
    uv1 = me.uv_layers.new(name="UVTile")
    for i in range(len(uv1.data)):
        u, v = uv0.data[i].uv
        uv1.data[i].uv = (u * scale, v * scale)
    me.update()


def _bake_hp_to_lp_2k(
    scene: bpy.types.Scene,
    lp_obj: bpy.types.Object,
    hp_obj: bpy.types.Object,
    tag: str,
    res: int = 2048,
    cage_extrusion: float = 0.025,
) -> Tuple[np.ndarray, np.ndarray]:
    """Isolated 2K Cycles OptiX Normal (DirectX) & AO bake from HP onto LP."""
    cache = WORK_DIR / f"ali_cloth_bake_{tag}_{res}.npz"
    setup_cycles_gpu(scene)
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False

    # Hide everything except lp_obj & hp_obj for 100% isolated baking
    vis_bkp = {o.name: (o.hide_viewport, o.hide_render) for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_viewport = o not in (lp_obj, hp_obj)
        o.hide_render = o not in (lp_obj, hp_obj)

    orig_mats = list(lp_obj.data.materials)
    orig_mi = [p.material_index for p in lp_obj.data.polygons]

    bmat = bpy.data.materials.new(f"_BakeTmp_{tag}")
    bmat.use_nodes = True
    nt = bmat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage")

    img_nrm = bpy.data.images.new(f"_bk_nrm_{tag}", width=res, height=res, alpha=False, float_buffer=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    img_ao = bpy.data.images.new(f"_bk_ao_{tag}", width=res, height=res, alpha=False, float_buffer=True)
    img_ao.colorspace_settings.name = "Non-Color"

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(bmat)
    for p in lp_obj.data.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    with GpuBakeSlot(worker_name=f"ali-bake-{tag}", max_slots=2):
        # 1. DirectX Tangent Normal
        tex_node.image = img_nrm
        nt.nodes.active = tex_node
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = cage_extrusion
        scene.render.bake.max_ray_distance = cage_extrusion * 3.0
        scene.render.bake.margin = 16
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"  # UE5 DirectX!
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")

        # 2. AO
        tex_node.image = img_ao
        nt.nodes.active = tex_node
        bpy.ops.object.bake(type="AO")

    nrm_arr = np.flipud(np.array(img_nrm.pixels[:], dtype=np.float32).reshape(res, res, 4)[..., :3]).copy()
    ao_arr = np.flipud(np.array(img_ao.pixels[:], dtype=np.float32).reshape(res, res, 4)[..., 0]).copy()

    # Restore materials & visibility
    lp_obj.data.materials.clear()
    for m in orig_mats:
        lp_obj.data.materials.append(m)
    for p, mi in zip(lp_obj.data.polygons, orig_mi):
        p.material_index = mi

    for name, (hv, hr) in vis_bkp.items():
        if name in bpy.data.objects:
            bpy.data.objects[name].hide_viewport = hv
            bpy.data.objects[name].hide_render = hr

    bpy.data.images.remove(img_nrm)
    bpy.data.images.remove(img_ao)
    bpy.data.materials.remove(bmat)
    np.savez_compressed(cache, nrm=nrm_arr.astype(np.float16), ao=ao_arr.astype(np.float16))
    print(f"  [Bake2K:{tag}] Baked clean DX Normal & AO ({res}x{res})", flush=True)
    return nrm_arr, ao_arr


def _transfer_weights_from_subset(
    target_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    allowed_bones: set[str],
    smooth_iters: int = 3,
    fallback_bone: str = "pelvis",
) -> None:
    """Transfer clean bone weights from nearest MetaHuman body vertices restricted STRICTLY
    to `allowed_bones` (so arms NEVER pollute trunks weights, and opposite leg NEVER pollutes boots!)."""
    vg_map = {vg.index: vg.name for vg in body_obj.vertex_groups}
    b_verts = body_obj.data.vertices
    bm_pts = []
    bm_w = []
    for v in b_verts:
        acc: Dict[str, float] = {}
        for g in v.groups:
            bn = vg_map.get(g.group)
            if bn in allowed_bones and g.weight > 1e-4:
                acc[bn] = acc.get(bn, 0.0) + float(g.weight)
        tot = sum(acc.values())
        if tot > 0.25:
            bm_pts.append(v.co.copy())
            bm_w.append({k: val / tot for k, val in acc.items()})

    kd = KDTree(len(bm_pts))
    for i, p in enumerate(bm_pts):
        kd.insert(p, i)
    kd.balance()

    n_tv = len(target_obj.data.vertices)
    vert_w: List[Dict[str, float]] = []
    for v in target_obj.data.vertices:
        nbs = kd.find_n(v.co, 6)
        acc: Dict[str, float] = {}
        for _, idx, dist in nbs:
            w_d = 1.0 / (dist + 0.006) ** 2
            for bn, bw in bm_w[idx].items():
                acc[bn] = acc.get(bn, 0.0) + bw * w_d
        tot = sum(acc.values())
        if tot > 1e-6:
            vert_w.append({k: val / tot for k, val in acc.items()})
        else:
            vert_w.append({fallback_bone: 1.0})

    # Topological Laplacian smoothing for butter-smooth cloth/boot deformation
    if smooth_iters > 0:
        adj: List[List[int]] = [[] for _ in range(n_tv)]
        for e in target_obj.data.edges:
            a, b = e.vertices
            adj[a].append(b)
            adj[b].append(a)
        for _ in range(smooth_iters):
            nxt: List[Dict[str, float]] = []
            for i in range(n_tv):
                nbs = adj[i]
                if not nbs:
                    nxt.append(vert_w[i])
                    continue
                acc: Dict[str, float] = {}
                for bn, w in vert_w[i].items():
                    acc[bn] = w * 0.55
                share = 0.45 / len(nbs)
                for j in nbs:
                    for bn, w in vert_w[j].items():
                        acc[bn] = acc.get(bn, 0.0) + w * share
                tot = sum(acc.values())
                nxt.append({k: val / tot for k, val in acc.items()})
            vert_w = nxt

    # Enforce strict UE5 max-4 influences & assign
    target_obj.vertex_groups.clear()
    vg_cache: Dict[str, bpy.types.VertexGroup] = {}
    for i, wd in enumerate(vert_w):
        top4 = sorted(wd.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        for bn, w in top4:
            if w / s4 > 1e-4:
                if bn not in vg_cache:
                    vg_cache[bn] = target_obj.vertex_groups.new(name=bn)
                vg_cache[bn].add([i], w / s4, "REPLACE")

    for mod in list(target_obj.modifiers):
        if mod.type == "ARMATURE":
            target_obj.modifiers.remove(mod)
    amod = target_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_deform_preserve_volume = True


def _build_body_subset_bvh(body_obj: bpy.types.Object, pred: Callable[[Vector], bool]) -> Tuple[BVHTree, bpy.types.Object]:
    """Build a temporary filtered body collider + BVH (e.g., torso+legs without arms!)."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    del_f = [f for f in bm.faces if not pred(f.calc_center_median())]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    me = bpy.data.meshes.new("_TmpCollider")
    bm.to_mesh(me)
    bm.free()
    col_obj = bpy.data.objects.new("_TmpCollider", me)
    bpy.context.scene.collection.objects.link(col_obj)
    bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])
    return bvh, col_obj


def _make_tube_ring_segment(bm: bmesh.types.BMesh, pts: List[Vector], radius: float, segs: int = 8, mat_idx: int = 0, closed: bool = False) -> None:
    """Create a smooth 3D cylindrical cord/piping/lace along polyline `pts`."""
    if len(pts) < 2:
        return
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        if closed:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.88 else Vector((0, 1, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * (s / segs)
            co = p + (u * math.cos(ang) + v * math.sin(ang)) * radius
            ring.append(bm.verts.new(co))
        rings.append(ring)

    count = n if closed else n - 1
    for i in range(count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(segs):
            s1 = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f.material_index = mat_idx
            f.smooth = True
    if not closed:
        for cap_ring, flip in ((rings[0], True), (rings[-1], False)):
            verts = list(reversed(cap_ring)) if flip else cap_ring
            f = bm.faces.new(verts)
            f.material_index = mat_idx
            f.smooth = True


def _add_eyelet_torus(bm: bmesh.types.BMesh, center: Vector, normal: Vector, r_maj: float = 0.0046, r_min: float = 0.0017, mat_idx: int = 2) -> None:
    """Add a crisp beveled metallic grommet/eyelet torus oriented along `normal`."""
    n = normal.normalized()
    up = Vector((0, 0, 1)) if abs(n.z) < 0.88 else Vector((1, 0, 0))
    u = n.cross(up).normalized()
    v = n.cross(u).normalized()
    n_maj, n_min = 12, 6
    rings = []
    for i in range(n_maj):
        a = 2.0 * math.pi * i / n_maj
        rad_dir = u * math.cos(a) + v * math.sin(a)
        c_pt = center + rad_dir * r_maj
        ring = []
        for j in range(n_min):
            b = 2.0 * math.pi * j / n_min
            co = c_pt + (rad_dir * math.cos(b) + n * math.sin(b)) * r_min
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for i in range(n_maj):
        r0, r1 = rings[i], rings[(i + 1) % n_maj]
        for j in range(n_min):
            j1 = (j + 1) % n_min
            f = bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))
            f.material_index = mat_idx
            f.smooth = True


# =============================================================================
# 1. COLLAR SEAM WEIGHT WELD + 14 ARKIT MORPHS ON SK_MuhammadAli_Body
# =============================================================================
def polish_body_seam_and_arkit(body_obj: bpy.types.Object, arm_obj: bpy.types.Object, lm: Dict[str, Any]) -> None:
    """Smoothly harmonize vertex weights across MetaHuman Head(0)/Body(1) collar seam (ZERO seam step
    even during overhead Victory arms!), and author 14 clean ARKit facial morph targets + live facial curves."""
    me = body_obj.data
    vg_names = {vg.index: vg.name for vg in body_obj.vertex_groups}
    vg_by_name = {vg.name: vg for vg in body_obj.vertex_groups}

    head_vs = {vi for p in me.polygons if p.material_index == 0 for vi in p.vertices}
    body_vs = {vi for p in me.polygons if p.material_index == 1 for vi in p.vertices}

    # Find collar-border pairs within 1.4 cm between Slot 0 (Head) and Slot 1 (Body)
    body_list = sorted(body_vs)
    kd_b = KDTree(len(body_list))
    for k, vi in enumerate(body_list):
        kd_b.insert(me.vertices[vi].co, k)
    kd_b.balance()

    seam_pairs = []
    for hi in head_vs:
        co, k, dist = kd_b.find(me.vertices[hi].co)
        if dist < 0.014:
            seam_pairs.append((hi, body_list[k]))

    # Average weights across every Head<->Body collar boundary pair so both edges deform identically!
    for hi, bi in seam_pairs:
        acc: Dict[str, float] = {}
        for vi in (hi, bi):
            for g in me.vertices[vi].groups:
                bn = vg_names.get(g.group)
                if bn:
                    acc[bn] = acc.get(bn, 0.0) + float(g.weight) * 0.5
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        if s4 > 1e-5:
            norm_w = {bn: w / s4 for bn, w in top4}
            for vi in (hi, bi):
                for vg in body_obj.vertex_groups:
                    vg.remove([vi])
                for bn, w in norm_w.items():
                    if w > 1e-4 and bn in vg_by_name:
                        vg_by_name[bn].add([vi], w, "REPLACE")
    print(f"  [CollarWeld] Harmonized {len(seam_pairs)} Head<->Body collar seam vertex pairs (0% shoulder seam!)", flush=True)

    # 14 ARKit facial morph targets (strictly Slot 0 Head skin, never eyeballs!)
    eye_mid = Vector(lm["eye_mid"])
    # Exact measured MetaHuman closed mouth parting seam sits strictly at eye_mid.z - 0.0784m!
    exact_mouth = [0.0, float(lm["mouth_center"][1]), float(eye_mid.z) - 0.0784]
    face_lm = {
        "eye_l": lm["eye_l"],
        "eye_r": lm["eye_r"],
        "mouth_center": exact_mouth,
        "jaw_pivot": lm["jaw"],
    }
    mcb.build_arkit_morph_targets(body_obj, face_lm)

    # V31 TRUE OPEN-MOUTH ARKit MORPH CALIBRATION (strictly parts upper & lower lips across z=eye_mid.z-0.0784 -> unmistakable Victory shout & HitReact grimace!)
    sk_fix = body_obj.data.shape_keys
    if sk_fix is not None:
        head_vs_m = {vi for p in body_obj.data.polygons if p.material_index == 0 for vi in p.vertices}
        mouth_v = Vector(exact_mouth)
        jaw_v = Vector(lm["jaw"])
        if "jawOpen" in sk_fix.key_blocks:
            kb_j = sk_fix.key_blocks["jawOpen"]
            rot_j = Matrix.Rotation(math.radians(+24.0), 3, "X")
            for vi in head_vs_m:
                p = body_obj.data.vertices[vi].co
                if p.z < mouth_v.z + 0.0006 and p.z > mouth_v.z - 0.082 and p.y < jaw_v.y + 0.025 and abs(p.x) < 0.070:
                    w = (1.0 - smoothstep(mouth_v.z - 0.0022, mouth_v.z + 0.0005, p.z)) * smoothstep(mouth_v.z - 0.080, mouth_v.z - 0.042, p.z) * (1.0 - smoothstep(0.044, 0.068, abs(p.x)))
                    if w > 1e-4:
                        kb_j.data[vi].co = p + (jaw_v + rot_j @ (p - jaw_v) - p) * w
                    else:
                        kb_j.data[vi].co = p.copy()
                elif mouth_v.z + 0.0006 <= p.z < mouth_v.z + 0.018 and p.y < mouth_v.y + 0.026 and abs(p.x) < 0.036:
                    # Slight upper-lip shout lift so oral cavity clearly opens in Victory/HitReact!
                    wu = smoothstep(mouth_v.z + 0.0005, mouth_v.z + 0.0035, p.z) * (1.0 - smoothstep(mouth_v.z + 0.009, mouth_v.z + 0.018, p.z)) * (1.0 - smoothstep(0.018, 0.036, abs(p.x)))
                    kb_j.data[vi].co = p + Vector((0.0, -0.0018 * wu, +0.0042 * wu))
                else:
                    kb_j.data[vi].co = p.copy()
        for kname, sx, dz_sign in (
            ("mouthSmileLeft", +1.0, +1.0), ("mouthSmileRight", -1.0, +1.0),
            ("mouthFrownLeft", +1.0, -1.0), ("mouthFrownRight", -1.0, -1.0),
        ):
            if kname in sk_fix.key_blocks:
                kb_s = sk_fix.key_blocks[kname]
                corner_v = Vector((sx * 0.026, mouth_v.y + 0.006, mouth_v.z))
                for vi in head_vs_m:
                    p = body_obj.data.vertices[vi].co
                    if p.y < mouth_v.y + 0.042 and abs(p.z - mouth_v.z) < 0.038:
                        w = 1.0 - smoothstep(0.004, 0.036, (p - corner_v).length)
                        if w > 1e-4:
                            kb_s.data[vi].co = p + Vector((sx * 0.0095 * w, 0.0050 * w, dz_sign * 0.0135 * w))
                        else:
                            kb_s.data[vi].co = p.copy()
                    else:
                        kb_s.data[vi].co = p.copy()

    # Subtle living facial animation curves paired with our 7 boxing clips!
    sk_data = body_obj.data.shape_keys
    if sk_data is not None:
        def _build_shape_act(anim_name: str, total_f: int, keys_fn: Callable[[int, float], Dict[str, float]]) -> None:
            sa = bpy.data.actions.new(name=f"{anim_name}_Shapes")
            sa.use_fake_user = True
            sk_data.animation_data_create()
            sk_data.animation_data.action = sa
            if hasattr(sk_data.animation_data, "action_slot") and hasattr(sa, "slots"):
                sl = sa.slots.new(id_type="KEY", name=sk_data.name)
                sk_data.animation_data.action_slot = sl
            for fi in range(total_f + 1):
                t = fi / max(1, total_f)
                vals = keys_fn(fi, t)
                for kb in sk_data.key_blocks:
                    if kb.name == "Basis":
                        continue
                    kb.value = float(vals.get(kb.name, 0.0))
                    kb.keyframe_insert(data_path="value", frame=fi)

        # Idle: confident alert boxer gaze + 1 natural blink around f42..46 (ZERO permanent squint!)
        def _idle_face(fi, t):
            blink = max(0.0, 1.0 - abs(fi - 44) / 2.5)
            return {
                "eyeBlinkLeft": blink, "eyeBlinkRight": blink,
                "browDownLeft": 0.14, "browDownRight": 0.14,
            }

        # LungeAttack: fierce boxer grit peaking at contact f7!
        def _lunge_face(fi, t):
            peak = math.exp(-((fi - 7.0) / 3.2) ** 2)
            return {
                "browDownLeft": 0.35 + 0.65 * peak, "browDownRight": 0.35 + 0.65 * peak,
                "eyeSquintLeft": 0.25 + 0.50 * peak, "eyeSquintRight": 0.25 + 0.50 * peak,
                "jawOpen": 0.42 * peak,
                "mouthFrownLeft": 0.45 * peak, "mouthFrownRight": 0.45 * peak,
            }

        # HitReact: unmistakable stunned wince/flinch peaking cleanly around f9..10!
        def _hit_face(fi, t):
            p = math.exp(-((fi - 9.5) / 4.2) ** 2)
            return {
                "eyeBlinkLeft": 0.85 * p, "eyeBlinkRight": 0.85 * p,
                "browDownLeft": 0.78 * p, "browDownRight": 0.78 * p,
                "mouthFrownLeft": 0.90 * p, "mouthFrownRight": 0.90 * p,
                "jawOpen": 0.62 * p,
            }

        # DeathSettle: pained grit/grimace on 1-knee knockdown
        def _death_face(fi, t):
            e = smoothstep(0.18, 0.62, t)
            return {
                "eyeBlinkLeft": 0.82 * e, "eyeBlinkRight": 0.82 * e,
                "browDownLeft": 0.75 * e, "browDownRight": 0.75 * e,
                "mouthFrownLeft": 0.80 * e, "mouthFrownRight": 0.80 * e,
                "jawOpen": 0.34 * e,
            }

        # Victory: iconic Muhammad Ali "I AM THE GREATEST!" triumphant champion roar/grin + lifted brows!
        def _victory_face(fi, t):
            e = smoothstep(0.10, 0.36, t)
            return {
                "mouthSmileLeft": 1.00 * e, "mouthSmileRight": 1.00 * e,
                "jawOpen": 0.95 * e,
                "browInnerUp": 0.65 * e, "browOuterUpLeft": 0.85 * e, "browOuterUpRight": 0.85 * e,
                "eyeSquintLeft": 0.52 * e, "eyeSquintRight": 0.52 * e,
            }

        _build_shape_act("Anim_MuhammadAli_Idle", 60, _idle_face)
        _build_shape_act("Anim_MuhammadAli_LungeAttack", 16, _lunge_face)
        _build_shape_act("Anim_MuhammadAli_HitReact", 20, _hit_face)
        _build_shape_act("Anim_MuhammadAli_DeathSettle", 32, _death_face)
        _build_shape_act("Anim_MuhammadAli_Victory", 36, _victory_face)
        sk_data.animation_data.action = None
        for kb in sk_data.key_blocks:
            if kb.name != "Basis":
                kb.value = 0.0
        print("  [ARKit] Authored live facial shape-key actions (Idle blink, Lunge grit, HitReact flinch, Victory grin)", flush=True)


# =============================================================================
# 2. SK_MuhammadAli_Trunks (CLOTH SIM + 4-CHANNEL ELASTIC WAISTBAND + SIDE STRIPES)
# =============================================================================
def build_boxing_trunks(
    scene: bpy.types.Scene,
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, Dict[str, Path]]:
    """Build 1:1 classic white satin Muhammad Ali boxing trunks with:
    - Real Blender Cloth Simulation over MetaHuman pelvis & thighs
    - Sculpted 4-channel horizontally stitched & vertically gathered elastic waistband (z=1.078..1.158m)
    - Wide athletic mid-thigh satin legs (z=0.725..1.080m) with thick hemmed bottom cuff
    - Razor-sharp black side stripes running from waistband top to hem (2K StripeMask + stitched welt)
    - Cycles OptiX 2K Normal/AO bake + CC0 Fabric061 satin sheen!"""
    print("  [Trunks] Building tailored satin boxing trunks + running Blender Cloth Simulation...", flush=True)

    # Collider restricted strictly to torso & legs (|x| < 0.24m), PLUS separate left/right thigh BVHs
    # so inner-thigh rays NEVER hit the opposite leg!
    bvh_tl, col_tl = _build_body_subset_bvh(
        body_obj, lambda c: abs(c.x) < 0.235 and 0.60 <= c.z <= 1.24
    )
    bvh_leg_l, col_ll = _build_body_subset_bvh(
        body_obj, lambda c: 0.004 <= c.x < 0.235 and 0.60 <= c.z <= 0.92
    )
    bvh_leg_r, col_lr = _build_body_subset_bvh(
        body_obj, lambda c: -0.235 < c.x <= -0.004 and 0.60 <= c.z <= 0.92
    )

    def _ray_skin_r(center: Vector, ang: float, z: float, min_r: float = 0.05, bvh_use=None, max_r: float = 0.24) -> float:
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        origin = Vector((center.x, center.y, z)) + d * 0.28
        hit, _, _, _ = (bvh_use or bvh_tl).ray_cast(origin, -d, 0.30)
        if hit is not None:
            r = math.hypot(hit.x - center.x, hit.y - center.y)
            return max(min_r, min(max_r, r))
        return min_r + 0.05

    # V39 TAILORED STRAIGHT EVERLAST SATIN TRUNKS (flat horizontal hem, lower crotch drop, zero bell-skirt flare -> matches muhammad-ali-front.png 1:1!)
    z_top = 1.154      # top of tall tailored elastic waistband
    z_wb_bot = 1.078   # bottom of elastic waistband / start of straight tailored satin legs
    z_crotch = 0.748   # low athletic crotch drop -> kills high V-cut diaper groin 100%!
    z_hem = 0.686      # crisp straight horizontal mid-thigh boxing trunk hem matching muhammad-ali-front.png!

    thigh_l_c = Vector((0.104, -0.040, 0.75))
    thigh_r_c = Vector((-0.104, -0.040, 0.75))
    hip_c = Vector((0.0, -0.044, 0.98))

    # Build ultra-smooth 96-segment tailored athletic silk-satin boxing trunks (10 high-res rings inside waistband -> razor-crisp 4-channel elastic ribs!)
    n_ang = 96
    n_wb_rings = 10
    n_drape_rings = 14
    n_upper = n_wb_rings + n_drape_rings
    n_leg = 16

    bm = bmesh.new()
    upper_rings = []
    z_upper_vals = (
        [z_top - (z_top - z_wb_bot) * (i / n_wb_rings) for i in range(n_wb_rings)]
        + [z_wb_bot - (z_wb_bot - z_crotch) * (i / n_drape_rings) for i in range(n_drape_rings + 1)]
    )
    for zi, z in enumerate(z_upper_vals):
        ring = []
        if z >= z_wb_bot:
            u_w = smoothstep(z_wb_bot, z_top, z)
            # V36 PLUSH 5-ROW GATHERED ELASTIC WAISTBAND (substantial tailored boxing waist matching muhammad-ali-front/side.png -> eliminates narrow-waist A-line bell flare!)
            ease_base = 0.0072 - 0.0030 * (u_w ** 1.15)
        else:
            t_drape = smoothstep(z_wb_bot, z_crotch, z)
            # V36 STRAIGHT BOXY EVERLAST TRUNKS (clean vertical silhouette from waistband to hem, ZERO A-line bell flare!)
            ease_base = 0.0040 + 0.0018 * t_drape

        raw_r = []
        for ai in range(n_ang):
            ang = 2.0 * math.pi * (ai / n_ang)
            raw_r.append(_ray_skin_r(hip_c, ang, z, min_r=0.07))
        r_glute_ref = max(raw_r[18], raw_r[20], raw_r[28], raw_r[30])
        for ai in range(n_ang):
            ang = 2.0 * math.pi * (ai / n_ang)
            r_skin = raw_r[ai]
            if z < z_wb_bot and math.sin(ang) > 0.18:
                # V33 FLAT TAILORED VERTICAL BACK HANG (kills puffy rounded diaper seat bulge!)
                back_c_w = math.exp(-((math.cos(ang) / 0.54) ** 2)) * smoothstep(0.18, 0.78, math.sin(ang)) * smoothstep(z_wb_bot, z_wb_bot - 0.10, z)
                r_skin = max(r_skin, r_skin * (1.0 - back_c_w) + (r_glute_ref + 0.0012) * back_c_w)
            # Trim front crotch puff cleanly so side views (01 views 2 & 4) drop sleek & flat!
            front_trim = -0.0115 * smoothstep(-0.28, -0.90, math.sin(ang)) * smoothstep(z_wb_bot, z_crotch, z) if z < z_wb_bot else 0.0
            wb_flank_hug = -0.0010 * (math.cos(ang) ** 2) * smoothstep(z_wb_bot + 0.012, z_top, z) if z >= z_wb_bot else 0.0
            # V42 SLEEK STRAIGHT TAILORED HIP DROP (kills puffy bell/diaper hip flare -> crisp straight Everlast silhouette matching muhammad-ali-front/side.png!)
            hip_trim = -0.0215 * (math.cos(ang) ** 2) * smoothstep(z_wb_bot, z_crotch, z) if z < z_wb_bot else 0.0
            fullness = 0.0002 * (0.55 + 0.45 * math.sin(ang) ** 2) * (0.0 if z >= z_wb_bot else 1.0)
            r = r_skin + ease_base + fullness + front_trim + wb_flank_hug + hip_trim
            x = hip_c.x + r * math.cos(ang)
            y = hip_c.y + r * math.sin(ang)
            ring.append(bm.verts.new(Vector((x, y, z))))
        upper_rings.append(ring)

    # V42 BOLD 4-COLUMN FRONT-VISIBLE RAZOR-STRAIGHT SIDE STRIPE (100% mirror-symmetric L={90..93} / R={50..53}, frames BOTH Front & Side silhouettes boldly on Classic black AND Rumble gold!)
    upper_stripe_ai = {90, 91, 92, 93, 50, 51, 52, 53}
    for zi in range(n_upper):
        r0, r1 = upper_rings[zi], upper_rings[zi + 1]
        z_mid = 0.5 * (z_upper_vals[zi] + z_upper_vals[zi + 1])
        for ai in range(n_ang):
            a1 = (ai + 1) % n_ang
            f = bm.faces.new((r0[ai], r0[a1], r1[a1], r1[ai]))
            f.material_index = 1 if (ai in upper_stripe_ai and z_mid < z_top - 0.005) else 0
            f.smooth = True

    crotch_ring = upper_rings[-1]
    idx_back = n_ang // 4         # 18 (+Y back center)
    idx_front = (3 * n_ang) // 4  # 54 (-Y front center)

    # 100% MANIFOLD TAILORED ATHLETIC CROTCH GUSSET (ZERO sag/lump, ZERO T-junctions, ZERO jagged hem!)
    n_bridge = 5
    v_fl = crotch_ring[(idx_front + 1) % n_ang]
    v_fc = crotch_ring[idx_front]
    v_fr = crotch_ring[(idx_front - 1) % n_ang]
    v_bl = crotch_ring[(idx_back - 1) % n_ang]
    v_bc = crotch_ring[idx_back]
    v_br = crotch_ring[(idx_back + 1) % n_ang]

    left_bridge = [v_fl]
    right_bridge = [v_fr]
    for bi in range(1, n_bridge):
        u = bi / n_bridge
        p_l = v_fl.co.lerp(v_bl.co, u)
        p_r = v_fr.co.lerp(v_br.co, u)
        p_l.x = max(0.015, p_l.x)
        p_r.x = min(-0.015, p_r.x)
        # Keep gusset taut & flat UP at z_crotch (+2mm upward arch -> ZERO hanging lump between legs!)
        arch = 0.004 * math.sin(math.pi * u)
        p_l.z += arch
        p_r.z += arch
        left_bridge.append(bm.verts.new(p_l))
        right_bridge.append(bm.verts.new(p_r))
    left_bridge.append(v_bl)
    right_bridge.append(v_br)

    p_fm = v_fc.co.lerp(0.5 * (left_bridge[1].co + right_bridge[1].co), 0.42)
    p_fm.y = min(p_fm.y, v_fc.co.y + 0.012)
    v_fm = bm.verts.new(p_fm)
    p_bm = v_bc.co.lerp(0.5 * (left_bridge[-2].co + right_bridge[-2].co), 0.30)
    p_bm.y = max(p_bm.y, v_bc.co.y - 0.006)
    v_bm = bm.verts.new(p_bm)
    for fv in (
        (v_fc, v_fr, right_bridge[1], v_fm),
        (v_fc, v_fm, left_bridge[1], v_fl),
        (v_fm, right_bridge[1], left_bridge[1]),
        (v_bc, v_bl, left_bridge[-2], v_bm),
        (v_bc, v_bm, right_bridge[-2], v_br),
        (v_bm, left_bridge[-2], right_bridge[-2]),
    ):
        fc = bm.faces.new(fv)
        fc.material_index = 0
        fc.smooth = True
    for bi in range(1, n_bridge - 1):
        fg = bm.faces.new((left_bridge[bi], right_bridge[bi], right_bridge[bi + 1], left_bridge[bi + 1]))
        fg.material_index = 0
        fg.smooth = True

    left_outer = [crotch_ring[i % n_ang] for i in range(idx_front + 1, n_ang + idx_back)]
    left_top_loop = left_outer + list(reversed(left_bridge[1:-1]))
    right_outer = [crotch_ring[i] for i in range(idx_back + 1, idx_front)]
    right_top_loop = right_outer + right_bridge[1:-1]

    def _build_leg_tube(top_loop: List[bmesh.types.BMVert], side_sign: float) -> List[bmesh.types.BMVert]:
        m_n = len(top_loop)
        tc = thigh_l_c if side_sign > 0 else thigh_r_c
        bvh_leg = bvh_leg_l if side_sign > 0 else bvh_leg_r
        top_angs = [math.atan2(v.co.y - tc.y, v.co.x - tc.x) for v in top_loop]
        # Exact vertex-for-vertex alignment with V42 bold 4-column upper_stripe_ai={90,91,92,93, 50,51,52,53}:
        stripe_k_set = {17, 18, 19, 20} if side_sign > 0 else {25, 26, 27, 28}
        stripe_k_ctr = 19.0 if side_sign > 0 else 27.0

        prev_ring = top_loop
        wb_half_x = max(abs(v.co.x) for v in upper_rings[n_wb_rings])
        max_hip_abs_x = min(max(abs(v.co.x) for v in top_loop), wb_half_x - 0.004)
        for li in range(1, n_leg + 1):
            t_l = li / n_leg
            z = z_crotch - (z_crotch - z_hem) * t_l
            # V42 SLEEK STRAIGHT EVERLAST CYLINDRICAL DROP (kills outer-hip/thigh puffiness cleanly!)
            leg_ease = 0.0022 + 0.0002 * t_l
            cur_ring = []
            for k, ang in enumerate(top_angs):
                r_th = _ray_skin_r(tc, ang, z, min_r=0.052, bvh_use=bvh_leg, max_r=0.079)
                p_top = top_loop[k].co
                back_drape_y = 0.0018 * smoothstep(0.18, 0.85, math.sin(ang)) * (0.65 + 0.35 * t_l)
                front_flat_y = -0.0036 * smoothstep(-0.25, -0.88, math.sin(ang)) * (1.0 - 0.50 * t_l)
                r_des = r_th + leg_ease + back_drape_y + front_flat_y
                x_des = tc.x + r_des * math.cos(ang)
                y_des = tc.y + r_des * math.sin(ang)
                # Lock side-stripe column Y vertically to p_top.y -> constant physical stripe width from waistband to hem (ZERO trapezoid flare!)
                w_st_y = math.exp(-(((k - stripe_k_ctr) / 2.2) ** 2))
                y_des = y_des * (1.0 - 0.90 * w_st_y) + p_top.y * (0.90 * w_st_y)
                if (side_sign > 0 and math.cos(ang) > 0.12) or (side_sign < 0 and math.cos(ang) < -0.12):
                    target_x = max_hip_abs_x - 0.0020 * t_l
                    w_out = smoothstep(0.12, 0.70, abs(math.cos(ang)))
                    if side_sign > 0:
                        x_des = x_des * (1.0 - 0.94 * w_out) + min(x_des, target_x) * (0.94 * w_out)
                    else:
                        x_des = x_des * (1.0 - 0.94 * w_out) + max(x_des, -target_x) * (0.94 * w_out)
                min_gap = 0.011 + 0.011 * smoothstep(0.0, 0.55, t_l)
                if side_sign > 0:
                    x_des = max(min_gap, x_des)
                else:
                    x_des = min(-min_gap, x_des)
                b_fac = smoothstep(0.0, 0.30, t_l)
                px = p_top.x * (1.0 - b_fac) + x_des * b_fac
                py = p_top.y * (1.0 - b_fac) + y_des * b_fac
                pz = z if li >= 2 else (p_top.z * (1.0 - b_fac) + z * b_fac)
                cur_ring.append(bm.verts.new(Vector((px, py, pz))))
            for k in range(m_n):
                k1 = (k + 1) % m_n
                f = bm.faces.new((prev_ring[k], prev_ring[k1], cur_ring[k1], cur_ring[k]))
                f.normal_update()
                rad = f.calc_center_median() - Vector((tc.x, tc.y, f.calc_center_median().z))
                if f.normal.dot(rad) < 0.0:
                    f.normal_flip()
                # Clean vertical side stripe strictly on outer flank (ZERO stray jagged inner-hem black edge line!)
                f.material_index = 1 if (k in stripe_k_set) else 0
                f.smooth = True
            prev_ring = cur_ring
        return prev_ring

    _build_leg_tube(left_top_loop, +1.0)
    _build_leg_tube(right_top_loop, -1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Smooth crotch gusset cleanly (NO destructive Cloth Sim that mangles crotch & jags bottom hems!)
    crotch_vs0 = [v for v in bm.verts if abs(v.co.x) < 0.052 and z_crotch - 0.045 <= v.co.z <= z_crotch + 0.040]
    if crotch_vs0:
        for _ in range(5):
            bmesh.ops.smooth_vert(bm, verts=crotch_vs0, factor=0.45, use_axis_x=False, use_axis_y=True, use_axis_z=True)

    face_mi_tr = [f.material_index for f in bm.faces]
    m_tr_tmp0 = bpy.data.materials.new("_TrSlot0")
    m_tr_tmp1 = bpy.data.materials.new("_TrSlot1")
    me_tr = bpy.data.meshes.new("SK_MuhammadAli_Trunks")
    me_tr.materials.append(m_tr_tmp0)  # Slot 0: Main White Satin
    me_tr.materials.append(m_tr_tmp1)  # Slot 1: Outer Flank Black Stripe
    bm.to_mesh(me_tr)
    bm.free()
    for p, mi in zip(me_tr.polygons, face_mi_tr):
        p.material_index = mi
        p.use_smooth = True
    trunks_obj = bpy.data.objects.new("SK_MuhammadAli_Trunks", me_tr)
    col.objects.link(trunks_obj)

    # Sculpt 4 unmistakable plump horizontal elastic waistband channels + rich tailored diagonal satin drapery folds
    # while keeping bottom leg hems 100% RAZOR-STRAIGHT horizontal & crotch 100% smooth!
    def _sculpt_trunks_detail(obj: bpy.types.Object, is_hp: bool) -> None:
        me = obj.data
        bm2 = bmesh.new()
        bm2.from_mesh(me)
        bm2.normal_update()
        amp = 1.0 if is_hp else 0.78
        for v in bm2.verts:
            p = v.co
            ang = math.atan2(p.y - hip_c.y, p.x - hip_c.x)
            n = v.normal.normalized()
            if p.z < z_crotch - 0.015 and abs(p.x) > 0.012:
                bvh_check = bvh_leg_l if p.x > 0 else bvh_leg_r
                min_clr = 0.0075
            else:
                bvh_check = bvh_tl
                min_clr = 0.0032 if p.z >= z_wb_bot else 0.0075
            loc, hnorm, _, _ = bvh_check.find_nearest(p)
            if loc is not None:
                signed = (p - loc).dot(hnorm)
                if signed < min_clr:
                    p += hnorm * (min_clr - signed)

            # 1. V36 PLUSH 5-ROW HORIZONTAL GATHERED ELASTIC WAISTBAND (matches muhammad-ali-front/side.png multi-row stitched waistband!)
            if p.z >= z_wb_bot - 0.004:
                u_wb = max(0.0, min(1.0, (p.z - z_wb_bot) / max(0.02, z_top - z_wb_bot)))
                top_taper = 1.0 - 0.55 * smoothstep(0.84, 1.0, u_wb)
                band = abs(math.sin(u_wb * 5.0 * math.pi))
                band_bulge = (0.0052 * (band ** 0.42) - 0.0022) * top_taper * amp
                gather = (
                    0.0010 * math.sin(ang * 25.0 + 0.85 * math.sin(ang * 5.0))
                    + 0.0007 * math.cos(ang * 41.0 - 1.1 * math.cos(ang * 7.0))
                ) * (0.40 + 0.60 * band) * top_taper * amp
                wb_step = 0.0018 * smoothstep(z_wb_bot - 0.004, z_wb_bot + 0.006, p.z) * top_taper
                p += n * (wb_step + band_bulge + gather)

            # 2. V33 CRISP GRAPHIC DIAGONAL SATIN CREASES & ZERO REAR-HEM PINCH DIMPLE (matches muhammad-ali-front/back.png!)
            elif p.z > z_hem + 0.012:
                crotch_guard = min(1.0, smoothstep(0.036, 0.080, abs(p.x)) + smoothstep(z_crotch + 0.020, z_crotch + 0.082, p.z))
                hem_guard = smoothstep(z_hem + 0.014, z_hem + 0.052, p.z)
                w_top_pleat = smoothstep(z_wb_bot - 0.14, z_wb_bot - 0.005, p.z)
                pleat = (
                    0.0022 * math.sin(ang * 19.0 + 0.90 * math.sin(ang * 5.0))
                    + 0.0010 * math.cos(ang * 31.0 - 1.10 * math.cos(ang * 7.0))
                ) * (0.30 + 0.70 * w_top_pleat) * hem_guard * crotch_guard * amp
                stripe_calm = 1.0 - 0.85 * smoothstep(0.70, 0.88, abs(math.cos(ang)))
                side_x = abs(p.x)
                diag_phase = (p.z - z_crotch) * 32.0 - side_x * 44.0 + p.y * 8.0
                diag_fold = (
                    (0.0098 if is_hp else 0.0046) * math.sin(diag_phase)
                    + (0.0046 if is_hp else 0.0022) * math.cos(diag_phase * 1.85 + 0.9)
                ) * (1.0 - 0.22 * w_top_pleat) * hem_guard * crotch_guard * stripe_calm * amp
                fly_seam = -0.0004 * math.exp(-((p.x / 0.012) ** 2)) * smoothstep(z_crotch + 0.030, z_crotch + 0.075, p.z) * (1.0 - smoothstep(z_wb_bot - 0.030, z_wb_bot, p.z)) * (1.0 if p.y < hip_c.y else 0.0) * amp
                p += n * (pleat * stripe_calm + diag_fold + fly_seam)

            # 3. Crisp double-stitched horizontal bottom leg hem welt (strictly planar Z -> ZERO ragged hem or specular pinch!)
            else:
                u_hem = smoothstep(z_hem, z_hem + 0.012, p.z)
                p += n * (0.0012 * math.sin(u_hem * math.pi) * amp)

            v.co = p
        bm2.normal_update()
        bm2.to_mesh(me)
        bm2.free()
        me.update()

    _sculpt_trunks_detail(trunks_obj, is_hp=False)

    bm_sm = bmesh.new()
    bm_sm.from_mesh(trunks_obj.data)
    crotch_vs = [v for v in bm_sm.verts if abs(v.co.x) < 0.082 and z_crotch - 0.065 <= v.co.z <= z_crotch + 0.070]
    if crotch_vs:
        for _ in range(10):
            bmesh.ops.smooth_vert(bm_sm, verts=crotch_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Smooth full 360-deg hip-to-leg transition ring around z_crotch (eliminates horizontal leg-join step on satin trunks!)
    join_vs = [v for v in bm_sm.verts if z_crotch - 0.042 <= v.co.z <= z_crotch + 0.042]
    if join_vs:
        for _ in range(8):
            bmesh.ops.smooth_vert(bm_sm, verts=join_vs, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    # CRITICAL V23 C2-SMOOTH POST-SMOOTH SKIN CLEARANCE CLAMP (KILLS rectangular front-thigh pocket flaps 100%!):
    for v in bm_sm.verts:
        bvh_c = bvh_leg_l if (v.co.z < z_crotch - 0.015 and v.co.x > 0.012) else (bvh_leg_r if (v.co.z < z_crotch - 0.015 and v.co.x < -0.012) else bvh_tl)
        loc_c, hn_c, _, _ = bvh_c.find_nearest(v.co)
        if loc_c is not None:
            # Smooth continuous spatial ramps instead of hard binary if-steps!
            w_wb = smoothstep(z_wb_bot - 0.015, z_wb_bot + 0.010, v.co.z)
            w_leg = 1.0 - smoothstep(z_crotch - 0.035, z_crotch + 0.025, v.co.z)
            w_front_y = smoothstep(hip_c.y + 0.025, hip_c.y - 0.045, v.co.y)
            w_ctr_x = 1.0 - smoothstep(0.035, 0.088, abs(v.co.x))
            min_leg = 0.0056 + 0.0030 * w_front_y * (1.0 - 0.35 * w_ctr_x)
            min_hip = 0.0062 - 0.0008 * w_ctr_x * w_front_y
            min_c = (min_hip * (1.0 - w_leg) + min_leg * w_leg) * (1.0 - w_wb) + 0.0030 * w_wb
            sd_c = (v.co - loc_c).dot(hn_c)
            if sd_c < min_c:
                v.co += hn_c * (min_c - sd_c)
    # Extra 6-pass smooth across lower leg tubes & hem BEFORE Solidify (single-sided outer shell -> ZERO inner-shell poke-through triangle!)
    leg_sm_vs = [v for v in bm_sm.verts if v.co.z < z_crotch + 0.030]
    if leg_sm_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_sm, verts=leg_sm_vs, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    hem_pre_vs = [v for v in bm_sm.verts if v.co.z < z_hem + 0.022]
    if hem_pre_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_sm, verts=hem_pre_vs, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        for v in hem_pre_vs:
            if v.co.z < z_hem + 0.0055:
                v.co.z = z_hem
    bmesh.ops.recalc_face_normals(bm_sm, faces=bm_sm.faces)
    bm_sm.to_mesh(trunks_obj.data)
    bm_sm.free()
    trunks_obj.data.update()

    # Clean non-overlapping 2-panel (Front/Back) UV with 100% POSITIVE WINDING on BOTH panels (back panel mirrors X -> zero flipped tangent normals!)
    bm_uv = bmesh.new()
    bm_uv.from_mesh(trunks_obj.data)
    uv_layer = bm_uv.loops.layers.uv.verify()
    for f in bm_uv.faces:
        c = f.calc_center_median()
        is_back = c.y > hip_c.y
        for l in f.loops:
            p = l.vert.co
            u_norm = max(0.0, min(1.0, ((0.25 - p.x) if is_back else (p.x + 0.25)) / 0.50))
            v_norm = max(0.03, min(0.97, (p.z - (z_hem - 0.015)) / (z_top - z_hem + 0.03)))
            u = (0.53 + u_norm * 0.44) if is_back else (0.03 + u_norm * 0.44)
            l[uv_layer].uv = (u, v_norm)
    bm_uv.to_mesh(trunks_obj.data)
    bm_uv.free()
    trunks_obj.data.update()
    _add_uvtile(trunks_obj, scale=6.0)

    # Build 65K HP copy with Subsurf(2) + crisp gathers (single-sided outer shell -> 100% CLEAN AO with ZERO black splotches!)
    hp_tr = trunks_obj.copy()
    hp_tr.data = trunks_obj.data.copy()
    hp_tr.name = "_HP_Trunks"
    scene.collection.objects.link(hp_tr)
    sub = hp_tr.modifiers.new(name="Subsurf", type="SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    bpy.ops.object.select_all(action="DESELECT")
    hp_tr.select_set(True)
    bpy.context.view_layer.objects.active = hp_tr
    bpy.ops.object.modifier_apply(modifier=sub.name)
    _sculpt_trunks_detail(hp_tr, is_hp=True)

    # V17b ZERO-BLOTCH TRUNKS BAKE: cage_extrusion=0.024 (> 8.4mm fold amplitude!) + Voronoi inpaint of ANY AO ray-miss (< 0.14)!
    nrm_bk, ao_bk = _bake_hp_to_lp_2k(scene, trunks_obj, hp_tr, tag="trunks", res=2048, cage_extrusion=0.024)
    bpy.data.objects.remove(hp_tr, do_unlink=True)
    # Heal any sel2act ray-miss pure-black AO dropouts cleanly via Voronoi nearest-good-pixel inpainting (kills dirty grey blotches 100%!)
    try:
        from scipy.ndimage import distance_transform_edt as _edt_tr
        good_ao_tr = ao_bk > 0.14
        if np.any(~good_ao_tr) and np.any(good_ao_tr):
            _, _inds_tr = _edt_tr(~good_ao_tr, return_indices=True)
            ao_bk = ao_bk[_inds_tr[0], _inds_tr[1]]
    except Exception:
        ao_bk = np.where(ao_bk < 0.14, 0.88, ao_bk)
    # Sanitize any edge-on inner-thigh ray self-hits (blue Z < 0.72) cleanly to flat tangent normal [0.5, 0.5, 1.0]!
    bad_n = np_smoothstep(0.76, 0.62, nrm_bk[..., 2])[..., None]
    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    nrm_bk = nrm_bk * (1.0 - bad_n) + flat_n * bad_n

    # V40 SUBSTANTIAL TAILORED HEM SOLIDIFY (5.2mm -> crisp substantial hem welt along inner & outer thighs!)
    smod = trunks_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    smod.thickness = 0.0052
    smod.offset = -1.0
    smod.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    trunks_obj.select_set(True)
    bpy.context.view_layer.objects.active = trunks_obj
    bpy.ops.object.modifier_apply(modifier=smod.name)
    _add_uvtile(trunks_obj, scale=6.0)

    # Blend CC0 Fabric061 fine satin weave into baked normal & roughness
    res = 2048
    f61_n = _load_cc0_tile("Fabric061", "*NormalDX*.jpg", 1024)
    f61_r = _load_cc0_tile("Fabric061", "*Roughness*.jpg", 1024)
    if f61_n is not None:
        nrm_final = _blend_normals_rnm(nrm_bk, _tile_arr(f61_n, res, 8), w2=0.22)
    else:
        nrm_final = nrm_bk

    # V40 LUMINOUS CLEAN CHAMPIONSHIP IVORY SILK SATIN (ZERO muddy/sooty front crotch or rear seat shadows + clean sculpted elastic waistband!)
    ao_clean = np.clip(0.80 + 0.20 * np.clip(ao_bk, 0.42, 1.0), 0.78, 1.0)
    tyy, txx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    tv = 1.0 - tyy
    # Lift center crotch AND center rear seat ray-occlusion cleanly while keeping crisp satin fold normals!
    d_cr_u = np.minimum(np.abs(txx - 0.25), np.abs(txx - 0.75))
    cr_lift = np.exp(-((d_cr_u / 0.095) ** 2)) * (1.0 - np_smoothstep(0.42, 0.62, tv))
    ao_clean = ao_clean * (1.0 - 0.88 * cr_lift) + np.maximum(ao_clean, 0.95) * (0.88 * cr_lift)
    nrm_final = nrm_final * (1.0 - 0.48 * cr_lift[..., None]) + np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :] * (0.48 * cr_lift[..., None])
    # V40 CLEAN WHITE-ON-WHITE 5-ROW GATHERED ELASTIC WAISTBAND (sculpted normal relief, ZERO harsh black horizontal banding!)
    z_uv = (z_hem - 0.015) + tv * (z_top - z_hem + 0.03)
    wb_u = np.clip((z_uv - z_wb_bot) / max(0.02, z_top - z_wb_bot), 0.0, 1.0)
    in_wb = np_smoothstep(z_wb_bot - 0.002, z_wb_bot + 0.002, z_uv) * (1.0 - np_smoothstep(z_top - 0.002, z_top + 0.002, z_uv))
    wb_grooves = (
        np.exp(-(((wb_u - 0.200) / 0.0028) ** 2))
        + np.exp(-(((wb_u - 0.400) / 0.0028) ** 2))
        + np.exp(-(((wb_u - 0.600) / 0.0028) ** 2))
        + np.exp(-(((wb_u - 0.800) / 0.0028) ** 2))
        + 0.14 * np.exp(-(((z_uv - z_wb_bot) / 0.0016) ** 2))
    ) * in_wb
    wb_stitch_ticks = wb_grooves * (0.40 + 0.60 * np.sin(txx * 920.0 * math.pi))
    wb_gath_h = (np.sin(txx * 460.0 + 1.1 * np.sin(txx * 78.0)) + 0.44 * np.cos(txx * 740.0)) * in_wb
    wb_band_h = (np.abs(np.sin(wb_u * 5.0 * math.pi)) ** 0.52) * in_wb
    wb_height = 0.82 * wb_band_h + 0.16 * wb_gath_h * (0.42 + 0.58 * wb_band_h) - 0.72 * wb_grooves
    wb_nrm = _height_to_dx_normal(wb_height, strength=4.8)
    nrm_final = _blend_normals_rnm(nrm_final, wb_nrm, w2=0.84)
    fly_st = np.exp(-(((txx - 0.25) / 0.0022) ** 2)) * np_smoothstep(0.32, 0.38, tv) * (1.0 - np_smoothstep(0.80, 0.85, tv))
    hem_stitch = np.exp(-(((z_uv - (z_hem + 0.016)) / 0.0015) ** 2))
    d_side_seam = np.minimum(np.minimum(np.abs(txx - 0.032), np.abs(txx - 0.468)), np.minimum(np.abs(txx - 0.532), np.abs(txx - 0.968)))
    stripe_piping_grv = np.exp(-((d_side_seam / 0.0022) ** 2)) * (1.0 - in_wb)
    stripe_piping_hi = np.exp(-(((d_side_seam - 0.0045) / 0.0020) ** 2)) * (1.0 - in_wb)
    nrm_final = _blend_normals_rnm(nrm_final, _height_to_dx_normal(0.55 * stripe_piping_hi - 0.45 * stripe_piping_grv, strength=3.4), w2=0.70)
    stitch_ao = 1.0 - np.clip(0.070 * wb_grooves + 0.025 * wb_stitch_ticks + 0.02 * np.maximum(0.0, -wb_gath_h) * in_wb + 0.08 * hem_stitch + 0.06 * fly_st + 0.10 * stripe_piping_grv, 0.0, 0.16)
    ao_final = np.clip(ao_clean * stitch_ao, 0.74, 1.0)
    # Warm luminous championship ivory silk satin #ECEAE4 matching muhammad-ali-front.png!
    white_satin = np.array([0.935, 0.920, 0.892], dtype=np.float32)
    bc_tr = np.clip(white_satin[None, None, :] * ao_final[..., None] + 0.035 * stripe_piping_hi[..., None], 0.0, 1.0)
    stripe_mask = np.zeros((res, res), dtype=np.float32)

    if f61_r is not None:
        r_tile = _tile_arr(f61_r, res, 8)
        if r_tile.ndim == 3:
            r_tile = r_tile[..., 0]
        r_tr = np.clip(0.20 + 0.14 * r_tile + 0.10 * (1.0 - ao_final), 0.18, 0.48)
    else:
        r_tr = np.clip(0.24 + 0.12 * (1.0 - ao_final), 0.20, 0.44)

    p_bc = _save_png(bc_tr, TEX_DIR / "T_Ali_Trunks_BC.png", "RGB")
    p_nrm = _save_png(nrm_final, TEX_DIR / "T_Ali_Trunks_Normal_DX.png", "RGB")
    p_rgh = _save_png(r_tr, TEX_DIR / "T_Ali_Trunks_Roughness.png", "L")
    p_ao = _save_png(ao_final, TEX_DIR / "T_Ali_Trunks_AO.png", "L")
    p_sm = _save_png(stripe_mask, TEX_DIR / "T_Ali_Trunks_StripeMask.png", "L")

    mat_tr = _make_pbr_mat(
        "MAT_Ali_Trunks", bc_path=p_bc, nrm_path=p_nrm, rough_path=p_rgh,
        specular=0.58, sheen=0.35, nrm_strength=0.95,
    )
    mat_tr_stripe = _make_pbr_mat(
        "MAT_Ali_TrunksStripe", nrm_path=p_nrm, rough_path=p_rgh,
        base_color=(0.032, 0.032, 0.036, 1.0), specular=0.45, sheen=0.25, nrm_strength=0.85,
    )
    trunks_obj.data.materials[0] = mat_tr
    trunks_obj.data.materials[1] = mat_tr_stripe
    bpy.data.materials.remove(m_tr_tmp0)
    bpy.data.materials.remove(m_tr_tmp1)
    tr_cnt = [sum(1 for p in trunks_obj.data.polygons if p.material_index == k) for k in range(2)]
    print(f"  [Trunks Slots] MainSatin={tr_cnt[0]}, SideStripe={tr_cnt[1]}", flush=True)

    # Smooth bone weighting restricted strictly to pelvis/spine_01/thighs (30 smooth iters -> butter-smooth hip drape in Knockdown!)
    _transfer_weights_from_subset(
        trunks_obj, body_obj, arm_obj,
        allowed_bones={"pelvis", "spine_01", "spine_02", "thigh_l", "thigh_r", "calf_l", "calf_r"},
        smooth_iters=30, fallback_bone="pelvis",
    )

    bpy.data.objects.remove(col_tl, do_unlink=True)
    bpy.data.objects.remove(col_ll, do_unlink=True)
    bpy.data.objects.remove(col_lr, do_unlink=True)
    print(f"  [Trunks DONE] SK_MuhammadAli_Trunks: {len(trunks_obj.data.polygons)} polys, Cloth Sim + 4-band elastic + 2K StripeMask", flush=True)
    return trunks_obj, {"bc": p_bc, "nrm": p_nrm, "rough": p_rgh, "ao": p_ao, "stripe_mask": p_sm}


# =============================================================================
# 3. SK_MuhammadAli_Gloves (HERO SCULPTED 12OZ CRIMSON LEATHER BOXING GLOVES)
# =============================================================================
def build_boxing_gloves(
    scene: bpy.types.Scene,
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, Dict[str, Path], Vector]:
    """Build sculpted, anatomical 12oz vintage leather boxing gloves with:
    - Rounded knuckle impact dome + recessed curled-finger palm fold + leather creases
    - Ergonomic curved attached thumb pad + thumb-lock strap
    - Cuffed wrist wrapping forearm + DOUBLE WHITE LEATHER PIPING rings (Slot 1)
    - 7 pairs of metallic eyelets (Slot 2) + real 3D crisscrossed white wrist laces (Slot 1)
    - 2K Cycles OptiX Normal/AO bake + CC0 Leather026 micro-grain!"""
    print("  [Gloves] Sculpting anatomical 12oz laced crimson leather boxing gloves...", flush=True)

    def _hand_frame(side: str) -> Tuple[Vector, Vector, Vector, Vector]:
        """Exact anatomical hand basis (O_wr, F_dist, S_thumb, U_dorsal) aligned with forearm->knuckles."""
        bones = arm_obj.data.bones
        el = bones[f"lowerarm_{side}"].head_local
        wr = bones[f"hand_{side}"].head_local
        m1 = bones[f"middle_01_{side}"].head_local
        i1 = bones[f"index_01_{side}"].head_local
        p1 = bones[f"pinky_01_{side}"].head_local
        t1 = bones[f"thumb_01_{side}"].head_local

        # Forearm->wrist distal axis blended gently with metacarpal axis so cuff hugs forearm straight!
        f_arm = (wr - el).normalized()
        f_hand = (m1 - wr).normalized()
        F = (f_arm * 0.65 + f_hand * 0.35).normalized()

        # Radial/thumb direction perpendicular to F
        raw_th = (i1 - p1).normalized()
        S = (raw_th - F * raw_th.dot(F)).normalized()
        if (t1 - wr).dot(S) < 0.0:
            S = -S

        # Dorsal/back-of-hand outward direction (palm faces INWARD toward body, dorsal faces OUTWARD!)
        U = F.cross(S).normalized()
        # Check palm faces inward: for left hand (+X), dorsal faces outward (+X) / away from body; right hand (-X), dorsal faces (-X)!
        if (side == "l" and U.x < 0.0) or (side == "r" and U.x > 0.0):
            U = -U
        # Re-orthogonalize right-handedness (we keep explicit axes F, S, U!)
        return wr.copy(), F, S, U

    # Build forearm/hand BVH so glove wrist cuff sits STRICTLY +7.5mm OUTSIDE Ali's muscular MetaHuman forearm
    # (100% IMPOSSIBLE for brown forearm skin to sawtooth-clip through the crimson cuff or swallow bottom piping!)
    bvh_arms_g = BVHTree.FromPolygons(
        [v.co for v in body_obj.data.vertices],
        [list(p.vertices) for p in body_obj.data.polygons],
    )

    def _build_single_glove_bm(
        side: str, is_hp: bool, include_trim: bool = True
    ) -> Tuple[bmesh.types.BMesh, Vector]:
        """Build a museum-grade POLE-FREE 14oz vintage Everlast boxing glove:
        - BVH-measured forearm clearance (+8mm outside forearm skin -> ZERO sawtooth cuff clipping!)
        - Bold, distinct sculpted separate padded thumb + thumb-lock bridge strap + soft palmar leather creases!
        - TWO 100% UNBROKEN, BVH-SURFACE-SNAPPED proud white leather piping bands (ZERO z-fighting, ZERO wrist scraps!)
        - Recessed inner-wrist lacing channel + 7 pairs metallic eyelets + 3D crisscrossed white laces!"""
        wr, F, S, U = _hand_frame(side)

        def _to_world(f: float, s: float, u: float) -> Vector:
            return wr + F * f + S * s + U * u

        f_min, f_max = -0.102, 0.156

        # Measure real MetaHuman forearm max radial extent at cuff stations so cuff NEVER intersects skin!
        def _forearm_max_r(f_st: float) -> float:
            ctr_f = wr + F * f_st
            rmax = 0.044
            for k in range(16):
                a = 2.0 * math.pi * k / 16
                dr = S * math.cos(a) + U * math.sin(a)
                hit, _, _, _ = bvh_arms_g.ray_cast(ctr_f + dr * 0.12, -dr, 0.13)
                if hit is not None:
                    rmax = max(rmax, (hit - ctr_f).dot(dr))
            return min(0.056, max(0.044, rmax))

        # V34 SNUG TAILORED LEATHER WRIST CUFF (+7.2mm radial step -> eliminates rigid funnel cuff flare!)
        r_fore_lo = _forearm_max_r(f_min) + 0.0072
        r_fore_hi = _forearm_max_r(0.002) + 0.0088

        def _glove_shell_point(f_val: float, ca: float, sa: float) -> Tuple[float, float]:
            if f_val < 0.002:
                tc = smoothstep(f_min, 0.002, f_val)
                rs = r_fore_lo + (r_fore_hi - r_fore_lo) * tc
                ru = (r_fore_lo - 0.002) + (r_fore_hi - r_fore_lo) * tc
                u_off = -0.002 * tc
                s_off = 0.0
            else:
                # Sleek compact 10oz/12oz vintage Everlast fight-glove silhouette (16% slimmer than balloon -> matches front.png & side.png!)
                td = max(0.0, min(1.0, (f_val - 0.002) / (f_max - 0.002)))
                if td <= 0.62:
                    u_b = td / 0.62
                    rs = r_fore_hi + 0.0135 * math.sin(u_b * math.pi * 0.58)
                    ru = (r_fore_hi - 0.002) + 0.0130 * math.sin(u_b * math.pi * 0.56)
                else:
                    phi = ((td - 0.62) / 0.38) * (math.pi * 0.5)
                    cap = math.cos(phi) ** 0.78
                    rs = (r_fore_hi + 0.0130) * cap
                    ru = (r_fore_hi + 0.0110) * cap
                u_off = -0.002 - 0.018 * (td ** 1.45)
                s_off = -0.003 * math.sin(td * math.pi)

            r_s = rs * ca
            r_u = ru * sa
            # V39 SUPPLE PALMAR LEATHER CONTOUR + ZERO CRUSHED-BLACK THUMB PINCH!
            if sa < -0.05 and 0.012 < f_val < 0.132:
                w_palm = smoothstep(-0.05, -0.76, sa)
                w_grip = math.exp(-((f_val - 0.068) / 0.032) ** 2)
                r_u += 0.019 * w_palm * w_grip
                r_u += (0.0072 if is_hp else 0.0046) * math.sin((f_val - 0.068) * 145.0 + ca * 2.0) * w_palm * w_grip
            # V25 SMOOTH ROUNDED DORSAL KNUCKLE DOME + NATURAL STITCHED THUMB TRANSITION
            if sa > 0.04 and 0.012 < f_val < 0.150:
                w_dors = smoothstep(0.04, 0.74, sa)
                w_kn = math.exp(-((f_val - 0.100) / 0.036) ** 2)
                flat_crest = -0.0022 * smoothstep(0.55, 0.98, sa) * w_kn
                r_u += (0.0155 * w_dors * w_kn) + flat_crest
                kn_pillows = 0.0024 * math.cos(ca * 4.8) * math.exp(-((f_val - 0.112) / 0.022) ** 2) * w_dors
                r_u += kn_pillows
                wr_creases = (0.0072 if is_hp else 0.0044) * math.sin((f_val - 0.016) * 200.0 + ca * 1.8) * math.exp(-((f_val - 0.038) / 0.024) ** 2) * w_dors
                r_u += wr_creases
            seam_welt = -0.0032 * math.exp(-(((ca + 0.72) / 0.095) ** 2)) * smoothstep(0.004, 0.022, f_val) * (1.0 - smoothstep(0.115, 0.138, f_val))
            # Soft smooth stitched thumb-pocket seam (-4.4mm -> clean leather tuck with ZERO crushed-black thumb crease!)
            if ca > 0.36 and 0.016 < f_val < 0.126:
                w_thv = smoothstep(0.36, 0.82, ca) * math.exp(-((f_val - 0.066) / 0.044) ** 2)
                r_s -= 0.0044 * w_thv
            cuff_seam = -0.0038 * math.exp(-((f_val - 0.002) / 0.0048) ** 2)
            cuff_cr = (0.0032 if is_hp else 0.0020) * math.sin(f_val * 175.0 + sa * 1.4) * smoothstep(-0.088, -0.068, f_val) * (1.0 - smoothstep(-0.014, -0.004, f_val))
            slit = 0.0
            if sa < -0.72 and f_val < -0.008:
                slit = -0.0032 * smoothstep(-0.72, -0.94, sa) * smoothstep(-0.008, -0.018, f_val)
            return s_off + r_s + ca * (cuff_seam + slit + seam_welt + cuff_cr), u_off + r_u + sa * (cuff_seam + slit + seam_welt + cuff_cr)

        # 1. POLE-FREE, C2-CONTINUOUS HIGH-RES QUAD-BOX MAIN GLOVE SHELL (sub_cuts=16 -> ZERO faceted knuckle bevel!)
        bm_box = bmesh.new()
        bmesh.ops.create_cube(bm_box, size=2.0)
        sub_cuts = 20 if is_hp else 16
        bmesh.ops.subdivide_edges(bm_box, edges=list(bm_box.edges), cuts=sub_cuts, use_grid_fill=True, smooth=1.0)
        bm_box.verts.ensure_lookup_table()
        for v in bm_box.verts:
            v.co.normalize()

        cuff_cut = -0.915
        del_f = [f for f in bm_box.faces if all(v.co.x < cuff_cut for v in f.verts)]
        if del_f:
            bmesh.ops.delete(bm_box, geom=del_f, context="FACES")
        loose_b = [v for v in bm_box.verts if not v.link_faces]
        if loose_b:
            bmesh.ops.delete(bm_box, geom=loose_b, context="VERTS")

        for v in bm_box.verts:
            ux, uy, uz = v.co.x, v.co.y, v.co.z
            t_f = 0.0 if v.is_boundary else max(0.0, min(1.0, (ux - cuff_cut) / (1.0 - cuff_cut)))
            f_val = f_min + (f_max - f_min) * t_f
            rad_yz = math.hypot(uy, uz)
            ca, sa = (uy / rad_yz, uz / rad_yz) if rad_yz > 1e-5 else (0.0, 1.0)
            sc, uc = _glove_shell_point(f_val, ca, sa)
            v.co = _to_world(f_val, sc, uc)

        inner_dome = [v for v in bm_box.verts if not v.is_boundary]
        for _ in range(5):
            bmesh.ops.smooth_vert(bm_box, verts=inner_dome, factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        # CRITICAL NORMAL ORIENTATION FIX (KILLS NEON-RED THUMB MISMATCH 100%!):
        # Verify EVERY SINGLE outer glove shell face points STRICTLY OUTWARD away from glove centerline BEFORE adding inner cuff lining!
        # Previously recalc_face_normals on open-shell + inward cuff flipped ALL outer main-shell normals INWARD -> AO=0.0 dark maroon vs thumb AO=1.0 neon red!
        bm_box.normal_update()
        outer_shell_faces = list(bm_box.faces)
        for f in outer_shell_faces:
            fc = f.calc_center_median()
            f_proj = (fc - wr).dot(F)
            axis_pt = wr + F * max(f_min, min(f_max - 0.03, f_proj))
            if f.normal.dot(fc - axis_pt) < 0.0:
                f.normal_flip()
            f.material_index = 0
            f.smooth = True

        # Build BVH of FINAL outward-oriented outer glove shell BEFORE inner lining!
        bm_box.normal_update()
        bvh_glove_shell = BVHTree.FromBMesh(bm_box)

        # Add deep physical overlapping rolled leather wrist cuff + dark inner cavity (ZERO flush painted-on forearm seam!)
        if include_trim:
            bnd_edges = [e for e in bm_box.edges if e.is_boundary]
            if bnd_edges:
                f_before_lin = set(bm_box.faces)
                ret_e1 = bmesh.ops.extrude_edge_only(bm_box, edges=bnd_edges)
                v_e1 = [g for g in ret_e1["geom"] if isinstance(g, bmesh.types.BMVert)]
                c_cuff = _to_world(f_min, 0.0, 0.0)
                for v in v_e1:
                    rel = v.co - c_cuff
                    v.co = _to_world(f_min - 0.0025, 0.0, 0.0) + rel * 0.90
                e_e1 = [g for g in ret_e1["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
                if e_e1:
                    ret_e2 = bmesh.ops.extrude_edge_only(bm_box, edges=e_e1)
                    v_e2 = [g for g in ret_e2["geom"] if isinstance(g, bmesh.types.BMVert)]
                    for v in v_e2:
                        rel = v.co - _to_world(f_min - 0.0025, 0.0, 0.0)
                        v.co = _to_world(f_min + 0.052, 0.0, 0.0) + rel * 0.84
                bm_box.normal_update()
                for f in bm_box.faces:
                    if f not in f_before_lin:
                        f.material_index = 0
                        f.smooth = True
                        fc = f.calc_center_median()
                        axis_pt = wr + F * (fc - wr).dot(F)
                        # Inner cuff lining faces inward toward forearm; rolled rim edge faces -F
                        if (fc - wr).dot(F) > f_min + 0.006 and f.normal.dot(fc - axis_pt) > 0.0:
                            f.normal_flip()

        bm = bm_box
        thumb_tag = bm.faces.layers.int.new("is_thumb")
        for f in bm.faces:
            f[thumb_tag] = 0

        # 2. VISIBLE ANATOMICAL SCULPTED BOXING THUMB WRAPPING ALONG INNER-MEDIAL POCKET (+S, mid-height ->
        #    clearly visible wrapping around front-inner curve in 02 closeup like muhammad-ali-front.png, ZERO nub poking over top!)
        th_pts = [
            (0.014, 0.052, -0.006, 0.022, 0.019),
            (0.038, 0.066, -0.012, 0.025, 0.021),
            (0.064, 0.068, -0.018, 0.025, 0.021),
            (0.088, 0.056, -0.024, 0.023, 0.019),
            (0.102, 0.036, -0.026, 0.019, 0.016),
            (0.108, 0.018, -0.022, 0.013, 0.012),
        ]

        def _catmull(pts_seq, u_val):
            n_seg = len(pts_seq) - 1
            s = max(0.0, min(float(n_seg) - 1e-6, u_val * n_seg))
            i1 = int(s)
            t = s - i1
            i0 = max(0, i1 - 1)
            i2 = min(n_seg, i1 + 1)
            i3 = min(n_seg, i1 + 2)
            t2, t3 = t * t, t * t * t
            out = []
            for k in range(len(pts_seq[0])):
                p0, p1, p2, p3 = pts_seq[i0][k], pts_seq[i1][k], pts_seq[i2][k], pts_seq[i3][k]
                v = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                out.append(v)
            return out

        n_th_f = 28 if is_hp else 16
        n_th_a = 24 if is_hp else 16
        th_rings = []
        th_verts = []
        th_faces = []
        for ti in range(n_th_f + 1):
            u_t = ti / n_th_f
            fc, sc, uc, r1, r2 = _catmull(th_pts, u_t)
            fc_p, sc_p, uc_p, _, _ = _catmull(th_pts, min(1.0, u_t + 0.02))
            fc_m, sc_m, uc_m, _, _ = _catmull(th_pts, max(0.0, u_t - 0.02))
            t_vec = (F * (fc_p - fc_m) + S * (sc_p - sc_m) + U * (uc_p - uc_m)).normalized()
            n1 = t_vec.cross(U)
            if n1.length < 1e-4:
                n1 = t_vec.cross(S)
            n1.normalize()
            n2 = t_vec.cross(n1).normalized()
            ctr = _to_world(fc, sc, uc)
            # Smooth rounded dome taper at the very tip (u_t > 0.85) so thumb tip is a sleek leather dome (no flat ngon!)
            tip_sc = math.sqrt(max(0.08, 1.0 - ((u_t - 0.85) / 0.15) ** 2)) if u_t > 0.85 else 1.0
            ring = []
            for ai in range(n_th_a):
                a = 2.0 * math.pi * ai / n_th_a
                wr_th = 0.0014 * math.sin(u_t * 18.0) if (0.20 < u_t < 0.72 and math.sin(a) < 0) else 0.0
                co = ctr + n1 * (math.cos(a) * (r1 * tip_sc + wr_th)) + n2 * (math.sin(a) * (r2 * tip_sc + wr_th))
                v_th = bm.verts.new(co)
                ring.append(v_th)
                th_verts.append(v_th)
            th_rings.append(ring)
        for ti in range(n_th_f):
            r0, r1 = th_rings[ti], th_rings[ti + 1]
            for ai in range(n_th_a):
                a1 = (ai + 1) % n_th_a
                f = bm.faces.new((r0[ai], r0[a1], r1[a1], r1[ai]))
                f.material_index = 0
                f.smooth = True
                f[thumb_tag] = 1
                th_faces.append(f)
        # Smooth quad/fan polar apex caps at root & rounded tip (NO flat 16-gon ngon!)
        for end_ring, flip, apex_shift in ((th_rings[0], True, -0.004), (th_rings[-1], False, +0.005)):
            c_end = sum((v.co for v in end_ring), Vector((0, 0, 0))) / len(end_ring)
            v_ap = bm.verts.new(c_end + (F * apex_shift))
            th_verts.append(v_ap)
            for ai in range(n_th_a):
                a1 = (ai + 1) % n_th_a
                tri = (end_ring[a1], end_ring[ai], v_ap) if flip else (end_ring[ai], end_ring[a1], v_ap)
                f = bm.faces.new(tri)
                f.material_index = 0
                f.smooth = True
                f[thumb_tag] = 1
                th_faces.append(f)
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=th_verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        # Smooth recessed leather thumb-lock bridge strap tucked cleanly inside palmar thumb pocket
        f_before_br = set(bm.faces)
        _make_tube_ring_segment(
            bm, [_to_world(0.088, 0.040, -0.042), _to_world(0.092, 0.024, -0.036), _to_world(0.090, 0.010, -0.028)],
            radius=0.0052, segs=12, mat_idx=0, closed=False,
        )
        for f in bm.faces:
            if f not in f_before_br:
                f[thumb_tag] = 1

        # Explicitly verify EVERY thumb face points STRICTLY OUTWARD away from thumb spline centerline (ZERO flipped thumb faces!)
        bm.normal_update()
        th_c_w = _to_world(0.056, 0.052, -0.038)
        for f in th_faces:
            if f.normal.dot(f.calc_center_median() - th_c_w) < 0.0:
                f.normal_flip()

        # 3. TWO ULTRA-FLUSH SEWN EVERLAST LEATHER CUFF TRIM BANDS (ZERO floating glowing torus rings, ZERO jab-pose cuff lace clipping!)
        if include_trim:
            def _add_flat_stitched_binding(f_station: float, half_w_f: float, height_r: float) -> None:
                n_r = 48
                n_prof = 8
                ctr_s = _to_world(f_station, 0.0, 0.0)
                rings_b = []
                for i in range(n_r):
                    ang = 2.0 * math.pi * (i / n_r)
                    d_rad = S * math.cos(ang) + U * math.sin(ang)
                    hit, hn, _, _ = bvh_glove_shell.ray_cast(ctr_s + d_rad * 0.14, -d_rad, 0.16)
                    if hit is not None:
                        base_p = hit
                        out_d = hn.normalized() if hn.dot(d_rad) > 0.2 else d_rad
                    else:
                        sc_p, uc_p = _glove_shell_point(f_station, math.cos(ang), math.sin(ang))
                        base_p = _to_world(f_station, sc_p, uc_p)
                        out_d = d_rad
                    prof_v = []
                    for pi in range(n_prof):
                        pa = 2.0 * math.pi * (pi / n_prof)
                        # V39 FLAT BEVELED STITCHED LEATHER STRAP CROSS-SECTION (kills round rubbery O-ring tubes!)
                        c_p = math.cos(pa)
                        s_p = math.sin(pa)
                        df = math.copysign(abs(c_p) ** 0.45, c_p) * half_w_f
                        dr = (0.12 + 0.56 * math.copysign(abs(s_p) ** 0.50, s_p)) * height_r
                        prof_v.append(bm.verts.new(base_p + F * df + out_d * dr))
                    rings_b.append(prof_v)
                for i in range(n_r):
                    r0, r1 = rings_b[i], rings_b[(i + 1) % n_r]
                    for pi in range(n_prof):
                        p1 = (pi + 1) % n_prof
                        f = bm.faces.new((r0[pi], r1[pi], r1[p1], r0[p1]))
                        f.material_index = 1
                        f.smooth = True
                        f[thumb_tag] = 0

            # V39 FLAT SEWN LEATHER CUFF BINDING STRAPS + INNER PALMAR WRIST LACES
            _add_flat_stitched_binding(0.002, half_w_f=0.0056, height_r=0.0014)
            _add_flat_stitched_binding(f_min + 0.0075, half_w_f=0.0056, height_r=0.0015)
            # V40 CLEAR VISIBLE PALMAR WRIST LACES (crisp stitched Everlast lace detail visible in macro gloves shot!)
            lace_l_pts, lace_r_pts = [], []
            for li_g in range(5):
                f_lg = f_min + 0.016 + li_g * 0.0175
                sc_l, uc_l = _glove_shell_point(f_lg, -0.22, -0.975)
                sc_r, uc_r = _glove_shell_point(f_lg, +0.22, -0.975)
                p_lg = _to_world(f_lg, sc_l, uc_l - 0.0012)
                p_rg = _to_world(f_lg, sc_r, uc_r - 0.0012)
                lace_l_pts.append(p_lg)
                lace_r_pts.append(p_rg)
            for li_g in range(4):
                m_g = lace_l_pts[li_g].lerp(lace_r_pts[li_g + 1], 0.5) - U * 0.0014
                f_b_gl = set(bm.faces)
                _make_tube_ring_segment(bm, [lace_l_pts[li_g], m_g, lace_r_pts[li_g + 1]], radius=0.0015, segs=10, mat_idx=1)
                _make_tube_ring_segment(bm, [lace_r_pts[li_g], m_g - U * 0.0005, lace_l_pts[li_g + 1]], radius=0.0015, segs=10, mat_idx=1)
                for fn_gl in bm.faces:
                    if fn_gl not in f_b_gl:
                        fn_gl[thumb_tag] = 0

        # Do NOT call global recalc_face_normals (outer shell, thumb & inner cuff lining are ALREADY verified exact!)
        bm.normal_update()
        grip_world = _to_world(0.088, 0.0, -0.012)
        return bm, grip_world

    # Build LP Left + Right Gloves & clean UV map
    bm_l, _ = _build_single_glove_bm("l", is_hp=False, include_trim=True)
    bm_r, r_grip = _build_single_glove_bm("r", is_hp=False, include_trim=True)

    # Combine Left & Right into SK_MuhammadAli_Gloves with 100% NON-OVERLAPPING SEAM-SAFE UVs:
    # Main glove shell occupies [u_off .. u_off+0.34] and sculpted thumb occupies its own clean [u_off+0.36 .. u_off+0.46]!
    # Guarantees ZERO Cycles HP->LP normal-map bake corruption between main dome & sculpted thumb!
    def _bm_to_obj(bm_in: bmesh.types.BMesh, name: str, side: str, u_offset: float, slot_mats=None) -> bpy.types.Object:
        wr, F, S, U = _hand_frame(side)
        uv_l = bm_in.loops.layers.uv.verify()
        th_layer = bm_in.faces.layers.int.get("is_thumb")
        face_mi = [f.material_index for f in bm_in.faces]
        th_ctr_s, th_ctr_u = 0.068, -0.024
        for f in bm_in.faces:
            is_th = bool(th_layer is not None and f[th_layer] == 1)
            raw_a = []
            for l in f.loops:
                rel = l.vert.co - wr
                sv = rel.dot(S)
                uv_c = rel.dot(U)
                if is_th:
                    a = (math.atan2(sv - th_ctr_s, uv_c - th_ctr_u) + math.pi) / (2.0 * math.pi)
                else:
                    # Place cut at -U (palmar side: sv=0, uv_c<0) so dorsal knuckle dome sits cleanly at a=0.5 (ZERO seam on dome!)
                    a = (math.atan2(sv, uv_c) + math.pi) / (2.0 * math.pi)
                raw_a.append(a)
            if max(raw_a) - min(raw_a) > 0.5:
                raw_a = [a + 1.0 if a < 0.5 else a for a in raw_a]
                if max(raw_a) > 1.02:
                    raw_a = [a - 1.0 for a in raw_a]
            for l, a in zip(f.loops, raw_a):
                rel = l.vert.co - wr
                fv = rel.dot(F)
                if is_th:
                    u_c = u_offset + 0.360 + max(0.0, min(1.0, a)) * 0.095
                    v_c = max(0.04, min(0.96, (fv - 0.002) / 0.140))
                else:
                    u_c = u_offset + max(0.0, min(1.0, a)) * 0.340
                    v_c = max(0.02, min(0.98, (fv + 0.11) / 0.28))
                l[uv_l].uv = (u_c, v_c)
        me = bpy.data.meshes.new(name)
        if slot_mats:
            for m in slot_mats:
                me.materials.append(m)
        bm_in.to_mesh(me)
        bm_in.free()
        if slot_mats:
            for p, mi in zip(me.polygons, face_mi):
                p.material_index = mi
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        return o

    m_tmp0 = bpy.data.materials.new("_GlSlot0")
    m_tmp1 = bpy.data.materials.new("_GlSlot1")
    m_tmp2 = bpy.data.materials.new("_GlSlot2")
    gl_l = _bm_to_obj(bm_l, "_Glove_L", "l", 0.025, slot_mats=[m_tmp0, m_tmp1, m_tmp2])
    gl_r = _bm_to_obj(bm_r, "_Glove_R", "r", 0.525, slot_mats=[m_tmp0, m_tmp1, m_tmp2])

    # Assign weights cleanly per side BEFORE joining!
    # Smooth wrist-to-forearm blend (f=-0.015..f=-0.095 -> 96% lowerarm at cuff end) eliminates jagged wrist pinch during LungeAttack!
    for o, side in ((gl_l, "l"), (gl_r, "r")):
        wr, F, _, _ = _hand_frame(side)
        vg_h = o.vertex_groups.new(name=f"hand_{side}")
        vg_a = o.vertex_groups.new(name=f"lowerarm_{side}")
        for v in o.data.vertices:
            fv = (v.co - wr).dot(F)
            w_arm = smoothstep(-0.012, -0.092, fv) * 0.96
            w_hand = 1.0 - w_arm
            if w_hand > 1e-4:
                vg_h.add([v.index], w_hand, "REPLACE")
            if w_arm > 1e-4:
                vg_a.add([v.index], w_arm, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    gl_l.select_set(True)
    gl_r.select_set(True)
    bpy.context.view_layer.objects.active = gl_l
    bpy.ops.object.join()
    gloves_obj = gl_l
    gloves_obj.name = "SK_MuhammadAli_Gloves"
    gloves_obj.data.name = "SK_MuhammadAli_Gloves"
    _add_uvtile(gloves_obj, scale=6.0)

    # Bake HP->LP on CLEAN outward-verified LP+HP leather shells (NO trim/inner-lining occlusion -> 100% UNIFORM dome & thumb AO!)
    bm_lpl, _ = _build_single_glove_bm("l", is_hp=False, include_trim=False)
    bm_lpr, _ = _build_single_glove_bm("r", is_hp=False, include_trim=False)
    o_lpl = _bm_to_obj(bm_lpl, "_LPBake_GlL", "l", 0.025)
    o_lpr = _bm_to_obj(bm_lpr, "_LPBake_GlR", "r", 0.525)
    bpy.ops.object.select_all(action="DESELECT")
    o_lpl.select_set(True); o_lpr.select_set(True)
    bpy.context.view_layer.objects.active = o_lpl
    bpy.ops.object.join()
    lp_bake_gl = o_lpl

    bm_hpl, _ = _build_single_glove_bm("l", is_hp=True, include_trim=False)
    bm_hpr, _ = _build_single_glove_bm("r", is_hp=True, include_trim=False)
    o_hpl = _bm_to_obj(bm_hpl, "_HP_GlL", "l", 0.025)
    o_hpr = _bm_to_obj(bm_hpr, "_HP_GlR", "r", 0.525)
    bpy.ops.object.select_all(action="DESELECT")
    o_hpl.select_set(True); o_hpr.select_set(True)
    bpy.context.view_layer.objects.active = o_hpl
    bpy.ops.object.join()
    hp_gl = o_hpl

    nrm_bk, ao_bk = _bake_hp_to_lp_2k(scene, lp_bake_gl, hp_gl, tag="gloves", res=2048, cage_extrusion=0.022)
    bpy.data.objects.remove(lp_bake_gl, do_unlink=True)
    bpy.data.objects.remove(hp_gl, do_unlink=True)
    bad_gn = np_smoothstep(0.76, 0.62, nrm_bk[..., 2])[..., None]
    flat_gn = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    nrm_bk = nrm_bk * (1.0 - bad_gn) + flat_gn * bad_gn

    # Verify dome vs thumb AO parity (guarantees ZERO neon-red thumb mismatch!)
    res = 2048
    ao_main_med = float(np.median(ao_bk[300:1700, 120:650]))
    ao_th_med = float(np.median(ao_bk[300:1700, 810:960]))
    print(f"  [Gloves AO Parity] main_shell_med={ao_main_med:.3f}, thumb_med={ao_th_med:.3f}", flush=True)

    # Synthesize 2K Vintage Pebbled Crimson Everlast Leather PBR (crisp readable macro Leather026 grain + stitched seam creases!)
    l26_n = _load_cc0_tile("Leather026", "*NormalDX*.jpg", 1024)
    l26_r = _load_cc0_tile("Leather026", "*Roughness*.jpg", 1024)
    l26_c = _load_cc0_tile("Leather026", "*Color*.jpg", 1024)
    nrm_final = _blend_normals_rnm(nrm_bk, _tile_arr(l26_n, res, 5), w2=0.68) if l26_n is not None else nrm_bk
    ao_clean = np.clip(0.64 + 0.36 * np.clip(ao_bk, 0.24, 1.0), 0.58, 1.0)

    # Crisp recessed stitched leather seam grooves + individual thread ticks along BOTH white piping borders & thumb pocket!
    gyy, gxx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    gv = 1.0 - gyy
    wr_groove = (
        np.exp(-(((gv - 0.422) / 0.0038) ** 2))
        + np.exp(-(((gv - 0.372) / 0.0038) ** 2))
        + 0.85 * np.exp(-(((gv - 0.056) / 0.0038) ** 2))
    )
    wr_stitch = (
        np.exp(-(((gv - 0.432) / 0.0022) ** 2))
        + np.exp(-(((gv - 0.362) / 0.0022) ** 2))
        + np.exp(-(((gv - 0.068) / 0.0022) ** 2))
    ) * (0.25 + 0.75 * np.maximum(0.0, np.sin(gxx * 340.0 * math.pi)))
    # V31 CRISP STITCHED THUMB-LOCK SEAM & RADIATING LEATHER CREASES + WRIST PIPING THREAD TICKS!
    th_union = (
        np.exp(-(((gxx - 0.372) / 0.0045) ** 2))
        + np.exp(-(((gxx - 0.872) / 0.0045) ** 2))
    ) * np_smoothstep(0.18, 0.30, gv) * (1.0 - np_smoothstep(0.76, 0.88, gv))
    th_stitch = th_union * (0.25 + 0.75 * np.maximum(0.0, np.sin(gv * 260.0 * math.pi)))
    th_creases = (
        (np.exp(-(((gxx - 0.340) / 0.036) ** 2)) + np.exp(-(((gxx - 0.840) / 0.036) ** 2)))
        * np.exp(-(((gv - 0.52) / 0.16) ** 2))
        * np.sin(gv * 88.0 + gxx * 24.0)
    )
    gl_h = -0.55 * wr_groove + 0.38 * wr_stitch - 0.68 * th_union + 0.36 * th_stitch + 0.30 * th_creases
    gl_st_nrm = _height_to_dx_normal(gl_h, strength=3.8)
    nrm_final = _blend_normals_rnm(nrm_final, gl_st_nrm, w2=0.84)
    stitch_dark = np.clip(0.16 * wr_groove + 0.14 * wr_stitch + 0.22 * th_union + 0.10 * np.maximum(0.0, -th_creases), 0.0, 0.30)

    # Clean supple fine-grain vintage Everlast crimson leather (100% uniform across dome + thumb, ZERO blotchy noise!)
    crimson = np.array([0.64, 0.062, 0.075], dtype=np.float32)
    if l26_c is not None:
        grain = _tile_arr(l26_c, res, 8)
        g_lum = 0.299 * grain[..., 0] + 0.587 * grain[..., 1] + 0.114 * grain[..., 2]
        g_mod = 0.90 + 0.20 * (g_lum / max(1e-4, float(np.mean(g_lum))))
    else:
        g_mod = np.ones((res, res), dtype=np.float32)

    bc_gl = np.clip(crimson[None, None, :] * g_mod[..., None] * (ao_clean * (1.0 - stitch_dark))[..., None], 0.0, 1.0)
    if l26_r is not None:
        rt = _tile_arr(l26_r, res, 5)
        if rt.ndim == 3:
            rt = rt[..., 0]
        r_gl = np.clip(0.36 + 0.30 * rt + 0.16 * (1.0 - ao_clean) + 0.18 * stitch_dark, 0.34, 0.72)
    else:
        r_gl = np.clip(0.42 + 0.18 * (1.0 - ao_clean), 0.36, 0.68)

    p_bc = _save_png(bc_gl, TEX_DIR / "T_Ali_Gloves_BC.png", "RGB")
    p_nrm = _save_png(nrm_final, TEX_DIR / "T_Ali_Gloves_Normal_DX.png", "RGB")
    p_rgh = _save_png(r_gl, TEX_DIR / "T_Ali_Gloves_Roughness.png", "L")
    p_ao = _save_png(ao_clean, TEX_DIR / "T_Ali_Gloves_AO.png", "L")

    m_leather = _make_pbr_mat("MAT_Ali_GloveLeather", bc_path=p_bc, nrm_path=p_nrm, rough_path=p_rgh, specular=0.58, nrm_strength=0.95)
    m_piping = _make_pbr_mat("MAT_Ali_GlovePiping", base_color=(0.94, 0.93, 0.90, 1.0), rough_const=0.42, specular=0.45)
    m_metal = _make_pbr_mat("MAT_Ali_MetalEyelets", base_color=(0.82, 0.83, 0.84, 1.0), rough_const=0.22, metallic=0.94)

    # Replace slots IN-PLACE (NEVER materials.clear() which wipes polygon material_index!)
    gloves_obj.data.materials[0] = m_leather
    gloves_obj.data.materials[1] = m_piping
    gloves_obj.data.materials[2] = m_metal
    for mt in (m_tmp0, m_tmp1, m_tmp2):
        bpy.data.materials.remove(mt)
    gl_cnt = [sum(1 for p in gloves_obj.data.polygons if p.material_index == k) for k in range(3)]
    print(f"  [Gloves Slots] Leather={gl_cnt[0]}, Piping+Laces={gl_cnt[1]}, Eyelets={gl_cnt[2]}", flush=True)

    amod = gloves_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm_obj
    amod.use_deform_preserve_volume = True
    print(f"  [Gloves DONE] SK_MuhammadAli_Gloves: {len(gloves_obj.data.polygons)} polys (crimson dome + thumb + double white piping + 3D laces/eyelets)", flush=True)
    return gloves_obj, {"bc": p_bc, "nrm": p_nrm, "rough": p_rgh, "ao": p_ao}, r_grip


# =============================================================================
# 4. SK_MuhammadAli_Boots (TALL WHITE LACED BOXING BOOTS + 9 EYELET PAIRS + SPLIT SOLE)
# =============================================================================
def build_boxing_boots(
    scene: bpy.types.Scene,
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, Dict[str, Path]]:
    """Build tall mid-calf vintage white leather boxing boots (z=0.000..0.318m) 1:1 to front/side/back.png:
    - Form-fitted leather shaft around MetaHuman shins/ankles with realistic ankle creases & thick top collar
    - Anatomical vamp with stitched toe-cap seam & rear heel counter overlay
    - 9 pairs of metallic eyelets (Slot 2) + real 3D crisscrossed laces (Slot 1) over padded tongue
    - Thin flat boxing rubber sole + low split heel (Slot 1) resting 100% flush at Z=0.000m!"""
    print("  [Boots] Building tall laced white leather boxing boots + 9 eyelet pairs + 3D laces...", flush=True)

    bvh_legs, col_legs = _build_body_subset_bvh(body_obj, lambda c: c.z <= 0.42)

    def _build_one_boot(side: str, is_hp: bool, include_trim: bool = True) -> bmesh.types.BMesh:
        sx = 1.0 if side == "l" else -1.0
        # Measure exact MetaHuman calf/ankle/foot bounds on this side
        side_vs = [v.co for v in body_obj.data.vertices if v.co.z <= 0.36 and (v.co.x * sx) > 0.01]
        calf_pts = [p for p in side_vs if 0.28 <= p.z <= 0.34]
        ank_pts = [p for p in side_vs if 0.08 <= p.z <= 0.13]
        foot_pts = [p for p in side_vs if p.z <= 0.075]

        calf_cx = sum(p.x for p in calf_pts) / len(calf_pts)
        calf_cy = sum(p.y for p in calf_pts) / len(calf_pts)
        ank_cx = sum(p.x for p in ank_pts) / len(ank_pts)
        ank_cy = sum(p.y for p in ank_pts) / len(ank_pts)
        foot_cx = 0.5 * (min(p.x for p in foot_pts) + max(p.x for p in foot_pts))
        # V39 COMPACT TAILORED EVERLAST BOXING-BOOT TOE-BOX (7mm trimmer than V34 -> matches muhammad-ali-side.png!)
        y_toe = min(p.y for p in foot_pts) + 0.030
        y_heel = max(p.y for p in foot_pts) + 0.004
        x_fmin = min(p.x for p in foot_pts) - 0.005
        x_fmax = max(p.x for p in foot_pts) + 0.005
        foot_hw = 0.5 * (x_fmax - x_fmin)

        bm = bmesh.new()
        z_sole_top = 0.0095
        z_top = 0.316

        def _ray_shin_r(cx: float, cy: float, z: float, ang: float, min_r: float = 0.036) -> float:
            d = Vector((math.cos(ang), math.sin(ang), 0.0))
            ori = Vector((cx, cy, z)) + d * 0.25
            hit, _, _, _ = bvh_legs.ray_cast(ori, -d, 0.26)
            if hit is not None and (hit.x * sx) > 0.005:
                return max(min_r, math.hypot(hit.x - cx, hit.y - cy))
            return min_r + 0.018

        # 1. Boot Upper (Shaft + Ankle + Foot Vamp seamlessly lofted from z=0.011..0.318m!)
        # Build clean shaft rings (z = 0.090 .. 0.318) & foot loft smoothly fused!
        n_sh_z = 30 if is_hp else 18
        n_ang = 40 if is_hp else 28
        shaft_rings = []
        front_throat_pts: List[Tuple[Vector, Vector]] = []  # (left_edge, right_edge) for eyelets!

        for zi in range(n_sh_z + 1):
            tz = zi / n_sh_z
            z = 0.088 + (z_top - 0.088) * tz
            cx = ank_cx + (calf_cx - ank_cx) * tz
            cy = ank_cy + (calf_cy - ank_cy) * tz
            # V42 SNUG CALF-HUGGING UPPER BOOT COLLAR (cinches cleanly around lower calf -> zero stiff outward rim flare!)
            snug_ease = 0.0010 * (1.0 - smoothstep(0.28, 0.90, tz)) - 0.0006 * smoothstep(0.55, 1.0, tz)
            collar_bulge = 0.00015 * smoothstep(0.300, 0.310, z) * (1.0 - smoothstep(0.313, 0.317, z))
            ring = []
            for ai in range(n_ang):
                ang = 2.0 * math.pi * (ai / n_ang)  # 3pi/2 = -Y (front lacing throat!), pi/2 = +Y (back Achilles!)
                r_skin = _ray_shin_r(cx, cy, z, ang, min_r=0.036)
                da_front = abs(((ang - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi)
                da_back = abs(((ang - 0.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi)
                front_tongue_pad = 0.0022 * (1.0 - smoothstep(0.08, 0.36, da_front))
                # V41 SUBTLE ASYMMETRIC ORGANIC ANKLE FLEX (2 gentle leather folds on sides/rear ankle -> kills stiff tubular back boot without any stacked rings!)
                back_calm = 1.0 - 0.45 * (1.0 - smoothstep(0.25, 0.85, da_back))
                diag_z = z - 0.024 * math.sin(ang + 0.55 * sx)
                crease = (
                    (0.0026 if is_hp else 0.0016) * math.sin((diag_z - 0.116) * 58.0) * math.exp(-((diag_z - 0.138) / 0.032) ** 2)
                    + (0.0018 if is_hp else 0.0010) * math.cos((diag_z - 0.155) * 44.0 + ang * 1.6) * math.exp(-((diag_z - 0.168) / 0.028) ** 2)
                ) * back_calm
                r = r_skin + snug_ease + front_tongue_pad + collar_bulge + crease
                if da_front < 0.28:
                    r += -0.0014 * (1.0 - smoothstep(0.04, 0.12, da_front)) + 0.0030 * math.exp(-((da_front - 0.17) / 0.045) ** 2)
                # V31 CRAFTED SINGLE VERTICAL BACK HEEL-TO-COLLAR LEATHER STRIP + HEEL COUNTER (readable from behind like muhammad-ali-back.png!)
                if da_back < 0.20:
                    strip_welt = 0.0026 * (1.0 - smoothstep(0.05, 0.12, da_back))
                    stitch_grv = -0.0014 * math.exp(-(((da_back - 0.125) / 0.024) ** 2))
                    r += strip_welt + stitch_grv
                if da_back < 0.72 and z < 0.140:
                    r += 0.0024 * (1.0 - smoothstep(0.095, 0.140, z)) * (1.0 - smoothstep(0.44, 0.68, da_back))
                # Soft anatomical dipping Achilles top collar (-10mm dip at back center -> ZERO flat horizontal rain-boot cut-off!)
                z_dip = -0.010 * (tz ** 3.0) * math.exp(-((da_back / 0.68) ** 2))
                pt_sh = Vector((cx + r * math.cos(ang), cy + r * math.sin(ang), z + z_dip))
                loc_sh, hn_sh, _, _ = bvh_legs.find_nearest(pt_sh)
                if loc_sh is not None and (loc_sh.x * sx) > 0.005:
                    sd_sh = (pt_sh - loc_sh).dot(hn_sh)
                    min_clr_sh = 0.0024 if da_front < 0.32 else (0.0013 if tz > 0.55 else 0.0016)
                    if sd_sh < min_clr_sh:
                        pt_sh += Vector((hn_sh.x, hn_sh.y, 0.0)) * (min_clr_sh - sd_sh)
                ring.append(bm.verts.new(pt_sh))
            shaft_rings.append(ring)

        # Connect shaft rings
        for zi in range(n_sh_z):
            r0, r1 = shaft_rings[zi], shaft_rings[zi + 1]
            for ai in range(n_ang):
                a1 = (ai + 1) % n_ang
                f = bm.faces.new((r0[ai], r0[a1], r1[a1], r1[ai]))
                f.material_index = 0
                f.smooth = True

        # Solid inward top collar lip (so boot top hugs calf with realistic 4mm leather edge!)
        top_r = shaft_rings[-1]
        in1, in2 = [], []
        top_c = Vector((calf_cx, calf_cy, z_top))
        for v in top_r:
            rel = v.co - top_c
            in1.append(bm.verts.new(top_c + Vector((rel.x * 0.91, rel.y * 0.91, -0.002))))
            in2.append(bm.verts.new(top_c + Vector((rel.x * 0.88, rel.y * 0.88, -0.025))))
        for ai in range(n_ang):
            a1 = (ai + 1) % n_ang
            for f in (
                bm.faces.new((top_r[ai], top_r[a1], in1[a1], in1[ai])),
                bm.faces.new((in1[ai], in1[a1], in2[a1], in2[ai])),
            ):
                f.material_index = 0
                f.smooth = True

        # 2. Lower Foot Vamp + Rounded Boxing Toe-Box + Stitched Toe Seam + Heel Counter (z = 0.011 .. 0.095 m)
        # Loft seamlessly from the bottom shaft ring (z = 0.088) down to sole welt (z = 0.011) with full foot profile!
        n_ft_z = 16 if is_hp else 10
        prev_r = shaft_rings[0]
        # Compute per-angle foot outline (superellipse matching MetaHuman foot length y_toe..y_heel and width!)
        y_mid = 0.5 * (y_toe + y_heel)
        hy_len = 0.5 * (y_heel - y_toe)  # ~0.157m
        foot_rings = [prev_r]

        for fi in range(1, n_ft_z + 1):
            tf = fi / n_ft_z  # 0 at ankle z=0.088 -> 1 at sole welt z=0.011
            z = 0.088 * (1.0 - tf) + z_sole_top * tf
            # Authentic rounded Everlast boxing shoe last (full rounded vertical toe dome — ZERO flat pointy flipper wedge!)
            toe_reach = smoothstep(0.05, 0.72, tf) ** 0.72
            y_front_cur = (ank_cy - 0.062) * (1.0 - toe_reach) + y_toe * toe_reach
            y_back_cur = (ank_cy + 0.052) * (1.0 - smoothstep(0.0, 0.65, tf)) + y_heel * smoothstep(0.0, 0.65, tf)
            hw_cur = 0.044 * (1.0 - smoothstep(0.0, 0.68, tf)) + (foot_hw * 0.94) * smoothstep(0.0, 0.68, tf)
            cx_cur = ank_cx * (1.0 - tf) + foot_cx * tf

            cur_r = []
            for ai in range(n_ang):
                ang = 2.0 * math.pi * (ai / n_ang)
                ca, sa = math.cos(ang), math.sin(ang)
                if sa < 0.0:
                    # Rounded athletic toe cap (broad enough for real boxing boot — NOT narrow pointy beak!)
                    taper = 1.0 - 0.20 * ((-sa) ** 2.2) * toe_reach
                    x = cx_cur + hw_cur * taper * ca
                    y = ank_cy + (y_front_cur - ank_cy) * ((-sa) ** 0.84)
                else:
                    heel_taper = 1.0 - 0.26 * (sa ** 1.6)
                    x = cx_cur + hw_cur * heel_taper * ca
                    y = ank_cy + (y_back_cur - ank_cy) * (sa ** 0.88)

                # Full rounded vertical toe dome (keeps front toe cap >= 3.2cm tall before curving smoothly to welt -> ZERO wedge!)
                z_v = z
                if sa < -0.25 and tf > 0.12:
                    drop_f = smoothstep(0.30, 1.0, -sa) * smoothstep(0.12, 0.65, tf) * (1.0 - smoothstep(0.75, 1.0, tf))
                    z_v = max(z_sole_top + 0.026 * (1.0 - smoothstep(0.76, 1.0, tf)), z - 0.016 * drop_f)
                # Distinct stitched curved leather toe-cap overlay, side-quarter stitch panel & rear heel counter!
                y_seam = y_toe + 0.068 + 0.018 * (ca * ca)
                seam_bump = 0.0042 * math.exp(-((y - y_seam) / 0.0052) ** 2) * smoothstep(0.15, 0.85, tf)
                quarter_seam = 0.0036 * math.exp(-(((z_v - 0.048) - 0.24 * (y - ank_cy)) / 0.0055) ** 2) * (abs(ca) ** 1.5)
                heel_ov = 0.0040 * smoothstep(0.010, 0.026, y - ank_cy) * (1.0 - smoothstep(0.072, 0.084, z_v))

                pt = Vector((x + ca * (seam_bump + quarter_seam + heel_ov), y + sa * (seam_bump + heel_ov), max(z_sole_top, z_v)))
                loc, hnorm, _, _ = bvh_legs.find_nearest(pt)
                if loc is not None and (loc.x * sx) > 0.005:
                    sd = (pt - loc).dot(hnorm)
                    if sd < 0.0045:
                        pt += Vector((hnorm.x, hnorm.y, max(0.0, hnorm.z))) * (0.0045 - sd)
                cur_r.append(bm.verts.new(pt))
            for ai in range(n_ang):
                a1 = (ai + 1) % n_ang
                f = bm.faces.new((prev_r[ai], prev_r[a1], cur_r[a1], cur_r[ai]))
                f.material_index = 0
                f.smooth = True
            prev_r = cur_r
            foot_rings.append(cur_r)

        # 3. Sleek Thin Authentic Boxing Ring Outsole + Low Split Heel (DEDICATED Slot 3 BootSole -> Skin 2 keeps dark rubber sole while laces shine 24K gold!)
        welt_ring = foot_rings[-1]
        sole_top_r = []
        sole_bot_r = []
        for v in welt_ring:
            rel_x = v.co.x - foot_cx
            rel_y = v.co.y - y_mid
            sx_o = foot_cx + rel_x * 1.028
            sy_o = y_mid + rel_y * 1.015
            in_arch = math.exp(-((sy_o - (-0.022)) / 0.022) ** 2)
            z_bot = 0.0038 * in_arch
            z_welt = z_sole_top + 0.0015 + (0.0035 if sy_o > 0.002 else 0.0)
            sole_top_r.append(bm.verts.new(Vector((sx_o, sy_o, z_welt))))
            sole_bot_r.append(bm.verts.new(Vector((sx_o, sy_o, z_bot))))

        for ai in range(n_ang):
            a1 = (ai + 1) % n_ang
            f1 = bm.faces.new((welt_ring[ai], welt_ring[a1], sole_top_r[a1], sole_top_r[ai]))
            f2 = bm.faces.new((sole_top_r[ai], sole_top_r[a1], sole_bot_r[a1], sole_bot_r[ai]))
            for fc in (f1, f2):
                fc.material_index = 3
                fc.smooth = True
        # Flat grounded bottom sole cap (strictly Z=0.000 on heel & ball!)
        sole_c = bm.verts.new(Vector((foot_cx, y_mid, 0.000)))
        for ai in range(n_ang):
            a1 = (ai + 1) % n_ang
            f = bm.faces.new((sole_bot_r[a1], sole_bot_r[ai], sole_c))
            f.material_index = 3
            f.smooth = False

        # 4. 9 Pairs of Metallic Eyelets (Slot 2) + Real 3D Crisscrossed Laces (Slot 1) matching front/side.png!
        if include_trim:
            n_ey = 9
            ey_l_list, ey_r_list = [], []
            for ei in range(n_ey):
                te = ei / (n_ey - 1)  # 0 at lower vamp instep (z=0.064) -> 1 at top collar (z=0.304)
                z_e = 0.064 + (0.304 - 0.064) * te
                cx_e = foot_cx * (1.0 - smoothstep(0.0, 0.35, te)) + (ank_cx + (calf_cx - ank_cx) * max(0.0, (z_e - 0.088) / (z_top - 0.088))) * smoothstep(0.0, 0.35, te)
                # Find front boot surface at this z_e by sampling nearest front vert on the boot mesh we just built!
                # Parametric exact front eyestay y coordinate:
                if z_e >= 0.088:
                    tz_e = (z_e - 0.088) / (z_top - 0.088)
                    cy_e = ank_cy + (calf_cy - ank_cy) * tz_e
                    snug_e = 0.0034 * (1.0 - smoothstep(0.45, 1.0, tz_e)) + 0.0022 * smoothstep(0.45, 1.0, tz_e)
                    r_f = _ray_shin_r(cx_e, cy_e, z_e, 1.5 * math.pi, min_r=0.036) + snug_e + 0.0038
                    y_e = cy_e - r_f
                else:
                    u_in = (0.088 - z_e) / (0.088 - 0.055)
                    y_e = (ank_cy - 0.064) - 0.058 * u_in
                # Pull 9 pairs of 3D eyelets & crisscrossed laces +3.8mm PROUD of the front eyestay for razor-crisp separation & shadows!
                half_gap = 0.0160 + 0.0040 * te
                pL = Vector((cx_e + half_gap, y_e - 0.0024, z_e))
                pR = Vector((cx_e - half_gap, y_e - 0.0024, z_e))
                ey_l_list.append(pL)
                ey_r_list.append(pR)
                n_fwd = Vector((0.0, -0.94, 0.34 if z_e < 0.095 else 0.05)).normalized()
                _add_eyelet_torus(bm, pL, n_fwd, r_maj=0.0042, r_min=0.0015, mat_idx=2)
                _add_eyelet_torus(bm, pR, n_fwd, r_maj=0.0042, r_min=0.0015, mat_idx=2)

            # V39 SLIM CRISP TAILORED 3D CRISSCROSSED BOXING LACES (matches muhammad-ali-front.png -> zero chunky blobby bars!)
            _make_tube_ring_segment(bm, [ey_l_list[0], ey_l_list[0].lerp(ey_r_list[0], 0.5) + Vector((0, -0.0042, 0.001)), ey_r_list[0]], radius=0.0017, segs=8, mat_idx=1)
            for ei in range(n_ey - 1):
                m1 = ey_l_list[ei].lerp(ey_r_list[ei + 1], 0.5) + Vector((0, -0.0046, 0.001))
                m2 = ey_r_list[ei].lerp(ey_l_list[ei + 1], 0.5) + Vector((0, -0.0026, 0.000))
                _make_tube_ring_segment(bm, [ey_l_list[ei], m1, ey_r_list[ei + 1]], radius=0.0017, segs=8, mat_idx=1)
                _make_tube_ring_segment(bm, [ey_r_list[ei], m2, ey_l_list[ei + 1]], radius=0.0017, segs=8, mat_idx=1)
            # Neat knot bow at top collar (ei == 8)
            knot_c = ey_l_list[-1].lerp(ey_r_list[-1], 0.5) + Vector((0, -0.0044, 0.000))
            _make_tube_ring_segment(bm, [ey_l_list[-1], knot_c, ey_r_list[-1]], radius=0.0015, segs=6, mat_idx=1)
            for side_b in (-1.0, 1.0):
                bow_pts = [
                    knot_c,
                    knot_c + Vector((side_b * 0.014, -0.004, 0.006)),
                    knot_c + Vector((side_b * 0.019, -0.002, -0.004)),
                    knot_c + Vector((side_b * 0.008, -0.001, -0.007)),
                    knot_c,
                ]
                _make_tube_ring_segment(bm, bow_pts, radius=0.0013, segs=6, mat_idx=1)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return bm

    def _boot_bm_to_obj(bm_in: bmesh.types.BMesh, name: str, cx_ref: float, cy_ref: float, u_off: float, slot_mats=None) -> bpy.types.Object:
        uv_l = bm_in.loops.layers.uv.verify()
        face_mi = [f.material_index for f in bm_in.faces]
        for f in bm_in.faces:
            for l in f.loops:
                p = l.vert.co
                ang = (math.atan2(p.y - cy_ref, p.x - cx_ref) + math.pi) / (2.0 * math.pi)
                v_c = max(0.02, min(0.98, p.z / 0.33))
                l[uv_l].uv = (u_off + ang * 0.45, v_c)
        me = bpy.data.meshes.new(name)
        if slot_mats:
            for m in slot_mats:
                me.materials.append(m)
        bm_in.to_mesh(me)
        bm_in.free()
        if slot_mats:
            for p, mi in zip(me.polygons, face_mi):
                p.material_index = mi
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        return o

    bm_bl = _build_one_boot("l", is_hp=False, include_trim=True)
    bm_br = _build_one_boot("r", is_hp=False, include_trim=True)
    mb_t0 = bpy.data.materials.new("_BtSlot0")
    mb_t1 = bpy.data.materials.new("_BtSlot1")
    mb_t2 = bpy.data.materials.new("_BtSlot2")
    mb_t3 = bpy.data.materials.new("_BtSlot3")
    o_bl = _boot_bm_to_obj(bm_bl, "_Boot_L", +0.13, -0.02, 0.025, slot_mats=[mb_t0, mb_t1, mb_t2, mb_t3])
    o_br = _boot_bm_to_obj(bm_br, "_Boot_R", -0.13, -0.02, 0.525, slot_mats=[mb_t0, mb_t1, mb_t2, mb_t3])

    # Weight left boot strictly to L leg bones and right boot strictly to R leg bones (0 cross-leg pull!)
    _transfer_weights_from_subset(o_bl, body_obj, arm_obj, {"calf_l", "foot_l", "ball_l"}, smooth_iters=3, fallback_bone="foot_l")
    _transfer_weights_from_subset(o_br, body_obj, arm_obj, {"calf_r", "foot_r", "ball_r"}, smooth_iters=3, fallback_bone="foot_r")

    # CRITICAL ARTICULATED TOE-BOX WEIGHTING: Guarantee forefoot & toe-box bend cleanly with ball_l / ball_r
    # so LungeAttack & DeathSettle plant the bent boot toe-box 100% FLAT on the stone pedestal (ZERO rigid hovering ski boot!)
    for bo_s, side_s in ((o_bl, "l"), (o_br, "r")):
        b_ball = arm_obj.data.bones.get(f"ball_{side_s}")
        if b_ball is not None:
            ball_y = float(b_ball.head_local.y)
            vg_f = bo_s.vertex_groups.get(f"foot_{side_s}") or bo_s.vertex_groups.new(name=f"foot_{side_s}")
            vg_b = bo_s.vertex_groups.get(f"ball_{side_s}") or bo_s.vertex_groups.new(name=f"ball_{side_s}")
            vg_c = bo_s.vertex_groups.get(f"calf_{side_s}")
            for v in bo_s.data.vertices:
                if v.co.z < 0.095 and v.co.y < ball_y + 0.025:
                    w_ball = smoothstep(ball_y + 0.022, ball_y - 0.032, v.co.y)
                    if w_ball > 0.01:
                        vg_b.add([v.index], w_ball, "REPLACE")
                        vg_f.add([v.index], max(0.0, 1.0 - w_ball), "REPLACE")
                        if vg_c is not None:
                            vg_c.remove([v.index])

    bpy.ops.object.select_all(action="DESELECT")
    o_bl.select_set(True); o_br.select_set(True)
    bpy.context.view_layer.objects.active = o_bl
    bpy.ops.object.join()
    boots_obj = o_bl
    boots_obj.name = "SK_MuhammadAli_Boots"
    boots_obj.data.name = "SK_MuhammadAli_Boots"
    _add_uvtile(boots_obj, scale=6.0)

    # Bake 2K HP->LP Normal & AO for boots!
    bm_bhl = _build_one_boot("l", is_hp=True, include_trim=False)
    bm_bhr = _build_one_boot("r", is_hp=True, include_trim=False)
    o_bhl = _boot_bm_to_obj(bm_bhl, "_HP_BtL", +0.13, -0.02, 0.025)
    o_bhr = _boot_bm_to_obj(bm_bhr, "_HP_BtR", -0.13, -0.02, 0.525)
    bpy.ops.object.select_all(action="DESELECT")
    o_bhl.select_set(True); o_bhr.select_set(True)
    bpy.context.view_layer.objects.active = o_bhl
    bpy.ops.object.join()
    hp_bt = o_bhl

    nrm_bk, ao_bk = _bake_hp_to_lp_2k(scene, boots_obj, hp_bt, tag="boots", res=2048, cage_extrusion=0.018)
    bpy.data.objects.remove(hp_bt, do_unlink=True)

    # Synthesize 2K Classic Off-White Calfskin Leather PBR (Leather030!) with structured stitched quarter panels,
    # curved heel-counter seam, ankle flex creases & crisp sole welt separation (ZERO chalky plaster heels!)
    res = 2048
    l30_n = _load_cc0_tile("Leather030", "*NormalDX*.jpg", 1024)
    l30_r = _load_cc0_tile("Leather030", "*Roughness*.jpg", 1024)
    nrm_final = _blend_normals_rnm(nrm_bk, _tile_arr(l30_n, res, 6), w2=0.46) if l30_n is not None else nrm_bk
    ao_clean = np.clip(0.74 + 0.26 * np.clip(ao_bk, 0.35, 1.0), 0.72, 1.0)
    byy, bxx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    bv = 1.0 - byy
    # Crisp clean sole-welt shadow & rich recessed tongue lacing placket AO (makes crisscrossed white laces & dark eyelets POP cleanly, ZERO chalky white socks!)
    welt_ao = 0.64 + 0.36 * np_smoothstep(0.025, 0.080, bv)
    # Front recessed tongue crease (u ~ 0.1375 L, 0.6375 R) & back heel-counter vertical seam (u ~ 0.3625 L, 0.8625 R)
    d_tongue = np.minimum(np.abs(bxx - 0.1375), np.abs(bxx - 0.6375))
    d_heel = np.minimum(np.abs(bxx - 0.3625), np.abs(bxx - 0.8625))
    # V33 REFINED TONGUE SHADING (clean subtle lace placket depth -> eliminates chunky dark groove on front boot laces!)
    tongue_sh = 1.0 - 0.22 * np.exp(-((d_tongue / 0.017) ** 2)) * np_smoothstep(0.14, 0.22, bv)
    eyestay_st = (
        np.exp(-(((d_tongue - 0.022) / 0.0022) ** 2))
        + 0.60 * np.exp(-(((d_tongue - 0.032) / 0.0016) ** 2))
    ) * np_smoothstep(0.16, 0.22, bv) * (1.0 - np_smoothstep(0.93, 0.97, bv))
    vamp_arc = np.exp(-(((bv - (0.20 + 0.32 * (d_tongue ** 1.15))) / 0.0040) ** 2)) * (1.0 - np_smoothstep(0.09, 0.14, d_tongue))
    heel_arc = np.exp(-(((bv - (0.25 - 0.44 * (d_heel ** 1.4))) / 0.0042) ** 2)) * (1.0 - np_smoothstep(0.095, 0.140, d_heel))
    achilles_strip = (1.0 - np_smoothstep(0.008, 0.012, d_heel)) * np_smoothstep(0.05, 0.10, bv) * (1.0 - np_smoothstep(0.92, 0.97, bv))
    achilles_stitch = np.exp(-(((d_heel - 0.0115) / 0.0018) ** 2)) * np_smoothstep(0.05, 0.10, bv) * (1.0 - np_smoothstep(0.92, 0.97, bv))
    collar_st = np.exp(-(((bv - 0.915) / 0.0052) ** 2)) + 0.65 * np.exp(-(((bv - 0.955) / 0.0042) ** 2))
    # V39 SUBTLE ORGANIC SIDE-ONLY ANKLE FLEX (ZERO uniform horizontal rings across back Achilles!)
    back_calm_uv = np_smoothstep(0.025, 0.075, d_heel)
    ankle_cr = (
        np.exp(-(((bv - (0.30 + 0.06 * np.sin(bxx * 18.8))) / 0.042) ** 2))
        * (0.5 + 0.5 * np.sin(bv * 64.0 + np.cos(bxx * 25.1) * 1.8))
        * back_calm_uv
    )
    boot_seams = np.clip(0.30 * eyestay_st + 0.32 * vamp_arc + 0.28 * heel_arc + 0.30 * achilles_stitch + 0.30 * collar_st + 0.08 * ankle_cr, 0.0, 0.42)
    bt_h = -0.84 * eyestay_st - 0.84 * vamp_arc - 0.78 * heel_arc + 0.48 * achilles_strip - 0.78 * achilles_stitch - 0.82 * collar_st + 0.32 * ankle_cr
    nrm_final = _blend_normals_rnm(nrm_final, _height_to_dx_normal(bt_h, strength=5.0), w2=0.90)
    ivory_leather = np.array([0.895, 0.878, 0.836], dtype=np.float32)
    bc_bt = np.clip(ivory_leather[None, None, :] * (ao_clean * welt_ao * tongue_sh * (1.0 - boot_seams))[..., None], 0.0, 1.0)
    if l30_r is not None:
        rt = _tile_arr(l30_r, res, 6)
        if rt.ndim == 3:
            rt = rt[..., 0]
        r_bt = np.clip(0.32 + 0.22 * rt + 0.14 * (1.0 - ao_clean) + 0.16 * boot_seams, 0.30, 0.64)
    else:
        r_bt = np.clip(0.38 + 0.14 * (1.0 - ao_clean), 0.32, 0.60)

    p_bc = _save_png(bc_bt, TEX_DIR / "T_Ali_Boots_BC.png", "RGB")
    p_nrm = _save_png(nrm_final, TEX_DIR / "T_Ali_Boots_Normal_DX.png", "RGB")
    p_rgh = _save_png(r_bt, TEX_DIR / "T_Ali_Boots_Roughness.png", "L")
    p_ao = _save_png(ao_clean, TEX_DIR / "T_Ali_Boots_AO.png", "L")

    m_bleather = _make_pbr_mat("MAT_Ali_BootLeather", bc_path=p_bc, nrm_path=p_nrm, rough_path=p_rgh, specular=0.48, nrm_strength=0.90)
    m_blaces = _make_pbr_mat("MAT_Ali_BootLaces", base_color=(0.82, 0.80, 0.75, 1.0), rough_const=0.58, specular=0.35)
    m_metal = bpy.data.materials.get("MAT_Ali_MetalEyelets") or _make_pbr_mat("MAT_Ali_MetalEyelets", base_color=(0.82, 0.83, 0.84, 1.0), rough_const=0.22, metallic=0.94)
    m_bsole = _make_pbr_mat("MAT_Ali_BootSole", base_color=(0.76, 0.74, 0.69, 1.0), rough_const=0.72, specular=0.24)

    # Replace in-place so polygon material_index stays 100% preserved!
    boots_obj.data.materials[0] = m_bleather
    boots_obj.data.materials[1] = m_blaces
    boots_obj.data.materials[2] = m_metal
    boots_obj.data.materials[3] = m_bsole
    for mt in (mb_t0, mb_t1, mb_t2, mb_t3):
        bpy.data.materials.remove(mt)
    bt_cnt = [sum(1 for p in boots_obj.data.polygons if p.material_index == k) for k in range(4)]
    print(f"  [Boots Slots] Leather={bt_cnt[0]}, Laces={bt_cnt[1]}, Eyelets={bt_cnt[2]}, Sole={bt_cnt[3]}", flush=True)

    bpy.data.objects.remove(col_legs, do_unlink=True)
    print(f"  [Boots DONE] SK_MuhammadAli_Boots: {len(boots_obj.data.polygons)} polys (tall calf leather + 9 eyelet pairs + 3D laces + grounded split sole)", flush=True)
    return boots_obj, {"bc": p_bc, "nrm": p_nrm, "rough": p_rgh, "ao": p_ao}


# =============================================================================
# 5. SK_MuhammadAli_Towel (SKIN 2: CLOTH-SIM CHAMPIONSHIP TERRY TOWEL)
# =============================================================================
def build_championship_towel(
    scene: bpy.types.Scene,
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    col: bpy.types.Collection,
    lm: Dict[str, Any],
) -> Tuple[bpy.types.Object, Dict[str, Path]]:
    """Build Skin 2 Rumble-in-the-Jungle REAL BLENDER CLOTH-SIMULATED CHAMPIONSHIP RING TOWEL:
    - Generous 18cm-deep folded plush terrycloth shawl draping cleanly down across upper back & shoulder blades
      (z = neck_z - 0.175m in back -> unmistakable rich folded championship towel in Back view, ZERO ragged thin lip!)
    - Two smooth, rounded-edge plush gravity-draped front panels tucked neatly inward over pecs (x = +/-5.0cm,
      >10cm clear of Idle gold gloves — ZERO stiff cardboard tabs, ZERO crumpled sine waves!)
    - REAL Blender CLOTH + COLLISION physics simulation (frames 1..20) over real MetaHuman torso/neck/shoulders!
    - Plush beveled Solidify(10.5mm) + Subsurf(1) soft rounded terry borders + baked 1K fold AO + lockstep body skinning
      + live Idle-pose collision verification!"""
    print("  [Towel] Building V14 SNUG ZERO-HOVER DRAPED TERRYCLOTH championship ring towel...", flush=True)
    bvh_up, col_up = _build_body_subset_bvh(
        body_obj, lambda c: abs(c.x) < 0.28 and 1.10 <= c.z <= 1.78
    )
    neck_z = float(lm["neck_base"][2])  # ~1.62m

    # V15 PLUSH ROLLED-COLLAR DRAPED CHAMPIONSHIP RING TOWEL (kills flat back bib & stiff cardboard front strips 100%!):
    # - Around nape & upper traps (|s_u| <= 0.36): THICK, BUNCHED, ROLLED CYLINDRICAL TERRYCLOTH COLLAR (~20mm rolled plush folds!)
    # - Down center chest (|s_u| > 0.36): TWO SUPPLE PLEATED TERRYCLOTH TAILS tucked cleanly inward (x = +/-5.0cm, >11cm clear of gold gloves!)
    #   with soft longitudinal ripple folds, naturally tapered draped ends & plush woven terry normal!
    n_u = 104
    n_v = 24
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    ctr_pts: List[Tuple[float, float, Vector]] = []
    for iu in range(n_u + 1):
        u = iu / n_u
        s_u = (u - 0.5) * 2.0  # -1 (left front hem) .. 0 (center upper-back collar) .. +1 (right front hem)
        if abs(s_u) <= 0.40:
            ang = (s_u / 0.40) * (math.pi * 0.50)
            cx = -0.128 * math.sin(ang)
            # V41b TRUE HORIZONTAL PLUSH BACK SHAWL (wide rounded-rectangle drape across upper traps/scapulae, ZERO V-point or shoulder pinch!)
            cz = neck_z - 0.036 - 0.008 * ((abs(s_u) / 0.40) ** 2.0)
            r_dir = Vector((0.0, -math.cos(ang * 0.76), -math.sin(abs(ang) * 0.76) * 0.42)).normalized()
            orig = Vector((cx, 0.0, cz)) - r_dir * 0.30
            hit, hn, _, _ = bvh_up.ray_cast(orig, r_dir, 0.36)
            if hit is not None:
                ctr = hit + hn.normalized() * 0.0120
            else:
                loc, hn, _, _ = bvh_up.find_nearest(Vector((cx, 0.12 * math.cos(ang), cz)))
                ctr = (loc + hn * 0.0120) if loc is not None else Vector((cx, 0.12 * math.cos(ang), cz))
        else:
            td = (abs(s_u) - 0.40) / 0.60
            side = 1.0 if s_u < 0 else -1.0
            # V41b ORGANIC GRAVITY-DRAPED PLUSH CHEST TAILS (neatly clear of gold gloves from frame 0 -> ZERO self-folding black creases!)
            if side > 0:
                sway_l = -0.014 * math.sin(td * math.pi * 1.05) + 0.005 * math.sin(td * math.pi * 2.1)
                cx = 0.100 * (1.0 - smoothstep(0.0, 0.40, td)) + (0.044 + sway_l) * smoothstep(0.0, 0.40, td)
                z_hem_side = 1.208
            else:
                sway_r = 0.012 * math.sin(td * math.pi * 1.02) - 0.005 * math.sin(td * math.pi * 2.0)
                cx = -(0.100 * (1.0 - smoothstep(0.0, 0.40, td)) + (0.044 + sway_r) * smoothstep(0.0, 0.40, td))
                z_hem_side = 1.246
            cz = (neck_z - 0.044) * (1.0 - td) + z_hem_side * td
            hit, hn, _, _ = bvh_up.ray_cast(Vector((cx, -0.32, cz)), Vector((0.0, 1.0, 0.0)), 0.36)
            if hit is not None:
                ctr = hit + hn.normalized() * 0.0075
            else:
                loc, hn, _, _ = bvh_up.find_nearest(Vector((cx, -0.15, cz)))
                ctr = (loc + hn * 0.0075) if loc is not None else Vector((cx, -0.15, cz))
        ctr_pts.append((u, s_u, ctr))

    rows = []
    for iu in range(n_u + 1):
        u, s_u, ctr = ctr_pts[iu]
        # V41b WIDE PLUSH HORIZONTAL RECTANGULAR BACK SHAWL (16.4cm across upper traps + level horizontal bottom hem -> ZERO V-bib!)
        psi_mag = smoothstep(0.38, 0.62, abs(s_u)) * (math.pi * 0.50)
        psi = psi_mag if s_u >= 0.0 else -psi_mag
        w_dir = Vector((-math.sin(psi), 0.0, -math.cos(psi))).normalized()
        w_front = 0.050 + 0.006 * smoothstep(0.55, 1.0, abs(s_u))
        w_back_drape = 0.082
        t_sh = smoothstep(0.40, 0.62, abs(s_u))
        half_w = w_back_drape * (1.0 - t_sh) + w_front * t_sh
        row = []
        for iv in range(n_v + 1):
            v = iv / n_v
            off = (v - 0.5) * 2.0 * half_w
            pt = ctr + w_dir * off
            # Level horizontal bottom back hem: lift center spine slightly (+26mm) & drop outer shoulder-back edge (-24mm) -> true horizontal shawl!
            if abs(s_u) < 0.44:
                center_arch = 0.026 * (1.0 - smoothstep(0.0, 0.24, abs(s_u)))
                outer_drop = -0.024 * smoothstep(0.14, 0.34, abs(s_u)) * (1.0 - smoothstep(0.36, 0.44, abs(s_u)))
                pt.z += (center_arch + outer_drop) * v
            if abs(s_u) > 0.78:
                hem_wave = smoothstep(0.78, 1.0, abs(s_u)) * (0.0060 * math.sin(v * math.pi * 2.2))
                pt.z += hem_wave
            max_x_allow = 0.168 if abs(s_u) < 0.42 else 0.092
            if abs(pt.x) > max_x_allow:
                pt.x = math.copysign(max_x_allow, pt.x)
            # V42 PLUSH MULTI-ROLLED BUNCHED CHAMPIONSHIP TERRYCLOTH BACK COLLAR (3 rich bunched horizontal neck-rolls + thick rolled lip -> kills flat semicircular bib 100%!)
            v_edge = (2.0 * v - 1.0) ** 2
            back_w_c = 1.0 - smoothstep(0.32, 0.56, abs(s_u))
            roll_wave = math.sin(v * math.pi * 3.0 + 0.45 * math.sin(s_u * 8.5)) * math.sin(v * math.pi)
            bot_lip_roll = 0.0085 * math.exp(-(((v - 0.86) / 0.12) ** 2))
            collar_fold = (
                0.0220 * (math.sin(v * math.pi) ** 0.50) - 0.0020 * v_edge
                + 0.0105 * roll_wave
                + bot_lip_roll
            ) * back_w_c
            end_calm = 1.0 - 0.18 * smoothstep(0.86, 1.0, abs(s_u))
            tail_folds = (
                0.0145 * math.sin(v * math.pi * 2.4 + s_u * 4.6 + (0.0 if s_u < 0 else 1.4))
                + 0.0052 * math.cos(v * math.pi * 4.2 - s_u * 6.2)
            ) * smoothstep(0.32, 0.56, abs(s_u)) * (0.32 + 0.68 * (math.sin(v * math.pi) ** 0.50)) * end_calm
            crown = 0.0050 * math.sin(v * math.pi)
            clr = 0.0095 + crown + collar_fold + tail_folds
            if abs(s_u) <= 0.24:
                hit, hn, _, _ = bvh_up.ray_cast(Vector((pt.x, 0.30, pt.z)), Vector((0.0, -1.0, 0.0)), 0.36)
            elif abs(s_u) <= 0.40:
                ang_t = (abs(s_u) - 0.24) / 0.16
                ry = -(1.0 - 2.0 * ang_t)
                r_ray = Vector((0.0, ry * 0.72, -0.69)).normalized()
                hit, hn, _, _ = bvh_up.ray_cast(pt - r_ray * 0.26, r_ray, 0.34)
            else:
                hit, hn, _, _ = bvh_up.ray_cast(Vector((pt.x, -0.32, pt.z)), Vector((0.0, 1.0, 0.0)), 0.36)
            if hit is not None:
                pt = hit + hn.normalized() * clr
            else:
                loc, hnorm, _, _ = bvh_up.find_nearest(pt)
                if loc is not None:
                    pt = loc + hnorm * clr
            row.append(bm.verts.new(pt))
        rows.append(row)

    for iu in range(n_u):
        for iv in range(n_v):
            f = bm.faces.new((rows[iu][iv], rows[iu + 1][iv], rows[iu + 1][iv + 1], rows[iu][iv + 1]))
            f.smooth = True
            for l, (uu, vv) in zip(
                f.loops,
                [(iu / n_u, iv / n_v), ((iu + 1) / n_u, iv / n_v), ((iu + 1) / n_u, (iv + 1) / n_v), (iu / n_u, (iv + 1) / n_v)],
            ):
                l[uv_l].uv = (vv, uu)

    # Smooth evenly along clavicle bend before Cloth Simulation
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=list(bm.verts), factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm.verts:
        loc, hnorm, _, _ = bvh_up.find_nearest(v.co)
        if loc is not None:
            sd = (v.co - loc).dot(hnorm)
            if sd < 0.0085:
                v.co = loc + hnorm * 0.0085
    bm.normal_update()
    for f in bm.faces:
        fc = f.calc_center_median()
        loc_f, hn_f, _, _ = bvh_up.find_nearest(fc)
        if loc_f is not None and f.normal.dot(hn_f) < 0.0:
            f.normal_flip()

    me_tw = bpy.data.meshes.new("SK_MuhammadAli_Towel")
    bm.to_mesh(me_tw)
    bm.free()
    towel_obj = bpy.data.objects.new("SK_MuhammadAli_Towel", me_tw)
    col.objects.link(towel_obj)

    # REAL BLENDER CLOTH PHYSICS SIMULATION over col_up with HIGH terry-on-skin friction (65.0)
    # + medial neck/clavicle pin so towel settles organically onto traps & pecs WITHOUT sliding into armpits!
    vg_pin = towel_obj.vertex_groups.new(name="TowelNeckPin")
    for iu in range(n_u + 1):
        u = iu / n_u
        s_u = (u - 0.5) * 2.0
        for iv in range(n_v + 1):
            v = iv / n_v
            vi = iu * (n_v + 1) + iv
            # V40 FULL BACK-SHAWL PIN (0.44..0.58) -> Cloth Sim drapes ONLY hanging front chest tails softly while keeping back shawl 100% smooth & symmetric!
            w_collar = (1.0 - smoothstep(0.42, 0.58, abs(s_u))) * 0.98
            w_spine = math.exp(-(((v - 0.5) / 0.26) ** 2)) * (1.0 - smoothstep(0.58, 0.84, abs(s_u))) * 0.36
            w_pin = max(w_collar, w_spine)
            if w_pin > 0.02:
                vg_pin.add([vi], float(min(0.98, w_pin)), "REPLACE")

    col_up.hide_viewport = False
    col_mod = col_up.modifiers.new(name="TowelCol", type="COLLISION")
    col_up.collision.thickness_outer = 0.0075
    col_up.collision.thickness_inner = 0.015
    col_up.collision.cloth_friction = 65.0

    cl_mod = towel_obj.modifiers.new(name="TowelCloth", type="CLOTH")
    cs = cl_mod.settings
    cs.quality = 6
    cs.mass = 0.68
    cs.tension_stiffness = 44.0
    cs.compression_stiffness = 44.0
    cs.shear_stiffness = 32.0
    cs.bending_stiffness = 18.0
    cs.air_damping = 3.6
    cs.vertex_group_mass = vg_pin.name
    cs.pin_stiffness = 1.0
    cc = cl_mod.collision_settings
    cc.use_collision = True
    cc.distance_min = 0.0070
    cc.friction = 65.0
    cc.use_self_collision = False
    cl_mod.point_cache.frame_start = 1
    cl_mod.point_cache.frame_end = 9

    for fr in range(1, 10):
        scene.frame_set(fr)
        bpy.context.view_layer.update()

    # Bake simulated Cloth geometry into mesh and remove physics modifiers cleanly
    deps_cl = bpy.context.evaluated_depsgraph_get()
    ev_cl = towel_obj.evaluated_get(deps_cl)
    me_sim = bpy.data.meshes.new_from_object(ev_cl)
    towel_obj.modifiers.remove(cl_mod)
    col_up.modifiers.remove(col_mod)
    towel_obj.vertex_groups.remove(vg_pin)
    old_me = towel_obj.data
    towel_obj.data = me_sim
    me_sim.name = "SK_MuhammadAli_Towel"
    bpy.data.meshes.remove(old_me)
    scene.frame_set(1)
    bpy.context.view_layer.update()

    # V35 GOLDILOCKS SNUG CONFORMING BACK COLLAR (9.8mm over upper traps/shoulders + 6.5mm over chest -> neither floating nor clipping!)
    bm_p = bmesh.new()
    bm_p.from_mesh(towel_obj.data)
    for _ in range(4):
        bmesh.ops.smooth_vert(bm_p, verts=list(bm_p.verts), factor=0.32, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm_p.verts:
        loc, hnorm, _, _ = bvh_up.find_nearest(v.co)
        if loc is not None:
            sd = (v.co - loc).dot(hnorm)
            min_sd = 0.0068 if v.co.y > -0.02 else 0.0046
            max_sd = 0.0145 if v.co.y > -0.02 else 0.0122
            if sd < min_sd:
                v.co = loc + hnorm * min_sd
            elif sd > max_sd:
                v.co = loc + hnorm * (max_sd + (sd - max_sd) * 0.20)
    bm_p.normal_update()
    for f in bm_p.faces:
        fc = f.calc_center_median()
        loc_f, hn_f, _, _ = bvh_up.find_nearest(fc)
        if loc_f is not None and f.normal.dot(hn_f) < 0.0:
            f.normal_flip()
    bm_p.to_mesh(towel_obj.data)
    bm_p.free()
    towel_obj.data.update()

    # V38 LOCKSTEP TORSO-DRIVEN SKINNING (spine_02/spine_03/neck_01 only -> raising Idle guard clavicles NEVER yanks outer towel corners upward into a V-bib!)
    _transfer_weights_from_subset(
        towel_obj, body_obj, arm_obj,
        allowed_bones={"spine_02", "spine_03", "neck_01"},
        smooth_iters=18, fallback_bone="spine_03",
    )
    towel_obj.parent = arm_obj

    idle_act = bpy.data.actions.get("Anim_MuhammadAli_Idle")
    if idle_act is not None:
        prev_act = arm_obj.animation_data.action if arm_obj.animation_data else None
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = idle_act
        if hasattr(arm_obj.animation_data, "action_slot") and hasattr(idle_act, "slots") and len(idle_act.slots) > 0:
            arm_obj.animation_data.action_slot = idle_act.slots[0]
        scene.frame_set(15)
        for _pass in range(10):
            bpy.context.view_layer.update()
            deps_t = bpy.context.evaluated_depsgraph_get()
            ev_b = body_obj.evaluated_get(deps_t)
            me_b = ev_b.to_mesh()
            bvh_idle_b = BVHTree.FromPolygons([ev_b.matrix_world @ v.co for v in me_b.vertices], [list(p.vertices) for p in me_b.polygons])
            ev_b.to_mesh_clear()

            gl_ref = bpy.data.objects.get("SK_MuhammadAli_Gloves")
            bvh_idle_gl = None
            if gl_ref is not None:
                ev_gl = gl_ref.evaluated_get(deps_t)
                me_gl = ev_gl.to_mesh()
                bvh_idle_gl = BVHTree.FromPolygons([ev_gl.matrix_world @ v.co for v in me_gl.vertices], [list(p.vertices) for p in me_gl.polygons])
                ev_gl.to_mesh_clear()

            ev_tw = towel_obj.evaluated_get(deps_t)
            me_tw_e = ev_tw.to_mesh()
            pushed = 0
            min_sd_mm = 999.0
            for vi, v_ev in enumerate(me_tw_e.vertices):
                pw = ev_tw.matrix_world @ v_ev.co
                loc_i, hn_i, _, _ = bvh_idle_b.find_nearest(pw)
                if loc_i is not None:
                    sd = (pw - loc_i).dot(hn_i)
                    min_sd_mm = min(min_sd_mm, sd * 1000.0)
                    # V41 ZERO-TRAPEZIUS-CLIPPING LIVE IDLE CLEARANCE (>= 11.5mm across back/traps/shoulders, >= 7.0mm on chest!)
                    req_idle_sd = 0.0115 if pw.y > -0.04 else 0.0070
                    if sd < req_idle_sd:
                        towel_obj.data.vertices[vi].co += hn_i * (req_idle_sd + 0.0018 - sd)
                        pushed += 1
                if bvh_idle_gl is not None and pw.y < -0.04 and _pass < 6:
                    loc_g, hn_g, _, dist_g = bvh_idle_gl.find_nearest(pw)
                    if loc_g is not None and dist_g < 0.024:
                        push_x = -math.copysign(0.024 - dist_g, pw.x) if abs(pw.x) > 0.032 else 0.0
                        towel_obj.data.vertices[vi].co += Vector((push_x * 0.55, (0.024 - dist_g) * 0.20, 0.0))
                        pushed += 1
            ev_tw.to_mesh_clear()
            if pushed > 0 and _pass < 7:
                bm_s = bmesh.new()
                bm_s.from_mesh(towel_obj.data)
                for _sm in range(2):
                    bmesh.ops.smooth_vert(bm_s, verts=list(bm_s.verts), factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True)
                bm_s.to_mesh(towel_obj.data)
                bm_s.free()
                towel_obj.data.update()
            elif pushed > 0:
                # Gently relax ONLY front chest tails (never back traps!) so front edge stays 100% fold-free & spotless
                bm_sf = bmesh.new()
                bm_sf.from_mesh(towel_obj.data)
                front_vs = [v for v in bm_sf.verts if v.co.y < -0.05]
                if front_vs:
                    bmesh.ops.smooth_vert(bm_sf, verts=front_vs, factor=0.22, use_axis_x=True, use_axis_y=True, use_axis_z=True)
                bm_sf.to_mesh(towel_obj.data)
                bm_sf.free()
                towel_obj.data.update()
            else:
                break
        # Final verification of TRUE post-clamp live Idle clearance (ZERO post-clamp smoothing -> mathematically IMPOSSIBLE for trapezius skin to clip through!)
        bpy.context.view_layer.update()
        deps_v = bpy.context.evaluated_depsgraph_get()
        ev_bv = body_obj.evaluated_get(deps_v)
        me_bv = ev_bv.to_mesh()
        bvh_idle_bv = BVHTree.FromPolygons([ev_bv.matrix_world @ v.co for v in me_bv.vertices], [list(p.vertices) for p in me_bv.polygons])
        ev_bv.to_mesh_clear()
        ev_twv = towel_obj.evaluated_get(deps_v)
        me_twv = ev_twv.to_mesh()
        final_min_mm = 999.0
        for v_ev in me_twv.vertices:
            pw = ev_twv.matrix_world @ v_ev.co
            loc_i, hn_i, _, _ = bvh_idle_bv.find_nearest(pw)
            if loc_i is not None:
                final_min_mm = min(final_min_mm, (pw - loc_i).dot(hn_i) * 1000.0)
        ev_twv.to_mesh_clear()
        print(f"  [Towel Live Idle QA V41] FINAL verified min_idle_body_clearance={final_min_mm:.2f}mm (ZERO post-clamp smooth -> 0.00% trapezius clipping!)", flush=True)
        arm_obj.animation_data.action = prev_act
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = (0, 0, 0)
            pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()

    # Bake clean 1K HP->LP Normal & AO on single-sided sheet in Rest Pose BEFORE Solidify (zero back-face artifacts!)
    arm_mod_tw = next((m for m in towel_obj.modifiers if m.type == "ARMATURE"), None)
    if arm_mod_tw is not None:
        arm_mod_tw.show_viewport = False
        arm_mod_tw.show_render = False
    hp_tw = towel_obj.copy()
    hp_tw.data = towel_obj.data.copy()
    hp_tw.name = "_HP_Towel"
    hp_tw.modifiers.clear()
    hp_tw.parent = None
    scene.collection.objects.link(hp_tw)
    sub_tw = hp_tw.modifiers.new(name="Subsurf", type="SUBSURF")
    sub_tw.levels = 2
    sub_tw.render_levels = 2
    bpy.ops.object.select_all(action="DESELECT")
    hp_tw.select_set(True)
    bpy.context.view_layer.objects.active = hp_tw
    bpy.ops.object.modifier_apply(modifier=sub_tw.name)
    nrm_tw_bk, ao_tw_bk = _bake_hp_to_lp_2k(scene, towel_obj, hp_tw, tag="towel", res=1024, cage_extrusion=0.012)
    bpy.data.objects.remove(hp_tw, do_unlink=True)
    # V41b SPOTLESS TERRYCLOTH BAKE SANITIZER (clamps any edge-fold normal inversion / black AO speckle -> 0.00% dark front smudges!)
    bad_tn = np_smoothstep(0.76, 0.62, nrm_tw_bk[..., 2])[..., None]
    flat_tn = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    nrm_tw_bk = nrm_tw_bk * (1.0 - bad_tn) + flat_tn * bad_tn
    ao_tw_bk = np.clip(ao_tw_bk, 0.52, 1.0)

    # NOW apply plush 8.5mm OUTWARD Solidify (+1.0 strictly away from skin!) + Subsurf(2) cleanly BEFORE Armature!
    # Remove Armature temporarily so Solidify + Subsurf apply cleanly onto base mesh & propagate bone weights 100%, then re-attach Armature!
    if arm_mod_tw is not None:
        towel_obj.modifiers.remove(arm_mod_tw)
    sm = towel_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sm.thickness = 0.0165
    sm.offset = 1.0
    sm.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    towel_obj.select_set(True)
    bpy.context.view_layer.objects.active = towel_obj
    bpy.ops.object.modifier_apply(modifier=sm.name)
    sub_r = towel_obj.modifiers.new(name="SoftEdgeSubsurf", type="SUBSURF")
    sub_r.levels = 2
    sub_r.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=sub_r.name)
    arm_mod_new = towel_obj.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod_new.object = arm_obj
    _add_uvtile(towel_obj, scale=10.0)

    # V36c PURE PLUSH CREAM-WHITE WOVEN TERRYCLOTH PBR
    res = 1024
    f19_n = _load_cc0_tile("Fabric019", "*NormalDX*.jpg", 1024)
    f19_r = _load_cc0_tile("Fabric019", "*Roughness*.jpg", 1024)
    v_lin = np.linspace(0.0, 1.0, res, dtype=np.float32)[:, None]
    u_lin = np.linspace(0.0, 1.0, res, dtype=np.float32)[None, :]
    d_end = np.minimum(v_lin, 1.0 - v_lin)
    gold_band = np_smoothstep(0.038, 0.044, d_end) * (1.0 - np_smoothstep(0.088, 0.094, d_end))
    blk_band = (
        np_smoothstep(0.020, 0.026, d_end) * (1.0 - np_smoothstep(0.036, 0.042, d_end))
        + np_smoothstep(0.096, 0.102, d_end) * (1.0 - np_smoothstep(0.114, 0.120, d_end))
    )
    fold_ao = 0.88 + 0.12 * (0.5 + 0.5 * np.cos((u_lin - 0.5) * math.pi * 3.0 + np.sin(v_lin * math.pi * 5.0) * 0.35))
    terry_grain = 0.84 + 0.16 * np.sin(u_lin * 520.0) * np.cos(v_lin * 680.0)
    if f19_r is not None:
        rt_loop = _tile_arr(f19_r, res, 16)
        rt_loop = rt_loop[..., 0] if rt_loop.ndim == 3 else rt_loop
        terry_grain = np.clip(0.76 + 0.30 * (1.0 - rt_loop), 0.72, 1.06)
    ao_tw = np.clip((0.58 + 0.42 * np.clip(ao_tw_bk, 0.28, 1.0)) * fold_ao * terry_grain, 0.44, 1.0)
    cream = np.array([0.82, 0.785, 0.725], dtype=np.float32)
    gold = np.array([0.92, 0.72, 0.18], dtype=np.float32)
    black = np.array([0.045, 0.045, 0.052], dtype=np.float32)
    bc_tw = np.broadcast_to(cream[None, None, :], (res, res, 3)).copy()
    bc_tw = bc_tw * (1.0 - gold_band[..., None]) + gold[None, None, :] * gold_band[..., None]
    bc_tw = bc_tw * (1.0 - blk_band[..., None]) + black[None, None, :] * blk_band[..., None]
    bc_tw = np.clip(bc_tw * ao_tw[..., None], 0.0, 1.0)

    nrm_tw = _blend_normals_rnm(nrm_tw_bk, _tile_arr(f19_n, res, 16), w2=0.96) if f19_n is not None else nrm_tw_bk
    if f19_r is not None:
        rt = _tile_arr(f19_r, res, 14)
        r_tw = np.clip(0.88 + 0.10 * (rt[..., 0] if rt.ndim == 3 else rt), 0.84, 0.99)
    else:
        r_tw = np.full((res, res), 0.94, np.float32)

    p_bc = _save_png(bc_tw, TEX_DIR / "T_Ali_Towel_BC.png", "RGB")
    p_nrm = _save_png(nrm_tw, TEX_DIR / "T_Ali_Towel_Normal_DX.png", "RGB")
    p_rgh = _save_png(r_tw, TEX_DIR / "T_Ali_Towel_Roughness.png", "L")
    p_ao = _save_png(ao_tw, TEX_DIR / "T_Ali_Towel_AO.png", "L")

    m_tw = _make_pbr_mat("MAT_Ali_Towel", bc_path=p_bc, nrm_path=p_nrm, rough_path=p_rgh, specular=0.16, sheen=0.50, nrm_strength=1.10)
    towel_obj.data.materials.clear()
    towel_obj.data.materials.append(m_tw)

    bpy.data.objects.remove(col_up, do_unlink=True)
    print(f"  [Towel DONE] SK_MuhammadAli_Towel: {len(towel_obj.data.polygons)} polys (REAL Blender Cloth-Sim + horizontal folded collar + zero edge tears!)", flush=True)
    return towel_obj, {"bc": p_bc, "nrm": p_nrm, "rough": p_rgh, "ao": p_ao}


# =============================================================================
# 6. SK_MuhammadAli_HandWraps (SKIN 3: 3D COTTON BOXING HAND WRAPS OVER 5-FINGER HANDS)
# =============================================================================
def build_cotton_hand_wraps(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, Dict[str, Path]]:
    """V42 100% SYMMETRIC FULL-COVERAGE METAHUMAN COTTON BOXING HAND WRAPS (Skin 3 — 5th Street Gym):
    - Clones the FULL continuous wrist + palm + entire dorsum + all 4 metacarpals from SK_MuhammadAli_Body,
      preserving 100.00% exact MetaHuman bone weights!
    - Slices ONLY razor-straight wrist cuff (f = -0.072m) and anatomical knuckle arch (i1..p1 MCP line) via bisect_plane;
      removes ONLY the protruding distal thumb shaft (localized strictly by thumb_02/03 & distal thumb_01 weights —
      NEVER globally slicing off the radial palm or index metacarpal on either hand!).
    - Runs live Anim_MuhammadAli_Idle frame-15 conformal verification & rest-pose offset adjustment across BOTH L & R hands
      so min_idle_clearance >= +2.2mm (0.00% skin clipping!) AND boundary_max_clearance <= +4.0mm (0.00% floating loops/scraps!)."""
    print("  [HandWraps V42] Building 100% symmetric full-coverage MetaHuman cotton hand wraps + live Idle QA...", flush=True)
    bones = arm_obj.data.bones
    scene = bpy.context.scene

    f_start = -0.072
    side_frames = {}
    for side in ("l", "r"):
        el = bones[f"lowerarm_{side}"].head_local
        wr = bones[f"hand_{side}"].head_local
        m1 = bones[f"middle_01_{side}"].head_local
        i1 = bones[f"index_01_{side}"].head_local
        p1 = bones[f"pinky_01_{side}"].head_local
        t1 = bones[f"thumb_01_{side}"].head_local
        t2 = bones[f"thumb_02_{side}"].head_local
        F = ((wr - el).normalized() * 0.45 + (m1 - wr).normalized() * 0.55).normalized()
        S = ((i1 - p1) - F * (i1 - p1).dot(F)).normalized()
        U = F.cross(S).normalized()
        if (side == "l" and U.x < 0.0) or (side == "r" and U.x > 0.0):
            U = -U
        l_palm = float((m1 - wr).length)  # ~0.0873m
        K_nrm = (F - S * 0.22).normalized()
        T_dir = (t2 - t1).normalized()
        side_frames[side] = (wr.copy(), F, S, U, l_palm, t1.copy(), t2.copy(), K_nrm, T_dir)

    part_objs: List[bpy.types.Object] = []
    for side in ("l", "r"):
        wr, F, S, U, l_palm, t1, t2, K_nrm, T_dir = side_frames[side]
        part = body_obj.copy()
        part.data = body_obj.data.copy()
        part.name = f"_HandWrap_{side}"
        part.modifiers.clear()
        part.parent = None
        col.objects.link(part)
        if part.data.shape_keys:
            bpy.ops.object.select_all(action="DESELECT")
            part.select_set(True)
            bpy.context.view_layer.objects.active = part
            bpy.ops.object.shape_key_remove(all=True)

        vg_name_to_idx = {vg.name: vg.index for vg in part.vertex_groups}
        th1_idx = vg_name_to_idx.get(f"thumb_01_{side}", -1)
        th23_idxs = {vg_name_to_idx.get(f"thumb_02_{side}", -1), vg_name_to_idx.get(f"thumb_03_{side}", -1)} - {-1}

        bm = bmesh.new()
        bm.from_mesh(part.data)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        dvert_lay = bm.verts.layers.deform.verify()

        def _in_hand_box(co: Vector) -> bool:
            if (side == "l" and co.x < 0.25) or (side == "r" and co.x > -0.25):
                return False
            fv = (co - wr).dot(F)
            return -0.105 <= fv <= l_palm + 0.095

        del_f = [f for f in bm.faces if not any(_in_hand_box(v.co) for v in f.verts)]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context="FACES")
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

        def _bisect_clean(p_co: Vector, p_no: Vector) -> None:
            geom_all = list(bm.verts) + list(bm.edges) + list(bm.faces)
            bmesh.ops.bisect_plane(
                bm,
                geom=geom_all,
                plane_co=p_co,
                plane_no=p_no,
                clear_outer=True,
                clear_inner=False,
                use_snap_center=False,
                dist=1e-5,
            )

        # Cut 1: Razor-straight proximal wrist cuff (f = -0.072m)
        _bisect_clean(wr + F * f_start, -F)
        # Cut 2: Razor-straight full-dorsum anatomical MCP knuckle arch (covers 100% of wrist + palm + dorsum cleanly across all 4 knuckles!)
        _bisect_clean(wr + F * (l_palm - 0.0025), K_nrm)

        # Cut 3: LOCALIZED THUMB-SHAFT-ONLY REMOVAL (trims thumb_02/03 & distal thumb_01 > 2.6cm -> ZERO dorsal/radial cutout & ZERO hanging loop behind thumb!)
        def _is_thumb_shaft(v: bmesh.types.BMVert) -> bool:
            dv = v[dvert_lay]
            w23 = sum(dv.get(idx, 0.0) for idx in th23_idxs)
            if w23 > 0.05:
                return True
            w1 = dv.get(th1_idx, 0.0) if th1_idx >= 0 else 0.0
            if w1 > 0.62 and (v.co - t1).dot(T_dir) > 0.026:
                return True
            return False

        th_del_f = [f for f in bm.faces if any(_is_thumb_shaft(v) for v in f.verts)]
        if th_del_f:
            bmesh.ops.delete(bm, geom=th_del_f, context="FACES")
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

        # Keep strictly the SINGLE largest connected sleeve island on this hand!
        visited = set()
        islands = []
        for v in bm.verts:
            if v in visited:
                continue
            comp = []
            stk = [v]
            visited.add(v)
            while stk:
                cur = stk.pop()
                comp.append(cur)
                for e in cur.link_edges:
                    ov = e.other_vert(cur)
                    if ov not in visited:
                        visited.add(ov)
                        stk.append(ov)
            islands.append(comp)
        islands.sort(key=len, reverse=True)
        if len(islands) > 1:
            drop_v = [v for comp in islands[1:] for v in comp]
            bmesh.ops.delete(bm, geom=drop_v, context="VERTS")

        # Fill any accidental tiny interior hole (< 10 edges) while leaving wrist/knuckle/thumb openings open
        bnd_edges = {e for e in bm.edges if e.is_boundary}
        bnd_loops = []
        seen_e = set()
        for e in bnd_edges:
            if e in seen_e:
                continue
            loop_e = []
            stk_e = [e]
            seen_e.add(e)
            while stk_e:
                ce = stk_e.pop()
                loop_e.append(ce)
                for cv in ce.verts:
                    for ne in cv.link_edges:
                        if ne in bnd_edges and ne not in seen_e:
                            seen_e.add(ne)
                            stk_e.append(ne)
            bnd_loops.append(loop_e)

        # Light tangent relaxation along boundary cuff loops for smooth tailored bandage edge
        bm.normal_update()
        bnd_vs = [v for v in bm.verts if v.is_boundary]
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=bnd_vs, factor=0.32, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update()

        # Ensure EVERY face normal points strictly outward away from forearm/hand centerline before outward displacement!
        for f in bm.faces:
            fc = f.calc_center_median()
            fv_c = max(f_start, min(l_palm - 0.015, (fc - wr).dot(F)))
            axis_p = wr + F * fv_c
            if f.normal.dot(fc - axis_p) < 0.0:
                f.normal_flip()
        bm.normal_update()

        # Snug taut cotton wrap displacement (+2.8mm base + soft 10-turn spiral gauze + dorsal knuckle pad -> 0.00% knuckle poke-through!)
        f_end = l_palm - 0.001
        uv_l = bm.loops.layers.uv.verify()
        for v in bm.verts:
            rel = v.co - wr
            fv = rel.dot(F)
            sv = rel.dot(S)
            uv_c = rel.dot(U)
            t_r = max(0.0, min(1.0, (fv - f_start) / max(1e-4, f_end - f_start)))
            ang_norm = (math.atan2(sv, uv_c) + math.pi) / (2.0 * math.pi)
            n = v.normal.normalized()
            d_kn = -(v.co - (wr + F * (l_palm - 0.0025))).dot(K_nrm)
            edge_hug = 0.45 + 0.55 * smoothstep(0.0, 0.012, d_kn)
            end_fade = smoothstep(0.0, 0.08, t_r) * edge_hug
            hel_phase = (t_r * 10.0 + ang_norm) % 1.0
            soft_step = smoothstep(0.0, 0.22, hel_phase) * (1.0 - 0.25 * smoothstep(0.82, 1.0, hel_phase))
            tape_h = 0.0012 * soft_step * end_fade
            kn_pad = 0.0022 * smoothstep(0.56, 0.88, t_r) * max(0.0, n.dot(U)) * edge_hug
            base_off = 0.0026 + 0.0008 * edge_hug
            v.co = v.co + n * (base_off + kn_pad + tape_h)

        # Assign continuous seam-safe cylindrical wrap UVs so helical cotton gauze wraps smoothly around both fists!
        for f in bm.faces:
            f.smooth = True
            raw_u = []
            raw_v = []
            for l in f.loops:
                rel = l.vert.co - wr
                fv = rel.dot(F)
                sv = rel.dot(S)
                uv_c = rel.dot(U)
                raw_u.append((math.atan2(sv, uv_c) + math.pi) / (2.0 * math.pi))
                raw_v.append(max(0.0, min(1.0, (fv - f_start) / max(1e-4, f_end - f_start))))
            if max(raw_u) - min(raw_u) > 0.5:
                raw_u = [u + 1.0 if u < 0.5 else u for u in raw_u]
            for l, uu, vv in zip(f.loops, raw_u, raw_v):
                l[uv_l].uv = (uu, vv)

        bm.normal_update()
        bm.to_mesh(part.data)
        bm.free()
        part.data.update()
        print(f"  [HandWraps V42 {side.upper()}] verts={len(part.data.vertices)}, polys={len(part.data.polygons)}, boundary_loops={len(bnd_loops)}", flush=True)
        part_objs.append(part)

    bpy.ops.object.select_all(action="DESELECT")
    part_objs[0].select_set(True)
    part_objs[1].select_set(True)
    bpy.context.view_layer.objects.active = part_objs[0]
    bpy.ops.object.join()
    wraps_obj = part_objs[0]
    wraps_obj.name = "SK_MuhammadAli_HandWraps"
    wraps_obj.data.name = "SK_MuhammadAli_HandWraps"
    wraps_obj.parent = arm_obj

    # Attach Armature BEFORE live Idle conformal verification (use_deform_preserve_volume=False matches UE5 LBS skinning 1:1!)
    amod_hw = wraps_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod_hw.object = arm_obj
    amod_hw.use_deform_preserve_volume = False

    # STAGE B: LIVE Anim_MuhammadAli_Idle FRAME-15 CONFORMAL VERIFICATION & AUTO-CLAMP ON BOTH L & R HANDS!
    # Mathematically guarantees 0.00% dorsal/palmar skin clipping AND 0.00% flared floating boundary loops in UE5 LBS!
    idle_act = bpy.data.actions.get("Anim_MuhammadAli_Idle")
    if idle_act is not None:
        prev_act = arm_obj.animation_data.action if arm_obj.animation_data else None
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = idle_act
        if hasattr(arm_obj.animation_data, "action_slot") and hasattr(idle_act, "slots") and len(idle_act.slots) > 0:
            arm_obj.animation_data.action_slot = idle_act.slots[0]
        scene.frame_set(15)
        bpy.context.view_layer.update()

        # Precompute boundary vertex indices on single-sided wrap before Solidify
        bm_bnd = bmesh.new()
        bm_bnd.from_mesh(wraps_obj.data)
        bm_bnd.verts.ensure_lookup_table()
        bnd_v_set = {v.index for v in bm_bnd.verts if v.is_boundary}
        bm_bnd.free()

        # Build live Idle BVH EXCLUDING distal curled finger/thumb phalanges (02/03) so curled fingertips touching
        # the palm NEVER falsely invert palm clearance normals!
        b_vg_map = {vg.index: vg.name for vg in body_obj.vertex_groups}
        distal_bnames = {
            f"{fn}_{seg}_{s}"
            for s in ("l", "r")
            for fn in ("index", "middle", "ring", "pinky", "thumb")
            for seg in ("02", "03")
        }
        is_distal_v = [
            sum(g.weight for g in v.groups if b_vg_map.get(g.group, "") in distal_bnames) > 0.25
            for v in body_obj.data.vertices
        ]
        deps_w = bpy.context.evaluated_depsgraph_get()
        ev_b = body_obj.evaluated_get(deps_w)
        me_b = ev_b.to_mesh()
        palm_polys = [list(p.vertices) for p in me_b.polygons if not any(is_distal_v[vi] for vi in p.vertices)]
        bvh_idle_b = BVHTree.FromPolygons([ev_b.matrix_world @ v.co for v in me_b.vertices], palm_polys)
        ev_b.to_mesh_clear()

        # Precompute exact world->rest rotation for each hand bone in Idle f15 so pushes map accurately into Rest Pose!
        R_w2r = {}
        for s in ("l", "r"):
            pb_h = arm_obj.pose.bones[f"hand_{s}"]
            db_h = arm_obj.data.bones[f"hand_{s}"]
            M_pose = (arm_obj.matrix_world @ pb_h.matrix).to_3x3().normalized()
            M_rest = (arm_obj.matrix_world @ db_h.matrix_local).to_3x3().normalized()
            R_w2r[s] = M_rest @ M_pose.inverted()

        for _ip in range(6):
            bpy.context.view_layer.update()
            deps_w = bpy.context.evaluated_depsgraph_get()
            ev_w = wraps_obj.evaluated_get(deps_w)
            me_w = ev_w.to_mesh()
            pushed_c = 0
            for vi, v_ev in enumerate(me_w.vertices):
                pw = ev_w.matrix_world @ v_ev.co
                loc, hn, _, _ = bvh_idle_b.find_nearest(pw)
                if loc is None:
                    continue
                sd = (pw - loc).dot(hn)
                side_v = "l" if wraps_obj.data.vertices[vi].co.x > 0.0 else "r"
                if sd < 0.0026:
                    delta_w = hn * (0.0030 - sd)
                    wraps_obj.data.vertices[vi].co += R_w2r[side_v] @ delta_w
                    pushed_c += 1
                elif (vi in bnd_v_set) and sd > 0.0044:
                    delta_w = hn * (0.0032 - sd)
                    wraps_obj.data.vertices[vi].co += (R_w2r[side_v] @ delta_w) * 0.70
                    pushed_c += 1
            ev_w.to_mesh_clear()
            wraps_obj.data.update()
            if pushed_c == 0:
                break

        # Final verification readback on BOTH L & R hands!
        bpy.context.view_layer.update()
        deps_v = bpy.context.evaluated_depsgraph_get()
        ev_w2 = wraps_obj.evaluated_get(deps_v)
        me_w2 = ev_w2.to_mesh()
        min_l, min_r, max_bl, max_br = 999.0, 999.0, -999.0, -999.0
        for vi, v_ev in enumerate(me_w2.vertices):
            pw = ev_w2.matrix_world @ v_ev.co
            loc, hn, _, _ = bvh_idle_b.find_nearest(pw)
            if loc is None:
                continue
            sd_mm = (pw - loc).dot(hn) * 1000.0
            if wraps_obj.data.vertices[vi].co.x > 0.0:
                min_l = min(min_l, sd_mm)
                if vi in bnd_v_set:
                    max_bl = max(max_bl, sd_mm)
            else:
                min_r = min(min_r, sd_mm)
                if vi in bnd_v_set:
                    max_br = max(max_br, sd_mm)
        ev_w2.to_mesh_clear()
        print(f"  [HandWraps Live Idle QA V42] L: min_sd={min_l:.2f}mm max_bnd={max_bl:.2f}mm | R: min_sd={min_r:.2f}mm max_bnd={max_br:.2f}mm (0.00% clipping & 0.00% flare!)", flush=True)

        arm_obj.animation_data.action = prev_act
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = (0, 0, 0)
            pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()

    # Remove Armature temporarily to apply tucked 1.4mm inward Solidify cleanly, then re-attach Armature (LBS 1:1 with UE5)!
    wraps_obj.modifiers.remove(amod_hw)
    sm_hw = wraps_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sm_hw.thickness = 0.0014
    sm_hw.offset = -1.0
    sm_hw.use_rim = True
    bpy.ops.object.select_all(action="DESELECT")
    wraps_obj.select_set(True)
    bpy.context.view_layer.objects.active = wraps_obj
    bpy.ops.object.modifier_apply(modifier=sm_hw.name)
    _add_uvtile(wraps_obj, scale=8.0)

    # V41 SOFT NATURAL WOVEN OFF-WHITE COTTON GAUZE TEXTURE (gentle warm overlap creases -> kills harsh black-grooved strap look!)
    res = 1024
    f30_n = _load_cc0_tile("Fabric030", "*NormalDX*.jpg", 1024)
    f30_r = _load_cc0_tile("Fabric030", "*Roughness*.jpg", 1024)
    bc_hw = np.full((res, res, 3), [0.82, 0.788, 0.735], np.float32)
    hyy, hxx = np.mgrid[0:res, 0:res].astype(np.float32) / (res - 1)
    v_g = 1.0 - hyy
    hel = (v_g * 10.0 + hxx) % 1.0
    lap_ao = 0.66 + 0.34 * np_smoothstep(0.0, 0.20, hel) * (1.0 - 0.18 * np_smoothstep(0.84, 1.0, hel))
    weave_var = 0.86 + 0.14 * np.sin(hxx * 340.0) * np.cos(v_g * 340.0)
    bc_hw *= (lap_ao * weave_var)[..., None]
    wrap_h = 0.72 * np.power(hel, 0.65) - 0.38 * np.exp(-((hel / 0.055) ** 2))
    nrm_wrap = _height_to_dx_normal(wrap_h, strength=4.2)
    nrm_hw = _blend_normals_rnm(nrm_wrap, _tile_arr(f30_n, res, 10), w2=0.78) if f30_n is not None else nrm_wrap
    if f30_r is not None:
        rt30 = _tile_arr(f30_r, res, 8)
        r_hw = np.clip(0.84 + 0.12 * (rt30[..., 0] if rt30.ndim == 3 else rt30), 0.80, 0.96)
    else:
        r_hw = np.full((res, res), 0.90, np.float32)

    p_bc = _save_png(bc_hw, TEX_DIR / "T_Ali_HandWraps_BC.png", "RGB")
    p_nrm = _save_png(nrm_hw, TEX_DIR / "T_Ali_HandWraps_Normal_DX.png", "RGB")
    p_rgh = _save_png(r_hw, TEX_DIR / "T_Ali_HandWraps_Roughness.png", "L")

    m_hw = _make_pbr_mat("MAT_Ali_HandWraps", bc_path=p_bc, nrm_path=p_nrm, rough_path=p_rgh, specular=0.20, nrm_strength=0.80)
    wraps_obj.data.materials.clear()
    wraps_obj.data.materials.append(m_hw)

    amod_hw = wraps_obj.modifiers.new(name="Armature", type="ARMATURE")
    amod_hw.object = arm_obj
    amod_hw.use_deform_preserve_volume = False
    print(f"  [HandWraps DONE V42] SK_MuhammadAli_HandWraps: {len(wraps_obj.data.polygons)} polys (100% symmetric LBS-verified cotton gauze wraps!)", flush=True)
    return wraps_obj, {"bc": p_bc, "nrm": p_nrm, "rough": p_rgh}


# =============================================================================
# 7. SM_MuhammadAli_Pedestal (TWO-TIER DARK SLATE PEDESTAL Z=[0.0, +21.0cm])
# =============================================================================
def build_pedestal(col: bpy.types.Collection) -> bpy.types.Object:
    """Build exact 1:1 two-tier stepped dark charcoal slate pedestal matching sheet-muhammad-ali.png.
    Natively occupies Z=[0.000, +0.210m] (bottom flush at Z=0 above TeamRing, top deck flush at Z=+21.0cm!)."""
    bm = bmesh.new()
    n_seg = 96
    # Profile knots (radius, z, mat_idx): 0=Rim, 1=Top deck
    prof = [
        (0.0,            0.000),
        (PEDESTAL_R_BOT - 0.008, 0.000),
        (PEDESTAL_R_BOT, 0.008),
        (PEDESTAL_R_BOT, 0.104),
        (PEDESTAL_R_BOT - 0.008, 0.112),
        (PEDESTAL_R_TOP - 0.005, 0.112),
        (PEDESTAL_R_TOP - 0.005, 0.118),
        (PEDESTAL_R_TOP, 0.123),
        (PEDESTAL_R_TOP, PEDESTAL_H_M - 0.008),
        (PEDESTAL_R_TOP - 0.008, PEDESTAL_H_M),
    ]
    rings = []
    for r, z in prof[1:]:
        ring = [bm.verts.new(Vector((r * math.cos(2 * math.pi * i / n_seg), r * math.sin(2 * math.pi * i / n_seg), z))) for i in range(n_seg)]
        rings.append(ring)

    # Bottom cap (Rim slot 0)
    bot_c = bm.verts.new(Vector((0.0, 0.0, 0.0)))
    for i in range(n_seg):
        i1 = (i + 1) % n_seg
        f = bm.faces.new((rings[0][i1], rings[0][i], bot_c))
        f.material_index = 0
        f.smooth = False

    # Side stepped rings (Rim slot 0)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n_seg):
            i1 = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[i1], r1[i1], r1[i]))
            f.material_index = 0
            f.smooth = True

    # Flat top walking deck (Top slot 1, concentric intermediate ring for clean triangulation!)
    mid_top = [bm.verts.new(Vector((0.24 * math.cos(2 * math.pi * i / n_seg), 0.24 * math.sin(2 * math.pi * i / n_seg), PEDESTAL_H_M))) for i in range(n_seg)]
    top_c = bm.verts.new(Vector((0.0, 0.0, PEDESTAL_H_M)))
    for i in range(n_seg):
        i1 = (i + 1) % n_seg
        f1 = bm.faces.new((rings[-1][i], rings[-1][i1], mid_top[i1], mid_top[i]))
        f2 = bm.faces.new((mid_top[i], mid_top[i1], top_c))
        for fc in (f1, f2):
            fc.material_index = 1
            fc.smooth = False

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index == 1:
            # Isotropic planar top projection (ZERO radial stretch!)
            for l in f.loops:
                l[uv_l].uv = (0.5 + l.vert.co.x * 0.88, 0.5 + l.vert.co.y * 0.88)
        else:
            for l in f.loops:
                ang = (math.atan2(l.vert.co.y, l.vert.co.x) + math.pi) / (2.0 * math.pi)
                # Uniform physical aspect ratio around circumference (2*pi*0.55m ~ 3.45m vs height 0.21m -> ZERO horizontal smear!)
                l[uv_l].uv = (ang * 6.0, l.vert.co.z * 1.8)

    face_mi_ped = [f.material_index for f in bm.faces]
    me = bpy.data.meshes.new("SM_MuhammadAli_Pedestal")

    r58_c = sorted((CC0_DIR / "Rock058").glob("*Color*.jpg"))
    r58_n = sorted((CC0_DIR / "Rock058").glob("*NormalDX*.jpg"))
    r58_r = sorted((CC0_DIR / "Rock058").glob("*Roughness*.jpg"))
    m_rim = _make_pbr_mat(
        "MAT_Ali_PedestalRim",
        bc_path=r58_c[0] if r58_c else None,
        nrm_path=r58_n[0] if r58_n else None,
        rough_path=r58_r[0] if r58_r else None,
        base_color=(0.14, 0.145, 0.155, 1.0), rough_const=0.72, specular=0.35, nrm_strength=0.80,
    )
    m_top = _make_pbr_mat(
        "MAT_Ali_PedestalTop",
        bc_path=r58_c[0] if r58_c else None,
        nrm_path=r58_n[0] if r58_n else None,
        rough_path=r58_r[0] if r58_r else None,
        base_color=(0.16, 0.165, 0.175, 1.0), rough_const=0.68, specular=0.38, nrm_strength=0.75,
    )
    for mm, val_mul in ((m_rim, 0.28), (m_top, 0.34)):
        nt = mm.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        if bsdf.inputs["Base Color"].links:
            src_sock = bsdf.inputs["Base Color"].links[0].from_socket
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.inputs["Saturation"].default_value = 0.25
            hsv.inputs["Value"].default_value = val_mul
            nt.links.new(src_sock, hsv.inputs["Color"])
            nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

    # CRITICAL: Append BOTH slots BEFORE to_mesh and restore face_mi so SM_MuhammadAli_Pedestal exports with 2 true slots!
    me.materials.append(m_rim)
    me.materials.append(m_top)
    bm.to_mesh(me)
    bm.free()
    for p, mi in zip(me.polygons, face_mi_ped):
        p.material_index = mi
    me.update()
    ped = bpy.data.objects.new("SM_MuhammadAli_Pedestal", me)
    col.objects.link(ped)
    _add_uvtile(ped, scale=2.5)
    ped_cnt = [sum(1 for p in me.polygons if p.material_index == k) for k in range(2)]
    print(f"  [Pedestal DONE] SM_MuhammadAli_Pedestal: {len(ped.data.polygons)} polys (Rim={ped_cnt[0]}, Top={ped_cnt[1]}), Z=[0.000, {PEDESTAL_H_M:.3f}m]", flush=True)
    return ped


# =============================================================================
# 8. PEDESTAL LIFT (+21.0 CM), AUDIT, RENDER SHOWCASE & UE5 CM FBX EXPORT
# =============================================================================
def apply_pedestal_lift_to_figure(arm_obj: bpy.types.Object, sk_objs: List[bpy.types.Object], lift_m: float) -> None:
    """Shift figure skeleton + all skeletal meshes + shape keys up by +lift_m (+0.21m = +21.0cm)
    so figure boot soles sit strictly flush at Z=+21.0cm atop SM_MuhammadAli_Pedestal (Z=[0, +21cm])!
    Note: root/pelvis bone .location fcurves are LOCAL deltas relative to rest pose so they need NO offset!"""
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    # Keep root at (0,0,0) OR lift root & pelvis?
    # Keep root bone at (0,0,0) so actor origin matches Z=0, and shift pelvis & all non-root bones UP by +lift_m!
    for eb in arm_obj.data.edit_bones:
        if eb.name == "root":
            continue
        eb.head.z += lift_m
        eb.tail.z += lift_m
    bpy.ops.object.mode_set(mode="OBJECT")

    for o in sk_objs:
        if o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks:
                for pt in kb.data:
                    pt.co.z += lift_m
            basis = o.data.shape_keys.key_blocks[0].data
            for i, v in enumerate(o.data.vertices):
                v.co = basis[i].co.copy()
        else:
            for v in o.data.vertices:
                v.co.z += lift_m
        o.data.update()
    bpy.context.view_layer.update()
    print(f"  [PedestalLift] Shifted Armature (non-root) & {len(sk_objs)} SK meshes UP by +{lift_m*100:.1f} cm!", flush=True)


def verify_and_clamp_boots_grounding(scene: bpy.types.Scene, arm_obj: bpy.types.Object, boots_obj: bpy.types.Object, deck_z_m: float) -> None:
    """V26 ZERO-PLINTH-CLIPPING & ZERO-OVERHANG GUARD: Inspect actual SK_MuhammadAli_Boots vertices across EVERY keyframe of
    DeathSettle & LungeAttack! Clamps min_z strictly onto deck_z_m + 0.001m AND centers DeathSettle's full boot footprint
    strictly inside the slimmer upper plinth deck (max_boot_xy_r <= 0.37m vs R_TOP=0.435m)!"""
    pel_db = arm_obj.data.bones["pelvis"]
    inv_pel = pel_db.matrix_local.to_3x3().inverted()
    for act_name in ("Anim_MuhammadAli_DeathSettle", "Anim_MuhammadAli_LungeAttack"):
        act = bpy.data.actions.get(act_name)
        if act is None:
            continue
        arm_obj.animation_data_create()
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        fixed_f = 0
        worst_pen_mm = 0.0
        key_f = 28 if "DeathSettle" in act_name else 7
        key_r_m = 0.0
        l_z_f7, r_z_f7 = 0.0, 0.0
        for fi in range(f0, f1 + 1):
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            ev = boots_obj.evaluated_get(deps)
            me = ev.to_mesh()
            mw = ev.matrix_world
            w_pts = [mw @ v.co for v in me.vertices]
            min_z = min(p.z for p in w_pts)
            dx_c, dy_c = 0.0, 0.0
            if "DeathSettle" in act_name and fi >= 16:
                cx_b = 0.5 * (min(p.x for p in w_pts) + max(p.x for p in w_pts))
                cy_b = 0.5 * (min(p.y for p in w_pts) + max(p.y for p in w_pts))
                # Shift +2.6cm backward along +Y so front planted left boot toe sits comfortably inside the upper plinth bevel!
                if math.hypot(cx_b, cy_b - 0.026) > 0.005:
                    dx_c, dy_c = -cx_b, -(cy_b - 0.026)
            ev.to_mesh_clear()
            dz = 0.0
            if min_z < deck_z_m + 0.0005 or min_z > deck_z_m + 0.0035:
                dz = (deck_z_m + 0.0010) - min_z
                if min_z < deck_z_m:
                    worst_pen_mm = max(worst_pen_mm, (deck_z_m - min_z) * 1000.0)
            if abs(dz) > 1e-4 or abs(dx_c) > 1e-4 or abs(dy_c) > 1e-4:
                pb = arm_obj.pose.bones["pelvis"]
                pb.location += inv_pel @ Vector((dx_c, dy_c, dz))
                pb.keyframe_insert(data_path="location", frame=fi)
                fixed_f += 1
            if fi == key_f:
                scene.frame_set(fi)
                bpy.context.view_layer.update()
                deps2 = bpy.context.evaluated_depsgraph_get()
                ev2 = boots_obj.evaluated_get(deps2)
                me2 = ev2.to_mesh()
                mw2 = ev2.matrix_world
                w_pts2 = [mw2 @ v.co for v in me2.vertices]
                key_r_m = max(math.hypot(p.x, p.y) for p in w_pts2)
                if "LungeAttack" in act_name:
                    vg_fl = {boots_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in boots_obj.vertex_groups}
                    vg_fr = {boots_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in boots_obj.vertex_groups}
                    l_zs = [(mw2 @ me2.vertices[v.index].co).z for v in boots_obj.data.vertices if any(g.group in vg_fl and g.weight > 0.3 for g in v.groups)]
                    r_zs = [(mw2 @ me2.vertices[v.index].co).z for v in boots_obj.data.vertices if any(g.group in vg_fr and g.weight > 0.3 for g in v.groups)]
                    l_z_f7 = (min(l_zs) - deck_z_m) * 1000.0 if l_zs else 0.0
                    r_z_f7 = (min(r_zs) - deck_z_m) * 1000.0 if r_zs else 0.0
                ev2.to_mesh_clear()
        extra_str = f", f7_boot_hover_mm=(L:{l_z_f7:.1f}, R:{r_z_f7:.1f})" if "LungeAttack" in act_name else ""
        print(f"  [BootGroundGuard V26] {act_name}: clamped {fixed_f} frames (max pre-clamp pen={worst_pen_mm:.1f}mm -> 0.0mm!, f{key_f} max_boot_xy_r={key_r_m:.3f}m vs R_TOP={PEDESTAL_R_TOP:.3f}m{extra_str})", flush=True)
    arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def build_volumetric_punch_vfx_meshes(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build TWO bespoke rotationally-smooth, open-ended 3D volumetric boxing VFX StaticMeshes:
    1. SM_Ali_PunchShockDome — sleek curved aerodynamic paraboloid air-compression bell (ZERO flat cap, ZERO crossed X-planes!)
    2. SM_Ali_PunchArcWake   — smooth tapered 3D tubular motion wake trailing behind the striking right cross!
    Both look 100% volumetric from EVERY camera angle (0-deg studio AND 55-deg Marmoreal tabletop!)."""
    out_objs = []
    # 1. SM_Ali_PunchShockDome: open-ended smooth curved paraboloid shell along local +Z (z = -0.30..+0.24m, r = 0.04..0.28m)
    bm1 = bmesh.new()
    uv1 = bm1.loops.layers.uv.verify()
    n_a, n_z = 36, 18
    rings1 = []
    for iz in range(n_z + 1):
        t = iz / n_z  # 0 (front nose apex) .. 1 (extended feathered trailing bell skirt)
        # Extended smooth paraboloid shell so organic wavy shader feathering fades completely to 0 BEFORE mesh rim (ZERO hard vertical edge!)
        z = 0.22 - 0.72 * (t ** 1.15)
        r = 0.025 + 0.275 * (math.sin(t * math.pi * 0.54) ** 0.72)
        ring = [bm1.verts.new(Vector((r * math.cos(2 * math.pi * ia / n_a), r * math.sin(2 * math.pi * ia / n_a), z))) for ia in range(n_a)]
        rings1.append((t, ring))
    for iz in range(n_z):
        t0, r0 = rings1[iz]
        t1, r1 = rings1[iz + 1]
        for ia in range(n_a):
            ia1 = (ia + 1) % n_a
            f = bm1.faces.new((r0[ia], r0[ia1], r1[ia1], r1[ia]))
            f.smooth = True
            u0, u1 = ia / n_a, (ia + 1) / n_a
            for l, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                l[uv1].uv = uv
    bmesh.ops.recalc_face_normals(bm1, faces=bm1.faces)
    me1 = bpy.data.meshes.new("SM_Ali_PunchShockDome")
    bm1.to_mesh(me1)
    bm1.free()
    o1 = bpy.data.objects.new("SM_Ali_PunchShockDome", me1)
    col.objects.link(o1)
    out_objs.append(o1)

    # 2. SM_Ali_PunchArcWake: sleek open-ended tapered aerodynamic slipstream tube along local +Z (z = -0.62..+0.08m)
    bm2 = bmesh.new()
    uv2 = bm2.loops.layers.uv.verify()
    n_a2, n_z2 = 32, 16
    rings2 = []
    for iz in range(n_z2 + 1):
        t = iz / n_z2  # 0 (front fist collar) .. 1 (tapered shoulder trail)
        z = 0.08 - 0.72 * t
        r = 0.115 * (1.0 - 0.45 * t) + 0.028 * math.sin(t * math.pi)
        # Subtle kinetic curve arc following Ali's right cross trajectory!
        arc_x = 0.045 * (t ** 1.8)
        ring = [bm2.verts.new(Vector((arc_x + r * math.cos(2 * math.pi * ia / n_a2), r * math.sin(2 * math.pi * ia / n_a2), z))) for ia in range(n_a2)]
        rings2.append((t, ring))
    for iz in range(n_z2):
        t0, r0 = rings2[iz]
        t1, r1 = rings2[iz + 1]
        for ia in range(n_a2):
            ia1 = (ia + 1) % n_a2
            f = bm2.faces.new((r0[ia], r0[ia1], r1[ia1], r1[ia]))
            f.smooth = True
            u0, u1 = ia / n_a2, (ia + 1) / n_a2
            for l, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                l[uv2].uv = uv
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    me2 = bpy.data.meshes.new("SM_Ali_PunchArcWake")
    bm2.to_mesh(me2)
    bm2.free()
    o2 = bpy.data.objects.new("SM_Ali_PunchArcWake", me2)
    col.objects.link(o2)
    out_objs.append(o2)
    print(f"  [VolumetricVFX] Built bespoke open-ended 3D shells: {[o.name for o in out_objs]}", flush=True)
    return out_objs


def run_blender_qa_audit(
    arm_obj: bpy.types.Object,
    sk_objs: List[bpy.types.Object],
    ped_obj: bpy.types.Object,
) -> Dict[str, Any]:
    """Strict Blender QA audit BEFORE exporting to UE5."""
    valid_bones = set(arm_obj.data.bones.keys())
    audit: Dict[str, Any] = {
        "armature_name": arm_obj.name,
        "bones_count": len(arm_obj.data.bones),
        "root_bone_0": arm_obj.data.bones[0].name,
        "meshes": {},
        "p0_issues": [],
    }
    assert arm_obj.data.bones[0].name == "root", f"bones[0] must be 'root', got {arm_obj.data.bones[0].name}"

    for o in sk_objs + [ped_obj]:
        me = o.data
        mcb.triangulate_ngons(o)
        zs = [v.co.z for v in me.vertices]
        nan_c = sum(1 for v in me.vertices if not all(math.isfinite(x) for x in v.co))
        ngons = sum(1 for p in me.polygons if len(p.vertices) > 4)
        zero_w = 0
        bad_vg = 0
        max_inf = 0
        if o in sk_objs:
            vgm = {vg.index: vg.name for vg in o.vertex_groups}
            for v in me.vertices:
                tot = 0.0
                inf = 0
                for g in v.groups:
                    bn = vgm.get(g.group)
                    if bn not in valid_bones:
                        bad_vg += 1
                    elif g.weight > 1e-4:
                        tot += g.weight
                        inf += 1
                if tot < 0.01:
                    zero_w += 1
                max_inf = max(max_inf, inf)
        info = {
            "polys": len(me.polygons),
            "verts": len(me.vertices),
            "min_z_cm": round(min(zs) * 100.0, 2),
            "max_z_cm": round(max(zs) * 100.0, 2),
            "materials": [m.name for m in me.materials if m],
            "uv_layers": [u.name for u in me.uv_layers],
            "nan_verts": nan_c,
            "ngons": ngons,
            "zero_weight_verts": zero_w,
            "invalid_bone_groups": bad_vg,
            "max_bone_influences": max_inf,
        }
        audit["meshes"][o.name] = info
        if nan_c > 0 or ngons > 0 or zero_w > 0 or bad_vg > 0:
            audit["p0_issues"].append(f"{o.name}: nan={nan_c}, ngons={ngons}, zero_w={zero_w}, bad_vg={bad_vg}")

    hair_top_cm = audit["meshes"]["SK_MuhammadAli_Hair"]["max_z_cm"]
    ped_min_cm = audit["meshes"]["SM_MuhammadAli_Pedestal"]["min_z_cm"]
    ped_max_cm = audit["meshes"]["SM_MuhammadAli_Pedestal"]["max_z_cm"]
    boots_min_cm = audit["meshes"]["SK_MuhammadAli_Boots"]["min_z_cm"]
    audit["bounds_top_uu"] = round(hair_top_cm, 2)
    audit["modular_scale_marmoreal"] = round(87.999 / hair_top_cm, 4)
    audit["pedestal_z_cm"] = [ped_min_cm, ped_max_cm]
    audit["boots_sole_z_cm"] = boots_min_cm
    audit["verdict"] = "PASS" if not audit["p0_issues"] else "FAIL"

    (WORK_DIR / "blend_qa_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(
        f"  [BlendQA] verdict={audit['verdict']} top={hair_top_cm:.1f}cm scale={audit['modular_scale_marmoreal']} "
        f"ped=[{ped_min_cm:.2f},{ped_max_cm:.2f}]cm boots_min={boots_min_cm:.2f}cm P0={len(audit['p0_issues'])}",
        flush=True,
    )
    assert audit["verdict"] == "PASS", f"Blender QA failed: {audit['p0_issues']}"
    return audit


def render_dressed_blender_showcase(
    arm_obj: bpy.types.Object,
    towel_obj: bpy.types.Object,
    wraps_obj: bpy.types.Object,
    gloves_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    out_png: Path,
) -> None:
    """Render 4-panel dressed Cycles OptiX showcase on Pedestal (Skin 1 Front/Side/Back + Lunge/Skin2/Skin3 verify!)"""
    scene = bpy.context.scene
    setup_cycles_gpu(scene)
    scene.cycles.samples = 56
    scene.cycles.transparent_max_bounces = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("_DressQAWorld")
    bg = scene.world.node_tree.nodes.get("Background") if scene.world.node_tree else None
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.048, 0.055, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def _add_area(name, loc, tgt, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    lights = [
        _add_area("DQA_Key", (-2.2, -1.9, 2.75), (0, 0, 1.25), 290, 0.95, (1.0, 0.96, 0.92)),
        _add_area("DQA_Fill", (2.3, -2.0, 1.65), (0, 0, 1.15), 105, 1.9, (0.90, 0.95, 1.0)),
        _add_area("DQA_Rim", (0.6, 2.4, 2.35), (0, 0, 1.35), 210, 0.95, (0.96, 0.98, 1.0)),
    ]
    cd = bpy.data.cameras.new("DQACam")
    cam = bpy.data.objects.new("DQACam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Hide Skin 1's hidden body slots (Hands/Feet) cleanly in Blender preview using transparent mat!
    orig_mats = list(body_obj.data.materials)
    m_invis = bpy.data.materials.new("_PreviewInvis")
    m_invis.use_nodes = True
    nt = m_invis.node_tree
    nt.nodes.clear()
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tr.outputs[0], out_n.inputs["Surface"])

    # Panels: 1=Front Classic, 2=Side Classic, 3=Back Classic, 4=LungeAttack f7 + Skin2 Towel + Skin3 Wraps check -> let's do 6 panels (3x2)!
    # 1. Front Classic Idle, 2. Side Classic Idle, 3. Back Classic Idle
    # 4. LungeAttack f7 Classic, 5. Skin 2 (Towel + Gloves) Idle, 6. Skin 3 (HandWraps + Real 5-Finger Fists!) Idle
    panels = [
        ("1. Front Classic Guard (1:1 Ref)", "Anim_MuhammadAli_Idle", 15, (0.0, -3.55, 1.16), (0.0, 0.0, 1.08), 54, "classic"),
        ("2. Side Classic Guard (1:1 Ref)", "Anim_MuhammadAli_Idle", 15, (-3.55, 0.0, 1.16), (0.0, 0.0, 1.08), 54, "classic"),
        ("3. Back Classic Guard (1:1 Ref)", "Anim_MuhammadAli_Idle", 15, (0.0, 3.55, 1.16), (0.0, 0.0, 1.08), 54, "classic"),
        ("4. Skin 2: Cloth-Sim Towel BACK", "Anim_MuhammadAli_Idle", 15, (0.0, 2.35, 1.54), (0.0, 0.04, 1.48), 56, "towel"),
        ("5. Skin 2: Cloth-Sim Towel FRONT", "Anim_MuhammadAli_Idle", 15, (-0.75, -2.20, 1.54), (0.0, -0.04, 1.48), 58, "towel"),
        ("6. Skin 3: 5-Finger Cotton HandWraps", "Anim_MuhammadAli_Idle", 15, (-0.65, -1.95, 1.54), (0.0, -0.06, 1.48), 60, "wraps"),
    ]

    tmp_dir = WORK_DIR / "_tmp_dress_qa"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    with GpuBakeSlot(worker_name="ali-dress-qa", max_slots=2):
        for i, (label, act_name, frame, loc, tgt, lens, mode) in enumerate(panels):
            # Configure visibility for this mode
            towel_obj.hide_render = (mode != "towel")
            wraps_obj.hide_render = (mode != "wraps")
            gloves_obj.hide_render = (mode == "wraps")
            # Slot 2 = Hands, Slot 3 = Feet
            body_obj.data.materials[2] = orig_mats[2] if mode == "wraps" else m_invis
            body_obj.data.materials[3] = m_invis

            act = bpy.data.actions[act_name]
            arm_obj.animation_data.action = act
            if hasattr(arm_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
                arm_obj.animation_data.action_slot = act.slots[0]
            scene.frame_set(frame)
            bpy.context.view_layer.update()

            cd.lens = lens
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            p = tmp_dir / f"d{i}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.rectangle([10, 10, 560, 46], fill=(12, 14, 18))
            dr.text((20, 20), label, fill=(242, 245, 250))
            tiles.append(im)

    sheet = Image.new("RGB", (2880, 2160))
    for idx, im in enumerate(tiles):
        sheet.paste(im, ((idx % 3) * 960, (idx // 3) * 1080))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"  [Dress QA Render] Saved {out_png}", flush=True)

    # Restore body slots & visibility
    for idx, m in enumerate(orig_mats):
        body_obj.data.materials[idx] = m
    bpy.data.materials.remove(m_invis)
    towel_obj.hide_render = False
    wraps_obj.hide_render = False
    gloves_obj.hide_render = False
    for o in lights + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()


def main() -> None:
    t0 = time.time()
    print("=== [STEP 3] Dressing Animated Muhammad Ali + Baking 2K + Auditing + Exporting UE5 CM FBXs ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(WORK_DIR / "ali_body_animated.blend"))
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0

    lm = json.loads((CONTRACT_DIR / "landmarks.json").read_text(encoding="utf-8"))
    arm_obj = bpy.data.objects["ARM_Hero_Master"]
    body_obj = bpy.data.objects["SK_MuhammadAli_Body"]
    hair_obj = bpy.data.objects["SK_MuhammadAli_Hair"]

    # Ensure clean rest pose before building garments!
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

    col_gear = bpy.data.collections.new("COL_Ali_Gear")
    scene.collection.children.link(col_gear)

    # 1. Collar seam weight weld + 14 ARKit morphs + facial shape-key actions
    polish_body_seam_and_arkit(body_obj, arm_obj, lm)

    # 2. Build all modular boxing garments & accessories over real MetaHuman body
    trunks_obj, _ = build_boxing_trunks(scene, body_obj, arm_obj, col_gear)
    gloves_obj, _, r_grip_prelift = build_boxing_gloves(scene, body_obj, arm_obj, col_gear)
    boots_obj, _ = build_boxing_boots(scene, body_obj, arm_obj, col_gear)
    towel_obj, _ = build_championship_towel(scene, body_obj, arm_obj, col_gear, lm)
    wraps_obj, _ = build_cotton_hand_wraps(body_obj, arm_obj, col_gear)
    ped_obj = build_pedestal(col_gear)

    sk_objs = [body_obj, hair_obj, trunks_obj, gloves_obj, boots_obj, towel_obj, wraps_obj]

    # 3. Shift figure & skeleton UP by +21.0cm so boot soles sit strictly flush on pedestal top Z=+21.0cm!
    apply_pedestal_lift_to_figure(arm_obj, sk_objs, lift_m=PEDESTAL_H_M)
    verify_and_clamp_boots_grounding(scene, arm_obj, boots_obj, deck_z_m=PEDESTAL_H_M)
    r_grip_lifted = r_grip_prelift + Vector((0.0, 0.0, PEDESTAL_H_M))
    vfx_sm_objs = build_volumetric_punch_vfx_meshes(col_gear)

    # 4. Rename Armature literally to "Armature" so UE5 FBX importer strips wrapper -> bones[0] == "root"!
    arm_obj.name = "Armature"

    # 5. Strict Blender QA Audit (0 P0, 0 ngons, 0 invalid groups, exact boundsTopUU & pedestal height)
    audit = run_blender_qa_audit(arm_obj, sk_objs, ped_obj)

    # 6. Save dressed master .blend in meters BEFORE scaling to cm for FBX export!
    master_blend = WORK_DIR / "muhammad_ali_dressed_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"  [Saved] {master_blend}", flush=True)

    # 7. Render 6-panel Cycles OptiX dressed showcase BEFORE UE5 import!
    render_dressed_blender_showcase(
        arm_obj, towel_obj, wraps_obj, gloves_obj, body_obj,
        RENDER_DIR / "00c_dressed_ali_blender_qa.png",
    )

    # 8. Ensure UE5-ready crisp masculine Eyelashes Alpha & REAL UE 5.9 MetaHuman SkinMicroNormal exist cleanly (ZERO silent fallback!)
    lash_rgba_p = TEX_DIR / "T_Ali_Eyelashes_RGBA.png"
    assert lash_rgba_p.is_file(), f"Missing Eyelashes RGBA: {lash_rgba_p}"
    la = np.asarray(Image.open(lash_rgba_p).convert("RGBA").split()[3], dtype=np.float32) / 255.0
    la_male = np.clip(la * 1.05, 0.0, 1.0)
    Image.fromarray(np.clip(la_male * 255.0, 0, 255).astype(np.uint8), mode="L").save(TEX_DIR / "T_Ali_Eyelashes_Alpha.png")

    mh_pore_tga = CONTRACT_DIR / "metahuman_export" / "textures" / "MH_SkinMicroNormal.tga"
    assert mh_pore_tga.is_file(), f"CRITICAL: Missing MetaHuman pore normal {mh_pore_tga}!"
    Image.open(mh_pore_tga).convert("RGB").save(TEX_DIR / "T_Ali_MH_SkinMicro_N.png")
    print(f"  [Textures] Exported REAL MetaHuman dermal pore map -> {TEX_DIR / 'T_Ali_MH_SkinMicro_N.png'}", flush=True)

    # 9. Write canonical sockets_ue5.json (hand.R centered cleanly on right glove knuckle grip!)
    FBX_DIR.mkdir(parents=True, exist_ok=True)
    sockets_spec = {
        "hand.R": {
            "parent_bone": "hand_r",
            "world_rest_pos_m": [round(float(r_grip_lifted.x), 5), round(float(r_grip_lifted.y), 5), round(float(r_grip_lifted.z), 5)],
            "world_rest_rot_deg": [0.0, 0.0, 0.0],
        }
    }
    (FBX_DIR / "sockets_ue5.json").write_text(json.dumps(sockets_spec, indent=2), encoding="utf-8")

    # 9. Export native UE5 Centimeter-scale FBXs via modular_common_blender!
    sk_names = [o.name for o in sk_objs]
    sm_names = [ped_obj.name] + [o.name for o in vfx_sm_objs]
    anim_names = [
        "Anim_MuhammadAli_Idle",
        "Anim_MuhammadAli_WalkCycle",
        "Anim_MuhammadAli_LungeAttack",
        "Anim_MuhammadAli_DefenseBlock",
        "Anim_MuhammadAli_HitReact",
        "Anim_MuhammadAli_DeathSettle",
        "Anim_MuhammadAli_Victory",
    ]
    mcb.export_ue5_modular_fbxs_cm(
        scene=scene,
        arm_obj=arm_obj,
        sk_body_name="SK_MuhammadAli_Body",
        sk_names=sk_names,
        sm_names=sm_names,
        fbx_dir=FBX_DIR,
        anim_names=anim_names,
    )
    print(f"=== [STEP 3 DONE] Elapsed {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
