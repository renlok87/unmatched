"""Helmet stage B: Zero-Blur 4K high-to-low Cycles bake from the 5M-face Tripo sculpt onto SK_Helmet.
Wrapped in GpuBakeSlot(worker_name="helmet", max_slots=2).
"""
import bpy, sys, time, os
import numpy as np

REPO = r"c:\Users\ren\WebstormProjects\unmached\unmached"
sys.path.insert(0, REPO + r"\tools\art\modular-swarm")
from core.gpu_lock import GpuBakeSlot

HD = REPO + r"\art\experiments\beowulf-swarm"
WORK = HD + r"\parts\Helmet\work"
TEX = HD + r"\parts\Helmet\export\textures"
os.makedirs(TEX, exist_ok=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RES = int(argv[0]) if argv else 4096
ONLY = argv[1].split(",") if len(argv) > 1 else None
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

bpy.ops.wm.open_mainfile(filepath=WORK + r"\helmet_bake_src.blend")
sc = bpy.context.scene
hp = bpy.data.objects["HP_Helmet"]; lp = bpy.data.objects["SK_Helmet"]

# GPU OptiX
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for d in prefs.devices: d.use = (d.type == "OPTIX")
log("devices", [(d.name, d.type, d.use) for d in prefs.devices])
sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"
sc.cycles.use_denoising = False
if sc.world is None: sc.world = bpy.data.worlds.new("W")
sc.world.light_settings.distance = 0.035  # AO distance in metres (helmet scale)

for flag in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
    setattr(lp, flag, False)

# bake target material on LP
mat = bpy.data.materials.new("BakeTarget"); mat.use_nodes = True
lp.data.materials.clear(); lp.data.materials.append(mat)
nt = mat.node_tree
img_node = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = img_node
uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UVMap"; nt.links.new(uvn.outputs[0], img_node.inputs[0])

def new_img(name, color, noncolor):
    im = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=False)
    im.generated_color = color
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    return im

b = sc.render.bake
b.use_selected_to_active = True
b.cage_extrusion = 0.003
b.max_ray_distance = 0.009
b.margin = 24
b.margin_type = "EXTEND"
b.use_clear = True
for o in bpy.data.objects: o.select_set(o in (hp, lp))
bpy.context.view_layer.objects.active = lp

jobs = [
    ("NormalGL", "NORMAL", (0.5, 0.5, 1.0, 1.0), True, 4),
    ("BaseColor", "DIFFUSE", (0.37, 0.38, 0.40, 1.0), False, 4),
    ("Roughness", "ROUGHNESS", (0.45, 0.45, 0.45, 1.0), True, 4),
    ("AO", "AO", (1.0, 1.0, 1.0, 1.0), True, 96),
]
out = {}
with GpuBakeSlot(worker_name="helmet", max_slots=2):
    for name, btype, col, nc, spp in jobs:
        if ONLY and name not in ONLY: continue
        im = new_img("T_Helmet_" + name, col, nc)
        img_node.image = im
        sc.cycles.samples = spp
        kw = dict(type=btype)
        if btype == "NORMAL":
            b.normal_space = "TANGENT"; b.normal_r, b.normal_g, b.normal_b = "POS_X", "POS_Y", "POS_Z"
        if btype == "DIFFUSE":
            b.use_pass_direct = False; b.use_pass_indirect = False; b.use_pass_color = True
            kw["pass_filter"] = {"COLOR"}
        log("bake", name)
        bpy.ops.object.bake(**kw)
        p = os.path.join(TEX, f"T_Helmet_{name}.png")
        im.filepath_raw = p; im.file_format = "PNG"; im.save()
        out[name] = im
        log("saved", p)

def px(im):
    a = np.empty(RES * RES * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(RES, RES, 4)

def save_arr(name, arr, noncolor=True):
    im = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    im.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    p = os.path.join(TEX, name + ".png"); im.filepath_raw = p; im.file_format = "PNG"; im.save(); log("saved", p)

if "NormalGL" in out:
    n = px(out["NormalGL"]).copy(); n[..., 1] = 1.0 - n[..., 1]
    save_arr("T_Helmet_NormalDX", n)
    nb = px(out["NormalGL"])[..., 2]; log("normal B<0.5 pct", float((nb < 0.5).mean() * 100))
if "BaseColor" in out:
    # gold knotwork mask from baked albedo (saturated warm hue) for iron/gold material split
    c = px(out["BaseColor"])  # pixels of byte sRGB image are linear floats? keep generic: work in stored space
    r, g, bl = c[..., 0], c[..., 1], c[..., 2]
    mx = np.maximum(np.maximum(r, g), bl); mn = np.minimum(np.minimum(r, g), bl)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    warm = (r > bl * 1.15) & (r >= g * 0.9)
    m = np.clip((sat - 0.18) / 0.20, 0, 1) * warm
    mask = np.stack([m, m, m, np.ones_like(m)], -1)
    save_arr("T_Helmet_GoldMask", mask)
    log("gold mask mean", float(m.mean()), "sat p50/p90", float(np.percentile(sat, 50)), float(np.percentile(sat, 90)))
log("done")
