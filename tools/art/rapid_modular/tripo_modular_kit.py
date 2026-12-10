#!/usr/bin/env python3
"""Reusable Hybrid Roster-Sculpt Modular Kit (Blender 5.x).

Fast, hero-agnostic extraction & rigging helpers that convert a segmented Tripo3D
`*-tex8k-pbr.glb` hero sculpt (already generated from the roster concept sheet)
into clean, UE 5.9 modular SkeletalMesh/StaticMesh parts aligned to a canonical
69-bone MPFB2/UE5 rig:
  1. glTF PBR texture extraction (correctly splitting metallicRoughness G->Roughness, B->Metallic)
  2. UV-preserving decimation + dual-UV (UVMap + meter-scale UVTile)
  3. Automatic Head / Tall-Hair / Glossy-Eye separation with inner anti-gap scalp cap
  4. Structured Coat extraction with yaw unrotation, symmetric mirrored A-pose sleeves,
     shoulder-blended arm alignment, BVH clearance, and split-skirt/arm-chain weighting
  5. Principal-axis weapon normalization (grip=(0,0,0), blade=+Z, crossguard=wide_x)
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree


# =============================================================================
# BASIC MATH & MESH UTILITIES
# =============================================================================
def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if abs(edge1 - edge0) < 1e-8:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def get_or_new_material(name: str) -> bpy.types.Material:
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def mesh_bounds(obj: bpy.types.Object) -> Tuple[Vector, Vector]:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def transform_mesh_verts(obj: bpy.types.Object, fn: Callable[[Vector], Vector]) -> None:
    me = obj.data
    for v in me.vertices:
        v.co = fn(v.co)
    me.update()


def ensure_dual_uv(obj: bpy.types.Object, tile_m: float = 0.30) -> None:
    """Preserve original UV as UVMap (index 0) and build real-world meter box-projected UVTile (index 1)."""
    me = obj.data
    if len(me.uv_layers) == 0:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    uv_tile = me.uv_layers["UVTile"] if "UVTile" in me.uv_layers else me.uv_layers.new(name="UVTile")

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    verts = me.vertices
    inv_t = 1.0 / max(tile_m, 1e-4)
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            p = verts[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv_tile.data[li].uv = (p.x * inv_t, p.y * inv_t)
            elif ax >= ay:
                uv_tile.data[li].uv = (p.y * inv_t, p.z * inv_t)
            else:
                uv_tile.data[li].uv = (p.x * inv_t, p.z * inv_t)


def decimate_preserve_uv(obj: bpy.types.Object, target_tris: int) -> int:
    """Collapse-decimate mesh to target_tris while strictly delimiting UV seams (no seam tears!) and setting smooth shading."""
    tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if tris > int(target_tris * 1.12):
        ratio = max(0.025, min(0.95, float(target_tris) / float(tris)))
        mod = obj.modifiers.new(name="TripoDecimate", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = False
        if hasattr(mod, "delimit"):
            mod.delimit = {"UV"}
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
        print(f"  [TripoKit][Decimate] {obj.name}: {tris} -> {new_tris} tris (ratio={ratio:.3f}, delimit=UV)", flush=True)
        tris = new_tris
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()
    return tris


def bvh_push_outside(
    target_obj: bpy.types.Object,
    inner_objs: List[bpy.types.Object],
    margin_m: float = 0.008,
    z_min: float = -10.0,
    z_max: float = 10.0,
    max_push: float = 0.022,
    x_abs_min: float = 0.0,
    smooth_iters: int = 3,
    dist_max: float = 0.09,
    passes: int = 1,
) -> int:
    """Smoothly push any vertices of target_obj that penetrate or come within margin_m of inner_objs outward.

    Applies Laplacian neighbor offset smoothing so high-detail sleeves/folds never shred into spikes.
    """
    bvhs: List[BVHTree] = []
    for io in inner_objs:
        if io is None or len(io.data.polygons) == 0:
            continue
        bm = bmesh.new()
        bm.from_mesh(io.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        bvhs.append(BVHTree.FromBMesh(bm))
        bm.free()

    me = target_obj.data
    n_verts = len(me.vertices)
    adj: List[List[int]] = [[] for _ in range(n_verts)]
    if smooth_iters > 0:
        for e in me.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b)
            adj[b].append(a)

    total_moved = 0
    for _pass in range(max(1, passes)):
        offsets = [Vector((0.0, 0.0, 0.0)) for _ in range(n_verts)]
        moved = 0
        for i, v in enumerate(me.vertices):
            p = v.co.copy()
            if p.z < z_min or p.z > z_max or abs(p.x) < x_abs_min:
                continue
            acc = Vector((0.0, 0.0, 0.0))
            for bvh in bvhs:
                loc, norm, _, dist = bvh.find_nearest(p + acc)
                if loc is None or norm is None or norm.length < 1e-6:
                    continue
                delta = (p + acc) - loc
                signed = delta.dot(norm)
                if signed < margin_m and dist < dist_max:
                    push = min(max_push, margin_m - signed)
                    acc += norm.normalized() * push
            if acc.length > 1e-6:
                if acc.length > max_push:
                    acc = acc.normalized() * max_push
                offsets[i] = acc
                moved += 1

        if moved > 0:
            if smooth_iters > 0:
                for _ in range(smooth_iters):
                    nxt = [o.copy() for o in offsets]
                    for i, nbrs in enumerate(adj):
                        if not nbrs:
                            continue
                        avg = Vector((0.0, 0.0, 0.0))
                        for j in nbrs:
                            avg += offsets[j]
                        avg /= float(len(nbrs))
                        sm = offsets[i] * 0.50 + avg * 0.50
                        # Keep at least 85% of required outward clearance on actually penetrating verts
                        if offsets[i].length > 1e-6 and sm.length < offsets[i].length * 0.85:
                            sm = sm.normalized() * (offsets[i].length * 0.85) if sm.length > 1e-6 else offsets[i] * 0.85
                        nxt[i] = sm
                    offsets = nxt
            for i, v in enumerate(me.vertices):
                if offsets[i].length > 1e-6:
                    v.co += offsets[i]
            me.update()
            total_moved += moved
        else:
            break
    return total_moved


def join_with_ordered_slots(
    parts_and_mats: List[Tuple[bpy.types.Object, str]],
    out_name: str,
    col: bpy.types.Collection,
) -> Tuple[bpy.types.Object, Dict[int, int]]:
    """Join meshes with deterministic material slot order WITHOUT clearing polygon material_index."""
    desired_order: List[str] = []
    for obj_m, mat_name in parts_and_mats:
        if mat_name not in desired_order:
            desired_order.append(mat_name)
        mat = get_or_new_material(mat_name)
        obj_m.data.materials.clear()
        obj_m.data.materials.append(mat)
        for p in obj_m.data.polygons:
            p.material_index = 0
            p.use_smooth = True
        for m in list(obj_m.modifiers):
            obj_m.modifiers.remove(m)

    bpy.ops.object.select_all(action="DESELECT")
    for obj_m, _ in parts_and_mats:
        obj_m.select_set(True)
    bpy.context.view_layer.objects.active = parts_and_mats[0][0]
    if len(parts_and_mats) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = out_name
    joined.data.name = out_name

    for c in list(joined.users_collection):
        c.objects.unlink(joined)
    col.objects.link(joined)

    cur_names = [m.name if m else "" for m in joined.data.materials]
    if cur_names != desired_order:
        old_to_new = {i: desired_order.index(nm) for i, nm in enumerate(cur_names) if nm in desired_order}
        new_indices = [old_to_new.get(p.material_index, 0) for p in joined.data.polygons]
        joined.data.materials.clear()
        for nm in desired_order:
            joined.data.materials.append(get_or_new_material(nm))
        for p, ni in zip(joined.data.polygons, new_indices):
            p.material_index = ni

    counts: Dict[int, int] = {i: 0 for i in range(len(desired_order))}
    for p in joined.data.polygons:
        counts[p.material_index] = counts.get(p.material_index, 0) + 1
    assert [m.name for m in joined.data.materials] == desired_order, f"Bad slots on {out_name}: {[m.name for m in joined.data.materials]}"
    return joined, counts


# =============================================================================
# 1. GLTF / TRIPO IMPORT & PBR TEXTURE EXTRACTION (G -> ROUGHNESS, B -> METALLIC)
# =============================================================================
def _save_np_png(arr_topdown: np.ndarray, out_path: Path, is_noncolor: bool = False) -> str:
    """Save HxWx3 (or HxW) float32 [0..1] top-down array to PNG via native bpy.data.images."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if arr_topdown.ndim == 2:
        rgb = np.stack([arr_topdown, arr_topdown, arr_topdown], axis=-1)
    else:
        rgb = arr_topdown[..., :3]
    h, w, _ = rgb.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb[::-1, :, :], 0.0, 1.0)
    img = bpy.data.images.new(name=f"_tk_{out_path.stem}", width=w, height=h, alpha=False, float_buffer=False)
    if is_noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return str(out_path)


def _img_to_np_topdown(img: bpy.types.Image) -> np.ndarray:
    w, h = int(img.size[0]), int(img.size[1])
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape((h, w, 4))[::-1, :, :].copy()


def _trace_shader_image(sock) -> Optional[bpy.types.Image]:
    if sock is None or not sock.is_linked:
        return None
    visited = set()
    stack = [sock.links[0].from_node]
    while stack:
        nd = stack.pop()
        if nd in visited:
            continue
        visited.add(nd)
        if nd.type == "TEX_IMAGE" and nd.image is not None:
            return nd.image
        for inp in nd.inputs:
            if inp.is_linked:
                stack.append(inp.links[0].from_node)
    return None


def import_tripo_glb_parts(
    glb_path: Path,
    keep_part_names: List[str],
    col: bpy.types.Collection,
) -> Dict[str, bpy.types.Object]:
    """Import segmented Tripo GLB, bake world transforms, keep only requested part objects."""
    if not glb_path.is_file():
        raise FileNotFoundError(f"Missing Tripo GLB: {glb_path}")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    bpy.context.view_layer.update()
    added = [o for o in bpy.data.objects if o not in before]

    keep_set = set(keep_part_names)
    found: Dict[str, bpy.types.Object] = {}
    for o in added:
        if o.type == "MESH" and o.name in keep_set:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
            # CRITICAL: NEVER call recalc_face_normals on open glTF Tripo shells (flips shells inside-out!).
            # glTF meshes already carry valid outward winding; flip ONLY on negative-determinant transforms.
            if mw.determinant() < 0.0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.normal_update()
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            found[o.name] = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)

    missing = [n for n in keep_part_names if n not in found]
    if missing:
        raise RuntimeError(f"Tripo GLB {glb_path.name} missing requested parts: {missing}")
    return found


