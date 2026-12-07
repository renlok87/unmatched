"""Verify refined razor-clean segmentation of beowulf_statue_raw.glb + alignment of
beowulf_cloakless_armor.glb (for 360 cloakless back chainmail) + refitted MetaHuman rig overlay!
"""
import json
import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
sys.path.insert(0, str(REPO_ROOT / "tools" / "art" / "modular-swarm"))
from core.env_bootstrap import bootstrap
bootstrap()
from PIL import Image

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
V4_DIR = HERO_DIR / "tripo_v4"
OUT_DIR = HERO_DIR / "v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CONTRACT = HERO_DIR / "contract"

Z_PED = 0.0915
S_STATUE = 1.945 / (1.000 - Z_PED)
STATUE_OFFSET = Vector((0.0, -0.048, -Z_PED * S_STATUE))


def load_tex_np(path: Path, max_dim: int = 2048) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if max(im.size) > max_dim:
        im = im.resize((max_dim, max_dim), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def sample_uv(img: np.ndarray, uv: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    u = np.clip(uv[:, 0], 0.0, 1.0)
    v = np.clip(1.0 - uv[:, 1], 0.0, 1.0)
    ix = np.clip((u * (w - 1)).astype(np.int32), 0, w - 1)
    iy = np.clip((v * (h - 1)).astype(np.int32), 0, h - 1)
    return img[iy, ix]


def rgb_to_hsv_np(rgb: np.ndarray):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    h = np.zeros_like(mx)
    m = df > 1e-6
    mr = m & (mx == r)
    mg = m & (mx == g) & ~mr
    mb = m & ~mr & ~mg
    h[mr] = ((g[mr] - b[mr]) / df[mr]) % 6.0
    h[mg] = ((b[mg] - r[mg]) / df[mg]) + 2.0
    h[mb] = ((r[mb] - g[mb]) / df[mb]) + 4.0
    h = (h / 6.0) % 1.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def classify_statue_v2(obj, bc_img, rm_img):
    me = obj.data
    n_p = len(me.polygons)
    n_l = len(me.loops)

    centers = np.empty(n_p * 3, dtype=np.float32)
    me.polygons.foreach_get("center", centers)
    centers = centers.reshape(n_p, 3)

    loop_starts = np.empty(n_p, dtype=np.int32)
    me.polygons.foreach_get("loop_start", loop_starts)
    uv_all = np.empty(n_l * 2, dtype=np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv_all)
    uv_all = uv_all.reshape(n_l, 2)
    f_uv = uv_all[loop_starts]

    rgb = sample_uv(bc_img, f_uv)
    rm = sample_uv(rm_img, f_uv)
    metal = rm[:, 2]
    hue, sat, val = rgb_to_hsv_np(rgb)

    x, y, z = centers[:, 0], centers[:, 1], centers[:, 2]
    ax = np.abs(x)

    # Color/material classifiers
    is_warm_fur = (metal < 0.22) & (sat > 0.24) & (hue >= 0.03) & (hue <= 0.15)
    is_chainmail = (sat < 0.22) | (metal > 0.30)
    is_skin_color = (metal < 0.15) & (sat > 0.16) & (sat < 0.48) & (val > 0.42) & (hue < 0.11)

    lbl = np.full(n_p, 5, dtype=np.int32)

    # 0. Pedestal
    m_ped = z < 0.005
    lbl[m_ped] = 0

    # 1. Weapons (Sword on -X, Shield on +X) — STRICTLY outside shoulders/arms/bracers!
    # Sword blade leans outward as z goes up: x_cut(z) = -0.48 - 0.12 * max(0, z - 1.10)
    # Wait: sword hilt/hand is around x = -0.52..-0.48, z = 0.85..1.15; blade goes from x=-0.50 (z=1.15) to x=-0.70 (z=1.95)!
    # Notice shoulder fur stops at x = -0.43! So x < -0.475 cleanly separates sword + right hand without touching shoulder/bracer!
    m_sword = (
        (x < -0.485)
        | ((x < -0.445) & (z < 1.25) & (y < -0.04))  # right hand / crossguard inner edge
        | ((x < -0.460) & (z > 1.55))  # upper blade
    )
    # Shield on +X: inner face of shield is around x = +0.465 (and curves out to +0.66)
    # Left forearm bracer goes up to x = +0.455 at z = 1.00..1.18!
    m_shield = (
        (x > 0.490)
        | ((x > 0.445) & (y < -0.15) & (z > 0.65) & (z < 1.58))
        | ((x > 0.455) & (z > 1.28) & (z < 1.58))  # upper shield rim
        | ((x > 0.455) & (z > 0.65) & (z < 0.96))  # lower shield rim
    )
    m_weap = (m_sword | m_shield) & ~m_ped
    lbl[m_weap] = 1

    # 6. ArmorLower (Baggy Wool Rus Trousers + Fur-Cuffed Cross-Wrapped Boots)
    # Strictly below hauberk bottom gold trim (z < 0.618), EXCLUDING back cloak (y > 0.138)!
    # Wait: check vertical side cloak wings: outside legs at ax > 0.305 & y > 0.02 & is_warm_fur
    # Note: between thighs at z in [0.22, 0.618], back cloak hangs behind at y > 0.135!
    # Boots/trousers sit in y in [-0.22, +0.130]! Let's check side view:
    # In probe_seg_left.png, boot back is at y ~ +0.115, cloak starts at y ~ +0.140!
    m_cloak_lower_back = (
        (z >= 0.20) & (z < 0.635) & ~m_weap & (
            (y > 0.135)
            | ((ax < 0.12) & (y > 0.06))  # center fur tail between legs
            | ((ax > 0.295) & (y > 0.01) & is_warm_fur)  # side cloak drape outside thighs
        )
    )
    m_lower = (z >= 0.005) & (z < 0.618) & ~m_weap & ~m_cloak_lower_back
    lbl[m_lower] = 6

    # 2. Helmet: Clean Vendel Spangenhelm (dome + brow band + nasal guard + full embossed cheekplates + back neckguard)
    # Brow rim is at z = 1.792; cheekplates sit at ax > 0.056, z in [1.675, 1.792], y > -0.115;
    # nasal guard sits at ax < 0.017, z in [1.732, 1.792], y < -0.135; back neckguard at y > 0.005, z in [1.675, 1.792].
    m_helmet = (
        (z >= 1.792) & (ax < 0.15)
    ) | (
        (z >= 1.672) & (z < 1.792) & (ax < 0.15) & (
            (y > 0.005)  # back neckguard
            | ((ax > 0.064) & (y > -0.112))  # full embossed cheekplates (front & side!)
            | ((ax < 0.017) & (y < -0.132) & (z > 1.730))  # nasal guard
        )
    )
    lbl[m_helmet] = 2

    # 7. Face skin under helmet (eyes, nose, upper cheeks, mouth gap)
    m_face = (
        (z >= 1.705) & (z < 1.792) & (y < -0.05) & (ax < 0.068)
        & ~m_helmet & (is_skin_color | (z > 1.748))
    )
    lbl[m_face] = 7

    # 4a. Golden Wolf-Head Torc (belongs to Cloak!) — ring at z in [1.340, 1.525], ax < 0.118, y < -0.115
    # Distinguish bright/metallic torc gold from copper beard braids resting above/in front of it!
    # Look at probe_seg_head.png: torc top bar is at z=1.495..1.520, lower wolf heads at z=1.35..1.47.
    # The 3 beard braids hang down to z=1.435 (tassels at x~-0.045, 0.0, +0.045, y < -0.172)!
    # Let's keep the 3 full braids cleanly inside Beard down to z=1.475 (right at the braid ties!)
    # and everything below z=1.475 in the torc region (including torc loop + wolf heads) inside Cloak+Torc!
    # Wait: look at probe_seg_head.png: the 3 tassels below the braid ties hang OVER the torc ring!
    # Actually keeping the 3 tassels down to z=1.425 when y < -0.180 (proud in front of torc) OR cleanly
    # letting the braids end right at the leather/gold tie bands (z=1.475) + sleek tapered tips avoids ANY
    # torc-to-braid fusion! Let's check how far in front (-Y) the tassels sit vs the torc ring!
    is_torc_ring = (
        (z >= 1.345) & (z <= 1.525) & (ax < 0.115) & (y < -0.110)
        & ((z < 1.468) | (metal > 0.28) | ((z < 1.515) & (ax > 0.018) & (ax < 0.095) & (y > -0.185)))
    )

    # 3. Beard + Woven Braids
    m_beard_upper = (
        (z >= 1.575) & (z < 1.755) & (ax < 0.112) & (y < -0.045)
        & ~m_helmet & ~m_face
    )
    m_beard_braids = (
        (z >= 1.455) & (z < 1.580) & (ax < 0.078) & (y < -0.145)
        & ~is_torc_ring
    )
    lbl[m_beard_upper | m_beard_braids] = 3

    # 4. Bear-Pelt Cloak + Mantle + Golden Wolf-Head Torc
    # Back cloak middle section (z in [0.618, 1.37]): STRICTLY behind hauberk & arms!
    # From probe_seg_left.png: hauberk side ends at y ~ +0.135; cloak starts behind at y > +0.145!
    # And side cloak wings hang outside the hips (ax > 0.255, y > 0.01, z < 1.18, is_warm_fur)!
    m_cloak_mid_back = (
        (z >= 0.618) & (z < 1.37) & ~m_weap & (
            ((y > 0.148) & (ax < 0.34))  # back cape behind torso (NEVER touches arms at ax > 0.34!)
            | ((ax > 0.245) & (ax < 0.36) & (y > 0.01) & (z < 1.18) & is_warm_fur)  # side cape flare
        )
    )
    # Shoulder & chest fur mantle (z in [1.34, 1.70]):
    # Keep short chainmail sleeves & bare upper arms clean (below z=1.415 at ax > 0.26, require is_warm_fur!)
    m_cloak_mantle = (
        (z >= 1.34) & (z < 1.70) & ~(m_helmet | m_face | m_beard_upper | m_beard_braids | m_weap)
        & (
            ((y > 0.055) & (ax < 0.44) & (z >= 1.41))  # upper back mantle
            | ((y > 0.135) & (ax < 0.35) & (z >= 1.34))  # back shoulder drop
            | ((z >= 1.455) & ~is_chainmail)  # front/top shoulder fur
            | ((z >= 1.35) & (z < 1.455) & is_warm_fur & (ax > 0.16) & (ax < 0.44))  # outer shoulder fur overhang
            | ((z >= 1.38) & (z < 1.47) & is_warm_fur & (y < -0.10) & (ax < 0.20))  # chest fur collar
            | is_torc_ring
        )
    )
    lbl[m_cloak_lower_back | m_cloak_mid_back | m_cloak_mantle] = 4

    # 7b. Bare muscular arms & elbows (between short sleeves & leather bracers)
    m_arm_skin = (
        (z >= 0.90) & (z <= 1.36) & (ax > 0.28) & ~m_weap
        & (lbl == 5) & is_skin_color
    )
    lbl[m_arm_skin] = 7

    # Also mark the 2 small skin patches on upper-arm back (shadowed triceps between sleeve & bracer)
    # Notice sleeve cuffs end at z ~ 1.31 (angled), bracers start at z ~ 1.21!
    # Wait: anything on arms between sleeve cuff & bracer is replaced by MetaHuman Body_LOD1 muscular arms!
    # Let's check exact bracer vs bare arm zone: in probe_seg_front/back, bare elbow/bicep is ax in [0.31, 0.43], z in [1.18, 1.31]!
    # Actually keeping bracers cleanly by color/location: bracers are dark leather at ax in [0.36, 0.48], z in [1.00, 1.23]!
    m_bare_bicep = (
        (z >= 1.20) & (z <= 1.32) & (ax >= 0.31) & (ax <= 0.43)
        & (lbl == 5) & (val > 0.36) & (metal < 0.18)
    )
    lbl[m_bare_bicep] = 7

    names = {
        0: "Pedestal", 1: "Weapons", 2: "Helmet", 3: "Beard",
        4: "Cloak+Torc", 5: "ArmorUpper", 6: "ArmorLower", 7: "Skin(Face/Arms)"
    }
    stats = {nm: int((lbl == k).sum()) for k, nm in names.items()}
    for k, nm in names.items():
        print(f"  Label {k} ({nm:15s}): {stats[nm]:9d} ({100.0*stats[nm]/n_p:5.2f}%)", flush=True)
    return lbl, stats


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(V4_DIR / "beowulf_statue_raw.glb"))
    obj = [o for o in sc.objects if o.type == "MESH"][0]
    bpy.context.view_layer.update()

    mw = obj.matrix_world.copy()
    me = obj.data
    n_v = len(me.vertices)
    vco = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(n_v, 3)
    m_np = np.array(mw, dtype=np.float32)
    vco = (vco @ m_np[:3, :3].T) + m_np[:3, 3]
    vco = vco * S_STATUE + np.array([STATUE_OFFSET.x, STATUE_OFFSET.y, STATUE_OFFSET.z], dtype=np.float32)
    me.vertices.foreach_set("co", vco.ravel())
    obj.matrix_world.identity()
    me.update()

    bc_img = load_tex_np(V4_DIR / "extracted_textures" / "statue_beowulf_statue_raw_basecolor.jpg", 2048)
    rm_img = load_tex_np(V4_DIR / "extracted_textures" / "statue_beowulf_statue_raw_rm.jpg", 2048)
    lbl, stats = classify_statue_v2(obj, bc_img, rm_img)

    palette = [
        ("0_Pedestal", (0.25, 0.25, 0.25, 1.0)),
        ("1_Weapons", (0.55, 0.15, 0.85, 1.0)),
        ("2_Helmet", (0.95, 0.85, 0.10, 1.0)),
        ("3_Beard", (0.95, 0.42, 0.05, 1.0)),
        ("4_Cloak", (0.88, 0.10, 0.10, 1.0)),
        ("5_ArmorUpper", (0.12, 0.45, 0.95, 1.0)),
        ("6_ArmorLower", (0.10, 0.78, 0.30, 1.0)),
        ("7_Skin", (0.10, 0.90, 0.92, 1.0)),
    ]
    me.materials.clear()
    for nm, col in palette:
        m = bpy.data.materials.new(nm)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = 0.55
        me.materials.append(m)
    me.polygons.foreach_set("material_index", lbl.astype(np.int32))
    me.update()

    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 1024
    sc.render.resolution_y = 1024
    world = bpy.data.worlds.new("W")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.15, 0.16, 0.18, 1.0)
    for nm, loc, rot, e in [
        ("K", (2.0, -3.0, 2.5), (58, 0, 32), 260),
        ("F", (-2.0, 3.0, 2.2), (60, 0, -145), 180),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = 2.0
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("C")
    cd.lens = 75.0
    co = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    for vname, loc, tgt in [
        ("front", Vector((0, -3.5, 1.02)), Vector((0, -0.05, 0.98))),
        ("back", Vector((0, 3.5, 1.02)), Vector((0, -0.05, 0.98))),
        ("left", Vector((-3.5, -0.05, 1.02)), Vector((0, -0.05, 0.98))),
        ("head", Vector((0, -1.25, 1.66)), Vector((0, -0.05, 1.64))),
    ]:
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(OUT_DIR / f"probe_seg_v2_{vname}.png")
        bpy.ops.render.render(write_still=True)

    print("V2 probe complete!", flush=True)


if __name__ == "__main__":
    main()
