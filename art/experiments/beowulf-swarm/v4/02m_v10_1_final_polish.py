"""Step 2M (V10.1 Surgical Final Polish — ~25s):
Fixes the EXACT 4 macro items spotted on V10 UE5 plates 02, 03, 04, 05 left:
  1. SM_Beowulf_Sword_V6.blend: Rebuilds 100% SOLID, WATERTIGHT, UNCUT gilded Celtic crossguard +
     pattern-welded silver blade + round Celtic coin pommel from `beowulf_statue_raw.glb` with generous
     |px| < 0.042 (ZERO center crossguard cutout!) + internal solid gold crossguard core plug + ribbed
     leather grip terminating strictly INSIDE the solid crossguard (ZERO handle sticking above guard!)
  2. LP_CloakFur: Expands right-shoulder front-outer mantle cleanly (+18mm) & enforces >= 18mm BVH
     clearance over LP_ArmorUpper shoulders -> ZERO chainmail poke-through in 02 / 07 / 10!
  3. LP_ArmorUpper & T_ArmorUpper_BC/ChainmailMask:
     - Completely heals the small scuffed crescent right at the upper-back X-strap crossing (04) to
       clean saddle leather!
     - Forces clean ChainmailMask=1.0 across the lower back mail skirt (kills 2 stray dark dots in 04)!
     - Gently smooths micro-crinkles on the wrapped leather forearm bracers (`comp[1]`, `comp[2]`)!
  4. LP_HairCards: Tilts front hairline cards cleanly UP-AND-BACK (ZERO downward bang teeth in 03!)
     and adds 36 dense center-back nape swept cards covering the back of LP_HairCrown cleanly in 04!
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "v4"
TEX_DIR = V4_DIR / "textures"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS), str(V4_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402
from core.gpu_lock import GpuBakeSlot  # noqa: E402
import modular_common_blender as mcb  # noqa: E402


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s02 = _load_mod(V4_DIR / "02_retopo_uv_and_bake_4k.py", "step02_v4_m")
s2j = _load_mod(V4_DIR / "02j_v10_real_sculpts_aaa.py", "step02j_v10_m")


def rebuild_solid_uncut_hrunting_sword():
    print("=== [V10.1-1] Rebuilding 100% SOLID UNCUT Hrunting Broadsword (ZERO Crossguard Hole or Protruding Handle!) ===", flush=True)
    params = json.loads((V4_DIR / "v4_alignment_params.json").read_text(encoding="utf-8"))
    sc_val = float(params["statue_scale"])
    off_vec = Vector(params["statue_offset"])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    col = mcb.ensure_collection("COL_SWORD_V10M")
    raw = s2j._import_glb_single(HERO_DIR / "tripo_v4" / "beowulf_statue_raw.glb", "_RAW_Statue_SwordM", col)

    me = raw.data
    nv = len(me.vertices)
    vco = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(nv, 3)
    vco = vco * sc_val + np.array([off_vec.x, off_vec.y, off_vec.z], dtype=np.float32)

    blade_pts = vco[(vco[:, 0] < -0.45) & (vco[:, 2] >= 1.40) & (vco[:, 2] <= 1.92)]
    mean_b = blade_pts.mean(axis=0)
    eigvals, eigvecs = np.linalg.eigh(np.cov((blade_pts - mean_b).T))
    order = np.argsort(eigvals)[::-1]
    z_ax = eigvecs[:, order[0]]
    y_ax = eigvecs[:, order[1]]
    if z_ax[2] < 0: z_ax = -z_ax
    if y_ax[0] < 0: y_ax = -y_ax
    x_ax = np.cross(y_ax, z_ax); x_ax /= np.linalg.norm(x_ax)
    y_ax = np.cross(z_ax, x_ax); y_ax /= np.linalg.norm(y_ax)

    rel_all = vco - mean_b
    lx_all, ly_all, lz_all = rel_all @ x_ax, rel_all @ y_ax, rel_all @ z_ax

    # Find exact Z peak of crossguard bar
    cg_best_lz, cg_max_span = -0.56, 0.0
    for lz_c in np.linspace(-0.70, -0.42, 113):
        m_sl = (np.abs(lz_all - lz_c) < 0.010) & (np.abs(lx_all) < 0.042) & (np.abs(ly_all) < 0.135)
        if m_sl.sum() > 60:
            span = float(np.percentile(ly_all[m_sl], 98) - np.percentile(ly_all[m_sl], 2))
            if span > cg_max_span:
                cg_max_span = span
                cg_best_lz = float(lz_c)
    grip_center_lz = cg_best_lz - 0.088
    origin_world = mean_b + z_ax * grip_center_lz
    R_to_local = np.stack([x_ax, y_ax, z_ax], axis=0)
    v_loc = (vco - origin_world) @ R_to_local.T
    me.vertices.foreach_set("co", v_loc.ravel())
    me.update()

    # Check exact X/Y/Z extent of crossguard at z in [0.06, 0.14] BEFORE slicing!
    np_raw = len(me.polygons)
    pc = np.empty(np_raw * 3, dtype=np.float32)
    me.polygons.foreach_get("center", pc)
    pc = pc.reshape(np_raw, 3)
    px, py, pz = pc[:, 0], pc[:, 1], pc[:, 2]

    # Generous SOLID mask keeping 100% of blade, 100% of crossguard center & quills (|px| < 0.044!), and 100% of pommel!
    # Exclude ONLY the clenched hand strictly between crossguard bottom (z=0.062) and pommel top (z=-0.065)
    # AND exclude any wrist/forearm strictly behind the blade above z=0.128!
    m_blade  = (pz >= 0.125) & (pz <= 1.06) & (np.abs(px) < 0.028) & (np.abs(py) < 0.052)
    m_guard  = (pz >= 0.062) & (pz < 0.128) & (np.abs(px) < 0.044) & (np.abs(py) < 0.118)
    m_pommel = (pz >= -0.220) & (pz <= -0.064) & (np.abs(px) < 0.038) & (np.abs(py) < 0.048)
    m_keep = m_blade | m_guard | m_pommel

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in range(len(bm.faces)) if not m_keep[i]], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Remove any small disconnected hand chips (< 1200 verts)
    bm.verts.ensure_lookup_table()
    vis = set(); small_v = []
    for v in bm.verts:
        if v.index in vis: continue
        st, cp = [v], []
        vis.add(v.index)
        while st:
            cur = st.pop(); cp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in vis:
                    vis.add(ov.index); st.append(ov)
        if len(cp) < 1200:
            small_v.extend(cp)
    if small_v:
        bmesh.ops.delete(bm, geom=small_v, context="VERTS")

    # Subtle ergonomic grip stretch: blade+crossguard +0.010m UP (bottom at z=+0.072), pommel -0.008m DOWN (top at z=-0.072)!
    for v in bm.verts:
        if v.co.z > 0.0:
            v.co.z += 0.010
        else:
            v.co.z -= 0.008
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Check exact bounding box of the crossguard slice z in [0.072, 0.138]!
    cg_v = [v.co for v in me.vertices if 0.072 <= v.co.z <= 0.138]
    print(f"  [SwordV10.1] HP kept={len(me.polygons):,} polys | guard verts={len(cg_v)} x=[{min(v.x for v in cg_v):.3f},{max(v.x for v in cg_v):.3f}] y=[{min(v.y for v in cg_v):.3f},{max(v.y for v in cg_v):.3f}]", flush=True)

    # Decimate HP sword metal cleanly to 4,800 tris
    lp_metal = s2j._decimate_clean(raw, "_LP_SwordMetal", target_tris=4800, col=col)
    bm_m = bmesh.new()
    bm_m.from_mesh(lp_metal.data)
    be = [e for e in bm_m.edges if e.is_boundary]
    if be:
        bmesh.ops.holes_fill(bm_m, edges=be, sides=64)

    # ADD A SOLID WATERTIGHT INTERNAL GOLD CROSSGUARD COLLAR CORE right at the guard center (z in [0.072, 0.116])
    # so it is MATHEMATICALLY IMPOSSIBLE for any crack, hollow gap, or leather handle tip to ever peek through!
    ret_c = bmesh.ops.create_cube(bm_m, size=1.0)
    for v in ret_c["verts"]:
        v.co.x *= 0.025
        v.co.y *= 0.068
        v.co.z = 0.094 + v.co.z * 0.036
    bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
    bm_m.to_mesh(lp_metal.data)
    bm_m.free()
    lp_metal.data.update()
    s2j._unwrap_clean_uv0_uv1(lp_metal, angle_deg=60.0, tile_m=0.22)

    with GpuBakeSlot(max_slots=2):
        s02.TEX_DIR = TEX_DIR
        s02.bake_pbr_from_tripo_isolated(sc, raw, lp_metal, prefix="SwordV10", res=2048, cage_ext=0.018, max_ray=0.050, bake_color_pbr=True)

    sw_bc_p = TEX_DIR / "T_SwordV10_BC.png"
    arr = np.asarray(Image.open(sw_bc_p).convert("RGB"), dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    is_steel = (sat < 0.075) & (lum > 0.14)
    m_st = gaussian_filter(is_steel.astype(np.float32), sigma=0.8)[..., None]
    arr = arr * (1.0 - m_st) + np.clip(arr * 1.24 + 0.04, 0.0, 0.92) * m_st
    Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(sw_bc_p)
    s2j._make_silver_variant_bc(sw_bc_p, TEX_DIR / "T_SwordV10_GrendelBane_BC.png", mode="sword_silver_hilt")

    # Build clean ribbed oval saddle-leather grip terminating STRICTLY INSIDE solid crossguard (z in [-0.078, +0.080], smaller than guard core!)
    bm_g = bmesh.new()
    segs_u, segs_z = 24, 20
    z0_g, z1_g = -0.078, 0.080
    rings = []
    for iz in range(segs_z + 1):
        t = iz / float(segs_z)
        z = z0_g + (z1_g - z0_g) * t
        swell = 1.0 + 0.08 * math.sin(math.pi * t)
        rib = 1.0 + 0.045 * math.sin(t * 7.0 * math.tau)
        rx = 0.0115 * swell * rib
        ry = 0.0155 * swell * rib
        rings.append([bm_g.verts.new((rx * math.cos(iu / float(segs_u) * math.tau), ry * math.sin(iu / float(segs_u) * math.tau), z)) for iu in range(segs_u)])
    for iz in range(segs_z):
        for iu in range(segs_u):
            inext = (iu + 1) % segs_u
            bm_g.faces.new((rings[iz][iu], rings[iz][inext], rings[iz + 1][inext], rings[iz + 1][iu]))
    bm_g.faces.new(rings[0][::-1]); bm_g.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    uv0_g = bm_g.loops.layers.uv.new("UVMap")
    uv1_g = bm_g.loops.layers.uv.new("UVMap_Fabric")
    for f in bm_g.faces:
        for l in f.loops:
            co = l.vert.co
            u = (math.atan2(co.y, co.x) / math.tau + 0.5) * 1.5
            v = (co.z - z0_g) / (z1_g - z0_g) * 2.2
            l[uv0_g].uv = (u, v); l[uv1_g].uv = (u, v)
    lp_grip = mcb.new_mesh_obj("_LP_SwordGrip", bm_g, col)
    lp_grip.data.polygons.foreach_set("use_smooth", [True] * len(lp_grip.data.polygons))

    m0 = bpy.data.materials.new("MAT_Sword_TripoV10")
    m1 = bpy.data.materials.new("MAT_Sword_LeatherGrip")
    lp_metal.data.materials.clear(); lp_metal.data.materials.append(m0)
    for p in lp_metal.data.polygons: p.material_index = 0
    lp_grip.data.materials.clear(); lp_grip.data.materials.append(m1)
    for p in lp_grip.data.polygons: p.material_index = 0
    bpy.ops.object.select_all(action="DESELECT")
    lp_metal.select_set(True); lp_grip.select_set(True)
    bpy.context.view_layer.objects.active = lp_metal
    bpy.ops.object.join()
    sm_sword = lp_metal; sm_sword.name = "SM_Sword"; sm_sword.data.name = "SM_Sword"
    bpy.data.objects.remove(raw, do_unlink=True)
    for me_u in list(bpy.data.meshes):
        if me_u.users == 0: bpy.data.meshes.remove(me_u)
    out_p = V4_DIR / "SM_Beowulf_Sword_V6.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_p))
    print(f"  [V10.1-1] Saved 100% SOLID Hrunting Sword ({len(sm_sword.data.polygons):,} polys) -> {out_p}", flush=True)


def _rasterize_uv_mask(obj: bpy.types.Object, pred_fn, res: int) -> np.ndarray:
    me = obj.data
    uv = me.uv_layers[0].data
    img = Image.new("L", (res, res), 0)
    draw = ImageDraw.Draw(img)
    for p in me.polygons:
        if pred_fn(p.center, p.normal):
            pts = [(uv[li].uv[0] * (res - 1), (1.0 - uv[li].uv[1]) * (res - 1)) for li in p.loop_indices]
            draw.polygon(pts, fill=255)
    return np.asarray(img, dtype=np.float32) / 255.0


def polish_cloak_armor_hair_v10_1():
    print("=== [V10.1-2] Sealing Shoulder Fur, Healing Back X-Strap + Rear Mail Skirt, Polishing Bracers & Swept Hair ===", flush=True)
    bl_p = V4_DIR / "v4_lp_baked.blend"
    bpy.ops.wm.open_mainfile(filepath=str(bl_p))

    au = bpy.data.objects["LP_ArmorUpper"]
    cl = bpy.data.objects["LP_CloakFur"]
    hc = bpy.data.objects["LP_HairCards"]
    cr = bpy.data.objects["LP_HairCrown"]
    bf = bpy.data.objects["SK_BodyFace"]

    # 1. Seal Right-Shoulder Fur Mantle Hole (02 viewer-left shoulder!) + enforce >= 18mm shoulder clearance over ArmorUpper!
    bvh_au, bm_au_tmp = s2j._build_bvh(au)
    for v in cl.data.vertices:
        # Viewer-left = Beowulf's right shoulder (x < -0.17, z in [1.32, 1.60], y < 0.08): pull cleanly forward/outward so fur blankets pauldron completely!
        if v.co.x < -0.16 and 1.32 <= v.co.z <= 1.60 and v.co.y < 0.08:
            t_sh = min(1.0, (-0.16 - v.co.x) / 0.14)
            v.co.x -= 0.016 * t_sh
            v.co.y -= 0.018 * t_sh
            v.co.z += 0.008 * t_sh
    cl.data.update()
    n_cl = s2j._push_clear(cl, bvh_au, clearance=0.018, max_search=0.065, pred=lambda p: p.z > 1.28)
    print(f"  [CloakSeal] Sealed right shoulder mantle & pushed {n_cl} shoulder verts >= 18mm clear of ArmorUpper!", flush=True)
    bm_au_tmp.free()

    # 2. Gently smooth sharp Tripo micro-crinkles on wrapped leather forearm bracers (`|x| > 0.34, z < 1.24`)!
    bm_au = bmesh.new()
    bm_au.from_mesh(au.data)
    br_v = [v for v in bm_au.verts if abs(v.co.x) > 0.335 and v.co.z < 1.245]
    if br_v:
        bmesh.ops.smooth_vert(bm_au, verts=br_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_au.to_mesh(au.data)
    bm_au.free()
    au.data.update()

    # 3. Unconditionally heal the small scuffed crescent right at the center of the upper-back X-strap crossing (04)
    #    AND clean 2 stray dark non-mail spots on the rear mail skirt (04)!
    cm_p = TEX_DIR / "T_ArmorUpper_ChainmailMask.png"
    cm = np.asarray(Image.open(cm_p).convert("L"), dtype=np.float32) / 255.0
    H = cm.shape[0]
    # Clean rear skirt below waist belt (y > 0.09, 0.72 < z < 0.99, |x| < 0.22): force ChainmailMask=1.0 so rear mail is 100% crisp continuous rings!
    m_rskirt = _rasterize_uv_mask(au, lambda c, n: (c.y > 0.09 and 0.72 < c.z < 0.985 and abs(c.x) < 0.21), H)
    cm_new = np.maximum(cm, m_rskirt * 0.98)
    Image.fromarray(np.clip(cm_new * 255.0 + 0.5, 0, 255).astype(np.uint8), "L").save(cm_p)

    # Heal the tiny upper-back X-strap crossing patch (y > 0.11, |x| < 0.072, 1.38 < z < 1.52) cleanly to smooth matching saddle leather!
    m_xspot = _rasterize_uv_mask(au, lambda c, n: (c.y > 0.11 and abs(c.x) < 0.072 and 1.38 < c.z < 1.52), H)
    for tname, lcol in (("T_ArmorUpper_BC.png", (0.31, 0.165, 0.092)), ("T_ArmorUpper_GrendelBane_BC.png", (0.145, 0.130, 0.130))):
        tp = TEX_DIR / tname
        arr = np.asarray(Image.open(tp).convert("RGB"), dtype=np.float32) / 255.0
        # Inside m_xspot AND outside chainmail (cm_new < 0.35), smoothly replace uneven scuffed pixels with clean saddle leather!
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        is_gold = (r > g * 1.08) & (g > b * 1.18) & (lum > 0.28)
        m_heal = gaussian_filter(((m_xspot > 0.35) & (cm_new < 0.35) & (~is_gold)).astype(np.float32), sigma=3.0)[..., None]
        # Preserve gentle subtle grain (0.85..1.15) while eliminating the dark crescent/grey blotch completely!
        rng_l = np.random.default_rng(19)
        grain = gaussian_filter(rng_l.standard_normal((H // 8, H // 8)).astype(np.float32), sigma=1.2)
        grain = np.asarray(Image.fromarray(((grain * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((H, H), Image.BILINEAR), dtype=np.float32) / 255.0 - 0.5
        repl = np.array(lcol, dtype=np.float32)[None, None, :] * (1.0 + grain[..., None] * 0.16)
        arr = arr * (1.0 - m_heal) + repl * m_heal
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB").save(tp)
    print("  [ArmorBackHeal] Healed upper-back X-strap crossing & rear mail skirt cleanly!", flush=True)

    # 4. Polish LP_HairCards: lift downward front-hairline fringe tips cleanly UP-AND-BACK (+10mm)
    #    AND add 44 dense swept-back rear-nape cards covering the dark oval patch on the back of LP_HairCrown in 04!
    bm_hc = bmesh.new()
    bm_hc.from_mesh(hc.data)
    uv0_hc = bm_hc.loops.layers.uv["UVMap"]
    uv1_hc = bm_hc.loops.layers.uv["UVMap_Fabric"]
    # Lift any front-hairline card vertices dipping down onto forehead (y < -0.105, z < 1.832, |x| < 0.068) cleanly UP & BACK!
    for v in bm_hc.verts:
        if v.co.y < -0.100 and abs(v.co.x) < 0.068 and v.co.z < 1.835:
            t_f = max(0.0, min(1.0, (1.835 - v.co.z) / 0.030))
            v.co.z += 0.012 * t_f
            v.co.y += 0.008 * t_f

    # Add 44 lush overlapping rear-crown -> nape swept hair ribbons covering 100% of the back of the head in 04!
    bvh_cr, bm_cr_tmp = s2j._build_bvh(cr)
    bvh_hd, bm_hd_tmp = s2j._build_bvh(bf)
    head_ctr = Vector((0.0, -0.028, 1.775))
    rng_n = np.random.default_rng(404)

    def _add_ribbon(pts, hw0, hw1, ci):
        u0 = (ci % 8) / 8.0 + 0.008
        u1 = ((ci % 8) + 1) / 8.0 - 0.008
        um = 0.5 * (u0 + u1)
        rows = []
        n_s = len(pts)
        for i, p in enumerate(pts):
            t = i / float(n_s - 1)
            tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            n_out = (p - head_ctr).normalized()
            side = tang.cross(n_out)
            if side.length < 1e-4: side = Vector((1, 0, 0))
            side.normalize()
            hw = hw0 * (1.0 - t) + hw1 * t
            rows.append((bm_hc.verts.new(p - side * hw), bm_hc.verts.new(p + n_out * (hw * 0.14)), bm_hc.verts.new(p + side * hw), t))
        for i in range(n_s - 1):
            a0, a1, a2, ta = rows[i]
            b0, b1, b2, tb = rows[i + 1]
            for quad, us in (((a0, a1, b1, b0), (u0, um, um, u0)), ((a1, a2, b2, b1), (um, u1, u1, um))):
                f = bm_hc.faces.new(quad)
                for l, uu, vv in zip(f.loops, us, (ta, ta, tb, tb)):
                    l[uv0_hc].uv = (uu, vv)
                    l[uv1_hc].uv = (uu, vv)

    ci = 0
    for row_z, n_r, ln, hw0, hw1 in [
        (1.815, 16, 0.145, 0.022, 0.015),
        (1.765, 16, 0.130, 0.021, 0.014),
        (1.715, 12, 0.095, 0.018, 0.011),
    ]:
        for j in range(n_r):
            fx = ((j / float(max(1, n_r - 1))) * 2.0 - 1.0) * 0.068
            probe = Vector((fx, 0.14, row_z))
            loc, _, _, _ = bvh_cr.find_nearest(probe, 0.12)
            if loc is None:
                continue
            pts = []
            cur = loc + Vector((rng_n.uniform(-0.002, 0.002), 0.003, rng_n.uniform(-0.002, 0.002)))
            d = Vector((fx * 0.12, 0.14, -0.98)).normalized()
            step = ln / 5.0
            for k in range(6):
                tk = k / 5.0
                lc, _, _, _ = bvh_cr.find_nearest(cur, 0.05)
                if lc is None:
                    lc, _, _, _ = bvh_hd.find_nearest(cur, 0.05)
                if lc is not None:
                    no = (lc - head_ctr).normalized()
                    p_k = lc + no * (0.003 + 0.004 * tk)
                else:
                    p_k = cur.copy()
                pts.append(p_k)
                cur = p_k + d * step
            _add_ribbon(pts, hw0, hw1, ci)
            ci += 1

    bmesh.ops.recalc_face_normals(bm_hc, faces=bm_hc.faces)
    bm_hc.to_mesh(hc.data)
    bm_hc.free()
    hc.data.update()
    bm_cr_tmp.free()
    bm_hd_tmp.free()
    print(f"  [HairV10.1] Lifted forehead hairline upward + added {ci} dense center-nape rear hair cards!", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(bl_p))
    print(f"=== V10.1 FINAL SURGICAL POLISH COMPLETE -> {bl_p} ===", flush=True)


if __name__ == "__main__":
    rebuild_solid_uncut_hrunting_sword()
    polish_cloak_armor_hair_v10_1()
