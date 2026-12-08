"""Shared hard-surface geometry, Dual-UV, Cycles OptiX PBR baking, and validation helpers
for Alice's VorpalWeaponsProps swarm worker (`ASSET-ALICE-001`).

Strictly scoped to `art/experiments/alice-swarm/parts/VorpalWeaponsProps/`.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_TOOLS) not in sys.path:
    sys.path.insert(0, str(SWARM_TOOLS))

from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()

from PIL import Image  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import hex_to_linear_rgb, resolve_cc0_pbr  # noqa: E402

PART_DIR = Path(__file__).resolve().parents[1]
WORK_DIR = PART_DIR / "work"
EXPORT_DIR = PART_DIR / "export"
TEX_DIR = EXPORT_DIR / "textures"
CONTRACT_DIR = REPO / "art" / "experiments" / "alice-swarm" / "contract"

WORK_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def load_bible() -> Dict:
    return json.loads((CONTRACT_DIR / "lookdev_bible.json").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- bmesh builders
def new_bm() -> bmesh.types.BMesh:
    bm = bmesh.new()
    bm.faces.layers.int.new("sharp_deg")
    return bm


def tag_sharp(bm: bmesh.types.BMesh, faces: Sequence, deg: int) -> None:
    lay = bm.faces.layers.int.get("sharp_deg")
    if lay is None:
        return
    for f in faces:
        f[lay] = int(deg)


def basis_for(axis: Vector) -> Tuple[Vector, Vector]:
    a = axis.normalized()
    helper = Vector((0.0, 0.0, 1.0)) if abs(a.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = a.cross(helper).normalized()
    v = a.cross(u).normalized()
    return u, v


def loft(
    bm: bmesh.types.BMesh,
    rings: Sequence[Sequence[Vector]],
    mat: int,
    cap0: bool = True,
    cap1: bool = True,
    closed: bool = True,
    sharp_deg: int = 34,
) -> List:
    """Connect consecutive vertex rings into watertight quads (pole rings of length 1 -> clean tri fans)."""
    vr = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    faces = []
    for a, b in zip(vr[:-1], vr[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            m = len(b)
            for i in range(m if closed else m - 1):
                faces.append(bm.faces.new((a[0], b[i], b[(i + 1) % m])))
        elif len(b) == 1:
            n = len(a)
            for i in range(n if closed else n - 1):
                faces.append(bm.faces.new((a[i], a[(i + 1) % n], b[0])))
        else:
            n = len(a)
            assert n == len(b), f"Ring size mismatch: {n} vs {len(b)}"
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))

    for is_end, cap, ring in ((False, cap0, vr[0]), (True, cap1, vr[-1])):
        if cap and len(ring) > 2:
            if len(ring) <= 4:
                verts = list(ring) if is_end else list(reversed(ring))
                faces.append(bm.faces.new(verts))
            else:
                c = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
                n = len(ring)
                for i in range(n):
                    j = (i + 1) % n
                    if is_end:
                        faces.append(bm.faces.new((ring[i], ring[j], c)))
                    else:
                        faces.append(bm.faces.new((ring[j], ring[i], c)))

    for f in faces:
        f.material_index = mat
    tag_sharp(bm, faces, sharp_deg)
    return faces


def lathe_oval(
    bm: bmesh.types.BMesh,
    profile: Sequence[Tuple[float, float, float]],  # (rx, ry, z_axial)
    center: Vector,
    seg: int,
    mat: int,
    phase: float = 0.0,
    cap0: bool = True,
    cap1: bool = True,
    sharp_deg: int = 34,
) -> List:
    """Revolve an elliptical cross-section (rx along X, ry along Y) along Z."""
    rings = []
    for rx, ry, z in profile:
        if rx <= 1e-6 and ry <= 1e-6:
            rings.append([center + Vector((0.0, 0.0, z))])
        else:
            ring = []
            for i in range(seg):
                ph = phase + 2.0 * math.pi * i / seg
                ring.append(center + Vector((math.cos(ph) * rx, math.sin(ph) * ry, z)))
            rings.append(ring)
    return loft(bm, rings, mat, cap0=cap0, cap1=cap1, closed=True, sharp_deg=sharp_deg)


def sweep_profile_xz(
    bm: bmesh.types.BMesh,
    centerline: Sequence[Vector],
    profile_fn: Callable[[float, int], Sequence[Tuple[float, float]]],
    mat: int,
    cap0: bool = True,
    cap1: bool = True,
    sharp_deg: int = 34,
) -> List:
    """Sweep a 2D cross-section (u_in_XZ_normal, v_along_Y) along a 3D curve lying primarily in the XZ plane."""
    n = len(centerline)
    rings = []
    for idx, p in enumerate(centerline):
        t = idx / max(1, n - 1)
        if idx == 0:
            tan = (centerline[1] - centerline[0]).normalized()
        elif idx == n - 1:
            tan = (centerline[-1] - centerline[-2]).normalized()
        else:
            tan = (centerline[idx + 1] - centerline[idx - 1]).normalized()
        # Local Y stays strictly (0, 1, 0); in-plane normal is perpendicular to tangent in XZ plane
        v_dir = Vector((0.0, 1.0, 0.0))
        u_dir = v_dir.cross(tan)
        if u_dir.length < 1e-6:
            u_dir = Vector((1.0, 0.0, 0.0))
        else:
            u_dir.normalize()
        prof = profile_fn(t, idx)
        if len(prof) == 1:
            rings.append([p + u_dir * prof[0][0] + v_dir * prof[0][1]])
        else:
            rings.append([p + u_dir * pu + v_dir * pv for pu, pv in prof])
    return loft(bm, rings, mat, cap0=cap0, cap1=cap1, closed=True, sharp_deg=sharp_deg)


def dome_rivet(
    bm: bmesh.types.BMesh,
    pos: Vector,
    normal: Vector,
    mat: int,
    r: float = 0.0038,
    h: float = 0.0022,
    seg: int = 10,
    sink: float = 0.0008,
) -> List:
    ax = normal.normalized()
    u, v = basis_for(ax)
    prof = [(r, -sink), (r * 0.96, h * 0.35), (r * 0.68, h * 0.80), (0.0, h)]
    rings = []
    for rad, a in prof:
        if rad <= 1e-6:
            rings.append([pos + ax * a])
        else:
            rings.append([pos + ax * a + (u * math.cos(2 * math.pi * i / seg) + v * math.sin(2 * math.pi * i / seg)) * rad for i in range(seg)])
    return loft(bm, rings, mat, cap0=True, cap1=False, closed=True, sharp_deg=45)


def finalize_and_create(bm: bmesh.types.BMesh, name: str, sharp_deg: float = 34.0) -> bpy.types.Object:
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    apply_hard_surface_normals(obj, sharp_deg=sharp_deg)
    return obj


def _activate(obj: bpy.types.Object) -> None:
    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def apply_hard_surface_normals(obj: bpy.types.Object, sharp_deg: float = 34.0) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    lay = bm.faces.layers.int.get("sharp_deg")
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            deg = sharp_deg
            if lay is not None:
                vals = [lf[lay] for lf in e.link_faces if lf[lay] > 0]
                if vals:
                    deg = float(min(vals))
            e.smooth = e.calc_face_angle(0.0) < math.radians(deg)
        else:
            e.smooth = False
    if lay is not None:
        bm.faces.layers.int.remove(lay)
    bm.to_mesh(obj.data)
    bm.free()

    _activate(obj)
    m = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    m.mode = "FACE_AREA"
    m.weight = 50
    m.keep_sharp = True
    m.thresh = 0.01
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=m.name)


# ----------------------------------------------------------------------------- Dual-UV
def build_uv_tile(obj: bpy.types.Object) -> None:
    """Create UVTile (channel 1) using real-meter box projection with grain aligned along Z."""
    me = obj.data
    if "UVTile" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["UVTile"])
    tile = me.uv_layers.new(name="UVTile")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                uv = (co.y, co.z)
            elif ax == 1:
                uv = (co.x, co.z)
            else:
                uv = (co.x, co.y)
            tile.data[li].uv = uv
    if "UVMap" in me.uv_layers:
        me.uv_layers.active = me.uv_layers["UVMap"]
        me.uv_layers["UVMap"].active_render = True


def unwrap_smart_dual_uv(obj: bpy.types.Object, angle_deg: float = 56.0, margin: float = 0.004) -> None:
    me = obj.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    _activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        island_margin=margin,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    try:
        bpy.ops.uv.average_islands_scale()
    except Exception:
        pass
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    build_uv_tile(obj)


# ----------------------------------------------------------------------------- Topology & UV Audit
def audit_mesh(obj: bpy.types.Object, tex_res: int, min_tris: int, max_tris: int) -> Dict:
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    loose_verts = sum(1 for v in bm.verts if not v.link_edges)

    uv_names = [u.name for u in me.uv_layers]
    uv_bm = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.active
    ratios_by_mat: Dict[int, List[float]] = {}
    total_uv = 0.0
    total_3d = 0.0
    for f in bm.faces:
        a3 = f.calc_area()
        if a3 < 1e-10:
            continue
        uvs = [l[uv_bm].uv for l in f.loops]
        auv = 0.0
        for i in range(len(uvs)):
            x0, y0 = uvs[i]
            x1, y1 = uvs[(i + 1) % len(uvs)]
            auv += x0 * y1 - x1 * y0
        auv = abs(auv) * 0.5
        total_3d += a3
        total_uv += auv
        if auv > 1e-10:
            ratios_by_mat.setdefault(f.material_index, []).append(math.sqrt(auv / a3))
    bm.free()

    slot_p95s = []
    for rlist in ratios_by_mat.values():
        if len(rlist) >= 8:
            arr = np.array(rlist, dtype=np.float64)
            med = float(np.median(arr))
            rel = np.maximum(arr / max(med, 1e-6), med / np.maximum(arr, 1e-6))
            slot_p95s.append(float(np.percentile(rel, 95)))
    uv_stretch = max(slot_p95s) if slot_p95s else 1.0
    td_px_cm = (math.sqrt(max(1e-9, total_uv)) * tex_res) / (math.sqrt(max(1e-9, total_3d)) * 100.0)

    verts_w = [obj.matrix_world @ v.co for v in me.vertices]
    bb_min = [round(min(v[i] for v in verts_w), 4) for i in range(3)]
    bb_max = [round(max(v[i] for v in verts_w), 4) for i in range(3)]
    dims = [round(bb_max[i] - bb_min[i], 4) for i in range(3)]

    rep = {
        "object": obj.name,
        "tris": tris,
        "faces": len(me.polygons),
        "quad_ratio": round(quads / max(1, len(me.polygons)), 4),
        "ngons": ngons,
        "non_manifold_edges": non_manifold,
        "loose_verts": loose_verts,
        "uv_layers": uv_names,
        "uv_stretch_p95": round(uv_stretch, 3),
        "texel_density_px_per_cm": round(td_px_cm, 2),
        "uv_fill_ratio": round(total_uv, 4),
        "bbox_min_m": bb_min,
        "bbox_max_m": bb_max,
        "dimensions_m": dims,
        "budget_ok": (min_tris <= tris <= max_tris),
    }
    print(f"[audit] {obj.name}: {json.dumps(rep)}", flush=True)
    assert ngons == 0, f"{obj.name} has {ngons} N-gons!"
    assert non_manifold == 0, f"{obj.name} has {non_manifold} non-manifold edges!"
    assert loose_verts == 0, f"{obj.name} has {loose_verts} loose verts!"
    assert "UVMap" in uv_names and "UVTile" in uv_names, f"{obj.name} missing Dual-UV: {uv_names}"
    assert min_tris <= tris <= max_tris, f"{obj.name} tris={tris} out of [{min_tris}, {max_tris}]"
    assert uv_stretch <= 2.4, f"{obj.name} UV stretch {uv_stretch:.2f} > 2.4"
    return rep


# ----------------------------------------------------------------------------- Node builder & Baking
def load_image(path: Path, non_color: bool = True) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return img


def setup_cycles(scene: bpy.types.Scene, samples: int = 64) -> str:
    scene.render.engine = "CYCLES"
    dev = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        if hasattr(prefs, "refresh_devices"):
            prefs.refresh_devices()
        else:
            prefs.get_devices()
        any_gpu = False
        for d in prefs.devices:
            d.use = d.type == "OPTIX"
            any_gpu = any_gpu or d.use
        if any_gpu:
            scene.cycles.device = "GPU"
            dev = "GPU/OPTIX"
    except Exception as exc:
        print("[props_common] GPU fallback to CPU:", exc, flush=True)
    scene.cycles.samples = samples
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True
    scene.render.bake.target = "IMAGE_TEXTURES"
    return dev


def _img_to_np(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(h, w, 4)[::-1].copy()


def _linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def _dilate_rgba(arr: np.ndarray, mask: np.ndarray, iters: int = 12) -> np.ndarray:
    """Simple morphological edge padding on uncovered texels to prevent seam bleed."""
    out = arr.copy()
    cov = mask.copy()
    for _ in range(iters):
        if cov.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(cov.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sc = np.roll(np.roll(cov, dy, axis=0), dx, axis=1)
            sv = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += sv * sc[..., None]
            cnt += sc.astype(np.float32)
        fill = (~cov) & (cnt > 0)
        if not fill.any():
            break
        out[fill] = acc[fill] / cnt[fill][..., None]
        cov[fill] = True
    return out


class MaterialSpecBuilder:
    """Builds a Cycles source node tree for one material slot whose sockets can be baked into
    BC, Roughness, Metallic, Normal, AO-mult, and optional alternate BC variants."""

    def __init__(self, mat: bpy.types.Material):
        mat.use_nodes = True
        self.mat = mat
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")
        self.bsdf = self.nt.nodes.new("ShaderNodeBsdfPrincipled")
        self.nt.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])
        self.emit = self.nt.nodes.new("ShaderNodeEmission")
        self.bake_tex = self.nt.nodes.new("ShaderNodeTexImage")
        self.sockets: Dict[str, object] = {}

    def node(self, kind: str, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op: str, a, b=0.0, clamp: bool = False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._set_or_link(n.inputs[0], a)
        if len(n.inputs) > 1:
            self._set_or_link(n.inputs[1], b)
        return n.outputs[0]

    def mix_color(self, blend_type: str, fac, col_a, col_b, clamp: bool = True):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend_type, clamp_result=clamp)
        rgba_in = [s for s in n.inputs if s.type == "RGBA"]
        rgba_out = [s for s in n.outputs if s.type == "RGBA"]
        self._set_or_link(n.inputs[0], fac)
        self._set_or_link(rgba_in[0], col_a)
        self._set_or_link(rgba_in[1], col_b)
        return rgba_out[0]

    def _set_or_link(self, sock, val):
        if isinstance(val, (int, float)):
            sock.default_value = val
        elif isinstance(val, (tuple, list)):
            sock.default_value = val
        else:
            self.link(val, sock)

    def cc0_tile_vector(self, tile_scale_m: float = 0.22):
        uv = self.node("ShaderNodeUVMap")
        uv.uv_map = "UVTile"
        mp = self.node("ShaderNodeMapping")
        s = 1.0 / max(1e-4, tile_scale_m)
        mp.inputs["Scale"].default_value = (s, s, s)
        self.link(uv.outputs["UV"], mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def cc0_pbr_inputs(
        self,
        cc0_id: str,
        tint_hex: str,
        rough_range: Tuple[float, float],
        metallic: float,
        tile_scale_m: float = 0.22,
        albedo_variation: float = 0.32,
        micro_bump_strength: float = 0.22,
        micro_bump_dist: float = 0.0008,
    ):
        """Build real CC0 scanned PBR base_color, roughness, metallic, normal sockets."""
        pbr = resolve_cc0_pbr(cc0_id)
        tvec = self.cc0_tile_vector(tile_scale_m)
        tint_rgb = hex_to_linear_rgb(tint_hex)
        tint_rgba = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)

        if pbr.get("color"):
            col_node = self.node("ShaderNodeTexImage")
            col_node.image = load_image(pbr["color"], non_color=False)
            self.link(tvec, col_node.inputs["Vector"])
            lum = self.node("ShaderNodeRGBToBW")
            self.link(col_node.outputs["Color"], lum.inputs["Color"])
            g = np.asarray(Image.open(pbr["color"]).convert("L").resize((256, 256)), dtype=np.float32) / 255.0
            mean_lin = float(np.mean(np.where(g <= 0.04045, g / 12.92, ((g + 0.055) / 1.055) ** 2.4)))
            k = 1.0 / max(0.03, mean_lin)
            # Centered normalized variation around 1.0
            norm_lum = self.math("ADD", self.math("MULTIPLY", self.math("SUBTRACT", self.math("MULTIPLY", lum.outputs["Val"], k), 1.0), albedo_variation), 1.0, clamp=True)
            sc = self.node("ShaderNodeVectorMath", operation="SCALE")
            sc.inputs[0].default_value = tint_rgb
            self.link(norm_lum, sc.inputs["Scale"])
            base_col = sc.outputs["Vector"]
        else:
            rgb = self.node("ShaderNodeRGB")
            rgb.outputs["Color"].default_value = tint_rgba
            base_col = rgb.outputs["Color"]

        rlo, rhi = rough_range
        if pbr.get("roughness"):
            rn = self.node("ShaderNodeTexImage")
            rn.image = load_image(pbr["roughness"], non_color=True)
            self.link(tvec, rn.inputs["Vector"])
            mr = self.node("ShaderNodeMapRange", clamp=True)
            mr.inputs["To Min"].default_value = rlo
            mr.inputs["To Max"].default_value = rhi
            self.link(rn.outputs["Color"], mr.inputs["Value"])
            rough_sock = mr.outputs["Result"]
        else:
            val = self.node("ShaderNodeValue")
            val.outputs[0].default_value = 0.5 * (rlo + rhi)
            rough_sock = val.outputs[0]

        met_node = self.node("ShaderNodeValue")
        met_node.outputs[0].default_value = metallic
        met_sock = met_node.outputs[0]

        nrm_sock = None
        if pbr.get("displacement"):
            dn = self.node("ShaderNodeTexImage")
            dn.image = load_image(pbr["displacement"], non_color=True)
            self.link(tvec, dn.inputs["Vector"])
            bump = self.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = micro_bump_strength
            bump.inputs["Distance"].default_value = micro_bump_dist
            self.link(dn.outputs["Color"], bump.inputs["Height"])
            nrm_sock = bump.outputs["Normal"]

        return base_col, rough_sock, met_sock, nrm_sock


def bake_pbr_textures(
    obj: bpy.types.Object,
    builders: List[MaterialSpecBuilder],
    prefix: str,
    res: int = 2048,
    ao_distance: float = 0.14,
    ao_samples: int = 96,
    extra_bc_variants: Optional[Dict[str, str]] = None,
    worker_name: str = "weapons-props",
) -> Dict[str, Path]:
    """Bake full PBR set (BC, NormalGL, NormalDX, Roughness, Metallic, AO + optional BC variants)
    inside GpuBakeSlot(max_slots=2) directly onto UVMap."""
    scene = bpy.context.scene
    dev = setup_cycles(scene, samples=16)
    print(f"[bake:{prefix}] device={dev}, res={res}", flush=True)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = ao_distance

    _activate(obj)
    obj.data.uv_layers.active = obj.data.uv_layers["UVMap"]
    obj.data.uv_layers["UVMap"].active_render = True

    passes: List[Tuple[str, str, int, Optional[str]]] = [
        ("bc", "EMIT", 4, "bc"),
        ("roughness", "EMIT", 2, "roughness"),
        ("metallic", "EMIT", 2, "metallic"),
        ("normal", "NORMAL", 16, None),
        ("ao", "AO", ao_samples, None),
        ("ao_mult", "EMIT", 2, "ao_mult"),
    ]
    if extra_bc_variants:
        for vkey, sock_key in extra_bc_variants.items():
            passes.append((vkey, "EMIT", 4, sock_key))

    raw: Dict[str, np.ndarray] = {}
    with GpuBakeSlot(worker_name=worker_name, max_slots=2):
        for pkey, btype, spp, sock_key in passes:
            img = bpy.data.images.new(f"{prefix}_{pkey}_bake", res, res, alpha=True, float_buffer=True)
            img.colorspace_settings.name = "Non-Color"
            img.generated_color = (0.0, 0.0, 0.0, 0.0)

            for b in builders:
                b.bake_tex.image = img
                b.nt.nodes.active = b.bake_tex
                b.bake_tex.select = True
                # Clear existing output link
                for lk in list(b.out.inputs["Surface"].links):
                    b.nt.links.remove(lk)
                if btype == "EMIT":
                    sock = b.sockets.get(sock_key)
                    for lk in list(b.emit.inputs["Color"].links):
                        b.nt.links.remove(lk)
                    if sock is None:
                        default = (1.0, 1.0, 1.0, 1.0) if sock_key == "ao_mult" else (0.0, 0.0, 0.0, 1.0)
                        b.emit.inputs["Color"].default_value = default
                    else:
                        b.nt.links.new(sock, b.emit.inputs["Color"])
                    b.nt.links.new(b.emit.outputs["Emission"], b.out.inputs["Surface"])
                else:
                    # NORMAL or AO uses bsdf with normal wired
                    b.nt.links.new(b.bsdf.outputs["BSDF"], b.out.inputs["Surface"])

            scene.cycles.samples = spp
            kw = {"type": btype}
            if btype == "NORMAL":
                kw["normal_space"] = "TANGENT"
            with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
                bpy.ops.object.bake(**kw)
            raw[pkey] = _img_to_np(img)
            bpy.data.images.remove(img)
            print(f"[bake:{prefix}] baked {pkey} ({spp} spp)", flush=True)

    cover = raw["bc"][..., 3] > 0.5
    u8 = lambda a: np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)  # noqa: E731

    # AO combined with sculpted filigree cavity mask
    ao = np.clip(raw["ao"][..., 0] * np.clip(raw["ao_mult"][..., 0], 0.15, 1.0), 0.0, 1.0)
    ao = _dilate_rgba(ao[..., None], cover, iters=10)[..., 0]
    ao[~cover] = 1.0

    # Normal GL & DX
    nrm_gl = raw["normal"][..., :3].copy()
    nrm_gl[~cover] = (0.5, 0.5, 1.0)
    nrm_gl = _dilate_rgba(nrm_gl, cover, iters=10)
    nrm_gl[~cover] = (0.5, 0.5, 1.0)
    nrm_dx = nrm_gl.copy()
    nrm_dx[..., 1] = 1.0 - nrm_dx[..., 1]

    # Validate normal Z health
    bad_z = float(np.mean(nrm_dx[cover][..., 2] < 0.5)) * 100.0
    print(f"[bake:{prefix}] NormalDX bad_z={bad_z:.2f}%", flush=True)
    assert bad_z < 2.0, f"NormalDX bad_z={bad_z:.2f}% >= 2.0%"

    # Roughness & Metallic
    rough = np.clip(_dilate_rgba(raw["roughness"][..., :1], cover, iters=10)[..., 0], 0.04, 0.99)
    metal = np.clip(_dilate_rgba(raw["metallic"][..., :1], cover, iters=10)[..., 0], 0.0, 1.0)

    # Base Color (linear -> sRGB) with very gentle AO crevice grounding (20%) so direct-lit recesses stay crisp
    bc_lin = raw["bc"][..., :3].copy()
    bc_lin = bc_lin * (0.80 + 0.20 * ao[..., None])
    bc_srgb = _linear_to_srgb(_dilate_rgba(bc_lin, cover, iters=10))

    paths = {
        "bc": TEX_DIR / f"T_{prefix}_BC.png",
        "normal_gl": TEX_DIR / f"T_{prefix}_NormalGL.png",
        "normal_dx": TEX_DIR / f"T_{prefix}_NormalDX.png",
        "roughness": TEX_DIR / f"T_{prefix}_Roughness.png",
        "metallic": TEX_DIR / f"T_{prefix}_Metallic.png",
        "ao": TEX_DIR / f"T_{prefix}_AO.png",
    }
    Image.fromarray(u8(bc_srgb), "RGB").save(paths["bc"])
    Image.fromarray(u8(nrm_gl), "RGB").save(paths["normal_gl"])
    Image.fromarray(u8(nrm_dx), "RGB").save(paths["normal_dx"])
    Image.fromarray(u8(rough), "L").save(paths["roughness"])
    Image.fromarray(u8(metal), "L").save(paths["metallic"])
    Image.fromarray(u8(ao), "L").save(paths["ao"])

    if extra_bc_variants:
        for vkey in extra_bc_variants:
            v_lin = raw[vkey][..., :3] * (0.80 + 0.20 * ao[..., None])
            v_srgb = _linear_to_srgb(_dilate_rgba(v_lin, cover, iters=10))
            vpath = TEX_DIR / f"T_{prefix}_{vkey}_BC.png"
            Image.fromarray(u8(v_srgb), "RGB").save(vpath)
            paths[f"bc_{vkey}"] = vpath

    return paths


def assign_materials_preserve_indices(obj: bpy.types.Object, mats: List[bpy.types.Material]) -> None:
    """Assign material slots onto `obj` WITHOUT wiping polygon material_index values!"""
    me = obj.data
    saved_idx = [p.material_index for p in me.polygons]
    while len(me.materials) < len(mats):
        me.materials.append(None)
    while len(me.materials) > len(mats):
        me.materials.pop()
    for i, m in enumerate(mats):
        me.materials[i] = m
    for p, idx in zip(me.polygons, saved_idx):
        p.material_index = min(idx, len(mats) - 1)
    counts = {}
    for idx in saved_idx:
        counts[idx] = counts.get(idx, 0) + 1
    print(f"[mats] {obj.name} slot face counts: {counts}", flush=True)


def wire_final_baked_materials(
    obj: bpy.types.Object,
    slot_names: List[str],
    baked: Dict[str, Path],
    specular_by_slot: Optional[List[float]] = None,
    use_metallic_map: bool = True,
) -> None:
    """Replace baking node trees with clean UE5-matched baked PBR Principled BSDF materials."""
    img_bc = load_image(baked["bc"], non_color=False)
    img_nrm = load_image(baked["normal_gl"], non_color=True)
    img_rgh = load_image(baked["roughness"], non_color=True)
    img_ao = load_image(baked["ao"], non_color=True)
    img_met = load_image(baked["metallic"], non_color=True) if use_metallic_map and "metallic" in baked else None

    new_mats: List[bpy.types.Material] = []
    for idx, mname in enumerate(slot_names):
        mat = bpy.data.materials.new(mname)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"

        # Base Color * subtle AO (45% AO weight in Cycles preview; UE5 uses separate AO channel)
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = img_bc
        nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

        t_ao = nt.nodes.new("ShaderNodeTexImage")
        t_ao.image = img_ao
        nt.links.new(uv.outputs["UV"], t_ao.inputs["Vector"])

        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.clamp_result = True
        ao_mix.inputs[0].default_value = 0.45
        rgba_in = [s for s in ao_mix.inputs if s.type == "RGBA"]
        rgba_out = [s for s in ao_mix.outputs if s.type == "RGBA"]
        nt.links.new(t_bc.outputs["Color"], rgba_in[0])
        nt.links.new(t_ao.outputs["Color"], rgba_in[1])
        nt.links.new(rgba_out[0], bsdf.inputs["Base Color"])

        t_rgh = nt.nodes.new("ShaderNodeTexImage")
        t_rgh.image = img_rgh
        nt.links.new(uv.outputs["UV"], t_rgh.inputs["Vector"])
        nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

        if img_met is not None:
            t_met = nt.nodes.new("ShaderNodeTexImage")
            t_met.image = img_met
            nt.links.new(uv.outputs["UV"], t_met.inputs["Vector"])
            nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])
        else:
            bsdf.inputs["Metallic"].default_value = 0.0

        if specular_by_slot and idx < len(specular_by_slot):
            try:
                bsdf.inputs["Specular IOR Level"].default_value = specular_by_slot[idx]
            except KeyError:
                pass

        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = img_nrm
        nt.links.new(uv.outputs["UV"], t_nrm.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.uv_map = "UVMap"
        nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat["bible_material_id"] = mname
        new_mats.append(mat)
    assign_materials_preserve_indices(obj, new_mats)


def save_clean_blend(obj: bpy.types.Object, blend_path: Path) -> None:
    """Keep only `obj` and its materials/images, pack all, and save."""
    for o in list(bpy.data.objects):
        if o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        bpy.ops.file.pack_all()
    except Exception as exc:
        print("[props_common] pack_all note:", exc, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), relative_remap=True)
    print(f"[save] {blend_path}", flush=True)
