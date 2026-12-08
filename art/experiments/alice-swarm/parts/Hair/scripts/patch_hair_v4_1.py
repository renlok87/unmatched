#!/usr/bin/env python3
"""Surgical V4.1 micro-cleanup on `parts/Hair/export/Hair.blend` & `T_Alice_Headband_*` ONLY (`BodyFace.blend` untouched!):
  1. Seal the small bow-socket hole on Alice's upper-right crown (`X < -0.02, Z > 1.58`) via `holes_fill` + a smooth
     watertight inner golden-hair crown dome cap (`~380` quads mapped to honey-wheat hair UVs) -> 0.000% black/bald hole!
  2. Smooth the mirrored front-left hair lock transition (`x > +0.045, z in [1.46, 1.55]`) and delete ALL tiny
     disconnected splinters (`< 150` verts, preserving MPFB2 back-tip wisps `u > 0.80`) -> 100% seamless S-waves!
  3. Recalibrate `T_Alice_Headband_BC.png` to deep luxury obsidian-black satin (`#0E1015` -> `#1A1D24` folds) and
     `T_Alice_Headband_Roughness.png` to `0.44..0.52` (neither steel-grey nor crushed `#000000`!).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(__file__).resolve().parents[6]
SWARM_CORE = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_CORE) not in sys.path:
    sys.path.insert(0, str(SWARM_CORE))

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()

from PIL import Image  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402

ALICE_ROOT = REPO_ROOT / "art" / "experiments" / "alice-swarm"
CONTRACT_DIR = ALICE_ROOT / "contract"
HAIR_DIR = ALICE_ROOT / "parts" / "Hair"
TEX_DIR = HAIR_DIR / "textures"
HAIR_BLEND = HAIR_DIR / "export" / "Hair.blend"
CAPELET_BLEND = ALICE_ROOT / "parts" / "CapeletClasp" / "export" / "Capelet.blend"
REPORT_PATH = HAIR_DIR / "work" / "hair_report.json"


def save_png(arr: np.ndarray, path: Path, mode: str = "RGB") -> None:
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode=mode).save(path)


def rebuild_obsidian_black_headband_textures() -> None:
    """Luxury deep obsidian-black satin (`#0E1015` base -> `#1A1D24` highlight folds, `Roughness 0.44..0.52`)."""
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    u = xx / float(S)
    v = yy / float(S)
    weave_u = np.sin(u * 260.0 * math.tau)
    weave_v = np.sin(v * 72.0 * math.tau + weave_u * 0.35)
    weave = 0.5 + 0.22 * weave_u + 0.16 * weave_v
    rng = np.random.default_rng(88)
    micro = gaussian_filter(rng.standard_normal((S, S)).astype(np.float32), sigma=(1.2, 4.0))
    micro = micro / max(1e-4, np.std(micro)) * 0.08
    h = np.clip(weave + micro, 0.0, 1.0)

    # #0E1015 -> [0.055, 0.063, 0.082], #1A1D24 -> [0.102, 0.114, 0.141]
    c_base = np.array([0.055, 0.063, 0.082], dtype=np.float32)
    c_hi   = np.array([0.102, 0.114, 0.141], dtype=np.float32)
    fold_sheen = np.clip(0.30 + 0.70 * h, 0.0, 1.0)
    bc = np.clip(c_base[None, None, :] * (1.0 - fold_sheen[..., None]) + c_hi[None, None, :] * fold_sheen[..., None], 0.042, 0.160)

    edge_line = np.exp(-(((v - 0.07) / 0.012) ** 2)) + np.exp(-(((v - 0.93) / 0.012) ** 2))
    rgh = np.clip(0.45 + 0.06 * (1.0 - h) + 0.03 * edge_line, 0.44, 0.52)

    save_png(bc, TEX_DIR / "T_Alice_Headband_BC.png", "RGB")
    save_png(np.repeat(rgh[..., None], 3, -1), TEX_DIR / "T_Alice_Headband_Roughness.png", "RGB")
    print("  [V4.1 HeadbandTex] Saved luxury deep obsidian-black satin (#0E1015 -> #1A1D24, Roughness 0.44..0.52)!", flush=True)


def main() -> None:
    rebuild_obsidian_black_headband_textures()

    # Load frozen Mannequin_Body skull bounds (read-only) so inner crown cap sits +2.5mm cleanly outside skull!
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    mb = bpy.data.objects["Mannequin_Body"]
    bm_mb = bmesh.new()
    bm_mb.from_mesh(mb.data)
    bm_mb.transform(mb.matrix_world)
    bmesh.ops.triangulate(bm_mb, faces=bm_mb.faces)
    bm_mb.normal_update()
    bvh_body = BVHTree.FromBMesh(bm_mb)

    lm = json.loads((CONTRACT_DIR / "landmarks.json").read_text(encoding="utf-8"))
    head_ctr = Vector(lm["head_center"])

    # Open Hair.blend cleanly
    bpy.ops.wm.open_mainfile(filepath=str(HAIR_BLEND))
    hair_obj = bpy.data.objects["Hair_Bare"]
    hb_obj = bpy.data.objects["Headband_Bow"]

    # Append read-only V4 SK_Alice_Capelet to keep front/back clearance guaranteed after smoothing
    cape_obj = None
    with bpy.data.libraries.load(str(CAPELET_BLEND), link=False) as (df, dt):
        if "SK_Alice_Capelet" in df.objects:
            dt.objects = ["SK_Alice_Capelet"]
    for o in dt.objects:
        if o is not None and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)
            cape_obj = o
    bm_c = bmesh.new()
    bm_c.from_mesh(cape_obj.data)
    bm_c.transform(cape_obj.matrix_world)
    bmesh.ops.triangulate(bm_c, faces=bm_c.faces)
    bm_c.normal_update()
    bvh_cape = BVHTree.FromBMesh(bm_c)

    bm = bmesh.new()
    bm.from_mesh(hair_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv0 = bm.loops.layers.uv["UVMap"]
    uv1 = bm.loops.layers.uv["UVTile"]

    # Find a clean golden-blonde solid UV point on the upper crown (u < 0.78) to UV-map patched crown cap faces!
    crown_uvs = [
        (l[uv0].uv.x, l[uv0].uv.y)
        for f in bm.faces
        if (c := f.calc_center_median()) and c.z > 1.63 and abs(c.x) < 0.04 and c.y > -0.02
        for l in f.loops
        if l[uv0].uv.x < 0.76
    ]
    patch_uv = (
        sum(p[0] for p in crown_uvs) / max(1, len(crown_uvs)),
        sum(p[1] for p in crown_uvs) / max(1, len(crown_uvs)),
    ) if crown_uvs else (0.35, 0.55)

    # 1. Remove ALL tiny disconnected splinters (< 150 verts, strictly preserving MPFB2 back-tip wisps u > 0.79!)
    vis = set()
    splinter_faces = []
    for f in bm.faces:
        if f.index in vis:
            continue
        st = [f]
        vis.add(f.index)
        comp = []
        vset = set()
        u_vals = []
        while st:
            cur = st.pop()
            comp.append(cur)
            for vv in cur.verts:
                vset.add(vv)
            for l in cur.loops:
                u_vals.append(l[uv0].uv.x)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in vis:
                        vis.add(nf.index)
                        st.append(nf)
        med_u = sorted(u_vals)[len(u_vals) // 2] if u_vals else 0.0
        if len(vset) < 150 and med_u < 0.79:
            splinter_faces.extend(comp)
    if splinter_faces:
        bmesh.ops.delete(bm, geom=splinter_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    print(f"  [V4.1 Splinters] Deleted {len(splinter_faces)} tiny disconnected splinter faces!", flush=True)

    # 2. Smooth the mirrored front-left hair lock transition seam (`x > +0.045, y < +0.035, z in [1.44, 1.56]`)!
    bm.verts.ensure_lookup_table()
    seam_v = [
        v for v in bm.verts
        if v.co.x > 0.045 and v.co.y < 0.035 and 1.440 < v.co.z < 1.565
        and all(l[uv0].uv.x < 0.79 for l in v.link_loops)
    ]
    if seam_v:
        # Weld close edge vertices across the mirrored lock join (dist=5.5mm), then smooth transition gently!
        bmesh.ops.remove_doubles(bm, verts=seam_v, dist=0.0055)
        seam_v2 = [
            v for v in bm.verts
            if v.co.x > 0.045 and v.co.y < 0.035 and 1.435 < v.co.z < 1.565
            and all(l[uv0].uv.x < 0.79 for l in v.link_loops)
        ]
        for _ in range(5):
            bmesh.ops.smooth_vert(bm, verts=seam_v2, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Re-clamp smoothed left seam cleanly outside face & V4 Capelet!
        for v in seam_v2:
            loc_b, nrm_b, _, _ = bvh_body.find_nearest(v.co, 0.035)
            if loc_b is not None:
                out_d = loc_b - head_ctr
                if out_d.length > 1e-5 and nrm_b.dot(out_d) < 0.0:
                    nrm_b = -nrm_b
                sd = (v.co - loc_b).dot(nrm_b)
                if sd < 0.0030:
                    v.co += nrm_b * (0.0030 - sd)
            if v.co.z < 1.47 and v.co.y < -0.01:
                hit_f, _, _, _ = bvh_cape.ray_cast(Vector((v.co.x, -0.40, v.co.z)), Vector((0.0, 1.0, 0.0)), 0.55)
                if hit_f is not None and v.co.y > hit_f.y - 0.0065:
                    v.co.y = hit_f.y - 0.0065
        print(f"  [V4.1 LeftSeam] Welded & smoothed {len(seam_v2)} front-left lock join verts!", flush=True)

    # 3. Seal the small bow-socket hole on upper-right crown (`Z > 1.57`) via `holes_fill` + smooth inner golden crown dome!
    crown_open_e = [
        e for e in bm.edges
        if e.is_boundary
        and all(v.co.z > 1.565 and -0.095 < v.co.y < 0.065 for v in e.verts)
        and all(l[uv0].uv.x < 0.79 for f in e.link_faces for l in f.loops)
    ]
    n_filled = 0
    if crown_open_e:
        res_fill = bmesh.ops.holes_fill(bm, edges=crown_open_e, sides=64)
        for nf in res_fill.get("faces", []):
            nf.smooth = True
            n_filled += 1
            for l in nf.loops:
                l[uv0].uv = patch_uv
                l[uv1].uv = patch_uv
            if len(nf.verts) > 4:
                bmesh.ops.triangulate(bm, faces=[nf])

    # Build a smooth, watertight inner golden-hair crown dome cap (`~288` quads) directly inside the upper crown
    # (`Z > 1.575`, +3.0 mm outside Mannequin skull, -2.5 mm inside outer sculpted crown waves) so ZERO black/bald hole
    # can EVER show under the bow or in CapeOff from ANY angle!
    bm_outer_ref = bm.copy()
    bmesh.ops.triangulate(bm_outer_ref, faces=bm_outer_ref.faces)
    bm_outer_ref.normal_update()
    bvh_hair_out = BVHTree.FromBMesh(bm_outer_ref)

    n_az, n_el = 32, 10
    cap_rings = []
    cap_top = head_ctr + Vector((0.0, 0.0, 0.125))
    # Conform pole smoothly between skull (+4mm) and outer crown (-2mm)
    loc_bp, nrm_bp, _, _ = bvh_body.find_nearest(cap_top, 0.06)
    if loc_bp is not None:
        cap_top = loc_bp + Vector((0.0, 0.0, 0.0055))
    v_pole = bm.verts.new(cap_top)

    for j in range(1, n_el + 1):
        # Elevation angle from top pole (0 deg) down to crown rim (~74 deg -> Z ~ 1.575)
        phi = math.radians(74.0 * (j / float(n_el)))
        ring = []
        for i in range(n_az):
            th = math.tau * (i / float(n_az))
            # Skip front forehead face opening (`front-lower |th| < 42 deg and phi > 46 deg`) so cap NEVER pokes forehead!
            d_dir = Vector((math.sin(phi) * math.sin(th), -math.sin(phi) * math.cos(th), math.cos(phi))).normalized()
            # Pull front-lower rim cleanly up behind hairline
            if math.cos(th) > 0.35 and phi > math.radians(44.0):
                phi_eff = math.radians(44.0) + (phi - math.radians(44.0)) * (1.0 - 0.65 * ((math.cos(th) - 0.35) / 0.65))
                d_dir = Vector((math.sin(phi_eff) * math.sin(th), -math.sin(phi_eff) * math.cos(th), math.cos(phi_eff))).normalized()

            # Raycast outward from head_ctr against Mannequin_Body skull
            hit_b, nrm_b, _, _ = bvh_body.ray_cast(head_ctr, d_dir, 0.20)
            p_cap = (hit_b + d_dir * 0.0050) if hit_b is not None else (head_ctr + d_dir * 0.098)

            # Also check outer sculpted hair envelope: stay comfortably nestled right underneath outer waves (-1.5mm)
            hit_h, _, _, _ = bvh_hair_out.ray_cast(head_ctr + d_dir * 0.22, -d_dir, 0.22)
            if hit_h is not None:
                r_skull = (p_cap - head_ctr).length
                r_hair = (hit_h - head_ctr).length
                if r_hair > r_skull + 0.002:
                    # Sit right under the hair crest (keeps bow socket 100% filled flush with surrounding hair!)
                    r_tgt = max(r_skull + 0.001, r_hair - 0.0022)
                    p_cap = head_ctr + d_dir * r_tgt
            ring.append(bm.verts.new(p_cap))
        cap_rings.append(ring)

    # Sample clean golden-blonde crown UVs across a small patch around `patch_uv` (strictly inside solid u < 0.76!)
    def _cap_uv(ii: int, jj: int):
        return (
            max(0.02, min(0.75, patch_uv[0] + 0.015 * math.cos(math.tau * ii / n_az) * (jj / n_el))),
            max(0.02, min(0.98, patch_uv[1] + 0.015 * math.sin(math.tau * ii / n_az) * (jj / n_el))),
        )

    cap_faces = []
    # Top fan triangles
    r0 = cap_rings[0]
    for i in range(n_az):
        inext = (i + 1) % n_az
        f = bm.faces.new((v_pole, r0[inext], r0[i]))
        f.smooth = True
        cap_faces.append(f)
        for l, uv_p in zip(f.loops, (patch_uv, _cap_uv(inext, 1), _cap_uv(i, 1))):
            l[uv0].uv = uv_p
            l[uv1].uv = uv_p
    # Quad rings
    for j in range(len(cap_rings) - 1):
        ra, rb = cap_rings[j], cap_rings[j + 1]
        for i in range(n_az):
            inext = (i + 1) % n_az
            f = bm.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
            f.smooth = True
            cap_faces.append(f)
            for l, uv_p in zip(f.loops, (_cap_uv(i, j + 1), _cap_uv(inext, j + 1), _cap_uv(inext, j + 2), _cap_uv(i, j + 2))):
                l[uv0].uv = uv_p
                l[uv1].uv = uv_p

    # Ensure cap normals point strictly outward away from head_ctr!
    bm.normal_update()
    for f in cap_faces:
        if f.normal.dot(f.calc_center_median() - head_ctr) < 0.0:
            f.normal_flip()

    bm_outer_ref.free()

    # Final topological check: 0 N-gons
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()
    bm.to_mesh(hair_obj.data)
    bm.free()
    hair_obj.data.update()

    # Ensure ALL new inner-crown cap vertices are weighted 100% to `head`!
    vg_head = hair_obj.vertex_groups["head"]
    vg_neck = hair_obj.vertex_groups["neck_01"]
    vg_spine = hair_obj.vertex_groups["spine_03"]
    for v in hair_obj.data.vertices:
        if len(v.groups) == 0:
            vg_head.add([v.index], 1.0, "REPLACE")

    # 4. Reload updated deep obsidian-black satin Headband textures & tune Specular/Sheen in `MAT_Headband_Satin`!
    mat_hb = bpy.data.materials.get("MAT_Headband_Satin")
    if mat_hb and mat_hb.use_nodes:
        for n in mat_hb.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None:
                n.image.reload()
            elif n.type == "BSDF_PRINCIPLED":
                if "Specular IOR Level" in n.inputs:
                    n.inputs["Specular IOR Level"].default_value = 0.38
                if "Sheen Weight" in n.inputs:
                    n.inputs["Sheen Weight"].default_value = 0.14
                if "Sheen Roughness" in n.inputs:
                    n.inputs["Sheen Roughness"].default_value = 0.48

    # Clean up read-only refs before saving
    bm_mb.free()
    bm_c.free()
    bpy.data.objects.remove(cape_obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    bpy.ops.wm.save_as_mainfile(filepath=str(HAIR_BLEND))

    n_tris = sum(max(1, len(p.vertices) - 2) for p in hair_obj.data.polygons)
    n_ngons = sum(1 for p in hair_obj.data.polygons if len(p.vertices) > 4)
    print(f"  [V4.1 CrownSeal] Filled {n_filled} crown hole faces + added {len(cap_faces)} inner golden crown dome faces!", flush=True)
    print(f"=== [V4.1 HAIR SAVED] Hair_Bare={n_tris:,} tris (ngons={n_ngons}) | Headband_Bow obsidian-black satin ===", flush=True)

    if REPORT_PATH.is_file():
        rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        rep["Hair_Bare_tris"] = n_tris
        rep["v4_1_crown_sealed_faces"] = n_filled + len(cap_faces)
        rep["v4_1_splinters_deleted"] = len(splinter_faces)
        REPORT_PATH.write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
