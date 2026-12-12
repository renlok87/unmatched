"""Generate neutral 2K PBR swatches for independent UE tints from CC0 scans."""

import hashlib
import json
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from thegenie_mesh import ROOT, WORK, TEX, PALETTE


def textiles():
    report = {}
    for category, asset in PALETTE["sources"].items():
        if category == "library":
            continue
        folder = ROOT.parents[2] / PALETTE["sources"]["library"] / asset
        report[category] = {"source": asset}

        def raw(key, mode):
            (path,) = folder.glob("*_" + key + ".jpg")
            report[category][key] = hashlib.sha256(path.read_bytes()).hexdigest()
            img = Image.open(path).convert(mode)
            assert img.size == (2048, 2048)
            return np.asarray(img, dtype=np.float32) / 255

        def save(array, key):
            Image.fromarray(np.uint8(np.clip(array, 0, 1) * 255)).save(
                TEX / f"T_TheGenie_{category}_{key}.png"
            )

        albedo = raw("Color", "L")
        normal = raw("NormalDX", "RGB")
        roughness = raw("Roughness", "L")
        if category == "Linen":
            # Fine plain weave with alternating over- and under-threads.
            # Keep the scan registered across all three material inputs.
            def tiled(values):
                size = 1024
                im = Image.fromarray(np.uint8(np.round(255 * values)))
                tile = np.asarray(im.resize((size, size), Image.Resampling.LANCZOS), dtype="f") / 255
                return np.tile(tile, (2, 2) if values.ndim == 2 else (2, 2, 1))

            albedo, normal, roughness = map(tiled, (albedo, normal, roughness))
            tangent = normal * 2 - 1
            normal = (1 + tangent / np.maximum(1e-5, np.linalg.norm(tangent, axis=-1, keepdims=True))) * 0.5

        rng = np.random.default_rng(150)
        grain = rng.normal(0, 0.016, albedo.shape).astype("f")
        noise = (albedo - albedo.mean()) / max(0.05, albedo.std())
        patina = np.clip(-noise, 0, 3)
        if category in ("Silk", "Linen"):
            # Faint brocade of staggered palmettes on the woven silk.
            if category == "Silk":
                y, x = np.indices((2048, 2048), dtype=np.float32)
                y = y / 128
                x = x / 64
                y0 = y % 1 - 0.5
                x0 = (x + 0.5 * np.floor(y)) % 1 - 0.5
                vine = np.cos((abs(x0) + y0 * y0 - 0.22) * 21)
                brocade = np.power(np.clip(vine, 0, 1), 5) * np.cos(y0 * np.pi) ** 2
                noise += 1.72 * brocade
                # Woven selvedge, narrow double stripe and worn thread.
                edge = np.minimum(x % 32, 32 - x % 32)
                noise += 1.35 * np.exp(-(((edge - 0.25) / 0.032) ** 2)) + 0.94 * np.exp(
                    -(((edge - 0.11) / 0.028) ** 2)
                )
                noise -= 0.68 * np.exp(-(((edge - 0.20) / 0.09) ** 2))
                noise += 0.34 * np.sin(x * 0.85 + y * 0.62) * np.cos(y * 1.6)
            else:
                y, x = np.indices((2048, 2048), dtype=np.float32)
                flax = np.sin(0.0675 * x + 0.8 * np.cos(0.016 * y + 0.03 * x))
                noise *= 0.58
                noise += 0.18 * flax + 0.29 * np.cos(0.017 * x + 0.79 * np.sin(0.006 * y))
                slubs = gaussian_filter(grain, (17, 0.89), mode="wrap") * 740
                noise += 0.37 * slubs
                noise += 0.22 * np.sin(0.031 * y + 0.005 * x)
                noise -= 1.38 * np.clip((y - 1850) / 198, 0, 1) ** 2
            bc = (0.877 if category == "Linen" else 0.892) + 0.062 * noise + grain
        elif category in ("Bronze", "Gold", "Steel"):
            weather = gaussian_filter(grain, 5.5, mode="wrap") * 320
            bc = 0.873 + 0.086 * noise + 0.075 * weather + grain
            if category == "Bronze":
                tarnish = np.clip(patina + 0.46 * weather, 0, 2.0)
                bc = np.stack((bc - 0.115 * tarnish, bc - 0.034 * tarnish, bc + 0.046 * tarnish), axis=-1)
                roughness += 0.081 * tarnish - 0.040 * weather
        else:
            bc = 0.889 + 0.108 * noise + grain
        save(bc, "BC")
        save(normal, "Normal_DX")
        save(0.50 + 0.90 * (roughness - roughness.mean()) + 0.04 * patina + grain, "Roughness")
    category = "Mist"
    # Isotropic vapour density. The actual flow lines are modelled on the mesh.
    v, u = np.indices((2048, 2048), dtype=np.float32) * (2 * np.pi / 2048)
    field = np.zeros_like(u)
    for octave in range(6):
        freq = 2**octave
        wave_1 = u + 0.26 * np.cos(3 * v + u) + 0.15 * np.sin(5 * v - 2 * u)
        wave_2 = v + 0.35 * np.cos(3 * u + v) + 0.12 * np.sin(4 * u - 2 * v)
        field += np.sin(freq * wave_1) * np.cos(freq * wave_2 + 0.89 * octave) * (0.47**octave)
    plume = 0.819 + 0.091 * field
    gy, gx = np.gradient(plume)
    save(plume, "BC")
    save(np.stack((0.5 - 3 * gx, 0.5 + 3 * gy, np.ones_like(gx)), axis=-1), "Normal_DX")
    save(0.54 + 1.12 * (plume - 0.84), "Roughness")
    report["Mist"] = {"source": "warped vapour", "size": 2048}
    for key in ["Head", "Body", "Hair"]:
        suffix = "RGBA" if key == "Hair" else "BC"
        src = np.array(Image.open(TEX / f"T_TheGenie_{key}_{suffix}.png"))
        for kit in ["moonlit", "ember"]:
            rgb = src[:, :, :3].astype("f")
            r, g, b = rgb.transpose(2, 0, 1)
            if key == "Hair":
                col = (
                    rgb * [0.61, 0.91, 0.99]
                    if kit == "moonlit"
                    else (rgb[:, :, 2:] ** 1.16) * [1.56, 1.24, 0.87]
                )
            elif kit == "moonlit":
                col = np.stack([0.71 * r, 1.076 * g, 0.86 * b], axis=-1)
            else:
                col = np.stack([0.93 * b, 0.514 * g, 0.73 * r], axis=-1)
            out = src.copy()
            out[:, :, :3] = np.uint8(np.clip(col, 0, 255))
            Image.fromarray(out).save(TEX / f"T_TheGenie_{key}_{kit}_{suffix}.png")
    Image.open(TEX / "T_TheGenie_Eyelashes_RGBA.png").getchannel("A").save(
        TEX / "T_TheGenie_Eyelashes_Mask.png"
    )
    Image.open(ROOT / "contract/metahuman_export/textures/MH_SkinMicroNormal.tga").convert("RGB").save(
        TEX / "T_TheGenie_Dermis_Normal_DX.png"
    )
    (WORK / "materials.json").write_text(json.dumps(report, indent=2))


