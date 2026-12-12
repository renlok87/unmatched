"""Isolated Cycles bakes for the outer cloth and calibrated source maps."""

from __future__ import annotations
import hashlib
from typing import Tuple
import bpy
import numpy as np
from PIL import Image
from core.gpu_lock import GpuBakeSlot
from red_design import ROOT, SURFACES, texkey
from red_mesh import apply

WORK_DIR = ROOT / "work"
TEX = ROOT / "textures"
RAW = ROOT.parents[2] / "art/material-library/cc0-raw"


def setup_cycles_gpu(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    if not any(d.use for d in prefs.devices):
        raise RuntimeError("OptiX required")
    scene.cycles.device = "GPU"


def _bake_hp_to_lp_2k(
    scene: bpy.types.Scene,
    lp_obj: bpy.types.Object,
    hp_obj: bpy.types.Object,
    tag: str,
    res: int = 2048,
    cage_extrusion: float = 0.025,
) -> Tuple[np.ndarray, np.ndarray]:
    """Isolated 2K Cycles OptiX Normal (DirectX) & AO bake from HP onto LP."""
    cache = WORK_DIR / f"red_cloth_bake_{tag}_{res}_v1.npz"
    sha = hashlib.sha256()
    for obj in (lp_obj, hp_obj):
        pos = np.empty(3 * len(obj.data.vertices), np.float32)
        obj.data.vertices.foreach_get("co", pos)
        sha.update(pos.tobytes())
        uv = np.empty(2 * len(obj.data.loops), np.float32)
        obj.data.uv_layers.active.data.foreach_get("uv", uv)
        sha.update(uv.tobytes())
    key = sha.hexdigest()
    if cache.is_file():
        with np.load(cache) as data:
            if str(data["key"]) == key:
                print("Use cached bake", tag, flush=True)
                return data["nrm"].astype(np.float32), data["ao"].astype(np.float32)
    setup_cycles_gpu(scene)
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False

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

    with GpuBakeSlot(worker_name=f"little-red-bake-{tag}", max_slots=2):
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
        if "FINISHED" not in bpy.ops.object.bake(type="NORMAL"):
            raise ValueError(tag)

        tex_node.image = img_ao
        nt.nodes.active = tex_node
        if "FINISHED" not in bpy.ops.object.bake(type="AO"):
            raise ValueError(tag)

    buf = np.empty(res * res * 4, np.float32)
    img_nrm.pixels.foreach_get(buf)
    nrm_arr = buf.reshape(res, res, 4)[::-1, :, :3].copy()
    img_ao.pixels.foreach_get(buf)
    ao_arr = buf.reshape(res, res, 4)[::-1, :, 0].copy()
    nrm_arr[nrm_arr[:, :, 2] < 0.72] = (0.5, 0.5, 1.0)
    ao_arr = np.maximum(ao_arr, 0.52)
    if np.std(nrm_arr[:, :, 0]) < 0.00005 or np.std(ao_arr) < 0.00005:
        raise RuntimeError("Empty fabric bake " + tag)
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
    np.savez_compressed(cache, key=key, nrm=nrm_arr.astype(np.float16), ao=ao_arr.astype(np.float16))
    print(f"  [Bake2K:{tag}] Baked clean DX Normal & AO ({res}x{res})", flush=True)
    return nrm_arr, ao_arr


def save(name, arr):
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)).save(TEX / f"T_LittleRed_{name}.png")


def tile(ident, kind, res, reps):
    (path,) = (RAW / ident).glob(f"*_{kind}.jpg")
    s = res // reps
    im = Image.open(path).convert("RGB" if kind in ("Color", "NormalDX") else "L")
    arr = np.array(im.resize((s, s), Image.Resampling.LANCZOS), np.float32) / 255
    return np.tile(arr, (reps, reps, 1) if arr.ndim == 3 else (reps, reps))


