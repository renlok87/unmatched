"""Stage E Large Co-op 3D Frame & Tray builder (SM_MapFrame002_LG & SM_EnvTray_T2_LG).

Builds two production-grade UM_FBX_v1 static meshes and their 2K DirectX PBR texture sets
for the 1637x1131 large co-op boards (`mcminnville-or`, `point-pleasant`):
  - art/mapkit-library/wave34/frame/SM_MapFrame002_LG.fbx
      Inner aperture: exactly 1091.3333 x 754.0000 UU (1637x1131 px at 2/3 UU/px).
      Constant ASSET-MAP-FRAME-002 cross-section (24.0 UU wide, Z -10.0..+12.4 UU),
      outer wood bounds +/-569.667 x +/-401.000 UU, cast-iron corner L-brackets,
      side clasps & rivets strictly inside exclusion +/-571.67 x +/-403.00 UU.
      Material slots: 0=M_MapFrame002_Wood, 1=M_MapFrame002_Iron.
  - art/mapkit-library/wave34/frame/SM_EnvTray_T2_LG.fbx
      Enlarged T2b modular sculpted rocky tray (flat top +/-880.0 x +/-570.0 UU at Z=-3.0,
      placed by UE at offsetY=-50.0, scale 1.0, zero stretching / anisotropy=1.0).
      Includes vertex-color attribute `Col` (R=moss mask, G=chunk rand, B=depth) matching
      M_TableBase_T2b, world-box UV0 (tile 180 UU), zero void see-through.
      Material slot: 0=M_TableBase_T2b.
  - 2K DirectX PBR maps (sRGB BC, linear DirectX N, linear ORM with color chunks stripped):
      T_MapFrame002_LG_Wood_{BC,N,ORM}.png
      T_MapFrame002_LG_Iron_{BC,N,ORM}.png
      T_EnvTray_T2_LG_{BC,N,ORM}.png
      T_EnvTray_T2_LG_Moss_{BC,N}.png
  - Multi-panel Cycles CPU verification contact sheet:
      art/mapkit-library/wave34/previews/sheet_t2_lg_frame_tray.png
  - Build report:
      art/mapkit-library/wave34/frame/frame_tray_build_report.json

Usage (plain Python, launches headless Blender 5.2 LTS automatically):
  python -B tools/art/map_surface/build_large_coop_frame_tray.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
OUT_ROOT = REPO / "art" / "mapkit-library" / "wave34"
FRAME_DIR = OUT_ROOT / "frame"
PREVIEWS_DIR = OUT_ROOT / "previews"
THUMBS_DIR = PREVIEWS_DIR / "thumbs" / "frame_tray"
CC0_RAW = REPO / "art" / "material-library" / "cc0-raw"
T2_EXPORT = REPO / "art" / "pipeline-candidates" / "ASSET-TABLE-BASE-001" / "20261001-tray-t2" / "export"
T2B_EXPORT = REPO / "art" / "pipeline-candidates" / "ASSET-TABLE-BASE-001" / "20261001-tray-t2b" / "export"
T2B_PARAMS_PATH = (
    REPO / "art" / "pipeline-candidates" / "ASSET-TABLE-BASE-001" / "20261001-tray-t2b" / "reports" / "tray-t2b-params.json"
)
FRAME_PARAMS_PATH = (
    REPO / "art" / "pipeline-candidates" / "ASSET-MAP-FRAME-002" / "20261001-frame-v1" / "reports" / "frame-params.json"
)
REPORT_PATH = FRAME_DIR / "frame_tray_build_report.json"
SHEET_PATH = PREVIEWS_DIR / "sheet_t2_lg_frame_tray.png"

# Exact Large Co-op 1637x1131 board constants (matches layout_check.py TRAY_T2_LG)
SRC_W_PX = 1637
SRC_H_PX = 1131
UU_PER_PX = 2.0 / 3.0
MAP_HX = SRC_W_PX * UU_PER_PX * 0.5   # 545.6666667 UU
MAP_HY = SRC_H_PX * UU_PER_PX * 0.5   # 377.0000000 UU
FRAME_UU = 24.0
WOOD_HX = MAP_HX + FRAME_UU           # 569.6666667 UU
WOOD_HY = MAP_HY + FRAME_UU           # 401.0000000 UU
EXCLUSION_HX = 571.67
EXCLUSION_HY = 403.00

TRAY_LG_HX = 880.0
TRAY_LG_HY = 570.0
TRAY_LG_OFFSET_Y = -50.0
TRAY_TOP_Z = -3.0
TRAY_RIM_UU = 20.0

PNG_COLOR_CHUNKS = {b"sRGB", b"gAMA", b"cHRM", b"iCCP"}
TEX_SIZE = 2048


def rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_png_color_chunks(path: Path) -> None:
    """Remove sRGB/gAMA/cHRM/iCCP chunks from linear PNGs (N, ORM) so UE5 reads them strictly linear."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    out = bytearray(data[:8])
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk_end = pos + 12 + length
        if ctype not in PNG_COLOR_CHUNKS:
            out.extend(data[pos:chunk_end])
        pos = chunk_end
    path.write_bytes(bytes(out))


def find_blender(explicit: str | None = None) -> Path:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    if os.environ.get("BLENDER"):
        cands.append(Path(os.environ["BLENDER"]))
    bf = Path(r"C:\Program Files\Blender Foundation")
    if bf.is_dir():
        for d in sorted(bf.glob("Blender 5.*"), reverse=True):
            cands.append(d / "blender.exe")
        for d in sorted(bf.glob("Blender *"), reverse=True):
            cands.append(d / "blender.exe")
    for c in cands:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Could not find Blender 5.x executable.")


# --------------------------------------------------------------------------- Step 1: 2K DirectX PBR textures
def _periodic_noise(size: int, cell: int, seed: int) -> np.ndarray:
    n = max(1, size // cell)
    rng = np.random.default_rng(seed)
    g = rng.random((n, n))
    y, x = np.mgrid[0:size, 0:size] / cell
    x0, y0 = np.floor(x).astype(int) % n, np.floor(y).astype(int) % n
    x1, y1 = (x0 + 1) % n, (y0 + 1) % n
    fx, fy = x - np.floor(x), y - np.floor(y)
    fx, fy = fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy)
    a = g[y0, x0] * (1.0 - fx) + g[y0, x1] * fx
    b = g[y1, x0] * (1.0 - fx) + g[y1, x1] * fx
    return a * (1.0 - fy) + b * fy


