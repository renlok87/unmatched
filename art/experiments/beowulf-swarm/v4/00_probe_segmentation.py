"""Fast visual probe of 3D + 8K RGB/HSV + 4K Metallic/Roughness segmentation on
beowulf_statue_raw.glb (4.91M faces) + alignment with beowulf_cloakless_armor.glb & MetaHuman.
Renders 5 color-coded debug views in ~20s so we can verify every cut line visually before voxel fuse!
"""
import json
import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
sys.path.insert(0, str(REPO_ROOT / "tools" / "art" / "modular-swarm"))
from core.env_bootstrap import bootstrap
bootstrap()
from PIL import Image

HERO_DIR = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\beowulf-swarm")
V4_DIR = HERO_DIR / "tripo_v4"
OUT_DIR = HERO_DIR / "v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CONTRACT = HERO_DIR / "contract"

# Normalization transform for beowulf_statue_raw.glb:
# Raw pedestal top = 0.0915, helmet top = 1.000 -> height 1.945m (skull ~1.904m)
# Y shift = -0.048 puts eyes/nose/chest/pelvis dead-center on MetaHuman Y!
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
    s = np.where(mx > 1e-6, df / mx, 0.0)
    return h, s, mx


def classify_statue_faces(obj, bc_img, rm_img):
    me = obj.data
    n_p = len(me.polygons)
    n_l = len(me.loops)

    # Centers & normals in world space (already applied to mesh data!)
    centers = np.empty(n_p * 3, dtype=np.float32)
    normals = np.empty(n_p * 3, dtype=np.float32)
    me.polygons.foreach_get("center", centers)
    me.polygons.foreach_get("normal", normals)
    centers = centers.reshape(n_p, 3)
    normals = normals.reshape(n_p, 3)

    # Face UV from first loop of each polygon (4.91M faces -> 1 loop/face is exact to sub-mm!)
    loop_starts = np.empty(n_p, dtype=np.int32)
    me.polygons.foreach_get("loop_start", loop_starts)
    uv_all = np.empty(n_l * 2, dtype=np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv_all)
    uv_all = uv_all.reshape(n_l, 2)
    f_uv = uv_all[loop_starts]

    rgb = sample_uv(bc_img, f_uv)
    rm = sample_uv(rm_img, f_uv)
    rough = rm[:, 1]
    metal = rm[:, 2]
    hue, sat, val = rgb_to_hsv_np(rgb)

    x, y, z = centers[:, 0], centers[:, 1], centers[:, 2]
    ax = np.abs(x)

    # Labels:
    # 0=Pedestal, 1=Weapons(Sword/Shield), 2=Helmet, 3=Beard+Braids,
    # 4=Cloak+Torc, 5=ArmorUpper(Hauberk+Belt+Baldric+Bracers),
    # 6=ArmorLower(Trousers+Boots), 7=Face/Arms/Hands(Skin)
    lbl = np.full(n_p, 5, dtype=np.int32)

    # 0. Pedestal: below z = 0.004
    m_ped = z < 0.004
    lbl[m_ped] = 0

    # 1. Weapons:
    # Right-side Sword (x < -0.445, or upper blade x < -0.22 & z > 1.38, or pommel/grip)
    # Left-side Shield (x > 0.445, or shield disc x > 0.36 & y in [-0.48, 0.28] & z in [0.68, 1.56])
    # Let's define clean separating planes along wrist/grip!
    # Wait: let's inspect sword/shield exact boundaries
    m_sword = (
        ((x < -0.50) & (z > 0.78))
        | ((x < -0.34) & (z > 1.30))
        | ((x < -0.18) & (z > 1.60))
    )
    m_shield = (
        (x > 0.495)
        | ((x > 0.39) & (y < -0.12) & (z > 0.65) & (z < 1.58))
        | ((x > 0.44) & (z > 0.65) & (z < 1.58))
    )
    lbl[m_sword | m_shield] = 1

    # 6. ArmorLower (Trousers + Boots): z in [0.004, 0.755], outside cloak back!
    # Check cloak back boundary vs boots/trousers:
    # From side render: cloak hangs behind trousers/boots at y > 0.145 (at z=0.45..0.75) and wraps sides at ax > 0.31
    m_lower_zone = (z >= 0.004) & (z < 0.755) & ~(m_sword | m_shield)
    lbl[m_lower_zone] = 6

    # 2. Helmet: z > 1.755 (and cheekguards down to z = 1.675 on sides ax > 0.055 or back y > -0.02)
    # Exclude skin/beard below brow line: front brow line is z ~ 1.785; nasal guard drops to z ~ 1.735 at ax < 0.016
    is_metal_or_grey = (metal > 0.25) | (sat < 0.24)
    m_helmet = (
        (z >= 1.785) & (ax < 0.16)
    ) | (
        (z >= 1.675) & (z < 1.785) & (ax < 0.16) & (
            (y > 0.015)  # back neckguard of helmet
            | ((ax > 0.068) & (y > -0.095) & is_metal_or_grey)  # embossed cheekguards
            | ((ax < 0.016) & (y < -0.115) & (z > 1.730) & is_metal_or_grey)  # nasal guard
        )
    )
    lbl[m_helmet] = 2

    # 7. Face skin (eyes/nose/upper cheeks under helmet, z in [1.70, 1.80], y < -0.05, ax < 0.075, NOT metallic)
    # Skin has higher value & pinkish/peach hue vs darker warm brown fur/beard
    is_skin_color = (metal < 0.15) & (sat > 0.16) & (sat < 0.48) & (val > 0.42) & (hue < 0.11)
    m_face = (z >= 1.695) & (z <= 1.805) & (y < -0.05) & (ax < 0.072) & ~m_helmet & is_skin_color
    lbl[m_face] = 7

    # 3. Beard + Woven Braids: front head/chin/upper chest!
    # Look at align_overlay_head.png: beard starts under nose/cheeks (z ~ 1.73) down to braids resting on torc (z ~ 1.43)
    # Upper beard (z in [1.56, 1.755], ax < 0.115, y < -0.045) + 3 hanging braids (z in [1.41, 1.58], ax < 0.088, y < -0.135)
    # Exclude golden metallic torc (which has higher metal or brighter yellow gold)
    is_torc_gold = (metal > 0.35) & (z < 1.495) & (z > 1.335) & (y < -0.11) & (ax < 0.14)
    m_beard_upper = (
        (z >= 1.575) & (z < 1.755) & (ax < 0.115) & (y < -0.045)
        & ~m_helmet & ~m_face & (metal < 0.30)
    )
    m_beard_braids = (
        (z >= 1.425) & (z < 1.585) & (ax < 0.082) & (y < -0.142)
        & ~is_torc_gold & (metal < 0.25)
    )
    lbl[m_beard_upper | m_beard_braids] = 3

    # 4. Cloak + Bear-Pelt Mantle + Golden Wolf Torc:
    # Let's detect bear fur color/material: warm brown matte (metal < 0.18, sat > 0.25, val < 0.62, hue in [0.04, 0.14])
    is_warm_fur = (metal < 0.20) & (sat > 0.24) & (hue >= 0.03) & (hue <= 0.15)
    is_chainmail = (sat < 0.22) | (metal > 0.32)

    # A) Back cloak drape: behind hauberk & trousers (z in [0.22, 1.70])
    # Check side silhouette: at z < 0.75 cloak is behind trousers (y > 0.105) or hanging down sides behind thighs (ax > 0.28 & y > -0.04)
    # At z in [0.75, 1.36] cloak is behind torso (y > 0.125) or wrapping outside torso hips (ax > 0.255 & y > -0.02 & is_warm_fur)
    m_cloak_back_low = (z >= 0.20) & (z < 0.76) & (
        (y > 0.105) | ((ax > 0.275) & (y > -0.05) & is_warm_fur)
    ) & ~(m_sword | m_shield)
    m_cloak_back_mid = (z >= 0.76) & (z < 1.37) & (
        (y > 0.125) | ((ax > 0.245) & (y > -0.02) & is_warm_fur & (z < 1.24))
    ) & ~(m_sword | m_shield)
    # B) Shoulder & chest bear-pelt mantle: z in [1.34, 1.70], NOT helmet/beard/face/weapons,
    #    where it is warm fur OR back upper shoulders (y > 0.03) OR torc!
    #    Below z = 1.46 on front chest (y < 0.02), only warm fur + torc (NOT grey chainmail!)
    m_cloak_shoulders = (
        (z >= 1.34) & (z < 1.70) & ~(m_helmet | m_face | m_beard_upper | m_beard_braids | m_sword | m_shield)
        & (
            (y > 0.05)  # entire upper back mantle
            | ((z >= 1.455) & ~is_chainmail)  # thick front/top shoulder fur
            | ((z >= 1.35) & (z < 1.455) & is_warm_fur & (ax > 0.16))  # outer shoulder fur overhang
            | ((z >= 1.38) & (z < 1.47) & is_warm_fur & (y < -0.10) & (ax < 0.20))  # chest fur under collar
            | is_torc_gold  # wolf-head torc belongs to Cloak!
        )
    )
    lbl[m_cloak_back_low | m_cloak_back_mid | m_cloak_shoulders] = 4

    # 7b. Bare muscular upper arms & elbows & hands (between sleeves z~1.34 and bracers z~1.24, plus hands)
    # Note: let's mark skin on arms/hands as 7 so ArmorUpper excludes skin!
    m_arm_skin = (
        (z >= 0.85) & (z <= 1.36) & (ax > 0.27) & ~(m_sword | m_shield)
        & (lbl == 5) & is_skin_color
    )
    lbl[m_arm_skin] = 7

    # Print statistics
    names = {
        0: "Pedestal", 1: "Weapons", 2: "Helmet", 3: "Beard",
        4: "Cloak+Torc", 5: "ArmorUpper", 6: "ArmorLower", 7: "Skin(Face/Arms)"
    }
    stats = {}
    for k, nm in names.items():
        cnt = int((lbl == k).sum())
        stats[nm] = cnt
        print(f"  Label {k} ({nm:15s}): {cnt:9d} faces ({100.0*cnt/n_p:5.2f}%)", flush=True)
    return lbl, stats


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(V4_DIR / "beowulf_statue_raw.glb"))
    obj = [o for o in sc.objects if o.type == "MESH"][0]
    bpy.context.view_layer.update()

    # Apply normalization transform straight to mesh vertices so center/normal are exact world space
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

    lbl, stats = classify_statue_faces(obj, bc_img, rm_img)

    # Assign 8 debug colors as material slots for instant EEVEE visualization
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

    # Setup EEVEE render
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
        ("right", Vector((3.5, -0.05, 1.02)), Vector((0, -0.05, 0.98))),
        ("left", Vector((-3.5, -0.05, 1.02)), Vector((0, -0.05, 0.98))),
        ("head", Vector((0, -1.25, 1.66)), Vector((0, -0.05, 1.64))),
    ]:
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(OUT_DIR / f"probe_seg_{vname}.png")
        bpy.ops.render.render(write_still=True)

    (OUT_DIR / "probe_seg_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("Probe complete!", flush=True)


if __name__ == "__main__":
    main()
