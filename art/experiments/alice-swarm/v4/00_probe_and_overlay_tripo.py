"""Probe all 4 Alice Tripo3D H3.5 GLBs, compute exact alignment transforms onto the frozen
UE 5.9 Female MetaHuman mannequin (`mannequin_canonical.blend`), dump full part inventories
(`probe_parts_inventory.json`), and render the mandatory Stage 1.3 visual overlay check
(`verify_tripo_metahuman_overlay.png`).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
SWARM_ROOT = REPO_ROOT / "tools" / "art" / "modular-swarm"
if str(SWARM_ROOT) not in sys.path:
    sys.path.insert(0, str(SWARM_ROOT))

from core.env_bootstrap import bootstrap
bootstrap()
from core.gpu_lock import GpuBakeSlot
from PIL import Image, ImageDraw

HERO_DIR = REPO_ROOT / "art" / "experiments" / "alice-swarm"
TRIPO_DIR = HERO_DIR / "tripo_v4"
V4_DIR = HERO_DIR / "v4"
V4_DIR.mkdir(parents=True, exist_ok=True)
CONTRACT_DIR = HERO_DIR / "contract"


def _world_bbox(objs):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        for corner in o.bound_box:
            p = mw @ Vector(corner)
            mn.x, mn.y, mn.z = min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)
            mx.x, mx.y, mx.z = max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)
    return mn, mx


def _inspect_glb(path: Path, key: str):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    parts = []
    for o in meshes:
        mn, mx = _world_bbox([o])
        sz = mx - mn
        ctr = (mn + mx) * 0.5
        mats = [m.name for m in o.data.materials if m]
        parts.append({
            "name": o.name,
            "tris": len(o.data.polygons),
            "verts": len(o.data.vertices),
            "min": [round(mn.x, 4), round(mn.y, 4), round(mn.z, 4)],
            "max": [round(mx.x, 4), round(mx.y, 4), round(mx.z, 4)],
            "center": [round(ctr.x, 4), round(ctr.y, 4), round(ctr.z, 4)],
            "size": [round(sz.x, 4), round(sz.y, 4), round(sz.z, 4)],
            "materials": mats,
        })
    parts.sort(key=lambda d: -d["tris"])
    gmn, gmx = _world_bbox(meshes)
    return {
        "file": path.name,
        "mesh_count": len(meshes),
        "total_tris": sum(p["tris"] for p in parts),
        "bbox_min": [round(gmn.x, 4), round(gmn.y, 4), round(gmn.z, 4)],
        "bbox_max": [round(gmx.x, 4), round(gmx.y, 4), round(gmx.z, 4)],
        "parts": parts,
    }


def _find_figure_z_bounds(parts):
    """Separate circular plinth base(s) from the standing Alice figure to compute exact figure height & sole Z!"""
    # Plinths sit at the bottom and are wide horizontally (size_x > 0.35 * full_h and center_z near min_z)
    all_min_z = min(p["min"][2] for p in parts)
    all_max_z = max(p["max"][2] for p in parts)
    full_h = all_max_z - all_min_z
    non_plinth = []
    plinths = []
    for p in parts:
        w = max(p["size"][0], p["size"][1])
        h = p["size"][2]
        cz = p["center"][2]
        # Plinth detection: wide flat disc at very bottom
        if p["min"][2] < all_min_z + 0.03 * full_h and h < 0.16 * full_h and w > 0.28 * full_h:
            plinths.append(p)
        else:
            non_plinth.append(p)
    # Exclude sword tip sticking above head if sword is separate part
    head_candidates = [p for p in non_plinth if abs(p["center"][0]) < 0.12 * full_h]
    fig_max_z = max((p["max"][2] for p in head_candidates), default=all_max_z)
    # Sole Z = top of plinth (or min_z of non_plinth boots)
    if plinths:
        sole_z = max(p["max"][2] for p in plinths)
    else:
        sole_z = min(p["min"][2] for p in non_plinth)
    # Figure X/Y center from torso/skirt/head parts near center
    cx_parts = [p for p in head_candidates if p["tris"] > 5000]
    cx = sum(p["center"][0] for p in cx_parts) / max(1, len(cx_parts)) if cx_parts else 0.0
    cy = sum(p["center"][1] for p in cx_parts) / max(1, len(cx_parts)) if cx_parts else 0.0
    return {
        "plinth_names": [p["name"] for p in plinths],
        "sole_z": round(sole_z, 5),
        "head_top_z": round(fig_max_z, 5),
        "fig_height": round(fig_max_z - sole_z, 5),
        "center_xy": [round(cx, 5), round(cy, 5)],
    }


def main():
    inv = {}
    for key, fname in (
        ("statue_parts", "alice_statue_parts.glb"),
        ("cloakless_parts", "alice_cloakless_armor_parts.glb"),
        ("ornament_clasp", "alice_ornament_clasp.glb"),
        ("ornament_vial_key", "alice_ornament_vial_key.glb"),
    ):
        print(f"[PROBE] Loading {fname}...", flush=True)
        info = _inspect_glb(TRIPO_DIR / fname, key)
        if key in ("statue_parts", "cloakless_parts"):
            info["alignment_est"] = _find_figure_z_bounds(info["parts"])
        inv[key] = info
        print(f"  {key}: {info['mesh_count']} meshes, {info['total_tris']} tris, align={info.get('alignment_est')}", flush=True)

    # Save full inventory JSON
    (V4_DIR / "probe_parts_inventory.json").write_text(json.dumps(inv, indent=2), encoding="utf-8")

    # Compute exact alignment parameters against MetaHuman Mannequin_Body (H = 1.6847m, face toward -Y!)
    landmarks = json.loads((CONTRACT_DIR / "landmarks.json").read_text(encoding="utf-8"))
    mh_h = float(landmarks["target_height_m"])  # 1.6847m (hair adds ~0.015m -> align head_top to ~1.700m)
    target_top_z = mh_h + 0.016

    align_params = {}
    for key in ("statue_parts", "cloakless_parts"):
        est = inv[key]["alignment_est"]
        sc = target_top_z / max(0.2, est["fig_height"])
        # Check orientation: glTF Tripo typically faces +Y or -Y; MetaHuman faces -Y!
        # We check via chin/nose or feet min_y vs max_y during overlay render!
        align_params[key] = {
            "scale": round(sc, 6),
            "sole_z": est["sole_z"],
            "head_top_z": est["head_top_z"],
            "center_xy": est["center_xy"],
            "plinth_names": est["plinth_names"],
            "target_top_z": round(target_top_z, 4),
        }
    (V4_DIR / "v4_alignment_params.json").write_text(json.dumps(align_params, indent=2), encoding="utf-8")

    # Build visual overlay verification sheet (MetaHuman clay opaque + Tripo semi-transparent ghost!)
    bpy.ops.wm.open_mainfile(filepath=str(CONTRACT_DIR / "mannequin_canonical.blend"))
    scene = bpy.context.scene
    for cname in ("COL_ClearanceShells",):
        c = bpy.data.collections.get(cname)
        if c:
            c.hide_render = True
    for nm in ("Mannequin_Scalp", "Mannequin_EyeShell", "Mannequin_EyeEdge", "Mannequin_Eyelashes"):
        o = bpy.data.objects.get(nm)
        if o:
            o.hide_render = True

    mh_body = bpy.data.objects["Mannequin_Body"]
    mat_mh = bpy.data.materials.new("Mat_MH_Coral")
    mat_mh.use_nodes = True
    mat_mh.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.30, 0.25, 1.0)
    mat_mh.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
    mh_body.data.materials.clear()
    mh_body.data.materials.append(mat_mh)
    mh_body.data.materials.append(mat_mh)

    def _make_ghost_mat(name, rgba, alpha=0.45):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.45
        bsdf.inputs["Alpha"].default_value = alpha
        return m

    def _import_aligned(fname, pkey, ghost_mat, rot_z_deg=180.0):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(TRIPO_DIR / fname))
        added = [o for o in bpy.data.objects if o not in before]
        ap = align_params[pkey]
        sc = ap["scale"]
        cx, cy = ap["center_xy"]
        sz = ap["sole_z"]
        plinths = set(ap["plinth_names"])
        meshes = []
        # Create parent empty at origin to transform cleanly
        rot_m = Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
        for o in added:
            if o.type == "MESH":
                if o.name in plinths:
                    o.hide_render = True
                    continue
                # Bake world transform then apply alignment
                mw = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = Matrix.Identity(4)
                o.data.transform(mw)
                t_m = Matrix.Translation(Vector((-cx, -cy, -sz)))
                s_m = Matrix.Scale(sc, 4)
                o.data.transform(s_m @ rot_m @ t_m)
                o.data.update()
                # Decimate heavy meshes slightly ONLY for fast overlay preview
                if len(o.data.polygons) > 30000:
                    mod = o.modifiers.new("Dec", "DECIMATE")
                    mod.ratio = 20000.0 / len(o.data.polygons)
                o.data.materials.clear()
                o.data.materials.append(ghost_mat)
                meshes.append(o)
        return meshes, added

    # Determine facing direction of Tripo statue (check if toes stick out toward +Y or -Y!)
    mat_statue = _make_ghost_mat("Mat_StatueGhost", (0.20, 0.55, 0.95, 1.0), alpha=0.45)
    mat_cloakless = _make_ghost_mat("Mat_CloaklessGhost", (0.20, 0.85, 0.45, 1.0), alpha=0.45)

    # First check raw gltf boot facing (in Tripo GLTF Z-up, front is usually -Y or +Y)
    # Inspect boot min_y vs max_y in statue_parts:
    boot_parts = [p for p in inv["statue_parts"]["parts"] if p["min"][2] < inv["statue_parts"]["alignment_est"]["sole_z"] + 0.08 and p["name"] not in inv["statue_parts"]["alignment_est"]["plinth_names"]]
    # Render with rot_z=0 (standard glTF -> Blender puts +Z forward -> -Y front!)
    # Check: glTF +Z (front) maps to Blender -Y! Wait: glTF Y-up (+Z front) -> Blender Z-up: (x, -z, y) -> +Z becomes -Y! So rot_z=0 faces -Y (exact MetaHuman front)!
    s_meshes, _ = _import_aligned("alice_statue_parts.glb", "statue_parts", mat_statue, rot_z_deg=0.0)
    c_meshes, _ = _import_aligned("alice_cloakless_armor_parts.glb", "cloakless_parts", mat_cloakless, rot_z_deg=0.0)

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
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768

    def _add_light(name, loc, target, energy, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    _add_light("OK", (-2.2, -2.0, 2.2), (0, 0, 0.9), 260, 1.2)
    _add_light("OF", (2.2, -1.8, 1.3), (0, 0, 0.9), 90, 1.8)
    _add_light("OR", (1.2, 2.4, 2.0), (0, 0, 0.9), 180, 1.2)

    cd = bpy.data.cameras.new("OCam")
    cam = bpy.data.objects.new("OCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    tmp_dir = V4_DIR / "_tmp_overlay"
    tmp_dir.mkdir(exist_ok=True)
    panels = [
        ("1. Statue (Blue) vs MetaHuman (Red) - Front", True, False, (0.0, -3.1, 0.88), (0.0, 0.0, 0.86), 55),
        ("2. Statue (Blue) vs MetaHuman (Red) - Side", True, False, (-3.1, 0.0, 0.88), (0.0, 0.0, 0.86), 55),
        ("3. Cloakless (Green) vs MetaHuman (Red) - Front", False, True, (0.0, -3.1, 0.88), (0.0, 0.0, 0.86), 55),
        ("4. Cloakless (Green) vs MetaHuman (Red) - Back", False, True, (0.0, 3.1, 0.88), (0.0, 0.0, 0.86), 55),
    ]
    tiles = []
    with GpuBakeSlot(max_slots=2):
        for i, (label, show_s, show_c, loc, tgt, lens) in enumerate(panels):
            for o in s_meshes:
                o.hide_render = not show_s
            for o in c_meshes:
                o.hide_render = not show_c
            cd.lens = lens
            cam.location = Vector(loc)
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            p = tmp_dir / f"p{i}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.rectangle([8, 8, 520, 36], fill=(15, 18, 22))
            dr.text((16, 15), label, fill=(235, 240, 245))
            tiles.append(im)

    sheet = Image.new("RGB", (1536, 1536))
    sheet.paste(tiles[0], (0, 0))
    sheet.paste(tiles[1], (768, 0))
    sheet.paste(tiles[2], (0, 768))
    sheet.paste(tiles[3], (768, 768))
    out_png = V4_DIR / "verify_tripo_metahuman_overlay.png"
    sheet.save(out_png)
    for p in tmp_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()
    print(f"[OVERLAY_OK] Saved {out_png}", flush=True)


if __name__ == "__main__":
    main()