def relief_occlusion(objects):
    """Cosine-weighted local visibility and tarnish inside each piece.

    UV0 is the swatch. UV1 remains free for repeated cloth or metal detail.
    UV2 carries two scalars in mesh space, stable through animation and
    shared by the three sets of material instances. A module never receives
    shadows from its detachable neighbours.
    """
    from math import cos, sin, pi, sqrt
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    rays = 48
    samples = []
    for k in range(rays):
        z = 1 - 2 * (k + 0.5) / rays
        r = sqrt(max(0, 1 - z * z))
        a = k * pi * (3 - sqrt(5))
        samples.append(Vector((r * cos(a), r * sin(a), z)))
    report = {}
    # These same finishes use the cavity channel in Blender and Unreal.
    targets = {"Bronze", "Gold", "Gem", "Shadow", "Mist"}
    for obj in objects:
        me = obj.data
        slots = {i for i, m in enumerate(me.materials) if m.name in targets}
        if not slots:
            continue
        assert len(me.uv_layers) == 2, obj.name
        verts = [v.co.copy() for v in me.vertices]
        if obj.name.endswith("_Vortex"):
            flow = np.empty(len(verts), dtype="f")
            me.attributes["Flow"].data.foreach_get("value", flow)
        props = np.zeros((len(verts), 2), dtype="f")
        props[:, 0] = 1.0
        props[:, 1] = 0.5
        fs = [tuple(f.vertices) for f in me.polygons]
        ids = {i for f in me.polygons if f.material_index in slots for i in f.vertices}
        tree = BVHTree.FromPolygons(verts, fs)
        for i in ids:
            v = verts[i]
            normal = me.vertices[i].normal
            start = v + normal * 0.00032
            hidden = weight = 0
            for ray in samples:
                dot = normal.dot(ray)
                if dot <= 0.0:
                    continue
                weight += dot
                dist = tree.ray_cast(start, ray, 0.031)[3]
                if dist is not None:
                    hidden += dot * (1 - dist / 0.031) ** 1.3
            exposed = max(0.12, 1 - hidden / max(0.01, weight))
            x, y, z = v
            mottling = (
                0.54
                + 0.14 * sin(19 * x - 11 * z + 2.7 * cos(25 * y))
                + 0.13 * cos(33 * y + 46 * z + sin(24 * x))
            )
            mottling += 0.08 * sin(83 * y + 108 * x - 113 * z) + 0.08 * cos(348 * z - 213 * x + 97 * y)
            if obj.name.endswith("_Vortex"):
                # Do not imprint the grooves of the hammered metal on the vapour.
                mottling = 0.544 + 0.18 * cos(16 * x + 1.25 * sin(17 * z + 4 * y)) * sin(
                    14 * y + 1.7 * cos(8 * z)
                )
                mottling += 0.089 * sin(25 * z + 7 * x + sin(19 * y)) + 0.031 * cos(
                    56 * x - 24 * y + sin(35 * z)
                )
                mottling = 0.198 + 0.608 * mottling + 0.222 * flow[i]
                exposed = (0.26 + 0.74 * exposed**1.4) * min(1, 1.023 + 0.17 * flow[i])
            props[i] = exposed, min(1, max(0, mottling - 0.51 * (1 - exposed)))
        uv = me.uv_layers.new(name="Relief")
        index = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", index)
        uv.data.foreach_set("uv", props[index].ravel())
        me.uv_layers.active_index = 0
        me.uv_layers[0].active_render = True
        me.update()
        occluded = int((props[:, 0] < 0.92).sum())
        report[obj.name] = dict(vertices=len(ids), occluded=occluded, rays=rays, layer=uv.name)
    assert len(report) >= 8 and sum(r["occluded"] for r in report.values()) > 2500
    print("Relief in UV2", report, flush=True)
    return report
