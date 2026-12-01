"""Plain-Python staging preparation (--prep) and import planning/verification (--check)."""
from __future__ import annotations

from pathlib import Path

from .config import (
    ENV_MESHES,
    KEYS,
    LAYOUT_DIR,
    MANIFEST_SCHEMA,
    MAPS,
    PREP_VERSION,
    REPO,
    RIPPLE,
    RIPPLE_SET,
    T2B_MI_PREFIX,
    aux_asset,
    fall_mi_asset,
    has_falls,
    has_sea,
    load_json,
    mesh_asset,
    mesh_parts,
    mi_asset,
    pack_plan,
    rel,
    ripple_asset,
    sea_mi_asset,
    sha256_file,
    splat_asset,
    texture_asset,
    used_sets,
    write_json_atomic,
)
from .mi_params import fall_mi_want


def plan_meshes(params: dict, key: str) -> dict:
    """The FBX of every mesh part verified against its run's build report (sha256, triangles, bounds)."""
    out, reports = {}, {}
    for part, run in mesh_parts(params, key).items():
        name, vc = ENV_MESHES[part]
        item = {"asset": mesh_asset(key, part), "vertexColors": vc, "run": run}
        try:
            if run not in reports:
                reports[run] = load_json(REPO / run / "reports" / "build-report.json")
            rep_ = reports[run]
            exp = next((e for e in rep_.get("exports") or [] if e.get("name") == name), None)
            if rep_.get("checks_passed") is not True or exp is None:
                raise ValueError(f"{name} not in a passing build report of {run}")
            fbx = REPO / run / "export" / f"{name}.fbx"
            item.update(source=fbx.as_posix(), path=rel(fbx), expectedSha256=exp["sha256"],
                        triangles=exp.get("triangles"), boundsUeUU=exp.get("boundsUeLocalUU"),
                        slots=len((exp.get("roundtrip") or {}).get("material_slots") or [None]))
            if not fbx.is_file():
                item.update(ok=False, error="FBX missing")
            else:
                item["sha256"] = sha256_file(fbx)
                item["ok"] = item["sha256"] == exp["sha256"]
                if not item["ok"]:
                    item["error"] = "sha256 differs from the run's build report"
        except (OSError, ValueError, KeyError) as exc:
            item.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        out[part] = item
    return out


def raw_inputs(raw_root: Path, set_id: str) -> dict:
    names = {"Color": True, "NormalDX": True, "Roughness": True, "Displacement": True,
             "AmbientOcclusion": False, "Metalness": False}
    out = {}
    for name, required in names.items():
        p = raw_root / set_id / f"{set_id}_2K-JPG_{name}.jpg"
        if p.is_file():
            out[name] = p
        elif required:
            raise FileNotFoundError(f"{p} missing (ENV-U5 CC0 set {set_id} not extracted?)")
    return out


def rot90_dx_normal(n):
    """Rotate an 8-bit DirectX normal map (H, W, 3) like numpy rot90 k=1 (counter-clockwise on screen): pixel (x, y)
    -> (y, W-1-x), and the tangent-space XY vector (R = +x right, G = +y down in DirectX maps) turns the same way:
    R' = G, G' = -R (255 - R in 8-bit)."""
    import numpy as np

    out = n.copy()
    out[..., 0], out[..., 1] = n[..., 1], 255 - n[..., 0]
    return np.rot90(out, 1)


