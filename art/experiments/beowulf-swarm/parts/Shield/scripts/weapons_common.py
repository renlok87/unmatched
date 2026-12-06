"""Shared hard-surface build / UV / bake / material helpers for the Beowulf `weapons` worker.

Owned by swarm worker `weapons` (modules Sword + Shield). Identical copy lives in
parts/Shield/scripts/weapons_common.py. Runs inside headless Blender 5.2.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

REPO = Path(__file__).resolve().parents[6]
SWARM_TOOLS = REPO / "tools" / "art" / "modular-swarm"
if str(SWARM_TOOLS) not in sys.path:
    sys.path.insert(0, str(SWARM_TOOLS))

from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from PIL import Image  # noqa: E402

from core.gpu_lock import GpuBakeSlot  # noqa: E402
from core.pbr_library import hex_to_linear_rgb, resolve_cc0_pbr  # noqa: E402

HERO_DIR = REPO / "art" / "experiments" / "beowulf-swarm"
CONTRACT = HERO_DIR / "contract"


def rel(p: Path) -> str:
    return Path(p).resolve().relative_to(REPO).as_posix()


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------- scene
def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


# ----------------------------------------------------------------------------- geometry
def basis_for(axis: Vector) -> Tuple[Vector, Vector]:
    a = axis.normalized()
    helper = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = a.cross(helper).normalized()
    v = a.cross(u).normalized()
    return u, v


def loft(bm, rings: Sequence[Sequence[Vector]], mat: int, cap0: bool = True, cap1: bool = True,
         closed: bool = True) -> List:
    """Connect consecutive rings with quads (pole rings of length 1 -> triangle fans)."""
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
            assert n == len(b), (n, len(b))
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    for cap, ring in ((cap0, vr[0]), (cap1, vr[-1])):
        if cap and len(ring) > 2:
            if len(ring) <= 4:
                faces.append(bm.faces.new(ring))
            else:
                c = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
                for i in range(len(ring)):
                    faces.append(bm.faces.new((ring[i], ring[(i + 1) % len(ring)], c)))
    for f in faces:
        f.material_index = mat
    return faces


def lathe(bm, profile: Sequence[Tuple[float, float]], center: Vector, axis: Vector, seg: int, mat: int,
          closed_profile: bool = False, phase: float = 0.0, cap0: bool = False, cap1: bool = False) -> List:
    """Revolve (radius, axial) profile points around `axis` through `center`."""
    ax = axis.normalized()
    u, v = basis_for(ax)
    rings = []
    for r, a in profile:
        if r <= 1e-7:
            rings.append([center + ax * a])
        else:
            ring = []
            for i in range(seg):
                ph = phase + 2.0 * math.pi * i / seg
                ring.append(center + ax * a + (u * math.cos(ph) + v * math.sin(ph)) * r)
            rings.append(ring)
    if closed_profile:
        rings.append(rings[0])
        # re-use first ring verts: build manually to share verts
        vr = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings[:-1]]
        vr.append(vr[0])
        faces = []
        for a, b in zip(vr[:-1], vr[1:]):
            n = len(a)
            for i in range(n):
                j = (i + 1) % n
                faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
        for f in faces:
            f.material_index = mat
        return faces
    return loft(bm, rings, mat, cap0=cap0, cap1=cap1, closed=True)


def rivet(bm, pos: Vector, normal: Vector, mat: int, r: float = 0.005, h: float = 0.004, seg: int = 8,
          sink: float = 0.0008) -> List:
    """Crisp forged dome rivet (closed shell, sunk slightly into the host surface)."""
    prof = [(r, -sink), (r * 0.97, h * 0.30), (r * 0.70, h * 0.78), (0.0, h)]
    return lathe(bm, prof, pos, normal, seg, mat, cap0=True)


def hammered_rivet(bm, pos: Vector, normal: Vector, mat: int, r: float = 0.0058, h: float = 0.0026, seg: int = 8,
                   sink: float = 0.0007) -> List:
    """Flattened forged-iron hammered Viking rivet (wide seated base, low bevelled cap, fewer tris)."""
    prof = [(r, -sink), (r * 0.94, h * 0.48), (r * 0.56, h * 0.94), (0.0, h)]
    return lathe(bm, prof, pos, normal, seg, mat, cap0=True)


def flat_washer_rivet(bm, pos: Vector, normal: Vector, mat: int, r: float = 0.0044, h: float = 0.0014, seg: int = 6,
                      sink: float = 0.0005) -> List:
    """Low hammered clench-washer rivet for shield back rim (hexagonal forged head)."""
    prof = [(r, -sink), (r * 0.88, h * 0.75), (0.0, h)]
    return lathe(bm, prof, pos, normal, seg, mat, cap0=True)


def new_bm():
    bm = bmesh.new()
    bm.faces.layers.int.new("sharp_deg")  # create before any face exists (layer creation invalidates refs)
    return bm


def tag_sharp(bm, faces, deg: int) -> None:
    lay = bm.faces.layers.int.get("sharp_deg")
    for f in faces:
        f[lay] = int(deg)


def finalize_bmesh(bm) -> None:
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def bm_to_object(bm, name: str, link: bool = True) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    if link:
        bpy.context.scene.collection.objects.link(obj)
    return obj


def triangulate_ngons(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(obj.data)
    bm.free()


def _activate(obj: bpy.types.Object) -> None:
    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def apply_modifier(obj: bpy.types.Object, name: str) -> None:
    _activate(obj)
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=name)


def join(objs: List[bpy.types.Object], name: str) -> bpy.types.Object:
    target = objs[0]
    _activate(target)
    for o in objs[1:]:
        o.select_set(True)
    with bpy.context.temp_override(active_object=target, object=target, selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    target.name = name
    target.data.name = name
    return target


def hard_surface_normals(obj: bpy.types.Object, sharp_deg: float = 32.0) -> None:
    """Angle-based sharp edges + WeightedNormal (face-area, keep sharp) baked into custom normals.

    If the mesh carries an int face attribute `sharp_deg`, it overrides the threshold per part.
    """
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
    m = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    m.mode = "FACE_AREA"
    m.weight = 50
    m.keep_sharp = True
    m.thresh = 0.01
    apply_modifier(obj, m.name)


# ----------------------------------------------------------------------------- UVs
def unwrap_dual_uv(obj: bpy.types.Object, angle_deg: float = 60.0, margin: float = 0.004,
                   tile_axes: str = "grain_z") -> None:
    me = obj.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    _activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    try:
        bpy.ops.uv.average_islands_scale()
    except Exception:
        pass
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")

    # UVTile: per-face dominant-axis box projection in REAL METERS (grain/streaks along local Z).
    tile = me.uv_layers.new(name="UVTile")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                uv = (co.z, co.y)
            elif ax == 1:
                uv = (co.z, co.x)
            else:
                uv = (co.y, co.x)
            tile.data[li].uv = uv
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True


# ----------------------------------------------------------------------------- textures
def make_plait_png(path: Path, size: int = 512, strands: int = 2, border: bool = True) -> Path:
    """Norse interlace (plaitwork) relief height tile, seamless along V (one width-unit long)."""
    n = strands
    u = (np.arange(size) + 0.5) / size
    v = (np.arange(size) + 0.5) / size
    U, V = np.meshgrid(u, v)
    s = U * n
    t = V * 2.0  # one tile = 2 cells along V -> seamless repeat (weave parity preserved)
    a0 = (s + t)
    b0 = (s - t)
    a = a0 + 0.14 * np.sin(np.pi * b0)  # curved, flowing strands (Urnes-like) instead of a straight lattice
    b = b0 + 0.14 * np.sin(np.pi * a0)
    ia = np.floor(a)
    ib = np.floor(b)
    da = np.abs(a - ia - 0.5) / math.sqrt(2.0)
    db = np.abs(b - ib - 0.5) / math.sqrt(2.0)
    w = 0.20
    def prof(d):
        x = np.clip(1.0 - (d / w) ** 2, 0.0, 1.0)
        return np.sqrt(x)
    ha = prof(da)
    hb = prof(db)
    a_over = ((ia + ib) % 2) == 0
    both = (ha > 0) & (hb > 0)
    h = np.maximum(ha, hb)
    h = np.where(both & a_over, np.maximum(ha, hb * 0.45), h)
    h = np.where(both & ~a_over, np.maximum(hb, ha * 0.45), h)
    # carved outline groove around each strand
    edge = ((da > w) & (da < w + 0.05)) | ((db > w) & (db < w + 0.05))
    h = np.where((h <= 0) & edge, -0.25, h)
    if border:
        bd = np.minimum(U, 1.0 - U)
        h = np.where(bd < 0.05, 0.85, h)
        h = np.where((bd >= 0.05) & (bd < 0.075), -0.3, h)
    h = (h + 0.3) / 1.3
    img = Image.fromarray(np.clip(h * 255.0, 0, 255).astype(np.uint8), mode="L")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def load_image(path: Path, non_color: bool = True) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


# ----------------------------------------------------------------------------- node helpers
class NB:
    """Tiny node-graph builder."""

    def __init__(self, mat: bpy.types.Material):
        try:
            mat.use_nodes = True
        except Exception:
            pass
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def node(self, kind: str, **props):
        n = self.nt.nodes.new(kind)
        n.location = (self.x, 0)
        self.x += 40
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def _in(self, sock, val):
        if isinstance(val, (int, float)):
            sock.default_value = val
        elif isinstance(val, (tuple, list)):
            sock.default_value = val
        else:
            self.link(val, sock)

    def math(self, op: str, a, b=0.0, clamp: bool = False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(n.inputs[0], a)
        if len(n.inputs) > 1:
            self._in(n.inputs[1], b)
        return n.outputs[0]

    def vmath(self, op: str, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self._in(n.inputs[0], a)
        if b is not None:
            self._in(n.inputs[1], b)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs[0]

    def obj_xyz(self):
        tc = self.node("ShaderNodeTexCoord")
        sep = self.node("ShaderNodeSeparateXYZ")
        self.link(tc.outputs["Object"], sep.inputs[0])
        return sep.outputs[0], sep.outputs[1], sep.outputs[2], tc.outputs["Object"]

    def combine(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        self._in(n.inputs[0], x)
        self._in(n.inputs[1], y)
        self._in(n.inputs[2], z)
        return n.outputs[0]

    def image(self, img: bpy.types.Image, vec=None, extension: str = "REPEAT"):
        n = self.node("ShaderNodeTexImage")
        n.image = img
        n.extension = extension
        if vec is not None:
            self.link(vec, n.inputs["Vector"])
        return n

    def uvmap(self, name: str):
        n = self.node("ShaderNodeUVMap")
        n.uv_map = name
        return n.outputs["UV"]

    def band(self, val, lo: float, hi: float):
        """1 inside [lo, hi] else 0."""
        g = self.math("GREATER_THAN", val, lo)
        l = self.math("LESS_THAN", val, hi)
        return self.math("MULTIPLY", g, l)

    def noise(self, vec, scale: float, detail: float = 4.0, rough: float = 0.55):
        n = self.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        self.link(vec, n.inputs["Vector"])
        return n.outputs["Fac"]

    def voronoi(self, vec, scale: float):
        n = self.node("ShaderNodeTexVoronoi")
        n.inputs["Scale"].default_value = scale
        self.link(vec, n.inputs["Vector"])
        return n.outputs["Distance"]

    def output(self):
        return self.node("ShaderNodeOutputMaterial")


# ----------------------------------------------------------------------------- bake
def setup_cycles(scene, samples: int = 64) -> str:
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
    except Exception as exc:  # pragma: no cover
        print("[weapons] GPU setup failed, CPU fallback:", exc)
    scene.cycles.samples = samples
    scene.render.bake.margin = 12
    scene.render.bake.use_clear = True
    scene.render.bake.target = "IMAGE_TEXTURES"
    return dev


HeightFn = Callable[[NB], object]  # returns height socket (0..1-ish) ; may return None


def _bake_material(name: str, kind: str, bake_img: bpy.types.Image, height_fn: Optional[HeightFn],
                   bump_dist: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nb = NB(mat)
    out = nb.output()
    if kind == "normal":
        bsdf = nb.node("ShaderNodeBsdfPrincipled")
        if height_fn is not None:
            h = height_fn(nb)
            bump = nb.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 1.0
            bump.inputs["Distance"].default_value = bump_dist
            nb.link(h, bump.inputs["Height"])
            nb.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nb.link(bsdf.outputs[0], out.inputs["Surface"])
    elif kind == "ao":
        bsdf = nb.node("ShaderNodeBsdfDiffuse")
        nb.link(bsdf.outputs[0], out.inputs["Surface"])
    elif kind == "height":
        em = nb.node("ShaderNodeEmission")
        if height_fn is not None:
            h = height_fn(nb)
            nb.link(h, em.inputs["Color"])
        else:
            em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        nb.link(em.outputs[0], out.inputs["Surface"])
    elif kind == "ao_mult":
        em = nb.node("ShaderNodeEmission")
        if height_fn is not None:
            h = height_fn(nb)
            nb.link(h, em.inputs["Color"])
        else:
            em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        nb.link(em.outputs[0], out.inputs["Surface"])
    elif kind == "pointiness":
        em = nb.node("ShaderNodeEmission")
        geo = nb.node("ShaderNodeNewGeometry")
        nb.link(geo.outputs["Pointiness"], em.inputs["Color"])
        nb.link(em.outputs[0], out.inputs["Surface"])
    tex = nb.image(bake_img)
    nb.nt.nodes.active = tex
    tex.select = True
    return mat


def _img_to_np(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(h, w, 4)[::-1].copy()  # top-down


def bake_maps(obj: bpy.types.Object, prefix: str, tex_dir: Path, work_dir: Path,
              height_fns: Dict[int, Optional[HeightFn]], bump_dist: float, ao_distance: float,
              res: int = 2048, worker: str = "weapons",
              ao_mult_fns: Optional[Dict[int, Optional[HeightFn]]] = None) -> Dict[str, Path]:
    """Cycles OptiX bakes (normal w/ procedural relief, AO, height, pointiness[, ao_mult]) -> 2K PNG maps."""
    scene = bpy.context.scene
    dev = setup_cycles(scene)
    print(f"[weapons] bake device: {dev}", flush=True)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = ao_distance
    tex_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    final_mats = list(obj.data.materials)
    nslots = len(final_mats)
    results: Dict[str, np.ndarray] = {}
    _activate(obj)
    passes = [("normal", "NORMAL", 16), ("ao", "AO", 128), ("height", "EMIT", 1), ("pointiness", "EMIT", 1)]
    if ao_mult_fns:
        passes.append(("ao_mult", "EMIT", 1))
    with GpuBakeSlot(worker_name=worker, max_slots=2):
        for kind, btype, spp in passes:
            img = bpy.data.images.new(f"{prefix}_{kind}_bake", res, res, alpha=True, float_buffer=True)
            img.colorspace_settings.name = "Non-Color"
            img.generated_color = (1.0, 1.0, 1.0, 0.0) if kind == "ao_mult" else (0.0, 0.0, 0.0, 0.0)
            bd = (lambda i: bump_dist.get(i, 0.0008)) if isinstance(bump_dist, dict) else (lambda i: bump_dist)
            fns = ao_mult_fns if kind == "ao_mult" else height_fns
            tmp = [_bake_material(f"BAKE_{kind}_{i}", kind, img, (fns or {}).get(i), bd(i)) for i in range(nslots)]
            for i, m in enumerate(tmp):
                obj.data.materials[i] = m
            scene.cycles.samples = spp
            kw = {"type": btype}
            if btype == "NORMAL":
                kw.update(normal_space="TANGENT")
            with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
                bpy.ops.object.bake(**kw)
            results[kind] = _img_to_np(img)
            print(f"[weapons] baked {kind}", flush=True)
    for i, m in enumerate(final_mats):
        obj.data.materials[i] = m

    cover = results["pointiness"][..., 3] > 0.5
    # --- normal (OpenGL tangent space), background flat
    nrm = results["normal"][..., :3]
    hgt = results["height"][..., 0]
    if float(np.std(nrm[cover][:, :2])) < 0.004:
        # Fallback: derive tangent-space normal from the baked relief height (UV-aligned gradient).
        print("[weapons] WARNING: bump-normal bake flat -> deriving normal from baked height", flush=True)
        k = (max(bump_dist.values()) if isinstance(bump_dist, dict) else bump_dist) * res * 6.0
        gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5 * k
        gy = (np.roll(hgt, 1, 0) - np.roll(hgt, -1, 0)) * 0.5 * k
        nz = 1.0 / np.sqrt(1.0 + gx * gx + gy * gy)
        nrm = np.stack([0.5 - 0.5 * gx * nz, 0.5 - 0.5 * gy * nz, 0.5 + 0.5 * nz], axis=-1)
    nrm[~cover] = (0.5, 0.5, 1.0)
    # --- AO
    ao = results["ao"][..., 0]
    # --- cavity: geometric pointiness contrast + multi-scale relief laplacian
    pt = results["pointiness"][..., 0]
    lap1 = (np.roll(hgt, 1, 0) + np.roll(hgt, -1, 0) + np.roll(hgt, 1, 1) + np.roll(hgt, -1, 1) - 4.0 * hgt)
    lap2 = (np.roll(hgt, 2, 0) + np.roll(hgt, -2, 0) + np.roll(hgt, 2, 1) + np.roll(hgt, -2, 1) - 4.0 * hgt)
    lap = np.where(cover, 0.65 * lap1 + 0.35 * lap2, 0.0)
    cav = 1.0 - np.clip((0.5 - pt) * 3.0, 0.0, 0.55) - np.clip(lap * 7.5, 0.0, 0.50) + np.clip(-lap * 2.5, 0.0, 0.14)
    if "ao_mult" in results:
        am = np.clip(results["ao_mult"][..., 0], 0.05, 1.0)
        ao = np.where(cover, ao * am, 1.0)
        cav = np.where(cover, cav * (0.25 + 0.75 * am), 1.0)
    ao = np.clip(ao, 0.0, 1.0)
    ao[~cover] = 1.0
    cav = np.clip(cav, 0.0, 1.0)
    cav[~cover] = 1.0

    paths = {
        "normal_gl": tex_dir / f"T_{prefix}_Normal_GL.png",
        "normal_dx": tex_dir / f"T_{prefix}_Normal_DX.png",
        "ao": tex_dir / f"T_{prefix}_AO.png",
        "cavity": tex_dir / f"T_{prefix}_Cavity.png",
        "height": work_dir / f"{prefix}_relief_height.png",
    }
    u8 = lambda a: np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)  # noqa: E731
    Image.fromarray(u8(nrm), "RGB").save(paths["normal_gl"])
    ndx = nrm.copy()
    ndx[..., 1] = 1.0 - ndx[..., 1]
    Image.fromarray(u8(ndx), "RGB").save(paths["normal_dx"])
    Image.fromarray(u8(ao), "L").save(paths["ao"])
    Image.fromarray(u8(cav), "L").save(paths["cavity"])
    hn = np.where(cover, hgt, 0.0)
    Image.fromarray(u8(np.clip(hn, 0, 1)), "L").save(paths["height"])
    return paths


# ----------------------------------------------------------------------------- final materials
def build_final_material(mat_id: str, spec: Dict, baked: Dict[str, Path], extra_rough: float = 0.0,
                         albedo_scale: float = 1.0, desat: float = 0.0, occ_boost: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_id)
    nb = NB(mat)
    out = nb.output()
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    pbr = resolve_cc0_pbr(spec["cc0_pbr_id"])
    tile_uv = nb.uvmap("UVTile")
    mp = nb.node("ShaderNodeMapping")
    s = 1.0 / float(spec.get("tile_scale_m", 0.25))
    mp.inputs["Scale"].default_value = (s, s, s)
    nb.link(tile_uv, mp.inputs["Vector"])
    tvec = mp.outputs[0]
    uv0 = nb.uvmap("UVMap")

    tint = hex_to_linear_rgb(spec["base_tint_hex"])
    tl = 0.2126 * tint[0] + 0.7152 * tint[1] + 0.0722 * tint[2]
    tint = tuple(albedo_scale * (c + (tl - c) * desat) for c in tint)
    # base colour: tint x normalised CC0 albedo luminance (keeps real scanned breakup, bible hue)
    if pbr.get("color"):
        col = nb.image(load_image(pbr["color"], non_color=False), tvec)
        lum = nb.node("ShaderNodeRGBToBW")
        nb.link(col.outputs["Color"], lum.inputs[0])
        # normalise by the scan's real mean luminance -> average albedo == 0.9 x bible tint
        g = np.asarray(Image.open(pbr["color"]).convert("L").resize((256, 256)), dtype=np.float32) / 255.0
        mean_lin = float(np.mean(np.where(g <= 0.04045, g / 12.92, ((g + 0.055) / 1.055) ** 2.4)))
        k = 0.9 / max(0.02, mean_lin)
        lumv = nb.math("ADD", nb.math("MULTIPLY", lum.outputs[0], k * 0.7), 0.27)
        sc = nb.node("ShaderNodeVectorMath", operation="SCALE")
        sc.inputs[0].default_value = tint
        nb.link(lumv, sc.inputs["Scale"])
        base = sc.outputs[0]
    else:
        sc = nb.node("ShaderNodeVectorMath", operation="SCALE")
        sc.inputs[0].default_value = tint
        sc.inputs["Scale"].default_value = 1.0
        base = sc.outputs[0]
    # AO + cavity multiply (bible strengths)
    ao = nb.image(load_image(baked["ao"]), uv0)
    cav = nb.image(load_image(baked["cavity"]), uv0)
    aos = float(spec.get("ao_strength", 0.85))
    cvs = float(spec.get("cavity_strength", 0.7))
    aof = nb.math("ADD", nb.math("MULTIPLY", ao.outputs["Color"], aos), 1.0 - aos)
    cvf = nb.math("ADD", nb.math("MULTIPLY", cav.outputs["Color"], cvs), 1.0 - cvs)
    occ = nb.math("MULTIPLY", aof, cvf)
    if occ_boost != 1.0:
        occ = nb.math("POWER", occ, occ_boost)
    s2 = nb.node("ShaderNodeVectorMath", operation="SCALE")
    nb.link(base, s2.inputs[0])
    nb.link(occ, s2.inputs["Scale"])
    nb.link(s2.outputs[0], bsdf.inputs["Base Color"])

    # roughness: CC0 roughness remapped to bible range, cavities slightly rougher
    rlo, rhi = spec.get("roughness_range", [0.4, 0.7])
    if pbr.get("roughness"):
        rt = nb.image(load_image(pbr["roughness"]), tvec)
        rmap = nb.node("ShaderNodeMapRange")
        nb.link(rt.outputs["Color"], rmap.inputs["Value"])
        rmap.inputs["To Min"].default_value = rlo
        rmap.inputs["To Max"].default_value = rhi
        rough = nb.math("ADD", rmap.outputs[0], nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, cav.outputs["Color"]), 0.25))
        rough = nb.math("ADD", rough, extra_rough, clamp=True)
        nb.link(rough, bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.5 * (rlo + rhi)
    bsdf.inputs["Metallic"].default_value = float(spec.get("metallic", 0.0))
    try:
        bsdf.inputs["Specular IOR Level"].default_value = float(spec.get("specular", 0.5))
    except KeyError:
        pass

    # normals: baked 2K relief normal (UVMap) + real CC0 micro-height bump (UVTile)
    nm_img = load_image(baked["normal_gl"])
    nmt = nb.image(nm_img, uv0)
    nmap = nb.node("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nb.link(nmt.outputs["Color"], nmap.inputs["Color"])
    if pbr.get("displacement"):
        dt = nb.image(load_image(pbr["displacement"]), tvec)
        bump = nb.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.0012
        nb.link(dt.outputs["Color"], bump.inputs["Height"])
        nb.link(nmap.outputs["Normal"], bump.inputs["Normal"])
        nb.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        nb.link(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    mat["bible_material_id"] = mat_id
    mat["cc0_folder"] = str(pbr.get("folder"))
    return mat


def material_slot_entries(slot_ids: List[str], specs: Dict[str, Dict], baked: Dict[str, Path]) -> List[Dict]:
    out = []
    for i, mid in enumerate(slot_ids):
        pbr = resolve_cc0_pbr(specs[mid]["cc0_pbr_id"])
        bt = {
            "normal_gl": rel(baked["normal_gl"]),
            "normal_dx": rel(baked["normal_dx"]),
            "ao": rel(baked["ao"]),
            "cavity": rel(baked["cavity"]),
        }
        if pbr.get("color"):
            bt["base_color"] = rel(pbr["color"])
        if pbr.get("roughness"):
            bt["roughness"] = rel(pbr["roughness"])
        out.append({"slot_index": i, "bible_material_id": mid, "cc0_pbr_id": specs[mid]["cc0_pbr_id"],
                    "base_tint_hex": specs[mid]["base_tint_hex"], "baked_textures": bt})
    return out


def write_manifest(module_id: str, obj_name: str, blend: Path, slots: List[Dict], attachment: Dict,
                   script: Path, extra: Dict) -> Path:
    hashes = json.loads((CONTRACT / "contract_hashes.json").read_text(encoding="utf-8"))
    part = HERO_DIR / "parts" / module_id
    mpath = part / "manifest.json"
    old = json.loads(mpath.read_text(encoding="utf-8")) if mpath.is_file() else {}
    man = {
        "schema_version": "1.0.0",
        "module_id": module_id,
        "worker": "weapons",
        "mesh_type": "SM",
        "blend_path": rel(blend),
        "object_name": obj_name,
        "material_slots": slots,
        "attachment": attachment,
        "hide_body_zones": [],
        "input_hashes": {
            "mannequin_sha256": hashes.get("mannequin_sha256") or hashes["mannequin_canonical.blend"],
            "bible_sha256": hashes.get("bible_sha256") or hashes["lookdev_bible.json"],
            "breakdown_sha256": hashes.get("breakdown_sha256") or hashes["character_breakdown.json"],
            "landmarks_sha256": hashes.get("landmarks_sha256") or hashes["landmarks.json"],
            "qa_rig_sha256": hashes.get("qa_rig_sha256") or hashes["qa_studio_rig.blend"],
            "script_sha256": sha256(script),
        },
        "validation": old.get("validation", {"passed": False, "tris": 0, "non_manifold_edges": 0, "ngons": 0,
                                               "max_uv_stretch": 0.0, "max_penetration_mm": 0.0}),
        **extra,
    }
    if "qa_review" in old:
        man["qa_review"] = old["qa_review"]
    mpath.write_text(json.dumps(man, indent=2), encoding="utf-8")
    return mpath


def save_only(obj: bpy.types.Object, blend: Path) -> None:
    """Purge everything except `obj` (+ its materials/images) and save."""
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
    blend.parent.mkdir(parents=True, exist_ok=True)
    try:
        bpy.ops.file.pack_all()
    except Exception as exc:
        print("[weapons] pack_all warning:", exc)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), relative_remap=True)


def load_bible() -> Dict:
    return json.loads((CONTRACT / "lookdev_bible.json").read_text(encoding="utf-8"))["materials"]