def maps(surface, macro=None):
    k = texkey(surface)
    ident = SURFACES[surface][0]
    size = 2048 if macro is not None or k == "Check" else 1024
    n = 4 if ident.startswith("Fabric") and k != "Check" else 2 if "Leather" in ident else 1
    pix = tile(ident, "Color", size, n)
    norm = tile(ident, "NormalDX", size, n)
    rough = tile(ident, "Roughness", size, n)
    lum = pix.mean(axis=-1)
    # Preserve the art-directed tint in the material and the local fibre contrast here.
    luma = np.clip(0.84 + (lum - lum.mean()) * (0.089 / max(0.025, float(lum.std()))), 0.48, 0.99)
    bc = np.stack([luma] * 3, axis=-1)
    rough = np.clip(0.53 + (rough - rough.mean()) * 0.89, 0.10, 0.96)
    ao = np.ones((size, size), np.float32)
    if list((RAW / ident).glob("*_AmbientOcclusion.jpg")):
        ao = 0.52 + 0.48 * tile(ident, "AmbientOcclusion", size, n)
    if ident.startswith("Leather"):
        from PIL import ImageDraw, ImageFilter

        # The thread, rollovers and high points of dark, hand-worked leather
        # take on a lighter sheen. Keep creases rougher than polished ridges.
        u, v = np.mgrid[0:size, 0:size].astype(np.float32) / size
        rnd = np.random.default_rng(int(ident[-3:]) + 2300)
        grain = np.clip((lum - lum.mean()) / max(0.02, lum.std()), -2.5, 2.5)
        wear = 0.5 + 0.25 * np.sin(v * 59 + 1.5 * np.sin(19 * u)) + 0.25 * np.sin(u * 17 + v * 31)
        edges = np.clip(1 - np.minimum(np.minimum(v, 1 - v), np.minimum(u, 1 - u)) * 32, 0, 1)
        scratches = Image.new("L", (size, size))
        pen = ImageDraw.Draw(scratches)
        for _ in range(145):
            x0, y0 = rnd.uniform(0, size, 2)
            vx, vy = rnd.normal(0, 14, 2)
            for j in range(int(rnd.integers(1, 5))):
                dx, dy = rnd.normal(0, 3, 2) * j
                pen.line(
                    (x0 + dx, y0 + dy, x0 + dx + vx, y0 + dy + vy), fill=int(rnd.uniform(22, 144)), width=1
                )
        brush = np.array(scratches.filter(ImageFilter.GaussianBlur(0.69)), np.float32) / 255
        weather = (edges + brush * 4.1 + wear * 0.67) * (0.7 + 0.15 * grain)
        bc *= (0.845 + 0.047 * grain + 0.19 * weather)[..., None]
        bc += weather[..., None] * np.array([0.046, 0.088, 0.137], np.float32)
        rough += 0.11 * (0.5 - np.clip(weather, 0, 1)) - 0.051 * grain
        norm[:, :, :2] = (norm[:, :, :2] - 0.5) * 1.27 + 0.5
    if macro is not None:
        nd, occ = macro
        norm[:, :, :2] = (norm[:, :, :2] - 0.5) * 0.36 + nd[:, :, :2]
        norm[:, :, 2] = 0.5 + 0.5 * np.sqrt(np.maximum(0, 1 - ((norm[:, :, :2] * 2 - 1) ** 2).sum(axis=-1)))
        ao = np.clip(ao * occ, 0.52, 1.0)
    if k in ("Apron", "Check", "Wool", "Skirt", "Hood"):
        t, x = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1)
        if k == "Apron":
            # Uneven hem soil, concentrated near the fold valleys.
            noise = np.random.default_rng(2395).random((size, size), dtype=np.float32)
            soil = (0.29 + 0.52 * (lum - lum.mean()) + 0.41 * noise**5) * np.clip(
                (t - 0.56 + 0.10 * np.sin(x * 23)) / 0.51, 0, 1
            ) ** 2
            bc *= 1 - soil[:, :, None] * np.array([0.37, 0.58, 0.79], np.float32)
            # Dust splashes in two size bands, concentrating around the lower hem.
            from PIL import ImageDraw, ImageFilter

            rng = np.random.default_rng(2359)
            splash = Image.new("L", (size, size))
            pencil = ImageDraw.Draw(splash)
            for j in range(3280):
                y = int(size * (1 - rng.random() ** 2 * 0.56))
                sx = int(size * rng.random())
                pencil.ellipse(
                    (sx, y, sx + int(rng.integers(1, 8)), y + int(rng.integers(2, 19))),
                    fill=int(rng.uniform(9, 103)),
                )
            bc *= 1 - np.asarray(splash.filter(ImageFilter.GaussianBlur(0.82)), dtype=np.float32)[
                ..., None
            ] / 255 * np.array([0.48, 0.69, 0.92], np.float32)
            for variant in ("classic", "village"):
                detail = bc.copy()
                band = np.abs(t - 0.928 - 0.009 * np.sin(x * 94)) < 0.0027
                if variant == "village":
                    leaf = (
                        (np.abs(np.mod(x * 13, 1) - 0.5) / 0.29) ** 1.45
                        + (np.abs(t - 0.892) / 0.030) ** 1.45
                    ) < 1
                    detail[leaf] *= [0.21, 0.45, 0.37]
                    detail[band] *= [0.32, 0.61, 0.55]
                    detail[np.abs(t - 0.851) < 0.003] *= [0.53, 0.24, 0.21]
                else:
                    detail[band] *= [0.83, 0.73, 0.61]
                save("Apron_" + variant + "_BC", detail)
        if k == "Check":
            warp = (np.mod(x * 14, 1) < 0.32).astype(np.float32)
            weft = (np.mod(t * 16, 1) < 0.32).astype(np.float32)
            bc *= 1 - ((warp + weft) * 0.5)[:, :, None] * np.array([0.12, 0.58, 0.59], np.float32)
        if k in ("Wool", "Hood", "Skirt"):
            warp = np.sin(x * 453 * 2 * np.pi) * np.cos(t * 517 * 2 * np.pi)
            # Darken the valleys and lining in cloth space, leaving the ridgelines intact.
            bc *= (1 + 0.036 * warp)[:, :, None]
            if k == "Wool":
                pleat = np.sin(
                    (x - 0.5) * (3.43 - 0.84 * (0.60 - t) / 0.59) * 16 + 2.1 * (1 - (0.60 - t) / 0.59)
                )
                bc *= np.where(t > 0.4, 0.91 + 0.087 * pleat, 0.91 + 0.057 * np.cos((t - 0.006) * 107))[
                    :, :, None
                ]
            if k == "Hood":
                bc *= (0.93 + 0.067 * np.sin(5.2 * np.pi * x + 3.2 * np.pi * t))[:, :, None]
                rr = np.minimum(x, 1 - x)
                seam = np.clip(1 - np.abs(rr - 0.023) / 0.003, 0, 1) * (np.mod(t * 67, 1) > 0.32)
                bc *= 1 - seam[..., None] * np.array([0.39, 0.42, 0.44])
            if k == "Skirt":
                bc *= (1 - 0.15 * np.clip((t - 0.69) * 3.2, 0, 1) ** 1.97)[:, :, None]
            rough += 0.024 * warp
    if k != "Apron":
        save(k + "_BC", bc)
    save(k + "_Normal_DX", norm)
    save(k + "_Roughness", rough)
    save(k + "_AO", ao)