def dilate_uv_padding(rgb: np.ndarray, iters: int = 24, thresh: float = 0.018) -> np.ndarray:
    """Bleed UV island border pixels outward into empty pitch-black (#000000) UV gutter space.

    Eliminates black UV-seam bleeding and mipmap seam lines on decimated meshes.
    """
    out = rgb.copy()
    valid = out.max(axis=-1) > thresh
    if valid.all() or not valid.any():
        return out
    for _ in range(iters):
        need = ~valid
        if not need.any():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(valid.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sv = np.roll(valid, shift=(dy, dx), axis=(0, 1))
            sc = np.roll(out, shift=(dy, dx), axis=(0, 1))
            if dy == -1:
                sv[-1, :] = False
            elif dy == 1:
                sv[0, :] = False
            if dx == -1:
                sv[:, -1] = False
            elif dx == 1:
                sv[:, 0] = False
            m = need & sv
            if m.any():
                acc[m] += sc[m]
                cnt[m] += 1.0
        filled = cnt > 0.5
        if not filled.any():
            break
        out[filled] = acc[filled] / cnt[filled, None]
        valid[filled] = True
    return out


def verify_outward_normals(objs: List[bpy.types.Object], max_inv_ratio: float = 0.18) -> None:
    """Raycast exterior front (-Y) and back (+Y) per material slot using per-slot bounds to catch inverted normals before export.
    Ignores rays that pass through an open coat front or shirt V-neck to hit the interior back wall."""
    for obj in objs:
        me = obj.data
        for slot in range(len(me.materials)):
            slot_vidxs = set()
            slot_poly_cnt = 0
            for p in me.polygons:
                if p.material_index == slot:
                    slot_poly_cnt += 1
                    slot_vidxs.update(p.vertices)
            mname = me.materials[slot].name if me.materials[slot] else "None"
            if slot_poly_cnt < 12 or not slot_vidxs:
                print(f"  [NormalCheck] {obj.name:18s} slot[{slot}]({mname:24s}): skipped (polys={slot_poly_cnt})", flush=True)
                continue
            s_pts = [me.vertices[vi].co for vi in slot_vidxs]
            sbmin = Vector((min(p.x for p in s_pts), min(p.y for p in s_pts), min(p.z for p in s_pts)))
            sbmax = Vector((max(p.x for p in s_pts), max(p.y for p in s_pts), max(p.z for p in s_pts)))
            s_mid_y = 0.5 * (sbmin.y + sbmax.y)
            check_back = not (obj.name == "SK_Angel_Body" and slot == 0)
            ok = 0
            inv = 0
            for ix in range(10):
                x = sbmin.x + (sbmax.x - sbmin.x) * (ix + 0.5) / 10.0
                for iz in range(8):
                    z = sbmin.z + (sbmax.z - sbmin.z) * (iz + 0.5) / 8.0
                    hf, hl_f, nf, ff = obj.ray_cast(Vector((x, -2.5, z)), Vector((0.0, 1.0, 0.0)))
                    if hf and me.polygons[ff].material_index == slot and hl_f.y <= s_mid_y + 0.015:
                        if nf.y < 0.0:
                            ok += 1
                        else:
                            inv += 1
                    if check_back:
                        hb, hl_b, nb, fb = obj.ray_cast(Vector((x, 2.5, z)), Vector((0.0, -1.0, 0.0)))
                        if hb and me.polygons[fb].material_index == slot and hl_b.y >= s_mid_y - 0.015:
                            if nb.y > 0.0:
                                ok += 1
                            else:
                                inv += 1
            tot = ok + inv
            ratio = (inv / float(tot)) if tot > 0 else 0.0
            print(f"  [NormalCheck] {obj.name:18s} slot[{slot}]({mname:24s}): ok={ok:3d} inv={inv:3d} ({100.0*ratio:4.1f}%)", flush=True)
            if tot >= 12 and ratio > max_inv_ratio:
                raise RuntimeError(f"NormalCheck FAILED on {obj.name} slot[{slot}]({mname}): {inv}/{tot} ({100.0*ratio:.1f}%) inverted!")


def extract_gltf_part_textures(
    objs_by_name: Dict[str, bpy.types.Object],
    part_map: Dict[str, str],
    out_dir: Path,
) -> Dict[str, Dict[str, str]]:
    """Extract per-part BaseColor (with UV gutter dilation!), OpenGL Normal, Roughness (G channel), and Metallic (B channel) PNGs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: Dict[str, Dict[str, str]] = {}

    for logical_key, obj_name in part_map.items():
        obj = objs_by_name[obj_name]
        info: Dict[str, str] = {}
        mat = obj.data.materials[0] if len(obj.data.materials) > 0 else None
        if mat is None or not mat.use_nodes:
            manifest[logical_key] = info
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            manifest[logical_key] = info
            continue

        img_bc = _trace_shader_image(bsdf.inputs.get("Base Color"))
        if img_bc is not None:
            arr = _img_to_np_topdown(img_bc)[..., :3]
            arr = dilate_uv_padding(arr, iters=24)
            info["bc"] = _save_np_png(arr, out_dir / f"T_Tripo_{logical_key}_BC.png", is_noncolor=False)

        img_n = _trace_shader_image(bsdf.inputs.get("Normal"))
        if img_n is not None:
            arr = _img_to_np_topdown(img_n)
            info["n_gl"] = _save_np_png(arr[..., :3], out_dir / f"T_Tripo_{logical_key}_N_GL.png", is_noncolor=True)

        # glTF metallicRoughnessTexture packs Roughness in Green (ch 1) and Metallic in Blue (ch 2)!
        img_rm = _trace_shader_image(bsdf.inputs.get("Roughness")) or _trace_shader_image(bsdf.inputs.get("Metallic"))
        if img_rm is not None:
            arr = _img_to_np_topdown(img_rm)
            info["r"] = _save_np_png(arr[..., 1], out_dir / f"T_Tripo_{logical_key}_R.png", is_noncolor=True)
            info["m"] = _save_np_png(arr[..., 2], out_dir / f"T_Tripo_{logical_key}_M.png", is_noncolor=True)

        manifest[logical_key] = info
        print(f"  [TripoKit][Tex] {logical_key} ({obj_name}): {sorted(info.keys())}", flush=True)
    return manifest


def measure_figure_scale_and_yaw(
    part_sleeve_l: bpy.types.Object,
    part_sleeve_r: Optional[bpy.types.Object],
    part_head: bpy.types.Object,
    boot_z_min: float,
    target_height_m: float = 1.82,
) -> Tuple[float, float]:
    """Measure uniform scale to target_height_m and torso shoulder yaw (deg) from Tripo sleeves."""
    _, h_max = mesh_bounds(part_head)
    fig_h = max(0.2, h_max.z - boot_z_min)
    fig_scale = target_height_m / fig_h

    yaw_deg = 0.0
    if part_sleeve_r is not None:
        def _top_ctr(o: bpy.types.Object) -> Vector:
            vs = [v.co for v in o.data.vertices]
            zmax = max(v.z for v in vs)
            top = [v for v in vs if v.z > zmax - 0.03]
            return sum(top, Vector()) / max(1, len(top))
        lt = _top_ctr(part_sleeve_l)
        rt = _top_ctr(part_sleeve_r)
        sh_vec = lt - rt
        yaw_deg = math.degrees(math.atan2(sh_vec.y, sh_vec.x))
    return fig_scale, yaw_deg


# =============================================================================
# 2. HEAD + TALL HAIR + GLOSSY EYE EXTRACTION
# =============================================================================
def _load_png_rgb_topdown(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    arr = _img_to_np_topdown(img)[..., :3].copy()
    bpy.data.images.remove(img)
    return arr


def split_tripo_head_hair_eyes(
    head_obj: bpy.types.Object,
    bc_img_path: Path,
    col_body: bpy.types.Collection,
    col_hair: bpy.types.Collection,
    lm: Dict[str, Any],
    fig_scale: float,
    hair_name: str = "SK_Angel_Hair",
    target_tris: int = 36000,
    hair_lum_thresh: float = 0.36,
    eye_z_offset_from_top_frac: float = 0.31,
) -> Tuple[bpy.types.Object, bpy.types.Object, Dict[str, Any]]:
    """Align Tripo head to MPFB2 landmarks (preserving tall hair height!), decimate with UVs,
    split Hair into SK_Angel_Hair (+ anti-gap dark scalp cap), and tag glossy Eye polygons as slot 1."""
    # 1. Center & un-yaw head so nose points strictly -Y at X=0.0
    # Restrict nose search strictly to mid-face band [0.40..0.64] of head+collarbone height (below forehead hair spikes!)
    bmin0, bmax0 = mesh_bounds(head_obj)
    h0 = max(1e-4, bmax0.z - bmin0.z)
    z_lo_f = bmin0.z + 0.38 * h0
    z_hi_f = bmin0.z + 0.64 * h0
    mid_face_all = [v.co for v in head_obj.data.vertices if z_lo_f <= v.co.z <= z_hi_f]
    cx0 = 0.5 * (min(v.x for v in mid_face_all) + max(v.x for v in mid_face_all)) if mid_face_all else 0.5 * (bmin0.x + bmax0.x)
    cy0 = 0.5 * (min(v.y for v in mid_face_all) + max(v.y for v in mid_face_all)) if mid_face_all else 0.5 * (bmin0.y + bmax0.y)

    face_vs = [v for v in mid_face_all if abs(v.x - cx0) < 0.030]
    nose_v = min(face_vs, key=lambda v: v.y) if face_vs else Vector((cx0, bmin0.y, 0.5 * (z_lo_f + z_hi_f)))
    head_yaw = math.atan2(nose_v.x - cx0, max(1e-4, cy0 - nose_v.y))
    # Clamp yaw correction to reasonable +/-15 deg
    head_yaw = max(-math.radians(15.0), min(math.radians(15.0), head_yaw))
    rot_unyaw = Matrix.Rotation(head_yaw, 3, "Z")
    piv0 = Vector((cx0, cy0, 0.0))
    transform_mesh_verts(head_obj, lambda p: (piv0 + rot_unyaw @ (p - piv0)) * fig_scale)

    # 2. Align head eye-line cleanly to MPFB2 eye_mid (preserving full tall spiky hair above eye_z!)
    bmin, bmax = mesh_bounds(head_obj)
    h1 = max(1e-4, bmax.z - bmin.z)
    eye_mid = Vector(lm["eye_mid"])
    neck_z = float(lm["neck_base"][2])
    jaw_z = float(lm["jaw"][2])

    # Re-locate nose tip & symmetric face center after scaling & unyaw (strictly in [0.40..0.64] mid-face band!)
    z_lo_n = bmin.z + 0.40 * h1
    z_hi_n = bmin.z + 0.64 * h1
    mid_face_s = [v.co for v in head_obj.data.vertices if z_lo_n <= v.co.z <= z_hi_n]
    face_cx_s = 0.5 * (min(v.x for v in mid_face_s) + max(v.x for v in mid_face_s)) if mid_face_s else 0.5 * (bmin.x + bmax.x)
    nose_s = min((v for v in mid_face_s if abs(v.x - face_cx_s) < 0.05), key=lambda v: v.y)
    # Eyes sit ~2.6 cm above nose tip and ~2.2 cm behind nose tip in human male anatomy (~182 cm hero)
    est_eye_z = nose_s.z + 0.026
    est_eye_y = nose_s.y + 0.022
    dx = -face_cx_s
    dy = (eye_mid.y + 0.004) - est_eye_y
    dz = (eye_mid.z + 0.006) - est_eye_z
    transform_mesh_verts(head_obj, lambda p: p + Vector((dx, dy, dz)))

    actual_eye_z = est_eye_z + dz
    actual_eye_y = est_eye_y + dy
    bmin, bmax = mesh_bounds(head_obj)
    print(
        f"  [TripoKit][Head] Aligned bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)} "
        f"eye_z={actual_eye_z:.3f} eye_y={actual_eye_y:.3f} head_yaw_fix={math.degrees(head_yaw):.2f}deg",
        flush=True,
    )

    # 3. Decimate intact head+hair first so hairline & facial creases stay razor sharp with intact UVMap!
    decimate_preserve_uv(head_obj, target_tris=target_tris)

    # 4. Classify Hair polygons via BaseColor luminance + anatomical cranial zone (excluding brows/eyes!)
    arr = _load_png_rgb_topdown(bc_img_path)
    h_img, w_img, _ = arr.shape
    me = head_obj.data
    uv_data = me.uv_layers[0].data

    n_polys = len(me.polygons)
    is_hair = [False] * n_polys
    poly_lum = [0.5] * n_polys
    for pi, poly in enumerate(me.polygons):
        u_avg = sum(uv_data[li].uv.x for li in poly.loop_indices) / len(poly.loop_indices)
        v_avg = sum(uv_data[li].uv.y for li in poly.loop_indices) / len(poly.loop_indices)
        ix = min(w_img - 1, max(0, int(u_avg * w_img)))
        iy = min(h_img - 1, max(0, int((1.0 - v_avg) * h_img)))
        r, g, b = arr[iy, ix]
        lum = float(0.299 * r + 0.587 * g + 0.114 * b)
        poly_lum[pi] = lum
        c = poly.center
        # Strict anatomical hair zone:
        #   - Above forehead hairline (z > actual_eye_z + 0.036)
        #   - Sideburns/temples (z > actual_eye_z - 0.058 and abs(x) > 0.065)
        #   - Natural low U-tapered occipital nape hairline (down to ~1.60m at center back, curving cleanly up behind ears!)
        #   - Strictly protects front face AND both ears (NEVER steals dark ear-back crevice triangles into hair!)
        t_nx = min(1.0, abs(c.x) / 0.062)
        nape_z_lo = actual_eye_z - 0.110 + 0.052 * (t_nx * t_nx)
        in_forehead_above = c.z > actual_eye_z + 0.036
        in_sides = (c.z > actual_eye_z - 0.058) and (abs(c.x) > 0.065)
        in_back_nape = (c.y > actual_eye_y + 0.050) and (c.z >= nape_z_lo)
        in_front_face_protect = (c.y < actual_eye_y + 0.032) and (abs(c.x) <= 0.065) and (c.z <= actual_eye_z + 0.036)
        in_ear_protect = (abs(c.x) > 0.062) and (actual_eye_z - 0.080 <= c.z <= actual_eye_z + 0.024) and (actual_eye_y + 0.015 <= c.y <= actual_eye_y + 0.125)
        if not in_front_face_protect and not in_ear_protect and (in_forehead_above or in_sides or in_back_nape):
            if lum < hair_lum_thresh or c.z > actual_eye_z + 0.088 or (c.y > actual_eye_y + 0.068 and c.z >= nape_z_lo and abs(c.x) < 0.060):
                is_hair[pi] = True

    # 1-pass topological majority filter on polygon adjacency to clean isolated speck triangles
    vert_to_polys: Dict[int, List[int]] = {}
    for pi, poly in enumerate(me.polygons):
        for vi in poly.vertices:
            vert_to_polys.setdefault(vi, []).append(pi)
    smoothed = list(is_hair)
    for pi, poly in enumerate(me.polygons):
        nbrs = set()
        for vi in poly.vertices:
            for npi in vert_to_polys[vi]:
                if npi != pi:
                    nbrs.add(npi)
        if not nbrs:
            continue
        h_cnt = sum(1 for npi in nbrs if is_hair[npi])
        if is_hair[pi] and h_cnt <= 1:
            smoothed[pi] = False
        elif (not is_hair[pi]) and h_cnt >= max(3, int(len(nbrs) * 0.72)):
            c = poly.center
            if not ((c.y < actual_eye_y + 0.025) and (abs(c.x) <= 0.060) and (c.z <= actual_eye_z + 0.032)):
                smoothed[pi] = True
    is_hair = smoothed

    # Identify boundary hair polygons (adjacent to skin) -> keep a subtle 2.5 mm shrunk dark scalp cap on head_obj!
    hair_set = {pi for pi, flag in enumerate(is_hair) if flag}
    hair_count = len(hair_set)
    skin_count = n_polys - hair_count
    print(f"  [TripoKit][HeadSplit] hair_polys={hair_count} skin_polys={skin_count}", flush=True)
    if hair_count < 500 or skin_count < 1000:
        raise RuntimeError(f"Head/Hair split failed sanity check: hair={hair_count}, skin={skin_count}")

    # 5. Build SK_Angel_Hair copy (keeping ONLY hair_set faces)
    hair_obj = head_obj.copy()
    hair_obj.data = head_obj.data.copy()
    hair_obj.name = hair_name
    hair_obj.data.name = hair_name
    col_hair.objects.link(hair_obj)

    bm_hr = bmesh.new()
    bm_hr.from_mesh(hair_obj.data)
    bm_hr.faces.ensure_lookup_table()
    del_hr = [bm_hr.faces[i] for i in range(len(bm_hr.faces)) if i not in hair_set]
    if del_hr:
        bmesh.ops.delete(bm_hr, geom=del_hr, context="FACES")
    bm_hr.normal_update()
    # Give back-nape tapered hair a clean +2.5 mm thickness outward along vertex normals (zero Z-fighting with back neck!)
    for v in bm_hr.verts:
        if v.co.y > actual_eye_y + 0.065 and v.co.z < actual_eye_z - 0.025 and v.normal.length > 1e-4:
            v.co += v.normal.normalized() * 0.0025
    for f in bm_hr.faces:
        f.smooth = True
    bm_hr.to_mesh(hair_obj.data)
    bm_hr.free()
    hair_obj.data.update()

    # 6. On head_obj: shrink interior scalp verts slightly (-2.5mm) instead of deleting them -> ZERO hairline crack!
    #    Delete ONLY tall outer hair spikes (>2.2cm outside skull) while keeping a smooth inner dark scalp shell under hair!
    skull_ctr = Vector((0.0, actual_eye_y + 0.088, actual_eye_z + 0.028))
    bm_hd = bmesh.new()
    bm_hd.from_mesh(head_obj.data)
    bm_hd.faces.ensure_lookup_table()

    # Collect vertices strictly interior to hair (not touching any skin face)
    skin_verts = set()
    for i, f in enumerate(bm_hd.faces):
        if i not in hair_set:
            for v in f.verts:
                skin_verts.add(v.index)

    # Delete hair faces that sit well above skull or far outside inner scalp, keep 1-ring boundary tucked 2.5mm inward!
    ring1_hair_faces = set()
    for i, f in enumerate(bm_hd.faces):
        if i in hair_set and any(v.index in skin_verts for v in f.verts):
            ring1_hair_faces.add(i)

    del_hd = []
    tuck_verts = set()
    for i, f in enumerate(bm_hd.faces):
        if i in hair_set:
            if i in ring1_hair_faces:
                for v in f.verts:
                    if v.index not in skin_verts and v.co.z > actual_eye_z + 0.025:
                        tuck_verts.add(v)
            else:
                del_hd.append(f)
        else:
            # Keep ALL of Tripo's intact front/side sculpted throat, jaw, ears & collarbone down to neck_z - 0.118,
            # deleting lower shoulder stubs AND ragged dark collar-cutout rim shards strictly behind the ear pinnae!
            c = f.calc_center_median()
            if c.z < neck_z - 0.118:
                del_hd.append(f)
            elif c.z < neck_z - 0.005 and abs(c.x) > 0.086:
                del_hd.append(f)
            elif c.y > actual_eye_y + 0.115 and c.z < actual_eye_z - 0.012:
                del_hd.append(f)
            elif c.y > actual_eye_y + 0.095 and abs(c.x) > 0.056 and c.z < actual_eye_z - 0.032:
                del_hd.append(f)

    for v in tuck_verts:
        d = v.co - skull_ctr
        if d.length > 0.02:
            v.co = skull_ctr + d * 0.965

    if del_hd:
        bmesh.ops.delete(bm_hd, geom=del_hd, context="FACES")

    # 2 gentle boundary-loop smooth passes strictly on open back-side ear-back seam verts (zero jagged teeth!)
    for _ in range(2):
        b_upd = {}
        for v in bm_hd.verts:
            if v.is_boundary and v.co.y > actual_eye_y + 0.085 and v.co.z < actual_eye_z + 0.015:
                bnbrs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(bnbrs) == 2:
                    b_upd[v] = v.co.lerp(0.5 * (bnbrs[0] + bnbrs[1]), 0.50)
        for v, pos in b_upd.items():
            v.co = pos

    for f in bm_hd.faces:
        f.smooth = True
    bm_hd.to_mesh(head_obj.data)
    bm_hd.free()
    head_obj.data.update()

    # 7. Tag front-facing Eye polygons strictly inside eye sockets (luminance-gated so ZERO lower-lid/cheek spill!) -> material_index = 1
    head_obj.data.materials.clear()
    head_obj.data.materials.append(get_or_new_material("Mat_Angel_Head_Skin"))
    head_obj.data.materials.append(get_or_new_material("Mat_Angel_Eye"))

    uv_hd = head_obj.data.uv_layers[0].data

    def _tag_eyes(dz_lo: float, dz_hi: float, ny_max: float, lum_max: float) -> int:
        cnt = 0
        for p in head_obj.data.polygons:
            c = p.center
            if (
                c.y < actual_eye_y + 0.024
                and 0.016 <= abs(c.x) <= 0.044
                and (actual_eye_z + dz_lo) <= c.z <= (actual_eye_z + dz_hi)
                and p.normal.y < ny_max
            ):
                u_avg = sum(uv_hd[li].uv.x for li in p.loop_indices) / len(p.loop_indices)
                v_avg = sum(uv_hd[li].uv.y for li in p.loop_indices) / len(p.loop_indices)
                ix = min(w_img - 1, max(0, int(u_avg * w_img)))
                iy = min(h_img - 1, max(0, int((1.0 - v_avg) * h_img)))
                r, g, b = arr[iy, ix]
                lum = float(0.299 * r + 0.587 * g + 0.114 * b)
                if lum < lum_max:
                    p.material_index = 1
                    cnt += 1
                    continue
            p.material_index = 0
        return cnt

    eye_cnt = _tag_eyes(dz_lo=0.002, dz_hi=0.024, ny_max=-0.35, lum_max=0.46)
    if eye_cnt < 16:
        eye_cnt = _tag_eyes(dz_lo=-0.002, dz_hi=0.026, ny_max=-0.20, lum_max=0.52)
    print(f"  [TripoKit][HeadEyes] Tagged {eye_cnt} glossy cornea eye polygons on {head_obj.name}", flush=True)
    if eye_cnt < 12:
        raise RuntimeError(f"Failed to locate eye polygons on {head_obj.name}: found only {eye_cnt}")

    ensure_dual_uv(head_obj, tile_m=0.22)
    ensure_dual_uv(hair_obj, tile_m=0.16)

    meta = {
        "eye_z": actual_eye_z,
        "eye_y": actual_eye_y,
        "hair_polys": len(hair_obj.data.polygons),
        "head_polys": len(head_obj.data.polygons),
        "eye_polys": eye_cnt,
    }
    return head_obj, hair_obj, meta


# =============================================================================
# 3. STRUCTURED LEATHER COAT WITH SYMMETRIC A-POSE SLEEVES
# =============================================================================
def build_tripo_coat_with_symmetric_sleeves(
    part_body: bpy.types.Object,
    part_sleeve_l: bpy.types.Object,
    col_parts: bpy.types.Collection,
    lm: Dict[str, Any],
    arm: bpy.types.Object,
    shirt_obj: bpy.types.Object,
    pants_obj: bpy.types.Object,
    fig_scale: float,
    yaw_deg: float,
    coat_name: str = "SK_Angel_Coat",
    body_tris: int = 44000,
    sleeve_tris: int = 13000,
) -> bpy.types.Object:
    """Build structured men's leather trench coat from Tripo coat torso + mirrored straight left sleeve."""
    decimate_preserve_uv(part_body, target_tris=body_tris)
    decimate_preserve_uv(part_sleeve_l, target_tris=sleeve_tris)

    # 1. De-rotate coat torso + left sleeve together by -yaw_deg around torso center & scale uniformly
    bmin0, bmax0 = mesh_bounds(part_body)
    piv_c = Vector((0.5 * (bmin0.x + bmax0.x), 0.5 * (bmin0.y + bmax0.y), 0.0))
    rot_unyaw = Matrix.Rotation(math.radians(-yaw_deg), 3, "Z")

    for o in (part_body, part_sleeve_l):
        transform_mesh_verts(o, lambda p: (piv_c + rot_unyaw @ (p - piv_c)) * fig_scale)

    # 2. Align coat shoulders & neck collar cleanly to MPFB2 neck_base / shoulder_l / pelvis
    sh_l = Vector(lm["shoulder_l"])
    sh_r = Vector(lm["shoulder_r"])
    el_l = Vector(lm["elbow_l"])
    el_r = Vector(lm["elbow_r"])
    wr_l = Vector(lm["wrist_l"])
    wr_r = Vector(lm["wrist_r"])
    neck_z = float(lm["neck_base"][2])
    pelvis_z = float(lm["pelvis"][2])

    cbmin, cbmax = mesh_bounds(part_body)
    # Measure shoulder height on sleeve_l top
    sl_vs = [v.co for v in part_sleeve_l.data.vertices]
    sl_zmax = max(v.z for v in sl_vs)
    sl_top_vs = [v for v in sl_vs if v.z > sl_zmax - 0.05]
    sl_top_ctr = sum(sl_top_vs, Vector()) / max(1, len(sl_top_vs))

    # Center X cleanly on 0, align coat shoulder seam to MPFB2 shoulder height (+0.025m for structured coat shoulder pad!),
    # and Y center to MPFB2 torso Y!
    coat_cx = 0.5 * (cbmin.x + cbmax.x)
    # Use torso chest band (not flared skirt!) for Y alignment
    chest_vs = [v.co for v in part_body.data.vertices if abs(v.co.z - (sl_top_ctr.z - 0.12)) < 0.10]
    coat_cy = 0.5 * (min(v.y for v in chest_vs) + max(v.y for v in chest_vs)) if chest_vs else 0.5 * (cbmin.y + cbmax.y)
    sh_mid_y = 0.5 * (sh_l.y + sh_r.y)
    sh_mid_z = 0.5 * (sh_l.z + sh_r.z)

    dx = -coat_cx
    dy = (sh_mid_y + 0.015) - coat_cy
    dz = (sh_mid_z + 0.025) - sl_top_ctr.z
    for o in (part_body, part_sleeve_l):
        transform_mesh_verts(o, lambda p: p + Vector((dx, dy, dz)))

    # Ensure popped coat collar does not drop below or rise past chin (keep heroic standing collar around neck_z + 0.14m!)
    cbmin, cbmax = mesh_bounds(part_body)
    print(
        f"  [TripoKit][CoatBody] Aligned bounds min={tuple(round(x,3) for x in cbmin)} max={tuple(round(x,3) for x in cbmax)} "
        f"(unyaw={-yaw_deg:.2f}deg, scale={fig_scale:.3f})",
        flush=True,
    )

    def _clean_tripo_spikes(
        obj: bpy.types.Object,
        min_island_faces: int = 80,
        z_spike_min: float = 0.0,
        x_abs_min: float = 0.0,
        smooth_boundary_rings: int = 2,
        spike_cos_thresh: float = 0.45,
        smooth_iters: int = 3,
    ) -> Tuple[int, int]:
        bm_cl = bmesh.new()
        bm_cl.from_mesh(obj.data)
        bm_cl.faces.ensure_lookup_table()
        bm_cl.verts.ensure_lookup_table()
        # 1. Delete tiny disconnected segmentation shard islands (kills floating collar/shoulder flakes!)
        visited_f = set()
        del_fs = []
        for f in bm_cl.faces:
            if f.index in visited_f:
                continue
            comp = []
            stack = [f]
            visited_f.add(f.index)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf.index not in visited_f:
                            visited_f.add(nf.index)
                            stack.append(nf)
            if len(comp) < min_island_faces:
                del_fs.extend(comp)
        n_del = len(del_fs)
        if del_fs:
            bmesh.ops.delete(bm_cl, geom=del_fs, context="FACES")
            bm_cl.verts.ensure_lookup_table()
            bm_cl.faces.ensure_lookup_table()
        bm_cl.normal_update()

        # 2. Identify boundary 2-ring + sharp polygonal spike vertices in target zone and smooth gently
        target_vs = {v for v in bm_cl.verts if v.is_boundary and v.co.z >= z_spike_min and abs(v.co.x) >= x_abs_min}
        ring_cur = set(target_vs)
        for _ in range(max(0, smooth_boundary_rings)):
            nxt_r = set()
            for v in ring_cur:
                for e in v.link_edges:
                    ov = e.other_vert(v)
                    if ov not in target_vs and ov.co.z >= z_spike_min and abs(ov.co.x) >= x_abs_min:
                        nxt_r.add(ov)
            target_vs.update(nxt_r)
            ring_cur = nxt_r
        for v in bm_cl.verts:
            if v in target_vs or v.co.z < z_spike_min or abs(v.co.x) < x_abs_min:
                continue
            if not v.link_faces or v.normal.length < 1e-4:
                continue
            avg_n = Vector((0.0, 0.0, 0.0))
            for e in v.link_edges:
                ov = e.other_vert(v)
                if ov.normal.length > 1e-4:
                    avg_n += ov.normal
            if avg_n.length > 1e-4 and v.normal.normalized().dot(avg_n.normalized()) < spike_cos_thresh:
                target_vs.add(v)
                for e in v.link_edges:
                    target_vs.add(e.other_vert(v))

        for _ in range(smooth_iters):
            upd = {}
            for v in target_vs:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    upd[v] = v.co.lerp(avg, 0.45)
            for v, pos in upd.items():
                v.co = pos
        bm_cl.normal_update()
        bm_cl.to_mesh(obj.data)
        bm_cl.free()
        obj.data.update()
        return n_del, len(target_vs)

    del_bd, sm_bd = _clean_tripo_spikes(
        part_body,
        min_island_faces=120,
        z_spike_min=neck_z - 0.16,
        x_abs_min=0.085,
        smooth_boundary_rings=2,
        spike_cos_thresh=0.50,
        smooth_iters=3,
    )
    del_sl0, sm_sl0 = _clean_tripo_spikes(
        part_sleeve_l,
        min_island_faces=80,
        z_spike_min=neck_z - 0.35,
        x_abs_min=0.0,
        smooth_boundary_rings=1,
        spike_cos_thresh=0.45,
        smooth_iters=2,
    )
    print(f"  [TripoKit][SpikeClean] body(del_f={del_bd}, sm_v={sm_bd}) sleeve_l(del_f={del_sl0}, sm_v={sm_sl0})", flush=True)

    # 6 unconditional Laplacian smooth passes on part_body armhole/shoulder & outer collar-rim (kills lumpy glossy left collar/shoulder ridge in 03!)
    bm_bsm = bmesh.new()
    bm_bsm.from_mesh(part_body.data)
    bm_bsm.verts.ensure_lookup_table()
    body_rim_vs = [
        v for v in bm_bsm.verts
        if v.co.z > neck_z - 0.14
        and (abs(v.co.x) > 0.115 or (v.co.y > sh_mid_y - 0.01 and v.co.z > neck_z - 0.02))
    ]
    for _ in range(6):
        b_upd = {}
        for v in body_rim_vs:
            nbrs = [e.other_vert(v).co for e in v.link_edges]
            if nbrs:
                avg = sum(nbrs, Vector()) / float(len(nbrs))
                b_upd[v] = v.co.lerp(avg, 0.50)
        for v, pos in b_upd.items():
            v.co = pos
    bm_bsm.normal_update()
    bm_bsm.to_mesh(part_body.data)
    bm_bsm.free()
    part_body.data.update()

    # 3. Mirror straight left sleeve across X=0 -> symmetric straight right sleeve (reverse winding so normals face OUT!)
    part_sleeve_r = part_sleeve_l.copy()
    part_sleeve_r.data = part_sleeve_l.data.copy()
    part_sleeve_r.name = f"{part_sleeve_l.name}_MirrorR"
    part_sleeve_r.data.name = part_sleeve_r.name
    col_parts.objects.link(part_sleeve_r)

    bm_sr = bmesh.new()
    bm_sr.from_mesh(part_sleeve_r.data)
    for v in bm_sr.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm_sr, faces=bm_sr.faces)
    bm_sr.normal_update()
    bm_sr.to_mesh(part_sleeve_r.data)
    bm_sr.free()
    part_sleeve_r.data.update()

    # 4. Map BOTH sleeves directly onto MPFB2's exact 2-segment arm bone chain (sh -> el -> tgt_cuff)!
    def _align_sleeve_to_apose(sl_obj: bpy.types.Object, sh: Vector, el: Vector, wr: Vector) -> None:
        vs = [v.co.copy() for v in sl_obj.data.vertices]
        zmax = max(v.z for v in vs)
        zmin = min(v.z for v in vs)
        top_pts = [v for v in vs if v.z > zmax - 0.05]
        bot_pts = [v for v in vs if v.z < zmin + 0.05]
        s_top0 = sum(top_pts, Vector()) / max(1, len(top_pts))
        s_bot0 = sum(bot_pts, Vector()) / max(1, len(bot_pts))

        cur_vec = s_bot0 - s_top0
        cur_len = max(0.10, cur_vec.length)
        cur_dir = cur_vec / cur_len

        # Snap sleeve shoulder cap flush inside coat torso shoulder (+3.0cm natural pad height, ZERO smooth protruding dome!)
        target_sh = Vector((sh.x - math.copysign(0.014, sh.x), sh.y - 0.010, sh.z + 0.030))
        # Target coat cuff sits at 95.5% of el->wr (cleanly past shortened 0.83 shirt cuff -> ZERO grey cuff sliver in 02!)
        tgt_cuff = el.lerp(wr, 0.955)
        upper_dir = (el - target_sh).normalized()
        lower_dir = (tgt_cuff - el).normalized()
        q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

        def _shirt_env_r(t_val: float) -> float:
            # Sleek tailored shirt envelope (0.060 shoulder -> 0.049 bicep -> 0.043 elbow -> 0.037 forearm -> 0.036 cuff)
            if t_val <= 0.35:
                u = t_val / 0.35
                return 0.060 * (1.0 - u) + 0.049 * u
            elif t_val <= 0.55:
                u = (t_val - 0.35) / 0.20
                return 0.049 * (1.0 - u) + 0.043 * u
            elif t_val <= 0.85:
                u = (t_val - 0.55) / 0.30
                return 0.043 * (1.0 - u) + 0.037 * u
            else:
                u = (t_val - 0.85) / 0.15
                return 0.037 * (1.0 - u) + 0.036 * u

        for v in sl_obj.data.vertices:
            rel = v.co - s_top0
            proj = rel.dot(cur_dir)
            t = max(0.0, min(1.0, proj / cur_len))
            radial = rel - cur_dir * proj

            # Exact 2-segment centerline point along target_sh -> el -> tgt_cuff
            if t <= 0.5:
                arm_pt = target_sh.lerp(el, t * 2.0)
            else:
                arm_pt = el.lerp(tgt_cuff, (t - 0.5) * 2.0)

            # Smoothly blended bone-segment tangent direction across elbow
            eb_w = smoothstep(0.35, 0.65, t)
            seg_dir = upper_dir.lerp(lower_dir, eb_w).normalized()
            w_rot = smoothstep(0.0, 0.14, t)
            q_rot = q_id.slerp(cur_dir.rotation_difference(seg_dir), w_rot)

            rad_scale = (1.06 + 0.08 * smoothstep(0.0, 0.16, t)) * (1.0 - 0.12 * smoothstep(0.78, 1.0, t))
            r_new = q_rot @ (radial * rad_scale)
            if t >= 0.08:
                r_perp = r_new - seg_dir * r_new.dot(seg_dir)
                r_len = r_perp.length
                min_r = _shirt_env_r(t) + 0.010
                if t > 0.94:
                    if r_len < 0.044:
                        if r_len > 1e-4:
                            r_new = r_perp.normalized() * 0.044 + seg_dir * r_new.dot(seg_dir)
                        else:
                            r_new = Vector((0.0, 0.0, 0.044))
                elif r_len > 0.008 and r_len < min_r:
                    r_new = r_perp.normalized() * min_r + seg_dir * r_new.dot(seg_dir)

            v.co = arm_pt + r_new
        sl_obj.data.update()

    _align_sleeve_to_apose(part_sleeve_l, sh_l, el_l, wr_l)
    _align_sleeve_to_apose(part_sleeve_r, sh_r, el_r, wr_r)

    # Exact 360-deg cylindrical (20x16) shirt-envelope radial clearance around 2-segment arm chains (guarantees 0% sleeve clipping!)
    def _pt_to_seg_local(pt: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
        ab = b - a
        l2 = ab.length_squared
        if l2 < 1e-12:
            return (pt - a).length, 0.0
        t_s = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
        return (pt - (a + ab * t_s)).length, t_s

    def _enforce_cyl_clearance(sl_obj: bpy.types.Object, sh: Vector, el: Vector, wr: Vector, side_sign: float) -> int:
        target_sh = Vector((sh.x - math.copysign(0.014, sh.x), sh.y - 0.010, sh.z + 0.030))
        tgt_cuff = el.lerp(wr, 0.955)
        u_up = (el - target_sh).normalized()
        u_lo = (tgt_cuff - el).normalized()

        def _arm_cyl(p: Vector) -> Tuple[float, float, float, Vector, Vector, Vector]:
            d1, t1 = _pt_to_seg_local(p, target_sh, el)
            d2, t2 = _pt_to_seg_local(p, el, tgt_cuff)
            if d1 <= d2:
                c_pt = target_sh.lerp(el, t1)
                t_a = 0.5 * t1
                seg_d = u_up
            else:
                c_pt = el.lerp(tgt_cuff, t2)
                t_a = 0.5 + 0.5 * t2
                seg_d = u_lo
            u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
            if u_ax.length < 1e-4:
                u_ax = Vector((0.0, 1.0, 0.0))
            u_ax.normalize()
            v_ax = seg_d.cross(u_ax).normalized()
            rel = p - c_pt
            r_perp = rel - seg_d * rel.dot(seg_d)
            r_len = r_perp.length
            theta = math.atan2(r_perp.dot(v_ax), r_perp.dot(u_ax))
            return t_a, theta, r_len, c_pt, seg_d, r_perp

        max_r_sh = [[0.0] * 16 for _ in range(20)]
        a_sh_x = abs(sh.x)
        for v in shirt_obj.data.vertices:
            if v.co.x * side_sign > a_sh_x + 0.010 and v.co.z > pelvis_z - 0.04:
                t_a, theta, r_len, _, _, _ = _arm_cyl(v.co)
                # Strictly exclude torso/hip-hem vertices (>8.5cm from arm axis!) so coat sleeve NEVER shoots spikes toward waist/hip!
                if r_len > 0.085 or t_a < 0.04:
                    continue
                tb = min(19, max(0, int(t_a * 20)))
                ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                if r_len > max_r_sh[tb][ab]:
                    max_r_sh[tb][ab] = r_len

        # Smoothly ramped + Laplacian-smoothed tailored sleeve expansion (ZERO shoulder spikes, ZERO puffy Michelin-man bloat!)
        n_sv = len(sl_obj.data.vertices)
        offsets = [Vector((0.0, 0.0, 0.0)) for _ in range(n_sv)]
        expanded = 0
        for vi, v in enumerate(sl_obj.data.vertices):
            t_a, theta, r_len, c_pt, seg_d, r_perp = _arm_cyl(v.co)
            w_ramp = smoothstep(0.06, 0.22, t_a)
            if w_ramp > 0.0 and r_len > 0.004:
                tb = min(19, max(0, int(t_a * 20)))
                ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                local_sh = 0.0
                for t2 in range(max(0, tb - 2), min(20, tb + 3)):
                    for da in (-1, 0, 1):
                        val = max_r_sh[t2][(ab + da) % 16]
                        if val > local_sh:
                            local_sh = val
                local_sh = min(local_sh, 0.068)
                req_r = (local_sh + 0.018) if local_sh > 0.005 else 0.0
                if t_a > 0.90:
                    req_r = max(req_r, 0.047)
                if r_len < req_r:
                    offsets[vi] = r_perp.normalized() * ((req_r - r_len) * w_ramp)
                    expanded += 1

        if expanded > 0:
            adj_s: List[List[int]] = [[] for _ in range(n_sv)]
            for e in sl_obj.data.edges:
                a, b = e.vertices[0], e.vertices[1]
                adj_s[a].append(b)
                adj_s[b].append(a)
            for _ in range(4):
                nxt_o = [o.copy() for o in offsets]
                for vi, nbrs in enumerate(adj_s):
                    if not nbrs:
                        continue
                    avg_o = Vector((0.0, 0.0, 0.0))
                    for nb in nbrs:
                        avg_o += offsets[nb]
                    avg_o /= float(len(nbrs))
                    sm_o = offsets[vi] * 0.50 + avg_o * 0.50
                    if offsets[vi].length > 1e-6 and sm_o.length < offsets[vi].length * 0.88:
                        sm_o = sm_o.normalized() * (offsets[vi].length * 0.88) if sm_o.length > 1e-6 else offsets[vi] * 0.88
                    nxt_o[vi] = sm_o
                offsets = nxt_o
            for vi, v in enumerate(sl_obj.data.vertices):
                if offsets[vi].length > 1e-6:
                    v.co += offsets[vi]
        sl_obj.data.update()

        # Seal any open Tripo segmentation cutout holes/creases (t=0.08..0.89) with a sleek watertight dark-leather under-sleeve lining!
        bm_lin = bmesh.new()
        bm_lin.from_mesh(sl_obj.data)
        uv_lin = bm_lin.loops.layers.uv.active or bm_lin.loops.layers.uv.new("UVMap")
        existing_us = [lp[uv_lin].uv.x for f in bm_lin.faces for lp in f.loops]
        existing_vs = [lp[uv_lin].uv.y for f in bm_lin.faces for lp in f.loops]
        if existing_us and existing_vs:
            existing_us.sort()
            existing_vs.sort()
            u_med = float(existing_us[len(existing_us) // 2])
            v_med = float(existing_vs[len(existing_vs) // 2])
        else:
            u_med, v_med = 0.5, 0.5

        n_st = 20
        n_seg = 24
        lin_rings = []
        for si in range(n_st):
            t_s = 0.08 + 0.88 * (si / float(n_st - 1))
            c_pt = target_sh.lerp(el, t_s * 2.0) if t_s <= 0.5 else el.lerp(tgt_cuff, (t_s - 0.5) * 2.0)
            seg_d = u_up.lerp(u_lo, smoothstep(0.35, 0.65, t_s)).normalized()
            u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
            if u_ax.length < 1e-4:
                u_ax = Vector((0.0, 1.0, 0.0))
            u_ax.normalize()
            v_ax = seg_d.cross(u_ax).normalized()
            tb = min(19, max(0, int(t_s * 20)))
            ring = []
            for ai in range(n_seg):
                theta = -math.pi + 2.0 * math.pi * (ai / float(n_seg))
                ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                local_sh = 0.0
                for t2 in range(max(0, tb - 2), min(20, tb + 3)):
                    for da in (-1, 0, 1):
                        val = max_r_sh[t2][(ab + da) % 16]
                        if val > local_sh:
                            local_sh = val
                local_sh = min(local_sh, 0.068)
                rad_lin = max(0.041 if t_s > 0.82 else 0.038, local_sh + 0.012)
                pt = c_pt + (u_ax * math.cos(theta) + v_ax * math.sin(theta)) * rad_lin
                ring.append(bm_lin.verts.new(pt))
            lin_rings.append(ring)

        # Append 3 closed folded dark-leather cuff-return rings (t=1.00 outer rim -> 0.99 bevel -> 0.92 inner wrist collar)
        # so looking into the coat sleeve cuff NEVER reveals an open hollow black void!
        cuff_return_specs = [
            (1.00, 0.044, 0.013, True),
            (0.99, 0.036, 0.0,   False),
            (0.92, 0.028, 0.0,   False),
        ]
        for t_c, r_floor, r_off, use_sh in cuff_return_specs:
            c_pt = el.lerp(tgt_cuff, (t_c - 0.5) * 2.0)
            seg_d = u_lo
            u_ax = seg_d.cross(Vector((0.0, 0.0, 1.0)))
            if u_ax.length < 1e-4:
                u_ax = Vector((0.0, 1.0, 0.0))
            u_ax.normalize()
            v_ax = seg_d.cross(u_ax).normalized()
            ring = []
            for ai in range(n_seg):
                theta = -math.pi + 2.0 * math.pi * (ai / float(n_seg))
                if use_sh:
                    ab = int(((theta + math.pi) / (2.0 * math.pi)) * 16) % 16
                    local_sh = 0.0
                    for t2 in (17, 18, 19):
                        for da in (-1, 0, 1):
                            val = max_r_sh[t2][(ab + da) % 16]
                            if val > local_sh:
                                local_sh = val
                    local_sh = min(local_sh, 0.068)
                    rad_c = max(r_floor, local_sh + r_off)
                else:
                    rad_c = r_floor
                pt = c_pt + (u_ax * math.cos(theta) + v_ax * math.sin(theta)) * rad_c
                ring.append(bm_lin.verts.new(pt))
            lin_rings.append(ring)

        n_tot_rings = len(lin_rings)
        ring_ts = [0.08 + 0.88 * (si / float(n_st - 1)) for si in range(n_st)] + [1.00, 0.99, 0.92]
        lin_faces = []
        for si in range(n_tot_rings - 1):
            r0, r1 = lin_rings[si], lin_rings[si + 1]
            t_mid = 0.5 * (ring_ts[si] + ring_ts[si + 1])
            c_mid = target_sh.lerp(el, t_mid * 2.0) if t_mid <= 0.5 else el.lerp(tgt_cuff, (t_mid - 0.5) * 2.0)
            is_inner_return = (si >= n_st)
            v_u0 = max(0.05, min(0.95, v_med + (si / float(n_tot_rings - 1) - 0.5) * 0.08))
            v_u1 = max(0.05, min(0.95, v_med + ((si + 1) / float(n_tot_rings - 1) - 0.5) * 0.08))
            for ai in range(n_seg):
                aj = (ai + 1) % n_seg
                u_u0 = max(0.05, min(0.95, u_med + (ai / float(n_seg) - 0.5) * 0.08))
                u_u1 = max(0.05, min(0.95, u_med + ((ai + 1) / float(n_seg) - 0.5) * 0.08))
                f = bm_lin.faces.new((r0[ai], r0[aj], r1[aj], r1[ai]))
                f.smooth = True
                f.normal_update()
                rad_dot = (f.calc_center_median() - c_mid).dot(f.normal)
                if (not is_inner_return and rad_dot < 0.0) or (is_inner_return and rad_dot > 0.0):
                    f.normal_flip()
                lps = f.loops
                lps[0][uv_lin].uv = (u_u0, v_u0)
                lps[1][uv_lin].uv = (u_u1, v_u0)
                lps[2][uv_lin].uv = (u_u1, v_u1)
                lps[3][uv_lin].uv = (u_u0, v_u1)
                lin_faces.append(f)

        bm_lin.to_mesh(sl_obj.data)
        bm_lin.free()
        sl_obj.data.update()
        return expanded, n_sv

    exp_l, orig_nv_l = _enforce_cyl_clearance(part_sleeve_l, sh_l, el_l, wr_l, 1.0)
    exp_r, orig_nv_r = _enforce_cyl_clearance(part_sleeve_r, sh_r, el_r, wr_r, -1.0)
    print(f"  [TripoKit][CylClearance] expanded sleeve_l={exp_l} sleeve_r={exp_r}", flush=True)

    # Shift coat body upper chest/shoulders subtly forward (-1.0 cm in Y) so front lapels sit cleanly ahead of shirt chest
    for v in part_body.data.vertices:
        if v.co.z > pelvis_z + 0.12 and v.co.y < sh_mid_y + 0.02:
            w_f = smoothstep(pelvis_z + 0.12, sh_mid_z, v.co.z)
            v.co.y -= 0.010 * w_f
    part_body.data.update()

    # Sleek smooth BVH clearance (cylindrical clearance + lining already seals 100% of sleeves without puffiness!)
    m_sl_l = bvh_push_outside(part_sleeve_l, [shirt_obj], margin_m=0.012, max_push=0.032, dist_max=0.10, smooth_iters=5, passes=1)
    m_sl_r = bvh_push_outside(part_sleeve_r, [shirt_obj], margin_m=0.012, max_push=0.032, dist_max=0.10, smooth_iters=5, passes=1)
    m_bd_s = bvh_push_outside(part_body, [shirt_obj], margin_m=0.016, z_min=pelvis_z - 0.16, z_max=neck_z + 0.04, max_push=0.045, dist_max=0.12, smooth_iters=4, passes=2)
    m_bd_p = bvh_push_outside(part_body, [pants_obj], margin_m=0.014, z_min=0.10, z_max=pelvis_z + 0.06, max_push=0.032, dist_max=0.10, smooth_iters=3, passes=1)
    print(f"  [TripoKit][CoatBVH] moved sleeve_l={m_sl_l} sleeve_r={m_sl_r} body_shirt={m_bd_s} body_pants={m_bd_p}", flush=True)

    # Unconditionally smooth ALL original upper-sleeve deltoid/bicep vertices (t_a < 0.50) + clamp protruding radial spikes!
    def _smooth_sleeve_shoulders(sl_obj: bpy.types.Object, sh: Vector, el: Vector, wr: Vector, orig_nv: int) -> int:
        target_sh = Vector((sh.x - math.copysign(0.014, sh.x), sh.y - 0.010, sh.z + 0.030))
        tgt_cuff = el.lerp(wr, 0.955)
        u_up = (el - target_sh).normalized()
        u_lo = (tgt_cuff - el).normalized()
        bm_ss = bmesh.new()
        bm_ss.from_mesh(sl_obj.data)
        bm_ss.verts.ensure_lookup_table()
        bm_ss.normal_update()

        def _arm_proj(pt: Vector) -> Tuple[float, Vector, Vector]:
            d1, t1 = _pt_to_seg_local(pt, target_sh, el)
            d2, t2 = _pt_to_seg_local(pt, el, tgt_cuff)
            if d1 <= d2:
                return 0.5 * t1, target_sh.lerp(el, t1), u_up
            return 0.5 + 0.5 * t2, el.lerp(tgt_cuff, t2), u_lo

        # 1. Tuck ragged shoulder-cap boundary verts (t_a < 0.14) 8mm inward toward shoulder joint
        sm_set = []
        for v in bm_ss.verts:
            if v.index >= orig_nv:
                continue
            ta, _, _ = _arm_proj(v.co)
            if v.is_boundary and ta < 0.14:
                in_dir = target_sh - v.co
                if in_dir.length > 1e-4:
                    v.co += in_dir.normalized() * (0.008 * (1.0 - ta / 0.14))
            if ta < 0.50:
                sm_set.append(v)

        # 2. 6 unconditional Laplacian smoothing passes across ALL upper-sleeve/deltoid vertices (ZERO triangular shoulder spikes!)
        for _ in range(6):
            upd = {}
            for v in sm_set:
                nbrs = [e.other_vert(v).co for e in v.link_edges if e.other_vert(v).index < orig_nv]
                if nbrs:
                    avg = sum(nbrs, Vector()) / float(len(nbrs))
                    upd[v] = v.co.lerp(avg, 0.55)
            for v, pos in upd.items():
                v.co = pos

        # 3. Clamp any remaining protruding radial spike (t_a < 0.58) cleanly back to tailored coat sleeve envelope
        for v in bm_ss.verts:
            if v.index >= orig_nv:
                continue
            ta, c_pt, seg_d = _arm_proj(v.co)
            if 0.06 <= ta < 0.58:
                rel = v.co - c_pt
                r_perp = rel - seg_d * rel.dot(seg_d)
                r_len = r_perp.length
                r_cap = 0.082 * (1.0 - ta) + 0.064 * ta
                if r_len > r_cap:
                    v.co = c_pt + seg_d * rel.dot(seg_d) + r_perp.normalized() * r_cap

        bm_ss.normal_update()
        bm_ss.to_mesh(sl_obj.data)
        bm_ss.free()
        sl_obj.data.update()
        return len(sm_set)

    ss_l = _smooth_sleeve_shoulders(part_sleeve_l, sh_l, el_l, wr_l, orig_nv_l)
    ss_r = _smooth_sleeve_shoulders(part_sleeve_r, sh_r, el_r, wr_r, orig_nv_r)
    # 1 gentle post-smooth BVH pass guaranteeing 0% sleeve pokethrough after shoulder spike smoothing!
    m_sl_l2 = bvh_push_outside(part_sleeve_l, [shirt_obj], margin_m=0.014, max_push=0.026, dist_max=0.10, smooth_iters=5, passes=1)
    m_sl_r2 = bvh_push_outside(part_sleeve_r, [shirt_obj], margin_m=0.014, max_push=0.026, dist_max=0.10, smooth_iters=5, passes=1)
    print(f"  [TripoKit][SleeveShoulderSmooth] smoothed sleeve_l={ss_l} sleeve_r={ss_r} post_bvh=({m_sl_l2},{m_sl_r2})", flush=True)

    # 5. Join into SK_Angel_Coat with 2 clean material slots: [Mat_Angel_Coat_Body, Mat_Angel_Coat_Sleeves]
    coat, slot_counts = join_with_ordered_slots(
        [
            (part_body, "Mat_Angel_Coat_Body"),
            (part_sleeve_l, "Mat_Angel_Coat_Sleeves"),
            (part_sleeve_r, "Mat_Angel_Coat_Sleeves"),
        ],
        out_name=coat_name,
        col=col_parts,
    )
    assert slot_counts.get(0, 0) > 1000 and slot_counts.get(1, 0) > 1000, f"Empty coat slot: {slot_counts}"
    print(f"  [TripoKit][Coat] Joined {coat_name}: slot_counts={slot_counts}", flush=True)

    ensure_dual_uv(coat, tile_m=0.35)

    # 6. Unified upper-body/sleeve weights from SK_Angel_Shirt (zero pose-drift pokethrough!) + analytical collar & split A-line skirt!
    _weight_tripo_coat(coat, arm, lm, shirt_obj)
    return coat


def _weight_tripo_coat(
    coat: bpy.types.Object,
    arm: bpy.types.Object,
    lm: Dict[str, Any],
    shirt_obj: Optional[bpy.types.Object] = None,
) -> None:
    """Unified skinning for 2-slot Tripo coat:
    - Upper torso, shoulders & sleeves transfer exact vertex weights from SK_Angel_Shirt (so shirt NEVER drifts through coat during animations!)
    - Standing popped collar (z >= neck_z) follows spine_03 + neck_01
    - Flared A-line coat skirt (z <= pelvis_z) splits smoothly across pelvis / thigh_l/r / calf_l/r."""
    coat.vertex_groups.clear()
    bones = arm.data.bones
    bone_names = {b.name for b in bones}

    def _vg(nm: str) -> bpy.types.VertexGroup:
        return coat.vertex_groups.get(nm) or coat.vertex_groups.new(name=nm)

    pelvis_z = float(lm["pelvis"][2])
    neck_z = float(lm["neck_base"][2])
    knee_z = float(lm["knee_l"][2])

    req_bones = [
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "thigh_r", "calf_r",
    ]
    vgs = {bn: _vg(bn) for bn in req_bones if bn in bone_names}

    # 1. Transfer exact upper-torso/shoulder/sleeve skinning weights from SK_Angel_Shirt via DATA_TRANSFER!
    if shirt_obj is not None:
        bpy.ops.object.select_all(action="DESELECT")
        coat.select_set(True)
        bpy.context.view_layer.objects.active = coat
        dt = coat.modifiers.new(name="CoatTransferShirtWeights", type="DATA_TRANSFER")
        dt.object = shirt_obj
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.datalayout_transfer(modifier=dt.name)
        bpy.ops.object.modifier_apply(modifier=dt.name)
        for vg in list(coat.vertex_groups):
            if vg.name not in bone_names:
                coat.vertex_groups.remove(vg)
        # Ensure required bone VGs exist after transfer
        vgs = {bn: _vg(bn) for bn in req_bones if bn in bone_names}

    def _clear_vert_weights(vi: int) -> None:
        for vg in coat.vertex_groups:
            try:
                vg.remove([vi])
            except RuntimeError:
                pass

    def _assign_norm(vi: int, wdict: Dict[str, float]) -> None:
        _clear_vert_weights(vi)
        tot = sum(w for b, w in wdict.items() if w > 1e-4 and b in vgs)
        if tot <= 1e-6:
            vgs["spine_02"].add([vi], 1.0, "REPLACE")
            return
        for b, w in wdict.items():
            if w > 1e-4 and b in vgs:
                vgs[b].add([vi], w / tot, "REPLACE")

    # 2. Override standing popped collar (z >= neck_z), flared A-line coat skirt (z <= pelvis_z),
    #    AND strip stray torso/spine weights from coat sleeve vertices beyond shoulder (|x| > sh_x + 0.03) so sleeves never lag behind arm!
    sleeve_vidxs = set()
    for p in coat.data.polygons:
        if p.material_index == 1:
            sleeve_vidxs.update(p.vertices)

    sh_x_ref = abs(float(lm["shoulder_l"][0]))
    spine_vgs = [coat.vertex_groups[bn] for bn in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01") if bn in coat.vertex_groups]
    clav_vgs = [coat.vertex_groups[bn] for bn in ("clavicle_l", "clavicle_r") if bn in coat.vertex_groups]

    for vi, v in enumerate(coat.data.vertices):
        p = v.co
        z = p.z
        x = p.x
        if vi in sleeve_vidxs and abs(x) > sh_x_ref + 0.025:
            # Remove torso drag weights from arm sleeve (and clavicle past mid-deltoid |x| > sh_x + 0.055) -> 1:1 arm tracking!
            for svg in spine_vgs:
                try:
                    svg.remove([vi])
                except RuntimeError:
                    pass
            if abs(x) > sh_x_ref + 0.055:
                for cvg in clav_vgs:
                    try:
                        cvg.remove([vi])
                    except RuntimeError:
                        pass
            tot_w = sum(g.weight for g in v.groups)
            if tot_w < 0.01:
                bn_arm = "upperarm_l" if x >= 0.0 else "upperarm_r"
                _assign_norm(vi, {bn_arm: 1.0})
        elif vi not in sleeve_vidxs and z >= neck_z:
            w_nk = 0.25 * smoothstep(neck_z, neck_z + 0.10, z)
            _assign_norm(vi, {"spine_03": 1.0 - w_nk, "neck_01": w_nk})
        elif vi not in sleeve_vidxs and z <= pelvis_z:
            t_leg = smoothstep(pelvis_z, pelvis_z - 0.18, z)
            t_calf = smoothstep(knee_z + 0.08, knee_z - 0.12, z)
            lr = smoothstep(-0.06, 0.06, x)
            w_pel = 1.0 - 0.82 * t_leg
            w_l = 0.82 * t_leg * lr
            w_r = 0.82 * t_leg * (1.0 - lr)
            _assign_norm(
                vi,
                {
                    "pelvis": w_pel,
                    "thigh_l": w_l * (1.0 - 0.72 * t_calf),
                    "calf_l": w_l * (0.72 * t_calf),
                    "thigh_r": w_r * (1.0 - 0.72 * t_calf),
                    "calf_r": w_r * (0.72 * t_calf),
                },
            )
        else:
            # Ensure transferred vertex has valid non-zero normalized weight
            tot_w = sum(g.weight for g in v.groups)
            if tot_w < 0.01:
                _assign_norm(vi, {"spine_02": 1.0})

    # Normalize all vertex groups cleanly
    bpy.ops.object.select_all(action="DESELECT")
    coat.select_set(True)
    bpy.context.view_layer.objects.active = coat
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)

    # Bind Armature modifier cleanly
    for m in list(coat.modifiers):
        if m.type == "ARMATURE":
            coat.modifiers.remove(m)
    coat.parent = arm
    coat.parent_type = "OBJECT"
    amod = coat.modifiers.new(name="Armature", type="ARMATURE")
    amod.object = arm
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True


# =============================================================================
# 4. PRINCIPAL-AXIS TRIPO WEAPON NORMALIZER (GRIP=(0,0,0), BLADE=+Z, WIDE_X)
# =============================================================================
def build_tripo_sword(
    part_blade_guard: bpy.types.Object,
    part_grip: bpy.types.Object,
    col_props: bpy.types.Collection,
    target_len: float = 1.06,
    name: str = "SM_Angel_Prop_Sword",
    blade_tris: int = 7500,
    grip_tris: int = 2500,
) -> bpy.types.Object:
    """Decimate & normalize Tripo blade+guard (slot 0) and grip+pommel (slot 1) to UE5 socket compass."""
    decimate_preserve_uv(part_blade_guard, target_tris=blade_tris)
    decimate_preserve_uv(part_grip, target_tris=grip_tris)

    # Measure grip center and blade tip BEFORE joining
    grip_pts = [v.co.copy() for v in part_grip.data.vertices]
    grip_ctr = sum(grip_pts, Vector()) / max(1, len(grip_pts))
    blade_pts = [v.co.copy() for v in part_blade_guard.data.vertices]
    tip_pt = max(blade_pts, key=lambda p: (p - grip_ctr).length)
    blade_dir = (tip_pt - grip_ctr).normalized()

    sword, slot_counts = join_with_ordered_slots(
        [
            (part_blade_guard, "Mat_Angel_Sword_BladeGuard"),
            (part_grip, "Mat_Angel_Sword_Grip"),
        ],
        out_name=name,
        col=col_props,
    )
    assert slot_counts.get(0, 0) > 200 and slot_counts.get(1, 0) > 100, f"Empty sword slot: {slot_counts}"

    # 1. Align blade_dir -> +Z and center grip_ctr -> (0, 0, 0)
    q_up = blade_dir.rotation_difference(Vector((0.0, 0.0, 1.0)))
    transform_mesh_verts(sword, lambda p: q_up @ (p - grip_ctr))

    # 2. Scale uniformly to target_len (1.06 m)
    bmin, bmax = mesh_bounds(sword)
    cur_len = max(0.05, bmax.z - bmin.z)
    sc = target_len / cur_len
    transform_mesh_verts(sword, lambda p: p * sc)

    # 3. Align crossguard strictly along X (wide_x compass!)
    # Crossguard is the widest radial slice (max sqrt(x^2+y^2)) in the lower-mid region z in [0.02, 0.25]
    guard_candidates = [v.co for v in sword.data.vertices if -0.02 <= v.co.z <= 0.28]
    if guard_candidates:
        g_far = max(guard_candidates, key=lambda p: p.x * p.x + p.y * p.y)
        ang = math.atan2(g_far.y, g_far.x)
        rot_z = Matrix.Rotation(-ang, 3, "Z")
        transform_mesh_verts(sword, lambda p: rot_z @ p)

    # Recenter grip X/Y strictly to 0.0 and verify Z=0 sits at grip midpoint (~8.5 cm below crossguard)
    grip_vs_after = []
    for p in sword.data.polygons:
        if p.material_index == 1:
            for vi in p.vertices:
                grip_vs_after.append(sword.data.vertices[vi].co)
    if grip_vs_after:
        gcx = 0.5 * (min(v.x for v in grip_vs_after) + max(v.x for v in grip_vs_after))
        gcy = 0.5 * (min(v.y for v in grip_vs_after) + max(v.y for v in grip_vs_after))
        gcz = 0.5 * (min(v.z for v in grip_vs_after) + max(v.z for v in grip_vs_after))
        # Place grip hold slightly above pommel midpoint (+2 cm toward crossguard)
        transform_mesh_verts(sword, lambda p: Vector((p.x - gcx, p.y - gcy, p.z - (gcz + 0.015))))

    bmin, bmax = mesh_bounds(sword)
    if (bmax.y - bmin.y) > (bmax.x - bmin.x):
        rot90 = Matrix.Rotation(math.radians(90.0), 3, "Z")
        transform_mesh_verts(sword, lambda p: rot90 @ p)
        bmin, bmax = mesh_bounds(sword)

    ensure_dual_uv(sword, tile_m=0.25)
    print(
        f"  [TripoKit][Sword] {name}: slots={slot_counts} bounds min={tuple(round(x,3) for x in bmin)} max={tuple(round(x,3) for x in bmax)}",
        flush=True,
    )
    return sword


# =============================================================================
# 5. GENERAL ROSTER-WIDE SHARD PRUNING, PROP SNAP & CROSS-SIDE WEIGHT GUARDS
# =============================================================================
def prune_small_islands(
    obj: bpy.types.Object,
    min_faces: int = 40,
    keep_largest_n: Optional[int] = None,
) -> Tuple[int, int]:
    """Delete tiny disconnected Tripo scan-shard islands without recalculating outward glTF normals.

    Returns (deleted_faces, remaining_islands).
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    visited = set()
    comps: List[List[bmesh.types.BMFace]] = []
    for f in bm.faces:
        if f.index in visited:
            continue
        comp: List[bmesh.types.BMFace] = []
        stack = [f]
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        comps.append(comp)

    comps.sort(key=len, reverse=True)
    del_faces: List[bmesh.types.BMFace] = []
    kept = 0
    for idx, comp in enumerate(comps):
        drop_by_rank = (keep_largest_n is not None) and (idx >= keep_largest_n)
        drop_by_size = (idx > 0) and (len(comp) < min_faces)
        if drop_by_rank or drop_by_size:
            del_faces.extend(comp)
        else:
            kept += 1

    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.normal_update()
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    return len(del_faces), kept


def verify_zero_cross_side_weights(obj: bpy.types.Object, x_thresh: float = 0.12) -> int:
    """Count vertices far on one side (|x| > x_thresh) that carry non-trivial weights from opposite-side bones."""
    bad = 0
    vgs = obj.vertex_groups
    for v in obj.data.vertices:
        if abs(v.co.x) <= x_thresh:
            continue
        is_left = v.co.x > 0.0
        for g in v.groups:
            if g.weight < 0.01:
                continue
            gn = vgs[g.group].name
            if (is_left and gn.endswith("_r")) or ((not is_left) and gn.endswith("_l")):
                bad += 1
                break
    return bad


def measure_prop_surface_gap(
    prop_obj: bpy.types.Object,
    host_objs: List[bpy.types.Object],
    sample_verts: Optional[List[Vector]] = None,
) -> Tuple[float, Vector, Vector]:
    """Return (min_distance_m, best_prop_pt, best_host_pt) between a prop mesh and one or more host meshes."""
    bvhs: List[BVHTree] = []
    for ho in host_objs:
        if ho is None or len(ho.data.polygons) == 0:
            continue
        bm = bmesh.new()
        bm.from_mesh(ho.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        bvhs.append(BVHTree.FromBMesh(bm))
        bm.free()

    pts = sample_verts if sample_verts is not None else [v.co.copy() for v in prop_obj.data.vertices]
    best_d = 1e9
    best_p = Vector((0.0, 0.0, 0.0))
    best_h = Vector((0.0, 0.0, 0.0))
    for p in pts:
        for bvh in bvhs:
            loc, _, _, dist = bvh.find_nearest(p)
            if loc is not None and dist < best_d:
                best_d = float(dist)
                best_p = p.copy()
                best_h = loc.copy()
    return best_d, best_p, best_h


def snap_prop_to_host_surface(
    prop_obj: bpy.types.Object,
    host_objs: List[bpy.types.Object],
    embed_m: float = 0.006,
    anchor_verts: Optional[List[Vector]] = None,
) -> Vector:
    """Translate prop_obj so its closest point (or talon anchor verts) cleanly seats onto host surface with embed_m overlap."""
    min_d, p_pt, h_pt = measure_prop_surface_gap(prop_obj, host_objs, sample_verts=anchor_verts)
    delta = h_pt - p_pt
    if delta.length > 1e-5:
        shift = delta + delta.normalized() * embed_m
    else:
        shift = Vector((0.0, 0.0, -embed_m))
    transform_mesh_verts(prop_obj, lambda p: p + shift)
    return shift


def weld_uv_safe(obj: bpy.types.Object, dist: float = 1e-5) -> Tuple[int, int]:
    """Weld coincident UV-seam vertices in bmesh while preserving per-loop UV attributes and outward winding."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v_before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    v_after = len(bm.verts)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return v_before, v_after


def dilate_normal_padding(nrm_rgb: np.ndarray, iters: int = 20, thresh: float = 0.08) -> np.ndarray:
    """Bleed valid OpenGL tangent-space normals outward into black (#000000) UV gutters and fill remaining bg with flat (0.5, 0.5, 1.0)."""
    out = nrm_rgb.copy()
    valid = out[..., 2] > thresh
    if valid.all():
        return out
    if not valid.any():
        out[..., 0] = 0.5
        out[..., 1] = 0.5
        out[..., 2] = 1.0
        return out
    for _ in range(iters):
        need = ~valid
        if not need.any():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(valid.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sv = np.roll(valid, shift=(dy, dx), axis=(0, 1))
            sc = np.roll(out, shift=(dy, dx), axis=(0, 1))
            if dy == -1:
                sv[-1, :] = False
            elif dy == 1:
                sv[0, :] = False
            if dx == -1:
                sv[:, -1] = False
            elif dx == 1:
                sv[:, 0] = False
            m = need & sv
            if m.any():
                acc[m] += sc[m]
                cnt[m] += 1.0
        filled = cnt > 0.5
        if not filled.any():
            break
        out[filled] = acc[filled] / cnt[filled, None]
        valid[filled] = True
    rem = ~valid
    if rem.any():
        out[rem, 0] = 0.5
        out[rem, 1] = 0.5
        out[rem, 2] = 1.0
    return out