def generate_textures() -> dict:
    from PIL import Image

    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    out_meta: dict = {}

    def save_rgb(arr: np.ndarray, path: Path, linear: bool) -> dict:
        u8 = (np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
        Image.fromarray(u8, mode="RGB").save(path, format="PNG", optimize=True)
        if linear:
            strip_png_color_chunks(path)
        return {
            "path": rel(path),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
            "size": [int(arr.shape[1]), int(arr.shape[0])],
            "colorspace": "Linear" if linear else "sRGB",
        }

    # --- 1. Dark carved walnut wood (CC0 ambientCG Wood051, rotated 90 deg CCW so grain runs along V)
    wdir = CC0_RAW / "Wood051"
    w_bc_img = Image.open(wdir / "Wood051_2K-JPG_Color.jpg").convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)
    w_n_img = Image.open(wdir / "Wood051_2K-JPG_NormalDX.jpg").convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)
    w_r_img = Image.open(wdir / "Wood051_2K-JPG_Roughness.jpg").convert("L").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)

    # Rotate 90 CCW so horizontal wood grain becomes vertical (along V, matching T_old_wood / M_MapFrameWood)
    w_bc_rot = w_bc_img.transpose(Image.ROTATE_90)
    w_n_rot = w_n_img.transpose(Image.ROTATE_90)
    w_r_rot = w_r_img.transpose(Image.ROTATE_90)

    w_bc = np.asarray(w_bc_rot, dtype=np.float64) / 255.0
    # Rich dark carved walnut grade (deep warm umber/walnut with crisp grain contrast)
    luma_w = (w_bc @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    w_bc = np.clip((luma_w + (w_bc - luma_w) * 0.85) * 0.72, 0.0, 1.0)

    # Exact DirectX normal rotation for 90 deg CCW raster rotation: R_new = G_old, G_new = 1 - R_old, B_new = B_old
    n_arr = np.asarray(w_n_rot, dtype=np.float64) / 255.0
    n_rot = np.empty_like(n_arr)
    n_rot[..., 0] = n_arr[..., 1]
    n_rot[..., 1] = 1.0 - n_arr[..., 0]
    n_rot[..., 2] = n_arr[..., 2]
    # Re-normalize tangent-space vectors
    nv = n_rot * 2.0 - 1.0
    nv /= np.maximum(np.linalg.norm(nv, axis=2, keepdims=True), 1e-6)
    n_rot = nv * 0.5 + 0.5

    w_r = np.asarray(w_r_rot, dtype=np.float64) / 255.0
    w_r = np.clip(0.42 + 0.40 * w_r, 0.35, 0.88)
    # Subtle grain-crevice AO from wood luminance
    w_ao = np.clip(0.75 + 0.25 * (luma_w[..., 0] / max(float(luma_w.max()), 1e-6)), 0.65, 1.0)
    w_orm = np.stack([w_ao, w_r, np.zeros_like(w_r)], axis=-1)

    out_meta["frame_wood"] = {
        "license": "CC0-1.0 (ambientCG Wood051)",
        "BC": save_rgb(w_bc, FRAME_DIR / "T_MapFrame002_LG_Wood_BC.png", linear=False),
        "N": save_rgb(n_rot, FRAME_DIR / "T_MapFrame002_LG_Wood_N.png", linear=True),
        "ORM": save_rgb(w_orm, FRAME_DIR / "T_MapFrame002_LG_Wood_ORM.png", linear=True),
    }

    # --- 2. Cast-iron brackets/clasps (CC0 ambientCG Metal038 + Metal017 rust, P5b calibrated separation vs dark wood)
    m38 = CC0_RAW / "Metal038"
    m17 = CC0_RAW / "Metal017"
    m_bc = np.asarray(Image.open(m38 / "Metal038_2K-JPG_Color.jpg").convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
    m_rc = np.asarray(Image.open(m17 / "Metal017_2K-JPG_Color.jpg").convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
    m_n = np.asarray(Image.open(m38 / "Metal038_2K-JPG_NormalDX.jpg").convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
    m_r = np.asarray(Image.open(m38 / "Metal038_2K-JPG_Roughness.jpg").convert("L").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0
    m_met = np.asarray(Image.open(m38 / "Metal038_2K-JPG_Metalness.jpg").convert("L").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS), dtype=np.float64) / 255.0

    # Cool brushed/cast iron that clearly separates from dark walnut (mirrors P5b frame-iron-look.json)
    m_luma = (m_bc @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    iron_base = np.clip((m_luma + (m_bc - m_luma) * 0.55) * np.array([0.92, 0.96, 1.04]) * 0.88, 0.0, 1.0)
    rust_base = np.clip(m_rc * 0.52, 0.0, 1.0)

    noise = 0.65 * _periodic_noise(TEX_SIZE, 192, 7) + 0.35 * _periodic_noise(TEX_SIZE, 64, 11)
    thr = np.quantile(noise, 1.0 - 0.18)
    rmask = np.clip((noise - thr) / 0.06, 0.0, 1.0)[..., None]

    i_bc = iron_base * (1.0 - rmask) + rust_base * rmask
    r_norm = (m_r - m_r.min()) / max(float(m_r.max() - m_r.min()), 1e-6)
    i_r = (0.30 + 0.28 * r_norm) * (1.0 - rmask[..., 0]) + 0.88 * rmask[..., 0]
    i_met = np.clip(np.maximum(m_met, 0.82), 0.0, 1.0) * (1.0 - rmask[..., 0])
    i_ao = np.clip(0.88 + 0.12 * r_norm, 0.78, 1.0)
    i_orm = np.stack([i_ao, i_r, i_met], axis=-1)

    out_meta["frame_iron"] = {
        "license": "CC0-1.0 (ambientCG Metal038 + Metal017)",
        "BC": save_rgb(i_bc, FRAME_DIR / "T_MapFrame002_LG_Iron_BC.png", linear=False),
        "N": save_rgb(m_n, FRAME_DIR / "T_MapFrame002_LG_Iron_N.png", linear=True),
        "ORM": save_rgb(i_orm, FRAME_DIR / "T_MapFrame002_LG_Iron_ORM.png", linear=True),
    }

    # --- 3. Tray stone PBR (2K verified T_TableBase_T2 rock set derived from CC0 Rock058) + T2b Moss maps
    tray_meta: dict = {"license": "CC0-1.0 (ambientCG Rock058 + Moss002, matching SM_TableBase_T2b)"}
    for key, linear in (("BC", False), ("N", True), ("ORM", True)):
        src = T2_EXPORT / f"T_TableBase_T2_{key}.png"
        dst = FRAME_DIR / f"T_EnvTray_T2_LG_{key}.png"
        im = Image.open(src).convert("RGB")
        if im.size != (TEX_SIZE, TEX_SIZE):
            im = im.resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)
        arr = np.asarray(im, dtype=np.float64) / 255.0
        tray_meta[key] = save_rgb(arr, dst, linear=linear)
    for key, linear in (("BC", False), ("N", True)):
        src = T2B_EXPORT / f"T_TableBase_T2b_Moss_{key}.png"
        dst = FRAME_DIR / f"T_EnvTray_T2_LG_Moss_{key}.png"
        im = Image.open(src).convert("RGB")
        arr = np.asarray(im, dtype=np.float64) / 255.0
        tray_meta[f"Moss_{key}"] = save_rgb(arr, dst, linear=linear)
    out_meta["tray_rock"] = tray_meta

    print("[textures] Generated 2K DirectX PBR sets in", rel(FRAME_DIR))
    return out_meta


# --------------------------------------------------------------------------- Step 2: Blender build & render
def blender_build_and_render(tex_meta: dict) -> None:
    import bmesh
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    sys.path.insert(0, str(REPO / "tools" / "art" / "env_kit"))
    sys.path.insert(0, str(REPO / "art" / "pipeline-candidates" / "ASSET-MAP-FRAME-002" / "scripts"))
    sys.path.insert(0, str(REPO / "art" / "pipeline-candidates" / "ASSET-TABLE-BASE-001" / "scripts"))

    import frame_layout as FL  # noqa: E402
    import k_blender as K  # noqa: E402
    import tray_t2b_layout as T2BLAY  # noqa: E402

    S, r = K.S, K.r
    FP = json.loads(FRAME_PARAMS_PATH.read_text(encoding="utf-8"))
    TP = json.loads(T2B_PARAMS_PATH.read_text(encoding="utf-8"))

    # =========================================================================
    # PART A: Build SM_MapFrame002_LG (unified 1-piece frame, constant rail section!)
    # =========================================================================
    def smoothstep_f(e0: float, e1: float, x: float) -> float:
        t = min(max((x - e0) / max(e1 - e0, 1e-9), 0.0), 1.0)
        return t * t * (3.0 - 2.0 * t)

    def perimeter_coords(prof):
        s = [0.0]
        for i in range(1, len(prof)):
            s.append(s[-1] + math.dist(prof[i - 1], prof[i]))
        return s, s[-1] + math.dist(prof[-1], prof[0])

    def sweep_prism(mb, prof, n_st, pos_fn, mat_idx, uv_side_fn, uv_cap_fn, jitter_fn=None, part="", cap_ends=True):
        n = len(prof)
        s, s_tot = perimeter_coords(prof)
        rings = []
        for k in range(n_st):
            t = k / (n_st - 1)
            ring = []
            for i, (w, z) in enumerate(prof):
                dw, dz = jitter_fn(k, i) if jitter_fn else (0.0, 0.0)
                ring.append(pos_fn(k, t, w + dw, z + dz))
            rings.append(mb.add_verts(ring))
        faces = []
        for k in range(n_st - 1):
            for i in range(n):
                j = (i + 1) % n
                sj = s_tot if j == 0 else s[j]
                idx = [rings[k] + i, rings[k] + j, rings[k + 1] + j, rings[k + 1] + i]
                uvs = [uv_side_fn(k, s[i]), uv_side_fn(k, sj), uv_side_fn(k + 1, sj), uv_side_fn(k + 1, s[i])]
                faces.append((idx, uvs))
        if cap_ends:
            for k, rev in ((0, False), (n_st - 1, True)):
                idx = [rings[k] + i for i in range(n)]
                uvs = [uv_cap_fn(w, z) for (w, z) in prof]
                if rev:
                    idx, uvs = idx[::-1], uvs[::-1]
                faces.append((idx, uvs))
        V = np.array(mb.V)
        vol = K.signed_volume(V, [f for f, _ in faces])
        for idx, uvs in faces:
            if vol < 0:
                idx, uvs = idx[::-1], uvs[::-1]
            mb.add_face(idx, uvs, mat=mat_idx, tag=part)
        return abs(vol)

    def add_dome_rivet(mb, c, nrm, radius, height, seg, mat_idx, tile, part="rivet"):
        c = np.asarray(c, dtype=np.float64)
        nrm = np.asarray(nrm, dtype=np.float64)
        nrm = nrm / np.linalg.norm(nrm)
        a = np.array([1.0, 0.0, 0.0]) if abs(nrm[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        t1 = np.cross(nrm, a)
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(nrm, t1)
        pts = []
        for rr, hh in ((radius, -0.15), (radius * 0.72, height * 0.62)):
            for i in range(seg):
                ang = 2.0 * math.pi * i / seg
                pts.append(c + nrm * hh + rr * (math.cos(ang) * t1 + math.sin(ang) * t2))
        pts.append(c + nrm * height)
        base = mb.add_verts(pts)

        def uv(p):
            return (float(np.dot(p, t1)) / tile, float(np.dot(p, t2)) / tile)

        faces = [[base + i for i in range(seg)][::-1]]
        for i in range(seg):
            j = (i + 1) % seg
            faces.append([base + i, base + j, base + seg + j, base + seg + i])
            faces.append([base + seg + i, base + seg + j, base + 2 * seg])
        V = np.array(mb.V)
        vol = K.signed_volume(V, faces)
        for f in faces:
            f2 = f if vol > 0 else f[::-1]
            mb.add_face(f2, [uv(V[i]) for i in f2], mat=mat_idx, tag=part)

    def build_large_frame() -> tuple[K.MeshBuilder, dict]:
        prof = [tuple(p) for p in FP["profile"]["points"]]
        jset = set(FP["profile"]["jitter"])
        jit_amp = 0.28
        jit_fade = 16.0
        step_uu = 10.0
        wt = float(FP["uv"]["wood_tile_uu"])
        it = float(FP["uv"]["iron_tile_uu"])
        ir = FP["iron"]
        th = 0.90  # iron strap thickness (UU)
        rv_r = 1.65
        rv_h = 1.00  # total outer protrusion = 0.90 + 1.00 = 1.90 UU <= 2.00 UU exclusion!
        rv_seg = 10
        corner_strap = float(ir["corner_strap_uu"])  # 52.0 UU constant proportion

        mb = K.MeshBuilder("SM_MapFrame002_LG", n_uv=1)
        rng = np.random.default_rng(20261205)

        # Build 4 mitered wooden rails seamlessly spanning the exact 1091.333 x 754.000 UU inner aperture.
        # Each side runs from its start miter (t=0) to its end miter (t=1):
        #   near (+Y): x from -(MAP_HX + w) to +(MAP_HX + w), y = +(MAP_HY + w)
        #   east (+X): y from +(MAP_HY + w) to -(MAP_HY + w), x = +(MAP_HX + w)
        #   far  (-Y): x from +(MAP_HX + w) to -(MAP_HX + w), y = -(MAP_HY + w)
        #   west (-X): y from -(MAP_HY + w) to +(MAP_HY + w), x = -(MAP_HX + w)
        side_defs = [
            ("near", 2.0 * MAP_HX, 0.00, lambda t, w, z: (-(MAP_HX + w) + t * 2.0 * (MAP_HX + w), +(MAP_HY + w), z)),
            ("east", 2.0 * MAP_HY, 0.27, lambda t, w, z: (+(MAP_HX + w), +(MAP_HY + w) - t * 2.0 * (MAP_HY + w), z)),
            ("far",  2.0 * MAP_HX, 0.53, lambda t, w, z: (+(MAP_HX + w) - t * 2.0 * (MAP_HX + w), -(MAP_HY + w), z)),
            ("west", 2.0 * MAP_HY, 0.79, lambda t, w, z: (-(MAP_HX + w), -(MAP_HY + w) + t * 2.0 * (MAP_HY + w), z)),
        ]
        # Clasp X/Y stations along each side where jitter fades to 0 so iron sits flush with zero z-fight
        ns_clasp_u = [-272.8333, 0.0, +272.8333]
        ew_clasp_u = [0.0]

        for sname, inner_len, voff, pos_raw in side_defs:
            n_st = max(4, int(math.ceil((inner_len + 2.0 * FRAME_UU) / step_uu)) + 1)
            jit = rng.uniform(-1.0, 1.0, size=(n_st, len(prof), 2)) * jit_amp
            clasp_centers = ns_clasp_u if sname in ("near", "far") else ew_clasp_u

            def make_jitter(jit=jit, inner_len=inner_len, n_st=n_st, clasp_centers=clasp_centers):
                def _j(k: int, i: int):
                    if i not in jset:
                        return (0.0, 0.0)
                    t = k / (n_st - 1)
                    u_pos = (t - 0.5) * inner_len
                    # Fade to 0 near both corners (miter + corner bracket) and near every iron clasp
                    edge_dist = min(t, 1.0 - t) * inner_len
                    f = smoothstep_f(0.0, corner_strap + jit_fade, edge_dist)
                    for cc in clasp_centers:
                        f = min(f, smoothstep_f(12.0, 22.0, abs(u_pos - cc)))
                    return (float(jit[k, i, 0] * f), float(jit[k, i, 1] * f))
                return _j

            def make_uv(inner_len=inner_len, n_st=n_st, voff=voff):
                def _uv(k: int, s_coord: float):
                    t = k / (n_st - 1)
                    return (s_coord / wt, (t * (inner_len + FRAME_UU)) / wt + voff)
                return _uv

            sweep_prism(
                mb, prof, n_st,
                lambda k, t, w, z, pr=pos_raw: pr(t, w, z),
                0,
                make_uv(),
                lambda w, z: (w / wt, z / wt),
                make_jitter(),
                part="wood",
                cap_ends=True,
            )

        # --- Cast-iron corner L-brackets (4 corners, constant 52 UU legs + 13 rivets each)
        corner_poly = FL.thicken_polyline(ir["corner_polyline"], prof, th)
        mid_poly = FL.thicken_polyline(ir["mid_polyline"], prof, th)

        def add_local_transformed(sub_mb: K.MeshBuilder, loc_xy: tuple[float, float], yaw_deg: float) -> None:
            R = FL.yaw_matrix(yaw_deg)
            tx, ty = loc_xy
            base = len(mb.V)
            Vsub = sub_mb.verts()
            Vw = Vsub @ R.T + np.array([tx, ty, 0.0])
            mb.V.extend([tuple(float(c) for c in row) for row in Vw])
            for i, f in enumerate(sub_mb.F):
                mb.F.append([base + j for j in f])
                mb.UV[0].append(sub_mb.UV[0][i])
                mb.MAT.append(sub_mb.MAT[i])
                mb.TAG.append(sub_mb.TAG[i])

        # Build canonical NE corner iron hardware in corner-local frame (origin = inner corner)
        c_mb = K.MeshBuilder("corner_iron_tmp", n_uv=1)
        a_off = FRAME_UU - corner_strap  # -28.0 UU from inner corner
        sweep_prism(
            c_mb, corner_poly, 2,
            lambda k, t, w, z: (a_off + t * (w - a_off), w, z),
            1, lambda k, s: (s / it, k * 0.5), lambda w, z: (w / it, z / it), None, "strap",
        )
        sweep_prism(
            c_mb, corner_poly, 2,
            lambda k, t, w, z: (w, w + t * (a_off - w), z),
            1, lambda k, s: (s / it, k * 0.5 + 0.25), lambda w, z: (w / it, z / it), None, "strap",
        )
        top_z_iron = 12.4 + th
        corner_rivets = [
            ((16.5, 16.5, top_z_iron), (0, 0, 1)),
            ((-22.0, 16.5, top_z_iron), (0, 0, 1)), ((-8.0, 16.5, top_z_iron), (0, 0, 1)), ((4.0, 16.5, top_z_iron), (0, 0, 1)),
            ((16.5, -22.0, top_z_iron), (0, 0, 1)), ((16.5, -8.0, top_z_iron), (0, 0, 1)), ((16.5, 4.0, top_z_iron), (0, 0, 1)),
            ((-20.0, FRAME_UU + th, 3.0), (0, 1, 0)), ((-4.0, FRAME_UU + th, 3.0), (0, 1, 0)), ((10.0, FRAME_UU + th, 3.0), (0, 1, 0)),
            ((FRAME_UU + th, -20.0, 3.0), (1, 0, 0)), ((FRAME_UU + th, -4.0, 3.0), (1, 0, 0)), ((FRAME_UU + th, 10.0, 3.0), (1, 0, 0)),
        ]
        for rc, rn in corner_rivets:
            add_dome_rivet(c_mb, rc, rn, rv_r, rv_h, rv_seg, 1, it, "rivet")

        for (cx, cy), yaw in (
            ((+MAP_HX, +MAP_HY), 0.0),
            ((-MAP_HX, +MAP_HY), 90.0),
            ((-MAP_HX, -MAP_HY), 180.0),
            ((+MAP_HX, -MAP_HY), -90.0),
        ):
            add_local_transformed(c_mb, (cx, cy), yaw)

        # Build side clasp helper (centered at local x=0, inner edge y=0, outward +y)
        def make_clasp_mb(width_uu: float, five_rivets: bool) -> K.MeshBuilder:
            sm = K.MeshBuilder("clasp_tmp", n_uv=1)
            half = width_uu * 0.5
            sweep_prism(
                sm, mid_poly, 2,
                lambda k, t, w, z: (-half + t * width_uu, w, z),
                1, lambda k, s: (s / it, (-half if k == 0 else half) / it),
                lambda w, z: (w / it, z / it), None, "strap",
            )
            if five_rivets:
                q = half * 0.55
                rivs = [
                    ((-q, 16.5, top_z_iron), (0, 0, 1)),
                    ((+q, 16.5, top_z_iron), (0, 0, 1)),
                    ((0.0, 5.4, 4.8 + th), (0, 0, 1)),
                    ((-q, FRAME_UU + th, 3.0), (0, 1, 0)),
                    ((+q, FRAME_UU + th, 3.0), (0, 1, 0)),
                ]
            else:
                rivs = [
                    ((0.0, 16.5, top_z_iron), (0, 0, 1)),
                    ((0.0, 5.4, 4.8 + th), (0, 0, 1)),
                    ((0.0, FRAME_UU + th, 3.0), (0, 1, 0)),
                ]
            for rc, rn in rivs:
                add_dome_rivet(sm, rc, rn, rv_r, rv_h, rv_seg, 1, it, "rivet")
            return sm

        clasp_center = make_clasp_mb(20.0, five_rivets=True)
        clasp_flank = make_clasp_mb(15.0, five_rivets=False)

        # Near (+Y, yaw 0) and Far (-Y, yaw 180): center clasp + 2 quarter-point reinforcement straps
        for side_y, yaw in ((+MAP_HY, 0.0), (-MAP_HY, 180.0)):
            add_local_transformed(clasp_center, (0.0, side_y), yaw)
            for fx in (-272.8333, +272.8333):
                add_local_transformed(clasp_flank, (fx, side_y), yaw)

        # East (+X, yaw -90) and West (-X, yaw +90): center clasp
        add_local_transformed(clasp_center, (+MAP_HX, 0.0), -90.0)
        add_local_transformed(clasp_center, (-MAP_HX, 0.0), +90.0)

        # Validate geometry bounds & aperture clearance
        V = mb.verts()
        wood_idx = sorted({v for f, tag in zip(mb.F, mb.TAG) if tag == "wood" for v in f})
        W = V[wood_idx]
        inside_opening = (np.abs(V[:, 0]) < MAP_HX - 1e-3) & (np.abs(V[:, 1]) < MAP_HY - 1e-3)
        b_all = K.bounds(V)
        b_wood = K.bounds(W)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = [
            K.flat_material("M_MapFrame002_Wood", (0.08, 0.045, 0.025), 0.65, 0.0),
            K.flat_material("M_MapFrame002_Iron", (0.18, 0.20, 0.23), 0.45, 0.85),
        ]
        obj = mb.to_object(mats)
        tris = S.triangles(obj)
        fbx_path = FRAME_DIR / "SM_MapFrame002_LG.fbx"
        exp = K.export(obj, fbx_path)
        rt = K.roundtrip(fbx_path, tris, ["M_MapFrame002_Wood", "M_MapFrame002_Iron"], b_all)

        checks = {
            "inner_aperture_clear": int(inside_opening.sum()) == 0,
            "wood_outer_x_exact": abs(abs(b_wood["max"][0]) - WOOD_HX) < 0.05 and abs(abs(b_wood["min"][0]) - WOOD_HX) < 0.05,
            "wood_outer_y_exact": abs(abs(b_wood["max"][1]) - WOOD_HY) < 0.05 and abs(abs(b_wood["min"][1]) - WOOD_HY) < 0.05,
            "within_exclusion_bounds": (
                abs(b_all["min"][0]) <= EXCLUSION_HX and abs(b_all["max"][0]) <= EXCLUSION_HX
                and abs(b_all["min"][1]) <= EXCLUSION_HY and abs(b_all["max"][1]) <= EXCLUSION_HY
            ),
            "single_mesh": rt["mesh_objects"] == 1,
            "triangles_preserved": rt["triangles"] == tris,
            "material_slots_exact": rt["material_slots"] == ["M_MapFrame002_Wood", "M_MapFrame002_Iron"],
            "uv0_present": bool(rt["uv_layers"]),
            "roundtrip_bounds_match": rt["ue_frame_matches_build"],
            "um_fbx_v1_conforms": all(c["conforms"] for c in exp["um_fbx_v1_conformance"]),
        }
        info = {
            "name": "SM_MapFrame002_LG",
            "fbx": rel(fbx_path),
            "sha256": exp["sha256"],
            "bytes": exp["bytes"],
            "triangles": tris,
            "innerApertureUU": [round(2.0 * MAP_HX, 4), round(2.0 * MAP_HY, 4)],
            "woodBoundsUeUU": b_wood,
            "boundsUeUU": b_all,
            "materialSlots": ["M_MapFrame002_Wood", "M_MapFrame002_Iron"],
            "textures": {"wood": tex_meta["frame_wood"], "iron": tex_meta["frame_iron"]},
            "roundtrip": rt,
            "checks": checks,
            "checks_passed": all(checks.values()),
        }
        print("[frame]", json.dumps(checks))
        if not info["checks_passed"]:
            raise RuntimeError(f"SM_MapFrame002_LG failed checks: {checks}")
        return mb, info

    # =========================================================================
    # PART B: Build SM_EnvTray_T2_LG (enlarged T2b modular rock tray, zero stretch)
    # =========================================================================
    def hull_pts(points):
        bm = bmesh.new()
        for p in points:
            bm.verts.new(Vector(p))
        res = bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
        drop = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="VERTS")
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.verts.index_update()
        verts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
        tris = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        return verts, tris

    def max_z_inside_prism(verts, tris, hx_in, hy_in):
        bm = bmesh.new()
        vs = [bm.verts.new(Vector(v)) for v in verts]
        for t in tris:
            try:
                bm.faces.new([vs[i] for i in t])
            except ValueError:
                pass
        for co, no in (
            ((hx_in, 0, 0), (1, 0, 0)), ((-hx_in, 0, 0), (-1, 0, 0)),
            ((0, hy_in, 0), (0, 1, 0)), ((0, -hy_in, 0), (0, -1, 0)),
        ):
            if not bm.verts:
                break
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_outer=True, dist=1e-6)
        z = max((v.co.z for v in bm.verts), default=None)
        bm.free()
        return z

    def box_uv(p, n, tile, off):
        ax = int(np.argmax(np.abs(n)))
        if ax == 0:
            u, v = p[1] * math.copysign(1.0, n[0]), p[2]
        elif ax == 1:
            u, v = -p[0] * math.copysign(1.0, n[1]), p[2]
        else:
            u, v = p[0] * math.copysign(1.0, n[2]), p[1]
        return (u / tile + off[0], v / tile + off[1])

    def smoothstep_np(e0, e1, x):
        t = np.clip((np.asarray(x, dtype=np.float64) - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    def value_noise3(p, cell, seed):
        q = np.asarray(p, dtype=np.float64) / cell
        i0 = np.floor(q).astype(np.int64)
        f = q - i0
        f = f * f * (3.0 - 2.0 * f)

        def h(ix, iy, iz):
            v = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
            v = (v ^ (v >> 13)) * 1274126177
            return ((v ^ (v >> 16)) & 0xFFFF) / 65535.0

        out = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (
                        (f[:, 0] if dx else 1.0 - f[:, 0])
                        * (f[:, 1] if dy else 1.0 - f[:, 1])
                        * (f[:, 2] if dz else 1.0 - f[:, 2])
                    )
                    out = out + w * h(i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz)
        return out

    def build_large_tray() -> dict:
        P_lg = json.loads(json.dumps(TP))
        P_lg["asset_name"] = "SM_EnvTray_T2_LG"
        P_lg["material_name"] = "M_TableBase_T2b"
        P_lg["tray"]["half_x_ue"] = TRAY_LG_HX
        P_lg["tray"]["half_y_ue"] = TRAY_LG_HY
        P_lg["tray"]["offset_y_ue"] = TRAY_LG_OFFSET_Y
        P_lg["tray"]["top_z"] = TRAY_TOP_Z
        P_lg["tray"]["rim_uu"] = TRAY_RIM_UU
        P_lg["tray"]["lip_top_z_max"] = 2.0
        P_lg["tray"]["overhang_max_uu"] = 38.0
        P_lg["tray"]["overhang_corner_max_uu"] = 40.0
        P_lg["tray"]["max_triangles"] = 55000
        # Keep the verified T2b seed for tight overhang control
        P_lg["kit"]["seed"] = 20261002

        bpy.ops.wm.read_factory_settings(use_empty=True)
        lay = T2BLAY.build(P_lg)
        kit, tray_cfg = P_lg["kit"], P_lg["tray"]
        vc = P_lg["vertex_color"]
        top_z = float(tray_cfg["top_z"])
        hx, hy = lay["half_bx"], lay["half_by"]  # blend x = UE Y (570), blend y = UE X (880)
        rim = float(tray_cfg["rim_uu"])
        tile = float(kit["tile_uu"])
        hulls = {k: [hull_pts(s["points"]) for s in lay["library"][k]] for k in T2BLAY.KINDS}

        V_list, F_list, FUV_list, FKIND_list, FCOL_list = [], [], [], [], []
        an_max = 1.0
        vol_bad = 0
        rng = np.random.default_rng([kit["seed"], 9])

        def corner_cols(pts, n, chunk_rand):
            up = float(smoothstep_np(vc["moss_up_min"], vc["moss_up_full"], n[2]))
            z = pts[:, 2]
            height = smoothstep_np(vc["moss_bottom_z"], vc["moss_top_z"], z)
            noise = value_noise3(pts, float(vc["noise_uu"]), int(kit["seed"]))
            moss = np.clip(
                height * (float(vc["moss_side_floor"]) + (1.0 - float(vc["moss_side_floor"])) * up)
                + float(vc["noise_amount"]) * (noise - 0.5) * 2.0 * height,
                0.0, 1.0,
            )
            depth = np.clip((top_z - z) / float(vc["depth_ref_uu"]), 0.0, 1.0)
            return [(float(moss[i]), float(chunk_rand), float(depth[i]), 1.0) for i in range(3)]

        def add_part(verts, tris, kind, off, chunk_rand, tile_k=1.0, colorize=True):
            base = sum(len(v) for v in V_list)
            V_list.append(verts)
            for t in tris:
                a, b, c = (verts[i] for i in t)
                n = np.cross(b - a, c - a)
                ln = np.linalg.norm(n)
                n = n / ln if ln > 0 else np.array([0.0, 0.0, 1.0])
                F_list.append(tuple(base + i for i in t))
                FUV_list.append([box_uv(verts[i], n, tile * tile_k, off) for i in t])
                FKIND_list.append(kind)
                if colorize:
                    FCOL_list.append(corner_cols(np.array([a, b, c]), n, chunk_rand))
                else:
                    d = np.clip((top_z - np.array([a[2], b[2], c[2]])) / float(vc["depth_ref_uu"]), 0.0, 1.0)
                    FCOL_list.append([(0.0, 0.5, float(d[i]), 1.0) for i in range(3)])

        for inst in lay["instances"]:
            hv, ht = hulls[inst["kind"]][inst["variant"]]
            M = inst["matrix"]
            wv = hv @ M[:3, :3].T + M[:3, 3]
            # Rigid inward clamp if any chunk exceeds max overhang (preserves uniform scale / anisotropy = 1.0)
            max_ov_lim = float(tray_cfg["overhang_max_uu"]) - 0.5
            dx_pos = float(wv[:, 0].max() - (hx + max_ov_lim))
            if dx_pos > 0.0:
                wv = wv - np.array([dx_pos, 0.0, 0.0])
            dx_neg = float((-hx - max_ov_lim) - wv[:, 0].min())
            if dx_neg > 0.0:
                wv = wv + np.array([dx_neg, 0.0, 0.0])
            dy_pos = float(wv[:, 1].max() - (hy + max_ov_lim))
            if dy_pos > 0.0:
                wv = wv - np.array([0.0, dy_pos, 0.0])
            dy_neg = float((-hy - max_ov_lim) - wv[:, 1].min())
            if dy_neg > 0.0:
                wv = wv + np.array([0.0, dy_neg, 0.0])
            # Clamp cap lip height <= lip_top_z_max AND keep inner flat zone <= top_z - 0.3
            if wv[:, 2].max() > float(tray_cfg["lip_top_z_max"]):
                wv = wv - np.array([0.0, 0.0, wv[:, 2].max() - float(tray_cfg["lip_top_z_max"])])
            zin = max_z_inside_prism(wv, ht, hx - rim, hy - rim)
            if zin is not None and zin > top_z - 0.3:
                wv = wv - np.array([0.0, 0.0, zin - (top_z - 0.3)])
            vol = sum(float(np.dot(wv[t[0]], np.cross(wv[t[1]], wv[t[2]]))) / 6.0 for t in ht)
            if vol <= 0:
                vol_bad += 1
            off = (float(rng.random()), float(rng.random()))
            add_part(wv, ht, inst["kind"], off, float(rng.random()))
            _sc, an = T2BLAY.uniform_scale(M)
            an_max = max(an_max, float(an))

        # Core box inset under top so zero void shows through gaps
        ci, zb = float(kit["core_inset_uu"]), float(kit["core_bottom_z"])
        cx, cy = hx - ci, hy - ci
        cv = np.array([
            [-cx, -cy, top_z], [cx, -cy, top_z], [cx, cy, top_z], [-cx, cy, top_z],
            [-cx, -cy, zb], [cx, -cy, zb], [cx, cy, zb], [-cx, cy, zb],
        ], dtype=np.float64)
        ct = [
            (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
            (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
            (4, 7, 6), (4, 6, 5),
        ]
        add_part(cv, ct, "core", (0.0, 0.0), 0.5, colorize=False)

        # Flat top quad at Z = -3.0 covering exactly [-880, +880] UE X x [-570, +570] UE Y
        tv = np.array([[-hx, -hy, top_z], [hx, -hy, top_z], [hx, hy, top_z], [-hx, hy, top_z]], dtype=np.float64)
        add_part(tv, [(0, 1, 2), (0, 2, 3)], "top", (0.0, 0.0), 0.5, tile_k=2.0, colorize=False)

        verts = np.vstack(V_list)
        lo, hi = verts.min(0), verts.max(0)
        ue_lo = [-hi[1], -hi[0], lo[2]]
        ue_hi = [-lo[1], -lo[0], hi[2]]
        bounds_ue = {
            "min": [r(v, 3) for v in ue_lo],
            "max": [r(v, 3) for v in ue_hi],
            "size": [r(ue_hi[i] - ue_lo[i], 3) for i in range(3)],
        }
        zin_all = max_z_inside_prism(verts, F_list, hx - rim, hy - rim)
        ox, oy = np.abs(verts[:, 0]) - hx, np.abs(verts[:, 1]) - hy
        along_x = np.abs(verts[:, 1]) < hy - 60.0
        along_y = np.abs(verts[:, 0]) < hx - 60.0
        ov_side = max(float(ox[along_x].max()), float(oy[along_y].max()))
        ov_corner = float(np.maximum(ox, oy).max())
        depth_uu = float(top_z - lo[2])

        # Create Blender mesh (in .blend axes matching tray_t2b_build.py: blend x=UE Y, blend y=UE X)
        me = bpy.data.meshes.new("SM_EnvTray_T2_LG")
        me.from_pydata((verts / 100.0).tolist(), [], F_list)
        me.update()
        for p in me.polygons:
            p.use_smooth = False
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", [c for tri in FUV_list for uv in tri for c in uv])
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        lin = []
        for cols in FCOL_list:
            for c in cols:
                rgb = K.srgb_to_linear(np.array(c[:3]))
                lin.extend([float(rgb[0]), float(rgb[1]), float(rgb[2]), float(c[3])])
        attr.data.foreach_set("color", lin)
        me.color_attributes.active_color = attr
        me.validate(clean_customdata=False)
        obj = bpy.data.objects.new("SM_EnvTray_T2_LG", me)
        bpy.context.scene.collection.objects.link(obj)
        obj.data.materials.append(K.flat_material("M_TableBase_T2b", (0.14, 0.14, 0.15), 0.85, 0.0))

        tris = S.triangles(obj)
        fbx_path = FRAME_DIR / "SM_EnvTray_T2_LG.fbx"
        exp = K.export(obj, fbx_path)
        rt = K.roundtrip(fbx_path, tris, ["M_TableBase_T2b"], bounds_ue)

        # Verify zero void see-through from K1-LG camera
        bvh = BVHTree.FromPolygons([Vector(v) for v in verts], F_list, all_triangles=True)
        pitch = math.radians(55.0)
        d_k1 = 2900.0
        cam_ue = (0.0, -TRAY_LG_OFFSET_Y + d_k1 * math.cos(pitch), d_k1 * math.sin(pitch))
        cam_bl = Vector((-cam_ue[1], -cam_ue[0], cam_ue[2]))
        miss_holes = 0
        for side_pts in (
            [(-hx + i * 16.0, hy) for i in range(int(2 * hx // 16) + 1)],
            [(hx, hy - i * 16.0) for i in range(int(2 * hy // 16) + 1)],
            [(hx - i * 16.0, -hy) for i in range(int(2 * hx // 16) + 1)],
            [(-hx, -hy + i * 16.0) for i in range(int(2 * hy // 16) + 1)],
        ):
            for px, py in side_pts:
                for tz in (-6.0, -25.0, -50.0):
                    dvec = Vector((px, py, tz)) - cam_bl
                    if bvh.ray_cast(cam_bl, dvec.normalized(), dvec.length + 600.0)[0] is None:
                        q = cam_bl + dvec.normalized() * (dvec.length + 25.0)
                        if abs(q.x) < hx - 1.0 and abs(q.y) < hy - 1.0 and zb < q.z < top_z:
                            miss_holes += 1

        checks = {
            "triangles_within_budget": tris <= int(tray_cfg["max_triangles"]),
            "instances_uniform_scale_only": abs(an_max - 1.0) < 1e-9,
            "chunk_hulls_outward": vol_bad == 0,
            "flat_top_exact_880x570": (
                abs(hy - TRAY_LG_HX) < 0.01 and abs(hx - TRAY_LG_HY) < 0.01
            ),
            "inner_flat_zero_zfight": zin_all is not None and zin_all <= top_z + 0.01,
            "lip_top_within_max": float(hi[2]) <= float(tray_cfg["lip_top_z_max"]) + 0.05,
            "overhang_sides_ok": ov_side <= float(tray_cfg["overhang_max_uu"]),
            "overhang_corners_ok": ov_corner <= float(tray_cfg["overhang_corner_max_uu"]),
            "depth_in_range": float(tray_cfg["depth_min_uu"]) <= depth_uu <= float(tray_cfg["depth_max_uu"]),
            "no_see_through_holes": miss_holes == 0,
            "single_mesh": rt["mesh_objects"] == 1,
            "triangles_preserved": rt["triangles"] == tris,
            "one_material_slot": rt["material_slots"] == ["M_TableBase_T2b"],
            "uv0_present": bool(rt["uv_layers"]),
            "vertex_colors_present": rt["color_attributes"] == ["Col"],
            "roundtrip_bounds_match": rt["ue_frame_matches_build"],
            "um_fbx_v1_conforms": all(c["conforms"] for c in exp["um_fbx_v1_conformance"]),
        }
        info = {
            "name": "SM_EnvTray_T2_LG",
            "fbx": rel(fbx_path),
            "sha256": exp["sha256"],
            "bytes": exp["bytes"],
            "triangles": tris,
            "flatTopHalfUeUU": [TRAY_LG_HX, TRAY_LG_HY],
            "recommendedPlacementOffsetY": TRAY_LG_OFFSET_Y,
            "topZUU": TRAY_TOP_Z,
            "lipTopZMaxUU": round(float(hi[2]), 3),
            "innerMaxZUU": round(float(zin_all), 4) if zin_all is not None else None,
            "overhangUU": {"sidesMax": round(ov_side, 3), "cornersMax": round(ov_corner, 3)},
            "depthBelowTopUU": round(depth_uu, 3),
            "chunkInstances": len(lay["instances"]),
            "maxAnisotropy": round(an_max, 6),
            "boundsUeUU": bounds_ue,
            "materialSlots": ["M_TableBase_T2b"],
            "vertexColors": "Col (R=moss, G=chunkRand, B=depth)",
            "textures": tex_meta["tray_rock"],
            "roundtrip": rt,
            "checks": checks,
            "checks_passed": all(checks.values()),
        }
        print("[tray]", json.dumps(checks))
        if not info["checks_passed"]:
            raise RuntimeError(f"SM_EnvTray_T2_LG failed checks: {checks}")
        return info

    # Execute builds
    _frame_mb, frame_info = build_large_frame()
    tray_info = build_large_tray()

    # =========================================================================
    # PART C: Render 4-panel Cycles CPU preview scenes into THUMBS_DIR
    # =========================================================================
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = K.setup_cycles_cpu(samples=24, res=(960, 540), threads=4)
    sc.render.image_settings.file_format = "PNG"
    K.review_rig(sc, key_energy=3.2, fill_energy=0.85, world_rgb=(0.025, 0.032, 0.052))
    cam = K.camera(sc, hfov_deg=35.0)

    # Import both exported FBXs at their exact UE5 board-actor placements!
    frame_objs = K.import_fbx_placed(FRAME_DIR / "SM_MapFrame002_LG.fbx", loc_ue=(0.0, 0.0, 0.0), yaw_deg=0.0, scale=1.0)
    tray_objs = K.import_fbx_placed(FRAME_DIR / "SM_EnvTray_T2_LG.fbx", loc_ue=(0.0, TRAY_LG_OFFSET_Y, 0.0), yaw_deg=0.0, scale=1.0)

    # Bind real 2K PBR textures onto the imported FBXs for true look-dev verification
    m_wood = K.textured_material(
        "Prev_Wood",
        bc=FRAME_DIR / "T_MapFrame002_LG_Wood_BC.png",
        n_dx=FRAME_DIR / "T_MapFrame002_LG_Wood_N.png",
        orm=FRAME_DIR / "T_MapFrame002_LG_Wood_ORM.png",
    )
    m_iron = K.textured_material(
        "Prev_Iron",
        bc=FRAME_DIR / "T_MapFrame002_LG_Iron_BC.png",
        n_dx=FRAME_DIR / "T_MapFrame002_LG_Iron_N.png",
        orm=FRAME_DIR / "T_MapFrame002_LG_Iron_ORM.png",
    )
    m_tray = K.textured_material(
        "Prev_Tray",
        bc=FRAME_DIR / "T_EnvTray_T2_LG_BC.png",
        n_dx=FRAME_DIR / "T_EnvTray_T2_LG_N.png",
        orm=FRAME_DIR / "T_EnvTray_T2_LG_ORM.png",
        vcol_tint=("Red", (0.28, 0.44, 0.22)),  # subtle moss tint on Col.R upper lip
    )
    for o in frame_objs:
        if len(o.data.materials) >= 2:
            o.data.materials[0] = m_wood
            o.data.materials[1] = m_iron
    for o in tray_objs:
        if len(o.data.materials) >= 1:
            o.data.materials[0] = m_tray

    # Add a neutral parchment board canvas plane at Z = -0.5 covering exact 1637x1131 inner aperture
    # so zero Z-fighting and aperture fit are unmistakably visible!
    board_me = bpy.data.meshes.new("RefBoardCanvas")
    hx_m, hy_m = MAP_HX / 100.0, MAP_HY / 100.0
    z_m = -0.5 / 100.0
    board_me.from_pydata([(-hx_m, -hy_m, z_m), (hx_m, -hy_m, z_m), (hx_m, hy_m, z_m), (-hx_m, hy_m, z_m)], [], [(0, 1, 2, 3)])
    board_obj = bpy.data.objects.new("RefBoardCanvas", board_me)
    bpy.context.scene.collection.objects.link(board_obj)
    board_obj.data.materials.append(K.flat_material("RefCanvasMat", (0.36, 0.34, 0.29), 0.90, 0.0))

    # Ground strip apron plane at Z = -1.5 (between tray top -3.0 and play plane 0) outside the frame
    # Note: keep visible rocky rim outside +/-860 x +/-550!
    panels = [
        ("01_k1_overview.png", *K.game_view((0.0, -35.0, 0.0), 3050.0, pitch_deg=-55.0)),
        ("02_corner_ne_closeup.png", K.ue(650.0, 480.0, 115.0), K.ue(545.0, 377.0, 4.0)),
        ("03_clasp_and_rim.png", K.ue(120.0, 620.0, 145.0), K.ue(0.0, 395.0, 2.0)),
        ("04_tray_cliff_3quarter.png", K.ue(1280.0, 1080.0, 320.0), K.ue(360.0, 140.0, -65.0)),
    ]
    rendered_panels = []
    for fname, loc, tgt in panels:
        out_p = THUMBS_DIR / fname
        K.render(sc, cam, out_p, loc, tgt)
        rendered_panels.append(rel(out_p))

    report = {
        "schema": "unmatched.wave34.large-coop-frame-tray/1",
        "generatedUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blenderVersion": bpy.app.version_string,
        "boardSpec": {
            "srcPx": [SRC_W_PX, SRC_H_PX],
            "uuPerPx": round(UU_PER_PX, 7),
            "innerApertureUU": [round(2.0 * MAP_HX, 4), round(2.0 * MAP_HY, 4)],
            "frameHalfUU": [round(WOOD_HX, 4), round(WOOD_HY, 4)],
            "exclusionHalfUU": [EXCLUSION_HX, EXCLUSION_HY],
            "trayT2Lg": {"halfX": TRAY_LG_HX, "halfY": TRAY_LG_HY, "offsetY": TRAY_LG_OFFSET_Y, "topZ": TRAY_TOP_Z},
        },
        "frame": frame_info,
        "tray": tray_info,
        "previewPanels": rendered_panels,
        "contactSheet": rel(SHEET_PATH),
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[blender] Build & renders complete ->", rel(REPORT_PATH))


def assemble_contact_sheet() -> None:
    from PIL import Image, ImageDraw, ImageFont

    rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    f = rep["frame"]
    t = rep["tray"]
    panel_specs = [
        ("01_k1_overview.png",
         f"1. K1 Overview: SM_MapFrame002_LG on SM_EnvTray_T2_LG (offsetY={TRAY_LG_OFFSET_Y}) | Inner {f['innerApertureUU'][0]:.1f}x{f['innerApertureUU'][1]:.1f} UU"),
        ("02_corner_ne_closeup.png",
         f"2. NE Corner Close-up: Carved Walnut Rail + Cast-Iron L-Clasp & Rivets | Wood +/-{WOOD_HX:.2f}x+/-{WOOD_HY:.2f} UU"),
        ("03_clasp_and_rim.png",
         f"3. Near Center Clasp + Tray Rim | Total Bounds +/-{f['boundsUeUU']['max'][0]:.2f}x+/-{f['boundsUeUU']['max'][1]:.2f} (<= 571.67x403.00)"),
        ("04_tray_cliff_3quarter.png",
         f"4. SM_EnvTray_T2_LG Sculpted Cliff & Moss Lip | Flat Top 1760x1140 @ Z=-3.0 | {t['triangles']:,} tris | Depth {t['depthBelowTopUU']:.1f} UU"),
    ]
    pw, ph = 960, 540
    header_h = 64
    label_h = 34
    pad = 16
    sheet_w = pad * 3 + pw * 2
    sheet_h = header_h + pad * 3 + (ph + label_h) * 2
    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    try:
        font_hdr = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 24)
        font_lbl = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
    except OSError:
        font_hdr = ImageFont.load_default()
        font_lbl = ImageFont.load_default()

    title = (
        f"Stage E Large Co-op 1637x1131 Frame & Tray (UM_FBX_v1)  |  "
        f"SM_MapFrame002_LG ({f['triangles']:,} tris)  +  SM_EnvTray_T2_LG ({t['triangles']:,} tris)  |  ALL CHECKS PASS"
    )
    draw.text((pad, 18), title, fill=(235, 238, 245), font=font_hdr)

    for idx, (fname, caption) in enumerate(panel_specs):
        col = idx % 2
        row = idx // 2
        x0 = pad + col * (pw + pad)
        y0 = header_h + pad + row * (ph + label_h + pad)
        img = Image.open(THUMBS_DIR / fname).convert("RGB").resize((pw, ph), Image.LANCZOS)
        canvas.paste(img, (x0, y0))
        draw.rectangle([x0, y0 + ph, x0 + pw, y0 + ph + label_h], fill=(28, 32, 42))
        draw.text((x0 + 10, y0 + ph + 7), caption, fill=(220, 226, 236), font=font_lbl)

    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    canvas.save(SHEET_PATH, format="PNG", optimize=True)
    print("[sheet] Wrote", rel(SHEET_PATH), f"({sheet_w}x{sheet_h})")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build SM_MapFrame002_LG and SM_EnvTray_T2_LG.")
    ap.add_argument("--blender-build", action="store_true", help="Internal flag when invoked inside Blender.")
    ap.add_argument("--tex-meta", default="", help="Internal JSON path for texture metadata.")
    ap.add_argument("--blender", default=None, help="Explicit Blender executable path.")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

    if args.blender_build:
        tex_meta = json.loads(Path(args.tex_meta).read_text(encoding="utf-8"))
        blender_build_and_render(tex_meta)
        return 0

    tex_meta = generate_textures()
    tex_meta_path = FRAME_DIR / "_tex_meta_tmp.json"
    tex_meta_path.write_text(json.dumps(tex_meta, indent=2), encoding="utf-8")

    blender = find_blender(args.blender)
    cmd = [
        str(blender),
        "-b",
        "--factory-startup",
        "-t", "4",
        "--python-exit-code", "1",
        "--python", str(HERE),
        "--",
        "--blender-build",
        "--tex-meta", str(tex_meta_path),
    ]
    print("[launch]", " ".join(cmd))
    kwargs = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace"}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    res = subprocess.run(cmd, cwd=str(REPO), **kwargs)
    if res.stdout:
        print(res.stdout)
    if res.stderr:
        print(res.stderr, file=sys.stderr)
    try:
        tex_meta_path.unlink()
    except OSError:
        pass
    if res.returncode != 0:
        return res.returncode
    assemble_contact_sheet()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