def cloth_bake(obj, key):
    # Only the single-sided, non-overlapping main panel goes to the macro bake.
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != 0], context="FACES")
    me = bpy.data.meshes.new("PatternLP")
    bm.to_mesh(me)
    bm.free()
    scene = bpy.context.scene
    lp = bpy.data.objects.new("PatternLP", me)
    scene.collection.objects.link(lp)
    hp = bpy.data.objects.new("PatternHP", me.copy())
    scene.collection.objects.link(hp)
    sub = hp.modifiers.new("Compress wool ridges", "SUBSURF")
    sub.levels = 1
    apply(hp, sub)
    co = np.empty(3 * len(hp.data.vertices), np.float32)
    no = np.empty_like(co)
    hp.data.vertices.foreach_get("co", co)
    hp.data.vertices.foreach_get("normal", no)
    x, y, z = co.reshape(-1, 3).T
    d = 0.00065 * np.sin(162 * x + 55 * y + 17 * z) * np.cos(90 * y + 48 * z) + 0.00041 * np.sin(
        245 * z + 82 * x + 6 * np.sin(20 * y)
    )
    co.reshape(-1, 3)[:] += d[:, None] * no.reshape(-1, 3)
    hp.data.vertices.foreach_set("co", co)
    hp.data.update()
    try:
        result = _bake_hp_to_lp_2k(scene, lp, hp, key, cage_extrusion=0.006)
        maps(key, result)
    finally:
        for o in [lp, hp]:
            bpy.data.objects.remove(o, do_unlink=True)


def library():
    done = set()
    for s in SURFACES:
        key = texkey(s)
        if key not in done and key not in ("Apron", "Skirt", "Wool", "Hood"):
            maps(s)
        done.add(key)
    Image.open(TEX / "T_LittleRed_Eyelashes_RGBA.png").getchannel("A").save(
        TEX / "T_LittleRed_Eyelashes_Alpha.png"
    )