def water_ripple_normal(recipe: dict | None = None):
    """The procedural water ripple normal (H, W, 3) uint8, DirectX (x right, y down, the convention of rot90_dx_normal):
    a height field of band-limited Gaussian noise built in the Fourier domain with integer frequencies only (so the tile
    wraps seamlessly), cycles per tile in [lowCycles, highCycles] with a 1/k falloff, slightly stretched across the flow
    (stretchY > 1: crests longer along x); its exact spectral gradient is scaled so the 99th slope percentile is
    slopeP99. Deterministic (numpy default_rng(seed))."""
    import numpy as np

    r = dict(RIPPLE, **(recipe or {}))
    n = int(r["size"])
    rng = np.random.default_rng(int(r["seed"]))
    spec = np.fft.fft2(rng.standard_normal((n, n)))
    f = np.fft.fftfreq(n) * n  # integer cycles per tile
    kx, ky = np.meshgrid(f, f)  # kx along columns (x), ky along rows (y)
    k = np.hypot(kx, ky * float(r["stretchY"]))
    lo, hi = float(r["lowCycles"]), float(r["highCycles"])
    amp = (1.0 - np.exp(-(k / lo) ** 2)) * np.exp(-(k / hi) ** 2) / np.maximum(k, 1.0)
    hf = spec * amp
    hf[0, 0] = 0.0
    dx = np.real(np.fft.ifft2(hf * (2j * np.pi * kx / n)))  # dh / dpixel along x
    dy = np.real(np.fft.ifft2(hf * (2j * np.pi * ky / n)))  # dh / dpixel along y (down)
    slope = np.hypot(dx, dy)
    s = float(r["slopeP99"]) / max(float(np.percentile(slope, 99)), 1e-12)
    v = np.stack([-dx * s, -dy * s, np.ones_like(dx)], axis=-1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return np.clip(np.rint((v * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)


def build_ripple(out_dir: Path) -> dict:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"T_Ground_{RIPPLE_SET}_N.png"
    Image.fromarray(water_ripple_normal(), "RGB").save(path, format="PNG", compress_level=6)
    return {"N": path}


def build_set(set_id: str, spec: dict, raw_root: Path, out_dir: Path) -> dict:
    """The three staging PNGs of one CC0 set (numpy / PIL). Returns {key: path}."""
    import numpy as np
    from PIL import Image

    inp = raw_inputs(raw_root, set_id)
    rot = bool(spec.get("rotate90"))

    def load(name: str, mode: str):
        return np.asarray(Image.open(inp[name]).convert(mode))

    bc = load("Color", "RGB")
    n = load("NormalDX", "RGB").copy()
    rough = load("Roughness", "L")
    ao = load("AmbientOcclusion", "L") if "AmbientOcclusion" in inp else np.full(rough.shape, 255, np.uint8)
    metal = load("Metalness", "L") if "Metalness" in inp else np.zeros(rough.shape, np.uint8)
    disp = load("Displacement", "L").astype(float)
    lo, hi = np.percentile(disp, 1), np.percentile(disp, 99)
    h = np.clip((disp - lo) / max(hi - lo, 1e-3), 0.0, 1.0)
    height = (1.0 + np.rint(h * 254.0)).astype(np.uint8)  # 1..255: never a zero alpha (PNG infill on import)
    shapes = {bc.shape[:2], n.shape[:2], rough.shape, ao.shape, metal.shape, height.shape}
    if len(shapes) != 1:
        raise ValueError(f"{set_id}: raw maps differ in size {sorted(shapes)}")
    if rot:
        bc, n = np.rot90(bc, 1), rot90_dx_normal(n)
        rough, ao, metal, height = (np.rot90(a, 1) for a in (rough, ao, metal, height))
    orm = np.stack([ao, rough, metal, height], axis=-1)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"BC": out_dir / f"T_Ground_{set_id}_BC.png", "N": out_dir / f"T_Ground_{set_id}_N.png",
             "ORMH": out_dir / f"T_Ground_{set_id}_ORMH.png"}
    Image.fromarray(np.ascontiguousarray(bc), "RGB").save(paths["BC"], format="PNG", compress_level=6)
    Image.fromarray(np.ascontiguousarray(n), "RGB").save(paths["N"], format="PNG", compress_level=6)
    Image.fromarray(np.ascontiguousarray(orm), "RGBA").save(paths["ORMH"], format="PNG", compress_level=6)
    return paths


def _outputs_fresh(outs: dict, count: int) -> bool:
    return (len(outs) == count
            and all(Path(o["path"]).is_file() and sha256_file(Path(o["path"])) == o["sha256"] for o in outs.values()))


def prep(params: dict, keys: list[str], staging: Path, force: bool) -> tuple[dict, bool]:
    raw_root = Path(params["cc0Raw"])
    manifest_path = staging / "ground-sources.json"
    old = {}
    if manifest_path.is_file():
        try:
            old = load_json(manifest_path).get("sets", {})
        except ValueError:
            old = {}
    lib = {}
    lib_manifest = raw_root / "manifest.json"
    if lib_manifest.is_file():
        for a in load_json(lib_manifest).get("assets", []):
            lib[a.get("id")] = {k: a.get(k) for k in ("site", "page", "license", "sha256")}
    sets, ok = dict(old), True  # a --maps subset keeps the entries of the other sets
    for set_id in used_sets(params, keys):
        spec = params["sets"].get(set_id, {})
        entry = {"recipe": {"prepVersion": PREP_VERSION, "rotate90": bool(spec.get("rotate90"))},
                 "library": lib.get(set_id, {"note": "not in cc0-raw/manifest.json"})}
        try:
            inp = raw_inputs(raw_root, set_id)
            entry["inputs"] = {k: {"path": p.as_posix(), "sha256": sha256_file(p)} for k, p in inp.items()}
            prev = old.get(set_id) or {}
            outs = prev.get("outputs") or {}
            fresh = (not force and prev.get("inputs") == entry["inputs"] and prev.get("recipe") == entry["recipe"]
                     and _outputs_fresh(outs, len(KEYS)))
            if fresh:
                entry["outputs"], entry["action"] = outs, "unchanged"
            else:
                paths = build_set(set_id, spec, raw_root, staging / set_id)
                entry["outputs"] = {k: {"path": p.as_posix(), "sha256": sha256_file(p), "bytes": p.stat().st_size}
                                    for k, p in paths.items()}
                entry["action"] = "built"
        except (OSError, ValueError) as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
            ok = False
        sets[set_id] = entry
        print(f"  prep {set_id}: {entry.get('action', 'FAILED')} {entry.get('error', '')}")
    # P4: the procedural water ripple normal (shared by every map; tiny, always prepared)
    entry = {"recipe": dict(RIPPLE, procedural="water_ripple_normal"),
             "library": {"note": "procedural (ue_import_env_ground.water_ripple_normal), our own art, no CC0 source"}}
    try:
        prev = old.get(RIPPLE_SET) or {}
        outs = prev.get("outputs") or {}
        if not force and prev.get("recipe") == entry["recipe"] and _outputs_fresh(outs, 1):
            entry["outputs"], entry["action"] = outs, "unchanged"
        else:
            paths = build_ripple(staging / RIPPLE_SET)
            entry["outputs"] = {k: {"path": p.as_posix(), "sha256": sha256_file(p), "bytes": p.stat().st_size}
                                for k, p in paths.items()}
            entry["action"] = "built"
    except (OSError, ValueError) as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        ok = False
    sets[RIPPLE_SET] = entry
    print(f"  prep {RIPPLE_SET}: {entry.get('action', 'FAILED')} {entry.get('error', '')}")
    manifest = {"schema": MANIFEST_SCHEMA, "tool": "tools/art/env_kit/ue_import_env_ground.py --prep",
                "cc0Raw": raw_root.as_posix(), "staging": staging.as_posix(), "sets": sets}
    write_json_atomic(manifest_path, manifest, indent=1, ensure_ascii=True)
    return manifest, ok


def _staged(entry: dict, key: str, asset: str) -> dict:
    o = (entry.get("outputs") or {}).get(key)
    t = {"asset": asset}
    if not o:
        t.update(ok=False, error="not in the staging manifest (run --prep)")
        return t
    p = Path(o["path"])
    t.update(source=p.as_posix(), sha256=o["sha256"])
    if not p.is_file():
        t.update(ok=False, error="staging file missing (run --prep)")
    else:
        got = sha256_file(p)
        t["ok"] = got == o["sha256"]
        if not t["ok"]:
            t["error"] = f"sha256 {got} != manifest (re-run --prep)"
    return t


def plan(params: dict, keys: list[str], staging: Path, params_path: Path) -> dict:
    """What the UE stage imports: staging textures (verified against the manifest), splats and aux masks (against their
    meta), the layout sections. Every item carries ok / error."""
    out = {"sets": {}, "maps": {}, "ok": True}
    manifest_path = staging / "ground-sources.json"
    manifest = load_json(manifest_path) if manifest_path.is_file() else {"sets": {}}
    if not manifest_path.is_file():
        out["ok"] = False
        out["error"] = f"{manifest_path} missing: run --prep first"
    for set_id in used_sets(params, keys):
        entry = (manifest.get("sets") or {}).get(set_id) or {}
        item = {"textures": {}, "ok": True}
        for key in KEYS:
            t = _staged(entry, key, texture_asset(set_id, key))
            item["textures"][key] = t
            item["ok"] = item["ok"] and t["ok"]
        out["sets"][set_id] = item
        out["ok"] = out["ok"] and item["ok"]
    entry = (manifest.get("sets") or {}).get(RIPPLE_SET) or {}
    t = _staged(entry, "N", ripple_asset())
    if t["ok"] and entry.get("recipe") != dict(RIPPLE, procedural="water_ripple_normal"):
        t.update(ok=False, error="the staged ripple was built with another RIPPLE recipe (re-run --prep)")
    out["sets"][RIPPLE_SET] = {"textures": {"N": t}, "ok": t["ok"]}
    out["ok"] = out["ok"] and t["ok"]
    # P5c: the Water Materials textures (gitignored pack; missing = the procedural fallback, a warning, not an error)
    out["pack"] = pack_plan()
    for key in keys:
        try:
            fall_mi_want(key, params)  # validates falls[0].look (blend)
        except ValueError as exc:
            out["ok"] = False
            out.setdefault("errors", []).append(str(exc))
    for key in keys:
        m = {"ok": True, "splatAsset": splat_asset(key), "auxAsset": aux_asset(key), "mi": mi_asset(key)}
        if has_falls(params, key):
            m["fallMi"] = fall_mi_asset(key)
        if has_sea(params, key):
            m["seaMi"] = sea_mi_asset(key)
        m["meshes"] = plan_meshes(params, key)
        meta_path = params_path.parent / f"{key}.splat.json"
        png_path = params_path.parent / f"{key}.splat.png"
        aux_path = params_path.parent / f"{key}.aux.png"
        try:
            meta = load_json(meta_path)
            m["splatRect"] = meta["splatRect"]
            m["source"] = png_path.as_posix()
            m["sha256"] = sha256_file(png_path)
            m["auxSource"] = aux_path.as_posix()
            m["auxSha256"] = sha256_file(aux_path)
            probs = []
            if m["sha256"] != meta["png"]["sha256"]:
                probs.append(f"{rel(png_path)} sha256 != {rel(meta_path)} (re-run ground_splat.py)")
            if m["auxSha256"] != (meta.get("aux") or {}).get("sha256"):
                probs.append(f"{rel(aux_path)} sha256 != {rel(meta_path)} aux (re-run ground_splat.py)")
            layout = load_json(LAYOUT_DIR / f"{key}.layout.json")
            g = layout.get("ground")
            if not isinstance(g, dict):
                probs.append("layout has no 'ground' section (ground_splat.py --write-layouts)")
            else:
                if g.get("material") != mi_asset(key):
                    probs.append(f"ground.material {g.get('material')!r} != {mi_asset(key)!r}")
                if g.get("splatRect") != meta["splatRect"]:
                    probs.append(f"ground.splatRect {g.get('splatRect')} != splat meta {meta['splatRect']}")
                if g.get("splatSha256") != m["sha256"]:
                    probs.append("ground.splatSha256 != the splat PNG")
                if g.get("auxSha256") != m["auxSha256"]:
                    probs.append("ground.auxSha256 != the aux PNG")
                falls = g.get("waterfalls") or []
                if falls != (meta.get("waterfalls") or []):
                    probs.append("ground.waterfalls != the splat meta waterfalls")
                if bool(falls) != has_falls(params, key):
                    probs.append("ground.waterfalls present / absent unlike ground-params water.falls")
                for f in falls:
                    if f.get("material") != fall_mi_asset(key):
                        probs.append(f"waterfall {f.get('id')} material {f.get('material')!r} != {fall_mi_asset(key)!r}")
                    fm = f.get("mesh")
                    if isinstance(fm, dict):
                        for part in ("sheet", "foam", "lip"):
                            if fm.get(part) is not None and fm.get(part) != mesh_asset(key, part):
                                probs.append(f"waterfall {f.get('id')} mesh.{part} {fm.get(part)!r} != {mesh_asset(key, part)!r}")
                        if fm.get("lip") is not None and fm.get("lipMaterial") != f"{T2B_MI_PREFIX}{MAPS[key]}":
                            probs.append(f"waterfall {f.get('id')} mesh.lipMaterial {fm.get('lipMaterial')!r}")
                m["waterfalls"] = len(falls)
                sea = g.get("sea")
                if sea != meta.get("sea"):
                    probs.append("ground.sea != the splat meta sea")
                if bool(sea) != has_sea(params, key):
                    probs.append("ground.sea present / absent unlike ground-params sea")
                if isinstance(sea, dict):
                    if sea.get("material") != sea_mi_asset(key):
                        probs.append(f"ground.sea.material {sea.get('material')!r} != {sea_mi_asset(key)!r}")
                    if sea.get("mesh") != mesh_asset(key, "sea"):
                        probs.append(f"ground.sea.mesh {sea.get('mesh')!r} != {mesh_asset(key, 'sea')!r}")
            bad = [f"{part}: {it.get('error')}" for part, it in m["meshes"].items() if not it.get("ok")]
            if bad:
                probs.append("meshes " + "; ".join(bad))
            if probs:
                m.update(ok=False, error="; ".join(probs) + " (ground_splat.py --write-layouts)")
        except (OSError, ValueError, KeyError) as exc:
            m.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        out["maps"][key] = m
        out["ok"] = out["ok"] and m["ok"]
    return out
