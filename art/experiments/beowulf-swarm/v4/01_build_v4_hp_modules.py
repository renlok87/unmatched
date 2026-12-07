"""Step 1 (V4 Zero-Blur): Refit MetaHuman base pose to Beowulf's heroic wide stance & A-pose arms,
segment & extract 1:1 High-Poly sculpt modules from our 4.91M-poly 8K Tripo GLBs
(beowulf_statue_raw.glb + beowulf_cloakless_armor.glb + torc_tripo.glb), build sculpted slicked-back
copper Viking crown hair (HP_HairCrown) matching neutral_face_front.png, fuse watertight shells with
Zero-Blur BVH shrinkwrap, and render a 6-panel verification sheet BEFORE QuadriFlow & 4K baking!

Outputs:
  - art/experiments/beowulf-swarm/v4/v4_metahuman_refit.blend
  - art/experiments/beowulf-swarm/v4/v4_hp_modules.blend
  - art/experiments/beowulf-swarm/v4/verify_01_hp_modules.png
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
POLISH_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
for p in (str(SWARM_ROOT), str(POLISH_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from core.env_bootstrap import bootstrap  # noqa: E402
bootstrap()
from PIL import Image, ImageDraw  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

HERO_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm"
TRIPO_DIR = HERO_DIR / "tripo_v4"
OUT_DIR = HERO_DIR / "v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PARTS = HERO_DIR / "parts"

# Exact normalized hero coordinates (boots sole Z = 0.000, helmet crown Z = 1.945)
Z_PED = 0.0915
S_STATUE = 1.945 / (1.000 - Z_PED)
STATUE_OFFSET = Vector((0.0, -0.048, -Z_PED * S_STATUE))

# Cloakless armor aligned cleanly over BOTH front upper-chest collar AND full 360° back chainmail!
S_CLOAKLESS = (2.06, 2.24, 1.80)
OFF_CLOAKLESS = (0.0, 0.004, -0.020)


def apply_transform_verts(obj: bpy.types.Object, scale_xyz, offset_xyz) -> None:
    mw = obj.matrix_world.copy()
    me = obj.data
    n_v = len(me.vertices)
    vco = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(n_v, 3)
    m_np = np.array(mw, dtype=np.float32)
    vco = (vco @ m_np[:3, :3].T) + m_np[:3, 3]
    vco = vco * np.array(scale_xyz, dtype=np.float32) + np.array(offset_xyz, dtype=np.float32)
    me.vertices.foreach_set("co", vco.ravel())
    obj.matrix_world.identity()
    me.update()


def set_bone_world_rot(arm_obj, bone_name, axis_vec, deg):
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.rotation_mode = "QUATERNION"
    m_rest = arm_obj.data.bones[bone_name].matrix_local.to_3x3().normalized()
    r_world = Matrix.Rotation(math.radians(deg), 3, Vector(axis_vec).normalized())
    r_local = m_rest.inverted() @ r_world @ m_rest
    pb.rotation_quaternion = (r_local.to_quaternion() @ pb.rotation_quaternion).normalized()


def build_refitted_metahuman_base() -> Path:
    """Refit MetaHuman ARM_Hero_Master + SK_BodyFace + Eyes/Lashes to Beowulf's heroic wide stance
    (thigh +-8.2 deg, foot flat) and relaxed statue A-pose arms (upperarm +-4.5 deg, lowerarm Z +-10 deg).
    Head/eyes/lashes stay 100% unchanged!"""
    print("=== [1/7] Refitting MetaHuman base pose to heroic stance & statue arms ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(PARTS / "BodyFace" / "export" / "BodyFace.blend"))
    sc = bpy.context.scene
    arm = bpy.data.objects["ARM_Hero_Master"]
    deform_objs = [o for o in sc.objects if o.type == "MESH"]

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)

    # Wide heroic Viking stance (ankles at +-0.26m matching beowulf-front.png)
    set_bone_world_rot(arm, "thigh_l", (0, 1, 0), -8.2)
    set_bone_world_rot(arm, "foot_l", (0, 1, 0), +8.2)
    set_bone_world_rot(arm, "thigh_r", (0, 1, 0), +8.2)
    set_bone_world_rot(arm, "foot_r", (0, 1, 0), -8.2)

    # Relaxed statue A-pose arms: lowers wrists gently dead-center into short sleeves & forearm bracers!
    set_bone_world_rot(arm, "upperarm_l", (0, 1, 0), +4.8)
    set_bone_world_rot(arm, "lowerarm_l", (0, 0, 1), -11.5)
    set_bone_world_rot(arm, "upperarm_r", (0, 1, 0), -4.8)
    set_bone_world_rot(arm, "lowerarm_r", (0, 0, 1), +11.5)

    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

    for o in deform_objs:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        for m in [mod for mod in o.modifiers if mod.type == "ARMATURE"]:
            bpy.ops.object.modifier_apply(modifier=m.name)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Ground soles cleanly to Z = 0.000
    body = bpy.data.objects["SK_BodyFace"]
    min_z = min((body.matrix_world @ v.co).z for v in body.data.vertices)
    if abs(min_z) > 1e-4:
        dz = -min_z
        for o in deform_objs:
            for v in o.data.vertices:
                v.co.z += dz
            o.data.update()
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for eb in arm.data.edit_bones:
            if eb.name != "root":
                eb.head.z += dz
                eb.tail.z += dz
        bpy.ops.object.mode_set(mode="OBJECT")

    for o in deform_objs:
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm

    # Print key refit bone heads
    for bn in ("head", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "foot_l"):
        p = arm.data.bones[bn].head_local
        print(f"  Bone {bn:12s}: ({p.x:+.4f}, {p.y:+.4f}, {p.z:+.4f})", flush=True)

    out_p = OUT_DIR / "v4_metahuman_refit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_p))
    return out_p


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


def extract_faces_preserving_uv_and_mat(
    src_obj: bpy.types.Object,
    face_mask: np.ndarray,
    name: str,
    collection: bpy.types.Collection,
    keep_largest_n: Optional[int] = None,
) -> bpy.types.Object:
    """Fast extraction of a boolean-masked subset of polygons from a 4.91M-face mesh while
    100% preserving UVMap and original 8K Tripo material slots!"""
    t0 = time.time()
    dup_me = src_obj.data.copy()
    dup_me.name = f"{name}_me"
    obj = bpy.data.objects.new(name, dup_me)
    obj.matrix_world = src_obj.matrix_world.copy()
    collection.objects.link(obj)

    bm = bmesh.new()
    bm.from_mesh(dup_me)
    bm.faces.ensure_lookup_table()
    del_faces = [bm.faces[i] for i in range(len(bm.faces)) if not face_mask[i]]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    bm.verts.ensure_lookup_table()
    # Delete loose verts/edges
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    bm.normal_update()
    bm.to_mesh(dup_me)
    bm.free()
    dup_me.update()

    # 1. Keep ALL UV-split islands intact (glTF splits mesh along UV seams! Never drop UV islands with keep_largest_shells!)
    # Only drop tiny micro-speckles (< 150 faces) if requested after welding a temporary topology check.
    print(
        f"  [Extract] {name:26s}: {len(obj.data.polygons):8d} faces ({time.time() - t0:.1f}s)",
        flush=True,
    )
    return obj


def join_preserving_materials_and_uv(objs: List[bpy.types.Object], name: str, col: bpy.types.Collection) -> bpy.types.Object:
    """Join copies of textured meshes using Blender's native bpy.ops.object.join so every UVMap
    and material slot (including different 8K Tripo textures!) is 100% preserved."""
    copies = []
    for o in objs:
        c_me = o.data.copy()
        c_ob = bpy.data.objects.new(f"_tmp_j_{o.name}", c_me)
        c_ob.matrix_world = o.matrix_world.copy()
        col.objects.link(c_ob)
        # Ensure active UV is named UVMap
        if len(c_me.uv_layers) > 0:
            c_me.uv_layers[0].name = "UVMap"
        copies.append(c_ob)

    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    res = copies[0]
    res.name = name
    res.data.name = name
    return res


def push_mesh_clear_of_bvh(
    obj: bpy.types.Object,
    bvh: BVHTree,
    clearance: float = 0.006,
    max_search: float = 0.045,
    pred_fn: Optional[Callable[[Vector], bool]] = None,
) -> int:
    """Push any vertex of `obj` that lies inside or closer than `clearance` to `bvh` outward along bvh normal."""
    me = obj.data
    n_pushed = 0
    for v in me.vertices:
        p = v.co
        if pred_fn is not None and not pred_fn(p):
            continue
        loc, nrm, _, dist = bvh.find_nearest(p, max_search)
        if loc is None:
            continue
        signed = (p - loc).dot(nrm)
        if signed < clearance:
            v.co = loc + nrm * clearance
            n_pushed += 1
    if n_pushed:
        me.update()
    return n_pushed


def build_bvh_from_obj(obj: bpy.types.Object) -> Tuple[BVHTree, bmesh.types.BMesh]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    return bvh, bm


def build_sculpted_viking_hair_crown(col_hp: bpy.types.Collection, hp_head: bpy.types.Object) -> bpy.types.Object:
    """Build volumetric sculpted slicked-back copper Viking crown hair (for BareChampion Skin 3)
    matching neutral_face_front.png's exact hairstyle:
      - Every point snapped DIRECTLY onto MetaHuman skull BVH surface + controlled organic hair thickness
        (6mm feathered hairline -> 22mm sculpted swept crown volume -> 10mm tapered sides/temples -> 12mm nape)
      - ZERO floating pompadour shelf, ZERO spiky flat cards, ZERO Lego bowl!"""
    print("=== [6/7] Building skull-hugged sculpted slicked-back Viking crown hair (HP_HairCrown) ===", flush=True)
    bvh_h, bm_h = build_bvh_from_obj(hp_head)

    # Measure exact MetaHuman head center & top crown Z
    h_vs = [v.co for v in hp_head.data.vertices]
    z_crown = max(v.z for v in h_vs)
    sc = Vector((0.0, -0.025, z_crown - 0.112))  # exact skull core center (~1.79m)
    bm = bmesh.new()

    def _snap_to_skull(ray_dir: Vector, lift: float, origin: Optional[Vector] = None) -> Vector:
        """Cast outward ray from skull center to find exact skull surface point, then offset outward by `lift`."""
        org = origin if origin is not None else sc
        d = ray_dir.normalized()
        # Find nearest surface along ray (ray_cast from outside inward avoids hitting inner mouth/eye sockets!)
        p_out = org + d * 0.25
        loc, nrm, _, dist = bvh_h.ray_cast(p_out, -d, 0.30)
        if loc is not None:
            return loc + nrm.normalized() * lift
        loc2, nrm2, _, _ = bvh_h.find_nearest(org + d * 0.10, 0.15)
        if loc2 is not None:
            return loc2 + nrm2.normalized() * lift
        return org + d * (0.095 + lift)

    def _add_lock(pts: List[Vector], hws: List[float], ths: List[float], segs: int = 8):
        n_p = len(pts)
        if n_p < 2:
            return
        rings = []
        for k, (pt, hw, th) in enumerate(zip(pts, hws, ths)):
            tang = pts[min(n_p - 1, k + 1)] - pts[max(0, k - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((0, 1, 0))
            rad = pt - Vector((0.0, sc.y, min(sc.z - 0.015, pt.z)))
            rad = rad - tang * rad.dot(tang)
            rad = rad.normalized() if rad.length > 1e-5 else Vector((0, 0, 1))
            side = tang.cross(rad).normalized()
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * j / float(segs)
                ca, sa = math.cos(a), math.sin(a)
                groove = 1.0 - 0.24 * math.exp(-((ca / 0.25) ** 2)) if sa > 0.1 else 1.0
                ring.append(bm.verts.new(pt + side * (ca * hw) + rad * (sa * th * groove)))
            rings.append(ring)
        for k in range(n_p - 1):
            for j in range(segs):
                nj = (j + 1) % segs
                bm.faces.new((rings[k][j], rings[k][nj], rings[k + 1][nj], rings[k + 1][j]))
        v0 = bm.verts.new(pts[0] - (pts[1] - pts[0]).normalized() * (ths[0] * 0.4))
        v1 = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * (ths[-1] * 0.8))
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((rings[0][nj], rings[0][j], v0))
            bm.faces.new((rings[-1][j], rings[-1][nj], v1))

    # 1. Tight skull-hugging inner hair scalp base (feathered smoothly to 0mm at hairline -> ZERO stepped plastic forehead rim!)
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        p_surf = _snap_to_skull(d, 0.002)
        ax = abs(p_surf.x)
        # Recessed inner scalp seal sits 16mm BEHIND the front hairline so ONLY crisp sculpted locks form the hairline!
        hl_z = (
            (z_crown - 0.052)
            - 0.004 * math.exp(-((ax / 0.024) ** 2))
            + 0.005 * math.exp(-(((ax - 0.044) / 0.024) ** 2))
            - 0.045 * mcb.smoothstep(0.055, 0.082, ax)
        )
        in_front = p_surf.y < 0.015
        nape_z = z_crown - 0.245 + 0.050 * (1.0 - mcb.smoothstep(-0.01, 0.06, p_surf.y))
        in_ear = (ax > 0.068) and (-0.038 < p_surf.y < 0.020) and ((z_crown - 0.174) < p_surf.z < (z_crown - 0.098))
        if (in_front and p_surf.z < hl_z) or (p_surf.z < nape_z) or in_ear:
            v.co = p_surf.lerp(sc + Vector((0.0, 0.015, -0.015)), 0.35)
        else:
            feath = mcb.smoothstep(hl_z, hl_z + 0.025, p_surf.z) if in_front else 1.0
            lift = 0.001 + 0.005 * feath
            v.co = _snap_to_skull(d, lift)

    # 2. Deeply Sculpted Swept-Back Copper Viking Locks (locks themselves form 100% of hairline & crown silhouette!)
    rng = np.random.default_rng(45)

    # Tier A (2 overlapping layers): Deeply sculpted wavy locks starting right AT forehead hairline (th_start=27 deg!) sweeping up & back!
    for tier, (n_locks, hw0, th0, lift_peak, wave_amp) in enumerate((
        (30, 0.0125, 0.0095, 0.014, 0.0065),
        (36, 0.0095, 0.0082, 0.022, 0.0095),
    )):
        for i in range(n_locks):
            u = -1.0 + 2.0 * (i + 0.5) / float(n_locks)
            az0 = math.radians(u * 62.0)
            ph = float(rng.uniform(0, 6.28))
            sweep_x = 0.24 * (1.0 - 0.30 * abs(u)) * (1.0 if u > -0.28 else -0.60)
            pts, hws, ths = [], [], []
            for k in range(18):
                t = k / 17.0
                # Organic irregular curved hairline (subtle widow's peak at u=0, gentle temple arch, drops at sides!)
                hl_var = 4.5 * math.exp(-((u / 0.25) ** 2)) - 5.0 * math.exp(-(((abs(u) - 0.55) / 0.25) ** 2))
                th_start = math.radians(31.0 - hl_var + 10.0 * (abs(u) ** 1.6)) + math.radians(float(rng.uniform(-3.0, 3.0)))
                th_end = math.radians(218.0 - 14.0 * abs(u))
                theta = th_start + (th_end - th_start) * t
                lat_x = math.sin(az0) * (0.86 + 0.14 * math.sin(t * math.pi)) + sweep_x * math.sin(t * math.pi * 0.9) * mcb.smoothstep(0.03, 0.45, t)
                lat_x += (wave_amp / 0.10) * math.sin(t * 9.0 + ph) * mcb.smoothstep(0.06, 0.88, t)
                lat_x = max(-0.92, min(0.92, lat_x))
                horiz = math.sqrt(max(0.04, 1.0 - lat_x * lat_x))
                dy = -math.cos(theta) * horiz
                dz = math.sin(theta) * horiz
                d_vec = Vector((lat_x, dy, dz)).normalized()

                root_t = mcb.smoothstep(0.0, 0.16, t)
                tip_t = 1.0 - 0.42 * mcb.smoothstep(0.70, 1.0, t)
                crest_boost = math.sin(min(1.0, t * 1.15) * math.pi)
                lift = -0.002 + (lift_peak * (0.45 + 0.55 * crest_boost)) * root_t * tip_t
                p = _snap_to_skull(d_vec, lift)
                pts.append(p)
                taper = (0.28 + 0.72 * mcb.smoothstep(0.0, 0.14, t)) * (1.0 - 0.58 * mcb.smoothstep(0.72, 1.0, t))
                hws.append(hw0 * taper)
                ths.append(th0 * taper)
            _add_lock(pts, hws, ths, segs=8)

    # Tier B: Sleek Swept-Back Side, Temple & Sideburn-into-Beard Locks (ZERO gap between hair & beard!)
    for side_s in (-1.0, 1.0):
        for i in range(22):
            frac = i / 21.0
            ph = float(rng.uniform(0, 6.28))
            pts, hws, ths = [], [], []
            for k in range(14):
                t = k / 13.0
                az_ang = math.radians(48.0 + 122.0 * t)
                el_start = math.radians(30.0 - 46.0 * frac)
                el_end = math.radians(-16.0 - 30.0 * (1.0 - frac))
                ear_arch = math.radians(15.0) * math.exp(-(((t - 0.34) / 0.19) ** 2)) * mcb.smoothstep(0.30, 0.90, frac)
                el = el_start + (el_end - el_start) * (t ** 1.15) + ear_arch + math.radians(3.0) * math.sin(t * 7.0 + ph)
                dx = side_s * math.sin(az_ang) * math.cos(el)
                dy = -math.cos(az_ang) * math.cos(el)
                dz = math.sin(el)
                d_vec = Vector((dx, dy, dz)).normalized()
                lift = -0.001 + (0.011 - 0.003 * frac) * mcb.smoothstep(0.0, 0.20, t) * (1.0 - 0.35 * mcb.smoothstep(0.70, 1.0, t))
                p = _snap_to_skull(d_vec, lift)
                pts.append(p)
                taper = (0.35 + 0.65 * mcb.smoothstep(0.0, 0.16, t)) * (1.0 - 0.60 * mcb.smoothstep(0.70, 1.0, t))
                hws.append(0.0092 * taper)
                ths.append(0.0054 * taper)
            _add_lock(pts, hws, ths, segs=8)

        # 5 sculpted sideburn transition locks sweeping down in front of ears straight INTO the upper beard!
        for j in range(5):
            fj = j / 4.0
            pts, hws, ths = [], [], []
            for k in range(8):
                t = k / 7.0
                az_ang = math.radians(58.0 + 14.0 * fj - 6.0 * t)
                el = math.radians(-8.0 - 32.0 * t)
                dx = side_s * math.sin(az_ang) * math.cos(el)
                dy = -math.cos(az_ang) * math.cos(el)
                dz = math.sin(el)
                p = _snap_to_skull(Vector((dx, dy, dz)).normalized(), 0.003 + 0.004 * math.sin(t * math.pi))
                pts.append(p)
                hws.append(0.0075 * (0.5 + 0.5 * math.sin(t * math.pi)))
                ths.append(0.0045 * (0.5 + 0.5 * math.sin(t * math.pi)))
            _add_lock(pts, hws, ths, segs=6)

    # Tier C: Layered Lower Back / Nape Locks (sealing occiput smoothly down to hairline above collar!)
    for i in range(26):
        u = -1.0 + 2.0 * (i + 0.5) / 26.0
        ph = float(rng.uniform(0, 6.28))
        pts, hws, ths = [], [], []
        for k in range(12):
            t = k / 11.0
            az_ang = math.radians(180.0 - u * 56.0 * (1.0 - 0.18 * t)) + math.radians(3.5) * math.sin(t * 6.0 + ph)
            el = math.radians(12.0 - 54.0 * t)
            dx = math.sin(az_ang) * math.cos(el)
            dy = -math.cos(az_ang) * math.cos(el)
            dz = math.sin(el)
            d_vec = Vector((dx, dy, dz)).normalized()
            lift = 0.006 + 0.007 * (1.0 - t)
            p = _snap_to_skull(d_vec, lift)
            pts.append(p)
            taper = 1.0 - 0.58 * mcb.smoothstep(0.55, 1.0, t)
            hws.append(0.0105 * taper)
            ths.append(0.0058 * taper)
        _add_lock(pts, hws, ths, segs=8)

    bm.normal_update()
    raw_crown = mcb.new_mesh_obj("_raw_hair_crown", bm, col_hp, smooth=True)
    bm_h.free()

    hp_crown = mcb.watertight_voxel_fuse(
        [raw_crown],
        "HP_HairCrown",
        col_hp,
        voxel_size=0.0012,
        smooth_iters=0,
        shrinkwrap_src=raw_crown,
        shrinkwrap_max_dist=0.005,
        keep_shells=1,
        auto_solidify_open=False,
    )
    bpy.data.objects.remove(raw_crown, do_unlink=True)
    print(f"  HP_HairCrown built: {len(hp_crown.data.polygons):,} faces", flush=True)
    return hp_crown


def main():
    t_all = time.time()
    mh_blend = build_refitted_metahuman_base()

    # Open refitted MetaHuman blend so SK_BodyFace & ARM_Hero_Master are right in scene for clearance checks!
    bpy.ops.wm.open_mainfile(filepath=str(mh_blend))
    sc = bpy.context.scene
    body_obj = bpy.data.objects["SK_BodyFace"]
    arm_obj = bpy.data.objects["ARM_Hero_Master"]

    col_src = mcb.ensure_collection("COL_BAKE_SRC")
    col_hp = mcb.ensure_collection("COL_HP")

    # Build BVH of MetaHuman Head (z > 1.56) and Full Body for exact clearance guards
    bvh_body, bm_body = build_bvh_from_obj(body_obj)

    # Extract head-only copy of MetaHuman for clean head-only BVH
    bm_ho = bmesh.new()
    bm_ho.from_mesh(body_obj.data)
    bm_ho.transform(body_obj.matrix_world)
    bmesh.ops.delete(bm_ho, geom=[v for v in bm_ho.verts if v.co.z < 1.55], context="VERTS")
    bm_ho.normal_update()
    hp_head_ref = mcb.new_mesh_obj("_tmp_mh_head", bm_ho, col_src, smooth=True)
    bvh_head, bm_head = build_bvh_from_obj(hp_head_ref)

    print("=== [2/7] Importing 4.91M-poly 8K Tripo sources ===", flush=True)
    # 1. Statue 8K
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "beowulf_statue_raw.glb"))
    statue = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    statue.name = "SRC_Statue_8K"
    bpy.context.view_layer.update()
    apply_transform_verts(statue, (S_STATUE, S_STATUE, S_STATUE), STATUE_OFFSET)
    for c in list(statue.users_collection):
        c.objects.unlink(statue)
    col_src.objects.link(statue)

    # 2. Cloakless Armor 8K
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / "beowulf_cloakless_armor.glb"))
    cloakless = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    cloakless.name = "SRC_Cloakless_8K"
    bpy.context.view_layer.update()
    apply_transform_verts(cloakless, S_CLOAKLESS, OFF_CLOAKLESS)
    for c in list(cloakless.users_collection):
        c.objects.unlink(cloakless)
    col_src.objects.link(cloakless)

    # 3. Isolated Golden Wolf-Head Torc 8K (clean, zero braids fused!)
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(PARTS / "Cloak" / "source" / "torc_tripo.glb"))
    torc = [o for o in sc.objects if o not in before and o.type == "MESH"][0]
    torc.name = "SRC_Torc_8K"
    bpy.context.view_layer.update()
    # Raw torc size is [1.0, 0.16, 1.0], mid=(0,0,0.498) -> orient flat against chest fur collar at z=1.425, y=-0.185!
    # Check torc orientation: raw torc lies in X-Z plane (thin along Y=0.16) -> scale ~0.185m diameter, tilt ~22 deg back along chest!
    tb = [torc.matrix_world @ Vector(c) for c in torc.bound_box]
    tmid = Vector((
        0.5 * (min(v.x for v in tb) + max(v.x for v in tb)),
        0.5 * (min(v.y for v in tb) + max(v.y for v in tb)),
        0.5 * (min(v.z for v in tb) + max(v.z for v in tb)),
    ))
    me_t = torc.data
    n_vt = len(me_t.vertices)
    vt = np.empty(n_vt * 3, dtype=np.float32)
    me_t.vertices.foreach_get("co", vt)
    vt = vt.reshape(n_vt, 3)
    mw_t = np.array(torc.matrix_world, dtype=np.float32)
    vt = (vt @ mw_t[:3, :3].T) + mw_t[:3, 3]
    vt -= np.array([tmid.x, tmid.y, tmid.z], dtype=np.float32)
    # Scale to 19.5cm outer width matching statue torc, tilt 16 deg backward around X to hug upper chest fur!
    rot_t = np.array(Matrix.Rotation(math.radians(-16.0), 3, "X"), dtype=np.float32)
    vt = (vt * 0.195) @ rot_t.T + np.array([0.008, -0.205, 1.445], dtype=np.float32)
    me_t.vertices.foreach_set("co", vt.ravel())
    torc.matrix_world.identity()
    me_t.update()
    for c in list(torc.users_collection):
        c.objects.unlink(torc)
    col_src.objects.link(torc)

    print("=== [3/7] Classifying 4.91M statue faces with refined 3D + 8K PBR masks ===", flush=True)
    bc_img = load_tex_np(TRIPO_DIR / "extracted_textures" / "statue_beowulf_statue_raw_basecolor.jpg", 2048)
    rm_img = load_tex_np(TRIPO_DIR / "extracted_textures" / "statue_beowulf_statue_raw_rm.jpg", 2048)

    me = statue.data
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

    is_warm_fur = (metal < 0.22) & (sat > 0.24) & (hue >= 0.03) & (hue <= 0.15)
    is_chainmail = (sat < 0.22) | (metal > 0.30)
    is_skin_color = (metal < 0.15) & (sat > 0.16) & (sat < 0.48) & (val > 0.42) & (hue < 0.11)

    m_ped = z < 0.005
    m_sword = (
        (x < -0.485)
        | ((x < -0.445) & (z < 1.25) & (y < -0.04))
        | ((x < -0.460) & (z > 1.55))
    )
    m_shield = (
        (x > 0.490)
        | ((x > 0.445) & (y < -0.15) & (z > 0.65) & (z < 1.58))
        | ((x > 0.455) & (z > 1.28) & (z < 1.58))
        | ((x > 0.455) & (z > 0.65) & (z < 0.96))
    )
    m_weap = (m_sword | m_shield) & ~m_ped

    # 1. Helmet (clean Vendel dome + brow band + nasal guard + full cheekguards + back neckguard, NO beard hair behind!)
    m_helmet = (
        (z >= 1.792) & (ax < 0.15)
    ) | (
        (z >= 1.685) & (z < 1.792) & (ax < 0.15) & (
            ((y > 0.008) & (z >= 1.695))  # clean back neckguard
            | ((ax > 0.064) & (y > -0.112) & (y < 0.025) & ((sat < 0.32) | (metal > 0.18) | (z >= 1.725)))  # solid cheekplates
            | ((ax < 0.017) & (y < -0.132) & (z > 1.730))  # nasal guard
        )
    )

    # 2. Face skin under helmet
    m_face = (
        (z >= 1.705) & (z < 1.792) & (y < -0.05) & (ax < 0.068)
        & ~m_helmet & (is_skin_color | (z > 1.748))
    )

    # 3. Beard + 3 Full Woven Braids (down to z=1.425 in front of chest, cleanly excluding torc below z=1.45)
    # Keep entire voluminous beard + mustache + 3 braids + tassels!
    m_beard = (
        (
            (z >= 1.575) & (z < 1.755) & (ax < 0.112) & (y < -0.045)
            & ~m_helmet & ~m_face
        )
        | (
            (z >= 1.460) & (z < 1.580) & (ax < 0.078) & (y < -0.145)
        )
        | (
            # Braid tassels proud in front of chest/torc (ax < 0.072, y < -0.172, z in [1.418, 1.462], warm copper NOT bright metallic)
            (z >= 1.418) & (z < 1.462) & (ax < 0.072) & (y < -0.172) & (metal < 0.30)
        )
    )

    # 4. Bear-Pelt Cloak (EXCLUDING boots back at y <= 0.170, EXCLUDING chest chainmail rectangle!)
    # Note: we exclude the fused statue torc from Cloak fur (replaced by clean isolated SRC_Torc_8K!)
    m_cloak_lower_back = (
        (z >= 0.20) & (z < 0.625) & ~m_weap & (
            (y > 0.172)  # strictly behind boots (boots end at y~0.145!)
            | ((ax < 0.115) & (y > 0.065))  # center lower pelt tail hanging between calves!
            | ((ax > 0.310) & (y > 0.025) & is_warm_fur)  # outer side pelt drape outside thighs
        )
    )
    m_cloak_mid_back = (
        (z >= 0.625) & (z < 1.37) & ~m_weap & (
            ((y > 0.148) & ((z < 1.05) | (ax < 0.34)))  # full back cape (captures side flare below z=1.05, spares elbows above!)
            | ((ax > 0.245) & (ax < 0.38) & (y > 0.015) & (z < 1.18) & is_warm_fur)
        )
    )
    m_cloak_mantle = (
        (z >= 1.34) & (z < 1.705) & ~(m_helmet | m_face | m_beard | m_weap)
        & (
            ((y > 0.055) & (ax < 0.44) & (z >= 1.41))
            | ((y > 0.135) & (ax < 0.35) & (z >= 1.34))
            | ((z >= 1.455) & ~is_chainmail)
            | ((z >= 1.35) & (z < 1.455) & is_warm_fur & (ax > 0.15) & (ax < 0.44))
            | ((z >= 1.39) & (z < 1.475) & is_warm_fur & (y < -0.10) & (ax < 0.19) & ~is_chainmail)
        )
    )
    m_cloak = m_cloak_lower_back | m_cloak_mid_back | m_cloak_mantle

    # 5. ArmorLower (Baggy Wool Rus Trousers + Fur-Cuffed Cross-Wrapped Boots)
    # Exclude thin hanging artifact thread between knees (ax < 0.022 & z < 0.61 & y < 0.06)!
    m_thread_art = (ax < 0.022) & (z < 0.612) & (y < 0.06)
    m_lower = (z >= 0.005) & (z < 0.620) & ~m_weap & ~m_cloak & ~m_thread_art

    # 6. Forearm Leather Bracer (clean right bracer on -X, excluding elbow skin & sword hand, mirrored cleanly to L & R!)
    m_bracer_r = (
        (x >= -0.458) & (x <= -0.358) & (z >= 1.030) & (z <= 1.202)
        & ~m_weap & ~m_cloak & ~(is_skin_color & (val > 0.42))
    )

    # 7. ArmorUpper from Statue (Chainmail Hauberk + Short Sleeves + Gold Trim + Sun-Wheel Belt + Hanging Straps + Front Baldric)
    # Exclude bare arms/skin, bracers, shield sliver (ax > 0.43), AND the statue's fused torc ring (replaced by clean isolated SRC_Torc_8K!)
    m_arm_exclude = ((ax > 0.325) & (z < 1.275)) | (ax > 0.430)
    m_statue_torc_ghost = (z >= 1.340) & (z <= 1.535) & (y < -0.145) & (ax < 0.145)
    m_upper_statue = (
        (z >= 0.612) & (z < 1.485)
        & ~m_ped & ~m_weap & ~m_helmet & ~m_face & ~m_beard & ~m_cloak & ~m_lower & ~m_arm_exclude & ~m_statue_torc_ghost
        & ~is_skin_color
    )

    # Extract raw textured submeshes from SRC_Statue_8K (100% preserving 8K UVs & materials!)
    raw_helmet = extract_faces_preserving_uv_and_mat(statue, m_helmet, "SRC_Helmet_Raw", col_src, keep_largest_n=1)
    raw_beard = extract_faces_preserving_uv_and_mat(statue, m_beard, "SRC_Beard_Raw", col_src, keep_largest_n=3)
    raw_cloak = extract_faces_preserving_uv_and_mat(statue, m_cloak, "SRC_Cloak_Raw", col_src, keep_largest_n=1)
    raw_lower = extract_faces_preserving_uv_and_mat(statue, m_lower, "SRC_Lower_Raw", col_src, keep_largest_n=2)
    raw_upper_st = extract_faces_preserving_uv_and_mat(statue, m_upper_statue, "SRC_UpperStatue_Raw", col_src, keep_largest_n=1)
    raw_bracer_r = extract_faces_preserving_uv_and_mat(statue, m_bracer_r, "SRC_BracerR_Raw", col_src, keep_largest_n=1)

    # Extract 360° Cloakless Back & Upper Chest Collar Chainmail + Back Baldric from SRC_Cloakless_8K!
    print("=== [4/7] Extracting 360° cloakless back chainmail & collar from SRC_Cloakless_8K ===", flush=True)
    me_cl = cloakless.data
    n_pcl = len(me_cl.polygons)
    c_cl = np.empty(n_pcl * 3, dtype=np.float32)
    me_cl.polygons.foreach_get("center", c_cl)
    c_cl = c_cl.reshape(n_pcl, 3)
    xc, yc, zc = c_cl[:, 0], c_cl[:, 1], c_cl[:, 2]
    axc = np.abs(xc)
    # Keep COMPLETE 360° back chainmail + back baldric + back belt + shoulder/collar top (EXCLUDE T-pose arms ax > 0.285!)
    # On front chest, include upper collar & clavicle chainmail (zc >= 1.32) so BareChampion has 0 collarbone gaps!
    m_cl_back_collar = (
        (zc >= 0.630) & (zc <= 1.64) & (axc <= 0.285)
        & (
            (yc > -0.025)  # full 360 back & side-wrap chainmail + back cross-baldric + back belt + back skirt!
            | (zc >= 1.320)  # full upper chest & Celtic gold neck collar revealed when Cloak is OFF!
        )
    )
    raw_upper_cl = extract_faces_preserving_uv_and_mat(cloakless, m_cl_back_collar, "SRC_UpperCloakless_Raw", col_src, keep_largest_n=1)

    # Mirror clean right bracer to L & R and fit snugly around refitted MetaHuman forearms!
    raw_bracer_l = mcb.mirror_x_copy(raw_bracer_r, "SRC_BracerL_Raw", col_src)
    # Slightly adjust bracers onto exact refitted MetaHuman lowerarm->hand axis!
    for side_tag, br_obj in (("r", raw_bracer_r), ("l", raw_bracer_l)):
        p_el = arm_obj.data.bones[f"lowerarm_{side_tag}"].head_local
        p_wr = arm_obj.data.bones[f"hand_{side_tag}"].head_local
        target_mid = p_el.lerp(p_wr, 0.54)
        vs_b = [v.co for v in br_obj.data.vertices]
        cur_mid = sum(vs_b, Vector((0, 0, 0))) / max(1, len(vs_b))
        delta = target_mid - cur_mid
        for v in br_obj.data.vertices:
            v.co += delta
        br_obj.data.update()
        # Push inner vertices slightly clear of MetaHuman forearm skin (+3mm!)
        push_mesh_clear_of_bvh(br_obj, bvh_body, clearance=0.0035, max_search=0.030)

    # Combine Dual-Source Textured Baking Meshes (keeps BOTH original 8K UV+materials intact!)
    src_armor_upper_bake = join_preserving_materials_and_uv(
        [raw_upper_st, raw_upper_cl, raw_bracer_r, raw_bracer_l],
        "SRC_ArmorUpper_DualBake",
        col_src,
    )

    print("=== [5/7] Building Zero-Blur watertight High-Poly modules (watertight_voxel_fuse + BVH shrinkwrap) ===", flush=True)
    # 5A. HP_Helmet (watertight Vendel Spangenhelm, scaled +3.8% & nudged -12mm forward so nasal guard completely clears nose tip!)
    h_ctr = Vector((0.0, -0.025, 1.790))
    for v in raw_helmet.data.vertices:
        p = h_ctr + (v.co - h_ctr) * Vector((1.038, 1.055, 1.028)) + Vector((0.0, -0.011, 0.006))
        if abs(p.x) < 0.024 and p.y < -0.120 and p.z < 1.780:
            p.y -= 0.006  # extra nose-tip clearance on nasal bar!
        v.co = p
    raw_helmet.data.update()
    hp_helmet = mcb.watertight_voxel_fuse(
        [raw_helmet],
        "HP_Helmet",
        col_hp,
        voxel_size=0.0018,
        smooth_iters=1,
        shrinkwrap_src=raw_helmet,
        shrinkwrap_max_dist=0.008,
        keep_shells=1,
        auto_solidify_open=True,
        open_thick=0.007,
    )
    n_hp = push_mesh_clear_of_bvh(hp_helmet, bvh_head, clearance=0.0055, max_search=0.035)
    print(f"  HP_Helmet: {len(hp_helmet.data.polygons):,} faces (pushed {n_hp} verts clear of MH head)", flush=True)

    # 5B. HP_Beard (1:1 Tripo sculpted copper beard + 3 woven braids, nudged -4mm forward so mustache clears lip/nostril!)
    for v in raw_beard.data.vertices:
        v.co.y -= 0.004
    raw_beard.data.update()
    hp_beard = mcb.watertight_voxel_fuse(
        [raw_beard],
        "HP_Beard",
        col_hp,
        voxel_size=0.0016,
        smooth_iters=1,
        shrinkwrap_src=raw_beard,
        shrinkwrap_max_dist=0.008,
        keep_shells=3,
        auto_solidify_open=True,
        open_thick=0.012,
    )
    n_bp = push_mesh_clear_of_bvh(
        hp_beard, bvh_head, clearance=0.0045, max_search=0.030,
        pred_fn=lambda p: p.z < 1.738 and p.y < -0.075,
    )
    print(f"  HP_Beard: {len(hp_beard.data.polygons):,} faces (pushed {n_bp} verts clear of chin/jaw)", flush=True)

    # 5C. HP_Armor_Upper (360° Hauberk + Belt + Baldric + Back Chainmail + Bracers!)
    # Fuse torso hauberk+back with thin open_thick=0.008 so statue inner wall NEVER pokes behind cloakless 360° back chainmail!
    hp_tunic = mcb.watertight_voxel_fuse(
        [raw_upper_st, raw_upper_cl],
        "_hp_tunic_core",
        col_hp,
        voxel_size=0.0022,
        smooth_iters=1,
        shrinkwrap_src=src_armor_upper_bake,
        shrinkwrap_max_dist=0.010,
        keep_shells=1,
        auto_solidify_open=True,
        open_thick=0.008,
    )
    # Remove any stray floating dust flecks outside the main watertight tunic volume!
    mcb.keep_largest_shells(hp_tunic, keep_n=1)
    # Only gently clear exposed neck collar opening (z > 1.55) so neck meets collar cleanly in BareChampion!
    n_tp = push_mesh_clear_of_bvh(
        hp_tunic, bvh_body, clearance=0.0045, max_search=0.028,
        pred_fn=lambda p: p.z > 1.55 and p.z < 1.64,
    )
    hp_br_r = mcb.watertight_voxel_fuse(
        [raw_bracer_r], "_hp_bracer_r", col_hp,
        voxel_size=0.0018, smooth_iters=1, shrinkwrap_src=raw_bracer_r,
        shrinkwrap_max_dist=0.007, keep_shells=1, auto_solidify_open=True, open_thick=0.008,
    )
    mcb.keep_largest_shells(hp_br_r, keep_n=1)
    hp_br_l = mcb.watertight_voxel_fuse(
        [raw_bracer_l], "_hp_bracer_l", col_hp,
        voxel_size=0.0018, smooth_iters=1, shrinkwrap_src=raw_bracer_l,
        shrinkwrap_max_dist=0.007, keep_shells=1, auto_solidify_open=True, open_thick=0.008,
    )
    mcb.keep_largest_shells(hp_br_l, keep_n=1)
    push_mesh_clear_of_bvh(hp_br_r, bvh_body, clearance=0.0040, max_search=0.030)
    push_mesh_clear_of_bvh(hp_br_l, bvh_body, clearance=0.0040, max_search=0.030)
    hp_armor_upper = mcb.join_objects([hp_tunic, hp_br_r, hp_br_l], "HP_Armor_Upper", col_hp)
    for tmp in (hp_tunic, hp_br_r, hp_br_l):
        bpy.data.objects.remove(tmp, do_unlink=True)
    print(f"  HP_Armor_Upper: {len(hp_armor_upper.data.polygons):,} faces (pushed {n_tp} tunic verts clear of MH)", flush=True)

    # 5D. HP_Armor_Lower (Baggy Wool Rus Trousers + Fur-Cuffed Cross-Wrapped Boots + narrow inner waist strictly inside hauberk!)
    bm_pelv = bmesh.new()
    bmesh.ops.create_cone(
        bm_pelv, cap_ends=True, cap_tris=False, segments=32,
        radius1=0.172, radius2=0.152, depth=0.26,
        matrix=Matrix.Translation((0.0, -0.015, 0.72)),
    )
    pelv_plug = mcb.new_mesh_obj("_tmp_trouser_waist", bm_pelv, col_hp, smooth=True)
    hp_armor_lower = mcb.watertight_voxel_fuse(
        [raw_lower, pelv_plug],
        "HP_Armor_Lower",
        col_hp,
        voxel_size=0.0022,
        smooth_iters=1,
        shrinkwrap_src=raw_lower,
        shrinkwrap_max_dist=0.009,
        keep_shells=1,
        auto_solidify_open=True,
        open_thick=0.014,
    )
    bpy.data.objects.remove(pelv_plug, do_unlink=True)
    # Clamp boot soles flat to Z >= 0.000
    for v in hp_armor_lower.data.vertices:
        if v.co.z < 0.0:
            v.co.z = 0.0
    hp_armor_lower.data.update()
    print(f"  HP_Armor_Lower: {len(hp_armor_lower.data.polygons):,} faces", flush=True)

    # 5E. HP_Cloak_Fur + HP_Cloak_Torc (1:1 Tripo Bear-Pelt Cloak pushed cleanly OUTSIDE HP_Armor_Upper!)
    bvh_tunic, bm_tunic = build_bvh_from_obj(hp_armor_upper)
    hp_cloak_fur = mcb.watertight_voxel_fuse(
        [raw_cloak],
        "HP_Cloak_Fur",
        col_hp,
        voxel_size=0.0024,
        smooth_iters=1,
        shrinkwrap_src=raw_cloak,
        shrinkwrap_max_dist=0.010,
        keep_shells=1,
        auto_solidify_open=True,
        open_thick=0.018,
    )
    # Guarantee cloak sits cleanly proud of the 360° chainmail hauberk back & shoulders (zero back chainmail poke!)
    n_cp = push_mesh_clear_of_bvh(
        hp_cloak_fur, bvh_tunic, clearance=0.0075, max_search=0.045,
        pred_fn=lambda p: p.z > 0.62 and p.y > -0.10,
    )
    bm_tunic.free()
    print(f"  HP_Cloak_Fur: {len(hp_cloak_fur.data.polygons):,} faces (pushed {n_cp} verts clear of ArmorUpper)", flush=True)

    hp_cloak_torc = mcb.watertight_voxel_fuse(
        [torc],
        "HP_Cloak_Torc",
        col_hp,
        voxel_size=0.0014,
        smooth_iters=1,
        shrinkwrap_src=torc,
        shrinkwrap_max_dist=0.005,
        keep_shells=1,
        auto_solidify_open=False,
    )
    print(f"  HP_Cloak_Torc: {len(hp_cloak_torc.data.polygons):,} faces", flush=True)

    # 5F. HP_HairCrown (sculpted slicked-back copper Viking crown hair for BareChampion!)
    hp_hair_crown = build_sculpted_viking_hair_crown(col_hp, hp_head_ref)

    # Clean temporary head ref & free BVHs
    bpy.data.objects.remove(hp_head_ref, do_unlink=True)
    bm_body.free()
    bm_head.free()

    # Remove giant full-statue/full-cloakless duplicates we no longer need (keep ONLY extracted per-module bake sources!)
    for big in (statue, cloakless, raw_upper_st, raw_upper_cl, raw_bracer_r, raw_bracer_l):
        me_b = big.data
        bpy.data.objects.remove(big, do_unlink=True)
        if me_b.users == 0:
            bpy.data.meshes.remove(me_b)

    # Save v4_hp_modules.blend BEFORE verification renders!
    out_blend = OUT_DIR / "v4_hp_modules.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"Saved {out_blend} ({time.time() - t_all:.1f}s)", flush=True)

    # -------------------------------------------------------------------------
    # [7/7] Render 6-Panel High-Poly Verification Sheet (v4/verify_01_hp_modules.png)!
    # -------------------------------------------------------------------------
    print("=== [7/7] Rendering 6-panel HP verification sheet ===", flush=True)
    for o in col_src.objects:
        o.hide_render = True
        o.hide_viewport = True

    # Assign clean clay-look preview colors per HP module so every seam & silhouette reads instantly!
    clay_mats = {
        "HP_Helmet": (0.38, 0.39, 0.42, 1.0, 0.75, 0.35),
        "HP_Beard": (0.48, 0.25, 0.12, 1.0, 0.0, 0.72),
        "HP_HairCrown": (0.46, 0.23, 0.11, 1.0, 0.0, 0.65),
        "HP_Cloak_Fur": (0.34, 0.22, 0.13, 1.0, 0.0, 0.88),
        "HP_Cloak_Torc": (0.76, 0.58, 0.24, 1.0, 0.88, 0.30),
        "HP_Armor_Upper": (0.28, 0.30, 0.33, 1.0, 0.65, 0.45),
        "HP_Armor_Lower": (0.36, 0.31, 0.25, 1.0, 0.0, 0.78),
    }
    for oname, (r, g, b, a, met, rgh) in clay_mats.items():
        ob = bpy.data.objects.get(oname)
        if ob is None:
            continue
        m = bpy.data.materials.new(f"Clay_{oname}")
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (r, g, b, a)
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rgh
        ob.data.materials.clear()
        ob.data.materials.append(m)

    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 768
    sc.render.resolution_y = 768
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"

    world = bpy.data.worlds.new("VerifyW")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.19, 0.21, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8

    for nm, loc, rot, e in [
        ("Key", (2.2, -3.0, 2.6), (56, 0, 34), 260),
        ("Fill", (-2.4, -2.0, 1.9), (66, 0, -48), 120),
        ("Rim", (0.2, 3.2, 2.4), (58, 0, 175), 220),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = 1.8
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)

    cd = bpy.data.cameras.new("VCam")
    cd.lens = 72.0
    co = bpy.data.objects.new("VCam", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    def _set_vis(warking: bool):
        bpy.data.objects["HP_Helmet"].hide_render = not warking
        bpy.data.objects["HP_Cloak_Fur"].hide_render = not warking
        bpy.data.objects["HP_Cloak_Torc"].hide_render = not warking
        bpy.data.objects["HP_HairCrown"].hide_render = warking

    shots = [
        ("1_WarKing_Front", True, Vector((0, -3.5, 1.00)), Vector((0, -0.04, 0.98))),
        ("2_WarKing_Back", True, Vector((0, 3.5, 1.00)), Vector((0, -0.04, 0.98))),
        ("3_BareChamp_Back360", False, Vector((0, 3.4, 1.05)), Vector((0, -0.02, 1.02))),
        ("4_BareChamp_Front", False, Vector((0, -3.4, 1.05)), Vector((0, -0.04, 1.02))),
        ("5_WarKing_HeadMacro", True, Vector((0, -1.05, 1.68)), Vector((0, -0.06, 1.66))),
        ("6_BareChamp_HeadMacro", False, Vector((0.35, -0.95, 1.72)), Vector((0, -0.05, 1.70))),
    ]
    tmp_imgs = []
    for title, wk, loc, tgt in shots:
        _set_vis(wk)
        co.location = loc
        co.rotation_euler = (tgt - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        fp = OUT_DIR / f"_tmp_v01_{title}.png"
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append((title, fp))

    # Stitch 3x2 sheet
    sheet = Image.new("RGB", (768 * 3, 768 * 2), (25, 27, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (title, fp) in enumerate(tmp_imgs):
        im = Image.open(fp).convert("RGB")
        r, c = divmod(idx, 3)
        sheet.paste(im, (c * 768, r * 768))
        draw.rectangle([c * 768 + 8, r * 768 + 8, c * 768 + 300, r * 768 + 38], fill=(15, 16, 20))
        draw.text((c * 768 + 16, r * 768 + 16), title, fill=(240, 240, 240))
        fp.unlink(missing_ok=True)
    sheet_p = OUT_DIR / "verify_01_hp_modules.png"
    sheet.save(sheet_p)
    print(f"=== STEP 1 COMPLETE ({time.time() - t_all:.1f}s) -> {sheet_p} ===", flush=True)


if __name__ == "__main__":
    main()
